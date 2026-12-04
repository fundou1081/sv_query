"""P202.5 — function-like macros shared across per-file compilation units."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args):
    proc = subprocess.run([sys.executable, "run_cli.py", *args, "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _fixture(tmp_path: Path) -> Path:
    header = tmp_path / "shared_macros.svh"
    header.write_text("""`ifndef SHARED_MACROS_SVH
`define SHARED_MACROS_SVH
`define MY_ASSERT(__name, __prop) \\
  __name: assert (__prop) else $error("assertion failed");
`endif
""")
    defs = tmp_path / "defs.sv"
    defs.write_text('`include "shared_macros.svh"\nmodule defs; endmodule\n')
    use = tmp_path / "use.sv"
    use.write_text("""module user_mod(input logic a, output logic y);
  assign y = a;
  `MY_ASSERT(chk, 1'b1)
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"+incdir+{tmp_path}\n{defs}\n{use}\n")
    return fl


def test_function_macro_visible_in_later_source(tmp_path):
    rc, data = _run("stats", "--filelist", str(_fixture(tmp_path)))
    assert rc == 0, data
    assert data["ok"] is True
    assert data["result"]["total_nodes"] > 0


def test_shared_macro_prefix_preserves_error_lines(tmp_path):
    fl = _fixture(tmp_path)
    use = tmp_path / "use.sv"
    use.write_text("""module user_mod(input logic a, output logic y);
  assign y = a;
  assign = ;
  `MY_ASSERT(chk, 1'b1)
endmodule
""")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0
    lines = [e.get("line") for e in data.get("elaboration_errors", [])
             if e.get("code") == "ExpectedExpression"]
    assert 3 in lines, data.get("elaboration_errors")


def test_commented_definition_is_not_injected(tmp_path):
    header = tmp_path / "h.svh"
    header.write_text("/*\n`define BAD(x) (x+1)\n*/\n")
    defs = tmp_path / "defs.sv"
    defs.write_text('`include "h.svh"\nmodule defs; endmodule\n')
    body = tmp_path / "body.sv"
    body.write_text("""module body(input logic a, output logic y);
  assign y = `BAD(a);
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"+incdir+{tmp_path}\n{defs}\n{body}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0, data
    assert "UnknownDirective" in str(data.get("elaboration_errors", []))


def test_undef_removes_definition_before_sharing(tmp_path):
    shared = tmp_path / "u.svh"
    shared.write_text("`define GONE(x) (x)\n`undef GONE\n")
    defs = tmp_path / "defs.sv"
    defs.write_text('`include "u.svh"\nmodule defs; endmodule\n')
    body = tmp_path / "body.sv"
    body.write_text("""module body(input logic a, output logic y);
  assign y = `GONE(a);
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"+incdir+{tmp_path}\n{defs}\n{body}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0, data


def test_conflicting_definitions_are_not_guessed(tmp_path):
    a = tmp_path / "a.sv"
    a.write_text('`define M(x) (x+1)\nmodule a; endmodule\n')
    b = tmp_path / "b.sv"
    b.write_text('`define M(x) (x+2)\nmodule b; endmodule\n')
    body = tmp_path / "body.sv"
    body.write_text("""module body(output logic [3:0] y);
  assign y = `M(1);
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"{a}\n{b}\n{body}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0, data
    assert "UnknownDirective" in str(data.get("elaboration_errors", []))


def test_large_macro_prefix_is_recognized_by_line_shift(tmp_path):
    from sv_query.trace.core.source_assignment import compiled_line_shift

    disk = tmp_path / "x.sv"
    disk.write_text("module x; endmodule\n")
    text = ("`timescale 1ns/1ps\n"
            "/* svq-shared-macros */\n"
            + "`define FOO(x) (x)\n" * 100
            + f'`line 1 "{disk}" 0\nmodule x; endmodule\n')
    assert compiled_line_shift(str(disk), text) == 0


def test_long_shared_prefix_keeps_evidence_chain_lines(tmp_path):
    pad = " " * 1600
    header = tmp_path / "big.svh"
    header.write_text("`define BIG_ASSERT(__name) \\\n"
                      "  __name: assert (1'b1) else $error(\"x\");"
                      + pad + "\n")
    defs = tmp_path / "defs.sv"
    defs.write_text('`include "big.svh"\nmodule defs; endmodule\n')
    use = tmp_path / "use.sv"
    use.write_text("""module user_mod(input logic a, output logic y);
  logic t;
  assign t = a;
  assign y = t;
  `BIG_ASSERT(chk)
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"+incdir+{tmp_path}\n{defs}\n{use}\n")
    rc, data = _run("trace", "evidence", "user_mod.y",
                    "--filelist", str(fl), "--chain")
    assert rc == 0, data
    ev = data["result"]["signals"][0]["evidence"][0]
    assert ev["enclosing_assign"]["line_start"] == 4, ev
    assert {x["line_start"] for x in ev["enclosing_chain"]} <= {4, 2, 1}
    assert 4 in {x["line_start"] for x in ev["enclosing_chain"]}


def test_formatting_difference_is_not_silently_merged(tmp_path):
    a = tmp_path / "a.sv"
    a.write_text('`define M(x) (x+1)\nmodule a; endmodule\n')
    b = tmp_path / "b.sv"
    b.write_text('`define M(x) ( x + 1 )\nmodule b; endmodule\n')
    body = tmp_path / "body.sv"
    body.write_text("""module body(output logic [3:0] y);
  assign y = `M(1);
endmodule
""")
    fl = tmp_path / "f.f"
    fl.write_text(f"{a}\n{b}\n{body}\n")
    rc, data = _run("stats", "--filelist", str(fl))
    assert rc != 0, data
    assert "UnknownDirective" in str(data.get("elaboration_errors", []))
