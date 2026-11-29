"""P199.17 — procedural evidence binds to the semantic AssignmentExpression."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.coverage_models import SourceLocation, SourceSnippet
from sv_query.trace.core.trace_evidence import Evidence

ROOT = Path(__file__).resolve().parents[3]


def _snippet(text: str) -> SourceSnippet:
    return SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1, column=0),
        text=text)


def test_semantic_assignment_authority_overrides_condition_text():
    ev = Evidence(
        signal="top.q", semantic_assignment=True, assignment_line=42,
        source_text="if (en)", source_expr="en",
        enclosing_always=_snippet("always_ff @(posedge clk) q <= d;"))
    assert ev.assignment_authority == "semantic"
    assert ev.verification_basis == "assignment"
    assert ev.is_verified is True


def test_cli_procedural_evidence_has_semantic_authority(tmp_path):
    sv = tmp_path / "semantic_assign.sv"
    sv.write_text(
        "module top(input logic clk, input logic d, output logic q);\n"
        "  always_ff @(posedge clk) q <= d;\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", "top.q",
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    ev = json.loads(proc.stdout)["result"]["signals"][0]["evidence"]
    assert ev["semantic_assignment"] is True
    assert ev["assignment_authority"] == "semantic"
    assert ev["assignment_line"] == 2
    assert ev["source_location"]["line_start"] == 2
    assert ev["source_text"] == "always_ff @(posedge clk) q <= d;"
    assert ev["is_verified"] is True


def test_at_star_is_semantic_not_text(tmp_path):
    sv = tmp_path / "semantic_at_star.sv"
    sv.write_text(
        "module top(input logic d, output logic q);\n"
        "  always @* q = d;\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", "top.q",
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    ev = json.loads(proc.stdout)["result"]["signals"][0]["evidence"]
    assert ev["semantic_assignment"] is True
    assert ev["assignment_authority"] == "semantic"
    assert ev["assignment_line"] == 2
    assert ev["is_verified"] is True
