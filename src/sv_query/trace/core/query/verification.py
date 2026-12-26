"""Shared claim/connection verification semantics (P197.2 / P215.4c).

The CLI and GraphSession must never implement different verdicts for the same
claim. Resolution policy is injected by the caller; graph/edge semantics live
here exactly once.  UNKNOWN is consulted before membership/edge/reachability.
"""
from __future__ import annotations

import logging

import networkx as nx

from ..graph import contracts
from ..graph.models import EdgeKind, NodeKind
from ..semantic.driver_contract import get_resolved_driver
from .bit_projection import bit_projection_unknown
from .connection_provenance import connection_claim_unknown
from .expr_bit_mapping import packed_member_has_unknown_parent_mapping
from .query_provenance import (
    NEW_QUERY_UNKNOWN_KINDS,
    UNKNOWN_RESOLUTIONS,
    QueryOutcome,
    QueryUnknown,
    classify_node,
    evaluate_legacy_unknown,
    make_unknown,
    semantic_node_precision,
    unknown_dict,
)

logger = logging.getLogger(__name__)


def claim_result(claim: dict, status: str, *, reason="", evidence=None,
                 counterevidence=None, unknown_kind="",
                 query_unknown: QueryUnknown | None = None) -> dict:
    result = {"claim": claim, "status": status, "reason": reason,
              "evidence": evidence or [], "counterevidence": counterevidence or []}
    if status == "unknown":
        kind = unknown_kind or (query_unknown.kind if query_unknown else "unverifiable")
        machine = {
            "status": "unknown",
            "unknown_kind": kind,
            "unresolved_endpoint": kind == "unresolved_endpoint",
        }
        if (query_unknown is not None
                and query_unknown.kind in NEW_QUERY_UNKNOWN_KINDS):
            machine["query_unknown"] = unknown_dict(query_unknown)
        result["machine"] = machine
    return result


class ClaimValidationError(ValueError):
    """Claim shape is invalid (request error, not a verdict)."""

    error_code = "E_INVALID_REQUEST"


_CLAIM_TYPES = ("driver", "path", "connection", "bit")
_BOOL_FIELDS = ("transitive", "bidirectional")

#: Single claim-schema authority (shared with ``capabilities``).
CLAIM_REQUIRED_FIELDS = {
    "driver": ("signal", "driver"),
    "path": ("from", "to"),
    "connection": ("instance", "port", "internal"),
    "bit": ("target", "source"),
}


def _validate_claim_fields(claim: dict, typ: str) -> None:
    for field in CLAIM_REQUIRED_FIELDS[typ]:
        if field not in claim or not isinstance(claim.get(field), str):
            raise ClaimValidationError(f"claim.{field} is required (string)")
    nodes = claim.get("nodes")
    if nodes is not None and (not isinstance(nodes, list)
                              or not all(isinstance(n, str) for n in nodes)):
        raise ClaimValidationError("claim.nodes must be a list of strings")


def validate_claim(claim: object) -> str:
    """Validate the public claim shape and return its type."""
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
    if not getattr(graph, "legacy_port_layout", False):
        return False
    node = graph.get_node(node_id) if node_id else None
    if node is None:
        return False
    if getattr(node, "is_port", False):
        return True
    return bool((getattr(node, "extra", None) or {}).get("port_derived"))


def _legacy_element_claim_unknown(graph, node_id: str | None) -> bool:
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


def _node_layout_unknown(graph, node_id: str | None) -> bool:
    if not node_id or graph is None:
        return False
    node = graph.get_node(node_id)
    if node is None:
        return False
    return classify_node(graph, node).unknown is not None


def _node_layout_authority_unknown(graph, node_id: str | None) -> bool:
    node = graph.get_node(node_id) if node_id and graph is not None else None
    if node is None:
        return False
    if (classify_node(graph, node).unknown is not None):
        return True
    return getattr(node, "width", None) is None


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
            if getattr(graph, "legacy_expression_layout", False):
                return True
            return True
        if driver.unsupported == "missing_driver":
            # Q7: a contractless edge is an explicit unknown target fact; never
            # verify through a known source node on the other end.
            return True
        # P215.5: a legacy-IR snapshot cannot verify through expression refs.
        if getattr(graph, "legacy_expression_ir", False) and getattr(edge, "expr_id", ""):
            return True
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
            return True
        if driver.unsupported == "missing_driver":
            # Q7: contractless edge never verifies through a known source.
            return True
        if getattr(graph, "legacy_expression_ir", False) and getattr(edge, "expr_id", ""):
            return True
        if any(getattr(ref, "id", None) == src
               and _ref_layout_unknown(graph, ref)
               for ref in driver.refs):
            return True
    return False


def _claim_has_unknown_driver_ref(graph, sid: str, did: str) -> bool:
    reachable = nx.descendants(graph, did) | {did}
    for src in graph.predecessors(sid):
        if src not in reachable:
            continue
        if _driver_edge_target_refs_unknown(graph, src, sid):
            return True
    for dst in graph.successors(did):
        if _driver_edge_source_refs_unknown(graph, did, dst):
            return True
    return False



def _claim_has_missing_driver_contract(graph, sid: str, did: str) -> bool:
    """Q7: a deciding contractless DRIVER edge is an explicit unknown fact."""
    reachable = nx.descendants(graph, did) | {did}
    for src in graph.predecessors(sid):
        if src not in reachable:
            continue
        for edge in graph.get_edges(src, sid):
            if edge.kind is not EdgeKind.DRIVER:
                continue
            driver = get_resolved_driver(edge)
            if driver is not None and driver.unsupported == "missing_driver":
                return True
    return False


def _claim_has_unknown_layout(graph, sid: str, did: str,
                              drivers: set[str]) -> bool:
    return (_node_layout_unknown(graph, sid)
            or _node_layout_unknown(graph, did)
            or _claim_has_unknown_driver_ref(graph, sid, did))


def _typed_applicability_only_edge(edge) -> bool:
    extra = getattr(edge, "extra", None) or {}
    if getattr(edge, "kind", None) != EdgeKind.DRIVER:
        return False
    # Literal/replication typed children are value-producing; slice/bit typed
    # children remain applicability-only (the R5/A02 port-connection guard must
    # stay unchanged in P215.4d).
    typed_kind = extra.get("typed_kind")
    if typed_kind == "literal" or typed_kind == "replication":
        return False
    return (extra.get("typed_applicability_parent") is not None
            or extra.get("typed_parent") is not None)


def _claim_has_function_call_layout(graph, sid: str, did: str,
                                    drivers: set[str]) -> bool:
    return (
        _node_has_function_call(graph.get_node(sid))
        or _node_has_function_call(graph.get_node(did))
        or any(_node_has_function_call(graph.get_node(item))
               for item in drivers)
    )


_CALL_REASON_KINDS = frozenset({
    "dynamic_index", "runtime_system_call", "unsupported_expression_mapping",
    "unknown_layout", "task_formal_unmodeled", "function_call",
})


def _claim_has_runtime_marker(graph, sid: str, did: str,
                              drivers: set[str]) -> bool:
    for node_id in (sid, did, *sorted(drivers)):
        node = graph.get_node(node_id)
        if (getattr(node, "extra", None) or {}).get("runtime_system_call"):
            return True
    return False


def _call_unknown_kind(graph, sid: str, did: str, drivers: set[str]) -> str:
    """P2-B: keep the CallCompleteness reason kind, not a blanket marker."""
    for node_id in (sid, did, *sorted(drivers)):
        node = graph.get_node(node_id)
        extra = getattr(node, "extra", None) or {}
        reason = extra.get("call_completeness_reason")
        if reason in _CALL_REASON_KINDS:
            return reason
    return "function_call"


def _node_has_dynamic_marker(graph, node_id: str) -> bool:
    """True when the deciding node or its parent chain carries a semantic
    dynamic-index marker (``extra.dynamic`` / ``extra.dynamic_element``).

    P217 Q02: this is provenance metadata already present on the graph; it is
    never derived from an id/name regex (AGENTS rule 11).
    """
    seen: set[str] = set()
    node = graph.get_node(node_id)
    while node is not None and node.id not in seen:
        seen.add(node.id)
        extra = getattr(node, "extra", None) or {}
        if extra.get("dynamic") or extra.get("dynamic_element"):
            return True
        parent = getattr(node, "parent", None)
        node = graph.get_node(parent) if parent else None
    return False


def _dynamic_claim_node(graph, node_ids) -> bool:
    return any(_node_has_dynamic_marker(graph, nid) for nid in node_ids)


def _claim_dynamic_unknown(claim, graph, node_ids) -> dict | None:
    """Marker-only dynamic unknown shape: ``unknown_kind`` and no query_unknown.

    Matches P215.4c row 19 / ``_bit_node_unknown``: a marker-only kind never
    emits a ``QueryUnknown`` object.
    """
    if not _dynamic_claim_node(graph, node_ids):
        return None
    unknown = make_unknown("dynamic_index")
    return claim_result(claim, "unknown", reason=unknown.reason,
                        unknown_kind=unknown.kind)


def _legacy_claim_unknown(graph, sid: str, did: str):
    """Legacy snapshot predicates (node/edge/ref), or None."""
    for node_id in (sid, did):
        legacy = evaluate_legacy_unknown(graph, node_id)
        if legacy is not None:
            return legacy.reason, legacy.kind, legacy
    edges = [edge for src in graph.predecessors(sid)
             for edge in graph.get_edges(src, sid)]
    legacy = evaluate_legacy_unknown(graph, None, edges=edges)
    if legacy is not None:
        return legacy.reason, legacy.kind, legacy
    return None


def _claim_unknown_info(graph, sid: str, did: str, drivers: set[str]):
    """Return (reason, kind, QueryUnknown | None) for claim-level guards."""
    # P215.4c decision-table row 16: a legacy-snapshot flag family wins with
    # its `legacy_snapshot_*` kind "regardless of marker".  Only when the node
    # is NOT legacy does the dynamic marker (row 19) decide, and it must not be
    # preempted by the layout / packed-member guards (marker-only, no
    # query_unknown).
    legacy = _legacy_claim_unknown(graph, sid, did)
    if legacy is not None:
        return legacy
    if _dynamic_claim_node(graph, (sid, did, *sorted(drivers))):
        unknown = make_unknown("dynamic_index")
        return unknown.reason, "dynamic_index", None
    connection = connection_claim_unknown(graph, [sid, did])
    if connection is not None:
        return connection.reason, connection.kind, connection
    if _claim_has_missing_driver_contract(graph, sid, did):
        unknown = make_unknown("missing_driver_contract")
        return unknown.reason, unknown.kind, unknown
    if _claim_has_unknown_layout(graph, sid, did, drivers):
        unknown = make_unknown("unknown_layout")
        return unknown.reason, unknown.kind, unknown
    if packed_member_has_unknown_parent_mapping(graph, sid):
        unknown = make_unknown("packed_member_unknown_mapping")
        return unknown.reason, unknown.kind, unknown
    if _claim_has_runtime_marker(graph, sid, did, drivers):
        unknown = make_unknown("runtime_system_call")
        return unknown.reason, unknown.kind, unknown
    if _claim_has_function_call_layout(graph, sid, did, drivers):
        reason_kind = _call_unknown_kind(graph, sid, did, drivers)
        unknown = make_unknown(reason_kind)
        return unknown.reason, unknown.kind, None
    return "", "", None


def _claim_unknown_layout_reason(graph, sid: str, did: str,
                                 drivers: set[str]) -> str:
    reason, _kind, _unknown = _claim_unknown_info(graph, sid, did, drivers)
    return reason


def _target_from_resolve(graph, raw, resolve):
    from .query_provenance import resolve_target
    target = resolve_target(graph, raw)
    if target.ok or target.resolution in UNKNOWN_RESOLUTIONS:
        return target
    try:
        rid, _ = resolve(graph, raw)
    except Exception as exc:
        logger.debug("target fallback resolve failed for %s: %s", raw, exc)
        rid = None
    if rid and graph.get_node(rid) is not None:
        return resolve_target(graph, rid)
    return target


def _outcome_for_tracer(tracer, sid: str, depth: int | None) -> QueryOutcome:
    if hasattr(tracer, "trace_fanin_outcome"):
        return tracer.trace_fanin_outcome(sid, depth=depth)
    nodes = tracer.trace_fanin(sid, depth=depth)
    return QueryOutcome(tuple(n for n in nodes if hasattr(n, "id")), None)


def _target_unknown_claim(claim, target) -> dict | None:
    if target.unknown is not None:
        return claim_result(
            claim, "unknown", reason=target.unknown.reason,
            unknown_kind=target.unknown.kind, query_unknown=target.unknown)
    if target.ok and target.resolution in UNKNOWN_RESOLUTIONS:
        unknown = target.unknown or make_unknown("unresolved_layout")
        return claim_result(
            claim, "unknown", reason=unknown.reason,
            unknown_kind=unknown.kind, query_unknown=unknown)
    if not target.ok or target.node is None:
        return claim_result(
            claim, "unknown",
            reason=f"endpoint {target.requested!r} {target.resolution}",
            unknown_kind="unresolved_endpoint")
    return None


def _subdriver_composite_target(target_node, extra) -> bool:
    return bool(getattr(target_node, "parent", None)
                or extra.get("array_element")
                or extra.get("packed_member")
                or extra.get("ref_select") is not None)


def _bus_driver_in_list(graph, drivers) -> bool:
    return any(semantic_node_precision(graph.get_node(d), graph) == "bus"
               for d in drivers if graph.get_node(d) is not None)


def _subdriver_claim_unknown(graph, target_node, driver_node,
                             drivers: set[str]) -> bool:
    if target_node is None or driver_node is None:
        return False
    if classify_node(graph, target_node).precision != "bus":
        return False
    if not _subdriver_composite_target(
            target_node, target_node.extra or {}):
        return False
    if classify_node(graph, driver_node).precision != "bit":
        return False
    if driver_node.id in drivers:
        return False
    parent = getattr(driver_node, "parent", None)
    if parent and parent in drivers:
        return True
    return _bus_driver_in_list(graph, drivers)




def _control_edge_between(graph, src: str, dst: str) -> bool:
    for edge in graph.get_edges(src, dst):
        if edge.kind == EdgeKind.CLOCK or edge.kind == EdgeKind.RESET:
            return True
    return False

def _verify_constant_driver(tracer, claim, sid, did, depth):
    """Query-local CONST driver claim (B06 fill constants not in graph)."""
    outcome = _outcome_for_tracer(tracer, sid, depth)
    if outcome.unknown is not None:
        return claim_result(
            claim, "unknown", reason=outcome.unknown.reason,
            unknown_kind=outcome.unknown.kind, query_unknown=outcome.unknown)
    drivers = {x.id for x in outcome.nodes}
    if did in drivers:
        return claim_result(claim, "verified", evidence=[
            {"kind": "fanin", "signal": sid, "driver": did,
             "transitive": depth is None}])
    return claim_result(
        claim, "contradicted",
        reason=f"{did} is not in fanin({sid}, depth={depth})",
        counterevidence=[{"kind": "fanin", "signal": sid,
                          "actual_drivers": sorted(drivers)[:50]}])


def _resolve_verify_targets(graph, claim: dict, sig, drv, resolve):
    starget = _target_from_resolve(graph, sig, resolve)
    error = _target_unknown_claim(claim, starget)
    if error is not None:
        return None, None, error
    dtarget = _target_from_resolve(graph, drv, resolve)
    error = _target_unknown_claim(claim, dtarget)
    if error is not None:
        return None, None, error
    return starget, dtarget, None


def _claim_depth(claim: dict) -> int | None:
    return None if claim.get("transitive") else 1


def _is_query_const_driver(drv, dtarget) -> bool:
    from .constant_fold import is_constant_id as _is_const
    return (_is_const(str(drv)) and dtarget.node is not None
            and getattr(dtarget.node, "kind", None) == NodeKind.CONST)


def _control_edge_result(graph, claim: dict, sid: str, did: str) -> dict | None:
    if not _control_edge_between(graph, did, sid):
        return None
    return claim_result(
        claim, "contradicted",
        reason=f"{did} is a clock/reset control edge, not a data driver of {sid}",
        counterevidence=[{"kind": "control_edge", "signal": sid,
                          "source": did}])


def _final_verify_result(tracer, graph, claim: dict, sid: str, did: str,
                         depth, snode, dnode) -> dict:
    early, drivers = _claim_projection(graph, tracer, claim, sid, did, depth)
    if early is not None:
        return early
    matched = _driver_membership_result(
        graph, claim, sid, did, drivers, depth, snode, dnode)
    if matched is not None:
        return matched
    return claim_result(claim, "contradicted",
                        reason=f"{did} is not in fanin({sid}, depth={depth})",
                        counterevidence=[{"kind": "fanin", "signal": sid,
                                          "actual_drivers": sorted(drivers)[:50]}])


def verify_driver(tracer, graph, claim: dict, resolve) -> dict:
    sig, drv = claim.get("signal"), claim.get("driver")
    if not sig or not drv:
        return claim_result(claim, "unknown", reason="claim requires signal + driver")
    starget, dtarget, error = _resolve_verify_targets(
        graph, claim, sig, drv, resolve)
    if error is not None:
        return error
    depth = _claim_depth(claim)
    if _is_query_const_driver(drv, dtarget):
        return _verify_constant_driver(
            tracer, claim, starget.node.id, dtarget.node.id, depth)
    q7 = _q7_contract_claim(graph, claim, starget, dtarget)
    if q7 is not None:
        return q7
    error = _target_unknown_claim(claim, dtarget)
    if error is not None:
        return error
    sid, did = starget.node.id, dtarget.node.id
    control = _control_edge_result(graph, claim, sid, did)
    if control is not None:
        return control
    return _final_verify_result(
        tracer, graph, claim, sid, did, depth, starget.node, dtarget.node)


def _driver_membership_result(graph, claim, sid, did, drivers, depth,
                              snode, dnode):
    if did in drivers:
        return claim_result(claim, "verified", evidence=[
            {"kind": "fanin", "signal": sid, "driver": did,
             "transitive": depth is None}])
    dparent = _base_coverage_parent(graph, did, drivers)
    if dparent is not None:
        return claim_result(claim, "verified", evidence=[
            {"kind": "fanin_coverage", "signal": sid, "driver": did,
             "base": dparent}])
    if _subdriver_claim_unknown(graph, snode, dnode, drivers):
        unknown = make_unknown("coarse_non_applicable_edge")
        return claim_result(claim, "unknown", reason=unknown.reason,
                            unknown_kind=unknown.kind, query_unknown=unknown)
    return None


def _claim_projection(graph, tracer, claim, sid, did, depth):
    outcome = _outcome_for_tracer(tracer, sid, depth)
    if outcome.unknown is not None:
        return claim_result(
            claim, "unknown", reason=outcome.unknown.reason,
            unknown_kind=outcome.unknown.kind,
            query_unknown=outcome.unknown), set()
    drivers = {x.id for x in outcome.nodes}
    reason, kind, unknown = _claim_unknown_info(graph, sid, did, drivers)
    if reason:
        return claim_result(claim, "unknown", reason=reason,
                            unknown_kind=kind, query_unknown=unknown), drivers
    return None, drivers


def _q7_contract_claim(graph, claim, starget, dtarget):
    if not (starget.ok and dtarget.ok and starget.node is not None
            and dtarget.node is not None):
        return None
    if not _claim_has_missing_driver_contract(
            graph, starget.node.id, dtarget.node.id):
        return None
    unknown = make_unknown("missing_driver_contract")
    return claim_result(claim, "unknown", reason=unknown.reason,
                        unknown_kind=unknown.kind, query_unknown=unknown)


def _base_coverage_parent(graph, did, drivers) -> str | None:
    dnode = graph.get_node(did)
    dparent = getattr(dnode, "parent", None) if dnode is not None else None
    if (dparent and dparent in drivers
            and getattr(dnode, "parent_bit_start", None) is not None):
        return dparent
    return None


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
    target = _target_from_resolve(graph, value, resolve)
    if target.unknown is not None or target.resolution in UNKNOWN_RESOLUTIONS:
        return "", (target.unknown.kind if target.unknown
                    else target.resolution or "unresolved_layout")
    if not target.ok or target.node is None:
        return "", target.resolution or "unresolved_endpoint"
    return target.node.id, target.resolution


def _path_connection_unknown(graph, resolved):
    return connection_claim_unknown(graph, list(resolved))


def _resolve_path_nodes(graph, nodes, resolve):
    resolved = []
    for name in nodes:
        target = _target_from_resolve(graph, name, resolve)
        if not target.ok or target.node is None or target.unknown is not None:
            if target.unknown is not None:
                return None, (name, target.unknown.kind, target.unknown)
            if target.resolution in UNKNOWN_RESOLUTIONS:
                unknown = target.unknown or make_unknown(
                    target.resolution)
                return None, (name, unknown.kind, unknown)
            return None, (name, target.resolution, None)
        resolved.append(target.node.id)
    return resolved, None


def _unknown_layout_claim(claim, graph, nids):
    for nid in nids:
        if _node_layout_unknown(graph, nid):
            unknown = make_unknown("unknown_layout")
            return claim_result(claim, "unknown", reason=unknown.reason,
                                unknown_kind=unknown.kind, query_unknown=unknown)
    return None


def _path_missing_claim(claim, missing):
    name, rstat, unknown = missing
    if unknown is not None:
        return claim_result(claim, "unknown", reason=unknown.reason,
                            unknown_kind=unknown.kind, query_unknown=unknown)
    return claim_result(claim, "unknown",
                        reason=f"path node {name!r} {rstat}",
                        unknown_kind="unresolved_endpoint")


def _direct_path_unknown(claim, graph, sid, did):
    conn = connection_claim_unknown(graph, [sid, did])
    if conn is not None:
        return claim_result(claim, "unknown", reason=conn.reason,
                            unknown_kind=conn.kind, query_unknown=conn)
    return _unknown_layout_claim(claim, graph, (sid, did))


def _verify_path_direct(tracer, claim, graph, sid, did) -> dict:
    """Path claim with no explicit node list: unknown guards, then reachability."""
    dynamic = _claim_dynamic_unknown(claim, graph, (sid, did))
    if dynamic is not None:
        return dynamic
    unknown = _direct_path_unknown(claim, graph, sid, did)
    if unknown is not None:
        return unknown
    return _reachable_path(tracer, claim, sid, did)


def verify_path(tracer, graph, claim: dict, resolve) -> dict:
    src, dst, nodes = claim.get("from"), claim.get("to"), claim.get("nodes")
    if not src or not dst:
        return claim_result(claim, "unknown", reason="claim requires from + to")
    starget = _target_from_resolve(graph, src, resolve)
    error = _target_unknown_claim(claim, starget)
    if error is not None:
        return error
    dtarget = _target_from_resolve(graph, dst, resolve)
    error = _target_unknown_claim(claim, dtarget)
    if error is not None:
        return error
    sid, did = starget.node.id, dtarget.node.id
    if not nodes:
        return _verify_path_direct(tracer, claim, graph, sid, did)
    resolved, missing = _resolve_path_nodes(graph, nodes, resolve)
    if missing is not None:
        return _path_missing_claim(claim, missing)
    # [P217 Q02] A dynamic-index node anywhere on the explicit path makes the
    # claim unknown for the deciding dynamic fact (marker-only).
    dynamic = _claim_dynamic_unknown(claim, graph, (sid, did, *resolved))
    if dynamic is not None:
        return dynamic
    conn_unknown = _path_connection_unknown(graph, resolved)
    if conn_unknown is not None:
        return claim_result(claim, "unknown", reason=conn_unknown.reason,
                            unknown_kind=conn_unknown.kind,
                            query_unknown=conn_unknown)
    unknown = _unknown_layout_claim(claim, graph, resolved)
    if unknown is not None:
        return unknown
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
    ttarget = _target_from_resolve(graph, target, resolve)
    starget = _target_from_resolve(graph, source, resolve)
    for tgt in (ttarget, starget):
        err = _target_unknown_claim(claim, tgt)
        if err is not None:
            return "", "", err
    return starget.node.id, ttarget.node.id, None


def _bit_node_unknown(claim, graph, nid):
    if _node_layout_unknown(graph, nid):
        unknown = make_unknown("unknown_layout")
        return claim_result(claim, "unknown", reason=unknown.reason,
                            unknown_kind=unknown.kind, query_unknown=unknown)
    node = graph.get_node(nid)
    if node is None:
        return None
    is_function = _node_has_function_call(node)
    if not (is_function or (node.extra or {}).get("dynamic")):
        return None
    unknown = make_unknown(
        "function_call" if is_function else "dynamic_index")
    return claim_result(claim, "unknown", reason=unknown.reason,
                        unknown_kind=unknown.kind)


def verify_bit(tracer, graph, claim: dict, resolve) -> dict:
    sid, tid, error = _bit_endpoints(claim, graph, resolve)
    if error is not None:
        return error
    conn = connection_claim_unknown(graph, [sid, tid])
    if conn is not None:
        return claim_result(claim, "unknown", reason=conn.reason,
                            unknown_kind=conn.kind, query_unknown=conn)
    for nid in (sid, tid):
        unknown = _bit_node_unknown(claim, graph, nid)
        if unknown is not None:
            return unknown
    result = _bit_edge_result(claim, graph, sid, tid)
    if result.get("status") != "verified":
        # P222 A01: exactness of a bit relation is decided by the same fanin
        # authority `drivers` uses; an unsupported projection outranks a
        # contradicted verdict.  Consult BOTH endpoints (parity with A08).
        projection = bit_projection_unknown(tracer, (sid, tid))
        if projection is not None:
            return claim_result(claim, "unknown", reason=projection.reason,
                                unknown_kind=projection.kind,
                                query_unknown=projection)
    return result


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
