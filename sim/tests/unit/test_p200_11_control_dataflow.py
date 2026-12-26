"""P200-A11/A12/A13 — control edges, REG-source latency, bit-hint budget."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _write(tmp_path, body):
    sv = tmp_path / "t.sv"
    sv.write_text(body)
    return sv


def _run(*args):
    env = {**os.environ, "SVQ_CACHE_DIR": "/tmp/p2011_cache"}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    return proc, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_a11_control_edges_not_drivers(tmp_path):
    sv = _write(tmp_path, """module top(input logic clk, rst_n, en, d,
  output logic q);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 1'b0;
    else if (en) q <= d;
endmodule
""")
    proc, data = _run("controlflow", "analyze", "top.q", "--file", str(sv))
    assert proc.returncode == 0, data
    edges = [c["edge"] for cd in data["result"]["conditioned_drivers"]
             for c in cd["conditions"]]
    assert edges
    assert not any(e["src"] in ("top.clk", "top.rst_n") for e in edges)
    assert not any(e["kind"] in ("CLOCK", "RESET") for e in edges)


def test_a12_register_boundary_latency(tmp_path):
    sv = _write(tmp_path, """module top(input logic clk,
  input logic [7:0] d, output logic [7:0] q);
  logic [7:0] r1, r2;
  always_ff @(posedge clk) begin
    r1 <= d; r2 <= r1; q <= r2;
  end
endmodule
""")
    proc, data = _run("dataflow", "analyze", "top.r1", "top.r2",
                      "--file", str(sv))
    assert proc.returncode == 0, data
    assert data["result"]["primary_latency_cycles"] == 1
    assert data["result"]["paths"][0]["latency_cycles"] == 1


def test_a13_timeout_budget_covers_bit_hints():
    from sv_query.cli.core.semantic._bit_hints import dataflow_bit_paths

    class Graph:
        def __init__(self):
            self._nodes = [f"top.bus[{i}]" for i in range(100)]

        def nodes(self):
            return self._nodes

        def out_degree(self, _node):
            return 1

        class Node:
            extra = {}
            bit_range = "[0]"

        def get_node(self, _node_id):
            return self.Node() if "[" in _node_id else None

    class Result:
        is_reachable = False
        paths_count = 0
        truncated = False

    class DFG:
        def __init__(self):
            self.calls = 0

        def analyze(self, *args, **kwargs):
            self.calls += 1
            time.sleep(0.03)
            return Result()

    dfg = DFG()
    started = time.monotonic()
    payload = dataflow_bit_paths(
        dfg, Graph(), "top.bus", "top.out", timeout_s=0.08)
    elapsed = time.monotonic() - started
    assert dfg.calls < 100
    assert elapsed < 0.5
    assert payload.get("bit_node_paths_truncated") is True


def test_a11_reset_constant_branch_keeps_both_conditions(tmp_path):
    sv = _write(tmp_path, """module synchronizer #(parameter WIDTH=1,
  parameter RESET_STATE=0)
  (input clk, input reset, output logic [WIDTH-1:0] data_o,
   input [WIDTH-1:0] data_i);
  logic [WIDTH-1:0] sync0;
  always_ff @(posedge clk, posedge reset) begin
    if (reset) sync0 <= WIDTH'(RESET_STATE);
    else sync0 <= data_i;
  end
endmodule
""")
    proc, data = _run("controlflow", "analyze", "synchronizer.sync0",
                      "--file", str(sv))
    assert proc.returncode == 0, data
    edges = [c["edge"] for cd in data["result"]["conditioned_drivers"]
             for c in cd["conditions"]]
    assert {e["src"] for e in edges} == {"synchronizer.data_i"}
    assert not any(e["kind"] in ("CLOCK", "RESET") for e in edges)
    assert any("reset" in w and "[Mutex]" in w
               for w in data["result"]["warnings"])



def test_a13_cli_passes_remaining_budget_to_bit_hints(tmp_path, monkeypatch,
                                                      capsys):
    from sv_query.cli.core.semantic import dataflow as dfcli
    from sv_query.trace.core.graph import dataflow as dfcore

    sv = _write(tmp_path, """module top(input logic [7:0] a,
  output logic [7:0] y);
  assign y = a;
endmodule
""")
    fake_result = dfcore.DataFlowResult(
        from_signal="top.a", to_signal="top.y",
        is_reachable=False, paths_count=0)
    monkeypatch.setattr(dfcore.DataFlowGraph, "analyze",
                        lambda *args, **kwargs: fake_result)
    seen = {}

    def fake_hints(dfg, graph, from_id, to_id, *, max_expansions, timeout_s):
        seen["timeout_s"] = timeout_s
        return {"bit_node_paths_truncated": True}

    monkeypatch.setattr(dfcli, "dataflow_bit_paths", fake_hints)
    from typer.testing import CliRunner

    from sv_query.cli.main import app as cli_app
    result = CliRunner().invoke(
        cli_app,
        ["dataflow", "analyze", "top.a", "top.y", "--file", str(sv),
         "--timeout", "1", "--json"])
    assert result.exit_code == 0, result.output
    assert 0.0 < seen["timeout_s"] <= 1.0
    payload = [line for line in result.output.splitlines()
               if line.strip().startswith("{")][-1]
    data = json.loads(payload)
    assert data["result"]["bit_node_paths_truncated"] is True
