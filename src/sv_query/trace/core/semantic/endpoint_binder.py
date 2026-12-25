"""P215.2.3 — the sole endpoint writer.

Extractors attach a :class:`ResolvedDriver`; this pass converts it into
``src_end``/``dst_end``/``precision``. No extractor writes endpoints.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from ..endpoint_binding import binding_for_ref, edge_precision, is_dynamic_ref
from ..graph.endpoints import LiteralRef, Precision, RepeatRef, SignalRef
from ..graph.models import EdgeKind
from .driver_contract import ResolvedDriver, attach_resolved_driver, get_resolved_driver


@dataclass
class BindStats:
    bound: int = 0
    skipped: int = 0
    missing_driver: int = 0
    unsupported: int = 0


class EndpointBinder:
    """Bind every DRIVER edge that has a semantic destination ref."""

    def __init__(self, *, mark_unsupported: bool = False) -> None:
        self.stats = BindStats()
        self.mark_unsupported = mark_unsupported

    def bind_graph(self, graph) -> BindStats:
        self._graph = graph
        for src, dst in graph.edges():
            for edge in graph.get_edges(src, dst):
                if edge.kind == EdgeKind.DRIVER:
                    self.bind_edge(edge)
        return self.stats

    def bind_edge(self, edge) -> bool:
        driver = get_resolved_driver(edge)
        if driver is None:
            if self.mark_unsupported:
                attach_resolved_driver(edge, ResolvedDriver(
                    dst=edge.dst, unsupported="missing_driver"))
                self.stats.unsupported += 1
            else:
                self.stats.missing_driver += 1
            return False
        if driver.unsupported:
            # P222 A07 P2-2: a retargeted edge still carries a concrete
            # resolved destination ref; bind its typed BitRef/RangeRef so the
            # edge endpoint names the typed destination even though the
            # driver summary stays unsupported.
            self._bind_retargeted_destination(edge, driver)
            self.stats.unsupported += 1
            return False
        if self._skip_dynamic(edge, driver):
            return False
        if edge.src_end is not None and edge.dst_end is not None:
            self.stats.bound += 1
            return True
        for binder in (self._bind_constant, self._bind_signal,
                       self._bind_segments):
            if binder(edge, driver):
                return True
        self._record_failure(edge, driver)
        return False

    def _skip_dynamic(self, edge, driver) -> bool:
        dynamic_dst = driver.dst_ref is None or is_dynamic_ref(driver.dst_ref)
        dynamic_src = any(is_dynamic_ref(ref) for ref in driver.refs)
        if not dynamic_dst and not dynamic_src:
            return False
        if self.mark_unsupported:
            attach_resolved_driver(edge, replace(
                driver, unsupported=("dynamic_destination" if dynamic_dst
                                     else "dynamic_source")))
            self.stats.unsupported += 1
        else:
            self.stats.skipped += 1
        return True

    def _record_failure(self, edge, driver) -> None:
        if self.mark_unsupported:
            attach_resolved_driver(edge, replace(
                driver, unsupported="binding_unavailable"))
            self.stats.unsupported += 1
        else:
            self.stats.skipped += 1

    def _bind_retargeted_destination(self, edge, driver) -> bool:
        """Bind only the destination endpoint of a retargeted (A07) edge."""
        if not (getattr(edge, "extra", None) or {}).get("retargeted_from"):
            return False
        if driver.dst_ref is None:
            return False
        binding = binding_for_ref(driver.dst_ref)
        if binding is None:
            return False
        dst_end = self._dst_end(edge, binding.end)
        if dst_end is None:
            return False
        edge.dst_end = dst_end
        return True

    def _dst_end(self, edge, end):
        """A typed dst endpoint must name an existing edge.dst, not a summary."""
        graph = getattr(self, "_graph", None)
        if graph is not None and edge.dst not in graph.nodes():
            return None
        if isinstance(end, SignalRef) and end.id != edge.dst:
            dst_node = graph.get_node(edge.dst) if graph is not None else None
            if (dst_node is not None
                    and getattr(dst_node, "parent", None) == end.id):
                # The resolved driver names the declared parent bus; the edge
                # destination is its exact typed child. Bind to the child.
                return SignalRef(edge.dst)
            return None
        return end

    def _bind_constant(self, edge, driver) -> bool:
        if not driver.constants:
            return False
        dst_binding = binding_for_ref(driver.dst_ref)
        if dst_binding is None:
            return False
        edge.src_end = LiteralRef(edge.src)
        edge.dst_end = self._dst_end(edge, dst_binding.end)
        edge.precision = Precision.COARSE
        self.stats.bound += 1
        return True

    def _bind_signal(self, edge, driver) -> bool:
        if len(driver.refs) != 1:
            return False
        src_ref = driver.refs[0]
        if is_dynamic_ref(src_ref) or is_dynamic_ref(driver.dst_ref):
            return False
        relaxed = not driver.direct_copy
        src_binding = binding_for_ref(src_ref, allow_collapsed=relaxed)
        dst_binding = binding_for_ref(driver.dst_ref, allow_collapsed=relaxed)
        if src_binding is None or dst_binding is None:
            return False
        edge.src_end = src_binding.end
        edge.dst_end = self._dst_end(edge, dst_binding.end)
        edge.precision = edge_precision(src_binding, dst_binding,
                                        direct_copy=driver.direct_copy)
        self.stats.bound += 1
        return True

    def _bind_segments(self, edge, driver) -> bool:
        if len(driver.segments) != 1 or driver.segments[0].get("kind") != "repeat":
            return False
        dst_binding = binding_for_ref(driver.dst_ref)
        if dst_binding is None:
            return False
        segment = driver.segments[0]
        edge.src_end = RepeatRef(str(segment["base_id"]), int(segment["msb"]),
                                 int(segment["lsb"]), int(segment["count"]))
        edge.dst_end = self._dst_end(edge, dst_binding.end)
        edge.precision = Precision.COARSE
        self.stats.bound += 1
        return True
