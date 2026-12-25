"""P222 A05: one shared verify_consistency default on every surface."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pathlib import Path

import pytest

from p222_helpers import ROOT, run_cli
from sv_query.graph_session import GraphSession

SCHED = ROOT / "sim/tests/fixtures/scheduler_minimal/filelist.f"
NAMES = {"reciprocity", "bit_mapping", "connection"}


@pytest.fixture()
def session():
    gs = GraphSession(filelist=str(SCHED), use_cache=False)
    yield gs
    gs.close()


def test_session_absent_uses_all_checks(session):
    result = session.handlers()["verify_consistency"]({})
    assert {c["check"] for c in result["checks"]} == NAMES


def test_session_explicit_connection_only(session):
    result = session.handlers()["verify_consistency"]({"checks": ["connection"]})
    assert {c["check"] for c in result["checks"]} == {"connection"}


def test_session_explicit_empty_and_null_verify_nothing(session):
    for raw in ([], None):
        result = session.handlers()["verify_consistency"]({"checks": raw})
        assert result["checks"] == []
        assert result["verified"] is False


def test_cli_default_matches_session_all_checks():
    cli = run_cli("verify", "consistency", "--filelist", str(SCHED))["result"]
    assert {c["check"] for c in cli["checks"]} == NAMES
    assert cli["verified"] is False
