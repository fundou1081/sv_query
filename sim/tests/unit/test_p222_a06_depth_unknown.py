"""P222 A06: a depth prune must not turn an unsupported projection into exact."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import drivers


def _kind(row: dict) -> str | None:
    return (row.get("query_unknown") or {}).get("kind")


def test_v1_sext2_depth1_unknown():
    row = drivers("top.q[7]", "sext2.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v2_mdim2_depth1_unknown():
    row = drivers("top.y[1]", "../p218/mdim2.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v3_chain_mdim_depth3_unknown():
    row = drivers("top.y[1]", "chain_mdim.sv", "--depth", "3")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v5_chain_mdim_depth1_direct_exact():
    row = drivers("top.y[1]", "chain_mdim.sv", "--depth", "1")
    assert row["precision"] == "bit"
    assert row.get("query_unknown") is None
