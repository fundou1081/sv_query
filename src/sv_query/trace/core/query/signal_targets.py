"""Fanout target resolution including P215.4e connection provenance."""
from __future__ import annotations

from .connection_provenance import (
    connection_unknown,
    is_top_boundary_connection_target,
)
from .expr_bit_mapping import packed_member_unknown_parent
from .query_provenance import (
    DYNAMIC_INDEX_UNKNOWN,
    QueryOutcome,
    make_unknown,
    merge_unknown,
)
from .whole_target import packed_unknown_nodes


def _fanout_target_unknown(target):
    unknown = target.unknown
    if unknown is None or unknown.kind == DYNAMIC_INDEX_UNKNOWN:
        return None
    return unknown

def resolve_fanout_target(tracer, signal, module):
    graph = tracer.graph
    signal_id, target = tracer._resolve_query_target(signal, module)
    early_unknown = _fanout_target_unknown(target)
    if early_unknown is not None:
        return signal_id, target, QueryOutcome((), early_unknown)
    if not target.ok or target.node is None:
        not_found = (target.resolution == "ambiguous"
                     or target.resolution == "not_found")
        unknown = (None if not_found else target.unknown)
        conn_unknown = connection_unknown(graph, signal_id)
        if conn_unknown is not None:
            unknown = merge_unknown(unknown, conn_unknown)
        return signal_id, target, QueryOutcome((), unknown)
    signal_id = target.resolved_signal or signal_id
    pm_parent = packed_member_unknown_parent(graph, signal_id)
    if pm_parent is not None:
        unknown = merge_unknown(
            target.unknown,
            make_unknown("packed_member_unknown_mapping", [pm_parent]))
        return signal_id, target, QueryOutcome((), unknown)
    conn_unknown = connection_unknown(graph, signal_id)
    if conn_unknown is not None:
        return signal_id, target, QueryOutcome((), conn_unknown)
    return signal_id, target, None


def fanin_precheck(tracer, signal_id, target, depth):
    """Early fanin guards; returns ``(outcome_or_none, signal_id, depth)``."""
    graph = tracer.graph
    if target.unknown is not None:
        return QueryOutcome((), target.unknown), signal_id, depth
    if not target.ok or target.node is None:
        return _fanin_not_found(graph, signal_id, target), signal_id, depth
    signal_id = target.resolved_signal or signal_id
    early = _fanin_resolved_guard(graph, signal_id, target)
    if early is not None:
        return early, signal_id, depth
    if depth is None and is_top_boundary_connection_target(graph, signal_id):
        depth = 1
    return None, signal_id, depth


def _fanin_not_found(graph, signal_id, target):
    unknown = connection_unknown(graph, signal_id)
    known_endpoint = (target.resolution != "ambiguous"
                      and target.resolution != "not_found")
    if known_endpoint:
        unknown = merge_unknown(target.unknown, unknown)
    return QueryOutcome((), unknown)


def _fanin_resolved_guard(graph, signal_id, target):
    pm_parent = packed_member_unknown_parent(graph, signal_id)
    if pm_parent is not None:
        unknown = merge_unknown(
            target.unknown,
            make_unknown("packed_member_unknown_mapping", [pm_parent]))
        return QueryOutcome(packed_unknown_nodes(graph, signal_id), unknown)
    conn_unknown = connection_unknown(graph, signal_id)
    if conn_unknown is not None:
        return QueryOutcome((), conn_unknown)
    return None
