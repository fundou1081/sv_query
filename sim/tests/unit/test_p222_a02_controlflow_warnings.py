"""P222 A02: contradiction/[Mutex] classification (complement only)."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pathlib import Path

from p222_helpers import FIX, run_cli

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
