"""P224 B01: chain-mismatch dynamic-index child classifies explicit dynamic_index."""
from __future__ import annotations

import json

from sim.tests.unit.p223_helpers import ROOT, run_cli

MIN_ARBITER = str(ROOT / "sim/tests/fixtures/minimal_arbiter/filelist.f")


def test_dynamic_loads_explicit_dynamic_index_unknown():
    for args in (("--depth", "1"), ()):
        data = run_cli("loads", "req_i", "--filelist", MIN_ARBITER, *args)
        row = data["result"]["signals"][0]
        assert row["precision"] == "unknown"
        assert row["count"] == 0
        assert (row.get("query_unknown") or {}).get("kind") == "dynamic_index"
        assert not (row["count"] == 0 and row["precision"] == "bus"
                    and row.get("query_unknown") is None)


def test_dynamic_child_classification_and_consistency():
    from sv_query.trace.core.query import session_ops
    from sv_query.trace.core.query.query_provenance import classify_node
    from sv_query.trace.unified_tracer import UnifiedTracer

    tracer = UnifiedTracer(filelist=MIN_ARBITER, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    graph = tracer.get_graph()
    node_id = "sm2cluster_arb.arb_inst.req_i[ptr]"
    layout = classify_node(graph, node_id)
    assert layout.precision == "unknown"
    assert layout.unknown is not None
    assert layout.unknown.kind == "dynamic_index"
    _, reason = session_ops._consistency_signal_target(graph, node_id)
    assert reason == "dynamic_index"


def test_q05_static_sibling_exact_and_dynamic_unknown(tmp_path):
    fixture = ROOT / "sim/tests/fixtures/p218/dyn_sibling.sv"
    static = run_cli("drivers", "top.z", "-f", str(fixture))["result"]["signals"][0]
    assert [d["id"] for d in static["drivers"]] == ["top.mem[1]"]
    assert static["dynamic_index"] is False
    assert static["precision"] == "bus"
    dynamic = run_cli("drivers", "top.y", "-f", str(fixture))["result"]["signals"][0]
    assert dynamic["dynamic_index"] is True
    assert dynamic["precision"] == "unknown"


def test_golden_fanin_2signals_mem_driver_no_query_unknown():
    golden = json.loads(
        (ROOT / "sim/tests/golden/trace_batch/fanin_2signals.json").read_text())
    rows = [s for s in golden["result"]["signals"]
            if any(d.get("id", "").endswith(".mem")
                   for d in s.get("drivers", []))]
    assert rows, "golden fixture should contain uart_top.rx_fifo.mem driver"
    row = rows[0]
    assert "query_unknown" not in row
    mem = next(d for d in row["drivers"]
               if d.get("id", "").endswith(".mem"))
    assert mem["precision"] == "unknown"
    assert mem["dynamic_index"] is True
    assert "query_unknown" not in mem


def test_generic_marker_only_dynamic_keeps_unknown_none():
    from sv_query.trace.core.query.query_provenance import classify_node
    from sv_query.trace.unified_tracer import UnifiedTracer

    fixture = ROOT / "sim/tests/fixtures/p218/dyn_sibling.sv"
    tracer = UnifiedTracer(sources={str(fixture): fixture.read_text()},
                           log_level="ERROR")
    tracer.build_graph(use_cache=False)
    graph = tracer.get_graph()
    layouts = [classify_node(graph, n) for n in graph.nodes()]
    generic = [layout for layout in layouts
               if layout.marker_kind == "dynamic_index"
               and layout.unknown is None]
    assert generic, "expected generic marker-only dynamic node"
