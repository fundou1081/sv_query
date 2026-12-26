"""P223 B22: _drop_orphan_node keeps a node referenced by a child parent."""
from __future__ import annotations

from types import SimpleNamespace

from sv_query.trace.core.extractors.assign_extractor import _drop_orphan_node


def _result(nodes, edges):
    return SimpleNamespace(nodes=nodes, edges=edges)


def _node(node_id: str, parent: str | None = None):
    return SimpleNamespace(id=node_id, parent=parent)


def _edge(src: str, dst: str):
    return SimpleNamespace(src=src, dst=dst)


def test_parent_referenced_by_child_is_kept():
    result = _result([_node("top.y"), _node("top.y[0]", parent="top.y")], [])
    _drop_orphan_node(result, "top.y")
    assert [n.id for n in result.nodes] == ["top.y", "top.y[0]"]


def test_unreferenced_orphan_is_still_dropped():
    result = _result([_node("top.y"), _node("top.a")], [])
    _drop_orphan_node(result, "top.y")
    assert [n.id for n in result.nodes] == ["top.a"]


def test_node_referenced_by_edge_is_kept():
    result = _result([_node("top.y")], [_edge("top.a", "top.y")])
    _drop_orphan_node(result, "top.y")
    assert [n.id for n in result.nodes] == ["top.y"]
