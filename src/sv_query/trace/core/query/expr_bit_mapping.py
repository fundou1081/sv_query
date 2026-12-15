"""Expression-level bit mapping helpers (P204.7.6)."""
from __future__ import annotations

from ..graph.conditional_branch import is_conditional_branch
from ..graph.endpoints import BitRef, RangeRef, SignalRef
from ..graph.models import EdgeKind, NodeKind, TraceNode
from ..graph.typed_parent import marker_matches_parent
from .bit_algebra import (
    const_bit_id,
    is_ternary_branch_edge,
    lsb_offset_to_physical,
    node_width,
    parse_const_token,
    physical_to_lsb_offset,
)


def has_typed_child_from(graph, node_id: str, parent_edge, *,
                         parent: str | None = None) -> bool:
    """A typed bit child represents this exact coarse parent edge."""
    for src in graph.predecessors(node_id):
        if src in (node_id, parent):
            continue
        for edge in graph.get_edges(src, node_id):
            if (edge.kind == EdgeKind.DRIVER
                    and marker_matches_parent(edge.extra, parent_edge)):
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
    """Bounds of a non-whole selected source, including bridge bit nodes.

    Bridge/port bit nodes may lack ``parent_bit_start`` metadata; their
    selection is still carried by the source node's own bit range
    (``SignalSource.bit_start/bit_end``). Whole-bus nodes ignore that field
    because legacy generate metadata can hold an unrelated genvar index.
    """
    if src_node is not None and not is_whole_bus_node(src_node):
        start = getattr(src_info, "bit_start", None)
        end = getattr(src_info, "bit_end", None)
        if start is not None and end is not None:
            return min(int(start), int(end)), max(int(start), int(end))
    return _node_physical_bounds(src_node, fallback_width)


def source_bit_range(edge, src_node, src_array: bool, src_w: int):
    """Physical packed-index bounds of the source selected by ``edge.src_end``.

    BitRef/RangeRef endpoints carry an explicit selection. Whole SignalRef
    endpoints (including generate paths whose legacy ``source`` metadata holds
    a genvar index) use the source node's declared layout.
    """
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
    """Map an LSB-based offset on the selected source to its declared index."""
    if src_array:
        return pos
    offset = _endpoint_source_offset(edge, pos)
    if offset is not None:
        return offset
    if src_node is None:
        return pos
    return _node_source_offset(
        src_node, getattr(edge, "source", None), pos)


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
    """Declared packed index of the selected source's sign bit (MSB)."""
    index = _endpoint_sign_bit(edge)
    if index is None and src_node is not None:
        index = _node_sign_bit(src_node)
    return max(0, (src_w or 1) - 1) if index is None else index




class ExprBitMapper:
    """Mixin: expression IR → source/destination bit ids (requires self.graph)."""

    _EXPR_SAME_INDEX = frozenset({
        "BinaryAnd", "BinaryOr", "BinaryXor", "BinaryXnor",
        "And", "Or", "Xor", "Xnor",
        "Not", "BitwiseNot", "LogicalNot", "UnaryBitwiseNot",
        # [iter_295 / PLAN P7.1] 直接拷贝 assign y = a（无 op 元数据）
        "DirectCopy",
        # [iter_306 / PLAN P13.5] 三元分支（c ? a : b 的 a/b 边）
        "TernaryBranch",
    })

    _EXPR_PREFIX = frozenset({
        "Add", "Subtract", "Multiply", "Power", "UnaryMinus", "UnaryPlus",
    })

    _EXPR_SHIFT = frozenset({
        "LogicalShiftLeft", "LogicalShiftRight",
        "ArithmeticShiftLeft", "ArithmeticShiftRight",
    })

    def _bit_base(self, node_id: str) -> str:
        """`top.a[7:4]` / `top.a[3]` → `top.a`；普通总线/array 元素原样返回。"""
        import re as _re

        node = self.graph.get_node(node_id)
        if node is not None and (node.extra or {}).get("array_element"):
            return node_id  # mem[1] 是完整元素，`[1]` 不是位索引
        m = _re.match(r"^(.*)\[\d+(?::\d+)?\]$", node_id)
        return m.group(1) if m else node_id

    def _slice_is_ascending(self, node) -> bool:
        """Direction of the *parent declaration* (graph normalizes slice bounds)."""
        parent = self.graph.get_node(getattr(node, "parent", "") or "")
        width = getattr(parent, "width", None) if parent is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return int(width[0]) < int(width[1])
        bit_range = getattr(node, "bit_range", None) or ""
        match = __import__("re").match(r"^\[(\d+):(\d+)\]$", bit_range)
        return bool(match and int(match.group(1)) < int(match.group(2)))

    def _dst_ir_bit(self, dst_node, dst_id: str, want_bit: int, ir) -> int:
        """Map a destination query bit onto the IR root's LSB-based offset."""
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
        """Destination-relative LSB offset for a target bit query."""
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
        return self._rel_bit(node_id, bit)

    def _literal_bits_at(self, node_id: str, bit: int) -> list[str]:
        """[iter_296 / PLAN P8.1] 目标位依赖的**字面量位**（常量没有源边）。

        处理两类表达式：
          - 拼接里的字面量段：`{a, 4'h0}` → s[1] 依赖 1'b0
          - 位运算里的单个常量操作数：`a & 4'hF` → s[1] 依赖 1'b1
        """
        import re as _re

        node = self.graph.get_node(node_id)
        if node is None:
            return []
        target = self._target_lsb_offset(node_id, bit)
        out = []
        for src in self.graph.predecessors(node_id):
            edge = self.graph.get_edge(src, node_id)
            if edge is None or edge.kind != EdgeKind.DRIVER:
                continue
            expr = (getattr(edge, "expression", "") or "").strip()
            if expr.startswith("{") and expr.endswith("}"):
                items = self._concat_items(edge, node_id)
                if not items:
                    continue
                for item in items:
                    if (item.get("literal")
                            and item["start"] <= target < item["start"] + item["width"]):
                        # 拼接内字面量自决定宽度：不做符号扩展（SV 语义）
                        out.append(const_bit_id(
                            item["value"], item["width"], target - item["start"]))
                continue
            if _re.search(r"[&|^]", expr) and not _re.search(r"&&|\|\|", expr):
                toks = _re.findall(r"-?\d+'[sS]?[bdhoBDHO][0-9a-fA-F_]+", expr)
                if len(toks) == 1:
                    parsed = parse_const_token(toks[0])
                    if parsed is not None:
                        out.append(const_bit_id(
                            parsed[0], parsed[1], target, parsed[2]))
        return out

    def _node_any(self, node_id: str):
        """图节点或**虚拟常量位节点**（查询层临时节点，不写图）。"""
        node = self.graph.get_node(node_id)
        if node is not None:
            return node
        import re as _re

        if _re.match(r"^1'b[01]$", node_id):
            return TraceNode(id=node_id, name=node_id, module="",
                             kind=NodeKind.CONST, width=(0, 0))
        return None

    def _const_node_bits(self, node_id: str, expression: str = ""):
        """CONST 节点 → (value, width, signed)；非 CONST/不可解析 → None。

        图里的常量 id 会被规范化为无符号二进制（`4'shF` → `4'b1111`），
        所以优先用**边的原始表达式**（若它本身就是一个字面量）恢复 signed。
        """
        node = self.graph.get_node(node_id)
        if node is None or node.kind != NodeKind.CONST:
            return None
        expr = (expression or "").strip()
        if expr:
            parsed = parse_const_token(expr)
            if parsed is not None:
                return parsed
        parsed = parse_const_token(node.id)
        if parsed is None:
            parsed = parse_const_token(getattr(node, "name", "") or "")
        return parsed

    def _concat_items(self, edge, dst_id: str):
        """[iter_295 / PLAN P7.2] 解析 `{a, b[3:0], ...}` 的位段布局。

        返回 [{name, base, lo, width, start}]（start = 在 dst 中的起始位，
        LSB 对齐：最右操作数占 start=0）；无法解析（字面量/嵌套/未知宽度）→ None。
        """
        import re as _re

        expr = (getattr(edge, "expression", "") or "").strip()
        if not (expr.startswith("{") and expr.endswith("}")):
            return None
        body = expr[1:-1]
        if "{" in body or "}" in body:
            return None  # 嵌套拼接：v1 不处理
        parts = [p.strip() for p in body.split(",")]
        module = dst_id.rsplit(".", 1)[0] if "." in dst_id else ""

        items = []
        for part in parts:
            lit = parse_const_token(part)
            if lit is not None:
                value, width, signed = lit
                items.append({"name": None, "literal": True, "value": value,
                              "signed": signed, "base": None, "lo": 0, "width": width})
                continue
            m = _re.match(r"^([A-Za-z_]\w*)(?:\[(\d+)(?::(\d+))?\])?$", part)
            if not m:
                return None  # 其他表达式：不处理（避免猜宽度）
            name, hi_s, lo_s = m.group(1), m.group(2), m.group(3)
            full = f"{module}.{name}" if module else name
            if full not in self.graph.nodes():
                full = edge.src if edge.src.rsplit(".", 1)[-1] == name else None
            if full is None or full not in self.graph.nodes():
                return None
            if hi_s is None:
                lo, width = 0, node_width(self.graph.get_node(full))
            elif lo_s is None:
                lo, width = int(hi_s), 1
            else:
                hi, lo = int(hi_s), int(lo_s)
                lo, width = min(hi, lo), abs(hi - lo) + 1
            if not width:
                return None
            items.append({"name": name, "literal": False, "value": None,
                          "base": full, "lo": lo, "width": width})

        start = 0
        for item in reversed(items):  # 最右操作数在低位
            item["start"] = start
            start += item["width"]
        return items

    @staticmethod
    def _direct_copy_op(edge) -> str | None:
        """[iter_295 / PLAN P7.1] 无运算符但表达式就是源信号本身 → 直接拷贝。

        `assign y = a;` 的 DRIVER 边没有 `source.op`，但 `expression == "a"`
        （源短名）。这种边可以安全地按同索引做位映射。
        """
        expr = (getattr(edge, "expression", "") or "").strip()
        if not expr:
            return None
        short = edge.src.rsplit(".", 1)[-1]
        return "DirectCopy" if expr == short else None

    @staticmethod
    def _copy_source_bounds(edge, src_info, src_node, src_w, src_array):
        """Bounds for a direct/slice whole-source copy, else None.

        Uses the same endpoint-keyed layout resolver as bit mapping; the
        legacy ``source`` metadata is consulted only to tell a direct copy
        apart from an expression with a whole SignalRef endpoint.
        """
        if src_array:
            return source_bit_range(edge, src_node, src_array, src_w)
        src_end = getattr(edge, "src_end", None)
        if isinstance(src_end, (RangeRef, BitRef)):
            return source_bit_range(edge, src_node, src_array, src_w)
        if not isinstance(src_end, SignalRef):
            return None
        if getattr(src_info, "bit_start", None) is None:
            if ExprBitMapper._direct_copy_op(edge) is None:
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
        """Whether a direct/slice copy source semantically participates in a bit.

        None for operators that are not whole/slice copies (callers stay
        conservative). Mapped bits and signed fills depend on the source;
        unsigned zero fill past the source MSB does not.
        """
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

    def _has_array_endpoint(self, edge) -> bool:
        for endpoint in (getattr(edge, "src", ""), getattr(edge, "dst", "")):
            node = self.graph.get_node(endpoint)
            if node is not None and (node.extra or {}).get("array_element"):
                return True
        return False

    @staticmethod
    def _edge_has_provenance(edge) -> bool:
        """True when the edge carries its own expression/source/endpoint data.

        Assignment IR is attached to every DRIVER edge entering the LHS
        target. A bit-expanded edge synthesized by a different assignment can
        inherit that expr_id while carrying no provenance of its own; applying
        the other assignment's IR would replace its real source bit with the
        IR operand.
        """
        return (getattr(edge, "source", None) is not None
                or getattr(edge, "src_end", None) is not None
                or bool(getattr(edge, "expression", "") or ""))

    def _edge_expression_ir(self, edge):
        eid = getattr(edge, "expr_id", "")
        if not eid:
            return None
        store = getattr(self.graph, "expression_store", None)
        if store is None:
            return None
        try:
            expr = store.get(eid)
        except KeyError:
            return None
        if not self._edge_has_provenance(edge):
            return None
        # Constant-only expressions still need the legacy constant/sign
        # extension path; IR bit mapping does not encode constant bits yet.
        if self._has_array_endpoint(edge):
            return None
        node = expr
        while node.op == "Cast" and node.children:
            node = node.children[0]
        # P198.5/P198.9/P198.11: shifts plus parity-proven Slice/Cast/Ternary/Concat.
        # Array-element endpoints stay legacy.
        if node.op not in ("ShiftLeft", "ShiftRight", "ShiftLeftArithmetic",
                           "ShiftRightArithmetic", "Slice", "Cast", "Ternary",
                           "Concat"):
            return None
        return expr

    @staticmethod
    def _source_bit_range(edge, src_node, src_array, src_w):
        return source_bit_range(edge, src_node, src_array, src_w)

    @staticmethod
    def _source_physical_bit(edge, src_node, src_array, pos):
        return source_physical_bit(edge, src_node, src_array, pos)

    def _same_index_source_bit(self, edge, src_node, src_array, src_is_bus,
                               src_w, lo, hi, pos):
        """Direct/same-index operand bit: zero/sign extension past source MSB."""
        base = self._bit_base(edge.src)
        signed = src_is_bus and bool(getattr(src_node, "is_signed", False))
        if src_w == 0:
            return []
        if src_w == 1:
            if pos == 0:
                return [f"{base}[{lo}]"]
            sign = source_sign_bit(edge, src_node, src_w)
            return [f"{base}[{sign}]"] if signed else ["1'b0"]
        bit = source_physical_bit(edge, src_node, src_array, pos)
        if bit < lo or bit > hi:
            sign = source_sign_bit(edge, src_node, src_w)
            return [f"{base}[{sign}]"] if signed else ["1'b0"]
        return [f"{base}[{bit}]"]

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
        """Single-source IR must describe this edge's own operand selection.

        A target-wide expr_id can belong to a different assignment on the same
        target.  For unambiguous single-source IR forms, compare the operand
        identity and the mapped source bits with the edge's own provenance.
        Multi-source IR (Ternary/Concat/shift) is intentionally left to its
        existing matrix.
        """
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
        """Single-source IR must contain the queried input bit of this edge."""
        root = self._ir_root(ir)
        if not self._is_single_source_op(root.op):
            return True
        if not self._ir_source_matches_edge(edge, root):
            return False
        pos = src_bit if src_is_bus else self._rel_bit(edge.src, src_bit)
        return self._ir_input_in_range(root, pos, self._edge_source_bounds(edge))

    def _expr_source_bits(self, edge, dst_id: str, want_bit: int) -> list[str] | None:
        """[iter_294 / PLAN P6.1] `s[i]` 依赖的**操作数位节点 id** 列表。

        `want_bit` 是**父总线内的绝对位索引**（位节点 s[3] → 3）。
        来源是总线时用绝对位；来源本身是位/切片节点时用节点内相对位。

        返回:
          - `None`  = 该运算符不做逐位映射（调用方回落总线）
          - `[]`    = 已知该位不依赖此操作数（如移位越界，直接跳过）
          - `[id…]` = 候选操作数位（可能不在图里，调用方过滤）
        """
        src_info = getattr(edge, "source", None)
        src_node = self.graph.get_node(edge.src)
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = node_width(dst_node) or 1
        src_w = node_width(src_node) or dst_w
        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        src_is_bus = is_whole_bus_node(src_node) or src_array

        ir = None if is_conditional_branch(edge) else self._edge_expression_ir(edge)
        if ir is not None:
            from ..bit_mapping import output_source_bits
            ir_bit = self._dst_ir_bit(dst_node, dst_id, want_bit, ir)
            mapped = output_source_bits(ir, ir_bit, edge.src)
            if mapped is None:
                return None  # IR exists: unknown must not fall back to legacy
            if self._ir_matches_edge_source(edge, ir, mapped):
                base = self._bit_base(edge.src)
                if src_is_bus:
                    # Whole-bus IR offsets are relative to the declared LSB.
                    return [f"{base}[{lsb_offset_to_physical(src_node, b.bit)}]"
                            for b in mapped]
                # Bit/slice source: SourceBit.bit is already the declared index
                # relative to the base signal (e.g. a[1] → 1, a[7:4] → 4..7).
                return [f"{base}[{b.bit}]" for b in mapped]

        abs_pos = want_bit
        rel_pos = self._rel_bit(dst_id, want_bit)
        dst_is_whole = is_whole_bus_node(dst_node)
        dst_lsb_pos = (physical_to_lsb_offset(dst_node, abs_pos) if dst_is_whole
                       else rel_pos)
        base = self._bit_base(edge.src)

        # 常量源：目标位统一用声明布局的 LSB 相对偏移
        const = self._const_node_bits(edge.src, getattr(edge, "expression", "") or "")
        if const is not None:
            value, cwidth, csigned = const
            if cwidth <= 0:
                cwidth = max(1, src_w or dst_w)
            return [const_bit_id(value, cwidth, dst_lsb_pos, csigned)]

        if src_info is None:
            return None
        op = (getattr(src_info, "op", "") or "").strip()
        if not op:
            op = self._direct_copy_op(edge)
            if op is None:
                if is_ternary_branch_edge(edge, src_info):
                    op = "TernaryBranch"
                else:
                    return None

        # [iter_297 / PLAN P9.2] 目标是位/切片节点时用节点内相对位（1 位源的广播：
        # clk → out[i] 的位索引是 0，而不是 i；否则会被误判成"加宽零扩展"）
        pos = dst_lsb_pos
        lo, hi = self._source_bit_range(edge, src_node, src_array, src_w)

        # 拼接表达式优先（操作数边可能是 op=Slice/Concat，expr 以 '{' 开头）
        items = self._concat_items(edge, dst_id)
        if items is not None:
            src_name = getattr(src_info, "signal", "") or ""
            dst_is_slice = (not dst_is_whole and dst_w > 1)
            pos = self._rel_bit(dst_id, abs_pos) if dst_is_slice else dst_lsb_pos
            for item in items:
                if item.get("literal"):
                    if item["start"] <= pos < item["start"] + item["width"]:
                        return [const_bit_id(item["value"], item["width"],
                                                   pos - item["start"])]
                    continue
                if item["name"] != src_name:
                    continue
                if not (item["start"] <= pos < item["start"] + item["width"]):
                    return []
                if item["width"] == 1:
                    return [f"{item['base']}[{item['lo']}]"]
                r = pos - item["start"]
                return [f"{item['base']}[{item['lo'] + r}]"]
            return None

        if op in self._EXPR_SAME_INDEX:
            if op == "TernaryBranch" and src_w != dst_w:
                return None
            # [iter_296 / PLAN P8.2] `a & 4'hF` 的高位：常量无符号零扩展 → 该位恒 0，
            # 信号操作数不是依赖（否则会像"污染"一样高估）。
            if op == "BinaryAnd":
                import re as _re

                toks = _re.findall(r"\d+'[sS]?[bdhoBDHO][0-9a-fA-F_]+",
                                   getattr(edge, "expression", "") or "")
                for tok in toks:
                    parsed = parse_const_token(tok)
                    # 只有**无符号**常量的零扩展才是恒 0；有符号常量符号扩展后仍依赖信号
                    if parsed is not None and not parsed[2] and parsed[1] <= pos:
                        return []
            return self._same_index_source_bit(
                edge, src_node, src_array, src_is_bus, src_w, lo, hi, pos)

        if op in self._EXPR_PREFIX:
            if src_w == 1:
                return [f"{base}[{lo}]"]
            top = min(hi, lo + pos)
            return [f"{base}[{b}]" for b in range(lo, top + 1)]

        if op in self._EXPR_SHIFT:
            k = getattr(src_info, "shift_amount", None)
            if k is None:
                return None
            left = op in ("LogicalShiftLeft", "ArithmeticShiftLeft")
            bit = pos - k if left else pos + k
            if bit < lo or bit > hi:
                return []
            return [f"{base}[{bit}]"]

        if op == "Slice":
            bit = self._source_physical_bit(edge, src_node, src_array, pos)
            if bit < lo or bit > hi:
                return []
            return [f"{base}[{bit}]"]

        if op == "Concat":
            items = self._concat_items(edge, dst_id)
            if items is None:
                return None
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                if not (item["start"] <= dst_lsb_pos < item["start"] + item["width"]):
                    return []  # 该位属于别的操作数（无依赖）
                r = dst_lsb_pos - item["start"]
                return [f"{item['base']}[{item['lo'] + r}]"]
            return None

        return None

    def _expr_dst_bits(self, edge, src_bit: int) -> list[str] | None:
        """[iter_294 / PLAN P6.2] `a[j]` 影响的**结果位节点 id** 列表（fanout 方向）。

        `src_bit` 是源信号在父总线内的绝对位索引；源本身是位/切片时用相对位。

        None = 该运算符不做逐位映射；[] = 已知不影响任何位（移位越界）；
        [id…] = 候选结果位（可能不在图里）。
        """
        dst_id = edge.dst
        if "[" in dst_id:
            return None
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = node_width(dst_node) or 0
        src_node = self.graph.get_node(edge.src)
        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        src_is_bus = is_whole_bus_node(src_node) or src_array
        ir = None if is_conditional_branch(edge) else self._edge_expression_ir(edge)
        if ir is not None and not self._ir_matches_edge_input(
                edge, ir, src_is_bus, src_bit):
            ir = None
        if ir is not None:
            from ..bit_mapping import input_output_bits
            if src_node is not None and "[" not in edge.src:
                ir_bit = physical_to_lsb_offset(src_node, src_bit)
            else:
                ir_bit = src_bit
            mapped = input_output_bits(ir, edge.src, ir_bit)
            if mapped is None:
                return None
            return [f"{dst_id}[{lsb_offset_to_physical(dst_node, b)}]"
                    for b in mapped if 0 <= b < dst_w]

        src_info = getattr(edge, "source", None)
        if src_info is None:
            return None
        op = (getattr(src_info, "op", "") or "").strip()
        if not op:
            op = self._direct_copy_op(edge)
            if op is None:
                if is_ternary_branch_edge(edge, src_info):
                    op = "TernaryBranch"
                else:
                    return None
        dst_id = edge.dst
        if "[" in dst_id:
            return None
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = node_width(dst_node) or 0
        src_node = self.graph.get_node(edge.src)
        src_w = node_width(src_node) or dst_w

        abs_pos = src_bit
        rel_pos = self._rel_bit(edge.src, src_bit)
        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        src_is_bus = ("[" not in edge.src) or src_array
        pos = abs_pos if src_is_bus else rel_pos

        items = self._concat_items(edge, dst_id)
        if items is not None:
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                if item["width"] == 1:
                    bit = item["start"]
                else:
                    r = pos
                    if not (0 <= r < item["width"]):
                        return []
                    bit = item["start"] + r
                if bit < 0 or bit >= dst_w:
                    return []
                return [f"{dst_id}[{bit}]"]
            return None

        if op in self._EXPR_SAME_INDEX:
            if op == "TernaryBranch" and src_w != dst_w:
                return None
            bit = 0 if src_w == 1 else pos
            if bit < 0 or bit >= dst_w:
                return []
            # [iter_297 / PLAN P9.2] signed 源的符号位驱动所有扩展高位
            signed = src_is_bus and bool(getattr(src_node, "is_signed", False))
            if signed and dst_w > src_w and bit == src_w - 1:
                return [f"{dst_id}[{b}]" for b in range(bit, dst_w)]
            return [f"{dst_id}[{bit}]"]

        if op in self._EXPR_PREFIX:
            start = max(0, pos)
            return [f"{dst_id}[{b}]" for b in range(start, dst_w)]

        if op in self._EXPR_SHIFT:
            k = getattr(src_info, "shift_amount", None)
            if k is None:
                return None
            left = op in ("LogicalShiftLeft", "ArithmeticShiftLeft")
            bit = pos + k if left else pos - k
            if bit < 0 or bit >= dst_w:
                return []
            return [f"{dst_id}[{bit}]"]

        if op == "Slice":
            bit = rel_pos
            if bit < 0 or bit >= dst_w:
                return []
            return [f"{dst_id}[{bit}]"]

        if op == "Concat":
            items = self._concat_items(edge, dst_id)
            if items is None:
                return None
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                r = src_bit - item["lo"]
                if not (0 <= r < item["width"]):
                    return []
                bit = item["start"] + r
                if bit < 0 or bit >= dst_w:
                    return []
                return [f"{dst_id}[{bit}]"]
            return None

        return None


class _GraphBitMapper(ExprBitMapper):
    """Bind ExprBitMapper helpers to a graph without a SignalTracer."""

    def __init__(self, graph):
        self.graph = graph

    def _rel_bit(self, node_id: str, bit: int) -> int:
        from .signal_traversal import SignalTraversal
        return SignalTraversal._rel_bit(self, node_id, bit)


def _mapped_source_is_member_source(graph, edge_src: str, source_base: str,
                                     sid: str, mapper) -> bool:
    if mapper._bit_base(sid) == source_base:
        return True
    node = graph.get_node(sid)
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
        mapped = mapper._expr_source_bits(edge, edge.dst, bit)
        if mapped is None:
            unknown = True
            continue
        if any(_mapped_source_is_member_source(
                graph, edge.src, source_base, sid, mapper) for sid in mapped):
            return True
    return None if unknown else False


def packed_member_source_participates(graph, edge, member_node) -> bool | None:
    """Whether one parent DRIVER source participates in a packed member range.

    True/False is a proven per-bit mapping; None keeps the legacy conservative
    behavior for unknown expression layouts.  A literal parent source is kept
    because its member value is a real whole-literal driver; precise member
    slicing still belongs to typed layout.
    """
    if member_node is None or not (member_node.extra or {}).get("packed_member"):
        return None
    start = getattr(member_node, "parent_bit_start", None)
    end = getattr(member_node, "parent_bit_end", None)
    if start is None or end is None:
        return None
    src_node = graph.get_node(edge.src)
    if src_node is not None and src_node.kind == NodeKind.CONST:
        return True
    mapper = _GraphBitMapper(graph)
    source_base = mapper._bit_base(edge.src)
    lo, hi = sorted((int(start), int(end)))
    return _member_source_scan(graph, mapper, edge, source_base, lo, hi)


def _packed_member_parent_mapping_unknown(graph, member) -> bool:
    parent = getattr(member, "parent", None)
    if not parent or parent not in graph:
        return False
    for src in graph.predecessors(parent):
        for edge in graph.get_edges(src, parent):
            if (edge.kind == EdgeKind.DRIVER
                    and packed_member_source_participates(
                        graph, edge, member) is None):
                return True
    return False


def packed_member_has_unknown_parent_mapping(graph, node_id: str) -> bool:
    """True when a node or its packed-member ancestor has an unknown mapping."""
    node = graph.get_node(node_id)
    seen = set()
    while node is not None and node.id not in seen:
        seen.add(node.id)
        if (node.extra or {}).get("packed_member"):
            return _packed_member_parent_mapping_unknown(graph, node)
        node = graph.get_node(getattr(node, "parent", None) or "")
    return False
