import logging

# ==============================================================================
# query_signal.py - Simplified Signal Query
# ==============================================================================
from dataclasses import dataclass

from ..graph.contracts import CONDITIONAL_EDGE_KINDS, DATA_EDGE_KINDS
from ..graph.models import DriverInfo, EdgeKind, NodeKind, SignalGraph, TraceNode
from .expr_bit_mapping import packed_member_unknown_parent
from .query_provenance import (
    QueryOutcome,
    QueryUnknown,
    classify_node,
    make_unknown,
    merge_unknown,
    resolve_target,
    semantic_bit_index,
    semantic_node_precision,
)
from .signal_traversal import SignalTraversal

logger = logging.getLogger(__name__)


@dataclass
class SignalChain:
    root: str
    drivers: list[TraceNode]
    loads: list[TraceNode]
    confidence: str
    precision: str | None = None
    query_unknown: QueryUnknown | None = None


@dataclass
class DriverChain:
    """带详细信息的驱动链"""

    root: str
    drivers: list[DriverInfo]
    loads: list[TraceNode]
    confidence: str
    precision: str | None = None
    query_unknown: QueryUnknown | None = None


def _merge_unknowns(unknowns: list) -> QueryUnknown | None:
    merged = None
    for item in unknowns:
        merged = merge_unknown(merged, item)
    return merged


class SignalTracer(SignalTraversal):
    def __init__(self, graph: SignalGraph, mig: object | None = None):
        self.graph = graph
        self.mig = mig

    def _confidence(self, signal_id: str, drivers: list,
                    outcome: QueryOutcome | None = None,
                    precision: str | None = None) -> str:
        if outcome is not None:
            if outcome.unknown is not None or not outcome.nodes:
                return "uncertain"
            drivers = list(outcome.nodes)
        elif not drivers:
            return "uncertain"
        if precision is None:
            layout = classify_node(self.graph, signal_id)
            precision = layout.precision
        if precision == "bit":
            if any(semantic_node_precision(d, self.graph) in ("bus", "constant")
                   for d in drivers):
                return "low"
        return "high"

    def _resolve_query_target(self, signal: str, module: str | None):
        signal_id = self.make_id(signal, module)
        target = resolve_target(self.graph, signal_id)
        return signal_id, target

    def trace(self, signal: str, module: str = None) -> SignalChain:
        """Trace signal drivers and loads"""
        signal_id = self.make_id(signal, module)
        if signal_id not in self.graph.nodes():
            target = resolve_target(self.graph, signal_id)
            if target.unknown is not None or not target.ok:
                return SignalChain(root=signal_id, drivers=[], loads=[],
                                   confidence="uncertain", precision="unknown",
                                   query_unknown=target.unknown)
        allow_cross = module is None
        fin = self.trace_fanin_outcome(signal, module,
                                       allow_cross_module=allow_cross)
        fan = self.trace_fanout_outcome(signal, module,
                                        allow_cross_module=allow_cross)
        unknown = merge_unknown(fin.unknown, fan.unknown)
        target = resolve_target(self.graph, signal_id)
        layout = classify_node(self.graph, target.resolved_signal or signal_id)
        precision = layout.precision
        confidence = self._confidence(
            signal_id, list(fin.nodes), fin, precision=precision)
        if unknown is not None:
            confidence = "uncertain"
        return SignalChain(root=signal_id, drivers=list(fin.nodes),
                           loads=list(fan.nodes), confidence=confidence,
                           precision=precision, query_unknown=unknown)

    def make_id(self, signal: str, module: str = None) -> str:
        """把 (signal, module) 解析成图里的节点 id; module=None 时把 signal 当完整 id."""
        if module and "." in signal:
            if signal.startswith(f"{module}."):
                return signal
            return f"{module}.{signal}"
        if module:
            return f"{module}.{signal}"
        return signal

    def trace_fanout_outcome(
        self,
        signal: str,
        module: str = None,
        depth: int | None = None,
        allow_cross_module: bool | None = None,
        include_clock: bool = False,
        include_reset: bool = False,
        include_control: bool = False,
        include_conditional: bool = False,
    ) -> QueryOutcome:
        """Trace fanout returning the immutable shared QueryOutcome."""
        if include_control:
            raise ValueError(
                "include_control is unsupported: graph builder emits no CONTROL edges; "
                "use include_conditional (Python API) or `graph subgraph --edge-kinds branch` for branch conditions"
            )
        signal_id, target = self._resolve_query_target(signal, module)
        if target.unknown is not None:
            return QueryOutcome((), target.unknown)
        if not target.ok or target.node is None:
            if target.resolution in ("ambiguous", "not_found"):
                return QueryOutcome((), None)
            return QueryOutcome((), target.unknown)
        signal_id = target.resolved_signal or signal_id
        pm_parent = packed_member_unknown_parent(self.graph, signal_id)
        if pm_parent is not None:
            target = type(target)(
                requested=target.requested,
                resolved_signal=target.resolved_signal,
                resolution=target.resolution, ok=target.ok,
                node=target.node,
                unknown=merge_unknown(
                    target.unknown,
                    make_unknown("packed_member_unknown_mapping", [pm_parent])))
        _orig_bit = semantic_bit_index(self.graph, signal_id)
        allowed_kinds = set(DATA_EDGE_KINDS)
        if include_clock:
            allowed_kinds.add(EdgeKind.CLOCK)
        if include_reset:
            allowed_kinds.add(EdgeKind.RESET)
        if include_conditional:
            allowed_kinds.update(CONDITIONAL_EDGE_KINDS)
        allow_cross = (module is None) if allow_cross_module is None else allow_cross_module
        scope_prefix = self._scope_prefix_for(signal_id, allow_cross)
        unknowns: list = []
        _member_top = (self._packed_top_bit(signal_id, _orig_bit)
                       if _orig_bit is not None else None)
        extra = []
        extra_seen = set()
        if _member_top is not None:
            t_id, t_bit = _member_top
            targets = [t_id]
            bit_child = f"{t_id}[{t_bit}]"
            if bit_child in self.graph.nodes() and bit_child != t_id:
                targets.append(bit_child)
            for tgt in targets:
                if depth == 1:
                    got = self._find_loads(
                        tgt, allowed_kinds=allowed_kinds,
                        allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                        bit_index=t_bit, unknowns=unknowns)
                else:
                    got = self._collect_all_loads(
                        tgt, max_depth=depth, allowed_kinds=allowed_kinds,
                        allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                        bit_index=t_bit, unknowns=unknowns)
                for n in got:
                    if n.id not in extra_seen:
                        extra.append(n)
                        extra_seen.add(n.id)
        if depth == 1:
            main = self._find_loads(
                signal_id, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=_orig_bit, unknowns=unknowns)
        else:
            main = self._collect_all_loads(
                signal_id, max_depth=depth, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=_orig_bit, unknowns=unknowns)
        seen = {n.id for n in main}
        for n in extra:
            if n.id not in seen:
                main.append(n)
                seen.add(n.id)
        return QueryOutcome(tuple(main), _merge_unknowns(unknowns))

    def trace_fanout(
        self,
        signal: str,
        module: str = None,
        depth: int | None = None,
        allow_cross_module: bool | None = None,
        include_clock: bool = False,
        include_reset: bool = False,
        include_control: bool = False,
        include_conditional: bool = False,
    ) -> list[TraceNode]:
        """Trace signal fanout (exact outcome nodes)."""
        return list(self.trace_fanout_outcome(
            signal, module, depth, allow_cross_module=allow_cross_module,
            include_clock=include_clock, include_reset=include_reset,
            include_control=include_control,
            include_conditional=include_conditional).nodes)

    def trace_fanin_outcome(
        self,
        signal: str,
        module: str = None,
        depth: int | None = None,
        allow_cross_module: bool | None = None,
        include_clock: bool = False,
        include_reset: bool = False,
        include_control: bool = False,
    ) -> QueryOutcome:
        """Trace fanin returning the immutable shared QueryOutcome."""
        if include_control:
            raise ValueError(
                "include_control is unsupported: graph builder emits no CONTROL edges; "
                "use include_conditional (Python API) or `graph subgraph --edge-kinds branch` for branch conditions"
            )
        signal_id, target = self._resolve_query_target(signal, module)
        if target.unknown is not None:
            return QueryOutcome((), target.unknown)
        if not target.ok or target.node is None:
            if target.resolution in ("ambiguous", "not_found"):
                return QueryOutcome((), None)
            return QueryOutcome((), target.unknown)
        signal_id = target.resolved_signal or signal_id
        pm_parent = packed_member_unknown_parent(self.graph, signal_id)
        if pm_parent is not None:
            unknown = merge_unknown(
                target.unknown,
                make_unknown("packed_member_unknown_mapping", [pm_parent]))
            return QueryOutcome((), unknown)
        allow_cross = (module is None) if allow_cross_module is None else allow_cross_module
        scope_prefix = self._scope_prefix_for(signal_id, allow_cross)
        unknowns: list = []
        if depth == 1:
            result = self._dedup_child_drivers(
                self._find_drivers(signal_id, allow_cross_module=allow_cross,
                                   scope_prefix=scope_prefix, unknowns=unknowns),
                target_id=signal_id)
        else:
            result = self._collect_all_drivers(
                signal_id, max_depth=depth, allow_cross_module=allow_cross,
                scope_prefix=scope_prefix, unknowns=unknowns)
        self._append_control_drivers(signal_id, result, include_clock, include_reset)
        return QueryOutcome(tuple(result), _merge_unknowns(unknowns))

    def trace_fanin(self, signal: str, module: str = None, depth: int | None = None,
                    allow_cross_module: bool | None = None,
                    include_clock: bool = False,
                    include_reset: bool = False,
                    include_control: bool = False) -> list[TraceNode]:
        """Trace signal fanin (exact outcome nodes)."""
        return list(self.trace_fanin_outcome(
            signal, module, depth, allow_cross_module=allow_cross_module,
            include_clock=include_clock, include_reset=include_reset,
            include_control=include_control).nodes)

    def _driver_full_expression(self, node, edge) -> str:
        if edge is not None:
            return edge.expression or ""
        if getattr(node, "kind", None) == NodeKind.CONST:
            return getattr(node, "id", "") or ""
        return ""

    def _driver_fallback_meta(self, node):
        condition = clock_domain = assign_type = ""
        preds = (self.graph.predecessors(node.id)
                 if node.id in self.graph else ())
        for src in preds:
            node_edge = self.graph.get_edge(src, node.id)
            if node_edge and node_edge.kind.name == "DRIVER":
                condition = node_edge.condition or ""
                clock_domain = node_edge.clock_domain or ""
                assign_type = node_edge.assign_type or ""
                break
        return condition, clock_domain, assign_type

    def _driver_detail_metadata(self, node, signal_id):
        edge = self.graph.get_edge(node.id, signal_id)
        expression = self._driver_full_expression(node, edge)
        if edge is not None:
            return (expression, edge.condition, edge.clock_domain,
                    edge.assign_type)
        condition, clock_domain, assign_type = self._driver_fallback_meta(node)
        return expression, condition, clock_domain, assign_type

    def trace_fanin_detailed_outcome(self, signal: str, module: str = None,
                                     depth: int | None = None,
                                     allow_cross_module: bool | None = None):
        """Return (DriverInfo exact-only list, QueryOutcome)."""
        signal_id = self.make_id(signal, module)
        outcome = self.trace_fanin_outcome(
            signal, module, depth, allow_cross_module=allow_cross_module)
        driver_infos = []
        seen_ids = set()
        for node in outcome.nodes:
            if node.id in seen_ids:
                continue
            seen_ids.add(node.id)
            edge = self.graph.get_edge(node.id, signal_id)
            expression, condition, clock_domain, assign_type = (
                self._driver_detail_metadata(node, signal_id))
            driver_info = DriverInfo(
                node=node,
                source=edge.source if edge else None,
                condition=condition,
                clock_domain=clock_domain,
                assign_type=assign_type,
                distance=1,
                _expression_override=expression if not (edge and edge.source) else "",
                target_signal=signal_id,
            )
            expr_trees = getattr(self.graph, '_expr_trees', None)
            if expr_trees is not None:
                tree_dict = expr_trees.get(signal_id)
                if tree_dict is not None:
                    driver_info.expression_tree = tree_dict
            if edge is not None and edge.expr_id:
                store = getattr(self.graph, "expression_store", None)
                if store is not None:
                    try:
                        driver_info.expression_ir = store.get(edge.expr_id).to_dict()
                    except KeyError:
                        driver_info.expression_ir = None
            driver_infos.append(driver_info)
        if signal_id in self.graph:
            self._infer_clock_reset_for_drivers(signal_id, driver_infos)
        return driver_infos, outcome

    def trace_fanin_detailed(self, signal: str, module: str = None,
                             depth: int | None = None,
                             allow_cross_module: bool | None = None) -> list[DriverInfo]:
        driver_infos, _outcome = self.trace_fanin_detailed_outcome(
            signal, module, depth, allow_cross_module=allow_cross_module)
        return driver_infos

    def _infer_clock_reset_for_drivers(self, signal_id: str, driver_infos: list[DriverInfo]):
        inferred_clock = None
        inferred_reset = None
        for succ in self.graph.successors(signal_id):
            for src in self.graph.predecessors(succ):
                dst = succ
                if dst == succ:
                    edge = self.graph.get_edge(src, dst)
                    if edge:
                        if edge.kind.name == "CLOCK" and not inferred_clock:
                            inferred_clock = edge.clock_domain
                        elif edge.kind.name == "RESET" and not inferred_reset:
                            inferred_reset = edge.condition
                    if inferred_clock and inferred_reset:
                        break
            if inferred_clock and inferred_reset:
                break
        for di in driver_infos:
            if not di.clock_domain and inferred_clock:
                di.clock_domain = inferred_clock
            if not di.reset_condition and inferred_reset:
                di.reset_condition = inferred_reset

    def _resolve_full_expression(self, signal_id: str) -> str:
        edge_expression = ""
        for src in self.graph.predecessors(signal_id):
            edge = self.graph.get_edge(src, signal_id)
            if edge is not None and edge.kind.name == "DRIVER":
                edge_expression = edge.expression or ""
                if edge_expression:
                    return edge_expression
        return edge_expression

    def trace_detailed(self, signal: str, module: str = None) -> DriverChain:
        """Trace signal with detailed driver information and outcome unknown."""
        signal_id = self.make_id(signal, module)
        target = resolve_target(self.graph, signal_id)
        if target.unknown is not None:
            return DriverChain(root=signal_id, drivers=[], loads=[],
                               confidence="uncertain", precision="unknown",
                               query_unknown=target.unknown)
        if not target.ok or target.node is None:
            if target.resolution in ("ambiguous", "not_found"):
                return DriverChain(root=signal_id, drivers=[], loads=[],
                                   confidence="uncertain", precision="unknown")
            return DriverChain(root=signal_id, drivers=[], loads=[],
                               confidence="uncertain", precision="unknown",
                               query_unknown=target.unknown)
        signal_id = target.resolved_signal or signal_id
        allow_cross = module is None
        driver_infos, fin = self.trace_fanin_detailed_outcome(
            signal, module, allow_cross_module=allow_cross)
        fan = self.trace_fanout_outcome(signal, module,
                                        allow_cross_module=allow_cross)
        unknown = merge_unknown(fin.unknown, fan.unknown)
        layout = classify_node(self.graph, signal_id)
        precision = layout.precision
        confidence = self._confidence(
            signal_id, [d.node for d in driver_infos], fin, precision=precision)
        if unknown is not None:
            confidence = "uncertain"
        return DriverChain(root=signal_id, drivers=driver_infos,
                           loads=list(fan.nodes), confidence=confidence,
                           precision=precision, query_unknown=unknown)
