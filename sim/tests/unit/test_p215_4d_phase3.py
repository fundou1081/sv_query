"""P215.4d Phase 3 — M4 bridge metadata/endpoints (R2) and array contract (R9)."""
from __future__ import annotations

from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.unified_tracer import UnifiedTracer


def _t(src):
    g = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    return g, SignalTracer(g)


SLICE = """module sub(input logic [7:0] a, output logic [7:0] y);
  assign y[0]=~a[0]; assign y[1]=~a[1]; assign y[2]=~a[2]; assign y[3]=~a[3];
endmodule
module top(input logic [7:0] a, output logic [7:0] y);
  sub u_sub(.a(a), .y(y[7:4]));
endmodule"""

BUS_LSB = """module sub(input logic [3:0] a, output logic [3:0] y);
  assign y = a;
endmodule
module top(input logic [7:0] a, output logic [7:0] y);
  sub u(.a(a[3:0]), .y(y[7:4]));
endmodule"""

ARRAY = """module sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; endmodule
module top(output logic [31:0] mem[0:3]); sub u(.o(mem)); endmodule"""

ARRAY_LOWER = """module sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; endmodule
module top(output logic [31:0] mem[1:4]); sub u(.o(mem)); endmodule"""

ARRAY_DESC = """module sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; endmodule
module top(output logic [31:0] mem[3:0]); sub u(.o(mem)); endmodule"""


def test_bridge_slice_metadata_and_exact():
    graph, t = _t(SLICE)
    node = graph.get_node("top.y[4]")
    assert node.width == (0, 0)
    assert node.parent == "top.y"
    assert (node.parent_bit_start, node.parent_bit_end) == (4, 4)
    assert node.bit_range == "[4]"
    assert [n.id for n in t.trace_fanin_outcome("top.y[4]", depth=1).nodes] == [
        "top.u_sub.y[0]"]
    out = t.trace_fanin_outcome("top.y[4]")
    assert [n.id for n in out.nodes] == ["top.u_sub.a[0]", "top.a[0]"]
    assert out.unknown is None


def test_bridge_bus_lsb_offset_mapping():
    _graph, t = _t(BUS_LSB)
    assert [n.id for n in t.trace_fanin_outcome("top.y[4]", depth=1).nodes] == [
        "top.u.y[0]"]
    assert [n.id for n in t.trace_fanin_outcome("top.y[4]").nodes] == [
        "top.u.a[0]", "top.a[0]"]
    assert [n.id for n in t.trace_fanin_outcome("top.y[7]").nodes] == [
        "top.u.a[3]", "top.a[3]"]


def test_array_connected_element_contract():
    graph, t = _t(ARRAY)
    element = graph.get_node("top.mem[0]")
    assert element.width == (31, 0)
    assert element.parent == "top.mem"
    assert getattr(element, "parent_bit_start", None) is None
    assert (element.extra or {}).get("array_element") is True
    assert graph.get_node("top.mem").extra.get("array_bounds") == {
        "lower": 0, "upper": 3, "count": 4, "direction": "ascending"}
    assert [n.id for n in t.trace_fanin_outcome("top.mem[0]", depth=1).nodes] == [
        "top.u.o[0]"]
    out = t.trace_fanin_outcome("top.mem[0]")
    assert [n.id for n in out.nodes] == ["top.u.o[0]", "32'd1"]
    assert t.trace_fanin_outcome("top.mem[9]").unknown.kind == "array_element_missing"


def test_array_lower_bound_mapping():
    graph, _tracer = _t(ARRAY_LOWER)
    base = graph.get_node("top.mem")
    assert base.extra.get("array_bounds") == {
        "lower": 1, "upper": 4, "count": 4, "direction": "ascending"}
    pairs = {(s, d) for s, d in graph.edges()
             for e in graph.get_edges(s, d) if e.kind.name == "CONNECTION"}
    assert ("top.u.o[0]", "top.mem[1]") in pairs
    assert ("top.u.o[3]", "top.mem[4]") in pairs
    assert "top.mem[0]" not in {n for n in graph.nodes() if "mem[" in n}


def test_array_descending_mapping():
    graph, _tracer = _t(ARRAY_DESC)
    base = graph.get_node("top.mem")
    assert base.extra.get("array_bounds") == {
        "lower": 0, "upper": 3, "count": 4, "direction": "descending"}
    pairs = {(s, d) for s, d in graph.edges()
             for e in graph.get_edges(s, d) if e.kind.name == "CONNECTION"}
    assert ("top.u.o[0]", "top.mem[3]") in pairs
    assert ("top.u.o[3]", "top.mem[0]") in pairs
