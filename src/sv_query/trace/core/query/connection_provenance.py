"""P215.4e shared query/claim connection predicate (M3).

Every consumer (traversal, claims, stats, consistency, profile, CLI, session)
must consult this module before membership/edge/reachability/counting.  There
is exactly one implementation of the connection-unknown decision.

A fresh graph with a single exact record (or an explicit unconnected record) is
exact.  Missing / unresolved / unsupported / unknown-direction /
dynamic-select / duplicate-conflict provenance is explicit
``port_connection_unresolved``.  A legacy snapshot without the connection
marker is ``legacy_snapshot_exactness_layout``.
"""

from __future__ import annotations

from typing import Any

from .query_provenance import QueryUnknown, make_unknown


def _table(graph: Any):
    return getattr(graph, "connection_records", None)


def _node(graph: Any, node_id: str | None):
    if not node_id:
        return None
    getter = getattr(graph, "get_node", None)
    return getter(node_id) if callable(getter) else None


def _endpoint_node_id(endpoint: dict | None) -> str | None:
    if not endpoint:
        return None
    return endpoint.get("id") or endpoint.get("signal_id")


def _edge_record_ids(graph: Any, node_id: str) -> list[str]:
    out: list[str] = []
    node_data = getattr(graph, "_edge_data", {}) or {}
    for (src, dst), edges in node_data.items():
        if src != node_id and dst != node_id:
            continue
        for edge in edges:
            rid = (getattr(edge, "extra", None) or {}).get("connection_record_id")
            if rid and rid not in out:
                out.append(rid)
    return out


def records_for_target(graph: Any, target_id: str) -> list:
    table = _table(graph)
    if table is None or not target_id:
        return []
    records = list(table.for_port_node(target_id))
    if records:
        return records
    for rid in _edge_record_ids(graph, target_id):
        record = table.get(rid)
        if record is not None:
            records.append(record)
    return records


def _port_ancestor(graph: Any, node: Any):
    """First port / port-derived ancestor (including the node itself)."""
    current = node
    while current is not None:
        extra = getattr(current, "extra", None) or {}
        if getattr(current, "is_port", False) or extra.get("port_derived"):
            return current
        parent = getattr(current, "parent", None)
        current = _node(graph, parent) if parent else None
    return None


def _missing_record_scope(graph: Any, target_id: str) -> bool:
    """True for instance-port / port-derived / descendant nodes."""
    node = _node(graph, target_id)
    if node is None:
        return _descendant_of_instance_port(graph, target_id)
    port = _port_ancestor(graph, node)
    if port is None:
        return False
    return _is_instance_port(graph, port.id)


def _descendant_of_instance_port(graph: Any, target_id: str) -> bool:
    for node_id, node in graph._node_data.items():
        if not getattr(node, "is_port", False) or not _is_instance_port(graph, node_id):
            continue
        dot_prefix = node_id + "."
        bracket_prefix = node_id + "["
        if (target_id[:len(dot_prefix)] == dot_prefix
                or target_id[:len(bracket_prefix)] == bracket_prefix):
            return True
    return False


def _is_instance_port(graph: Any, node_id: str) -> bool:
    node = _node(graph, node_id)
    if node is None or not getattr(node, "is_port", False):
        return False
    # Top-level boundary ports and module-definition ports have no instance
    # connection record by construction: their id has <= 2 segments
    # (``top.p`` / ``sub.p``); an instance port id has the instance path.
    return sum(1 for char in node_id if char == ".") >= 2


def _is_port_like(node: Any) -> bool:
    extra = getattr(node, "extra", None) or {}
    return bool(getattr(node, "is_port", False) or extra.get("port_derived"))


def _has_port_ancestor(graph: Any, node: Any) -> bool:
    parent = getattr(node, "parent", None)
    while parent:
        parent_node = _node(graph, parent)
        if parent_node is None:
            return False
        if _is_port_like(parent_node):
            return True
        parent = getattr(parent_node, "parent", None)
    return False


def _legacy_shape(graph: Any, target_id: str) -> bool:
    node = _node(graph, target_id)
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    if _is_port_like(node) or extra.get("kind_origin") == "edge_placeholder":
        return True
    if _has_port_ancestor(graph, node):
        return True
    return bool(_edge_record_ids(graph, target_id))


def _record_unknown(record, target_id: str, node: Any) -> QueryUnknown | None:
    deps = [record.port_node_id] + list(record.dependencies)
    if record.whole_status == "exact" and record.bit_map_status == "exact":
        return None
    if record.whole_status == "exact" and record.is_unconnected:
        return None
    parent_id = _endpoint_node_id(record.parent_endpoint)
    is_whole_target = (target_id == record.port_node_id
                       or (parent_id is not None and target_id == parent_id))
    is_child = not is_whole_target
    if record.whole_status == "exact" and record.bit_map_status == "unknown_width_mismatch":
        # Whole relation is an exact coarse bus fact; only bit targets are
        # unresolved.
        if not is_child:
            return None
    return make_unknown("port_connection_unresolved", deps)


def connection_unknown(graph: Any, target_id: str | None) -> QueryUnknown | None:
    """Shared target-level connection unknown (None == exact)."""
    if not target_id:
        return None
    if _structural_driver_authority(graph, target_id):
        return None
    if getattr(graph, "legacy_connection_provenance", False):
        if _legacy_shape(graph, target_id):
            return make_unknown("legacy_snapshot_exactness_layout", [target_id])
        return None
    table = _table(graph)
    records = records_for_target(graph, target_id)
    if not records and table is not None:
        records = _descendant_record_fallback(table, target_id)
    if not records:
        if _missing_record_scope(graph, target_id):
            return make_unknown("port_connection_unresolved", [target_id])
        return None
    conflict = _conflict_unknown(table, records)
    if conflict is not None:
        return conflict
    node = _node(graph, target_id)
    return _merge_record_unknowns(records, target_id, node)






def _structural_driver_authority(graph, target_id: str) -> bool:
    if target_id in getattr(graph, "_port_ternary_targets", set()):
        return True
    return _has_interface_bridge(graph, target_id)

def _has_interface_bridge(graph, target_id: str) -> bool:
    if target_id not in graph.nodes():
        return False
    for src in graph.predecessors(target_id):
        for edge in graph.get_edges(src, target_id):
            if (edge.extra or {}).get("interface_member_bridge"):
                return True
    return False

def _descendant_record_fallback(table: Any, target_id: str) -> list:
    """A missing bit/range descendant still belongs to its port's record."""
    for record in table.records():
        bracket_prefix = record.port_node_id + "["
        dot_prefix = record.port_node_id + "."
        if (target_id[:len(bracket_prefix)] == bracket_prefix
                or target_id[:len(dot_prefix)] == dot_prefix):
            return [record]
    return []


def _conflict_unknown(table: Any, records: list) -> QueryUnknown | None:
    by_key: dict[tuple[str, str], list] = {}
    for record in records:
        by_key.setdefault((record.instance_path, record.port_name), []).append(record)
    for (instance_path, port_name), group in by_key.items():
        if len(group) > 1 and table is not None and table.is_conflict(instance_path, port_name):
            deps = [group[0].port_node_id] + list(
                table.conflict_ids(instance_path, port_name))
            return make_unknown("port_connection_unresolved", deps)
    return None


def _merge_record_unknowns(records: list, target_id: str, node: Any) -> QueryUnknown | None:
    """Any exact record makes the target exact; otherwise merge unknowns."""
    from .query_provenance import merge_unknown
    merged = None
    for record in records:
        unknown = _record_unknown(record, target_id, node)
        if unknown is None:
            return None
        merged = merge_unknown(merged, unknown)
    return merged


def records_on_edge(graph: Any, a: str, b: str) -> list:
    """Connection records carried by the exact edge between two endpoints."""
    table = _table(graph)
    if table is None:
        return []
    records = []
    for pair in ((a, b), (b, a)):
        for edge in (getattr(graph, "_edge_data", {}) or {}).get(pair, ()):
            rid = (getattr(edge, "extra", None) or {}).get("connection_record_id")
            record = table.get(rid) if rid else None
            if record is not None and record not in records:
                records.append(record)
    return records


def connection_claim_unknown(graph: Any, targets: list[str]) -> QueryUnknown | None:
    """Merge connection unknown across deciding claim endpoints.

    For a direct claim between two endpoints, only the records carried by that
    exact edge decide the claim (shared interface-instance parents may also be
    referenced by an unrelated link record, which must not contaminate it).
    """
    from .query_provenance import merge_unknown
    merged = None
    handled: set[str] = set()
    cleaned = [t for t in targets if t]
    for left, right in zip(cleaned, cleaned[1:], strict=False):
        edge_records = records_on_edge(graph, left, right)
        if not edge_records:
            continue
        node = _node(graph, left)
        for record in edge_records:
            merged = merge_unknown(merged, _record_unknown(record, left, node))
        handled.update((left, right))
    for target in cleaned:
        if target in handled:
            continue
        merged = merge_unknown(merged, connection_unknown(graph, target))
    return merged


def connection_stats_unknown(graph: Any, target_id: str | None) -> QueryUnknown | None:
    return connection_unknown(graph, target_id)


def _endpoint_signal_parent(graph: Any, signal_id: str | None) -> str | None:
    """Whole-node id for one segment endpoint (bit/range child -> parent)."""
    if not signal_id:
        return None
    node = _node(graph, signal_id)
    parent = getattr(node, "parent", None) if node is not None else None
    return parent or signal_id


def _bit_child_facts(graph: Any, target_id: str) -> list[str]:
    """Exact source facts for a whole target whose bits carry connection edges."""
    facts: list[str] = []
    table = _table(graph)
    if table is None:
        return facts
    node_data = getattr(graph, "_edge_data", {}) or {}
    for (src, dst), edges in node_data.items():
        dst_node = _node(graph, dst)
        if dst_node is None or getattr(dst_node, "parent", None) != target_id:
            continue
        fact = _first_backed_source_fact(graph, table, src, edges)
        if fact and fact not in facts:
            facts.append(fact)
    return facts


def _first_backed_source_fact(graph: Any, table: Any, src: str, edges) -> str | None:
    for edge in edges:
        rid = (getattr(edge, "extra", None) or {}).get("connection_record_id")
        if not rid or table.get(rid) is None:
            continue
        src_node = _node(graph, src)
        return getattr(src_node, "parent", None) or src if src_node is not None else src
    return None


_ENDPOINT_FACT_KEY = {"signal": "id", "range": "signal_id",
                      "repeat": "signal_id", "literal": "text"}


def _parent_source_facts(graph: Any, record) -> list[str]:
    endpoint = record.parent_endpoint or {}
    key = _ENDPOINT_FACT_KEY.get(endpoint.get("kind"))
    if key is not None:
        return [endpoint[key]]
    return _segment_source_facts(graph, record)


def _segment_source_facts(graph: Any, record) -> list[str]:
    facts: list[str] = []
    for seg in record.segments:
        src = seg.get("src_end") or {}
        if src.get("kind") != "bit":
            continue
        base = _endpoint_signal_parent(graph, src.get("signal_id"))
        if base and base not in facts:
            facts.append(base)
    return facts


def connection_facts(graph: Any, target_id: str | None) -> list[str]:
    """Distinct exact source node ids for a port/connection-target node.

    Ordinary signals and unresolved targets return an empty list (unresolved is
    gated by :func:`connection_stats_unknown` first).
    """
    if not target_id:
        return []
    records = records_for_target(graph, target_id)
    if not records:
        return _bit_child_facts(graph, target_id)
    node = _node(graph, target_id)
    facts: list[str] = []
    for record in records:
        for fact in _record_facts(graph, record, target_id, node):
            if fact not in facts:
                facts.append(fact)
    return facts


def _record_facts(graph: Any, record, target_id: str, node: Any) -> list[str]:
    whole_exact = record.whole_status == "exact"
    exact_map = (record.bit_map_status == "exact"
                 or record.bit_map_status == "unknown_width_mismatch")
    if not (whole_exact and exact_map):
        return []
    if record.is_unconnected:
        return []
    if _on_port_side(record, target_id, node):
        return _port_side_facts(graph, record)
    return _parent_side_facts(record)


def _on_port_side(record, target_id: str, node: Any) -> bool:
    port_id = record.port_node_id
    if target_id == port_id:
        return True
    return node is not None and getattr(node, "parent", None) == port_id


def _port_side_facts(graph: Any, record) -> list[str]:
    role = record.role
    if role == "parent_to_port" or role == "bidirectional":
        return _parent_source_facts(graph, record)
    return []


def _parent_side_facts(record) -> list[str]:
    role = record.role
    if role == "port_to_parent" or role == "bidirectional":
        return [record.port_node_id]
    return []

def is_top_boundary_connection_target(graph: Any, signal_id: str) -> bool:
    """True for a top-level boundary port carrying connection records.

    Structural identity: the target is a port node that a record references as
    a boundary endpoint but whose own ``port_node_id`` is a different (instance)
    node.  An instance port target has ``record.port_node_id == signal_id``.
    """
    node = _node(graph, signal_id)
    if node is None or not getattr(node, "is_port", False):
        return False
    records = records_for_target(graph, signal_id)
    if not records:
        return False
    return any(record.port_node_id != signal_id for record in records)
