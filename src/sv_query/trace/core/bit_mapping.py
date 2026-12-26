"""Recursive bit mapping over typed expression IR (P198.5).

The mapper is explicit about completeness: ``None`` means the expression cannot
be mapped (call/unknown/dynamic shift), and an empty list means known no
dependency. Callers must not turn ``None`` into a fabricated bit.
"""
from __future__ import annotations

from dataclasses import dataclass

from .concat_layout import flatten
from .expression_ir import Expr


@dataclass(frozen=True)
class SourceBit:
    signal: str
    bit: int


@dataclass(frozen=True)
class ConstBit:
    """A folded constant output bit (e.g. ``1'b0`` shift fill)."""

    token: str


def _base_name(signal: str) -> str:
    name = signal.rsplit(".", 1)[-1]
    return name.split("[", 1)[0]


def _matches(name: str, wanted: str) -> bool:
    return name == wanted or _base_name(name) == _base_name(wanted)


def _shift_amount(expr: Expr) -> int | None:
    if expr.op not in ("ShiftLeft", "ShiftRight",
                       "ShiftLeftArithmetic", "ShiftRightArithmetic"):
        return None
    if not expr.children:
        return None
    literal = expr.children[1] if len(expr.children) > 1 else None
    if literal is None or literal.op != "Literal":
        return None
    try:
        text = literal.literal
        if "'" in text:
            base = text.split("'", 1)[1].lstrip("sS")
            radix = base[0].lower()
            digits = base[1:].replace("_", "")
            return int(digits, {"b": 2, "o": 8, "d": 10, "h": 16}[radix])
        return int(text, 10)
    except (ValueError, IndexError, KeyError):
        return None


def _res_signal(expr, out_bit, source_filter):
    if source_filter is not None and not _matches(expr.signal, source_filter):
        return []
    return [SourceBit(expr.signal, out_bit)]


def _res_concat(expr, out_bit, source_filter):
    segments = flatten(expr)
    if segments is None:
        return None
    for seg in segments:
        if seg.offset <= out_bit < seg.offset + seg.width:
            return _result(seg.expr, out_bit - seg.offset, source_filter)
    return None


def _res_slice(expr, out_bit, source_filter):
    if not expr.children or expr.bit_range is None:
        return None
    return _result(expr.children[0], min(expr.bit_range) + out_bit, source_filter)


def _out_of_range_cast_result(expr, child, source_filter):
    if not (expr.signed or child.signed):
        return [ConstBit("1'b0")] if expr.width is not None else []
    if child.op == "Literal":
        sign = _token_literal_bit(child.literal, child.width - 1)
        if sign is not None and expr.width is not None:
            return [ConstBit(sign)]
        return []
    return _result(child, child.width - 1, source_filter)


def _res_cast(expr, out_bit, source_filter):
    if not expr.children:
        return None
    child = expr.children[0]
    if child.op in ("ShiftLeftArithmetic", "ShiftRightArithmetic"):
        return _result(child, out_bit, source_filter)
    if child.width is not None and out_bit >= child.width:
        return _out_of_range_cast_result(expr, child, source_filter)
    return _result(child, out_bit, source_filter)


_NO_SHIFT_FILL = object()


def _shift_in_width(expr, out_bit) -> bool:
    if expr.width is None:
        return True
    return 0 <= out_bit < expr.width


def _shift_fill_result(expr, out_bit, child, delta, source_filter):
    if child.width is None or not (delta < 0 or delta >= child.width):
        return _NO_SHIFT_FILL
    in_width = _shift_in_width(expr, out_bit)
    if (expr.op == "ShiftRightArithmetic" and delta >= child.width
            and child.signed):
        return _result(child, child.width - 1, source_filter)
    return [ConstBit("1'b0")] if in_width else []


def _res_shift(expr, out_bit, source_filter):
    amount = _shift_amount(expr)
    if amount is None or not expr.children:
        return None
    child = expr.children[0]
    left = expr.op == "ShiftLeft" or expr.op == "ShiftLeftArithmetic"
    delta = out_bit - amount if left else out_bit + amount
    fill = _shift_fill_result(expr, out_bit, child, delta, source_filter)
    if fill is not _NO_SHIFT_FILL:
        return fill
    return _result(child, delta, source_filter)


_BITWISE_OPERAND_OPS = frozenset({
    "Slice", "SignalRef", "And", "Or", "Xor", "Xnor"})


def _not_operand(expr):
    while expr.op == "Cast" and expr.children:
        expr = expr.children[0]
    return expr


def _res_not(expr, out_bit, source_filter):
    if not expr.children:
        return None
    child = _not_operand(expr.children[0])
    if expr.width == 1 and child.width not in (None, 1):
        return None  # logical reduction, not a bitwise copy
    if child.op not in _BITWISE_OPERAND_OPS:
        return None
    return _result(child, out_bit, source_filter)


def _res_binary(expr, out_bit, source_filter):
    """Bitwise binary ops keep the same index in every operand."""
    if len(expr.children) < 2:
        return None
    out: list[SourceBit] = []
    for child in expr.children:
        part = _result(child, out_bit, source_filter)
        if part is None:
            return None
        out.extend(part)
    return out


def _res_ternary(expr, out_bit, source_filter):
    if len(expr.children) != 3:
        return None
    from .query.constant_fold import constant_expr_truth
    truth = constant_expr_truth(expr.children[0])
    if truth is True:
        return _result(expr.children[1], out_bit, source_filter)
    if truth is False:
        return _result(expr.children[2], out_bit, source_filter)
    left = _result(expr.children[1], out_bit, source_filter)
    right = _result(expr.children[2], out_bit, source_filter)
    if left is None or right is None:
        return None
    return left + right


_RESULT_HANDLERS = {
    "SignalRef": _res_signal, "Concat": _res_concat, "Slice": _res_slice,
    "Cast": _res_cast, "ShiftLeft": _res_shift, "ShiftRight": _res_shift,
    "ShiftLeftArithmetic": _res_shift, "ShiftRightArithmetic": _res_shift,
    "And": _res_binary, "Or": _res_binary, "Xor": _res_binary,
    "Xnor": _res_binary, "Not": _res_not, "Ternary": _res_ternary,
    "Literal": lambda *_: [],
}


def _result(expr: Expr, out_bit: int, source_filter: str | None):
    if expr.width is not None and (out_bit < 0 or out_bit >= expr.width):
        return []
    handler = _RESULT_HANDLERS.get(expr.op)
    return handler(expr, out_bit, source_filter) if handler else None


def _split_outcome(items):
    if items is None:
        return None, ()
    sources = [it for it in items if isinstance(it, SourceBit)]
    constants = [it.token for it in items if isinstance(it, ConstBit)]
    return sources, tuple(constants)


def output_source_bits_outcome(expr: Expr, out_bit: int, source: str):
    """Return ``(sources, constants)`` for output bit ``out_bit``.

    ``sources is None`` means unsupported mapping; ``([], ())`` means a
    genuine no-dependency / literal-constant output.
    """
    return _split_outcome(_result(expr, out_bit, source))


def output_source_bits(expr: Expr, out_bit: int, source: str) -> list[SourceBit] | None:
    """Legacy list-only adapter: bits of ``source`` determining ``out_bit``.

    Folded constants are dropped for legacy graph-build callers.
    """
    sources, _constants = _split_outcome(_result(expr, out_bit, source))
    return sources


def _in_signal(expr, source, bit, offset):
    return [offset + bit] if _matches(expr.signal, source) else []


def _in_concat(expr, source, bit, offset):
    segments = flatten(expr)
    if segments is None:
        return None
    out = []
    for seg in segments:
        vals = _input(seg.expr, source, bit, offset + seg.offset)
        if vals is None:
            return None
        out.extend(vals)
    return out


def _in_slice(expr, source, bit, offset):
    if not expr.children or expr.bit_range is None:
        return None
    lo, hi = min(expr.bit_range), max(expr.bit_range)
    return [offset + (bit - lo)] if lo <= bit <= hi else []


def _in_cast(expr, source, bit, offset):
    if not expr.children:
        return None
    child = expr.children[0]
    vals = _input(child, source, bit, offset)
    if vals is None:
        return None
    if not _cast_extends_sign(expr, child, vals):
        return vals
    return vals + [offset + b for b in range(child.width, expr.width)]


def _cast_extends_sign(expr, child, vals):
    return (child.width is not None and child.width - 1 in vals
            and (expr.signed or child.signed) and expr.width is not None
            and expr.width > child.width)


def _shift_sign_fill(expr, child, bit, vals, offset, amount):
    child_sign = child.width - 1 if child.width is not None else None
    if (expr.op != "ShiftRightArithmetic" or not child.signed
            or child_sign is None
            or not (bit == child_sign or child_sign in vals)):
        return []
    start = max(0, child.width - amount)
    return [offset + b for b in range(start, expr.width or child.width)]


def _in_shift(expr, source, bit, offset):
    amount = _shift_amount(expr)
    if amount is None or not expr.children:
        return None
    child = expr.children[0]
    vals = _input(child, source, bit, 0)
    if vals is None:
        return None
    left = expr.op in ("ShiftLeft", "ShiftLeftArithmetic")
    delta = amount if left else -amount
    out = [offset + v + delta for v in vals
           if expr.width is None or 0 <= v + delta < expr.width]
    out += _shift_sign_fill(expr, child, bit, vals, offset, amount)
    return out


def _in_not(expr, source, bit, offset):
    if not expr.children:
        return None
    child = _not_operand(expr.children[0])
    if expr.width == 1 and child.width not in (None, 1):
        return None
    if child.op not in _BITWISE_OPERAND_OPS:
        return None
    return _input(child, source, bit, offset)


def _in_binary(expr, source, bit, offset):
    if len(expr.children) < 2:
        return None
    out: list[int] = []
    for child in expr.children:
        vals = _input(child, source, bit, offset)
        if vals is None:
            return None
        out.extend(vals)
    return out


def _in_ternary(expr, source, bit, offset):
    if len(expr.children) != 3:
        return None
    from .query.constant_fold import constant_expr_truth
    truth = constant_expr_truth(expr.children[0])
    if truth is True:
        return _input(expr.children[1], source, bit, offset)
    if truth is False:
        return _input(expr.children[2], source, bit, offset)
    left = _input(expr.children[1], source, bit, offset)
    right = _input(expr.children[2], source, bit, offset)
    if left is None or right is None:
        return None
    return left + right


_INPUT_HANDLERS = {
    "SignalRef": _in_signal, "Concat": _in_concat, "Slice": _in_slice,
    "Cast": _in_cast, "ShiftLeft": _in_shift, "ShiftRight": _in_shift,
    "ShiftLeftArithmetic": _in_shift, "ShiftRightArithmetic": _in_shift,
    "And": _in_binary, "Or": _in_binary, "Xor": _in_binary,
    "Xnor": _in_binary, "Not": _in_not, "Ternary": _in_ternary,
    "Literal": lambda *_: [],
}


def _input(expr: Expr, source: str, bit: int, output_offset: int = 0):
    handler = _INPUT_HANDLERS.get(expr.op)
    return handler(expr, source, bit, output_offset) if handler else None


def input_output_bits(expr: Expr, source: str, bit: int) -> list[int] | None:
    """Output bits affected by a one-bit input source."""
    return _input(expr, source, bit, 0)


_BINARY_OPS = frozenset({"And", "Or", "Xor", "Xnor"})


def _cast_literal_bit(expr, out_bit: int) -> str | None:
    if not expr.children:
        return None
    child = expr.children[0]
    if child.width is not None and out_bit >= child.width:
        if child.signed:
            return _literal_bit(child, child.width - 1)
        return "1'b0"
    return _literal_bit(child, out_bit)


def _token_literal_bit(token: str, out_bit: int) -> str | None:
    from .query.bit_algebra import parse_const_token
    parsed = parse_const_token(token)
    if parsed is None:
        return None
    value, width, signed = parsed
    if out_bit >= width:
        if signed and width > 0:
            return f"1'b{(value >> (width - 1)) & 1}"
        return "1'b0"
    if out_bit < 0:
        return None
    return f"1'b{(value >> out_bit) & 1}"


def _literal_bit(expr, out_bit: int) -> str | None:
    if expr.op == "Cast":
        return _cast_literal_bit(expr, out_bit)
    if expr.op != "Literal":
        return None
    return _token_literal_bit(expr.literal, out_bit)


def constant_bits(expr: Expr, out_bit: int) -> list[str] | None:
    """Literal operand bits contributing to ``out_bit`` (bitwise binaries)."""
    if expr.op not in _BINARY_OPS:
        return None
    bits: list[str] = []
    for child in expr.children:
        bit = _literal_bit(child, out_bit)
        if bit is not None:
            bits.append(bit)
    return bits
