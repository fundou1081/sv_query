"""P218 B0 — serialization / determinism (no Verilator)."""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.core.graph.models import (  # noqa: E402
    _PROVENANCE_FAMILIES,
    SignalGraph,
)
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218"
FIXTURES = sorted(p.name for p in FIX.iterdir() if p.suffix == ".sv")


def _fresh(name: str) -> SignalGraph:
    p = FIX / name
    t = UnifiedTracer(sources={str(p): p.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def _strip(data: dict) -> dict:
    for key, _v, _a, _l in _PROVENANCE_FAMILIES:
        data.pop(key, None)
    return data


@pytest.mark.parametrize("name", FIXTURES)
def test_value_roundtrip_idempotent(name):
    graph = _fresh(name)
    data = graph.to_dict()
    assert SignalGraph.from_dict(data).to_dict() == data
    assert SignalGraph.from_json(graph.to_json()).to_json() == graph.to_json()


@pytest.mark.parametrize("name", FIXTURES)
def test_edge_order_deterministic(name):
    assert _fresh(name).to_dict() == _fresh(name).to_dict()


def test_fresh_roundtrip_stays_fresh():
    graph = SignalGraph.from_json(_fresh("copy_extend.sv").to_json())
    assert graph.legacy_expression_ir is False
    assert graph.expression_ir_authority is not None


def test_markerless_roundtrip_stays_legacy():
    graph = _fresh("copy_extend.sv")
    legacy = SignalGraph.from_dict(_strip(graph.to_dict()))
    assert legacy.legacy_expression_ir is True
    assert SignalGraph.from_json(legacy.to_json()).legacy_expression_ir is True


def test_snapshot_save_load_preserves_legacy(tmp_path, monkeypatch):
    from sv_query.trace.core.snapshot_manager import SnapshotManager

    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    legacy = SignalGraph.from_dict(_strip(_fresh("copy_trunc.sv").to_dict()))
    manager = SnapshotManager()
    manager.save("p218_legacy", legacy.to_dict())
    loaded = SignalGraph.from_dict(manager.load("p218_legacy"))
    assert loaded.legacy_expression_ir is True
