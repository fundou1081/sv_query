"""P215.4d Phase 2 — M1 typed concat materialization (R1/R6)."""
from __future__ import annotations

from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.unified_tracer import UnifiedTracer


def _t(src):
    g = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    return g, SignalTracer(g)


def _fanin(t, q):
    out = t.trace_fanin_outcome(q)
    return [n.id for n in out.nodes], out.unknown


def test_concat_rhs_literal_exact_bits_and_whole():
    _g, t = _t("module top(input logic [3:0] c, output logic [15:8] h);\n"
               "  assign h = {c, 4'hA};\nendmodule")
    assert _fanin(t, "top.h[8]") == (["1'b0"], None)
    assert _fanin(t, "top.h[11]") == (["1'b1"], None)
    assert _fanin(t, "top.h[12]") == (["top.c[0]"], None)
    assert _fanin(t, "top.h[15]") == (["top.c[3]"], None)
    ids, unknown = _fanin(t, "top.h")
    assert ids == ["top.c", "4'd10"]
    assert unknown is None


def test_concat_lhs_remainder_exact():
    _g, t = _t("module top(input logic [2:0] a, input logic b,\n"
               "           output logic [3:0] y);\n"
               "  assign {y[3], y[2:0]} = {a[2:0], b};\nendmodule")
    assert _fanin(t, "top.y[0]")[0] == ["top.b"]
    assert _fanin(t, "top.y[1]")[0] == ["top.a[0]"]
    assert _fanin(t, "top.y[2]")[0] == ["top.a[1]"]
    assert _fanin(t, "top.y[3]")[0] == ["top.a[2]"]


def test_concat_wide_rhs_remainder_exact():
    _g, t = _t("module top(input logic [3:0] a, output logic [1:0] y0, y1);\n"
               "  assign {y1, y0} = {a[3:0]};\nendmodule")
    assert _fanin(t, "top.y0[0]")[0] == ["top.a[0]"]
    assert _fanin(t, "top.y0[1]")[0] == ["top.a[1]"]
    assert _fanin(t, "top.y1[0]")[0] == ["top.a[2]"]
    assert _fanin(t, "top.y1[1]")[0] == ["top.a[3]"]


def test_concat_struct_member_literal_facts():
    _g, t = _t("typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;\n"
               "module top(input logic [7:0] x, output logic [7:0] ya, yb);\n"
               "  t_t p; assign p = {x, 8'h00};\n"
               "  assign ya = p.a; assign yb = p.b;\nendmodule")
    assert _fanin(t, "top.p.a")[0] == ["top.x"]
    assert _fanin(t, "top.p.b")[0] == ["8'd0"]
    assert _fanin(t, "top.p.b[0]")[0] == ["1'b0"]
    # P0-1: packed member a[0] is parent bit 8 = x[0] (declared LSB order).
    assert _fanin(t, "top.p.a[0]")[0] == ["top.x[0]"]
    assert _fanin(t, "top.p.a[7]")[0] == ["top.x[7]"]
    assert _fanin(t, "top.p")[0] == ["top.x", "8'd0"]


def test_concat_lhs_literal_rhs_materialized():
    _g, t = _t("module top(input logic [1:0] c, output logic [1:0] a, b);\n"
               "  assign {a,b} = {2'b10, c};\nendmodule")
    assert _fanin(t, "top.a[0]") == (["1'b0"], None)
    assert _fanin(t, "top.a[1]") == (["1'b1"], None)
    assert _fanin(t, "top.b[0]") == (["top.c[0]"], None)
    assert _fanin(t, "top.b[1]") == (["top.c[1]"], None)


def test_one_bit_whole_destination_uses_whole_source_not_fabricated_bit():
    graph, t = _t("module top(input logic a, b, output logic [1:0] y);\n"
                  "  assign y = {a, b};\nendmodule")
    assert _fanin(t, "top.y[0]")[0] == ["top.b"]
    assert _fanin(t, "top.y[1]")[0] == ["top.a"]
    # Expression source bits are materialized deterministically (Q03).
    assert "top.a[0]" in graph.nodes()
    assert "top.b[0]" in graph.nodes()
