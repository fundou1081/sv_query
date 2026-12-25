"""P215.3.2e milestone 3.2e-2 — function/task/always/struct/class-property layout.

Covers F-* / A-* / S-MEMBER / C-PROP-* plus negative controls and the
STALE-SNAPSHOT-PROC (P2-E) consuming-rule control.
"""
from __future__ import annotations

import copy

from sv_query.trace.core.graph.models import (
    EdgeKind,
    SignalGraph,
    apply_snapshot_provenance,
)
from sv_query.trace.core.query import verification
from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str) -> SignalGraph:
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _node(graph, node_id):
    return graph.get_node(node_id)


def _driver_between(graph, src, dst):
    for edge in graph.get_edges(src, dst):
        driver = get_resolved_driver(edge)
        if driver is not None:
            return driver
    return None


def _edge_between(graph, src, dst):
    return next(iter(graph.get_edges(src, dst)), None)


def _assert_bound(edge):
    assert edge is not None
    assert edge.src_end is not None, f"unbound src_end on {edge.src}->{edge.dst}"
    driver = get_resolved_driver(edge)
    # A function/summary edge names an outer destination; it must not carry a
    # false typed dst_end (P220 I05), so None is the contract for that shape.
    summary = (driver is not None and driver.dst_ref is not None
               and getattr(driver.dst_ref, "id", None) != edge.dst)
    if not summary:
        assert edge.dst_end is not None, (
            f"unbound dst_end on {edge.src}->{edge.dst}")
    assert edge.precision is not None, f"unbound precision on {edge.src}->{edge.dst}"


FUNC = "  function automatic [7:0] f(input logic [7:0] x); f = x + 1; endfunction\n"


# ----------------------------------------------------------------- F-RETURN

def test_f_return_packed_layout():
    graph = _graph("""module top(input logic [7:0] a, output logic [7:0] y);
""" + FUNC + """  assign y = f(a);
endmodule""")
    node = _node(graph, "top.f")
    assert node is not None
    assert node.width == (7, 0)
    assert node.extra.get("layout_source") == "semantic"
    assert node.extra.get("procedural_layout") == "function_return"
    driver = _driver_between(graph, "top.f", "top.y")
    assert driver is not None
    assert driver.unsupported == ""
    assert driver.refs and driver.refs[0].width == (7, 0)
    assert driver.refs[0].id == "top.f"
    _assert_bound(_edge_between(graph, "top.f", "top.y"))


def test_f_return_signed_survives():
    graph = _graph(
        "module top(input logic signed [7:0] a, output logic signed [7:0] y);\n"
        "  function automatic signed [7:0] f(input logic signed [7:0] x);"
        " f = x + 1; endfunction\n"
        "  assign y = f(a);\nendmodule")
    node = _node(graph, "top.f")
    assert node.width == (7, 0)
    assert node.is_signed is True
    driver = _driver_between(graph, "top.f", "top.y")
    assert driver is not None and driver.refs[0].signed is True


def test_f_return_scalar_is_semantic_zero_zero():
    graph = _graph("""module top(input logic a, output logic y);
  function automatic f(input logic x); f = x; endfunction
  assign y = f(a);
endmodule""")
    node = _node(graph, "top.f")
    assert node.width == (0, 0)
    assert node.is_signed is False
    assert node.extra.get("layout_source") == "semantic"


def test_f_return_unknown_is_explicit_none():
    graph = _graph("""module top(input real a, output real y);
  function automatic real f(input real x); f = x; endfunction
  assign y = f(a);
endmodule""")
    node = _node(graph, "top.f")
    assert node is not None
    assert node.width is None
    assert node.is_signed is None
    assert node.extra.get("layout_source") == "unknown"


# ------------------------------------------------------------------- F-ARGS

def test_f_args_formal_layout_and_summary_edge():
    graph = _graph("""module top(input logic [7:0] a, output logic [7:0] y);
  function automatic [7:0] f(input logic [7:0] x);
    if (x[0]) f = x + 1; else f = x - 1;
  endfunction
  assign y = f(a);
endmodule""")
    formal = _node(graph, "top.f.x")
    assert formal is not None
    assert formal.width == (7, 0)
    assert formal.extra.get("procedural_layout") == "formal_arg"
    assert formal.extra.get("formal_of") == "top.f"
    assert _node(graph, "top.x") is None
    summary = _driver_between(graph, "top.a", "top.f")
    assert summary is not None
    assert summary.refs and summary.refs[0].width == (7, 0)
    _assert_bound(_edge_between(graph, "top.a", "top.f"))


# --------------------------------------------------------------- F-GEN-FUNC

def test_f_gen_func_scope_resolved_and_canonical():
    graph = _graph("""module top(input logic [7:0] a, output logic [7:0] y);
  generate if (1) begin : g
    function automatic [7:0] f(input logic [7:0] x); f = x + 1; endfunction
    assign y = f(a);
  end
  endgenerate
endmodule""")
    ret = _node(graph, "top.g.f")
    assert ret is not None
    assert ret.width == (7, 0)
    assert _node(graph, "top.f") is None
    assert _driver_between(graph, "top.a", "top.g.f") is not None
    ret_driver = _driver_between(graph, "top.g.f", "top.y")
    assert ret_driver is not None
    assert ret_driver.refs and ret_driver.refs[0].id == "top.g.f"
    assert ret_driver.refs[0].width == (7, 0)
    _assert_bound(_edge_between(graph, "top.g.f", "top.y"))
    _assert_bound(_edge_between(graph, "top.a", "top.g.f"))


def test_f_gen_func_formal_layout():
    graph = _graph("""module top(input logic [7:0] a, output logic [7:0] y);
  generate if (1) begin : g
    function automatic [7:0] f(input logic [7:0] x);
      if (x[0]) f = x + 1; else f = x - 1;
    endfunction
    assign y = f(a);
  end
  endgenerate
endmodule""")
    assert _node(graph, "top.g.f").width == (7, 0)
    formal = _node(graph, "top.g.f.x")
    assert formal is not None
    assert formal.width == (7, 0)
    assert formal.extra.get("procedural_layout") == "formal_arg"
    assert formal.extra.get("formal_of") == "top.g.f"
    assert _node(graph, "top.x") is None


# --------------------------------------------------------------- F-TASK-OUT

def test_f_task_out_always_destination_layout():
    """F-TASK-OUT (interpretation): task output layout is the always path only.

    The pipeline does not model task formal-argument nodes (``top.i``/``top.o``);
    only the real call-site destination (``top.b``) carries layout through the
    always extractor.  This is an explicit residual, not a claimed formal layout.
    """
    graph = _graph("""module top(input logic [7:0] a);
  logic [7:0] b;
  task automatic t(input logic [7:0] i, output logic [7:0] o); o = i; endtask
  always_comb t(a, b);
endmodule""")
    driver = _driver_between(graph, "top.a", "top.b")
    assert driver is not None
    assert driver.refs and driver.refs[0].width == (7, 0)
    edge = _edge_between(graph, "top.a", "top.b")
    if driver.unsupported == "":
        _assert_bound(edge)
    else:
        assert edge.src_end is None and edge.dst_end is None
    # task output is the always destination, not a function return id, and no
    # task formal-argument nodes are fabricated.
    assert _node(graph, "top.t") is None
    assert _node(graph, "top.i") is None
    assert _node(graph, "top.o") is None


# ----------------------------------------------------------------- A-WHOLE

def test_a_whole_destination_layout():
    graph = _graph("""module top(input logic [7:0] a);
  logic [7:0] b;
  always_comb b = a;
endmodule""")
    assert _node(graph, "top.b").width == (7, 0)


# -------------------------------------------------------------- A-SELECTED

def test_a_selected_destination_parent_chain():
    graph = _graph("""module top(input logic [1:0][1:0][7:0] q, output logic [3:0] b);
  always_comb b[3:0] = q[0][0][3:0];
endmodule""")
    assert _node(graph, "top.b[3:0]").width == (3, 0)
    assert _node(graph, "top.q[0][0][3:0]").width == (3, 0)
    assert _node(graph, "top.q[0][0]").width == (7, 0)
    assert _node(graph, "top.q[0]").width == (15, 0)


# ---------------------------------------------------------------- S-MEMBER

def test_s_member_layout_and_driverref_preserved():
    graph = _graph("""module top(input logic [7:0] din, output logic [7:0] dout);
  typedef struct packed { logic [3:0] p1; logic [3:0] p2; } pair_t;
  pair_t s;
  always_comb s.p1 = din[3:0];
  always_comb dout = s.p2;
endmodule""")
    assert _node(graph, "top.s.p2").width == (3, 0)
    driver = _driver_between(graph, "top.s.p2", "top.dout")
    assert driver is not None
    ref = driver.refs[0]
    assert ref.id == "top.s.p2"
    assert ref.width == (3, 0)
    assert ref.packed_dims == 1
    assert ref.select is None
    assert ref.array_element is False


# ---------------------------------------------------------------- C-PROP-*

def test_c_prop_semantic_layout():
    graph = _graph("""class c; logic [7:0] p; endclass
module top; c obj; endmodule""")
    node = _node(graph, "c.p")
    assert node.width == (7, 0)
    assert node.is_signed is False
    assert node.extra.get("layout_source") == "semantic"
    assert node.extra.get("procedural_layout") == "class_property"


def test_c_prop_real_reaches_none():
    graph = _graph("""class c; real r; endclass
module top; c obj; endmodule""")
    node = _node(graph, "c.r")
    assert node.width is None
    assert node.is_signed is None
    assert node.extra.get("layout_source") == "unknown"


def test_c_prop_unknown_reaches_none():
    graph = _graph("""class c; string s; endclass
module top; c obj; endmodule""")
    node = _node(graph, "c.s")
    assert node.width is None
    assert node.is_signed is None


def test_c_prop_two_builds_idempotent():
    src = """class c; logic [7:0] p; real r; logic u; endclass
module top; c obj; endmodule"""
    first = _graph(src)
    second = _graph(src)
    for cls_prop in ("c.p", "c.r", "c.u"):
        a = _node(first, cls_prop)
        b = _node(second, cls_prop)
        assert (a.width, a.is_signed) == (b.width, b.is_signed)
    assert _node(second, "c.p").width == (7, 0)
    assert _node(second, "c.r").width is None
    assert _node(second, "c.u").width == (0, 0)


# ---------------------------------------------------- negative controls

def test_n_function_return_not_one_bit():
    graph = _graph("""module top(input logic [7:0] a, output logic [7:0] y);
""" + FUNC + """  assign y = f(a);
endmodule""")
    assert _node(graph, "top.f").width != (1, 0)


def test_n_class_property_no_syntax_fallback():
    graph = _graph("""class c; logic [7:0] p; real r; endclass
module top; c obj; endmodule""")
    assert _node(graph, "c.p").width == (7, 0)  # not (0,7)
    assert _node(graph, "c.r").width is None    # not (0,0)


def test_n_task_output_not_function_summary_node():
    graph = _graph("""module top(input logic [7:0] a);
  logic [7:0] b;
  task automatic t(input logic [7:0] i, output logic [7:0] o); o = i; endtask
  always_comb t(a, b);
endmodule""")
    assert _node(graph, "top.b").width == (7, 0)
    assert _node(graph, "top.t") is None


# --------------------------------------------------- STALE-SNAPSHOT-PROC

def _stale_proc_graph(src: str, node_id: str):
    graph = _graph(src)
    payload = copy.deepcopy(graph.to_dict())
    payload.pop("procedural_layout_authority", None)
    for node in payload.get("nodes", []):
        if node.get("id") == node_id:
            node["width"] = [0, 0]
            node.get("extra", {}).pop("layout_source", None)
            node.get("extra", {}).pop("procedural_layout", None)
    stale = SignalGraph.from_dict(payload)
    apply_snapshot_provenance(stale, payload)
    return stale


def test_stale_snapshot_proc_class_property_claim_unknown():
    stale = _stale_proc_graph("""class c; logic [7:0] p; endclass
module top; c obj; endmodule""", "c.p")
    assert stale.legacy_procedural_layout is True
    assert verification._legacy_procedural_claim_unknown(stale, "c.p") is True
    assert verification._node_layout_unknown(stale, "c.p") is True


def test_stale_snapshot_proc_function_return_claim_unknown():
    stale = _stale_proc_graph("""module top(input logic [7:0] a, output logic [7:0] y);
""" + FUNC + """  assign y = f(a);
endmodule""", "top.f")
    assert stale.legacy_procedural_layout is True
    assert verification._legacy_procedural_claim_unknown(stale, "top.f") is True


def test_fresh_procedural_marker_is_not_legacy():
    graph = _graph("""class c; logic [7:0] p; endclass
module top; c obj; endmodule""")
    assert graph.legacy_procedural_layout is False
    assert graph.procedural_layout_authority == "p215.3.2e-proc-v1"
    assert verification._legacy_procedural_claim_unknown(graph, "c.p") is False


# ------------------------------------- endpoint/disposition invariant (P1-1)

def test_driver_disposition_invariant_function_fixtures():
    """No DRIVER edge may claim no unsupported reason while unbound (P1-1)."""
    fixtures = [
        """module top(input logic [7:0] a, output logic [7:0] y);
""" + FUNC + """  assign y = f(a);
endmodule""",
        """module top(input logic [7:0] a, output logic [7:0] y);
  generate if (1) begin : g
    function automatic [7:0] f(input logic [7:0] x); f = x + 1; endfunction
    assign y = f(a);
  end
  endgenerate
endmodule""",
        """module top(input logic [7:0] a, output logic [7:0] y);
  function automatic [7:0] f(input logic [7:0] x);
    if (x[0]) f = x + 1; else f = x - 1;
  endfunction
  assign y = f(a);
endmodule""",
    ]
    for src in fixtures:
        graph = _graph(src)
        for s, t in graph.edges():
            for edge in graph.get_edges(s, t):
                if edge.kind is not EdgeKind.DRIVER:
                    continue
                driver = get_resolved_driver(edge)
                assert driver is not None, (s, t)
                if driver.unsupported == "":
                    summary = (driver.dst_ref is not None
                               and getattr(driver.dst_ref, "id", None) != t)
                    assert edge.src_end is not None, (
                        f"unbound edge without disposition: {s}->{t}")
                    assert summary or edge.dst_end is not None, (
                        f"unbound edge without disposition: {s}->{t}")
                else:
                    assert edge.src_end is None and edge.dst_end is None, \
                        f"unsupported edge with partial endpoints: {s}->{t}"
