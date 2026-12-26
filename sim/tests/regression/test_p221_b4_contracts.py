"""P221 B4 — CLI/session/doc contract remediation (C03–C11)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
from sv_query import Session  # noqa: E402
from sv_query.errors import E_INVALID_REQUEST  # noqa: E402
from sv_query.graph_session import GraphSession, SignalNotFoundError  # noqa: E402
from sv_query.session import (  # noqa: E402
    SESSION_CONTRACT,
    SESSION_QUERY_OPS,
)
from sv_query.trace.core.snapshot_manager import SnapshotManager  # noqa: E402
from sv_query.trace.unified_tracer import (  # noqa: E402
    SnapshotCapabilityError,
    UnifiedTracer,
)

FIX = ROOT / "sim/tests/fixtures/p218/copy_equal.sv"
FILELIST = ROOT / "sim/tests/fixtures/scheduler_minimal/filelist.f"


def _cli(*args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, "run_cli.py", *args, "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout)


def test_c03_request_op_descriptor_matches_ops():
    listed = set(SESSION_CONTRACT["request"]["op"].split("|"))
    assert listed == set(SESSION_QUERY_OPS) | {"version", "capabilities"}
    assert SESSION_CONTRACT["serve_only_ops"] == ["capabilities"]
    assert set(SESSION_CONTRACT["ops"]) == set(SESSION_QUERY_OPS)


def test_c04_descriptor_has_no_no_cache_and_docs_note():
    assert "[--no-cache]" not in SESSION_CONTRACT["entrypoint"]
    assert any("cache is always on" in n for n in SESSION_CONTRACT["notes"])
    text = (ROOT / "docs/dev/LOCAL_GRAPH_SESSION.md").read_text(encoding="utf-8")
    assert "no\n`--no-cache` flag" in text or "no `--no-cache` flag" in text


def test_c05_dataflow_unknown_signal_is_signal_not_found():
    with pytest.raises(SignalNotFoundError):
        with GraphSession(file=FIX, use_cache=False) as gs:
            gs.dataflow("top.nope", "top.y")
    with GraphSession(file=FIX, use_cache=False) as gs:
        session = Session(handlers=gs.handlers())
        response = session.execute(
            {"op": "dataflow", "src": "top.nope", "dst": "top.y"})
    assert response["ok"] is False
    assert response["error_code"] == "E_SIGNAL_NOT_FOUND"


def test_c06_filelist_not_found_code():
    rc, data = _cli("drivers", "top.y", "--filelist", "no/such/file.f")
    assert rc != 0
    assert data["error_code"] == "E_FILELIST_NOT_FOUND"


def test_c07_target_not_found_codes():
    rc, data = _cli("instances", "nope.inst", "--filelist", str(FILELIST))
    assert rc != 0
    assert data["error_code"] == "E_TARGET_NOT_FOUND"
    rc, data = _cli("scope", "nope.scope", "--filelist", str(FILELIST))
    assert rc != 0
    assert data["error_code"] == "E_TARGET_NOT_FOUND"


def test_c08_missing_mig_snapshot_consistent_code(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    tracer = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    SnapshotManager().save("graphonly", tracer.get_graph().to_dict())
    with GraphSession(from_snapshot="graphonly") as gs:
        with pytest.raises(SnapshotCapabilityError) as exc:
            gs.instances()
        assert exc.value.error_code == "E_SNAPSHOT_NO_MIG"
        session = Session(handlers=gs.handlers())
        response = session.execute({"op": "instances"})
    assert response["error_code"] == "E_SNAPSHOT_NO_MIG"


def test_c09_c10_docs_reflect_supported_surface():
    guide = (ROOT / "docs/USER_GUIDE_EN.md").read_text(encoding="utf-8")
    assert "implements all\nthree checks" in guide or "all three checks" in guide
    lgs = (ROOT / "docs/dev/LOCAL_GRAPH_SESSION.md").read_text(encoding="utf-8")
    assert "verify/scope/instances explicitly unsupported" not in lgs


def test_c11_version_rejects_non_mapping_arguments():
    response = Session().execute({"op": "version", "arguments": []})
    assert response["ok"] is False
    assert response["error_code"] == E_INVALID_REQUEST


def test_p1_session_instances_scope_target_not_found_parity():
    with GraphSession(filelist=FILELIST, use_cache=False) as gs:
        session = Session(handlers=gs.handlers())
        for req in ({"op": "instances", "path": "nope.inst"},
                    {"op": "scope", "path": "nope.scope"}):
            response = session.execute(req)
            assert response["error_code"] == "E_TARGET_NOT_FOUND", response
    # CLI parity (same missing targets).
    for args in (("instances", "nope.inst"), ("scope", "nope.scope")):
        rc, data = _cli(*args, "--filelist", str(FILELIST))
        assert rc != 0
        assert data["error_code"] == "E_TARGET_NOT_FOUND"


def test_p2_serve_missing_filelist_is_filelist_not_found():
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "session", "--serve",
         "--filelist", "no/such/file.f"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode != 0
    data = json.loads(proc.stdout.strip().splitlines()[0])
    assert data["ok"] is False
    assert data["error_code"] == "E_FILELIST_NOT_FOUND"


def test_p3_cli_graphonly_snapshot_top_level_error_code(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    tracer = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    SnapshotManager().save("graphonly", tracer.get_graph().to_dict())
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "drivers", "top.y",
         "--from-snapshot", "graphonly", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
        env={**__import__("os").environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")})
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["error_code"] == "E_SNAPSHOT_NO_MIG"
    assert data["result"]["signals"][0]["error_code"] == "E_SNAPSHOT_NO_MIG"
