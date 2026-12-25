"""P222 A07: parameterised LHS index keeps the resolved destination identity."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import FIX, drivers, loads, verify_bit
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(name: str):
    p = FIX / name
    t = UnifiedTracer(sources={str(p): p.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def _kind(row: dict) -> str | None:
    return (row.get("query_unknown") or {}).get("kind")


def test_v1_graph_retargets_to_resolved_bit():
    graph = _graph("p1.sv")
    assert graph.get_edge("top.a", "top.y[2]") is not None
    assert graph.get_edge("top.a", "top.y[P]") is None


def test_v1_drivers_target_unknown_dep_top_a():
    row = drivers("top.y[2]", "p1.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"
    assert row["query_unknown"]["dependencies"] == ["top.a"]


def test_v1_loads_source_unknown():
    row = loads("top.a[4]", "p1.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v2_literal_control_verified():
    row = drivers("top.y[2]", "p1c.sv", "--depth", "1")
    assert row["precision"] == "bit"
    assert row.get("query_unknown") is None
    assert verify_bit("top.a[4]", "top.y[2]", "p1c.sv")["status"] == "verified"


def test_v6_literal_rhs_no_duplicate():
    row = drivers("top.y[2]", "p1litR.sv", "--depth", "1")
    assert row["precision"] == "bit"
    assert row["count"] == 1
    assert row.get("query_unknown") is None


def test_v8_symbolic_range_no_retarget():
    graph = _graph("prange.sv")
    assert graph.get_edge("top.a[5:4]", "top.y[3:2]") is not None
    assert verify_bit("top.a[4]", "top.y[2]", "prange.sv")["status"] == "unknown"
