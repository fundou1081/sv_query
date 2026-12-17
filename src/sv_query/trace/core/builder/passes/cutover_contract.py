"""P214.0 target-path contract and read-only diff harness.

Defines the first vertical slice and compares the endpoint compiler plan with
the legacy bit graph. It never mutates the graph and is not imported by the
builder pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...graph.endpoints import BitRef, LiteralRef, Precision, RangeRef, RepeatRef, SignalRef
from ...graph.models import EdgeKind, TraceEdge
from ...semantic.driver_contract import get_resolved_driver
from .endpoint_compiler import (
    BitMapping,
    apply_endpoint_edge,
    compile_edge,
    endpoint_bit_specs,
    endpoint_bits,
    is_ascending_endpoint,
    parse_literal,
)

_ENDPOINT_TYPES = (SignalRef, BitRef, RangeRef)


@dataclass(frozen=True)
class TargetDiff:
    """Strict diff for the P214.0 target path."""

    target_edges: int = 0
    missing_plan: tuple[BitMapping, ...] = ()
    missing_legacy: tuple[BitMapping, ...] = ()
    mismatched: tuple[tuple[BitMapping, tuple[str, ...]], ...] = ()
    extra_legacy: tuple[tuple[str, tuple[str, ...]], ...] = ()
    signed_extension: tuple[BitMapping, ...] = ()

    @property
    def ok(self) -> bool:
        return not (self.missing_plan or self.missing_legacy
                    or self.mismatched or self.extra_legacy)


def _legacy_sources(graph, dst: str) -> set[str]:
    if dst not in graph:
        return set()
    sources = set()
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                sources.add(src)
    return sources


def _base_id(end) -> str:
    if isinstance(end, SignalRef):
        return end.id
    return getattr(end, "signal_id", "")


def _is_port_endpoint(graph, end) -> bool:
    node = graph.get_node(_base_id(end))
    return bool(node is not None and getattr(node, "is_port", False))


def _target_endpoints(graph, edge: TraceEdge) -> bool:
    if not isinstance(edge.src_end, _ENDPOINT_TYPES):
        return False
    if not isinstance(edge.dst_end, _ENDPOINT_TYPES):
        return False
    if _is_port_endpoint(graph, edge.src_end):
        return False
    if _is_port_endpoint(graph, edge.dst_end):
        return False
    if is_ascending_endpoint(graph, edge.src_end):
        return False
    if is_ascending_endpoint(graph, edge.dst_end):
        return False
    src_specs = endpoint_bit_specs(graph, edge.src_end)
    dst_specs = endpoint_bit_specs(graph, edge.dst_end)
    return bool(src_specs and dst_specs)


def _plan_is_target(plan: list[BitMapping]) -> bool:
    if any(m.literal or m.replication for m in plan):
        return False
    if any(m.precision not in (Precision.BIT, Precision.BUS) for m in plan):
        return False
    return not any(m.fill for m in plan)


def _signed_fill_source(graph, edge: TraceEdge) -> str | None:
    specs = endpoint_bit_specs(graph, edge.src_end)
    if not specs:
        return None
    return specs[-1].id


def _signed_extension_parity(graph, edge: TraceEdge,
                            plan: list[BitMapping]) -> bool:
    if not any(m.fill for m in plan):
        return False
    if not isinstance(edge.src_end, SignalRef):
        return False
    if not isinstance(edge.dst_end, (RangeRef, SignalRef)):
        return False
    if not all(m.src == _signed_fill_source(graph, edge)
               for m in plan if m.fill):
        return False
    driver = get_resolved_driver(edge)
    if driver is None or len(driver.refs) != 1:
        return False
    ref = driver.refs[0]
    return ref.select is None and ref.signed is True


def _zero_extension_parity(edge: TraceEdge, plan: list[BitMapping]) -> bool:
    # No-fill plans are owned by _plan_is_target; a fill policy must see a fill.
    if not any(m.fill for m in plan):
        return False
    if not all(m.fill and m.src == "1'b0" for m in plan if m.fill):
        return False
    if not isinstance(edge.src_end, SignalRef):
        return False
    if not isinstance(edge.dst_end, (RangeRef, SignalRef)):
        return False
    driver = get_resolved_driver(edge)
    if driver is None or len(driver.refs) != 1:
        return False
    ref = driver.refs[0]
    return ref.select is None and ref.signed is False


def _target_candidate(graph, edge: TraceEdge) -> bool:
    """Shape gate: continuous, direct, non-port, compilable whole/select copy."""
    if edge.kind != EdgeKind.DRIVER or edge.assign_type != "continuous":
        return False
    if edge.precision not in (Precision.BIT, Precision.BUS):
        return False
    # Whole-bus copies stay whole SignalRef endpoints; a BUS edge with a
    # select endpoint would mean the endpoint binder disagrees with the plan.
    if edge.precision is Precision.BUS and not (
            isinstance(edge.src_end, SignalRef)
            and isinstance(edge.dst_end, SignalRef)):
        return False
    if not _target_endpoints(graph, edge):
        return False
    driver = get_resolved_driver(edge)
    return driver is not None and driver.direct_copy


def _specs_writable(graph, specs) -> bool:
    """Every bit specification can be created from an existing parent node."""
    for spec in specs:
        if spec.id in graph.nodes():
            continue
        if spec.parent is not None and spec.index is not None \
                and spec.parent in graph.nodes():
            continue
        return False
    return True


def _destination_plan(graph, edge: TraceEdge):
    """Destination specs plus a compiled plan that covers them in order."""
    specs = endpoint_bit_specs(graph, edge.dst_end) or []
    if not specs or not _specs_writable(graph, specs):
        return None
    plan = compile_edge(graph, edge)
    if not plan or len(plan) != len(specs):
        return None
    if [mapping.dst for mapping in plan] != [spec.id for spec in specs]:
        return None
    return specs, plan


def _mapping_spec_ok(spec, mapping: BitMapping, *, literal: bool,
                     replication: bool) -> bool:
    if mapping.precision is not Precision.COARSE:
        return False
    if mapping.literal is not literal or mapping.replication is not replication:
        return False
    return (mapping.dst_parent, mapping.dst_index) == (spec.parent, spec.index)


def _literal_mapping_ok(spec, mapping: BitMapping, offset: int,
                        parsed: tuple[int, int, bool]) -> bool:
    width, value, signed = parsed
    if not _mapping_spec_ok(spec, mapping, literal=True, replication=False):
        return False
    if offset < width:
        return (not mapping.fill
                and mapping.src == f"1'b{(value >> offset) & 1}")
    expected = (f"1'b{(value >> (width - 1)) & 1}" if signed else "1'b0")
    return mapping.fill and mapping.src == expected


def _literal_plan_parity(graph, edge: TraceEdge) -> bool:
    """Validate a compiled literal plan against the literal's own bits/fill."""
    if not isinstance(edge.src_end, LiteralRef):
        return False
    parsed = parse_literal(edge.src_end.text)
    if parsed is None:
        return False
    found = _destination_plan(graph, edge)
    if found is None:
        return False
    specs, plan = found
    return all(_literal_mapping_ok(spec, mapping, offset, parsed)
               for offset, (spec, mapping) in enumerate(zip(specs, plan, strict=True)))


def _repeat_base_specs(graph, end: RepeatRef):
    return endpoint_bit_specs(
        graph, RangeRef(end.signal_id, end.msb, end.lsb)) or []


def _repeat_mapping_ok(spec, mapping: BitMapping, offset: int,
                       repeated) -> bool:
    if not _mapping_spec_ok(spec, mapping, literal=False, replication=True):
        return False
    if offset < len(repeated):
        return not mapping.fill and mapping.src == repeated[offset].id
    return mapping.fill and mapping.src == "1'b0"


def _repeat_plan_parity(graph, edge: TraceEdge) -> bool:
    """Validate replication identity and zero fill against the typed plan."""
    if not isinstance(edge.src_end, RepeatRef):
        return False
    base = _repeat_base_specs(graph, edge.src_end)
    repeated = base * edge.src_end.count
    if not repeated or not _specs_writable(graph, repeated):
        return False
    found = _destination_plan(graph, edge)
    if found is None:
        return False
    specs, plan = found
    return all(_repeat_mapping_ok(spec, mapping, offset, repeated)
               for offset, (spec, mapping) in enumerate(zip(specs, plan, strict=True)))


def _destination_layout_ready(edge: TraceEdge) -> bool:
    """Element-only/whole-multidim layouts are not final until P215.3.2e."""
    driver = get_resolved_driver(edge)
    if driver is None or driver.dst_ref is None:
        return False
    dst_ref = driver.dst_ref
    if dst_ref.select is not None and dst_ref.select[0] == "element":
        # P215.3.2e "remaining packed dims" makes a packed element's
        # packed_dims==1; keep the class-3 element-only refusal by consuming
        # the select kind instead of widening the policy.
        return False
    return not dst_ref.array_element and dst_ref.packed_dims <= 1


def _constant_target_candidate(graph, edge: TraceEdge) -> bool:
    """Continuous, unconditional, non-port literal/repeat destination."""
    if edge.kind != EdgeKind.DRIVER or edge.assign_type != "continuous":
        return False
    if edge.condition:
        return False
    if not isinstance(edge.src_end, (LiteralRef, RepeatRef)):
        return False
    if edge.precision is not Precision.COARSE:
        return False
    if not _destination_layout_ready(edge):
        return False
    if not isinstance(edge.dst_end, _ENDPOINT_TYPES):
        return False
    if _is_port_endpoint(graph, edge.dst_end):
        return False
    if is_ascending_endpoint(graph, edge.dst_end):
        return False
    return True


def _constant_plan_is_target(graph, edge: TraceEdge) -> bool:
    if isinstance(edge.src_end, LiteralRef):
        return _literal_plan_parity(graph, edge)
    if isinstance(edge.src_end, RepeatRef):
        return _repeat_plan_parity(graph, edge)
    return False


def is_target_edge(graph, edge: TraceEdge) -> bool:
    """Continuous direct non-port BIT/Range plus literal/repeat policy classes."""
    if isinstance(edge.src_end, (LiteralRef, RepeatRef)):
        return (_constant_target_candidate(graph, edge)
                and _constant_plan_is_target(graph, edge))
    if not _target_candidate(graph, edge):
        return False
    plan = compile_edge(graph, edge)
    if not plan:
        return False
    # Equal-width and truncating copies have no fills. Narrow source -> wider
    # destination is accepted only through the explicit zero/sign extension
    # policy below (P215.3.2c); fills never pass by accident.
    if _plan_is_target(plan):
        return True
    if _zero_extension_parity(edge, plan):
        return True
    return _signed_extension_parity(graph, edge, plan)


def _source_kind(mapping: BitMapping, sources: set[str],
                 sign: str | None, signed_ok: bool) -> str:
    if not sources:
        if signed_ok and mapping.fill and sign is not None \
                and mapping.src == sign:
            return "signed"
        return "missing"
    if mapping.src not in sources:
        return "mismatch"
    if sources != {mapping.src}:
        return "extra"
    return ""


def _edge_diff(graph, edge: TraceEdge) -> TargetDiff:
    plan = compile_edge(graph, edge) or []
    expected = endpoint_bits(graph, edge.dst_end) or []
    by_dst = {mapping.dst: mapping for mapping in plan}
    missing_plan = []
    missing_legacy = []
    mismatched = []
    extra_legacy = []
    signed_extension = []
    for dst in expected:
        mapping = by_dst.get(dst)
        if mapping is None:
            missing_plan.append(BitMapping("", dst, edge.precision))
            continue
        sources = _legacy_sources(graph, dst)
        kind = _source_kind(
            mapping, sources, _signed_fill_source(graph, edge),
            _signed_extension_parity(graph, edge, plan))
        if kind == "signed":
            signed_extension.append(mapping)
        elif kind == "missing":
            missing_legacy.append(mapping)
        elif kind == "mismatch":
            mismatched.append((mapping, tuple(sorted(sources))))
        elif kind == "extra":
            extra_legacy.append((dst, tuple(sorted(sources))))
    return TargetDiff(
        target_edges=1,
        missing_plan=tuple(missing_plan),
        missing_legacy=tuple(missing_legacy),
        mismatched=tuple(mismatched),
        extra_legacy=tuple(extra_legacy),
        signed_extension=tuple(signed_extension),
    )


def target_diff(graph) -> TargetDiff:
    """Read-only diff; no graph mutation, no pipeline wiring."""
    target_edges = 0
    missing_plan = []
    missing_legacy = []
    mismatched = []
    extra_legacy = []
    signed_extension = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if not is_target_edge(graph, edge):
                continue
            target_edges += 1
            diff = _edge_diff(graph, edge)
            missing_plan.extend(diff.missing_plan)
            missing_legacy.extend(diff.missing_legacy)
            mismatched.extend(diff.mismatched)
            extra_legacy.extend(diff.extra_legacy)
            signed_extension.extend(diff.signed_extension)
    return TargetDiff(
        target_edges=target_edges,
        missing_plan=tuple(missing_plan),
        missing_legacy=tuple(missing_legacy),
        mismatched=tuple(mismatched),
        extra_legacy=tuple(extra_legacy),
        signed_extension=tuple(signed_extension),
    )


def apply_target_edges(graph) -> int:
    """Apply typed plans for target edges only; returns edges added."""
    edges = [edge for src, dst in graph.edges()
             for edge in graph.get_edges(src, dst)
             if is_target_edge(graph, edge)]
    return sum(apply_endpoint_edge(graph, edge) for edge in edges)
