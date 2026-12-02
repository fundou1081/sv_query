"""P200-A23..A26 — semantic roles, edge identity, gate scope, config packaging."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_a23_no_clock_name_inference():
    from sv_query.trace.unified_tracer import UnifiedTracer
    src = """module top(input logic clk, input logic clock_data,
  output logic q);
  always_ff @(posedge clk) q <= clock_data;
endmodule
"""
    tracer = UnifiedTracer(sources={"top.sv": src})
    graph = tracer.build_graph()
    assert graph.get_node("top.clk").is_clock is True
    assert graph.get_node("top.clock_data").is_clock is False

    alias = """module top(input logic clk, input logic d, output logic q);
  logic clk_buf; assign clk_buf = clk;
  always_ff @(posedge clk_buf) q <= d; endmodule
"""
    at = UnifiedTracer(sources={"top.sv": alias})
    ag = at.build_graph()
    assert ag.get_node("top.clk").is_clock is True
    assert ag.get_node("top.clk_buf").is_clock is True


def test_a24_edge_identity_keeps_semantics():
    from sv_query.trace.core.graph.models import EdgeKind, SignalGraph, TraceEdge

    graph = SignalGraph()
    common = dict(src="top.a", dst="top.q", kind=EdgeKind.DRIVER,
                  expression="a")
    graph.add_trace_edge(TraceEdge(**common, bit_slice="[0]"))
    graph.add_trace_edge(TraceEdge(**common, bit_slice="[1]"))
    graph.add_trace_edge(TraceEdge(**common, clock_domain="clk_a"))
    graph.add_trace_edge(TraceEdge(**common, clock_domain="clk_b"))
    graph.add_trace_edge(TraceEdge(**common, condition_chain=["en"]))
    graph.add_trace_edge(TraceEdge(**common, condition_chain=["!en"]))
    from sv_query.trace.core.graph.models import SourceLocation

    graph.add_trace_edge(TraceEdge(**common, source_location=SourceLocation(
        file="a.sv", line_start=1, line_end=1)))
    graph.add_trace_edge(TraceEdge(**common, source_location=SourceLocation(
        file="a.sv", line_start=2, line_end=2)))
    assert len(graph.get_edges("top.a", "top.q")) == 8
    graph.add_trace_edge(TraceEdge(**common, bit_slice="[7]"))
    graph.add_trace_edge(TraceEdge(**common, bit_slice="[7]"))
    assert len(graph.get_edges("top.a", "top.q")) == 9


def test_a25_except_gate_scope(tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    import check_core_except as tool

    assert len(tool.CORE_FILES) >= 29
    assert "src/sv_query/trace/core/query/session_ops.py" in tool.CORE_FILES
    assert "src/sv_query/trace/core/query/verification.py" in tool.CORE_FILES
    assert "src/sv_query/trace/core/graph/dataflow.py" in tool.CORE_FILES
    assert tool.scan(ROOT) == []
    tuple_source = tmp_path / "tuple_except.py"
    tuple_source.write_text(
        "def f():\n    try:\n        return 1\n"
        "    except (Exception,):\n        return []\n")
    assert tool.scan_source(tuple_source)


def test_a26_config_packaged(tmp_path, monkeypatch):
    import sv_query
    from sv_query.trace.core.graph.analyzer import signal_classifier as sc

    packaged = Path(sv_query.__file__).parent / "config" / "signal_classify.yaml"
    assert packaged.is_file()
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert '"sv_query.config" = ["*.yaml"]' in pyproject

    sc.reset_config()
    monkeypatch.chdir(tmp_path)
    sc._auto_load_default_config()
    cfg = sc.get_config()
    assert cfg.source.startswith("yaml:")
    assert Path(cfg.source[5:]).resolve() == packaged.resolve()
    sc.reset_config()
