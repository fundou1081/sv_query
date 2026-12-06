"""P204.7.6 — pure bit algebra extracted from SignalTracer."""
from __future__ import annotations

from types import SimpleNamespace

from sv_query.trace.core.query.bit_algebra import (
    const_bit_id,
    lsb_offset_to_physical,
    parse_const_token,
    physical_to_lsb_offset,
)


def test_const_bit_id_truncates_and_sign_extends():
    assert const_bit_id(0b1010, 4, 1) == "1'b1"
    assert const_bit_id(0b1010, 4, 7) == "1'b0"
    assert const_bit_id(0b1010, 4, 7, signed=True) == "1'b1"


def test_lsb_physical_round_trip_both_directions():
    desc = SimpleNamespace(width=(7, 0))
    asc = SimpleNamespace(width=(0, 7))
    assert lsb_offset_to_physical(desc, 0) == 0
    assert lsb_offset_to_physical(desc, 7) == 7
    assert physical_to_lsb_offset(desc, 3) == 3
    assert lsb_offset_to_physical(asc, 0) == 7
    assert physical_to_lsb_offset(asc, 7) == 0


def test_parse_const_token_widths_and_signedness():
    assert parse_const_token("4'hF") == (15, 4, False)
    assert parse_const_token("4'shF") == (15, 4, True)
    assert parse_const_token("8'd255") == (255, 8, False)
    assert parse_const_token("'0") == (0, 32, False)
    assert parse_const_token("42") == (42, 32, False)
    assert parse_const_token("bogus") is None
