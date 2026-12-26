"""P223 deferred invariants re-pinned to P224 fixed semantic truths.

B01/B03/B05/B06/B21 are fixed in P224; these rows now assert the positive
semantic result (and keep the explicit-unknown / no-fabrication boundaries).
"""
from __future__ import annotations

from sim.tests.unit.p223_helpers import ROOT, run_cli, write_sv

MIN_ARBITER = str(ROOT / "sim/tests/fixtures/minimal_arbiter/filelist.f")


def _ids(row: dict) -> list[str]:
    return [d.get("id") or d.get("signal") for d in row.get("drivers", [])]


def _drivers_row(sv: str, signal: str) -> dict:
    data = run_cli("drivers", signal, "-f", sv)
    return data["result"]["signals"][0]


def test_b01_dynamic_read_stays_explicit_unknown():
    data = run_cli("loads", "req_i", "--filelist", MIN_ARBITER, "--depth", "1")
    row = data["result"]["signals"][0]
    kind = (row.get("query_unknown") or {}).get("kind")
    assert kind == "dynamic_index"
    assert row["precision"] == "unknown"
    assert not (row["count"] == 0 and row["precision"] == "bus"
                and row.get("query_unknown") is None)


def test_b03_bit_ternary_stays_conservatively_possible(tmp_path):
    sv = write_sv(tmp_path, "b03.sv", """module top(input logic en, input logic a,
  input logic b, output logic y);
  assign y[0] = en ? a[0] : b[0];
endmodule
""")
    row = _drivers_row(sv, "top.y")
    assert _ids(row) == ["top.a[0]", "top.b[0]"]
    assert row["driver_conflict"] == "proven_exclusive_2state"
    assert row.get("conditions") == ["en", "!(en)"]


def test_b05_constant_false_ternary_keeps_conservative_branch(tmp_path):
    sv = write_sv(tmp_path, "b05.sv", """module top(input logic a, input logic b,
  output logic y);
  assign y[0] = 1'b0 ? a[0] : b[0];
endmodule
""")
    row = _drivers_row(sv, "top.y[0]")
    assert _ids(row) == ["top.b[0]"]
    assert row["driver_conflict"] == "none"


def test_b06_shift_fill_bits_stay_empty_unknown_not_fabricated(tmp_path):
    sv = write_sv(tmp_path, "b06.sv", """module top(input logic [7:0] a,
  output logic [7:0] yshl);
  assign yshl = a << 2;
endmodule
""")
    for bit in (0, 1):
        row = _drivers_row(sv, f"top.yshl[{bit}]")
        assert _ids(row) == ["1'b0"]
        assert row["driver_count"] == 1
        assert row["precision"] == "bit"
        assert row.get("query_unknown") is None
        assert row["driver_conflict"] == "none"


def test_b21_scalar_bit_false_dependency_stays_conservative(tmp_path):
    sv = write_sv(tmp_path, "b21.sv", """module top(input logic a0, input logic b0,
  output logic y0);
  assign y0 = (a0 & b0) & 1'b0;
endmodule
""")
    row = _drivers_row(sv, "top.y0")
    assert _ids(row) == ["1'b0"]
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"
