"""P222 A03: bus-level loads must aggregate direct static part-select slices."""
from __future__ import annotations

from sim.tests.unit.p222_helpers import loads


def _ids(row: dict) -> set[str]:
    return {n["id"] for n in row["loads"]}


def test_v1_static_slices_aggregate_to_bus():
    row = loads("staticsel.a", "staticsel.sv", "--depth", "1")
    assert _ids(row) == {"staticsel.y", "staticsel.z"}
    assert row.get("query_unknown") is None


def test_v11_contained_single_bit_slice_retained():
    row = loads("m.a", "mixedbit.sv", "--depth", "1")
    assert _ids(row) == {"m.y", "m.z"}


def test_v12_overlapping_slices_both_retained():
    row = loads("o.a", "overlap.sv", "--depth", "1")
    assert _ids(row) == {"o.y", "o.z"}


def test_v8_single_bit_slices_aggregate():
    row = loads("s.a", "singlebit.sv", "--depth", "1")
    assert _ids(row) == {"s.y", "s.z"}


def test_v9_depth_parity():
    d1 = loads("staticsel.a", "staticsel.sv", "--depth", "1")
    d2 = loads("staticsel.a", "staticsel.sv", "--depth", "2")
    assert _ids(d1) == _ids(d2) == {"staticsel.y", "staticsel.z"}


def test_per_bit_loads_unchanged():
    row = loads("m.a[8]", "mixedbit.sv", "--depth", "1")
    assert _ids(row) == {"m.y[0]", "m.z"}


ARRAY_MEMBER = """
module top(input logic [7:0] a, input logic clk, output logic [3:0] q, output logic z);
  logic [3:0] mem [0:1];
  assign mem[1] = a[3:0];
  assign q = mem[1];
  always_ff @(posedge clk) z <= 1'b1;
endmodule
"""


def _loads_path(sv: str, signal: str) -> dict:
    from sim.tests.unit.p222_helpers import run_cli
    return run_cli("loads", signal, "-f", sv, "--depth", "1")["result"]["signals"][0]


def test_v13_array_slice_consumer_stays_at_member_granularity(tmp_path):
    p = tmp_path / "arr.sv"
    p.write_text(ARRAY_MEMBER)
    row = _loads_path(str(p), "top.a")
    assert {n["id"] for n in row["loads"]} == {"top.mem[1]"}
    assert row.get("query_unknown") is None
    mem_row = _loads_path(str(p), "top.mem[1]")
    assert {n["id"] for n in mem_row["loads"]} == {"top.q"}


def test_v14_non_data_edge_consumer_fabricates_no_load(tmp_path):
    p = tmp_path / "arr.sv"
    p.write_text(ARRAY_MEMBER)
    row = _loads_path(str(p), "top.clk")
    assert row["loads"] == []
    assert row.get("query_unknown") is None
