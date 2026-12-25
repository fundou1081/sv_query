"""P222 A04: a depth-pruned dataflow search is incomplete, never complete."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from p222_helpers import fixture, run_cli


def _analyze(name: str, *extra: str) -> dict:
    return run_cli("dataflow", "analyze", "chain_top.a", "chain_top.y",
                   "--filelist", fixture(name), *extra)["result"]


def test_v1_chain48_complete():
    r = _analyze("chain48.sv.f")
    assert r["is_reachable"] is True
    assert r["truncated"] is False


def test_v2_chain49_depth_pruned_unknown():
    r = _analyze("chain49.sv.f")
    assert r["is_reachable"] is None
    assert r["truncated"] is True
    assert r["truncation_reason"] == "max_depth_reached"


def test_v3_chain49_escape_max_depth():
    r = _analyze("chain49.sv.f", "--max-depth", "60")
    assert r["is_reachable"] is True
    assert r["truncated"] is False


def test_v4_chain47_complete():
    r = _analyze("chain47.sv.f")
    assert r["is_reachable"] is True
    assert r["truncated"] is False
