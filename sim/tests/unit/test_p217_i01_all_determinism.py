"""P217 I01 — directed --all normalized enumeration is hash-seed deterministic."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "sim/tests/fixtures/p217/multi_lane.sv"


def _all_paths(seed: str) -> list[list[str]]:
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = seed
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "paths", "top.a", "top.y",
         "--directed", "--all", "--file", str(FIX), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)["all_paths"]


def test_all_paths_order_stable_across_hash_seeds():
    runs = [_all_paths(seed) for seed in ("1", "2", "3")]
    assert runs[0], "expected at least one normalized path"
    assert runs[1] == runs[0]
    assert runs[2] == runs[0]
