"""P211.6 — guard against a second scope-name mapper."""
from pathlib import Path

CORE = Path(__file__).resolve().parents[3] / "src" / "sv_query" / "trace" / "core"


def test_no_legacy_scope_signal_name_mapper():
    offenders = []
    for path in CORE.rglob("*.py"):
        if "def scope_signal_name" in path.read_text():
            offenders.append(str(path.relative_to(CORE)))
    assert offenders == []
