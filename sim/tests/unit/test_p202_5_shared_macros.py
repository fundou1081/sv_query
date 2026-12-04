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
