"""P222 A07: parameterised LHS index keeps the resolved destination identity."""
from __future__ import annotations

from sim.tests.unit.p222_helpers import FIX, ROOT, drivers, loads, verify_bit
from sv_query.trace.core.graph.endpoints import BitRef, RangeRef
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


def test_v1_placeholder_node_is_dropped():
    # P2-1: the zero-degree raw placeholder must not survive the retarget.
    graph = _graph("p1.sv")
    assert "top.y[P]" not in set(graph.nodes())
    assert "top.y[2]" in set(graph.nodes())


def test_v1_retargeted_edge_has_typed_dst_end():
    # P2-2: the retargeted DRIVER edge carries a typed BitRef destination.
    graph = _graph("p1.sv")
    edge = graph.get_edge("top.a", "top.y[2]")
    assert isinstance(edge.dst_end, (BitRef, RangeRef))
    assert edge.dst_end == BitRef("top.y", 2)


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


def test_v3_ir_bearing_bit_source_not_false_exact():
    # P2-3: `a[0] & 1'b0` is constant 0; a0 must not be reported as loading y0.
    row = loads("ic.a[0]", "irconst.sv")
    ids = {n["id"] for n in row["loads"]}
    assert "ic.y0" not in ids


def test_v3_irless_bit_copy_still_exact():
    # Control: the IR-less/direct bit copy a[0]->z[0] stays an exact load.
    row = loads("ic.a[0]", "irconst.sv")
    ids = {n["id"] for n in row["loads"]}
    assert ids == {"ic.z[0]"}
    assert row.get("query_unknown") is None


def test_v5_plain_bus_copy_bit_projection_is_not_legacy_unknown():
    # Regression (canonical test_trace_profile::test_bit_fallback_metadata):
    # `pop_data_o = data_out` is a direct SignalRef IR, not an expression.  Its
    # truncating copy must not turn a bit node's fanout into a legacy unknown.
    src = str(ROOT / "sim/tests/integration/dataflow_fixtures/sync_fifo.sv")
    tracer = UnifiedTracer(files=[src], log_level="ERROR")
    tracer.build_graph(use_cache=False)
    outcome = tracer.trace_fanout_outcome("sync_fifo.data_out[3]", depth=1)
    assert outcome.unknown is None
