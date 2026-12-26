"""P217 Q02 — dynamic-index claims are marker-only unknown, never verified."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "sim/tests/fixtures/p217/dyn_claim.sv"


def _claim(**claim) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(FIX),
         "--claim", json.dumps(claim), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)["result"]


def test_driver_dynamic_unknown_marker_only():
    result = _claim(type="driver", signal="top.y", driver="top.mem[idx]")
    assert result["status"] == "unknown"
    machine = result["machine"]
    assert machine["unknown_kind"] == "dynamic_index"
    assert "query_unknown" not in machine


def test_path_dynamic_unknown_marker_only():
    result = _claim(type="path", **{"from": "top.mem[idx]", "to": "top.y"})
    assert result["status"] == "unknown"
    machine = result["machine"]
    assert machine["unknown_kind"] == "dynamic_index"
    assert "query_unknown" not in machine


def test_explicit_node_path_dynamic_unknown_marker_only():
    result = _claim(type="path", **{"from": "top.mem[idx]", "to": "top.y",
                                    "nodes": ["top.mem[idx]", "top.y"]})
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] == "dynamic_index"
    assert "query_unknown" not in result["machine"]


def test_static_exact_driver_control_verified():
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file",
         str(Path(__file__).resolve().parents[3] /
             "sim/tests/fixtures/p217/asc_zero_ext.sv"),
         "--claim", json.dumps(
             {"type": "driver", "signal": "top.y[4]", "driver": "top.a[3]"}),
         "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert json.loads(proc.stdout)["result"]["status"] == "verified"


def test_legacy_kind_precedes_dynamic_marker():
    """P215.4c row 16: legacy snapshot kind wins "regardless of marker"."""
    from sv_query.trace.core.graph.models import _PROVENANCE_FAMILIES, SignalGraph
    from sv_query.trace.core.query.verification import _claim_unknown_info
    from sv_query.trace.unified_tracer import UnifiedTracer

    tracer = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    data = tracer.get_graph().to_dict()
    for key, _v, _a, _l in _PROVENANCE_FAMILIES:
        data.pop(key, None)
    legacy = SignalGraph.from_dict(data)
    _reason, kind, _unknown = _claim_unknown_info(
        legacy, "top.y", "top.mem[idx]", {"top.mem[idx]"})
    assert kind.startswith("legacy_snapshot_"), kind
