"""Consistency checks shared by CLI verify and local Session (P199.4 / P215.4c)."""
from __future__ import annotations

import re

from ..graph.contracts import STRUCTURAL_EDGE_KINDS, has_data_edge
from .query_provenance import (
    QueryOutcome,
    canonical_child_id,
    semantic_bit_index,
    semantic_node_precision,
)


def _is_literal_node(graph, nid: str) -> bool:
    """Semantic literal classification: graph NodeKind.CONST only."""
    node = graph.get_node(nid) if graph is not None else None
    return getattr(getattr(node, "kind", None), "name", "") == "CONST"


def _is_bit_like(node, graph=None) -> bool:
    if node is None:
        return False
    if getattr(node, "parent", None) or getattr(node, "bit_range", None):
        return True
    if graph is not None:
        return semantic_bit_index(graph, getattr(node, "id", "")) is not None
    return semantic_node_precision(node) == "bit"


def _has_data_edge(graph, a: str, b: str) -> bool:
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
        if (_is_bit_like(d_node, graph)
                or getattr(node, "parent", None) == d
                or getattr(d_node, "parent", None) == n):
            excluded["bit_like"] += 1
            continue
        if not _has_data_edge(graph, d, n):
            continue
        fanout_d = fanout(d)
        if fanout_d is None:
            excluded["unknown"] += 1
            continue
        if n not in fanout_d:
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
        if (_is_bit_like(load_node, graph)
                or getattr(node, "parent", None) == load
                or getattr(load_node, "parent", None) == n):
            excluded["bit_like"] += 1
            continue
        if not _has_data_edge(graph, n, load):
            continue
        fanin_load = fanin(load)
        if fanin_load is None:
            excluded["unknown"] += 1
            continue
        if n not in fanin_load:
            violations.append({"check": "reciprocity", "kind": "fanout_not_reciprocal",
                               "node": n, "load": load,
                               "message": f"{load} in fanout({n}) but {n} not in fanin({load})"})


def _trace_outcome(tracer, direction: str, n: str, **kwargs) -> QueryOutcome:
    method = (f"trace_{direction}_outcome")
    if hasattr(tracer, method):
        return getattr(tracer, method)(n, **kwargs)
    kwargs.setdefault("depth", 1)
    if direction == "fanin":
        rows = tracer.trace_fanin(n, **kwargs)
    else:
        rows = tracer.trace_fanout(n, **kwargs)
    return QueryOutcome(tuple(x for x in rows if hasattr(x, "id")), None)


def _reciprocity_record_unknown(unknown_nodes, n, outcome):
    if outcome.unknown is not None and n not in unknown_nodes:
        unknown_nodes[n] = {
            "node": n,
            "kind": outcome.unknown.kind,
            "reason": outcome.unknown.reason,
        }


def _reciprocity_fanin_out(tracer, n, cache):
    if n not in cache:
        cache[n] = _trace_outcome(tracer, "fanin", n, depth=1)
    return cache[n]


def _reciprocity_fanout_out(tracer, n, cache):
    if n not in cache:
        cache[n] = _trace_outcome(
            tracer, "fanout", n, depth=1, include_clock=True,
            include_reset=True, include_conditional=True)
    return cache[n]


def _reciprocity_ids(outcome, unknown_nodes, n):
    if outcome.unknown is not None:
        _reciprocity_record_unknown(unknown_nodes, n, outcome)
        return None
    return {x.id for x in outcome.nodes}


def _reciprocity_excluded(node, graph, excluded) -> bool:
    kind_name = getattr(getattr(node, "kind", None), "name", "")
    if kind_name not in ("SIGNAL", "WIRE", "REG", "PORT_IN",
                         "PORT_OUT", "PORT_INOUT"):
        excluded["non_signal"] += 1
        return True
    if _is_bit_like(node, graph):
        excluded["bit_like"] += 1
        return True
    return False


def _reciprocity_check_node(n, node, graph, finin_ids, fanout_ids,
                            excluded, violations) -> bool:
    try:
        fanin = finin_ids(n)
        fanout = fanout_ids(n)
    except Exception as e:
        violations.append({"check": "reciprocity", "kind": "query_error",
                           "node": n, "error": str(e)})
        return False
    if fanin is None or fanout is None:
        return False
    _reciprocity_fanin(n, node, fanin, graph, fanout_ids, excluded, violations)
    _reciprocity_fanout(n, node, fanout, graph, finin_ids, excluded, violations)
    return True


def _reciprocity_skipped(nodes, checked, violations, excluded) -> int:
    missing = len([v for v in violations if v.get("kind") == "node_missing"])
    return max(0, len(nodes) - checked - missing
               - excluded["non_signal"] - excluded["bit_like"])


def _reciprocity_status(violations, unknown_nodes, truncated, checked) -> str:
    if violations:
        return "fail"
    if unknown_nodes or truncated:
        return "unknown"
    return _check_status(checked, violations)


def _check_reciprocity(tracer, graph, signals: list[str] | None,
                       max_nodes: int, full: bool = False) -> dict:
    """全图/抽样 reciprocity；UNKNOWN 结果不参与 violation 推导。"""
    nodes, truncated, mode = _reciprocity_nodes(graph, signals, max_nodes, full)
    violations: list[dict] = []
    checked = skipped = 0
    excluded = {"non_signal": 0, "bit_like": 0, "constant": 0, "unknown": 0}
    unknown_nodes: dict[str, dict] = {}
    fanin_cache: dict[str, QueryOutcome] = {}
    fanout_cache: dict[str, QueryOutcome] = {}

    def finin_ids(n):
        return _reciprocity_ids(
            _reciprocity_fanin_out(tracer, n, fanin_cache), unknown_nodes, n)

    def fanout_ids(n):
        return _reciprocity_ids(
            _reciprocity_fanout_out(tracer, n, fanout_cache), unknown_nodes, n)

    for n in nodes:
        if n not in graph:
            violations.append({"check": "reciprocity", "kind": "node_missing", "node": n})
            continue
        node = graph.get_node(n)
        if _reciprocity_excluded(node, graph, excluded):
            continue
        if _reciprocity_check_node(
                n, node, graph, finin_ids, fanout_ids, excluded, violations):
            checked += 1
    excluded["unknown"] = len(unknown_nodes)
    skipped = _reciprocity_skipped(nodes, checked, violations, excluded)
    status = _reciprocity_status(violations, unknown_nodes, truncated, checked)
    result = {"check": "reciprocity", "status": status,
              "checked": checked, "skipped": skipped, "violations": violations,
              "truncated": truncated, "mode": mode,
              "excluded": excluded,
              "unknown_nodes": sorted(unknown_nodes.values(),
                                      key=lambda row: row["node"]),
              "coverage": {
                  "scope": "signal_nodes_excluding_bit_like_and_constants",
                  "checked": checked,
                  "excluded": excluded,
                  "bit_level_reciprocity": "not_applicable",
                  "note": ("bit/slice nodes use explicit unknown (no parent-bus fallback); "
                           "unknown nodes are excluded from violation derivation"),
              },
              "total_nodes": len(graph.nodes())}
    if checked == 0 and not unknown_nodes:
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
    if not canonical_child_id(node.parent, n):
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
        if parent is None:
            continue
        has_bits = (node.parent_bit_start is not None
                    or node.parent_bit_end is not None
                    or node.bit_range is not None)
        if not has_bits:
            index_like += 1
            continue
        range_checked += 1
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
