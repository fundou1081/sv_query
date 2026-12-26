"""P215.4b — P215.4a review P2 residual closure (matrix-first)."""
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


def _fanin(sv: Path, signal: str, depth: int | None = None) -> dict:
    args = ["trace", "fanin", signal, "--file", str(sv), "--no-cache"]
    if depth is not None:
        args += ["--depth", str(depth)]
    rc, data = _run(*args)
    assert rc == 0, data
    return data["result"]["signals"][0]


def _fanout(sv: Path, signal: str) -> dict:
    rc, data = _run("trace", "fanout", signal,
                    "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _drivers(sv: Path, signal: str) -> dict:
    rc, data = _run("drivers", signal, "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _claim(sv: Path, **claim) -> dict:
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", json.dumps(claim))
    assert rc == 0, data
    return data["result"]


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


def test_bit_target_keeps_all_assignments(tmp_path):
    """A target-wide assignment IR must not hide one bit assignment."""
    sv = _fixture(tmp_path, "bit_target.sv", """module top();
  logic [3:0] a;
  logic b;
  assign b = a[0];
  assign b = a[1];
endmodule
""")
    row = _fanin(sv, "top.b")
    assert {d["id"] for d in row["drivers"]} == {"top.a[0]", "top.a[1]"}
    assert row["precision"] == "bit"
    assert row["resolution"] == "exact"
    missing = _fanin(sv, "top.b[0]")
    assert missing["drivers"] == []
    assert missing["precision"] == "unknown"
    assert missing["resolution"] == "bit_unknown"
    assert missing["query_unknown"]["kind"] == "bit_node_missing"
    assert missing["conditional_drivers"] is False
    drivers_row = _drivers(sv, "top.b[0]")
    assert drivers_row["drivers"] == []


def test_existing_bit_node_keeps_all_assignments(tmp_path):
    """Same bug on an existing bit node: both assignment endpoints survive."""
    sv = _fixture(tmp_path, "existing_bit.sv", """module top();
  logic [3:0] a;
  logic [3:0] c;
  logic [7:0] w;
  assign w[3] = a[0];
  assign w[3] = c[1];
endmodule
""")
    row = _fanin(sv, "top.w[3]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[0]", "top.c[1]"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["driver_conflict"] == "possible"
    assert row["resolution"] == "exact"
    assert _claim(sv, type="driver", signal="top.w[3]",
                  driver="top.a[0]")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.w[3]",
                  driver="top.c[1]")["status"] == "verified"


def test_single_assignment_control_stays_single(tmp_path):
    sv = _fixture(tmp_path, "single_control.sv", """module top();
  logic [3:0] a;
  logic b;
  assign b = a[1];
endmodule
""")
    row = _fanin(sv, "top.b")
    assert [d["id"] for d in row["drivers"]] == ["top.a[1]"]
    assert row["driver_count"] == 1
    assert row["multi_driver"] is False
    assert row["driver_conflict"] == "none"
    missing = _fanin(sv, "top.b[0]")
    assert missing["drivers"] == []
    assert missing["resolution"] == "bit_unknown"
    assert missing["query_unknown"]["kind"] == "bit_node_missing"

def test_struct_member_parent_lift_uses_range_participation(tmp_path):
    """A parent concat source must participate in the member range."""
    sv = _fixture(tmp_path, "struct_range.sv", """typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [7:0] ya, output logic [7:0] yb);
  t_t p;
  assign p = {x, 8'h00};
  assign ya = p.a;
  assign yb = p.b;
endmodule
""")
    row = _fanin(sv, "top.p.a")
    assert [d["id"] for d in row["drivers"]] == ["top.x"]
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"
    assert _claim(sv, type="driver", signal="top.p.a",
                  driver="top.x", transitive=True)["status"] == "verified"

    # P215.4d R1/M1: p.b is the exact literal-zero member; p.a is x.
    row = _fanin(sv, "top.p.b")
    assert [d["id"] for d in row["drivers"]] == ["8'd0"]
    assert row["driver_count"] == 1
    assert row["precision"] == "bus"
    assert _claim(sv, type="driver", signal="top.p.b",
                  driver="top.x", transitive=True)["status"] == "contradicted"

    row = _fanin(sv, "top.p.b[0]")
    assert [d["id"] for d in row["drivers"]] == ["1'b0"]
    assert row["precision"] == "bit"
    assert row["resolution"] == "exact"
    assert row["driver_count"] == 1
    assert _claim(sv, type="driver", signal="top.p.b[0]",
                  driver="1'b0")["status"] == "verified"


def test_unread_struct_member_stats_exclude_parent_source(tmp_path):
    """Member stats use the same range participation as traversal."""
    sv = _fixture(tmp_path, "struct_unread.sv", """typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [7:0] ya);
  t_t p;
  assign p = {x, 8'h00};
  assign ya = p.a;
endmodule
""")
    row = _fanin(sv, "top.p.b")
    assert [d["id"] for d in row["drivers"]] == ["8'd0"]
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"


def test_bit_chain_conflict_uses_direct_facts(tmp_path):
    """Chain provenance stays visible but is not a second target assignment."""
    sv = _fixture(tmp_path, "chain_facts.sv", """module top();
  logic [3:0] m;
  logic [3:0] x;
  logic [7:0] y;
  assign m = 4'hA;
  assign x = m;
  assign y = x;
endmodule
""")
    for signal, expected in (
            ("top.x[0]", {"1'b0", "top.m[0]"}),
            ("top.y[0]", {"1'b0", "top.m[0]", "top.x[0]"})):
        row = _fanin(sv, signal)
        assert {d["id"] for d in row["drivers"]} == expected
        assert row["driver_count"] == 1
        assert row["multi_driver"] is False
        assert row["driver_conflict"] == "none"
        assert row["precision"] == "bit"
        assert row["resolution"] == "exact"

    row = _fanin(sv, "top.y[0]", depth=2)
    assert row["driver_conflict"] == "none"
    assert [d["id"] for d in row["drivers"]].count("top.m[0]") == 1


def test_real_chain_conflict_is_not_filtered(tmp_path):
    """Different target assignments stay conflicting even through a bus target."""
    sv = _fixture(tmp_path, "chain_conflict.sv", """module top();
  logic [3:0] m;
  logic [3:0] x;
  assign m = 4'hA;
  assign x = m;
  assign x[0] = m[1];
endmodule
""")
    row = _fanin(sv, "top.x[0]")
    assert {d["id"] for d in row["drivers"]} == {
        "1'b0", "1'b1", "top.m[0]", "top.m[1]"}
    assert row["driver_conflict"] == "possible"


def test_local_bridge_conflict_uses_direct_facts(tmp_path):
    """A typed local bridge bit has one direct source; the outer bridge stays a residual."""
    sv = _fixture(tmp_path, "bridge.sv", """module sub (input [3:0] a, output [3:0] y);
  assign y[0] = ~a[0]; assign y[1] = ~a[1]; assign y[2] = ~a[2]; assign y[3] = ~a[3];
endmodule
module top (input [3:0] a, output [7:0] y);
  sub u_sub (.a(a), .y(y[7:4]));
endmodule
""")
    row = _fanin(sv, "top.u_sub.y[0]")
    assert {d["id"] for d in row["drivers"]} == {
        "top.a[0]", "top.u_sub.a[0]"}
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"

    # P215.4d R2/M4 closes the outer slice bridge: top.y[4] now resolves
    # exactly through the declared slice mapping y[4] <- u_sub.y[0].
    outer = _fanin(sv, "top.y[4]")
    assert {d["id"] for d in outer["drivers"]} == {
        "top.u_sub.a[0]", "top.a[0]"}
    assert outer["precision"] == "bit"
    assert "query_unknown" not in outer


def test_whole_bus_override_remains_registered_boundary(tmp_path):
    """P215.4d F-WHOLE-OVERRIDE: whole target includes the explicit override."""
    sv = _fixture(tmp_path, "whole_override.sv", """module top();
  logic [7:0] a;
  logic [7:0] w;
  assign w = a;
  assign w[3] = a[4];
endmodule
""")
    row = _fanin(sv, "top.w")
    assert {d["id"] for d in row["drivers"]} == {"top.a", "top.a[4]"}
    assert row["driver_conflict"] == "possible"
    row = _fanin(sv, "top.w[3]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[3]", "top.a[4]"}
    assert row["driver_conflict"] == "possible"



def test_cast_rhs_keeps_all_target_assignments(tmp_path):
    """A cast edge keeps its own endpoint when another assignment owns the IR."""
    sv = _fixture(tmp_path, "cast_multi_target.sv", """module top();
  logic [3:0] a;
  logic [3:0] c;
  logic [7:0] w;
  assign w[3] = $signed(a[0]);
  assign w[3] = c[1];
endmodule
""")
    row = _fanin(sv, "top.w[3]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[0]", "top.c[1]"}
    assert row["driver_count"] == 2
    assert row["driver_conflict"] == "possible"
    assert row["resolution"] == "exact"


def test_depth_one_missing_bit_residual(tmp_path):
    """Depth-1 missing-bit fallback stays an explicit pre-existing boundary."""
    sv = _fixture(tmp_path, "depth_missing.sv", """module top();
  logic [3:0] a;
  logic b;
  assign b = a[0];
  assign b = a[1];
endmodule
""")
    for depth in (1, 2, None):
        row = _fanin(sv, "top.b[0]", depth=depth)
        assert row["drivers"] == []
        assert row["precision"] == "unknown"
        assert row["resolution"] == "bit_unknown"
        assert row["query_unknown"]["kind"] == "bit_node_missing"

def test_multi_source_target_ir_keeps_earlier_assignments(tmp_path):
    """Target-wide multi-source IR must not replace earlier assignment edges."""
    sv = _fixture(tmp_path, "multi_source_ir.sv", """module top();
  logic [3:0] a;
  logic [1:0] b;
  assign b = a[0];
  assign b = {a[1], a[2]};
  assign b[0] = a[3];
endmodule
""")
    row = _fanin(sv, "top.b[0]")
    assert {d["id"] for d in row["drivers"]} == {
        "top.a[0]", "top.a[2]", "top.a[3]"}
    # Q04: driver_count is the distinct exact driver subset (3), not the raw
    # assignment count (4).
    assert row["driver_count"] == 3
    assert row["driver_conflict"] == "possible"
    assert _claim(sv, type="driver", signal="top.b[0]",
                  driver="top.a[0]")["status"] == "verified"


def test_multi_source_ternary_ir_keeps_earlier_assignments(tmp_path):
    sv = _fixture(tmp_path, "ternary_ir.sv", """module top(input logic sel);
  logic [3:0] a;
  logic [1:0] b;
  assign b = a[0];
  assign b = sel ? a[1] : a[2];
  assign b[0] = a[3];
endmodule
""")
    row = _fanin(sv, "top.b[0]")
    assert {d["id"] for d in row["drivers"]} == {
        "top.a[0]", "top.a[1]", "top.a[2]", "top.a[3]"}
    assert row["driver_conflict"] == "possible"
    assert _claim(sv, type="driver", signal="top.b[0]",
                  driver="top.a[0]")["status"] == "verified"


def test_fanout_uses_edge_scoped_ir(tmp_path):
    sv = _fixture(tmp_path, "fanout_ir.sv", """module top();
  logic [3:0] a;
  logic b;
  assign b = a[0];
  assign b = a[1];
endmodule
""")
    for signal in ("top.a[0]", "top.a[1]"):
        row = _fanout(sv, signal)
        assert [x["id"] for x in row["loads"]] == ["top.b"]
        assert row["resolution"] == "exact"


def test_array_element_conflict_remains_whole_target(tmp_path):
    """Unpacked-array element queries are not packed bit queries."""
    sv = _fixture(tmp_path, "array_element.sv", """module top();
  logic [3:0] m;
  logic [3:0] mem [0:1];
  assign m = 4'hA;
  assign mem[0] = m;
endmodule
""")
    row = _fanin(sv, "top.mem[0]")
    assert {d["id"] for d in row["drivers"]} == {"4'b1010", "top.m"}
    assert row["precision"] == "bus"
    assert row["driver_conflict"] == "possible"


def test_unknown_struct_function_members_remain_unknown(tmp_path):
    """Unknown member mapping keeps conservative drivers but no verified claim."""
    for name, body in (("zero", "{8'h00, v}"), ("signal", "{v, 8'h00}")):
        sv = _fixture(tmp_path, f"struct_func_{name}.sv", f"""typedef struct packed {{ logic [7:0] a; logic [7:0] b; }} t_t;
module top(input logic [7:0] x);
  function automatic logic [15:0] ext(input logic [7:0] v);
    ext = {body};
  endfunction
  t_t p;
  logic [7:0] ya;
  logic [7:0] yb;
  assign p = ext(x);
  assign ya = p.a;
  assign yb = p.b;
endmodule
""")
        for signal in ("top.p.a", "top.p.b"):
            row = _fanin(sv, signal)
            assert row["drivers"] == []
            assert row["precision"] == "unknown"
            assert row["query_unknown"]["kind"] in (
                "packed_member_unknown_mapping", "unknown_layout")
            assert _claim(sv, type="driver", signal=signal,
                          driver="top.x", transitive=True)["status"] == "unknown"
        for signal in ("top.p.a[0]", "top.p.b[0]"):
            row = _fanin(sv, signal)
            assert row["resolution"] in ("bit_unknown", "exact")
            assert row["precision"] == "unknown"
            assert _claim(sv, type="driver", signal=signal,
                          driver="top.x", transitive=True)["status"] == "unknown"


def test_multibit_bracket_id_keeps_rel_bit_parity(tmp_path):
    """A packed-multidimensional element id is not a bit index for _rel_bit."""
    sv = _fixture(tmp_path, "packed_md_chain.sv", """module top();
  logic [1:0][3:0] arr;
  logic [3:0] m;
  logic [3:0] x;
  assign m = 4'hA;
  assign x = m;
  always_comb arr[1] = x;
endmodule
""")
    row = _fanin(sv, "top.arr[1]")
    assert row["drivers"] == []
    assert row["precision"] == "unknown"
    assert row["query_unknown"]["kind"] == "unknown_layout"
    assert _claim(sv, type="driver", signal="top.arr[1]",
                  driver="top.x[0]")["status"] == "unknown"


def test_ir_attachment_requires_source_location():
    """Per-assignment IR must fail closed when location evidence is absent."""
    from sv_query.trace.core.builder.passes.expression_ir import (
        _edge_matches_assignment,
    )
    from sv_query.trace.core.graph.models import SourceLocation

    class _Edge:
        source_location = None

    location = SourceLocation(file="t.sv", line_start=1, line_end=1, column=10)
    assert _edge_matches_assignment(_Edge(), None) is False
    assert _edge_matches_assignment(_Edge(), location) is False


def test_unsupported_operator_struct_members_remain_unknown(tmp_path):
    """Unsupported parent operators keep conservative drivers but unknown claims."""
    for name, expr in (("cmp", "(x == 8'hFF)"), ("div", "x / 2")):
        sv = _fixture(tmp_path, f"struct_{name}.sv", f"""typedef struct packed {{ logic [7:0] a; logic [7:0] b; }} t_t;
module top(input logic [7:0] x);
  t_t p;
  logic [7:0] ya;
  logic [7:0] yb;
  assign p = {expr};
  assign ya = p.a;
  assign yb = p.b;
endmodule
""")
        for signal in ("top.p.a", "top.p.b"):
            row = _fanin(sv, signal)
            assert row["drivers"] == []
            assert row["precision"] == "unknown"
            assert row["query_unknown"]["kind"] in (
                "packed_member_unknown_mapping", "unknown_layout")
            assert _claim(sv, type="driver", signal=signal,
                          driver="top.x", transitive=True)["status"] == "unknown"
            bit_signal = signal + "[0]"
            assert _claim(sv, type="driver", signal=bit_signal,
                          driver="top.x", transitive=True)["status"] == "unknown"


def test_unknown_parent_mapping_with_explicit_bit_child(tmp_path):
    """Bit contexts inherit unknown packed-parent mapping even with own nodes."""
    for name, parent, inputs in (
        ("cmp", "(x == 8'hFF)", "input logic [7:0] x, input logic y"),
        ("shift", "{8'h00, x} << sh",
         "input logic [7:0] x, input logic [3:0] sh, input logic y"),
    ):
        sv = _fixture(tmp_path, f"struct_{name}_bitnode.sv", f"""typedef struct packed {{ logic [7:0] a; logic [7:0] b; }} t_t;
module top({inputs});
  t_t p;
  logic [7:0] ya;
  logic [7:0] yb;
  assign p = {parent};
  assign p.a[0] = y;
  assign ya = p.a;
  assign yb = p.b;
endmodule
""")
        whole = _fanin(sv, "top.p.a")
        assert whole["drivers"] == []
        assert whole["precision"] == "unknown"
        assert whole["query_unknown"]["kind"] in (
            "packed_member_unknown_mapping", "unknown_layout")
        assert _claim(sv, type="driver", signal="top.p.a",
                      driver="top.x", transitive=True)["status"] == "unknown"
        bit_row = _fanin(sv, "top.p.a[0]")
        assert bit_row["resolution"] == "exact"
        assert bit_row["precision"] == "unknown"
        for driver in ("top.x", "top.y"):
            assert _claim(sv, type="driver", signal="top.p.a[0]",
                          driver=driver, transitive=True)["status"] == "unknown"
