"""P224 B06: in-result-width shift fill constants."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


def _row(sv: str, sig: str) -> dict:
    return run_cli("drivers", sig, "-f", sv)["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d["id"] for d in row["drivers"]]


def test_shift_fill_constants_and_in_range_sources(tmp_path):
    sv = write_sv(tmp_path, "b06.sv", """module top(input logic [7:0] a,
  output logic [7:0] yshl, output logic [7:0] yshr);
  assign yshl = a << 2;
  assign yshr = a >> 2;
endmodule
""")
    for sig in ("top.yshl[0]", "top.yshl[1]", "top.yshr[7]"):
        row = _row(sv, sig)
        assert _ids(row) == ["1'b0"]
        assert row["count"] == 1
        assert row["driver_count"] == 1
        assert row["driver_conflict"] == "none"
        assert "query_unknown" not in row
    assert _ids(_row(sv, "top.yshl[2]")) == ["top.a[0]"]
    assert _ids(_row(sv, "top.yshr[0]")) == ["top.a[2]"]


def test_signed_arithmetic_right_sign_fill(tmp_path):
    sv = write_sv(tmp_path, "b06sign.sv", """module top(input logic signed [7:0] a,
  output logic signed [7:0] y);
  assign y = a >>> 2;
endmodule
""")
    row = _row(sv, "top.y[7]")
    assert _ids(row) == ["top.a[7]"]


def test_query_local_const_consumers(tmp_path):
    sv = write_sv(tmp_path, "b06c.sv", """module top(input logic [7:0] a,
  output logic [7:0] yshl);
  assign yshl = a << 2;
endmodule
""")
    profile = run_cli("trace", "profile", "top.yshl[0]", "-f", sv)
    assert profile["ok"] is True
    ev = run_cli("drivers", "top.yshl[0]", "-f", sv, "--evidence")
    row = ev["result"]["signals"][0]
    assert _ids(row) == ["1'b0"]


def test_dynamic_shift_stays_explicit_unknown(tmp_path):
    sv = write_sv(tmp_path, "b06dyn.sv", """module top(input logic [7:0] a,
  input logic [2:0] s, output logic [7:0] y);
  assign y = a << s;
endmodule
""")
    row = _row(sv, "top.y[0]")
    assert row.get("query_unknown") is not None
