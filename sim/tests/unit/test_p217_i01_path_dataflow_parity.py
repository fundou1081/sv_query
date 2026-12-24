"""P217 I01 — paths --directed matches dataflow with typed-bit normalization."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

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
    for a, b in zip(path, path[1:]):
        assert contracts.has_data_edge(t.get_graph().get_edges(a, b)), (a, b)
    # Endpoint normalization is explicit: path ends at a bit node.
    assert path[0] != "top.a" or path[-1] != "top.y"


def test_non_normalized_pair_keeps_endpoints():
    t = _tracer()
    resolver = t.get_path_resolver()
    path = resolver.find_path("top.a", "top.y", directed=False)
    assert path is not None
    assert path[0] == "top.a" and path[-1] == "top.y"
