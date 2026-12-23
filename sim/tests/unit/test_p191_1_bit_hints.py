"""P191.1 — bit-select hint contract helpers."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from sv_query.cli.core.semantic._bit_hints import (  # noqa: E402
    bit_hint_payload,
    descendant_bit_nodes,
    split_bit_range,
)
from sv_query.trace.core.graph.models import (  # noqa: E402
    NodeKind, SignalGraph, TraceNode)


def _graph() -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode("top.bus", "bus", "top", NodeKind.SIGNAL, (7, 0)))
    graph.add_trace_node(TraceNode(
        "top.bus[7:0]", "bus", "top", NodeKind.SIGNAL, (7, 0),
        parent="top.bus", bit_range="[7:0]"))
    graph.add_trace_node(TraceNode(
        "top.bus[0]", "bus", "top", NodeKind.SIGNAL, (0, 0),
        parent="top.bus", parent_bit_start=0, parent_bit_end=0, bit_range="[0]"))
    graph.add_trace_node(TraceNode("top.other[1]", "other", "top",
                                   NodeKind.SIGNAL, (0, 0)))
    graph.add_trace_node(TraceNode("top.src", "src", "top",
                                   NodeKind.SIGNAL, (0, 0)))
    graph.add_edge("top.src", "top.bus[0]")
    return graph


def test_split_bit_range_and_direct_descendants():
    assert split_bit_range("top.bus[7:0]", "top.bus") == {"msb": "7", "lsb": "0"}
    assert split_bit_range("top.bus[0]", "top.bus") == {"msb": "0", "lsb": "0"}
    assert split_bit_range("top.busx[0]", "top.bus") is None
    rows = descendant_bit_nodes(_graph(), "top.bus")
    assert [row["id"] for row in rows] == ["top.bus[0]", "top.bus[7:0]"]
    assert all(row["parent_bus"] == "top.bus" for row in rows)


def test_driver_hint_requires_incoming_edge():
    payload = bit_hint_payload(_graph(), "top.bus", "drivers")
    assert payload["has_bit_select_drivers"] is True
    assert len(payload["bit_nodes"]) == 2


def test_load_hint_requires_outgoing_edge():
    payload = bit_hint_payload(_graph(), "top.bus", "loads")
    assert payload["has_bit_select_loads"] is False
    assert len(payload["bit_nodes"]) == 2


def test_no_bit_children_keeps_defaults():
    payload = bit_hint_payload(_graph(), "top.busx", "drivers")
    assert payload == {"has_bit_select_drivers": False}
