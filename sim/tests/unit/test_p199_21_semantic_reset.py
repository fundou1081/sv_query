"""P199.21 — async reset identity from event control + semantic guard."""
from __future__ import annotations

from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.unified_tracer import UnifiedTracer


def _reset_sources(tmp_path, body: str) -> set[str]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    sv = tmp_path / "reset.sv"
    sv.write_text(
        "module top(input logic clk, input logic rst_n, input logic rst, "
        "input logic clear, input logic en, input logic d, output logic q);\n"
        f"  {body}\n"
        "endmodule\n")
    tracer = UnifiedTracer(files=[str(sv)], log_level="ERROR")
    graph = tracer.build_graph()
    return {
        src for src, dst in graph.edges()
        for edge in graph.get_edges(src, dst)
        if edge.kind == EdgeKind.RESET
    }


def test_guarded_resets_are_semantic(tmp_path):
    low = _reset_sources(
        tmp_path / "low",
        "always_ff @(posedge clk or negedge rst_n) begin "
        "if (!rst_n) q <= 0; else q <= d; end")
    assert low == {"top.rst_n"}
    high = _reset_sources(
        tmp_path / "high",
        "always_ff @(posedge clk or posedge rst) begin "
        "if (rst) q <= 0; else q <= d; end")
    assert high == {"top.rst"}


def test_name_does_not_make_reset(tmp_path):
    # rst_n is name-like but never appears in a guard: unknown, not reset.
    assert _reset_sources(
        tmp_path / "name_only",
        "always_ff @(posedge clk or negedge rst_n) begin "
        "if (en) q <= d; end") == set()
    # clear is not reset-like by name, but the event+guard relation proves it.
    assert _reset_sources(
        tmp_path / "non_name",
        "always_ff @(posedge clk or negedge clear) begin "
        "if (!clear) q <= 0; else q <= d; end") == {"top.clear"}


def test_guard_polarity_must_match_event_edge(tmp_path):
    assert _reset_sources(
        tmp_path / "negedge_high_guard",
        "always_ff @(posedge clk or negedge rst_n) begin "
        "if (rst_n) q <= 0; else q <= d; end") == set()
    assert _reset_sources(
        tmp_path / "posedge_low_guard",
        "always_ff @(posedge clk or posedge rst) begin "
        "if (!rst) q <= 0; else q <= d; end") == set()


def test_ambiguous_or_unguarded_events_are_unknown(tmp_path):
    assert _reset_sources(
        tmp_path / "unguarded",
        "always_ff @(posedge clk or negedge rst_n) q <= d;") == set()
    assert _reset_sources(
        tmp_path / "ambiguous",
        "always_ff @(posedge clk or negedge rst_n) begin "
        "if (!rst_n && clk) q <= 0; else q <= d; end") == set()
