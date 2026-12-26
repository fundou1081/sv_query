"""P223 C08: loads envelope + B10 params echo."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import FIX_MIN3, run_cli, write_sv


def _keys() -> set[str]:
    data = run_cli("loads", "NoSuchSignal", "--filelist", str(FIX_MIN3))
    return set(data)


def test_loads_envelope_has_top_level_contract_keys():
    data = run_cli("loads", "NoSuchSignal", "--filelist", str(FIX_MIN3))
    assert {"ok", "command", "params", "result", "errors", "error_code"} <= set(data)
    assert data["command"] == "trace_fanout"
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert data["params"]["file"] is None
    assert data["params"]["filelist"] == str(FIX_MIN3)
    row = data["result"]["signals"][0]
    assert "loads" in row and "count" in row


def test_loads_file_echo_has_path(tmp_path):
    sv = write_sv(tmp_path, "l.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    data = run_cli("loads", "top.y", "-f", sv)
    assert data["ok"] is True
    assert data["params"]["file"] == sv
    assert data["params"]["filelist"] is None
