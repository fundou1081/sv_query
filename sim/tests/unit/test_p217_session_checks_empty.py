"""P217 C01/C02 — session surface parity for empty checks and unknown target."""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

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


def test_absent_checks_defaults_to_all_checks(session):
    # P222 A05: absent key uses the shared default (all three checks).
    result = session.handlers()["verify_consistency"]({})
    assert {c["check"] for c in result["checks"]} == {
        "reciprocity", "bit_mapping", "connection"}


def test_explicit_null_checks_verifies_nothing(session):
    result = session.handlers()["verify_consistency"]({"checks": None})
    assert result["checks"] == []
    assert result["verified"] is False


def test_unknown_target_raises_not_found(session):
    with pytest.raises(SignalNotFoundError):
        session.drivers("top.zzz_no_such")


def test_unknown_target_session_envelope(session):
    response = Session(session.handlers()).execute(
        {"op": "loads", "signal": "top.zzz_no_such"})
    assert response["ok"] is False
    assert response["error_code"] == E_SIGNAL_NOT_FOUND
    assert set(response["error"]) == {"type", "message"}


def test_resolvable_unknown_still_success():
    missing = ROOT / "sim/tests/fixtures/p217/missing_bit.sv"
    gs = GraphSession(file=str(missing), use_cache=False)
    try:
        response = Session(gs.handlers()).execute(
            {"op": "loads", "signal": "top.y[3]"})
        assert response["ok"] is True
        result = response["result"]
        assert result["resolution"] == "bit_unknown"
        assert "query_unknown" in result
    finally:
        gs.close()
