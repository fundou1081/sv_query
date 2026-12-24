"""P217 Q01 — ascending width-mismatched destination is LSB-aligned."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217"


def _tracer(name: str) -> UnifiedTracer:
    t = UnifiedTracer(sources={str(FIX / name): (FIX / name).read_text()},
                      log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def _fanin(tracer, sig: str) -> set[str]:
    return {d.id for d in tracer.trace_fanin(sig)}


def test_zero_extend_lsb_aligned():
    t = _tracer("asc_zero_ext.sv")
    assert "top.a[3]" in _fanin(t, "top.y[4]")
    # y[3] is a zero-fill bit, not a[3].
    assert "top.a[3]" not in _fanin(t, "top.y[3]")


def test_graph_bit_edges_lsb_aligned():
    t = _tracer("asc_zero_ext.sv")
    g = t.get_graph()
    assert g.get_edges("top.a[3]", "top.y[4]")
    assert not g.get_edges("top.a[3]", "top.y[3]")


def test_truncate_lsb_aligned():
    t = _tracer("asc_trunc.sv")
    assert "top.a[3]" in _fanin(t, "top.y[0]")
    assert "top.a[0]" in _fanin(t, "top.y[3]")


def test_part_select_ascending_swapped():
    t = _tracer("asc_partsel.sv")
    assert "top.a[4]" in _fanin(t, "top.y0[0]")
    assert "top.a[5]" in _fanin(t, "top.y0[1]")
