"""Typed-endpoint fallback for bit fanin/fanout (P213.4.1).

Only used when the legacy graph lookup returns no result: it consults the
endpoint compiler plan and maps the queried bit to its typed source/load.
No graph mutation; fallback decisions are returned explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..builder.passes.endpoint_compiler import compile_graph
from ..graph.models import TraceNode


@dataclass(frozen=True)
class EndpointFallback:
    precision: str
    reason: str
    nodes: tuple[TraceNode, ...] = ()


def typed_bit_drivers(graph, bit_id: str) -> EndpointFallback | None:
    mappings = [m for m in compile_graph(graph)
                if m.dst == bit_id and not m.fill]
    nodes = tuple(node for mapping in mappings
                  if (node := graph.get_node(mapping.src)) is not None)
    if not nodes:
        return None
    return EndpointFallback("bit", "typed_endpoint", nodes)


def typed_bit_loads(graph, bit_id: str) -> EndpointFallback | None:
    mappings = [m for m in compile_graph(graph)
                if m.src == bit_id and not m.fill]
    nodes = tuple(node for mapping in mappings
                  if (node := graph.get_node(mapping.dst)) is not None)
    if not nodes:
        return None
    return EndpointFallback("bit", "typed_endpoint", nodes)


def ambiguous_bit(graph, bit_id: str) -> EndpointFallback:
    """Explicit fallback marker when no typed BIT driver/load exists."""
    return EndpointFallback("bus_fallback", "no_bit_driver")


def fallback_loads(tracer, signal_id: str, orig_bit: int | None,
                   depth: int | None) -> list[TraceNode] | None:
    if orig_bit is None or depth != 1:
        return None
    typed = typed_bit_loads(tracer.graph, signal_id)
    if typed is None:
        return None
    tracer.last_endpoint_fallback = typed
    return list(typed.nodes)


def fallback_drivers(tracer, signal_id: str,
                     depth: int | None) -> list[TraceNode] | None:
    if depth != 1:
        return None
    typed = typed_bit_drivers(tracer.graph, signal_id)
    if typed is not None:
        tracer.last_endpoint_fallback = typed
        return list(typed.nodes)
    if tracer._bit_index_of(signal_id) is not None:
        tracer.last_endpoint_fallback = ambiguous_bit(tracer.graph, signal_id)
    return None
