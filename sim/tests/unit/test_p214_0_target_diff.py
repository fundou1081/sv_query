"""P214.0 — target-path contract and read-only legacy/typed diff."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes import bit_expansion
from sv_query.trace.core.builder.passes.cutover_contract import (
    is_target_edge,
    target_diff,
)
from sv_query.trace.core.graph.endpoints import Precision, RangeRef, SignalRef
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src: str, *, legacy: bool = False) -> SignalGraph:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_target_edges", lambda graph: 0)
        monkeypatch.setattr(bit_expansion, "is_target_edge",
                            lambda graph, edge: False)
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    return tracer.build_graph(use_cache=False)


def _edge(graph: SignalGraph, dst: str):
    for src, other in graph.edges():
        if other != dst:
            continue
        for edge in graph.get_edges(src, other):
            if edge.kind == EdgeKind.DRIVER:
                return edge
    raise AssertionError(f"missing driver edge to {dst}")


def test_target_diff_zero_for_direct_copies(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y, output [7:0] r, output [3:0] q);
  logic [3:0] ia, iy, iq;
  logic [7:0] ir;
  assign ia = a;
  assign iy = ia;
  assign ir[7:4] = ia;
  assign iq[2] = ia[1];
  assign y = iy;
  assign r = ir;
  assign q = iq;
endmodule""", legacy=True)
    diff = target_diff(graph)
    # P215.3.2b: the internal direct equal-width BUS copy (iy = ia) is now
    # class 1 target in addition to the two explicit BIT edges.
    assert diff.target_edges == 3
    assert diff.ok, diff


def test_diff_harness_does_not_mutate_graph(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y);
  assign y = a;
endmodule""")
    before = (graph.number_of_nodes(), graph.number_of_edges())
    target_diff(graph)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


def test_extension_and_literal_are_not_target_path(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y, output [7:0] e, output [7:0] l);
  assign y = a;
  assign e = a;
  assign l = 8'hA5;
endmodule""", legacy=True)
    assert not is_target_edge(graph, _edge(graph, "top.e"))
    assert not is_target_edge(graph, _edge(graph, "top.l"))


def test_ascending_range_is_not_target_path(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [0:3] a, output [0:3] y);
  assign y = a;
endmodule""", legacy=True)
    edge = _edge(graph, "top.y")
    assert not is_target_edge(graph, edge)
    assert target_diff(graph).target_edges == 0


def test_missing_legacy_bits_are_reported():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.a", name="a", module="top", kind=NodeKind.SIGNAL, width=(3, 0)))
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(3, 0)))
    edge = TraceEdge(
        src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
        assign_type="continuous", precision=Precision.BIT,
        src_end=RangeRef("top.a", 3, 0), dst_end=SignalRef("top.y"))
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                        signed=False),)))
    graph.add_trace_edge(edge)

    diff = target_diff(graph)
    assert diff.target_edges == 1
    assert len(diff.missing_legacy) == 4
    assert diff.missing_plan == ()


def test_typed_cutover_matches_legacy_target_bits(monkeypatch):
    src = """
module top(input [3:0] a, output [3:0] y);
  logic [3:0] ia, iy;
  logic [3:0] iq;
  assign ia = a;
  assign iy = ia;
  assign iq[2] = ia[1];
  assign y = iy;
endmodule"""
    legacy = _build(monkeypatch, src, legacy=True)
    typed = _build(monkeypatch, src)
    assert target_diff(legacy).ok
    # Compare only typed-produced target bit edges; whole-bus/port remain legacy.
    def bit_edges(graph):
        return {(s, d) for s, d in graph.edges()
                if "[" in d and graph.get_edge(s, d) is not None
                and graph.get_edge(s, d).kind == EdgeKind.DRIVER}
    assert bit_edges(typed) == bit_edges(legacy)
