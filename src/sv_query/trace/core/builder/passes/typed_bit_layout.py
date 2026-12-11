"""P212.3 — typed bit layout pass.

Consumes `edge.extra["resolved_driver"]`; never inspects expression strings or
legacy node shapes. No graph builder stage is wired to this pass yet.
"""
from __future__ import annotations

import re

from ...graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from ...semantic.driver_contract import ResolvedDriver, get_resolved_driver
from ..context import GraphBuildContext
from .bit_expansion import expand_slice_bit_nodes

MAX_NEW = 20000
_CONST_RE = re.compile(r"^(-?)(\d+)'([sS]?)([bodhBODH])([0-9a-fA-F]+)$")
_SLICE_RE = re.compile(r"^(?P<base>.+?)\[(?P<hi>\d+):(?P<lo>\d+)\]$")


def _width(node) -> int | None:
    w = getattr(node, "width", None)
    if isinstance(w, (tuple, list)) and len(w) >= 2:
        try:
            return abs(int(w[0]) - int(w[1])) + 1
        except (TypeError, ValueError):
            return None
    return None


def _bit_id(base: str, msb: int, lsb: int, k: int) -> str:
    return f"{base}[{lsb + k if msb >= lsb else lsb - k}]"


class _Layout:
    def __init__(self, ctx: GraphBuildContext):
        self.ctx = ctx
        self.new = 0

    def _ensure_bit(self, base: str, bit: int) -> str | None:
        base_node = self.ctx.graph.get_node(base)
        if base_node is None or self.new >= MAX_NEW:
            return None
        node_id = f"{base}[{bit}]"
        if node_id not in self.ctx.graph.nodes():
            self.ctx.graph.add_trace_node(TraceNode(
                id=node_id, name=node_id.rsplit(".", 1)[-1],
                module=getattr(base_node, "module", ""),
                kind=NodeKind.SIGNAL, width=(0, 0), parent=base,
                parent_bit_start=bit, parent_bit_end=bit,
                bit_range=f"[{bit}]",
                is_signed=getattr(base_node, "is_signed", None)))
            self.new += 1
        return node_id

    def _add(self, src: str | None, dst: str | None, edge: TraceEdge) -> None:
        if not src or not dst:
            return
        if any(e.kind == EdgeKind.DRIVER
               for e in self.ctx.graph.get_edges(src, dst)):
            return
        self.ctx.graph.add_trace_edge(TraceEdge(
            src=src, dst=dst, kind=EdgeKind.DRIVER,
            assign_type=edge.assign_type or "continuous",
            condition=edge.condition,
            condition_chain=list(edge.condition_chain),
            source_location=edge.source_location))

    @staticmethod
    def _src_bit(base: str, ref, src_width: int, k: int) -> str:
        if ref.select and ref.select[0] == "range":
            return _bit_id(base, ref.select[1], ref.select[2], k)
        if ref.select and ref.select[0] == "bit":
            return f"{base}[{ref.select[1]}]"
        return _bit_id(base, src_width - 1, 0, k)

    def _extend(self, ref, dst_node, dst_width: int, limit: int,
                src_width: int, base: str, edge: TraceEdge) -> None:
        if dst_width <= limit:
            return
        if ref.signed and ref.select is None:
            sign = self._ensure_bit_abs(self._src_bit(base, ref, src_width, src_width - 1))
            for k in range(limit, dst_width):
                self._add(sign, self._ensure_dst_bit(dst_node, k), edge)
            return
        for k in range(limit, dst_width):
            self._add("1'b0", self._ensure_dst_bit(dst_node, k), edge)

    def _ref_bits(self, ref, dst_node, dst_width: int, edge: TraceEdge) -> None:
        if ref.dynamic or ref.array_element:
            return
        base = ref.base_id or ref.id.split("[", 1)[0]
        src_node = self.ctx.graph.get_node(base)
        src_width = ref.width[0] - ref.width[1] + 1 if ref.width else _width(src_node)
        if not src_width:
            return
        limit = min(src_width, dst_width)
        for k in range(limit):
            src = self._ensure_bit_abs(self._src_bit(base, ref, src_width, k))
            self._add(src, self._ensure_dst_bit(dst_node, k), edge)
        self._extend(ref, dst_node, dst_width, limit, src_width, base, edge)

    def _ensure_bit_abs(self, node_id: str) -> str | None:
        if node_id in self.ctx.graph.nodes():
            return node_id
        if "[" not in node_id:
            return None
        base, _, tail = node_id.rpartition("[")
        try:
            bit = int(tail.rstrip("]"))
        except ValueError:
            return None
        return self._ensure_bit(base, bit)

    def _ensure_dst_bit(self, dst_node, k: int) -> str | None:
        base = dst_node.id
        msb, lsb = dst_node.width
        m = _SLICE_RE.match(base)
        if m:
            base = m.group("base")
            msb, lsb = int(m.group("hi")), int(m.group("lo"))
        if not _width(dst_node):
            return None
        if msb == lsb:
            return dst_node.id
        return self._ensure_bit(base, lsb + k if msb >= lsb else lsb - k)

    def constant_bits(self, token: str, dst_node, dst_width: int, edge: TraceEdge) -> None:
        m = _CONST_RE.match(token.strip().replace("_", ""))
        if not m:
            return
        width = int(m.group(2))
        base = {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(4).lower()]
        value = int(m.group(5), base) & ((1 << max(width, 1)) - 1)
        for k in range(min(width, dst_width)):
            self._add(f"1'b{(value >> k) & 1}", self._ensure_dst_bit(dst_node, k), edge)


def _coarse_port_copy(ctx: GraphBuildContext, driver: ResolvedDriver) -> bool:
    if (len(driver.refs) != 1 or driver.refs[0].select is not None
            or driver.refs[0].signed or driver.constants):
        return False
    ref = driver.refs[0]
    src = ctx.graph.get_node(ref.base_id or ref.id)
    dst = ctx.graph.get_node(driver.dst)
    return bool(src is not None and dst is not None
                and src.is_port and dst.is_port
                and _width(src) == _width(dst))


def _layout_edge(ctx: GraphBuildContext, layout: _Layout, edge: TraceEdge) -> None:
    driver = get_resolved_driver(edge)
    if driver is None or not driver.direct_copy or _coarse_port_copy(ctx, driver):
        return
    dst_node = ctx.graph.get_node(driver.dst)
    dst_width = _width(dst_node) if dst_node is not None else None
    if dst_node is None or not dst_width:
        return
    for ref in driver.refs:
        layout._ref_bits(ref, dst_node, dst_width, edge)
    for const in driver.constants:
        layout.constant_bits(const, dst_node, dst_width, edge)


def layout_resolved_edges(ctx: GraphBuildContext) -> None:
    """Create bit-level DRIVERs for edges carrying ResolvedDriver metadata."""
    layout = _Layout(ctx)
    for (_src, _dst), edges in list(ctx.graph._edge_data.items()):
        for edge in edges:
            _layout_edge(ctx, layout, edge)


def expand_slice_and_typed(ctx: GraphBuildContext) -> None:
    expand_slice_bit_nodes(ctx)
    layout_resolved_edges(ctx)
