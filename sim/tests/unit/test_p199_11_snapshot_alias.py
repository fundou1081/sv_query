"""P199.11 — snapshot connection evidence carries the driver LHS signal."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _sv(tmp_path: Path) -> Path:
    sv = tmp_path / "snap_alias.sv"
    sv.write_text(
        "module sub(input logic clk, input logic d, output logic q);\n"
        "  always_ff @(posedge clk) q <= d;\n"
        "endmodule\n"
        "module top(input logic clk, input logic d, output logic y);\n"
        "  sub u(.clk(clk), .d(d), .q(y));\n"
        "endmodule\n")
    return sv


def _snapshot_and_evidence(tmp_path: Path, signal: str) -> dict:
    sv = _sv(tmp_path)
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")}
    save = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", str(sv),
         "--tag", "alias", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert save.returncode == 0, save.stderr[-400:]
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", signal,
         "--from-snapshot", "alias", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]["signals"][0]["evidence"]


def test_snapshot_connection_alias_uses_driver_lhs(tmp_path):
    ev = _snapshot_and_evidence(tmp_path, "top.y")
    assert ev["signal"] == "top.y"
    assert ev["assignment_signal"] == "top.u.q"
    assert ev["source_location"]["line_start"] == 2
    assert ev["source_text"] == "always_ff @(posedge clk) q <= d;"
    assert ev["assignment_authority"] == "text"
    assert ev["assignment_line"] == 2
    assert ev["verification_basis"] == "assignment"
    assert ev["is_verified"] is True


def test_snapshot_direct_driver_keeps_signal(tmp_path):
    ev = _snapshot_and_evidence(tmp_path, "top.u.q")
    assert ev["assignment_signal"] == "top.u.q"
    assert ev["is_verified"] is True
