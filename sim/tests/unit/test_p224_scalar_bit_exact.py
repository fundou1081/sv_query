"""P224 B21: scalar 1-bit target projects IR at bit 0 exactly."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import ROOT, run_cli, write_sv


def _row(sv: str, sig: str) -> dict:
    return run_cli("drivers", sig, "-f", sv)["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d["id"] for d in row["drivers"]]


def test_scalar_and_zero_and_copy(tmp_path):
    sv = write_sv(tmp_path, "b21.sv", """module top(input logic a0, input logic b0,
  output logic y0, output logic y1, output logic y2);
  assign y0 = (a0 & b0) & 1'b0;
  assign y1 = a0 & b0;
  assign y2 = a0 & 1'b0;
endmodule
""")
    assert _ids(_row(sv, "top.y0")) == ["1'b0"]
    assert _row(sv, "top.y0")["driver_count"] == 1
    assert _ids(_row(sv, "top.y1")) == ["top.a0", "top.b0"]
    assert _ids(_row(sv, "top.y2")) == ["1'b0"]
    loads = run_cli("loads", "top.a0", "-f", sv)["result"]["signals"][0]
    assert [x["id"] for x in loads["loads"]] == ["top.y1"]


def test_bus_behavior_unchanged(tmp_path):
    sv = write_sv(tmp_path, "b21bus.sv", """module top(input logic [7:0] a,
  output logic [7:0] y);
  assign y = a & 8'h00;
endmodule
""")
    assert _ids(_row(sv, "top.y[0]")) == ["1'b0"]


def test_packed_member_explicit_metadata_unchanged():
    fixture = ROOT / "sim/tests/fixtures/p218/struct_member.sv"
    g = _row(str(fixture), "top.s.g")
    assert [d["id"] for d in g["drivers"]] == ["1'd1"]
    assert g["precision"] == "bit"
    f0 = _row(str(fixture), "top.s.f[0]")
    assert [d["id"] for d in f0["drivers"]] == ["top.a[0]"]
