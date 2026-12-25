"""P222 A01: verify claim bit must not assert contradicted for an unsupported
projection; unknown outranks contradicted."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import verify_bit


def test_sext2_repeat_bit_claim_unknown():
    result = verify_bit("top.a[3]", "top.q[7]", "sext2.sv")
    assert result["status"] == "unknown"
    machine = result["machine"]
    assert machine["unknown_kind"] == "unsupported_expression_mapping"
    assert machine["query_unknown"]["dependencies"] == ["top.a"]


def test_parameterised_index_claim_unknown():
    result = verify_bit("top.a[4]", "top.y[2]", "p1.sv")
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "unsupported_expression_mapping"


def test_literal_control_still_verified():
    result = verify_bit("top.a[4]", "top.y[2]", "p1c.sv")
    assert result["status"] == "verified"
