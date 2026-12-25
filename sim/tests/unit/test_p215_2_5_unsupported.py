"""P215.2.5 — struct/concat/function DRIVER sources are explicit."""
from pathlib import Path

from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"


def test_concat_lhs_nonconcat_compatible_exact_and_mismatch_unknown():
    from sv_query.trace.core.query.signal import SignalTracer

    ok = UnifiedTracer(sources={"t.sv": """
module top(input logic [3:0] c, output logic [1:0] a, b);
  assign {a,b} = c;
endmodule
"""}, log_level="ERROR").build_graph(use_cache=False)
    assert not any("{" in nid for nid in ok.nodes())
    tracer = SignalTracer(ok)
    for bit, expected in (("top.a[0]", "top.c[2]"), ("top.a[1]", "top.c[3]"),
                          ("top.b[0]", "top.c[0]"), ("top.b[1]", "top.c[1]")):
        out = tracer.trace_fanin_outcome(bit)
        assert [n.id for n in out.nodes] == [expected], bit

    bad = UnifiedTracer(sources={"t.sv": """
module top(input logic [1:0] c, output logic [1:0] a, b);
  assign {a,b} = c;
endmodule
"""}, log_level="ERROR").build_graph(use_cache=False)
    assert not any("{" in nid for nid in bad.nodes())
    tracer = SignalTracer(bad)
    for bit in ("top.a[0]", "top.b[1]"):
        out = tracer.trace_fanin_outcome(bit)
        assert out.nodes == ()
        assert out.unknown is not None
        assert out.unknown.kind == "unresolved_layout"


def test_struct_member_edges_carry_drivers():
    src = """
typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din; assign p1.other = 8'hAA;
  assign p2 = p1; assign dout = p2.data;
endmodule
"""
    graph = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    edge = graph.get_edge("top.p1.other", "top.p2.data")
    driver = get_resolved_driver(edge)
    assert driver is not None
    assert driver.unsupported == ""
    assert driver.direct_copy is True
    assert edge.src_end is not None
    assert edge.dst_end is not None


def test_function_summary_is_explicitly_unsupported():
    graph = UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR").build_graph(
        use_cache=False)
    driver = get_resolved_driver(graph.get_edge("m_func_ctx.a", "m_func_ctx.q"))
    assert driver.unsupported == "function_summary"
    assert driver.direct_copy is False


def test_every_driver_without_support_has_endpoints():
    graph = UnifiedTracer(files=[str(FIXTURE)], log_level="ERROR").build_graph(
        use_cache=False)
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind.name != "DRIVER":
                continue
            driver = get_resolved_driver(edge)
            if driver is not None and not driver.unsupported:
                dynamic = any(ref.dynamic for ref in driver.refs)
                dynamic_dst = driver.dst_ref is None or driver.dst_ref.dynamic
                if dynamic or dynamic_dst:
                    continue
                summary = (driver.dst_ref is not None
                           and getattr(driver.dst_ref, "id", None) != dst)
                assert edge.src_end is not None, (src, dst, driver)
                assert summary or edge.dst_end is not None, (src, dst, driver)
