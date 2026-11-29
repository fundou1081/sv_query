"""P199.10 — one-line nested if/else selects the assignment source line."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.source_assignment import line_is_lhs

ROOT = Path(__file__).resolve().parents[3]


def test_nested_one_line_prefixes_are_lhs():
    text = "always_comb begin if (s) begin r <= d; end else begin r <= 1'b0; end end"
    assert line_is_lhs(text, "r") is True
    assert line_is_lhs("if (a <= b)", "a") is False
    assert line_is_lhs("if (a <= b) q <= d;", "a") is False
    assert line_is_lhs("if (a <= b) q <= d;", "q") is True


def test_one_line_evidence_uses_assignment_line(tmp_path):
    sv = tmp_path / "one_line.sv"
    sv.write_text(
        "module top(input logic clk, input logic d, input logic s, "
        "output logic q, output logic r);\n"
        "  always_ff @(posedge clk) begin q <= d; end\n"
        "  always_comb begin if (s) begin r <= d; end "
        "else begin r <= 1'b0; end end\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", "top.r",
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    ev = json.loads(proc.stdout)["result"]["signals"][0]["evidence"]
    assert ev["source_location"]["line_start"] == 3
    assert "r <= d" in ev["source_text"]
    assert ev["semantic_assignment"] is True
    assert ev["assignment_authority"] == "semantic"
    assert ev["is_verified"] is True


def test_generate_if_one_line_assignment(tmp_path):
    sv = tmp_path / "gen_if.sv"
    sv.write_text(
        "module top(input logic clk, input logic d, output logic r);\n"
        "  if (1) always_ff @(posedge clk) r <= d;\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", "top.r",
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    ev = json.loads(proc.stdout)["result"]["signals"][0]["evidence"]
    assert ev["assignment_authority"] in ("text", "semantic")
    assert ev["is_verified"] is True
