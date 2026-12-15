"""Provenance marker for materialized constant ternary branches.

A constant ternary arm contributes a DRIVER edge with its arm condition.
When that edge targets a packed slice, the legacy bit expander materializes
the arm into per-bit literal edges.  Those per-bit edges all represent one
conditional assignment, so driver statistics must group them by assignment
identity rather than counting each arm literal as an independent source.

The marker lives on the extracted conditional arm edge and is copied to its
materialized bit children.  It is deliberately separate from the class-3
``typed_parent`` contract: these drivers are conditional, not class-3
unconditional literal/replication targets.
"""
from __future__ import annotations

_MARKER = "conditional_branch"


def mark_conditional_branch(edge) -> None:
    """Mark an extracted conditional-arm edge as one assignment branch."""
    extra = getattr(edge, "extra", None)
    if extra is None:
        edge.extra = {}
        extra = edge.extra
    extra[_MARKER] = True


def is_conditional_branch(edge) -> bool:
    return bool((getattr(edge, "extra", None) or {}).get(_MARKER))


def destination_is_selected(destination) -> bool:
    """True for a semantic bit/slice destination (not a whole signal target).

    Branch multiplicity accounting is only needed when conditional arms have
    been projected onto one packed bit.  Whole-signal ternary edges keep their
    existing graph shape and source-id accounting.
    """
    from ..ast_utils import kind_matches
    return kind_matches(destination, "RangeSelect", "ElementSelect")
