"""Shared fill helper for packed single-bit element range metadata.

The bit-expansion pass, the legacy BIT_SELECT repair path and the endpoint
compiler all discover the same semantic element-select facts at different
pipeline stages.  They must publish the same authoritative parent/index
metadata; keeping one idempotent writer prevents three subtly different
layouts from diverging and lets bit-coverage checks fail closed.
"""
from __future__ import annotations


def _is_array(node) -> bool:
    extra = getattr(node, "extra", None) or {}
    return bool(extra.get("is_array") or extra.get("array_element"))


def _layout_conflict(node, parent_id: str, index: int) -> bool:
    """Existing parent/index/range metadata disagrees with the element."""
    if getattr(node, "parent", None) not in (None, parent_id):
        return True
    for field in ("parent_bit_start", "parent_bit_end"):
        value = getattr(node, field, None)
        if value is not None and int(value) != index:
            return True
    bit_range = getattr(node, "bit_range", None)
    return bit_range not in (None, f"[{index}]")


def apply_element_bit_metadata(node, parent_id: str | None,
                               index: int | None, *, parent_node=None) -> bool:
    """Attach packed-bit metadata to one single-bit node, idempotently.

    Returns False when the node/parent is an unpacked array, the node belongs
    to another parent, or existing authoritative metadata disagrees with the
    semantic element position.  Callers must not invent a fallback layout for
    those cases.
    """
    if node is None or parent_id is None or index is None:
        return False
    if _is_array(node) or _is_array(parent_node):
        return False
    if _layout_conflict(node, parent_id, index):
        return False
    node.parent = parent_id
    if getattr(node, "parent_bit_start", None) is None:
        node.parent_bit_start = index
    if getattr(node, "parent_bit_end", None) is None:
        node.parent_bit_end = index
    if getattr(node, "bit_range", None) is None:
        node.bit_range = f"[{index}]"
    return True
