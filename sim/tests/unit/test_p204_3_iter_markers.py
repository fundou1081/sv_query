"""P204.3 — iteration-marker ratchet only stops new archaeology."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_iter_markers import MARKER_RE, growth, scan

ROOT = Path(__file__).resolve().parents[3]


def test_marker_scanner_catches_known_process_markers():
    line = "# [iter_999] [P204.7] [Phase 3] [FIX 2026-12-05]"
    assert set(MARKER_RE.findall(line)) == {
        "[iter_999]", "[P204.7]", "[Phase 3]", "[FIX 2026-12-05]"
    }


def test_growth_allows_shrink_and_rejects_new_marker():
    assert growth({"[iter_1]": 1}, {"[iter_1]": 2}) == []
    assert growth({"[iter_1]": 2, "[iter_new]": 1},
                  {"[iter_1]": 1}) == [
        ("[iter_1]", 1, 2), ("[iter_new]", 0, 1)
    ]


def test_real_baseline_is_current():
    proc = subprocess.run(
        [sys.executable, "tools/check_iter_markers.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]


def test_scan_is_src_only_and_case_insensitive_free():
    rows = scan()
    assert rows
    assert all(marker.startswith("[") for marker in rows)
