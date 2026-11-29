"""P199.6 — canonical edge_count and structured snapshot-save errors."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]


def _sv(tmp_path: Path) -> Path:
    sv = tmp_path / "snapshot_dup.sv"
    sv.write_text(
        "module top(input logic clk, input logic d, output logic q);\n"
        "  always_ff @(posedge clk) begin\n"
        "    q <= d;\n"
        "    q <= ~d;\n"
        "  end\n"
        "endmodule\n")
    return sv


def test_graph_counts_canonical_and_raw(tmp_path):
    tracer = UnifiedTracer(files=[str(_sv(tmp_path))], log_level="ERROR")
    graph = tracer.build_graph()
    data = graph.to_dict()
    raw = sum(len(v) for v in graph._edge_data.values())
    assert data["edge_count"] == graph.number_of_edges()
    assert data["edge_record_count"] == raw
    assert raw > data["edge_count"]


def test_snapshot_save_reports_both_counts(tmp_path):
    sv = _sv(tmp_path)
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", str(sv),
         "--tag", "p1996", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["edge_count"] < data["edge_record_count"]
    listed = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "list", "p1996", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    detail = json.loads(listed.stdout)
    assert detail["edge_count"] == data["edge_count"]
    assert detail["edge_record_count"] == data["edge_record_count"]


def test_unsupported_file_type_is_structured_json(tmp_path):
    bad = tmp_path / "not_verilog.v"
    bad.write_text("x\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", str(bad), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
        env={**os.environ, "SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps")})
    assert proc.returncode == 1
    assert proc.stderr == ""
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_REQUEST"
    assert "Unsupported file type" in data["error"]
