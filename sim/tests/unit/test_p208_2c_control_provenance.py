"""P208.2c — dynamic data vs dynamic control provenance."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.graph.models import NodeKind, SignalGraph, TraceNode

ROOT = Path(__file__).resolve().parents[3]

CONTROL_SRC = """module top(input clk, input [7:0] d, input [1:0] i,
  input [7:0] inc, output reg [31:0] count);
  logic [7:0] mem [0:3];
  logic t;
  assign mem[1] = d;
  assign t = mem[i][0];
  always_ff @(posedge t) count <= count + inc;
endmodule
"""
DATA_SRC = """module top(input [7:0] a, b, d, input [1:0] i, output reg [7:0] y);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_comb if (mem[i] > 0) y = a; else y = b;
endmodule
"""


def _run(path: Path, sig: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", sig,
         "--file", str(path), "--no-cache", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]["signals"][0]


def test_dynamic_clock_is_control_only(tmp_path):
    sv = tmp_path / "control.sv"
    sv.write_text(CONTROL_SRC)
    row = _run(sv, "top.count")
    assert row["precision"] == "bus"
    assert row["dynamic_index"] is False
    assert row["dynamic_control"] is True


def test_dynamic_condition_selecting_data_stays_unknown(tmp_path):
    sv = tmp_path / "data.sv"
    sv.write_text(DATA_SRC)
    row = _run(sv, "top.y")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_trace_signal_and_node_carry_dynamic_control(tmp_path):
    sv = tmp_path / "control.sv"
    sv.write_text(CONTROL_SRC)
    row = _run(sv, "top.count")
    assert row["dynamic_control"] is True
    assert all("dynamic_control" in d for d in row["drivers"])


def test_graph_roundtrip_keeps_control_nodes():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.q", name="q", module="top", kind=NodeKind.REG, width=(0, 0)))
    graph._dynamic_control_nodes.add("top.q")
    graph.get_node("top.q").extra["dynamic_control"] = True
    restored = SignalGraph.from_dict(graph.to_dict())
    assert "top.q" in restored._dynamic_control_nodes
    assert restored.get_node("top.q").extra["dynamic_control"] is True


ASYNC_NESTED_SRC = """module top(input clk, input rst_n, input [7:0] a,b,d,
  input [1:0] i, output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q <= 0;
    else if (mem[i][0]) q <= a;
    else q <= b;
  end
endmodule
"""
GATE_SRC = """module top(input clk, input [7:0] d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) if (mem[i][0]) q <= d;
endmodule
"""
FIXPOINT_SRC = """module top(input [7:0] a,b,d, input [1:0] i,
  output reg [7:0] q, output [7:0] r);
  logic [7:0] mem [0:3];
  logic dyn;
  assign mem[1] = d;
  assign dyn = mem[i][0];
  always_comb if (dyn) q = a; else q = b;
  assign r = q + 1;
endmodule
"""


def test_async_reset_nested_dynamic_select_stays_unknown(tmp_path):
    sv = tmp_path / "async_nested.sv"
    sv.write_text(ASYNC_NESTED_SRC)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_single_conditional_update_is_control_only(tmp_path):
    sv = tmp_path / "gate.sv"
    sv.write_text(GATE_SRC)
    row = _run(sv, "top.q")
    assert row["precision"] == "bus"
    assert row["dynamic_index"] is False
    assert row["dynamic_control"] is True


def test_condition_taint_reaches_downstream_data(tmp_path):
    sv = tmp_path / "fixpoint.sv"
    sv.write_text(FIXPOINT_SRC)
    row = _run(sv, "top.r")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


TERNARY_SRC = """module top(input [7:0] a,b,d, input [1:0] i, output t);
  logic [7:0] mem [0:3];
  logic sel;
  assign mem[1] = d;
  assign sel = mem[i][0];
  assign t = sel ? a : b;
endmodule
"""
OVERRIDE_SRC = """module top(input [7:0] a,d, input [1:0] i, output reg any);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_comb begin
    any = 0;
    if (mem[i][0]) any = 1;
  end
endmodule
"""


def test_condition_chain_ternary_is_data(tmp_path):
    sv = tmp_path / "ternary.sv"
    sv.write_text(TERNARY_SRC)
    row = _run(sv, "top.t")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_constant_default_override_is_data(tmp_path):
    sv = tmp_path / "override.sv"
    sv.write_text(OVERRIDE_SRC)
    row = _run(sv, "top.any")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_condition_taint_fanout(tmp_path):
    sv = tmp_path / "fixpoint.sv"
    sv.write_text(FIXPOINT_SRC)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanout", "top.r",
         "--file", str(sv), "--no-cache", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    row = json.loads(proc.stdout)["result"]["signals"][0]
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


SEQ_DEFAULT = """module top(input clk, input [7:0] d,a, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) begin q <= d; if (mem[i][0]) q <= a; end
endmodule
"""
SEQ_CONST = """module top(input clk, input [7:0] d,a, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) if (mem[i][0]) q <= a; else q <= 8'd0;
endmodule
"""
SEQ_TERNARY = """module top(input clk, input [7:0] a,b,d, input [1:0] i,
  output reg t);
  logic [7:0] mem [0:3];
  logic sel;
  assign mem[1] = d;
  assign sel = mem[i][0];
  always_ff @(posedge clk) t <= sel ? a[0] : b[0];
endmodule
"""
SEQ_CASE = """module top(input clk, input [7:0] d,a, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) case (mem[i][0])
    1'b1: q <= a;
    default: q <= 8'd0;
  endcase
endmodule
"""


def test_sequential_default_override_is_data(tmp_path):
    sv = tmp_path / "seq_default.sv"
    sv.write_text(SEQ_DEFAULT)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_sequential_constant_else_is_data(tmp_path):
    sv = tmp_path / "seq_const.sv"
    sv.write_text(SEQ_CONST)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_sequential_ternary_is_data(tmp_path):
    sv = tmp_path / "seq_ternary.sv"
    sv.write_text(SEQ_TERNARY)
    row = _run(sv, "top.t")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_sequential_case_default_is_data(tmp_path):
    sv = tmp_path / "seq_case.sv"
    sv.write_text(SEQ_CASE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


DEF_CONST = """module top(input clk, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) begin q <= 0; if (mem[i][0]) q <= a; end
endmodule
"""
DEF_D_OVERRIDE = """module top(input clk, input [7:0] d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) begin q <= d; if (mem[i][0]) q <= 0; end
endmodule
"""
CNT_OVERRIDE = """module top(input clk, input [7:0] d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) begin q <= q + 1; if (mem[i][0]) q <= 0; end
endmodule
"""
CASE_CONST = """module top(input clk, input [7:0] d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) case (mem[i][0])
    1'b0: q <= 0;
    1'b1: q <= 1;
  endcase
endmodule
"""


def test_constant_default_then_conditional_override(tmp_path):
    sv = tmp_path / "def_const.sv"
    sv.write_text(DEF_CONST)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_default_d_then_constant_override(tmp_path):
    sv = tmp_path / "def_d.sv"
    sv.write_text(DEF_D_OVERRIDE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_counter_default_then_constant_override(tmp_path):
    sv = tmp_path / "cnt.sv"
    sv.write_text(CNT_OVERRIDE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_full_constant_case_is_data(tmp_path):
    sv = tmp_path / "case_const.sv"
    sv.write_text(CASE_CONST)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


ELSEIF_CONST = """module top(input clk, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (mem[i][0]) q <= 0;
    else if (!mem[i][0]) q <= a;
endmodule
"""
MIXED_CASE = """module top(input clk, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk) case (mem[i][0])
    1'b0: q <= 0;
    1'b1: q <= a;
  endcase
endmodule
"""


def test_elseif_constant_branch_is_data(tmp_path):
    sv = tmp_path / "elseif.sv"
    sv.write_text(ELSEIF_CONST)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_mixed_constant_case_is_data(tmp_path):
    sv = tmp_path / "mixed_case.sv"
    sv.write_text(MIXED_CASE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


GUARD_ELSEIF = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (en && mem[i][0]) q <= 0;
    else if (en && !mem[i][0]) q <= a;
endmodule
"""
GUARD_ORDER = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (mem[i][0] && en) q <= 0;
    else if (!mem[i][0] && en) q <= a;
endmodule
"""


def test_guarded_elseif_is_data(tmp_path):
    sv = tmp_path / "guard_elseif.sv"
    sv.write_text(GUARD_ELSEIF)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_reordered_guarded_elseif_is_data(tmp_path):
    sv = tmp_path / "guard_order.sv"
    sv.write_text(GUARD_ORDER)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


COMPOUND_ELSE = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (en && mem[i][0]) q <= 8'd0;
    else q <= a;
endmodule
"""


def test_compound_condition_explicit_else_is_data(tmp_path):
    sv = tmp_path / "compound_else.sv"
    sv.write_text(COMPOUND_ELSE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


DM_AND = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (en && mem[i][0]) q <= 0;
    else if (!en || !mem[i][0]) q <= a;
endmodule
"""
DM_OR = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (en || mem[i][0]) q <= 0;
    else if (!en && !mem[i][0]) q <= a;
endmodule
"""


def test_demorgan_and_elseif_is_data(tmp_path):
    sv = tmp_path / "dm_and.sv"
    sv.write_text(DM_AND)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_demorgan_or_elseif_is_data(tmp_path):
    sv = tmp_path / "dm_or.sv"
    sv.write_text(DM_OR)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_compact_preserves_dynamic_control(tmp_path):
    sv = tmp_path / "control.sv"
    sv.write_text(CONTROL_SRC)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", "top.count",
         "--file", str(sv), "--compact", "--no-cache", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-300:]
    row = json.loads(proc.stdout)["result"]["signals"][0]
    assert row["dynamic_index"] is False
    assert row["dynamic_control"] is True


OR_GUARD_REVERSE = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (!en && !mem[i][0]) q <= 0;
    else if (en || mem[i][0]) q <= a;
endmodule
"""
OR_SIMPLE = """module top(input clk, input en, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk)
    if (en || mem[i][0]) q <= 8'd0;
    else if (!(en || mem[i][0])) q <= a;
endmodule
"""


def test_reverse_or_guard_is_data(tmp_path):
    sv = tmp_path / "or_reverse.sv"
    sv.write_text(OR_GUARD_REVERSE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


def test_simple_negated_or_elseif_is_data(tmp_path):
    sv = tmp_path / "or_simple.sv"
    sv.write_text(OR_SIMPLE)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True


RESET_CONST = """module top(input clk, input rst_n, input [7:0] a,d, input [1:0] i,
  output reg [7:0] q);
  logic [7:0] mem [0:3];
  assign mem[1] = d;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q <= 0;
    else if (mem[i][0]) q <= a;
    else q <= 0;
  end
endmodule
"""


def test_async_reset_with_constant_else_is_data(tmp_path):
    sv = tmp_path / "reset_const.sv"
    sv.write_text(RESET_CONST)
    row = _run(sv, "top.q")
    assert row["precision"] == "unknown"
    assert row["dynamic_index"] is True
