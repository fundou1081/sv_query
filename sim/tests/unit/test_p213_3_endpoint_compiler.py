"""P213.3.1 — endpoint compiler shadow stage (direct BUS/BIT/Range)."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.endpoint_compiler import (
    BitMapping,
    compile_graph,
    missing_in_graph,
    shadow_compare,
)
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src: str):
    monkeypatch.setenv("SVQ_TYPED_DRIVER", "1")
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    graph = tracer.build_graph()
    ctx = GraphBuildContext(graph=graph, adapter=tracer._adapter,
                            root=getattr(tracer._adapter, "_root", None))
    return graph, ctx


def _pairs(mappings):
    return {(m.src, m.dst) for m in mappings}


def test_bus_copy_maps_all_bits(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [3:0] a, output [3:0] y);
  assign y = a;
endmodule""")
    assert _pairs(compile_graph(graph)) == {
        (f"top.a[{i}]", f"top.y[{i}]") for i in range(4)
    }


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
    pairs = _pairs(compile_graph(graph))
    assert all((f"top.a[{i}]", f"top.y[{i}]") in pairs for i in range(4))
    assert all(("1'b0", f"top.y[{i}]") in pairs for i in range(4, 8))


def test_signed_extension_repeats_sign_bit(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input signed [3:0] a, output [7:0] y);
  assign y = a;
endmodule""")
    pairs = _pairs(compile_graph(graph))
    assert all(("top.a[3]", f"top.y[{i}]") in pairs for i in range(4, 8))


def test_ascending_range_preserves_declared_order(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [0:7] a, output [0:3] q);
  assign q = a[0:3];
endmodule""")
    assert _pairs(compile_graph(graph)) == {
        (f"top.a[{i}]", f"top.q[{i}]") for i in range(4)
    }


def test_shadow_matches_legacy_direct_copies(monkeypatch):
    graph, ctx = _build(monkeypatch, """
module top(input [3:0] a, input [7:0] b, output [7:0] y, output [3:0] q);
  assign y = a;
  assign q = b[7:4];
endmodule""")
    assert shadow_compare(ctx) == []


def test_shadow_reports_missing_legacy_edge():
    from sv_query.trace.core.graph.models import SignalGraph
    graph = SignalGraph()
    mapping = BitMapping("top.a[0]", "top.y[0]")
    assert missing_in_graph(graph, [mapping]) == [mapping]


def test_coarse_and_untyped_edges_are_skipped(monkeypatch):
    graph, _ = _build(monkeypatch, """
module top(input [7:0] a, b, output [7:0] y, z);
  assign y = a + b;
  assign z = 8'h00;
endmodule""")
    pairs = _pairs(compile_graph(graph))
    assert not any(dst in {"top.y[0]", "top.z[0]"} for (_src, dst) in pairs)
