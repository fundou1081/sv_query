"""P222 A08: paths --bits must report unknown for unsupported projections."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import fixture, run_cli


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
