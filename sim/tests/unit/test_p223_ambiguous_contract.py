"""P223 B19: ambiguity sits inside the closed two-code contract."""
from __future__ import annotations

import json

from sv_query import Session
from sv_query.graph_session import GraphSession

from sim.tests.unit import p223_helpers as helpers


def _cli(*argv: str):
    rc, data, _ = helpers.run_cli_raw(*argv)
    return rc, data


def test_four_hybrid_commands_ambiguous_are_rc0_ok_false_with_top_code():
    for argv in (
        ("drivers", "clk", "--filelist", str(helpers.FIX_MIN3), "--json"),
        ("loads", "clk", "--filelist", str(helpers.FIX_MIN3), "--json"),
        ("trace", "evidence", "clk", "--filelist", str(helpers.FIX_MIN3), "--json"),
        ("trace", "profile", "clk", "--filelist", str(helpers.FIX_MIN3), "--json"),
    ):
        rc, data = _cli(*argv)
        assert rc == 0, argv
        assert data["ok"] is False, argv
        assert data["error_code"] == "E_SIGNAL_AMBIGUOUS", (argv, data)
        assert data["errors"], argv
        for err in data["errors"]:
            assert err.get("error_code") == "E_SIGNAL_AMBIGUOUS", (argv, err)


def test_impact_and_session_are_consistent_ambiguity_surfaces():
    rc, impact = _cli("trace", "impact", "clk", "--filelist",
                      str(helpers.FIX_MIN3), "--json")
    assert rc == 0 and impact["ok"] is False
    assert impact["error_code"] == "E_SIGNAL_AMBIGUOUS"
    assert [e.get("error_code") for e in impact["errors"]] == ["E_SIGNAL_AMBIGUOUS"]

    gs = GraphSession(filelist=str(helpers.FIX_MIN3))
    try:
        s = Session(handlers=gs.handlers())
        r = s.execute({"op": "drivers", "signal": "clk"})
        assert r["ok"] is False
        assert r["error_code"] == "E_SIGNAL_AMBIGUOUS"
        assert r["error"]["type"] == "SignalAmbiguous"
    finally:
        gs.close()


def test_not_found_rows_still_require_signal_not_found():
    for cmd in (("drivers", "NoSuchSignal"),
                ("loads", "NoSuchSignal"),
                ("trace", "evidence", "NoSuchSignal"),
                ("trace", "profile", "NoSuchSignal")):
        rc, data = _cli(*cmd, "--filelist", str(helpers.FIX_MIN3), "--json")
        assert rc == 0, cmd
        assert data["ok"] is False
        assert data["error_code"] == "E_SIGNAL_NOT_FOUND", (cmd, data)
        assert all(e.get("error_code") == "E_SIGNAL_NOT_FOUND"
                   for e in data["errors"])


def test_third_code_is_rejected_by_both_row_classes():
    import sys
    sys.path.insert(0, str(helpers.ROOT / "tools"))
    import check_envelope_contract as tool
    from check_envelope_contract import CaseRun

    third = CaseRun(0, json.dumps({
        "ok": False, "errors": [{"error_code": "E_INTERNAL"}],
    }), "")
    assert tool.hybrid_failure_violations(third)
    assert tool.hybrid_failure_violations(third, tool.AMBIGUITY_ERROR_CODE)
