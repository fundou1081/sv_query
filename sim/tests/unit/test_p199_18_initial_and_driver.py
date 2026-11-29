"""P199.18 — evidence prefers data drivers and supports initial blocks."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _evidence(sv: Path, signal: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", signal,
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["result"]["signals"][0]["evidence"]


def test_initial_block_evidence(tmp_path):
    sv = tmp_path / "initial.sv"
    sv.write_text(
        "module top(input logic d, output logic q);\n"
        "  initial q = d;\n"
        "endmodule\n")
    ev = _evidence(sv, "top.q")
    assert ev["semantic_assignment"] is True
    assert ev["assignment_authority"] == "semantic"
    assert ev["enclosing_initial"] is not None
    assert ev["source_location"]["line_start"] == 2
    assert ev["is_verified"] is True


def test_evidence_does_not_pick_clock_edge(tmp_path):
    from sv_query.trace.core.graph.contracts import is_data_edge
    from sv_query.trace.core.trace_evidence import TraceEvidenceResolver
    from sv_query.trace.unified_tracer import UnifiedTracer
    sv = tmp_path / "clock_driver.sv"
    sv.write_text(
        "module top(input logic clk, input logic en, input logic d, "
        "output logic q);\n"
        "  always_ff @(posedge clk) begin\n"
        "    q <= 1'b0;\n"
        "    if (en) q <= d;\n"
        "  end\n"
        "endmodule\n")
    tracer = UnifiedTracer(files=[str(sv)], log_level="ERROR")
    graph = tracer.build_graph()
    resolver = TraceEvidenceResolver(graph, tracer._get_adapter())
    assert is_data_edge(resolver._find_incoming_edge("top.q")) is True
    ev = _evidence(sv, "top.q")
    assert ev["source_location"]["line_start"] in (3, 4)
    assert "clk" not in ev["source_text"]
    assert ev["assignment_authority"] == "semantic"
    assert ev["is_verified"] is True


def test_snapshot_merge_does_not_verify_condition_text():
    from sv_query.cli.core.semantic.trace_evidence import _merge_snapshot_authority

    ev = {
        "signal": "top.cpuregs[latched_rd]",
        "source_text": "if (resetn && cpuregs_write && latched_rd)",
        "assignment_signal": "top.cpuregs[latched_rd]",
        "assignment_line": None,
        "semantic_assignment": False,
    }
    fallback = {
        "assignment_signal": "top.cpuregs[latched_rd]",
        "assignment_line": 1344,
        "assignment_authority": "text",
        "verification_basis": "assignment",
        "is_verified": True,
        "credibility_score": 1.0,
    }
    merged = _merge_snapshot_authority(ev, fallback)
    assert merged.get("is_verified") is not True
    assert merged.get("assignment_line") is None
