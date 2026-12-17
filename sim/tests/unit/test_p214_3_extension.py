"""P214.3 — truncation and unsigned zero-extension parity."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.graph.models import EdgeKind, SignalGraph
from sv_query.trace.unified_tracer import UnifiedTracer


def _applicable(graph, edge) -> bool:
    return bool(compile_edge(graph, edge))


def _build(monkeypatch, src: str, *, legacy: bool) -> SignalGraph:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_typed_applicability",
                            lambda graph: 0)
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    return tracer.build_graph(use_cache=False)


def _edge(graph, dst: str):
    for src, other in graph.edges():
        if other != dst:
            continue
        for edge in graph.get_edges(src, other):
            if edge.kind == EdgeKind.DRIVER:
                return edge
    raise AssertionError(f"missing driver edge to {dst}")


def _target_bits(graph) -> set[tuple[str, str]]:
    return {(src, dst) for src, dst in graph.edges()
            if "[" in dst
            and graph.get_edge(src, dst).kind == EdgeKind.DRIVER}


def test_truncation_parity(monkeypatch):
    src = """
module top(input [7:0] a, output [3:0] y);
  logic [7:0] ia;
  logic [3:0] iy;
  assign ia = a;
  assign iy[3:0] = ia;
  assign y = iy;
endmodule"""
    legacy = _build(monkeypatch, src, legacy=True)
    assert _applicable(legacy, _edge(legacy, "top.iy[3:0]"))
    with_typed_disabled = _target_bits(legacy)
    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    typed_bits = _target_bits(typed)
    # P215.3.2g: the extractor carriers survive; typed_applicability is now the
    # sole synthesized producer of the per-bit identities on top of them.
    assert with_typed_disabled <= typed_bits
    assert ("top.ia[3]", "top.iy[3]") in typed_bits


def test_zero_extension_parity(monkeypatch):
    src = """
module top(input [2:0] a, output [3:0] y);
  logic [2:0] ia;
  logic [7:0] iy;
  assign ia = a;
  assign iy[7:4] = ia;
  assign y = iy[7:4];
endmodule"""
    legacy = _build(monkeypatch, src, legacy=True)
    assert _applicable(legacy, _edge(legacy, "top.iy[7:4]"))
    with_typed_disabled = _target_bits(legacy)
    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    typed_bits = _target_bits(typed)
    assert with_typed_disabled <= typed_bits
    assert ("top.ia[2]", "top.iy[6]") in typed_bits
    assert typed.get_edge("1'b0", "top.iy[7]") is not None


def test_signed_extension_is_expected_diff(monkeypatch):
    src = """
module top(input signed [2:0] a, output [3:0] y);
  logic signed [2:0] ia;
  logic [7:0] iy;
  assign ia = a;
  assign iy[7:4] = ia;
  assign y = iy[7:4];
endmodule"""
    legacy = _build(monkeypatch, src, legacy=True)
    assert _applicable(legacy, _edge(legacy, "top.iy[7:4]"))

    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    assert typed.get_edge("top.ia[2]", "top.iy[7]") is not None
    assert typed.get_edge("1'b0", "top.iy[7]") is None


def test_rhs_slice_extension_is_applicable(monkeypatch):
    src = """
module top(input [2:0] a, output [3:0] y);
  logic [2:0] ia;
  logic [3:0] iy;
  assign ia = a;
  assign iy = ia[2:0];
  assign y = iy;
endmodule"""
    graph = _build(monkeypatch, src, legacy=True)
    assert _applicable(graph, _edge(graph, "top.iy"))


def test_signed_extension_multiple_fills(monkeypatch):
    src = """
module top(input signed [1:0] a, output [5:0] y);
  logic signed [1:0] ia;
  logic [7:0] iy;
  assign ia = a;
  assign iy[7:2] = ia;
  assign y = iy[7:2];
endmodule"""
    typed = _build(monkeypatch, src, legacy=False)
    assert typed.get_edge("top.ia[1]", "top.iy[7]") is not None
    fills = [(s, d) for s, d in typed.edges()
             if d in {f"top.iy[{i}]" for i in range(4, 8)}
             and s == "top.ia[1]"]
    assert len(fills) == 4
