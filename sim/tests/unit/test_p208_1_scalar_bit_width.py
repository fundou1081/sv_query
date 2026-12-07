"""P208.1 — packed element-select width must be one bit, not (1,0)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]
PORT_SV = """module sub(input logic [7:0] a, output logic [7:0] y, output logic z);
  assign y = a;
  assign z = a[0];
endmodule
module top(input logic [7:0] a, output logic [7:0] y, output logic z);
  sub u(.a(a), .y(y), .z(z));
endmodule
"""
ARRAY_SV = """module top(input logic [7:0] a, input logic [1:0] idx, output logic [7:0] y);
  logic [7:0] mem [0:3];
  assign mem[1] = a;
  assign y = mem[idx];
endmodule
"""


def _run(path: Path, *args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--file", str(path), "--json",
         "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)


def test_instance_port_bit_select_is_scalar(tmp_path):
    sv = tmp_path / "port.sv"
    sv.write_text(PORT_SV)
    nodes = _run(sv, "graph", "nodes", "--detail")["result"]["nodes"]
    widths = {n["id"]: n["width"] for n in nodes}
    assert widths["top.u.a[0]"] == [0, 0]
    assert widths["top.a[0]"] == [0, 0]
    row = _run(sv, "drivers", "top.u.z")["result"]["signals"][0]
    assert row["precision"] == "bit"
    assert row["drivers"][0]["width"] == 1


def test_array_element_keeps_element_width():
    tracer = UnifiedTracer(sources={"array.sv": ARRAY_SV}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    node = graph.get_node("top.mem[1]")
    assert node is not None and node.width == (7, 0)
    assert (node.extra or {}).get("array_element") is True


def test_packed_vector_bit_select_is_scalar_but_whole_vector_is_not(tmp_path):
    sv = tmp_path / "vector.sv"
    sv.write_text("""module top(input logic [1:0] a, output logic z);
  assign z = a[0];
endmodule
""")
    tracer = UnifiedTracer(sources={"v.sv": sv.read_text()}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    assert graph.get_node("top.a[0]").width == (0, 0)
    row = _run(sv, "drivers", "top.a")["result"]["signals"][0]
    assert row["precision"] == "bus"


def test_unpacked_array_port_element_keeps_element_width(tmp_path):
    sv = tmp_path / "array_port.sv"
    sv.write_text("""module sub(input logic [7:0] a [0:3], output logic [7:0] y);
  assign y = a[1];
endmodule
module top(input logic [7:0] a [0:3], output logic [7:0] y);
  sub u(.a(a), .y(y));
endmodule
""")
    nodes = _run(sv, "graph", "nodes", "--detail")["result"]["nodes"]
    widths = {n["id"]: n["width"] for n in nodes}
    assert widths["top.a[1]"] == [7, 0]
    assert widths["top.u.a[1]"] == [7, 0]
    row = _run(sv, "drivers", "top.u.y", "--depth", "2")["result"]["signals"][0]
    assert {d["width"] for d in row["drivers"]} == {8}
    assert {d["precision"] for d in row["drivers"]} == {"bus"}


def test_multidimensional_packed_select_keeps_real_width(tmp_path):
    sv = tmp_path / "packed2d.sv"
    sv.write_text("""module top(input logic [1:0][1:0] p, output logic [1:0] y);
  assign y = p[1];
endmodule
""")
    nodes = _run(sv, "graph", "nodes", "--detail")["result"]["nodes"]
    widths = {n["id"]: n["width"] for n in nodes}
    assert widths["top.p[1]"] == [1, 0]
    row = _run(sv, "drivers", "top.y")["result"]["signals"][0]
    assert row["precision"] == "bus"
    assert row["drivers"][0]["width"] == 2


def test_whole_unpacked_array_is_not_a_scalar_bit_query(tmp_path):
    sv = tmp_path / "array_whole.sv"
    sv.write_text("""module top(input logic [7:0] d, output logic [7:0] y);
  logic mem [0:3];
  assign y = {7'b0, mem[1]};
  assign mem[1] = d[0];
endmodule
""")
    row = _run(sv, "drivers", "top.mem")["result"]["signals"][0]
    assert row["precision"] == "bus"


def test_cached_query_keeps_normalized_width(tmp_path):
    sv = tmp_path / "scalar.sv"
    sv.write_text(PORT_SV)
    env = {**__import__("os").environ, "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    cmd = [sys.executable, "run_cli.py", "drivers", "top.u.z", "--file", str(sv),
           "--json"]
    first = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           timeout=120, env=env)
    second = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                            timeout=120, env=env)
    assert first.returncode == 0 and second.returncode == 0
    row = json.loads(second.stdout)["result"]["signals"][0]
    assert row["precision"] == "bit"
    assert row["drivers"][0]["width"] == 1
