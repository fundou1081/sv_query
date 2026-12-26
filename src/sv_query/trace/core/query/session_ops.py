"""Read-only session query helpers for scope/instances/verify (P194.2f).

Kept below the CLI: GraphSession calls these against one already-built tracer.
Verification is intentionally conservative: unsupported checks are reported as
``unknown`` and never rounded up to ``verified``.
"""
from __future__ import annotations

import logging

from .... import errors as _errors
from ..graph.models import NodeKind
from . import verification as shared_verify
from .consistency import _check_bit_mapping, _check_reciprocity
from .query_provenance import UNKNOWN_RESOLUTIONS, classify_node, resolve_target

logger = logging.getLogger(__name__)


#: P222 A05: single shared default for the verify_consistency op.
#: Explicit ``[]`` / ``null`` still means "verify nothing" (C-259).
# Comma-separated string (documented type, not a tuple): the Typer option
# default must be a str and the semantic-regex gate forbids a new str.join at
# this boundary. `verify_consistency` splits strings; do not iterate this.
DEFAULT_CONSISTENCY_CHECKS = "reciprocity,bit,connection"

#: Canonical A05 order; the single checks vocabulary for CLI and session.
CONSISTENCY_CHECKS = ("reciprocity", "bit", "connection")


def parse_checks(wanted, allowed) -> list[str]:
    """Canonicalise an already-tokenised checks list against ``allowed``.

    Shared by ``verify consistency`` and ``verify structural``; never raises,
    canonical order wins, unknown names follow in caller order.  String
    tokenisation stays at each command boundary (baselined locations).
    """
    ordered = tuple(allowed)
    return ([c for c in ordered if c in wanted]
            + [c for c in wanted if c not in ordered])


def parse_consistency_checks(wanted) -> list[str]:
    """Canonicalise a checks list; unknown names are kept as unknown rows."""
    return parse_checks(wanted, CONSISTENCY_CHECKS)


class SessionQueryError(ValueError):
    """A malformed/unresolvable request, not a handler failure."""

    error_code = _errors.E_INVALID_REQUEST


class TargetNotFoundError(SessionQueryError):
    """A scope/instance target does not exist (E_TARGET_NOT_FOUND)."""

    error_code = _errors.E_TARGET_NOT_FOUND


class InvalidRequestError(SessionQueryError):
    """A required request field is missing (E_INVALID_REQUEST, not not-found)."""

    error_code = _errors.E_INVALID_REQUEST


def require(request, *keys: str) -> None:
    """Raise ``InvalidRequestError`` for any missing/None required field."""
    missing = [k for k in keys if request.get(k) is None]
    if missing:
        raise InvalidRequestError(f"missing required argument(s): {missing}")


def normalize_query_path(path: object) -> str:
    """Strip ``$root.`` / whitespace; ``$root`` itself means the top scope."""
    text = str(path).strip()
    if text.startswith("$root."):
        return text[len("$root."):]
    return text


def normalize_scope_path(tracer, path: object) -> str:
    raw = str(path).strip()
    if raw in ("$root", "$root."):
        instances = tracer.get_instances()
        roots = [i.full_path for i in instances if not getattr(i, "parent", None)]
        if not roots:
            try:
                adapter = tracer._get_adapter()
                roots = [str(getattr(t, "hierarchicalPath", ""))
                         for t in getattr(adapter._root, "topInstances", [])]
            except Exception as exc:
                logger.debug("snapshot root discovery failed: %s", exc)
                roots = []
        if not roots:
            paths = [nid.split(".", 1)[0] for nid in tracer.get_graph().nodes()
                     if "." in nid]
            roots = sorted(set(paths))
        return next((r for r in roots if r), raw)
    return normalize_query_path(raw)


def _resolve(graph, signal: str) -> tuple[str, str | None]:
    """Shared TargetOutcome resolution (identity + explicit unknown tokens)."""
    signal = normalize_query_path(signal)
    target = resolve_target(graph, signal)
    if target.ok and target.resolved_signal:
        return target.resolved_signal, target.resolution
    return "", target.resolution if not target.ok else None


def _session_resolve(graph, signal: str):
    rid, status = _resolve(graph, signal)
    return rid, status


def verify_claim(tracer, claim: object) -> dict:
    return shared_verify.verify_claim(tracer, claim, _session_resolve)


def _connection_check(tracer, graph) -> dict:
    return shared_verify.connection_check(tracer, graph)


def _check_name(name: str) -> str:
    return "bit_mapping" if name == "bit" else name


def _consistency_check(tracer, graph, name, signals, max_nodes, full):
    if name == "connection":
        return _connection_check(tracer, graph)
    if name == "reciprocity":
        return _check_reciprocity(tracer, graph, signals, int(max_nodes), bool(full))
    if name == "bit":
        return _check_bit_mapping(graph, signals)
    return {"check": name, "status": "unknown", "checked": 0,
            "skipped": 0, "violations": [], "error": "unknown check"}


def _consistency_summary(results, resolution_error: str = ""):
    total = sum(len(c.get("violations", [])) for c in results)
    unknown = [c["check"] for c in results if c.get("status") not in ("pass", "fail")]
    partial = [c["check"] for c in results if c.get("truncated") is True]
    coverage = bool(results) and not unknown and not partial and not resolution_error
    summary = {"verified": bool(results) and total == 0 and coverage,
               "coverage_complete": coverage,
               "partial_checks": partial,
               "total_violations": total,
               "unknown_checks": unknown,
               "checks": results}
    if resolution_error:
        summary["signal_error"] = resolution_error
    return summary


def _resolve_error_results(tracer, graph, wanted, signals, max_nodes, full,
                           error):
    results = []
    for name in wanted:
        if name == "connection":
            results.append(_consistency_check(
                tracer, graph, name, signals, max_nodes, full))
        else:
            results.append({
                "check": _check_name(name), "status": "unknown", "checked": 0,
                "skipped": 0, "violations": [], "error": error})
    return results


def _consistency_signal_target(graph, signal):
    """Resolve one consistency signal and classify its explicit-unknown reason."""
    target = resolve_target(graph, normalize_query_path(str(signal)))
    if not target.ok or not target.resolved_signal:
        return [str(signal)], f"signal not resolved: {signal}"
    resolved = target.resolved_signal
    if target.unknown is not None:
        return [resolved], target.unknown.kind
    if target.resolution in UNKNOWN_RESOLUTIONS:
        return [resolved], target.resolution
    node = graph.get_node(resolved)
    if node is not None:
        layout = classify_node(graph, node)
        if layout.unknown is not None:
            return [resolved], layout.unknown.kind
    from .connection_provenance import connection_unknown
    conn_unknown = connection_unknown(graph, resolved)
    if conn_unknown is not None:
        return [resolved], conn_unknown.kind
    return [resolved], ""


def verify_consistency(tracer, checks=DEFAULT_CONSISTENCY_CHECKS, signal=None,
                       max_nodes=200, full=False) -> dict:
    """Consistency checks shared with CLI: reciprocity/bit/connection."""
    if isinstance(checks, str):
        wanted = [c.strip() for c in checks.split(",") if c.strip()]
    else:
        wanted = [str(c) for c in checks]
    wanted = parse_checks(wanted, CONSISTENCY_CHECKS)
    return consistency_results(tracer, checks=wanted, signal=signal,
                               max_nodes=max_nodes, full=full)


def consistency_results(tracer, checks=DEFAULT_CONSISTENCY_CHECKS, signal=None,
                        max_nodes=200, full=False) -> dict:
    """Shared summary + results; CLI embeds this verbatim (no local formula)."""
    graph = tracer.get_graph()
    wanted = parse_consistency_checks(list(checks))
    signals = None
    resolve_error = ""
    if signal:
        signals, resolve_error = _consistency_signal_target(graph, signal)
    if resolve_error:
        results = _resolve_error_results(
            tracer, graph, wanted, signals, max_nodes, full, resolve_error)
    else:
        results = [_consistency_check(tracer, graph, name, signals, max_nodes, full)
                   for name in wanted]
    return _consistency_summary(results, resolve_error)


def _instance_rows(tracer) -> list[dict]:
    return [{"full_path": i.full_path, "name": i.name,
             "module_type": i.module_type, "parent": i.parent}
            for i in tracer.get_instances()]


def _instance_ports(tracer, path: str) -> list[dict]:
    mig = tracer.get_module_graph()
    inst = mig.get_instance(path) if mig is not None else None
    if inst is None:
        return []
    return [{"port": name, "direction": port.direction,
             "width": list(port.width) if port.width else None,
             "internal_signal": port.internal_signal}
            for name, port in sorted(inst.ports.items())]


def _instance_detail(tracer, rows: list[dict], path: str) -> dict:
    me = next((r for r in rows if r["full_path"] == path), None)
    if me is None:
        raise TargetNotFoundError(f"instance not found: {path}")
    return {"instance": me,
            "children": [r for r in rows if r["parent"] == path],
            "ports": _instance_ports(tracer, path)}


def instances(tracer, path=None, module=None, depth=None) -> dict:
    if path:
        path = normalize_scope_path(tracer, path)
    if module:
        module = normalize_scope_path(tracer, module)
    rows = _instance_rows(tracer)
    if path:
        return _instance_detail(tracer, rows, path)
    if module:
        rows = [r for r in rows if r["parent"] == module or r["full_path"] == module]
    if depth is not None:
        from .architecture import instance_within_depth
        rows = [r for r in rows if instance_within_depth(r["full_path"], module, depth)]
    return {"instances": rows, "count": len(rows)}


def _signals_under(graph, path: str) -> list[dict]:
    out = []
    prefix = path + "."
    for nid in graph.nodes():
        if not nid.startswith(prefix):
            continue
        rest = nid[len(prefix):]
        if not rest or "." in rest:
            continue
        node = graph.get_node(nid)
        if node is None or node.kind in (NodeKind.INSTANTIATED_MODULE,
                                         NodeKind.GENERATE_BLOCK):
            continue
        out.append({"name": rest, "canonical_id": nid,
                    "kind": getattr(node.kind, "name", str(node.kind)),
                    "width": list(node.width) if node.width else None})
    return sorted(out, key=lambda x: x["name"])


def _scope_signals(tracer, path: str) -> list[dict]:
    graph = tracer.get_graph()
    prefix = path + "."
    out = []
    for nid in graph.nodes():
        if not nid.startswith(prefix):
            continue
        rest = nid[len(prefix):]
        if not rest or "." in rest:
            continue
        node = graph.get_node(nid)
        if node is None:
            continue
        kind = getattr(getattr(node, "kind", None), "name", "")
        if kind in ("INSTANTIATED_MODULE", "GENERATE_BLOCK"):
            continue
        # P215.4e M5: projections read the closed-enum direction fact, never
        # NodeKind (ref/interface/unknown must survive; no input default).
        direction = (getattr(node, "extra", None) or {}).get("direction", "")
        out.append({"name": rest, "canonical_id": nid, "kind": kind,
                    "width": list(node.width) if node.width else None,
                    "is_port": bool(getattr(node, "is_port", False))
                    or kind.startswith("PORT_"),
                    "direction": direction})
    return sorted(out, key=lambda x: x["name"])


def _find_instance_symbol(tracer, path: str):
    """Resolve an instance symbol: emitted instances, then native topInstances."""
    try:
        adapter = tracer._get_adapter()
        for wrapper in adapter.get_module_instances():
            sym = getattr(wrapper, "_symbol", None)
            if getattr(sym, "hierarchicalPath", None) == path:
                return sym
    except Exception as exc:
        logger.debug("emitted-instance parameter scan failed: %s", exc)
    try:
        root = tracer._get_compiler().get_root()
    except Exception as exc:
        logger.debug("top-instance parameter scan failed: %s", exc)
        return None
    for top in getattr(root, "topInstances", []) or []:
        try:
            hp = str(getattr(top, "hierarchicalPath", ""))
            name = str(getattr(top, "name", ""))
        except (UnicodeDecodeError, TypeError):
            continue
        if path in (hp, name):
            return top
    return None


def _parameters_authoritative(tracer) -> bool:
    fn = getattr(tracer, "parameters_authoritative", None)
    if callable(fn):
        return bool(fn())
    return not getattr(tracer, "_hydrated_without_sources", False)


def _snapshot_param_entry(tracer, path: str):
    """Persisted parameter entry for an authoritative snapshot, else None."""
    if not getattr(tracer, "_hydrated_without_sources", False):
        return None
    if not _parameters_authoritative(tracer):
        return None
    mapping = getattr(tracer, "_snapshot_instance_parameters", None)
    if not isinstance(mapping, dict):
        return None
    entry = mapping.get(path)
    return entry if isinstance(entry, dict) else None


def _live_module_type(tracer, path: str):
    try:
        for w in tracer._get_adapter().get_module_instances():
            sym = getattr(w, "_symbol", None)
            if getattr(sym, "hierarchicalPath", None) == path:
                mtype = getattr(getattr(w, "type", None), "value", None)
                return str(mtype) if mtype else None
    except Exception as exc:
        logger.debug("module type lookup failed: %s", exc)
    return None


def instance_module_type(tracer, path: str):
    """Effective module_type: live wrapper value or persisted snapshot value."""
    if getattr(tracer, "_hydrated_without_sources", False):
        entry = _snapshot_param_entry(tracer, path)
        if entry is not None:
            value = entry.get("module_type")
            return value if isinstance(value, str) else None
        return None
    return _live_module_type(tracer, path)


def _add_emitted_param_paths(tracer, paths: set[str]) -> None:
    try:
        adapter = tracer._get_adapter()
        for wrapper in adapter.get_module_instances():
            sym = getattr(wrapper, "_symbol", None)
            hp = getattr(sym, "hierarchicalPath", None)
            if hp:
                paths.add(str(hp))
    except Exception as exc:
        logger.debug("emitted-instance parameter enumeration failed: %s", exc)


def _add_top_path_aliases(top, paths: set[str]) -> None:
    try:
        hp = str(getattr(top, "hierarchicalPath", ""))
        name = str(getattr(top, "name", ""))
    except (UnicodeDecodeError, TypeError):
        return
    for candidate in (hp, name):
        if candidate:
            paths.add(candidate)


def _add_top_param_paths(tracer, paths: set[str]) -> None:
    try:
        root = tracer._get_compiler().get_root()
        for top in getattr(root, "topInstances", []) or []:
            _add_top_path_aliases(top, paths)
    except Exception as exc:
        logger.debug("top-instance parameter enumeration failed: %s", exc)


def _capture_param_entry(tracer, path: str) -> dict:
    rows = params_for_instance(tracer, path)
    return {"module_type": _live_module_type(tracer, path),
            "parameters": rows if rows is not None else []}


def collect_instance_parameters(tracer) -> dict:
    """Capture live instance parameter metadata (Authority C, single helper).

    Uses the same path enumerator as the live resolver: emitted-instance
    symbols plus ``root.topInstances`` (hierarchicalPath/name aliases).
    """
    if getattr(tracer, "_hydrated_without_sources", False):
        return dict(getattr(tracer, "_snapshot_instance_parameters", None) or {})
    paths: set[str] = set()
    _add_emitted_param_paths(tracer, paths)
    _add_top_param_paths(tracer, paths)
    return {path: _capture_param_entry(tracer, path)
            for path in sorted(paths)}


def params_for_instance(tracer, path: str) -> list[dict] | None:
    """Effective parameter rows for an emitted instance **or** a top module.

    Returns ``None`` only when both the emitted-instance walk and the native
    ``topInstances`` walk miss (the caller decides the command error); an
    existing symbol with no parameters returns ``[]``.  An authoritative
    snapshot returns persisted rows; a legacy snapshot returns ``None``.
    """
    if getattr(tracer, "_hydrated_without_sources", False):
        entry = _snapshot_param_entry(tracer, path)
        if entry is None:
            return None
        return [dict(row) for row in entry.get("parameters", [])]
    sym = _find_instance_symbol(tracer, path)
    if sym is None:
        return None
    body = getattr(sym, "body", None)
    rows = []
    for p in getattr(body, "parameters", []) or []:
        val = getattr(p, "value", None)
        try:
            text = (val.toString()
                    if val is not None and hasattr(val, "toString")
                    else str(val))
        except Exception as exc:
            logger.debug("parameter stringify failed: %s", exc)
            text = None
        rows.append({"name": str(getattr(p, "name", "")),
                     "value": text,
                     "is_overridden": bool(getattr(p, "isOverridden", False)),
                     "is_local_param": bool(getattr(p, "isLocalParam", False))})
    return rows


def _scope_parameters(tracer, path: str) -> list[dict]:
    return params_for_instance(tracer, path) or []


def _scope_ports(tracer, path: str, inst) -> list[dict]:
    if inst is not None:
        return [{"name": name, "direction": port.direction,
                 "width": list(port.width) if port.width else None,
                 "canonical_id": f"{path}.{name}",
                 "internal_signal": port.internal_signal}
                for name, port in sorted(inst.ports.items())]
    adapter = tracer._get_adapter()
    top = next((t for t in getattr(adapter._root, "topInstances", [])
                if getattr(t, "hierarchicalPath", None) == path), None)
    if top is None:
        return []
    rows = []
    for pd in adapter.get_port_declarations(top):
        name = adapter.get_port_name(pd)
        direction = adapter.get_port_name_and_direction(pd)[1]
        bw = getattr(getattr(pd, "type", None), "bitWidth", None)
        rows.append({"name": name, "direction": direction,
                     "width": [int(bw) - 1, 0] if bw else None,
                     "canonical_id": f"{path}.{name}",
                     "internal_signal": f"{path}.{name}"})
    return sorted(rows, key=lambda x: x["name"])


def _scope_children(tracer, path: str) -> list[dict]:
    rows = [{"full_path": i.full_path, "name": i.name,
             "module_type": i.module_type, "canonical_id": i.full_path}
            for i in tracer.get_instances() if i.parent == path]
    if rows:
        return rows
    # Snapshot hydration may have a MIG whose get_instances() does not expose
    # the root's parent link.  Use direct id descendants as a fallback.
    mig = tracer.get_module_graph()
    prefix = path + "."
    for iid, inst in sorted(getattr(mig, "instances", {}).items()):
        if not iid.startswith(prefix):
            continue
        rest = iid[len(prefix):]
        if "." in rest:
            continue
        rows.append({"full_path": iid, "name": rest,
                     "module_type": getattr(inst, "module_type", ""),
                     "canonical_id": iid})
    return rows


def _scope_fallback(tracer, path: str) -> dict | None:
    graph = tracer.get_graph()
    under = any(n.startswith(path + ".") for n in graph.nodes())
    classes = set(tracer.list_classes())
    node = graph.get_node(path)
    is_class = path in classes or (
        node is not None and getattr(getattr(node, "kind", None), "name", "") == "CLASS")
    if not under and not is_class:
        return None
    authoritative = _parameters_authoritative(tracer)
    if is_class:
        return {"scope": path, "canonical_id": path,
                "kind": "class", "module_type": path, "parent": None,
                "children": [], "ports": [], "parameters": [],
                "parameters_authoritative": authoritative,
                "signals": [],
                "members": session_ops_node_dicts(tracer.trace_class_members(path)),
                "instances": session_ops_node_dicts(tracer.trace_class_instances(path))}
    if "." not in path:
        # Snapshot/live roots may be absent from MIG.topInstances; a dotted
        # generate scope is handled below.  A no-dot prefix with descendants is
        # the top scope, not a generate block.
        children = _scope_children(tracer, path)
        signals = _scope_signals(tracer, path)
        ports = [{**s, "internal_signal": s["canonical_id"]}
                 for s in signals if s.get("is_port")]
        return {"scope": path, "canonical_id": path, "kind": "instance",
                "module_type": path, "parent": None, "children": children,
                "ports": ports, "parameters": _scope_parameters(tracer, path),
                "parameters_authoritative": authoritative,
                "signals": signals, "members": [], "instances": []}
    return {"scope": path, "canonical_id": path,
            "kind": "generate", "module_type": "generate",
            "parent": path.rsplit(".", 1)[0] if "." in path else None,
            "children": [], "ports": [], "parameters": [],
            "parameters_authoritative": authoritative,
            "signals": _scope_signals(tracer, path),
            "members": [], "instances": []}


def scope(tracer, path: str) -> dict:
    path = normalize_scope_path(tracer, path)
    mig = tracer.get_module_graph()
    inst = mig.get_instance(path) if mig is not None else None
    top = None
    if inst is None:
        adapter = tracer._get_adapter()
        top = next((t for t in getattr(adapter._root, "topInstances", [])
                    if getattr(t, "hierarchicalPath", None) == path), None)
    if inst is None and top is None:
        fallback = _scope_fallback(tracer, path)
        if fallback is None:
            raise TargetNotFoundError(f"scope not found: {path}")
        return fallback
    children = [{"full_path": i.full_path, "name": i.name,
                 "module_type": i.module_type, "canonical_id": i.full_path}
                for i in tracer.get_instances() if i.parent == path]
    module_type = (inst.module_type if inst is not None
                   else getattr(top, "name", path))
    return {"scope": path, "canonical_id": path,
            "kind": "instance", "module_type": module_type,
            "parent": inst.parent if inst is not None else None,
            "children": children, "ports": _scope_ports(tracer, path, inst),
            "parameters": _scope_parameters(tracer, path),
            "parameters_authoritative": _parameters_authoritative(tracer),
            "signals": _scope_signals(tracer, path),
            "members": [], "instances": []}


def session_ops_node_dicts(nodes) -> list[dict]:
    rows = []
    for node in nodes:
        width = getattr(node, "width", None)
        rows.append({
            "id": getattr(node, "id", None),
            "name": getattr(node, "name", None),
            "kind": getattr(getattr(node, "kind", None), "name",
                            str(getattr(node, "kind", ""))),
            "module": getattr(node, "module", None),
            "width": list(width) if width else None,
        })
    return rows
