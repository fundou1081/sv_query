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


def test_p3_nested_generate_for_else_case(tmp_path):
    cases = {
        "for": """generate if (1'b1) begin : OUTER
    for (genvar i=0;i<2;i++) begin : G
      if (1'b1) begin : INNER
        t_t a,b; assign a.data=din; assign a.other=8'hAA;
        assign b=a; assign dout=b.data;
      end
    end
  end endgenerate""",
        "else": """generate if (1'b1) begin : OUTER
    if (1'b0) begin : THEN
      t_t a,b; assign a.data=din; assign a.other=8'hAA;
      assign b=a; assign dout=b.data;
    end else begin : ELSE
      t_t a,b; assign a.data=din; assign a.other=8'hAA;
      assign b=a; assign dout=b.data;
    end
  end endgenerate""",
        "case": """generate if (1'b1) begin : OUTER
    case (1)
      1: begin : ONE
        t_t a,b; assign a.data=din; assign a.other=8'hAA;
        assign b=a; assign dout=b.data;
      end
      default: begin : ZERO
        t_t a,b; assign a.data=din; assign a.other=8'hBB;
        assign b=a; assign dout=b.data;
      end
    endcase
  end endgenerate""",
    }
    targets = {"for": "top.OUTER.G[1].INNER",
               "else": "top.OUTER.ELSE", "case": "top.OUTER.ONE"}
    header = "typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;\n"
    for name, body in cases.items():
        sv = tmp_path / f"{name}.sv"
        sv.write_text(header + f"""module top(input logic [7:0] din,
  output logic [7:0] dout);
  {body}
endmodule
""")
        rc, data = _run("drivers", f"{targets[name]}.b.other",
                        "--file", str(sv))
        assert rc == 0, data
        rows = data["result"]["signals"][0]["drivers"]
        ids = {d["id"] for d in rows}
        assert f"{targets[name]}.a.other" in ids, (name, rows)
        assert any(d.get("width") == 8 for d in rows), (name, rows)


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
    # A local define used only in its own file is valid without preprocessing.
    local = tmp_path / "local.sv"
    local.write_text("""`define L 1
module m_local(input logic a, output logic y);
`ifdef L
  assign y = a;
`endif
endmodule
""")
    other = tmp_path / "other.sv"
    other.write_text("module m_other(input logic a, output logic y);"
                     " assign y=a; endmodule\n")
    local_fl = tmp_path / "local.f"
    local_fl.write_text(f"{local}\n{other}\n")
    rc_local, data_local = _run("drivers", "m_local.y",
                                "--filelist", str(local_fl),
                                "--no-preprocess")
    assert rc_local == 0, data_local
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


def test_p3_outer_generate_local_not_shadowed_by_inner(tmp_path):
    sv = tmp_path / "outer.sv"
    sv.write_text("""module top(input logic [7:0] din, output logic [7:0] dout);
  generate if (1'b1) begin : OUTER
    logic [7:0] s;
    if (1'b1) begin : INNER
      assign s = din;
      assign dout = s;
    end
  end endgenerate
endmodule
""")
    rc, data = _run("graph", "nodes", "--file", str(sv))
    assert rc == 0, data
    ids = {n["id"] for n in data["result"]["nodes"]}
    assert "top.OUTER.s" in ids
    assert not any("OUTER.INNER.s" in x for x in ids)


def test_p3_nested_else_if_final_branch(tmp_path):
    sv = tmp_path / "elseif.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data;
  logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  generate if (1'b1) begin : OUTER
    if (1'b0) begin : A
      logic x;
    end else if (1'b0) begin : B
      logic y;
    end else begin : C
      t_t a,b;
      assign a.data=din; assign a.other=8'hAA;
      assign b=a; assign dout=b.data;
    end
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.OUTER.C.b.other", "--file", str(sv))
    assert rc == 0, data
    rows = data["result"]["signals"][0]["drivers"]
    assert "top.OUTER.C.a.other" in {d["id"] for d in rows}
    assert any(d.get("width") == 8 for d in rows)


def test_p3_no_preprocess_allows_duplicate_local_and_comment_mentions(tmp_path):
    a = tmp_path / "a.sv"
    a.write_text("""`define W 1
module m_a(input logic x, output logic y);
`ifdef W
  assign y=x;
`endif
endmodule
""")
    b = tmp_path / "b.sv"
    b.write_text("""`define W 2
module m_b(input logic x, output logic y);
`ifdef W
  assign y=x;
`endif
endmodule
""")
    two = tmp_path / "two.f"
    two.write_text(f"{a}\n{b}\n")
    rc, data = _run("drivers", "m_a.y", "--filelist", str(two),
                    "--no-preprocess")
    assert rc == 0, data

    c = tmp_path / "c.sv"
    c.write_text("// mentions `W only in a line comment\n"
                 "/* a block comment mentions `define W too */\n"
                 "module m_c(input logic x, output logic y);"
                 " assign y=x; endmodule\n")
    comment = tmp_path / "comment.f"
    comment.write_text(f"{a}\n{c}\n")
    rc, data = _run("drivers", "m_a.y", "--filelist", str(comment),
                    "--no-preprocess")
    assert rc == 0, data
