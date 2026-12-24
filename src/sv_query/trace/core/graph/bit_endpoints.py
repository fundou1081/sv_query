"""Shared typed-bit endpoint expansion (P217 I01).

BIT_SELECT is a *structural* edge (child -> parent).  Expanding a bus endpoint
into its bit members is endpoint normalization, never a data-path segment
(P158.1).  Both ``DataFlowGraph`` and the directed ``PathResolver`` must use
this one helper so the two surfaces cannot drift (AGENTS rule 16).

The expansion walks real ``BIT_SELECT`` edges in the graph; it never parses an
id/name string (AGENTS rule 11).
"""
from __future__ import annotations

from .models import EdgeKind


def bit_select_expand(graph, signal: str) -> list[str]:
    """Return the BIT_SELECT member nodes of ``signal`` (child predecessors)."""
    if signal not in graph.nodes():
        return []
    members: list[str] = []
    for pred in graph.predecessors(signal):
        edges = graph.get_edges(pred, signal)
        if any(edge.kind is EdgeKind.BIT_SELECT for edge in edges):
            members.append(pred)
    return members
