"""P213.2 — assign extractor dual-writes typed endpoints (flag-gated)."""
from __future__ import annotations

from sv_query.trace.core.graph.endpoints import BitRef, Precision, RangeRef, SignalRef
from sv_query.trace.core.graph.models import EdgeKind, SignalGraph
from sv_query.trace.unified_tracer import UnifiedTracer

SRC = """
module top(
  input logic [7:0] a, b,
  input logic [3:0] idx,
  input logic [7:0] q,
  output logic [7:0] y, z, w, k, d,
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
  assign k = 8'h00;
  assign {p, y[1:0]} = a[3:0];
  assign d = q[idx];
endmodule
"""


def _build(monkeypatch, *, typed: bool = True) -> SignalGraph:
    if typed:
        monkeypatch.setenv("SVQ_TYPED_DRIVER", "1")
    else:
        monkeypatch.delenv("SVQ_TYPED_DRIVER", raising=False)
    tracer = UnifiedTracer(sources={"t.sv": SRC}, log_level="ERROR")
    return tracer.build_graph(use_cache=False)


def _driver_edge(graph: SignalGraph, src: str, dst: str):
    edge = graph.get_edge(src, dst)
    assert edge is not None, f"missing edge {src} -> {dst}"
    assert edge.kind == EdgeKind.DRIVER
    return edge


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
    for edge in (binary, ternary):
        assert edge.src_end == SignalRef("top.a")
        assert edge.precision is Precision.COARSE


def test_unpacked_element_keeps_signal_ref_but_is_coarse(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.a[3:0]", "top.arr[2]")
    assert edge.dst_end == SignalRef("top.arr[2]")
    assert edge.precision is Precision.COARSE


def test_constant_rhs_stays_untyped(monkeypatch):
    graph = _build(monkeypatch)
    edges = [e for (src, dst) in graph.edges()
             for e in graph.get_edges(src, dst)
             if e.kind == EdgeKind.DRIVER and e.dst == "top.k"]
    assert len(edges) == 1
    edge = edges[0]
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_concat_lhs_stays_untyped(monkeypatch):
    graph = _build(monkeypatch)
    edge = graph.get_edge("top.a[3:0]", "top.{p, y[1:0]}")
    assert edge is not None
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_dynamic_rhs_stays_untyped(monkeypatch):
    edge = _driver_edge(_build(monkeypatch), "top.q", "top.d")
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_flag_off_keeps_endpoints_none(monkeypatch):
    edge = _driver_edge(_build(monkeypatch, typed=False), "top.a", "top.y")
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_endpoints_survive_snapshot_roundtrip(monkeypatch):
    graph = _build(monkeypatch)
    restored = SignalGraph.from_dict(graph.to_dict())
    bit_edge = _driver_edge(restored, "top.b[3]", "top.t[2]")
    assert bit_edge.src_end == BitRef("top.b", 3)
    assert bit_edge.dst_end == BitRef("top.t", 2)
    assert bit_edge.precision is Precision.BIT
    bus_edge = _driver_edge(restored, "top.a", "top.y")
    assert bus_edge.precision is Precision.BUS
