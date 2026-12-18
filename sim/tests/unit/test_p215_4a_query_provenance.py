"""P215.4a — query provenance root fix for direct copies and fill bits.

Covers the P215.3.2c review residuals P2-1/P2-2: scalar and nonzero-LSB
whole-signal copies, signed/unsigned fill, zero-fill driver_count/multi_driver,
and aggregate-slice duplicate stats. Real conflicts must stay reported.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _fanin(sv: Path, signal: str) -> dict:
    rc, data = _run("trace", "fanin", signal, "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _drivers(sv: Path, signal: str) -> dict:
    rc, data = _run("drivers", signal, "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _claim(sv: Path, **claim) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", json.dumps(claim), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


def _assert_single(row: dict, ids: list[str]) -> None:
    assert [d["id"] for d in row["drivers"]] == ids
    assert row["driver_count"] == 1
    assert row["multi_driver"] is False
    assert row["driver_conflict"] == "none"


def test_scalar_unsigned_extension_query(tmp_path):
    sv = _fixture(tmp_path, "scalar.sv", """module top();
  logic a;
  logic [7:0] b;
  assign b = a;
endmodule
""")
    _assert_single(_fanin(sv, "top.b[0]"), ["top.a"])
    _assert_single(_fanin(sv, "top.b[4]"), ["1'b0"])
    _assert_single(_fanin(sv, "top.b"), ["top.a"])
    _assert_single(_drivers(sv, "top.b[4]"), ["1'b0"])


def test_scalar_signed_extension_query(tmp_path):
    sv = _fixture(tmp_path, "scalar_signed.sv", """module top();
  logic signed a;
  logic [7:0] b;
  assign b = a;
endmodule
""")
    _assert_single(_fanin(sv, "top.b[0]"), ["top.a"])
    _assert_single(_fanin(sv, "top.b[4]"), ["top.a"])
    _assert_single(_fanin(sv, "top.b"), ["top.a"])


def test_scalar_fill_claim_statuses(tmp_path):
    sv = _fixture(tmp_path, "scalar_claim.sv", """module top();
  logic a;
  logic [7:0] b;
  assign b = a;
endmodule
""")
    assert _claim(sv, type="driver", signal="top.b[4]",
                  driver="1'b0")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.b[4]",
                  driver="top.a")["status"] == "contradicted"
    assert _claim(sv, type="driver", signal="top.b[0]",
                  driver="top.a")["status"] == "verified"


def test_nonzero_lsb_target_parent_mapping(tmp_path):
    sv = _fixture(tmp_path, "nz_target.sv", """module top();
  logic [3:0] c;
  logic [15:8] d;
  assign d = c;
endmodule
""")
    for bit, src in ((8, "top.c[0]"), (12, "1'b0")):
        _assert_single(_fanin(sv, f"top.d[{bit}]"), [src])
    _assert_single(_fanin(sv, "top.d"), ["top.c"])


def test_nonzero_lsb_source_mapping(tmp_path):
    sv = _fixture(tmp_path, "nz_source.sv", """module top();
  logic [15:8] e;
  logic [7:0] f;
  assign f = e;
endmodule
""")
    _assert_single(_fanin(sv, "top.f[0]"), ["top.e[8]"])
    _assert_single(_fanin(sv, "top.f[4]"), ["top.e[12]"])
    _assert_single(_fanin(sv, "top.f"), ["top.e"])


def test_equal_width_nonzero_lsb_both_directions(tmp_path):
    sv = _fixture(tmp_path, "nz_equal.sv", """module top();
  logic [7:0] c;
  logic [15:8] d;
  assign d = c;
endmodule
""")
    _assert_single(_fanin(sv, "top.d[8]"), ["top.c[0]"])
    _assert_single(_fanin(sv, "top.d[12]"), ["top.c[4]"])
    _assert_single(_fanin(sv, "top.d"), ["top.c"])


def test_zero_extension_fill_metadata(tmp_path):
    sv = _fixture(tmp_path, "zero_fill.sv", """module top();
  logic [3:0] z4;
  logic [7:0] z8;
  assign z8 = z4;
endmodule
""")
    _assert_single(_fanin(sv, "top.z8[0]"), ["top.z4[0]"])
    for bit in (4, 7):
        row = _fanin(sv, f"top.z8[{bit}]")
        _assert_single(row, ["1'b0"])
        assert row["precision"] == "bit"
        assert row["resolution"] == "exact"


def test_mixed_signedness_fill_query(tmp_path):
    sv = _fixture(tmp_path, "mixed.sv", """module top();
  logic signed [3:0] s4;
  logic [3:0] u4;
  logic [7:0] u8;
  logic signed [7:0] s8;
  assign u8 = s4;
  assign s8 = u4;
endmodule
""")
    _assert_single(_fanin(sv, "top.u8[4]"), ["top.s4[3]"])
    _assert_single(_fanin(sv, "top.s8[4]"), ["1'b0"])
    _assert_single(_fanin(sv, "top.s8[0]"), ["top.u4[0]"])


def test_nonzero_lsb_signed_fill_query(tmp_path):
    sv = _fixture(tmp_path, "nz_signed.sv", """module top();
  logic signed [11:8] sn;
  logic [7:0] lo;
  logic [15:8] hi;
  assign lo = sn;
  assign hi = sn;
endmodule
""")
    _assert_single(_fanin(sv, "top.lo[0]"), ["top.sn[8]"])
    _assert_single(_fanin(sv, "top.lo[4]"), ["top.sn[11]"])
    _assert_single(_fanin(sv, "top.hi[8]"), ["top.sn[8]"])
    _assert_single(_fanin(sv, "top.hi[12]"), ["top.sn[11]"])


def test_real_conflicts_stay_reported(tmp_path):
    sv = _fixture(tmp_path, "conflict.sv", """module top();
  logic [7:0] a;
  logic c;
  logic [15:8] y;
  assign y = a;
  assign y[12] = c;
endmodule
""")
    row = _fanin(sv, "top.y[12]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[4]", "top.c"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["driver_conflict"] == "possible"
    _assert_single(_fanin(sv, "top.y[13]"), ["top.a[5]"])


def test_slice_aggregate_not_counted_twice(tmp_path):
    sv = _fixture(tmp_path, "slice_plain.sv", """module top();
  logic [3:0] a;
  logic [7:0] y;
  assign y = a[3:0];
endmodule
""")
    _assert_single(_fanin(sv, "top.y[0]"), ["top.a[0]"])
    _assert_single(_fanin(sv, "top.y[3]"), ["top.a[3]"])


def test_slice_aggregate_keeps_real_conflict(tmp_path):
    sv = _fixture(tmp_path, "slice_mixed.sv", """module top();
  logic [3:0] a;
  logic [1:0] b;
  logic [7:0] y;
  assign y = a[3:0];
  assign y[1:0] = b[1:0];
endmodule
""")
    row = _fanin(sv, "top.y[0]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[0]", "top.b[0]"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["driver_conflict"] == "possible"


def test_expression_parent_stays_conservative(tmp_path):
    sv = _fixture(tmp_path, "expr.sv", """module top();
  logic [3:0] a;
  logic [7:0] y;
  assign y = a + 4'd1;
endmodule
""")
    row = _fanin(sv, "top.y[4]")
    assert row["drivers"] == []
    assert row["precision"] == "unknown"
    assert row["resolution"] == "bit_unknown"
    assert row["query_unknown"]["kind"] == "bit_node_missing"


def test_scalar_target_whole_query_dedups_bit_child(tmp_path):
    sv = _fixture(tmp_path, "scalar_target.sv", """module top();
  logic [7:0] a;
  logic b;
  assign b = a;
endmodule
""")
    row = _fanin(sv, "top.b")
    assert [d["id"] for d in row["drivers"]] == ["top.a"]
    assert row["pre_filter_count"] == 1
    assert row["driver_count"] == 1
    assert row["multi_driver"] is False
    assert row["driver_conflict"] == "none"


def test_generate_for_extension_query(tmp_path):
    sv = _fixture(tmp_path, "gen_for.sv", """module top #(parameter logic SEL = 1'b1) ();
  if (SEL) begin : g
    for (genvar i = 0; i < 1; i++) begin : h
      logic [3:0] a;
      logic [7:0] b;
      assign b = a;
    end
  end
endmodule
""")
    prefix = "top.g.h[0].b"
    _assert_single(_fanin(sv, f"{prefix}[0]"), ["top.g.h[0].a[0]"])
    for bit in (4, 7):
        _assert_single(_fanin(sv, f"{prefix}[{bit}]"), ["1'b0"])
    _assert_single(_fanin(sv, prefix), ["top.g.h[0].a"])


def test_generate_multi_instance_bit_mapping(tmp_path):
    sv = _fixture(tmp_path, "gen_multi.sv", """module top #(parameter logic SEL = 1'b1) ();
  if (SEL) begin : g
    for (genvar i = 0; i < 5; i++) begin : h
      logic [3:0] a;
      logic [7:0] b;
      assign b = a;
    end
  end
endmodule
""")
    for i in (1, 2, 3, 4):
        _assert_single(_fanin(sv, f"top.g.h[{i}].b[0]"),
                       [f"top.g.h[{i}].a[0]"])
    for i in (0, 1, 4):
        _assert_single(_fanin(sv, f"top.g.h[{i}].b[4]"), ["1'b0"])
    assert _claim(sv, type="driver", signal="top.g.h[1].b[0]",
                  driver="top.g.h[1].a[1]")["status"] == "contradicted"
    assert _claim(sv, type="driver", signal="top.g.h[1].b[0]",
                  driver="top.g.h[1].a[0]")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.g.h[4].b[0]",
                  driver="top.g.h[4].a[0]")["status"] == "verified"


def test_generate_siblings_do_not_leak_or_sign_fill(tmp_path):
    sv = _fixture(tmp_path, "gen_siblings.sv", """module top #(parameter logic SEL = 1'b1) ();
  if (SEL) begin : g
    for (genvar i = 0; i < 2; i++) begin : h
      logic [3:0] u;
      logic signed [3:0] s;
      logic [7:0] bu;
      logic signed [7:0] bs;
      assign bu = u;
      assign bs = s;
    end
  end
endmodule
""")
    for i in (0, 1):
        _assert_single(_fanin(sv, f"top.g.h[{i}].bu[0]"), [f"top.g.h[{i}].u[0]"])
        _assert_single(_fanin(sv, f"top.g.h[{i}].bu[1]"), [f"top.g.h[{i}].u[1]"])
        _assert_single(_fanin(sv, f"top.g.h[{i}].bu[3]"), [f"top.g.h[{i}].u[3]"])
        _assert_single(_fanin(sv, f"top.g.h[{i}].bu[4]"), ["1'b0"])
        _assert_single(_fanin(sv, f"top.g.h[{i}].bs[0]"), [f"top.g.h[{i}].s[0]"])
        _assert_single(_fanin(sv, f"top.g.h[{i}].bs[3]"), [f"top.g.h[{i}].s[3]"])
        for bit in (4, 7):
            _assert_single(_fanin(sv, f"top.g.h[{i}].bs[{bit}]"),
                           [f"top.g.h[{i}].s[3]"])


def test_same_root_overlap_deduplicates_bit_child(tmp_path):
    sv = _fixture(tmp_path, "overlap_same.sv", """module top();
  logic [7:0] a;
  logic [7:0] w;
  assign w = a[3:0];
  assign w[0] = a[0];
endmodule
""")
    _assert_single(_fanin(sv, "top.w[0]"), ["top.a[0]"])
    _assert_single(_fanin(sv, "top.w[1]"), ["top.a[1]"])


def test_same_root_overlap_preserves_real_conflict(tmp_path):
    sv = _fixture(tmp_path, "overlap_real.sv", """module top();
  logic [7:0] a;
  logic [7:0] w;
  assign w = a[3:0];
  assign w[0] = a[1];
endmodule
""")
    row = _fanin(sv, "top.w[0]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[0]", "top.a[1]"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["driver_conflict"] == "possible"
    assert row["precision"] == "bit"
    assert _claim(sv, type="driver", signal="top.w[0]",
                  driver="top.a[0]")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.w[0]",
                  driver="top.a[1]")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.w[0]",
                  driver="top.a[2]")["status"] == "contradicted"


def test_nonzero_lsb_constant_and_concat_fill(tmp_path):
    sv = _fixture(tmp_path, "nz_const.sv", """module top();
  logic [15:8] d;
  assign d = 8'hAB;
  logic [15:8] e;
  assign e = 4'hF;
  logic [3:0] c;
  logic [15:8] h;
  assign h = {c, 4'hA};
endmodule
""")
    for bit, value in ((8, 1), (9, 1), (10, 0), (11, 1),
                       (12, 0), (13, 1), (15, 1)):
        _assert_single(_fanin(sv, f"top.d[{bit}]"), [f"1'b{value}"])
    for bit in (8, 9, 10, 11):
        _assert_single(_fanin(sv, f"top.e[{bit}]"), ["1'b1"])
    for bit in (12, 15):
        _assert_single(_fanin(sv, f"top.e[{bit}]"), ["1'b0"])
    # P215.4d R1/M1 supersedes the old concat-remainder residual: the literal
    # segment materializes exact canonical bits.
    for bit, value in ((8, 0), (9, 1), (10, 0), (11, 1)):
        _assert_single(_fanin(sv, f"top.h[{bit}]"), [f"1'b{value}"])


def test_known_residuals_remain_explicit(tmp_path):
    """Pre-existing residuals not fixed by P215.4a; guards against overclaiming."""
    wire_ext = _fixture(tmp_path, "wire_ext.sv", """module top();
  wire [3:0] a;
  wire [7:0] b;
  assign a = 4'b1010;
  assign b = a;
endmodule
""")
    row = _fanin(wire_ext, "top.b")
    assert {d["id"] for d in row["drivers"]} == {"4'b1010", "top.a"}
    assert row["precision"] == "bus"
    slice_ext = _fixture(tmp_path, "slice_ext.sv", """module top();
  logic [7:0] a;
  logic [7:0] b;
  assign b = a[3:0];
endmodule
""")
    # P215.3.2f: a slice-source extension is now an owned class-2 shape; the
    # unsigned source zero-fills past its MSB (semantic, not a guess).
    row = _fanin(slice_ext, "top.b[4]")
    assert [d["id"] for d in row["drivers"]] == ["1'b0"]
    assert row["precision"] in ("bit", "exact")
    concat_residual = _fixture(tmp_path, "concat_residual.sv", """module top();
  logic [3:0] c;
  logic [15:8] h;
  assign h = {c, 4'hA};
endmodule
""")
    # P215.4d R1/M1 supersedes the concat-remainder residual (exact bit).
    row = _fanin(concat_residual, "top.h[12]")
    assert [d["id"] for d in row["drivers"]] == ["top.c[0]"]
    assert row["resolution"] == "exact"
    assert row["precision"] == "bit"
    assert row["driver_count"] == 1


def test_whole_bus_override_boundary_keeps_conflict(tmp_path):
    """P215.4b correction: whole w keeps base-derived a[3], not explicit a[4].

    The bit query retains both override sources; whole-target override exposure
    remains a registered P215.4 boundary.
    """
    sv = _fixture(tmp_path, "whole_conflict.sv", """module top();
  logic [7:0] a;
  logic [7:0] w;
  assign w = a;
  assign w[3] = a[4];
endmodule
""")
    row = _fanin(sv, "top.w")
    assert {d["id"] for d in row["drivers"]} == {"top.a", "top.a[3]"}
    assert row["driver_conflict"] == "possible"
    row = _fanin(sv, "top.w[3]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[3]", "top.a[4]"}
    assert row["driver_conflict"] == "possible"
    assert _claim(sv, type="driver", signal="top.w",
                  driver="top.a[3]", transitive=True)["status"] == "verified"
    # Known boundary: explicit a[4] is missing from the whole-target fact set.
    assert _claim(sv, type="driver", signal="top.w",
                  driver="top.a[4]", transitive=True)["status"] == "contradicted"


def test_literal_target_resolution_and_claim_residual(tmp_path):
    """Direct literal targets are exact; concat literal coverage stays fallback."""
    sv = _fixture(tmp_path, "nz_literal_claim.sv", """module top();
  logic [15:8] d;
  assign d = 8'hAB;
  logic [15:8] e;
  assign e = 4'hF;
  logic [3:0] c;
  logic [15:8] h;
  assign h = {c, 4'hA};
endmodule
""")
    for signal, expected in (("top.d[11]", "1'b1"), ("top.e[12]", "1'b0")):
        row = _fanin(sv, signal)
        assert [d["id"] for d in row["drivers"]] == [expected]
        assert row["resolution"] == "exact"
        assert row["driver_count"] == 1
        assert row["driver_conflict"] == "none"
        assert _claim(sv, type="driver", signal=signal,
                      driver=expected)["status"] == "verified"
    # P215.4d R1/M1 supersedes the concat literal residual (exact bits).
    for signal, expected in (("top.h[8]", "1'b0"), ("top.h[11]", "1'b1")):
        row = _fanin(sv, signal)
        assert [d["id"] for d in row["drivers"]] == [expected]
        assert row["resolution"] == "exact"
        assert _claim(sv, type="driver", signal=signal,
                      driver=expected)["status"] == "verified"


def test_read_member_struct_concat_parent_lift_blocked(tmp_path):
    """P215.4b: nonparticipating member parent lift is blocked.

    Positive typed member layout (p.b is literal zero, member stats/claims)
    remains a P215.3.2e/P215.4 residual.
    """
    sv = _fixture(tmp_path, "struct_read_concat.sv", """typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [7:0] ya, output logic [7:0] yb);
  t_t p;
  assign p = {x, 8'h00};
  assign ya = p.a;
  assign yb = p.b;
endmodule
""")
    # P215.4d R1/M1 closes the concat struct-member residual: p.b is literal
    # zero, p.a is x, and the nonparticipating x<-p.b claim stays contradicted.
    row = _fanin(sv, "top.p.b")
    assert [d["id"] for d in row["drivers"]] == ["8'd0"]
    assert row["driver_count"] == 1
    assert row["precision"] == "bus"
    assert _claim(sv, type="driver", signal="top.p.b",
                  driver="top.x", transitive=True)["status"] == "contradicted"


def test_bit_chain_conflict_uses_direct_facts(tmp_path):
    """P215.4b: upstream provenance is not a second target driver."""
    sv = _fixture(tmp_path, "bit_chain_conflict.sv", """module top();
  logic [3:0] m;
  logic [3:0] x;
  logic [7:0] y;
  assign m = 4'hA;
  assign x = m;
  assign y = x;
endmodule
""")
    row = _fanin(sv, "top.x[0]")
    assert {d["id"] for d in row["drivers"]} == {"1'b0", "top.m[0]"}
    assert row["driver_count"] == 1
    assert row["multi_driver"] is False
    assert row["driver_conflict"] == "none"
