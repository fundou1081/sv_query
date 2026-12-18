"""P200-A03 — packed struct assignment uses member offsets, not names."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

FIXTURE = """typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din; assign p1.other = 8'hAA;
  assign p2 = p1; assign dout = p2.data;
endmodule
"""


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _claim(sv: Path, **claim) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", json.dumps(claim), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]


def test_a03_packed_member_offsets(tmp_path):
    sv = tmp_path / "struct.sv"
    sv.write_text(FIXTURE)
    rc, data = _run("drivers", "top.p2.data", "--file", str(sv))
    assert rc == 0, data
    drivers = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert "top.p1.other" in drivers
    assert "top.p1.data" not in drivers
    assert _claim(sv, type="driver", signal="top.p2.data",
                  driver="top.p1.data")["status"] == "contradicted"
    assert _claim(sv, type="driver", signal="top.p2.data",
                  driver="top.p1.other")["status"] == "verified"


def test_a03_dataflow_does_not_cross_wrong_member(tmp_path):
    sv = tmp_path / "struct.sv"
    sv.write_text(FIXTURE)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "dataflow", "analyze", "top.din",
         "top.dout", "--file", str(sv), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["result"]["is_reachable"] is False


def test_a03_chained_struct_assignments(tmp_path):
    sv = tmp_path / "chain.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  t_t p1,p2,p3;
  assign p1.data=din; assign p1.other=8'hAA;
  assign p2=p1; assign p3=p2; assign dout=p3.data;
endmodule
""")
    rc, data = _run("drivers", "top.p3.data", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert {"top.p2.data", "top.p1.data", "top.din"} <= ids


def test_a03_net_and_port_structs(tmp_path):
    sv = tmp_path / "wire.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module top(input t_t p, output t_t q);
  wire t_t p1,p2;
  assign p1=p; assign p2=p1; assign q=p2;
endmodule
""")
    rc, data = _run("drivers", "top.q.data", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert "top.p.data" in ids


def test_a03_block_local_struct(tmp_path):
    sv = tmp_path / "block.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  always_comb begin
    t_t a,b;
    a.data=din; a.other=8'hAA;
    b=a;
    dout=b.data;
  end
endmodule
""")
    rc, data = _run("drivers", "top.b.data", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert "top.din" in ids


def test_a03_single_member_struct(tmp_path):
    sv = tmp_path / "one.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; } one_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  one_t a,b; assign a.data=din; assign b=a; assign dout=b.data;
endmodule
""")
    rc, data = _run("drivers", "top.b.data", "--file", str(sv))
    assert rc == 0, data
    assert "top.din" in {d["id"] for d in data["result"]["signals"][0]["drivers"]}


def test_a03_unequal_partitions_do_not_parent_lift(tmp_path):
    sv = tmp_path / "regran.sv"
    sv.write_text("""typedef struct packed { logic [7:0] lo; logic [7:0] hi; } src_t;
typedef struct packed { logic [3:0] a; logic [3:0] b; logic [7:0] hi; } dst_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  src_t s; dst_t d;
  assign s.hi = din; assign s.lo = 8'hAA;
  assign d = s; assign dout = d.a;
endmodule
""")
    rc, data = _run("drivers", "top.d.a", "--file", str(sv))
    assert rc == 0, data
    assert data["result"]["signals"][0]["drivers"] == []
    assert _claim(sv, type="driver", signal="top.d.a",
                  driver="top.din", transitive=True)["status"] != "verified"


def test_a03_widening_high_member_not_parent_lifted(tmp_path):
    sv = tmp_path / "widen.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; } small_t;
typedef struct packed { logic [7:0] data; logic [7:0] other; } big_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  small_t s; big_t b;
  assign s.data = din; assign b = s; assign dout = b.data;
endmodule
""")
    rc, data = _run("drivers", "top.b.data", "--file", str(sv))
    assert rc == 0, data
    assert data["result"]["signals"][0]["drivers"] == []
    assert _claim(sv, type="driver", signal="top.b.data",
                  driver="top.din", transitive=True)["status"] != "verified"


def test_a03_named_block_struct(tmp_path):
    sv = tmp_path / "namedblock.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  always_comb begin: blk
    t_t a,b;
    a.data=din; a.other=8'hAA;
    b=a;
    dout=b.data;
  end
endmodule
""")
    rc, data = _run("drivers", "top.b.data", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert "top.din" in ids


def test_a03_nested_struct_recursive_expansion(tmp_path):
    sv = tmp_path / "nested.sv"
    sv.write_text("""typedef struct packed { logic [3:0] a; logic [3:0] b; } inner_t;
typedef struct packed { inner_t i; logic [3:0] c; } outer_t;
module top(input logic [3:0] din, output logic [7:0] dout);
  outer_t x,y;
  assign x.i.a = din; assign x.i.b = 4'h0; assign x.c = 4'h0;
  assign y = x; assign dout = y.i;
endmodule
""")
    rc, data = _run("drivers", "top.y.i.a", "--file", str(sv))
    assert rc == 0, data
    assert "top.x.i.a" in {d["id"] for d in data["result"]["signals"][0]["drivers"]}


def test_a03_instance_struct_ports_expand(tmp_path):
    sv = tmp_path / "inst.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module sub(input t_t i, output t_t o); assign o = i; endmodule
module top(input logic [7:0] din, output logic [7:0] dout);
  t_t a,b;
  assign a.data=din; assign a.other=8'hAA;
  sub u(.i(a), .o(b));
  assign dout=b.data;
endmodule
""")
    rc, data = _run("drivers", "top.b.data", "--file", str(sv))
    assert rc == 0, data
    assert "top.u.o.data" in {d["id"] for d in data["result"]["signals"][0]["drivers"]}


def test_a03_undriven_member_not_hijacked(tmp_path):
    sv = tmp_path / "hijack.sv"
    sv.write_text("""typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [15:0] z);
  t_t p;
  assign p.a = x;
  assign z = {p.b, p.a};
endmodule
""")
    rc, data = _run("drivers", "top.p.b", "--file", str(sv))
    assert rc == 0, data
    assert data["result"]["signals"][0]["drivers"] == []


def test_a03_whole_struct_concat_source_projects_literal_member(tmp_path):
    sv = tmp_path / "concat.sv"
    sv.write_text("""typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [15:0] z);
  t_t p;
  assign p = {x, 8'h00};
  assign z = p;
endmodule
""")
    # P215.4d R1/M1 supersedes the P215.3.2g negative: the concat literal
    # segment is now an exact member fact p.b = 8'd0 (x still not a driver).
    rc, data = _run("drivers", "top.p.b", "--file", str(sv))
    assert rc == 0, data
    assert {d["id"] for d in data["result"]["signals"][0]["drivers"]} == {"8'd0"}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", '{"type":"driver","signal":"top.p.b","driver":"top.x",'
                    '"transitive":true}', "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert json.loads(proc.stdout)["result"]["status"] != "verified"


def test_a03_generate_local_struct(tmp_path):
    sv = tmp_path / "gen.sv"
    sv.write_text("""typedef struct packed { logic [7:0] data; logic [7:0] other; } t_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  generate if (1'b1) begin : GEN
    t_t a,b;
    assign a.data=din; assign a.other=8'hAA;
    assign b=a;
    assign dout=b.data;
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.dout", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert {"top.GEN.b.data", "top.GEN.a.data", "top.din"} <= ids


def test_a03_unused_generate_local_does_not_hijack_module_struct(tmp_path):
    sv = tmp_path / "collision.sv"
    sv.write_text("""typedef struct packed { logic [7:0] other; logic [7:0] data; } gt_t;
typedef struct packed { logic [7:0] data; logic [7:0] other; } mt_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  mt_t a,b;
  assign b.data=din; assign b.other=8'hAA;
  assign a=b; assign dout=a.data;
  generate if (1'b1) begin : GEN
    gt_t a;
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.a.data", "--file", str(sv))
    assert rc == 0, data
    ids = {d["id"] for d in data["result"]["signals"][0]["drivers"]}
    assert "top.b.data" in ids
    assert "top.b.other" not in ids
