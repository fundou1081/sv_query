"""P205.4 — JSON usage errors and recovery metadata."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "run_cli.py", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)


def test_missing_source_is_json_usage_with_recovery():
    proc = _run("stats", "--json")
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["error_code"] == "E_USAGE"
    assert {"hint", "next", "doc", "retryable"} <= set(data)
    assert data["retryable"] is False


def test_typer_bad_parameter_is_json_usage():
    proc = _run("drivers", "top.a", "--depth", "nope", "--file", "missing.sv", "--json")
    assert proc.returncode == 2
    data = json.loads(proc.stdout)
    assert data["error_code"] == "E_USAGE"
    assert data["error"]["type"] == "BadParameter"
    assert "Invalid value" in data["error"]["message"]
    assert "╰" not in data["error"]["message"]
    assert data["next"] == "sv_query capabilities --json"


def test_recovery_mapping_covers_known_codes():
    from sv_query.cli._recovery import recovery_for

    for code in ("E_USAGE", "E_SIGNAL_NOT_FOUND", "E_FILE_NOT_FOUND",
                 "E_SNAPSHOT_NO_MIG", "E_UNSUPPORTED_OP"):
        info = recovery_for(code)
        assert {"hint", "next", "doc", "retryable"} <= set(info)


def test_operational_error_has_recovery_metadata():
    proc = _run("stats", "--file", "/tmp/svq-no-such-file.sv", "--json")
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["error_code"] == "E_FILE_NOT_FOUND"
    assert {"hint", "next", "doc", "retryable"} <= set(data)


def test_make_error_path_has_recovery_metadata():
    proc = _run("drivers", "--json")
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["error_code"] == "E_INVALID_INPUT"
    assert {"hint", "next", "doc", "retryable"} <= set(data)
