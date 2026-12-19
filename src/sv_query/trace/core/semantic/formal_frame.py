"""P215.4f M-FORMAL: typed subroutine formal/local frame producer.

One scope-aware walk over semantic function/task declarations owns the
identity, layout and ownership metadata of formal arguments and modeled
subroutine locals.  Formal identity is ``<subroutine_hierarchicalPath>.<name>``
(``top.f.x`` / ``top.t.o``); a module signal keeps its own ``<module>.<name>``
identity even when a formal shares the leaf name.

Layout authority is ``symbol_layout(formal)`` (falling back to
``type_layout(formal.type)``).  ``type_layout(formal.declaredType)`` is a
DeclaredType wrapper and is never used: it yields ``(None, None)`` for every
formal.
"""
from __future__ import annotations

import logging
from typing import Any

from pyslang import ast as _past

from ..._safe import safe_str
from ..graph.models import NodeKind, TraceNode
from .layout_resolver import apply_procedural_layout
from .scope_resolver import symbol_layout, type_layout

logger = logging.getLogger(__name__)

_KNOWN_DIRECTIONS = {
    "In": "In",
    "Out": "Out",
    "InOut": "InOut",
    "Ref": "Ref",
}


def _normalize_direction(direction: Any) -> str:
    return _KNOWN_DIRECTIONS.get(getattr(direction, "name", ""), "unknown")


def _is_automatic(subroutine: Any) -> bool:
    return (getattr(subroutine, "defaultLifetime", None)
            == _past.VariableLifetime.Automatic)


def _layout_for(symbol: Any) -> tuple[Any, Any]:
    width, signed, _is_array, _dims = symbol_layout(symbol)
    if width is None:
        width, signed = type_layout(getattr(symbol, "type", None))
    return width, (signed if width is not None else None)


def _walk_locals(statement: Any, depth: int = 0):
    """Yield ``VariableSymbol`` symbols declared directly in a subroutine body."""
    if statement is None or depth > 12:
        return
    kind = getattr(statement, "kind", None)
    if kind == _past.StatementKind.VariableDeclaration:
        symbol = getattr(statement, "symbol", None)
        if symbol is not None:
            yield symbol
        return
    if kind == _past.StatementKind.List:
        for child in getattr(statement, "list", None) or []:
            yield from _walk_locals(child, depth + 1)
        return
    for attr in ("body", "statement", "ifTrue", "ifFalse"):
        child = getattr(statement, attr, None)
        if child is not None:
            yield from _walk_locals(child, depth + 1)
    items = getattr(statement, "items", None)
    if items is not None:
        for child in items:
            yield from _walk_locals(child, depth + 1)


def _subroutine_scope(subroutine: Any) -> str:
    path = safe_str(getattr(subroutine, "hierarchicalPath", "")) or ""
    if path:
        return path
    instance = getattr(subroutine, "containingInstance", None)
    base = safe_str(getattr(instance, "hierarchicalPath", "")) or ""
    name = safe_str(getattr(subroutine, "name", "")) or ""
    if base and name:
        return f"{base}.{name}"
    return ""


def _ensure_node(graph: Any, node_id: str, name: str, module: str,
                 width: Any, signed: Any, extra: dict[str, Any]) -> int:
    """Adopt an existing scope-correct node, else create one."""
    node = graph.get_node(node_id)
    if node is None:
        node = TraceNode(
            id=node_id,
            name=name,
            module=module,
            kind=NodeKind.SIGNAL,
            width=width,
            is_signed=signed,
            extra=dict(extra),
        )
        graph.add_trace_node(node)
        return 1
    # Adopt and enrich in place (P16): never duplicate an existing id.
    if width is not None:
        apply_procedural_layout(node, (width, signed), "formal_arg")
    merged = dict(node.extra or {})
    merged.update(extra)
    node.extra = merged
    if node.parent:
        node.parent = None
    return 0


def _apply_formals(graph: Any, subroutine: Any, scope: str) -> int:
    added = 0
    automatic = _is_automatic(subroutine)
    for formal in getattr(subroutine, "arguments", []) or []:
        name = safe_str(getattr(formal, "name", "")) or ""
        if not name:
            continue
        width, signed = _layout_for(formal)
        extra = {
            "formal_of": scope,
            "scope_kind": "formal_arg",
            "direction": _normalize_direction(getattr(formal, "direction", None)),
            "is_automatic": automatic,
            "layout_source": "semantic" if width is not None else "unknown",
        }
        added += _ensure_node(
            graph, f"{scope}.{name}", name, scope, width, signed, extra)
    return added


def _apply_locals(graph: Any, subroutine: Any, scope: str) -> int:
    added = 0
    automatic = _is_automatic(subroutine)
    seen: set[str] = set()
    for local in _walk_locals(getattr(subroutine, "body", None)):
        name = safe_str(getattr(local, "name", "")) or ""
        if not name or name in seen:
            continue
        seen.add(name)
        width, signed = _layout_for(local)
        extra = {
            "local_of": scope,
            "scope_kind": "local",
            "is_automatic": automatic,
            "layout_source": "semantic" if width is not None else "unknown",
        }
        added += _ensure_node(
            graph, f"{scope}.{name}", name, scope, width, signed, extra)
    return added


def produce_formal_frames(adapter: Any, graph: Any) -> int:
    """Create/own typed formal and modeled-local nodes for all subroutines."""
    try:
        modules = adapter.get_modules()
    except (UnicodeDecodeError, TypeError, RuntimeError) as exc:
        logger.warning("formal frame scan failed: get_modules: %s", exc)
        return 0

    added = 0
    for module in modules:
        subroutines: list[Any] = []
        for getter in ("get_function_declarations", "get_task_declarations"):
            try:
                subroutines.extend(getattr(adapter, getter)(module) or [])
            except (UnicodeDecodeError, TypeError, RuntimeError) as exc:
                logger.warning("formal frame scan failed: %s: %s", getter, exc)
        for subroutine in subroutines:
            scope = _subroutine_scope(subroutine)
            if not scope:
                # No canonical scope -> withhold the frame (explicit unknown
                # call-site disposition); never fall back to a bare name.
                continue
            added += _apply_formals(graph, subroutine, scope)
            added += _apply_locals(graph, subroutine, scope)
    return added
