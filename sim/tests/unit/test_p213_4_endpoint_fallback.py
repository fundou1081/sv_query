"""P213.4.1 — typed-endpoint bit fallback for fanin/fanout."""
from __future__ import annotations

from sv_query.trace.core.graph.endpoints import Precision, RangeRef, SignalRef
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)


def _graph(*, typed: bool = True) -> SignalGraph:
    graph = SignalGraph()
    for node in (
        TraceNode(id="top.a", name="a", module="top", kind=NodeKind.SIGNAL,
                  width=(3, 0)),
        TraceNode(id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
                  width=(7, 0)),
        TraceNode(id="top.a[0]", name="a[0]", module="top",
                  kind=NodeKind.SIGNAL, width=(0, 0), parent="top.a"),
        TraceNode(id="top.y[0]", name="y[0]", module="top",
                  kind=NodeKind.SIGNAL, width=(0, 0), parent="top.y"),
    ):
        graph.add_trace_node(node)
    if typed:
        edge = TraceEdge(
            src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
            precision=Precision.BIT,
            src_end=RangeRef("top.a", 3, 0),
            dst_end=SignalRef("top.y"))
        attach_resolved_driver(edge, ResolvedDriver(
            dst="top.y", direct_copy=True,
            refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                            signed=False),)))
        graph.add_trace_edge(edge)
    return graph


def test_typed_fanin_fallback_returns_bit_source():
    tracer = SignalTracer(_graph())
    drivers = tracer.trace_fanin("top.y[0]", depth=1)
    assert [d.id for d in drivers] == ["top.a[0]"]
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.precision == "bit"
    assert tracer.last_endpoint_fallback.reason == "typed_endpoint"


def test_typed_fanout_fallback_returns_bit_load():
    tracer = SignalTracer(_graph())
    loads = tracer.trace_fanout("top.a[0]", depth=1)
    assert [n.id for n in loads] == ["top.y[0]"]
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.precision == "bit"


def test_no_endpoint_fallback_is_explicit_bus_fallback():
    tracer = SignalTracer(_graph(typed=False))
    assert tracer.trace_fanin("top.y[0]", depth=1) == []
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.precision == "bus_fallback"
    assert tracer.last_endpoint_fallback.reason == "no_bit_driver"


def test_whole_bus_query_has_no_fallback_metadata():
    tracer = SignalTracer(_graph(typed=False))
    tracer.trace_fanin("top.y")
    assert tracer.last_endpoint_fallback is None
