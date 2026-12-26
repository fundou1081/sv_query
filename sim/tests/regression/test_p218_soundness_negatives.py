"""P218 B0 — soundness negatives: never verified/exact."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.core.graph.models import (  # noqa: E402
    _PROVENANCE_FAMILIES,
    SignalGraph,
)
from sv_query.trace.core.query import session_ops  # noqa: E402
from sv_query.trace.core.query.verification import _claim_unknown_info  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218"


def _tracer(name: str) -> UnifiedTracer:
    p = FIX / name
    t = UnifiedTracer(sources={str(p): p.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def _claim(name: str, claim: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file",
         str(FIX / name), "--claim", json.dumps(claim), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)["result"]


def _drivers(name: str, signal: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "drivers", signal, "--file",
         str(FIX / name), "--json", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)["result"]["signals"][0]


def test_dynamic_index_claim_unknown_marker_only():
    result = _claim("dyn_index.sv",
                    {"type": "driver", "signal": "top.y",
                     "driver": "top.mem[idx]"})
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "dynamic_index"
    assert "query_unknown" not in result["machine"]


def test_dynamic_shift_never_exact():
    for bit in (0, 3, 7):
        row = _drivers("dyn_shift.sv", f"top.y[{bit}]")
        assert row.get("precision") != "bit", (bit, row.get("precision"))
        assert row.get("coarse_fallback") is not True, bit
        assert row.get("query_unknown"), bit


def test_dynamic_index_bits_never_exact():
    row = _drivers("dyn_index.sv", "top.y[0]")
    assert row.get("precision") != "bit"
    assert row.get("query_unknown")


def test_legacy_ir_claim_not_verified():
    graph = _tracer("copy_trunc.sv").get_graph()
    data = graph.to_dict()
    for key, _v, _a, _l in _PROVENANCE_FAMILIES:
        data.pop(key, None)
    legacy = SignalGraph.from_dict(data)
    assert legacy.legacy_expression_ir is True
    reason, kind, _unknown = _claim_unknown_info(
        legacy, "top.y[1]", "top.a[1]", {"top.a[1]"})
    assert kind.startswith("legacy_snapshot_"), kind

    class _Wrapper:
        def get_graph(self):
            return legacy

    claim = session_ops.verify_claim(
        _Wrapper(), {"type": "driver", "signal": "top.y[1]",
                     "driver": "top.a[1]"})
    assert claim["status"] != "verified"


def test_missing_claim_field_unknown_unverifiable():
    # P223 B14: a missing required field is a request error, not an
    # unverifiable verdict. ``_claim`` hard-asserts rc=0, so bypass it.
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file",
         str(FIX / "copy_trunc.sv"), "--claim",
         json.dumps({"type": "driver", "signal": "top.y[1]"}), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1, proc.stdout[-600:]
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert data["error_code"] == "E_INVALID_REQUEST"


def test_q07_packed_multidim_pin():
    zero = _drivers("mdim2.sv", "top.y[0]")
    assert zero.get("coarse_fallback") is True
    assert zero.get("precision") == "bus"
    for bit in (1, 2, 3):
        row = _drivers("mdim2.sv", f"top.y[{bit}]")
        assert row.get("query_unknown", {}).get("kind") == \
            "unsupported_expression_mapping", bit
        assert row.get("precision") != "bit", bit
        assert row.get("coarse_fallback") is not True, bit
    claim = _claim("mdim2.sv",
                   {"type": "driver", "signal": "top.y[0]", "driver": "top.d"})
    assert claim["status"] != "verified"


# [P222 A06] Depth-1 pruning must not turn an unsupported projection into an
# exact answer.  These rows mirror the no-depth Q07 pins above.
def _drivers_depth(name: str, signal: str, depth: int) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "drivers", signal, "--file",
         str(FIX / name), "--depth", str(depth), "--json", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)["result"]["signals"][0]


def test_p222_depth1_unsupported_projection_unknown():
    fix = ROOT / "sim/tests/fixtures/p222"
    cases = ((FIX / "mdim2.sv", "top.y[1]"), (fix / "sext2.sv", "top.q[7]"))
    for path, signal in cases:
        proc = subprocess.run(
            [sys.executable, "run_cli.py", "drivers", signal, "--file",
             str(path), "--depth", "1", "--json", "-q"],
            cwd=ROOT, capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stderr[-600:]
        row = json.loads(proc.stdout)["result"]["signals"][0]
        assert row.get("query_unknown", {}).get("kind") == \
            "unsupported_expression_mapping", signal
        assert row.get("precision") != "bit", signal


def test_p222_chain_mdim_depth_boundary_unknown():
    fix = ROOT / "sim/tests/fixtures/p222"
    for depth in (2, 3):
        proc = subprocess.run(
            [sys.executable, "run_cli.py", "drivers", "top.y[1]", "--file",
             str(fix / "chain_mdim.sv"), "--depth", str(depth), "--json", "-q"],
            cwd=ROOT, capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stderr[-600:]
        row = json.loads(proc.stdout)["result"]["signals"][0]
        assert row.get("query_unknown", {}).get("kind") == \
            "unsupported_expression_mapping", depth
