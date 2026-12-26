"""P213.2 — assign endpoints are now produced by EndpointBinder."""
from __future__ import annotations

from pathlib import Path

import pytest

from sv_query.trace.core.graph.endpoints import (
    BitRef,
    LiteralRef,
    Precision,
    RangeRef,
    RepeatRef,
    SignalRef,
)
from sv_query.trace.core.graph.models import EdgeKind, SignalGraph, TraceEdge
from sv_query.trace.core.semantic.driver_contract import DriverRef, get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SRC = """
module top(
  input logic [7:0] a, b,
  input logic [3:0] idx,
  input logic [7:0] q,
  output logic [7:0] y, z, w, k, d, ce, f0, f1, f2, g0, c0, p1,
  output logic [3:0] t,
  output logic [1:0] p
);
  logic [7:0] r;
  logic [3:0] arr [0:3];
  assign y = a;
  assign z = a + b;
  assign r[7:4] = a[3:0];
  assign t[2] = b[3];
  assign w = idx[1] ? a : b;
  assign arr[2] = a[3:0];
  assign arr[3] = b[3];
  assign k = 8'h00;
  assign ce = 1 + 2;
  assign f0 = {a[3:0], 4'b0000};
  assign f1 = {4'b0000, a[3:0]};
  assign f2 = {2{a[3:0]}};
  assign g0 = a inside {8'h01, 8'h02};
  assign c0 = 8'(a);
  assign p1 = a[3:0];
  assign {p, y[1:0]} = a[3:0];
  assign d = q[idx];
endmodule
"""


def _build(monkeypatch) -> SignalGraph:
    tracer = UnifiedTracer(sources={"t.sv": SRC}, log_level="ERROR")
    return tracer.build_graph(use_cache=False)


def _driver_edge(graph: SignalGraph, src: str, dst: str):
    edge = graph.get_edge(src, dst)
    assert edge is not None, f"missing edge {src} -> {dst}"
    assert edge.kind == EdgeKind.DRIVER
    return edge


def _driver_edges_to(graph: SignalGraph, dst: str) -> list:
    return [e for (src, other) in graph.edges()
            for e in graph.get_edges(src, other)
            if e.kind == EdgeKind.DRIVER and e.dst == dst]


def test_bus_assign_gets_bus_endpoints(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a", "top.y")
    assert edge.src_end == SignalRef("top.a")
    assert edge.dst_end == SignalRef("top.y")
    assert edge.precision is Precision.BUS


def test_bit_select_gets_bit_endpoints(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.b[3]", "top.t[2]")
    assert edge.src_end == BitRef("top.b", 3)
    assert edge.dst_end == BitRef("top.t", 2)
    assert edge.precision is Precision.BIT


def test_range_select_gets_range_endpoints(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a[3:0]", "top.r[7:4]")
    assert edge.src_end == RangeRef("top.a", 3, 0)
    assert edge.dst_end == RangeRef("top.r", 7, 4)
    assert edge.precision is Precision.BIT


def test_expression_edges_are_coarse(monkeypatch):
    graph = _build(monkeypatch)
    binary = _driver_edge(graph, "top.a", "top.z")
    ternary = _driver_edge(graph, "top.a", "top.w")
    assert binary.src_end == SignalRef("top.a")
    assert binary.dst_end == SignalRef("top.z")
    assert ternary.src_end == SignalRef("top.a")
    assert ternary.dst_end == SignalRef("top.w")
    for edge in (binary, ternary):
        assert edge.precision is Precision.COARSE
    assert get_resolved_driver(binary).direct_copy is False
    assert get_resolved_driver(ternary).direct_copy is False
    assert get_resolved_driver(_driver_edge(_build(monkeypatch), "top.a", "top.y")).direct_copy is True


def test_unpacked_element_keeps_signal_ref_but_is_coarse(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a[3:0]", "top.arr[2]")
    assert edge.src_end == RangeRef("top.a", 3, 0)
    assert edge.dst_end == SignalRef("top.arr[2]")
    assert edge.precision is Precision.COARSE


def test_unpacked_bit_element_keeps_bit_ref_but_is_coarse(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.b[3]", "top.arr[3]")
    assert edge.src_end == BitRef("top.b", 3)
    assert edge.dst_end == SignalRef("top.arr[3]")
    assert edge.precision is Precision.COARSE


def test_literal_rhs_gets_literal_endpoint(monkeypatch):
    graph = _build(monkeypatch)
    edges = [e for (src, dst) in graph.edges()
             for e in graph.get_edges(src, dst)
             if e.kind == EdgeKind.DRIVER and e.dst == "top.k"]
    assert len(edges) == 1
    edge = edges[0]
    assert edge.src_end == LiteralRef("8'd0")
    assert edge.dst_end == SignalRef("top.k")
    assert edge.precision is Precision.COARSE


def test_concat_lhs_stays_untyped(monkeypatch):
    # [P215.6 F6 re-pin, M1 typed concat] LHS concat materializes typed bit
    # edges instead of the pre-P215 aggregate `{p, y[1:0]}` node/edge.
    graph = _build(monkeypatch)
    assert graph.get_edge("top.a[3:0]", "top.{p, y[1:0]}") is None
    assert "top.{p, y[1:0]}" not in graph.nodes()
    pairs = {(s, d) for s, d in graph.edges()
             if d in ("top.p[0]", "top.p[1]", "top.y[0]", "top.y[1]")}
    assert {("top.a[2]", "top.p[0]"), ("top.a[3]", "top.p[1]"),
            ("top.a[0]", "top.y[0]"), ("top.a[1]", "top.y[1]")} <= pairs


def test_dynamic_rhs_stays_untyped(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.q", "top.d")
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_default_graph_gets_endpoints(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a", "top.y")
    assert edge.src_end == SignalRef("top.a")
    assert edge.dst_end == SignalRef("top.y")
    assert edge.precision is Precision.BUS


@pytest.mark.parametrize("dst", [
    "top.f0", "top.f1", "top.g0", "top.c0",
])
def test_non_direct_rhs_is_coarse_and_keeps_both_endpoints(monkeypatch, dst):
    expected_src = {
        "top.f0": RangeRef("top.a", 3, 0),
        "top.f1": RangeRef("top.a", 3, 0),
        "top.g0": SignalRef("top.a"),
        "top.c0": SignalRef("top.a"),
    }[dst]
    edges = _driver_edges_to(_build(monkeypatch), dst)
    assert edges, f"missing driver edge to {dst}"
    for edge in edges:
        if (edge.extra or {}).get("concat_materialized"):
            continue  # synthetic concat-literal child, not the coarse carrier
        assert edge.src_end == expected_src
        assert edge.dst_end == SignalRef(dst)
        assert edge.precision is Precision.COARSE


def test_ranged_replication_gets_repeat_endpoint(monkeypatch):
    edges = _driver_edges_to(_build(monkeypatch), "top.f2")
    assert len(edges) == 1
    assert edges[0].src_end == RepeatRef("top.a", 3, 0, 2)
    assert edges[0].dst_end == SignalRef("top.f2")
    assert edges[0].precision is Precision.COARSE


def test_constant_expression_stays_untyped(monkeypatch):
    edges = _driver_edges_to(_build(monkeypatch), "top.ce")
    assert len(edges) == 1
    assert edges[0].src_end is None
    assert edges[0].dst_end is None
    assert edges[0].precision is None


def test_dynamic_ref_never_gets_endpoints():
    from sv_query.trace.core.semantic.driver_contract import ResolvedDriver, attach_resolved_driver
    from sv_query.trace.core.semantic.endpoint_binder import EndpointBinder
    ref = DriverRef(id="top.q[idx]", base_id="top.q", dynamic=True,
                    select=("dynamic", None, None))
    edge = TraceEdge(src="top.q[idx]", dst="top.y", kind=EdgeKind.DRIVER)
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", dst_ref=DriverRef(id="top.y", base_id="top.y"),
        refs=(ref,), direct_copy=True))
    EndpointBinder().bind_edge(edge)
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_implicit_width_conversion_is_still_bit(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a[3:0]", "top.p1")
    assert edge.src_end == RangeRef("top.a", 3, 0)
    assert edge.dst_end == SignalRef("top.p1")
    assert edge.precision is Precision.BIT


def test_endpoints_survive_snapshot_roundtrip(monkeypatch):
    graph = _build(monkeypatch)
    restored = SignalGraph.from_dict(graph.to_dict())
    bit_edge = _driver_edge(restored, "top.b[3]", "top.t[2]")
    assert bit_edge.src_end == BitRef("top.b", 3)
    assert bit_edge.dst_end == BitRef("top.t", 2)
    assert bit_edge.precision is Precision.BIT
    bus_edge = _driver_edge(restored, "top.a", "top.y")
    assert bus_edge.precision is Precision.BUS


def test_flag_on_builds_type_alias_fixture(monkeypatch):
    fixture = PROJECT_ROOT / "sim/tests/pyslang_type_fixtures/type_taxonomy.sv"
    tracer = UnifiedTracer(files=[str(fixture)], log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    assert graph.number_of_nodes() > 0
