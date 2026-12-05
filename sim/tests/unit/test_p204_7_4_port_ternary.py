"""P204.7.4 — port_ternary domain uses the explicit pass context."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.port_ternary import lower_port_ternaries
from sv_query.trace.unified_tracer import UnifiedTracer


def _tracer():
    return UnifiedTracer(sources={"p204_port.sv": """module sub(input logic [7:0] a,
  output logic [7:0] y);
  assign y = a;
endmodule
module top(input logic sel, input logic [7:0] a, b, output logic [7:0] y);
  sub u(.a(sel ? a : b), .y(y));
endmodule
"""}, log_level="ERROR")


def test_port_ternary_is_lowered_and_idempotent():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    before = graph.number_of_nodes(), graph.number_of_edges()
    assert "top.u.a" in graph._port_ternary_targets
    ctx = GraphBuildContext(graph, tracer._get_adapter())
    lower_port_ternaries(ctx)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before
    assert any(nid.endswith(".ternary_sel") for nid in graph.nodes())


def test_port_ternary_has_branch_condition_and_result_edges():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    kinds = {e.kind.name for src, dst in graph.edges() for e in graph.get_edges(src, dst)}
    assert {"BRANCH_CONDITION", "BRANCH_TRUE", "BRANCH_FALSE", "BRANCH_RESULT"} <= kinds
