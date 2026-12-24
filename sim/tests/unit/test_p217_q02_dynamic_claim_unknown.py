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
