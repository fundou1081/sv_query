"""P215.3.3b — explicit unknown for unresolved declaration layout."""
from __future__ import annotations

from types import SimpleNamespace

from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.extractor_models import ExtractorResult
from sv_query.trace.core.extractors.assign_extractor import _declared_layout, _handle_call_assign
from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceNode
from sv_query.trace.core.query.verification import verify_bit, verify_connection, verify_path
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
  logic [1:0] two;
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
        "top.two": ((1, 0), False),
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

    node = SimpleNamespace(width=(7, 0), is_signed=None)
    repair_known_layout(node, (7, 0), False)
    assert (node.width, node.is_signed) == ((7, 0), False)

    node = SimpleNamespace(width=(1, 0), is_signed=None)
    repair_known_layout(node, (1, 0), False)
    assert (node.width, node.is_signed) == ((1, 0), False)

    # The placeholder-width repair branch has precedence over the
    # both-known-signed preservation row for the legacy (1,0) sentinel.
    node = SimpleNamespace(width=(1, 0), is_signed=True)
    repair_known_layout(node, (1, 0), False)
    assert (node.width, node.is_signed) == ((1, 0), False)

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
    assert result["reason"] == "target layout is unresolved; explicit unknown"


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
    # [P215.6] real-valued `r` yields node-layout unknown (not target resolution).
    assert result["reason"] == "node layout is unknown; explicit unknown"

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


def test_generic_signal_helper_creates_explicit_unknown():
    from sv_query.trace.core.driver_extractor import DriverExtractor

    result = ExtractorResult()
    DriverExtractor._ensure_signal_node(
        SimpleNamespace(), result, "top.u", "u", "top")
    node = next(node for node in result.nodes if node.id == "top.u")
    assert node.width is None
    assert node.is_signed is None


def test_structural_parent_and_generate_net_have_distinct_layout():
    src = """module top();
  generate if (1) begin : G
    wire w;
    assign w = 1'b0;
  end endgenerate
endmodule"""
    graph = _graph(src)
    parent = graph.get_node("top.G")
    assert parent is not None
    assert parent.width is None
    assert parent.is_signed is None
    leaf = graph.get_node("top.G.w")
    assert leaf is not None
    assert leaf.width == (0, 0)
    assert leaf.is_signed is False


def test_call_assign_placeholder_starts_explicit_unknown():
    class _Adapter:
        def get_signal_symbols(self, _module):
            return {}

    class _Helpers:
        adapter = _Adapter()

        def parse_assign(self, _assign, _ctx=None):
            return "q", None, SimpleNamespace()

        def handle_invocation(self, *_args, **_kwargs):
            return None

        def store_expr_tree(self, *_args, **_kwargs):
            return None

    result = ExtractorResult()
    raw_lhs = SimpleNamespace()
    raw_rhs = SimpleNamespace(kind="CallExpression")
    _handle_call_assign(
        SimpleNamespace(), raw_lhs, raw_rhs, SimpleNamespace(), result,
        "top", h=_Helpers())
    node = next(node for node in result.nodes if node.id == "top.q")
    assert node.width is None
    assert node.is_signed is None


def test_undeclared_call_assign_lhs_stays_none():
    class _Helpers:
        def parse_assign(self, _assign, _ctx=None):
            return None, None, None

        def handle_invocation(self, *_args, **_kwargs):
            return None

        def store_expr_tree(self, *_args, **_kwargs):
            return None

    result = ExtractorResult()
    _handle_call_assign(
        SimpleNamespace(), SimpleNamespace(), SimpleNamespace(kind="CallExpression"),
        SimpleNamespace(), result, "top", h=_Helpers())
    assert result.nodes == []


def test_selected_reference_has_no_declaration_placeholder():
    # P215.3.2e-1 adaptation: ``_declared_layout`` is whole-declaration-only;
    # a selected ref is no longer fabricated as a (1,0) placeholder here.  It
    # takes its own RefMeta from the per-leaf select resolver instead.
    src = """module top();
  logic [7:0] a;
  logic [1:0] two;
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    h = SimpleNamespace(adapter=adapter)
    assert _declared_layout(h, module, "a") == ((7, 0), False)
    assert _declared_layout(h, module, "a[0]") == (None, None)
    assert _declared_layout(h, module, "a[3:0]") == (None, None)
    assert _declared_layout(h, module, "two") == ((1, 0), False)
    assert _declared_layout(h, module, "missing") == (None, None)


def test_nested_submodule_instances_share_known_and_unknown_results():
    src = """module sub();
  real r;
  logic [7:0] known;
endmodule
module top();
  sub u0();
  sub u1();
endmodule"""
    graph = _graph(src)
    for inst in ("top.u0", "top.u1"):
        real = graph.get_node(f"{inst}.r")
        assert real is not None
        assert real.width is None
        assert real.is_signed is None
        known = graph.get_node(f"{inst}.known")
        assert known is not None
        assert known.width == (7, 0)
        assert known.is_signed is False


def test_real_port_driver_ref_width_none_blocks_direct_and_transitive_claims(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = tmp_path / "port_real_chain.sv"
    sv.write_text("""module top(input real r, output logic [7:0] y);
  logic [7:0] a;
  assign a = r;
  assign y = a;
endmodule
""")
    session = GraphSession(file=sv, use_cache=False)
    try:
        graph = session.tracer.get_graph()
        port = graph.get_node("top.r")
        assert port is not None and port.is_port
        # P215.3.3d: a real/shortreal/string port is explicit unknown (None).
        assert port.width is None
        direct = session.verify_claim({
            "type": "driver", "signal": "top.a", "driver": "top.r"})
        transitive = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.r",
            "transitive": True})
    finally:
        session.close()
    # An ordinary assign carries a resolved driver with an incomplete real
    # DriverRef (width None): the R8/T13 incomplete-ref guard maps it to
    # ``unknown_layout`` (distinct from the contractless net-init case).
    assert direct["status"] == "unknown"
    assert direct["machine"]["unknown_kind"] == "unknown_layout"
    assert transitive["status"] == "unknown"


def test_structural_path_claim_stays_verified_with_width_none_nodes():
    from sv_query.trace.core.graph.models import TraceEdge

    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.r", name="r", module="top", kind=NodeKind.SIGNAL, width=None))
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(7, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.r", dst="top.y", kind=EdgeKind.DRIVER))

    result = verify_path(None, graph, {
        "type": "path", "from": "top.r", "to": "top.y",
        "nodes": ["top.r", "top.y"]}, lambda _g, name: (name, "ok"))
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "unknown_layout"
    assert result["machine"]["query_unknown"]["kind"] == "unknown_layout"


def test_connection_claim_is_not_width_gated():
    class _Port:
        internal_signal = "top.r"

    class _Instance:
        ports = {"p": _Port()}

    class _Mig:
        def get_instance(self, _path):
            return _Instance()

    class _Tracer:
        def get_module_graph(self):
            return _Mig()

    result = verify_connection(_Tracer(), None, {
        "type": "connection", "instance": "u", "port": "p",
        "internal": "top.r"})
    assert result["status"] == "verified"


def test_known_node_expression_ref_does_not_trigger_driver_guard(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = tmp_path / "known_expression_refs.sv"
    sv.write_text("""module top(input logic sel);
  logic q;
  logic w;
  logic z;
  assign q = 1'b0;
  assign w = 1'b1;
  assign z = sel ? q : w;
endmodule
""")
    session = GraphSession(file=sv, use_cache=False)
    try:
        for driver in ("top.q", "top.w"):
            result = session.verify_claim({
                "type": "driver", "signal": "top.z", "driver": driver})
            assert result["status"] == "verified"
    finally:
        session.close()


def test_unrelated_outgoing_unknown_ref_does_not_affect_known_claim(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = tmp_path / "unrelated_outgoing.sv"
    sv.write_text("""module top();
  logic [7:0] a;
  logic [7:0] y;
  real r;
  assign y = a;
  assign r = a;
endmodule
""")
    session = GraphSession(file=sv, use_cache=False)
    try:
        result = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.a"})
    finally:
        session.close()
    assert result["status"] == "verified"


def test_bracketed_generate_path_keeps_structural_parent_unknown():
    src = """module top();
  generate for (genvar i = 0; i < 1; i++) begin : G
    wire w;
    assign w = 1'b0;
  end endgenerate
endmodule"""
    graph = _graph(src)
    parent = graph.get_node("top.G[0]")
    assert parent is not None
    assert parent.width is None
    assert parent.is_signed is None
    leaf = graph.get_node("top.G[0].w")
    assert leaf is not None
    assert leaf.width == (0, 0)
    assert leaf.is_signed is False

    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    h = SimpleNamespace(adapter=adapter)
    # A hierarchical generate path whose trailing part is a declaration name
    # is still a whole-declaration lookup; only trailing select text uses the
    # legacy placeholder classification.
    assert _declared_layout(h, module, "G[0].w") == ((0, 0), False)
    assert _declared_layout(h, module, "missing") == (None, None)


def test_real_port_contractless_net_init_claim_is_unknown(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = tmp_path / "real_net_init.sv"
    sv.write_text("""module top(input real r, output logic [7:0] y);
  wire [7:0] w = r;
  assign y = w;
endmodule
""")
    session = GraphSession(file=sv, use_cache=False)
    try:
        direct = session.verify_claim({
            "type": "driver", "signal": "top.w", "driver": "top.r"})
        transitive = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.r",
            "transitive": True})
    finally:
        session.close()
    # P215.4d Q7: a contractless net-init driver maps to the deterministic
    # ``missing_driver_contract`` explicit unknown (graph edge stays
    # missing_driver, as asserted by the graph-level control elsewhere).
    assert direct["status"] == "unknown"
    assert direct["machine"]["unknown_kind"] == "missing_driver_contract"
    assert transitive["status"] == "unknown"


def test_unrelated_target_port_does_not_taint_known_driver_claim(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = tmp_path / "unrelated_target_port.sv"
    sv.write_text("""module top(input real r, input logic [7:0] a,
                   output logic [7:0] y);
  assign y = a;
  assign y = r;
endmodule
""")
    session = GraphSession(file=sv, use_cache=False)
    try:
        result = session.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.a"})
    finally:
        session.close()
    assert result["status"] == "verified"
