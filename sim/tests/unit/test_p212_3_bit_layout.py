"""P212.3 — typed DRIVER bit layout comes from the semantic compiler.

P215.3.2g deleted the dead parallel producer ``typed_bit_layout.layout_resolved_edges``
(never pipeline-wired, and a second authority).  These probes keep the original
P212.3 contracts — direct-copy extension, constant literals, range-select
offsets — but assert them on the real pipeline where the sole typed producer is
``typed_applicability`` over ``endpoint_compiler.compile_edge``.
"""
from __future__ import annotations

from sv_query.trace.core.graph.models import EdgeKind, SignalGraph
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(src: str) -> SignalGraph:
    return UnifiedTracer(sources={"t.sv": src},
                         log_level="ERROR").build_graph(use_cache=False)


def _typed(graph: SignalGraph) -> set[tuple[str, str]]:
    return {(s, d) for s, d in graph.edges()
            for e in graph.get_edges(s, d)
            if e.kind == EdgeKind.DRIVER
            and ((e.extra or {}).get("typed_parent") is not None
                 or (e.extra or {}).get("typed_applicability_parent") is not None)}


def test_direct_copy_extends_signed():
    graph = _build("""module top(input logic signed [3:0] a,
  output logic [7:0] y);
  assign y = a;
endmodule""")
    typed = _typed(graph)
    assert ("top.a[0]", "top.y[0]") in typed
    assert ("top.a[3]", "top.y[5]") in typed
    assert ("top.a[3]", "top.y[7]") in typed


def test_constant_literal_bits():
    graph = _build("""module top(output logic [3:0] y);
  assign y = 4'b1010;
endmodule""")
    typed = _typed(graph)
    assert {d for s, d in typed if d == "top.y[2]"} == {"top.y[2]"}
    assert ("1'b0", "top.y[2]") in typed
    assert ("1'b1", "top.y[1]") in typed
    assert ("1'b0", "top.y[0]") in typed


def test_range_select_offsets():
    graph = _build("""module top(input logic [7:0] b, output logic [1:0] y);
  assign y = b[5:4];
endmodule""")
    typed = _typed(graph)
    assert ("top.b[4]", "top.y[0]") in typed
    assert ("top.b[5]", "top.y[1]") in typed
