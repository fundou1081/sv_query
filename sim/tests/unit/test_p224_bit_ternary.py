"""P224 B03: bit/scalar-whole ternary conditions and conflict parity."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


def _row(sv: str, sig: str, *extra: str) -> dict:
    return run_cli("drivers", sig, "-f", sv, *extra)["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d["id"] for d in row["drivers"]]


def test_bus_bit_ternary_conditions_and_conflict(tmp_path):
    sv = write_sv(tmp_path, "b03.sv", """module top(input logic en,
  input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  assign y = en ? a : b;
endmodule
""")
    bus = _row(sv, "top.y")
    assert _ids(bus) == ["top.a", "top.b"]
    assert bus["conditions"] == ["en", "!(en)"]
    assert bus["driver_conflict"] == "proven_exclusive_2state"
    bit = _row(sv, "top.y[0]")
    assert _ids(bit) == ["top.a[0]", "top.b[0]"]
    assert bit["conditions"] == ["en", "!(en)"]
    assert bit["driver_conflict"] == "proven_exclusive_2state"
    statuses = {d["condition_status"] for d in bit["drivers"]}
    assert statuses == {"conditional"}
    bit_d1 = _row(sv, "top.y[0]", "--depth", "1")
    assert _ids(bit_d1) == ["top.a[0]", "top.b[0]"]
    assert bit_d1["conditions"] == ["en", "!(en)"]


def test_scalar_whole_ternary_conditions_depth1_and_deep(tmp_path):
    sv = write_sv(tmp_path, "b03bit.sv", """module top(input logic en, input logic a,
  input logic b, output logic y);
  assign y[0] = en ? a[0] : b[0];
endmodule
""")
    for extra in (("--depth", "1"), ()):
        row = _row(sv, "top.y", *extra)
        assert _ids(row) == ["top.a[0]", "top.b[0]"]
        assert row["conditions"] == ["en", "!(en)"]
        assert row["driver_conflict"] == "proven_exclusive_2state"


def test_nested_bit_ternary_composes_like_bus(tmp_path):
    bus_sv = write_sv(tmp_path, "nest_bus.sv", """module top(input logic en, input logic en2,
  input logic [7:0] c, input logic [7:0] d, input logic [7:0] b, output logic [7:0] y);
  logic [7:0] a;
  assign a = en2 ? c : d;
  assign y = en ? a : b;
endmodule
""")
    bit_sv = write_sv(tmp_path, "nest_bit.sv", """module top(input logic en, input logic en2,
  input logic [7:0] c, input logic [7:0] d, input logic [7:0] b, output logic [7:0] y);
  logic [7:0] a;
  assign a = en2 ? c : d;
  assign y[0] = en ? a[0] : b[0];
endmodule
""")
    bus = _row(bus_sv, "top.y[0]")
    bit = _row(bit_sv, "top.y[0]")
    assert _ids(bit) == _ids(bus)
    assert bit["conditions"] == bus["conditions"]
    assert bit["driver_conflict"] == bus["driver_conflict"]
    by_id = {d["id"]: d for d in bit["drivers"]}
    assert by_id["top.c[0]"]["conditions"] == ["(en2) && (en)"]
    assert by_id["top.d[0]"]["conditions"] == ["(!(en2)) && (en)"]
