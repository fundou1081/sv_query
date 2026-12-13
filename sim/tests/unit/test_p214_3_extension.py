"""P214.3 — truncation and unsigned zero-extension parity."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes import bit_expansion
from sv_query.trace.core.builder.passes.cutover_contract import (
    is_target_edge,
    target_diff,
)
from sv_query.trace.core.graph.models import EdgeKind, SignalGraph
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src: str, *, legacy: bool) -> SignalGraph:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_target_edges", lambda graph: 0)
        monkeypatch.setattr(bit_expansion, "is_target_edge",
                            lambda graph, edge: False)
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
    assert is_target_edge(legacy, _edge(legacy, "top.iy[3:0]"))
    assert target_diff(legacy).ok
    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    assert _target_bits(typed) == _target_bits(legacy)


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
    assert is_target_edge(legacy, _edge(legacy, "top.iy[7:4]"))
    assert target_diff(legacy).ok
    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    assert _target_bits(typed) == _target_bits(legacy)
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
    assert is_target_edge(legacy, _edge(legacy, "top.iy[7:4]"))
    diff = target_diff(legacy)
    assert diff.target_edges == 1
    assert diff.ok
    assert [m.src for m in diff.signed_extension] == ["top.ia[2]"]

    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    assert typed.get_edge("top.ia[2]", "top.iy[7]") is not None
    assert typed.get_edge("1'b0", "top.iy[7]") is None


def test_rhs_slice_extension_is_not_target(monkeypatch):
    src = """
module top(input [2:0] a, output [3:0] y);
  logic [2:0] ia;
  logic [3:0] iy;
  assign ia = a;
  assign iy = ia[2:0];
  assign y = iy;
endmodule"""
    graph = _build(monkeypatch, src, legacy=True)
    assert not is_target_edge(graph, _edge(graph, "top.iy"))


def test_signed_extension_multiple_fills(monkeypatch):
    src = """
module top(input signed [1:0] a, output [5:0] y);
  logic signed [1:0] ia;
  logic [7:0] iy;
  assign ia = a;
  assign iy[7:2] = ia;
  assign y = iy[7:2];
endmodule"""
    legacy = _build(monkeypatch, src, legacy=True)
    diff = target_diff(legacy)
    assert diff.target_edges == 1
    assert diff.ok
    assert len(diff.signed_extension) == 4
    assert {m.src for m in diff.signed_extension} == {"top.ia[1]"}
    monkeypatch.undo()
    typed = _build(monkeypatch, src, legacy=False)
    assert typed.get_edge("top.ia[1]", "top.iy[7]") is not None
