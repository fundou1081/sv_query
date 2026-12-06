"""P204.5 — mypy scope ratchet."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_mypy_coverage import (
    configured_files,
    load_baseline,
    missing_from_scope,
    unrecorded_growth,
)

ROOT = Path(__file__).resolve().parents[3]


def test_baseline_is_subset_of_configured_scope():
    baseline = load_baseline()
    configured = configured_files()
    assert baseline
    assert missing_from_scope(baseline, configured) == []
    assert set(baseline) <= set(configured)


def test_shrink_and_growth_detection():
    assert missing_from_scope(["a.py", "b.py"], ["a.py"]) == ["b.py"]
    assert missing_from_scope(["a.py"], ["a.py", "b.py"]) == []
    assert unrecorded_growth(["a.py"], ["a.py", "b.py"]) == ["b.py"]
    assert unrecorded_growth(["a.py", "b.py"], ["a.py"]) == []


def test_real_baseline_and_mypy_scope():
    proc = subprocess.run(
        [sys.executable, "tools/check_mypy_coverage.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
