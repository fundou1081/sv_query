"""Consistency checks shared by CLI verify and local Session (P199.4)."""
from __future__ import annotations

import re

from ..graph.contracts import STRUCTURAL_EDGE_KINDS, has_data_edge


def _is_literal_node(graph, nid: str) -> bool:
    """Semantic literal classification: graph NodeKind.CONST only."""
    node = graph.get_node(nid) if graph is not None else None
    return getattr(getattr(node, "kind", None), "name", "") == "CONST"


def _is_bit_like(node) -> bool:
    if node is None:
        return False
    if getattr(node, "parent", None) or getattr(node, "bit_range", None):
        return True
    import re
    return bool(re.search(r"\[[^\]]+\]$", getattr(node, "id", "") or ""))


def _has_data_edge(graph, a: str, b: str) -> bool:
    """该对节点之间是否存在**数据边** (DRIVER / CONNECTION)。

    [P158.1] edge 分类的唯一实现是 `sv_query.trace.core.graph.contracts`;
    这里只引用, 不自己写 `kind.name in (...)` (避免第二份实现)。
    """
    return has_data_edge(graph.get_edges(a, b))


def _check_status(checked: int, violations: list) -> str:
    if checked == 0:
        return "unknown"
    return "fail" if violations else "pass"


def _reciprocity_nodes(graph, signals, max_nodes, full):
    if signals:
        return signals, False, "signal"
    if full:
        return sorted(graph.nodes()), False, "full"
    nodes = sorted(graph.nodes())[:max_nodes]
    return nodes, len(graph.nodes()) > max_nodes, "sample"


def _reciprocity_fanin(n, node, fanin, graph, fanout, excluded, violations):
    for d in sorted(fanin):
        if d == n:
            continue
        d_node = graph.get_node(d)
        if _is_literal_node(graph, d):
            excluded["constant"] += 1
            continue
        if (_is_bit_like(d_node) or getattr(node, "parent", None) == d
                or getattr(d_node, "parent", None) == n):
            excluded["bit_like"] += 1
            continue
        if not _has_data_edge(graph, d, n):
            continue
        if n not in fanout(d):
            violations.append({"check": "reciprocity", "kind": "fanin_not_reciprocal",
                               "node": n, "driver": d,
                               "message": f"{d} in fanin({n}) but {n} not in fanout({d})"})


def _reciprocity_fanout(n, node, fanout_ids, graph, fanin, excluded, violations):
    for load in sorted(fanout_ids):
        if load == n:
            continue
        load_node = graph.get_node(load)
        if _is_literal_node(graph, load):
            excluded["constant"] += 1
            continue
        if (_is_bit_like(load_node) or getattr(node, "parent", None) == load
                or getattr(load_node, "parent", None) == n):
            excluded["bit_like"] += 1
            continue
        if not _has_data_edge(graph, n, load):
            continue
        if n not in fanin(load):
            violations.append({"check": "reciprocity", "kind": "fanout_not_reciprocal",
                               "node": n, "load": load,
                               "message": f"{load} in fanout({n}) but {n} not in fanin({load})"})


def _check_reciprocity(tracer, graph, signals: list[str] | None,
                       max_nodes: int, full: bool = False) -> dict:
    """全图/抽样 reciprocity；查询结果缓存避免重复 fanin/fanout。"""
    nodes, truncated, mode = _reciprocity_nodes(graph, signals, max_nodes, full)
    violations: list[dict] = []
    checked = skipped = 0
    excluded = {"non_signal": 0, "bit_like": 0, "constant": 0}
    fanin_cache: dict[str, set[str]] = {}
    fanout_cache: dict[str, set[str]] = {}

    def _fanin(n):
        if n not in fanin_cache:
            fanin_cache[n] = {x.id for x in tracer.trace_fanin(n, depth=1)}
        return fanin_cache[n]

    def _fanout(n):
        if n not in fanout_cache:
            fanout_cache[n] = {x.id for x in tracer.trace_fanout(
                n, depth=1, include_clock=True, include_reset=True,
                include_conditional=True)}
        return fanout_cache[n]
    for n in nodes:
        if n not in graph:
            violations.append({"check": "reciprocity", "kind": "node_missing", "node": n})
            continue
        node = graph.get_node(n)
        kind_name = getattr(getattr(node, "kind", None), "name", "")
        if kind_name not in ("SIGNAL", "WIRE", "REG", "PORT_IN", "PORT_OUT", "PORT_INOUT"):
            excluded["non_signal"] += 1
            continue
        if _is_bit_like(node):
            excluded["bit_like"] += 1
            continue
        try:
            fanin = _fanin(n)
            fanout = _fanout(n)
        except Exception as e:
            violations.append({"check": "reciprocity", "kind": "query_error",
                               "node": n, "error": str(e)})
            continue
        _reciprocity_fanin(n, node, fanin, graph, _fanout, excluded, violations)
        _reciprocity_fanout(n, node, fanout, graph, _fanin, excluded, violations)
        checked += 1
    skipped = max(0, len(nodes) - checked - len([
        v for v in violations if v.get("kind") == "node_missing"]))
    status = _check_status(checked, violations)
    result = {"check": "reciprocity", "status": status,
            "checked": checked, "skipped": skipped, "violations": violations,
            "truncated": truncated, "mode": mode,
            "excluded": excluded,
            "coverage": {
                "scope": "signal_nodes_excluding_bit_like_and_constants",
                "checked": checked,
                "excluded": excluded,
                "bit_level_reciprocity": "not_applicable",
                "note": "bit/slice nodes use parent-bus fallback; strict edge reciprocity is not applicable",
            },
            "total_nodes": len(graph.nodes())}
    if checked == 0:
        result["error"] = "no applicable signal nodes (all filtered as non-signal/bit-like/constant)"
    return result


def _bit_parent(n, node, graph, violations):
    parent = graph.get_node(node.parent)
    if parent is None:
        violations.append({"check": "bit_mapping", "kind": "parent_missing",
                           "node": n, "parent": node.parent})
        return None
    is_range_primary = (node.bit_range is not None and ":" in node.bit_range
                        and n == f"{node.parent}[{node.bit_range}]")
    if is_range_primary and not any(
            e.kind in STRUCTURAL_EDGE_KINDS
            for e in graph.get_edges(n, node.parent)):
        violations.append({"check": "bit_mapping", "kind": "parent_edge_missing",
                           "node": n, "parent": node.parent})
    return parent


def _bit_width_mismatch(n, node, violations):
    if not (node.parent_bit_start is not None and node.parent_bit_end is not None):
        return
    if not (node.width and node.width[0] is not None and node.width[1] is not None):
        return
    if ((node.bit_range and ":" not in node.bit_range)
            or node.parent_bit_start == node.parent_bit_end):
        nbits = 1
    else:
        nbits = abs(int(node.width[0]) - int(node.width[1])) + 1
    want = abs(node.parent_bit_end - node.parent_bit_start) + 1
    if nbits != want:
        violations.append({"check": "bit_mapping", "kind": "width_mismatch",
                           "node": n, "node_bits": nbits, "parent_bits": want})


def _bit_parent_bounds(n, node, parent, violations):
    if not (node.parent_bit_start is not None
            and node.parent_bit_end is not None):
        return
    if not (parent.width and parent.width[0] is not None
            and parent.width[1] is not None):
        return
    lo = min(int(parent.width[0]), int(parent.width[1]))
    hi = max(int(parent.width[0]), int(parent.width[1]))
    for v in (node.parent_bit_start, node.parent_bit_end):
        if v < lo or v > hi:
            violations.append({"check": "bit_mapping",
                               "kind": "parent_range_out_of_bounds",
                               "node": n, "bit": v,
                               "parent_range": [lo, hi]})
            break


def _bit_range_mismatch(n, node, violations):
    if not node.bit_range:
        return
    m = re.match(r"^\[(\d+)(?::(\d+))?\]$", node.bit_range.strip())
    if not m:
        return
    b_hi = int(m.group(1))
    b_lo = int(m.group(2) or m.group(1))
    if (node.parent_bit_start is not None
            and node.parent_bit_end is not None
            and {b_hi, b_lo} != {node.parent_bit_start,
                                 node.parent_bit_end}):
        violations.append({"check": "bit_mapping",
                           "kind": "bit_range_mismatch",
                           "node": n, "bit_range": node.bit_range,
                           "parent_bits": [node.parent_bit_start,
                                           node.parent_bit_end]})


def _bit_identity(n, node, violations):
    direct_child = (n.startswith(node.parent + ".")
                    or n.startswith(node.parent + "["))
    if not direct_child:
        violations.append({"check": "bit_mapping", "kind": "id_parent_mismatch",
                           "node": n, "parent": node.parent})


def _check_bit_mapping(graph, signals: list[str] | None) -> dict:
    violations: list[dict] = []
    checked = skipped = index_like = range_checked = 0
    nodes = signals if signals else sorted(graph.nodes())
    for n in nodes:
        node = graph.get_node(n)
        if node is None or not node.parent:
            skipped += 1
            continue
        checked += 1
        parent = _bit_parent(n, node, graph, violations)
        has_bits = (node.parent_bit_start is not None
                    or node.parent_bit_end is not None
                    or node.bit_range is not None)
        if not has_bits:
            index_like += 1
            continue
        range_checked += 1
        if parent is None:
            continue
        _bit_width_mismatch(n, node, violations)
        _bit_parent_bounds(n, node, parent, violations)
        _bit_range_mismatch(n, node, violations)
        _bit_identity(n, node, violations)
    status = _check_status(checked, violations)
    result = {"check": "bit_mapping", "status": status,
            "checked": checked, "skipped": skipped,
            "bit_select_checked": range_checked, "index_like": index_like,
            "violations": violations, "truncated": False,
            "coverage": {"scope": "all_parent_nodes",
                         "bit_select_checked": range_checked,
                         "index_like": index_like}}
    if checked == 0:
        result["error"] = "no applicable parent/bit nodes"
    return result
