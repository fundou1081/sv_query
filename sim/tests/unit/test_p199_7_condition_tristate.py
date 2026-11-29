"""P199.7 — condition_unconditional is tri-state, never a guessed false."""
from __future__ import annotations

from sv_query.cli.core.semantic.trace_common import _apply_paths, _node_to_dict
from sv_query.trace.core.graph.models import NodeKind, TraceNode


def _item() -> dict:
    return _node_to_dict(TraceNode(
        id="top.q", name="q", module="top", kind=NodeKind.REG, width=(0, 0)))


def test_no_path_evidence_is_unknown():
    item = _item()
    _apply_paths(item, [], truncated=False)
    assert item["condition_unconditional"] is None
    assert item["condition_status"] == "unknown"
    assert item["condition"] == ""
    assert item["condition_paths"] == []


def test_unconditional_path_is_true():
    item = _item()
    _apply_paths(item, [{"condition": "", "path": []}], truncated=False)
    assert item["condition_unconditional"] is True
    assert item["condition_status"] == "unconditional"


def test_conditional_path_is_false():
    item = _item()
    _apply_paths(item, [{"condition": "en", "path": ["en"]}], truncated=False)
    assert item["condition_unconditional"] is False
    assert item["condition_status"] == "conditional"
    assert item["condition"] == "en"
