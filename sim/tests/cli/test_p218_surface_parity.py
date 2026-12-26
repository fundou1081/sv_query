"""P218 B0 — surface parity: CLI × GraphSession × direct API × snapshot."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
from sv_query.graph_session import GraphSession  # noqa: E402
from sv_query.trace.core.snapshot_manager import SnapshotManager  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218"


def _cli(*args: str) -> dict:
    proc = subprocess.run([sys.executable, "run_cli.py", *args, "--json", "-q"],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-600:]
    return json.loads(proc.stdout)


def _direct(name: str):
    p = FIX / name
    t = UnifiedTracer(sources={str(p): p.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


CASES = [
    ("copy_extend.sv", "top.y[4]"),
    ("copy_trunc.sv", "top.y[1]"),
    ("part_select_desc.sv", "top.y[0]"),
    ("asc_zero_ext.sv", "top.y[4]"),
]


@pytest.mark.parametrize("name,signal", CASES)
def test_drivers_parity(name, signal):
    direct = {d.id for d in _direct(name).trace_fanin(signal)}
    cli = _cli("drivers", signal, "--file", str(FIX / name))
    cli_ids = {d["id"] for d in cli["result"]["signals"][0]["drivers"]}
    with GraphSession(file=FIX / name, use_cache=False) as gs:
        session = gs.drivers(signal)
    session_ids = {d["id"] for d in session["drivers"]}
    assert direct == cli_ids == session_ids, (direct, cli_ids, session_ids)


@pytest.mark.parametrize("name,signal", CASES[:2])
def test_loads_parity(name, signal):
    src = _direct(name)
    bit = signal.replace("y", "a")
    direct = {n.id for n in src.trace_fanout(bit)}
    cli = _cli("loads", bit, "--file", str(FIX / name))
    cli_ids = {d["id"] for d in cli["result"]["signals"][0]["loads"]}
    with GraphSession(file=FIX / name, use_cache=False) as gs:
        session_ids = {d["id"] for d in gs.loads(bit)["loads"]}
    assert direct == cli_ids == session_ids, (direct, cli_ids, session_ids)


def test_snapshot_graph_node_parity(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    name = "copy_extend.sv"
    tracer = _direct(name)
    direct = sorted(tracer.get_graph().nodes())
    SnapshotManager().save("p218_parity", tracer.get_graph().to_dict())
    with GraphSession(from_snapshot="p218_parity") as gs:
        snapshot = sorted(n["id"] if isinstance(n, dict) else n
                          for n in gs.graph_nodes()["nodes"])
    assert direct == snapshot
