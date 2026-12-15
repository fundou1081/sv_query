"""Shared declared-layout lookup for extractor node creation.

This is the one layout lookup layer for assign, wire_init, and net declaration
paths.  It is backed by the scope-aware ``SemanticAdapter.get_signal_symbols``
map and keeps that map cached per adapter/module (one declaration map per
module for the whole build, not one per node).

P215.3.3a intentionally keeps the existing fallback behaviour for unresolved
declarations; P215.3.3b owns explicit-unknown semantics.
"""
from __future__ import annotations

from typing import Any

from .scope_resolver import _packed_dimensions, _symbol_type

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
    """Return declared (width, signed) for *name*, sharing one layout source."""
    symbol = signal_symbol(adapter, module, name)
    if symbol is None:
        return None, None
    return adapter.extract_data_width(symbol), adapter.extract_data_signed(symbol)


def signal_packed_dims(adapter: Any, module: Any, name: str) -> int | None:
    """Return packed dimensions for a whole declared signal, if resolvable."""
    symbol = signal_symbol(adapter, module, name)
    if symbol is None:
        return None
    return _packed_dimensions(_symbol_type(symbol))
