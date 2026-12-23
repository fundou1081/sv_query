"""P215.3.2c — class 2: whole-BUS truncation and fill policies are typed."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.endpoint_compiler import (
    BitMapping,
    compile_edge,
)
from sv_query.trace.core.graph.endpoints import Precision
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.unified_tracer import UnifiedTracer


def _applicable(graph, edge) -> bool:
    return bool(compile_edge(graph, edge))


def _tracer(monkeypatch, src: str, *, legacy: bool = False) -> UnifiedTracer:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_typed_applicability",
                            lambda graph: 0)
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")


def _build(monkeypatch, src: str, *, legacy: bool = False):
    return _tracer(monkeypatch, src, legacy=legacy).build_graph(use_cache=False)


def _bus_edge(graph, src: str, dst: str):
    for edge in graph.get_edges(src, dst):
        if edge.kind == EdgeKind.DRIVER:
            return edge
    raise AssertionError(f"missing driver {src} -> {dst}")


def _bit_edges(graph) -> set[tuple[str, str]]:
    return {
        (src, dst)
        for src, dst in graph.edges()
        for edge in graph.get_edges(src, dst)
        if edge.kind == EdgeKind.DRIVER
        and edge.dst_end is not None
        and (edge.extra or {}).get("typed_applicability_parent") is not None
    }


def _fanin_ids(monkeypatch, src: str, signal: str) -> list[str]:
    tracer = _tracer(monkeypatch, src)
    tracer.build_graph(use_cache=False)
    return sorted(str(getattr(node, "id", node)) for node in tracer.trace_fanin(signal))


TRUNC = """module top();
  logic [7:0] a;
  logic [3:0] b;
  assign b = a;
endmodule"""


def test_whole_bus_truncation_is_target(monkeypatch):
    """Truncation has no fill: 8-bit source drives the low 4 bits."""
    graph = _build(monkeypatch, TRUNC)
    edge = _bus_edge(graph, "top.a", "top.b")
    assert edge.precision is Precision.BUS
    assert _applicable(graph, edge)
    assert graph.get_node("top.b").width == (3, 0)
    assert _bit_edges(graph) == {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
    assert _fanin_ids(monkeypatch, TRUNC, "top.b[0]") == ["top.a[0]"]
    assert _fanin_ids(monkeypatch, TRUNC, "top.b") == ["top.a"]
    assert _fanin_ids(monkeypatch, TRUNC, "top.b[4]") == []


ZERO = """module top();
  logic [3:0] a;
  logic [7:0] b;
  assign b = a;
endmodule"""


def test_whole_bus_zero_extension_is_target(monkeypatch):
    """Unsigned widening: identity on a[0:3], explicit zero fill on b[4:7]."""
    graph = _build(monkeypatch, ZERO)
    edge = _bus_edge(graph, "top.a", "top.b")
    assert _applicable(graph, edge)
    identity = {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
    zeros = {("1'b0", f"top.b[{i}]") for i in range(4, 8)}
    assert _bit_edges(graph) == identity | zeros
    assert _fanin_ids(monkeypatch, ZERO, "top.b[4]") == ["1'b0"]
    assert _fanin_ids(monkeypatch, ZERO, "top.b[2]") == ["top.a[2]"]
    assert _fanin_ids(monkeypatch, ZERO, "top.b") == ["top.a"]


SIGNED = """module top();
  logic signed [3:0] a;
  logic signed [7:0] b;
  assign b = a;
endmodule"""


def test_whole_bus_signed_extension_is_target(monkeypatch):
    """Signed widening fills with the source sign bit, never with 1'b0."""
    graph = _build(monkeypatch, SIGNED)
    edge = _bus_edge(graph, "top.a", "top.b")
    assert _applicable(graph, edge)
    identity = {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
    fills = {("top.a[3]", f"top.b[{i}]") for i in range(4, 8)}
    assert _bit_edges(graph) == identity | fills
    assert ("1'b0", "top.b[4]") not in _bit_edges(graph)
    assert _fanin_ids(monkeypatch, SIGNED, "top.b[7]") == ["top.a[3]"]
    assert _fanin_ids(monkeypatch, SIGNED, "top.b") == ["top.a"]


def test_whole_policy_legacy_has_no_bit_edges(monkeypatch):
    """Non-tautology: the legacy producer emitted only the coarse BUS edge."""
    for src in (TRUNC, ZERO, SIGNED):
        graph = _build(monkeypatch, src, legacy=True)
        assert _bit_edges(graph) == set()
        assert _applicable(graph, _bus_edge(graph, "top.a", "top.b"))


def test_whole_extension_ports_and_always_are_typed_under_option_a(monkeypatch):
    """P215.3.2f: a compilable port/always extension is typed by its plan."""
    source = """module top(input logic [3:0] a, output logic [7:0] y);
  assign y = a;
endmodule"""
    graph = _build(monkeypatch, source)
    assert _applicable(graph, _bus_edge(graph, "top.a", "top.y"))
    assert _bit_edges(graph) == (
        {(f"top.a[{i}]", f"top.y[{i}]") for i in range(4)}
        | {("1'b0", f"top.y[{i}]") for i in range(4, 8)})

    source = """module top();
  logic [3:0] a;
  logic [7:0] b;
  always_comb b = a;
endmodule"""
    graph = _build(monkeypatch, source)
    assert _applicable(graph, _bus_edge(graph, "top.a", "top.b"))
    assert _bit_edges(graph) == (
        {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
        | {("1'b0", f"top.b[{i}]") for i in range(4, 8)})


RANGE_ZERO = """module top();
  logic [3:0] a;
  logic [7:0] b;
  assign b[7:0] = a;
endmodule"""


def test_truncation_plan_has_no_fill():
    """A truncating plan is identity-only; the compiler owns the fill policy."""
    plan = [BitMapping(src="top.a[0]", dst="top.b[0]")]
    assert not any(m.fill for m in plan)


MIXED = """module top();
  logic [3:0] u4;
  logic signed [3:0] s4;
  logic signed [7:0] su8;
  logic [7:0] us8;
  assign su8 = u4;
  assign us8 = s4;
endmodule"""


def test_extension_fill_follows_source_signedness(monkeypatch):
    """Unsigned source zero-fills even into signed LHS; signed sign-fills."""
    graph = _build(monkeypatch, MIXED)
    assert _applicable(graph, _bus_edge(graph, "top.u4", "top.su8"))
    assert _applicable(graph, _bus_edge(graph, "top.s4", "top.us8"))
    actual = _bit_edges(graph)
    zero = {(f"top.u4[{i}]", f"top.su8[{i}]") for i in range(4)}
    zero |= {("1'b0", f"top.su8[{i}]") for i in range(4, 8)}
    sign = {(f"top.s4[{i}]", f"top.us8[{i}]") for i in range(4)}
    sign |= {("top.s4[3]", f"top.us8[{i}]") for i in range(4, 8)}
    assert actual == zero | sign
    assert _fanin_ids(monkeypatch, MIXED, "top.su8[2]") == ["top.u4[2]"]
    assert _fanin_ids(monkeypatch, MIXED, "top.su8") == ["top.u4"]
    assert _fanin_ids(monkeypatch, MIXED, "top.us8") == ["top.s4"]


SCALAR_EXT = """module top();
  logic a;
  logic [7:0] b;
  assign b = a;
endmodule"""


def test_scalar_whole_extension_graph_mapping(monkeypatch):
    """A 1-bit whole source extends to b[0] plus 7 fills (graph is exact)."""
    graph = _build(monkeypatch, SCALAR_EXT)
    assert _applicable(graph, _bus_edge(graph, "top.a", "top.b"))
    expected = {("top.a", "top.b[0]")}
    expected |= {("1'b0", f"top.b[{i}]") for i in range(1, 8)}
    assert _bit_edges(graph) == expected


NONZERO_LSB = """module top();
  logic [3:0] c;
  logic [15:8] d;
  assign d = c;
endmodule"""


def test_nonzero_lsb_whole_extension_graph_mapping(monkeypatch):
    """Nonzero-LSB destination fills against relative, not absolute, d bits."""
    graph = _build(monkeypatch, NONZERO_LSB)
    assert _applicable(graph, _bus_edge(graph, "top.c", "top.d"))
    identity = {(f"top.c[{i}]", f"top.d[{i + 8}]") for i in range(4)}
    zeros = {("1'b0", f"top.d[{i}]") for i in range(12, 16)}
    assert _bit_edges(graph) == identity | zeros


def test_explicit_range_extension_policy_is_unchanged(monkeypatch):
    """P214.3.1 range-destination zero extension keeps its exact plan."""
    graph = _build(monkeypatch, RANGE_ZERO)
    edge = _bus_edge(graph, "top.a", "top.b[7:0]")
    assert edge.precision is Precision.BIT
    assert _applicable(graph, edge)
    expected = {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
    expected |= {("1'b0", f"top.b[{i}]") for i in range(4, 8)}
    assert _bit_edges(graph) == expected


SLICE_EXT = """module top();
  logic [7:0] a;
  logic [7:0] b;
  assign b = a[3:0];
endmodule"""


def test_explicit_slice_extension_is_typed_under_option_a(monkeypatch):
    """Option A types a compilable slice source: 4 identity + 4 zero fills."""
    graph = _build(monkeypatch, SLICE_EXT)
    edge = _bus_edge(graph, "top.a[3:0]", "top.b")
    assert _applicable(graph, edge)
    assert _bit_edges(graph) == (
        {(f"top.a[{i}]", f"top.b[{i}]") for i in range(4)}
        | {("1'b0", f"top.b[{i}]") for i in range(4, 8)})
