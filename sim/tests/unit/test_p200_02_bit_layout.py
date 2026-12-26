"""P200-A07/A08/A09/A10 — bit projection, zero-extension, overlap, counts."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--no-cache", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


def _fanin(sv: Path, signal: str) -> dict:
    rc, data = _run("trace", "fanin", signal, "--file", str(sv))
    assert rc == 0, data
    return data["result"]["signals"][0]


def _drivers(sv: Path, signal: str) -> dict:
    rc, data = _run("drivers", signal, "--file", str(sv))
    assert rc == 0, data
    return data["result"]["signals"][0]


def test_a07_const_part_select(tmp_path):
    sv = _fixture(tmp_path, "const.sv", """module top(input logic [7:0] d,
  output logic [7:0] v);
  assign v[7:4] = 4'b1010;
endmodule
""")
    expected = {7: "1'b1", 6: "1'b0", 5: "1'b1", 4: "1'b0"}
    for bit, const in expected.items():
        row = _fanin(sv, f"top.v[{bit}]")
        assert [d["id"] for d in row["drivers"]] == [const]
        assert row["precision"] == "bit"


def test_a08_narrow_rhs_zero_extension(tmp_path):
    sv = _fixture(tmp_path, "narrow.sv", """module top(input logic [1:0] a,
  output logic [7:0] y);
  assign y[7:4] = a;
endmodule
""")
    assert [d["id"] for d in _fanin(sv, "top.y[7]")["drivers"]] == ["1'b0"]
    assert [d["id"] for d in _fanin(sv, "top.y[6]")["drivers"]] == ["1'b0"]
    assert [d["id"] for d in _fanin(sv, "top.y[5]")["drivers"]] == ["top.a[1]"]
    assert [d["id"] for d in _fanin(sv, "top.y[4]")["drivers"]] == ["top.a[0]"]
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", '{"type":"driver","signal":"top.y[7]","driver":"top.a",'
                    '"transitive":true}', "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["result"]["status"] != "verified"


def test_a09_overlapping_part_select_drivers(tmp_path):
    sv = _fixture(tmp_path, "overlap.sv", """module top(input logic [7:0] d,
  output logic [15:0] q);
  always_comb begin
    q[14:12] = d[2:0];
    q[15:13] = ~d[2:0];
  end
endmodule
""")
    for bit, expected in ((13, {"top.d[1]", "top.d[0]"}),
                          (14, {"top.d[2]", "top.d[1]"})):
        row = _drivers(sv, f"top.q[{bit}]")
        assert {d["id"] for d in row["drivers"]} == expected
        assert row["driver_count"] == 2
        assert row["multi_driver"] is True
        assert row["precision"] == "bit"


def test_a10_bit_driver_count_and_multi_driver(tmp_path):
    sv = _fixture(tmp_path, "dcount.sv", """module top(input logic [7:0] a,
  input logic [1:0] b, output logic [7:0] y);
  assign y[7:4] = a[7:4];
  assign y[6:5] = b;
endmodule
""")
    row = _drivers(sv, "top.y[5]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[5]", "top.b[0]"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["precision"] == "bit"


def _claim(sv: Path, **claim) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", json.dumps(claim), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]


def test_a08_signed_constant_not_zero_extended_false_verified(tmp_path):
    sv = _fixture(tmp_path, "sd.sv", """module top(output logic [9:0] v);
  assign v[9:4] = 4'sb1010;
endmodule
""")
    assert _claim(sv, type="driver", signal="top.v[8]",
                  driver="1'b0")["status"] != "verified"


def test_a08_unary_literal_placeholder_not_fabricated(tmp_path):
    sv = _fixture(tmp_path, "neg.sv", """module top(output logic [9:0] v);
  assign v[9:4] = -1;
endmodule
""")
    assert _claim(sv, type="driver", signal="top.v[5]",
                  driver="1'b0")["status"] != "verified"


def test_a08_arbitrary_unary_expression_not_bit_copy(tmp_path):
    sv = _fixture(tmp_path, "reduce.sv", """module top(input logic [2:0] d,
  output logic [15:0] q);
  always_comb q[15:13] = ~(d[2:0] == 3'b101);
endmodule
""")
    assert _claim(sv, type="driver", signal="top.q[15]",
                  driver="top.d[2]")["status"] != "verified"


def test_a10_conditional_slice_keeps_conditions(tmp_path):
    sv = _fixture(tmp_path, "cond.sv", """module top(input logic sel,
  input logic [3:0] a, b, output logic [3:0] q);
  always_comb if (sel) q[3:0] = a[3:0]; else q[3:0] = b[3:0];
endmodule
""")
    row = _drivers(sv, "top.q[2]")
    assert row["driver_count"] == 2
    assert row["multi_driver"] is False
    assert row["conditional_drivers"] is True
    assert all(d.get("condition") for d in row["drivers"])


def test_a10_mixed_bus_and_slice_drivers_keep_conflict(tmp_path):
    sv = _fixture(tmp_path, "mixed.sv", """module top(input logic [7:0] a, b,
  input logic [1:0] c, output logic [7:0] y);
  assign y = a;
  assign y = b;
  assign y[5:4] = c[1:0];
endmodule
""")
    row = _drivers(sv, "top.y[4]")
    assert row["driver_count"] >= 2
    assert row["multi_driver"] is True


def test_a08_ascending_signed_source_no_false_extension(tmp_path):
    sv = _fixture(tmp_path, "asc.sv", """module top(input logic signed [0:1] a,
  output logic [7:4] y);
  assign y[7:4] = a;
endmodule
""")
    assert _claim(sv, type="driver", signal="top.y[6]",
                  driver="top.a[1]")["status"] != "verified"


def test_a08_logical_not_is_not_bitwise_copy(tmp_path):
    sv = _fixture(tmp_path, "lognot.sv", """module top(input logic [2:0] d,
  output logic [15:0] q);
  always_comb q[15:13] = !d[2:0];
endmodule
""")
    assert _claim(sv, type="driver", signal="top.q[15]",
                  driver="top.d[2]")["status"] != "verified"


def test_a10_single_bit_mixed_bus_and_slice_driver_stats(tmp_path):
    sv = _fixture(tmp_path, "single.sv", """module top(input logic [7:0] a,
  input logic c, output logic [7:0] y);
  assign y = a;
  assign y[4] = c;
endmodule
""")
    row = _drivers(sv, "top.y[4]")
    # [P215.6 F4 re-pin] typed-first: the bus-copy driver projects to a[4],
    # not the old coarse "top.a"; the explicit c override is unchanged.
    assert {d["id"] for d in row["drivers"]} == {"top.a[4]", "top.c"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True


def test_procedural_ir_build_failure_is_explicit(monkeypatch):
    """[P215.6 F4 P1] A failing RHS IR build is auditable, never silent."""
    import sv_query.trace.core.expression_builder as eb
    from sv_query.trace.core.extractors.always_extractor import (
        _attach_procedural_ir,
    )
    from sv_query.trace.core.graph.models import EdgeKind, TraceEdge

    def _boom(_rhs):
        raise ValueError("unsupported procedural rhs")

    monkeypatch.setattr(eb, "build_expr", _boom)
    edge = TraceEdge(src="top.d", dst="top.q", kind=EdgeKind.DRIVER)
    _attach_procedural_ir(edge, object())
    assert edge.extra["procedural_ir_error"] == "ir_build_failed"
    assert "procedural_expr_root" not in edge.extra
