"""Temporary P215.3.2d class-3 typed-child provenance.

Only class-3 continuous literal/replication bit edges carry this marker.
P215.4 typed-first query must consume typed provenance instead of this
transitional identity.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .models import TraceEdge

_IDENTITY_KEYS = (
    "typed_parent",
    "typed_parent_dst",
    "typed_parent_assign_type",
    "typed_parent_condition",
    "typed_parent_condition_chain",
    "typed_parent_source_location",
)


def typed_parent_identity(edge: TraceEdge) -> dict[str, Any]:
    """Identity of one coarse parent edge, stable through cache/snapshot."""
    location = (edge.source_location.to_dict()
                if edge.source_location is not None else None)
    return {
        "typed_parent": edge.src,
        "typed_parent_dst": edge.dst,
        "typed_parent_assign_type": edge.assign_type,
        "typed_parent_condition": edge.condition,
        "typed_parent_condition_chain": list(edge.condition_chain),
        "typed_parent_source_location": location,
    }


def has_typed_parent_marker(edge) -> bool:
    return (getattr(edge, "extra", None) or {}).get("typed_parent") is not None


def typed_parent_identities(extra: dict[str, Any] | None) -> tuple[dict[str, Any], ...]:
    """Primary parent plus any class-3 parent identities coalesced into child."""
    if not extra or extra.get("typed_parent") is None:
        return ()
    primary = {key: extra.get(key) for key in _IDENTITY_KEYS}
    result = [primary]
    for item in extra.get("typed_parent_extra") or ():
        if isinstance(item, dict):
            result.append({key: item.get(key) for key in _IDENTITY_KEYS})
    return tuple(result)


def identity_matches_edge(identity: dict[str, Any], edge: TraceEdge) -> bool:
    expected = typed_parent_identity(edge)
    for key, value in expected.items():
        actual = identity.get(key)
        if key == "typed_parent_condition_chain" and actual is None:
            # Pre-P215.3.2f 1.0 markers have no chain key; compare as empty.
            actual = []
        if actual != value:
            return False
    return True


def marker_matches_parent(marker: dict[str, Any] | None,
                          edge: TraceEdge) -> bool:
    """True if this child represents the exact coarse parent edge."""
    return any(identity_matches_edge(identity, edge)
               for identity in typed_parent_identities(marker))


def identity_key(identity: dict[str, Any]) -> tuple[Any, ...]:
    """Hashable identity used for driver multiplicity accounting."""
    location = identity.get("typed_parent_source_location")
    loc_key = (None if location is None else
               (location.get("file"), location.get("line_start"),
                location.get("line_end"), location.get("column")))
    return (identity.get("typed_parent"), identity.get("typed_parent_dst"),
            identity.get("typed_parent_assign_type"),
            identity.get("typed_parent_condition"),
            tuple(identity.get("typed_parent_condition_chain") or ()),
            loc_key)
