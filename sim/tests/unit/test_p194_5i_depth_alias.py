"""P194.5i — depth=1 must not return a dangling bit-range alias as its own driver."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(path: Path, *args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--file", str(path),
         "--json", "--compact", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]["signals"][0]


def _fixture(tmp_path: Path) -> Path:
    sv = tmp_path / "bin2gray.sv"
    sv.write_text(
        "module bin2gray #(parameter WIDTH = 32)(\n"
        "  input [WIDTH-1:0] bin_in, output logic [WIDTH-1:0] gray_out);\n"
        "  logic [WIDTH-1:0] stray;\n"
        "  logic stray_unused;\n"
        "  assign stray_unused = stray[WIDTH-1:0] == 0;\n"
        "  always_comb begin\n"
        "    gray_out[WIDTH-1:0] = bin_in[WIDTH-1:0] ^ (bin_in[WIDTH-1:0] >> 1);\n"
        "  end\n"
        "endmodule\n")
    return sv


def test_depth1_skips_dangling_full_range_alias(tmp_path):
    row = _run(_fixture(tmp_path), "drivers", "gray_out", "--depth", "1")
    ids = [item["id"] for item in row["drivers"]]
    assert "bin2gray.gray_out[31:0]" not in ids
    assert any("bin2gray.bin_in" in item for item in ids)


def test_depth1_input_port_does_not_report_its_own_bit_alias(tmp_path):
    row = _run(_fixture(tmp_path), "drivers", "bin_in", "--depth", "1")
    ids = [item["id"] for item in row["drivers"]]
    assert "bin2gray.bin_in[31:0]" not in ids


def test_fixture_really_contains_the_dangling_alias(tmp_path):
    from sv_query.trace.unified_tracer import UnifiedTracer
    sv = _fixture(tmp_path)
    tracer = UnifiedTracer(sources={str(sv): sv.read_text()}, log_level="ERROR")
    graph = tracer.build_graph()
    # [P215.6 F1] Preserve a real dangling full-range alias as the negative
    # control (``stray[31:0]`` has no driver), while the canonicalized
    # gray_out alias is covered by the separate driven-alias test below.
    assert "bin2gray.stray[31:0]" in graph
    assert graph.in_degree("bin2gray.stray[31:0]") == 0
    assert "bin2gray.bin_in[31:0]" in graph
    assert graph.in_degree("bin2gray.bin_in[31:0]") == 0


def test_depth1_skips_real_dangling_alias_and_driven_alias_is_canonical(tmp_path):
    from sv_query.trace.unified_tracer import UnifiedTracer
    sv = _fixture(tmp_path)
    tracer = UnifiedTracer(sources={str(sv): sv.read_text()}, log_level="ERROR")
    graph = tracer.build_graph()
    # Negative: the dangling alias is skipped, not reported as its own driver.
    assert "bin2gray.stray[31:0]" not in {
        n.id for n in tracer.trace_fanin("bin2gray.stray", depth=1)}
    # Positive: the canonicalized driven alias receives the real driver edge.
    assert graph.in_degree("bin2gray.gray_out[31:0]") == 1
