"""P222 A03: bus-level loads must aggregate direct static part-select slices."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import loads


def _ids(row: dict) -> set[str]:
    return {n["id"] for n in row["loads"]}


def test_v1_static_slices_aggregate_to_bus():
    row = loads("staticsel.a", "staticsel.sv", "--depth", "1")
    assert _ids(row) == {"staticsel.y", "staticsel.z"}
    assert row.get("query_unknown") is None


def test_v11_contained_single_bit_slice_retained():
    row = loads("m.a", "mixedbit.sv", "--depth", "1")
    assert _ids(row) == {"m.y", "m.z"}


def test_v12_overlapping_slices_both_retained():
    row = loads("o.a", "overlap.sv", "--depth", "1")
    assert _ids(row) == {"o.y", "o.z"}


def test_v8_single_bit_slices_aggregate():
    row = loads("s.a", "singlebit.sv", "--depth", "1")
    assert _ids(row) == {"s.y", "s.z"}


def test_v9_depth_parity():
    d1 = loads("staticsel.a", "staticsel.sv", "--depth", "1")
    d2 = loads("staticsel.a", "staticsel.sv", "--depth", "2")
    assert _ids(d1) == _ids(d2) == {"staticsel.y", "staticsel.z"}


def test_per_bit_loads_unchanged():
    row = loads("m.a[8]", "mixedbit.sv", "--depth", "1")
    assert _ids(row) == {"m.y[0]", "m.z"}
