"""P217 Q01 — ascending width-mismatched destination is LSB-aligned."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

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


def test_signed_sign_extend_fill_is_msb_bit():
    t = _tracer("asc_signed.sv")
    # Numeric sign extension: low bits copy a[3], high bits replicate a[3].
    assert "top.a[3]" in _fanin(t, "top.y[0]")
    assert "top.a[3]" in _fanin(t, "top.y[4]")


def test_nonzero_lsb_part_select_lsb_aligned():
    t = _tracer("asc_nonzero_lsb.sv")
    # y0[1] is LSB = a[7]; y0[0] = a[6].
    assert "top.a[7]" in _fanin(t, "top.y0[1]")
    assert "top.a[6]" in _fanin(t, "top.y0[0]")


def test_fanout_of_mapped_bit():
    t = _tracer("asc_zero_ext.sv")
    loads = {n.id for n in t.trace_fanout("top.a[3]")}
    assert "top.y[4]" in loads


def test_claims_use_correct_bit():
    import json
    import subprocess
    fix = FIX / "asc_zero_ext.sv"

    def claim(driver: str) -> str:
        proc = subprocess.run(
            [sys.executable, "run_cli.py", "verify", "claim", "--file",
             str(fix), "--claim", json.dumps(
                 {"type": "driver", "signal": "top.y[4]", "driver": driver}),
             "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stderr[-400:]
        return json.loads(proc.stdout)["result"]["status"]

    assert claim("top.a[3]") == "verified"
    # Negative side: the reversed (MSB-first) mapping must be contradicted.
    assert claim("top.a[0]") == "contradicted"
