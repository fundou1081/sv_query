"""P201.2 — bit/struct/latency differential oracle against Verilator."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = [
    pytest.mark.opensource,
    pytest.mark.skipif(shutil.which("verilator") is None,
                       reason="verilator not installed"),
]


def test_p201_2_oracle_matches_verilator(tmp_path):
    out = tmp_path / "oracle.json"
    proc = subprocess.run(
        [sys.executable, "tools/verilator_oracle.py", "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-1000:]
    report = json.loads(out.read_text())
    assert report["ok"] is True
    assert [c["case"] for c in report["cases"]] == ["bit", "struct", "latency"]
