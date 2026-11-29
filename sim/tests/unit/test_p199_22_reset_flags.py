"""P199.22 — is_reset comes from semantic RESET edges, not the signal name."""
from __future__ import annotations

from pathlib import Path

from sv_query.trace.core.query.architecture import _is_clock_name
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(tmp_path: Path, body: str):
    sv = tmp_path / "reset_flags.sv"
    sv.write_text(
        "module top(input logic clk, input logic rst_n, input logic clear, "
        "input logic en, input logic d, output logic q);\n"
        f"  {body}\n"
        "endmodule\n")
    tracer = UnifiedTracer(files=[str(sv)], log_level="ERROR")
    return tracer.build_graph()


def test_name_only_reset_is_not_marked(tmp_path):
    graph = _graph(
        tmp_path,
        "always_ff @(posedge clk or negedge rst_n) begin "
        "if (en) q <= d; end")
    assert graph.get_node("top.rst_n").is_reset is False


def test_semantic_reset_signal_is_marked(tmp_path):
    graph = _graph(
        tmp_path,
        "always_ff @(posedge clk or negedge clear) begin "
        "if (!clear) q <= 0; else q <= d; end")
    assert graph.get_node("top.clear").is_reset is True
    assert graph.get_node("top.rst_n").is_reset is False


def test_architecture_reset_name_is_not_filtered_as_clock():
    assert _is_clock_name("top.clk") is True
    assert _is_clock_name("top.rst_n") is False
    assert _is_clock_name("top.reset") is False
