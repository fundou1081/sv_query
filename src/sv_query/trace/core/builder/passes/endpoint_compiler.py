"""Endpoint compiler (P213.3.1 shadow stage).

Compiles typed endpoints for **direct** BUS/BIT/Range assign copies into
bit-level mappings. It does not mutate the graph and is not wired into the
default pipeline: the legacy bit expansion remains public until P213.5.

Literal/constant and replication sources need their own endpoint representation
and are tracked separately (P213.3.2).
"""

from __future__ import annotations

from dataclasses import dataclass

from ...graph.bit_metadata import apply_element_bit_metadata
from ...graph.conditional_branch import is_conditional_branch
from ...graph.endpoints import BitRef, LiteralRef, Precision, RangeRef, RepeatRef, SignalRef
from ...graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from ...graph.typed_parent import (
    has_typed_parent_marker,
    marker_matches_parent,
    typed_parent_identity,
)
from ...semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
    get_resolved_driver,
)
from ..context import GraphBuildContext


@dataclass(frozen=True)
class BitSpec:
    """Node identity for one declared bit (no id parsing needed)."""

    id: str
    parent: str | None = None
    index: int | None = None


@dataclass(frozen=True)
class BitMapping:
    src: str
    dst: str
    precision: Precision = Precision.BIT
    fill: bool = False
    legacy_comparable: bool = True
    literal: bool = False
    replication: bool = False
    src_parent: str | None = None
    src_index: int | None = None
    dst_parent: str | None = None
    dst_index: int | None = None


@dataclass(frozen=True)
class ShadowDiff:
    """Two-way BIT shadow result; fills/ascending are explicit exceptions."""

    missing_plan: tuple[BitMapping, ...] = ()
    missing_legacy: tuple[BitMapping, ...] = ()
    mismatched: tuple[tuple[BitMapping, tuple[str, ...]], ...] = ()
    skipped_ascending: int = 0


def _width(width: object) -> int | None:
    if not isinstance(width, (tuple, list)) or len(width) < 2:
        return None
    try:
        return abs(int(width[0]) - int(width[1])) + 1
    except (TypeError, ValueError):
        return None


def _bit_id(base: str, msb: int, lsb: int, offset: int) -> str:
    return f"{base}[{lsb + offset if msb >= lsb else lsb - offset}]"


def _signal_bit_specs(graph, signal_id: str) -> list[BitSpec] | None:
    node = graph.get_node(signal_id)
    if node is None:
        return None
    width = _width(node.width)
    if not width:
        return None
    if width == 1:
        child = f"{signal_id}[0]"
        if child in graph.nodes():
            return [BitSpec(child, parent=signal_id, index=0)]
        return [BitSpec(signal_id)]
    msb, lsb = int(node.width[0]), int(node.width[1])
    return [BitSpec(_bit_id(signal_id, msb, lsb, k),
                    parent=signal_id,
                    index=lsb + k if msb >= lsb else lsb - k)
            for k in range(width)]


def endpoint_bit_specs(graph, end) -> list[BitSpec] | None:
    """Expand a typed endpoint into bit identity specs (LSB first)."""
    if isinstance(end, BitRef):
        return [BitSpec(f"{end.signal_id}[{end.index}]",
                        parent=end.signal_id, index=end.index)]
    if isinstance(end, RangeRef):
        return [BitSpec(_bit_id(end.signal_id, end.msb, end.lsb, k),
                        parent=end.signal_id,
                        index=(end.lsb + k if end.msb >= end.lsb
                               else end.lsb - k))
                for k in range(end.width)]
    if isinstance(end, SignalRef):
        return _signal_bit_specs(graph, end.id)
    if isinstance(end, RepeatRef):
        base = endpoint_bit_specs(
            graph, RangeRef(end.signal_id, end.msb, end.lsb)) or []
        return base * end.count
    return None


def endpoint_bits(graph, end) -> list[str] | None:
    """Expand a typed endpoint into declared bit ids (LSB first)."""
    specs = endpoint_bit_specs(graph, end)
    return [spec.id for spec in specs] if specs is not None else None


def _fill_bit(graph, src_bits: list[str], driver) -> str | None:
    refs = getattr(driver, "refs", ()) if driver is not None else ()
    if len(refs) != 1:
        return None
    ref = refs[0]
    if ref.select is not None:
        return "1'b0"
    if ref.signed is True:
        return src_bits[-1]
    if ref.signed is False:
        return "1'b0"
    return None


def _split_literal(text: str) -> tuple[int, str, int] | None:
    quote = -1
    for index, char in enumerate(text):
        if char == "'":
            quote = index
            break
    if quote <= 0:
        return None
    head, body = text[:quote], text[quote + 1:]
    sign = 1
    if head[:1] == "-":
        sign = -1
        head = head[1:]
    try:
        width = int(head)
    except ValueError:
        return None
    if width <= 0:
        return None
    return width, body, sign


def _parse_literal(text: str) -> tuple[int, int, bool] | None:
    """Parse a normalized literal token without regex.

    Returns (width, two's-complement value, signed). Unsized decimal literals
    are size-32 signed per SystemVerilog; x/z digits return None.
    """
    split = _split_literal(text)
    if split is None:
        from ...query.bit_algebra import parse_const_token
        parsed = parse_const_token(text)
        if parsed is None:
            return None
        value, width, signed = parsed
        return width, value, signed
    width, body, sign = split
    signed = body[:1] == "s" or body[:1] == "S"
    if signed:
        body = body[1:]
    if len(body) < 2:
        return None
    base = {"b": 2, "o": 8, "d": 10, "h": 16,
            "B": 2, "O": 8, "D": 10, "H": 16}.get(body[0])
    if base is None:
        return None
    try:
        value = int(body[1:], base) * sign
    except ValueError:
        return None
    return width, value & ((1 << width) - 1), signed


def _literal_mappings(text: str, dst_specs: list[BitSpec]) -> list[BitMapping]:
    parsed = _parse_literal(text)
    if parsed is None:
        return []
    width, value, signed = parsed
    mappings = [BitMapping(f"1'b{(value >> k) & 1}", spec.id,
                           Precision.COARSE, literal=True,
                           dst_parent=spec.parent, dst_index=spec.index)
                for k, spec in enumerate(dst_specs[:width])]
    if len(dst_specs) > width:
        fill = f"1'b{(value >> (width - 1)) & 1}" if signed else "1'b0"
        mappings += [BitMapping(fill, spec.id, Precision.COARSE, fill=True,
                                literal=True,
                                dst_parent=spec.parent, dst_index=spec.index)
                     for spec in dst_specs[width:]]
    return mappings


def _is_ascending(graph, end) -> bool:
    if isinstance(end, RangeRef):
        return end.msb < end.lsb
    if isinstance(end, SignalRef):
        node = graph.get_node(end.id)
        width = getattr(node, "width", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return int(width[0]) < int(width[1])
    return False


def _compile_literal(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.dst_end is None:
        return None
    dst_specs = endpoint_bit_specs(graph, edge.dst_end)
    return _literal_mappings(edge.src_end.text, dst_specs or []) or None


def _compile_pair(graph, edge: TraceEdge) -> list[BitMapping] | None:
    src_specs = endpoint_bit_specs(graph, edge.src_end)
    dst_specs = endpoint_bit_specs(graph, edge.dst_end)
    if not src_specs or not dst_specs:
        return None
    # [P217 Q01] endpoint_bit_specs is already LSB-first for every declaration
    # direction; numeric assignment is always LSB-aligned, so a plain zip plus
    # a high-declared-bit fill is correct. Do NOT re-order destination specs
    # here: reversing an ascending destination makes a width-mismatched
    # ascending pair MSB-first (P0).
    precision = edge.precision
    comparable = not (_is_ascending(graph, edge.src_end)
                      or _is_ascending(graph, edge.dst_end))
    mappings = [BitMapping(src.id, dst.id, precision,
                           legacy_comparable=comparable,
                           src_parent=src.parent, src_index=src.index,
                           dst_parent=dst.parent, dst_index=dst.index)
                for src, dst in zip(src_specs, dst_specs, strict=False)]
    if len(dst_specs) > len(src_specs):
        fill = _fill_bit(graph, [s.id for s in src_specs],
                         get_resolved_driver(edge))
        if fill is None:
            return None
        mappings += [BitMapping(fill, dst.id, precision, fill=True,
                                legacy_comparable=comparable,
                                dst_parent=dst.parent, dst_index=dst.index)
                     for dst in dst_specs[len(src_specs):]]
    return mappings


def _compile_repeat(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if edge.dst_end is None:
        return None
    src_specs = endpoint_bit_specs(graph, edge.src_end)
    dst_specs = endpoint_bit_specs(graph, edge.dst_end)
    if not src_specs or not dst_specs:
        return None
    mappings = [BitMapping(src.id, dst.id, Precision.COARSE, replication=True,
                           src_parent=src.parent, src_index=src.index,
                           dst_parent=dst.parent, dst_index=dst.index)
                for src, dst in zip(src_specs, dst_specs, strict=False)]
    if len(dst_specs) > len(src_specs):
        mappings += [BitMapping("1'b0", dst.id, Precision.COARSE, fill=True,
                                replication=True,
                                dst_parent=dst.parent, dst_index=dst.index)
                     for dst in dst_specs[len(src_specs):]]
    return mappings


def _has_unexpandable_packed_ref(driver) -> bool:
    """A whole multidimensional packed value has no flat bit identity yet."""
    if driver is None:
        return False
    refs = (*((driver.dst_ref,) if driver.dst_ref is not None else ()),
            *driver.refs)
    return any(ref.packed_dims > 1 and ref.select is None for ref in refs)


def _destination_layout_refused(driver) -> bool:
    """Element-only / packed-multidim destinations have no flat bit identity.

    This is the single class-3 refusal P215.3.2f moved into the compiler: it
    must run BEFORE the literal/repeat dispatch so an element-only destination
    cannot produce a non-empty plan (which would fabricate element bits).
    Mirrors ``packed_dims > 1`` for the same reason the legacy guard did.
    """
    if driver is None or driver.dst_ref is None:
        return False
    ref = driver.dst_ref
    if ref.select is not None and ref.select[0] == "element":
        return True
    if ref.array_element:
        return True
    return ref.packed_dims > 1


def _skip_compile_edge(edge) -> bool:
    if edge.kind != EdgeKind.DRIVER:
        return True
    extra = edge.extra or {}
    if extra.get("concat_materialized"):
        return True
    return (extra.get("typed_applicability_parent") is not None
            or extra.get("typed_parent") is not None)


def _compile_literal_or_repeat(graph, edge: TraceEdge):
    if _destination_layout_refused(get_resolved_driver(edge)):
        return []
    if isinstance(edge.src_end, LiteralRef):
        return _compile_literal(graph, edge)
    return _compile_repeat(graph, edge)


def _precision_allows_compile(edge: TraceEdge) -> bool:
    driver = get_resolved_driver(edge)
    if edge.precision in (Precision.BIT, Precision.BUS):
        return True
    if driver is None or not driver.direct_copy:
        return False
    refs = list(driver.refs)
    if driver.dst_ref is not None:
        refs.append(driver.dst_ref)
    return not any(ref.dynamic for ref in refs)


def _compile_edge(graph, edge: TraceEdge) -> list[BitMapping] | None:
    if _skip_compile_edge(edge):
        return None
    # Refuse a whole multidimensional packed value before every endpoint shape
    # (literal/repeat included): it has no flat bit identity yet.
    if _has_unexpandable_packed_ref(get_resolved_driver(edge)):
        return []
    if isinstance(edge.src_end, (LiteralRef, RepeatRef)):
        return _compile_literal_or_repeat(graph, edge)
    if not _precision_allows_compile(edge) and not _has_mappable_ir(graph, edge):
        return None
    if edge.src_end is None or edge.dst_end is None:
        return None
    if _whole_multidim_destination(graph, edge.dst_end):
        return []
    if _packed_element_source(graph, edge.src_end):
        return None
    return _compile_pair(graph, edge)


def _packed_element_source(graph, end) -> bool:
    """A packed-multidimensional element has no flat bit identity."""
    if not isinstance(end, SignalRef):
        return False
    node = graph.get_node(end.id)
    if node is None:
        return False
    extra = node.extra or {}
    if extra.get("ref_select") == "element" and not extra.get("array_element"):
        return True
    return bool(extra.get("array_element")
                and (extra.get("packed_dims") or 1) > 1)


def _whole_multidim_destination(graph, end) -> bool:
    if not isinstance(end, SignalRef):
        return False
    node = graph.get_node(end.id)
    return bool(node is not None and (node.extra or {}).get("packed_dims", 1) > 1)




_BITWISE_OPERAND_OPS = frozenset({
    "Slice", "SignalRef", "And", "Or", "Xor", "Xnor"})


_MAPPABLE_IR_OPS = frozenset({
    "Not", "And", "Or", "Xor", "Xnor", "Slice", "Concat", "Cast", "Ternary",
})


def _unwrap_cast(expr):
    while expr.op == "Cast" and expr.children:
        expr = expr.children[0]
    return expr


def _not_is_bitwise(root) -> bool:
    child = _unwrap_cast(root.children[0]) if root.children else None
    if child is None:
        return False
    if root.width == 1 and child.width not in (None, 1):
        return False
    return child.op in _BITWISE_OPERAND_OPS


def _has_mappable_ir(graph, edge: TraceEdge) -> bool:
    if (not getattr(edge, "expr_id", "")
            or not (edge.extra or {}).get("procedural_ir")):
        return False
    store = getattr(graph, "expression_store", None)
    if store is None:
        return False
    try:
        root = _unwrap_cast(store.get(edge.expr_id))
    except KeyError:
        return False
    return _not_is_bitwise(root) if root.op == "Not" else root.op in _MAPPABLE_IR_OPS


def compile_edge(graph, edge: TraceEdge) -> list[BitMapping] | None:
    """Public per-edge compiler entry used by the P214 cutover contract."""
    return _compile_edge(graph, edge)


def parse_literal(text: str) -> tuple[int, int, bool] | None:
    """Public literal parser for the class-3 cutover policy."""
    return _parse_literal(text)


def is_ascending_endpoint(graph, end) -> bool:
    """Public ascending-range predicate for the cutover contract."""
    return _is_ascending(graph, end)


def _ensure_bit_node(graph, spec: BitSpec, *, literal: bool = False) -> bool:
    if spec.id in graph.nodes():
        node = graph.get_node(spec.id)
        if node is not None:
            apply_element_bit_metadata(
                node, spec.parent, spec.index,
                parent_node=(graph.get_node(spec.parent)
                             if spec.parent is not None else None))
        return True
    if spec.parent is not None and spec.index is not None:
        parent = graph.get_node(spec.parent)
        if parent is None:
            return False
        graph.add_trace_node(TraceNode(
            id=spec.id, name=spec.id,
            module=getattr(parent, "module", ""),
            kind=NodeKind.SIGNAL, width=(0, 0), parent=spec.parent,
            parent_bit_start=spec.index, parent_bit_end=spec.index,
            bit_range=f"[{spec.index}]",
            is_signed=getattr(parent, "is_signed", None)))
        return True
    if literal:
        graph.add_trace_node(TraceNode(
            id=spec.id, name=spec.id, module="", kind=NodeKind.CONST,
            width=(0, 0)))
        return True
    return spec.id in graph.nodes()

def _has_driver(graph, src: str, dst: str) -> bool:
    return any(edge.kind == EdgeKind.DRIVER
               for edge in graph.get_edges(src, dst))


def _typed_parent_extra(edge: TraceEdge) -> dict:
    """Durable typed-child provenance for every typed producer edge.

    ``typed_parent`` stays the class-3 query/claim provenance contract (Q
    authority unchanged).  The additive ``typed_applicability_*`` keys cover
    every typed child so the legacy expansion pass can dedupe per
    ``(src_bit,dst_bit)`` identity without changing query semantics.
    """
    extra: dict = {
        "typed_applicability_parent": edge.src,
        "typed_applicability_parent_dst": edge.dst,
        "typed_applicability_assign_type": edge.assign_type,
        "typed_applicability_condition": edge.condition,
        "typed_applicability_condition_chain": list(edge.condition_chain),
        "typed_applicability_source_location": (
            edge.source_location.to_dict()
            if edge.source_location is not None else None),
    }
    if isinstance(edge.src_end, LiteralRef):
        extra["typed_kind"] = "literal"
    elif isinstance(edge.src_end, RepeatRef):
        extra["typed_kind"] = "replication"
    if isinstance(edge.src_end, (LiteralRef, RepeatRef)):
        extra.update(typed_parent_identity(edge))
        if isinstance(edge.src_end, LiteralRef):
            extra["typed_kind"] = "literal"
        else:
            extra["typed_kind"] = "replication"
    if is_conditional_branch(edge):
        # Keep the one-assignment C-243 grouping for typed conditional arms;
        # per-bit children of one branch statement are not independent drivers.
        extra["conditional_branch"] = True
    return extra


def _record_typed_parent(existing: TraceEdge, parent_edge: TraceEdge) -> None:
    """Record another class-3 parent coalesced into one typed bit child.

    Idempotent: re-applying a target edge must not add metadata or change
    driver stats.
    """
    extra = existing.extra
    if marker_matches_parent(extra, parent_edge):
        return
    identity = typed_parent_identity(parent_edge)
    extras = extra.setdefault("typed_parent_extra", [])
    if identity not in extras:
        extras.append(identity)


def _same_parent_assignment(existing: TraceEdge, edge: TraceEdge) -> bool:
    return (existing is edge
            or (existing.assign_type == edge.assign_type
                and existing.condition == edge.condition
                and list(existing.condition_chain) == list(edge.condition_chain)
                and existing.source_location == edge.source_location))


def _driver_edges(graph, src: str, dst: str) -> list[TraceEdge]:
    return [e for e in graph.get_edges(src, dst)
            if e.kind == EdgeKind.DRIVER]


def _record_existing_typed(existing: list[TraceEdge],
                           edge: TraceEdge) -> bool:
    """True only when an existing typed child represents THIS parent/branch.

    Branch-aware (P2-1): two conditional branches that share a leaf condition
    and source location but differ by ``condition_chain`` are distinct typed
    children, so an any-typed-edge shortcut would collapse them.
    """
    matching = [e for e in existing if has_typed_parent_marker(e)
                and marker_matches_parent(e.extra, edge)]
    if not matching:
        return False
    if isinstance(edge.src_end, (LiteralRef, RepeatRef)):
        for child in matching:
            _record_typed_parent(child, edge)
    return True


def _bit_driver_ref(graph, node_id: str, *, parent: str | None,
                    index: int | None) -> DriverRef:
    """Per-bit ref fact for a synthesized typed endpoint (M5 contract writer).

    Width/signed come from the materialized node; the select is the declared
    single-bit index.  No name/suffix parsing.
    """
    node = graph.get_node(node_id)
    width = getattr(node, "width", None) if node is not None else None
    signed = getattr(node, "is_signed", None) if node is not None else None
    if isinstance(width, (tuple, list)) and len(width) >= 2:
        width = (int(width[0]), int(width[1]))
    else:
        width = None
    return DriverRef(
        id=node_id, base_id=parent or node_id, width=width, signed=signed,
        array_element=False, dynamic=False,
        select=("bit", index, index) if parent is not None and index is not None
        else None,
        packed_dims=0)


def _typed_child_driver(graph, edge: TraceEdge,
                        mapping: BitMapping) -> ResolvedDriver:
    """Complete DriverRef/endpoints contract for one synthesized typed bit edge."""
    dst_ref = _bit_driver_ref(graph, mapping.dst, parent=mapping.dst_parent,
                              index=mapping.dst_index)
    constant = (mapping.literal or mapping.fill
                or _parse_literal(mapping.src) is not None)
    if constant:
        return ResolvedDriver(
            dst=mapping.dst, dst_ref=dst_ref, constants=(mapping.src,),
            condition=edge.condition, source_text="",
            direct_copy=True, segments=())
    src_ref = _bit_driver_ref(graph, mapping.src, parent=mapping.src_parent,
                              index=mapping.src_index)
    return ResolvedDriver(
        dst=mapping.dst, dst_ref=dst_ref, refs=(src_ref,),
        condition=edge.condition, source_text="", direct_copy=True,
        segments=())


def _mapping_kind(mapping) -> str:
    if mapping.literal:
        return "literal"
    if mapping.replication:
        return "replication"
    if mapping.src_parent or mapping.dst_parent:
        return "slice"
    return "bit"


def apply_endpoint_edge(graph, edge: TraceEdge) -> int:
    """Create bit nodes/edges for one compiled edge; returns edges added."""
    mappings = _compile_edge(graph, edge)
    if not mappings:
        return 0
    added = 0
    for mapping in mappings:
        src = BitSpec(mapping.src, mapping.src_parent, mapping.src_index)
        dst = BitSpec(mapping.dst, mapping.dst_parent, mapping.dst_index)
        if not _ensure_bit_node(graph, src, literal=mapping.fill
                                or mapping.literal):
            continue
        if not _ensure_bit_node(graph, dst):
            continue
        existing = _driver_edges(graph, mapping.src, mapping.dst)
        if _record_existing_typed(existing, edge):
            continue
        if any(_same_parent_assignment(e, edge) for e in existing):
            continue
        extra = _typed_parent_extra(edge)
        extra.setdefault("typed_kind", _mapping_kind(mapping))
        child = TraceEdge(
            src=mapping.src, dst=mapping.dst, kind=EdgeKind.DRIVER,
            assign_type=edge.assign_type or "continuous",
            condition=edge.condition,
            condition_chain=list(edge.condition_chain),
            source_location=edge.source_location,
            extra=extra)
        attach_resolved_driver(child, _typed_child_driver(graph, edge, mapping))
        graph.add_trace_edge(child)
        added += 1
    return added


def compile_graph(graph) -> list[BitMapping]:
    """Return the bit mapping for every directly-typed edge (order-stable)."""
    mappings: list[BitMapping] = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            compiled = _compile_edge(graph, edge)
            if compiled:
                mappings.extend(compiled)
    return mappings


def missing_in_graph(graph, mappings: list[BitMapping]) -> list[BitMapping]:
    """Mappings with no existing DRIVER edge (one-way helper)."""
    missing = []
    for mapping in mappings:
        edges = graph.get_edges(mapping.src, mapping.dst)
        if not any(edge.kind == EdgeKind.DRIVER for edge in edges):
            missing.append(mapping)
    return missing


def _expected_dst_bits(graph, edge: TraceEdge) -> list[str]:
    if edge.precision is not Precision.BIT or edge.dst_end is None:
        return []
    return endpoint_bits(graph, edge.dst_end) or []


def _legacy_sources(graph, dst: str) -> set[str]:
    if dst not in graph:
        return set()
    sources = set()
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                sources.add(src)
    return sources


def _collect(graph) -> tuple[list[BitMapping], list[str]]:
    plan: list[BitMapping] = []
    expected: list[str] = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            compiled = _compile_edge(graph, edge)
            if compiled:
                plan.extend(compiled)
            expected.extend(_expected_dst_bits(graph, edge))
    return plan, expected


def _mapping_diff(graph, plan: list[BitMapping],
                  expected: list[str]) -> ShadowDiff:
    by_dst = {mapping.dst: mapping for mapping in plan}
    missing_plan = tuple(BitMapping("", dst) for dst in expected
                         if dst not in by_dst)
    missing_legacy = []
    mismatched = []
    skipped = 0
    for mapping in plan:
        if mapping.precision is not Precision.BIT:
            continue
        if mapping.fill:
            continue
        if not mapping.legacy_comparable:
            skipped += 1
            continue
        sources = _legacy_sources(graph, mapping.dst)
        if not sources:
            missing_legacy.append(mapping)
        elif mapping.src not in sources:
            mismatched.append((mapping, tuple(sorted(sources))))
    return ShadowDiff(missing_plan=missing_plan,
                      missing_legacy=tuple(missing_legacy),
                      mismatched=tuple(mismatched),
                      skipped_ascending=skipped)


def shadow_diff(ctx: GraphBuildContext) -> ShadowDiff:
    """Two-way BIT shadow compare with explicit fill/ascending exceptions.

    - missing_plan: a BIT destination bit has no compiler mapping.
    - missing_legacy: a non-fill compiler mapping has no legacy DRIVER edge.
    - mismatched: legacy drives the destination bit from a different source.
    Fill bits and ascending-declared ranges are excluded from the legacy
    comparison (legacy either lacks fills or has a known reversed mapping).
    """
    plan, expected = _collect(ctx.graph)
    return _mapping_diff(ctx.graph, plan, expected)


def _materializable_ir(store, expr_id):
    try:
        ir = store.get(expr_id)
    except KeyError:
        return None
    root = ir
    while root.op == "Cast" and root.children:
        root = root.children[0]
    return ir if root.op in _MATERIALIZABLE_EXPR_OPS else None


_MATERIALIZABLE_EXPR_OPS = frozenset({
    "And", "Or", "Xor", "Xnor", "Not", "Ternary", "Concat", "Slice",
    "ShiftLeft", "ShiftRight", "ShiftLeftArithmetic", "ShiftRightArithmetic",
})


def _materialize_dst_and_consts(graph, dst_specs, ir) -> int:
    from ...bit_mapping import constant_bits

    added = 0
    for pos, spec in enumerate(dst_specs):
        if spec.id not in graph.nodes() and _ensure_bit_node(graph, spec):
            added += 1
        for bit in (constant_bits(ir, pos) or ()):
            if bit not in graph.nodes() and _ensure_bit_node(
                    graph, BitSpec(bit), literal=True):
                added += 1
    return added


def materialize_expression_facts(graph, edge: TraceEdge) -> int:
    """Create structural destination/constant/source bit nodes for a coarse expression.

    This is not a DRIVER producer: it only materializes the declared bit
    identities the shared ``bit_mapping`` authority can name, so typed-first
    query traversal has endpoints to resolve.
    """
    dst_specs = _expression_dst_specs(graph, edge)
    store = getattr(graph, "expression_store", None)
    if not dst_specs or store is None:
        return 0
    ir = _materializable_ir(store, edge.expr_id)
    if ir is None:
        return 0
    added = _materialize_dst_and_consts(graph, dst_specs, ir)
    added += _materialize_source_bits(graph, edge, ir, dst_specs)
    return added


def _array_like_source(graph, src) -> bool:
    node = graph.get_node(src) if src else None
    extra = (getattr(node, "extra", None) or {}) if node else {}
    return bool(extra.get("array_element") or extra.get("is_array")
                or extra.get("ref_select") == "element")


def _source_base(graph, src):
    node = graph.get_node(src) if src else None
    parent = getattr(node, "parent", None) if node is not None else None
    return parent or src


def _ensure_mapped_sources(graph, src, mapped) -> int:
    base = _source_base(graph, src)
    added = 0
    for bit in mapped or ():
        spec = BitSpec(f"{base}[{bit.bit}]", parent=base, index=bit.bit)
        if spec.id not in graph.nodes() and _ensure_bit_node(graph, spec):
            added += 1
    return added


def _materialize_source_bits(graph, edge, ir, dst_specs) -> int:
    """Materialize the source bits the shared IR maps each destination bit to.

    Deterministic and edge-local: the mapped source bit identity must not
    depend on whether an unrelated assignment happens to create the node.
    Packed-multidim / array element sources stay coarse (P218 Q07 scope).
    """
    from ...bit_mapping import output_source_bits

    if _array_like_source(graph, edge.src):
        return 0
    added = 0
    for pos in range(len(dst_specs)):
        added += _ensure_mapped_sources(
            graph, edge.src, output_source_bits(ir, pos, edge.src))
    return added


def _expression_dst_specs(graph, edge):
    if edge.kind != EdgeKind.DRIVER or not getattr(edge, "expr_id", ""):
        return []
    if getattr(edge, "precision", None) not in (Precision.COARSE, None):
        return []
    return endpoint_bit_specs(graph, edge.dst_end) or [] if edge.dst_end else []


_DIRECT_COPY_ASSIGN_TYPES = frozenset({"alias", "wrapper_passthrough"})


def attach_alias_contracts(graph) -> int:
    """Alias edges are exact direct copies; attach the shared DriverRef contract."""
    from ...semantic.driver_contract import DriverRef, ResolvedDriver, attach_resolved_driver, get_resolved_driver

    attached = 0
    for src, dst in list(graph.edges()):
        for edge in graph.get_edges(src, dst):
            if (edge.kind != EdgeKind.DRIVER
                    or edge.assign_type not in _DIRECT_COPY_ASSIGN_TYPES):
                continue
            driver = get_resolved_driver(edge)
            if driver is not None and not driver.unsupported:
                continue
            src_node = graph.get_node(src)
            dst_node = graph.get_node(dst)
            refs = ()
            if src_node is not None:
                refs = (DriverRef(
                    id=src, base_id=src, width=getattr(src_node, "width", None),
                    signed=getattr(src_node, "is_signed", None),
                    array_element=False, dynamic=False, select=None,
                    packed_dims=0),)
            dst_ref = None
            if dst_node is not None:
                dst_ref = DriverRef(
                    id=dst, base_id=dst, width=getattr(dst_node, "width", None),
                    signed=getattr(dst_node, "is_signed", None),
                    array_element=False, dynamic=False, select=None,
                    packed_dims=0)
            attach_resolved_driver(edge, ResolvedDriver(
                dst=dst, dst_ref=dst_ref, refs=refs, condition=edge.condition,
                source_text=edge.expression or "", direct_copy=True, segments=()))
            attached += 1
    return attached
