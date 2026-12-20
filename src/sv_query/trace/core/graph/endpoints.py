"""Typed graph endpoints.

Signal/bit identity is structural; string node ids remain display aliases.
This module is the single implementation of endpoint parsing/serialization:
graph passes must not recover endpoints from node-id strings.

``None`` means "legacy / not yet typed", not ``COARSE``. A producer that
deliberately skips bit mapping must write ``Precision.COARSE`` explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypeAlias

_KIND_SIGNAL = "signal"
_KIND_BIT = "bit"
_KIND_RANGE = "range"
_KIND_LITERAL = "literal"
_KIND_REPEAT = "repeat"

# Public endpoint-kind domain (P215.5).  The graph-schema version gate consumes
# these names instead of re-spelling strings; the five kinds below are the sole
# source of truth for admissible serialized endpoint kinds.
LEGACY_ENDPOINT_KINDS = frozenset({_KIND_SIGNAL, _KIND_BIT, _KIND_RANGE})
ALL_ENDPOINT_KINDS = frozenset(
    {_KIND_SIGNAL, _KIND_BIT, _KIND_RANGE, _KIND_LITERAL, _KIND_REPEAT})


def endpoint_kind(end: EdgeEnd | None) -> str | None:
    """Return the serialized kind token for an endpoint (``None`` -> ``None``)."""
    if end is None:
        return None
    if isinstance(end, SignalRef):
        return _KIND_SIGNAL
    if isinstance(end, BitRef):
        return _KIND_BIT
    if isinstance(end, RangeRef):
        return _KIND_RANGE
    if isinstance(end, LiteralRef):
        return _KIND_LITERAL
    if isinstance(end, RepeatRef):
        return _KIND_REPEAT
    raise TypeError(f"unsupported endpoint type: {type(end).__name__}")


def _require_nonempty_str(value: object, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _require_int(value: object, field: str) -> int:
    # bool is an int subclass; reject it so JSON true is never accepted as 1.
    if type(value) is not int:
        raise ValueError(f"{field} must be an int")
    return value


@dataclass(frozen=True)
class SignalRef:
    """Whole declared signal (or an explicit element/slice node id)."""

    id: str

    def __post_init__(self) -> None:
        _require_nonempty_str(self.id, "SignalRef.id")


@dataclass(frozen=True)
class BitRef:
    """One packed bit; ``index`` is the declared bit index."""

    signal_id: str
    index: int

    def __post_init__(self) -> None:
        _require_nonempty_str(self.signal_id, "BitRef.signal_id")
        _require_int(self.index, "BitRef.index")


@dataclass(frozen=True)
class RangeRef:
    """A declared packed range.

    ``msb``/``lsb`` are the declared left/right bounds, not numeric min/max:
    ``[0:7]`` stores ``msb=0, lsb=7``. Direction is needed for bit-offset
    conversion and belongs to the endpoint compiler.
    """

    signal_id: str
    msb: int
    lsb: int

    def __post_init__(self) -> None:
        _require_nonempty_str(self.signal_id, "RangeRef.signal_id")
        _require_int(self.msb, "RangeRef.msb")
        _require_int(self.lsb, "RangeRef.lsb")

    @property
    def width(self) -> int:
        return abs(self.msb - self.lsb) + 1


@dataclass(frozen=True)
class LiteralRef:
    """A source literal (normalized token, e.g. ``8'd0`` or ``1'b0``)."""

    text: str

    def __post_init__(self) -> None:
        _require_nonempty_str(self.text, "LiteralRef.text")


@dataclass(frozen=True)
class RepeatRef:
    """A replicated declared range: ``{count{signal[msb:lsb]}}``."""

    signal_id: str
    msb: int
    lsb: int
    count: int

    def __post_init__(self) -> None:
        _require_nonempty_str(self.signal_id, "RepeatRef.signal_id")
        _require_int(self.msb, "RepeatRef.msb")
        _require_int(self.lsb, "RepeatRef.lsb")
        _require_int(self.count, "RepeatRef.count")
        if self.count <= 0:
            raise ValueError("RepeatRef.count must be > 0")

    @property
    def width(self) -> int:
        return (abs(self.msb - self.lsb) + 1) * self.count


EdgeEnd: TypeAlias = SignalRef | BitRef | RangeRef | LiteralRef | RepeatRef


class Precision(StrEnum):
    """How an edge projects bits.

    BIT: the endpoint has an exact bit mapping (one bit or a declared range).
    BUS: the endpoint is a whole declared signal (1-bit scalars included).
    COARSE: bit mapping is deliberately skipped; must be explicit.
    """

    BIT = "bit"
    BUS = "bus"
    COARSE = "coarse"


def edge_end_to_dict(end: EdgeEnd | None) -> dict[str, Any] | None:
    """Serialize an endpoint; ``None`` stays ``None`` (not coarse)."""
    if end is None:
        return None
    if isinstance(end, SignalRef):
        return {"kind": _KIND_SIGNAL, "id": end.id}
    if isinstance(end, BitRef):
        return {"kind": _KIND_BIT, "signal_id": end.signal_id, "index": end.index}
    if isinstance(end, RangeRef):
        return {
            "kind": _KIND_RANGE,
            "signal_id": end.signal_id,
            "msb": end.msb,
            "lsb": end.lsb,
        }
    if isinstance(end, LiteralRef):
        return {"kind": _KIND_LITERAL, "text": end.text}
    if isinstance(end, RepeatRef):
        return {
            "kind": _KIND_REPEAT,
            "signal_id": end.signal_id,
            "msb": end.msb,
            "lsb": end.lsb,
            "count": end.count,
        }
    raise TypeError(f"unsupported endpoint type: {type(end).__name__}")


def _required_key(data: dict[str, Any], key: str) -> object:
    if key not in data:
        raise ValueError(f"missing required endpoint key {key!r}")
    return data[key]


def _json_str(data: dict[str, Any], key: str) -> str:
    return _require_nonempty_str(_required_key(data, key), f"endpoint key {key!r}")


def _json_int(data: dict[str, Any], key: str) -> int:
    return _require_int(_required_key(data, key), f"endpoint key {key!r}")


def edge_end_from_dict(data: object) -> EdgeEnd | None:
    """Parse an endpoint payload strictly; malformed data raises ValueError.

    Unknown keys inside a known kind are ignored for forward compatibility;
    unknown kinds are rejected (an old reader must not guess an endpoint).
    """
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ValueError(f"endpoint must be an object or null, got {type(data).__name__}")
    kind = data.get("kind")
    if kind == _KIND_SIGNAL:
        return SignalRef(_json_str(data, "id"))
    if kind == _KIND_BIT:
        return BitRef(_json_str(data, "signal_id"), _json_int(data, "index"))
    if kind == _KIND_RANGE:
        return RangeRef(
            _json_str(data, "signal_id"),
            _json_int(data, "msb"),
            _json_int(data, "lsb"),
        )
    if kind == _KIND_LITERAL:
        return LiteralRef(_json_str(data, "text"))
    if kind == _KIND_REPEAT:
        return RepeatRef(
            _json_str(data, "signal_id"),
            _json_int(data, "msb"),
            _json_int(data, "lsb"),
            _json_int(data, "count"),
        )
    raise ValueError(f"unknown endpoint kind {kind!r}")


def precision_to_value(precision: Precision | None) -> str | None:
    """Serialize precision; ``None`` means "not yet typed"."""
    if precision is None:
        return None
    if not isinstance(precision, Precision):
        raise TypeError(f"precision must be Precision or None, got {type(precision).__name__}")
    return precision.value


def precision_from_value(value: object) -> Precision | None:
    """Parse precision strictly; unknown values never fall back to BUS/COARSE."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"precision must be a string or null, got {type(value).__name__}")
    try:
        return Precision(value)
    except ValueError:
        allowed = [p.value for p in Precision]
        raise ValueError(f"unknown precision {value!r}; expected one of: {allowed}") from None
