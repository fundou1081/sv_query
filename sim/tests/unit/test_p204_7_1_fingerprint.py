"""P204.7.1 — graph fingerprint and Stage order safety net."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_graph_fingerprint import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[3]


def test_stage_order_includes_explicit_tail_passes():
    data = fingerprint()
    # P215.3.2g deleted the legacy `slice_bits` DRIVER producer stage (22 -> 21).
    assert len(data["stage_order"]) == 21
    assert "slice_bits" not in data["stage_order"]
    assert data["stage_order"][-5] == "expression_ir"
    assert data["stage_order"][-4:] == [
        "packed_member_layout", "dynamic_provenance",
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
