"""Declared unpacked-array bounds metadata (P215.4d R9)."""
from __future__ import annotations

from typing import NamedTuple


class ArrayInfo(NamedTuple):
    elem: object
    bounds: dict | None = None


def array_bounds(typ) -> dict | None:
    """Declared unpacked-array bounds (lower/upper/count/direction), or None."""
    rng = getattr(typ, "range", None)
    if rng is None:
        return None
    try:
        left = int(getattr(rng.left, "value", rng.left))
        right = int(getattr(rng.right, "value", rng.right))
    except (TypeError, ValueError, AttributeError):
        return None
    lower, upper = sorted((left, right))
    return {"lower": lower, "upper": upper, "count": upper - lower + 1,
            "direction": "ascending" if left <= right else "descending"}
