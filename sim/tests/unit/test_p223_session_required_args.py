"""P223 B13: missing required session args -> E_INVALID_REQUEST, not not-found."""
from __future__ import annotations

import pytest

from sv_query import Session
from sv_query.graph_session import GraphSession

from sim.tests.unit.p223_helpers import write_sv

SV = ("module top(input logic a, output logic y);\n"
      "  assign y = a;\n"
      "endmodule\n")


@pytest.fixture(scope="module")
def session_for(tmp_path_factory):
    sv = write_sv(tmp_path_factory.mktemp("b13"), "t.sv", SV)
    gs = GraphSession(file=sv)
    try:
        yield Session(handlers=gs.handlers())
    finally:
        gs.close()


@pytest.mark.parametrize("request_obj", [
    {"op": "drivers"},
    {"op": "drivers", "signal": None},
    {"op": "loads"},
    {"op": "paths", "src": "top.a"},
    {"op": "paths", "dst": "top.y"},
    {"op": "dataflow", "src": "top.a"},
    {"op": "scope"},
    {"op": "verify_claim"},
])
def test_missing_required_argument_is_invalid_request(session_for, request_obj):
    r = session_for.execute(request_obj)
    assert r["ok"] is False
    assert r["error_code"] == "E_INVALID_REQUEST"
    assert r["error_code"] != "E_SIGNAL_NOT_FOUND"
    assert r["error"]["type"] == "InvalidRequest"
