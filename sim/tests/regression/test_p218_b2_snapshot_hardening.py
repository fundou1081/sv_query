"""P218 B2 — snapshot/IR/cache hardening (S02–S06, OBS-S1/S2)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.core.graph.models import SignalGraph  # noqa: E402
from sv_query.trace.core.snapshot_manager import SnapshotManager  # noqa: E402
from sv_query.trace.core.snapshot_schema import validate_graph_payload  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218/copy_equal.sv"


def _fresh() -> SignalGraph:
    t = UnifiedTracer(sources={str(FIX): FIX.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def _fresh_payload() -> dict:
    data = _fresh().to_dict()
    data.pop("graph_version", None)
    return data


# ---------------------------------------------------------------- S02

def test_s02_v1_envelope_with_current_marker_downgrades():
    data = _fresh_payload()
    assert data["expression_ir_authority"]
    data["version"] = "1.0"
    graph = SignalGraph.from_dict(data)
    assert graph.legacy_expression_ir is True
    assert graph.expression_ir_authority is None
    assert graph.legacy_port_layout is True


def test_s02_direct_roundtrip_keeps_marker_rule():
    graph = SignalGraph.from_dict(_fresh().to_dict())
    assert graph.legacy_expression_ir is False
    assert graph.expression_ir_authority is not None


def test_s02_v2_envelope_with_marker_stays_fresh():
    data = _fresh().to_dict()
    data["version"] = "2.0"
    graph = SignalGraph.from_dict(data)
    assert graph.legacy_expression_ir is False


# ---------------------------------------------------------------- S03

def test_s02_save_path_v1_markers_never_launder(tmp_path):
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    crafted = _fresh().to_dict()
    crafted["version"] = "1.0"
    crafted["graph_version"] = "1.0"
    crafted.pop("literal_edge", None)
    path = manager.save("crafted", crafted)
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    assert saved["version"] == "2.0"
    assert "expression_ir_authority" not in saved
    loaded = SignalGraph.load_snapshot(path)
    assert loaded.legacy_expression_ir is True


@pytest.mark.parametrize("bad_version", ["0.9", 1, None])
def test_s02_save_path_unknown_envelope_rejected(tmp_path, bad_version):
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    crafted = _fresh().to_dict()
    crafted["version"] = bad_version
    with pytest.raises(ValueError, match="unsupported input envelope version"):
        manager.save("badver", crafted)
    assert not (tmp_path / "snaps" / "badver.json").exists()


def test_s03_explicit_null_graph_version_rejected(tmp_path):
    data = _fresh().to_dict()
    data["graph_version"] = None
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    with pytest.raises(ValueError, match="graph_version is null"):
        manager.save("nullgv", data)


def test_s03_absent_graph_version_stamps_legacy(tmp_path):
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    data = _fresh().to_dict()
    data.pop("graph_version")
    path = manager.save("absent", data)
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    assert saved["graph_version"] == "1.0"
    assert manager.load("absent") is not None


# ---------------------------------------------------------------- S04

def test_s04_non_hashable_graph_version_is_value_error():
    with pytest.raises(ValueError, match="graph_version must be a string"):
        validate_graph_payload({"version": "2.0", "graph_version": [],
                                "nodes": [], "edges": []})


def test_s04_non_hashable_endpoint_kind_is_value_error():
    payload = {"version": "2.0", "graph_version": "2.0", "nodes": [],
               "edges": [{"src": "top.a", "dst": "top.y",
                          "kind": "DRIVER", "src_end": {"kind": []}}]}
    with pytest.raises(ValueError, match="endpoint kind must be a string"):
        validate_graph_payload(payload)


def test_s04_show_reports_structured_error(tmp_path):
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    bad = tmp_path / "snaps" / "badkind.json"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text(json.dumps({"version": "2.0", "graph_version": "2.0",
                               "nodes": [], "edges": [{"src": "a", "dst": "b",
                                                      "kind": "DRIVER",
                                                      "src_end": {"kind": []}}]}),
                   encoding="utf-8")
    info = manager.show("badkind")
    assert info is not None and "error" in info


# ---------------------------------------------------------------- S05

@pytest.mark.parametrize("payload", [
    {"version": "2.0", "graph_version": "2.0", "nodes": "", "edges": []},
    {"version": "2.0", "graph_version": "2.0", "nodes": {}, "edges": []},
    {"version": "2.0", "graph_version": "2.0", "nodes": [], "edges": [5]},
])
def test_s05_malformed_containers_rejected(payload):
    with pytest.raises(ValueError, match="invalid snapshot"):
        validate_graph_payload(payload)


def test_s05_absent_containers_rejected_but_empty_list_valid():
    with pytest.raises(ValueError, match="missing nodes container"):
        validate_graph_payload({"version": "2.0", "graph_version": "2.0",
                                "edges": []})
    with pytest.raises(ValueError, match="missing edges container"):
        validate_graph_payload({"version": "2.0", "graph_version": "2.0",
                                "nodes": []})
    # Explicit empty lists are a documented valid empty graph.
    validate_graph_payload({"version": "2.0", "graph_version": "2.0",
                            "nodes": [], "edges": []})
    graph = SignalGraph.from_dict({"graph_version": "2.0",
                                   "nodes": [], "edges": []})
    assert list(graph.nodes()) == []


def test_s05_deep_nesting_rejected_and_list_survives(tmp_path):
    nested = "[" * 3000 + "]" * 3000
    raw = ('{"version": "2.0", "graph_version": "2.0", '
           '"nodes": [], "edges": [], "x": ' + nested + "}")
    deep_value = []
    for _ in range(300):
        deep_value = [deep_value]
    with pytest.raises(ValueError, match="nesting depth"):
        validate_graph_payload({"version": "2.0", "graph_version": "2.0",
                                "nodes": [], "edges": [], "x": deep_value})
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    (tmp_path / "snaps" / "deep.json").write_text(raw, encoding="utf-8")
    entries = manager.list_summary()
    assert any(e["tag"] == "deep" and "error" in e for e in entries)
    with pytest.raises(ValueError):
        manager.load("deep")


def test_s05_valid_snapshot_unaffected(tmp_path):
    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    path = manager.save("ok", _fresh().to_dict())
    assert manager.load("ok")["tag"] == "ok"
    assert SignalGraph.load_snapshot(path).legacy_expression_ir is False


# ---------------------------------------------------------------- S06

def test_s06_old_reader_qualification_documented():
    text = (ROOT / "docs/dev/SNAPSHOT_SURFACE.md").read_text(encoding="utf-8")
    assert "old `SignalGraph.load_snapshot` does not" in text
