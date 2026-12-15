"""P215.3.3a — shared layout resolver and hierarchical identity regressions."""
from __future__ import annotations

from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.semantic_adapter import SemanticAdapter
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _driver_edges(graph, dst: str):
    return [(src, edge) for src, target in graph.edges() if target == dst
            for edge in graph.get_edges(src, target)
            if edge.kind is EdgeKind.DRIVER]


def test_generate_hierarchy_lhs_keeps_full_identity_and_layout():
    src = """module top(input logic [7:0] din);
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic [7:0] b;
  end endgenerate
  assign g[0].b = din;
endmodule"""
    graph = _graph(src)
    node = graph.get_node("top.g[0].b")
    assert node is not None
    assert node.width == (7, 0)
    assert node.is_signed is False
    assert graph.get_node("top.b") is None
    assert _driver_edges(graph, "top.g[0].b")


def test_generate_hierarchy_rhs_keeps_full_identity_and_empty_bit_slice():
    src = """module top(output logic [7:0] b);
  generate for (genvar i = 0; i < 1; i++) begin : g0
    logic [7:0] a;
    assign a = 8'hA5;
  end endgenerate
  assign b = g0[0].a;
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.g0[0].a") is not None
    assert graph.get_node("top.a") is None
    edges = _driver_edges(graph, "top.b")
    assert len(edges) == 1
    src_id, edge = edges[0]
    assert src_id == "top.g0[0].a"
    assert edge.bit_slice == ""
    assert graph.get_node(src_id).width == (7, 0)


def test_interface_port_member_layout_is_resolved():
    src = """interface ifc;
  logic signed [7:0] p;
  logic signed [7:0] q;
endinterface
module top(ifc u_if);
  assign u_if.q = u_if.p;
endmodule"""
    graph = _graph(src)
    for node_id in ("top.u_if.p", "top.u_if.q"):
        node = graph.get_node(node_id)
        assert node is not None
        assert node.width == (7, 0)
        assert node.is_signed is True
    assert _driver_edges(graph, "top.u_if.q")


def test_interface_port_member_symbols_are_in_scope_map():
    src = """interface ifc;
  logic signed [7:0] p;
  logic signed [7:0] q;
endinterface
module top(ifc u_if);
  assign u_if.q = u_if.p;
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    symbols = adapter.get_signal_symbols(module)
    assert "u_if.p" in symbols
    assert "u_if.q" in symbols
    assert symbols["u_if.p"] is not symbols["u_if.q"]


def test_multidim_packed_whole_node_width_is_flattened():
    src = """module top();
  logic [1:0][7:0] p, q;
  assign q = p;
endmodule"""
    graph = _graph(src)
    for node_id in ("top.p", "top.q"):
        node = graph.get_node(node_id)
        assert node is not None
        assert node.width == (15, 0)
        assert node.is_signed is False
    # Element identity remains P215.3.2e; do not synthesize flat bit nodes here.
    assert graph.get_node("top.p[0]") is None
    assert _driver_edges(graph, "top.q")


def test_variable_and_net_nodes_share_multidim_flat_layout():
    src = """module top();
  logic [1:0][7:0] v;
  wire [1:0][7:0] w;
  assign v = w;
endmodule"""
    graph = _graph(src)
    for node_id in ("top.v", "top.w"):
        node = graph.get_node(node_id)
        assert node is not None
        assert node.width == (15, 0)
        assert node.is_signed is False


def test_net_initializer_whole_multidim_does_not_synthesize_flat_bits():
    src = """module top();
  logic [15:0] p;
  wire [1:0][7:0] w = p;
  logic [7:0] y;
  assign y = p[0];
endmodule"""
    graph = _graph(src)
    node = graph.get_node("top.w")
    assert node is not None
    assert node.width == (15, 0)
    assert graph.get_node("top.w[0]") is None
    assert graph.get_node("top.w[15]") is None


def test_variable_and_net_paths_call_the_shared_resolver(monkeypatch):
    import sv_query.trace.core.extractors.net_decl_extractor as net_ext
    import sv_query.trace.core.extractors.wire_init_extractor as wire_ext

    wire_calls = []
    net_calls = []
    wire_original = wire_ext.signal_symbol
    net_original = net_ext.signal_layout

    def wire_counted(adapter, module, name):
        wire_calls.append(name)
        return wire_original(adapter, module, name)

    def net_counted(adapter, module, name):
        net_calls.append(name)
        return net_original(adapter, module, name)

    monkeypatch.setattr(wire_ext, "signal_symbol", wire_counted)
    monkeypatch.setattr(net_ext, "signal_layout", net_counted)
    _graph("""module top();
  logic [1:0][7:0] v;
  wire [1:0][7:0] w;
  assign v = w;
endmodule""")
    assert "v" in wire_calls
    assert "w" in net_calls


def test_uninstantiated_generate_members_not_in_scope_map():
    src = """module top();
  generate if (0) begin : gone
    logic [7:0] z;
  end endgenerate
  logic [7:0] live;
  assign live = 8'h1;
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    symbols = adapter.get_signal_symbols(module)
    assert "live" in symbols
    assert "gone.z" not in symbols
    assert "top.gone.z" not in symbols
