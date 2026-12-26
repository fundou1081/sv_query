#!/usr/bin/env python3
"""P201.2 — differential oracle vs Verilator for bit/struct/latency.

Three small but independent checks:
  * bit: sv_query bit fanin vs simulated slice values
  * struct: sv_query packed-member driver vs simulated struct field
  * latency: sv_query dataflow latency vs simulated cycle count

Requires `verilator` on PATH. Read-only; fixtures are generated in a temp dir.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Legacy cases import sv_query lazily inside their case functions so that the
# P218 matrix dispatch (which must stay independent of sv_query) can run
# without loading it at module scope.

BIT_SV = """module top(input logic [3:0] a, input logic [3:0] b,
  output logic [7:0] y);
  assign y[3:0] = a;
  assign y[7:4] = b;
endmodule
"""
BIT_TB = """module tb;
  logic [3:0] a, b; logic [7:0] y;
  top dut(.a(a), .b(b), .y(y));
  initial begin a = 4'b1010; b = 4'b0101; #1; $display("y=%b", y); $finish; end
endmodule
"""
STRUCT_SV = """typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din;
  assign p1.other = 8'hAA;
  assign p2 = p1;
  assign dout = p2.data;
endmodule
"""
STRUCT_TB = """module tb;
  logic [7:0] din, dout;
  top dut(.din(din), .dout(dout));
  initial begin din = 8'h5A; #1; $display("dout=%02x", dout); $finish; end
endmodule
"""
LAT_SV = """module top(input logic clk, input logic d, output logic q);
  logic r1, r2;
  always_ff @(posedge clk) begin r1 <= d; r2 <= r1; q <= r2; end
endmodule
"""
LAT_TB = """module tb;
  logic clk = 0, d = 0, q;
  top dut(.clk(clk), .d(d), .q(q));
  always #5 clk = ~clk;
  initial begin
    @(negedge clk); d = 1;
    repeat (4) begin @(posedge clk); #1; $display("q=%b", q); end
    $finish;
  end
endmodule
"""


def _build_tracer(name: str, source: str):
    from sv_query.trace.unified_tracer import UnifiedTracer
    tracer = UnifiedTracer(sources={f"{name}.sv": source}, log_level="ERROR")
    tracer.build_graph(required_capabilities={"graph", "mig"})
    return tracer


def _run_verilator(tmp: Path, name: str, dut: str, tb: str) -> str:
    work = tmp / name
    work.mkdir()
    (work / "dut.sv").write_text(dut)
    (work / "tb.sv").write_text(tb)
    obj = work / "obj"
    env = dict(os.environ)
    cxx_inc = Path("/Library/Developer/CommandLineTools/SDKs/"
                   "MacOSX.sdk/usr/include/c++/v1")
    if sys.platform == "darwin" and cxx_inc.is_dir():
        # Some macOS CLT installs omit the C++ include dir from clang's
        # default search path; Verilator's generated makefile honors CXXFLAGS.
        env["CXXFLAGS"] = (env.get("CXXFLAGS", "")
                           + f" -I{cxx_inc}").strip()
    proc = subprocess.run(
        ["verilator", "--binary", "--timing", "-Wno-fatal",
         "--top-module", "tb", "--Mdir", str(obj),
         str(work / "dut.sv"), str(work / "tb.sv")],
        capture_output=True, text=True, timeout=180, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"verilator build failed: {proc.stderr[-1500:]}")
    exe = obj / "Vtb"
    if not exe.is_file():
        raise RuntimeError(f"verilator executable missing: {exe}")
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    if run.returncode != 0:
        raise RuntimeError(f"simulation failed: {run.stderr[-1000:]}")
    return run.stdout


def _bit_case(tmp: Path) -> dict:
    tracer = _build_tracer("bit", BIT_SV)
    a, b = 0b1010, 0b0101
    sim = _run_verilator(tmp, "bit", BIT_SV, BIT_TB)
    m = re.search(r"y=([01]{8})", sim)
    assert m, sim[-500:]
    y = int(m.group(1), 2)
    rows = []
    for bit in range(8):
        ids = [n.id for n in tracer.trace_fanin(f"top.y[{bit}]")]
        if not ids:
            raise AssertionError(f"no bit fanin for y[{bit}]")
        leaf = ids[0]
        mm = re.match(r"top\.([ab])\[(\d+)\]$", leaf)
        if not mm:
            raise AssertionError(f"unexpected bit driver {leaf}")
        src = mm.group(1)
        idx = int(mm.group(2))
        expected = (a if src == "a" else b) >> idx & 1
        actual = y >> bit & 1
        rows.append({"bit": bit, "driver": leaf,
                     "expected": expected, "simulated": actual,
                     "ok": expected == actual})
    return {"case": "bit", "ok": all(r["ok"] for r in rows), "bits": rows}


def _struct_case(tmp: Path) -> dict:
    from sv_query.trace.core.query import session_ops
    tracer = _build_tracer("struct", STRUCT_SV)
    sim = _run_verilator(tmp, "struct", STRUCT_SV, STRUCT_TB)
    m = re.search(r"dout=([0-9a-fA-F]{2})", sim)
    assert m, sim[-500:]
    dout = int(m.group(1), 16)
    claim = session_ops.verify_claim(
        tracer, {"type": "driver", "signal": "top.p2.data",
                 "driver": "top.p1.other"})
    wrong = session_ops.verify_claim(
        tracer, {"type": "driver", "signal": "top.p2.data",
                 "driver": "top.p1.data"})
    return {
        "case": "struct",
        "ok": dout == 0xAA and claim["status"] == "verified"
              and wrong["status"] == "contradicted",
        "simulated_dout": f"{dout:02x}",
        "expected_dout": "aa",
        "claim_status": claim["status"],
        "wrong_member_status": wrong["status"],
    }


def _latency_case(tmp: Path) -> dict:
    from sv_query.trace.core.graph.dataflow import DataFlowGraph
    tracer = _build_tracer("lat", LAT_SV)
    sim = _run_verilator(tmp, "lat", LAT_SV, LAT_TB)
    qs = [int(x) for x in re.findall(r"q=([01])", sim)]
    first = next((i + 1 for i, q in enumerate(qs) if q == 1), None)
    df = DataFlowGraph(tracer.get_graph(), tracer.get_module_graph()).analyze(
        "top.d", "top.q", max_paths=1)
    return {
        "case": "latency",
        "ok": first == df.primary_latency_cycles == 3,
        "simulated_cycles": first,
        "sv_query_latency": df.primary_latency_cycles,
        "sim_q": qs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="", help="optional JSON report path")
    parser.add_argument("--matrix", default="", help="p218 differential table")
    parser.add_argument("--check-table", action="store_true")
    parser.add_argument("--regenerate", action="store_true")
    parser.add_argument("--justify", default="")
    args = parser.parse_args(argv)
    if args.matrix == "p218":
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "p218_oracle_gen", ROOT / "tools/p218_oracle_gen.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        passthrough = []
        if args.check_table:
            passthrough.append("--check-table")
        if args.out:
            passthrough.extend(["--out", args.out])
        if args.regenerate:
            passthrough.append("--regenerate")
        if args.justify:
            passthrough.extend(["--justify", args.justify])
        return gen.main(passthrough)
    if shutil.which("verilator") is None:
        print("verilator not found", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="svq_oracle_") as td:
        tmp = Path(td)
        rows = [_bit_case(tmp), _struct_case(tmp), _latency_case(tmp)]
    report = {"ok": all(r["ok"] for r in rows), "cases": rows,
              "verilator": subprocess.run(
                  ["verilator", "--version"], capture_output=True,
                  text=True).stdout.splitlines()[0]}
    for row in rows:
        print(f"{row['case']}: {'PASS' if row['ok'] else 'FAIL'} {row}")
    if args.out:
        Path(args.out).write_text(
            __import__("json").dumps(report, indent=2) + "\n")
    print(__import__("json").dumps({"ok": report["ok"],
                                     "cases": len(rows)}))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
