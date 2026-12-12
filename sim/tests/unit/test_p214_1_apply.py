"""P214.1 — apply endpoint compiler plans to bit nodes/edges (target path)."""
from __future__ import annotations

from sv_query.trace.core.builder.passes.cutover_contract import (
    apply_target_edges,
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


def _typed_graph(*, dst_width: int = 4) -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.a", name="a", module="top", kind=NodeKind.SIGNAL,
        width=(3, 0)))
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
        width=(dst_width - 1, 0)))
    edge = TraceEdge(
        src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
        assign_type="continuous", condition="en",
        condition_chain=["en"], precision=Precision.BIT,
        src_end=RangeRef("top.a", 3, 0), dst_end=SignalRef("top.y"))
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                        signed=False),)))
    graph.add_trace_edge(edge)
    return graph


def test_apply_creates_bit_nodes_and_edges():
    graph = _typed_graph()
    before_nodes = graph.number_of_nodes()
    added = apply_target_edges(graph)
    assert added == 4
    assert graph.number_of_nodes() == before_nodes + 8
    assert graph.get_node("top.a[0]").parent == "top.a"
    assert graph.get_node("top.y[3]").parent_bit_start == 3
    assert target_diff(graph).ok


def test_apply_preserves_condition_and_assign_type():
    graph = _typed_graph()
    apply_target_edges(graph)
    edge = graph.get_edge("top.a[2]", "top.y[2]")
    assert edge.condition == "en"
    assert list(edge.condition_chain) == ["en"]
    assert edge.assign_type == "continuous"


def test_apply_is_idempotent():
    graph = _typed_graph()
    assert apply_target_edges(graph) == 4
    assert apply_target_edges(graph) == 0
    assert target_diff(graph).ok


def test_apply_skips_extension_and_literal():
    extension = _typed_graph(dst_width=8)
    assert not is_target_edge(extension, extension.get_edge("top.a", "top.y"))
    assert apply_target_edges(extension) == 0

    literal = SignalGraph()
    literal.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(7, 0)))
    literal.add_trace_edge(TraceEdge(
        src="8'd1", dst="top.y", kind=EdgeKind.DRIVER,
        assign_type="continuous"))
    assert apply_target_edges(literal) == 0


def test_legacy_oracle_env_disables_apply(monkeypatch):
    graph = _typed_graph()
    monkeypatch.setenv("SVQ_P214_LEGACY_ORACLE", "1")
    assert apply_target_edges(graph) == 0
    monkeypatch.delenv("SVQ_P214_LEGACY_ORACLE", raising=False)
    assert apply_target_edges(graph) == 4
