"""P200-A20/A21 — snapshot JSON is non-interactive and versioned."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "sim/tests/fixtures/golden_mini/golden_dataflow_1_op.sv"


def _run(args, env_extra=None):
    env = {**os.environ, **(env_extra or {})}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env,
        stdin=subprocess.DEVNULL)
    return proc, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_a20_snapshot_json_errors_are_structured(tmp_path):
    env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    proc, data = _run(["snapshot", "list", "missing"], env)
    assert proc.returncode != 0
    assert data["ok"] is False and data["error_code"] == "E_SNAPSHOT_NOT_FOUND"
    proc, data = _run(["snapshot", "compare", "missing", "other"], env)
    assert proc.returncode != 0
    assert data["ok"] is False and data["error_code"] == "E_SNAPSHOT_NOT_FOUND"
    proc, data = _run(["snapshot", "delete", "missing"], env)
    assert proc.returncode != 0
    assert data["ok"] is False and data["error_code"] == "E_SNAPSHOT_NOT_FOUND"


def test_a20_delete_json_never_prompts(tmp_path):
    env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", str(FIXTURE),
         "--tag", "t", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    proc, data = _run(["snapshot", "delete", "t"], env)
    assert proc.returncode != 0
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_REQUEST"
    assert "Delete snapshot" not in proc.stdout


def test_a21_snapshot_version_is_validated(tmp_path):
    snaps = tmp_path / "snaps"
    snaps.mkdir()
    (snaps / "bad.json").write_text(json.dumps({"version": "9.9"}))
    from sv_query.graph_session import GraphSession
    old = os.environ.get("SVQ_SNAPSHOT_DIR")
    os.environ["SVQ_SNAPSHOT_DIR"] = str(snaps)
    try:
        try:
            GraphSession(from_snapshot="bad")
        except ValueError as exc:
            assert "unsupported snapshot version" in str(exc)
        else:
            raise AssertionError("unsupported snapshot version was accepted")
    finally:
        if old is None:
            os.environ.pop("SVQ_SNAPSHOT_DIR", None)
        else:
            os.environ["SVQ_SNAPSHOT_DIR"] = old


def test_a21_unreadable_source_fails_snapshot(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "broken.sv").symlink_to(tmp_path / "does_not_exist.sv")
    env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    proc, data = _run(["snapshot", "save", str(src), "--tag", "t"], env)
    assert proc.returncode != 0
    assert data["ok"] is False
    assert "broken.sv" in data["error"]


def test_a21_unreadable_directory_fails_snapshot(tmp_path):
    src = tmp_path / "src"
    ok = src / "okdir"
    hidden = src / "hiddendir"
    ok.mkdir(parents=True)
    hidden.mkdir()
    (ok / "ok.sv").write_text("module ok; endmodule\n")
    (hidden / "hidden.sv").write_text("module hidden; endmodule\n")
    hidden.chmod(0)
    try:
        env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
               "SVQ_CACHE_DIR": str(tmp_path / "cache")}
        proc, data = _run(["snapshot", "save", str(src), "--tag", "t"], env)
        assert proc.returncode != 0
        assert data["ok"] is False
    finally:
        hidden.chmod(0o755)


def test_a21_list_rejects_unsupported_version(tmp_path):
    snaps = tmp_path / "snaps"
    snaps.mkdir()
    (snaps / "bad.json").write_text(json.dumps({"version": "9.9"}))
    env = {"SVQ_SNAPSHOT_DIR": str(snaps),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    proc, data = _run(["snapshot", "list"], env)
    assert proc.returncode == 0
    entry = [x for x in data if x["tag"] == "bad"][0]
    assert "error" in entry
    assert "unsupported snapshot version" in entry["error"]
