"""P205.5 — step-by-step onboarding and error runbooks (EN/ZH)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOCS = [
    ROOT / "docs/QUICKSTART.md",
    ROOT / "docs/QUICKSTART_ZH.md",
    ROOT / "docs/agent/ERROR_RUNBOOK_EN.md",
    ROOT / "docs/agent/ERROR_RUNBOOK_ZH.md",
]


def test_onboarding_and_runbooks_exist_and_cross_link():
    assert all(p.is_file() for p in DOCS)
    assert "ERROR_RUNBOOK_EN" in DOCS[0].read_text()
    assert "ERROR_RUNBOOK_ZH" in DOCS[1].read_text()
    assert "QUICKSTART_ZH" in DOCS[0].read_text()
    assert "QUICKSTART.md" in DOCS[1].read_text()


def test_quickstarts_start_with_doctor_demo_and_real_query():
    for path in DOCS[:2]:
        text = path.read_text()
        assert "sv_query doctor --json" in text
        assert "sv_query demo --json" in text
        assert "--filelist" in text
        assert "E_USAGE" in text


def test_runbooks_cover_recovery_and_unknown_semantics():
    for path in DOCS[2:]:
        text = path.read_text()
        for code in ("E_USAGE", "E_SIGNAL_NOT_FOUND", "E_ELABORATION_FAILED",
                     "E_SNAPSHOT_NO_MIG", "E_UNSUPPORTED_OP"):
            assert code in text
        assert "hint" in text and "next" in text and "retryable" in text
        assert "unknown" in text.lower()
        assert "39 core" not in text
