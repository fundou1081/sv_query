"""P202.3 — hierarchy-aware suggestions and opt-in unique segment-gap accept."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.cli.core.semantic.trace_common import (
    resolve_signal,
    signal_suggestions,
)

ROOT = Path(__file__).resolve().parents[3]


class _FakeGraph:
    def __init__(self, nodes: list[str]):
        self._nodes = nodes

    def nodes(self):
        return self._nodes


def test_suggestions_rank_same_parent_then_segment_gap():
    graph = _FakeGraph([
        "top.a.rdata_o",
        "top.csr0.rdata_o",
        "top.csr1.rdata_o",
        "top.gen.a.rdata_o",
    ])
    rows = signal_suggestions(graph, "top.a.rdata_o")
    assert rows[0]["id"] == "top.a.rdata_o"
    assert rows[0]["suggestion_kind"] == "same_parent"
    assert rows[1]["id"] == "top.gen.a.rdata_o"
    assert rows[1]["suggestion_kind"] == "segment_gap"
    assert all(r["suggestion_kind"] == "leaf_only" for r in rows[2:])


def test_unique_segment_gap_accepts_only_when_unique():
    graph = _FakeGraph(["top.gen.a.rdata_o", "top.csr.rdata_o"])
    result = resolve_signal(graph, "top.a.rdata_o",
                            accept_unique_segment_gap=True)
    assert result["status"] == "segment_gap_accepted"
    assert result["resolved"] == "top.gen.a.rdata_o"

    ambiguous = _FakeGraph(["top.g1.a.rdata_o", "top.g2.a.rdata_o"])
    result = resolve_signal(ambiguous, "top.a.rdata_o",
                            accept_unique_segment_gap=True)
    assert result["status"] == "not_found"


def _run(*args):
    proc = subprocess.run([sys.executable, "run_cli.py", *args, "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout)


def test_trace_lookup_segment_gap_default_and_opt_in(tmp_path):
    sv = tmp_path / "gap.sv"
    sv.write_text("""module leaf(output logic [7:0] rdata_o);
  assign rdata_o = 8'hA5;
endmodule
module top(input logic [7:0] din, output logic [7:0] dout);
  generate if (1'b1) begin : gen
    leaf u_leaf(.rdata_o());
  end endgenerate
  assign dout = din;
endmodule
""")
    rc, default = _run("trace", "lookup", "--path", "top.u_leaf.rdata_o",
                       "--file", str(sv))
    assert rc == 0
    item = default["result"]["paths"][0]
    assert item["found"] is False
    assert item["suggestion_details"][0]["suggestion_kind"] == "segment_gap"
    rc, accepted = _run("trace", "lookup", "--path", "top.u_leaf.rdata_o",
                        "--file", str(sv), "--accept-unique-segment-gap")
    assert rc == 0
    item = accepted["result"]["paths"][0]
    assert item["found"] is True
    assert item["resolution"] == "segment_gap_accepted"
    assert item["canonical"] == "top.gen.u_leaf.rdata_o"
