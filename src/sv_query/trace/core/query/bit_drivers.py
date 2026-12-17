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
from ..graph.endpoints import BitRef, RangeRef
from ..graph.models import EdgeKind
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
        # P215.3.2f: a typed bit child for this exact parent assignment already
        # represents the coarse bus edge at this bit; counting both would
        # double the driver stats (C-243 / I7).
        if has_typed_child_from(graph, node_id, edge, parent=parent):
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
    """True when a direct driver edge has typed bit children at this bit.

    P215.3.2f: this now covers every typed producer edge (class 1-4), not just
    literal/repeat.  The coarse edge stays in the candidate union (stats still
    counts it), but traversal must not report both the parent source and the
    exact typed bit child as separate provenance nodes.
    """
    node = graph.get_node(node_id)
    return has_typed_child_from(
        graph, node_id, edge, parent=getattr(node, "parent", None))
