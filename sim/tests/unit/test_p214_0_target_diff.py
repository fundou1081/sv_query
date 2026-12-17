"""P214.0 — semantic applicability authority (P215.3.2f rewrite).

The old ``target_diff``/``is_target_edge`` class-shape harness was deleted with
the whitelist.  These rows now assert the single authority: a DRIVER edge is
typed exactly when the endpoint compiler yields a non-empty plan.
"""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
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


def _applicable(graph, edge) -> bool:
    return bool(compile_edge(graph, edge))


def _build(monkeypatch, src: str, *, legacy: bool = False) -> SignalGraph:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_typed_applicability",
                            lambda graph: 0)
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


def _bit_edges(graph: SignalGraph) -> set[tuple[str, str]]:
    return {(s, d) for s, d in graph.edges()
            for e in graph.get_edges(s, d)
            if e.kind == EdgeKind.DRIVER and "[" in d}


def test_applicable_edges_cover_direct_copies(monkeypatch):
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
endmodule""")
    assert _applicable(graph, _edge(graph, "top.iy"))
    assert _applicable(graph, _edge(graph, "top.iq[2]"))
    assert ("top.ia[1]", "top.iq[2]") in _bit_edges(graph)


def test_compile_edge_does_not_mutate_graph(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y);
  assign y = a;
endmodule""")
    before = (graph.number_of_nodes(), graph.number_of_edges())
    compile_edge(graph, _edge(graph, "top.y"))
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


def test_extension_and_literal_are_applicable_under_option_a(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y, output [7:0] e, output [7:0] l);
  assign y = a;
  assign e = a;
  assign l = 8'hA5;
endmodule""")
    assert _applicable(graph, _edge(graph, "top.e"))
    assert _applicable(graph, _edge(graph, "top.l"))


def test_ascending_range_is_applicable_lsb_first(monkeypatch):
    graph = _build(monkeypatch, """
module top(input [0:3] a, output [0:3] y);
  assign y = a;
endmodule""")
    assert _applicable(graph, _edge(graph, "top.y"))
    assert _bit_edges(graph) == {(f"top.a[{i}]", f"top.y[{i}]")
                                 for i in range(4)}


def test_compile_edge_plan_covers_all_destination_bits():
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
    plan = compile_edge(graph, edge)
    assert plan is not None and len(plan) == 4
    assert [m.dst for m in plan] == [f"top.y[{i}]" for i in range(4)]


def test_typed_producer_owns_applicable_direct_bits(monkeypatch):
    src = """
module top(input [3:0] a, output [3:0] y);
  logic [3:0] ia, iy;
  logic [3:0] iq;
  assign ia = a;
  assign iy = ia;
  assign iq[2] = ia[1];
  assign y = iy;
endmodule"""
    typed = _build(monkeypatch, src)
    assert {("top.ia[1]", "top.iq[2]")} <= _bit_edges(typed)
    assert {(f"top.ia[{i}]", f"top.iy[{i}]") for i in range(4)} <= _bit_edges(typed)
