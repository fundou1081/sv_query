"""P201.1 — external real-project closure smoke (opensource corpus only)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OPENRTL = Path(os.environ.get("SVQ_OPENRTL_ROOT",
                              str(Path.home() / "my_dv_proj" / "openrtl")))

pytestmark = [
    pytest.mark.opensource,
    pytest.mark.skipif(not OPENRTL.exists(),
                       reason="external openrtl corpus missing; set SVQ_OPENRTL_ROOT"),
]


def test_p201_real_projects_pass(tmp_path):
    out = tmp_path / "real.json"
    proc = subprocess.run(
        [sys.executable, "tools/run_real_project_gate.py", "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True, timeout=300,
        env={**os.environ, "SVQ_OPENRTL_ROOT": str(OPENRTL)})
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-1000:]
    report = json.loads(out.read_text())
    assert report["ok"] is True
    passed = {p["project"] for p in report["projects"] if p["status"] == "pass"}
    assert {"picorv32", "serv", "cva6_mmu_subset", "darkriscv"} <= passed
