"""Shared helpers for P222 red-first tests (read-only CLI/session probes)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "sim/tests/fixtures/p222"


def run_cli(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, (args, proc.stderr[-800:])
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
    return json.loads(lines[-1])


def fixture(name: str) -> str:
    return str(FIX / name)


def drivers(signal: str, name: str, *extra: str) -> dict:
    args = ["drivers", signal, "-f", fixture(name), *extra]
    return run_cli(*args)["result"]["signals"][0]


def loads(signal: str, name: str, *extra: str) -> dict:
    args = ["loads", signal, "-f", fixture(name), *extra]
    return run_cli(*args)["result"]["signals"][0]


def verify_bit(source: str, target: str, name: str) -> dict:
    claim = json.dumps({"type": "bit", "source": source, "target": target})
    return run_cli("verify", "claim", "--claim", claim,
                   "-f", fixture(name))["result"]
