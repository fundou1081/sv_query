"""P223 B12: one consistency-checks authority (CLI == session)."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv
from sv_query import Session
from sv_query.graph_session import GraphSession

SV = ("module top(input logic a, output logic y);\n"
      "  assign y = a;\n"
      "endmodule\n")


def _tuple(result: dict) -> tuple:
    return (
        result.get("verified"),
        result.get("coverage_complete"),
        result.get("unknown_checks"),
        [c.get("check") for c in result.get("checks", [])],
    )


def _cli(checks, sv: str) -> tuple:
    args = ["verify", "consistency", "-f", sv]
    if checks is not _ABSENT:
        if isinstance(checks, list):
            arg = ",".join(checks)
        elif checks is None:
            arg = "null"
        else:
            arg = str(checks)
        args += ["--checks", arg]
    data = run_cli(*args)
    return _tuple(data["result"])


def _session(checks) -> tuple:
    gs = GraphSession(file=str(_session.sv))
    try:
        s = Session(handlers=gs.handlers())
        req = {"op": "verify_consistency"}
        if checks is not _ABSENT:
            req["checks"] = checks
        r = s.execute(req)
        assert r["ok"] is True
        return _tuple(r["result"])
    finally:
        gs.close()


_ABSENT = object()


def test_cli_and_session_agree_on_all_check_shapes(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    _session.sv = sv
    cases = [
        _ABSENT,
        [],
        None,
        "",
        "reciprocity",
        "bit",
        "connection",
        "bogus",
        "connection,reciprocity",
        "bogus,reciprocity",
    ]
    for raw in cases:
        cli = _cli(raw, sv)
        ses = _session(raw)
        if raw is None:
            # CLI "null" is a literal unknown check name; session None verifies
            # nothing (documented API difference).
            assert ses[0] is False and ses[1] is False
        else:
            assert cli == ses, (raw, cli, ses)


def test_empty_selection_is_not_verified(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    _session.sv = sv
    cli = _cli([], sv)
    ses = _session([])
    assert cli[0] is False and cli[1] is False
    assert ses[0] is False and ses[1] is False
    assert cli[2] == [] and ses[2] == []


def test_absent_defaults_all_three_in_canonical_order(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    _session.sv = sv
    cli = _cli(_ABSENT, sv)
    ses = _session(_ABSENT)
    assert cli == ses
    assert cli[3] == ["reciprocity", "bit_mapping", "connection"]


def test_canonical_order_wins_over_caller_order(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    _session.sv = sv
    cli = _cli("connection,reciprocity", sv)
    ses = _session("connection,reciprocity")
    assert cli == ses
    assert cli[3] == ["reciprocity", "connection"]


def test_unknown_check_is_unknown_row_not_error(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    _session.sv = sv
    cli = _cli("bogus", sv)
    ses = _session("bogus")
    assert cli == ses
    assert cli[2] == ["bogus"]
    assert cli[0] is False


def test_cli_params_echo_uses_input_token_vocabulary(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    bit = run_cli("verify", "consistency", "--checks", "bit", "-f", sv)
    assert bit["params"]["checks"] == ["bit"]
    assert [c["check"] for c in bit["result"]["checks"]] == ["bit_mapping"]
    ordered = run_cli("verify", "consistency", "--checks",
                      "connection,reciprocity", "-f", sv)
    assert ordered["params"]["checks"] == ["reciprocity", "connection"]
    empty = run_cli("verify", "consistency", "--checks", "", "-f", sv)
    assert empty["params"]["checks"] == []
