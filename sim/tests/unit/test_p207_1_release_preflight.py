"""P207.1 — mechanical release preflight."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tools.release_preflight import (
    artifact_only_after_review,
    preflight,
    review_target,
    review_verdict,
)

ROOT = Path(__file__).resolve().parents[3]
REVIEW = ROOT / "docs/validation/reviews/2026-12-07_e4fb24fe.md"


def test_review_parser_extracts_target_and_verdict():
    target = review_target(REVIEW)
    assert target and len(target) >= 7
    assert review_verdict(REVIEW) == "PASS"


def test_preflight_blocks_existing_tag_and_moved_review():
    checks = {item["name"]: item for item in preflight("v0.3.15", REVIEW)}
    assert checks["tag_absent"]["ok"] is False
    assert checks["review_target"]["ok"] is False
    assert checks["review_verdict"]["ok"] is True


def test_preflight_cli_is_importable():
    proc = subprocess.run(
        [sys.executable, "tools/release_preflight.py", "--help"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0
    assert "--tag" in proc.stdout and "--review" in proc.stdout


def test_artifact_commit_may_register_review_and_bookkeeping():
    assert artifact_only_after_review([
        "docs/validation/reviews/2026-12-07_x.md", "docs/INDEX.md", "RELEASE.md",
        "CHANGELOG.md", "TESTING.md", "CURRENT_TODO.md", "README.md"])
    assert not artifact_only_after_review(["src/sv_query/session.py"])


def test_review_parser_accepts_head_line(tmp_path):
    review = tmp_path / "review.md"
    review.write_text("HEAD: `3435465055e4b94835b36c678bd2504df65d72d1`\nVerdict: PASS\n")
    assert review_target(review) == "3435465055e4b94835b36c678bd2504df65d72d1"
