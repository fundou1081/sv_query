"""P215.5 — snapshot envelope v2 + graph schema v2 + IR provenance (F1–F22).

Covers the version axes, the version-gated endpoint-kind domain, the V↔G
cross-rule (direct ``from_dict`` included), writer self-description, and the
expression-IR provenance guard.  "Before" is behavior at base daf31829;
"After" is required P215.5 behavior.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from sv_query.trace.core.cache.ast_cache import CACHE_VERSION
from sv_query.trace.core.cache.build_identity import (
    GRAPH_SEMANTICS_VERSION,
)
from sv_query.trace.core.expression_ir import IR_VERSION
from sv_query.trace.core.graph.endpoints import (
    BitRef,
    LiteralRef,
    RangeRef,
    RepeatRef,
    SignalRef,
    edge_end_to_dict,
)
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
    apply_snapshot_provenance,
)
from sv_query.trace.core.query.expr_bit_mapping import ExprBitMapper
from sv_query.trace.core.query.query_provenance import (
    evaluate_legacy_unknown,
)
from sv_query.trace.core.snapshot_manager import SnapshotManager
from sv_query.trace.core.snapshot_schema import (
    GRAPH_SCHEMA_VERSION,
    LEGACY_GRAPH_SCHEMA_VERSION,
    SNAPSHOT_VERSION,
    SUPPORTED_SNAPSHOT_VERSIONS,
    effective_graph_version,
    validate_graph_payload,
    validate_snapshot_envelope,
)

SRC = "top.a"
DST = "top.b"


def _node(nid: str) -> TraceNode:
    return TraceNode(id=nid, name=nid.split(".", 1)[1], module="top",
                     kind=NodeKind.SIGNAL, width=(7, 0))


def _base_payload(*, version=SNAPSHOT_VERSION, graph_version=GRAPH_SCHEMA_VERSION,
                  src_end=None, dst_end=None) -> dict:
    return {
        "version": version,
        "graph_version": graph_version,
        "nodes": [
            {"id": SRC, "name": "a", "module": "top", "kind": "SIGNAL",
             "width": [7, 0]},
            {"id": DST, "name": "b", "module": "top", "kind": "SIGNAL",
             "width": [7, 0]},
        ],
        "edges": [{
            "src": SRC,
            "dst": DST,
            "kind": "DRIVER",
            "src_end": edge_end_to_dict(src_end) if src_end is not None else None,
            "dst_end": edge_end_to_dict(dst_end) if dst_end is not None else None,
            "precision": "bit",
        }],
    }


# ---------------------------------------------------------------------------
# Version constants (pinned)
# ---------------------------------------------------------------------------

def test_version_constants_pinned():
    assert SNAPSHOT_VERSION == "2.0"
    assert SUPPORTED_SNAPSHOT_VERSIONS == frozenset({"1.0", "2.0"})
    assert GRAPH_SCHEMA_VERSION == "2.0"
    assert LEGACY_GRAPH_SCHEMA_VERSION == "1.0"
    assert CACHE_VERSION == "5.29"
    assert GRAPH_SEMANTICS_VERSION == "87"  # [P218 Q03/B1] LSB-aligned ascending bit edges
    assert IR_VERSION == 3


# ---------------------------------------------------------------------------
# Writer self-description (I2/I3, F14 no-launder)
# ---------------------------------------------------------------------------

def _fresh_graph() -> SignalGraph:
    g = SignalGraph()
    g.add_trace_node(_node(SRC))
    g.add_trace_node(_node(DST))
    g.add_trace_edge(TraceEdge(src=SRC, dst=DST, kind=EdgeKind.DRIVER,
                               src_end=SignalRef(SRC), dst_end=SignalRef(DST)))
    return g


def test_fresh_to_dict_is_self_describing():
    data = _fresh_graph().to_dict()
    assert data["graph_version"] == "2.0"
    assert "version" not in data  # envelope is the writer's job, not to_dict
    assert data["expression_ir_authority"] == "p215.5-ir-v1"
    assert data["port_layout_authority"]


def test_legacy_loaded_graph_omits_markers():
    raw = _fresh_graph().to_dict()
    for key in list(raw):
        if key.endswith("_authority"):
            raw.pop(key)
    raw["version"] = "1.0"
    raw.pop("graph_version")
    graph = SignalGraph.from_dict(raw)
    apply_snapshot_provenance(graph, raw)
    out = graph.to_dict()
    assert "port_layout_authority" not in out
    assert "expression_ir_authority" not in out
    assert graph.legacy_expression_ir is True


def test_no_load_save_launder(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()
    raw = _fresh_graph().to_dict()
    raw.pop("expression_ir_authority", None)
    raw["version"] = "1.0"
    raw["graph_version"] = "1.0"
    loaded_path = manager.save("legacy", raw)
    data = json.loads(Path(loaded_path).read_text(encoding="utf-8"))
    assert data["version"] == "2.0"  # envelope stamped
    assert data.get("expression_ir_authority") is None  # never promoted
    assert SignalGraph.load_snapshot(loaded_path).legacy_expression_ir is True


def test_graph_version_missing_on_save_stamps_legacy(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()
    data = dict(_fresh_graph().to_dict())
    data.pop("graph_version", None)
    path = manager.save("nographnoend", data)
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    # save() stamps 1.0 (never mirrors the 2.0 envelope).
    assert saved["graph_version"] == "1.0"
    assert saved["version"] == "2.0"


# ---------------------------------------------------------------------------
# Reader compatibility matrix (F1–F11, F21, F22, F4/F5/F8b)
# ---------------------------------------------------------------------------

def test_v1_signal_endpoints_load():
    payload = _base_payload(version="1.0", graph_version="1.0",
                            src_end=SignalRef(SRC), dst_end=RangeRef(DST, 7, 0))
    graph = SignalGraph.from_dict(payload)
    assert [e.kind for e in graph.get_edges(SRC, DST)] == [EdgeKind.DRIVER]


def test_v1_literal_and_repeat_rejected():
    for end in (LiteralRef("8'h00"), RepeatRef(DST, 7, 0, 2)):
        payload = _base_payload(version="1.0", graph_version="1.0", src_end=end)
        with pytest.raises(ValueError) as e:
            SignalGraph.from_dict(payload)
        assert "requires graph schema" in str(e.value)
        assert SRC in str(e.value) and DST in str(e.value)


def test_v1_accepts_bit_only():
    payload = _base_payload(version="1.0", graph_version="1.0",
                            src_end=BitRef(SRC, 0), dst_end=BitRef(DST, 0))
    SignalGraph.from_dict(payload)


def test_v2_all_five_kinds_roundtrip():
    ends = [SignalRef(SRC), BitRef(SRC, 0), RangeRef(SRC, 7, 0),
            LiteralRef("8'h00"), RepeatRef(SRC, 3, 0, 2)]
    for end in ends:
        payload = _base_payload(src_end=end)
        graph = SignalGraph.from_dict(payload)
        assert graph.get_edges(SRC, DST)[0].src_end == end


def test_v2_signal_loads_old_would_reject():
    # The same payload is rejected by the old supported set {1.0} (F6 control).
    payload = _base_payload()
    validate_snapshot_envelope(payload)
    assert payload["version"] not in {"1.0"}


def test_unknown_envelope_rejected():
    for bad in ("9.9", None):
        payload = _base_payload()
        if bad is None:
            payload.pop("version")
        else:
            payload["version"] = bad
        with pytest.raises(ValueError, match="unsupported snapshot version"):
            validate_snapshot_envelope(payload)


def test_unknown_graph_schema_rejected():
    payload = _base_payload(graph_version="9.9")
    with pytest.raises(ValueError, match="unsupported graph schema version"):
        validate_graph_payload(payload)


def test_missing_graph_version_defaults_legacy_never_mirrors_envelope():
    payload = _base_payload(graph_version=LEGACY_GRAPH_SCHEMA_VERSION)
    payload.pop("graph_version")
    assert effective_graph_version(payload) == "1.0"
    # Envelope 2.0 does not lift the graph schema (F8).
    validate_graph_payload(payload)
    SignalGraph.from_dict(payload)


def test_f8b_missing_graph_literal_rejected_direct_and_saved(tmp_path):
    payload = _base_payload(graph_version=LEGACY_GRAPH_SCHEMA_VERSION,
                            src_end=LiteralRef("8'h00"))
    payload.pop("graph_version")
    with pytest.raises(ValueError, match="requires graph schema"):
        SignalGraph.from_dict(payload)

    manager = SnapshotManager(base_dir=str(tmp_path / "snaps"))
    # [P218 S03/S05] save validates the payload; malformed legacy payloads
    # never get silently written.
    with pytest.raises(ValueError, match="requires graph schema"):
        manager.save("nograph", dict(payload))


def test_f21_cross_rule_direct_from_dict():
    payload = _base_payload(version="1.0", graph_version="2.0")
    with pytest.raises(ValueError, match="cannot carry graph schema"):
        SignalGraph.from_dict(payload)


def test_f22_parser_message_preserved():
    payload = _base_payload()
    payload["edges"][0]["precision"] = "bogus_precision"
    with pytest.raises(ValueError, match="precision"):
        SignalGraph.from_dict(payload)


# ---------------------------------------------------------------------------
# Direct-API provenance (F15 closes P6)
# ---------------------------------------------------------------------------

def test_f15_direct_api_save_preserves_markers(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()
    graph = _fresh_graph()
    path = manager.save("direct", graph.to_dict())
    loaded = SignalGraph.load_snapshot(path)
    assert loaded.legacy_port_layout is False
    assert loaded.legacy_expression_ir is False


def test_f16_stripped_payload_stays_legacy(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()
    raw = _fresh_graph().to_dict()
    for key in list(raw):
        if key.endswith("_authority"):
            raw.pop(key)
    path = manager.save("stripped", raw)
    loaded = SignalGraph.load_snapshot(path)
    assert loaded.legacy_port_layout is True
    assert loaded.legacy_expression_ir is True


# ---------------------------------------------------------------------------
# IR provenance guard (F12/F13): single predicate, no new unknown kind
# ---------------------------------------------------------------------------

class _Mapper(ExprBitMapper):
    def __init__(self, graph):
        self.graph = graph


def _ir_graph() -> SignalGraph:
    g = _fresh_graph()
    g.get_edges(SRC, DST)[0].expr_id = "expr:x"
    return g


def test_f12_legacy_ir_is_explicit_unknown():
    graph = _ir_graph()
    graph.legacy_expression_ir = True
    unknown = evaluate_legacy_unknown(graph, node_id=DST)
    assert unknown is not None
    assert unknown.kind == "legacy_expression_mapping"
    ir, kind = _Mapper(graph)._edge_ir_disposition(graph.get_edges(SRC, DST)[0])
    assert ir is None and kind == "legacy_expression_mapping"


def test_f13_fresh_ir_not_downgraded():
    graph = _ir_graph()
    assert graph.legacy_expression_ir is False
    unknown = evaluate_legacy_unknown(graph, node_id=DST)
    assert unknown is None
