"""P197.5 — evidence LHS verification (reset name helpers retired in P199.28)."""
from __future__ import annotations

from sv_query.trace.core.coverage_models import SourceLocation, SourceSnippet
from sv_query.trace.core.trace_evidence import Evidence


def test_evidence_does_not_verify_by_substring():
    snippet = SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1),
        text="assign metadata = x;")
    ev = Evidence(signal="top.data", enclosing_assign=snippet)
    assert ev.matches_signal_name is False
    assert ev.is_verified is False


def test_evidence_matches_whole_identifier():
    snippet = SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1),
        text="always_comb data = metadata;")
    ev = Evidence(signal="top.data", enclosing_assign=snippet)
    assert ev.matches_signal_name is True


def test_cli_evidence_does_not_score_metadata_as_data(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    sv = tmp_path / "meta.sv"
    sv.write_text(
        "module top(input logic [7:0] data, output logic [7:0] metadata);\n"
        "  assign metadata = data;\n"
        "endmodule\n")
    p = subprocess.run([sys.executable, "run_cli.py", "trace", "evidence",
                        "top.data", "-f", str(sv), "--json", "--no-cache"],
                       cwd=root, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-400:]
    ev = json.loads(p.stdout)["result"]["signals"][0]["evidence"]
    assert ev["is_verified"] is False


def test_source_expr_does_not_match_substring():
    snippet = SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1),
        text="always_comb y = metadata;")
    ev = Evidence(signal="top.y", source_expr="data", enclosing_assign=snippet)
    assert ev.matches_source_expr is False
    snippet.text = "always_comb y = data;"
    assert ev.matches_source_expr is True


def test_hierarchical_source_expr_requires_full_name():
    snippet = SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1),
        text="assign other.z = foo.data;")
    ev = Evidence(signal="top.y", source_expr="top.data", enclosing_assign=snippet)
    assert ev.matches_source_expr is False


def test_string_literal_does_not_verify_signal():
    snippet = SourceSnippet(
        location=SourceLocation(file="x.sv", line_start=1, line_end=1),
        text='if (state == TRAP) dbg = "trap";')
    ev = Evidence(signal="top.trap", enclosing_if=snippet)
    assert ev.matches_signal_name is False
    assert ev.is_verified is False
