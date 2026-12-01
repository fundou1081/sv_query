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


def test_p1_conditional_definition_order(tmp_path):
    src = """module top(output logic [7:0] y);
`ifdef USE_X
`define WIDTH 64
`else
`define WIDTH 32
`endif
  logic [`WIDTH-1:0] w;
endmodule
"""
    (tmp_path / "top.sv").write_text(src)
    fl = tmp_path / "files.f"
    fl.write_text(f"+define+USE_X\n{tmp_path/'top.sv'}\n")
    from sv_query.trace.unified_tracer import UnifiedTracer
    tr = UnifiedTracer(filelist=str(fl), log_level="ERROR")
    graph = tr.build_graph(use_cache=False)
    assert graph.get_node("top.w").width == (63, 0)


def test_p1_header_ifdef_sees_filelist_define(tmp_path):
    inc = tmp_path / "inc"
    inc.mkdir()
    (inc / "widths.svh").write_text(
        "`ifdef USE_WIDE\n`define WIDTH 32\n`else\n`define WIDTH 8\n`endif\n")
    (tmp_path / "top.sv").write_text(
        '`include "widths.svh"\nmodule top; logic [`WIDTH-1:0] w; endmodule\n')
    fl = tmp_path / "files.f"
    fl.write_text(f"+incdir+{inc}\n+define+USE_WIDE\n{tmp_path/'top.sv'}\n")
    from sv_query.trace.unified_tracer import UnifiedTracer
    tr = UnifiedTracer(filelist=str(fl), log_level="ERROR")
    graph = tr.build_graph(use_cache=False)
    assert graph.get_node("top.w").width == (31, 0)


def test_p1_define_change_invalidates_filelist_cache(tmp_path):
    (tmp_path / "top.sv").write_text(
        "module top(input logic a, output logic y);\n"
        "`ifdef USE_A\nassign y=a;\n`else\nassign y=1'b0;\n`endif\n"
        "endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"{tmp_path/'top.sv'}\n")
    rc, first = _run("trace", "fanin", "top.y", "--filelist", str(fl))
    assert rc == 0 and first["result"]["signals"][0]["drivers"][0]["id"] == "1'b0"
    fl.write_text(f"+define+USE_A\n{tmp_path/'top.sv'}\n")
    rc, second = _run("trace", "fanin", "top.y", "--filelist", str(fl))
    assert rc == 0
    assert second["result"]["signals"][0]["drivers"][0]["id"] == "top.a"


def test_p1_missing_filelist_json_error_and_no_preprocess(tmp_path):
    fl = tmp_path / "files.f"
    fl.write_text(f"{tmp_path/'missing.sv'}\n")
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc != 0 and data["ok"] is False
    rc, data = _run("trace", "fanin", "top.y", "--filelist", str(fl),
                    "--no-preprocess")
    assert rc != 0 and data["ok"] is False


def test_p1_no_preprocess_missing_valid_is_fatal(tmp_path):
    (tmp_path / "top.sv").write_text("module top; endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"{tmp_path/'top.sv'}\n{tmp_path/'missing.sv'}\n")
    rc, data = _run("trace", "fanin", "top.y", "--filelist", str(fl),
                    "--no-preprocess")
    assert rc != 0 and data["ok"] is False


def test_p1_define_participates_in_sources_cache_key(tmp_path):
    from sv_query.trace.unified_tracer import UnifiedTracer

    src = {str(tmp_path / "top.sv"): "module top; endmodule\n"}
    a = UnifiedTracer(sources=dict(src), defines={"USE_A": "1"})
    b = UnifiedTracer(sources=dict(src), defines={"USE_B": "1"})
    assert a._build_identity(None).key() != b._build_identity(None).key()


def test_p1_one_line_conditionals_and_comments(tmp_path):
    (tmp_path / "top.sv").write_text(
        "module top(input logic a, b, output logic y);\n"
        "`ifdef ENABLE // enable\nassign y=a;\n`else\nassign y=b;\n`endif\n"
        "endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"+define+ENABLE\n{tmp_path/'top.sv'}\n")
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc == 0, data
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                   for e in data["result"]["edges"]}


def test_p1_one_line_conditional_code(tmp_path):
    (tmp_path / "top.sv").write_text(
        "module top(input logic a, b, output logic y); "
        "`ifdef USE_A assign y=a; `else assign y=b; `endif endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"+define+USE_A\n{tmp_path/'top.sv'}\n")
    rc, data = _run("trace", "fanin", "top.y", "--filelist", str(fl))
    assert rc == 0, data
    assert data["result"]["signals"][0]["drivers"][0]["id"] == "top.a"


def test_p1_function_macro_counts_as_defined(tmp_path):
    (tmp_path / "top.sv").write_text(
        "module top(input logic a, b, output logic y);\n"
        "`define ADD(x) x\n`ifdef ADD\nassign y=a;\n`else\nassign y=b;\n"
        "`endif\nendmodule\n")
    rc, data = _run("graph", "edges", "--file", str(tmp_path / "top.sv"))
    assert rc == 0, data
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                   for e in data["result"]["edges"]}


def test_p1_source_order_affects_cache_key(tmp_path):
    a = tmp_path / "a.sv"
    b = tmp_path / "b.sv"
    a.write_text("module a; endmodule\n")
    b.write_text("module b; endmodule\n")
    f1 = tmp_path / "1.f"
    f1.write_text(f"{a}\n{b}\n")
    f2 = tmp_path / "2.f"
    f2.write_text(f"{b}\n{a}\n")
    from sv_query.trace.unified_tracer import UnifiedTracer
    k1 = UnifiedTracer(filelist=str(f1))._build_identity(None).key()
    k2 = UnifiedTracer(filelist=str(f2))._build_identity(None).key()
    assert k1 != k2


def test_p1_directive_text_in_comments_and_strings_is_inert(tmp_path):
    (tmp_path / "top.sv").write_text(
        "module top(input logic a, b, output logic y);\n"
        '`ifdef ENABLE\n'
        "assign y = a; // `else\n"
        "assign y = b; /* `endif */\n"
        "`endif\n"
        'string s;\n'
        'assign s = "`ifdef NOTREAL";\n'
        "endmodule\n")
    fl = tmp_path / "files.f"
    fl.write_text(f"+define+ENABLE\n{tmp_path/'top.sv'}\n")
    rc, data = _run("graph", "edges", "--filelist", str(fl))
    assert rc == 0, data
    assert ("top.a", "top.y") in {(e["src"], e["dst"])
                                   for e in data["result"]["edges"]}
