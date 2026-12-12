"""P214.4 — literal/constant and replication endpoints + compiler plans."""
from __future__ import annotations

from sv_query.trace.core.builder.passes.cutover_contract import is_target_edge
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.graph.endpoints import LiteralRef, RepeatRef
from sv_query.trace.core.graph.models import EdgeKind, SignalGraph
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(src: str) -> SignalGraph:
    return UnifiedTracer(sources={"t.sv": src},
                         log_level="ERROR").build_graph(use_cache=False)


def _driver(graph: SignalGraph, dst: str):
    for src, other in graph.edges():
        if other != dst:
            continue
        for edge in graph.get_edges(src, other):
            if edge.kind == EdgeKind.DRIVER:
                return edge
    raise AssertionError(f"missing driver to {dst}")


def test_literal_endpoint_and_plan():
    graph = _build("""
module top(output [7:0] l);
  assign l = 8'hA5;
endmodule""")
    edge = _driver(graph, "top.l")
    assert edge.src_end == LiteralRef("8'd165")
    plan = compile_edge(graph, edge)
    assert plan is not None and len(plan) == 8
    assert [m.dst for m in plan] == [f"top.l[{i}]" for i in range(8)]
    assert [m.src for m in plan] == [
        "1'b1", "1'b0", "1'b1", "1'b0", "1'b0", "1'b1", "1'b0", "1'b1"]
    assert all(m.literal for m in plan)


def test_replication_endpoint_and_plan():
    graph = _build("""
module top(input [3:0] a, output [7:0] r);
  assign r = {2{a}};
endmodule""")
    edge = _driver(graph, "top.r")
    assert edge.src_end == RepeatRef("top.a", 3, 0, 2)
    plan = compile_edge(graph, edge)
    assert plan is not None and len(plan) == 8
    assert [m.src for m in plan] == [
        "top.a[0]", "top.a[1]", "top.a[2]", "top.a[3]",
        "top.a[0]", "top.a[1]", "top.a[2]", "top.a[3]"]
    assert all(m.replication for m in plan)


def test_literal_and_replication_stay_non_target():
    graph = _build("""
module top(input [3:0] a, output [7:0] l, output [7:0] r);
  assign l = 8'hA5;
  assign r = {2{a}};
endmodule""")
    assert not is_target_edge(graph, _driver(graph, "top.l"))
    assert not is_target_edge(graph, _driver(graph, "top.r"))


def test_ranged_replication_endpoint_and_plan():
    graph = _build("""
module top(input [3:0] a, output [7:0] r);
  assign r = {2{a[3:0]}};
endmodule""")
    edge = _driver(graph, "top.r")
    assert edge.src_end == RepeatRef("top.a", 3, 0, 2)
    plan = compile_edge(graph, edge)
    assert plan is not None and len(plan) == 8
    assert [m.src for m in plan] == [
        "top.a[0]", "top.a[1]", "top.a[2]", "top.a[3]",
        "top.a[0]", "top.a[1]", "top.a[2]", "top.a[3]"]
