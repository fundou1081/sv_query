"""P199.9 — assignment authority accepts `always @*` event control."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.source_assignment import line_is_lhs

ROOT = Path(__file__).resolve().parents[3]


def test_at_star_and_at_paren_star_are_lhs():
    for text in ("always @* q = d;", "always @(*) q = d;",
                 "always @* begin q <= d; end"):
        assert line_is_lhs(text, "q") is True, text
    assert line_is_lhs("always @* other = d;", "q") is False


def test_evidence_for_at_star_assignment(tmp_path):
    sv = tmp_path / "at_star.sv"
    sv.write_text(
        "module top(input logic d, output logic q);\n"
        "  always @* q = d;\n"
        "endmodule\n")
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "evidence", "top.q",
         "-f", str(sv), "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    ev = json.loads(proc.stdout)["result"]["signals"][0]["evidence"]
    assert ev["verification_basis"] == "assignment"
    assert ev["is_verified"] is True
