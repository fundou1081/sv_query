"""P223 B10: truthful request echo (no "None" file, filelist preserved)."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import FIX_MIN3, run_cli
from sim.tests.unit.p223_helpers import run_cli_raw


def _params_filelist():
    r = run_cli("drivers", "top_minimal.clk", "--filelist", str(FIX_MIN3))
    return r["params"]


def test_drivers_filelist_echo_has_null_file_and_filelist():
    p = _params_filelist()
    import json
    assert p["file"] is None
    assert p["filelist"] == str(FIX_MIN3)
    assert "None" not in json.dumps(p)


def test_loads_filelist_echo():
    r = run_cli("loads", "top_minimal.clk", "--filelist", str(FIX_MIN3))
    p = r["params"]
    assert p["file"] is None and p["filelist"] == str(FIX_MIN3)


def test_impact_filelist_echo():
    r = run_cli("trace", "impact", "top_minimal.clk", "--filelist", str(FIX_MIN3))
    p = r["params"]
    assert p["file"] is None and p["filelist"] == str(FIX_MIN3)


def test_file_echo_keeps_path_and_null_filelist(tmp_path):
    from sim.tests.unit.p223_helpers import write_sv
    sv = write_sv(tmp_path, "t.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data, _ = run_cli_raw("drivers", "top.y", "-f", sv, "--json")
    assert rc == 0
    p = data["params"]
    assert p["file"] == sv
    assert p["filelist"] is None
