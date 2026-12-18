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
        # M6/P2-7: an outcome-level unknown wins over the node layout precision.
        precision = "unknown" if unknown is not None else layout.precision
        confidence = self._confidence(
            signal_id, list(fin.nodes), fin, precision=precision)
        if unknown is not None:
            confidence = "uncertain"
            # M6/P2-7: an outcome unknown always wins over layout precision.
            precision = "unknown"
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
        signal_id, _target, early = self._resolve_fanout_target(signal, module)
        if early is not None:
            return early
        # M6/Q2: a target-level packed-member (or other) unknown absorbs every
        # projected load; fanout returns exact-only empty + the target unknown.
        if _target is not None and _target.unknown is not None:
            return QueryOutcome((), _target.unknown)
        _orig_bit = semantic_bit_index(self.graph, signal_id)
        allowed_kinds = self._fanout_allowed_kinds(
            include_clock, include_reset, include_conditional)
        allow_cross = (module is None) if allow_cross_module is None else allow_cross_module
        scope_prefix = self._scope_prefix_for(signal_id, allow_cross)
        unknowns: list = []
        extra = self._fanout_extra_loads(
            signal_id, _orig_bit, depth, allowed_kinds, allow_cross,
            scope_prefix, unknowns)
        main = self._collect_loads(
            signal_id, depth, allowed_kinds, allow_cross, scope_prefix,
            _orig_bit, unknowns)
        seen = {n.id for n in main}
        for n in extra:
            if n.id not in seen:
                main.append(n)
                seen.add(n.id)
        return QueryOutcome(tuple(main), _merge_unknowns(unknowns))

    def _resolve_fanout_target(self, signal, module):
        signal_id, target = self._resolve_query_target(signal, module)
        if target.unknown is not None:
            return signal_id, target, QueryOutcome((), target.unknown)
        if not target.ok or target.node is None:
            unknown = (None if target.resolution in ("ambiguous", "not_found")
                       else target.unknown)
            return signal_id, target, QueryOutcome((), unknown)
        signal_id = target.resolved_signal or signal_id
        pm_parent = packed_member_unknown_parent(self.graph, signal_id)
        if pm_parent is not None:
            # Q2/M6: target-level packed-member unknown absorbs parent-derived
            # loads; exact-only empty list + explicit unknown.
            unknown = merge_unknown(
                target.unknown,
                make_unknown("packed_member_unknown_mapping", [pm_parent]))
            return signal_id, target, QueryOutcome((), unknown)
        return signal_id, target, None

    @staticmethod
    def _fanout_allowed_kinds(include_clock, include_reset, include_conditional):
        allowed = set(DATA_EDGE_KINDS)
        if include_clock:
            allowed.add(EdgeKind.CLOCK)
        if include_reset:
            allowed.add(EdgeKind.RESET)
        if include_conditional:
            allowed.update(CONDITIONAL_EDGE_KINDS)
        return allowed

    def _collect_loads(self, target_id, depth, allowed_kinds, allow_cross,
                       scope_prefix, bit_index, unknowns):
        if depth == 1:
            return self._find_loads(
                target_id, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=bit_index, unknowns=unknowns)
        return self._collect_all_loads(
            target_id, max_depth=depth, allowed_kinds=allowed_kinds,
            allow_cross_module=allow_cross, scope_prefix=scope_prefix,
            bit_index=bit_index, unknowns=unknowns)

    def _fanout_member_targets(self, signal_id, orig_bit):
        if orig_bit is None:
            return []
        step = self._packed_top_bit(signal_id, orig_bit)
        if step is None:
            return []
        t_id, t_bit = step
        targets = [t_id]
        bit_child = f"{t_id}[{t_bit}]"
        if bit_child in self.graph.nodes() and bit_child != t_id:
            targets.append(bit_child)
        return [(tgt, t_bit) for tgt in targets]

    def _fanout_extra_loads(self, signal_id, orig_bit, depth, allowed_kinds,
                            allow_cross, scope_prefix, unknowns):
        extra = []
        seen = set()
        for tgt, t_bit in self._fanout_member_targets(signal_id, orig_bit):
            got = self._collect_loads(
                tgt, depth, allowed_kinds, allow_cross, scope_prefix,
                t_bit, unknowns)
            for n in got:
                if n.id not in seen:
                    extra.append(n)
                    seen.add(n.id)
        return extra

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
            # T6: independently proven direct facts are retained under the
            # additional parent unknown (fanout still returns empty+unknown).
            from ..semantic.driver_contract import get_resolved_driver
            direct = []
            for src in self.graph.predecessors(signal_id):
                for edge in self.graph.get_edges(src, signal_id):
                    if edge.kind != EdgeKind.DRIVER:
                        continue
                    driver = get_resolved_driver(edge)
                    node = self.graph.get_node(src)
                    if (driver is not None and not driver.unsupported
                            and node is not None):
                        direct.append(node)
            return QueryOutcome(tuple(direct), unknown)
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
        ids = {n.id for n in result}
        result = [n for n in result
                  if not self._concat_child_covered_by_parent(n, ids)]
        result = self._whole_target_override_projection(signal_id, result)
        return QueryOutcome(tuple(result), _merge_unknowns(unknowns))

    def _whole_target_override_projection(self, target_id, result):
        """M3/Q3: whole target = base source(s) + explicit bit/slice overrides.

        Base-derived bit children are covered by their whole source; explicit
        override facts (real extractor edges, not typed applicability children)
        are appended, so `w=a; w[3]=a[4]` yields [top.a, top.a[4]].
        """
        target = self.graph.get_node(target_id)
        if target is None:
            return result
        width = getattr(target, "width", None)
        extra = target.extra or {}
        if (not isinstance(width, (tuple, list))
                or abs(int(width[0]) - int(width[1])) + 1 <= 1
                or extra.get("packed_member") or extra.get("array_element")):
            return result
        base_ids = {n.id for n in result}
        kept = [n for n in result
                if getattr(n, "parent", None) not in base_ids]
        seen = {n.id for n in kept}
        prefix = target_id + "["
        for node_id in list(self.graph.nodes()):
            if node_id == target_id or node_id[:len(prefix)] != prefix:
                continue
            node = self.graph.get_node(node_id)
            if node is None or getattr(node, "parent", None) != target_id:
                continue
            for src in self.graph.predecessors(node_id):
                for edge in self.graph.get_edges(src, node_id):
                    if edge.kind != EdgeKind.DRIVER:
                        continue
                    if (edge.extra or {}).get("typed_applicability_parent"):
                        continue
                    src_node = self.graph.get_node(src)
                    if src_node is not None and src not in seen:
                        kept.append(src_node)
                        seen.add(src)
        return kept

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
            driver_infos.append(self._driver_info_for_node(node, signal_id))
        if signal_id in self.graph:
            self._infer_clock_reset_for_drivers(signal_id, driver_infos)
        return driver_infos, outcome

    def _driver_info_for_node(self, node, signal_id):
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
        self._attach_expression_metadata(driver_info, edge, signal_id)
        return driver_info

    def _attach_expression_metadata(self, driver_info, edge, signal_id):
        expr_trees = getattr(self.graph, '_expr_trees', None)
        if expr_trees is not None:
            tree_dict = expr_trees.get(signal_id)
            if tree_dict is not None:
                driver_info.expression_tree = tree_dict
        if edge is None or not edge.expr_id:
            return
        store = getattr(self.graph, "expression_store", None)
        if store is None:
            return
        try:
            driver_info.expression_ir = store.get(edge.expr_id).to_dict()
        except KeyError:
            driver_info.expression_ir = None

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
