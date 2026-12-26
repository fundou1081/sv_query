"""P223 B11/B12x: verify failures carry a structured error_code."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sim.tests.unit.p223_helpers import ROOT, FIX_MIN3, run_cli_raw


def _run_with_rc(*args: str) -> tuple[int, dict]:
    rc, data, _ = run_cli_raw(*args)
    return rc, data


def test_consistency_signal_not_found_rc1_with_code(tmp_path):
    sv = tmp_path / "t.sv"
    sv.write_text("module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data = _run_with_rc(
        "verify", "consistency", "--signal", "nosuch", "-f", str(sv), "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_NOT_FOUND"


def test_consistency_signal_ambiguous_rc1_with_code():
    rc, data = _run_with_rc(
        "verify", "consistency", "--signal", "clk", "--filelist",
        str(FIX_MIN3), "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_SIGNAL_AMBIGUOUS"


def test_consistency_missing_file_is_file_not_found():
    rc, data = _run_with_rc(
        "verify", "consistency", "-f", "does_not_exist_p223.sv", "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_FILE_NOT_FOUND"


def test_structural_bogus_check_is_structured_not_bare_value_error(tmp_path):
    sv = tmp_path / "t.sv"
    sv.write_text("module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data = _run_with_rc(
        "verify", "structural", "--checks", "bogus", "-f", str(sv), "--json")
    assert rc == 1
    assert data["ok"] is False
    assert data.get("error_code")
    assert "ValueError" not in data.get("error", "")
    assert data["error_code"] != "E_INTERNAL"


def test_structural_valid_symmetry_still_accepted(tmp_path):
    sv = tmp_path / "t.sv"
    sv.write_text("module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data = _run_with_rc(
        "verify", "structural", "--checks", "symmetry", "-f", str(sv), "--json")
    assert rc == 0
    assert data["ok"] is True


def test_no_ok_false_without_error_code_for_verify_commands(tmp_path):
    sv = tmp_path / "t.sv"
    sv.write_text("module top(input logic a, output logic y); assign y = a; endmodule\n")
    for argv in (
        ("verify", "consistency", "--checks", "bogus", "-f", str(sv), "--json"),
        ("verify", "structural", "-f", "does_not_exist_p223.sv", "--json"),
    ):
        proc = subprocess.run(
            [sys.executable, "run_cli.py", *argv],
            cwd=ROOT, capture_output=True, text=True, timeout=120)
        data = json.loads(proc.stdout[proc.stdout.find("{"):])
        if data.get("ok") is False:
            assert data.get("error_code"), (argv, data)
