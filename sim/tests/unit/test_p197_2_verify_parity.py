"""P197.2 — CLI/session claim and zero-check consistency parity."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _cli(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)


def _fixture(tmp_path: Path) -> Path:
    sv = tmp_path / "onebit.sv"
    sv.write_text("module top(input logic a, output logic y); assign y = a; endmodule\n")
    return sv


def test_path_claim_verdict_matches_cli(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = _fixture(tmp_path)
    claim = {"type": "path", "from": "top.a", "to": "top.y",
             "nodes": ["top.a", "top.y", "top.a"]}
    cli = _cli("verify", "claim", "--file", str(sv), "--claim", json.dumps(claim))
    session = GraphSession(file=str(sv)).verify_claim(claim)
    assert cli["result"]["status"] == "contradicted"
    assert session["status"] == cli["result"]["status"]


def test_bidirectional_path_claim_parity(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = _fixture(tmp_path)
    claim = {"type": "path", "from": "top.a", "to": "top.y",
             "nodes": ["top.a", "top.y"], "bidirectional": True}
    cli = _cli("verify", "claim", "--file", str(sv), "--claim", json.dumps(claim))
    session = GraphSession(file=str(sv)).verify_claim(claim)
    assert cli["result"]["status"] == "contradicted"
    assert session["status"] == "contradicted"


def test_session_zero_connection_is_unknown(tmp_path):
    from sv_query.graph_session import GraphSession

    report = GraphSession(file=str(_fixture(tmp_path))).verify_consistency(
        checks=["connection"])
    assert report["verified"] is False
    assert report["unknown_checks"] == ["connection"]
    assert report["checks"][0]["checked"] == 0
    assert report["checks"][0]["status"] == "unknown"


def test_reciprocity_zero_check_is_unknown(tmp_path):
    sv = tmp_path / "empty.sv"
    sv.write_text("module top(); endmodule\n")
    data = _cli("verify", "consistency", "--file", str(sv),
                "--checks", "reciprocity")
    result = data["result"]
    assert result["verified"] is False
    assert result["unknown_checks"] == ["reciprocity"]
    assert result["checks"][0]["checked"] == 0


def _bus(tmp_path: Path) -> Path:
    sv = tmp_path / "bus.sv"
    sv.write_text(
        "module top(input logic [7:0] a, output logic [7:0] y);\n"
        "  assign y = a;\n"
        "endmodule\n")
    return sv


def test_path_bit_fallback_parity(tmp_path):
    from sv_query.graph_session import GraphSession
    sv = _bus(tmp_path)
    # P215.4e r5 T12/M3 supersedes the legacy A02 typed-bit fallback: top-level
    # port boundaries are NOT A02-guarded, so an exact typed bit path resolves to
    # the graph fact instead of `port_connection_unresolved`.
    # Before (base 330a4a00): both claims -> "unknown" (A02 guard).
    # After (design r5): nodes/from-to mismatch -> "contradicted" (endpoint
    # check), direct exact bit path -> "verified"; CLI and session must agree.
    cases = (
        ({"type": "path", "from": "top.a", "to": "top.y",
          "nodes": ["top.a[0]", "top.y[0]"]}, "contradicted"),
        ({"type": "path", "from": "top.a[0]", "to": "top.y[0]"}, "verified"),
    )
    for claim, expected in cases:
        cli = _cli("verify", "claim", "--file", str(sv), "--claim", json.dumps(claim))
        session = GraphSession(file=str(sv)).verify_claim(claim)
        assert cli["result"]["status"] == expected
        assert session["status"] == expected


def test_single_node_path_is_contradicted(tmp_path):
    from sv_query.graph_session import GraphSession
    sv = _fixture(tmp_path)
    claim = {"type": "path", "from": "top.a", "to": "top.y", "nodes": ["top.a"]}
    cli = _cli("verify", "claim", "--file", str(sv), "--claim", json.dumps(claim))
    session = GraphSession(file=str(sv)).verify_claim(claim)
    assert cli["result"]["status"] == "contradicted"
    assert session["status"] == "contradicted"
