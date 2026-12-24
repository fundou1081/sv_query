"""P217 fingerprint neutrality — edge-order permutation does not move graph_sha."""
from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217/asc_zero_ext.sv"


def _tool():
    spec = importlib.util.spec_from_file_location(
        "check_graph_fingerprint", ROOT / "tools/check_graph_fingerprint.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_graph_sha_invariant_under_edge_permutation():
    t = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    tool = _tool()
    graph = t.get_graph()
    baseline = tool._sha(tool._graph_payload(graph))
    original = graph.to_dict

    def _shuffled() -> dict:
        data = original()
        random.Random(7).shuffle(data["edges"])
        return data

    graph.to_dict = _shuffled
    assert tool._sha(tool._graph_payload(graph)) == baseline
