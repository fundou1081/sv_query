"""Pure bit/literal algebra helpers for signal queries (P204.7.6)."""
from __future__ import annotations


def declared_width_pair(node) -> tuple[int, int] | None:
    width = getattr(node, "width", None) if node is not None else None
    if not (isinstance(width, (tuple, list)) and len(width) >= 2):
        return None
    return int(width[0]), int(width[1])


def lsb_offset_to_physical(node, offset: int) -> int:
    """Map an LSB-based bit offset to a declared packed index."""
    width = getattr(node, "width", None) if node is not None else None
    if isinstance(width, (tuple, list)) and len(width) >= 2:
        msb, lsb = int(width[0]), int(width[1])
        if msb == lsb:
            return lsb
        return lsb + offset if msb > lsb else lsb - offset
    return offset


def physical_to_lsb_offset(node, bit: int) -> int:
    """Map a declared packed index to its LSB-based offset."""
    width = getattr(node, "width", None) if node is not None else None
    if isinstance(width, (tuple, list)) and len(width) >= 2:
        msb, lsb = int(width[0]), int(width[1])
        if msb == lsb:
            return 0
        return bit - lsb if msb > lsb else lsb - bit
    return bit


def node_width(node) -> int | None:
    w = getattr(node, "width", None)
    if isinstance(w, (tuple, list)) and len(w) >= 2:
        try:
            return abs(int(w[0]) - int(w[1])) + 1
        except (TypeError, ValueError):
            return None
    return None


def parse_const_token(token: str) -> tuple[int, int, bool] | None:
    """[iter_296/297] 解析常量字面量 → (value, width, signed)。

    支持 `4'hF` / `8'd255` / `4'b1010` / `3'o7` / `4'shF`（有符号）/
    `'0` / `'1` / 无宽度十进制（32 位）。signed 影响加宽时的扩展位。
    """
    import re as _re

    tok = (token or "").strip().replace("_", "")
    m = _re.match(r"^(-?)(\d+)'([sS]?)([bodhBODH])(-?[0-9a-fA-F]+)$", tok)
    if m:
        neg = m.group(1) == "-"
        width = int(m.group(2))
        signed = bool(m.group(3)) or neg
        base = {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(4).lower()]
        digits = m.group(5)
        if digits.startswith("-"):
            neg = not neg
            digits = digits[1:]
        try:
            value = int(digits, base)
        except ValueError:
            return None
        if neg:
            value = (-value) & ((1 << max(width, 1)) - 1)
        return value, width, signed
    m = _re.match(r"^'([01])$", tok)
    if m:
        return (0, 32, False) if m.group(1) == "0" else ((1 << 32) - 1, 32, False)
    m = _re.match(r"^(\d+)$", tok)
    if m:
        return int(m.group(1)), 32, False
    return None


def const_bit_id(value: int, width: int, pos: int, signed: bool = False) -> str:
    """常量第 `pos` 位的节点 id；越界时 signed → 符号位，否则 1'b0。"""
    if pos < 0:
        return "1'b0"
    if pos >= width:
        if signed and width > 0:
            return f"1'b{(value >> (width - 1)) & 1}"
        return "1'b0"
    return f"1'b{(value >> pos) & 1}"


def is_ternary_branch_edge(edge, src_info) -> bool:
    """[iter_306 / PLAN P13.5] `c ? a : b` 的分支操作数边（不是条件边）。

    条件存在 + 表达式含 `?:` + 源 op 为空 + 源名字出现在 `?` 之后的分支部分。
    """
    expr = (getattr(edge, "expression", "") or "")
    if not getattr(edge, "condition", "") or "?" not in expr or ":" not in expr:
        return False
    if src_info is None or (getattr(src_info, "op", "") or "").strip():
        return False
    name = getattr(src_info, "signal", "") or ""
    if not name:
        return False
    import re as _re

    after_q = expr.split("?", 1)[1]
    return _re.search(r"\b" + _re.escape(name) + r"\b", after_q) is not None


