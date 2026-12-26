"""P210.2 — dynamic memory-select ids keep system-call arguments."""
from __future__ import annotations

from pathlib import Path

from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]
FILELIST = ROOT / "sim/tests/fixtures/strict_uart/filelist.f"


def test_dynamic_select_keeps_clog2_arguments():
    tracer = UnifiedTracer(filelist=str(FILELIST), log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    ids = set(graph.nodes())
    assert not any("$clog2 -" in nid for nid in ids)
    expected = "uart_top.rx_fifo.mem[wr_ptr_q[$clog2(SIZE)-1:0]]"
    assert expected in ids
    node = graph.get_node(expected)
    # [P215.6] dynamic element inherits structural SIGNAL kind; width says element.
    assert node is not None and node.kind.name == "SIGNAL"
    assert node.width == (7, 0)
    assert (node.extra or {}).get("array_element") is True
    assert (node.extra or {}).get("dynamic_element") is True
    read = graph.get_node("uart_top.rx_fifo.mem[rd_ptr_q[$clog2(SIZE)-1:0]]")
    assert read is not None and read.width == (7, 0)


GEN_CALL = """module gen_call(input logic en, input logic a, output logic y);
  if (1) begin : g
    logic loc;
    assign loc = a;
    assign y = en ? $signed(loc) : 1'b0;
  end
endmodule
"""
GEN_COND = """module gen_cond(input logic en, input logic a, output logic y);
  if (1) begin : g
    logic c;
    assign c = en;
    assign y = c ? a : 1'b0;
  end
endmodule
"""


def test_call_wrapped_ternary_uses_generate_scope(tmp_path):
    sv = tmp_path / "gen_call.sv"
    sv.write_text(GEN_CALL)
    graph = UnifiedTracer(files=[str(sv)], log_level="ERROR").build_graph(use_cache=False)
    assert graph.has_edge("gen_call.g.loc", "gen_call.y")
    assert "gen_call.loc" not in graph.nodes()


def test_generate_local_condition_is_scoped(tmp_path):
    sv = tmp_path / "gen_cond.sv"
    sv.write_text(GEN_COND)
    graph = UnifiedTracer(files=[str(sv)], log_level="ERROR").build_graph(use_cache=False)
    edge = graph.get_edge("gen_cond.a", "gen_cond.y")
    assert edge is not None
    assert edge.condition == "g.c"

