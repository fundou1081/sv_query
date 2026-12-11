"""P212.3 — BitLayoutPass consumes ResolvedDriver, not expression strings."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.typed_bit_layout import layout_resolved_edges
from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge, TraceNode
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)


def _graph(dst_width=(7, 0)):
    graph = SignalGraph()
    for node in (
        TraceNode(id="top.a", name="a", module="top", kind=NodeKind.SIGNAL,
                  width=(3, 0), is_signed=True),
        TraceNode(id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
                  width=dst_width),
    ):
        graph.add_trace_node(node)
    return graph


def _attach(graph, driver):
    edge = TraceEdge(src="top.a", dst="top.y", kind=EdgeKind.DRIVER)
    attach_resolved_driver(edge, driver)
    graph.add_trace_edge(edge)


def _preds(graph, node):
    return {s for s in graph.predecessors(node)
            if graph.get_edge(s, node).kind == EdgeKind.DRIVER}


def test_direct_copy_extends_signed():
    graph = _graph()
    _attach(graph, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                        signed=True),)))
    layout_resolved_edges(GraphBuildContext(graph=graph))
    assert "top.a[0]" in _preds(graph, "top.y[0]")
    assert "top.a[3]" in _preds(graph, "top.y[5]")
    assert "top.a[3]" in _preds(graph, "top.y[7]")


def test_constant_literal_bits():
    graph = _graph((3, 0))
    _attach(graph, ResolvedDriver(
        dst="top.y", direct_copy=True, constants=("4'b1010",)))
    layout_resolved_edges(GraphBuildContext(graph=graph))
    assert _preds(graph, "top.y[2]") == {"1'b0"}
    assert _preds(graph, "top.y[1]") == {"1'b1"}
    assert _preds(graph, "top.y[0]") == {"1'b0"}


def test_range_select_offsets():
    graph = _graph((1, 0))
    graph.add_trace_node(TraceNode(id="top.b", name="b", module="top",
                                   kind=NodeKind.SIGNAL, width=(7, 0)))
    edge = TraceEdge(src="top.b", dst="top.y", kind=EdgeKind.DRIVER)
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="top.b[5:4]", base_id="top.b", width=(1, 0),
                        select=("range", 5, 4)),)))
    graph.add_trace_edge(edge)
    layout_resolved_edges(GraphBuildContext(graph=graph))
    assert "top.b[4]" in _preds(graph, "top.y[0]")
    assert "top.b[5]" in _preds(graph, "top.y[1]")
