"""P204.7.4 — bit-expansion domain uses explicit context and stays stable."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.bit_expansion import (
    create_hierarchical_bit_nodes,
    expand_bus_conn_bit_bridges,
    expand_slice_bit_nodes,
    synthesize_missing_bit_bridges,
)
from sv_query.trace.unified_tracer import UnifiedTracer


def _tracer():
    return UnifiedTracer(sources={"bits.sv": """module top(input logic [7:0] a,
  output logic [7:0] y, output logic [3:0] lo);
  assign y[3:0] = a[3:0];
  assign y[7:4] = a[7:4];
  assign lo = y[3:0];
endmodule
"""}, log_level="ERROR")


def _ctx(tracer):
    adapter = tracer._get_adapter()
    return GraphBuildContext(tracer.get_graph(), adapter,
                             root=getattr(adapter, "root", None))


def test_bit_expansion_passes_are_context_driven_and_idempotent():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    before = (graph.number_of_nodes(), graph.number_of_edges())
    ctx = _ctx(tracer)
    create_hierarchical_bit_nodes(ctx)
    expand_slice_bit_nodes(ctx)
    expand_bus_conn_bit_bridges(ctx)
    synthesize_missing_bit_bridges(ctx)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


def test_bit_expansion_preserves_slice_nodes():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    ids = set(graph.nodes())
    assert any("[3:0]" in nid for nid in ids)
    assert any("[7:4]" in nid for nid in ids)
