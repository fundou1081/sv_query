"""P223 B17: JSON serve is quiet by default; --verbose keeps build diagnostics."""
from __future__ import annotations

import json

from sim.tests.unit.p223_helpers import run_cli_raw, write_sv

SV = ("module top(input logic a, output logic y);\n"
      "  assign y = a;\n"
      "endmodule\n")
REQ = json.dumps({"op": "graph_nodes"}) + "\n"


def test_serve_stderr_empty_by_default(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    env = {"SVQ_CACHE_DIR": str(tmp_path / "cache1")}
    rc, data, stderr = run_cli_raw(
        "session", "--serve", "-f", sv, env=env, stdin=REQ)
    assert rc == 0
    assert stderr == ""
    assert data["ok"] is True
    assert data["op"] == "graph_nodes"


def test_serve_verbose_keeps_diagnostics(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    env = {"SVQ_CACHE_DIR": str(tmp_path / "cache2")}
    rc, data, stderr = run_cli_raw(
        "session", "--serve", "--verbose", "-f", sv, env=env, stdin=REQ)
    assert rc == 0
    assert stderr != ""
    assert data["ok"] is True


def test_serve_stdout_is_json_lines(tmp_path):
    sv = write_sv(tmp_path, "t.sv", SV)
    env = {"SVQ_CACHE_DIR": str(tmp_path / "cache3")}
    req = json.dumps({"op": "graph_nodes"}) + "\n" + json.dumps({"op": "capabilities"}) + "\n"
    rc, data, stderr = run_cli_raw(
        "session", "--serve", "-f", sv, env=env, stdin=req)
    assert rc == 0 and stderr == ""
    assert data["ok"] is True
