"""P205.3 — bundled demo and environment doctor."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, "run_cli.py", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout)


def test_demo_runs_bundled_fixture_without_repo_inputs():
    rc, data = _run("demo", "--json")
    assert rc == 0 and data["ok"]
    assert data["result"]["drivers"] == ["demo.y"]
    assert data["result"]["expected"] == ["demo.y"]


def test_doctor_reports_runtime_and_assets():
    rc, data = _run("doctor", "--json")
    assert rc == 0 and data["ok"]
    names = {check["name"] for check in data["result"]["checks"]}
    assert {"python", "sv_query", "pyslang", "agent_skill", "demo_fixture"} <= names


def test_demo_asset_is_packaged():
    import importlib.resources as resources

    demo = resources.files("sv_query._assets.demo") / "demo.sv"
    assert demo.is_file()
    assert "module demo" in demo.read_text(encoding="utf-8")
