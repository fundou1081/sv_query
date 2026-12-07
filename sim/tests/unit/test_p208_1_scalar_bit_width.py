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
