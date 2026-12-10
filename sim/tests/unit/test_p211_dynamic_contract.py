"""P211.4b — dynamic element-edge provenance contract."""
from __future__ import annotations

from sv_query.cli.core.semantic.trace_common import has_dynamic_index
from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.marking import mark_dynamic_provenance
from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge, TraceNode


def _graph():
    graph = SignalGraph()
    nodes = [
        TraceNode(id="top.mem", name="mem", module="top",
                  kind=NodeKind.SIGNAL, width=(7, 0), extra={"is_array": True}),
        TraceNode(id="top.mem[i]", name="mem[i]", module="top",
                  kind=NodeKind.SIGNAL, width=(7, 0), parent="top.mem"),
        TraceNode(id="top.i", name="i", module="top", kind=NodeKind.SIGNAL, width=(1, 0)),
        TraceNode(id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(7, 0)),
    ]
    for node in nodes:
        graph.add_node(node.id)
        graph._node_data[node.id] = node
    graph.add_trace_edge(TraceEdge(
        src="top.mem[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="mem[i]"))
    return graph


def test_dynamic_element_edge_taints_base_and_dst():
    graph = _graph()
    mark_dynamic_provenance(GraphBuildContext(graph=graph))
    assert graph.get_node("top.mem[i]").extra.get("dynamic") is True
    assert graph.get_node("top.mem").extra.get("dynamic") is True
    assert graph.get_node("top.y").extra.get("dynamic") is True


def test_has_dynamic_index_sees_dynamic_neighbor():
    graph = _graph()
    mark_dynamic_provenance(GraphBuildContext(graph=graph))
    assert has_dynamic_index(graph, "top.mem", incoming=False) is True


def test_dynamic_element_fanout_is_transparent():
    from sv_query.trace.core.query.signal import SignalTracer

    graph = _graph()
    edge = TraceEdge(src="top.mem", dst="top.mem[i]", kind=EdgeKind.BIT_SELECT)
    graph.add_trace_edge(edge)
    mark_dynamic_provenance(GraphBuildContext(graph=graph))
    loads = SignalTracer(graph).trace_fanout("top.mem", depth=1)
    assert [n.id for n in loads] == ["top.y"]
