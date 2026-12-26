"""P223 Q04: driver_count is distinct exact drivers excluding target/self."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


def _row(sv: str, signal: str, *extra: str) -> dict:
    data = run_cli("drivers", signal, "-f", sv, *extra)
    return data["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d.get("id") or d.get("signal") for d in row.get("drivers", [])]


def test_deep_transitive_count_three_and_multi(tmp_path):
    sv = write_sv(tmp_path, "stats.sv", """module top();
  logic [7:0] a, b, s, y;
  assign s = a & b;
  assign y = s[3];
endmodule
""")
    row = _row(sv, "top.y")
    assert row["driver_count"] == 3
    assert row["multi_driver"] is True
    assert "query_unknown" not in row


def test_bitwise_count_two(tmp_path):
    sv = write_sv(tmp_path, "stats.sv", """module top();
  logic [7:0] a, b, s, y;
  assign s = a & b;
  assign y = s[3];
endmodule
""")
    row = _row(sv, "top.s[3]")
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True


def test_direct_count_one(tmp_path):
    sv = write_sv(tmp_path, "direct.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    row = _row(sv, "top.y")
    assert row["driver_count"] == 1
    assert row["multi_driver"] is False


def test_concat_count_is_distinct_drivers(tmp_path):
    sv = write_sv(tmp_path, "concat.sv", """module top(input logic [3:0] a,
  input logic [3:0] b, output logic [7:0] y);
  assign y = {a[3:0], b[3:0]};
endmodule
""")
    row = _row(sv, "top.y")
    assert row["driver_count"] == len(set(_ids(row)))
    assert row["driver_count"] == 10  # B04 granularity not yet folded (P224)


def test_self_loop_excludes_self_from_count_but_keeps_driver_list(tmp_path):
    sv = write_sv(tmp_path, "selfloop.sv", """module top(input logic a, output logic y);
  assign y = y | a;
endmodule
""")
    row = _row(sv, "top.y")
    assert row["driver_count"] == 1
    assert len(row["drivers"]) == 2
    assert set(_ids(row)) >= {"top.a", "top.y"}


def test_unknown_outcome_stays_conservative(tmp_path):
    row = _row("sim/tests/fixtures/p222/sext2.sv", "top.q[7]", "--depth", "1")
    assert row.get("query_unknown") is not None
    assert row["driver_count"] == 0
    assert row["multi_driver"] is False
