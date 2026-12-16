"""P215.3.3c — call/binary-invocation destination identity and layout authority.

Extraction-time assertions use the real DriverExtractor result.  The shared
authority is the normal-assign identity path plus ``signal_layout`` /
``repair_known_layout``.  Non-claimed shapes keep the per-handler placeholder
policy (5b/5c None, 5d legacy (1,0), concat synthetic None).
"""
from __future__ import annotations

from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.extractors.assign_extractor import (
    _is_whole_declaration_destination,
)
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.graph_builder import GraphBuilder
from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.core.semantic_adapter import SemanticAdapter
from sv_query.trace.unified_tracer import UnifiedTracer


def _extract(src: str):
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    builder = GraphBuilder(adapter)
    builder._configure_instance_paths()
    return builder.get_extractor("driver").extract()


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _node(result, node_id):
    return next((node for node in result.nodes if node.id == node_id), None)


def _driver_edge(result, src, dst):
    return next((edge for edge in result.edges
                 if edge.src == src and edge.dst == dst
                 and edge.kind is EdgeKind.DRIVER), None)


FUNC = "  function logic [7:0] f(input logic [7:0] a); f=a; endfunction\n"


def test_c_whole_and_signed_and_net_extraction_layout():
    for decl, signed in (("logic [7:0] y;", False),
                         ("logic signed [7:0] y;", True),
                         ("wire [7:0] y;", False)):
        result = _extract(
            "module top();\n" + FUNC + decl +
            "  assign y = f(8'h1);\nendmodule")
        node = _node(result, "top.y")
        assert node is not None
        assert node.width == (7, 0)
        assert node.is_signed is signed


def test_c_iface_member_is_claimed_with_parent():
    src = """interface ifc;
  logic [7:0] p, q;
endinterface
module top(ifc u_if);
""" + FUNC + """  assign u_if.q = f(8'h1);
endmodule"""
    result = _extract(src)
    parent = _node(result, "top.u_if")
    assert parent is not None and parent.is_port
    member = _node(result, "top.u_if.q")
    assert member is not None
    assert member.width == (7, 0)
    assert member.is_signed is False
    assert not member.is_port
    assert _driver_edge(result, "top.f", "top.u_if.q") is not None


def test_c_hier_known_member_keeps_canonical_id_and_parent():
    src = """module sub(); logic [7:0] b; endmodule
module top();
""" + FUNC + """  sub u();
  assign u.b = f(8'h1);
endmodule"""
    result = _extract(src)
    assert _node(result, "top.u") is not None
    leaf = _node(result, "top.u.b")
    assert leaf is not None
    assert leaf.width == (7, 0)
    assert _node(result, "top.b") is None


def test_c_missing_absent_parent_map_member_is_explicit_unknown():
    src = """module sub(output logic [7:0] b); endmodule
module top();
""" + FUNC + """  sub u();
  assign u.b = f(8'h1);
endmodule"""
    result = _extract(src)
    assert _node(result, "top.u") is not None
    leaf = _node(result, "top.u.b")
    assert leaf is not None
    assert leaf.width is None
    assert leaf.is_signed is None
    assert leaf.width != (1, 0)


def test_c_generate_modfunc_canonical_destination_not_folded():
    src = """module top();
""" + FUNC + """  generate for (genvar i=0;i<1;i++) begin : g
    logic [7:0] y;
    assign y = f(8'h1);
  end endgenerate
endmodule"""
    result = _extract(src)
    leaf = _node(result, "top.g[0].y")
    assert leaf is not None
    assert leaf.width == (7, 0)
    assert leaf.is_signed is False
    assert _node(result, "top.y") is None
    assert _node(result, "top.top.g[0].y") is None
    parent = _node(result, "top.g[0]")
    assert parent is not None and parent.width is None
    edge = _driver_edge(result, "top.f", "top.g[0].y")
    assert edge is not None
    assert "top.g[0].y" in result.expr_trees
    assert "top.y" not in result.expr_trees
    driver = get_resolved_driver(edge)
    assert driver is not None
    assert driver.dst_ref is not None
    assert driver.dst_ref.id == "top.g[0].y"
    assert driver.dst_ref.width == (7, 0)


def test_c_generate_genfunc_destination_only():
    src = """module top();
  generate for (genvar i=0;i<1;i++) begin : g
    function logic [7:0] f(input logic [7:0] a); f=a; endfunction
    logic [7:0] y;
    assign y = f(8'h1);
  end endgenerate
endmodule"""
    result = _extract(src)
    leaf = _node(result, "top.g[0].y")
    assert leaf is not None
    assert leaf.width == (7, 0)
    assert _node(result, "top.y") is None
    # Invocation expansion for a function defined inside a generate block is a
    # registered P215.3.2e residual; only the destination is asserted here.
    assert _node(result, "top.f") is None


def test_c_signed_generate_parity():
    src = """module top();
""" + FUNC + """  generate for (genvar i=0;i<1;i++) begin : g
    logic signed [7:0] y;
    assign y = f(8'h1);
  end endgenerate
endmodule"""
    result = _extract(src)
    leaf = _node(result, "top.g[0].y")
    assert leaf is not None
    assert leaf.width == (7, 0)
    assert leaf.is_signed is True


def test_c_binary_invocation_uses_shared_destination_authority():
    src = """module top();
""" + FUNC + """  generate for (genvar i=0;i<1;i++) begin : g
    logic [7:0] y;
    assign y = 8'h1 & f(8'h2);
  end endgenerate
endmodule"""
    result = _extract(src)
    leaf = _node(result, "top.g[0].y")
    assert leaf is not None
    assert leaf.width == (7, 0)
    assert _node(result, "top.y") is None
    assert _node(result, "top.g[0]") is not None
    edge = _driver_edge(result, "top.f", "top.g[0].y")
    assert edge is not None
    assert "top.g[0].y" in result.expr_trees
    driver = get_resolved_driver(edge)
    assert driver is not None and driver.dst_ref is not None
    assert driver.dst_ref.id == "top.g[0].y"


def test_c_struct_and_multidim_whole_layouts_are_preserved():
    struct_src = """module top();
  typedef struct packed { logic [7:0] a; logic [3:0] b; } pkt_t;
  function pkt_t f(); f.a=8'h0; f.b=4'h0; endfunction
  pkt_t y;
  assign y = f();
endmodule"""
    assert _node(_extract(struct_src), "top.y").width == (11, 0)

    multidim_src = """module top();
  function logic [15:0] f(); f=16'h0; endfunction
  logic [1:0][7:0] y;
  assign y = f();
endmodule"""
    node = _node(_extract(multidim_src), "top.y")
    assert node.width == (15, 0)
    assert node.is_signed is False


def test_c_unknown_whole_destination_is_never_one_bit():
    src = """module top();
""" + FUNC + """  real y;
  assign y = f(8'h1);
endmodule"""
    leaf = _node(_extract(src), "top.y")
    assert leaf is not None
    assert leaf.width is None
    assert leaf.is_signed is None


def test_c_selected_boundaries_5b_none_5d_legacy():
    # 5b path: selected LHS whose width matches the call RHS (no Conversion).
    call_src = """module top();
""" + FUNC + """  logic [7:0] y;
  assign y[7:0] = f(8'h1);
endmodule"""
    selected = _node(_extract(call_src), "top.y[7:0]")
    assert selected is not None
    assert selected.width is None
    assert selected.is_signed is None
    # Final graph negative control: post-hoc bit repair, not a 3.3c claim.
    assert _graph(call_src).get_node("top.y[7:0]").width == (7, 0)

    # 5c path: the binary-invocation destination must also stay None instead
    # of being created by function-side code with the legacy (1,0) width.
    binary_src = """module top();
""" + FUNC + """  logic [7:0] q;
  assign q[7:0] = 8'h1 & f(8'h2);
endmodule"""
    binary = _node(_extract(binary_src), "top.q[7:0]")
    assert binary is not None
    assert binary.width is None

    # 5d legacy selected placeholder is unchanged (RHS needs a Conversion).
    legacy_src = """module top();
""" + FUNC + """  logic [7:0] z;
  assign z[3:0] = f(8'h1);
endmodule"""
    legacy = _node(_extract(legacy_src), "top.z[3:0]")
    assert legacy is not None
    assert legacy.width == (1, 0)


def test_c_element_destination_is_not_claimed_as_whole():
    src = """module top();
""" + FUNC + """  logic [7:0] mem [0:3];
  assign mem[0] = f(8'h1);
endmodule"""
    element = _node(_extract(src), "top.mem[0]")
    assert element is not None
    assert element.width is None
    assert element.is_signed is None


def test_c_concat_synthetic_node_and_edges_are_preserved():
    src = """module top();
""" + FUNC + """  logic [7:0] y0, y1;
  assign {y0, y1} = f(8'h1);
endmodule"""
    result = _extract(src)
    synthetic = _node(result, "top.{y0, y1}")
    assert synthetic is not None
    assert synthetic.width is None
    assert synthetic.is_signed is None
    assert _driver_edge(result, "top.f", "top.{y0, y1}") is not None


def test_c_port_destination_is_not_repaired():
    src = """module top(output logic [7:0] out);
""" + FUNC + """  assign out = f(8'h1);
endmodule"""
    result = _extract(src)
    port = _node(result, "top.out")
    assert port is not None
    assert port.is_port
    assert port.width == (7, 0)


def test_c_always_task_and_function_return_placeholders_unchanged():
    task_src = """module top();
  task t(input logic [7:0] a, output logic [7:0] y); y=a; endtask
  logic [7:0] a, y;
  always_comb t(a,y);
endmodule"""
    task_result = _extract(task_src)
    y = _node(task_result, "top.y")
    assert y is not None and y.width == (1, 0)

    func_src = """module top();
""" + FUNC + """  logic [7:0] y;
  assign y = f(8'h1);
endmodule"""
    func_result = _extract(func_src)
    assert _node(func_result, "top.f").width == (1, 0)


def test_c_cache_repeat_extraction_is_deterministic():
    src = """module top();
""" + FUNC + """  generate for (genvar i=0;i<1;i++) begin : g
    logic [7:0] y;
    assign y = f(8'h1);
  end endgenerate
endmodule"""
    first = [(node.id, node.width, node.is_signed) for node in _extract(src).nodes]
    second = [(node.id, node.width, node.is_signed) for node in _extract(src).nodes]
    assert first == second


def test_c_cache_and_graph_semantics_identity_is_bumped():
    from sv_query.trace.core.cache.ast_cache import CACHE_VERSION
    from sv_query.trace.core.cache.build_identity import GRAPH_SEMANTICS_VERSION
    from sv_query.trace.unified_tracer import UnifiedTracer

    assert CACHE_VERSION == "5.16"
    assert GRAPH_SEMANTICS_VERSION == "73"
    entry = {"graph_data": {"nodes": []}, "module_graph_data": None,
             "manifest": {"capabilities": ["graph"], "graph_semantics": "72"}}
    assert UnifiedTracer._cache_entry_usable(entry, frozenset({"graph"})) is False
    entry["manifest"]["graph_semantics"] = "73"
    assert UnifiedTracer._cache_entry_usable(entry, frozenset({"graph"})) is True


def test_whole_declaration_claim_contract():
    from types import SimpleNamespace

    empty = SimpleNamespace(nodes=[])
    allowed = SimpleNamespace(kind="NamedValue")
    assert _is_whole_declaration_destination(allowed, "y", empty, "top") is True
    for kind in ("RangeSelect", "ElementSelect", "Concatenation",
                 "AssignmentPattern"):
        assert _is_whole_declaration_destination(
            SimpleNamespace(kind=kind), "y", empty, "top") is False
    port_result = SimpleNamespace(
        nodes=[SimpleNamespace(id="top.y", is_port=True)])
    assert _is_whole_declaration_destination(
        allowed, "y", port_result, "top") is False
