"""M3/Q3 whole-target driver-fact projection (P215.4d)."""
from __future__ import annotations

from ..graph.models import EdgeKind


def direct_driver_nodes(graph, signal_id):
    """Exact direct DRIVER sources with a complete contract (T6 retention)."""
    from ..semantic.driver_contract import get_resolved_driver
    out = []
    for src in graph.predecessors(signal_id):
        for edge in graph.get_edges(src, signal_id):
            if edge.kind != EdgeKind.DRIVER:
                continue
            driver = get_resolved_driver(edge)
            node = graph.get_node(src)
            if driver is not None and not driver.unsupported and node is not None:
                out.append(node)
    return out


def finalize_fanin_result(graph, target_id, result, append_control=None):
    """M3 post-projection: control drivers, base-child dedup, override projection."""
    if append_control is not None:
        append_control()
    ids = {n.id for n in result}
    kept = [n for n in result if not _concat_child_covered(graph, n, ids)]
    return project_whole_target_overrides(graph, target_id, kept)


def _concat_child_covered(graph, driver, ids) -> bool:
    node = graph.get_node(driver.id)
    parent = getattr(node, "parent", None) if node is not None else None
    if not parent or parent not in ids:
        return False
    for dst in graph.successors(driver.id):
        for edge in graph.get_edges(driver.id, dst):
            if (edge.kind == EdgeKind.DRIVER
                    and (edge.extra or {}).get("concat_materialized")):
                return True
    return False


def packed_unknown_nodes(graph, signal_id):
    """T6: exact direct facts retained under an additional parent unknown."""
    return tuple(direct_driver_nodes(graph, signal_id))


def project_whole_target_overrides(graph, target_id, result):
    """Whole target = base source(s) + explicit bit/slice override facts."""
    target = graph.get_node(target_id)
    if target is None:
        return result
    width = getattr(target, "width", None)
    extra = target.extra or {}
    if (not isinstance(width, (tuple, list))
            or abs(int(width[0]) - int(width[1])) + 1 <= 1
            or extra.get("packed_member") or extra.get("array_element")):
        return result
    base_ids = {n.id for n in result}
    kept = [n for n in result if getattr(n, "parent", None) not in base_ids]
    seen = {n.id for n in kept}
    prefix = target_id + "["
    for node_id in list(graph.nodes()):
        if node_id == target_id or node_id[:len(prefix)] != prefix:
            continue
        node = graph.get_node(node_id)
        if node is None or getattr(node, "parent", None) != target_id:
            continue
        for src in graph.predecessors(node_id):
            for edge in graph.get_edges(src, node_id):
                if edge.kind != EdgeKind.DRIVER:
                    continue
                if (edge.extra or {}).get("typed_applicability_parent"):
                    continue
                src_node = graph.get_node(src)
                if src_node is not None and src not in seen:
                    kept.append(src_node)
                    seen.add(src)
    return kept
