"""P222 A08: paths --bits must report unknown for unsupported projections."""
from __future__ import annotations

import json

from sim.tests.unit.p222_helpers import fixture, run_cli


def _paths(src: str, dst: str, name: str, bits: str) -> dict:
    return run_cli("paths", src, dst, "--directed", "--bits", bits,
                   "-f", fixture(name))


def test_v1_sext2_unsupported_bit_path_unknown():
    r = _paths("top.a", "top.q", "sext2.sv", "3,7")
    assert r["found"] is None
    assert r["query_unknown"]["kind"] == "unsupported_expression_mapping"
    assert r["bits"]["coarse_fallback"] is True


def test_v3_sext2_exact_bit_edge_found():
    r = _paths("top.a", "top.q", "sext2.sv", "3,3")
    assert r["found"] is True


def test_v2_mdim2_unsupported_bit_path_unknown():
    r = _paths("top.d", "top.y", "../p218/mdim2.sv", "1,1")
    assert r["found"] is None
    assert r["query_unknown"]["kind"] == "unsupported_expression_mapping"


def test_v4_proven_bit_path_outranks_unsupported_parent():
    # A proven data edge outranks an unrelated unsupported parent-bus driver
    # (P222 A08 precedence, SEMANTIC_CONTRACTS §3.1).
    r = _paths("md2.a", "md2.y", "precedence.sv", "1,1")
    assert r["found"] is True
    assert r["path"] == ["md2.a[1]", "md2.y[1]"]
    assert "query_unknown" not in r
    assert r["bits"]["coarse_fallback"] is False


def test_v5_proven_bit_path_all_outranks_unsupported_parent():
    r = run_cli("paths", "md2.a", "md2.y", "--directed", "--all",
                "--bits", "1,1", "-f", fixture("precedence.sv"))
    assert r["count"] >= 1
    assert r["all_paths"] and r["all_paths"][0] == ["md2.a[1]", "md2.y[1]"]
    assert "query_unknown" not in r


def test_v6_verify_bit_and_path_agree_with_precedence():
    claim = json.dumps({"type": "bit", "source": "md2.a[1]",
                        "target": "md2.y[1]"})
    bit = run_cli("verify", "claim", "--claim", claim,
                  "-f", fixture("precedence.sv"))["result"]
    assert bit["status"] == "verified"
    path = run_cli("verify", "claim", "--claim", json.dumps(
        {"type": "path", "from": "md2.a[1]", "to": "md2.y[1]"}),
        "-f", fixture("precedence.sv"))["result"]
    assert path["status"] == "verified"
