"""P215.3.3 — declared layout must be authoritative before the bit producer."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.cutover_contract import is_target_edge
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.unified_tracer import UnifiedTracer


def _capture_producer_view(monkeypatch, src):
    """Record node widths and compiled plan length at the cutover stage."""
    seen: list[tuple] = []
    original = graph_builder.apply_target_edges

    def capture(graph):
        for start, end in graph.edges():
            for edge in graph.get_edges(start, end):
                if edge.kind is not EdgeKind.DRIVER:
                    continue
                plan = compile_edge(graph, edge) or [] if is_target_edge(graph, edge) else []
                seen.append((start, end, graph.get_node(end).width, len(plan)))
        return original(graph)

    monkeypatch.setattr(graph_builder, "apply_target_edges", capture)
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    return graph, seen


def test_assign_destination_width_is_declared_at_producer(monkeypatch):
    """A whole-bus copy must expose its real width at target_cutover, not (1,0)."""
    src = """module top();
    logic [7:0] a, b;
    assign b = a;
endmodule"""
    graph, seen = _capture_producer_view(monkeypatch, src)
    assert graph.get_node("top.b").width == (7, 0)
    # The BUS edge is not yet a target, but the width seen by the stage wrapper
    # is the authoritative declared width; a future BUS class takeover must
    # compile 8 bits from this starting point.
    bus = graph.get_edge("top.a", "top.b")
    assert bus.precision.name == "BUS"
    assert graph.get_node("top.b").is_signed is False
    assert ("top.a", "top.b", (7, 0), 0) in seen


def test_signed_declaration_is_authoritative_on_assign_destination():
    src = """module top();
    logic signed [3:0] a, b;
    assign b = a;
endmodule"""
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    assert graph.get_node("top.b").width == (3, 0)
    assert graph.get_node("top.b").is_signed is True


def _cutover_widths(monkeypatch, src, node_ids):
    seen = {}
    original = graph_builder.apply_target_edges

    def capture(graph):
        for node_id in node_ids:
            node = graph.get_node(node_id)
            if node is not None:
                seen[node_id] = (node.width, node.is_signed)
        return original(graph)

    monkeypatch.setattr(graph_builder, "apply_target_edges", capture)
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    return seen


def test_generate_for_scope_width_is_authoritative(monkeypatch):
    """P1 regression: generated declarations must not stay (1,0) at cutover."""
    src = """module top();
    generate for (genvar i = 0; i < 2; i++) begin : g
        logic [7:0] a, b;
        assign b = a;
    end
endgenerate
endmodule"""
    seen = _cutover_widths(monkeypatch, src, {
        "top.g[0].a", "top.g[0].b", "top.g[1].a", "top.g[1].b"})
    assert seen == {
        "top.g[0].a": ((7, 0), False),
        "top.g[0].b": ((7, 0), False),
        "top.g[1].a": ((7, 0), False),
        "top.g[1].b": ((7, 0), False),
    }


def test_generate_scalar_net_is_one_bit_not_two(monkeypatch):
    """A generated scalar net is (0,0), not the legacy (1,0) placeholder."""
    src = """module top(input logic [1:0] din, output logic [1:0] dout);
    generate for (genvar i = 0; i < 2; i++) begin : g
        wire local_wire;
        assign local_wire = din[i];
        assign dout[i] = local_wire;
    end
endgenerate
endmodule"""
    seen = _cutover_widths(monkeypatch, src, {
        "top.g[0].local_wire", "top.g[1].local_wire"})
    assert seen == {
        "top.g[0].local_wire": ((0, 0), False),
        "top.g[1].local_wire": ((0, 0), False),
    }


def test_generate_if_scope_width_is_authoritative(monkeypatch):
    src = """module top #(parameter bit ENABLE = 1) ();
    generate if (ENABLE) begin : en
        logic [3:0] a, b;
        assign b = a;
    end
endgenerate
endmodule"""
    seen = _cutover_widths(monkeypatch, src, {"top.en.a", "top.en.b"})
    assert seen == {"top.en.a": ((3, 0), False), "top.en.b": ((3, 0), False)}


def test_signal_symbol_resolution_is_cached_per_module(monkeypatch):
    """Layout lookup must not rebuild the declaration map per node (O(N^2))."""
    from sv_query.trace.core.semantic_adapter import SemanticAdapter

    src = """module top();
""" + "".join(
        f"    logic [7:0] a{i}, b{i};\n    assign b{i} = a{i};\n"
        for i in range(5)) + "endmodule"
    original = SemanticAdapter.get_signal_symbols
    calls = {"n": 0}

    def counted(self, module):
        calls["n"] += 1
        return original(self, module)

    monkeypatch.setattr(SemanticAdapter, "get_signal_symbols", counted)
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    assert calls["n"] == 2  # extract_nodes + extract_edges, once per module each


def test_generate_local_shadow_does_not_leak_to_module_binding(monkeypatch):
    """A generate-local name must never shadow the module-level declaration."""
    src = """module top();
  generate for (genvar i = 0; i < 1; i = i + 1) begin : g
    logic signed [7:0] a, b;
    assign b = a;
  end
  endgenerate
  logic [3:0] a, b;
  assign b = a;
endmodule"""
    seen = _cutover_widths(monkeypatch, src, {"top.b", "top.g[0].b"})
    assert seen == {
        "top.b": ((3, 0), False),
        "top.g[0].b": ((7, 0), True),
    }
