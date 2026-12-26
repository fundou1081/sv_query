"""P212.4b — typed layout parity probes for the remaining bit contracts."""
from __future__ import annotations

from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src):
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    return tracer


def _ids(tracer, sig, kind="fanin"):
    return {n.id for n in getattr(tracer, f"trace_{kind}")(sig)}


def test_pure_bus_port_connection_bit_query_is_exact(monkeypatch):
    tr = _build(monkeypatch, """
module sub(input [7:0] a, output [7:0] y);
  assign y = a;
endmodule
module top(input [7:0] a, output [7:0] y);
  sub u_sub(.a(a), .y(y));
endmodule""")
    # [P215.6 P215.4e authoritative] typed CONNECTION record => exact bit chain
    assert _ids(tr, "top.y[3]") == {"top.a[3]", "top.u_sub.a[3]"}


def test_lhs_slice_fanout_is_bitwise(monkeypatch):
    tr = _build(monkeypatch, """
module top(input [3:0] a, output [7:0] y);
  assign y[7:4] = a;
endmodule""")
    assert _ids(tr, "top.a[1]", kind="fanout") == {"top.y[5]"}


def test_expression_load_is_bitwise(monkeypatch):
    tr = _build(monkeypatch, """
module top(input [7:0] a, b, output y);
  wire [7:0] s;
  assign s = a & b;
  assign y = s[3];
endmodule""")
    # Q03 materializes the mapped source bit; the expression load is exact.
    assert _ids(tr, "top.a[3]", kind="fanout") == {"top.s[3]", "top.y"}


def test_struct_member_bit_layout(monkeypatch):
    tr = _build(monkeypatch, """
module top(input [7:0] a, output y);
  typedef struct packed { logic [7:0] addr; logic [7:0] data; } pkt_t;
  pkt_t p;
  assign p.addr = a;
  assign y = p.addr[3];
endmodule""")
    ids = _ids(tr, "top.y")
    # [P215.6 F1 re-pin] Typed member facts are canonical: the struct-member
    # copy materializes exact a[3] (old coarse-only "top.a" expectation was the
    # post-P215.3.2g state, superseded by F1 typed bit production).
    assert "top.p.addr[3]" in ids
    assert "top.a[3]" in ids
