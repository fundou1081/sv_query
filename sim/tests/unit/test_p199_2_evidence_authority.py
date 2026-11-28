"""P199.2 — is_verified requires an assignment line, not condition/token text."""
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


def test_condition_only_text_is_not_verified():
    ev = Evidence(
        signal="top.q",
        source_text="if (state)",
        source_expr="state",
        enclosing_always=_snippet("always @* begin q <= d; end"))
    assert ev.verification_basis == "condition"
    assert ev.is_verified is False
    assert ev.credibility_score <= 0.4


def test_assignment_line_is_verified():
    ev = Evidence(
        signal="top.q",
        source_text="q <= d;",
        source_expr="d",
        enclosing_always=_snippet("always @* begin q <= d; end"))
    assert ev.verification_basis == "assignment"
    assert ev.is_verified is True


def test_cli_evidence_exposes_verification_basis(tmp_path):
    sv = tmp_path / "evidence_basis.sv"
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
    assert ev["verification_basis"] == "assignment"
    assert ev["is_verified"] is True


def test_begin_else_prefixed_assignment_is_verified():
    for text in (
        "always_ff @(posedge clk) begin q <= d; end",
        "if (en) begin q <= d; end",
        "else begin q <= d; end",
    ):
        ev = Evidence(
            signal="top.q", source_text=text, source_expr="d",
            enclosing_always=_snippet(text))
        assert ev.verification_basis == "assignment", text
        assert ev.is_verified is True, text


def test_assignment_to_another_signal_is_not_verified():
    ev = Evidence(
        signal="top.q", assignment_signal="top.q",
        source_text="other <= d;", source_expr="d",
        enclosing_always=_snippet("always @* begin q <= d; other <= d; end"))
    assert ev.verification_basis == "condition"
    assert ev.is_verified is False


def test_connection_alias_uses_driver_assignment_signal():
    ev = Evidence(
        signal="top.y", assignment_signal="top.u.q",
        source_text="q <= d;", source_expr="d",
        enclosing_always=_snippet("always_ff @(posedge clk) q <= d;"))
    assert ev.verification_basis == "assignment"
    assert ev.is_verified is True
