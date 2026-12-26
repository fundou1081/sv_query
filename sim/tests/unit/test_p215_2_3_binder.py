"""P215.2.3 — endpoints are written by EndpointBinder, not assign extractor."""
from sv_query.trace.core.extractors import assign_extractor
from sv_query.trace.core.graph.endpoints import LiteralRef, SignalRef
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.semantic.endpoint_binder import BindStats
from sv_query.trace.unified_tracer import UnifiedTracer

SRC = """
module top(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y,
           output logic [7:0] k);
  assign y = a + b;
  assign k = 8'h00;
endmodule
"""

DYN_SRC = """
module m(input logic [3:0] idx, output logic [7:0] q);
  always_comb q[idx] = 1'b0;
endmodule
"""


def _build():
    return UnifiedTracer(sources={"t.sv": SRC}, log_level="ERROR").build_graph(
        use_cache=False)


def test_assign_endpoints_survive_without_assign_writer():
    assert not hasattr(assign_extractor, "_attach_typed_endpoints")
    assert not hasattr(assign_extractor, "_attach_special_endpoint")
    graph = _build()
    y = graph.get_edge("top.a", "top.y")
    assert y.kind == EdgeKind.DRIVER
    assert y.src_end == SignalRef("top.a")
    assert y.dst_end == SignalRef("top.y")
    k = graph.get_edge("8'd0", "top.k")
    assert k.src_end == LiteralRef("8'd0")
    assert k.dst_end == SignalRef("top.k")


def test_binder_stats_account_for_every_driver(monkeypatch):
    tracer = UnifiedTracer(sources={"t.sv": SRC}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    stats = tracer._endpoint_bind_stats
    assert isinstance(stats, BindStats)
    # P215.4d Phase 0B: the literal net-init widening plus synthesized typed
    # child edges carry complete contracts, so 11 DRIVER edges bind (was 3).
    assert stats.bound == 11
    assert stats.missing_driver == 0


def test_dynamic_destination_is_never_bound():
    tracer = UnifiedTracer(sources={"t.sv": DYN_SRC}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    edge = graph.get_edge("1'b0", "m.q[idx]")
    assert edge is not None
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None
    assert (tracer._endpoint_bind_stats.skipped +
            tracer._endpoint_bind_stats.unsupported) >= 1
