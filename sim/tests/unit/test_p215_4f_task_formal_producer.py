"""P215.4f — typed subroutine formal frame, symbol-scope ownership, call-site.

F1 rows: task output destination is exact or explicit unknown (never false
exact-empty).  F2 rows: formal nodes are scope-qualified, typed via
``symbol_layout``, module/formal collisions stay separate, and existing
scope-correct local ids are adopted rather than duplicated.
"""
from __future__ import annotations

from sv_query.trace.core.query.query_provenance import resolve_target
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _fanin(graph, target):
    outcome = SignalTracer(graph).trace_fanin_outcome(target)
    return sorted(node.id for node in outcome.nodes), outcome.unknown


def _text(graph, node_id):
    node = graph.get_node(node_id)
    return (node.width, node.extra or {}) if node is not None else None


def test_task_formals_are_scoped_and_typed():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic copy(input [7:0] i, output logic [7:0] o);"
        " o=i; endtask always_comb copy(a,y); endmodule")
    for formal, direction in (("top.copy.i", "In"), ("top.copy.o", "Out")):
        width, extra = _text(graph, formal)
        assert width == (7, 0)
        assert extra["formal_of"] == "top.copy"
        assert extra["scope_kind"] == "formal_arg"
        assert extra["direction"] == direction
        assert extra["is_automatic"] is True
        assert extra["layout_source"] == "semantic"
    # No bare module-scoped formal owners.
    assert graph.get_node("top.i") is None
    assert graph.get_node("top.o") is None
    assert _fanin(graph, "top.y")[0] == ["top.a"]


def test_signed_formal_layout_from_symbol_layout():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " function [7:0] f(input logic signed [3:0] o); f=o; endfunction"
        " assign y=f(a); endmodule")
    node = graph.get_node("top.f.o")
    assert node is not None
    assert node.width == (3, 0)
    assert node.is_signed is True


def test_same_formal_name_in_two_subroutines_does_not_merge():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " function [7:0] f(input [7:0] x); f=x+1; endfunction"
        " function [3:0] g(input [3:0] x); g=x; endfunction"
        " assign y=f(a)+g(a[3:0]); endmodule")
    assert graph.get_node("top.f.x").width == (7, 0)
    assert graph.get_node("top.g.x").width == (3, 0)
    assert graph.get_node("top.x") is None


def test_module_signal_survives_same_name_formal():
    graph = _graph(
        "module top; logic [3:0] a; logic [3:0] x; logic [7:0] y;"
        " function [7:0] f(input logic [7:0] x);"
        " if(x[0]) f=x+1; else f=x; endfunction"
        " assign x=a[3:0]; assign y=f(a); endmodule")
    module_x = graph.get_node("top.x")
    formal_x = graph.get_node("top.f.x")
    assert module_x.width == (3, 0)
    assert "formal_of" not in (module_x.extra or {})
    assert formal_x.width == (7, 0)
    assert _fanin(graph, "top.x")[0] == ["top.a[3:0]"]


def test_existing_local_select_ids_are_adopted_not_duplicated():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " function [7:0] f(input [7:0] x);"
        " logic [7:0] tmp; tmp=x; f=tmp[0]; endfunction"
        " assign y=f(a); endmodule")
    local = graph.get_node("top.f.tmp")
    assert local is not None
    assert local.width == (7, 0)
    assert (local.extra or {})["scope_kind"] == "local"
    assert (local.extra or {})["local_of"] == "top.f"
    assert graph.get_node("top.f.tmp[0]") is not None


def test_task_output_constant_is_exact_literal():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task t(output logic [7:0] o); o=8'hAA; endtask"
        " always_comb t(y); endmodule")
    nodes, unknown = _fanin(graph, "top.y")
    assert unknown is None
    assert nodes == ["8'd170"]


def test_task_output_through_local_is_exact():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic t(input [7:0] i, output logic [7:0] o);"
        " logic [7:0] tmp; tmp=i; o=tmp; endtask"
        " always_comb t(a,y); endmodule")
    assert graph.get_node("top.t.tmp").width == (7, 0)
    assert _fanin(graph, "top.y")[0] == ["top.a"]


def test_task_output_from_module_global_is_exact():
    graph = _graph(
        "module top; logic [7:0] g,y;"
        " task automatic t(output logic [7:0] o); o=g; endtask"
        " always_comb t(y); endmodule")
    assert _fanin(graph, "top.y")[0] == ["top.g"]


def test_inout_self_update_is_explicit_unknown_not_empty():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task automatic inc(inout logic [7:0] x); x=x+1; endtask"
        " always_comb inc(y); endmodule")
    assert graph.get_node("top.inc.x").width == (7, 0)
    assert (graph.get_node("top.inc.x").extra or {})["direction"] == "InOut"
    _nodes, unknown = _fanin(graph, "top.y")
    assert unknown is not None
    assert unknown.kind == "task_formal_unmodeled"


def test_ref_self_update_is_explicit_unknown_not_empty():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task automatic t(ref logic [7:0] r); r=r+1; endtask"
        " always_comb t(y); endmodule")
    assert (graph.get_node("top.t.r").extra or {})["direction"] == "Ref"
    _nodes, unknown = _fanin(graph, "top.y")
    assert unknown is not None
    assert unknown.kind == "task_formal_unmodeled"


def test_sliced_task_actual_is_exact():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic t(input [3:0] i, output [3:0] o); o=i; endtask"
        " always_comb t(a[3:0], y[7:4]); endmodule")
    assert _fanin(graph, "top.y[7:4]")[0] == ["top.a[3:0]"]


def test_static_and_automatic_lifetime():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task static_t(input [7:0] i, output [7:0] o); o=i; endtask"
        " task automatic auto_t(input [7:0] i, output [7:0] o); o=i; endtask"
        " always_comb static_t(a,y); endmodule")
    assert (graph.get_node("top.static_t.i").extra or {})[
        "is_automatic"] is False
    assert (graph.get_node("top.auto_t.i").extra or {})[
        "is_automatic"] is True


def test_unknown_formal_target_is_not_found_without_declaration():
    graph = _graph("module top; logic [7:0] a; endmodule")
    outcome = resolve_target(graph, "top.f.x")
    assert outcome.resolution == "not_found"
    assert outcome.unknown is None


# ---------------------------------------------------------------------------
# D7 CallCompleteness authority
# ---------------------------------------------------------------------------

def _claim(tmp_path, src, signal, driver):
    from sv_query.graph_session import GraphSession

    path = tmp_path / "claim.sv"
    path.write_text(src)
    session = GraphSession(file=path, use_cache=False)
    try:
        return session.verify_claim(
            {"type": "driver", "signal": signal, "driver": driver})
    finally:
        session.close()


def test_complete_function_call_verifies_and_is_not_marked(tmp_path):
    src = ("module top; logic [7:0] a,y;"
           " function [7:0] f(input [7:0] x); f=x+1; endfunction"
           " assign y=f(a); endmodule")
    graph = UnifiedTracer(sources={"t.sv": src},
                          log_level="ERROR").build_graph(use_cache=False)
    assert (graph.get_node("top.f").extra or {})["call_completeness"] == "COMPLETE"
    assert "function_call" not in (graph.get_node("top.f").extra or {})
    assert "function_call" not in (graph.get_node("top.y").extra or {})
    result = _claim(tmp_path, src, "top.y", "top.a")
    assert result["status"] == "verified"


def test_task_call_parity_verifies_like_complete_function(tmp_path):
    src = ("module top; logic [7:0] a,y;"
           " task automatic t(input [7:0] i, output [7:0] o); o=i; endtask"
           " always_comb t(a,y); endmodule")
    result = _claim(tmp_path, src, "top.y", "top.a")
    assert result["status"] == "verified"


def test_dynamic_function_call_is_partial_unknown(tmp_path):
    src = ("module top; logic [7:0] a,y; logic [3:0] i;"
           " function [7:0] f(input [7:0] x); f=x[i]; endfunction"
           " assign y=f(a); endmodule")
    graph = UnifiedTracer(sources={"t.sv": src},
                          log_level="ERROR").build_graph(use_cache=False)
    extra = graph.get_node("top.y").extra or {}
    assert extra["call_completeness"] == "PARTIAL"
    assert extra["call_completeness_reason"] == "dynamic_index"
    result = _claim(tmp_path, src, "top.y", "top.a")
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "dynamic_index"


def test_runtime_function_call_is_partial_unknown(tmp_path):
    src = ("module top; logic [7:0] a,y;"
           " function [7:0] f(input [7:0] x); f=$random+x; endfunction"
           " assign y=f(a); endmodule")
    graph = UnifiedTracer(sources={"t.sv": src},
                          log_level="ERROR").build_graph(use_cache=False)
    extra = graph.get_node("top.y").extra or {}
    assert extra["call_completeness"] == "PARTIAL"
    assert extra["call_completeness_reason"] == "runtime_system_call"
    result = _claim(tmp_path, src, "top.y", "top.a")
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "runtime_system_call"


# ---------------------------------------------------------------------------
# D12 old-snapshot formal family
# ---------------------------------------------------------------------------

def test_fresh_snapshot_carries_formal_family_marker(tmp_path):
    import json

    from sv_query.trace.core.graph.models import (
        FORMAL_FRAME_AUTHORITY,
        SignalGraph,
        apply_snapshot_provenance,
    )

    graph = _graph("module top; logic [7:0] a,y;"
                   " function [7:0] f(input [7:0] x); f=x; endfunction"
                   " assign y=f(a); endmodule")
    path = tmp_path / "snap.json"
    graph.save_snapshot(str(path))
    data = json.loads(path.read_text())
    assert data["formal_frame_authority"] == FORMAL_FRAME_AUTHORITY
    fresh = SignalGraph.from_dict(data)
    apply_snapshot_provenance(fresh, data)
    assert fresh.legacy_formal_frame is False
    assert fresh.formal_frame_authority == FORMAL_FRAME_AUTHORITY


def test_old_snapshot_formal_target_is_family_unknown_not_not_found():
    from sv_query.trace.core.graph.models import (
        NodeKind,
        SignalGraph,
        TraceNode,
        apply_snapshot_provenance,
    )

    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.f", name="f", module="top", kind=NodeKind.SIGNAL,
        width=(7, 0), extra={"procedural_layout": "function_return"}))
    apply_snapshot_provenance(graph, {})
    assert graph.legacy_formal_frame is True
    outcome = resolve_target(graph, "top.f.x")
    assert outcome.ok is True
    assert outcome.unknown is not None
    assert outcome.unknown.kind == "legacy_snapshot_exactness_layout"


def test_task_output_formal_select_maps_to_actual_bit():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic t(input [7:0] i, output [7:0] o); o=i[0]; endtask"
        " always_comb t(a,y); endmodule")
    assert _fanin(graph, "top.y")[0] == ["top.a[0]"]
    assert graph.get_node("top.i[0]") is None


def test_task_output_local_select_maps_to_actual_bit():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic t(input [7:0] i, output [7:0] o);"
        " logic [7:0] tmp; tmp=i; o=tmp[0]; endtask"
        " always_comb t(a,y); endmodule")
    assert _fanin(graph, "top.y")[0] == ["top.a[0]"]
    assert graph.get_node("top.tmp[0]") is None
    assert graph.get_node("top.t.tmp[0]") is not None


def test_formal_frame_has_internal_subroutine_edges():
    graph = _graph(
        "module top; logic [7:0] a,y,z;"
        " task automatic copy(input [7:0] i, output [7:0] o); o=i; endtask"
        " function [7:0] f(input [7:0] x); f=x+1; endfunction"
        " always_comb copy(a,y); assign z=f(a); endmodule")
    assert _fanin(graph, "top.copy.o")[0] == ["top.copy.i"]
    assert "top.f.x" in _fanin(graph, "top.f")[0]


def test_task_call_records_completeness():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task automatic t(input [7:0] i, output [7:0] o); o=i; endtask"
        " always_comb t(a,y); endmodule")
    assert (graph.get_node("top.y").extra or {})[
        "call_completeness"] == "COMPLETE"


def test_runtime_task_output_is_explicit_unknown():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task t(output logic [7:0] o); o=$random; endtask"
        " always_comb t(y); endmodule")
    assert graph.get_node("top.y") is not None
    _nodes, unknown = _fanin(graph, "top.y")
    assert unknown is not None
    assert unknown.kind == "runtime_system_call"


def test_const_function_with_unused_argument_is_complete():
    graph = _graph(
        "module top; logic [7:0] y;"
        " function [7:0] f(input [7:0] x); f=8'h05; endfunction"
        " assign y=f(8'h1); endmodule")
    extra = graph.get_node("top.f").extra or {}
    assert extra["call_completeness"] == "COMPLETE"
    assert "function_call" not in extra


_TWO_MODULE_INDEXED = '''
module a(input logic [7:0] ai, output logic [7:0] ay);
  task automatic ta(input logic [7:0] i, output logic [7:0] o); o=i[2'd1]; endtask
  always_comb ta(ai, ay);
endmodule
module b(input logic [7:0] bi, output logic [7:0] by);
  task automatic tb(input logic [7:0] i, output logic [7:0] o); o=i[2'd1]; endtask
  always_comb tb(bi, by);
endmodule
module top(input logic [7:0] x, y, output logic [7:0] p, q);
  a ua(.ai(x), .ay(p));
  b ub(.bi(y), .by(q));
endmodule
'''


def test_indexed_literal_select_keeps_scope_and_does_not_merge_modules():
    graph = UnifiedTracer(sources={"t.sv": _TWO_MODULE_INDEXED},
                          log_level="ERROR").build_graph(use_cache=False)
    a_ay = _fanin(graph, "top.ua.ay")[0]
    b_by = _fanin(graph, "top.ub.by")[0]
    assert a_ay == ["top.ua.ai[2'b1]"]
    assert b_by == ["top.ub.bi[2'b1]"]
    assert a_ay != b_by
    # No module-unscoped formal select node is fabricated or shared.
    assert "i[2'b1]" not in graph.nodes()
    assert "i[2'd1]" not in graph.nodes()
    assert "ai[2'b1]" not in graph.nodes()
    assert "bi[2'b1]" not in graph.nodes()


def test_whole_literal_still_resolves_as_literal_control():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task t(output logic [7:0] o); o=2'd1; endtask"
        " always_comb t(y); endmodule")
    assert _fanin(graph, "top.y")[0] == ["8'd1"]
    assert graph.get_node("top.8'd1") is None


def test_unary_literal_outputs_are_evaluated_exactly():
    cases = [
        ("~0", "8'd255"),
        ("-1", "8'd255"),
        ("-8'sd1", "8'd255"),
        ("!0", "8'd1"),
        ("8'hAA", "8'd170"),
    ]
    for expr, expected in cases:
        graph = _graph(
            "module top; logic [7:0] y;"
            f" task t(output logic [7:0] o); o={expr}; endtask"
            " always_comb t(y); endmodule")
        nodes, unknown = _fanin(graph, "top.y")
        assert unknown is None, (expr, unknown)
        assert nodes == [expected], (expr, nodes)


def test_mixed_runtime_expression_is_partial_with_deps():
    graph = _graph(
        "module top; logic [7:0] a,y;"
        " task t(output logic [7:0] o); o=a+$random; endtask"
        " always_comb t(y); endmodule")
    extra = graph.get_node("top.y").extra or {}
    assert extra["call_completeness"] == "PARTIAL"
    assert extra["call_completeness_reason"] == "runtime_system_call"
    _nodes, unknown = _fanin(graph, "top.y")
    assert unknown is not None
    assert unknown.kind == "runtime_system_call"
    assert "top.a" in unknown.dependencies


def test_xz_and_partial_x_literals_preserve_raw_tokens():
    cases = [
        ("8'bx", "8'dx"),
        ("8'bz", "8'dz"),
        ("8'hx", "8'dx"),
        ("'x", "8'dx"),
        ("'z", "8'dz"),
        ("4'b10xz", "4'b10xz"),
        ("4'b101x", "4'b101x"),
    ]
    for expr, expected in cases:
        graph = _graph(
            "module top; logic [7:0] y;"
            f" task t(output logic [7:0] o); o={expr}; endtask"
            " always_comb t(y); endmodule")
        nodes, unknown = _fanin(graph, "top.y")
        assert unknown is None, (expr, unknown)
        assert nodes == [expected], (expr, nodes)
        assert nodes != ["8'd0"], expr


def test_zero_literal_remains_exact_control():
    graph = _graph(
        "module top; logic [7:0] y;"
        " task t(output logic [7:0] o); o=8'h0; endtask"
        " always_comb t(y); endmodule")
    assert _fanin(graph, "top.y")[0] == ["8'd0"]
