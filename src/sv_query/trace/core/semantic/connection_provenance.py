"""P215.4e semantic connection provenance producer (M1).

Structured extraction of every instance-port connection descriptor from the
pyslang semantic AST.  This is the single producer; ``get_instance_connection``
is a thin compatibility wrapper over it.

The producer classifies an accepted structural shape (whole signal, static
part-select/slice, supported integer literal, concat/repeat, Conversion
wrapper, empty/unconnected, array element, static index) and marks everything
else explicit unresolved (operator/call/cast/ternary/dynamic select).  It never
synthesizes a ``base[?]`` string.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Callable

from pyslang import ast as _ast


class OperandKind(StrEnum):
    SIGNAL = "signal"
    LITERAL = "literal"
    RANGE = "range"
    ELEMENT = "element"


@dataclass
class ConnectionOperand:
    """One structural operand of a connection expression."""

    kind: OperandKind
    signal_name: str | None = None
    msb: int | None = None
    lsb: int | None = None
    literal_text: str | None = None
    literal_bits: list[str] | None = None
    index: int | None = None

    @property
    def width(self) -> int | None:
        if self.kind == OperandKind.RANGE and self.msb is not None and self.lsb is not None:
            return abs(self.msb - self.lsb) + 1
        if self.kind == OperandKind.LITERAL and self.literal_bits is not None:
            return len(self.literal_bits)
        if self.kind == OperandKind.ELEMENT:
            return 1
        return None


@dataclass
class PortConnectionDescriptor:
    """Structured descriptor for one port connection (resolved or not)."""

    port_name: str
    direction: str = "unknown"
    expr_kind: str = ""
    source_expr_kind: str = "unknown"
    width: int | None = None
    operands: list[ConnectionOperand] = field(default_factory=list)
    literal_text: str | None = None
    literal_bits: list[str] | None = None
    range_base: str | None = None
    range_msb: int | None = None
    range_lsb: int | None = None
    element_base: str | None = None
    element_index: int | None = None
    element_packed: bool = False
    unpacked_count: int | None = None
    unpacked_lower: int | None = None
    unpacked_upper: int | None = None
    unpacked_direction: str | None = None
    unpacked_element_width: int | None = None
    port_array_count: int | None = None
    dynamic: bool = False
    dynamic_base: str | None = None
    dynamic_index_names: list[str] = field(default_factory=list)
    unsupported: bool = False
    unconnected: bool = False
    modport_name: str | None = None
    interface_name: str | None = None

    @property
    def is_expression(self) -> bool:
        return self.source_expr_kind == "expression"

    @property
    def is_dynamic_select(self) -> bool:
        return self.source_expr_kind == "dynamic_select"


def _expr_kind(expr: Any) -> str:
    return str(getattr(expr, "kind", "") or "")


def _named_value_name(expr: Any) -> str | None:
    sym = getattr(expr, "symbol", None)
    if sym is None:
        return None
    try:
        return str(sym.name)
    except (UnicodeDecodeError, TypeError):
        return None


def _collect_named_values(expr: Any, out: list[str]) -> None:
    if expr is None:
        return
    name = _named_value_name(expr)
    if name:
        out.append(name)
    for attr in ("left", "right", "selector", "value", "operand"):
        child = getattr(expr, attr, None)
        if child is not None and hasattr(child, "kind"):
            _collect_named_values(child, out)
    operands = getattr(expr, "operands", None)
    if operands is not None:
        try:
            for item in operands:
                _collect_named_values(item, out)
        except TypeError:
            return


def _apply_unpacked_facts(expr: Any, desc: PortConnectionDescriptor) -> None:
    """Record declared unpacked-array bounds/element width for a signal."""
    symbol = getattr(expr, "symbol", None)
    type_ = getattr(symbol, "type", None)
    if type_ is None or not getattr(type_, "isUnpackedArray", False):
        return
    rng = getattr(type_, "fixedRange", None)
    if rng is None:
        return
    try:
        left = int(getattr(rng, "left", 0))
        right = int(getattr(rng, "right", 0))
    except (TypeError, ValueError):
        return
    lower, upper = min(left, right), max(left, right)
    desc.unpacked_count = upper - lower + 1
    desc.unpacked_lower = lower
    desc.unpacked_upper = upper
    desc.unpacked_direction = "ascending" if left <= right else "descending"
    element_type = getattr(type_, "elementType", None)
    bw = getattr(element_type, "bitWidth", None)
    if isinstance(bw, int) and bw > 0:
        desc.unpacked_element_width = bw


def _is_packed_base(expr: Any) -> bool:
    """True when an ``ElementSelect`` indexes a packed array (a bit select)."""
    base = getattr(expr, "value", None)
    symbol = getattr(base, "symbol", None)
    type_ = getattr(symbol, "type", None)
    if type_ is None or getattr(type_, "isUnpackedArray", False):
        return False
    return bool(getattr(type_, "isPackedArray", False))


def _const_int(expr: Any, index_evaluator: Callable[[Any], int | None] | None) -> int | None:
    if expr is None:
        return None
    if getattr(expr, "kind", None) == _ast.ExpressionKind.IntegerLiteral:
        c = getattr(expr, "constant", None)
        if c is None or _constant_has_unknown(c):
            return None
        sv = getattr(c, "value", None)
        try:
            return int(sv)
        except (TypeError, ValueError):
            return None
    if index_evaluator is not None:
        try:
            return index_evaluator(expr)
        except Exception:
            return None
    return None


def _constant_has_unknown(constant: Any) -> bool:
    checker = getattr(constant, "hasUnknown", None)
    if callable(checker):
        try:
            return bool(checker())
        except Exception:
            return True
    return True


def _literal_operand(expr: Any) -> ConnectionOperand | None:
    if getattr(expr, "isUnsizedInteger", False):
        return None
    constant = getattr(expr, "constant", None)
    if constant is None or _constant_has_unknown(constant):
        return None
    sv = getattr(constant, "value", None)
    if sv is None:
        return None
    scalar_bits = _scalar_bits(sv)
    if scalar_bits is None:
        return None
    bits, text = _literal_bits_and_value(scalar_bits)
    return ConnectionOperand(kind=OperandKind.LITERAL, literal_text=text, literal_bits=bits)


def _scalar_bits(sv: Any) -> list[int] | None:
    try:
        width = int(getattr(sv, "bitWidth", 0) or 0)
        scalar_bits = [int(sv.slice(i, i)) for i in range(width)]
    except Exception:
        return None
    if not scalar_bits or any(bit not in (0, 1) for bit in scalar_bits):
        return None
    return scalar_bits


def _literal_bits_and_value(scalar_bits: list[int]) -> tuple[list[str], str]:
    bits = ["1'b1" if bit else "1'b0" for bit in scalar_bits]
    value = 0
    for i, bit in enumerate(scalar_bits):
        value |= bit << i
    return bits, f"{len(bits)}'d{value}"


def _set_unconnected(desc: PortConnectionDescriptor) -> None:
    desc.unconnected = True
    desc.source_expr_kind = "unconnected"


def _set_expression(desc: PortConnectionDescriptor) -> None:
    desc.source_expr_kind = "expression"
    desc.unsupported = True


def _assign_literal(desc: PortConnectionDescriptor, lit: ConnectionOperand) -> None:
    desc.source_expr_kind = "constant"
    desc.operands = [lit]
    desc.literal_text = lit.literal_text
    desc.literal_bits = lit.literal_bits
    desc.width = len(lit.literal_bits or ())


def _classify(expr: Any, desc: PortConnectionDescriptor,
              index_evaluator: Callable[[Any], int | None] | None) -> None:
    """Fill ``desc`` from one connection expression (mutates)."""
    if expr is None:
        _set_unconnected(desc)
        return
    kind = getattr(expr, "kind", None)
    K = _ast.ExpressionKind
    if kind == K.Assignment:
        _classify(getattr(expr, "left", None), desc, index_evaluator)
        return
    if kind == K.EmptyArgument:
        _set_unconnected(desc)
        return
    handler = _CLASSIFIERS.get(kind)
    if handler is None:
        _set_expression(desc)
        return
    handler(expr, desc, index_evaluator)


def _classify_conversion(expr: Any, desc: PortConnectionDescriptor,
                         index_evaluator) -> None:
    K = _ast.ExpressionKind
    inner = getattr(expr, "operand", None)
    while inner is not None and getattr(inner, "kind", None) == K.Conversion:
        inner = getattr(inner, "operand", None)
    _classify(inner, desc, index_evaluator)
    effective = getattr(expr, "effectiveWidth", None)
    if isinstance(effective, int) and effective > 0 and desc.width is None:
        desc.width = effective
    if desc.source_expr_kind == "unknown" or desc.source_expr_kind == "expression":
        lit = _literal_operand(expr)
        if lit is not None:
            _assign_literal(desc, lit)
            desc.unsupported = False


def _classify_integer(expr: Any, desc: PortConnectionDescriptor) -> None:
    lit = _literal_operand(expr)
    if lit is None:
        desc.source_expr_kind = "unknown"
        desc.unsupported = True
        return
    _assign_literal(desc, lit)


def _classify_signal(expr: Any, desc: PortConnectionDescriptor) -> None:
    name = _named_value_name(expr)
    if name is None:
        desc.unsupported = True
        desc.source_expr_kind = "unknown"
        return
    desc.source_expr_kind = "signal"
    desc.operands = [ConnectionOperand(kind=OperandKind.SIGNAL, signal_name=name)]
    effective = getattr(expr, "effectiveWidth", None)
    if isinstance(effective, int) and effective > 0:
        desc.width = effective
    _apply_unpacked_facts(expr, desc)


def _range_bounds(expr: Any, index_evaluator) -> tuple[int, int] | None:
    left = _const_int(getattr(expr, "left", None), index_evaluator)
    right = _const_int(getattr(expr, "right", None), index_evaluator)
    if left is None or right is None:
        return None
    selkind = getattr(expr, "selectionKind", None)
    if selkind == _ast.RangeSelectionKind.IndexedUp:
        return left + right - 1, left
    if selkind == _ast.RangeSelectionKind.IndexedDown:
        return left, left - right + 1
    return max(left, right), min(left, right)


def _set_dynamic(desc: PortConnectionDescriptor, expr: Any, base: str | None) -> None:
    desc.source_expr_kind = "dynamic_select"
    desc.dynamic = True
    desc.dynamic_base = base
    names: list[str] = []
    _collect_named_values(expr, names)
    desc.dynamic_index_names = sorted({n for n in names if n != base})


def _base_name(expr: Any) -> str | None:
    base_expr = getattr(expr, "value", None)
    base = _named_value_name(base_expr)
    if base is None and base_expr is not None:
        base = _named_value_name(getattr(base_expr, "symbol", None))
    return base


def _classify_range(expr: Any, desc: PortConnectionDescriptor,
                    index_evaluator) -> None:
    base = _base_name(expr)
    bounds = _range_bounds(expr, index_evaluator)
    if base is None or bounds is None:
        _set_dynamic(desc, expr, base)
        return
    hi, lo = bounds
    desc.source_expr_kind = "part_select"
    desc.range_base = base
    desc.range_msb = hi
    desc.range_lsb = lo
    desc.operands = [ConnectionOperand(
        kind=OperandKind.RANGE, signal_name=base, msb=hi, lsb=lo)]
    desc.width = abs(hi - lo) + 1


def _classify_element(expr: Any, desc: PortConnectionDescriptor,
                      index_evaluator) -> None:
    base = _base_name(expr)
    index = _const_int(getattr(expr, "selector", None), index_evaluator)
    if base is None or index is None:
        _set_dynamic(desc, expr, base)
        return
    desc.source_expr_kind = "array_element"
    desc.element_base = base
    desc.element_index = index
    desc.element_packed = _is_packed_base(expr)
    desc.operands = [ConnectionOperand(
        kind=OperandKind.ELEMENT, signal_name=base, index=index)]
    desc.width = 1 if desc.element_packed else None


_CONCAT_MEMBER_KINDS = frozenset({"signal", "part_select", "constant"})


def _concat_parts(operands, port_name, index_evaluator):
    collected: list[ConnectionOperand] = []
    total = 0
    for operand in operands:
        sub = PortConnectionDescriptor(port_name=port_name)
        _classify(operand, sub, index_evaluator)
        if sub.unsupported or sub.unconnected or sub.dynamic:
            return None
        if sub.source_expr_kind not in _CONCAT_MEMBER_KINDS:
            return None
        collected.extend(sub.operands)
        total += sub.width or 0
    return collected, total


def _classify_concat(expr: Any, desc: PortConnectionDescriptor,
                     index_evaluator) -> None:
    operands = list(getattr(expr, "operands", []) or [])
    parts = _concat_parts(operands, desc.port_name, index_evaluator)
    if parts is None:
        _set_expression(desc)
        return
    collected, total = parts
    if getattr(expr, "kind", None) == _ast.ExpressionKind.Replication:
        count = _const_int(getattr(expr, "count", None), index_evaluator)
        if count is None or not operands:
            _set_expression(desc)
            return
        collected = collected * count
        total *= count
        desc.source_expr_kind = "repeat"
    else:
        desc.source_expr_kind = "concat"
    desc.operands = collected
    desc.width = total or None


def _classify_integer_entry(expr, desc, _index_evaluator) -> None:
    _classify_integer(expr, desc)


def _classify_signal_entry(expr, desc, _index_evaluator) -> None:
    _classify_signal(expr, desc)


_CLASSIFIERS = {
    _ast.ExpressionKind.Conversion: _classify_conversion,
    _ast.ExpressionKind.IntegerLiteral: _classify_integer_entry,
    _ast.ExpressionKind.NamedValue: _classify_signal_entry,
    _ast.ExpressionKind.ArbitrarySymbol: _classify_signal_entry,
    _ast.ExpressionKind.RangeSelect: _classify_range,
    _ast.ExpressionKind.ElementSelect: _classify_element,
    _ast.ExpressionKind.Concatenation: _classify_concat,
    _ast.ExpressionKind.Replication: _classify_concat,
}


def classify_connection_expression(
    expr: Any,
    index_evaluator: Callable[[Any], int | None] | None = None,
) -> PortConnectionDescriptor:
    """Classify one (input or output-target) connection expression."""
    desc = PortConnectionDescriptor(port_name="")
    desc.expr_kind = _expr_kind(expr)
    _classify(expr, desc, index_evaluator)
    return desc


def describe_port_connection(conn: Any, direction: str,
                             index_evaluator: Callable[[Any], int | None] | None = None,
                             port_width: int | None = None) -> PortConnectionDescriptor:
    """Build the descriptor for one pyslang ``portConnections`` entry."""
    port = getattr(conn, "port", None)
    port_name = ""
    try:
        port_name = str(getattr(port, "name", "") or "")
    except (UnicodeDecodeError, TypeError):
        port_name = ""
    desc = classify_connection_expression(getattr(conn, "expression", None),
                                          index_evaluator)
    desc.port_name = port_name
    desc.direction = direction
    if desc.width is None and port_width is not None:
        desc.width = port_width
    return desc
