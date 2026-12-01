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
    assert data["ok"] is False and "result" not in data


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


def test_a14_same_name_headers_are_file_local(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    (d1 / "defs.svh").write_text("`define USE_A\n")
    (d2 / "defs.svh").write_text("`define USE_B\n")
    (d1 / "ma.sv").write_text("""`include "defs.svh"
module ma(input logic a, b, output logic y);
  `ifdef USE_A
  assign y = a;
  `else
  assign y = b;
  `endif
endmodule
""")
    (d2 / "mb.sv").write_text("""`include "defs.svh"
module mb(input logic a, b, output logic y);
  `ifdef USE_B
  assign y = b;
  `else
  assign y = a;
  `endif
endmodule
""")
    fl = tmp_path / "files.f"
    fl.write_text(f"{d1/'ma.sv'}\n{d2/'mb.sv'}\n")
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc == 0, data
    edges = {(e["src"], e["dst"]) for e in data["result"]["edges"]}
    assert ("ma.a", "ma.y") in edges
    assert ("mb.b", "mb.y") in edges


def test_a14_missing_local_include_not_masked_by_other_dir(tmp_path):
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    (d1 / "top.sv").write_text("""`include "defs.svh"
module top(input logic a, output logic y); assign y = a; endmodule
""")
    (d2 / "defs.svh").write_text("`define OTHER 1\n")
    (d2 / "other.sv").write_text("""`include "defs.svh"
module other; endmodule
""")
    fl = tmp_path / "files.f"
    fl.write_text(f"{d1/'top.sv'}\n{d2/'other.sv'}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0
    assert data["ok"] is False


def test_a14_header_edit_invalidates_cache(tmp_path):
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
    rc, first = _run("graph", "edges", "--file", str(sv))
    assert rc == 0
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                  for e in first["result"]["edges"]}
    (tmp_path / "defs.svh").write_text("`define USE_B\n")
    rc, second = _run("graph", "edges", "--file", str(sv))
    assert rc == 0
    assert ("top.b", "top.y") in {(e["src"], e["dst"])
                                  for e in second["result"]["edges"]}


def test_a14_graph_session_filelist_resolves_local_include(tmp_path):
    from sv_query.graph_session import GraphSession

    (tmp_path / "defs.svh").write_text("`define USE_A\n")
    (tmp_path / "top.sv").write_text("""`include "defs.svh"
module top(input logic a, b, output logic y);
  `ifdef USE_A
  assign y = a;
  `else
  assign y = b;
  `endif
endmodule
""")
    fl = tmp_path / "all.f"
    fl.write_text(f"{tmp_path / 'top.sv'}\n")
    gs = GraphSession(filelist=str(fl))
    try:
        drivers = gs.drivers("top.y", depth=1)["drivers"]
        assert [d["id"] for d in drivers] == ["top.a"]
        (tmp_path / "defs.svh").write_text("`define USE_B\n")
        assert gs.refresh() is True
        drivers = gs.drivers("top.y", depth=1)["drivers"]
        assert [d["id"] for d in drivers] == ["top.b"]
    finally:
        gs.close()


def test_a14_include_without_final_newline(tmp_path):
    (tmp_path / "defs.svh").write_text("`define USE_A")  # no trailing newline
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
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                  for e in data["result"]["edges"]}


def test_a14_macro_include_path_and_cache(tmp_path):
    (tmp_path / "defs.svh").write_text("`define USE_A\n")
    sv = tmp_path / "top.sv"
    sv.write_text("""`define HDR "defs.svh"
`include `HDR
module top(input logic a, b, output logic y);
  `ifdef USE_A
  assign y = a;
  `else
  assign y = b;
  `endif
endmodule
""")
    rc, first = _run("graph", "edges", "--file", str(sv))
    assert rc == 0, first
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                  for e in first["result"]["edges"]}
    (tmp_path / "defs.svh").write_text("`define USE_B\n")
    rc, second = _run("graph", "edges", "--file", str(sv))
    assert rc == 0, second
    assert ("top.b", "top.y") in {(e["src"], e["dst"])
                                  for e in second["result"]["edges"]}


def test_a14_repeated_and_diamond_includes(tmp_path):
    (tmp_path / "common.svh").write_text("`define C 1\n")
    (tmp_path / "a.svh").write_text('`include "common.svh"\n')
    (tmp_path / "b.svh").write_text('`include "common.svh"\n')
    sv = tmp_path / "top.sv"
    sv.write_text("""`include "a.svh"
`include "b.svh"
`include "common.svh"
module top(input logic a, output logic y); assign y = a; endmodule
""")
    rc, data = _run("graph", "edges", "--file", str(sv))
    assert rc == 0, data
