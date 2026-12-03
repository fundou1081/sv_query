"""P201.3 — residual P2 semantics: nested generate, snapshot children, defines."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str, env=None):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
        env={**os.environ, **(env or {})})
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_p3_nested_generate_local_struct(tmp_path):
    sv = tmp_path / "nested.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data;
  logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  generate if (1'b1) begin : OUTER
    if (1'b1) begin : INNER
      t_t a,b;
      assign a.data=din; assign a.other=8'hAA;
      assign b=a; assign dout=b.data;
    end
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.dout", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert {"top.OUTER.INNER.a.data", "top.OUTER.INNER.b.data",
            "top.din"} <= ids
    assert not any("OUTER.OUTER" in x for x in ids)


def test_p3_snapshot_root_children(tmp_path):
    snaps = tmp_path / "snaps"
    cache = tmp_path / "cache"
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps),
           "SVQ_CACHE_DIR": str(cache)}
    fixture = str(ROOT / "sim/tests/fixtures/scheduler_minimal/filelist.f")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "snapshot", "save", fixture,
         "--filelist", fixture, "--tag", "s", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=180, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    from sv_query.graph_session import GraphSession
    old_s, old_c = os.environ.get("SVQ_SNAPSHOT_DIR"), os.environ.get("SVQ_CACHE_DIR")
    os.environ["SVQ_SNAPSHOT_DIR"], os.environ["SVQ_CACHE_DIR"] = str(snaps), str(cache)
    try:
        gs = GraphSession(from_snapshot="s")
        try:
            root = gs.scope("$root")
        finally:
            gs.close()
    finally:
        if old_s is None:
            os.environ.pop("SVQ_SNAPSHOT_DIR", None)
        else:
            os.environ["SVQ_SNAPSHOT_DIR"] = old_s
        if old_c is None:
            os.environ.pop("SVQ_CACHE_DIR", None)
        else:
            os.environ["SVQ_CACHE_DIR"] = old_c
    assert len(root["children"]) == 7
    assert all(c["full_path"].startswith("Scheduler_minimal.") for c in root["children"])


def test_p3_cross_file_define_no_preprocess_fails(tmp_path):
    defs = tmp_path / "defs.sv"
    defs.write_text("`define W 1\n")
    top = tmp_path / "top.sv"
    top.write_text("""module top(input logic a, output logic y);
`ifdef W
  assign y = a;
`else
  assign y = 1'b0;
`endif
endmodule
""")
    filelist = tmp_path / "f.f"
    filelist.write_text(f"{defs}\n{top}\n")
    rc, data = _run("drivers", "top.y", "--filelist", str(filelist),
                    "--no-preprocess")
    assert rc != 0
    assert "cross-file RTL `define requires preprocessing" in data["error"]
    rc, data = _run("drivers", "top.y", "--filelist", str(filelist))
    assert rc == 0, data
    assert [d["id"] for d in data["result"]["signals"][0]["drivers"]] == ["top.a"]


def test_p3_gated_clock_is_not_a_data_signal(tmp_path):
    sv = tmp_path / "gated.sv"
    sv.write_text("""module top(input logic clk, en, d, output logic q);
  logic gclk;
  assign gclk = clk & en;
  always_ff @(posedge gclk) q <= d;
endmodule
""")
    from sv_query.trace.unified_tracer import UnifiedTracer
    graph = UnifiedTracer(sources={"top.sv": sv.read_text()}).build_graph()
    assert graph.get_node("top.gclk").is_clock is True
    assert graph.get_node("top.en").is_clock is False
