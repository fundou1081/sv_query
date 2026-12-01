"""P200-A06 — async clock/reset roles are semantic, not event-list order."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _edges(tmp_path: Path, body: str) -> set[tuple[str, str]]:
    sv = tmp_path / "ff.sv"
    sv.write_text(body)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "graph", "edges", "--file", str(sv),
         "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    return {(e["src"], e["kind"]) for e in data["result"]["edges"]
            if e["kind"] in {"CLOCK", "RESET"}}


def test_a06_event_roles_not_positional(tmp_path):
    reversed_events = _edges(tmp_path, """module top(input logic clk, rst_n, d,
  output logic q);
  always_ff @(negedge rst_n or posedge clk) begin
    if (!rst_n) q <= 1'b0;
    else q <= d;
  end
endmodule
""")
    assert ("top.clk", "CLOCK") in reversed_events
    assert ("top.rst_n", "RESET") in reversed_events
    assert ("top.rst_n", "CLOCK") not in reversed_events


def test_a06_normal_order_unchanged(tmp_path):
    normal = _edges(tmp_path, """module top(input logic clk, rst_n, d,
  output logic q);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q <= 1'b0;
    else q <= d;
  end
endmodule
""")
    assert ("top.clk", "CLOCK") in normal
    assert ("top.rst_n", "RESET") in normal


def test_a06_sync_reset_is_not_async_event(tmp_path):
    sync = _edges(tmp_path, """module top(input logic clk, rst_n, d,
  output logic q);
  always_ff @(posedge clk) begin
    if (!rst_n) q <= 1'b0;
    else q <= d;
  end
endmodule
""")
    assert ("top.clk", "CLOCK") in sync
    assert not any(kind == "RESET" for _src, kind in sync)
