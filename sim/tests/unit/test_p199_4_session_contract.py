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
        "connection", "reciprocity", "bit"]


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
