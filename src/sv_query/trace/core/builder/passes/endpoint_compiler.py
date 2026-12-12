"""Endpoint compiler (P213.3.1 shadow stage).

Compiles typed endpoints for **direct** BUS/BIT/Range assign copies into
bit-level mappings. It does not mutate the graph and is not wired into the
default pipeline: the legacy bit expansion remains public until P213.5.

Literal/constant and replication sources need their own endpoint representation
and are tracked separately (P213.3.2).
"""

from __future__ import annotations

from dataclasses import dataclass

from ...graph.endpoints import BitRef, Precision, RangeRef, SignalRef
from ...graph.models import EdgeKind, TraceEdge
from ...semantic.driver_contract import get_resolved_driver
from ..context import GraphBuildContext


@dataclass(frozen=True)
class BitMapping:
    src: str
    dst: str
    precision: Precision = Precision.BIT


def _width(width: object) -> int | None:
    if not isinstance(width, (tuple, list)) or len(width) < 2:
        return None
    try:
        return abs(int(width[0]) - int(width[1])) + 1
    except (TypeError, ValueError):
        return None


def _bit_id(base: str, msb: int, lsb: int, offset: int) -> str:
    return f"{base}[{lsb + offset if msb >= lsb else lsb - offset}]"


def _signal_bits(graph, signal_id: str) -> list[str] | None:
    node = graph.get_node(signal_id)
    if node is None:
        return None
    width = _width(node.width)
    if not width:
        return None
    if width == 1:
        return [signal_id]
    msb, lsb = int(node.width[0]), int(node.width[1])
    return [_bit_id(signal_id, msb, lsb, k) for k in range(width)]


def endpoint_bits(graph, end) -> list[str] | None:
    """Expand a typed endpoint into declared bit ids (LSB first)."""
    if isinstance(end, BitRef):
        return [f"{end.signal_id}[{end.index}]"]
    if isinstance(end, RangeRef):
        return [_bit_id(end.signal_id, end.msb, end.lsb, k)
                for k in range(end.width)]
    if isinstance(end, SignalRef):
        return _signal_bits(graph, end.id)
    return None


def _fill_bit(graph, src_bits: list[str], driver) -> str | None:
    refs = getattr(driver, "refs", ()) if driver is not None else ()
    if len(refs) != 1:
        return None
    ref = refs[0]
    if ref.signed and ref.select is None:
        return src_bits[-1]
    return "1'b0"


def _compile_edge(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.kind != EdgeKind.DRIVER:
        return None
    if edge.precision not in (Precision.BIT, Precision.BUS):
        return None
    if edge.src_end is None or edge.dst_end is None:
        return None
    src_bits = endpoint_bits(graph, edge.src_end)
    dst_bits = endpoint_bits(graph, edge.dst_end)
    if not src_bits or not dst_bits:
        return None
    precision = edge.precision
    mappings = [BitMapping(src, dst, precision)
                for src, dst in zip(src_bits, dst_bits, strict=False)]
    if len(dst_bits) > len(src_bits):
        fill = _fill_bit(graph, src_bits, get_resolved_driver(edge))
        if fill is None:
            return None
        mappings += [BitMapping(fill, dst, precision)
                     for dst in dst_bits[len(src_bits):]]
    return mappings


def compile_graph(graph) -> list[BitMapping]:
    """Return the bit mapping for every directly-typed edge (order-stable)."""
    mappings: list[BitMapping] = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            compiled = _compile_edge(graph, edge)
            if compiled:
                mappings.extend(compiled)
    return mappings


def missing_in_graph(graph, mappings: list[BitMapping]) -> list[BitMapping]:
    """Shadow check: mappings with no existing DRIVER edge in the legacy graph."""
    missing = []
    for mapping in mappings:
        edges = graph.get_edges(mapping.src, mapping.dst)
        if not any(edge.kind == EdgeKind.DRIVER for edge in edges):
            missing.append(mapping)
    return missing


def shadow_compare(ctx: GraphBuildContext) -> list[BitMapping]:
    """BIT mappings the legacy expansion lacks (BUS stays coarse by design)."""
    plan = [m for m in compile_graph(ctx.graph)
            if m.precision is Precision.BIT]
    return missing_in_graph(ctx.graph, plan)
