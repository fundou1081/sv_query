"""P202-A4 — instance output connection must target the declared parent net."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_connection_uses_parent_net_not_generate_scope(tmp_path):
    sv = tmp_path / "conn.sv"
    sv.write_text("""module sub(output logic [7:0] rdata_o);
  assign rdata_o = 8'hA5;
endmodule
module top(output logic [7:0] fetch_rdata);
  generate if (1'b1) begin : gen
    sub u_sub(.rdata_o(fetch_rdata));
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.fetch_rdata", "--file", str(sv))
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert row["count"] == 1
    assert [d["id"] for d in row["drivers"]] == ["top.gen.u_sub.rdata_o"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.fetch_rdata" in ids
    assert "top.gen.fetch_rdata" not in ids
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", '{"type":"driver","signal":"top.fetch_rdata",'
                    '"driver":"top.gen.u_sub.rdata_o","transitive":false}',
         "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    claim = json.loads(proc.stdout)
    assert claim["result"]["status"] == "verified"


def test_generate_local_connection_stays_local(tmp_path):
    sv = tmp_path / "local.sv"
    sv.write_text("""module sub(output logic [7:0] rdata_o);
  assign rdata_o = 8'h5A;
endmodule
module top(output logic [7:0] out);
  generate if (1'b1) begin : gen
    logic [7:0] local_sig;
    sub u_sub(.rdata_o(local_sig));
    assign out = local_sig;
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.gen.local_sig", "--file", str(sv))
    assert rc == 0, data
    assert [d["id"] for d in data["result"]["signals"][0]["drivers"]] == [
        "top.gen.u_sub.rdata_o"]


def test_nested_generate_for_module_net_keeps_parent_scope(tmp_path):
    sv = tmp_path / "nested_for.sv"
    sv.write_text("""module sub(output logic y); assign y = 1'b1; endmodule
module top(output logic out);
  wire y;
  genvar i, j;
  generate for (i=0;i<1;i=i+1) begin : G1
    for (j=0;j<1;j=j+1) begin : G2
      sub u_sub(.y(y));
    end
  end endgenerate
  assign out = y;
endmodule
""")
    rc, data = _run("drivers", "top.y", "--file", str(sv))
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert [d["id"] for d in row["drivers"]] == [
        "top.G1[0].G2[0].u_sub.y"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.G1[0].y" not in ids
    assert "top.G1[0].G2[0].y" not in ids


def test_outer_generate_local_survives_nested_for(tmp_path):
    sv = tmp_path / "outer_local.sv"
    sv.write_text("""module sub(output logic y); assign y=1'b1; endmodule
module top(output logic out);
  generate if (1'b1) begin : outer
    logic outer_sig;
    genvar j;
    for (j=0;j<1;j=j+1) begin : G2
      sub u_sub(.y(outer_sig));
    end
    assign out = outer_sig;
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.outer.outer_sig", "--file", str(sv))
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert [d["id"] for d in row["drivers"]] == [
        "top.outer.G2[0].u_sub.y"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.outer_sig" not in ids


def test_generate_inside_instantiated_module(tmp_path):
    sv = tmp_path / "nested_inst.sv"
    sv.write_text("""module sub(output logic [7:0] rdata_o);
  assign rdata_o = 8'h44;
endmodule
module m1(output logic [7:0] y);
  genvar i;
  generate for (i=0;i<1;i=i+1) begin : G
    sub u_sub(.rdata_o(y));
  end endgenerate
endmodule
module top(output logic [7:0] y);
  m1 u_m1(.y(y));
endmodule
""")
    rc, data = _run("drivers", "top.y", "--file", str(sv))
    assert rc == 0, data
    assert data["result"]["signals"][0]["count"] == 1
    rc, inner = _run("drivers", "top.u_m1.y", "--file", str(sv))
    assert [d["id"] for d in inner["result"]["signals"][0]["drivers"]] == [
        "top.u_m1.G[0].u_sub.rdata_o"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.u_m1.G[0].y" not in ids


def test_instance_array_generate_output_connection_scope(tmp_path):
    sv = tmp_path / "instarray.sv"
    sv.write_text("""module sub(output logic y); assign y = 1'b1; endmodule
module mid(output logic y);
  logic mid_net;
  genvar i;
  generate for (i=0;i<1;i=i+1) begin : G
    sub u_sub(.y(mid_net));
  end endgenerate
  assign y = mid_net;
endmodule
module top(output logic [1:0] y);
  mid arr[2] (.y(y));
endmodule
""")
    rc, data = _run("drivers", "top.arr[0].mid_net", "--file", str(sv))
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert [d["id"] for d in row["drivers"]] == [
        "top.arr[0].G[0].u_sub.y"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.arr[0].G[0].mid_net" not in ids


def test_instance_array_instantiation_site_uses_parent_net(tmp_path):
    sv = tmp_path / "instarray_site.sv"
    sv.write_text("""module sub(input logic a, output logic y);
  assign y = a;
endmodule
module top(input logic a, output logic [1:0] y);
  sub arr[2] (.a(a), .y(y));
endmodule
""")
    rc, loads = _run("loads", "top.a", "--file", str(sv), "--depth", "1")
    assert rc == 0, loads
    assert loads["result"]["signals"][0]["count"] == 2
    rc, drivers = _run("drivers", "top.y", "--file", str(sv))
    assert rc == 0, drivers
    # [P215.6 P215.4e exact typed connection] Both instance-array entries
    # project their same-index bit facts: instance output/input bits plus the
    # shared top.a[0] source; the old coarse bus-only list had 2 entries.
    assert drivers["result"]["signals"][0]["count"] == 5
    assert {d["id"] for d in drivers["result"]["signals"][0]["drivers"]} == {
        "top.a[0]", "top.arr[0].a[0]", "top.arr[0].y",
        "top.arr[1].a[0]", "top.arr[1].y"}


def test_same_name_nested_instance_not_treated_as_array(tmp_path):
    sv = tmp_path / "same_name.sv"
    sv.write_text("""module leaf(input logic a, output logic y);
  assign y = a;
endmodule
module m2(input logic a, output logic y);
  leaf u_leaf(.a(a), .y(y));
endmodule
module m1(output logic y);
  logic m1_net;
  m2 u(.a(m1_net), .y(y));
  assign m1_net = 1'b1;
endmodule
module top(output logic y);
  m1 u(.y(y));
endmodule
""")
    rc, loads = _run("loads", "top.u.m1_net", "--file", str(sv))
    assert rc == 0, loads
    assert loads["result"]["signals"][0]["count"] == 6
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.m1_net" not in ids


def test_generate_label_instance_same_name_output(tmp_path):
    sv = tmp_path / "gen_label_same.sv"
    sv.write_text("""module leaf(input logic a, output logic y);
  assign y = a;
endmodule
module top(output logic y);
  generate if (1'b1) begin : G
    logic net;
    leaf G(.a(net), .y(y));
    assign net = 1'b1;
  end endgenerate
endmodule
""")
    rc, drivers = _run("drivers", "top.y", "--file", str(sv))
    assert rc == 0, drivers
    assert [d["id"] for d in drivers["result"]["signals"][0]["drivers"]] == [
        "top.G.G.y"]
    rc, loads = _run("loads", "top.G.net", "--file", str(sv))
    assert loads["result"]["signals"][0]["count"] == 3
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.G.y" not in ids


def test_instance_array_named_like_generate_block(tmp_path):
    sv = tmp_path / "gen_label_array.sv"
    sv.write_text("""module sub(input logic a, output logic y);
  assign y = a;
endmodule
module top(input logic a, output logic [1:0] y);
  generate if (1'b1) begin : G
    logic net;
    sub G[2] (.a(a), .y(y));
  end endgenerate
endmodule
""")
    rc, drivers = _run("drivers", "top.y", "--file", str(sv))
    assert rc == 0, drivers
    # [P215.6 P215.4e exact typed connection] Same-index bits through both
    # generate-local instance entries and their shared top.a[0] source.
    assert [d["id"] for d in drivers["result"]["signals"][0]["drivers"]] == [
        "top.G.G[0].a[0]", "top.G.G[0].y",
        "top.G.G[1].a[0]", "top.G.G[1].y", "top.a[0]"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.G.G[0].G[0]" not in ids
    assert "top.G.G[0].G[0].y" not in ids
