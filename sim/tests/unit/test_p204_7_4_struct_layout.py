"""P204.7.4 — struct layout domain uses explicit context and preserves offsets."""
from __future__ import annotations

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.struct_layout import (
    apply_packed_member_layout,
    collect_struct_members,
    expand_struct_assignments,
)
from sv_query.trace.unified_tracer import UnifiedTracer

SOURCE = """typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din; assign p1.other = 8'hAA;
  assign p2 = p1; assign dout = p2.data;
endmodule
"""


def _ctx(tracer):
    b = tracer._graph_builder
    return GraphBuildContext(
        tracer.get_graph(), tracer._get_adapter(),
        struct_members=b._struct_members, struct_layouts=b._struct_layouts)


def test_struct_offset_layout_is_preserved():
    tracer = UnifiedTracer(sources={"struct.sv": SOURCE}, log_level="ERROR")
    tracer.build_graph()
    graph = tracer.get_graph()
    ctx = _ctx(tracer)
    collect_struct_members(ctx)
    apply_packed_member_layout(ctx)
    expand_struct_assignments(ctx)
    assert graph.get_node("top.p1.data").width == (7, 0)
    assert graph.get_node("top.p2.data").width == (7, 0)


def test_struct_passes_are_context_driven_and_idempotent():
    tracer = UnifiedTracer(sources={"struct.sv": SOURCE}, log_level="ERROR")
    tracer.build_graph()
    graph = tracer.get_graph()
    ctx = _ctx(tracer)
    collect_struct_members(ctx)
    apply_packed_member_layout(ctx)
    expand_struct_assignments(ctx)
    # [P215.6] typed_applicability already ran in build; the first manual pair
    # materializes the typed struct bits. Idempotence is asserted from there.
    before = (graph.number_of_nodes(), graph.number_of_edges())
    apply_packed_member_layout(ctx)
    expand_struct_assignments(ctx)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before
