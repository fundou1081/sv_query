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
    assert len(graph.get_edges("top.a", "top.q")) == 6


def test_a25_except_gate_scope():
    sys.path.insert(0, str(ROOT / "tools"))
    import check_core_except as tool

    assert len(tool.CORE_FILES) >= 29
    assert "src/sv_query/trace/core/query/session_ops.py" in tool.CORE_FILES
    assert "src/sv_query/trace/core/query/verification.py" in tool.CORE_FILES
    assert "src/sv_query/trace/core/graph/dataflow.py" in tool.CORE_FILES
    assert tool.scan(ROOT) == []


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
