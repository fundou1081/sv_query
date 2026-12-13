"""P215.2.6 — every DRIVER edge is bound or explicitly marked."""
from pathlib import Path

from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"


def test_every_driver_edge_has_driver_and_disposition():
    tracer = UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind.name != "DRIVER":
                continue
            driver = get_resolved_driver(edge)
            assert driver is not None, (src, dst)
            assert driver.unsupported or (
                edge.src_end is not None and edge.dst_end is not None), (
                    src, dst, driver)


def test_final_stats_account_for_every_driver_edge():
    tracer = UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR")
    tracer.build_graph(use_cache=False)
    stats = tracer._endpoint_bind_stats
    assert stats.missing_driver == 0
    assert stats.skipped == 0
    assert stats.bound > 0
    assert stats.unsupported > 0
