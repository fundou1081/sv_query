"""P200-A14 — syntax errors are fatal, never ok:true/partial graph."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

BAD = """module top(input logic a, output logic y);
  assign = a;
endmodule
"""

GOOD = """module top(input logic a, output logic y);
  assign y = a;
endmodule
"""


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_a14_syntax_error_fatal(tmp_path):
    sv = tmp_path / "bad.sv"
    sv.write_text(BAD)
    rc, data = _run("stats", "--file", str(sv))
    assert rc != 0
    assert data["ok"] is False
    assert data["errors"]
    err = data["elaboration_errors"][0]
    assert err["file"].endswith("bad.sv")
    assert err["line"] in (2, 3)
    assert err["code"] == "ExpectedExpression"


def test_a14_syntax_error_not_partial_graph(tmp_path):
    sv = tmp_path / "bad.sv"
    sv.write_text(BAD)
    rc, data = _run("graph", "edges", "--file", str(sv))
    assert rc != 0
    assert data == {}  # no JSON success envelope/result


def test_a14_valid_syntax_still_ok(tmp_path):
    sv = tmp_path / "good.sv"
    sv.write_text(GOOD)
    rc, data = _run("stats", "--file", str(sv))
    assert rc == 0
    assert data["ok"] is True
    assert data["result"]["total_nodes"] == 2


def test_a14_local_include_is_resolved(tmp_path):
    (tmp_path / "defs.svh").write_text("`define USE_A\n")
    sv = tmp_path / "top.sv"
    sv.write_text("""`include "defs.svh"
module top(input logic a, b, output logic y);
  `ifdef USE_A
  assign y = a;
  `else
  assign y = b;
  `endif
endmodule
""")
    rc, data = _run("graph", "edges", "--file", str(sv))
    assert rc == 0, data
    edges = {(e["src"], e["dst"]) for e in data["result"]["edges"]}
    assert ("top.a", "top.y") in edges


def test_a14_missing_include_is_fatal(tmp_path):
    sv = tmp_path / "top.sv"
    sv.write_text('`include "no_such_header.svh"\nmodule top; endmodule\n')
    rc, data = _run("stats", "--file", str(sv))
    assert rc != 0
    assert data["ok"] is False
    assert any("no_such_header" in e["message"]
               or "CouldNotOpenIncludeFile" in e["code"]
               for e in data["elaboration_errors"])
