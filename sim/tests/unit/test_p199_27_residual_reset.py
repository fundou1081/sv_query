"""P199.27 — residual reset-name heuristics are removed or graph-backed."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from sv_query.trace.core.analysis.audit import _role_for_node  # noqa: E402
from sv_query.trace.core.graph.models import NodeKind, SignalGraph, TraceNode  # noqa: E402
from sv_query.trace.core.sva_extractor import SVAExtractor  # noqa: E402


def test_reset_name_alone_is_not_a_role():
    node = TraceNode(id="top.rst_n", name="rst_n", module="top",
                     kind=NodeKind.SIGNAL, width=(1, 0))
    assert _role_for_node("rst_n", node) == ("data", "name_heuristic")
    node.is_reset = True
    assert _role_for_node("rst_n", node) == ("reset", "graph")


def test_effective_condition_no_longer_skips_reset_tokens():
    assert SignalGraph.compute_effective_condition("en && !rst_n") == "!rst_n"


def test_risk_score_has_no_reset_name_bonus():
    from sv_query.cli.core.semantic.trace import _calculate_risk

    reset_score = _calculate_risk(
        ["top.rst_n"], 0, "", "", set(), set(), "top.rst_n")
    data_score = _calculate_risk(
        ["top.data"], 0, "", "", set(), set(), "top.data")
    assert reset_score == data_score


def test_sva_property_keeps_reset_named_signal():
    source = '''module top(input clk, input rst_n, input a);
property p; @(posedge clk) rst_n |-> a; endproperty
assert property (p);
endmodule'''
    graph = SVAExtractor({"t.sv": source}).extract()
    assert "rst_n" in graph.properties["top.p"].signals


def test_audit_json_has_no_cdc_section():
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "audit", "-f", "sim/test_simple.sv",
         "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-300:]
    data = json.loads(proc.stdout)
    assert "cdc" not in data["sections"]
    assert "cdc" not in data["checks"]


def test_impact_suggestion_reset_branch_is_semantic_only():
    from sv_query.cli.main import _generate_suggestion

    assert "复位" not in _generate_suggestion(
        "top.rst_n", 80, "SIGNAL", {"is_reset": False})
    assert "复位" in _generate_suggestion(
        "top.rst_n", 80, "SIGNAL", {"is_reset": True})


def test_edge_sort_does_not_prioritize_reset_name():
    from sv_query.trace.core.graph.models import EdgeKind, SignalGraph, TraceEdge

    graph = SignalGraph()
    edges = [
        TraceEdge(src="a", dst="q", kind=EdgeKind.DRIVER, condition="state == DONE"),
        TraceEdge(src="b", dst="q", kind=EdgeKind.DRIVER, condition="!rst_n"),
        TraceEdge(src="c", dst="q", kind=EdgeKind.DRIVER, condition="en"),
    ]
    ordered = graph._sort_edges(edges)
    assert [e.condition for e in ordered] == ["en", "!rst_n", "state == DONE"]
