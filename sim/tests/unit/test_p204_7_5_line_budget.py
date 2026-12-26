"""P204.7.5 — compatibility-free imports and shrink-only line budget."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.check_line_budget import BUDGETED, counts, growth

ROOT = Path(__file__).resolve().parents[3]


def test_re_exports_are_gone_from_graph_builder():
    text = (ROOT / "src/sv_query/trace/core/graph_builder.py").read_text()
    assert '__all__ = ["GraphBuilder"]' in text
    # [P215.6 F7] comment mentions ExtractorResult; no re-export import exists.
    assert "import ExtractorResult" not in text


def test_line_budget_rejects_growth_and_allows_shrink():
    assert growth({"a.py": 10}, {"a.py": 11}) == []
    assert growth({"a.py": 11}, {"a.py": 10}) == [("a.py", 10, 11)]


def test_real_line_budget_is_current():
    assert set(counts()) == set(BUDGETED)
    proc = subprocess.run(
        [sys.executable, "tools/check_line_budget.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-400:]
