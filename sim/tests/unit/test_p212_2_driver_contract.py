"""P212.2 — ResolvedDriver serialization contract."""
from __future__ import annotations

from sv_query.trace.core.graph.models import EdgeKind, SignalGraph, TraceEdge
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
    get_resolved_driver,
)


def _driver() -> ResolvedDriver:
    ref = DriverRef(
        id="top.a[7:4]", base_id="top.a", width=(3, 0), signed=False,
        select=("range", 7, 4),
    )
    return ResolvedDriver(dst="top.y", refs=(ref,), condition="en",
                          source_text="a[7:4]", direct_copy=True)


def test_driver_attaches_and_roundtrips_on_edge():
    edge = TraceEdge(src="top.a[7:4]", dst="top.y", kind=EdgeKind.DRIVER)
    attach_resolved_driver(edge, _driver())
    got = get_resolved_driver(edge)
    assert got is not None
    assert got.dst == "top.y"
    assert got.refs[0].base_id == "top.a"
    assert got.refs[0].width == (3, 0)
    assert got.refs[0].select == ("range", 7, 4)
    assert got.direct_copy is True


def test_driver_survives_snapshot_roundtrip():
    graph = SignalGraph()
    edge = TraceEdge(src="top.a[7:4]", dst="top.y", kind=EdgeKind.DRIVER)
    attach_resolved_driver(edge, _driver())
    graph.add_trace_edge(edge)
    hydrated = SignalGraph.from_dict(graph.to_dict())
    got = get_resolved_driver(hydrated.get_edge("top.a[7:4]", "top.y"))
    assert got is not None
    assert got.refs[0].id == "top.a[7:4]"


def test_select_info_is_optional_json_safe():
    ref = DriverRef.from_dict({"id": "top.mem[i]", "base_id": "top.mem",
                               "array_element": True, "dynamic": True,
                               "select": ["dynamic", None, None]})
    assert ref.array_element is True
    assert ref.dynamic is True
    assert ref.select[0] == "dynamic"


def test_real_assign_edge_carries_driver_when_enabled(monkeypatch):
    from sv_query.trace.unified_tracer import UnifiedTracer

    monkeypatch.setenv("SVQ_TYPED_DRIVER", "1")
    tracer = UnifiedTracer(sources={"t.sv": """
module top(input logic [3:0] a, output logic [7:0] y);
  assign y = a;
endmodule
"""}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    edge = graph.get_edge("top.a", "top.y")
    driver = get_resolved_driver(edge)
    assert driver is not None
    assert driver.refs[0].id == "top.a"
    assert driver.refs[0].width == (3, 0)
    assert driver.direct_copy is True
