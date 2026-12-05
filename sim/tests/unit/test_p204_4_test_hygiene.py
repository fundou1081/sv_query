"""P204.4 — test bootstrap/private graph access ratchet."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_test_hygiene import growth, scan

ROOT = Path(__file__).resolve().parents[3]


def test_scanner_counts_path_hacks_and_private_graph_access(tmp_path):
    f = tmp_path / "tests" / "test_x.py"
    f.parent.mkdir()
    f.write_text(
        "import sys\n"
        + "sys." + "path." + "insert(0, 'x')\n"
        + "graph." + "_edge_data" + "\n")
    rows = scan(tmp_path)
    assert list(rows.values()) == [{"sys_path": 1, "edge_data": 1}]


def test_growth_allows_shrink_and_rejects_new_file():
    assert growth({"a.py": {"sys_path": 1}}, {"a.py": {"sys_path": 2}}) == []
    assert growth({"a.py": {"sys_path": 1}, "b.py": {"edge_data": 1}},
                  {"a.py": {"sys_path": 1}}) == [
        ("b.py", "edge_data", 0, 1)
    ]


def test_real_baseline_is_current():
    proc = subprocess.run(
        [sys.executable, "tools/check_test_hygiene.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
