"""P199.23 — evidence uses semantic assignment candidates, not reset-name selection."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _evidence(sv: Path, sig: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", sig,
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]["signals"][0]["evidence"]


def test_reset_branch_selects_functional_assignment(tmp_path):
    sv = tmp_path / "reset_ev.sv"
    sv.write_text(
        "module top(input logic clk, input logic rst_n, input logic d, "
        "output logic q);\n"
        "  always_ff @(posedge clk or negedge rst_n) begin\n"
        "    if (!rst_n) q <= 0;\n"
        "    else q <= d;\n"
        "  end\n"
        "endmodule\n")
    ev = _evidence(sv, "top.q")
    assert ev["semantic_assignment"] is True
    assert ev["source_location"]["line_start"] == 4
    assert ev["source_text"] == "else q <= d;"
    assert ev["is_verified"] is True


def test_name_only_reset_does_not_steer_evidence(tmp_path):
    sv = tmp_path / "name_only_ev.sv"
    sv.write_text(
        "module top(input logic clk, input logic rst_n, input logic en, "
        "input logic d, output logic q);\n"
        "  always_ff @(posedge clk or negedge rst_n) begin\n"
        "    if (en) q <= d;\n"
        "  end\n"
        "endmodule\n")
    ev = _evidence(sv, "top.q")
    assert ev["semantic_assignment"] is True
    assert ev["source_location"]["line_start"] == 3
    assert ev["is_verified"] is True


def test_reset_only_assignment_is_still_evidence(tmp_path):
    sv = tmp_path / "reset_only_ev.sv"
    sv.write_text(
        "module top(input logic clk, input logic rst_n, output logic q);\n"
        "  always_ff @(posedge clk or negedge rst_n) begin\n"
        "    if (!rst_n) q <= 0;\n"
        "    else q <= q;\n"
        "  end\n"
        "endmodule\n")
    ev = _evidence(sv, "top.q")
    assert ev["semantic_assignment"] is True
    assert ev["source_location"]["line_start"] in (3, 4)
    assert ev["is_verified"] is True
