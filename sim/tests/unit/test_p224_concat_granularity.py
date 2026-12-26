"""P224 B04: canonical concat granularity at whole-bus target."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


def _row(sv: str, sig: str) -> dict:
    return run_cli("drivers", sig, "-f", sv)["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d["id"] for d in row["drivers"]]


def test_concat_whole_canonical_segments(tmp_path):
    sv = write_sv(tmp_path, "b04.sv", """module top(input logic [7:0] a,
  input logic [7:0] b, output logic [7:0] y);
  assign y = {a[3:0], b[7:4]};
endmodule
""")
    row = _row(sv, "top.y")
    assert _ids(row) == ["top.a[3:0]", "top.b[7:4]"]
    assert row["count"] == 2
    assert row["driver_count"] == 2
    assert row["driver_count"] == len(set(_ids(row)))
    assert row["multi_driver"] is True
    assert row["driver_conflict"] == "possible"
    bit = _row(sv, "top.y[0]")
    assert _ids(bit) == ["top.b[4]"]


def test_literal_concat_whole_regression(tmp_path):
    sv = write_sv(tmp_path, "b04lit.sv", """module top(input logic [3:0] c, output logic [15:8] h);
  assign h = {c, 4'hA};
endmodule
""")
    row = _row(sv, "top.h")
    assert set(_ids(row)) == {"top.c", "4'd10"}
