"""P215.2.2 — always/function DRIVER edges carry ResolvedDriver."""
from pathlib import Path

import pytest

from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"
MODULES = ("m_always_comb", "m_always_ff", "m_func_ctx", "m_gen_func",
           "m_usercall", "m_ternary", "m_nested", "m_tern_gen", "m_tern_nested")


@pytest.fixture(scope="module")
def graph():
    return UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR").build_graph(use_cache=False)


def test_always_and_function_drivers_are_attached(graph):
    missing = []
    for src, dst in graph.edges():
        if not any(m in src or m in dst for m in MODULES):
            continue
        for edge in graph.get_edges(src, dst):
            if edge.kind.name == "DRIVER" and get_resolved_driver(edge) is None:
                missing.append((src, dst))
    assert missing == []


def test_multi_branch_drivers_are_not_all_direct(graph):
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
    for src in ("m_multi_branch.a", "m_multi_branch.b"):
        edge = graph.get_edge(src, "m_multi_branch.q")
        assert get_resolved_driver(edge).direct_copy is False
    edge = graph.get_edge("m_multi_branch.c", "m_multi_branch.q")
    assert get_resolved_driver(edge).direct_copy is True


def test_same_condition_source_matching(graph):
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
    for src in ("m_same_cond.a", "m_same_cond.b"):
        edge = graph.get_edge(src, "m_same_cond.q")
        assert get_resolved_driver(edge).direct_copy is False
    edge = graph.get_edge("m_same_cond.c", "m_same_cond.q")
    assert get_resolved_driver(edge).direct_copy is True


def test_shared_source_branches_use_condition_and_source(graph):
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
    a_sel = graph.get_edge("m_shared_branch.a", "m_shared_branch.q")
    assert get_resolved_driver(a_sel).condition == "sel"
    assert get_resolved_driver(a_sel).direct_copy is False
    a_else = [e for e in graph.get_edges(
        "m_shared_branch.a", "m_shared_branch.q")
        if get_resolved_driver(e).condition == "!sel"][0]
    assert get_resolved_driver(a_else).direct_copy is True
    b_sel = graph.get_edge("m_shared_branch.b", "m_shared_branch.q")
    assert get_resolved_driver(b_sel).direct_copy is False


def test_same_condition_constants_keep_their_own_value(graph):
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
    assert get_resolved_driver(graph.get_edge("1'b0", "m_same_const.q")).constants == ("1'b0",)
    assert get_resolved_driver(graph.get_edge("1'b1", "m_same_const.q")).constants == ("1'b1",)
