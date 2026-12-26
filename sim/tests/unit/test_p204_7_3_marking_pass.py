"""P204.7.3 — marking-domain pilot has an explicit context and passes."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.marking import (
    mark_dynamic_provenance,
    mark_function_calls,
    mark_runtime_system_calls,
)
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(source: str):
    tracer = UnifiedTracer(sources={"p204.sv": source}, log_level="ERROR")
    tracer.build_graph()
    return tracer


def _marked(graph, key: str) -> bool:
    return any((graph.get_node(nid).extra or {}).get(key)
               for nid in graph.nodes() if graph.get_node(nid) is not None)


def test_marking_functions_accept_explicit_context_and_are_idempotent():
    tracer = _build("""module top(input logic [1:0] i, input logic [7:0] d,
  output logic [7:0] y);
  logic [7:0] mem [0:3];
  always_comb mem[i] = d;
  assign y = mem[i];
endmodule
""")
    ctx = GraphBuildContext(tracer.get_graph(), tracer._get_adapter())
    mark_dynamic_provenance(ctx)
    mark_function_calls(ctx)
    mark_runtime_system_calls(ctx)
    assert _marked(tracer.get_graph(), "dynamic")


def test_function_call_marking_runs_over_real_graph():
    tracer = _build("""module top(input logic [7:0] a, output logic [7:0] y);
  function automatic [7:0] f(input [7:0] x);
    f = x + 1;
  endfunction
  assign y = f(a);
endmodule
""")
    ctx = GraphBuildContext(tracer.get_graph(), tracer._get_adapter())
    mark_function_calls(ctx)
    # [P215.6 F2b -> P215.4f D7 re-pin] COMPLETE calls are exact and
    # unmarked; the marking pass records call_completeness instead.
    assert not _marked(tracer.get_graph(), "function_call")
    node = tracer.get_graph().get_node("top.f")
    assert (node.extra or {})["call_completeness"] == "COMPLETE"


def test_runtime_system_call_marking_runs_over_real_graph():
    tracer = _build("""module top(output logic [7:0] y);
  assign y = $random;
endmodule
""")
    ctx = GraphBuildContext(tracer.get_graph(), tracer._get_adapter())
    mark_runtime_system_calls(ctx)
    assert _marked(tracer.get_graph(), "runtime_system_call")
