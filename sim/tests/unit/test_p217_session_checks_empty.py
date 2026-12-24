"""P217 C01/C02 — session surface parity for empty checks and unknown target."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from sv_query.errors import E_SIGNAL_NOT_FOUND  # noqa: E402
from sv_query.graph_session import GraphSession, SignalNotFoundError  # noqa: E402
from sv_query.session import Session  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217/asc_zero_ext.sv"


@pytest.fixture()
def session():
    gs = GraphSession(file=str(FIX), use_cache=False)
    yield gs
    gs.close()


def test_explicit_empty_checks_verifies_nothing(session):
    result = session.handlers()["verify_consistency"]({"checks": []})
    assert result["checks"] == []
    assert result["verified"] is False
    assert result["coverage_complete"] is False


def test_absent_checks_defaults_to_connection(session):
    result = session.handlers()["verify_consistency"]({})
    assert "connection" in {c["check"] for c in result["checks"]}


def test_unknown_target_raises_not_found(session):
    with pytest.raises(SignalNotFoundError):
        session.drivers("top.zzz_no_such")


def test_unknown_target_session_envelope(session):
    response = Session(session.handlers()).execute(
        {"op": "loads", "signal": "top.zzz_no_such"})
    assert response["ok"] is False
    assert response["error_code"] == E_SIGNAL_NOT_FOUND
    assert set(response["error"]) == {"type", "message"}
