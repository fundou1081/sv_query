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


def test_p194_5k_picorv32_evidence_projection(tmp_path):
    """P194.5k closure: real evidence lines must match the active branch."""
    pico = OPENRTL / "picorv32" / "picorv32.v"
    if not pico.is_file():
        pytest.skip("picorv32 source missing")
    fl = tmp_path / "pico.f"
    fl.write_text(f"{pico}\n")

    def run(*args):
        proc = subprocess.run(
            [sys.executable, "run_cli.py", *args, "--json", "--no-cache"],
            cwd=ROOT, capture_output=True, text=True, timeout=300)
        assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-1000:]
        return json.loads(proc.stdout)

    def evidence_lines(signal, *source_args):
        data = run("drivers", signal, *source_args, "--evidence")
        rows = data["result"]["signals"][0]["drivers"]
        return [(row.get("evidence") or {}).get("line") for row in rows]

    for source_args in (("--file", str(pico)), ("--filelist", str(fl))):
        trap = evidence_lines("picorv32_axi.picorv32_core.trap", *source_args)
        assert 1488 in trap, (source_args, trap)
        assert 1188 not in trap, (source_args, trap)
        ack = evidence_lines("picorv32_axi.axi_adapter.ack_arvalid", *source_args)
        assert 2798 in ack and 2803 in ack, (source_args, ack)
