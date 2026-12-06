"""P204.7.4 — expression IR pass uses explicit context and stays stable."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.expression_ir import attach_expression_ir
from sv_query.trace.unified_tracer import UnifiedTracer


def _tracer():
    return UnifiedTracer(sources={"expr.sv": """module top(input logic a, b,
  output logic y, output logic [1:0] z);
  assign y = a & b;
  assign z = {a, b};
endmodule
"""}, log_level="ERROR")


def test_expression_ir_is_attached_to_edges():
    tracer = _tracer()
    tracer.build_graph()
    data = tracer.get_graph().to_dict()
    assert data["assignments"]
    assert any(edge.get("expr_id") and edge.get("assignment_id")
               for edge in data["edges"])


def test_expression_ir_pass_is_context_driven_and_idempotent():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    before = (graph.number_of_nodes(), graph.number_of_edges())
    ctx = GraphBuildContext(graph, tracer._get_adapter(),
                            instance_paths=tracer._graph_builder._instance_paths)
    attach_expression_ir(ctx)
    attach_expression_ir(ctx)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before
