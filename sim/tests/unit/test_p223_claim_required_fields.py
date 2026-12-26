"""P223 B14: missing claim required field -> E_INVALID_REQUEST (CLI + session)."""
from __future__ import annotations

import json

import pytest

from sv_query import Session
from sv_query.graph_session import GraphSession

from sim.tests.unit.p223_helpers import run_cli_raw, write_sv

SV = ("module top(input logic a, output logic y);\n"
      "  assign y = a;\n"
      "endmodule\n")

REQUIRED = {
    "driver": ("signal", "driver"),
    "path": ("from", "to"),
    "connection": ("instance", "port", "internal"),
    "bit": ("target", "source"),
}

_BASE = {
    "driver": {"signal": "top.y", "driver": "top.a"},
    "path": {"from": "top.a", "to": "top.y"},
    "connection": {"instance": "top", "port": "a", "internal": "a"},
    "bit": {"target": "top.y", "source": "top.a"},
}


def _partial(typ: str, missing: str) -> dict:
    claim = dict(_BASE[typ])
    claim["type"] = typ
    claim.pop(missing)
    return claim


@pytest.fixture(scope="module")
def session_for(tmp_path_factory):
    sv = write_sv(tmp_path_factory.mktemp("b14"), "t.sv", SV)
    gs = GraphSession(file=sv)
    try:
        yield Session(handlers=gs.handlers()), sv
    finally:
        gs.close()


@pytest.mark.parametrize("typ", sorted(REQUIRED))
def test_each_required_field_missing_cli_rc1_invalid_request(
        session_for, typ):
    _session, sv = session_for
    for field in REQUIRED[typ]:
        claim = _partial(typ, field)
        rc, data, _ = run_cli_raw(
            "verify", "claim", "--claim", json.dumps(claim),
            "-f", sv, "--json")
        assert rc == 1, (typ, field, data)
        assert data["ok"] is False
        assert data["error_code"] == "E_INVALID_REQUEST", (typ, field, data)
        r = _session.execute({"op": "verify_claim", "claim": claim})
        assert r["ok"] is False
        assert r["error_code"] == "E_INVALID_REQUEST", (typ, field, r)


def test_non_string_required_field_is_invalid_request(session_for):
    session, sv = session_for
    claim = dict(_BASE["driver"], type="driver", driver=123)
    rc, data, _ = run_cli_raw("verify", "claim", "--claim",
                              json.dumps(claim), "-f", sv, "--json")
    assert rc == 1 and data["error_code"] == "E_INVALID_REQUEST"
    r = session.execute({"op": "verify_claim", "claim": claim})
    assert r["ok"] is False and r["error_code"] == "E_INVALID_REQUEST"
