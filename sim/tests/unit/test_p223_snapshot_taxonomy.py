"""P223 B15: snapshot-missing is one code across CLI snapshot cmds + GraphSession/serve."""
from __future__ import annotations

import pytest

from sv_query.errors import SnapshotNotFoundError
from sv_query.graph_session import GraphSession

from sim.tests.unit.p223_helpers import run_cli_raw, write_sv


def _env(tmp_path):
    return {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
            "SVQ_CACHE_DIR": str(tmp_path / "cache")}


def test_snapshot_list_compare_delete_missing_use_one_code(tmp_path):
    env = _env(tmp_path)
    for argv in (
        ("snapshot", "list", "missing", "--json"),
        ("snapshot", "compare", "missing", "other", "--json"),
        ("snapshot", "delete", "missing", "--json"),
    ):
        rc, data, _ = run_cli_raw(*argv, env=env)
        assert rc != 0, argv
        assert data["ok"] is False
        assert data["error_code"] == "E_SNAPSHOT_NOT_FOUND", (argv, data)
        assert data.get("retryable") is False, (argv, data)


def test_from_snapshot_missing_uses_one_code(tmp_path):
    env = _env(tmp_path)
    sv = write_sv(tmp_path, "t.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data, _ = run_cli_raw(
        "drivers", "top.y", "--from-snapshot", "nosuch", "--json", env=env)
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SNAPSHOT_NOT_FOUND"
    assert data.get("retryable") is False
    assert data["error_code"] != "E_INVALID_REQUEST"
    assert sv  # fixture path used above kept for clarity


def test_graph_session_from_snapshot_missing_raises_shared_error(tmp_path):
    env = _env(tmp_path)
    import os
    old = os.environ.get("SVQ_SNAPSHOT_DIR")
    os.environ["SVQ_SNAPSHOT_DIR"] = env["SVQ_SNAPSHOT_DIR"]
    try:
        with pytest.raises(SnapshotNotFoundError) as excinfo:
            GraphSession(from_snapshot="nosuch")
        assert excinfo.value.error_code == "E_SNAPSHOT_NOT_FOUND"
        assert excinfo.value.retryable is False
    finally:
        if old is None:
            os.environ.pop("SVQ_SNAPSHOT_DIR", None)
        else:
            os.environ["SVQ_SNAPSHOT_DIR"] = old


def test_serve_from_snapshot_missing_uses_one_code(tmp_path):
    env = _env(tmp_path)
    rc, data, _ = run_cli_raw(
        "session", "--serve", "--from-snapshot", "nosuch",
        env=env, stdin='{"op":"graph_nodes"}\n')
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SNAPSHOT_NOT_FOUND"
    assert data["error_code"] != "E_INVALID_REQUEST"
