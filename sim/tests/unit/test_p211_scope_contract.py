"""P211.1 — scoping contract matrix.

Each test is one row of the required resolver contract. Tests marked xfail are
known gaps tracked by P211.2/P211.3; they are strict so they turn red when the
gap closes and the matrix must be promoted.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from sv_query.trace.unified_tracer import UnifiedTracer

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"


@pytest.fixture(scope="module")
def graph():
    return UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR").build_graph(use_cache=False)


def _driver(graph, src, dst):
    edge = graph.get_edge(src, dst)
    assert edge is not None, (src, dst)
    assert edge.kind.name == "DRIVER"
    return edge


def test_plain_identifier(graph):
    _driver(graph, "m_plain.a", "m_plain.y")


def test_packed_range_select(graph):
    _driver(graph, "m_packed.a[3:0]", "m_packed.y")


def test_unpacked_dynamic_element(graph):
    _driver(graph, "m_array.mem[i]", "m_array.y")


def test_system_call_argument(graph):
    _driver(graph, "m_syscall.a", "m_syscall.y")


def test_user_call_argument(graph):
    _driver(graph, "m_usercall.a", "m_usercall.y")


def test_ternary_condition_and_arms(graph):
    assert _driver(graph, "m_ternary.a", "m_ternary.y").condition == "c"
    assert _driver(graph, "m_ternary.b", "m_ternary.y").condition == "!(c)"


def test_nested_ternary_conditions(graph):
    assert _driver(graph, "m_nested.a", "m_nested.y").condition == "c0 && c1"
    assert _driver(graph, "m_nested.b", "m_nested.y").condition == "c0 && !(c1)"
    assert _driver(graph, "m_nested.d", "m_nested.y").condition == "!(c0)"


def test_generate_if_scope(graph):
    _driver(graph, "m_gen_if.g.loc", "m_gen_if.y")
    assert "m_gen_if.loc" not in graph.nodes()


def test_generate_for_scope(graph):
    _driver(graph, "m_gen_for.a[0]", "m_gen_for.y[0]")
    _driver(graph, "m_gen_for.a[1]", "m_gen_for.y[1]")


def test_generate_case_scope(graph):
    _driver(graph, "m_gen_case.g.loc", "m_gen_case.y")
    assert "m_gen_case.loc" not in graph.nodes()


def test_always_comb_generate_scope(graph):
    _driver(graph, "m_always_comb.g.loc", "m_always_comb.q")
    assert "m_always_comb.loc" not in graph.nodes()


def test_always_ff_generate_scope(graph):
    _driver(graph, "m_always_ff.g.loc", "m_always_ff.q")
    assert "m_always_ff.loc" not in graph.nodes()


def test_hierarchical_reference(graph):
    _driver(graph, "m_hier.u_y", "m_hier.y")
    assert "m_hier.u_plain.y" in graph.nodes()


def test_nested_generate_always_scope(graph):
    _driver(graph, "m_nested_gen.a", "m_nested_gen.g1.loc")
    _driver(graph, "m_nested_gen.g1.loc", "m_nested_gen.q")
    assert "m_nested_gen.loc" not in graph.nodes()


def test_generate_function_argument_scope(graph):
    _driver(graph, "m_gen_func.a", "m_gen_func.g.loc")
    _driver(graph, "m_gen_func.g.loc", "m_gen_func.q")
    assert "m_gen_func.loc" not in graph.nodes()


def test_function_call_keeps_statement_context(graph):
    edge = _driver(graph, "m_func_ctx.a", "m_func_ctx.q")
    assert "en" in edge.condition and "rst_n" in edge.condition
    edge2 = _driver(graph, "m_func_ctx.a", "m_func_ctx.q2")
    assert edge2.condition == "en"


def test_generate_ternary_branch_scope(graph):
    op = "m_tern_gen.g.loc.ternary_c"
    assert graph.get_edge("m_tern_gen.c", op).kind.name == "BRANCH_CONDITION"
    assert graph.get_edge("m_tern_gen.a", op).kind.name == "BRANCH_TRUE"
    assert graph.get_edge("m_tern_gen.b", op).kind.name == "BRANCH_FALSE"
    assert graph.get_edge(op, "m_tern_gen.g.loc").kind.name == "BRANCH_RESULT"
    assert graph.get_node(op).module == "m_tern_gen"


def test_generate_ternary_shadowing(graph):
    op = "m_tern_shadow.g.loc.ternary_c"
    assert graph.get_edge("m_tern_shadow.g.c", op).kind.name == "BRANCH_CONDITION"
    assert graph.get_edge("m_tern_shadow.c", op) is None


def test_generate_ternary_ancestor_scope(graph):
    op = "m_tern_nested.g1.g2.loc.ternary_c"
    assert graph.get_edge("m_tern_nested.g1.c", op).kind.name == "BRANCH_CONDITION"
