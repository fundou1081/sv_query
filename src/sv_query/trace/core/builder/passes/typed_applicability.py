"""P215.3.2f — the single semantic applicability stage.

A DRIVER edge is typed iff the endpoint compiler yields a non-empty plan.
The compiler owns every refusal (whole-multidim packed, element-only
literal/repeat, unsupported/missing endpoints) and returns ``None``/``[]``
explicitly, so there is no second class-shape whitelist here.

P2-4 (early declared-width pass): ``GraphBuilder._create_hierarchical_bit_nodes``
calls the shared ``bit_select_handler.apply_declared_signal_widths`` before this
stage so an always/function destination is not a ``(1,0)`` placeholder here.
Observed fingerprint delta for that precondition: two nodes change
``is_signed`` ``None`` -> ``False`` (``fsm_demo.next_state[0]``/``[1]``).

P2-5 (fingerprint delta enumeration): the recaptured baseline differs only by
(a) stage rename ``target_cutover`` -> ``typed_applicability`` (still 22
stages), (b) port/always/conditional/ascending compilable DRIVER edges now
materialized as typed bits, and (c) unsigned slice-source extension zero-fill
(``assign b = a[3:0]`` -> ``b[4..7] = 1'b0``).  ``graph_sha``/``query_sha``
move accordingly; no other stage order change.
"""

from __future__ import annotations

from ...graph.models import EdgeKind
from .endpoint_compiler import apply_endpoint_edge, compile_edge, materialize_expression_facts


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
                added += materialize_expression_facts(graph, edge)
                continue
            added += apply_endpoint_edge(graph, edge)
    return added
