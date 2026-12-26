"""P222 shared bit-projection authority.

``bit_projection_outcome`` answers "is the fanin driver set of this bit exact,
and if not why?" using the exact same producer authority ``drivers`` already
consumes (``trace_fanin_outcome``).  Consumers (``verify claim bit`` and
``paths --bits``) must decide bit exactness here, never from endpoint layout
alone, so an unsupported projection becomes an explicit unknown instead of a
confident negative.
"""
from __future__ import annotations

from .query_provenance import QueryUnknown, merge_unknown


def bit_projection_outcome(tracer, node_id: str) -> QueryUnknown | None:
    """Return the unknown fanin outcome for ``node_id``, or None when exact."""
    if tracer is None or not node_id:
        return None
    trace = getattr(tracer, "trace_fanin_outcome", None)
    if trace is None:
        return None
    outcome = trace(node_id, depth=1)
    return getattr(outcome, "unknown", None)


def bit_projection_unknown(tracer, node_ids) -> QueryUnknown | None:
    """Merge the projection unknown over several endpoints (unknown wins)."""
    merged: QueryUnknown | None = None
    for node_id in node_ids:
        merged = merge_unknown(merged, bit_projection_outcome(tracer, node_id))
    return merged
