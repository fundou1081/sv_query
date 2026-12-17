"""P215.3.2e milestone 3.2e-1 — element/select layout + per-leaf metadata.

Covers the executable slice-1 rows E-* / N-* / K-* / STALE-SNAPSHOT /
LIVE-COARSE plus the apply_ref_layout writer and DriverRef factory controls.
"""
from __future__ import annotations

import copy

import pytest

from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.graph.endpoints import Precision, RepeatRef
from sv_query.trace.core.graph.models import SignalGraph, apply_snapshot_provenance
from sv_query.trace.core.query import verification
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    get_resolved_driver,
)
from sv_query.trace.core.semantic.scope_resolver import (
    RefMeta,
    ScopeContext,
    SelectInfo,
    resolve_expr,
)
from sv_query.trace.core.semantic_adapter import SemanticAdapter
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str) -> SignalGraph:
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _node(graph, node_id):
    return graph.get_node(node_id)


def _drivers(graph, dst):
    out = []
    for src, target in graph.edges():
        if target == dst:
            for edge in graph.get_edges(src, target):
                out.append((src, edge))
    return out


def _single_driver(graph, dst):
    rows = _drivers(graph, dst)
    assert len(rows) == 1, rows
    src, edge = rows[0]
    driver = get_resolved_driver(edge)
    assert driver is not None
    return src, edge, driver


def _resolve_rhs(src: str):
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    module = adapter.get_modules()[0]
    for assign in adapter.get_assignments(module):
        expr = assign.assignment.right
        ctx = ScopeContext.from_legacy_ctx("top", {}, module)
        return resolve_expr(expr, ctx), module, adapter
    raise AssertionError("fixture has no continuous assign")


def _declared_layout_for(src: str, name: str):
    from types import SimpleNamespace

    import sv_query.trace.core.extractors.assign_extractor as assign_ext

    _resolved, module, adapter = _resolve_rhs(src)
    return assign_ext._declared_layout(SimpleNamespace(adapter=adapter), module, name)


# ---------------------------------------------------------------- E-PACKED2

def test_e_packed2_element_select_is_element_not_bit():
    graph = _graph("""module top();
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign y = p[0];
endmodule""")
    node = _node(graph, "top.p[0]")
    assert node is not None
    assert node.width == (7, 0)
    assert node.parent == "top.p"
    src, edge, driver = _single_driver(graph, "top.y")
    assert src == "top.p[0]"
    assert edge.precision is Precision.COARSE
    assert driver.refs[0].width == (7, 0)
    assert driver.refs[0].select[:2] == ("element", 0)
    # no fabricated per-bit element path
    assert _node(graph, "top.p[0][0]") is None


# ---------------------------------------------------------------- E-PACKED3

def test_e_packed3_nested_element_is_coarse_with_parent_chain():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    assert _node(graph, "top.q[1][1]").width == (7, 0)
    assert _node(graph, "top.q[1][1]").parent == "top.q[1]"
    src, edge, driver = _single_driver(graph, "top.y")
    assert src == "top.q[1][1]"
    assert edge.precision is Precision.COARSE
    assert driver.refs[0].width == (7, 0)
    assert driver.refs[0].select[0] == "element"
    assert _node(graph, "top.q[1][1][0]") is None


# ------------------------------------------------------------ E-PACKED3-BIT

def test_e_packed3_bit_has_element_parent_chain():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1][3];
endmodule""")
    bit = _node(graph, "top.q[1][1][3]")
    assert bit is not None
    assert bit.width == (0, 0)
    assert bit.parent == "top.q[1][1]"
    assert _node(graph, "top.q[1][1]").width == (7, 0)
    assert _node(graph, "top.q[1]").width == (15, 0)
    assert _node(graph, "top.q").width == (31, 0)
    src, edge, _driver = _single_driver(graph, "top.y")
    assert src == "top.q[1][1][3]"
    assert edge.precision is Precision.BIT


# ---------------------------------------------------------------- E-RANGE3

def test_e_range3_element_repeat_stays_exact():
    graph = _graph("""module top();
  logic [7:0] a [2];
  logic [7:0] r;
  assign r = {2{a[1][3:0]}};
endmodule""")
    _src, edge, driver = _single_driver(graph, "top.r")
    assert isinstance(edge.src_end, RepeatRef)
    assert edge.src_end.signal_id == "top.a[1]"
    assert (edge.src_end.msb, edge.src_end.lsb) == (3, 0)
    assert driver.segments and driver.segments[0]["kind"] == "repeat"


# ------------------------------------------------------------ E-UNPACKED-ELEM

def test_e_unpacked_element_keeps_element_width():
    graph = _graph("""module top();
  logic [1:0][7:0] m [2];
  logic [15:0] w;
  assign w = m[0];
endmodule""")
    node = _node(graph, "top.m[0]")
    assert node.width == (15, 0)
    assert (node.extra or {}).get("array_element") is True
    assert _node(graph, "top.m[0][0]") is None


# -------------------------------------------------------- E-UNPACKED-SUBELEM

def test_e_unpacked_subelement_is_element_not_bit():
    graph = _graph("""module top();
  logic [1:0][7:0] m [2];
  logic [7:0] z;
  assign z = m[0][1];
endmodule""")
    node = _node(graph, "top.m[0][1]")
    assert node.width == (7, 0)
    assert node.parent == "top.m[0]"
    _src, edge, driver = _single_driver(graph, "top.z")
    assert edge.precision is Precision.COARSE
    assert driver.refs[0].select[0] == "element"


# ------------------------------------------------------------ E-ARRAY-SCALAR

def test_e_array_scalar_element_is_scalar():
    graph = _graph("""module top();
  logic s [2];
  logic y;
  assign y = s[0];
endmodule""")
    node = _node(graph, "top.s[0]")
    assert node.width == (0, 0)
    assert (node.extra or {}).get("array_element") is True


# --------------------------------------------------------------- E-DYNAMIC

def test_e_dynamic_select_keeps_static_result_width():
    resolved, _module, _adapter = _resolve_rhs("""module top();
  logic [1:0][1:0][7:0] q;
  logic [15:0] i;
  logic [7:0] y;
  assign y = q[i][0];
endmodule""")
    meta = {m.id: m for m in resolved.ref_meta}["top.q[i][0]"]
    assert meta.width == (7, 0)
    assert meta.dynamic is True
    assert meta.select is not None and meta.select.kind == "element"


# --------------------------------------------------------------- E-UNKNOWN

def test_e_unknown_select_is_explicit_unknown():
    graph = _graph("""module top();
  real rr [2];
  logic [7:0] y;
  assign y = rr[0];
endmodule""")
    node = _node(graph, "top.rr[0]")
    assert node is not None
    assert node.width is None
    assert node.is_signed is None


# ------------------------------------------------------------------ E-PORT

def test_e_port_select_does_not_repair_port_node():
    graph = _graph("""module top(
  input logic [1:0][7:0] p,
  output logic [7:0] y);
  assign y = p[0];
endmodule""")
    port = _node(graph, "top.p")
    assert port.is_port is True
    assert port.width == (15, 0)
    child = _node(graph, "top.p[0]")
    assert child is not None
    assert child.width == (7, 0)
    assert (child.extra or {}).get("port_derived") is None


# ------------------------------------------------------------------- E-GEN

def test_e_generate_local_select_is_canonical():
    graph = _graph("""module top();
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic [1:0][1:0][7:0] q;
  end endgenerate
  logic [7:0] y;
  assign y = g[0].q[1][1];
endmodule""")
    assert _node(graph, "top.g[0].q[1][1]").width == (7, 0)
    assert _node(graph, "top.g[0].q[1]").width == (15, 0)
    assert _node(graph, "top.g[0].q").width == (31, 0)
    assert _node(graph, "top.q") is None
    assert _node(graph, "top.q[1][1]") is None


# ---------------------------------------------------------------- E-PARENT

def test_e_bare_generate_parent_is_not_parsed_as_select():
    src = """module top();
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic [7:0] a;
  end endgenerate
  logic x;
  assign x = 1'b0;
endmodule"""
    assert _declared_layout_for(src, "g[0]") == (None, None)
    assert _declared_layout_for(src, "g[0].a") == ((7, 0), False)


# ---------------------------------------------------------------- E-CONCAT

def test_e_concat_keeps_per_leaf_metadata():
    resolved, _module, _adapter = _resolve_rhs("""module top();
  logic [7:0] a, b;
  logic [7:0] y;
  assign y = {a[0], b[1]};
endmodule""")
    meta = {m.id: m for m in resolved.ref_meta}
    assert meta["top.a[0]"].width == (0, 0)
    assert meta["top.a[0]"].select.msb == 0
    assert meta["top.b[1]"].width == (0, 0)
    assert meta["top.b[1]"].select.msb == 1
    # no expression-level width copied onto both leaves
    assert meta["top.a[0]"] is not meta["top.b[1]"]


# ----------------------------------------------------------------- E-CAST

def test_e_cast_leaf_keeps_declared_signedness():
    resolved, _module, _adapter = _resolve_rhs("""module top();
  logic signed [7:0] a;
  logic [7:0] y;
  assign y = $signed(a);
endmodule""")
    meta = {m.id: m for m in resolved.ref_meta}["top.a"]
    assert meta.width == (7, 0)
    assert meta.signed is True
    assert meta.select is None


# -------------------------------------------------------------- E-TERNARY

def test_e_ternary_arms_keep_element_and_bit_layout():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] r;
  logic sel;
  logic [7:0] y;
  assign y = sel ? q[0][0] : r[1];
endmodule""")
    by_id = {}
    for src, target in graph.edges():
        if target != "top.y":
            continue
        for edge in graph.get_edges(src, target):
            drv = get_resolved_driver(edge)
            if drv is not None and drv.refs:
                by_id[drv.refs[0].id] = drv.refs[0]
    assert by_id["top.q[0][0]"].width == (7, 0)
    assert by_id["top.q[0][0]"].select[0] == "element"
    assert by_id["top.r[1]"].width == (0, 0)
    assert by_id["top.r[1]"].select[0] == "bit"


# ------------------------------------------------------------ E-DRIVERREF

def test_e_driverref_factory_roundtrip_preserves_select_and_packed_dims():
    meta = RefMeta(id="top.q[0][0][3]", base_id="top.q[0][0]",
                   width=(0, 0), signed=False,
                   select=SelectInfo("bit", 3, 3), packed_dims=0)
    ref = DriverRef.from_meta(meta)
    assert ref.select == ("bit", 3, 3)
    assert ref.packed_dims == 0
    assert DriverRef.from_dict(ref.to_dict()) == ref

    node_fact = DriverRef.from_node_fact(
        node_id="top.q[1]", base_id="top.q", width=(15, 0), signed=False,
        array_element=False, select=("element", 1, None), packed_dims=2)
    assert DriverRef.from_dict(node_fact.to_dict()) == node_fact


def test_e_driverref_continuous_select_consumer_agrees():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    src, _edge, driver = _single_driver(graph, "top.y")
    assert driver.refs[0].id == src == "top.q[1][1]"
    assert driver.refs[0].width == (7, 0)
    assert driver.refs[0].select[0] == "element"
    assert driver.refs[0].packed_dims == 1


# ------------------------------------------------------- IDEMPOTENCE-WIDTH

def test_idempotence_width_two_builds_and_rewrite_are_noop():
    src = """module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule"""
    first = _graph(src)
    second = _graph(src)
    for node_id in ("top.q[1][1]", "top.q[1]", "top.q"):
        assert first.get_node(node_id).width == second.get_node(node_id).width

    node = first.get_node("top.q[1][1]")
    meta = RefMeta(id="top.q[1][1]", base_id="top.q[1]", width=(7, 0),
                   signed=False, select=SelectInfo("element", 1, None),
                   packed_dims=1)
    from sv_query.trace.core.semantic.layout_resolver import apply_ref_layout
    apply_ref_layout(node, meta)
    assert node.width == (7, 0)  # idempotent known rewrite
    unknown = RefMeta(id="top.q[1][1]", base_id="top.q[1]", width=None,
                      signed=None, select=SelectInfo("element", 1, None))
    apply_ref_layout(node, unknown)
    assert node.width == (7, 0)  # unknown never overwrites known


def _instrument_pass_widths(monkeypatch, node_id: str) -> dict:
    """Capture ``node_id`` width at each real pass boundary."""
    from sv_query.trace.core import bit_select_handler as bsh_mod
    from sv_query.trace.core import graph_builder as gb_mod

    records: dict[str, object] = {}

    def snap(graph, label: str) -> None:
        if graph is None:
            return
        node = graph.get_node(node_id)
        if node is not None:
            records[label] = node.width

    def wrap(cls, name: str, label: str) -> None:
        original = getattr(cls, name)

        def wrapper(self):
            snap(self.graph, label + ":before")
            out = original(self)
            snap(self.graph, label + ":after")
            return out

        monkeypatch.setattr(cls, name, wrapper)

    wrap(gb_mod.GraphBuilder, "_extract_all_nodes", "extraction")
    wrap(gb_mod.GraphBuilder, "_create_hierarchical_bit_nodes", "bit_expansion")
    wrap(gb_mod.GraphBuilder, "_expand_slice_bit_nodes", "slice_expansion")
    wrap(gb_mod.GraphBuilder, "_fix_array_element_widths", "array_pass")
    wrap(bsh_mod.BitSelectHandler, "_create_hierarchical_bit_nodes", "bit_select")
    return records


def test_idempotence_width_across_actual_pass_boundaries(monkeypatch):
    records = _instrument_pass_widths(monkeypatch, "top.q[1][1]")
    _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    assert records["extraction:after"] == (7, 0)
    for label in ("extraction:after", "bit_expansion:after",
                  "slice_expansion:after", "array_pass:after",
                  "bit_select:after"):
        assert records[label] == (7, 0), (label, records)


def test_unknown_select_stays_none_through_all_passes(monkeypatch):
    records = _instrument_pass_widths(monkeypatch, "top.rr[0]")
    graph = _graph("""module top();
  real rr [2];
  logic [7:0] y;
  assign y = rr[0];
endmodule""")
    assert graph.get_node("top.rr[0]").width is None
    assert (graph.get_node("top.rr[0]").extra or {}).get(
        "layout_source") == "unknown"
    assert records
    assert all(width is None for width in records.values()), records


def test_array_pass_does_not_backfill_unknown_child_of_known_parent(monkeypatch):
    from sv_query.trace.core import graph_builder as gb_mod
    from sv_query.trace.core.graph.models import NodeKind, SignalGraph, TraceNode

    builder = object.__new__(gb_mod.GraphBuilder)
    builder.graph = SignalGraph()
    parent = TraceNode(id="top.arr", name="arr", module="top",
                       kind=NodeKind.SIGNAL, width=(15, 0))
    parent.extra["is_array"] = True
    unknown_child = TraceNode(id="top.arr[0]", name="arr[0]", module="top",
                              kind=NodeKind.SIGNAL, width=None)
    unknown_child.extra["layout_source"] = "unknown"
    plain_child = TraceNode(id="top.arr[1]", name="arr[1]", module="top",
                            kind=NodeKind.SIGNAL, width=None)
    known_child = TraceNode(id="top.arr[2]", name="arr[2]", module="top",
                            kind=NodeKind.SIGNAL, width=(7, 0))
    for node in (parent, unknown_child, plain_child, known_child):
        builder.graph.add_trace_node(node)
    monkeypatch.setattr(gb_mod.GraphBuilder, "_mark_unpacked_arrays",
                        lambda self: None)
    gb_mod.GraphBuilder._fix_array_element_widths(builder)
    # Explicit unknown is read-only for width even with a known-width parent.
    assert unknown_child.width is None
    # An untagged known width is not a placeholder and must not be overwritten.
    assert known_child.width == (7, 0)
    # Structural duties still run; a plain placeholder still backfills.
    assert unknown_child.parent == "top.arr"
    assert unknown_child.extra.get("array_element") is True
    assert plain_child.width == (15, 0)


# ------------------------------------------------- PACKED-DIMS-ROUNDTRIP


@pytest.mark.parametrize("dims", [2, 1, 0])
def test_packed_dims_roundtrip(dims):
    ref = DriverRef(id="top.q[1]", base_id="top.q", width=(15, 0),
                    select=("element", 1, None), packed_dims=dims)
    data = ref.to_dict()
    if dims == 1:
        assert "packed_dims" not in data
    else:
        assert data["packed_dims"] == dims
    assert DriverRef.from_dict(data).packed_dims == dims


# ------------------------------------------------------- E-INTERFACE-ELEM

def test_e_interface_member_select_is_not_fabricated():
    graph = _graph("""interface ifc;
  logic [1:0][7:0] p;
endinterface
module top(ifc u_if);
  logic [7:0] y;
  assign y = u_if.p[0];
endmodule""")
    node = _node(graph, "top.u_if.p[0]")
    # Explicit member key resolves through the shared semantic type; never a
    # fabricated (1,0).  The parent member keeps its own 16-bit element layout.
    assert node is not None
    assert node.width == (7, 0)
    assert node.parent == "top.u_if.p"
    assert (node.extra or {}).get("ref_select") == "element"
    member = _node(graph, "top.u_if.p")
    assert member is not None
    assert member.width == (15, 0)
    port = _node(graph, "top.u_if")
    assert port is not None and port.is_port is True
    assert port.width is None  # whole interface port is intentionally unsupported


# ---------------------------------------------------------- E-STRUCT-ELEM

def test_e_struct_member_element_inherits_member_layout():
    graph = _graph("""module top();
  typedef struct packed { logic [1:0][7:0] a; logic [3:0] b; } s_t;
  s_t s;
  logic [7:0] y;
  assign y = s.a[0];
endmodule""")
    node = _node(graph, "top.s.a[0]")
    assert node is not None
    assert node.width == (7, 0)
    assert node.parent == "top.s.a"
    assert (node.extra or {}).get("ref_select") == "element"


# ------------------------------------------------------------ E-UNPACKED3

def test_e_unpacked3_element_address_and_width():
    graph = _graph("""module top();
  logic [7:0] m3 [2][3];
  logic [7:0] y;
  assign y = m3[0][1];
endmodule""")
    node = _node(graph, "top.m3[0][1]")
    assert node is not None
    assert node.width == (7, 0)
    assert node.parent == "top.m3[0]"
    assert _node(graph, "top.m3[0]") is not None


# ------------------------------------------------------------ CLASS3-PARITY

def test_class3_destination_readiness_is_unchanged():
    # P215.3.2f: the class-3 destination refusal moved into the endpoint
    # compiler (single applicability source); the predicate semantics are
    # unchanged, only its owner.
    from sv_query.trace.core.builder.passes.endpoint_compiler import (
        _destination_layout_refused,
    )
    from sv_query.trace.core.graph.models import EdgeKind, TraceEdge
    from sv_query.trace.core.semantic.driver_contract import (
        ResolvedDriver,
        attach_resolved_driver,
        get_resolved_driver,
    )

    def _edge(dst_ref):
        edge = TraceEdge(src="top.a", dst="top.y", kind=EdgeKind.DRIVER)
        attach_resolved_driver(edge, ResolvedDriver(dst="top.y", dst_ref=dst_ref))
        return edge

    whole = DriverRef(id="top.y", base_id="top.y", width=(7, 0),
                      packed_dims=1, array_element=False)
    unpacked_element = DriverRef(id="top.arr[0]", base_id="top.arr",
                                 width=(7, 0), packed_dims=1,
                                 array_element=True,
                                 select=("element", 0, None))
    packed_element = DriverRef(id="top.y[0]", base_id="top.y", width=(7, 0),
                               packed_dims=1, array_element=False,
                               select=("element", 0, None))
    multidim = DriverRef(id="top.y", base_id="top.y", width=(15, 0),
                         packed_dims=2, array_element=False)
    element_range = DriverRef(id="top.md[1][3:0]", base_id="top.md[1]",
                              width=(3, 0), packed_dims=1,
                              array_element=False, select=("range", 3, 0))
    assert _destination_layout_refused(get_resolved_driver(_edge(whole))) is False
    assert _destination_layout_refused(get_resolved_driver(_edge(unpacked_element))) is True
    # packed_dims "remaining dims" makes a packed element's packed_dims==1;
    # the explicit select-kind guard keeps the class-3 element-only refusal.
    assert _destination_layout_refused(get_resolved_driver(_edge(packed_element))) is True
    assert _destination_layout_refused(get_resolved_driver(_edge(multidim))) is True
    # Explicit element range stays accepted (guard must not over-refuse).
    assert _destination_layout_refused(get_resolved_driver(_edge(element_range))) is False


# ------------------------------------------- STALE-SNAPSHOT / LIVE-COARSE

def _stale_element_graph(src: str, node_id: str = "top.q[1][1]"):
    graph = _graph(src)
    payload = copy.deepcopy(graph.to_dict())
    for key in ("element_layout_authority", "expression_layout_authority"):
        payload.pop(key, None)
    for node in payload.get("nodes", []):
        if node.get("id") == node_id:
            node["width"] = [1, 0]
            node.get("extra", {}).pop("layout_source", None)
            node.get("extra", {}).pop("layout_ref", None)
            node.get("extra", {}).pop("ref_select", None)
    stale = SignalGraph.from_dict(payload)
    apply_snapshot_provenance(stale, payload)
    return stale


def test_stale_snapshot_element_claim_is_unknown():
    stale = _stale_element_graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    assert stale.legacy_element_layout is True
    assert verification._legacy_element_claim_unknown(stale, "top.q[1][1]") is True
    assert verification._claim_unknown_layout_reason(
        stale, "top.q[1][1]", "top.y", set()) != ""


def test_stale_single_level_element_with_parent_is_unknown():
    stale = _stale_element_graph("""module top();
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign y = p[0];
endmodule""", "top.p[0]")
    assert stale.get_node("top.p[0]").parent == "top.p"
    assert verification._legacy_element_claim_unknown(stale, "top.p[0]") is True
    assert verification._claim_unknown_layout_reason(
        stale, "top.y", "top.p[0]", set()) != ""


def test_stale_no_parent_select_is_covered_by_expression_marker():
    # A synthetic legacy node with no parent/array_element is not caught by the
    # element-node guard, but a selected DriverRef is caught by the expression
    # fact-family guard.  The companion no-resolved-driver test below covers
    # the older payload shape where the edge carries no DriverRef at all.
    stale = _stale_element_graph("""module top();
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign y = p[0];
endmodule""", "top.p[0]")
    node = stale.get_node("top.p[0]")
    node.parent = None
    assert verification._legacy_element_claim_unknown(stale, "top.p[0]") is False
    ref = DriverRef(id="top.p[0]", base_id="top.p", width=(1, 0),
                    select=("element", 0, None), packed_dims=1)
    assert verification._legacy_expression_claim_unknown(stale, ref) is True


def test_stale_no_resolved_driver_claim_is_unknown():
    """No-parent selected node + edge without resolved_driver must not verify."""
    src = """module top();
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign y = p[0];
endmodule"""
    graph = _graph(src)
    assert verification._claim_unknown_layout_reason(
        graph, "top.y", "top.p[0]", set()) == ""  # fresh marked graph verifies
    payload = copy.deepcopy(graph.to_dict())
    for key in ("element_layout_authority", "expression_layout_authority"):
        payload.pop(key, None)
    for node in payload.get("nodes", []):
        if node.get("id") == "top.p[0]":
            node["width"] = [1, 0]
            node["parent"] = None
            node["extra"] = {}
    for edge in payload.get("edges", []):
        if edge.get("src") == "top.p[0]" and edge.get("dst") == "top.y":
            (edge.get("extra") or {}).pop("resolved_driver", None)
    stale = SignalGraph.from_dict(payload)
    apply_snapshot_provenance(stale, payload)
    assert stale.get_node("top.p[0]").parent is None
    assert verification._driver_edge_target_refs_unknown(
        stale, "top.p[0]", "top.y") is True
    assert verification._claim_unknown_layout_reason(
        stale, "top.y", "top.p[0]", set()) != ""


def test_stale_no_resolved_driver_whole_copy_is_unknown():
    """Conservative scope: a whole-signal legacy copy is also forced unknown."""
    src = """module top();
  logic [7:0] p;
  logic [7:0] y;
  assign y = p;
endmodule"""
    graph = _graph(src)
    assert verification._claim_unknown_layout_reason(
        graph, "top.y", "top.p", set()) == ""  # fresh marked graph verifies
    payload = copy.deepcopy(graph.to_dict())
    for key in ("element_layout_authority", "expression_layout_authority"):
        payload.pop(key, None)
    for edge in payload.get("edges", []):
        if edge.get("src") == "top.p" and edge.get("dst") == "top.y":
            (edge.get("extra") or {}).pop("resolved_driver", None)
    stale = SignalGraph.from_dict(payload)
    apply_snapshot_provenance(stale, payload)
    assert verification._claim_unknown_layout_reason(
        stale, "top.y", "top.p", set()) != ""


def test_fresh_snapshot_element_claim_is_marked():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    assert graph.legacy_element_layout is False
    assert verification._legacy_element_claim_unknown(graph, "top.q[1][1]") is False


def test_live_coarse_element_has_no_bit_exact_path():
    from sv_query.trace.core.query import session_ops

    tracer = UnifiedTracer(sources={"t.sv": """module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule"""}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    _src, edge, _driver = _single_driver(graph, "top.y")
    assert edge.precision is Precision.COARSE
    for bit in range(8):
        assert _node(graph, f"top.q[1][1][{bit}]") is None
    # A bit-exact claim on the coarse element has no typed path: not verified.
    bit_claim = session_ops.verify_claim(tracer, {
        "type": "bit", "source": "top.q[1][1][0]", "target": "top.y[0]"})
    assert bit_claim["status"] != "verified"
    # The whole-element driver claim remains a correct verified coarse fact.
    driver_claim = session_ops.verify_claim(tracer, {
        "type": "driver", "signal": "top.y", "driver": "top.q[1][1]"})
    assert driver_claim["status"] == "verified"


# ------------------------------------------------------- N-* / K-* controls

def test_n_element_parent_is_materialized_not_missing():
    graph = _graph("""module top();
  logic [1:0][1:0][7:0] q;
  logic [7:0] y;
  assign y = q[1][1];
endmodule""")
    parent = _node(graph, "top.q[1]")
    assert parent is not None
    assert parent.width == (15, 0)
    assert parent.parent == "top.q"


def test_k_known_whole_multidim_copy_is_unchanged():
    graph = _graph("""module top();
  logic [1:0][7:0] p, q;
  assign q = p;
endmodule""")
    for node_id in ("top.p", "top.q"):
        node = _node(graph, node_id)
        assert node.width == (15, 0)
        assert node.is_signed is False
    assert _node(graph, "top.p[0]") is None


def test_p2c_known_whole_scalar_not_rewritten_to_none():
    """A declaration-authority (0,0) scalar survives a map-incomplete unknown."""
    from sv_query.trace.core.graph.models import NodeKind, TraceNode
    from sv_query.trace.core.semantic.layout_resolver import apply_ref_layout

    scalar = TraceNode(id="top.s", name="s", module="top",
                       kind=NodeKind.SIGNAL, width=(0, 0), is_signed=False)
    unknown = RefMeta(id="top.s", base_id="top.s", width=None, signed=None)
    apply_ref_layout(scalar, unknown)
    assert scalar.width == (0, 0)
    assert scalar.is_signed is False
