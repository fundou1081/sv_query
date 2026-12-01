"""P200-A15..A18 — filelist defines, preprocessing parity, incdir, missing."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _project(tmp_path: Path, body: str) -> Path:
    (tmp_path / "defs.svh").write_text("`define UNUSED 1\n")
    (tmp_path / "top.sv").write_text(body)
    fl = tmp_path / "files.f"
    fl.write_text(f"+incdir+{tmp_path}\n+define+USE_A\n{tmp_path/'top.sv'}\n")
    return fl


BODY = """`include "defs.svh"
module top(input logic a, output logic y);
`ifdef USE_A
  assign y = a;
`else
  assign y = 1'b0;
`endif
endmodule
"""


def test_a15_define_reaches_preprocess(tmp_path):
    fl = _project(tmp_path, BODY)
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc == 0, data
    assert {(e["src"], e["dst"]) for e in data["result"]["edges"]} == {
        ("top.a", "top.y")}


def test_a16_preprocess_parity(tmp_path):
    fl = _project(tmp_path, BODY)
    rc_g, graph = _run("graph", "edges", "--filelist", str(fl))
    rc_t, trace = _run("trace", "fanin", "top.y", "--filelist", str(fl))
    rc_s, stats = _run("stats", "--filelist", str(fl))
    assert rc_g == rc_t == rc_s == 0
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                   for e in graph["result"]["edges"]}
    assert [d["id"] for d in trace["result"]["signals"][0]["drivers"]] == [
        "top.a"]
    assert stats["result"]["total_edges"] == 1


def test_a17_comma_incdir(tmp_path):
    inc = tmp_path / "inc"
    inc.mkdir()
    (inc / "defs.svh").write_text("`define USE_A\n")
    (tmp_path / "top.sv").write_text(
        '`include "defs.svh"\nmodule top(input logic a, output logic y);\n'
        "`ifdef USE_A\nassign y=a;\n`else\nassign y=1'b0;\n`endif\n"
        "endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"+incdir+{tmp_path / 'empty'},{inc}\n{tmp_path/'top.sv'}\n")
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc == 0, data
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                   for e in data["result"]["edges"]}


def test_a18_missing_entry_structured(tmp_path):
    fl = tmp_path / "files.f"
    fl.write_text(f"{tmp_path/'missing.sv'}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0
    assert data["ok"] is False
    assert data["error_code"] == "E_FILELIST_INCOMPLETE"


def test_a15_session_filelist_define(tmp_path):
    from sv_query.graph_session import GraphSession

    (tmp_path / "defs.svh").write_text("`define UNUSED 1\n")
    (tmp_path / "top.sv").write_text(BODY)
    fl = tmp_path / "files.f"
    fl.write_text(f"+incdir+{tmp_path}\n+define+USE_A\n{tmp_path/'top.sv'}\n")
    gs = GraphSession(filelist=str(fl))
    try:
        drivers = gs.drivers("top.y", depth=1)["drivers"]
        assert [d["id"] for d in drivers] == ["top.a"]
    finally:
        gs.close()
