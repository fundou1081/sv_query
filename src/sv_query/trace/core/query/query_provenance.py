"""P215.4c shared query provenance: explicit unknown, target resolution, layout precedence.

ONE query-outcome authority consumed by traversal, verification, CLI/compact,
GraphSession/session, profile, driver_stats, consistency, evidence and
``--bits``/paths/dataflow/impact.  Exact results use exact graph facts only;
conservative dependencies live only in ``QueryUnknown.dependencies``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .bit_algebra import parse_const_token

# Closed 22-kind query unknown enum with deterministic reason text.  The
# P215.4d additive kind is ``legacy_snapshot_exactness_layout``; the existing 21
# kinds keep their semantics.
REASON_TEXT = {
    "legacy_snapshot_port_layout": "legacy snapshot port layout is untrusted",
    "legacy_snapshot_element_layout": "legacy snapshot element layout is untrusted",
    "legacy_snapshot_expression_layout": "legacy snapshot expression layout is untrusted",
    "legacy_snapshot_procedural_layout": "legacy snapshot procedural layout is untrusted",
    "legacy_snapshot_typed_applicability": "legacy snapshot typed applicability is untrusted",
    "legacy_snapshot_exactness_layout": (
        "legacy snapshot lacks P215.4d fact-family authority; explicit unknown"),
    "bit_node_missing": "bit node missing; explicit unknown (no parent-bus fallback)",
    "packed_element_missing": "packed element node missing; explicit unknown",
    "array_element_missing": "unpacked array element missing; explicit unknown",
    "unresolved_layout": "target layout is unresolved; explicit unknown",
    "unknown_layout": "node layout is unknown; explicit unknown",
    "port_connection_unresolved": "instance port connection is unresolved until typed connection provenance",
    "packed_member_unknown_mapping": "packed member parent mapping is unresolved",
    "legacy_expression_mapping": (
        "legacy expression-IR authority; snapshot lacks P215.5 IR provenance, "
        "rebuild from source with `snapshot save`; explicit unknown"),
    "unsupported_expression_mapping": "expression mapping is unsupported by typed IR; explicit unknown",
    "missing_driver_contract": "driver contract is missing; explicit unknown",
    "task_formal_unmodeled": "task formal/output is not modeled; explicit unknown",
    "no_resolved_driver": "no resolved driver is available; explicit unknown",
    "dynamic_index": "runtime dynamic index determines value; unknown",
    "function_call": "function call layout/value is unresolved",
    "runtime_system_call": "runtime system call determines value; unknown",
    "coarse_non_applicable_edge": "coarse non-applicable shape has no typed bit mapping; explicit unknown",
}

REASON_RANK = {
    kind: index + 1 for index, kind in enumerate((
        "legacy_snapshot_port_layout",
        "legacy_snapshot_element_layout",
        "legacy_snapshot_expression_layout",
        "legacy_snapshot_procedural_layout",
        "legacy_snapshot_typed_applicability",
        "legacy_snapshot_exactness_layout",
        "bit_node_missing",
        "packed_element_missing",
        "array_element_missing",
        "unresolved_layout",
        "unknown_layout",
        "port_connection_unresolved",
        "packed_member_unknown_mapping",
        "legacy_expression_mapping",
        "unsupported_expression_mapping",
        "missing_driver_contract",
        "task_formal_unmodeled",
        "no_resolved_driver",
        "dynamic_index",
        "function_call",
        "runtime_system_call",
        "coarse_non_applicable_edge",
    ))
}

MARKER_ONLY_KINDS = frozenset({"dynamic_index", "function_call", "runtime_system_call"})
DYNAMIC_INDEX_UNKNOWN = "dynamic_index"
UNKNOWN_LAYOUT_UNKNOWN = "unknown_layout"
STRUCTURAL_UNKNOWN_KINDS = frozenset({UNKNOWN_LAYOUT_UNKNOWN, DYNAMIC_INDEX_UNKNOWN})
MARKER_DRIVER_KINDS = frozenset({"runtime_system_call", "function_call"})
ALL_QUERY_UNKNOWN_KINDS = frozenset(REASON_TEXT)
NEW_QUERY_UNKNOWN_KINDS = frozenset(ALL_QUERY_UNKNOWN_KINDS - MARKER_ONLY_KINDS)
CLAIM_ONLY_UNKNOWN_KINDS = frozenset({"unresolved_endpoint", "unverifiable"})

SEGMENT_GAP_RESOLUTIONS = frozenset({"segment_gap_accepted"})

UNKNOWN_RESOLUTIONS = frozenset({
    "bit_unknown", "packed_element_missing", "array_element_missing",
    "unresolved_layout",
})
IDENTITY_RESOLUTIONS = frozenset({
    "exact", "relative", "segment_gap_accepted",
})


@dataclass(frozen=True)
class QueryUnknown:
    kind: str
    reason: str
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class QueryOutcome:
    nodes: tuple = ()
    unknown: QueryUnknown | None = None

    @property
    def exact(self) -> bool:
        return self.unknown is None


@dataclass(frozen=True)
class TargetOutcome:
    requested: str
    resolved_signal: str | None
    resolution: str
    ok: bool
    node: Any = None
    unknown: QueryUnknown | None = None


def make_unknown(kind: str, dependencies: tuple[str, ...] | list[str] = ()) -> QueryUnknown:
    reason = REASON_TEXT.get(kind)
    if reason is None:
        raise ValueError(f"unknown QueryUnknown kind: {kind!r}")
    deps = tuple(sorted({str(dep) for dep in dependencies if dep}))
    return QueryUnknown(kind=kind, reason=reason, dependencies=deps)


def merge_unknown(a: QueryUnknown | None, b: QueryUnknown | None) -> QueryUnknown | None:
    if a is None:
        return b
    if b is None:
        return a
    deps = tuple(sorted(set(a.dependencies) | set(b.dependencies)))
    ra, rb = REASON_RANK[a.kind], REASON_RANK[b.kind]
    if ra < rb:
        return QueryUnknown(kind=a.kind, reason=a.reason, dependencies=deps)
    if rb < ra:
        return QueryUnknown(kind=b.kind, reason=b.reason, dependencies=deps)
    return QueryUnknown(kind=a.kind, reason=a.reason, dependencies=deps)


def unknown_dict(unknown: QueryUnknown | None, *,
                 emit_marker_only: bool = False) -> dict | None:
    if unknown is None:
        return None
    if unknown.kind in MARKER_ONLY_KINDS and not emit_marker_only:
        # Chain-mismatch dynamic-index classification records its node as an
        # explicit dependency and must surface; generic marker-only nodes carry
        # no QueryUnknown object at all (golden-neutral).
        if not (unknown.kind == DYNAMIC_INDEX_UNKNOWN
                and unknown.dependencies):
            return None
    elif unknown.kind not in NEW_QUERY_UNKNOWN_KINDS and not emit_marker_only:
        return None
    return {
        "kind": unknown.kind,
        "reason": unknown.reason,
        "dependencies": list(unknown.dependencies),
    }


def outcome_precision(graph, target: TargetOutcome | None,
                      unknown: QueryUnknown | None,
                      item_precisions) -> tuple[str, bool]:
    """Shared query precision + exact-row coarse_fallback rule (§3.4)."""
    if unknown is not None:
        return "unknown", False
    if target is not None:
        if target.unknown is not None or not target.ok or target.node is None:
            return "unknown", False
        layout = classify_node(graph, target.node)
        if layout.precision == "unknown":
            return "unknown", False
        if layout.precision == "bit":
            precs = set(item_precisions)
            if not precs:
                return "bit", False
            if precs <= {"bit"}:
                return "bit", False
            return "bus", True
        return "bus", False
    return "bus", False


def combine_unknown_payloads(*payloads) -> dict | None:
    merged = None
    for payload in payloads:
        if not payload:
            continue
        kind = payload.get("kind")
        if kind not in REASON_TEXT:
            continue
        merged = merge_unknown(
            merged, make_unknown(kind, payload.get("dependencies") or ()))
    return unknown_dict(merged)


def _get_node(graph, node_id):
    if graph is None or not node_id:
        return None
    fn = getattr(graph, "get_node", None)
    if fn is not None:
        return fn(node_id)
    return None


def _extra(node) -> dict:
    return getattr(node, "extra", None) or {}


def _width_tuple(node) -> tuple[int, int] | None:
    if node is None:
        return None
    width = getattr(node, "width", None)
    if not isinstance(width, (tuple, list)) or len(width) < 2:
        return None
    try:
        return int(width[0]), int(width[1])
    except (TypeError, ValueError):
        return None


def _width_len(width: tuple[int, int] | None) -> int | None:
    if width is None:
        return None
    return abs(width[0] - width[1]) + 1


def _node_kind_name(node) -> str:
    kind = getattr(node, "kind", None)
    return getattr(kind, "name", str(kind) if kind is not None else "")


def _node_is_function_return(graph, node_id: str) -> bool:
    func_info = getattr(graph, "_func_info", None) or {}
    text = str(node_id)
    for name in func_info:
        suffix = "." + str(name)
        if text == str(name) or text[-len(suffix):] == suffix:
            return True
    return False


def _legacy_port_pred(graph, node_id, ref) -> bool:
    for cand_id in (node_id, getattr(ref, "id", None) if ref is not None else None):
        if not cand_id:
            continue
        node = _get_node(graph, cand_id) if graph is not None else None
        if node is None:
            continue
        if getattr(node, "is_port", False) or _extra(node).get("port_derived"):
            return True
    return False


def _legacy_element_node(node) -> bool:
    extra = _extra(node)
    if extra.get("layout_source") == "semantic":
        return False
    return bool(extra.get("array_element")
                or getattr(node, "parent", None) is not None)


def _legacy_element_candidates(node_id, ref):
    """Per-candidate ``(node_id, ref)`` pairs for the element legacy predicate.

    A semantic candidate's own ``ref.select`` check is skipped together with its
    node check (R11): a semantic element node is current, so a select on the same
    candidate must not resurrect the legacy token.  Non-semantic/missing
    candidates still check both node and select.
    """
    out = []
    ref_id = getattr(ref, "id", None) if ref is not None else None
    if node_id:
        out.append((node_id, ref if ref is not None and ref_id == node_id else None))
    if ref_id and ref_id != node_id:
        out.append((ref_id, ref))
    return out


def _legacy_element_pred(graph, node_id, ref) -> bool:
    candidates = _legacy_element_candidates(node_id, ref)
    for cand_id, cand_ref in candidates:
        if _legacy_element_candidate(graph, cand_id, cand_ref):
            return True
    return not candidates and ref is not None and getattr(
        ref, "select", None) is not None


def _legacy_element_candidate(graph, cand_id, cand_ref) -> bool:
    node = _get_node(graph, cand_id) if graph is not None and cand_id else None
    if node is not None and _extra(node).get("layout_source") == "semantic":
        return False
    if node is not None and _legacy_element_node(node):
        return True
    return cand_ref is not None and getattr(cand_ref, "select", None) is not None


def _legacy_expression_edge_pred(graph, edge) -> bool:
    from ..semantic.driver_contract import get_resolved_driver
    if edge is None or getattr(getattr(edge, "kind", None), "name", "") != "DRIVER":
        return False
    driver = get_resolved_driver(edge)
    if driver is None:
        return True
    if any(getattr(ref, "select", None) is not None for ref in driver.refs):
        return True
    if driver.dst_ref is not None and getattr(driver.dst_ref, "select", None) is not None:
        return True
    return False


def _legacy_expression_pred(graph, node_id, ref, edges=None) -> bool:
    if ref is not None and getattr(ref, "select", None) is not None:
        return True
    if edges is None and node_id and graph is not None:
        edges = [edge for src in graph.predecessors(node_id)
                 for edge in graph.get_edges(src, node_id)]
    for edge in edges or ():
        if _legacy_expression_edge_pred(graph, edge):
            return True
    return False


def _legacy_expression_ir_pred(graph, node_id, ref, edges=None) -> bool:
    """Target consumes expression IR but the snapshot lacks the P215.5 authority.

    Conservative (P2-C): every v1/absent-marker payload is legacy IR, so any
    expr-bearing edge is downgraded to explicit ``legacy_expression_mapping``.
    """
    if not getattr(graph, "legacy_expression_ir", False):
        return False
    if edges is None and node_id and graph is not None:
        edges = [edge for src in graph.predecessors(node_id)
                 for edge in graph.get_edges(src, node_id)]
    return any(getattr(edge, "expr_id", "") for edge in edges or ())


def _legacy_procedural_pred(graph, node_id) -> bool:
    if not node_id or graph is None:
        return False
    node = _get_node(graph, node_id)
    if node is None:
        return False
    extra = _extra(node)
    if extra.get("procedural_layout"):
        return True
    if _node_kind_name(node) == "CLASS_PROPERTY":
        return True
    if _node_kind_name(node) != "SIGNAL":
        return False
    return _node_is_function_return(graph, str(node_id))


def _legacy_typed_applicability_pred(graph, node_id) -> bool:
    if not node_id or graph is None:
        return False
    node = _get_node(graph, node_id)
    if node is None:
        return False
    if getattr(node, "parent", None):
        return True
    for src in graph.predecessors(node_id):
        src_node = _get_node(graph, src)
        if src_node is not None and getattr(src_node, "parent", None):
            if any(getattr(edge, "kind", None).name == "DRIVER"
                   for edge in graph.get_edges(src, node_id)):
                return True
    return False


def _expr_has_op(tree, op: str) -> bool:
    if not isinstance(tree, dict):
        return False
    if tree.get("op") == op:
        return True
    children = tree.get("children")
    if isinstance(children, list):
        return any(_expr_has_op(child, op) for child in children)
    return False


def _signal_matches(node_id: str, signal: str) -> bool:
    """Conservative suffix/equality match used only by legacy guards.

    Iron rule 15 note: this is a string judgment, but it is confined to legacy
    snapshot evidence where a false positive only adds an explicit UNKNOWN
    (never an exact answer); no new semantics are derived from it.
    """
    if not node_id or not signal:
        return False
    tail = "." + signal
    return node_id == signal or (
        len(node_id) > len(tail) and node_id[-len(tail):] == tail)


def _assignment_reaches(graph, node_id: str):
    """Assignments whose LHS signal names ``node_id`` (legacy evidence only)."""
    assignments = getattr(graph, "assignments", None) or {}
    for assignment in assignments.values():
        lhs = getattr(assignment, "lhs", None)
        signal = getattr(lhs, "signal", "") if lhs is not None else ""
        if _signal_matches(node_id, signal):
            yield assignment


def _legacy_concat_pred(graph, node_id, ref) -> bool:
    """Target/parent/member depends on concat IR / LHS-concat / literal shape."""
    if not node_id:
        return False
    node = _get_node(graph, node_id)
    if node is not None and (_extra(node).get("concat_layout")
                             or _extra(node).get("concat")):
        return True
    return _concat_evidence(graph, node_id)


def _concat_evidence(graph, node_id: str) -> bool:
    for assignment in _assignment_reaches(graph, node_id):
        if (_expr_has_op(getattr(assignment, "lhs", None), "Concat")
                or _expr_has_op(getattr(assignment, "rhs", None), "Concat")):
            return True
    trees = getattr(graph, "_expr_trees", None) or {}
    return any(_signal_matches(node_id, key) and _expr_has_op(tree, "Concat")
               for key, tree in trees.items())


def _con_edges(graph, node_id):
    out = []
    if not node_id or node_id not in graph:
        return out
    for src in graph.predecessors(node_id):
        for edge in graph.get_edges(src, node_id):
            if getattr(getattr(edge, "kind", None), "name", "") == "CONNECTION":
                out.append((src, node_id, edge))
    for dst in graph.successors(node_id):
        for edge in graph.get_edges(node_id, dst):
            if getattr(getattr(edge, "kind", None), "name", "") == "CONNECTION":
                out.append((node_id, dst, edge))
    return out


def _legacy_bridge_pred(graph, node_id, ref) -> bool:
    """Target/edge is a bridge placeholder/node or bridge CONNECTION shape."""
    if not node_id:
        return False
    node = _get_node(graph, node_id)
    if node is not None:
        extra = _extra(node)
        if extra.get("bridge_layout") or extra.get("bridge"):
            return True
        if extra.get("placeholder") and _width_tuple(node) is None:
            return True
    for _src, _dst, _edge in _con_edges(graph, node_id):
        if _width_tuple(node) is None:
            return True
    return False


def _legacy_array_pred(graph, node_id, ref) -> bool:
    """Target is an unpacked-array root/element/array_count shape."""
    if not node_id:
        return False
    node = _get_node(graph, node_id)
    if node is None:
        return False
    extra = _extra(node)
    if extra.get("is_array") or extra.get("array_element"):
        return True
    if extra.get("array_count") is not None:
        return True
    return _is_unpacked_array_base(graph, node)


def _driver_ref_incomplete(ref) -> bool:
    return getattr(ref, "width", None) is None or getattr(ref, "signed", None) is None


def _legacy_driver_pred(graph, node_id, ref) -> bool:
    """Deciding DRIVER edge lacks a contract or an incomplete DriverRef."""
    from ..semantic.driver_contract import get_resolved_driver
    if not node_id or node_id not in graph:
        return False
    for src in graph.predecessors(node_id):
        for edge in graph.get_edges(src, node_id):
            if _incomplete_driver_edge(edge, get_resolved_driver):
                return True
    return _initializer_evidenced(graph, node_id)


def _incomplete_driver_edge(edge, getter) -> bool:
    if getattr(getattr(edge, "kind", None), "name", "") != "DRIVER":
        return False
    driver = getter(edge)
    if driver is None:
        return True
    if (driver.unsupported == "missing_driver"
            or driver.unsupported == "no_resolved_driver"):
        return True
    if not driver.refs and not driver.constants:
        return True
    refs = list(driver.refs)
    if driver.dst_ref is not None:
        refs.append(driver.dst_ref)
    return any(_driver_ref_incomplete(r) for r in refs)


def _initializer_evidenced(graph, node_id: str) -> bool:
    if list(graph.predecessors(node_id)):
        return False
    if next(iter(_assignment_reaches(graph, node_id)), None) is not None:
        return True
    trees = getattr(graph, "_expr_trees", None) or {}
    return any(_signal_matches(node_id, key) for key in trees)


_LEGACY_CHECKS = (
    ("legacy_port_layout", "legacy_snapshot_port_layout"),
    ("legacy_element_layout", "legacy_snapshot_element_layout"),
    ("legacy_expression_layout", "legacy_snapshot_expression_layout"),
    ("legacy_procedural_layout", "legacy_snapshot_procedural_layout"),
    ("legacy_typed_applicability", "legacy_snapshot_typed_applicability"),
    ("legacy_concat_layout", "legacy_snapshot_exactness_layout"),
    ("legacy_bridge_layout", "legacy_snapshot_exactness_layout"),
    ("legacy_array_element_layout", "legacy_snapshot_exactness_layout"),
    ("legacy_driver_contract_layout", "legacy_snapshot_exactness_layout"),
    # P215.5: appended last so tuple order stays consistent with REASON_RANK
    # (rank 14); it never changes the surfaced reason of legacy_snapshot_* kinds.
    ("legacy_expression_ir", "legacy_expression_mapping"),
)


def evaluate_legacy_unknown(graph, node_id=None, ref=None, edges=None) -> QueryUnknown | None:
    """Per-flag legacy snapshot predicates (§3.5), highest priority first."""
    if graph is None:
        return None
    predicates = {
        "legacy_port_layout": lambda: _legacy_port_pred(graph, node_id, ref),
        "legacy_element_layout": lambda: _legacy_element_pred(graph, node_id, ref),
        "legacy_expression_layout": lambda: _legacy_expression_pred(graph, node_id, ref, edges),
        "legacy_procedural_layout": lambda: _legacy_procedural_pred(graph, node_id),
        "legacy_typed_applicability": lambda: _legacy_typed_applicability_pred(graph, node_id),
        "legacy_concat_layout": lambda: _legacy_concat_pred(graph, node_id, ref),
        "legacy_bridge_layout": lambda: _legacy_bridge_pred(graph, node_id, ref),
        "legacy_array_element_layout": lambda: _legacy_array_pred(graph, node_id, ref),
        "legacy_driver_contract_layout": lambda: _legacy_driver_pred(graph, node_id, ref),
        "legacy_expression_ir": lambda: _legacy_expression_ir_pred(
            graph, node_id, ref, edges),
    }
    for flag, kind in _LEGACY_CHECKS:
        if getattr(graph, flag, False) and predicates[flag]():
            return make_unknown(kind)
    return None


def driver_contract_unknown(edge) -> QueryUnknown | None:
    """Q7: contractless / explicit ``missing_driver`` DRIVER edge -> UNKNOWN.

    Unsupported-specific reasons (``function_summary``/``dynamic_source``/
    ``unresolved_source``/...) keep their existing marker/unknown behavior and
    are not remapped here.
    """
    from ..semantic.driver_contract import get_resolved_driver
    if edge is None:
        return None
    driver = get_resolved_driver(edge)
    # Q7 exception (documented): a missing ``resolved_driver`` on a frozen or
    # synthetic graph keeps the prior source-layout classification (the 4c
    # closed-placeholder control).  Fresh builds always attach an explicit
    # ``missing_driver`` disposition, so this is not a fresh-build bypass.
    if driver is None:
        return None
    if driver.unsupported == "missing_driver":
        return make_unknown("missing_driver_contract")
    return None


def node_marker_kind(node) -> str | None:
    extra = _extra(node)
    if extra.get("function_call"):
        return "function_call"
    if extra.get("runtime_system_call"):
        return "runtime_system_call"
    if extra.get("dynamic") or is_dynamic_index(getattr(node, "id", "") or ""):
        return "dynamic_index"
    return None


def is_dynamic_index(node_id: str) -> bool:
    text = node_id or ""
    if not text.endswith("]"):
        return False
    idx = text.rfind("[")
    if idx < 0:
        return False
    inner = text[idx + 1:-1]
    if not inner:
        return False
    return any(ch.isalpha() or ch in "_?" for ch in inner)


def _const_precision(node) -> str:
    nid = getattr(node, "id", "") or ""
    parsed = parse_const_token(nid)
    if parsed is not None:
        return "bit" if parsed[1] == 1 else "constant"
    parsed = parse_const_token(getattr(node, "name", "") or "")
    if parsed is not None:
        return "bit" if parsed[1] == 1 else "constant"
    width = _width_tuple(node)
    if width is not None and _width_len(width) == 1:
        return "bit"
    return "constant"


@dataclass(frozen=True)
class NodeLayout:
    precision: str  # bit | bus | constant | unknown
    unknown: QueryUnknown | None = None
    marker_kind: str | None = None


def _root_authoritative(graph, node) -> bool:
    extra = _extra(node)
    if extra.get("layout_source") == "unknown":
        return False
    if evaluate_legacy_unknown(graph, node.id) is not None:
        return False
    return bool(extra.get("is_array") or extra.get("layout_source") == "semantic")


def _structural_wrapper(graph, node) -> bool:
    extra = _extra(node)
    if extra.get("layout_source") == "unknown":
        return False
    if evaluate_legacy_unknown(graph, node.id) is not None:
        return False
    if (getattr(node, "bit_range", None) is not None
            or getattr(node, "parent_bit_start", None) is not None
            or getattr(node, "parent_bit_end", None) is not None):
        return False
    if extra.get("array_element") or extra.get("ref_select") == "element":
        return True
    if _width_tuple(node) is None and not any(
            extra.get(key) for key in
            ("function_call", "dynamic", "placeholder", "packed_member")):
        return True
    return False


def _array_chain_candidate(node, extra, target_width) -> bool:
    if extra.get("packed_member"):
        return False
    if extra.get("layout_source") == "semantic" or extra.get("layout_ref") or extra.get("ref_select"):
        return False
    if target_width is None:
        return False
    if extra.get("array_element"):
        return True
    if getattr(node, "parent", None) is None:
        return False
    return not (getattr(node, "bit_range", None) is not None
                or getattr(node, "parent_bit_start", None) is not None
                or getattr(node, "parent_bit_end", None) is not None)


def _walk_array_root(graph, parent_id):
    """Return (root, intermediates) or (None, None) for a broken chain."""
    intermediates = []
    cur = _get_node(graph, parent_id)
    seen = set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        if _root_authoritative(graph, cur):
            return cur, intermediates
        if not _structural_wrapper(graph, cur):
            return None, None
        intermediates.append(cur)
        parent_id = getattr(cur, "parent", None)
        if not parent_id or parent_id not in graph:
            return None, None
        cur = _get_node(graph, parent_id)
    return None, None


def _array_chain_valid(graph, root, intermediates, target_width) -> bool:
    root_width = _width_tuple(root)
    if root_width is None or root_width != target_width:
        return False
    for mid in intermediates:
        mid_width = _width_tuple(mid)
        if mid_width is not None and mid_width != root_width:
            return False
        if not _structural_wrapper(graph, mid):
            return False
    return True


def _classify_array_chain(graph, node) -> NodeLayout | None:
    extra = _extra(node)
    target_width = _width_tuple(node)
    if not _array_chain_candidate(node, extra, target_width):
        return None
    parent_id = getattr(node, "parent", None)
    if not parent_id or parent_id not in graph:
        return None
    root, intermediates = _walk_array_root(graph, parent_id)
    if root is None:
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    if not _array_chain_valid(graph, root, intermediates, target_width):
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    return NodeLayout("bus")


def is_array_element_node(graph, node) -> bool:
    if node is None:
        return False
    extra = _extra(node)
    if extra.get("array_element") or extra.get("ref_select") == "element":
        return True
    if extra.get("packed_member"):
        return False
    chain = _classify_array_chain(graph, node)
    return chain is not None and chain.unknown is None


def _packed_member_parent(graph, node):
    parent_id = getattr(node, "parent", None)
    parent = _get_node(graph, parent_id) if parent_id else None
    if parent is None:
        return None
    if _extra(parent).get("layout_source") == "unknown":
        return None
    if evaluate_legacy_unknown(graph, parent.id) is not None:
        return None
    return parent


def _packed_member_span_ok(width, bit_range, pbs, pbe) -> bool:
    # ``bit_range`` is display metadata; the declared parent span
    # (parent_bit_start/end) is the semantic member fact (M2).
    if width is None or pbs is None or pbe is None:
        return False
    if not isinstance(pbs, int) or not isinstance(pbe, int):
        return False
    wlen = _width_len(width)
    return wlen is not None and wlen == abs(pbs - pbe) + 1


def _parent_bounds_trusted(parent, p_width) -> bool:
    # A placeholder ``None``/``(1,0)`` parent is non-authoritative; it must not
    # reject a member whose own declared span is known (M2 §3.6).
    if p_width is None or p_width == (1, 0):
        return True
    p_pbs = getattr(parent, "parent_bit_start", None)
    p_pbe = getattr(parent, "parent_bit_end", None)
    if p_pbs is None and p_pbe is None:
        return True
    return (isinstance(p_pbs, int) and isinstance(p_pbe, int)
            and p_pbs >= 0 and p_pbe >= 0
            and _width_len(p_width) is not None
            and _width_len(p_width) == abs(p_pbs - p_pbe) + 1)


def _packed_member_parent_bounds_ok(parent, pbs, pbe) -> bool:
    p_width = _width_tuple(parent)
    if p_width is None or not _parent_bounds_trusted(parent, p_width):
        return True
    # A legacy ``(1,0)`` placeholder parent carries no declared width authority;
    # it must not reject a member with a known declared span (M2).  The member's
    # own width/span remains the exact fact.
    parent_extra = _extra(parent)
    if ((p_width == (1, 0) or parent_extra.get("placeholder"))
            and not (parent_extra.get("packed_member")
                     or parent_extra.get("layout_source") == "semantic"
                     or parent_extra.get("is_array"))):
        return True
    parent_max = abs(p_width[0] - p_width[1])
    lo, hi = sorted((pbs, pbe))
    return lo >= 0 and hi <= parent_max


def _classify_packed_member(graph, node) -> NodeLayout:
    parent = _packed_member_parent(graph, node)
    if parent is None:
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    width = _width_tuple(node)
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    if not _packed_member_span_ok(
            width, getattr(node, "bit_range", None), pbs, pbe):
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    if not _packed_member_parent_bounds_ok(parent, pbs, pbe):
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    return NodeLayout("bit" if _width_len(width) == 1 else "bus")


def _has_semantic_marker(extra: dict) -> bool:
    if _array_whole(extra):
        return False
    return (extra.get("layout_source") == "semantic"
            or bool(extra.get("layout_ref"))
            or extra.get("ref_select") is not None)




def _array_whole(extra: dict) -> bool:
    return bool(extra.get("is_array") or extra.get("array_count"))

def _semantic_classification(node, extra: dict) -> NodeLayout:
    width = _width_tuple(node)
    if width is None:
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    ref_select = extra.get("ref_select")
    wlen = _width_len(width)
    if wlen is None:
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    if ref_select == "element":
        return NodeLayout("bus")
    if ref_select == "range":
        return NodeLayout("bus")
    if ref_select == "bit":
        return NodeLayout("bit")
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    if pbs is not None and pbe is not None and pbs == pbe:
        return NodeLayout("bit")
    if wlen == 1:
        return NodeLayout("bit")
    return NodeLayout("bus")


def _has_no_bit_metadata(node) -> bool:
    return (getattr(node, "bit_range", None) is None
            and getattr(node, "parent_bit_start", None) is None
            and getattr(node, "parent_bit_end", None) is None)


def _is_residual_bit_placeholder(node, extra) -> bool:
    if _width_tuple(node) != (1, 0):
        return False
    if getattr(node, "parent", None) is None:
        return False
    return _has_no_bit_metadata(node) and not _has_semantic_marker(extra)


def _closed_placeholder_unknown(graph, node, extra: dict) -> bool:
    if extra.get("layout_source") == "unknown":
        return True
    if extra.get("placeholder"):
        return True
    if extra.get("ref_select") is not None:
        return True
    if extra.get("array_element") or extra.get("packed_member"):
        return True
    return _is_residual_bit_placeholder(node, extra)


def _classify_typed_element(graph, node, extra):
    if extra.get("array_element") and _has_semantic_marker(extra):
        if _width_tuple(node) is None:
            return NodeLayout("unknown", make_unknown("unknown_layout"))
        return NodeLayout("bus")
    if extra.get("packed_member"):
        return _classify_packed_member(graph, node)
    return None


def _classify_unmarked(graph, node, extra) -> NodeLayout:
    width = _width_tuple(node)
    if width is None:
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    if _closed_placeholder_unknown(graph, node, extra):
        return NodeLayout("unknown", make_unknown("unknown_layout"))
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    if extra.get("is_array") or extra.get("array_count"):
        return NodeLayout("bus")
    if pbs is not None and pbe is not None and pbs == pbe:
        return NodeLayout("bit")
    if _width_len(width) == 1:
        return NodeLayout("bit")
    return NodeLayout("bus")


def _classify_pre_typed(graph, node, extra):
    """Legacy/CONST/authoritative-unknown checks before typed layout."""
    legacy = evaluate_legacy_unknown(graph, node.id, edges=None)
    marker = node_marker_kind(node)
    if legacy is not None:
        return NodeLayout("unknown", legacy, marker), marker
    if _node_kind_name(node) == "CONST":
        return NodeLayout(_const_precision(node)), marker
    if extra.get("task_formal_unmodeled"):
        return NodeLayout(
            "unknown", make_unknown("task_formal_unmodeled")), marker
    if extra.get("runtime_system_call"):
        return NodeLayout(
            "unknown", make_unknown(
                "runtime_system_call",
                extra.get("runtime_dependencies") or ())), marker
    if extra.get("layout_source") == "unknown":
        return NodeLayout("unknown", make_unknown("unknown_layout")), marker
    return None, marker


def _chain_unknown_layout(chain, marker, node) -> NodeLayout | None:
    if chain is None or chain.unknown is None:
        return None
    if marker == "dynamic_index":
        return NodeLayout(
            "unknown", make_unknown("dynamic_index", (node.id,)), marker)
    return chain


def classify_node(graph, node_or_id) -> NodeLayout:
    node = _get_node(graph, node_or_id) if isinstance(node_or_id, str) else node_or_id
    if node is None:
        return NodeLayout("unknown", make_unknown("unresolved_layout"))
    extra = _extra(node)

    pre, marker = _classify_pre_typed(graph, node, extra)
    if pre is not None:
        return pre

    # 3b typed element/member resolution.
    typed = _classify_typed_element(graph, node, extra)
    if typed is not None:
        return typed

    chain = _classify_array_chain(graph, node)
    chain_result = _chain_unknown_layout(chain, marker, node)
    if chain_result is not None:
        return chain_result
    if marker is not None:
        return NodeLayout("unknown", None, marker)
    if chain is not None:
        return chain

    # 3c semantic marker or known numeric width.
    if _has_semantic_marker(extra):
        return _semantic_classification(node, extra)

    # 3d unmarked existing node.
    return _classify_unmarked(graph, node, extra)


def _metadata_ref_precision(extra):
    if extra.get("array_element") or extra.get("ref_select") in ("element", "range"):
        return "bus"
    if extra.get("ref_select") == "bit":
        return "bit"
    return None


def _metadata_only_precision(node) -> str:
    extra = _extra(node)
    width = _width_tuple(node)
    if _node_kind_name(node) == "CONST":
        return _const_precision(node)
    if extra.get("layout_source") == "unknown" or width is None:
        return "unknown"
    ref = _metadata_ref_precision(extra)
    if ref is not None:
        return ref
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    if pbs is not None and pbe is not None and pbs == pbe:
        return "bit"
    if _width_len(width) == 1:
        return "bit"
    return "bus"


def semantic_node_precision(node, graph=None) -> str:
    """Public shared node precision (bit | bus | constant | unknown)."""
    if node is None:
        return "unknown"
    if graph is None:
        # Metadata-only fallback for callers without a graph: classify with
        # the node's own metadata; parent-chain returns remain metadata-based.
        graph = getattr(node, "_graph", None)
    if graph is not None:
        return classify_node(graph, node).precision
    return _metadata_only_precision(node)


def semantic_bit_index(graph, node_id: str) -> int | None:
    """Metadata-only single-bit index; never id-suffix parsing."""
    if graph is None:
        return None
    node = _get_node(graph, node_id)
    if node is None:
        return None
    extra = _extra(node)
    if extra.get("array_element"):
        return None
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if start is not None and end is not None:
        if int(start) == int(end) and getattr(node, "parent", None) is not None:
            return int(start)
    return None


def semantic_rel_bit(graph, node_id: str, bit: int) -> int | None:
    """Metadata-only relative bit offset within a node."""
    node = _get_node(graph, node_id) if graph is not None else None
    if node is None:
        return None
    extra = _extra(node)
    if extra.get("array_element"):
        return bit
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    if pbs is not None and pbe is not None:
        if int(pbs) == int(pbe):
            return 0
        return bit - min(int(pbs), int(pbe))
    if _width_len(_width_tuple(node)) == 1:
        return 0
    return bit


def _candidate_parent_width(graph, parent_id):
    if not parent_id:
        return None
    pnode = _get_node(graph, parent_id)
    if pnode is not None and getattr(pnode, "width", None):
        return list(pnode.width)
    return None


def _select_from_bit_range(bit_range, pbs, pbe=None) -> str | None:
    if isinstance(bit_range, str) and bit_range.startswith("[") and bit_range.endswith("]"):
        return bit_range[1:-1]
    if pbs is not None and (pbe is None or pbs == pbe):
        return str(pbs)
    return None


def _candidate_is_range(bit_range, pbs, pbe) -> bool:
    if ":" in str(bit_range or ""):
        return True
    return pbs is not None and pbe is not None and int(pbs) != int(pbe)


def _candidate_member_kind(node, bit_range, pbs):
    if _width_len(_width_tuple(node)) != 1:
        return None, None, None
    return "bit", _select_from_bit_range(bit_range, pbs), pbs


def _candidate_kind(graph, node, extra, layout, bit_range, pbs, pbe):
    """Return (kind, select, offset) from semantic metadata only."""
    if is_array_element_node(graph, node):
        return "element", None, None
    if extra.get("packed_member"):
        return _candidate_member_kind(node, bit_range, pbs)
    if _candidate_is_range(bit_range, pbs, pbe):
        return "range", None, None
    if extra.get("ref_select") == "bit" or layout.precision == "bit":
        return "bit", _select_from_bit_range(bit_range, pbs, pbe), pbs
    return None, None, None


def candidate_bit_meta(graph, node) -> dict | None:
    """Semantic bit metadata for profile rows (no suffix-derived synthesis)."""
    if node is None:
        return None
    extra = _extra(node)
    layout = classify_node(graph, node)
    if layout.unknown is not None or layout.precision == "unknown":
        return None
    parent_id = getattr(node, "parent", None)
    bit_range = getattr(node, "bit_range", None)
    pbs = getattr(node, "parent_bit_start", None)
    pbe = getattr(node, "parent_bit_end", None)
    kind, select, offset = _candidate_kind(
        graph, node, extra, layout, bit_range, pbs, pbe)
    return {
        "bit_range": bit_range,
        "parent": parent_id,
        "parent_bit_start": pbs,
        "parent_bit_end": pbe,
        "select": select,
        "kind": kind,
        "offset": offset,
        "parent_width": _candidate_parent_width(graph, parent_id),
    }


def _split_suffix(raw: str) -> tuple[str, str] | None:
    if not raw.endswith("]"):
        return None
    idx = raw.rfind("[")
    if idx <= 0:
        return None
    return raw[:idx], raw[idx:]


def _suffix_kind(suffix: str) -> str:
    inner = suffix[1:-1]
    if not inner:
        return "dynamic"
    if ":" in inner:
        parts = inner.split(":")
        if len(parts) == 2 and all(p.strip().lstrip("-").isdigit() for p in parts):
            return "range"
        return "dynamic"
    if inner.lstrip("-").isdigit():
        return "bit"
    return "dynamic"


def _is_unpacked_array_base(graph, node) -> bool:
    cur = node
    seen = set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        extra = _extra(cur)
        if extra.get("is_array") or extra.get("array_element"):
            return True
        parent = getattr(cur, "parent", None)
        cur = _get_node(graph, parent) if parent else None
    return False


def _is_packed_element_base(graph, node) -> bool:
    cur = node
    seen = set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        extra = _extra(cur)
        if extra.get("array_element") or extra.get("is_array"):
            return False
        if extra.get("ref_select") == "element":
            return True
        parent = getattr(cur, "parent", None)
        cur = _get_node(graph, parent) if parent else None
    return False


def _missing_element_unknown(graph, base_node, suffix):
    if suffix.startswith("[") and _suffix_kind(suffix) == "dynamic":
        return "unresolved_layout", make_unknown("dynamic_index")
    if _is_unpacked_array_base(graph, base_node):
        return "array_element_missing", make_unknown("array_element_missing")
    if _is_packed_element_base(graph, base_node):
        return "packed_element_missing", make_unknown("packed_element_missing")
    return None


def _missing_layout_unknown(graph, base_node):
    layout = classify_node(graph, base_node)
    if layout.unknown is not None:
        if layout.unknown.kind.startswith("legacy_snapshot_"):
            return "unresolved_layout", layout.unknown
        # A missing child of an unresolved base is itself `unresolved_layout`;
        # the base's own reason is not the missing-target reason (§3.3 2e).
        return "unresolved_layout", make_unknown("unresolved_layout")
    if layout.precision == "unknown":
        return "unresolved_layout", make_unknown("unresolved_layout")
    return None


def _missing_bit_unknown(base_node, suffix):
    extra = _extra(base_node)
    if extra.get("ref_select") is not None and extra.get("ref_select") != "element":
        return "bit_unknown", make_unknown("bit_node_missing")
    if _suffix_kind(suffix) in ("bit", "range") and _width_tuple(base_node) is not None:
        return "bit_unknown", make_unknown("bit_node_missing")
    return "unresolved_layout", make_unknown("unresolved_layout")


def _missing_formal_family_unknown(graph, base_node, suffix: str):
    """D12: old snapshot (no formal family) -> family-level unknown, not not_found."""
    if not getattr(graph, "legacy_formal_frame", False):
        return None
    extra = _extra(base_node)
    if extra.get("procedural_layout") != "function_return":
        return None
    if suffix[:1] != ".":
        return None
    return ("unresolved_layout",
            make_unknown("legacy_snapshot_exactness_layout"))


def _missing_target_unknown(graph, base_node, suffix: str) -> tuple[str, QueryUnknown]:
    for result in (
            _missing_formal_family_unknown(graph, base_node, suffix),
            _missing_element_unknown(graph, base_node, suffix),
            _missing_layout_unknown(graph, base_node)):
        if result is not None:
            return result
    return _missing_bit_unknown(base_node, suffix)






def _exact_unknown_parent(graph, text):
    exact = _get_node(graph, text)
    parent = getattr(exact, "parent", None) if exact is not None else None
    if not parent:
        return None
    layout = classify_node(graph, parent).unknown
    extra = _extra(exact) if exact is not None else {}
    if (layout is None or layout.kind != UNKNOWN_LAYOUT_UNKNOWN
            or extra.get("packed_member") or extra.get("array_element")
            or _has_array_ancestor(graph, parent)):
        return None
    return TargetOutcome(text, text, "unresolved_layout", True, None,
                         make_unknown("unresolved_layout"))

def _has_array_ancestor(graph, node_id: str) -> bool:
    cur = _get_node(graph, node_id)
    seen = set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        extra = _extra(cur)
        if extra.get("array_element") or extra.get("is_array"):
            return True
        cur = _get_node(graph, getattr(cur, "parent", None) or "")
    return False

def unknown_forces_uncertain(unknown) -> bool:
    if unknown is None:
        return False
    return unknown.kind not in STRUCTURAL_UNKNOWN_KINDS


def _existing_target(graph, raw: str, node_id: str, resolution: str) -> TargetOutcome:
    node = _get_node(graph, node_id)
    layout = classify_node(graph, node_id) if node is not None else NodeLayout("unknown")
    return TargetOutcome(
        requested=raw, resolved_signal=node_id, resolution=resolution,
        ok=True, node=node, unknown=layout.unknown)


def _member_parent_guard(graph, parent, parent_node) -> bool:
    from ..graph.models import EdgeKind
    from ..semantic.driver_contract import get_resolved_driver
    if parent_node is None or classify_node(graph, parent_node).unknown is not None:
        return False
    for src_id in graph.predecessors(parent):
        for edge in graph.get_edges(src_id, parent):
            if edge.kind != EdgeKind.DRIVER:
                continue
            driver = get_resolved_driver(edge)
            if driver is None or driver.unsupported or not driver.direct_copy:
                return False
    return True


def _climb_member_bit(graph, base_node, index: int):
    cur = base_node
    for _ in range(8):
        pbs = getattr(cur, "parent_bit_start", None)
        pbe = getattr(cur, "parent_bit_end", None)
        parent = getattr(cur, "parent", None)
        if pbs is None or pbe is None or not parent:
            return None
        parent_node = _get_node(graph, parent)
        width = _width_len(_width_tuple(cur))
        if width is None or not 0 <= index < width:
            return None
        parent_index = min(int(pbs), int(pbe)) + index
        bit_id = f"{parent}[{parent_index}]"
        if bit_id in graph.nodes():
            return bit_id
        if not _member_parent_guard(graph, parent, parent_node):
            return None
        cur = parent_node
        index = parent_index
    return None


def _packed_member_bit_target(graph, base_node, suffix):
    """Map a requested member bit through nested declared member spans."""
    if not _extra(base_node).get("packed_member") or _suffix_kind(suffix) != "bit":
        return None
    if classify_node(graph, base_node).unknown is not None:
        return None
    try:
        index = int(suffix[1:-1])
    except ValueError:
        return None
    width = _width_len(_width_tuple(base_node))
    if width is None or not 0 <= index < width:
        return None
    return _climb_member_bit(graph, base_node, index)


def _resolve_from_base(graph, text, suffix, base_outcome, nodes):
    """Resolve ``base+suffix`` from a resolved base; None means try suffix lookup."""
    if base_outcome.resolution == "ambiguous":
        return TargetOutcome(text, None, "ambiguous", False, None, None)
    if not (base_outcome.ok and base_outcome.resolved_signal):
        return None
    candidate = base_outcome.resolved_signal + suffix
    base_node = _get_node(graph, base_outcome.resolved_signal)
    if base_node is None:
        return TargetOutcome(text, None, "not_found", False, None, None)
    if classify_node(graph, base_node).unknown is not None:
        return TargetOutcome(text, candidate, "unresolved_layout", True, None,
                             make_unknown("unresolved_layout"))
    if candidate in nodes:
        return _existing_target(graph, text, candidate, "relative")
    member_bit = _packed_member_bit_target(graph, base_node, suffix)
    if member_bit is not None:
        return _existing_target(graph, text, member_bit, "bit_parent")
    resolution, unknown = _missing_target_unknown(graph, base_node, suffix)
    return TargetOutcome(text, candidate, resolution, True, None, unknown)


def _resolve_suffix_lookup(graph, text, nodes):
    suffix = "." + text
    matches = sorted(n for n in nodes if n.endswith(suffix))
    if len(matches) == 1:
        return _existing_target(graph, text, matches[0], "relative")
    if len(matches) > 1:
        return TargetOutcome(text, None, "ambiguous", False, None, None)
    return None


def _legacy_formal_target(graph, text, nodes) -> TargetOutcome | None:
    """D12: dotted child of a known subroutine return node on an old snapshot."""
    if not getattr(graph, "legacy_formal_frame", False):
        return None
    for node_id in nodes:
        node = _get_node(graph, node_id)
        if node is None:
            continue
        if _extra(node).get("procedural_layout") != "function_return":
            continue
        if text[:len(node_id)] != node_id:
            continue
        tail = text[len(node_id):]
        if tail[:1] != ".":
            continue
        unknown = make_unknown("legacy_snapshot_exactness_layout")
        return TargetOutcome(text, text, "unresolved_layout", True, None, unknown)
    return None


def _final_target(graph, text, nodes, base_outcome) -> TargetOutcome:
    if (base_outcome is not None
            and base_outcome.resolution in SEGMENT_GAP_RESOLUTIONS):
        return base_outcome
    legacy_formal = _legacy_formal_target(graph, text, nodes)
    if legacy_formal is not None:
        return legacy_formal
    return TargetOutcome(text, None, "not_found", False, None, None)


def resolve_target(graph, raw: str, *, accept_unique_segment_gap: bool = False) -> TargetOutcome:
    """Shared query-input target resolution with explicit unknown taxonomy."""
    if graph is None:
        return TargetOutcome(raw, None, "not_found", False, None, None)
    text = (raw or "").strip()
    if text.startswith("$root."):
        text = text[len("$root."):]
    nodes = set(graph.nodes())
    if text in nodes:
        guarded = _exact_unknown_parent(graph, text)
        return guarded if guarded is not None else _existing_target(
            graph, text, text, "exact")
    from .constant_fold import constant_node, is_constant_id
    if is_constant_id(text):
        return TargetOutcome(text, text, "exact", True,
                             constant_node(graph, text), None)

    base_outcome: TargetOutcome | None = None
    split = _split_suffix(text)
    if split is not None:
        base_raw, suffix = split
        base_outcome = resolve_target(
            graph, base_raw,
            accept_unique_segment_gap=accept_unique_segment_gap)
        resolved = _resolve_from_base(graph, text, suffix, base_outcome, nodes)
        if resolved is not None:
            return resolved

    lookup = _resolve_suffix_lookup(graph, text, nodes)
    if lookup is not None:
        return lookup
    return _final_target(graph, text, nodes, base_outcome)


def target_from_identity(graph, raw: str, resolved_id: str | None,
                         resolution: str) -> TargetOutcome:
    """Helper for callers that already performed identity resolution."""
    if not resolved_id:
        return TargetOutcome(raw, None, resolution or "not_found", False, None, None)
    if resolved_id not in graph.nodes() if graph is not None else True:
        return resolve_target(graph, raw)
    return _existing_target(graph, raw, resolved_id, resolution)


def evaluate_unknown(graph, node_id: str | None = None, *,
                     ref=None, edge=None) -> QueryUnknown | None:
    """Shared node/edge explicit-unknown evaluation (legacy + layout)."""
    if graph is None:
        return make_unknown("unresolved_layout")
    edges = [edge] if edge is not None else None
    legacy = evaluate_legacy_unknown(graph, node_id or (getattr(ref, "id", None) if ref else None),
                                     ref=ref, edges=edges)
    if legacy is not None:
        return legacy
    if edge is not None:
        return None
    if node_id:
        node = _get_node(graph, node_id)
        if node is not None:
            return classify_node(graph, node).unknown
    return None


def canonical_child_id(parent: str, child: str) -> bool:
    """Structural canonical child identity check (no semantic bit inference)."""
    if not parent or not child or len(child) <= len(parent):
        return False
    tail = child[len(parent):]
    return tail[:1] in (".", "[")


def is_legacy_snapshot_unknown(unknown: QueryUnknown | None) -> bool:
    return unknown is not None and unknown.kind.startswith("legacy_snapshot_")
