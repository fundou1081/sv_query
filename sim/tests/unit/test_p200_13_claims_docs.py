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
    assert "39" in _row("C-39")
    assert "test_p200_08_query_service.py" in _row("C-58")
    assert "scanner 2527 findings/10 allowed/0 new" in _row("C-104")

    sys.path.insert(0, str(ROOT / "tools"))
    import check_core_except as gate
    # [P224] core file census is 39 (Authority A constant_fold.py added;
    # CLAIMS C-39 updated).
    assert "39" in _row("C-39") and len(gate.CORE_FILES) == 39


def test_a27_scanner_count_matches_claim():
    proc = subprocess.run(
        [sys.executable, "tools/check_semantic_regex.py", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    # [P215.6 F7] proven scanner delta 2717 -> 2546 (171 structural removals);
    # [P217] removes 2545 -> 2543 (key-presence sentinel replaces string
    # membership scans; no new findings, no allowlist additions).
    # [P219] 2543 -> 2542: graph_version absent-vs-null sentinel replaces a
    # string-membership scan (no new findings, no allowlist additions).
    # [P223] 2539 -> 2532: consolidated paths drop 9 legacy string-method hits
    # and checks tokenisation stays in its baselined consistency_cmd context;
    # no new findings, no allowlist additions.
    # [P224] 2532 -> 2527: shared condition-text composition refactors remove
    # duplicated string-form hits; 5 lead-approved fingerprints registered via
    # --update-baseline (trace_common virtual bit-path join; bit_drivers edge
    # condition-text strip/join); no broad allowlist, no unregistered new hits.
    assert len(data["findings"]) == 2527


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


def test_a27_paths_root_prefix():
    import os
    env = {**os.environ, "SVQ_CACHE_DIR": "/tmp/p2013_paths_cache"}
    fixture = "sim/tests/fixtures/spi_corpus_fixture.sv"
    raw = subprocess.run(
        [sys.executable, "run_cli.py", "paths", "top.x", "top.z",
         "--file", fixture, "--canonical", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    rooted = subprocess.run(
        [sys.executable, "run_cli.py", "paths", "$root.top.x", "$root.top.z",
         "--file", fixture, "--canonical", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert raw.returncode == rooted.returncode == 0
    a, b = json.loads(raw.stdout), json.loads(rooted.stdout)
    assert b["ok"] is True
    assert a["hop_count"] == b["hop_count"]
