"""P223 B16: snapshot save PATH + --filelist is non-fatal and reports ignored_path."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import FIX_MIN3, run_cli_raw, write_sv


def _env(tmp_path):
    return {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
            "SVQ_CACHE_DIR": str(tmp_path / "cache")}


def test_path_and_filelist_records_ignored_path(tmp_path):
    env = _env(tmp_path)
    sv = write_sv(tmp_path, "ignored.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data, _ = run_cli_raw(
        "snapshot", "save", sv, "--filelist", str(FIX_MIN3),
        "--tag", "both", "--json", env=env)
    assert rc == 0, data
    assert data["ok"] is True
    assert data["ignored_path"] == sv


def test_path_only_still_works(tmp_path):
    env = _env(tmp_path)
    sv = write_sv(tmp_path, "only.sv",
                  "module top(input logic a, output logic y); assign y = a; endmodule\n")
    rc, data, _ = run_cli_raw(
        "snapshot", "save", sv, "--tag", "pathonly", "--json", env=env)
    assert rc == 0, data
    assert data["ok"] is True
    assert "ignored_path" not in data


def test_neither_path_nor_filelist_is_invalid_input(tmp_path):
    env = _env(tmp_path)
    rc, data, _ = run_cli_raw(
        "snapshot", "save", "--tag", "neither", "--json", env=env)
    assert rc == 1
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_INPUT"
