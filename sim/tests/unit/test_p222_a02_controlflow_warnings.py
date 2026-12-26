"""P222 A02: contradiction/[Mutex] classification (complement only)."""
from __future__ import annotations

from pathlib import Path

from sim.tests.unit.p222_helpers import run_cli

SIMPLE = """
module top(input logic en, input logic a, input logic b, output logic y);
  always_comb begin
    if (en) y = a & b;
    else    y = a | b;
  end
endmodule
"""

DUP = """
module top(input logic x, input logic a, output logic y);
  always_comb begin
    if (!x) y = a;
    else if (!x) y = 1'b0;
  end
endmodule
"""


def _warnings(src: str, tmp_path: Path) -> list[str]:
    p = tmp_path / "m.sv"
    p.write_text(src)
    return run_cli("controlflow", "analyze", "top.y", "-f", str(p))["result"]["warnings"]


def test_v1_simple_mutex_is_not_contradiction(tmp_path):
    warnings = _warnings(SIMPLE, tmp_path)
    contradictions = [w for w in warnings if w.startswith("矛盾条件检测")]
    mutex = [w for w in warnings if w.startswith("[Mutex]")]
    assert contradictions == []
    assert len(mutex) == 1


def test_v4_identical_arm_emits_no_warning(tmp_path):
    warnings = _warnings(DUP, tmp_path)
    assert [w for w in warnings if "矛盾条件检测" in w or "[Mutex]" in w] == []


NESTED = """
module top(input logic en, input logic en2, input logic a, input logic b, output logic y);
  always_comb begin
    if (en) y = en2 ? a : b;
    else    y = b;
  end
endmodule
"""

MULTI_RHS = """
module top(input logic en, input logic a, input logic b, input logic c, input logic d, output logic y);
  always_comb begin
    if (en) y = a & b & c & d;
    else    y = c | d;
  end
endmodule
"""

FF_COMPLEMENTARY = """
module top(input logic clk, input logic en, input logic a, input logic b, output logic y);
  always_ff @(posedge clk) begin
    if (en) y <= a;
    else    y <= b;
  end
endmodule
"""


def _classes(warnings: list[str]):
    contradictions = [w for w in warnings if w.startswith("矛盾条件检测")]
    mutex = [w for w in warnings if w.startswith("[Mutex]")]
    return contradictions, mutex


def test_v5_nested_ternary_has_no_false_contradiction(tmp_path):
    contradictions, mutex = _classes(_warnings(NESTED, tmp_path))
    assert contradictions == []
    assert len(mutex) == 1


def test_v6_multi_signal_rhs_pair_loop_has_no_false_contradiction(tmp_path):
    contradictions, mutex = _classes(_warnings(MULTI_RHS, tmp_path))
    assert contradictions == []
    assert len(mutex) == 1


def test_v7_always_ff_complementary_arms_zero_contradictions(tmp_path):
    contradictions, mutex = _classes(_warnings(FF_COMPLEMENTARY, tmp_path))
    assert contradictions == []
    assert len(mutex) >= 1
