"""P217 S01 — public graph roundtrip preserves legacy provenance."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

from sv_query.trace.core.graph.models import (  # noqa: E402
    _PROVENANCE_FAMILIES,
    SignalGraph,
)
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p217/asc_zero_ext.sv"


def _fresh() -> SignalGraph:
    t = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def _strip_markers(data: dict) -> dict:
    for key, _v, _a, _l in _PROVENANCE_FAMILIES:
        data.pop(key, None)
    return data


def test_markerless_from_dict_stays_legacy():
    data = _strip_markers(_fresh().to_dict())
    g = SignalGraph.from_dict(data)
    assert g.legacy_expression_ir is True
    assert g.expression_ir_authority is None


def test_json_roundtrip_does_not_launder_legacy():
    data = _strip_markers(_fresh().to_dict())
    g1 = SignalGraph.from_dict(data)
    g2 = SignalGraph.from_json(g1.to_json())
    assert g2.legacy_expression_ir is True


def test_fresh_roundtrip_stays_fresh():
    g = SignalGraph.from_json(_fresh().to_json())
    assert g.legacy_expression_ir is False
    assert g.expression_ir_authority is not None


def test_legacy_save_load_stays_legacy(tmp_path, monkeypatch):
    from sv_query.trace.core.snapshot_manager import SnapshotManager

    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    data = _strip_markers(_fresh().to_dict())
    g1 = SignalGraph.from_dict(data)
    g2 = SignalGraph.from_json(g1.to_json())
    manager = SnapshotManager()
    manager.save("p217_legacy", g2.to_dict())
    loaded = SignalGraph.from_dict(manager.load("p217_legacy"))
    assert loaded.legacy_expression_ir is True
