"""P223 B09: controlflow accepts relative names with ambiguity/not-found codes."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import FIX_MIN3, run_cli_raw, write_sv

SV = """module child(input logic en, input logic a, output logic y);
  always_comb if (en) y = a; else y = 0;
endmodule
module top(input logic en, input logic a, output logic y);
  child u(.en(en), .a(a), .y(y));
endmodule
"""


def _result(data: dict) -> dict:
    return data.get("result", {})


def test_unique_relative_equals_full_path(tmp_path):
    sv = write_sv(tmp_path, "c.sv", SV)
    rc1, rel, _ = run_cli_raw("controlflow", "analyze", "u.y", "-f", sv, "--json")
    rc2, full, _ = run_cli_raw("controlflow", "analyze", "top.u.y", "-f", sv, "--json")
    assert rc1 == 0 and rc2 == 0
    assert rel["ok"] is True and full["ok"] is True
    assert _result(rel) == _result(full)


def test_ambiguous_relative_reports_candidates():
    rc, data, _ = run_cli_raw(
        "controlflow", "analyze", "clk", "--filelist", str(FIX_MIN3), "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_AMBIGUOUS"
    assert data["errors"][0]["candidates"]


def test_unknown_relative_reports_suggestions(tmp_path):
    sv = write_sv(tmp_path, "c.sv", SV)
    rc, data, _ = run_cli_raw("controlflow", "analyze", "nope", "-f", sv, "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_NOT_FOUND"
    assert "suggestions" in data["errors"][0]
