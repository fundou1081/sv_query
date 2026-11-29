"""P199.15 — human snapshot list/detail show canonical + raw edge counts."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _snapshot(tmp_path: Path) -> tuple[Path, dict]:
    sv = tmp_path / "dup.sv"
    sv.write_text(
        "module top(input logic clk, input logic d, output logic q);\n"
        "  always_ff @(posedge clk) begin q <= d; q <= ~d; end\n"
        "endmodule\n")
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")}
    save = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", str(sv),
         "--tag", "dup", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert save.returncode == 0, save.stderr[-400:]
    return sv, env


def test_human_list_shows_canonical_and_raw(tmp_path):
    _, env = _snapshot(tmp_path)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "list"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert "Edges(u/r)" in proc.stdout
    assert "2/3" in proc.stdout


def test_human_detail_shows_canonical_and_raw(tmp_path):
    _, env = _snapshot(tmp_path)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "list", "dup"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert "Edges: 2 unique / 3 records" in proc.stdout


def test_legacy_snapshot_without_raw_count(tmp_path):
    _, env = _snapshot(tmp_path)
    path = Path(env["SVQ_SNAPSHOT_DIR"]) / "dup.json"
    data = json.loads(path.read_text())
    data.pop("edge_record_count", None)
    path.write_text(json.dumps(data))
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "list", "dup"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert "2 unique / unknown records" in proc.stdout
