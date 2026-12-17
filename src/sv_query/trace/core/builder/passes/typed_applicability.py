"""P215.3.2f — the single semantic applicability stage.

A DRIVER edge is typed iff the endpoint compiler yields a non-empty plan.
The compiler owns every refusal (whole-multidim packed, element-only
literal/repeat, unsupported/missing endpoints) and returns ``None``/``[]``
explicitly, so there is no second class-shape whitelist here.
"""

from __future__ import annotations

from ...graph.models import EdgeKind
from .endpoint_compiler import apply_endpoint_edge, compile_edge


def apply_typed_applicability(graph) -> int:
    """Materialize every compilable DRIVER edge exactly once.

    Returns the number of bit edges added. Idempotent: ``apply_endpoint_edge``
    is branch/identity aware and records no duplicate on re-apply.
    """
    added = 0
    for src, dst in list(graph.edges()):
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER:
                continue
            if not compile_edge(graph, edge):
                continue
            added += apply_endpoint_edge(graph, edge)
    return added
