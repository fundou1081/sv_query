"""Endpoint compiler (P213.3.1 shadow stage).

Compiles typed endpoints for **direct** BUS/BIT/Range assign copies into
bit-level mappings. It does not mutate the graph and is not wired into the
default pipeline: the legacy bit expansion remains public until P213.5.

Literal/constant and replication sources need their own endpoint representation
and are tracked separately (P213.3.2).
"""

from __future__ import annotations

from dataclasses import dataclass

from ...graph.endpoints import BitRef, LiteralRef, Precision, RangeRef, RepeatRef, SignalRef
from ...graph.models import EdgeKind, TraceEdge
from ...semantic.driver_contract import get_resolved_driver
from ..context import GraphBuildContext


@dataclass(frozen=True)
class BitMapping:
    src: str
    dst: str
    precision: Precision = Precision.BIT
    fill: bool = False
    legacy_comparable: bool = True
    literal: bool = False
    replication: bool = False


@dataclass(frozen=True)
class ShadowDiff:
    """Two-way BIT shadow result; fills/ascending are explicit exceptions."""

    missing_plan: tuple[BitMapping, ...] = ()
    missing_legacy: tuple[BitMapping, ...] = ()
    mismatched: tuple[tuple[BitMapping, tuple[str, ...]], ...] = ()
    skipped_ascending: int = 0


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
    if isinstance(end, RepeatRef):
        base = [_bit_id(end.signal_id, end.msb, end.lsb, k)
                for k in range(abs(end.msb - end.lsb) + 1)]
        return base * end.count
    return None


def _fill_bit(graph, src_bits: list[str], driver) -> str | None:
    refs = getattr(driver, "refs", ()) if driver is not None else ()
    if len(refs) != 1:
        return None
    ref = refs[0]
    if ref.select is not None:
        return "1'b0"
    if ref.signed is True:
        return src_bits[-1]
    if ref.signed is False:
        return "1'b0"
    return None


def _split_literal(text: str) -> tuple[int, str, int] | None:
    quote = -1
    for index, char in enumerate(text):
        if char == "'":
            quote = index
            break
    if quote <= 0:
        return None
    head, body = text[:quote], text[quote + 1:]
    sign = 1
    if head[:1] == "-":
        sign = -1
        head = head[1:]
    try:
        width = int(head)
    except ValueError:
        return None
    if width <= 0:
        return None
    return width, body, sign


def _parse_literal(text: str) -> tuple[int, int, bool] | None:
    """Parse a normalized literal token without regex.

    Returns (width, two's-complement value, signed). Unsupported forms
    (unsized decimal, x/z digits) return None; they are not silently guessed.
    """
    split = _split_literal(text)
    if split is None:
        return None
    width, body, sign = split
    signed = body[:1] == "s" or body[:1] == "S"
    if signed:
        body = body[1:]
    if len(body) < 2:
        return None
    base = {"b": 2, "o": 8, "d": 10, "h": 16,
            "B": 2, "O": 8, "D": 10, "H": 16}.get(body[0])
    if base is None:
        return None
    try:
        value = int(body[1:], base) * sign
    except ValueError:
        return None
    return width, value & ((1 << width) - 1), signed


def _literal_mappings(text: str, dst_bits: list[str]) -> list[BitMapping]:
    parsed = _parse_literal(text)
    if parsed is None:
        return []
    width, value, signed = parsed
    mappings = [BitMapping(f"1'b{(value >> k) & 1}", dst, Precision.COARSE,
                           literal=True)
                for k, dst in enumerate(dst_bits[:width])]
    if len(dst_bits) > width:
        fill = f"1'b{(value >> (width - 1)) & 1}" if signed else "1'b0"
        mappings += [BitMapping(fill, dst, Precision.COARSE, fill=True,
                                literal=True)
                     for dst in dst_bits[width:]]
    return mappings


def _is_ascending(graph, end) -> bool:
    if isinstance(end, RangeRef):
        return end.msb < end.lsb
    if isinstance(end, SignalRef):
        node = graph.get_node(end.id)
        width = getattr(node, "width", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return int(width[0]) < int(width[1])
    return False


def _compile_literal(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.dst_end is None:
        return None
    dst_bits = endpoint_bits(graph, edge.dst_end)
    return _literal_mappings(edge.src_end.text, dst_bits or []) or None


def _compile_pair(graph, edge: TraceEdge) -> list[BitMapping] | None:
    src_bits = endpoint_bits(graph, edge.src_end)
    dst_bits = endpoint_bits(graph, edge.dst_end)
    if not src_bits or not dst_bits:
        return None
    precision = edge.precision
    comparable = not (_is_ascending(graph, edge.src_end)
                      or _is_ascending(graph, edge.dst_end))
    mappings = [BitMapping(src, dst, precision, legacy_comparable=comparable)
                for src, dst in zip(src_bits, dst_bits, strict=False)]
    if len(dst_bits) > len(src_bits):
        fill = _fill_bit(graph, src_bits, get_resolved_driver(edge))
        if fill is None:
            return None
        mappings += [BitMapping(fill, dst, precision, fill=True,
                                legacy_comparable=comparable)
                     for dst in dst_bits[len(src_bits):]]
    return mappings


def _compile_repeat(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.dst_end is None:
        return None
    src_bits = endpoint_bits(graph, edge.src_end)
    dst_bits = endpoint_bits(graph, edge.dst_end)
    if not src_bits or not dst_bits:
        return None
    mappings = [BitMapping(src, dst, Precision.COARSE, replication=True)
                for src, dst in zip(src_bits, dst_bits, strict=False)]
    if len(dst_bits) > len(src_bits):
        mappings += [BitMapping("1'b0", dst, Precision.COARSE, fill=True,
                                replication=True)
                     for dst in dst_bits[len(src_bits):]]
    return mappings


def _compile_edge(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.kind != EdgeKind.DRIVER:
        return None
    if isinstance(edge.src_end, LiteralRef):
        return _compile_literal(graph, edge)
    if isinstance(edge.src_end, RepeatRef):
        return _compile_repeat(graph, edge)
    if edge.precision not in (Precision.BIT, Precision.BUS):
        return None
    if edge.src_end is None or edge.dst_end is None:
        return None
    return _compile_pair(graph, edge)


def compile_edge(graph, edge: TraceEdge) -> list[BitMapping] | None:
    """Public per-edge compiler entry used by the P214 cutover contract."""
    return _compile_edge(graph, edge)


def is_ascending_endpoint(graph, end) -> bool:
    """Public ascending-range predicate for the cutover contract."""
    return _is_ascending(graph, end)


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
    """Mappings with no existing DRIVER edge (one-way helper)."""
    missing = []
    for mapping in mappings:
        edges = graph.get_edges(mapping.src, mapping.dst)
        if not any(edge.kind == EdgeKind.DRIVER for edge in edges):
            missing.append(mapping)
    return missing


def _expected_dst_bits(graph, edge: TraceEdge) -> list[str]:
    if edge.precision is not Precision.BIT or edge.dst_end is None:
        return []
    return endpoint_bits(graph, edge.dst_end) or []


def _legacy_sources(graph, dst: str) -> set[str]:
    if dst not in graph:
        return set()
    sources = set()
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                sources.add(src)
    return sources


def _collect(graph) -> tuple[list[BitMapping], list[str]]:
    plan: list[BitMapping] = []
    expected: list[str] = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            compiled = _compile_edge(graph, edge)
            if compiled:
                plan.extend(compiled)
            expected.extend(_expected_dst_bits(graph, edge))
    return plan, expected


def _mapping_diff(graph, plan: list[BitMapping],
                  expected: list[str]) -> ShadowDiff:
    by_dst = {mapping.dst: mapping for mapping in plan}
    missing_plan = tuple(BitMapping("", dst) for dst in expected
                         if dst not in by_dst)
    missing_legacy = []
    mismatched = []
    skipped = 0
    for mapping in plan:
        if mapping.precision is not Precision.BIT:
            continue
        if mapping.fill:
            continue
        if not mapping.legacy_comparable:
            skipped += 1
            continue
        sources = _legacy_sources(graph, mapping.dst)
        if not sources:
            missing_legacy.append(mapping)
        elif mapping.src not in sources:
            mismatched.append((mapping, tuple(sorted(sources))))
    return ShadowDiff(missing_plan=missing_plan,
                      missing_legacy=tuple(missing_legacy),
                      mismatched=tuple(mismatched),
                      skipped_ascending=skipped)


def shadow_diff(ctx: GraphBuildContext) -> ShadowDiff:
    """Two-way BIT shadow compare with explicit fill/ascending exceptions.

    - missing_plan: a BIT destination bit has no compiler mapping.
    - missing_legacy: a non-fill compiler mapping has no legacy DRIVER edge.
    - mismatched: legacy drives the destination bit from a different source.
    Fill bits and ascending-declared ranges are excluded from the legacy
    comparison (legacy either lacks fills or has a known reversed mapping).
    """
    plan, expected = _collect(ctx.graph)
    return _mapping_diff(ctx.graph, plan, expected)
