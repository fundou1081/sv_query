"""Shared per-bit driver candidate resolution (R-13).

A packed bit can be driven through several physical graph shapes:

* direct DRIVER edges into the bit node (including synthesized class-3
  typed children),
* a DRIVER edge into the parent bus (whole-bus assignment), and
* DRIVER edges into an overlapping sibling slice node.

Traversal, driver statistics and claim verification must see the same union.
This module owns that union and the decisions that prevent a coarse slice
edge from being counted twice (either it was materialized at bit level by the
legacy expansion, or a class-3 typed child already represents it).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..graph.conditional_branch import is_conditional_branch
from ..graph.endpoints import BitRef, LiteralRef, RangeRef, RepeatRef
from ..graph.models import EdgeKind, NodeKind
from .constant_fold import (
    edge_condition_truth,
    is_scalar_whole_bit,
)
from .expr_bit_mapping import ExprBitMapper, has_typed_child_from


@dataclass(frozen=True)
class BitDriverCandidate:
    """One DRIVER edge relevant to a queried packed bit."""

    src: str
    dst: str
    edge: object
    owner: str  # "bit" | "parent" | "slice"
    slice_id: str | None = None


def _driver_edges(graph, dst: str):
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                yield src, edge


def _edge_selected_range(edge):
    endpoint = getattr(edge, "dst_end", None)
    if isinstance(endpoint, BitRef):
        return endpoint.index, endpoint.index
    if isinstance(endpoint, RangeRef):
        lo, hi = sorted((endpoint.msb, endpoint.lsb))
        return lo, hi
    return None


def _covers_bit(graph, slice_id: str, node, bit: int) -> bool:
    if node is None or (getattr(node, "extra", None) or {}).get("array_element"):
        return False
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if start is not None and end is not None:
        lo, hi = sorted((int(start), int(end)))
        return lo <= bit <= hi
    ranges = [selected for _, edge in _driver_edges(graph, slice_id)
              if (selected := _edge_selected_range(edge)) is not None]
    if not ranges:
        # Coverage is unknown.  A slice whose layout cannot be established
        # must not contribute to a bit query: keeping it would fabricate
        # sibling drivers and false conflicts/verified claims.
        return False
    return any(lo <= bit <= hi for lo, hi in ranges)


def _location(edge):
    loc = getattr(edge, "source_location", None)
    if loc is None:
        return None
    if isinstance(loc, dict):
        return (loc.get("file"), loc.get("line_start"), loc.get("line_end"),
                loc.get("column"))
    return (getattr(loc, "file", None), getattr(loc, "line_start", None),
            getattr(loc, "line_end", None), getattr(loc, "column", None))


def assignment_identity(edge):
    """Stable identity of one assignment statement, or None when unknown."""
    location = _location(edge)
    assign_type = getattr(edge, "assign_type", "") or ""
    if location is not None:
        return ("location", location, assign_type)
    assignment_id = getattr(edge, "assignment_id", "") or ""
    if assignment_id:
        return ("assignment", assignment_id, assign_type)
    return None


def _branch_identity(edge):
    """Condition identity of one conditional-branch arm, else None."""
    if not is_conditional_branch(edge):
        return None
    chain = tuple(getattr(edge, "condition_chain", ()) or ())
    return (getattr(edge, "condition", "") or "", chain)


def _materialized_at_bit(graph, node_id: str, slice_edge, parent: str) -> bool:
    """A coarse slice driver is already materialized on this exact bit.

    Conditional-branch arms share one assignment identity but are distinct
    drivers.  A materialized arm suppresses only the same arm (same branch
    condition/path); it must not suppress a sibling arm of the same ternary.
    """
    if has_typed_child_from(graph, node_id, slice_edge, parent=parent):
        return True
    identity = assignment_identity(slice_edge)
    if identity is None:
        return False
    branch = _branch_identity(slice_edge)
    for _, edge in _driver_edges(graph, node_id):
        if edge is slice_edge or assignment_identity(edge) != identity:
            continue
        if branch is not None and _branch_identity(edge) != branch:
            continue
        return True
    return False


def _direct_candidates(graph, node_id: str):
    for src, edge in _driver_edges(graph, node_id):
        yield BitDriverCandidate(src, node_id, edge, "bit")


def _parent_candidates(graph, node_id: str, parent: str, bit: int):
    for src, edge in _driver_edges(graph, parent):
        if src in (node_id, parent):
            continue
        src_node = graph.get_node(src)
        dst_node = graph.get_node(parent)
        if ExprBitMapper.copy_source_covers_bit(
                edge, src_node, dst_node, bit) is False:
            continue
        yield BitDriverCandidate(src, parent, edge, "parent")


def _slice_driver_candidates(graph, node_id: str, slice_id: str,
                             parent: str):
    for src, edge in _driver_edges(graph, slice_id):
        if src in (slice_id, parent, node_id):
            continue
        if _materialized_at_bit(graph, node_id, edge, parent):
            continue
        yield BitDriverCandidate(src, slice_id, edge, "slice", slice_id)


def _overlapping_slice_candidates(graph, node_id: str, parent: str, bit: int):
    for slice_id in graph.predecessors(parent):
        if slice_id in (node_id, parent):
            continue
        select = graph.get_edge(slice_id, parent)
        if select is None or select.kind != EdgeKind.BIT_SELECT:
            continue
        slice_node = graph.get_node(slice_id)
        if not _covers_bit(graph, slice_id, slice_node, bit):
            continue
        yield from _slice_driver_candidates(graph, node_id, slice_id, parent)


def bit_driver_candidates(graph, node_id: str, bit: int | None):
    """Yield the complete per-bit driver candidate set.

    Direct bit drivers are always included.  For a bit node with a parent
    bus, whole-bus drivers and overlapping sibling-slice drivers are added
    when they can contribute to this bit.  A coarse slice assignment that was
    already materialized at bit level (legacy expansion or class-3 typed
    child) is not yielded a second time.
    """
    node = graph.get_node(node_id)
    if node is None:
        return
    yield from _direct_candidates(graph, node_id)
    if bit is None:
        return
    parent = getattr(node, "parent", None)
    if not parent or parent == node_id or parent not in graph.nodes():
        return
    yield from _parent_candidates(graph, node_id, parent, bit)
    yield from _overlapping_slice_candidates(graph, node_id, parent, bit)


def slice_assignment_key(candidate: BitDriverCandidate):
    """Identity for an unmaterialized overlapping slice assignment."""
    identity = assignment_identity(candidate.edge)
    if identity is None:
        return None
    return ("overlap", candidate.slice_id, identity)


def conditional_branch_key(candidate: BitDriverCandidate):
    """Group per-bit materializations of one conditional assignment.

    The bit expander may turn one conditional constant slice arm into many
    per-bit DRIVER edges.  They are alternative values of the same assignment,
    not independent drivers, so statistics count the assignment once.
    """
    if not is_conditional_branch(candidate.edge):
        return None
    identity = assignment_identity(candidate.edge)
    if identity is None:
        return None
    return ("conditional", identity)


def direct_driver_candidates(graph, node_id: str):
    """All direct DRIVER edges into one node.

    Traversal and statistics consume this single enumeration so a (src, dst)
    pair with several DRIVER edges is never reduced to one arbitrarily picked
    edge by a local caller.
    """
    yield from _direct_candidates(graph, node_id)


def direct_edge_superseded(graph, node_id: str, edge) -> bool:
    """True when a coarse literal/repeat direct edge has typed bit children.

    The coarse edge remains part of the driver-candidate union (stats still
    counts it), but traversal must not report both its source and the exact
    typed bit child as separate provenance nodes.
    """
    if not isinstance(getattr(edge, "src_end", None), (LiteralRef, RepeatRef)):
        return False
    node = graph.get_node(node_id)
    return has_typed_child_from(
        graph, node_id, edge, parent=getattr(node, "parent", None))


@dataclass(frozen=True)
class BitDriverFact:
    """Canonical per-bit/scalar-whole driver fact (P224 Authority B)."""

    driver_id: str
    node: object
    edge: object
    condition: str
    condition_chain: tuple
    assignment_identity: object
    branch_identity: object
    distance: int = 1
    origin: str = "bit"


def edge_condition_text(edge) -> str:
    """Single condition text authority for an edge (chain-aware)."""
    chain = getattr(edge, "condition_chain", None) or []
    parts = [str(c).strip() for c in chain if c and str(c).strip()]
    if len(parts) > 1:
        return " && ".join(parts)
    text = (getattr(edge, "condition", "") or "").strip()
    if text:
        return text
    if parts:
        return parts[0]
    return (getattr(edge, "effective_condition", "") or "").strip()


def _fact_condition(edge):
    """Condition text normalized by constant fold: False -> None (skip)."""
    truth = edge_condition_truth(edge)
    if truth is False:
        return None
    if truth is True:
        return ""
    return edge_condition_text(edge)


def _projected_ids(graph, edge, dst, bit):
    """Canonical driver ids for an edge mapped at ``bit`` (constants kept)."""
    from .expr_bit_mapping import _GraphBitMapper
    mapper = _GraphBitMapper(graph)
    src_node = graph.get_node(edge.src)
    if (src_node is not None and _exact_bit_source_node(src_node)
            and (mapper._plain_source_edge(edge)
                 or src_node.kind == NodeKind.CONST)):
        return [edge.src]
    if bit is None:
        return [edge.src]
    mapped, _kind = mapper._expr_source_bits_outcome(edge, dst, bit)
    return list(mapped or ())


def _exact_bit_source_node(node) -> bool:
    if node is None:
        return False
    if node.kind == NodeKind.CONST:
        return True
    return (getattr(node, "parent", None) is not None
            and getattr(node, "parent_bit_start", None) is not None
            and getattr(node, "parent_bit_start", None)
            == getattr(node, "parent_bit_end", None))


def _make_fact(graph, driver_id, edge, origin):
    cond = _fact_condition(edge)
    if cond is None:
        return None
    node = None
    if graph.get_node(driver_id) is not None:
        node = graph.get_node(driver_id)
    else:
        from .constant_fold import constant_node, is_constant_id
        if is_constant_id(driver_id):
            node = constant_node(graph, driver_id)
    return BitDriverFact(
        driver_id=driver_id, node=node, edge=edge, condition=cond,
        condition_chain=tuple(getattr(edge, "condition_chain", ()) or ()),
        assignment_identity=assignment_identity(edge),
        branch_identity=_branch_identity(edge), distance=1, origin=origin)


def _bit_facts_for_node(graph, node_id, bit, origin_default):
    node = graph.get_node(node_id)
    if node is None:
        return []
    facts = []
    seen = set()
    for candidate in bit_driver_candidates(graph, node_id, bit):
        if candidate.src in (node_id, node, getattr(node, "parent", None)):
            continue
        if candidate.owner == "bit":
            ids = _projected_ids(graph, candidate.edge, node_id, bit)
            origin = "bit"
        elif candidate.owner == "slice":
            ids = [candidate.src]
            origin = "slice"
        else:
            ids = _projected_ids(graph, candidate.edge, candidate.dst, bit)
            origin = "parent"
        for cid in ids:
            if cid in (node_id, node, getattr(node, "parent", None)):
                continue
            key = (cid, id(candidate.edge))
            if key in seen:
                continue
            seen.add(key)
            fact = _make_fact(graph, cid, candidate.edge, origin)
            if fact is not None:
                facts.append(fact)
    return facts


def _append_new_fact(facts, graph, seen, driver_id, edge, origin):
    key = (driver_id, id(edge))
    if key in seen:
        return
    seen.add(key)
    fact = _make_fact(graph, driver_id, edge, origin)
    if fact is not None:
        facts.append(fact)


def _scalar_child_ok(graph, child, node_id) -> bool:
    cnode = graph.get_node(child)
    if cnode is None or getattr(cnode, "parent", None) != node_id:
        return False
    if getattr(cnode, "parent_bit_start", None) is not None:
        return True
    select = graph.get_edge(child, node_id)
    return select is not None and select.kind == EdgeKind.BIT_SELECT


def _scalar_whole_facts(graph, node_id):
    """Materialized bit-child DRIVER facts for a scalar-whole target."""
    facts = []
    seen = set()
    for child in graph.predecessors(node_id):
        if not _scalar_child_ok(graph, child, node_id):
            continue
        for candidate in direct_driver_candidates(graph, child):
            if candidate.src in (node_id, child):
                continue
            _append_new_fact(facts, graph, seen, candidate.src,
                             candidate.edge, "parent")
    return facts


def _resolve_bit_idx(graph, node, node_id, bit):
    if bit is not None:
        return bit
    from .query_provenance import semantic_bit_index
    idx = semantic_bit_index(graph, node_id)
    if idx is not None:
        return idx
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if start is not None and end is not None and start == end:
        return int(start)
    return None


def bit_driver_facts(graph, node_id: str, bit: int | None = None):
    """Canonical per-bit / scalar-whole driver facts (P224 Authority B).

    Covers explicit bit targets (direct/parent/slice candidates), scalar whole
    1-bit targets (materialized bit children / BIT_SELECT expansion), and
    constant-projected fill facts.  Whole-bus targets yield ``[]`` (their
    condition paths are direct graph edges, unchanged).
    """
    if graph is None or node_id not in graph.nodes():
        return []
    node = graph.get_node(node_id)
    if node is None:
        return []
    if is_scalar_whole_bit(graph, node_id):
        return _scalar_whole_facts(graph, node_id)
    idx = _resolve_bit_idx(graph, node, node_id, bit)
    if idx is None and not getattr(node, "parent", None):
        return []
    return _bit_facts_for_node(graph, node_id, idx, "bit")


def _virtual_expandable(graph, driver_id, expanded) -> bool:
    if driver_id in expanded or driver_id not in graph.nodes():
        return False
    tnode = graph.get_node(driver_id)
    return (is_scalar_whole_bit(graph, driver_id)
            or getattr(tnode, "parent_bit_start", None) is not None
            or getattr(tnode, "parent", None) is not None)


def _virtual_adjacency(graph, root):
    adjacency = {}
    pending = [root]
    expanded = set()
    while pending:
        target = pending.pop(0)
        if target in expanded:
            continue
        expanded.add(target)
        if len(expanded) > 512:
            break
        for fact in bit_driver_facts(graph, target):
            did = fact.driver_id
            if not did or did == target:
                continue
            adjacency.setdefault(did, []).append((target, fact.condition))
            if _virtual_expandable(graph, did, expanded):
                pending.append(did)
    return adjacency


def _dfs_virtual_paths(adjacency, node_id, root, max_depth):
    paths = []
    visited = {node_id}

    def dfs(cur, edges, depth):
        if len(paths) >= 8 or depth > max_depth:
            return
        if cur == root:
            paths.append(list(edges))
            return
        for nxt, cond in adjacency.get(cur, ()):
            if nxt in visited:
                continue
            visited.add(nxt)
            edges.append(cond)
            dfs(nxt, edges, depth + 1)
            edges.pop()
            visited.remove(nxt)

    dfs(node_id, [], 0)
    return paths


def bit_virtual_condition_paths(graph, node_id: str, root: str,
                                max_depth: int = 64):
    """Composed condition paths for bit/scalar-whole driver items.

    Builds the virtual bit-edge adjacency from Authority B facts (driver ->
    target) over the cluster reachable from ``root`` and returns paths from
    ``node_id`` to ``root`` as condition-text lists (node -> root order).
    """
    if graph is None or node_id == root or node_id not in graph.nodes():
        return []
    adjacency = _virtual_adjacency(graph, root)
    return _dfs_virtual_paths(adjacency, node_id, root, max_depth)
