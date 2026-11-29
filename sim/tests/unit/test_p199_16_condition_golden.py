"""P199.16 — condition tri-state golden states + D12 type lock."""
from __future__ import annotations

import json
from pathlib import Path

from sv_query.cli.core.semantic.trace_common import _apply_paths, _node_to_dict
from sv_query.trace.core.graph.models import NodeKind, TraceNode

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = ROOT / "sim/tests/golden/condition_tristate/states.json"


def _item() -> dict:
    return _node_to_dict(TraceNode(
        id="top.q", name="q", module="top", kind=NodeKind.REG, width=(0, 0)))


def _state(path_infos: list[dict]) -> dict:
    item = _item()
    _apply_paths(item, path_infos, truncated=False)
    return {k: item[k] for k in (
        "condition_unconditional", "condition_status", "condition")}


def test_condition_tristate_golden_states():
    golden = json.loads(GOLDEN.read_text())
    assert _state([]) == golden["unknown"]
    assert _state([{"condition": "", "path": []}]) == golden["unconditional"]
    assert _state([{"condition": "en", "path": ["en"]}]) == golden["conditional"]
