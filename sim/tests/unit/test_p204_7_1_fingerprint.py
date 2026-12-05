"""P204.7.1 — graph fingerprint and Stage order safety net."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_graph_fingerprint import BASELINE, fingerprint

ROOT = Path(__file__).resolve().parents[3]


def test_stage_order_is_recorded_and_ends_at_expression_ir():
    data = fingerprint()
    assert len(data["stage_order"]) == 17
    assert data["stage_order"][-1] == "expression_ir"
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
