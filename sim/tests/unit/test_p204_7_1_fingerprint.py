"""P204.7.1 — graph fingerprint and Stage order safety net."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_graph_fingerprint import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[3]


def test_stage_order_includes_explicit_tail_passes():
    data = fingerprint()
    # [P215.6 F7 re-pin] P215.6 adds typed_applicability after
    # packed_member_layout (21 -> 23 incl. runtime tail); no slice_bits stage.
    assert len(data["stage_order"]) == 23
    assert "slice_bits" not in data["stage_order"]
    assert data["stage_order"][-6] == "expression_ir"
    assert data["stage_order"][-5:] == [
        "packed_member_layout", "typed_applicability", "dynamic_provenance",
        "function_calls", "runtime_system_calls",
    ]
    assert data["graph_sha"]
    assert data["query_sha"]


def test_fingerprint_is_deterministic():
    first = fingerprint()
    second = fingerprint()
    assert first == second


def test_real_baseline_is_current():
    proc = subprocess.run(
        [sys.executable, "tools/check_graph_fingerprint.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stderr[-500:]
    assert BASELINE.is_file()
