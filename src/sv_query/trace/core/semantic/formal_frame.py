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
from ..graph.models import (
    FORMAL_FRAME_AUTHORITY,
    EdgeKind,
    NodeKind,
    TraceEdge,
    TraceNode,
)
from .driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)
from .endpoint_binder import EndpointBinder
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


def _walk_locals(statement: Any) -> list[Any]:
    """Collect ``VariableSymbol`` declarations in a subroutine body."""
    if statement is None or not hasattr(statement, "visit"):
        return []
    found: list[Any] = []

    def visit(node: Any) -> bool:
        if getattr(node, "kind", None) == _past.StatementKind.VariableDeclaration:
            symbol = getattr(node, "symbol", None)
            if symbol is not None:
                found.append(symbol)
        return True

    statement.visit(visit)
    return found


def _split_select(text: str) -> tuple[str, str]:
    for index, char in enumerate(text):
        if char == "[":
            return text[:index], text[index:]
    return text, ""


def _root_name(instance: Any, scope: str) -> str:
    root = safe_str(getattr(instance, "hierarchicalPath", "")) or ""
    if root:
        return root
    for index, char in enumerate(scope):
        if char == ".":
            return scope[:index]
    return scope


def _internal_names(subroutine: Any) -> set[str]:
    formal_names = {
        safe_str(getattr(arg, "name", "")) or ""
        for arg in getattr(subroutine, "arguments", []) or []}
    local_names = {
        safe_str(getattr(local, "name", "")) or ""
        for local in _walk_locals(getattr(subroutine, "body", None))}
    return formal_names | local_names


def _internal_dst(lhs: str, scope: str, names: set[str],
                  is_function: bool, sub_name: str) -> str | None:
    if is_function and lhs == sub_name:
        return scope
    if lhs in names:
        return f"{scope}.{lhs}"
    return None


def _add_internal_edge(graph: Any, scope: str, names: set[str],
                       rhs: str, dst: str) -> None:
    base, suffix = _split_select(rhs)
    if base not in names:
        return  # module globals are actual-level, not subgraph
    src = f"{scope}.{base}{suffix}"
    if src not in graph.nodes():
        src = f"{scope}.{base}"
    if src == dst or graph.get_edge(src, dst) is not None:
        return
    edge = TraceEdge(
        src=src, dst=dst, kind=EdgeKind.DRIVER,
        assign_type="blocking",
        extra={"subroutine_internal": True})
    src_node = graph.get_node(src)
    dst_node = graph.get_node(dst)
    if src_node is not None and dst_node is not None:
        src_ref = DriverRef.from_node_fact(
            node_id=src, base_id=src, width=src_node.width,
            signed=src_node.is_signed, array_element=False, select=None,
            packed_dims=1)
        dst_ref = DriverRef.from_node_fact(
            node_id=dst, base_id=dst, width=dst_node.width,
            signed=dst_node.is_signed, array_element=False, select=None,
            packed_dims=1)
        attach_resolved_driver(edge, ResolvedDriver(
            dst=dst, dst_ref=dst_ref, refs=(src_ref,), direct_copy=True))
    graph.add_trace_edge(edge)
    EndpointBinder().bind_edge(edge)


def _attach_internal_edges(adapter: Any, graph: Any, subroutine: Any,
                           scope: str) -> None:
    """D4 subroutine-scope driver subgraph (never counted as module drivers)."""
    try:
        drivers = adapter.analyze_task_internal_drivers(subroutine)
    except (UnicodeDecodeError, TypeError, RuntimeError) as exc:
        logger.warning("formal frame internal edges failed: %s", exc)
        return
    names = _internal_names(subroutine)
    is_function = (getattr(subroutine, "subroutineKind", None)
                   == _past.SubroutineKind.Function)
    sub_name = safe_str(getattr(subroutine, "name", "")) or ""
    for lhs, rhss in drivers.items():
        dst = _internal_dst(lhs, scope, names, is_function, sub_name)
        if dst is None:
            continue
        for rhs in rhss:
            _add_internal_edge(graph, scope, names, rhs, dst)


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
                 width: Any, signed: Any, extra: dict[str, Any],
                 layout_kind: str = "formal_arg") -> int:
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
    node.module = module
    if width is not None:
        apply_procedural_layout(node, (width, signed), layout_kind)
    merged = dict(node.extra or {})
    merged.update(extra)
    node.extra = merged
    if node.parent:
        node.parent = None
    return 0


def _apply_formals(graph: Any, subroutine: Any, scope: str,
                   module_name: str) -> int:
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
            graph, f"{scope}.{name}", name, module_name, width, signed, extra)
    return added


def _apply_locals(graph: Any, subroutine: Any, scope: str,
                  module_name: str) -> int:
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
            graph, f"{scope}.{name}", name, module_name, width, signed,
            extra, layout_kind="local")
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
            instance = getattr(subroutine, "containingInstance", None)
            module_name = _root_name(instance, scope)
            added += _apply_formals(graph, subroutine, scope, module_name)
            added += _apply_locals(graph, subroutine, scope, module_name)
            _attach_internal_edges(adapter, graph, subroutine, scope)
    graph.formal_frame_authority = FORMAL_FRAME_AUTHORITY
    return added
