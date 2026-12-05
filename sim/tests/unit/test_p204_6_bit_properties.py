"""P204.6 — property-based concat/slice/truncate bit conservation."""
from __future__ import annotations

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from sv_query.trace.core.concat_layout import Expr, flatten, pair, signal_part

SETTINGS = settings(max_examples=40, deadline=None)


def _sig(name: str, width: int) -> Expr:
    return Expr(op="SignalRef", width=width, signal=name)


def _concat(widths: list[int]) -> Expr:
    children = tuple(_sig(f"s{i}", width) for i, width in enumerate(widths))
    return Expr(op="Concat", width=sum(widths), children=children)


@SETTINGS
@given(st.lists(st.integers(1, 8), min_size=1, max_size=5))
def test_flatten_offsets_are_contiguous_lsb_first(widths):
    total = sum(widths)
    segs = flatten(_concat(widths))
    assert segs is not None
    cursor = 0
    for seg in segs:
        assert seg.offset == cursor
        cursor += seg.width
    assert cursor == total
    # MSB-first children: the last child owns bit 0.
    assert segs[0].expr.signal == f"s{len(widths) - 1}"
    assert segs[-1].expr.signal == "s0"


@SETTINGS
@given(st.lists(st.integers(1, 8), min_size=1, max_size=5))
def test_concat_to_wide_signal_covers_every_bit_once(widths):
    total = sum(widths)
    pairs = pair(_concat(widths), _sig("bus", total))
    assert pairs is not None
    covered = []
    for item in pairs:
        assert item.lhs.offset == item.rhs.offset
        assert item.lhs.width == item.rhs.width
        covered.extend(range(item.lhs.offset, item.lhs.offset + item.lhs.width))
        assert signal_part(item.lhs.expr) is not None
        assert signal_part(item.rhs.expr) is not None
    assert sorted(covered) == list(range(total))
    assert len(covered) == len(set(covered))


@SETTINGS
@given(
    st.lists(st.integers(1, 8), min_size=1, max_size=5),
    st.integers(min_value=0),
)
def test_width_mismatch_is_unknown_not_truncated(widths, extra):
    assume(extra >= 1)
    total = sum(widths)
    assert pair(_concat(widths), _sig("wider", total + extra)) is None
    assert pair(_sig("narrow", extra), _sig("wide", total + extra)) is None


@SETTINGS
@given(st.integers(1, 32), st.integers(0, 31))
def test_slice_preserves_declared_range(total, raw_lo):
    lo = min(raw_lo, total - 1)
    hi = total - 1
    sliced = Expr(op="Slice", width=hi - lo + 1,
                  children=(_sig("bus", total),), bit_range=(hi, lo))
    segs = flatten(sliced)
    assert segs is not None and len(segs) == 1
    assert segs[0].width == hi - lo + 1
    assert signal_part(sliced) == ("bus", (hi, lo))
