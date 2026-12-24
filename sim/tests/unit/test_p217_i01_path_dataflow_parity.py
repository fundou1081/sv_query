"""P217 I01 — paths --directed matches dataflow with typed-bit normalization."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

from sv_query.trace.core.graph import contracts  # noqa: E402
from sv_query.trace.core.graph.dataflow import DataFlowGraph  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217/part_select.sv"


def _tracer() -> UnifiedTracer:
    t = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def test_paths_directed_reaches_part_select():
    t = _tracer()
    resolver = t.get_path_resolver()
    dfg = DataFlowGraph(t.get_graph(), t.get_module_graph())
    reachable = dfg.analyze("top.a", "top.y", max_paths=20).is_reachable
    path = resolver.find_path("top.a", "top.y", directed=True)
    assert reachable is True
    assert path is not None
    # Every reported hop is a real data edge; no BIT_SELECT segment.
    for a, b in zip(path, path[1:], strict=False):
        assert contracts.has_data_edge(t.get_graph().get_edges(a, b)), (a, b)
    # Endpoint normalization is explicit: path ends at a bit node.
    assert path[0] != "top.a" or path[-1] != "top.y"


def test_non_normalized_pair_keeps_endpoints():
    t = _tracer()
    resolver = t.get_path_resolver()
    path = resolver.find_path("top.a", "top.y", directed=False)
    assert path is not None
    assert path[0] == "top.a" and path[-1] == "top.y"


def test_directed_parity_sweep_minimal_3module():
    """Bounded sweep: every non-instance whole-signal pair agrees."""
    filelist = ROOT / "sim/tests/fixtures/minimal_3module/filelist.f"
    t = UnifiedTracer(filelist=str(filelist), log_level="ERROR")
    t.build_graph(use_cache=False)
    graph = t.get_graph()
    resolver = t.get_path_resolver()
    dfg = DataFlowGraph(graph, t.get_module_graph())
    instances = {i.full_path for i in t.get_instances()}
    nodes = [n for n in graph.nodes()
             if "[" not in n and n not in instances]
    mismatches = []
    for src in nodes:
        for dst in nodes:
            if src == dst:
                continue
            got = resolver.find_path(src, dst, directed=True) is not None
            want = bool(dfg.analyze(src, dst, max_paths=5).is_reachable)
            if got != want:
                mismatches.append((src, dst, got, want))
    assert not mismatches, mismatches[:10]


def test_all_directed_normalizes_part_select():
    t = _tracer()
    result = t.get_path_resolver().find_all_paths_detailed(
        "top.a", "top.y", directed=True)
    assert result.paths, "directed --all must not false-negative normalized pair"
