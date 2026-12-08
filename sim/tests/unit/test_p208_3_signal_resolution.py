"""P208.3 — signal-id resolution recovery hints."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SV = "module top(input a, output y); assign y = a; endmodule\n"


def _run(*args: str, sv: str = SV) -> dict:
    path = Path("/tmp") / "p208_3_signal.sv"
    path.write_text(sv)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--file", str(path), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return json.loads(proc.stdout)


def test_paths_not_found_has_concrete_match_hint():
    data = _run("paths", "top.missing", "top.y")
    assert data["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert "graph nodes --match" in data["hint"]
    assert "--match missing" in data["next"]
    assert data["retryable"] is True


def test_trace_not_found_row_carries_recovery_fields():
    data = _run("trace", "fanin", "top.missing")
    assert data["ok"] is False
    row = data["result"]["signals"][0]
    assert row["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert "graph nodes --match" in row["hint"]
    assert "--match" in row["next"]
    assert row["retryable"] is True


def test_dataflow_not_found_has_recovery_fields():
    data = _run("dataflow", "analyze", "top.missing", "top.y")
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert "graph nodes --match" in data["hint"]
    assert "--match" in data["next"]


def test_recovery_map_points_to_match_resolution():
    from sv_query.cli._recovery import recovery_for
    row = recovery_for("E_SIGNAL_NOT_FOUND")
    assert "graph nodes --match" in row["hint"]
    assert "--match" in row["next"]


def test_compact_trace_not_found_keeps_recovery_fields():
    path = Path("/tmp") / "p208_3_signal.sv"
    path.write_text(SV)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", "top.missing",
         "--file", str(path), "--compact", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    data = json.loads(proc.stdout)
    row = data["result"]["signals"][0]
    assert row["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert "graph nodes --match" in row["hint"]
    assert row["next"]
