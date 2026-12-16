"""P215.3.3b — explicit unknown for unresolved declaration layout."""
from __future__ import annotations

from types import SimpleNamespace

from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceNode
from sv_query.trace.core.query.verification import verify_bit
from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.core.semantic.layout_resolver import (
    repair_known_layout,
    signal_layout,
)
from sv_query.trace.core.semantic_adapter import SemanticAdapter
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _driver_edges(graph, src: str, dst: str):
    return [edge for edge in graph.get_edges(src, dst)
            if edge.kind is EdgeKind.DRIVER]


def test_real_and_string_declarations_are_explicit_unknown():
    src = """module top();
  real r;
  shortreal sr;
  string s;
  logic [7:0] y;
  assign y = r;
endmodule"""
    graph = _graph(src)
    for name in ("r", "sr", "s"):
        node = graph.get_node(f"top.{name}")
        assert node is not None
        assert node.width is None
        assert node.is_signed is None
    assert graph.get_node("top.y").width == (7, 0)
    edges = _driver_edges(graph, "top.r", "top.y")
    assert len(edges) == 1
    driver = get_resolved_driver(edges[0])
    assert driver is not None
    source_ref = next(ref for ref in driver.refs if ref.id == "top.r")
    assert source_ref.width is None
    assert source_ref.signed is None


def test_known_declaration_layouts_remain_known():
    src = """module top();
  typedef struct packed { logic [7:0] a; logic [3:0] b; } pkt_t;
  pkt_t pkt;
  logic [7:0] arr [0:1];
  logic [1:0][7:0] md;
  logic signed [7:0] sa;
  wire [7:0] net;
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic [7:0] loc;
    assign loc = 8'h0;
  end endgenerate
endmodule"""
    graph = _graph(src)
    expected = {
        "top.pkt": ((11, 0), False),
        "top.arr": ((7, 0), False),
        "top.md": ((15, 0), False),
        "top.sa": ((7, 0), True),
        "top.net": ((7, 0), False),
        "top.g[0].loc": ((7, 0), False),
    }
    for node_id, (width, signed) in expected.items():
        node = graph.get_node(node_id)
        assert node is not None, node_id
        assert node.width == width, node_id
        assert node.is_signed is signed, node_id


def test_interface_port_array_member_layout_is_explicit_unknown():
    src = """interface ifc;
  logic signed [7:0] p;
  logic signed [7:0] q;
endinterface
module top(ifc u_if[2]);
  assign u_if[0].q = u_if[0].p;
endmodule"""
    graph = _graph(src)
    for node_id in ("top.u_if.p", "top.u_if.q"):
        node = graph.get_node(node_id)
        assert node is not None
        assert node.width is None
        assert node.is_signed is None
    edges = _driver_edges(graph, "top.u_if.p", "top.u_if.q")
    assert len(edges) == 1
    driver = get_resolved_driver(edges[0])
    assert driver is not None
    assert driver.dst_ref.width is None
    assert driver.dst_ref.signed is None
    assert all(ref.width is None and ref.signed is None for ref in driver.refs)


def test_contractless_net_initializer_stays_missing_driver_unknown():
    src = """module top();
  real r;
  wire [7:0] w = r;
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.r").width is None
    assert graph.get_node("top.w").width == (7, 0)
    edges = _driver_edges(graph, "top.r", "top.w")
    assert len(edges) == 1
    driver = get_resolved_driver(edges[0])
    assert driver is not None
    assert driver.unsupported == "missing_driver"
    assert driver.dst_ref is None
    assert driver.refs == ()


def test_wire_init_net_and_generate_net_fallbacks_are_removed(monkeypatch):
    import sv_query.trace.core.bit_select_handler as bit_select_ext
    import sv_query.trace.core.extractors.assign_extractor as assign_ext
    import sv_query.trace.core.extractors.net_decl_extractor as net_ext
    import sv_query.trace.core.extractors.wire_init_extractor as wire_ext

    def unknown(_adapter, _module, _name):
        return None, None

    for module in (assign_ext, net_ext, wire_ext, bit_select_ext):
        monkeypatch.setattr(module, "signal_layout", unknown)

    src = """module top();
  logic [7:0] v;
  wire [7:0] w;
  assign v = w;
  generate for (genvar i = 0; i < 1; i++) begin : g
    wire [7:0] gw = 8'h0;
  end endgenerate
endmodule"""
    graph = _graph(src)
    for node_id in ("top.v", "top.w", "top.g[0].gw"):
        node = graph.get_node(node_id)
        assert node is not None, node_id
        assert node.width is None, node_id
        assert node.is_signed is None, node_id


def test_generic_signal_helper_width_is_repaired_by_declaration_owner():
    src = """module top();
  wire [7:0] a;
  wire [7:0] b;
  alias b = a;
endmodule"""
    graph = _graph(src)
    for node_id in ("top.a", "top.b"):
        node = graph.get_node(node_id)
        assert node is not None
        assert node.width == (7, 0)
        assert node.is_signed is False


def test_repair_known_layout_precedence():
    node = SimpleNamespace(width=None, is_signed=None)
    repair_known_layout(node, (7, 0), True)
    assert (node.width, node.is_signed) == ((7, 0), True)

    node = SimpleNamespace(width=(1, 0), is_signed=False)
    repair_known_layout(node, (7, 0), True)
    assert (node.width, node.is_signed) == ((7, 0), True)

    node = SimpleNamespace(width=(0, 0), is_signed=False)
    repair_known_layout(node, (7, 0), True)
    assert (node.width, node.is_signed) == ((0, 0), False)

    node = SimpleNamespace(width=(7, 0), is_signed=True)
    repair_known_layout(node, None, None)
    assert (node.width, node.is_signed) == ((7, 0), True)

    node = SimpleNamespace(width=(7, 0), is_signed=True)
    repair_known_layout(node, (7, 0), False)
    assert (node.width, node.is_signed) == ((7, 0), True)


def test_signal_layout_is_strict_for_unknown_type():
    src = """module top();
  real r;
  string s;
  logic [7:0] known;
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    assert signal_layout(adapter, module, "r") == (None, None)
    assert signal_layout(adapter, module, "s") == (None, None)
    assert signal_layout(adapter, module, "known") == ((7, 0), False)
    assert signal_layout(adapter, module, "missing") == (None, None)


def test_generate_net_declarations_do_not_duplicate_layout_fields():
    src = """module top();
  generate for (genvar i = 0; i < 1; i++) begin : g
    wire [7:0] gw = 8'h0;
  end endgenerate
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    declarations = adapter.get_generate_net_declarations(module)
    assert declarations
    assert all("width" not in item and "signed" not in item
               for item in declarations)


def test_bit_claim_guard_checks_parent_width_chain():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.b", name="b", module="top", kind=NodeKind.SIGNAL, width=None))
    graph.add_trace_node(TraceNode(
        id="top.b[0]", name="b[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0), parent="top.b"))
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(1, 0)))
    graph.add_trace_node(TraceNode(
        id="top.y[0]", name="y[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0), parent="top.y"))

    def resolve(_graph, name):
        return ("top.b[0]" if name == "target" else "top.y[0]"), "ok"

    result = verify_bit(None, graph, {
        "type": "bit", "target": "target", "source": "source"}, resolve)
    assert result["status"] == "unknown"
    assert result["reason"] == "declaration layout is unknown"


def test_query_driver_claim_width_none_is_unknown(tmp_path):
    sv = tmp_path / "real_claim.sv"
    sv.write_text("""module top();
  real r;
  logic [7:0] y;
  assign y = r;
endmodule
""")
    from sv_query.graph_session import GraphSession

    session = GraphSession(file=sv, use_cache=False)
    try:
        result = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.r"})
    finally:
        session.close()
    assert result["status"] == "unknown"
    assert result["reason"] == "declaration layout is unknown"

    known = tmp_path / "known_claim.sv"
    known.write_text("""module top(input logic a, output logic y);
  assign y = a;
endmodule
""")
    session = GraphSession(file=known, use_cache=False)
    try:
        result = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.a"})
    finally:
        session.close()
    assert result["status"] == "verified"
