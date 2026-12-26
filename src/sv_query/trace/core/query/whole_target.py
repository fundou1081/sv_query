"""M3/Q3 whole-target driver-fact projection (P215.4d)."""
from __future__ import annotations

from ..graph.endpoints import BitRef, RangeRef
from ..graph.models import EdgeKind
from .bit_drivers import assignment_identity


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


def _typed_parent_source_facts(graph, target_id, nodes):
    """M3: a bit CONNECTION into the target is represented by its whole bus.

    Structural identity only: the connection lands on a declared bit child
    whose parent bus is itself driven by a whole DRIVER edge.  That parent is
    the canonical whole-bus source fact for the bit connection; the queried
    target's own parent is never injected.
    """
    target_node = graph.get_node(target_id)
    target_parent = getattr(target_node, "parent", None)
    out = []
    seen = {n.id for n in nodes}
    for src in graph.predecessors(target_id):
        src_node = graph.get_node(src)
        parent = getattr(src_node, "parent", None) if src_node is not None else None
        if not parent or parent == target_id or parent == target_parent:
            continue
        if not any(edge.kind == EdgeKind.CONNECTION
                   for edge in graph.get_edges(src, target_id)):
            continue
        if parent in seen:
            continue
        if not _scalar_bus_with_driver(graph, parent):
            continue
        out.append(graph.get_node(parent))
        seen.add(parent)
    return out




def _scalar_bus_with_driver(graph, parent: str) -> bool:
    pnode = graph.get_node(parent)
    width = getattr(pnode, "width", None) if pnode is not None else None
    if not (isinstance(width, (tuple, list)) and len(width) >= 2
            and int(width[0]) == int(width[1])):
        return False
    return any(edge.kind == EdgeKind.DRIVER
               for ps in graph.predecessors(parent)
               for edge in graph.get_edges(ps, parent))

def finalize_fanin_result(graph, target_id, result, append_control=None):
    """M3 post-projection: control drivers, base-child dedup, override projection."""
    if append_control is not None:
        append_control()
    result = list(result) + _typed_parent_source_facts(graph, target_id, result)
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


def _is_whole_override_target(target) -> bool:
    if target is None:
        return False
    width = getattr(target, "width", None)
    extra = target.extra or {}
    return (isinstance(width, (tuple, list))
            and abs(int(width[0]) - int(width[1])) + 1 > 1
            and not extra.get("packed_member") and not extra.get("array_element"))


def _drop_base_children(result):
    base_ids = {n.id for n in result}
    return [n for n in result if getattr(n, "parent", None) not in base_ids]


def _override_source_nodes(graph, target_id):
    prefix = target_id + "["
    for node_id in list(graph.nodes()):
        if node_id == target_id or node_id[:len(prefix)] != prefix:
            continue
        node = graph.get_node(node_id)
        if node is None or getattr(node, "parent", None) != target_id:
            continue
        for src in graph.predecessors(node_id):
            if _is_override_edge(graph, src, node_id):
                src_node = graph.get_node(src)
                if src_node is not None:
                    yield src_node


def _is_override_edge(graph, src, dst) -> bool:
    for edge in graph.get_edges(src, dst):
        if edge.kind != EdgeKind.DRIVER:
            continue
        if not (edge.extra or {}).get("typed_applicability_parent"):
            return True
    return False


def _override_edges_into(graph, src, dst):
    src_node = graph.get_node(src)
    if src_node is None:
        return
    for edge in graph.get_edges(src, dst):
        if (edge.kind == EdgeKind.DRIVER
                and not (edge.extra or {}).get("typed_applicability_parent")):
            yield src_node, edge, dst


def _target_bit_children(graph, target_id):
    prefix = target_id + "["
    for node_id in list(graph.nodes()):
        if node_id == target_id or node_id[:len(prefix)] != prefix:
            continue
        node = graph.get_node(node_id)
        if node is not None and getattr(node, "parent", None) == target_id:
            yield node_id


def _override_source_edges(graph, target_id):
    for node_id in _target_bit_children(graph, target_id):
        for src in graph.predecessors(node_id):
            if _is_override_edge(graph, src, node_id):
                yield from _override_edges_into(graph, src, node_id)


def _override_fact_nodes(graph, node_id, edge, src_node):
    """Projected override sources (constant-fold aware) for one bit child."""
    try:
        from .bit_drivers import bit_driver_facts
        facts = [f for f in bit_driver_facts(graph, node_id)
                 if getattr(f, "edge", None) is edge
                 and getattr(f, "node", None) is not None]
    except Exception:
        facts = []
    if facts:
        out = []
        seen = set()
        for fact in facts:
            if fact.node.id not in seen:
                seen.add(fact.node.id)
                out.append(fact.node)
        return out
    return [src_node]


def _source_physical_bit(src_node, edge):
    start = getattr(src_node, "parent_bit_start", None)
    if start is not None:
        return int(start)
    src_end = getattr(edge, "src_end", None)
    if isinstance(src_end, BitRef):
        return int(src_end.index)
    if isinstance(src_end, RangeRef):
        return min(int(src_end.msb), int(src_end.lsb))
    return None


def _coarse_segment_covers(graph, target_id, coarse, parent, src_bit,
                           identity) -> bool:
    if coarse.id == parent:
        return False
    if getattr(coarse, "parent", None) != parent:
        return False
    pbs = getattr(coarse, "parent_bit_start", None)
    pbe = getattr(coarse, "parent_bit_end", None)
    if pbs is None or pbe is None:
        return False
    lo, hi = sorted((int(pbs), int(pbe)))
    if not lo <= src_bit <= hi:
        return False
    return any(cedge.kind == EdgeKind.DRIVER
               and assignment_identity(cedge) == identity
               for cedge in graph.get_edges(coarse.id, target_id))


def _concat_materialized_covered(graph, target_id, src_node, edge, kept):
    """A concat-materialized bit child covered by a coarse concat segment."""
    if not (edge.extra or {}).get("concat_materialized"):
        return False
    identity = assignment_identity(edge)
    src_bit = _source_physical_bit(src_node, edge)
    parent = getattr(src_node, "parent", None)
    if identity is None or src_bit is None or not parent:
        return False
    return any(_coarse_segment_covers(
        graph, target_id, coarse, parent, src_bit, identity) for coarse in kept)


def project_whole_target_overrides(graph, target_id, result):
    """Whole target = base source(s) + explicit bit/slice override facts."""
    target = graph.get_node(target_id)
    if not _is_whole_override_target(target):
        return result
    kept = _drop_base_children(result)
    seen = {n.id for n in kept}
    for src_node, edge, node_id in _override_source_edges(graph, target_id):
        if _concat_materialized_covered(graph, target_id, src_node, edge, kept):
            continue
        for mapped_node in _override_fact_nodes(
                graph, node_id, edge, src_node):
            if mapped_node.id not in seen:
                kept.append(mapped_node)
                seen.add(mapped_node.id)
    return kept

