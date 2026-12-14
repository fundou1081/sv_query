"""P214.0 target-path contract and read-only diff harness.

Defines the first vertical slice and compares the endpoint compiler plan with
the legacy bit graph. It never mutates the graph and is not imported by the
builder pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...graph.endpoints import BitRef, Precision, RangeRef, SignalRef
from ...graph.models import EdgeKind, TraceEdge
from ...semantic.driver_contract import get_resolved_driver
from .endpoint_compiler import (
    BitMapping,
    apply_endpoint_edge,
    compile_edge,
    endpoint_bit_specs,
    endpoint_bits,
    is_ascending_endpoint,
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
    if not isinstance(edge.dst_end, RangeRef):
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
    if not any(m.fill for m in plan):
        return True
    if not all(m.fill and m.src == "1'b0" for m in plan if m.fill):
        return False
    if not isinstance(edge.src_end, SignalRef):
        return False
    if not isinstance(edge.dst_end, RangeRef):
        return False
    driver = get_resolved_driver(edge)
    if driver is None or len(driver.refs) != 1:
        return False
    ref = driver.refs[0]
    return ref.select is None and ref.signed is False


def _equal_width_bus(graph, edge: TraceEdge) -> bool:
    """Class 1 owns only equal-width BUS copies; fills are later classes."""
    if edge.precision is not Precision.BUS:
        return True
    src_bits = endpoint_bits(graph, edge.src_end)
    dst_bits = endpoint_bits(graph, edge.dst_end)
    return bool(src_bits and dst_bits and len(src_bits) == len(dst_bits))


def _class_one_candidate(graph, edge: TraceEdge) -> bool:
    """Shape gate for class 1: continuous, direct, non-port, equal-width."""
    if edge.kind != EdgeKind.DRIVER or edge.assign_type != "continuous":
        return False
    # P215.3.2b class 1: explicit bit/range plus non-port equal-width BUS
    # copies. Port/coarse connections stay legacy by contract.
    if edge.precision not in (Precision.BIT, Precision.BUS):
        return False
    if not _target_endpoints(graph, edge):
        return False
    driver = get_resolved_driver(edge)
    if driver is None or not driver.direct_copy:
        return False
    return _equal_width_bus(graph, edge)


def is_target_edge(graph, edge: TraceEdge) -> bool:
    """The first vertical slice: continuous, direct, packed, equal-width."""
    if not _class_one_candidate(graph, edge):
        return False
    plan = compile_edge(graph, edge)
    if not plan:
        return False
    # Equal width / truncation only. Zero extension is parity-safe only for an
    # unsigned whole-bus source into an explicit range; signed extension is
    # deferred to P214.3.2.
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
