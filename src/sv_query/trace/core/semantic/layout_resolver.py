"""Shared declared-layout lookup for extractor node creation.

This is the one layout lookup layer for assign, wire_init, and net declaration
paths.  It is backed by the scope-aware ``SemanticAdapter.get_signal_symbols``
map and keeps that map cached per adapter/module (one declaration map per
module for the whole build, not one per node).

P215.3.3b makes unresolved layout explicit: width/signed ``None`` is unknown,
never a fabricated ``(0,0)``/``(1,0)``. Known declaration layouts may repair
``None``/legacy ``(1,0)`` node placeholders; unknown results never overwrite a
known width. Port declaration layout is a separate plan owner (P215.3.3d).
"""
from __future__ import annotations

from typing import Any

from .scope_resolver import _packed_dimensions, _symbol_layout, _symbol_type

_SYMBOL_CACHE_ATTR = "_signal_symbol_layout_cache"


def signal_symbols(adapter: Any, module: Any) -> dict:
    """Return the cached scope-aware signal-symbol map for one module."""
    cache = getattr(adapter, _SYMBOL_CACHE_ATTR, None)
    if cache is None:
        cache = {}
        setattr(adapter, _SYMBOL_CACHE_ATTR, cache)
    key = id(module)
    entry = cache.get(key)
    if entry is None:
        symbols = adapter.get_signal_symbols(module)
        # Keep the module object alive alongside id(module).
        cache[key] = (module, symbols)
        return symbols
    return entry[1]


def signal_symbol(adapter: Any, module: Any, name: str) -> Any | None:
    """Look up one symbol by short or module-relative hierarchical name."""
    if not name:
        return None
    return signal_symbols(adapter, module).get(name)


def signal_layout(adapter: Any, module: Any, name: str) -> tuple[tuple[int, int] | None, bool | None]:
    """Return strict declared (width, signed) from the shared symbol map."""
    symbol = signal_symbol(adapter, module, name)
    if symbol is None:
        return None, None
    width, signed, _is_array, _dims = _symbol_layout(symbol)
    return width, signed


def signal_packed_dims(adapter: Any, module: Any, name: str) -> int | None:
    """Return packed dimensions for a whole declared signal, if resolvable."""
    symbol = signal_symbol(adapter, module, name)
    if symbol is None:
        return None
    ty = _symbol_type(symbol)
    if ty is None:
        return None
    return _packed_dimensions(ty)


def repair_known_layout(node: Any, width: tuple[int, int] | None,
                        signed: bool | None) -> None:
    """Fill a known declaration layout into an existing node placeholder.

    Precedence: a known width repairs ``None``/legacy ``(1,0)``; an existing
    known width is preserved; an unknown width never overwrites known data.
    Existing ``(0,0)`` is canonical scalar, not a placeholder.
    """
    if node is None or width is None:
        return
    if getattr(node, "is_port", False):
        # Port declaration layout and its node/edge agreement are P215.3.3d.
        # Generic data-declaration repair must not rewrite a port placeholder.
        return
    existing = getattr(node, "width", None)
    if existing is None or existing == (1, 0):
        node.width = width
        node.is_signed = signed
    elif getattr(node, "is_signed", None) is None and signed is not None:
        node.is_signed = signed
