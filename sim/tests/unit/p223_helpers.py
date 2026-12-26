"""Shared helpers for P223 red-first tests (read-only CLI/session probes)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX_MIN3 = ROOT / "sim/tests/fixtures/minimal_3module/filelist.f"


def run_cli_raw(*args: str, env: dict[str, str] | None = None,
                stdin: str | None = None) -> tuple[int, dict, str]:
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
        env=full_env, input=stdin)
    data: dict = {}
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
    if lines:
        try:
            data = json.loads(lines[-1])
        except json.JSONDecodeError:
            data = {}
    if not data:
        stripped = proc.stdout.strip()
        if stripped.startswith("{"):
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError:
                data = {}
    return proc.returncode, data, proc.stderr


def run_cli(*args: str, env: dict[str, str] | None = None) -> dict:
    full = args if "--json" in args else (*args, "--json")
    rc, data, stderr = run_cli_raw(*full, env=env)
    assert rc == 0, (args, rc, stderr[-800:])
    return data


def write_sv(tmp_path: Path, name: str, text: str) -> str:
    p = tmp_path / name
    p.write_text(text)
    return str(p)
