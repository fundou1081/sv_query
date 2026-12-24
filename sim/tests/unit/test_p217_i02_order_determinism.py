"""P217 I02 — serialization restores true edge-insertion order."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from sv_query.trace.core.graph.models import SignalGraph  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217/packed_array.sv"


def _graph() -> SignalGraph:
    t = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def test_edge_order_survives_roundtrip():
    g = _graph()
    live = [(e.src, e.dst) for e in g._edge_sequence]
    reloaded = SignalGraph.from_dict(json.loads(json.dumps(g.to_dict())))
    assert [(e.src, e.dst) for e in reloaded._edge_sequence] == live


def test_in_edge_order_matches():
    g = _graph()
    before = list(g.predecessors("top.p"))
    after = list(SignalGraph.from_dict(g.to_dict()).predecessors("top.p"))
    assert before == after
