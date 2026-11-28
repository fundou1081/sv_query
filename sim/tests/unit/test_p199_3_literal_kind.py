"""P199.3 — verification classifies literals by semantic NodeKind.CONST."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge, TraceNode
from sv_query.trace.core.query.consistency import _check_reciprocity, _is_literal_node

ROOT = Path(__file__).resolve().parents[3]


class _FakeTracer:
    def __init__(self, graph):
        self.graph = graph

    def trace_fanin(self, nid, **kwargs):
        return [self.graph.get_node(s) for s, _ in self.graph.edges()
                if _ == nid and self.graph.get_node(s) is not None]

    def trace_fanout(self, nid, **kwargs):
        # Deliberately asymmetric: the CONST must be excluded semantically,
        # otherwise this becomes a fanin_not_reciprocal violation.
        return []


def _graph_with_x_literal():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(id="top.q", name="q", module="top",
                                   kind=NodeKind.REG, width=(31, 0)))
    graph.add_trace_node(TraceNode(id="32'dx", name="32'dx", module="top",
                                   kind=NodeKind.CONST, width=(31, 0)))
    graph.add_trace_edge(TraceEdge(src="32'dx", dst="top.q",
                                   kind=EdgeKind.DRIVER))
    return graph


def test_semantic_const_is_literal_even_when_id_has_x():
    graph = _graph_with_x_literal()
    assert _is_literal_node(graph, "32'dx") is True
    assert _is_literal_node(graph, "top.q") is False


def test_x_literal_does_not_create_false_reciprocity_violation():
    graph = _graph_with_x_literal()
    result = _check_reciprocity(_FakeTracer(graph), graph, ["top.q"], max_nodes=10)
    assert result["violations"] == []


def test_cli_x_literal_consistency_is_green(tmp_path):
    sv = tmp_path / "x_literal.sv"
    sv.write_text(
        "module top(input logic clk, output logic [31:0] q);\n"
        "  always_ff @(posedge clk) q <= 32'dx;\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "consistency",
         "--checks", "reciprocity", "--full", "-f", str(sv), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    result = json.loads(proc.stdout)["result"]
    assert result["verified"] is True
    assert result["total_violations"] == 0
