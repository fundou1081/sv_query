"""P200-A04/A05 — evidence module scope and data-only chains."""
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


def test_a04_evidence_is_module_scoped(tmp_path):
    other = tmp_path / "other.sv"
    other.write_text("""module other(input logic din, output logic q);
  logic unused;
  assign q = din;
endmodule
""")
    top = tmp_path / "top.sv"
    top.write_text("""module top(input logic din, output logic q);
  assign q = din;
endmodule
""")
    filelist = tmp_path / "files.f"
    filelist.write_text("other.sv\ntop.sv\n")
    rc, data = _run("trace", "evidence", "top.q", "--filelist", str(filelist))
    assert rc == 0, data
    ev = data["result"]["signals"][0]["evidence"]
    assert ev["source_location"]["file"].endswith("top.sv")
    assert ev["source_location"]["line_start"] == 2
    assert ev["source_text"] == "assign q = din;"
    assert ev["enclosing_assign"]["file"].endswith("top.sv")


def test_a05_chain_only_data_edges(tmp_path):
    sv = tmp_path / "ff.sv"
    sv.write_text("""module top(input logic clk, rst_n, d, output logic q);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q <= 1'b0;
    else q <= d;
  end
endmodule
""")
    rc, data = _run("trace", "evidence", "top.q", "--file", str(sv), "--chain")
    assert rc == 0, data
    chain = data["result"]["signals"][0]["evidence"]
    signals = {item.get("signal") for item in chain}
    assert "top.q" in signals
    assert "top.d" in signals
    assert "top.clk" not in signals
    assert "top.rst_n" not in signals
