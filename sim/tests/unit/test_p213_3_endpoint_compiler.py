"""P213.3.1 — endpoint compiler shadow stage (direct BUS/BIT/Range)."""
from __future__ import annotations

import pytest

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.endpoint_compiler import (
    BitMapping,
    ShadowDiff,
    _parse_literal,
    compile_graph,
    missing_in_graph,
    shadow_diff,
)
from sv_query.trace.core.graph.endpoints import LiteralRef, Precision, RangeRef, RepeatRef, SignalRef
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
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src: str):
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    graph = tracer.build_graph()
    ctx = GraphBuildContext(graph=graph, adapter=tracer._adapter,
                            root=getattr(tracer._adapter, "_root", None))
    return graph, ctx


def _pairs(mappings):
    return {(m.src, m.dst) for m in mappings}


def _synthetic(*, precision=Precision.BIT, signed=False) -> SignalGraph:
    graph = SignalGraph()
    for node in (
        TraceNode(id="top.a", name="a", module="top", kind=NodeKind.SIGNAL,
                  width=(3, 0)),
        TraceNode(id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
                  width=(7, 0)),
    ):
        graph.add_trace_node(node)
    edge = TraceEdge(
        src="top.a", dst="top.y", kind=EdgeKind.DRIVER, precision=precision,
        src_end=RangeRef("top.a", 3, 0), dst_end=SignalRef("top.y"))
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.y", direct_copy=True,
        refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                        signed=signed),)))
    graph.add_trace_edge(edge)
    return graph


def test_bus_copy_maps_all_bits(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y);
  assign y = a;
endmodule""")
    mappings = compile_graph(graph)
    assert _pairs(mappings) == {(f"top.a[{i}]", f"top.y[{i}]") for i in range(4)}
    assert all(m.precision is Precision.BUS for m in mappings)


def test_lhs_range_maps_bitwise(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [3:0] a, output [7:0] y);
  assign y[7:4] = a;
endmodule""")
    assert _pairs(compile_graph(graph)) == {
        (f"top.a[{i}]", f"top.y[{i + 4}]") for i in range(4)
    }


def test_lhs_bit_maps_one_bit(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [7:0] a, output [3:0] y);
  assign y[2] = a[5];
endmodule""")
    assert _pairs(compile_graph(graph)) == {("top.a[5]", "top.y[2]")}


def test_unsigned_extension_fills_zero(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [3:0] a, output [7:0] y);
  assign y = a;
endmodule""")
    mappings = compile_graph(graph)
    pairs = _pairs(mappings)
    assert all((f"top.a[{i}]", f"top.y[{i}]") in pairs for i in range(4))
    assert all(("1'b0", f"top.y[{i}]") in pairs for i in range(4, 8))
    assert sum(m.fill for m in mappings) == 4


def test_signed_extension_repeats_sign_bit(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input signed [3:0] a, output [7:0] y);
  assign y = a;
endmodule""")
    pairs = _pairs(compile_graph(graph))
    assert all(("top.a[3]", f"top.y[{i}]") in pairs for i in range(4, 8))


def test_unknown_signedness_does_not_zero_fill():
    graph = _synthetic(signed=None)
    assert compile_graph(graph) == []
    diff = shadow_diff(GraphBuildContext(graph=graph))
    assert diff.missing_plan, "unknown signedness must be explicit, not zero-fill"


def test_ascending_range_plan_and_legacy_skip(monkeypatch):
    graph, ctx = _build(monkeypatch, """
module top(input [0:7] a, output [0:3] q);
  assign q = a[0:3];
endmodule""")
    assert _pairs(compile_graph(graph)) == {
        (f"top.a[{i}]", f"top.q[{i}]") for i in range(4)
    }
    diff = shadow_diff(ctx)
    assert diff.missing_plan == ()
    assert diff.missing_legacy == ()
    assert diff.mismatched == ()
    assert diff.skipped_ascending == 4


def test_bit_extension_shadow_ignores_fills(monkeypatch):
    graph, ctx = _build(monkeypatch, """
module top(input [3:0] a, output [7:0] y);
  assign y = a[3:0];
endmodule""")
    diff = shadow_diff(ctx)
    assert diff == ShadowDiff()
    assert sum(m.fill for m in compile_graph(graph)) == 4


def test_shadow_matches_legacy_bit_copies(monkeypatch):
    graph, ctx = _build(monkeypatch, """
module top(input [3:0] a, input [7:0] b, output [3:0] r, output [3:0] q);
  assign r = a;
  assign q = b[7:4];
endmodule""")
    assert shadow_diff(ctx) == ShadowDiff()


def test_shadow_reports_missing_legacy_edges():
    diff = shadow_diff(GraphBuildContext(graph=_synthetic()))
    assert len(diff.missing_legacy) == 4
    assert diff.missing_plan == ()


def test_shadow_reports_mismatched_legacy_source():
    graph = _synthetic()
    graph.add_trace_node(TraceNode(
        id="top.y[0]", name="y[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_node(TraceNode(
        id="top.z[0]", name="z[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.z[0]", dst="top.y[0]", kind=EdgeKind.DRIVER))
    diff = shadow_diff(GraphBuildContext(graph=graph))
    assert len(diff.mismatched) == 1
    mapping, sources = diff.mismatched[0]
    assert mapping.src == "top.a[0]"
    assert mapping.dst == "top.y[0]"
    assert sources == ("top.z[0]",)
    assert len(diff.missing_legacy) == 3


def test_missing_in_graph_one_way_helper():
    graph = SignalGraph()
    mapping = BitMapping("top.a[0]", "top.y[0]")
    assert missing_in_graph(graph, [mapping]) == [mapping]


@pytest.mark.parametrize(("text", "expected"), [
    ("4'hA", (4, 10, False)),
    ("4'ha", (4, 10, False)),
    ("4'HA", (4, 10, False)),
    ("4'b1010", (4, 10, False)),
    ("4'o17", (4, 15, False)),
    ("4'sd7", (4, 7, True)),
    ("-4'd1", (4, 15, False)),
    ("-4'sd1", (4, 15, True)),
    # [P215.6 P1 literal] unsized decimal is size-32 signed per SV.
    ("42", (32, 42, False)),
    ("4'b1x0z", None),
])
def test_literal_parser_table(text, expected):
    assert _parse_literal(text) == expected


def _repeat_graph(count: int = 2, width: int = 8, msb: int = 3,
                  lsb: int = 0) -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
        width=(width - 1, 0)))
    graph.add_trace_edge(TraceEdge(
        src="{2{a[3:0]}}", dst="top.y", kind=EdgeKind.DRIVER,
        precision=Precision.COARSE,
        src_end=RepeatRef("top.a", msb, lsb, count),
        dst_end=SignalRef("top.y")))
    return graph


def _literal_graph(text: str, width: int = 8) -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
        width=(width - 1, 0)))
    graph.add_trace_edge(TraceEdge(
        src=text, dst="top.y", kind=EdgeKind.DRIVER, precision=Precision.COARSE,
        src_end=LiteralRef(text), dst_end=SignalRef("top.y")))
    return graph


def test_literal_rhs_maps_constant_bits():
    mappings = compile_graph(_literal_graph("8'd165"))
    assert all(m.literal for m in mappings)
    assert {(m.src, m.dst) for m in mappings} == {
        (f"1'b{(0xA5 >> k) & 1}", f"top.y[{k}]") for k in range(8)
    }


def test_negative_signed_literal_sign_extends():
    mappings = compile_graph(_literal_graph("-4'sd1"))
    expected = {f"top.y[{k}]": "1" for k in range(8)}
    assert {m.dst: m.src for m in mappings} == {
        f"top.y[{k}]": f"1'b{expected[f'top.y[{k}]']}" for k in range(8)
    }


def test_narrow_unsigned_literal_zero_extends():
    mappings = compile_graph(_literal_graph("4'hA"))
    by_dst = {m.dst: m.src for m in mappings}
    assert by_dst == {
        "top.y[0]": "1'b0", "top.y[1]": "1'b1",
        "top.y[2]": "1'b0", "top.y[3]": "1'b1",
        "top.y[4]": "1'b0", "top.y[5]": "1'b0",
        "top.y[6]": "1'b0", "top.y[7]": "1'b0",
    }
    assert all(m.precision is Precision.COARSE and m.literal for m in mappings)


def test_literal_truncates_to_destination_width():
    mappings = compile_graph(_literal_graph("8'hA5", width=4))
    assert {(m.src, m.dst) for m in mappings} == {
        (f"1'b{(0xA5 >> k) & 1}", f"top.y[{k}]") for k in range(4)
    }


def test_replication_maps_repeated_bits():
    mappings = compile_graph(_repeat_graph(2))
    assert {(m.src, m.dst) for m in mappings} == {
        (f"top.a[{k % 4}]", f"top.y[{k}]") for k in range(8)
    }
    assert all(m.replication and m.precision is Precision.COARSE
               for m in mappings)


def test_replication_zero_extends_wider_destination():
    mappings = compile_graph(_repeat_graph(2, width=10))
    by_dst = {m.dst: m.src for m in mappings}
    assert by_dst["top.y[8]"] == "1'b0"
    assert by_dst["top.y[9]"] == "1'b0"
    assert all(m.replication for m in mappings)


def test_replication_truncates_narrow_destination():
    mappings = compile_graph(_repeat_graph(2, width=6))
    assert len(mappings) == 6


def test_replication_ascending_range_order():
    mappings = compile_graph(_repeat_graph(2, width=8, msb=0, lsb=3))
    assert {(m.src, m.dst) for m in mappings} == {
        (f"top.a[{3 - (k % 4)}]", f"top.y[{k}]") for k in range(8)
    }


def test_unsupported_literal_forms_have_no_plan():
    # Unsized decimal is now supported; x/z digits remain explicit no-plan.
    assert compile_graph(_literal_graph("42")) != []
    assert compile_graph(_literal_graph("4'b1x0z")) == []


def test_coarse_expression_is_skipped(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [7:0] a, b, output [7:0] y);
  assign y = a + b;
endmodule""")
    assert not any(dst.startswith("top.y[") for (_src, dst) in _pairs(compile_graph(graph)))
