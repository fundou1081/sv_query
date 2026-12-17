"""Shared claim/connection verification semantics (P197.2).

The CLI and GraphSession must never implement different verdicts for the same
claim. Resolution policy is injected by the caller; graph/edge semantics live
here exactly once.
"""
from __future__ import annotations

import logging

import networkx as nx

from ..graph import contracts
from ..graph.models import EdgeKind, NodeKind
from ..semantic.driver_contract import get_resolved_driver
from .expr_bit_mapping import packed_member_has_unknown_parent_mapping

logger = logging.getLogger(__name__)


def claim_result(claim: dict, status: str, *, reason="", evidence=None,
                 counterevidence=None, unknown_kind="") -> dict:
    result = {"claim": claim, "status": status, "reason": reason,
              "evidence": evidence or [], "counterevidence": counterevidence or []}
    if status == "unknown":
        kind = unknown_kind or "unverifiable"
        result["machine"] = {
            "status": "unknown",
            "unknown_kind": kind,
            "unresolved_endpoint": kind == "unresolved_endpoint",
        }
    return result


class ClaimValidationError(ValueError):
    """Claim shape is invalid (request error, not a verdict)."""

    error_code = "E_INVALID_REQUEST"


_CLAIM_TYPES = ("driver", "path", "connection", "bit")
_BOOL_FIELDS = ("transitive", "bidirectional")


def _validate_claim_fields(claim: dict, typ: str) -> None:
    string_fields = {
        "driver": ("signal", "driver"),
        "path": ("from", "to"),
        "connection": ("instance", "port", "internal"),
        "bit": ("source", "target"),
    }[typ]
    for field in string_fields:
        if field in claim and not isinstance(claim[field], str):
            raise ClaimValidationError(f"claim.{field} must be a string")
    nodes = claim.get("nodes")
    if nodes is not None and (not isinstance(nodes, list)
                              or not all(isinstance(n, str) for n in nodes)):
        raise ClaimValidationError("claim.nodes must be a list of strings")


def validate_claim(claim: object) -> str:
    """Validate the public claim shape and return its type.

    Input-shape errors are errors, not ``unknown`` verdicts.  Both CLI and
    GraphSession call this before dispatch so a string ``"false"`` cannot
    become a truthy ``transitive`` proof.
    """
    if not isinstance(claim, dict):
        raise ClaimValidationError("claim must be an object")
    typ = claim.get("type")
    if not isinstance(typ, str) or typ not in _CLAIM_TYPES:
        raise ClaimValidationError(
            f"unknown claim type: {typ!r} (driver|path|connection|bit)")
    for field in _BOOL_FIELDS:
        if field in claim and not isinstance(claim[field], bool):
            raise ClaimValidationError(f"claim.{field} must be boolean")
    _validate_claim_fields(claim, typ)
    return typ


def _node_has_function_call(node) -> bool:
    return bool((getattr(node, "extra", None) or {}).get("function_call"))


def _legacy_port_claim_unknown(graph, node_id: str | None) -> bool:
    """Legacy/unmarked snapshot: any port-endpoint layout claim is refused."""
    if not getattr(graph, "legacy_port_layout", False):
        return False
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return False
    if getattr(node, "is_port", False):
        return True
    return bool((getattr(node, "extra", None) or {}).get("port_derived"))


def _legacy_element_claim_unknown(graph, node_id: str | None) -> bool:
    """Legacy/unmarked snapshot: an element/select layout claim is refused.

    P215.3.2e-1: a stale 1.0 payload has no element fact-family marker, and a
    legacy element node carries a parent (or ``array_element``) but not the
    semantic ``layout_source`` tag.  Its ``(1,0)`` is not ``None``, so the
    width-only check alone would wrongly verify a 1-bit element.
    """
    if not getattr(graph, "legacy_element_layout", False):
        return False
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    if extra.get("layout_source") == "semantic":
        return False
    return bool(extra.get("array_element")) or bool(getattr(node, "parent", None))


def _legacy_expression_claim_unknown(graph, ref) -> bool:
    """Legacy/unmarked snapshot: a per-leaf selected-ref claim is refused."""
    if not getattr(graph, "legacy_expression_layout", False):
        return False
    return ref is not None and getattr(ref, "select", None) is not None


def _node_is_function_return(graph, node_id: str) -> bool:
    func_info = getattr(graph, "_func_info", None) or {}
    for name in func_info:
        suffix = "." + str(name)
        if node_id == name or str(node_id)[-len(suffix):] == suffix:
            return True
    return False


def _legacy_procedural_claim_unknown(graph, node_id: str | None) -> bool:
    """Legacy/unmarked snapshot: a procedural/class-property claim is refused.

    P215.3.2e-2 (P2-E): function return, formal-argument and class-property
    layout facts carry ``procedural_layout_authority``.  A stale 1.0 payload
    without that marker may hold a ``(1,0)`` return node or a ``(0,0)`` class
    scalar, so the claim path must force explicit unknown instead of verifying.
    """
    if not getattr(graph, "legacy_procedural_layout", False):
        return False
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    if extra.get("procedural_layout"):
        return True
    if getattr(node, "kind", None) is NodeKind.CLASS_PROPERTY:
        return True
    if getattr(node, "kind", None) is not NodeKind.SIGNAL:
        return False
    return _node_is_function_return(graph, str(node_id))


def _applicability_child_marker(extra: dict) -> bool:
    """Non-class-3 typed child marker (new or legacy universal form)."""
    if extra.get("typed_kind") is not None:
        return False
    return (extra.get("typed_parent") is not None
            or extra.get("typed_applicability_parent") is not None)


def _is_typed_applicability_bit(graph, node_id: str | None) -> bool:
    """A bit child materialized by the direct-copy typed applicability stage."""
    node = graph.get_node(node_id) if node_id else None
    if node is None or not getattr(node, "parent", None):
        return False
    return any(
        _applicability_child_marker(edge.extra or {})
        for src in graph.predecessors(node_id)
        for edge in graph.get_edges(src, node_id)
        if edge.kind == EdgeKind.DRIVER)


def _legacy_typed_applicability_claim_unknown(graph, node_id: str | None) -> bool:
    """Unmarked 1.0 snapshot: a typed-applicability bit claim is unknown.

    P215.3.2f widens typed bit production from a class whitelist to every
    compilable DRIVER edge.  A stale payload without the additive marker may
    carry direct-copy bit children whose legacy applicability is not the same
    fact, so the claim must fail closed (P215.5 owns snapshot v2).
    """
    if not getattr(graph, "legacy_typed_applicability", False):
        return False
    return _is_typed_applicability_bit(graph, node_id)


def _provenance_claim_unknown(graph, node_id: str | None) -> bool:
    return (
        _legacy_port_claim_unknown(graph, node_id)
        or _legacy_element_claim_unknown(graph, node_id)
        or _legacy_procedural_claim_unknown(graph, node_id)
        or _legacy_typed_applicability_claim_unknown(graph, node_id)
        or _port_typed_bit_unknown(graph, node_id, instance_only=True)
    )


def _node_layout_unknown(graph, node_id: str | None) -> bool:
    """True when a node or its parent chain has explicit-unknown width."""
    if _provenance_claim_unknown(graph, node_id):
        return True
    current = node_id
    seen = set()
    while current and current not in seen:
        seen.add(current)
        node = graph.get_node(current)
        if node is None:
            return False
        if getattr(node, "width", None) is None:
            return True
        parent = getattr(node, "parent", None)
        if not parent or parent == current:
            return False
        current = parent
    return False


def _node_layout_authority_unknown(graph, node_id: str | None) -> bool:
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return False
    if _legacy_port_claim_unknown(graph, node_id):
        return True
    if _legacy_element_claim_unknown(graph, node_id):
        return True
    if _legacy_procedural_claim_unknown(graph, node_id):
        return True
    width = getattr(node, "width", None)
    return width is None


def _ref_layout_unknown(graph, ref) -> bool:
    if ref is None:
        return False
    if _legacy_port_claim_unknown(graph, getattr(ref, "id", None)):
        return True
    if _legacy_expression_claim_unknown(graph, ref):
        return True
    if _legacy_procedural_claim_unknown(graph, getattr(ref, "id", None)):
        return True
    if (getattr(ref, "width", None) is not None
            and getattr(ref, "signed", None) is not None):
        return False
    return _node_layout_authority_unknown(graph, getattr(ref, "id", None))


def _driver_edge_target_refs_unknown(graph, src: str, dst: str) -> bool:
    for edge in graph.get_edges(src, dst):
        if edge.kind is not EdgeKind.DRIVER:
            continue
        driver = get_resolved_driver(edge)
        if driver is None:
            # P215.3.2e-1: an unmarked legacy payload may predate the resolved
            # driver contract entirely.  Without it the selected-ref provenance
            # is unknown, so the conservative claim verdict is unknown.
            if getattr(graph, "legacy_expression_layout", False):
                return True
            continue
        if driver.unsupported == "missing_driver":
            if _node_layout_authority_unknown(graph, src):
                return True
            continue
        if any(_ref_layout_unknown(graph, ref) for ref in driver.refs):
            return True
        if _ref_layout_unknown(graph, driver.dst_ref):
            return True
    return False


def _driver_edge_source_refs_unknown(graph, src: str, dst: str) -> bool:
    for edge in graph.get_edges(src, dst):
        if edge.kind is not EdgeKind.DRIVER:
            continue
        driver = get_resolved_driver(edge)
        if driver is None:
            if getattr(graph, "legacy_expression_layout", False):
                return True
            continue
        if driver.unsupported == "missing_driver":
            if _node_layout_authority_unknown(graph, src):
                return True
            continue
        if any(getattr(ref, "id", None) == src
               and _ref_layout_unknown(graph, ref)
               for ref in driver.refs):
            return True
    return False


def _claim_has_unknown_driver_ref(graph, sid: str, did: str) -> bool:
    # Target-incoming refs are claim-relevant only when their source can reach
    # the target from the claimed driver; unrelated drivers do not taint it.
    reachable = nx.descendants(graph, did) | {did}
    for src in graph.predecessors(sid):
        if src not in reachable:
            continue
        if _driver_edge_target_refs_unknown(graph, src, sid):
            return True
    # For the claimed driver, inspect only its own source refs on outgoing
    # edges; unrelated destinations on other edges must not affect this claim.
    for dst in graph.successors(did):
        if _driver_edge_source_refs_unknown(graph, did, dst):
            return True
    return False


def _claim_has_unknown_layout(graph, sid: str, did: str,
                              drivers: set[str]) -> bool:
    # Only the claim endpoints and claim-relevant DriverRefs decide the layout
    # verdict.  An unrelated sibling driver with unknown layout (e.g. a real
    # port co-driving the target) must not taint a known driver claim.
    return (_node_layout_unknown(graph, sid)
            or _node_layout_unknown(graph, did)
            or _claim_has_unknown_driver_ref(graph, sid, did))


def _instance_scoped(node) -> bool:
    """Structural instance scope: the node's module path has a dot.

    Avoids signal-id string heuristics; ``top.y`` has module ``top`` while an
    instance port ``top.u.y`` has module ``top.u``.
    """
    module = getattr(node, "module", "") or ""
    return any(char == "." for char in module)


def _typed_applicability_only_edge(edge) -> bool:
    """True for a non-class-3 typed child (new or legacy universal marker).

    Backward-compatible guard: a ``13bfb758`` warm cache/snapshot carries the
    old universal ``typed_parent`` marker on direct-copy children (no
    ``typed_kind``); it must stay ``unknown`` exactly like the new
    ``typed_applicability_*`` marker.  Class-3 literal/repeat children carry
    ``typed_kind`` and keep their registered query authority.
    """
    extra = getattr(edge, "extra", None) or {}
    if getattr(edge, "kind", None) != EdgeKind.DRIVER:
        return False
    if extra.get("typed_kind") is not None:
        return False
    return (extra.get("typed_applicability_parent") is not None
            or extra.get("typed_parent") is not None)


def _bit_port_parent(graph, node_id: str | None, *,
                     instance_only: bool):
    """Parent port node of a bit endpoint, or ``None`` when not a port bit."""
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return None
    parent = getattr(node, "parent", None)
    if not parent:
        return None
    pnode = graph.get_node(parent)
    if pnode is None or not pnode.is_port:
        return None
    if instance_only and not _instance_scoped(pnode):
        return None
    return pnode


def _applicability_only_between(graph, a: str, b: str) -> bool:
    return any(_typed_applicability_only_edge(edge)
               for left, right in ((a, b), (b, a))
               for edge in graph.get_edges(left, right))


def _incoming_applicability_only(graph, node_id: str | None) -> bool:
    if not node_id:
        return False
    return any(_typed_applicability_only_edge(edge)
               for src in graph.predecessors(node_id)
               for edge in graph.get_edges(src, node_id))


def _port_typed_fallback_unknown(graph, sid: str, did: str,
                                 *, instance_only: bool) -> bool:
    """P215.3.2f A02 authority: port typed bits are not claim evidence yet.

    A typed applicability bit child inside a port copies the internal port, but
    its external tie/CONNECTION is still coarse until P215.4.  The registered
    A02 contract therefore keeps claims/paths across such ports ``unknown``
    instead of surfacing false ``verified``/``contradicted``.
    """
    if _bit_port_parent(graph, sid, instance_only=instance_only) is None:
        return False
    if _bit_port_parent(graph, did, instance_only=instance_only) is None:
        return False
    return _applicability_only_between(graph, sid, did)


def _instance_port_typed_fallback_unknown(graph, sid: str, did: str) -> bool:
    return _port_typed_fallback_unknown(graph, sid, did, instance_only=True)


def _port_typed_bit_unknown(graph, node_id: str | None, *,
                            instance_only: bool) -> bool:
    if _bit_port_parent(graph, node_id, instance_only=instance_only) is None:
        return False
    return _incoming_applicability_only(graph, node_id)


def _claim_unknown_layout_reason(graph, sid: str, did: str,
                                 drivers: set[str]) -> str:
    if _instance_port_typed_fallback_unknown(graph, sid, did):
        return "instance port connection is unresolved until P215.4"
    if _claim_has_unknown_layout(graph, sid, did, drivers):
        return "declaration layout is unknown"
    if packed_member_has_unknown_parent_mapping(graph, sid):
        return "packed member parent mapping is unresolved"
    if _claim_has_function_call_layout(graph, sid, did, drivers):
        return "function call layout/value is unresolved"
    return ""


def _claim_has_function_call_layout(graph, sid: str, did: str,
                                      drivers: set[str]) -> bool:
    return (
        _node_has_function_call(graph.get_node(sid))
        or _node_has_function_call(graph.get_node(did))
        or any(_node_has_function_call(graph.get_node(item))
               for item in drivers)
    )


def verify_driver(tracer, graph, claim: dict, resolve) -> dict:
    sig, drv = claim.get("signal"), claim.get("driver")
    if not sig or not drv:
        return claim_result(claim, "unknown", reason="claim requires signal + driver")
    sid, sstat = resolve(graph, sig)
    if not sid:
        return claim_result(claim, "unknown", reason=f"signal {sig!r} {sstat}",
                            unknown_kind="unresolved_endpoint")
    if sstat == "bit_base_fallback":
        return claim_result(claim, "unknown",
                            reason="bit node missing; only parent bus exists",
                            unknown_kind="unverifiable")
    did, dstat = resolve(graph, drv)
    if not did:
        return claim_result(claim, "unknown", reason=f"driver {drv!r} {dstat}",
                            unknown_kind="unresolved_endpoint")
    if dstat == "bit_base_fallback":
        return claim_result(claim, "unknown",
                            reason="bit node missing; only parent bus exists",
                            unknown_kind="unverifiable")
    depth = None if claim.get("transitive") else 1
    drivers = {x.id for x in tracer.trace_fanin(sid, depth=depth)}
    unknown_reason = _claim_unknown_layout_reason(graph, sid, did, drivers)
    if unknown_reason:
        return claim_result(claim, "unknown", reason=unknown_reason,
                            unknown_kind="unverifiable")
    if did in drivers:
        return claim_result(claim, "verified", evidence=[
            {"kind": "fanin", "signal": sid, "driver": did,
             "transitive": depth is None}])
    return claim_result(claim, "contradicted",
                        reason=f"{did} is not in fanin({sid}, depth={depth})",
                        counterevidence=[{"kind": "fanin", "signal": sid,
                                          "actual_drivers": sorted(drivers)[:50]}])


def _explicit_path(claim, graph, resolved, sid, did) -> dict:
    if not resolved or resolved[0] != sid or resolved[-1] != did:
        return claim_result(claim, "contradicted",
                            reason="path endpoints do not match from/to")
    missing = []
    for a, b in zip(resolved, resolved[1:], strict=False):
        if not contracts.has_data_edge(graph.get_edges(a, b)):
            missing.append({"from": a, "to": b})
    if claim.get("bidirectional"):
        rev = list(reversed(resolved))
        for a, b in zip(rev, rev[1:], strict=False):
            if not contracts.has_data_edge(graph.get_edges(a, b)):
                missing.append({"from": a, "to": b, "direction": "reverse"})
    if missing:
        return claim_result(claim, "contradicted",
                            reason="claimed path edges missing (data edges only)",
                            counterevidence=missing)
    return claim_result(claim, "verified", evidence=[
        {"kind": "path", "nodes": resolved, "edge_policy": "data_edges_only",
         "bidirectional": bool(claim.get("bidirectional"))}])


def _reachable_path(tracer, claim, sid, did) -> dict:
    try:
        resolver = tracer.get_path_resolver()
        if resolver is None:
            raise RuntimeError("path resolver unavailable")
        reachable = resolver.find_path(sid, did, directed=True) is not None
        bidirectional = bool(claim.get("bidirectional"))
        reverse = (resolver.find_path(did, sid, directed=True) is not None
                   if bidirectional else None)
    except Exception as exc:
        logger.debug("path search failed: %s", exc)
        return claim_result(claim, "unknown", reason=f"path search failed: {exc}")
    if reachable and (reverse is None or reverse):
        return claim_result(claim, "verified", evidence=[
            {"kind": "reachable", "from": sid, "to": did,
             "bidirectional": bidirectional}])
    if reverse is None:
        reason = f"path check failed (forward={reachable})"
    else:
        reason = f"path check failed (forward={reachable}, reverse={reverse})"
    return claim_result(claim, "contradicted", reason=reason)


def _resolve_path_node(graph, value, resolve):
    rid, status = resolve(graph, value)
    if not rid or status == "bit_base_fallback":
        return "", status or "unresolved_endpoint"
    return rid, status


def _port_typed_unknown_claim(claim: dict) -> dict:
    return claim_result(
        claim, "unknown",
        reason="port bit connection is unresolved until P215.4",
        unknown_kind="unverifiable")


def _path_has_port_typed_fallback(graph, resolved) -> bool:
    return any(
        _port_typed_fallback_unknown(graph, a, b, instance_only=False)
        for a, b in zip(resolved, resolved[1:], strict=False))


def _resolve_path_nodes(graph, nodes, resolve):
    resolved = []
    for name in nodes:
        rid, rstat = _resolve_path_node(graph, name, resolve)
        if not rid:
            return None, (name, rstat)
        resolved.append(rid)
    return resolved, None


def verify_path(tracer, graph, claim: dict, resolve) -> dict:
    src, dst, nodes = claim.get("from"), claim.get("to"), claim.get("nodes")
    if not src or not dst:
        return claim_result(claim, "unknown", reason="claim requires from + to")
    sid, _ = _resolve_path_node(graph, src, resolve)
    did, _ = _resolve_path_node(graph, dst, resolve)
    if not sid or not did:
        return claim_result(claim, "unknown",
                            reason=f"endpoint unresolved: {src!r}/{dst!r}",
                            unknown_kind="unresolved_endpoint")
    if not nodes:
        if (_port_typed_bit_unknown(graph, sid, instance_only=False)
                or _port_typed_bit_unknown(graph, did, instance_only=False)):
            return _port_typed_unknown_claim(claim)
        return _reachable_path(tracer, claim, sid, did)
    resolved, missing = _resolve_path_nodes(graph, nodes, resolve)
    if missing is not None:
        name, rstat = missing
        return claim_result(claim, "unknown",
                            reason=f"path node {name!r} {rstat}",
                            unknown_kind="unresolved_endpoint")
    if _path_has_port_typed_fallback(graph, resolved):
        return _port_typed_unknown_claim(claim)
    return _explicit_path(claim, graph, resolved, sid, did)


def verify_connection(tracer, graph, claim: dict, resolve=None) -> dict:
    inst_path = claim.get("instance")
    port_name = claim.get("port")
    internal = claim.get("internal")
    if not inst_path or not port_name or not internal:
        return claim_result(claim, "unknown",
                            reason="claim requires instance + port + internal")
    mig = tracer.get_module_graph()
    inst = mig.get_instance(inst_path) if mig is not None else None
    if inst is None:
        return claim_result(claim, "unknown", reason=f"instance {inst_path!r} not found")
    port = getattr(inst, "ports", {}).get(port_name)
    if port is None:
        return claim_result(claim, "unknown", reason=f"port {port_name!r} not found")
    actual = getattr(port, "internal_signal", None)
    if actual == internal:
        return claim_result(claim, "verified", evidence=[
            {"kind": "connection", "instance": inst_path,
             "port": port_name, "internal_signal": actual}])
    return claim_result(claim, "contradicted", reason="internal signal mismatch",
                        counterevidence=[{"actual_internal_signal": actual}])


def _bit_edge_result(claim: dict, graph, sid: str, tid: str) -> dict:
    edges = graph.get_edges(sid, tid)
    if contracts.has_data_edge(edges):
        # Bus -> bit is accepted; CLOCK/RESET/structural edges are not proof.
        return claim_result(claim, "verified", evidence=[
            {"kind": "edge", "from": sid, "to": tid,
             "edge_policy": "data_edges_only"}])
    if edges:
        return claim_result(claim, "contradicted",
                            reason="no data edge (control/metadata only)",
                            counterevidence=[{"from": sid, "to": tid,
                                              "edge_policy": "data_edges_only"}])
    return claim_result(claim, "contradicted",
                        reason=f"no direct edge {sid} -> {tid}",
                        counterevidence=[{"from": sid, "to": tid}])


def _bit_endpoints(claim: dict, graph, resolve):
    target, source = claim.get("target"), claim.get("source")
    if not target or not source:
        return "", "", claim_result(
            claim, "unknown", reason="claim requires target + source")
    tid, tstat = resolve(graph, target)
    sid, sstat = resolve(graph, source)
    if not tid or not sid:
        return "", "", claim_result(
            claim, "unknown",
            reason=f"bit endpoint unresolved: {target!r}/{source!r}",
            unknown_kind="unresolved_endpoint")
    if tstat == "bit_base_fallback" or sstat == "bit_base_fallback":
        return "", "", claim_result(
            claim, "unknown",
            reason="bit node missing; only parent bus exists",
            unknown_kind="unverifiable")
    return sid, tid, None


def verify_bit(tracer, graph, claim: dict, resolve) -> dict:
    sid, tid, error = _bit_endpoints(claim, graph, resolve)
    if error is not None:
        return error
    if _node_layout_unknown(graph, sid) or _node_layout_unknown(graph, tid):
        return claim_result(claim, "unknown",
                            reason="declaration layout is unknown",
                            unknown_kind="unverifiable")
    return _bit_edge_result(claim, graph, sid, tid)

def verify_claim(tracer, claim: object, resolve) -> dict:
    typ = validate_claim(claim)
    assert isinstance(claim, dict)
    handlers = {"driver": verify_driver, "path": verify_path,
                "connection": verify_connection, "bit": verify_bit}
    graph = tracer.get_graph()
    return handlers[typ](tracer, graph, claim, resolve)


def connection_check(tracer, graph) -> dict:
    mig = tracer.get_module_graph()
    if mig is None:
        return {"check": "connection", "status": "unknown", "checked": 0,
                "skipped": 0, "violations": [],
                "error": "module instance graph missing"}
    violations = []
    checked = skipped = 0
    for inst_path, inst in sorted(mig.instances.items()):
        for port_name, port in sorted(getattr(inst, "ports", {}).items()):
            internal = getattr(port, "internal_signal", None)
            if not internal:
                skipped += 1
                continue
            checked += 1
            if internal not in graph:
                violations.append({"check": "connection", "kind": "internal_missing",
                                   "instance": inst_path, "port": port_name,
                                   "internal_signal": internal})
                continue
            port_id = f"{inst_path}.{port_name}"
            if port_id not in graph:
                violations.append({"check": "connection", "kind": "port_node_missing",
                                   "instance": inst_path, "port": port_name,
                                   "port_id": port_id, "internal_signal": internal})
    status = "unknown" if checked == 0 else ("fail" if violations else "pass")
    result = {"check": "connection", "status": status, "checked": checked,
              "skipped": skipped, "violations": violations, "truncated": False}
    if checked == 0:
        result["error"] = "no applicable instance ports"
    return result
