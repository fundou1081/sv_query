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
    assert row["driver_count"] == 2  # P224 B04 canonical concat granularity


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


def test_chain_provenance_is_not_an_extra_target_driver(tmp_path):
    sv = write_sv(tmp_path, "chain_provenance.sv", """module top();
  logic [3:0] m;
  logic [3:0] x;
  logic [7:0] y;
  assign m = 4'hA;
  assign x = m;
  assign y = x;
endmodule
""")
    x_row = _row(sv, "top.x[0]")
    assert x_row["driver_count"] == 1
    assert x_row["multi_driver"] is False
    y_row = _row(sv, "top.y[0]")
    assert y_row["driver_count"] == 1
    assert y_row["multi_driver"] is False


def test_ternary_arms_share_one_assignment_identity(tmp_path):
    sv = write_sv(tmp_path, "ternary_identity.sv", """module top(input logic sel);
  logic [3:0] b;
  logic [7:0] mixed;
  assign mixed = 8'hAB;
  assign mixed[7:4] = sel ? b : 4'hF;
endmodule
""")
    row = _row(sv, "top.mixed[4]")
    assert set(_ids(row)) == {"1'b0", "4'd15", "top.b"}
    assert row["driver_count"] == 2


def test_literal_only_folded_single_assignment_counts_distinct(tmp_path):
    sv = write_sv(tmp_path, "lit_fold.sv", """module top(input logic a0,
  input logic b0, output logic y0);
  assign y0 = (a0 & b0) & 1'b0;
endmodule
""")
    row = _row(sv, "top.y0")
    assert _ids(row) == ["1'b0"]
    assert row["driver_count"] == 1


def test_literal_only_multiple_assignments_preserve_multiplicity(tmp_path):
    sv = write_sv(tmp_path, "lit_multi.sv", """module top(output logic [3:0] y);
  logic [7:0] same;
  assign same = 8'hAB;
  assign same = 8'hAB;
  assign y = {2'b01, 2'b10};
endmodule
""")
    row = _row(sv, "top.same[5]")
    assert _ids(row) == ["1'b1"]
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    yrow = _row(sv, "top.y")
    assert sorted(_ids(yrow)) == ["2'd1", "2'd2"]
    assert yrow["driver_count"] == 2


def test_literal_only_conditional_arms_share_one_assignment(tmp_path):
    sv = write_sv(tmp_path, "lit_cond.sv", """module top(input logic sel);
  logic [7:0] qc;
  assign qc = 8'hAB;
  always_comb qc[7:4] = $signed(sel ? 4'hA : 4'hB);
endmodule
""")
    row = _row(sv, "top.qc[4]")
    assert row["driver_count"] == 2
    assert row["conditional_drivers"] is True
    assert row["multi_driver"] is False
