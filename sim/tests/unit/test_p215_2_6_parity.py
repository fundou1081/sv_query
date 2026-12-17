"""P215.2.6 — every DRIVER edge is bound or explicitly marked."""
from collections import Counter
from pathlib import Path

from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"
STRUCT = """
typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din; assign p1.other = 8'hAA;
  assign p2 = p1; assign dout = p2.data;
endmodule
"""
DYNAMIC = """
module m(input logic [3:0] idx, input logic [7:0] a, output logic [7:0] q,
         output logic [7:0] r);
  always_comb q[idx] = a[0];
  always_comb r = a[idx];
endmodule
"""


def _driver_edges(graph):
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind.name == "DRIVER":
                yield edge


def _assert_dispositioned(graph):
    for edge in _driver_edges(graph):
        driver = get_resolved_driver(edge)
        assert driver is not None, edge
        if not driver.unsupported:
            assert edge.src_end is not None and edge.dst_end is not None, edge
            continue
        if driver.unsupported == "missing_driver":
            assert driver.dst_ref is None and not driver.refs
        else:
            assert edge.src_end is None and edge.dst_end is None, edge


def test_scope_driver_dispositions_account_for_every_edge():
    tracer = UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    _assert_dispositioned(graph)
    tags = Counter(get_resolved_driver(edge).unsupported
                   for edge in _driver_edges(graph))
    stats = tracer._endpoint_bind_stats
    assert stats.missing_driver == 0
    assert stats.skipped == 0
    # P215.3.2e-2 WIP (W-P1-1): the function-return edge `m_usercall.f ->
    # m_usercall.y` now re-binds with semantic endpoints, moving one edge from
    # `unresolved_source` to bound (57 -> 58); every other disposition is
    # unchanged and the invariant above proves no bound edge lacks endpoints.
    assert stats.bound == 58
    # P215.3.2f: Option A types more compilable DRIVER edges (ports/always).
    # Their synthetic bit children are explicit ``missing_driver`` edges, so
    # the count rises 8 -> 19; the accounting invariant still holds.
    assert tags == {"": 58, "function_summary": 9, "missing_driver": 19,
                    "unresolved_source": 1, "dynamic_source": 1}
    assert stats.bound + stats.unsupported == sum(tags.values())


def test_struct_driver_dispositions():
    graph = UnifiedTracer(sources={"t.sv": STRUCT}, log_level="ERROR").build_graph(
        use_cache=False)
    _assert_dispositioned(graph)
    tags = Counter(get_resolved_driver(edge).unsupported
                   for edge in _driver_edges(graph))
    # The class-1 typed BUS copy (p2 = p1) contributes 16 bit edges without a
    # semantic driver; the binder marks them explicitly, like legacy bits.
    # P215.3.2e-1 adaptation: per-leaf DriverRef metadata now carries the whole
    # member source width/base id, so the two struct-member copies bind
    # (binding_unavailable 2 -> 0, bound 4 -> 6); the missing_driver count is
    # unchanged.
    assert tags == {"": 6, "missing_driver": 16}
    # Proof the newly-bound edges follow the single applicability authority:
    # the bus member copy is typed under Option A; the coarse member output
    # copy is not.
    from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
    for src, dst, expected in (("top.din", "top.p1.data", True),
                               ("top.p2.data", "top.dout", False)):
        edge = next(e for e in graph.get_edges(src, dst)
                    if e.kind.name == "DRIVER")
        assert bool(compile_edge(graph, edge)) is expected, (src, dst)
        assert edge.precision.name in ("BUS", "COARSE"), (src, dst)


def test_dynamic_driver_dispositions():
    graph = UnifiedTracer(sources={"t.sv": DYNAMIC}, log_level="ERROR").build_graph(
        use_cache=False)
    _assert_dispositioned(graph)
    tags = Counter(get_resolved_driver(edge).unsupported
                   for edge in _driver_edges(graph))
    assert tags == {"dynamic_destination": 1, "dynamic_source": 1}
