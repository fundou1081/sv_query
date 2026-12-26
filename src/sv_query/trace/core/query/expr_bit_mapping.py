"""Expression-level bit mapping helpers (P215.4c: accepted typed IR only)."""
from __future__ import annotations

from ..graph.endpoints import BitRef, RangeRef, SignalRef
from ..graph.models import EdgeKind, NodeKind
from ..graph.typed_parent import marker_matches_parent
from .bit_algebra import (
    lsb_offset_to_physical,
    node_width,
    physical_to_lsb_offset,
)
from .query_provenance import (
    canonical_child_id,
    semantic_rel_bit,
)

_ACCEPTED_IR_OPS = frozenset({
    "ShiftLeft", "ShiftRight", "ShiftLeftArithmetic", "ShiftRightArithmetic",
    "Slice", "Cast", "Ternary", "Concat", "And", "Or", "Xor", "Xnor",
    "Not",
})
_XOR_OPS = frozenset({"Xor", "Xnor"})
_CONST_ZERO_ID = "1'b0"
_CONST_ONE_ID = "1'b1"



def _applicability_scalar_matches(extra: dict, edge) -> bool:
    return (extra.get("typed_applicability_parent") == edge.src
            and extra.get("typed_applicability_parent_dst") == edge.dst
            and extra.get("typed_applicability_assign_type", "")
            == (edge.assign_type or "")
            and (extra.get("typed_applicability_condition", "") or "")
            == (edge.condition or ""))


def _applicability_chain_matches(extra: dict, edge) -> bool:
    return list(extra.get("typed_applicability_condition_chain") or ()) == list(
        getattr(edge, "condition_chain", ()) or ())


def _edge_location_dict(edge):
    loc = getattr(edge, "source_location", None)
    return loc.to_dict() if loc is not None else None


def _concat_matches_parent(marker: dict, edge) -> bool:
    """A concat-materialized child represents its own concat assignment."""
    extra = marker or {}
    if not extra.get("concat_materialized"):
        return False
    if extra.get("concat_parent_src") == getattr(edge, "src", None) \
            and extra.get("concat_parent_dst") == getattr(edge, "dst", None):
        return True
    group = extra.get("concat_group")
    return bool(group) and group == (getattr(edge, "extra", None) or {}).get(
        "concat_group")


def _applicability_matches_parent(marker: dict, edge) -> bool:
    extra = marker or {}
    if not _applicability_scalar_matches(extra, edge):
        return False
    if not _applicability_chain_matches(extra, edge):
        return False
    return extra.get("typed_applicability_source_location") == _edge_location_dict(edge)


def has_typed_child_from(graph, node_id: str, parent_edge, *,
                         parent: str | None = None) -> bool:
    """A typed bit child represents this exact coarse parent edge."""
    for src in graph.predecessors(node_id):
        if src in (node_id, parent):
            continue
        for edge in graph.get_edges(src, node_id):
            if edge.kind != EdgeKind.DRIVER or edge is parent_edge:
                continue
            if (_concat_matches_parent(edge.extra, parent_edge)
                    or marker_matches_parent(edge.extra, parent_edge)
                    or _applicability_matches_parent(edge.extra, parent_edge)):
                return True
    return False


def has_typed_child_for_load(graph, src_node_id: str, parent_edge) -> bool:
    """True when an outgoing typed child edge represents this coarse parent."""
    for dst in graph.successors(src_node_id):
        if dst == src_node_id:
            continue
        for edge in graph.get_edges(src_node_id, dst):
            if edge.kind != EdgeKind.DRIVER or edge is parent_edge:
                continue
            if (_concat_matches_parent(edge.extra, parent_edge)
                    or marker_matches_parent(edge.extra, parent_edge)
                    or _applicability_matches_parent(edge.extra, parent_edge)):
                return True
    return False


def is_whole_bus_node(node) -> bool:
    """True for a whole signal/bus node (not a bit, slice or array element)."""
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    return getattr(node, "parent", None) is None and not extra.get("array_element")


def _node_physical_bounds(node, fallback_width: int):
    """Declared packed-index bounds of a graph node."""
    if node is None:
        return 0, max(0, (fallback_width or 1) - 1)
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if start is not None and end is not None:
        return min(int(start), int(end)), max(int(start), int(end))
    lo = lsb_offset_to_physical(node, 0)
    hi = lsb_offset_to_physical(node, max(0, (fallback_width or 1) - 1))
    return min(lo, hi), max(lo, hi)


def _selected_source_bounds(src_node, src_info, fallback_width: int):
    if src_node is not None and not is_whole_bus_node(src_node):
        start = getattr(src_info, "bit_start", None)
        end = getattr(src_info, "bit_end", None)
        if start is not None and end is not None:
            return min(int(start), int(end)), max(int(start), int(end))
    return _node_physical_bounds(src_node, fallback_width)


def source_bit_range(edge, src_node, src_array: bool, src_w: int):
    if src_array:
        return 0, max(0, (src_w or 1) - 1)
    src_end = getattr(edge, "src_end", None)
    if isinstance(src_end, RangeRef):
        return min(int(src_end.msb), int(src_end.lsb)), max(
            int(src_end.msb), int(src_end.lsb))
    if isinstance(src_end, BitRef):
        return int(src_end.index), int(src_end.index)
    return _selected_source_bounds(src_node, getattr(edge, "source", None), src_w)


def _endpoint_source_offset(edge, pos: int) -> int | None:
    src_end = getattr(edge, "src_end", None)
    if isinstance(src_end, RangeRef):
        first, last = int(src_end.msb), int(src_end.lsb)
        return last + pos if first >= last else last - pos
    if isinstance(src_end, BitRef):
        return int(src_end.index) + pos
    return None


def _node_source_offset(src_node, src_info, pos: int) -> int:
    start = getattr(src_node, "parent_bit_start", None)
    end = getattr(src_node, "parent_bit_end", None)
    if start is not None and end is not None:
        if start == end:
            return int(start) + pos
        return lsb_offset_to_physical(src_node, pos)
    if not is_whole_bus_node(src_node):
        first = getattr(src_info, "bit_start", None)
        last = getattr(src_info, "bit_end", None)
        if first is not None and last is not None:
            first, last = int(first), int(last)
            return last + pos if first >= last else last - pos
    return lsb_offset_to_physical(src_node, pos)


def source_physical_bit(edge, src_node, src_array: bool, pos: int) -> int:
    if src_array:
        return pos
    offset = _endpoint_source_offset(edge, pos)
    if offset is not None:
        return offset
    if src_node is None:
        return pos
    return _node_source_offset(src_node, getattr(edge, "source", None), pos)


def _endpoint_sign_bit(edge) -> int | None:
    src_end = getattr(edge, "src_end", None)
    if isinstance(src_end, RangeRef):
        return int(src_end.msb)
    if isinstance(src_end, BitRef):
        return int(src_end.index)
    return None


def _node_sign_bit(src_node) -> int | None:
    start = getattr(src_node, "parent_bit_start", None)
    end = getattr(src_node, "parent_bit_end", None)
    if start is not None and end is not None and start == end:
        return int(start)
    width = getattr(src_node, "width", None)
    if (isinstance(width, (tuple, list)) and len(width) >= 2
            and int(width[0]) != int(width[1])):
        return int(width[0])
    return None


def source_sign_bit(edge, src_node, src_w: int) -> int:
    index = _endpoint_sign_bit(edge)
    if index is None and src_node is not None:
        index = _node_sign_bit(src_node)
    return max(0, (src_w or 1) - 1) if index is None else index




def _constant_flags(consts) -> tuple[bool, bool]:
    from .bit_algebra import parse_const_token
    zero = False
    ones = False
    for bit in consts:
        parsed = parse_const_token(bit)
        if parsed is None:
            continue
        value, width, _signed = parsed
        zero = zero or value == 0
        ones = ones or value == (1 << width) - 1
    return zero, ones

def _drop_identity_constants(op, consts):
    if op == "And":
        return [c for c in consts if c != _CONST_ONE_ID]
    if op == "Or":
        return [c for c in consts if c != _CONST_ZERO_ID]
    return list(consts)


def _merge_ids(ids, consts):
    out = list(ids)
    for bit in consts:
        if bit not in out:
            out.append(bit)
    return out


class ExprBitMapper:
    """Mixin: accepted IR expression -> source/destination bit ids."""

    def _bit_base(self, node_id: str) -> str | None:
        """Metadata-only base id for constructing bit ids."""
        node = self.graph.get_node(node_id)
        if node is None:
            return None
        if (node.extra or {}).get("array_element"):
            return node_id
        parent = getattr(node, "parent", None)
        return parent or node_id

    @staticmethod
    def _width_is_ascending(width) -> bool:
        if not (isinstance(width, (tuple, list)) and len(width) >= 2):
            return False
        return int(width[0]) < int(width[1])

    @staticmethod
    def _range_is_ascending(bit_range) -> bool:
        if not (isinstance(bit_range, str) and bit_range.startswith("[")
                and bit_range.endswith("]")):
            return False
        parts = bit_range[1:-1].split(":")
        if len(parts) != 2:
            return False
        if not (parts[0].lstrip("-").isdigit() and parts[1].lstrip("-").isdigit()):
            return False
        return int(parts[0]) < int(parts[1])

    def _slice_is_ascending(self, node) -> bool:
        parent = self.graph.get_node(getattr(node, "parent", "") or "")
        width = getattr(parent, "width", None) if parent is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return self._width_is_ascending(width)
        return self._range_is_ascending(getattr(node, "bit_range", None))

    def _dst_ir_bit(self, dst_node, dst_id: str, want_bit: int, ir) -> int:
        if is_whole_bus_node(dst_node):
            return physical_to_lsb_offset(dst_node, want_bit)
        if ir.width == 1:
            return 0
        width = node_width(dst_node)
        if width == 1:
            parent = self.graph.get_node(getattr(dst_node, "parent", "") or "")
            pos = getattr(dst_node, "parent_bit_start", None)
            return physical_to_lsb_offset(
                parent, pos if pos is not None else want_bit)
        if self._slice_is_ascending(dst_node):
            return (width or ir.width or 1) - 1 - want_bit
        return want_bit

    def _target_lsb_offset(self, node_id: str, bit: int) -> int:
        node = self.graph.get_node(node_id)
        if node is None:
            return bit
        if is_whole_bus_node(node):
            return physical_to_lsb_offset(node, bit)
        parent = self.graph.get_node(getattr(node, "parent", "") or "")
        if parent is not None and is_whole_bus_node(parent):
            start = getattr(node, "parent_bit_start", None)
            return physical_to_lsb_offset(
                parent, int(start) if start is not None else bit)
        rel = self._rel_bit(node_id, bit)
        return bit if rel is None else rel

    def _rel_bit(self, node_id: str, bit: int) -> int | None:
        return semantic_rel_bit(self.graph, node_id, bit)

    @staticmethod
    def _edge_has_provenance(edge) -> bool:
        return (getattr(edge, "source", None) is not None
                or getattr(edge, "src_end", None) is not None
                or bool(getattr(edge, "expression", "") or ""))

    def _has_array_endpoint(self, edge) -> bool:
        for endpoint in (getattr(edge, "src", ""), getattr(edge, "dst", "")):
            node = self.graph.get_node(endpoint)
            if node is not None and (node.extra or {}).get("array_element"):
                return True
        return False

    def _edge_expression_ir(self, edge):
        ir, _kind = self._edge_ir_disposition(edge)
        return ir

    def _edge_ir_disposition(self, edge):
        """Return (ir, kind): accepted IR or explicit legacy/unsupported kind."""
        # P215.5: a legacy-IR snapshot never yields exact expression mapping.
        if getattr(self.graph, "legacy_expression_ir", False):
            return None, "legacy_expression_mapping"
        eid = getattr(edge, "expr_id", "")
        if not eid:
            return None, "legacy_expression_mapping"
        store = getattr(self.graph, "expression_store", None)
        if store is None:
            return None, "legacy_expression_mapping"
        try:
            expr = store.get(eid)
        except KeyError:
            return None, "legacy_expression_mapping"
        if not self._edge_has_provenance(edge):
            return None, "unsupported_expression_mapping"
        if self._has_array_endpoint(edge):
            return None, "unsupported_expression_mapping"
        node = expr
        while node.op == "Cast" and node.children:
            node = node.children[0]
        if node.op not in _ACCEPTED_IR_OPS:
            return None, "legacy_expression_mapping"
        return expr, None

    @staticmethod
    def _ir_root(ir):
        node = ir
        while node.op == "Cast" and node.children:
            node = node.children[0]
        return node

    @staticmethod
    def _same_source_signal(left: str, right: str) -> bool:
        from ..bit_mapping import _matches
        return bool(_matches(left, right))

    @staticmethod
    def _is_single_source_op(op: str) -> bool:
        return op == "SignalRef" or op == "Slice"

    @staticmethod
    def _ir_source_name(root) -> str:
        if root.op == "SignalRef":
            return root.signal
        if (root.op == "Slice" and root.children
                and root.children[0].op == "SignalRef"):
            return root.children[0].signal
        return ""

    def _edge_source_bounds(self, edge):
        src_end = getattr(edge, "src_end", None)
        if isinstance(src_end, BitRef):
            return int(src_end.index), int(src_end.index)
        if isinstance(src_end, RangeRef):
            return (min(int(src_end.msb), int(src_end.lsb)),
                    max(int(src_end.msb), int(src_end.lsb)))
        src_info = getattr(edge, "source", None)
        src_node = self.graph.get_node(edge.src)
        if (src_info is not None and src_node is not None
                and not is_whole_bus_node(src_node)):
            start = getattr(src_info, "bit_start", None)
            end = getattr(src_info, "bit_end", None)
            if start is not None and end is not None:
                return min(int(start), int(end)), max(int(start), int(end))
        return None

    def _ir_source_matches_edge(self, edge, root) -> bool:
        src_info = getattr(edge, "source", None)
        if src_info is None:
            return True
        source_name = getattr(src_info, "signal", "") or ""
        ir_name = self._ir_source_name(root)
        if (source_name and ir_name
                and not self._same_source_signal(ir_name, source_name)):
            return False
        return True

    def _ir_input_in_range(self, root, pos: int, bounds) -> bool:
        if root.op == "Slice":
            if root.bit_range is None:
                return True
            lo, hi = sorted(root.bit_range)
            if not lo <= pos <= hi:
                return False
        elif bounds is not None:
            return False
        if bounds is not None:
            return bounds[0] <= pos <= bounds[1]
        return True

    def _ir_matches_edge_source(self, edge, ir, mapped) -> bool:
        root = self._ir_root(ir)
        if not self._is_single_source_op(root.op):
            return True
        if not self._ir_source_matches_edge(edge, root):
            return False
        bounds = self._edge_source_bounds(edge)
        if bounds is not None:
            lo, hi = bounds
            for bit in mapped:
                if not lo <= int(bit.bit) <= hi:
                    return False
        return True

    def _ir_matches_edge_input(self, edge, ir, src_is_bus: bool,
                               src_bit: int) -> bool:
        root = self._ir_root(ir)
        if not self._is_single_source_op(root.op):
            return True
        if not self._ir_source_matches_edge(edge, root):
            return False
        pos = src_bit if src_is_bus else self._rel_bit(edge.src, src_bit)
        if pos is None:
            return False
        return self._ir_input_in_range(root, pos, self._edge_source_bounds(edge))

    def _plain_source_edge(self, edge) -> bool:
        """True for direct copies: no IR, literal, or plain SignalRef/Slice."""
        if not getattr(edge, "expr_id", ""):
            return True
        ir = self._edge_expression_ir(edge)
        if ir is None:
            source = getattr(edge, "source", None)
            op = getattr(source, "op", "") if source is not None else ""
            return op in ("", None)
        op = self._ir_root(ir).op
        return op == "SignalRef" or op == "Slice" or op == "Cast"

    def _source_fastpath(self, edge, src_node, dst_layout):
        from .query_provenance import classify_node
        if (src_node is not None and dst_layout.precision == "bit"
                and (self._plain_source_edge(edge)
                     or src_node.kind == NodeKind.CONST)):
            if src_node.kind == NodeKind.CONST:
                return [edge.src]
            src_layout = classify_node(self.graph, src_node)
            if src_layout.precision in ("bit", "constant"):
                return [edge.src]
        return None

    @staticmethod
    def _source_bus_ids(mapped, src_node, base: str):
        if src_node is None:
            return None
        return [f"{base}[{lsb_offset_to_physical(src_node, b.bit)}]"
                for b in mapped]

    def _canonical_mapped_ids(self, src_node, src_is_bus, base, mapped,
                              dst_id):
        from .constant_fold import is_scalar_whole_bit
        if (src_node is not None and mapped
                and is_scalar_whole_bit(self.graph, src_node.id)
                and is_scalar_whole_bit(self.graph, dst_id)):
            return [src_node.id]
        if not src_is_bus:
            return [f"{base}[{b.bit}]" for b in mapped]
        return self._source_bus_ids(mapped, src_node, base)

    @staticmethod
    def _merge_folded_ids(ids, folded, ir):
        root_op = ExprBitMapper._ir_root(ir).op
        if root_op in _XOR_OPS:
            return ids
        folded = _drop_identity_constants(root_op, folded)
        zero, ones = _constant_flags(folded)
        if root_op == "And" and zero:
            return [_CONST_ZERO_ID]
        if root_op == "Or" and ones:
            return [_CONST_ONE_ID]
        return _merge_ids(ids, folded)

    def _map_source_ir(self, edge, src_node, dst_node, dst_id, want_bit,
                       src_is_bus):
        ir, kind = self._edge_ir_disposition(edge)
        if ir is None:
            return None, kind
        ir_bit = self._dst_ir_bit(dst_node, dst_id, want_bit, ir)
        from ..bit_mapping import output_source_bits_outcome
        mapped, folded = output_source_bits_outcome(ir, ir_bit, edge.src)
        if mapped is None:
            return None, "unsupported_expression_mapping"
        if not self._ir_matches_edge_source(edge, ir, mapped):
            return None, "unsupported_expression_mapping"
        base = self._bit_base(edge.src)
        if base is None and (mapped or folded):
            return None, "unsupported_expression_mapping"
        ids = self._canonical_mapped_ids(
            src_node, src_is_bus, base, mapped, dst_id)
        if ids is None:
            return None, "unsupported_expression_mapping"
        ids = self._with_constants(ir, ir_bit, ids)
        return self._merge_folded_ids(ids, folded, ir), None

    @staticmethod
    def _with_constants(ir, ir_bit, ids):
        """Fold literal operands into the mapped source ids (bitwise binaries).

        ``x & 0`` is the constant zero (the signal is not a dependency);
        ``x | 1`` is the constant one; bitwise identity literals are dropped.
        """
        from ..bit_mapping import constant_bits
        consts = constant_bits(ir, ir_bit)
        if consts is None:
            return ids
        root = ExprBitMapper._ir_root(ir)
        zero, ones = _constant_flags(consts)
        if root.op == "And" and zero:
            return [_CONST_ZERO_ID]
        if root.op == "Or" and ones:
            return [_CONST_ONE_ID]
        consts = _drop_identity_constants(root.op, consts)
        if not consts or root.op in _XOR_OPS:
            return ids
        return _merge_ids(ids, consts)

    def _expr_source_bits_outcome(self, edge, dst_id: str, want_bit: int):
        """Return (mapped ids | None, unknown kind | None) for source mapping."""
        src_node = self.graph.get_node(edge.src)
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None, "unresolved_layout"
        from .query_provenance import classify_node
        dst_layout = classify_node(self.graph, dst_node)
        fast = self._source_fastpath(edge, src_node, dst_layout)
        if fast is not None:
            return fast, None
        return self._map_source_ir(
            edge, src_node, dst_node, dst_id, want_bit,
            self._source_is_bus(src_node))

    def _expr_source_bits(self, edge, dst_id: str, want_bit: int):
        """Legacy list-only adapter: folded constants are dropped."""
        mapped, _kind = self._expr_source_bits_outcome(edge, dst_id, want_bit)
        if mapped is None:
            return None
        from .constant_fold import is_constant_id
        return [sid for sid in mapped if not is_constant_id(sid)]

    @staticmethod
    def _source_is_bus(src_node) -> bool:
        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        return is_whole_bus_node(src_node) or src_array

    @staticmethod
    def _src_ir_bit(src_node, src_bit: int) -> int:
        if src_node is not None and is_whole_bus_node(src_node):
            return physical_to_lsb_offset(src_node, src_bit)
        return src_bit

    @staticmethod
    def _dst_bits_from_mapped(dst_id: str, dst_node, dst_w: int, mapped):
        return [f"{dst_id}[{lsb_offset_to_physical(dst_node, b)}]"
                for b in mapped if 0 <= b < dst_w]

    def _expr_dst_bits_outcome(self, edge, src_bit: int):
        """Return (mapped ids | None, unknown kind | None) for load mapping."""
        dst_id = edge.dst
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None, "unresolved_layout"
        from .query_provenance import classify_node
        dst_layout = classify_node(self.graph, dst_node)
        if dst_layout.precision == "bit" and self._bit_dst_shortcut(edge):
            return [dst_id], None
        return self._map_ir_dst_bits(edge, dst_id, dst_node, dst_layout, src_bit)

    def _bit_dst_shortcut(self, edge) -> bool:
        """A bit destination may shortcut only for a direct/plain copy.

        P222 A07: an accepted expression IR — e.g. `a & 1'b0` — must map
        through the IR; a bus source with a symbolic `a[Q]` slice must map too.
        But a direct whole-signal reference IR (`y = data_out`, possibly cast)
        is a plain copy and keeps the pre-P222 exact bit shortcut; otherwise an
        unrelated truncating copy poisons a bit node's profile precision.
        """
        if not getattr(edge, "expr_id", ""):
            return True
        if self._is_signal_ref_copy(edge):
            return True
        if not self._plain_source_edge(edge):
            return False
        return not self._source_is_bus(self.graph.get_node(edge.src))

    def _is_signal_ref_copy(self, edge) -> bool:
        """True when the edge IR root (after Cast) is a plain SignalRef."""
        eid = getattr(edge, "expr_id", "")
        store = getattr(self.graph, "expression_store", None)
        if not eid or store is None:
            return False
        try:
            expr = store.get(eid)
        except KeyError:
            return False
        return self._ir_root(expr).op == "SignalRef"

    def _map_ir_dst_bits(self, edge, dst_id, dst_node, dst_layout, src_bit):
        """Map a source bit through the edge's accepted expression IR."""
        dst_w = node_width(dst_node) or 0
        src_node = self.graph.get_node(edge.src)
        src_is_bus = self._source_is_bus(src_node)
        ir, kind = self._edge_ir_disposition(edge)
        if ir is None:
            return None, kind
        if not self._ir_matches_edge_input(edge, ir, src_is_bus, src_bit):
            return None, "unsupported_expression_mapping"
        from ..bit_mapping import input_output_bits
        mapped = input_output_bits(ir, edge.src, self._src_ir_bit(src_node, src_bit))
        if mapped is None:
            return None, "unsupported_expression_mapping"
        mapped = self._drop_constant_output_bits(ir, mapped)
        if dst_layout.precision == "bit":
            # A bit destination names itself; the IR outcome decides presence
            # (empty mapping = no dependency), not an extra ``[b]`` suffix.
            return ([dst_id] if mapped else []), None
        return self._dst_bits_from_mapped(dst_id, dst_node, dst_w, mapped), None

    @staticmethod
    def _drop_constant_output_bits(ir, bits):
        """Drop output bits a bitwise 0/1 operand forces to a literal.

        ``a & 0`` has no output depending on ``a``; ``a | 1`` likewise.  Identity
        literals (``&1``/``|0``) keep the mapped output.
        """
        from ..bit_mapping import constant_bits
        root = ExprBitMapper._ir_root(ir)
        keep = []
        for b in bits:
            consts = constant_bits(ir, b)
            flags = _constant_flags(consts) if consts is not None else None
            if flags is not None:
                zero, ones = flags
                if root.op == "And" and zero:
                    continue
                if root.op == "Or" and ones:
                    continue
            keep.append(b)
        return keep

    def _expr_dst_bits(self, edge, src_bit: int):
        mapped, _kind = self._expr_dst_bits_outcome(edge, src_bit)
        return mapped

    @staticmethod
    def _copy_source_bounds(edge, src_info, src_node, src_w, src_array):
        if src_array:
            return source_bit_range(edge, src_node, src_array, src_w)
        src_end = getattr(edge, "src_end", None)
        if isinstance(src_end, (RangeRef, BitRef)):
            return source_bit_range(edge, src_node, src_array, src_w)
        if not isinstance(src_end, SignalRef):
            return None
        if src_node is None:
            return None
        return source_bit_range(edge, src_node, src_array, src_w)

    @staticmethod
    def _copy_source_participates(edge, src_node, dst_node, src_w, src_array,
                                  bounds, dst_physical_bit) -> bool:
        lo, hi = bounds
        rel = physical_to_lsb_offset(dst_node, dst_physical_bit)
        signed = (is_whole_bus_node(src_node) or src_array) and bool(
            getattr(src_node, "is_signed", False))
        if src_w == 1:
            return rel == 0 or signed
        phys = source_physical_bit(edge, src_node, src_array, rel)
        return lo <= phys <= hi or signed

    @staticmethod
    def copy_source_covers_bit(edge, src_node, dst_node,
                               dst_physical_bit: int):
        # P222 A06a: the copy-range heuristic is meaningless for an edge that
        # carries an expression IR.  Returning False there would silently drop
        # the parent-bus candidate before the IR mapping can report unknown.
        # Proven False is reserved for IR-less direct copies (zero/truncation
        # fill is a graph fact for those).
        if getattr(edge, "expr_id", ""):
            return None
        src_info = getattr(edge, "source", None)
        if src_info is None or src_node is None or dst_node is None:
            return None
        src_w = node_width(src_node)
        if src_w is None:
            return None
        src_array = bool((src_node.extra or {}).get("array_element"))
        bounds = ExprBitMapper._copy_source_bounds(
            edge, src_info, src_node, src_w, src_array)
        if bounds is None:
            return None
        return ExprBitMapper._copy_source_participates(
            edge, src_node, dst_node, src_w, src_array, bounds,
            dst_physical_bit)


class _GraphBitMapper(ExprBitMapper):
    """Bind ExprBitMapper helpers to a graph without a SignalTracer."""

    def __init__(self, graph):
        self.graph = graph

    def _rel_bit(self, node_id: str, bit: int) -> int | None:
        return semantic_rel_bit(self.graph, node_id, bit)


def _mapped_source_is_member_source(graph, edge_src: str, source_base: str,
                                    sid: str, mapper) -> bool:
    base = mapper._bit_base(sid)
    if base is not None and base == source_base:
        return True
    node = graph.get_node(sid)
    if node is None:
        return canonical_child_id(source_base, sid)
    seen = set()
    while node is not None:
        if node.id == edge_src:
            return True
        parent = getattr(node, "parent", None)
        if not parent or parent in seen:
            return False
        seen.add(parent)
        node = graph.get_node(parent)
    return False


def _member_source_scan(graph, mapper, edge, source_base: str,
                        lo: int, hi: int) -> bool | None:
    unknown = False
    for bit in range(lo, hi + 1):
        mapped, kind = mapper._expr_source_bits_outcome(edge, edge.dst, bit)
        if mapped is None:
            unique = kind or "legacy_expression_mapping"
            if unique in ("legacy_expression_mapping", "unsupported_expression_mapping"):
                unknown = True
            else:
                unknown = True
            continue
        if any(_mapped_source_is_member_source(
                graph, edge.src, source_base, sid, mapper) for sid in mapped):
            return True
    return None if unknown else False


def _const_member_participates(graph, edge, member_node) -> bool:
    prefix = member_node.id + "["
    has_child = False
    for dst in graph.successors(edge.src):
        if dst[:len(prefix)] == prefix:
            return True
        node = graph.get_node(dst)
        if node is not None and (node.extra or {}).get("concat_materialized"):
            has_child = True
    return not has_child


def packed_member_source_participates(graph, edge, member_node) -> bool | None:
    if member_node is None or not (member_node.extra or {}).get("packed_member"):
        return None
    start = getattr(member_node, "parent_bit_start", None)
    end = getattr(member_node, "parent_bit_end", None)
    if start is None or end is None:
        return None
    src_node = graph.get_node(edge.src)
    if src_node is not None and src_node.kind == NodeKind.CONST:
        return _const_member_participates(graph, edge, member_node)
    mapper = _GraphBitMapper(graph)
    source_base = mapper._bit_base(edge.src)
    if source_base is None:
        return None
    lo, hi = sorted((int(start), int(end)))
    return _member_source_scan(graph, mapper, edge, source_base, lo, hi)


def _has_exact_direct_member_fact(graph, member) -> bool:
    """True when ``member`` has an independently proven exact DRIVER fact.

    M2 direct-member precedence: an exact direct member/structural-child edge
    targeting this member makes a whole-parent coarse assignment redundant for
    the member, so it is not an undecidable parent mapping.
    """
    from ..semantic.driver_contract import get_resolved_driver
    member_id = getattr(member, "id", None)
    if not member_id:
        return False
    for src in graph.predecessors(member_id):
        for edge in graph.get_edges(src, member_id):
            if edge.kind != EdgeKind.DRIVER:
                continue
            driver = get_resolved_driver(edge)
            if driver is not None and not driver.unsupported:
                return True
    return False


def _source_owner(node_id: str) -> str:
    cut = -1
    for index, char in enumerate(node_id):
        if char == ".":
            cut = index
    return node_id[:cut] if cut >= 0 else node_id


def _direct_member_edges(graph, member):
    from ..semantic.driver_contract import get_resolved_driver
    parent = getattr(member, "parent", None)
    out = []
    for src in graph.predecessors(member.id):
        if src == parent:
            continue
        for edge in graph.get_edges(src, member.id):
            if edge.kind != EdgeKind.DRIVER:
                continue
            driver = get_resolved_driver(edge)
            if driver is not None and not driver.unsupported:
                out.append((src, edge))
    return out


def _packed_member_parent_mapping_unknown(graph, member) -> bool:
    parent = getattr(member, "parent", None)
    if not parent or parent not in graph:
        return False
    direct = _direct_member_edges(graph, member)
    for src in graph.predecessors(parent):
        for edge in graph.get_edges(src, parent):
            if (edge.kind == EdgeKind.DRIVER
                    and packed_member_source_participates(
                        graph, edge, member) is None):
                # Suppress only when the direct fact is the same assignment
                # (same source owner); a distinct undecidable parent remains.
                prefix = src + "."
                if any(_source_owner(dsrc) == src
                       or dsrc[:len(prefix)] == prefix
                       for dsrc, _de in direct):
                    continue
                return True
    return False


def packed_member_unknown_parent(graph, node_id: str) -> str | None:
    """Parent id when a node/member ancestor has an undecidable member mapping."""
    node = graph.get_node(node_id)
    seen = set()
    while node is not None and node.id not in seen:
        seen.add(node.id)
        if (node.extra or {}).get("packed_member"):
            if _packed_member_parent_mapping_unknown(graph, node):
                return getattr(node, "parent", None)
            return None
        node = graph.get_node(getattr(node, "parent", None) or "")
    return None


def packed_member_has_unknown_parent_mapping(graph, node_id: str) -> bool:
    node = graph.get_node(node_id)
    seen = set()
    while node is not None and node.id not in seen:
        seen.add(node.id)
        if (node.extra or {}).get("packed_member"):
            return _packed_member_parent_mapping_unknown(graph, node)
        node = graph.get_node(getattr(node, "parent", None) or "")
    return False
