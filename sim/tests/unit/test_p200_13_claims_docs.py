"""P200-A27 — claims/docs/CI statements match the shipped contract."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLAIMS = (ROOT / "docs/dev/CLAIMS.md").read_text(encoding="utf-8")


def _row(claim_id: str) -> str:
    return next(line for line in CLAIMS.splitlines()
                if line.startswith(f"| {claim_id} |"))


def test_a27_claim_rows_match_evidence():
    assert "E_ELABORATION_FAILED" in _row("C-26")
    assert "29" in _row("C-39")
    assert "test_p200_08_query_service.py" in _row("C-58")
    assert "scanner 2549 findings/10 allowed/0 new" in _row("C-104")

    sys.path.insert(0, str(ROOT / "tools"))
    import check_core_except as gate
    assert "29" in _row("C-39") and len(gate.CORE_FILES) == 29


def test_a27_scanner_count_matches_claim():
    proc = subprocess.run(
        [sys.executable, "tools/check_semantic_regex.py", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert len(data["findings"]) == 2549


def test_a27_paths_and_filelist_wording():
    feature_map = (ROOT / "docs/agent/AGENT_FEATURE_MAP.md").read_text()
    assert "与 `--all` 互斥" in feature_map
    assert "不是 module-definition 名" in feature_map

    filelist = (ROOT / "docs/FILELIST.md").read_text()
    assert "## Canonical contract (0.3.11)" in filelist
    assert "+define+" in filelist and "E_FILELIST_INCOMPLETE" in filelist
    assert "no `ok:true` partial graph" in filelist


def test_a27_ci_pins():
    pyproject = (ROOT / "pyproject.toml").read_text()
    workflow = (ROOT / ".github/workflows/tests.yml").read_text()
    assert '"ruff==0.15.15"' in pyproject
    assert "pip install ruff==0.15.15" in workflow
    assert (ROOT / "docs/dev/CI_PINS.md").is_file()
