"""P218 B1 — query/bit semantic regressions (Q03–Q06, Q07 pin)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218"


def _tracer(name: str) -> UnifiedTracer:
    p = FIX / name
    t = UnifiedTracer(sources={str(p): p.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def _fanin(name: str, sig: str):
    t = _tracer(name)
    return [n.id for n in t.trace_fanin(sig)], t.trace_fanin_outcome(sig)


def _row(name: str, sig: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "drivers", sig, "--file",
         str(FIX / name), "--json", "-q", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)["result"]["signals"][0]


def test_q03_bitwise_and_exact_without_unrelated_assignments():
    for bit in range(4):
        ids, outcome = _fanin("bitwise_and.sv", f"top.y[{bit}]")
        assert set(ids) == {f"top.a[{bit}]", f"top.b[{bit}]"}
        assert outcome.unknown is None


def test_q03_bitwise_or_xor_not():
    cases = {
        "bitwise_or.sv": {"top.a[1]", "top.b[1]"},
        "bitwise_xor.sv": {"top.a[1]", "top.b[1]"},
        "bitwise_not.sv": {"top.a[1]"},
    }
    for name, want in cases.items():
        ids, outcome = _fanin(name, "top.y[1]")
        assert set(ids) == want, name
        assert outcome.unknown is None, name


def test_q03_ternary_data_bits_exact():
    ids, outcome = _fanin("ternary.sv", "top.y[2]")
    assert set(ids) == {"top.a[2]", "top.b[2]"}
    assert outcome.unknown is None
    row = _row("ternary.sv", "top.y[2]")
    assert row["precision"] == "bit"
    assert "query_unknown" not in row


def test_q03_fixed_shift_exact_and_constant_low_bit():
    ids, outcome = _fanin("fixed_shift.sv", "top.y[2]")
    assert set(ids) == {"top.a[0]"}
    assert outcome.unknown is None
    low_ids, low = _fanin("fixed_shift.sv", "top.y[0]")
    assert low_ids == []
    assert low.unknown is None


def test_q04_driver_count_matches_empty_exact_subset():
    row = _row("shift_only.sv", "top.y[7]")
    assert row["drivers"] == []
    assert row["driver_count"] == 0
    assert row["count"] == 0
    assert "query_unknown" not in row


def test_q04_driver_count_matches_deep_subset():
    row = _row("bitwise_and.sv", "top.y")
    assert len(row["drivers"]) == row["driver_count"]
    assert row["driver_count"] == 2


def test_q05_dynamic_read_does_not_taint_static_sibling():
    static = _row("dyn_sibling.sv", "top.z")
    assert [d["id"] for d in static["drivers"]] == ["top.mem[1]"]
    assert static["dynamic_index"] is False
    assert static["precision"] == "bus"
    static_bit = _row("dyn_sibling.sv", "top.z[0]")
    assert static_bit["precision"] == "bit"
    assert static_bit["dynamic_index"] is False
    dynamic = _row("dyn_sibling.sv", "top.y")
    assert dynamic["dynamic_index"] is True
    assert dynamic["precision"] == "unknown"


def test_q06_packed_member_direct_typed_literal_wins():
    ids, outcome = _fanin("struct_member.sv", "top.s.g")
    assert ids == ["1'd1"]
    assert outcome.unknown is None
    row = _row("struct_member.sv", "top.s.g")
    assert row["precision"] == "bit"
    assert "query_unknown" not in row
