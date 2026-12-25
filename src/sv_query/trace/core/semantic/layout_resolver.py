"""Shared declared-layout lookup and port-layout authority.

The one layout lookup layer for assign, wire_init, and net declaration paths is
backed by the scope-aware ``SemanticAdapter.get_signal_symbols`` map and keeps
that map cached per adapter/module.  P215.3.3b makes unresolved non-port layout
explicit: width/signed ``None`` is unknown, never a fabricated ``(0,0)/(1,0)``.

P215.3.3d adds the single **port** declaration layout authority
(``port_layout`` / ``apply_port_layout``).  Port nodes, connection endpoints,
bit-select parents, array metadata and interface-member placeholders take their
width/signed from this authority instead of syntactic/elaborated fallbacks.  A
declared port absent from a complete map, or an incomplete map, preserves an
existing known layout and emits a structured diagnostic; only an intentional
non-integral declaration (whole interface, real/shortreal/string) clears to
explicit unknown.
"""
from __future__ import annotations

import logging
from typing import Any, NamedTuple

from ..ast_utils import kind_matches
from .scope_resolver import _packed_dimensions, _symbol_layout, _symbol_type

logger = logging.getLogger(__name__)

_SYMBOL_CACHE_ATTR = "_signal_symbol_layout_cache"
_PORT_DECL_CACHE_ATTR = "_port_declaration_cache"
_MIRROR_MISSING = object()

#: Port-layout schema id stored as snapshot/object metadata (never in
#: ``SignalGraph.to_dict``).  Unknown/future values are treated as legacy.
PORT_LAYOUT_AUTHORITY = "p215.3.3d-v1"

STATUS_KNOWN = "known"
STATUS_DECLARED_UNSUPPORTED = "declared_unsupported"
STATUS_DECLARED_MISSING = "declared_missing"
STATUS_MAP_INCOMPLETE = "map_incomplete"
STATUS_NOT_DECLARED = "not_declared"


class PortLayout(NamedTuple):
    width: tuple[int, int] | None
    signed: bool | None
    status: str
    direction: str | None = None
    array_count: int | None = None


def signal_symbols_state(adapter: Any, module: Any) -> tuple[dict, bool]:
    """Return the cached ``(symbols, complete)`` state for one owning scope."""
    cache = getattr(adapter, _SYMBOL_CACHE_ATTR, None)
    if cache is None:
        cache = {}
        setattr(adapter, _SYMBOL_CACHE_ATTR, cache)
    key = id(module)
    entry = cache.get(key)
    if entry is None:
        state_fn = getattr(adapter, "get_signal_symbols_state", None)
        if callable(state_fn):
            symbols, complete = state_fn(module)
        else:  # legacy/mock adapter: dict-only contract, assume complete
            symbols = adapter.get_signal_symbols(module)
            complete = True
        # Keep the module object alive alongside id(module).
        cache[key] = (module, symbols, complete)
        return symbols, complete
    return entry[1], entry[2]


def signal_symbols(adapter: Any, module: Any) -> dict:
    """Return the cached scope-aware signal-symbol map for one module."""
    return signal_symbols_state(adapter, module)[0]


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


def declared_ports_state(adapter: Any, scope: Any) -> tuple[dict[str, Any], bool]:
    """Cached ``({clean port name: port declaration}, complete)``.

    A declaration-list read failure is an infrastructure incompleteness
    (``complete=False``), never silently "no ports".  ``port_layout`` maps that
    to ``map_incomplete`` so a caller can distinguish a real ``not_declared``
    key from a failed declaration read (P2-10).
    """
    cache = getattr(adapter, _PORT_DECL_CACHE_ATTR, None)
    if cache is None:
        cache = {}
        setattr(adapter, _PORT_DECL_CACHE_ATTR, cache)
    key = id(scope)
    entry = cache.get(key)
    if entry is not None:
        return entry[1], entry[2]
    decls: dict[str, Any] = {}
    complete = True
    try:
        ports = adapter.get_port_declarations(scope)
    except Exception:
        ports = []
        complete = False
    for port in ports:
        name = adapter.clean_name(str(getattr(port, "name", "") or ""))
        if name:
            decls[name] = port
    cache[key] = (scope, decls, complete)
    return decls, complete


def declared_ports(adapter: Any, scope: Any) -> dict[str, Any]:
    """Return the cached declared-port map for one owning scope."""
    return declared_ports_state(adapter, scope)[0]


def declared_port_ids(adapter: Any) -> set[str]:
    """Instance-qualified ids of every declared port of every live instance."""
    cache = getattr(adapter, "_declared_port_id_set", None)
    if cache is not None:
        return cache
    ids: set[str] = set()
    try:
        instances = adapter.get_module_instances()
    except Exception:
        instances = []
    for inst in instances:
        sym = getattr(inst, "_symbol", None)
        if sym is None:
            continue
        try:
            hp = str(getattr(sym, "hierarchicalPath", "") or "")
        except (UnicodeDecodeError, TypeError):
            hp = ""
        if not hp:
            continue
        decls, _complete = declared_ports_state(adapter, sym)
        for name in decls:
            ids.add(f"{hp}.{name}")
    adapter._declared_port_id_set = ids
    return ids


def _is_unsupported_port_decl(port: Any) -> bool:
    """True for intentionally non-integral whole ports (interface/array)."""
    if kind_matches(port, "InterfacePort"):
        return True
    if getattr(port, "interfaceDef", None) is not None:
        return True
    return False


def _array_count(decl: Any) -> int | None:
    """Unpacked-array element count from the port declaration range."""
    if decl is None:
        return None
    typ = getattr(decl, "type", None)
    if typ is None:
        typ = getattr(getattr(decl, "declaredType", None), "type", None)
    if typ is None or not getattr(typ, "isUnpackedArray", False):
        return None
    rng = getattr(typ, "range", None)
    if rng is None:
        return None
    def _v(side):
        return int(getattr(side, "value", side))
    try:
        return abs(_v(rng.left) - _v(rng.right)) + 1
    except (TypeError, ValueError):
        return None


def _port_direction(adapter: Any, decl: Any) -> str | None:
    if decl is None:
        return None
    # P215.4e M5: the single semantic direction authority (closed enum).
    from .port_direction import port_direction

    try:
        return port_direction(decl)
    except Exception:
        return None


def port_layout(adapter: Any, scope: Any, port_name: str) -> PortLayout:
    """Return ``(width, signed, status)`` for a declared port of ``scope``.

    ``scope`` is the elaborated owning scope (top instance body, submodule
    instance body or module definition symbol).  The caller must pass a
    declared-port key; ``not_declared`` means the key is not a declared port of
    that scope.
    """
    # Declaration membership is a semantic port fact and is checked first: an
    # interface-member key (``ifp.p``) is in the symbol map but is not a port.
    decls, decl_complete = declared_ports_state(adapter, scope)
    decl = decls.get(port_name)
    symbols, map_complete = signal_symbols_state(adapter, scope)
    symbol = symbols.get(port_name)
    if decl is None:
        if not decl_complete:
            return PortLayout(None, None, STATUS_MAP_INCOMPLETE)
        return PortLayout(None, None, STATUS_NOT_DECLARED)
    if symbol is not None:
        width, signed, _is_array, _dims = _symbol_layout(symbol)
        if width is None:
            return PortLayout(None, None, STATUS_DECLARED_UNSUPPORTED,
                              _port_direction(adapter, decl), _array_count(decl))
        return PortLayout(width, signed, STATUS_KNOWN,
                          _port_direction(adapter, decl), _array_count(decl))
    if _is_unsupported_port_decl(decl):
        return PortLayout(None, None, STATUS_DECLARED_UNSUPPORTED,
                          _port_direction(adapter, decl), _array_count(decl))
    if not map_complete:
        return PortLayout(None, None, STATUS_MAP_INCOMPLETE,
                          _port_direction(adapter, decl), _array_count(decl))
    return PortLayout(None, None, STATUS_DECLARED_MISSING,
                      _port_direction(adapter, decl), _array_count(decl))


def port_member_layout(adapter: Any, scope: Any, member_key: str) -> PortLayout:
    """Return layout for an explicitly-keyed interface-port member node.

    ``member_key`` is ``f"{port}.{member}"`` from ``get_port_declarations`` /
    interface links; the authority never parses a node id.
    """
    symbols, complete = signal_symbols_state(adapter, scope)
    symbol = symbols.get(member_key)
    if symbol is not None:
        width, signed, _is_array, _dims = _symbol_layout(symbol)
        if width is None:
            return PortLayout(None, None, STATUS_DECLARED_UNSUPPORTED)
        return PortLayout(width, signed, STATUS_KNOWN)
    if not complete:
        return PortLayout(None, None, STATUS_MAP_INCOMPLETE)
    return PortLayout(None, None, STATUS_DECLARED_MISSING)


def _mirror_extra_width(node: Any) -> None:
    extra = getattr(node, "extra", None)
    if isinstance(extra, dict) and extra.get("width", _MIRROR_MISSING) is not _MIRROR_MISSING:
        width = getattr(node, "width", None)
        extra["width"] = list(width) if isinstance(width, tuple) else width


def apply_port_layout(node: Any, layout: PortLayout) -> dict | None:
    """Apply a port-layout authority result to one port(-derived) node.

    Only ``declared_unsupported`` clears to explicit unknown.  ``known`` writes
    the authority width/signed.  ``declared_missing`` / ``map_incomplete``
    preserve an existing known layout and return a structured diagnostic when no
    known layout exists.  ``not_declared`` performs no write (preserve).
    Deliberate: any non-None existing width is treated as known, including the
    ambiguous legacy ``(1,0)``; map-miss/incomplete never clear an existing
    value (P2-11 control in the test suite).
    """
    if node is None:
        return None
    is_port = getattr(node, "is_port", False)
    if not is_port:
        _tag_port_derived(node)
    # P215.4e M5: the sole node-direction writer.  Port nodes always carry the
    # closed enum; a missing/unknown declaration is explicit ``unknown`` (never
    # a default ``input``).  Port-derived members write the helper's direction.
    if is_port or layout.direction is not None:
        _write_direction(node, layout.direction)
    status = layout.status
    if status == STATUS_KNOWN:
        node.width = layout.width
        node.is_signed = layout.signed
        _mirror_extra_width(node)
        return None
    if status == STATUS_DECLARED_UNSUPPORTED:
        node.width = None
        node.is_signed = None
        _mirror_extra_width(node)
        return None
    if status == STATUS_NOT_DECLARED:
        return None
    # declared_missing / map_incomplete: never clear a known layout.
    if getattr(node, "width", None) is None:
        node.width = None
        node.is_signed = None
        _mirror_extra_width(node)
        kind = ("port_layout_map_incomplete"
                if status == STATUS_MAP_INCOMPLETE else "port_layout_missing")
        return {"kind": kind, "node": getattr(node, "id", None)}
    _mirror_extra_width(node)
    return None


def _node_extra(node: Any) -> dict:
    extra = getattr(node, "extra", None)
    if not isinstance(extra, dict):
        extra = {}
        node.extra = extra
    return extra


def _tag_port_derived(node: Any) -> None:
    # Explicitly-keyed port-derived member nodes (interface placeholders) are
    # tagged so the legacy snapshot policy can refuse their claims too (P2-2),
    # without parsing node ids.
    _node_extra(node)["port_derived"] = True


def _write_direction(node: Any, direction: str | None) -> None:
    _node_extra(node)["direction"] = direction or "unknown"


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
    if _accepts_declared_layout(node, existing):
        node.width = width
        node.is_signed = signed
    elif getattr(node, "is_signed", None) is None and signed is not None:
        node.is_signed = signed
    _clear_placeholder(node)


def _accepts_declared_layout(node: Any, existing) -> bool:
    """``(0,0)`` is canonical scalar unless the node is an edge placeholder."""
    if existing is None or existing == (1, 0):
        return True
    return bool((getattr(node, "extra", None) or {}).get("placeholder"))


#: Node extra key recording which authority wrote an element/select layout.
LAYOUT_SOURCE = "layout_source"
LAYOUT_REF = "layout_ref"
LAYOUT_SOURCE_SEMANTIC = "semantic"
LAYOUT_SOURCE_UNKNOWN = "unknown"




def _clear_placeholder(node: Any) -> None:
    extra = getattr(node, "extra", None)
    if not isinstance(extra, dict) or not extra.get("placeholder"):
        return
    for key in ("placeholder", "placeholder_reason", "kind_origin"):
        extra.pop(key, None)

def has_authoritative_layout(node: Any) -> bool:
    """True when apply_ref_layout owns the node's element/select width.

    ``semantic`` and explicit ``unknown`` are both authoritative: later passes
    must not backfill a width for either (explicit unknown stays unknown).
    """
    source = (getattr(node, "extra", None) or {}).get(LAYOUT_SOURCE)
    return source == LAYOUT_SOURCE_SEMANTIC or source == LAYOUT_SOURCE_UNKNOWN


def _ensure_extra(node: Any) -> dict:
    extra = getattr(node, "extra", None)
    if not isinstance(extra, dict):
        extra = {}
        node.extra = extra
    return extra


def _write_ref_width(node: Any, width: tuple[int, int] | None,
                     signed: bool | None) -> None:
    """Single-writer precedence for element/select layout facts.

    ``None`` is explicit unknown: it never overwrites an existing known value,
    and an existing known/semantic ``(0,0)`` scalar is never cleared (P2-C).
    Only a semantic fact may replace a legacy ``(1,0)`` placeholder.
    """
    if width is None:
        return
    existing = getattr(node, "width", None)
    if _accepts_declared_layout(node, existing):
        node.width = width
        node.is_signed = signed
    elif getattr(node, "is_signed", None) is None and signed is not None:
        node.is_signed = signed
    _clear_placeholder(node)


def _accepts_declared_layout(node: Any, existing) -> bool:
    """``(0,0)`` is canonical scalar unless the node is an edge placeholder."""
    if existing is None or existing == (1, 0):
        return True
    return bool((getattr(node, "extra", None) or {}).get("placeholder"))


def _has_complete_typed_layout(node: Any, extra: dict) -> bool:
    """True for a complete typed member/port/array layout already on the node."""
    if getattr(node, "width", None) is None:
        return False
    return bool(extra.get("packed_member")
                or extra.get("array_element")
                or extra.get("port_derived")
                or extra.get("ref_select") is not None)


def _writer_early_skip(node, extra, width, existing_source,
                       existing_width) -> bool:
    if existing_source == LAYOUT_SOURCE_UNKNOWN:
        return True  # explicit unknown stays authoritative (4c D9)
    if width is None and (_has_complete_typed_layout(node, extra)
                          or existing_width is not None):
        return True
    return False


def _apply_meta_to_node(node: Any, meta: Any, width: Any) -> None:
    """Sole writer of element/select layout facts (§3.6 both directions).

    Precedence:
      * explicit authoritative unknown is never widened/backfilled;
      * a complete typed member/port/array layout survives width-None meta;
      * a placeholder ``None``/``(1,0)`` is filled by known semantic meta;
      * a known layout is never overwritten by a different known width;
      * width-None meta only creates explicit unknown when the node has no
        authority and no existing known width.
    """
    signed = getattr(meta, "signed", None)
    extra = _ensure_extra(node)
    existing_source = extra.get(LAYOUT_SOURCE)
    existing_width = getattr(node, "width", None)

    if _writer_early_skip(node, extra, width, existing_source, existing_width):
        return
    if width is None:
        extra[LAYOUT_SOURCE] = LAYOUT_SOURCE_UNKNOWN
        meta_id = getattr(meta, "id", "")
        if meta_id:
            extra[LAYOUT_REF] = meta_id
        return

    _write_ref_width(node, width, signed)
    base_id = getattr(meta, "base_id", "") or ""
    if (base_id and base_id != getattr(node, "id", None)
            and not getattr(node, "parent", None)):
        node.parent = base_id
    extra[LAYOUT_SOURCE] = LAYOUT_SOURCE_SEMANTIC
    meta_id = getattr(meta, "id", "")
    if meta_id:
        extra[LAYOUT_REF] = meta_id
    select = getattr(meta, "select", None)
    if select is not None:
        extra["ref_select"] = getattr(select, "kind", None)


def _materialize_parents(meta: Any, ensure_node: Any) -> None:
    for parent_meta in getattr(meta, "parents", ()) or ():
        parent_id = getattr(parent_meta, "id", "")
        if parent_id and ensure_node is not None:
            parent_node = ensure_node(parent_id, parent_meta)
            apply_ref_layout(parent_node, parent_meta, ensure_node=ensure_node)


def apply_ref_layout(node: Any, meta: Any, *,
                     ensure_node: Any = None) -> Any:
    """Sole writer of element/select width/signed/parent/select facts.

    ``meta`` is a ``RefMeta`` from ``resolve_expr`` (or a node-only fact from
    the same creation point).  Intermediate element parents in
    ``meta.parents`` are materialized recursively when ``ensure_node`` is
    provided; each level takes its own semantic element width, never the whole
    multidimensional value width.  The write is idempotent and never overwrites
    an existing known value with unknown.  Ports are owned by P215.3.3d.
    """
    if node is None or meta is None:
        return node
    if getattr(node, "is_port", False):
        return node
    _apply_meta_to_node(node, meta, getattr(meta, "width", None))
    _materialize_parents(meta, ensure_node)
    return node


def apply_ref_layout_result(result: Any, module_name: str, node_id: str,
                            meta: Any) -> Any:
    """Create/repair a node in an extraction result through the sole writer.

    Shared by the assign and always extraction paths so per-leaf element
    selects and their intermediate parents go through ``apply_ref_layout`` once.
    """
    from ..graph.models import NodeKind, TraceNode

    def _find(nid: str):
        return next((n for n in result.nodes
                     if getattr(n, "id", None) == nid), None)

    def ensure(nid: str, _meta: Any):
        node = _find(nid)
        if node is None:
            prefix = f"{module_name}." if module_name else ""
            name = nid[len(prefix):] if prefix and nid[:len(prefix)] == prefix else nid
            node = TraceNode(id=nid, name=name,
                             module=module_name, kind=NodeKind.SIGNAL,
                             width=None)
            result.nodes.append(node)
        return node

    if not node_id:
        return None
    node = ensure(node_id, meta)
    apply_ref_layout(node, meta, ensure_node=ensure)
    return node


def _write_procedural(node: Any, width: tuple[int, int] | None,
                      signed: bool | None, kind: str) -> None:
    """Write function/formal/class-property layout with provenance.

    These nodes are placeholders (legacy ``(1,0)`` or ``None``) owned by the
    procedural/class authority, so an unresolved semantic fact clears them to
    explicit unknown instead of preserving the placeholder.
    """
    if node is None or getattr(node, "is_port", False):
        return
    node.width = width
    node.is_signed = signed if width is not None else None
    extra = _ensure_extra(node)
    extra[LAYOUT_SOURCE] = (LAYOUT_SOURCE_SEMANTIC if width is not None
                            else LAYOUT_SOURCE_UNKNOWN)
    extra["procedural_layout"] = kind


def apply_procedural_layout(node: Any, layout: tuple[Any, Any], kind: str) -> None:
    width, signed = layout
    if width is None:
        signed = None
    _write_procedural(node, width, signed, kind)


def _return_refresh_driver(driver: Any, edge: Any, graph: Any, node_id: str,
                           width: tuple[int, int] | None,
                           signed: bool | None) -> Any:
    from .driver_contract import DriverRef, ResolvedDriver

    dst = edge.dst
    dst_node = graph.get_node(dst)
    dst_extra = getattr(dst_node, "extra", None) or {}
    dst_ref = DriverRef.from_node_fact(
        node_id=dst, base_id=dst,
        width=getattr(dst_node, "width", None),
        signed=getattr(dst_node, "is_signed", None),
        array_element=bool(dst_extra.get("array_element", False)),
        select=None,
        packed_dims=int(dst_extra.get("packed_dims", 1)))
    ref = DriverRef.from_node_fact(
        node_id=node_id, base_id=node_id, width=width, signed=signed,
        array_element=False, select=None, packed_dims=1)
    if driver is None:
        return ResolvedDriver(
            dst=edge.dst, dst_ref=dst_ref, refs=(ref,), direct_copy=False)
    return ResolvedDriver(
        dst=driver.dst, dst_ref=dst_ref, refs=(ref,),
        constants=driver.constants, condition=driver.condition,
        source_text=driver.source_text, direct_copy=driver.direct_copy,
        segments=driver.segments)


def _refresh_return_edge(edge: Any, binder: Any, graph: Any, node_id: str,
                         width: tuple[int, int] | None,
                         signed: bool | None) -> bool:
    from .driver_contract import ResolvedDriver, attach_resolved_driver, get_resolved_driver

    driver = get_resolved_driver(edge)
    if driver is not None and driver.refs:
        return False
    if driver is not None and driver.unsupported != "" \
            and driver.unsupported != "unresolved_source" \
            and driver.unsupported != "missing_driver":
        return False
    refreshed = _return_refresh_driver(driver, edge, graph, node_id, width, signed)
    attach_resolved_driver(edge, refreshed)
    binder.bind_edge(edge)
    if edge.src_end is not None and edge.dst_end is not None:
        return True
    # Could not produce endpoints: keep the explicit pre-existing disposition
    # instead of a refreshed driver with no binding.
    attach_resolved_driver(
        edge, driver if driver is not None
        else ResolvedDriver(dst=edge.dst, unsupported="missing_driver"))
    return False


def _refresh_function_return_drivers(graph: Any, node_id: str,
                                     width: tuple[int, int] | None,
                                     signed: bool | None) -> int:
    """Attach a semantic return DriverRef and re-bind the edge (W-P1-1).

    The continuous-assign pass may record ``unresolved_source`` for the
    function-return node because the call result is not a named signal.  Once
    the return layout is known, the edge gets the authoritative DriverRef and
    is re-bound through :class:`EndpointBinder`; the refreshed driver is never
    left with empty ``src_end``/``dst_end`` while claiming no unsupported reason.
    """
    from .endpoint_binder import EndpointBinder

    binder = EndpointBinder()
    refreshed = 0
    for src, dst in list(graph.edges()):
        if src != node_id:
            continue
        for edge in graph.get_edges(src, dst):
            if _refresh_return_edge(edge, binder, graph, node_id, width, signed):
                refreshed += 1
    return refreshed


def _apply_return_layout(fn: Any, graph: Any, type_layout: Any) -> int:
    width, signed = type_layout(getattr(fn, "returnType", None))
    path = str(getattr(fn, "hierarchicalPath", "") or "")
    node = graph.get_node(path) if path else None
    if node is None:
        return 0
    apply_procedural_layout(node, (width, signed), "function_return")
    return _refresh_function_return_drivers(
        graph, path, width, signed if width is not None else None)


def _subroutine_scope(fn: Any) -> str:
    """P215.4f: canonical subroutine path (top.f.x scope), never instance path."""
    base = str(getattr(fn, "hierarchicalPath", "") or "")
    if base:
        return base
    instance = str(getattr(getattr(fn, "containingInstance", None),
                           "hierarchicalPath", "") or "")
    name = str(getattr(fn, "name", "") or "")
    return f"{instance}.{name}" if instance and name else ""


def _apply_formal_layouts(fn: Any, graph: Any, base: str,
                          type_layout: Any) -> None:
    if not base:
        return
    for arg in getattr(fn, "arguments", []) or []:
        arg_name = str(getattr(arg, "name", "") or "")
        if not arg_name:
            continue
        node = graph.get_node(f"{base}.{arg_name}")
        if node is None:
            continue
        arg_width, arg_signed = type_layout(getattr(arg, "type", None))
        apply_procedural_layout(node, (arg_width, arg_signed), "formal_arg")


def apply_subroutine_layouts(adapter: Any, graph: Any) -> int:
    """Single procedural authority for function return/formal layout.

    Runs after bit/array passes so a placeholder return node created anywhere
    downstream gets the semantic ``returnType``/formal type layout.  Generate
    local functions are covered by the scope-aware declaration walk.

    Scope: functions only.  Task formal-argument/output nodes are not modeled by
    the pipeline (`top.i`/`top.o` do not exist); F-TASK-OUT layout is therefore
    the always call-site destination path, an explicit residual owned by later
    task-producer work, not a claimed formal layout here.
    """
    from .scope_resolver import type_layout

    try:
        modules = adapter.get_modules()
    except (UnicodeDecodeError, TypeError, RuntimeError) as exc:
        _record_procedural_diagnostic(
            graph, {"kind": "procedural_layout_scan_failed",
                    "stage": "get_modules", "detail": str(exc)})
        return 0
    refreshed = 0
    for module in modules:
        try:
            funcs = adapter.get_function_declarations(module)
        except (UnicodeDecodeError, TypeError, RuntimeError) as exc:
            module_name = str(getattr(module, "hierarchicalPath", "") or "")
            _record_procedural_diagnostic(
                graph, {"kind": "procedural_layout_scan_failed",
                        "stage": "get_function_declarations",
                        "module": module_name, "detail": str(exc)})
            continue
        for fn in funcs:
            refreshed += _apply_return_layout(fn, graph, type_layout)
            _apply_formal_layouts(fn, graph, _subroutine_scope(fn), type_layout)
    return refreshed


def _record_procedural_diagnostic(graph: Any, unknown: dict) -> None:
    """Record a structured, non-silent procedural-layout scan failure."""
    logger.warning("procedural layout scan incomplete: %s", unknown)
    add_unknown = getattr(graph, "add_unknown", None)
    if callable(add_unknown):
        add_unknown(unknown)
