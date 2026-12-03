"""P202.2 — the core/public tracer commands expose the shared preprocess switch."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

COMMANDS = [
    "drivers", "loads", "dataflow analyze", "controlflow analyze",
    "trace evidence", "trace lookup", "trace manifest", "trace profile",
    "trace overview", "snapshot save", "stats", "graph nodes",
    "graph edges", "graph subgraph", "hierarchy", "verify claim",
    "verify consistency", "ports", "scope", "connections",
    "instances", "trace fanin", "trace fanout", "trace impact",
    "controlflow list-conditioned",
]


@pytest.mark.parametrize("command", COMMANDS)
def test_tracer_commands_accept_no_preprocess(command):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *command.split(), "--help"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    assert "--no-preprocess" in proc.stdout


def test_no_inline_preprocess_option_declarations():
    offenders = []
    for path in (ROOT / "src/sv_query/cli").rglob("*.py"):
        if "preprocess_macros: bool = typer.Option" in path.read_text():
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
