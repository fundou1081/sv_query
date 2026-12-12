"""Typed-endpoint fallback for bit fanin/fanout (P213.4.1).

Only used when the legacy graph lookup returns no result: it consults the
endpoint compiler plan and maps the queried bit to its typed source/load.
No graph mutation; fallback decisions are returned explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..builder.passes.endpoint_compiler import compile_graph
from ..graph.endpoints import Precision
from ..graph.models import TraceNode


@dataclass(frozen=True)
class EndpointFallback:
    precision: str
    reason: str
    nodes: tuple[TraceNode, ...] = ()


def _typed_mappings(graph, *, dst: str | None = None,
                    src: str | None = None) -> list:
    out = []
    for mapping in compile_graph(graph):
        if mapping.fill or mapping.precision not in (Precision.BIT, Precision.BUS):
            continue
        if dst is not None and mapping.dst != dst:
            continue
        if src is not None and mapping.src != src:
            continue
        out.append(mapping)
    return out


def _nodes(graph, ids) -> tuple[TraceNode, ...]:
    seen = {}
    for node_id in ids:
        node = graph.get_node(node_id)
        if node is not None:
            seen.setdefault(node.id, node)
    return tuple(seen.values())


def typed_bit_drivers(graph, bit_id: str) -> EndpointFallback | None:
    mappings = _typed_mappings(graph, dst=bit_id)
    nodes = _nodes(graph, (m.src for m in mappings))
    if not nodes:
        return None
    return EndpointFallback("bit", "typed_endpoint", nodes)


def typed_bit_loads(graph, bit_id: str) -> EndpointFallback | None:
    mappings = _typed_mappings(graph, src=bit_id)
    nodes = _nodes(graph, (m.dst for m in mappings))
    if not nodes:
        return None
    return EndpointFallback("bit", "typed_endpoint", nodes)


def ambiguous_bit(graph, bit_id: str) -> EndpointFallback:
    """Explicit fallback marker when no typed BIT driver/load exists."""
    return EndpointFallback("bus_fallback", "no_bit_driver")


def _in_scope(node: TraceNode, allow_cross: bool,
              scope_prefix: str | None) -> bool:
    if allow_cross or not scope_prefix:
        return True
    return (node.id == scope_prefix
            or node.id[:len(scope_prefix) + 1] == scope_prefix + ".")


def _filter_scope(nodes, allow_cross: bool, scope_prefix: str | None):
    return [node for node in nodes
            if _in_scope(node, allow_cross, scope_prefix)]


def fallback_loads(tracer, signal_id: str, orig_bit: int | None,
                   depth: int | None, allow_cross: bool,
                   scope_prefix: str | None) -> list[TraceNode] | None:
    if orig_bit is None or depth != 1:
        return None
    typed = typed_bit_loads(tracer.graph, signal_id)
    if typed is None:
        tracer.last_endpoint_fallback = ambiguous_bit(tracer.graph, signal_id)
        return None
    nodes = _filter_scope(typed.nodes, allow_cross, scope_prefix)
    if not nodes:
        tracer.last_endpoint_fallback = ambiguous_bit(tracer.graph, signal_id)
        return None
    tracer.last_endpoint_fallback = EndpointFallback(
        typed.precision, typed.reason, tuple(nodes))
    return nodes


def fallback_drivers(tracer, signal_id: str, depth: int | None,
                     allow_cross: bool,
                     scope_prefix: str | None) -> list[TraceNode] | None:
    if depth != 1:
        return None
    typed = typed_bit_drivers(tracer.graph, signal_id)
    if typed is not None:
        nodes = _filter_scope(typed.nodes, allow_cross, scope_prefix)
        if nodes:
            tracer.last_endpoint_fallback = EndpointFallback(
                typed.precision, typed.reason, tuple(nodes))
            return nodes
    if tracer._bit_index_of(signal_id) is not None:
        tracer.last_endpoint_fallback = ambiguous_bit(tracer.graph, signal_id)
    return None
