"""P220 B3 — structural/path/dataflow invariants (I03–I07, endpoint fields)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.core.graph.dataflow import DataFlowGraph  # noqa: E402
from sv_query.trace.core.graph.models import (  # noqa: E402
    EdgeKind,
    NodeKind,
    Precision,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p220"


def _tracer(path: Path) -> UnifiedTracer:
    t = UnifiedTracer(sources={str(path): path.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def _run(*args: str) -> dict:
    proc = subprocess.run([sys.executable, "run_cli.py", *args, "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)


def test_i03_reciprocity_unknown_neighbor_no_crash():
    out = _run("verify", "consistency", "--file",
               str(FIX / "concat_repeat.sv"), "--checks", "reciprocity",
               "--full")
    assert out.get("ok") is not False, out
    result = out["result"]
    assert result["verified"] is False
    assert result["unknown_checks"] == ["reciprocity"]


def test_i04_dedup_keeps_distinct_condition_paths():
    graph = _tracer(FIX / "cond_dedup.sv").get_graph()
    result = DataFlowGraph(graph, None).analyze("top.a", "top.y")
    assert result.paths_count >= 2, result.paths_count
    assert {"s", "t"} <= set(result.all_conditions), result.all_conditions


def test_i05_typed_dst_end_matches_edge_dst():
    corpus = sorted(p for p in (ROOT / "sim/tests/fixtures/golden_mini").iterdir()
                    if p.suffix in (".sv", ".v"))
    bad = []
    seen = 0
    for path in corpus:
        graph = _tracer(path).get_graph()
        for src, dst in graph.edges():
            for edge in graph.get_edges(src, dst):
                end = edge.dst_end
                if end is None or type(end).__name__ != "SignalRef":
                    continue
                seen += 1
                if end.id != dst or end.id not in graph.nodes():
                    bad.append((path.name, src, dst, end.id))
    assert seen > 0
    assert not bad, bad[:10]


def test_i05_binder_guards_summary_dst_end():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(id="top.a", name="a", module="top",
                                   kind=NodeKind.SIGNAL, width=(0, 0)))
    graph.add_trace_node(TraceNode(id="top.f", name="f", module="top",
                                   kind=NodeKind.SIGNAL, width=(0, 0)))
    graph.add_trace_node(TraceNode(id="top.y", name="y", module="top",
                                   kind=NodeKind.SIGNAL, width=(0, 0)))
    edge = TraceEdge(src="top.a", dst="top.f", kind=EdgeKind.DRIVER)
    from sv_query.trace.core.graph.endpoints import SignalRef
    from sv_query.trace.core.semantic.endpoint_binder import EndpointBinder
    binder = EndpointBinder()
    binder._graph = graph
    assert binder._dst_end(edge, SignalRef("top.y")) is None
    assert binder._dst_end(edge, SignalRef("top.f")).id == "top.f"
    # Missing destination node is also invalid even when the id matches.
    empty = SignalGraph()
    empty.add_trace_node(TraceNode(id="top.a", name="a", module="top",
                                   kind=NodeKind.SIGNAL, width=(0, 0)))
    binder._graph = empty
    assert binder._dst_end(edge, SignalRef("top.f")) is None


def test_i05_version88_content_change_evidence():
    """The guard actually removes 14 mismatched dst_end values in two fixtures."""
    from sv_query.trace.core.endpoint_binding import binding_for_ref
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver

    names = ("golden_dataflow_27_generate_loop.sv",
             "golden_dataflow_29_generate_for_chain.sv")
    cleared = []
    for name in names:
        graph = _tracer(ROOT / "sim/tests/fixtures/golden_mini" / name).get_graph()
        for src, dst in graph.edges():
            for edge in graph.get_edges(src, dst):
                driver = get_resolved_driver(edge)
                if driver is None or driver.dst_ref is None:
                    continue
                binding = binding_for_ref(driver.dst_ref)
                end_id = getattr(getattr(binding, "end", None), "id", None)
                if end_id is not None and end_id != dst and edge.dst_end is None:
                    cleared.append((name, src, dst, end_id))
    assert len(cleared) == 14, cleared


def test_i06_duplicate_predicate_keeps_endpoint_precision():
    graph = SignalGraph()
    for nid in ("top.a", "top.y"):
        graph.add_trace_node(TraceNode(id=nid, name=nid, module="top",
                                       kind=NodeKind.SIGNAL, width=(0, 0)))
    base = dict(src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
                assign_type="assign", condition="", expression="a")
    graph.add_trace_edge(TraceEdge(**base, precision=Precision.BIT))
    graph.add_trace_edge(TraceEdge(**base, precision=Precision.COARSE))
    assert len(graph.get_edges("top.a", "top.y")) == 2


def test_i07_json_roundtrip_value_idempotent():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(id="top.n", name="n", module="top",
                                   kind=NodeKind.SIGNAL, width=(0, 0), extra={"width": (0, 0)}))
    graph._func_info["f"] = (3, 0)
    data = graph.to_dict()
    assert data["nodes"][0]["extra"]["width"] == [0, 0]
    assert data["func_info"]["f"] == [3, 0]
    assert SignalGraph.from_json(json.dumps(data)).to_dict() == data


def test_i01_all_and_canonical_endpoint_fields():
    fixture = str(ROOT / "sim/tests/fixtures/p217/part_select.sv")
    result = _run("paths", "top.a", "top.y", "--all", "--directed",
                  "--file", fixture)
    assert result["all_paths_schema"] == "node_id_lists"
    assert len(result["all_paths_endpoints"]) == result["count"]
    for item in result["all_paths_endpoints"]:
        assert set(item) == {"path_src", "path_dst", "endpoint_normalized"}
    can = _run("paths", "top.a", "top.y", "--canonical", "--directed",
               "--file", fixture)
    assert "path_src" in can and "path_dst" in can
    assert "endpoint_normalized" in can
