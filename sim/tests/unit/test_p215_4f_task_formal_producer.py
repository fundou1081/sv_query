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
    assert nodes == ["170"]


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
