"""P199.4 — documented `arguments` shape and session verify checks."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.graph_session import GraphSession
from sv_query.session import SESSION_CONTRACT

ROOT = Path(__file__).resolve().parents[3]


def _sv(tmp_path: Path) -> Path:
    sv = tmp_path / "session_args.sv"
    sv.write_text(
        "module top(input logic [3:0] a, output logic [1:0] y);\n"
        "  assign y = a[1:0];\n"
        "endmodule\n")
    return sv


def _serve(sv: Path, requests: list[dict]) -> list[dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "session", "--serve", "-f", str(sv)],
        cwd=ROOT, input="\n".join(json.dumps(r) for r in requests) + "\n",
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def test_documented_arguments_are_merged(tmp_path):
    sv = _sv(tmp_path)
    rows = _serve(sv, [
        {"op": "drivers", "request_id": "r",
         "arguments": {"signal": "top.y", "depth": 1}},
        {"op": "graph_nodes", "arguments": {"match": "top.y"}},
    ])
    assert rows[0]["ok"] is True
    assert rows[0]["result"]["signal"] == "top.y"
    assert rows[0]["result"]["drivers"][0]["id"] == "top.a[1:0]"
    assert rows[1]["ok"] is True
    assert any(n["id"].endswith("top.y") for n in rows[1]["result"]["nodes"])


def test_invalid_arguments_are_structured(tmp_path):
    sv = _sv(tmp_path)
    rows = _serve(sv, [{"op": "drivers", "arguments": ["top.y"]}])
    assert rows[0]["ok"] is False
    assert rows[0]["error_code"] == "E_INVALID_REQUEST"


def test_session_verify_consistency_supports_all_checks(tmp_path):
    sv = _sv(tmp_path)
    with GraphSession(file=str(sv), use_cache=False) as gs:
        report = gs.verify_consistency(
            checks=["reciprocity", "bit", "connection"], full=True)
    names = [c["check"] for c in report["checks"]]
    assert names == ["reciprocity", "bit_mapping", "connection"]
    statuses = {c["check"]: c["status"] for c in report["checks"]}
    assert statuses["reciprocity"] == "pass"
    assert statuses["bit_mapping"] == "pass"
    assert statuses["connection"] in ("pass", "unknown")
    assert SESSION_CONTRACT["verify_consistency"]["checks"] == [
        "reciprocity", "bit", "connection"]


def test_session_verify_checks_match_cli(tmp_path):
    sv = _sv(tmp_path)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "consistency",
         "--checks", "reciprocity,bit,connection", "--full",
         "-f", str(sv), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    cli = json.loads(proc.stdout)["result"]
    with GraphSession(file=str(sv), use_cache=False) as gs:
        session = gs.verify_consistency(
            checks=["reciprocity", "bit", "connection"], full=True)
    assert [(c["check"], c["status"], c.get("checked"))
            for c in session["checks"]] == [
        (c["check"], c["status"], c.get("checked")) for c in cli["checks"]]


def test_unresolved_signal_is_explicit_unknown(tmp_path):
    sv = _sv(tmp_path)
    with GraphSession(file=str(sv), use_cache=False) as gs:
        report = gs.verify_consistency(checks=["bit"], signal="no_such_signal")
    assert report["verified"] is False
    assert report["coverage_complete"] is False
    assert report["unknown_checks"] == ["bit_mapping"]
    assert report["checks"][0]["status"] == "unknown"
    assert "not resolved" in report["checks"][0]["error"]


def test_empty_check_set_is_not_verified(tmp_path):
    sv = _sv(tmp_path)
    with GraphSession(file=str(sv), use_cache=False) as gs:
        report = gs.verify_consistency(checks=[])
    assert report["checks"] == []
    assert report["verified"] is False
    assert report["coverage_complete"] is False


def test_hostile_arguments_mapping_is_structured():
    from sv_query.session import Session

    class Hostile(dict):
        def get(self, key, default=None):
            if key == "arguments":
                raise RuntimeError("boom")
            return super().get(key, default)

    session = Session(handlers={"drivers": lambda request: {"signal": "x"}})
    response = session.execute(Hostile({"op": "drivers"}))
    assert response["ok"] is False
    assert response["error_code"] == "E_INVALID_REQUEST"


def test_check_order_is_canonical(tmp_path):
    sv = _sv(tmp_path)
    with GraphSession(file=str(sv), use_cache=False) as gs:
        report = gs.verify_consistency(
            checks=["connection", "bit", "reciprocity"], full=True)
    assert [c["check"] for c in report["checks"]] == [
        "reciprocity", "bit_mapping", "connection"]


def test_missing_parent_bit_node_not_counted_as_checked_bit():
    from sv_query.trace.core.graph.models import NodeKind, SignalGraph, TraceNode
    from sv_query.trace.core.query.consistency import _check_bit_mapping

    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.bus[3]", name="bus[3]", module="top", kind=NodeKind.WIRE,
        parent="top.bus_missing", bit_range="[3]", width=(0, 0)))
    result = _check_bit_mapping(graph, None)
    assert result["bit_select_checked"] == 0
    assert result["violations"][0]["kind"] == "parent_missing"


def test_hostile_arguments_mapping_during_merge_is_structured():
    from collections.abc import Mapping

    from sv_query.session import Session

    class EvilArgs(Mapping):
        def __getitem__(self, key):
            raise RuntimeError("arg-boom")

        def __iter__(self):
            return iter(("signal",))

        def __len__(self):
            return 1

    session = Session(handlers={"drivers": lambda request: {"signal": "x"}})
    response = session.execute({"op": "drivers", "arguments": EvilArgs()})
    assert response["ok"] is False
    assert response["error_code"] == "E_INVALID_REQUEST"
    assert "arguments merge failed" in response["error"]["message"]


def test_hostile_request_mapping_during_dict_copy_is_structured():
    from collections.abc import Mapping

    from sv_query.session import Session

    class EvilRequest(Mapping):
        def get(self, key, default=None):
            return {"op": "drivers", "arguments": {"signal": "x"}}.get(key, default)

        def __contains__(self, key):
            return key in ("op", "arguments")

        def __getitem__(self, key):
            raise RuntimeError("copy-boom")

        def __iter__(self):
            raise RuntimeError("copy-boom")

        def __len__(self):
            return 2

    session = Session(handlers={"drivers": lambda request: {"signal": "x"}})
    response = session.execute(EvilRequest())
    assert response["ok"] is False
    assert response["error_code"] == "E_INVALID_REQUEST"
    assert "arguments merge failed" in response["error"]["message"]
