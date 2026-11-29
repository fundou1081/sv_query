"""P199.14 — missing .sv path fails explicitly, never saves an empty snapshot."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(tmp_path: Path, *args: str, json_mode: bool = True):
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")}
    cmd = [sys.executable, "run_cli.py", "snapshot", "save", *args]
    if json_mode:
        cmd.append("--json")
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          timeout=120, env=env)


def test_missing_sv_is_structured_json(tmp_path):
    missing = tmp_path / "missing.sv"
    proc = _run(tmp_path, str(missing), "--tag", "missing")
    assert proc.returncode == 1
    assert proc.stderr == ""
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_REQUEST"
    assert "File not found" in data["error"]
    assert not (tmp_path / "snaps" / "missing.json").exists()


def test_missing_sv_human_uses_stderr(tmp_path):
    missing = tmp_path / "missing.sv"
    proc = _run(tmp_path, str(missing), "--tag", "missing", json_mode=False)
    assert proc.returncode == 1
    assert "File not found" in proc.stderr
    assert proc.stdout == ""


def test_empty_sv_is_not_saved_as_empty_snapshot(tmp_path):
    empty = tmp_path / "empty.sv"
    empty.write_text("")
    proc = _run(tmp_path, str(empty), "--tag", "empty")
    assert proc.returncode == 1
    assert proc.stderr == ""
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_REQUEST"
    assert "No non-empty .sv source" in data["error"]
    assert not (tmp_path / "snaps" / "empty.json").exists()
