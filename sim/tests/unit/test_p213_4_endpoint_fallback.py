"""P213.4.1 — typed-endpoint bit fallback for fanin/fanout."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from sv_query.cli.core.semantic.trace import _query_trace_items
from sv_query.trace.core.graph.endpoints import BitRef, Precision, RangeRef, SignalRef
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.core.query.endpoint_fallback import EndpointFallback
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)
from sv_query.trace.core.snapshot_manager import SnapshotManager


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
    graph = _graph()
    # Synthetic bit node without a parent: no legacy parent-bus fallback.
    graph.get_node("top.a[0]").parent = None
    tracer = SignalTracer(graph)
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


def test_legacy_direct_load_takes_precedence_over_typed():
    graph = _graph()
    graph.add_trace_node(TraceNode(
        id="top.z[0]", name="z[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.a[0]", dst="top.z[0]", kind=EdgeKind.DRIVER))
    tracer = SignalTracer(graph)
    loads = tracer.trace_fanout("top.a[0]", depth=1)
    assert [n.id for n in loads] == ["top.z[0]"]
    assert tracer.last_endpoint_fallback is None


def test_legacy_clock_filter_still_applies():
    graph = _graph(typed=False)
    graph.get_node("top.a[0]").parent = None
    graph.add_trace_node(TraceNode(
        id="top.w[0]", name="w[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.a[0]", dst="top.w[0]", kind=EdgeKind.CLOCK))
    tracer = SignalTracer(graph)
    assert tracer.trace_fanout("top.a[0]", depth=1) == []
    assert tracer.last_endpoint_fallback is not None
    loads = tracer.trace_fanout("top.a[0]", depth=1, include_clock=True)
    assert [n.id for n in loads] == ["top.w[0]"]


def test_typed_fanin_respects_module_scope():
    graph = _graph(typed=False)
    graph.add_trace_node(TraceNode(
        id="other.a", name="a", module="other", kind=NodeKind.SIGNAL,
        width=(3, 0)))
    graph.add_trace_node(TraceNode(
        id="other.a[0]", name="a[0]", module="other", kind=NodeKind.SIGNAL,
        width=(0, 0), parent="other.a"))
    edge = TraceEdge(
        src="other.a", dst="top.y", kind=EdgeKind.DRIVER,
        precision=Precision.BIT,
        src_end=RangeRef("other.a", 3, 0),
        dst_end=SignalRef("top.y"))
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="other.a", base_id="other.a", width=(3, 0),
                        signed=False),)))
    graph.add_trace_edge(edge)
    tracer = SignalTracer(graph)
    assert tracer.trace_fanin("top.y[0]", module="top", depth=1,
                              allow_cross_module=False) == []
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.reason == "no_bit_driver"


def test_typed_fanout_respects_scope_prefix_boundary():
    graph = _graph(typed=False)
    graph.get_node("top.a[0]").parent = None
    graph.add_trace_node(TraceNode(
        id="topfoo.y", name="y", module="topfoo", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.a[0]", dst="topfoo.y", kind=EdgeKind.DRIVER,
        precision=Precision.BIT, src_end=BitRef("top.a", 0),
        dst_end=SignalRef("topfoo.y")))
    tracer = SignalTracer(graph)
    assert tracer.trace_fanout("top.a[0]", module="top", depth=1,
                               allow_cross_module=False) == []
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.reason == "no_bit_driver"


def test_typed_fanin_respects_scope_prefix_boundary():
    graph = _graph(typed=False)
    graph.add_trace_node(TraceNode(
        id="topfoo.a", name="a", module="topfoo", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="topfoo.a", dst="top.y[0]", kind=EdgeKind.DRIVER,
        precision=Precision.BIT, src_end=SignalRef("topfoo.a"),
        dst_end=BitRef("top.y", 0)))
    tracer = SignalTracer(graph)
    assert tracer.trace_fanin("top.y[0]", module="top", depth=1,
                              allow_cross_module=False) == []
    assert tracer.last_endpoint_fallback is not None
    assert tracer.last_endpoint_fallback.reason == "no_bit_driver"


def test_whole_bus_query_has_no_fallback_metadata():
    tracer = SignalTracer(_graph(typed=False))
    tracer.trace_fanin("top.y")
    assert tracer.last_endpoint_fallback is None


class _FakeTracer:
    def __init__(self, fallback):
        self.last_endpoint_fallback = fallback
        self.node = TraceNode(id="top.a[0]", name="a[0]", module="top",
                              kind=NodeKind.SIGNAL, width=(0, 0))

    def trace_fanin(self, *_args, **_kwargs):
        return [self.node]


def test_cli_trace_items_surface_endpoint_fallback():
    fallback = EndpointFallback("bit", "typed_endpoint", ())
    items, meta = _query_trace_items(
        _FakeTracer(fallback), "fanin", "top.y[0]", 1, False, False, False)
    assert [item["id"] for item in items] == ["top.a[0]"]
    assert meta == {"precision": "bit", "reason": "typed_endpoint"}


def test_cli_trace_items_no_fallback_meta():
    _, meta = _query_trace_items(
        _FakeTracer(None), "fanin", "top.y[0]", 1, False, False, False)
    assert meta is None


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_cli_end_to_end_endpoint_fallback(tmp_path):
    snaps = tmp_path / "snaps"
    data = _graph().to_dict()
    data["module_graph"] = {"module_ports": {}, "instances": {}}
    SnapshotManager(str(snaps)).save("p2134", data, files=["t.sv"])
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps)}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", "top.y[0]",
         "--from-snapshot", "p2134", "--depth", "1", "--json"],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, text=True,
        timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    row = json.loads(proc.stdout)["result"]["signals"][0]
    assert row["endpoint_fallback"] == {
        "precision": "bit", "reason": "typed_endpoint"}


def test_cli_end_to_end_bus_fallback_metadata(tmp_path):
    snaps = tmp_path / "snaps"
    data = _graph(typed=False).to_dict()
    data["module_graph"] = {"module_ports": {}, "instances": {}}
    SnapshotManager(str(snaps)).save("p2134b", data, files=["t.sv"])
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps)}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", "top.y[0]",
         "--from-snapshot", "p2134b", "--depth", "1", "--json"],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, text=True,
        timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    row = json.loads(proc.stdout)["result"]["signals"][0]
    assert row["endpoint_fallback"] == {
        "precision": "bus_fallback", "reason": "no_bit_driver"}
