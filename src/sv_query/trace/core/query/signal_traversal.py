"""Driver/load traversal mixin for SignalTracer (P204.7.6)."""
from __future__ import annotations

import logging

from ..graph.contracts import CONTROL_EDGE_KINDS, DATA_EDGE_KINDS
from ..graph.endpoints import Precision
from ..graph.models import EdgeKind, NodeKind, TraceNode
from .bit_algebra import node_width
from .bit_drivers import (
    assignment_identity,
    bit_driver_candidates,
    bit_driver_facts,
    direct_driver_candidates,
    direct_edge_superseded,
)
from .constant_fold import (
    constant_node,
    edge_condition_truth,
    is_constant_id,
    is_scalar_whole_bit,
    target_bit_for_projection,
)
from .expr_bit_mapping import (
    ExprBitMapper,
    has_typed_child_for_load,
    has_typed_child_from,
    packed_member_source_participates,
)
from .query_provenance import (
    DYNAMIC_INDEX_UNKNOWN,
    MARKER_DRIVER_KINDS,
    classify_node,
    driver_contract_unknown,
    is_dynamic_index,
    make_unknown,
    semantic_bit_index,
    semantic_rel_bit,
)

logger = logging.getLogger(__name__)


def _append_array_element(node, drivers, seen_ids) -> None:
    if (node.extra or {}).get("array_element") and node.id not in seen_ids:
        drivers.append(node)
        seen_ids.add(node.id)


def _exact_bit_source(node) -> bool:
    if node is None:
        return False
    if node.kind == NodeKind.CONST:
        return True
    return (getattr(node, "parent", None) is not None
            and getattr(node, "parent_bit_start", None) is not None
            and getattr(node, "parent_bit_start", None)
            == getattr(node, "parent_bit_end", None))


def _record_unknown(unknowns: list | None, kind: str, deps=()) -> None:
    if unknowns is not None:
        unknowns.append(make_unknown(kind, deps))


def _load_unknown_blocks(layout) -> bool:
    """Dynamic reads keep their unknown flag but still expose direct loads."""
    return layout.unknown is not None and layout.unknown.kind != DYNAMIC_INDEX_UNKNOWN


def _is_member_or_dynamic(node, node_id: str) -> bool:
    """True when a node is a member/array element or carries a dynamic index."""
    extra = node.extra or {}
    return bool(extra.get("packed_member") or extra.get("array_element")
                or extra.get("struct_member") or is_dynamic_index(node_id))


class SignalTraversal(ExprBitMapper):
    """Graph traversal internals; SignalTracer is the public facade."""

    def _collect_all_drivers(self, signal_id: str, max_depth: int | None = None,
                             allow_cross_module: bool = True,
                             scope_prefix: str | None = None,
                             unknowns: list | None = None) -> list[TraceNode]:
        """[P2] 递归收集所有驱动,包括实例端口追溯

        Args:
            signal_id: signal ID
            max_depth: None=无限递归, N=最多递归 N 层
        """
        drivers = []
        seen_ids = set()
        # [iter_240] 跨模块跳转已是遍历的一步 (见 _trace_drivers_recursive 的对端注入),
        # 不再需要"零结果时补一条 MIG"的兜底。
        self._trace_drivers_recursive(signal_id, drivers, seen_ids, current_depth=0, max_depth=max_depth,
                                      allow_cross_module=allow_cross_module, scope_prefix=scope_prefix,
                                      unknowns=unknowns)
        drivers = self._dedup_child_drivers(drivers, target_id=signal_id)
        unique = []
        id_seen = set()
        for node in drivers:
            node_id = getattr(node, "id", None)
            if node_id in id_seen:
                continue
            id_seen.add(node_id)
            unique.append(node)
        return unique

    def _dedup_child_drivers(
        self, drivers: list[TraceNode], target_id: str | None = None,
    ) -> list[TraceNode]:
        """Drop bit/slice drivers already represented by their parent bus driver.

        Only a single-bit target (scalar or bit query) can legitimately see a
        whole-bus parent and its bit child as the same provenance path (e.g.
        scalar truncation). Multi-bit whole-bus targets keep child drivers:
        they may come from explicit bit overrides (``w = a; w[3] = a[4]``) and
        dropping them would hide a real conflict.
        """
        if target_id is not None:
            target = self.graph.get_node(target_id)
            if target is not None and (node_width(target) or 0) > 1:
                ids = {d.id for d in drivers}
                return [d for d in drivers
                        if not self._concat_child_covered_by_parent(d, ids)]
        ids = {d.id for d in drivers}
        origins = self._driver_origins(target_id) if target_id else {}
        kept = [d for d in drivers
                if not self._is_redundant_child(d, ids, origins)]
        return self._maybe_dedup_scalar_constants(target_id, kept)

    def _maybe_dedup_scalar_constants(self, target_id, kept):
        target = self.graph.get_node(target_id) if target_id is not None else None
        if target is not None and (node_width(target) or 0) <= 1:
            return self._dedup_scalar_constants(kept)
        return kept

    @staticmethod
    def _dedup_scalar_constants(drivers):
        """One literal assignment may materialize a coarse+bit const pair."""
        from .bit_algebra import parse_const_token
        seen = set()
        out = []
        for node in drivers:
            if node.kind != NodeKind.CONST:
                out.append(node)
                continue
            parsed = parse_const_token(node.id)
            key = parsed[0] if parsed is not None else node.id
            if key in seen:
                continue
            seen.add(key)
            out.append(node)
        return out

    def _concat_child_covered_by_parent(self, driver: TraceNode, ids: set) -> bool:
        """A materialized base bit covered by its whole parent driver is redundant."""
        node = self.graph.get_node(driver.id)
        parent = getattr(node, "parent", None) if node is not None else None
        if not parent or parent not in ids:
            return False
        for dst in self.graph.successors(driver.id):
            for edge in self.graph.get_edges(driver.id, dst):
                if (edge.kind == EdgeKind.DRIVER
                        and (edge.extra or {}).get("concat_materialized")):
                    return True
        return False

    def _is_redundant_child(self, driver: TraceNode, ids: set,
                            origins: dict[str, set]) -> bool:
        node = self.graph.get_node(driver.id)
        root = getattr(node, "parent", None) if node is not None else None
        if not root or root not in ids:
            return False
        return self._child_represented_by_parent(driver.id, root, origins)

    def _driver_origins(self, target_id: str) -> dict[str, set]:
        """Assignment identities contributed by each resolver source id."""
        origins: dict[str, set] = {}
        bit = self._bit_index_of(target_id)
        for candidate in bit_driver_candidates(self.graph, target_id, bit):
            identity = assignment_identity(candidate.edge)
            if identity is not None:
                origins.setdefault(candidate.src, set()).add(identity)
        return origins

    @staticmethod
    def _child_represented_by_parent(child_id: str, parent_id: str,
                                     origins: dict[str, set]) -> bool:
        """True when parent and child represent the same assignment.

        Different assignments can share a root signal (for example an
        unconditional repeat and a conditional slice override).  Such a child
        is a real separate driver and must survive scalar projection.  Only
        unknown origins retain the previous conservative drop.
        """
        child = origins.get(child_id)
        parent = origins.get(parent_id)
        if not child or not parent:
            return True
        return not child.isdisjoint(parent)

    def _trace_drivers_recursive(
        self,
        signal_id: str,
        drivers: list[TraceNode],
        seen_ids: set,
        current_depth: int = 0,
        max_depth: int | None = None,
        allow_cross_module: bool = True,
        scope_prefix: str | None = None,
        bit_filter: int | None = None,
        unknowns: list | None = None,
    ):
        """Iterative trampoline over the generator node-frame engine."""
        stack = [self._drivers_node_gen(
            signal_id, drivers, seen_ids, current_depth, max_depth,
            allow_cross_module, scope_prefix, bit_filter, unknowns)]
        while stack:
            try:
                req = next(stack[-1])
            except StopIteration:
                stack.pop()
                continue
            stack.append(self._drivers_node_gen(*req))

    def _probe_depth_at_gate(self, signal_id, bit_filter, scope_prefix,
                             unknowns) -> None:
        if signal_id not in self.graph.nodes():
            return
        if scope_prefix and not self._in_scope(signal_id, scope_prefix):
            return
        self._probe_depth_boundary_unknowns(signal_id, bit_filter, unknowns)

    def _drivers_layout_unknown(self, signal_id, layout, bit_filter,
                                unknowns) -> bool:
        if layout.unknown.kind in MARKER_DRIVER_KINDS:
            if unknowns is not None:
                unknowns.append(layout.unknown)
            return True
        has_preds = any(True for _ in self.graph.predecessors(signal_id))
        if bit_filter is not None or has_preds:
            if unknowns is not None:
                unknowns.append(layout.unknown)
            return False
        return True

    def _drivers_enter(self, signal_id, seen_ids, current_depth, max_depth,
                       scope_prefix, bit_filter, unknowns):
        if max_depth is not None and current_depth >= max_depth:
            self._probe_depth_at_gate(
                signal_id, bit_filter, scope_prefix, unknowns)
            return False, bit_filter
        if scope_prefix and not self._in_scope(signal_id, scope_prefix):
            return False, bit_filter
        if signal_id not in self.graph.nodes():
            return False, bit_filter
        layout = classify_node(self.graph, signal_id)
        if layout.unknown is not None and not self._drivers_layout_unknown(
                signal_id, layout, bit_filter, unknowns):
            return False, bit_filter
        seen_ids.add(signal_id)
        own_bit = self._bit_index_of(signal_id)
        if own_bit is not None and bit_filter is None:
            bit_filter = own_bit
        return True, bit_filter

    def _drivers_expand_phase(self, signal_id, has_driver_edge, drivers,
                              seen_ids, current_depth, max_depth,
                              allow_cross_module, bit_filter, unknowns):
        if has_driver_edge:
            return
        yield from self._expand_incoming_bit_select(
            signal_id, drivers, seen_ids, current_depth, max_depth,
            allow_cross_module, bit_filter, unknowns)
        if (bit_filter is None and not drivers
                and not self._has_incoming_connection(signal_id)):
            yield from self._expand_bit_children(
                signal_id, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, unknowns)

    @staticmethod
    def _drivers_packed_parent_ok(parent_id, signal_id, seen_ids,
                                  has_any_incoming, has_bit_select) -> bool:
        return (parent_id not in seen_ids and has_any_incoming
                and has_bit_select)

    def _drivers_packed_phase(self, signal_id, has_driver_edge, drivers,
                              seen_ids, current_depth, max_depth,
                              allow_cross_module, scope_prefix, bit_filter,
                              unknowns):
        if (bit_filter is None or has_driver_edge
                or self._has_incoming_connection(signal_id)):
            return False
        step = self._packed_parent_step(signal_id, bit_filter)
        if step is None:
            return False
        parent_id, parent_bit = step
        if self._drivers_packed_parent_ok(
                parent_id, signal_id, seen_ids,
                self._has_any_incoming(parent_id),
                self._has_bit_select_edge(signal_id, parent_id)):
            yield self._driver_req(
                parent_id, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module, scope_prefix, parent_bit, unknowns)
        return bool(drivers)

    def _bit_filter_excludes(self, src, edge, bit_filter) -> bool:
        if bit_filter is None or edge is None:
            return False
        return (edge.kind == EdgeKind.BIT_SELECT
                and not self._bit_in_range(src, bit_filter))

    def _bit_filter_supersedes(self, signal_id, direct_edge,
                               bit_filter) -> bool:
        if bit_filter is None:
            return False
        return (direct_edge.kind == EdgeKind.DRIVER
                and direct_edge_superseded(
                    self.graph, signal_id, direct_edge))

    def _drivers_non_driver_gen(self, src, signal_id, edge, drivers,
                                seen_ids, current_depth, max_depth,
                                allow_cross_module, unknowns):
        if self._is_control_edge(edge.kind):
            return
        if edge.kind == EdgeKind.CONNECTION:
            yield from self._handle_connection_source(
                src, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, unknowns, dst_id=signal_id)
            return
        yield from self._recurse_if_unseen(
            src, drivers, seen_ids, current_depth + 1, max_depth,
            allow_cross_module, unknowns)

    def _drivers_driver_edges_gen(self, src, edges, signal_id, bit_filter,
                                  drivers, seen_ids, current_depth, max_depth,
                                  allow_cross_module, unknowns):
        for direct_edge in edges:
            if self._bit_filter_supersedes(
                    signal_id, direct_edge, bit_filter):
                continue
            yield from self._trace_direct_driver_edge(
                src, direct_edge, signal_id, bit_filter, drivers, seen_ids,
                current_depth, max_depth, allow_cross_module, unknowns)

    def _drivers_predecessor_gen(self, src, signal_id, direct, bit_filter,
                                 drivers, seen_ids, current_depth, max_depth,
                                 allow_cross_module, unknowns):
        if src == signal_id:
            self._handle_self_loop(src, drivers)
            return
        edge = direct[0] if direct else self._pick_driver_edge(src, signal_id)
        if self._bit_filter_excludes(src, edge, bit_filter):
            return
        if edge is None:
            yield from self._recurse_if_unseen(
                src, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module, unknowns)
            return
        if edge.kind != EdgeKind.DRIVER:
            yield from self._drivers_non_driver_gen(
                src, signal_id, edge, drivers, seen_ids, current_depth,
                max_depth, allow_cross_module, unknowns)
            return
        yield from self._drivers_driver_edges_gen(
            src, direct if direct else [edge], signal_id, bit_filter,
            drivers, seen_ids, current_depth, max_depth, allow_cross_module,
            unknowns)

    def _drivers_predecessor_phase(self, signal_id, bit_filter, drivers,
                                   seen_ids, current_depth, max_depth,
                                   allow_cross_module, unknowns):
        direct_by_src = {}
        for candidate in direct_driver_candidates(self.graph, signal_id):
            direct_by_src.setdefault(candidate.src, []).append(candidate.edge)
        for src in self.graph.predecessors(signal_id):
            yield from self._drivers_predecessor_gen(
                src, signal_id, direct_by_src.get(src), bit_filter, drivers,
                seen_ids, current_depth, max_depth, allow_cross_module,
                unknowns)

    def _drivers_node_gen(
        self,
        signal_id: str,
        drivers: list[TraceNode],
        seen_ids: set,
        current_depth: int = 0,
        max_depth: int | None = None,
        allow_cross_module: bool = True,
        scope_prefix: str | None = None,
        bit_filter: int | None = None,
        unknowns: list | None = None,
    ):
        """Generator node frame (order-identical to recursive traversal)."""
        entered, bit_filter = self._drivers_enter(
            signal_id, seen_ids, current_depth, max_depth, scope_prefix,
            bit_filter, unknowns)
        if not entered:
            return
        _node = self.graph.get_node(signal_id)
        if _node is not None and _node.kind == NodeKind.CLASS_PROPERTY:
            return
        has_driver_edge = self._has_incoming_driver(signal_id)
        yield from self._drivers_expand_phase(
            signal_id, has_driver_edge, drivers, seen_ids, current_depth,
            max_depth, allow_cross_module, bit_filter, unknowns)
        yield from self._maybe_lift_to_parent_bus(
            signal_id, has_driver_edge, drivers, seen_ids, current_depth,
            max_depth, allow_cross_module, bit_filter, unknowns)
        if (yield from self._drivers_packed_phase(
                signal_id, has_driver_edge, drivers, seen_ids, current_depth,
                max_depth, allow_cross_module, scope_prefix, bit_filter,
                unknowns)):
            return
        yield from self._drivers_predecessor_phase(
            signal_id, bit_filter, drivers, seen_ids, current_depth,
            max_depth, allow_cross_module, unknowns)
        if bit_filter is not None and has_driver_edge:
            yield from self._trace_parent_bit_drivers(
                signal_id, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, unknowns)

    # ------------------------------------------------------------------
    # 6 类规则的具体实现
    # ------------------------------------------------------------------

    @staticmethod
    def _driver_req(signal_id, drivers, seen_ids, current_depth, max_depth,
                    allow_cross_module, scope_prefix=None, bit_filter=None,
                    unknowns=None):
        return (signal_id, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, scope_prefix, bit_filter, unknowns)

    @staticmethod
    def _loads_req(signal_id, loads, seen_ids, current_depth, max_depth,
                   allowed_kinds, allow_cross_module, scope_prefix=None,
                   bit_index=None, unknowns=None, bit_context=True):
        return (signal_id, loads, seen_ids, current_depth, max_depth,
                allowed_kinds, allow_cross_module, scope_prefix, bit_index,
                unknowns, bit_context)

    @staticmethod
    def _run_value_gen(root_gen):
        """Drive nested generators that yield child generators (return values)."""
        stack = [root_gen]
        value = None
        while stack:
            try:
                req = stack[-1].send(value)
            except StopIteration as exc:
                stack.pop()
                value = exc.value
                continue
            value = None
            stack.append(req)
        return value

    def _has_incoming_driver(self, signal_id: str) -> bool:
        """DRIVER edges; an unknown placeholder is superseded by bit children."""
        for src in self.graph.predecessors(signal_id):
            if not any(edge.kind == EdgeKind.DRIVER
                       for edge in self.graph.get_edges(src, signal_id)):
                continue
            if (self._has_bit_child_nodes(signal_id)
                    and classify_node(self.graph, src).unknown is not None):
                continue
            return True
        return False

    def _has_bit_child_nodes(self, signal_id: str) -> bool:
        for nid in self.graph.nodes():
            node = self.graph.get_node(nid)
            if node is not None and getattr(node, "parent", None) == signal_id                     and getattr(node, "parent_bit_start", None) is not None:
                return True
        return False

    def _expand_bit_children(self, signal_id: str, drivers: list[TraceNode], seen_ids: set,
                             current_depth: int, max_depth: int | None,
                             allow_cross_module: bool, unknowns: list | None = None):
        """No driver on a packed bus -> aggregate drivers of its bit nodes."""
        for nid in list(self.graph.nodes()):
            node = self.graph.get_node(nid)
            if node is None or nid == signal_id or nid in seen_ids:
                continue
            if not self._is_bit_child_node(node, signal_id, nid):
                continue
            yield self._driver_req(
                nid, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module, None, None, unknowns)

    @staticmethod
    def _is_bit_child_node(node, signal_id: str, nid: str) -> bool:
        parent = getattr(node, "parent", None)
        if parent != signal_id:
            return False
        return node.bit_range is not None or node.parent_bit_start is not None

    def _expand_incoming_bit_select(self, signal_id, drivers, seen_ids,
                                    current_depth, max_depth, allow_cross_module,
                                    bit_filter=None, unknowns: list | None = None):
        """无 DRIVER 时，先追"位 → 本节点"的 BIT_SELECT 子节点（如 modport 实例）。"""
        for src in self.graph.predecessors(signal_id):
            dst = signal_id
            edge = self.graph.get_edge(src, dst)
            if not (edge and edge.kind == EdgeKind.BIT_SELECT and src not in seen_ids):
                continue
            if bit_filter is not None and not self._bit_in_range(src, bit_filter):
                continue
            child_bit = bit_filter
            if bit_filter is not None:
                child_bit = self._rel_bit(src, bit_filter)  # 切片内相对位
                if child_bit is None:
                    continue
            yield self._driver_req(
                src, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, None, child_bit, unknowns)

    def _has_real_incoming(self, node_id: str) -> bool:
        """True when node has a non-structural DRIVER/CONNECTION incoming edge."""
        for src in self.graph.predecessors(node_id):
            for edge in self.graph.get_edges(src, node_id):
                if edge.kind in (EdgeKind.DRIVER, EdgeKind.CONNECTION):
                    return True
        return False

    def _has_bit_select_edge(self, src: str, dst: str) -> bool:
        edge = self.graph.get_edge(src, dst)
        return edge is not None and edge.kind == EdgeKind.BIT_SELECT

    def _declared_parent_bus(self, parent: str) -> str | None:
        if parent not in self.graph.nodes():
            return None
        pnode = self.graph.get_node(parent)
        liftable = {"SIGNAL", "PORT_OUT", "PORT_IN", "REG"}
        if pnode is None or pnode.kind.name not in liftable:
            return None
        return parent

    def _parent_bus_target(self, signal_id: str) -> str | None:
        """Resolve the semantic parent bus for a leaf/bit node lift (metadata only)."""
        node = self.graph.get_node(signal_id)
        parent = getattr(node, "parent", None) if node is not None else None
        if parent and parent != signal_id:
            return self._declared_parent_bus(parent)
        return None

    def _packed_parent_participates(self, member_id: str, parent: str):
        """True/False/None: proven participation / nonparticipation / unknown."""
        member = self.graph.get_node(member_id)
        if member is None or not (member.extra or {}).get("packed_member"):
            return True
        results = []
        for candidate in direct_driver_candidates(self.graph, parent):
            results.append(packed_member_source_participates(
                self.graph, candidate.edge, member))
        if not results:
            return None
        if any(result is True for result in results):
            return True
        if any(result is None for result in results):
            return None
        return False

    def _maybe_lift_to_parent_bus(self, signal_id, has_driver_edge, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module,
                                  bit_filter=None, unknowns=None):
        """位级查询提升：叶子位（无任何真实来源）沿声明的父总线提升。"""
        if has_driver_edge or ":" in signal_id:
            return
        if self._has_incoming_connection(signal_id):
            return
        node = self.graph.get_node(signal_id)
        packed_member = (node is not None
                         and bool((node.extra or {}).get("packed_member")))
        if packed_member:
            parent = getattr(node, "parent", None)
            if (not parent or not self._has_any_incoming(parent)
                    or not self._has_bit_select_edge(signal_id, parent)):
                return
            if bit_filter is not None and not drivers:
                step = self._packed_parent_step(signal_id, bit_filter)
                if step is not None:
                    parent_id, parent_bit = step
                    if parent_id not in seen_ids:
                        yield self._driver_req(
                            parent_id, drivers, seen_ids, current_depth + 1,
                            max_depth, allow_cross_module, None, parent_bit,
                            unknowns)
                    return
        own_bit = self._bit_index_of(signal_id)
        if drivers and own_bit is None and not packed_member:
            return
        parent = self._parent_bus_target(signal_id)
        if parent is None or parent in seen_ids:
            return
        if packed_member:
            participates = self._packed_parent_participates(signal_id, parent)
            if participates is False:
                return
            if participates is None:
                _record_unknown(unknowns, "packed_member_unknown_mapping", [parent])
                return
        if drivers and not self._has_any_incoming(parent):
            return
        yield self._driver_req(
            parent, drivers, seen_ids, current_depth + 1, max_depth,
            allow_cross_module, None, own_bit, unknowns)

    def _packed_parent_step(self, node_id: str, bit: int):
        """packed 成员位 -> 父聚合位的一步换算（metadata only）。"""
        node = self.graph.get_node(node_id)
        if node is None:
            return None
        parent = getattr(node, "parent", None)
        if not parent or parent not in self.graph.nodes():
            return None
        parent_node = self.graph.get_node(parent)
        if (node.extra or {}).get("packed_member"):
            if node.parent_bit_start is None or node.parent_bit_end is None:
                return None
            lo = min(node.parent_bit_start, node.parent_bit_end)
            return parent, lo + bit
        if (node_width(node) == 1
                and parent_node is not None
                and (parent_node.extra or {}).get("packed_member")
                and self._bit_index_of(node_id) is not None):
            return parent, self._bit_index_of(node_id)
        return None

    def _packed_top_bit(self, node_id: str, bit: int):
        """沿 packed 成员链换到顶层聚合位；非成员返回 None。"""
        cur, pos = node_id, bit
        seen = set()
        moved = False
        while cur not in seen:
            seen.add(cur)
            step = self._packed_parent_step(cur, pos)
            if step is None:
                break
            cur, pos = step
            moved = True
        return (cur, pos) if moved else None

    def _rel_bit(self, node_id: str, bit: int) -> int | None:
        """Metadata-only relative bit offset within a node."""
        return semantic_rel_bit(self.graph, node_id, bit)

    def _parent_driver_sources(self, node_id: str):
        node = self.graph.get_node(node_id)
        parent = getattr(node, "parent", None) if node is not None else None
        if not parent or parent == node_id or parent not in self.graph.nodes():
            return []
        out = []
        for src in self.graph.predecessors(parent):
            if src in (node_id, parent):
                continue
            edge = self.graph.get_edge(src, parent)
            if edge is not None and edge.kind == EdgeKind.DRIVER:
                out.append((src, edge))
        return out

    def _parent_driver_loads(self, node_id: str):
        node = self.graph.get_node(node_id)
        parent = getattr(node, "parent", None) if node is not None else None
        if not parent or parent == node_id or parent not in self.graph.nodes():
            return []
        out = []
        for succ in self.graph.successors(parent):
            if succ in (node_id, parent):
                continue
            edge = self.graph.get_edge(parent, succ)
            if edge is not None and edge.kind == EdgeKind.DRIVER and edge.source is not None:
                out.append((succ, edge))
        return out

    def _bit_index_of(self, node_id: str) -> int | None:
        """Semantic single-bit index from node metadata only (no id suffix)."""
        return semantic_bit_index(self.graph, node_id)

    def _bit_in_range(self, child_id: str, bit: int) -> bool:
        """Metadata-only slice/bit coverage; no prefix/suffix heuristic."""
        node = self.graph.get_node(child_id)
        if node is None:
            return False
        start = getattr(node, "parent_bit_start", None)
        end = getattr(node, "parent_bit_end", None)
        if start is None:
            return False
        if end is None:
            end = start
        lo, hi = sorted((int(start), int(end)))
        return lo <= bit <= hi

    def _bit_select_parent(self, node_id: str) -> str | None:
        """位节点 → BIT_SELECT 出边指向的父总线（不存在返回 None）。"""
        for nxt in self.graph.successors(node_id):
            if nxt == node_id:
                continue
            edge = self.graph.get_edge(node_id, nxt)
            if edge is not None and edge.kind == EdgeKind.BIT_SELECT:
                return nxt
        return None

    def _has_any_incoming(self, node_id: str) -> bool:
        """节点是否有任何 incoming 边（DRIVER / CONNECTION 等）。"""
        return any(True for _ in self.graph.predecessors(node_id))

    def _has_incoming_connection(self, signal_id: str) -> bool:
        for src in self.graph.predecessors(signal_id):
            edge = self.graph.get_edge(src, signal_id)
            if edge is not None and edge.kind == EdgeKind.CONNECTION:
                return True
        return False

    def _load_edge_maps_bit(self, edge) -> bool:
        if edge is None:
            return False
        if edge.source is not None:
            return True
        return (bool(getattr(edge, "expr_id", ""))
                and not self._plain_source_edge(edge))

    def _edge_maps_scalar_ir(self, edge, signal_id) -> bool:
        """Scalar whole 1-bit target carrying a non-plain accepted IR edge."""
        return (edge is not None
                and bool(getattr(edge, "expr_id", ""))
                and not self._plain_source_edge(edge)
                and self._edge_expression_ir(edge) is not None
                and is_scalar_whole_bit(self.graph, signal_id))

    def _edge_projection_bit(self, edge, signal_id):
        bit = self._bit_index_of(signal_id)
        if bit is not None:
            return bit
        if self._edge_maps_scalar_ir(edge, signal_id):
            return 0
        return None

    def _resolve_id_node(self, sid):
        node = self.graph.get_node(sid)
        if node is None and is_constant_id(sid):
            node = constant_node(self.graph, sid)
        return node

    def _direct_source_plan(self, src, edge, signal_id, bit_filter):
        """Source plan for one direct DRIVER edge: exact | none | unknown."""
        if bit_filter is None:
            if not self._edge_maps_scalar_ir(edge, signal_id):
                return "exact", [src], None
            bit_filter = 0
        src_node = self.graph.get_node(src)
        # An expression edge must be mapped per destination bit even when its
        # declared source is bit-like; only a direct (non-IR) edge may use the
        # exact-bit fast path. [P218-B1-P0]
        if (_exact_bit_source(src_node)
                and (self._plain_source_edge(edge)
                     or src_node.kind == NodeKind.CONST)):
            return "exact", [src], None
        if src_node is not None:
            src_layout = classify_node(self.graph, src_node)
            if src_layout.unknown is not None:
                return "unknown", [], src_layout.unknown.kind
        mapped, kind = self._expr_source_bits_outcome(edge, signal_id, bit_filter)
        if mapped is None and is_scalar_whole_bit(self.graph, signal_id):
            return "exact", [src], None
        return self._plan_from_mapped(mapped, kind)

    def _plan_from_mapped(self, mapped, kind):
        if mapped is None:
            return "unknown", [], kind or "legacy_expression_mapping"
        if not mapped:
            return "none", [], None
        ids = [sid for sid in mapped if self._resolve_id_node(sid) is not None]
        if len(ids) != len(mapped):
            return "unknown", ids, "legacy_expression_mapping"
        return "mapped", ids, None

    @staticmethod
    def _append_unknown_marker(node, sid, drivers, seen_ids, kind) -> None:
        if kind in MARKER_DRIVER_KINDS and node is not None and sid not in seen_ids:
            drivers.append(node)
            seen_ids.add(sid)

    def _trace_unknown_plan(self, src, kind, drivers, seen_ids, unknowns):
        dep = [src] if src in self.graph.nodes() else []
        _record_unknown(unknowns, kind, dep)
        self._append_unknown_marker(
            self.graph.get_node(src), src, drivers, seen_ids, kind)

    def _trace_mapped_driver_ids(self, ids, drivers, seen_ids, current_depth,
                                 max_depth, allow_cross_module, unknowns):
        for sid in ids:
            if sid in seen_ids:
                continue
            node = self._resolve_id_node(sid)
            if node is None:
                continue
            sid_layout = classify_node(self.graph, node)
            if sid_layout.unknown is not None:
                _record_unknown(unknowns, sid_layout.unknown.kind, [sid])
                self._append_unknown_marker(
                    node, sid, drivers, seen_ids, sid_layout.unknown.kind)
                continue
            drivers.append(node)
            seen_ids.add(sid)
            yield self._driver_req(
                sid, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module, None, self._bit_index_of(sid), unknowns)

    def _trace_direct_driver_edge(self, src, edge, signal_id, bit_filter,
                                  drivers, seen_ids, current_depth, max_depth,
                                  allow_cross_module, unknowns=None):
        if edge_condition_truth(edge) is False:
            return
        contract = driver_contract_unknown(edge)
        if contract is not None:
            if unknowns is not None:
                unknowns.append(contract)
            return
        plan, ids, kind = self._direct_source_plan(
            src, edge, signal_id, bit_filter)
        if plan == "none":
            return
        if plan == "unknown":
            self._trace_unknown_plan(
                src, kind or "legacy_expression_mapping", drivers, seen_ids,
                unknowns)
            return
        yield from self._trace_mapped_driver_ids(
            ids, drivers, seen_ids, current_depth, max_depth,
            allow_cross_module, unknowns)

    def _has_direct_typed_literal_driver(self, signal_id) -> bool:
        """[P218 Q06] A direct typed literal edge wins over parent concat.

        Packed 1-bit members can carry an exact ``LiteralRef``/``RepeatRef``
        DRIVER edge while the parent aggregate only has a coarse concat.  The
        direct typed edge is authoritative; the parent mapping must not add a
        false unsupported_expression_mapping unknown on top of it.
        """
        from ..graph.endpoints import LiteralRef, RepeatRef
        for src in self.graph.predecessors(signal_id):
            for edge in self.graph.get_edges(src, signal_id):
                if (edge.kind == EdgeKind.DRIVER
                        and isinstance(getattr(edge, "src_end", None),
                                       (LiteralRef, RepeatRef))):
                    return True
        return False

    def _probe_depth_boundary_unknowns(self, signal_id, bit_filter,
                                       unknowns=None) -> None:
        """P222 A06b: record the unsupported-projection unknown at a depth gate.

        Mirrors the suppression and mapping of the normal per-bit path
        (``_trace_parent_bit_drivers`` / direct driver plan) without appending
        drivers or extending depth.  Only an edge that carries an expression IR
        can be unsupported here; IR-less direct copies keep their exact answer.
        """
        if unknowns is None:
            return
        node = self.graph.get_node(signal_id)
        if node is None:
            return
        bit = bit_filter if bit_filter is not None else self._bit_index_of(signal_id)
        if bit is None:
            return
        parent = getattr(node, "parent", None)
        for candidate in bit_driver_candidates(self.graph, signal_id, bit):
            outcome = self._depth_boundary_outcome(
                candidate, signal_id, bit, parent)
            if outcome is None:
                continue
            psrc, mapped, kind = outcome
            if mapped is None:
                self._record_depth_boundary_unknown(unknowns, psrc, kind)

    def _depth_boundary_outcome(self, candidate, signal_id, bit, parent):
        """Map one bit-driver candidate at the depth gate; None means skip."""
        psrc, pedge = candidate.src, candidate.edge
        if candidate.owner == "bit":
            if not getattr(pedge, "expr_id", ""):
                return None
            mapped, kind = self._expr_source_bits_outcome(
                pedge, signal_id, bit)
            return (psrc, mapped, kind)
        if candidate.owner != "parent":
            return None
        if has_typed_child_from(self.graph, signal_id, pedge, parent=parent):
            return None
        if direct_edge_superseded(self.graph, signal_id, pedge):
            return None
        mapped, kind = self._expr_source_bits_outcome(pedge, pedge.dst, bit)
        return (psrc, mapped, kind)

    def _record_depth_boundary_unknown(self, unknowns, psrc, kind) -> None:
        dep = [psrc] if psrc in self.graph.nodes() else []
        _record_unknown(
            unknowns, kind or "legacy_expression_mapping", dep)

    def _trace_parent_bit_drivers(self, signal_id, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module,
                                  unknowns=None):
        node = self.graph.get_node(signal_id)
        packed_member = bool((getattr(node, "extra", None) or {}).get(
            "packed_member"))
        if (drivers and packed_member
                and self._has_direct_typed_literal_driver(signal_id)):
            return
        bit = self._bit_index_of(signal_id)
        if bit is None:
            return
        parent = getattr(self.graph.get_node(signal_id), "parent", None)
        for candidate in bit_driver_candidates(self.graph, signal_id, bit):
            if candidate.owner == "bit":
                continue
            psrc, pedge = candidate.src, candidate.edge
            if edge_condition_truth(pedge) is False:
                continue
            if candidate.owner == "slice":
                yield from self._append_source(
                    psrc, drivers, seen_ids, current_depth, max_depth,
                    allow_cross_module, unknowns)
                continue
            if has_typed_child_from(
                    self.graph, signal_id, pedge,
                    parent=parent):
                continue
            mapped, kind = self._expr_source_bits_outcome(pedge, pedge.dst, bit)
            if mapped is None:
                dep = [psrc] if psrc in self.graph.nodes() else []
                _record_unknown(unknowns, kind or "legacy_expression_mapping", dep)
                continue
            if not mapped:
                continue
            missing = False
            for sid in mapped:
                if sid in seen_ids:
                    continue
                node = self._resolve_id_node(sid)
                if node is None:
                    missing = True
                    continue
                drivers.append(node)
                seen_ids.add(sid)
                yield self._driver_req(
                    sid, drivers, seen_ids, current_depth + 1, max_depth,
                    allow_cross_module, None, self._bit_index_of(sid), unknowns)
            if missing:
                dep = [psrc] if psrc in self.graph.nodes() else []
                _record_unknown(unknowns, "legacy_expression_mapping", dep)

    def _handle_self_loop(self, src, drivers):
        """自环分两类：internal 标记 = 实例端口占位（跳过）；其他 = 真自依赖（保留）。"""
        loop_edges = self.graph.get_edges(src, src)
        if any(getattr(e, "assign_type", "") == "internal" and e.kind == EdgeKind.DRIVER
               for e in loop_edges):
            return
        node = self.graph.get_node(src)
        if node:
            drivers.append(node)

    @staticmethod
    def _is_control_edge(kind) -> bool:
        """控制类边不是数据驱动源（时钟/复位/三目分支/case）。"""
        return kind in CONTROL_EDGE_KINDS

    def _pick_driver_edge(self, src, dst):
        """同一 (src,dst) 有多条边时优先取 DRIVER（wrapper_passthrough 与 CONNECTION 并存）。"""
        edge = self.graph.get_edge(src, dst)
        if edge is not None and edge.kind != EdgeKind.DRIVER:
            driver_edge = next((e for e in self.graph.get_edges(src, dst)
                                if e.kind == EdgeKind.DRIVER), None)
            if driver_edge is not None:
                return driver_edge
        return edge

    def _absorb_unknown_source(self, node, unknowns=None) -> bool:
        """UNKNOWN-layout connection source absorbs the outcome (no exact list)."""
        if node is None:
            return True
        layout = classify_node(self.graph, node)
        if layout.unknown is None:
            return False
        if unknowns is not None:
            unknowns.append(layout.unknown)
        return True

    def _append_source(self, src, drivers, seen_ids, current_depth, max_depth,
                       allow_cross_module, unknowns=None):
        """DRIVER 边的源：字面量是叶子（只追加），其他追加后继续向上追溯。"""
        node = self.graph.get_node(src)
        if node is not None:
            layout = classify_node(self.graph, node)
            if layout.unknown is not None:
                _record_unknown(unknowns, layout.unknown.kind,
                                layout.unknown.dependencies)
                return
        if node is not None and node.kind == NodeKind.CONST:
            if node.id not in seen_ids:
                drivers.append(node)
                seen_ids.add(node.id)
            return
        if node is not None and node.id not in seen_ids:
            drivers.append(node)
        yield from self._recurse_if_unseen(
            src, drivers, seen_ids, current_depth + 1, max_depth,
            allow_cross_module, unknowns)

    def _recurse_if_unseen(self, src, drivers, seen_ids, next_depth, max_depth,
                           allow_cross_module, unknowns=None):
        if src in self.graph.nodes() and src not in seen_ids:
            yield self._driver_req(
                src, drivers, seen_ids, next_depth, max_depth,
                allow_cross_module, None, None, unknowns)

    def _parent_has_bus_driver(self, parent: str) -> bool:
        for ps in self.graph.predecessors(parent):
            for pe in self.graph.get_edges(ps, parent):
                if (pe.kind == EdgeKind.DRIVER
                        and getattr(pe, "precision", None) is not None
                        and pe.precision is not Precision.BIT):
                    return True
        return False

    def _wrapper_port_bit_source(self, node, parent) -> bool:
        if node is None or not parent:
            return False
        if getattr(node, "parent_bit_start", None) is None:
            return False
        parent_node = self.graph.get_node(parent)
        if parent_node is None or not getattr(parent_node, "is_port", False):
            return False
        return self._port_has_wrapper_passthrough(parent)

    def _is_coarse_port_bit_source(self, node, parent, dst_id) -> bool:
        if node is None or not parent or not self._port_bit(node, parent):
            return False
        if not self._parent_has_bus_driver(parent):
            return False
        if self._port_has_wrapper_passthrough(parent):
            return False
        if self._has_typed_connection(node.id, dst_id):
            return False
        if self._is_scalar_bus(parent):
            return True
        dst_bit = self._port_bit_dst(dst_id)
        src_bit = getattr(node, "parent_bit_start", None)
        return src_bit is not None and dst_bit is not None and src_bit == dst_bit

    def _has_typed_connection(self, src: str, dst: str | None) -> bool:
        """A typed CONNECTION record is an exact bit edge, never a coarse bus."""
        if not dst:
            return False
        for edge in self.graph.get_edges(src, dst):
            if edge.kind != EdgeKind.CONNECTION:
                continue
            if (edge.extra or {}).get("connection_record_id"):
                return True
            if getattr(edge, "precision", None) is Precision.BIT:
                return True
        return False

    def _port_has_wrapper_passthrough(self, parent: str) -> bool:
        for src in self.graph.predecessors(parent):
            for edge in self.graph.get_edges(src, parent):
                if (edge.kind == EdgeKind.DRIVER
                        and edge.assign_type == "wrapper_passthrough"):
                    return True
        return False

    def _is_scalar_bus(self, node_id: str) -> bool:
        node = self.graph.get_node(node_id)
        width = getattr(node, "width", None) if node is not None else None
        return (isinstance(width, (tuple, list)) and len(width) >= 2
                and int(width[0]) == int(width[1]))

    def _port_bit(self, node, parent: str) -> bool:
        parent_node = self.graph.get_node(parent)
        return (getattr(node, "parent_bit_start", None) is not None
                and parent_node is not None
                and getattr(parent_node, "is_port", False))

    def _port_bit_dst(self, dst_id):
        dst_node = self.graph.get_node(dst_id) if dst_id else None
        dst_parent = getattr(dst_node, "parent", None) if dst_node is not None else None
        if not dst_parent:
            return None
        pnode = self.graph.get_node(dst_parent)
        return getattr(dst_node, "parent_bit_start", None) if (
            pnode is not None and getattr(pnode, "is_port", False)) else None

    def _is_port_out_source(self, node, src: str) -> bool:
        return bool((node.extra or {}).get("connection_record_id")
                    or self._port_has_wrapper_passthrough(src))

    def _dispatch_connection_source(self, node, kind, args):
        src, drivers, seen_ids, _cur, _max, _cross, unknowns = args
        if kind == "CONST" or (node is not None and node.kind == NodeKind.CONST):
            # P215.4e: a canonical literal source is an exact leaf fact.
            if node.id not in seen_ids:
                drivers.append(node)
                seen_ids.add(node.id)
            return
        if kind == "PORT_OUT" and self._is_port_out_source(node, src):
            yield from self._handle_port_out_source(*args)
        elif kind == "PORT_IN":
            self._handle_port_in_source(*args)
        elif kind == "SIGNAL":
            yield from self._handle_wire_source(*args)
        else:
            yield from self._recurse_if_unseen(
                src, drivers, seen_ids, args[3] + 1, args[4], args[5], unknowns)

    def _handle_connection_source(self, src, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module,
                                  unknowns=None, dst_id=None):
        """CONNECTION 边的源节点分流：实例输出端口 / 外部输入 / 中间线网 / 其他。"""
        node = self.graph.get_node(src)
        kind = node.kind.name if node is not None else None
        args = (src, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, unknowns)
        parent = getattr(node, "parent", None) if node is not None else None
        parent_node = self.graph.get_node(parent) if parent else None
        if self._wrapper_port_bit_source(node, parent):
            if parent not in seen_ids:
                drivers.append(parent_node)
                seen_ids.add(parent)
            yield self._driver_req(
                parent, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module, None, None, unknowns)
            return
        if self._is_coarse_port_bit_source(node, parent, dst_id):
            # P215.1 pure-bus port connection stays coarse: the declared port
            # bus is the canonical source; do not descend through its typed
            # bit children.
            parent_node = self.graph.get_node(parent)
            if parent not in seen_ids and parent_node is not None:
                drivers.append(parent_node)
                seen_ids.add(parent)
            return
        yield from self._dispatch_connection_source(node, kind, args)

    def _handle_port_out_source(self, src, drivers, seen_ids,
                                current_depth, max_depth, allow_cross_module,
                                unknowns=None):
        node = self.graph.get_node(src)
        if self._absorb_unknown_source(node, unknowns):
            return
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)
        inst_path, port_name = src.rsplit(".", 1)
        mate = {"q": "d", "d": "q"}.get(port_name)
        if mate:
            mate_id = f"{inst_path}.{mate}"
            if mate_id in self.graph.nodes() and mate_id not in seen_ids:
                yield self._driver_req(
                    mate_id, drivers, seen_ids, current_depth + 1, max_depth,
                    allow_cross_module, None, None, unknowns)
        if self._has_internal_driver(src):
            for ps in self._wrapper_passthrough_sources(src):
                yield from self._append_source(
                    ps, drivers, seen_ids, current_depth + 1, max_depth,
                    allow_cross_module, unknowns)
        else:
            for sib in self._sibling_ports(inst_path, port_name):
                yield from self._recurse_if_unseen(
                    sib, drivers, seen_ids, current_depth + 1, max_depth,
                    allow_cross_module, unknowns)

    def _handle_port_in_source(self, src, drivers, seen_ids,
                               current_depth, max_depth, allow_cross_module,
                               unknowns=None):
        node = self.graph.get_node(src)
        if self._absorb_unknown_source(node, unknowns):
            return
        if list(self.graph.predecessors(node.id)):
            return
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)

    def _handle_wire_source(self, src, drivers, seen_ids,
                            current_depth, max_depth, allow_cross_module,
                            unknowns=None):
        node = self.graph.get_node(src)
        if self._absorb_unknown_source(node, unknowns):
            return
        if (yield from self._follow_port_out(
                src, node, drivers, seen_ids, current_depth, max_depth,
                allow_cross_module, unknowns)):
            return
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)

    def _follow_port_out(self, src, node, drivers, seen_ids, current_depth,
                         max_depth, allow_cross_module, unknowns) -> bool:
        cut = -1
        for index, char in enumerate(src):
            if char == "[":
                cut = index
        bus_parent = src[:cut] if cut >= 0 else None
        bus_node = self.graph.get_node(bus_parent) if bus_parent else None
        if (bus_node is None or bus_node.kind != NodeKind.PORT_OUT
                or src not in self.graph.nodes()):
            return False
        _append_array_element(node, drivers, seen_ids)
        yield self._driver_req(
            src, drivers, seen_ids, current_depth + 1, max_depth,
            allow_cross_module, None, None, unknowns)
        return True

    def _has_internal_driver(self, src: str) -> bool:
        for p in self.graph.predecessors(src):
            for e in self.graph.get_edges(p, src):
                if e.kind == EdgeKind.DRIVER and e.assign_type != "internal":
                    return True
        return False

    def _wrapper_passthrough_sources(self, src: str) -> list[str]:
        out = []
        for ps in self.graph.predecessors(src):
            for pe in self.graph.get_edges(ps, src):
                if (pe.kind == EdgeKind.DRIVER and pe.assign_type == "wrapper_passthrough"
                        and ps in self.graph.nodes()):
                    out.append(ps)
                    break
        return out

    def _incoming_pairs(self, signal_id: str):
        for src in self.graph.predecessors(signal_id):
            yield src, signal_id

    def _outgoing_pairs(self, signal_id: str):
        for dst in self.graph.successors(signal_id):
            yield signal_id, dst

    def _is_dangling_bit_alias(self, signal_id: str, src: str, edge=None) -> bool:
        """A full-range BIT_SELECT alias with no predecessor is structural only."""
        if edge is not None and edge.kind != EdgeKind.BIT_SELECT:
            return False
        node = self.graph.get_node(src)
        if node is None or getattr(node, "parent", None) != signal_id:
            return False
        parent = self.graph.get_node(signal_id)
        if parent is None or not getattr(parent, "width", None):
            return False
        msb, lsb = parent.width
        full = {f"[{msb}:{lsb}]", f"[{lsb}:{msb}]"}
        if getattr(node, "bit_range", None) not in full:
            return False
        return not list(self.graph.predecessors(src))

    def _find_drivers(self, signal_id: str, allow_cross_module: bool = True,
                      scope_prefix: str | None = None,
                      unknowns: list | None = None) -> list[TraceNode]:
        """Depth-1 direct drivers (exact graph facts only; unknown absorbed)."""
        if signal_id not in self.graph.nodes():
            return []
        _kn = self.graph.get_node(signal_id)
        if _kn is not None and _kn.kind.name == "CLASS_PROPERTY":
            return []
        layout = classify_node(self.graph, signal_id)
        if layout.unknown is not None:
            _record_unknown(unknowns, layout.unknown.kind, layout.unknown.dependencies)
            if layout.unknown.kind not in MARKER_DRIVER_KINDS:
                return []

        drivers = []
        direct_by_src = {}
        for candidate in direct_driver_candidates(self.graph, signal_id):
            direct_by_src.setdefault(candidate.src, []).append(candidate.edge)
        want_bit = self._bit_index_of(signal_id)
        for src, dst in self._incoming_pairs(signal_id):
            if dst != signal_id:
                continue
            _edges = self.graph.get_edges(src, dst)
            if not any(e.kind in DATA_EDGE_KINDS for e in _edges):
                continue
            _direct = direct_by_src.get(src)
            _edge = (_direct[0] if _direct else
                     next((e for e in _edges if e.kind == EdgeKind.DRIVER),
                          _edges[0]))
            if self._is_dangling_bit_alias(signal_id, src, _edge):
                continue
            if src == dst:
                _loop_edges = self.graph.get_edges(src, dst)
                if any(getattr(e, "assign_type", "") == "internal"
                       and e.kind == EdgeKind.DRIVER for e in _loop_edges):
                    continue
            if _edge is not None and _edge.kind == EdgeKind.DRIVER:
                for driver_edge in (_direct if _direct else [_edge]):
                    if edge_condition_truth(driver_edge) is False:
                        continue
                    if direct_edge_superseded(self.graph, signal_id, driver_edge):
                        continue
                    contract = driver_contract_unknown(driver_edge)
                    if contract is not None:
                        _record_unknown(unknowns, contract.kind,
                                        contract.dependencies)
                        continue
                    eff_bit = want_bit
                    if eff_bit is None:
                        eff_bit = self._edge_projection_bit(
                            driver_edge, signal_id)
                    plan, ids, kind = self._direct_source_plan(
                        src, driver_edge, signal_id, eff_bit)
                    if plan == "none":
                        continue
                    if plan == "unknown":
                        dep = [src] if src in self.graph.nodes() else []
                        _record_unknown(unknowns, kind, dep)
                        continue
                    for sid in ids:
                        node = self._resolve_id_node(sid)
                        if (node is not None and node.id not in {d.id for d in drivers}
                                and self._in_scope(node.id, scope_prefix)):
                            drivers.append(node)
                continue
            node = self.graph.get_node(src)
            if self._absorb_unknown_source(node, unknowns):
                continue
            if node and self._in_scope(node.id, scope_prefix):
                drivers.append(node)

        if want_bit is not None:
            for candidate in bit_driver_candidates(self.graph, signal_id, want_bit):
                if candidate.owner == "bit":
                    continue
                psrc, pedge = candidate.src, candidate.edge
                if edge_condition_truth(pedge) is False:
                    continue
                if candidate.owner == "slice":
                    node = self.graph.get_node(psrc)
                    if node is not None:
                        layout = classify_node(self.graph, node)
                        if layout.unknown is not None:
                            _record_unknown(unknowns, layout.unknown.kind,
                                            layout.unknown.dependencies)
                            continue
                        if (node.id not in {d.id for d in drivers}
                                and self._in_scope(node.id, scope_prefix)):
                            drivers.append(node)
                    continue
                if has_typed_child_from(self.graph, signal_id, pedge,
                                        parent=getattr(_kn, "parent", None)):
                    continue
                mapped, kind = self._expr_source_bits_outcome(pedge, pedge.dst, want_bit)
                if mapped is None:
                    dep = [psrc] if psrc in self.graph.nodes() else []
                    _record_unknown(unknowns, kind or "legacy_expression_mapping", dep)
                    continue
                if not mapped:
                    continue
                existing = [self._resolve_id_node(m) for m in mapped]
                existing = [n for n in existing if n is not None]
                if not existing and mapped:
                    dep = [psrc] if psrc in self.graph.nodes() else []
                    _record_unknown(unknowns, "unsupported_expression_mapping", dep)
                for n in existing:
                    if n.id not in {d.id for d in drivers} and self._in_scope(n.id, scope_prefix):
                        drivers.append(n)
        if want_bit is None and is_scalar_whole_bit(self.graph, signal_id):
            for fact in bit_driver_facts(self.graph, signal_id):
                node = fact.node or self._resolve_id_node(fact.driver_id)
                if (node is not None and node.id not in {d.id for d in drivers}
                        and self._in_scope(node.id, scope_prefix)):
                    drivers.append(node)
        if not drivers and any(
                self._is_dangling_bit_alias(
                    signal_id, src, self.graph.get_edge(src, signal_id))
                for src in self.graph.predecessors(signal_id)):
            return self._collect_all_drivers(
                signal_id, max_depth=2, allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix, unknowns=unknowns)
        return drivers

    # [PR3 2026-06-15] Binary garbage filter — 跟 L1 一致, 防止 MIG 返回 binary
    # names 污染 trace 结果.
    _BINARY_PATTERNS = ('', '<id:binary>', '_anon_', '_bad_', '_bin_')

    def _is_binary_name(self, name: str | None) -> bool:
        """检查是否是 binary garbage name (pyslang pybind11 decode 随机失败产物)."""
        if not name:
            return True
        n = str(name).strip()
        return n in self._BINARY_PATTERNS

    @staticmethod
    def _scope_prefix_for(signal_id: str, allow_cross: bool) -> str | None:
        """限定查询的命名空间前缀 (允许跨模块时为 None)。"""
        if allow_cross or "." not in signal_id:
            return None
        return signal_id.rsplit(".", 1)[0]

    def _sibling_ports(self, inst_path: str, port_name: str) -> list[str]:
        """[iter_276] 同模块类型的**兄弟实例**同名端口 (wrapper 直通跨实例)。

        旧实现比较"模块定义 short name" (`port_to_module_type`), 属双命名空间产物;
        现在用 MIG 的 module_type 判定, 只看图里存在的节点。
        """
        mig = self.mig
        if mig is None:
            return []
        instances = getattr(mig, "instances", {}) or {}
        cur = instances.get(inst_path)
        if cur is None:
            return []
        module_type = getattr(cur, "module_type", None)
        if not module_type:
            return []
        out: list[str] = []
        for iid, inode in instances.items():
            if iid == inst_path or getattr(inode, "module_type", None) != module_type:
                continue
            cand = f"{iid}.{port_name}"
            if cand in self.graph.nodes():
                out.append(cand)
        return out

    @staticmethod
    def _in_scope(node_id: str, scope_prefix: str | None) -> bool:
        """[iter_271] 限定查询的作用域判定 (实例级图下的 "只看这个实例内部")。

        实例级图里跨模块是普通图边, 单靠 `allow_cross_module=False` 已经挡不住
        (那只关掉 MIG 虚拟跳)。这里按**命名空间前缀**过滤。
        """
        if not scope_prefix:
            return True
        return node_id == scope_prefix or node_id.startswith(scope_prefix + ".")

    def _dynamic_element_children(self, signal_id: str) -> list[str]:
        """Dynamic element nodes representing reads of an array base."""
        out = []
        for nid in self.graph.nodes():
            if not is_dynamic_index(nid):
                continue
            node = self.graph.get_node(nid)
            if node is not None and getattr(node, "parent", None) == signal_id:
                out.append(nid)
        return out

    def _static_slice_children(self, signal_id: str) -> list[str]:
        """P222 A03: direct static part-select slices of a bus.

        These are the bus's incoming ``BIT_SELECT`` predecessors with a static
        (non-dynamic, non-member/element) layout.  Maximality is not a filter:
        slices contained in or overlapping another slice still own consumers.
        """
        out: list[str] = []
        seen: set[str] = set()
        for src in self.graph.predecessors(signal_id):
            if src in seen or not self._is_static_slice_child(src, signal_id):
                continue
            seen.add(src)
            out.append(src)
        return out

    def _is_static_slice_child(self, src: str, signal_id: str) -> bool:
        """A direct BIT_SELECT predecessor with a static (non-member) layout."""
        if src == signal_id:
            return False
        edge = self.graph.get_edge(src, signal_id)
        if edge is None or edge.kind != EdgeKind.BIT_SELECT:
            return False
        node = self.graph.get_node(src)
        if node is None or getattr(node, "parent", None) != signal_id:
            return False
        if getattr(node, "parent_bit_start", None) is None:
            return False
        return not _is_member_or_dynamic(node, src)

    def _project_load_to_bus(self, node_id: str, queried_bus: str) -> str:
        """Project a bit/slice load up to its real bus parent (A03).

        Only a plain bit/slice child of a bus is promoted; member/element and
        dynamic ancestors keep their own granularity.  Never promotes to the
        queried bus itself.
        """
        node = self.graph.get_node(node_id)
        if node is None or _is_member_or_dynamic(node, node_id):
            return node_id
        parent = getattr(node, "parent", None)
        if not parent or parent == queried_bus:
            return node_id
        parent_node = self.graph.get_node(parent)
        if parent_node is None:
            return node_id
        if classify_node(self.graph, parent).precision == "bus":
            return parent
        return node_id

    def _structural_concat_child_covers(self, src: str, dst: str) -> bool:
        """A structural coarse concat edge is represented by its bit child."""
        for nid in self.graph.nodes():
            node = self.graph.get_node(nid)
            if node is None or getattr(node, "parent", None) != dst:
                continue
            for edge in self.graph.get_edges(src, nid):
                if (edge.kind == EdgeKind.DRIVER
                        and (edge.extra or {}).get("concat_materialized")):
                    return True
        return False

    def _is_concat_expression_edge(self, edge) -> bool:
        ir = self._edge_expression_ir(edge)
        if ir is None:
            return False
        return self._ir_root(ir).op == "Concat"

    def _find_loads(self, signal_id: str, allowed_kinds: set | None = None,
                    allow_cross_module: bool = True,
                    scope_prefix: str | None = None,
                    bit_index: int | None = None,
                    unknowns: list | None = None,
                    bit_context: bool = True) -> list[TraceNode]:
        return self._run_value_gen(self._find_loads_gen(
            signal_id, allowed_kinds=allowed_kinds,
            allow_cross_module=allow_cross_module,
            scope_prefix=scope_prefix, bit_index=bit_index,
            unknowns=unknowns, bit_context=bit_context))

    def _loads_target_ready(self, signal_id: str,
                            unknowns: list | None) -> bool:
        if signal_id not in self.graph.nodes():
            return False
        node = self.graph.get_node(signal_id)
        if node is not None and node.kind == NodeKind.CONST:
            return False
        layout = classify_node(self.graph, signal_id)
        if _load_unknown_blocks(layout):
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
            return False
        if layout.unknown is not None:
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
        return True

    def _resolve_load_bit_index(self, signal_id: str,
                                bit_index: int | None,
                                bit_context: bool) -> int | None:
        if bit_index is not None or not bit_context:
            return bit_index
        resolved = self._bit_index_of(signal_id)
        if resolved is not None:
            return resolved
        return target_bit_for_projection(self.graph, signal_id)

    def _find_loads_gen(self, signal_id: str, allowed_kinds: set | None = None,
                        allow_cross_module: bool = True,
                        scope_prefix: str | None = None,
                        bit_index: int | None = None,
                        unknowns: list | None = None,
                        bit_context: bool = True):
        if not self._loads_target_ready(signal_id, unknowns):
            return []
        bit_index = self._resolve_load_bit_index(
            signal_id, bit_index, bit_context)
        loads = []
        seen_ids = set()
        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)
        self._collect_direct_loads(
            signal_id, allowed_kinds, scope_prefix, bit_index, unknowns,
            loads, seen_ids)
        if bit_index is not None:
            self._collect_parent_driver_loads(
                signal_id, bit_index, scope_prefix, unknowns,
                loads, seen_ids)
        yield self._dynamic_child_loads_gen(
            signal_id, allowed_kinds, allow_cross_module, scope_prefix,
            unknowns, loads, seen_ids)
        if bit_index is None:
            yield self._static_child_loads_gen(
                signal_id, allowed_kinds, allow_cross_module, scope_prefix,
                unknowns, loads, seen_ids)
        return loads

    def _skip_conditional_edge(self, edge) -> bool:
        return (edge is not None and edge.kind == EdgeKind.DRIVER
                and edge_condition_truth(edge) is False)

    def _bit_mapped_driver_edge(self, edge, bit_index: int | None) -> bool:
        return (bit_index is not None and edge is not None
                and edge.kind == EdgeKind.DRIVER
                and self._load_edge_maps_bit(edge))

    def _append_unique_load(self, node_id: str, scope_prefix: str | None,
                            loads: list, seen_ids: set) -> None:
        node = self.graph.get_node(node_id)
        if (node is None or node.id in seen_ids
                or not self._in_scope(node.id, scope_prefix)):
            return
        loads.append(node)
        seen_ids.add(node.id)

    def _append_direct_load(self, signal_id: str, succ: str, edge,
                            scope_prefix: str | None,
                            loads: list, seen_ids: set) -> None:
        node = self.graph.get_node(succ)
        if (node and edge is not None and edge.source is None
                and self._structural_concat_child_covers(signal_id, succ)):
            return
        if (node and node.id not in seen_ids
                and self._in_scope(node.id, scope_prefix)):
            loads.append(node)
            seen_ids.add(node.id)

    def _collect_concat_mapped_load(self, succ: str, edge,
                                    bit_index: int,
                                    scope_prefix: str | None,
                                    loads: list, seen_ids: set) -> None:
        mapped, _kind = self._expr_dst_bits_outcome(edge, bit_index)
        if mapped and len(set(mapped)) > 1:
            self._append_unique_load(succ, scope_prefix, loads, seen_ids)

    def _collect_projected_bit_loads(self, succ: str, edge,
                                     bit_index: int,
                                     scope_prefix: str | None,
                                     unknowns: list | None,
                                     loads: list, seen_ids: set) -> None:
        mapped, kind = self._expr_dst_bits_outcome(edge, bit_index)
        if mapped is None:
            dep = [succ] if succ in self.graph.nodes() else []
            _record_unknown(unknowns,
                            kind or "legacy_expression_mapping", dep)
            return
        if not mapped:
            return
        missing = [m for m in mapped if self.graph.get_node(m) is None]
        if missing:
            dep = [succ] if succ in self.graph.nodes() else []
            _record_unknown(unknowns, "bit_node_missing", dep)
        for mapped_id in mapped:
            self._append_unique_load(
                mapped_id, scope_prefix, loads, seen_ids)

    def _collect_mapped_bit_load(self, succ: str, edge, bit_index: int,
                                 scope_prefix: str | None,
                                 unknowns: list | None,
                                 loads: list, seen_ids: set) -> None:
        if self._is_concat_expression_edge(edge):
            self._collect_concat_mapped_load(
                succ, edge, bit_index, scope_prefix, loads, seen_ids)
            return
        self._collect_projected_bit_loads(
            succ, edge, bit_index, scope_prefix, unknowns, loads, seen_ids)

    def _collect_direct_loads(self, signal_id: str, allowed_kinds: set,
                              scope_prefix: str | None,
                              bit_index: int | None,
                              unknowns: list | None,
                              loads: list, seen_ids: set) -> None:
        for succ in self.graph.successors(signal_id):
            if succ == signal_id:
                continue
            edge = self.graph.get_edge(signal_id, succ)
            if edge and edge.kind not in allowed_kinds:
                continue
            if self._skip_conditional_edge(edge):
                continue
            if self._bit_mapped_driver_edge(edge, bit_index):
                self._collect_mapped_bit_load(
                    succ, edge, bit_index, scope_prefix, unknowns,
                    loads, seen_ids)
                continue
            self._append_direct_load(
                signal_id, succ, edge, scope_prefix, loads, seen_ids)

    def _parent_load_bit(self, signal_id: str, bit_index: int) -> int:
        node = self.graph.get_node(signal_id)
        if (node is not None and (node.extra or {}).get("packed_member")
                and node.parent_bit_start is not None):
            return (min(node.parent_bit_start, node.parent_bit_end)
                    + bit_index)
        return bit_index

    def _append_parent_mapped_loads(self, pedge, mapped,
                                    scope_prefix: str | None,
                                    unknowns: list | None,
                                    loads: list, seen_ids: set) -> None:
        for did in mapped:
            if did in seen_ids:
                continue
            node = self.graph.get_node(did)
            if node is None:
                dep = [pedge.dst] if pedge.dst in self.graph.nodes() else []
                _record_unknown(unknowns, "bit_node_missing", dep)
                continue
            if self._in_scope(node.id, scope_prefix):
                loads.append(node)
                seen_ids.add(node.id)

    def _collect_parent_driver_loads(self, signal_id: str,
                                     bit_index: int,
                                     scope_prefix: str | None,
                                     unknowns: list | None,
                                     loads: list, seen_ids: set) -> None:
        for _succ, pedge in self._parent_driver_loads(signal_id):
            if edge_condition_truth(pedge) is False:
                continue
            if has_typed_child_for_load(self.graph, signal_id, pedge):
                continue
            rel = self._parent_load_bit(signal_id, bit_index)
            mapped, kind = self._expr_dst_bits_outcome(pedge, rel)
            if mapped is None:
                dep = [pedge.dst] if pedge.dst in self.graph.nodes() else []
                _record_unknown(unknowns,
                                kind or "legacy_expression_mapping", dep)
                continue
            if not mapped:
                continue
            self._append_parent_mapped_loads(
                pedge, mapped, scope_prefix, unknowns, loads, seen_ids)

    def _dynamic_child_loads_gen(self, signal_id: str, allowed_kinds: set,
                                 allow_cross_module: bool,
                                 scope_prefix: str | None,
                                 unknowns: list | None,
                                 loads: list, seen_ids: set):
        for child in self._dynamic_element_children(signal_id):
            sub = yield self._find_loads_gen(
                child, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix, bit_index=None,
                unknowns=unknowns)
            for node in sub:
                if node.id not in seen_ids:
                    loads.append(node)
                    seen_ids.add(node.id)

    def _static_child_loads_gen(self, signal_id: str, allowed_kinds: set,
                                allow_cross_module: bool,
                                scope_prefix: str | None,
                                unknowns: list | None,
                                loads: list, seen_ids: set):
        for child in self._static_slice_children(signal_id):
            sub = yield self._find_loads_gen(
                child, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix, bit_index=None,
                unknowns=unknowns, bit_context=False)
            for node in sub:
                projected = self._project_load_to_bus(node.id, signal_id)
                pnode = self.graph.get_node(projected)
                if (pnode is not None and pnode.id not in seen_ids
                        and self._in_scope(pnode.id, scope_prefix)):
                    loads.append(pnode)
                    seen_ids.add(pnode.id)

    def _collect_all_loads(self, signal_id: str, max_depth: int | None = None,
                           allowed_kinds: set | None = None,
                           allow_cross_module: bool = True,
                           scope_prefix: str | None = None,
                           bit_index: int | None = None,
                           unknowns: list | None = None,
                           bit_context: bool = True) -> list[TraceNode]:
        return self._run_value_gen(self._collect_all_loads_gen(
            signal_id, max_depth=max_depth, allowed_kinds=allowed_kinds,
            allow_cross_module=allow_cross_module,
            scope_prefix=scope_prefix, bit_index=bit_index,
            unknowns=unknowns, bit_context=bit_context))

    def _collect_all_loads_gen(self, signal_id: str,
                               max_depth: int | None = None,
                               allowed_kinds: set | None = None,
                               allow_cross_module: bool = True,
                               scope_prefix: str | None = None,
                               bit_index: int | None = None,
                               unknowns: list | None = None,
                               bit_context: bool = True):
        _node = self.graph.get_node(signal_id) if signal_id in self.graph.nodes() else None
        if _node is not None and _node.kind == NodeKind.CONST:
            return []
        layout = classify_node(self.graph, signal_id)
        if not self._record_load_layout(layout, unknowns):
            return []
        loads = []
        seen_ids = set()
        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)
        self._trace_loads_recursive(signal_id, loads, seen_ids, current_depth=0,
                                    max_depth=max_depth, allowed_kinds=allowed_kinds,
                                    allow_cross_module=allow_cross_module,
                                    scope_prefix=scope_prefix, bit_index=bit_index,
                                    unknowns=unknowns, bit_context=bit_context)
        self._trace_dynamic_element_loads(
            signal_id, loads, seen_ids, max_depth=max_depth,
            allowed_kinds=allowed_kinds, allow_cross_module=allow_cross_module,
            scope_prefix=scope_prefix, unknowns=unknowns)
        if bit_index is None:
            sub = yield self._collect_static_slice_loads_gen(
                signal_id, seen_ids, max_depth=max_depth,
                allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix, unknowns=unknowns)
            loads.extend(sub)
        return loads

    @staticmethod
    def _record_load_layout(layout, unknowns: list | None) -> bool:
        """Record layout unknowns; return False when the query must stop."""
        if _load_unknown_blocks(layout):
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
            return False
        if layout.unknown is not None:
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
        return True

    def _trace_dynamic_element_loads(
        self, signal_id: str, loads: list[TraceNode], seen_ids: set, *,
        max_depth: int | None, allowed_kinds: set | None,
        allow_cross_module: bool, scope_prefix: str | None,
        unknowns: list | None,
    ) -> None:
        """Recurse into dynamic element children of the queried signal."""
        for child in self._dynamic_element_children(signal_id):
            if child in seen_ids:
                continue
            self._trace_loads_recursive(child, loads, seen_ids, current_depth=0,
                                        max_depth=max_depth,
                                        allowed_kinds=allowed_kinds,
                                        allow_cross_module=allow_cross_module,
                                        scope_prefix=scope_prefix,
                                        bit_index=None, unknowns=unknowns)

    def _collect_static_slice_loads(
        self, signal_id: str, seen_ids: set, *,
        max_depth: int | None, allowed_kinds: set | None,
        allow_cross_module: bool, scope_prefix: str | None,
        unknowns: list | None,
    ) -> list[TraceNode]:
        return self._run_value_gen(self._collect_static_slice_loads_gen(
            signal_id, seen_ids, max_depth=max_depth,
            allowed_kinds=allowed_kinds,
            allow_cross_module=allow_cross_module,
            scope_prefix=scope_prefix, unknowns=unknowns))

    def _collect_static_slice_loads_gen(
        self, signal_id: str, seen_ids: set, *,
        max_depth: int | None, allowed_kinds: set | None,
        allow_cross_module: bool, scope_prefix: str | None,
        unknowns: list | None,
    ):
        """A03: iterate direct static BIT_SELECT slices with the remaining budget."""
        out: list[TraceNode] = []
        child_depth = None if max_depth is None else max_depth - 1
        for child in self._static_slice_children(signal_id):
            if not self._slice_child_allowed(child, seen_ids, child_depth):
                continue
            sub = yield self._collect_all_loads_gen(
                child, max_depth=child_depth, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix, bit_index=None,
                unknowns=unknowns, bit_context=False)
            for node in sub:
                pnode = self.graph.get_node(
                    self._project_load_to_bus(node.id, signal_id))
                if self._accept_projected_load(pnode, seen_ids, scope_prefix):
                    out.append(pnode)
                    seen_ids.add(pnode.id)
        return out

    @staticmethod
    def _slice_child_allowed(child: str, seen_ids: set,
                             child_depth: int | None) -> bool:
        return child not in seen_ids and (
            child_depth is None or child_depth >= 0)

    def _accept_projected_load(self, pnode, seen_ids: set,
                               scope_prefix: str | None) -> bool:
        return (pnode is not None and pnode.id not in seen_ids
                and self._in_scope(pnode.id, scope_prefix))

    def _trace_loads_recursive(
        self,
        signal_id: str,
        loads: list[TraceNode],
        seen_ids: set,
        current_depth: int = 0,
        max_depth: int | None = None,
        allowed_kinds: set | None = None,
        allow_cross_module: bool = True,
        scope_prefix: str | None = None,
        bit_index: int | None = None,
        unknowns: list | None = None,
        bit_context: bool = True,
    ):
        """Iterative trampoline over the generator loads node-frame engine."""
        stack = [self._loads_node_gen(
            signal_id, loads, seen_ids, current_depth, max_depth,
            allowed_kinds, allow_cross_module, scope_prefix, bit_index,
            unknowns, bit_context)]
        while stack:
            try:
                req = next(stack[-1])
            except StopIteration:
                stack.pop()
                continue
            stack.append(self._loads_node_gen(*req))

    def _loads_projection_bit(self, signal_id, bit_index, bit_context):
        if bit_index is not None or not bit_context:
            return bit_index
        bit_index = self._bit_index_of(signal_id)
        if bit_index is not None:
            return bit_index
        return target_bit_for_projection(self.graph, signal_id)

    def _loads_blocked(self, signal_id, seen_ids, current_depth, max_depth,
                       scope_prefix) -> bool:
        if max_depth is not None and current_depth >= max_depth:
            return True
        if signal_id in seen_ids:
            return True
        if scope_prefix and not self._in_scope(signal_id, scope_prefix):
            return True
        return signal_id not in self.graph.nodes()

    @staticmethod
    def _loads_record_layout(layout, unknowns) -> bool:
        if _load_unknown_blocks(layout):
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
            return False
        if layout.unknown is not None:
            _record_unknown(unknowns, layout.unknown.kind,
                            layout.unknown.dependencies)
        return True

    def _loads_enter(self, signal_id, seen_ids, current_depth, max_depth,
                     scope_prefix, bit_index, bit_context, unknowns):
        bit_index = self._loads_projection_bit(
            signal_id, bit_index, bit_context)
        if self._loads_blocked(signal_id, seen_ids, current_depth, max_depth,
                               scope_prefix):
            return False, bit_index
        layout = classify_node(self.graph, signal_id)
        if not self._loads_record_layout(layout, unknowns):
            return False, bit_index
        seen_ids.add(signal_id)
        return True, bit_index

    def _loads_skip_successor(self, signal_id, dst, edge, allowed_kinds,
                              scope_prefix) -> bool:
        if edge and edge.kind not in allowed_kinds:
            return True
        if not self._in_scope(dst, scope_prefix):
            return True
        if edge is not None and edge.kind == EdgeKind.DRIVER:
            return edge_condition_truth(edge) is False
        return False

    def _loads_concat_mapped_gen(self, dst, edge, bit_index, loads, seen_ids,
                                 current_depth, max_depth, allowed_kinds,
                                 allow_cross_module, scope_prefix, unknowns):
        mapped, _kind = self._expr_dst_bits_outcome(edge, bit_index)
        if mapped and len(set(mapped)) > 1:
            node = self.graph.get_node(dst)
            if node and node.id not in seen_ids:
                loads.append(node)
            if dst in self.graph.nodes():
                yield self._loads_req(
                    dst, loads, seen_ids, current_depth + 1, max_depth,
                    allowed_kinds, allow_cross_module, scope_prefix, None,
                    unknowns, True)

    def _loads_mapped_dest_gen(self, mapped, loads, seen_ids, current_depth,
                               max_depth, allowed_kinds, allow_cross_module,
                               scope_prefix, unknowns):
        for did in mapped:
            if did in seen_ids:
                continue
            dnode = self.graph.get_node(did)
            if dnode is None:
                continue
            loads.append(dnode)
            yield self._loads_req(
                did, loads, seen_ids, current_depth + 1, max_depth,
                allowed_kinds, allow_cross_module, scope_prefix,
                self._bit_index_of(did), unknowns, True)

    def _loads_bit_mapped_gen(self, dst, edge, bit_index, loads, seen_ids,
                              current_depth, max_depth, allowed_kinds,
                              allow_cross_module, scope_prefix, unknowns):
        if self._is_concat_expression_edge(edge):
            yield from self._loads_concat_mapped_gen(
                dst, edge, bit_index, loads, seen_ids, current_depth,
                max_depth, allowed_kinds, allow_cross_module, scope_prefix,
                unknowns)
            return
        mapped, kind = self._expr_dst_bits_outcome(edge, bit_index)
        if mapped is None:
            dep = [dst] if dst in self.graph.nodes() else []
            _record_unknown(unknowns, kind or "legacy_expression_mapping", dep)
            return
        if not mapped:
            return
        if any(self.graph.get_node(m) is None for m in mapped):
            dep = [dst] if dst in self.graph.nodes() else []
            _record_unknown(unknowns, "bit_node_missing", dep)
        yield from self._loads_mapped_dest_gen(
            mapped, loads, seen_ids, current_depth, max_depth, allowed_kinds,
            allow_cross_module, scope_prefix, unknowns)

    def _loads_coarse_gen(self, signal_id, dst, edge, loads, seen_ids,
                          current_depth, max_depth, allowed_kinds,
                          allow_cross_module, scope_prefix, unknowns):
        node = self.graph.get_node(dst)
        if (node and edge is not None and edge.source is None
                and self._structural_concat_child_covers(signal_id, dst)):
            return
        if node and node.id not in seen_ids:
            loads.append(node)
        if dst in self.graph.nodes():
            yield self._loads_req(
                dst, loads, seen_ids, current_depth + 1, max_depth,
                allowed_kinds, allow_cross_module, scope_prefix, None,
                unknowns, True)

    def _loads_successor_gen(self, signal_id, dst, loads, seen_ids,
                             current_depth, max_depth, allowed_kinds,
                             allow_cross_module, scope_prefix, bit_index,
                             unknowns):
        edge = self.graph.get_edge(signal_id, dst)
        if self._loads_skip_successor(
                signal_id, dst, edge, allowed_kinds, scope_prefix):
            return
        if (bit_index is not None and edge is not None
                and edge.kind == EdgeKind.DRIVER
                and self._load_edge_maps_bit(edge)):
            yield from self._loads_bit_mapped_gen(
                dst, edge, bit_index, loads, seen_ids, current_depth,
                max_depth, allowed_kinds, allow_cross_module, scope_prefix,
                unknowns)
            return
        yield from self._loads_coarse_gen(
            signal_id, dst, edge, loads, seen_ids, current_depth, max_depth,
            allowed_kinds, allow_cross_module, scope_prefix, unknowns)

    def _loads_successors_phase(self, signal_id, loads, seen_ids,
                                current_depth, max_depth, allowed_kinds,
                                allow_cross_module, scope_prefix, bit_index,
                                unknowns):
        for src, dst in self._outgoing_pairs(signal_id):
            if src != signal_id:
                continue
            yield from self._loads_successor_gen(
                signal_id, dst, loads, seen_ids, current_depth, max_depth,
                allowed_kinds, allow_cross_module, scope_prefix, bit_index,
                unknowns)

    def _loads_parent_rel(self, signal_id, bit_index):
        node = self.graph.get_node(signal_id)
        if (node is not None
                and (node.extra or {}).get("packed_member")
                and node.parent_bit_start is not None):
            return min(node.parent_bit_start, node.parent_bit_end) + bit_index
        return bit_index

    def _loads_parent_skip(self, signal_id, succ, pedge, scope_prefix) -> bool:
        if not self._in_scope(succ, scope_prefix):
            return True
        if edge_condition_truth(pedge) is False:
            return True
        return has_typed_child_for_load(self.graph, signal_id, pedge)

    def _loads_parent_driver_gen(self, signal_id, succ, pedge, bit_index,
                                 loads, seen_ids, current_depth, max_depth,
                                 allowed_kinds, allow_cross_module,
                                 scope_prefix, unknowns):
        if self._loads_parent_skip(signal_id, succ, pedge, scope_prefix):
            return
        rel = self._loads_parent_rel(signal_id, bit_index)
        mapped, kind = self._expr_dst_bits_outcome(pedge, rel)
        if mapped is None:
            dep = [succ] if succ in self.graph.nodes() else []
            _record_unknown(unknowns, kind or "legacy_expression_mapping", dep)
            return
        for did in mapped:
            if did in seen_ids:
                continue
            dnode = self.graph.get_node(did)
            if dnode is None:
                dep = [succ] if succ in self.graph.nodes() else []
                _record_unknown(unknowns, "bit_node_missing", dep)
                continue
            loads.append(dnode)
            yield self._loads_req(
                did, loads, seen_ids, current_depth + 1, max_depth,
                allowed_kinds, allow_cross_module, scope_prefix,
                self._bit_index_of(did), unknowns, True)

    def _loads_parent_drivers_phase(self, signal_id, bit_index, loads,
                                    seen_ids, current_depth, max_depth,
                                    allowed_kinds, allow_cross_module,
                                    scope_prefix, unknowns):
        for succ, pedge in self._parent_driver_loads(signal_id):
            yield from self._loads_parent_driver_gen(
                signal_id, succ, pedge, bit_index, loads, seen_ids,
                current_depth, max_depth, allowed_kinds, allow_cross_module,
                scope_prefix, unknowns)

    def _loads_node_gen(
        self,
        signal_id: str,
        loads: list[TraceNode],
        seen_ids: set,
        current_depth: int = 0,
        max_depth: int | None = None,
        allowed_kinds: set | None = None,
        allow_cross_module: bool = True,
        scope_prefix: str | None = None,
        bit_index: int | None = None,
        unknowns: list | None = None,
        bit_context: bool = True,
    ):
        entered, bit_index = self._loads_enter(
            signal_id, seen_ids, current_depth, max_depth, scope_prefix,
            bit_index, bit_context, unknowns)
        if not entered:
            return
        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)
        yield from self._loads_successors_phase(
            signal_id, loads, seen_ids, current_depth, max_depth,
            allowed_kinds, allow_cross_module, scope_prefix, bit_index,
            unknowns)
        if bit_index is not None:
            yield from self._loads_parent_drivers_phase(
                signal_id, bit_index, loads, seen_ids, current_depth,
                max_depth, allowed_kinds, allow_cross_module, scope_prefix,
                unknowns)

    def _append_control_drivers(self, signal_id, result,
                                include_clock: bool, include_reset: bool) -> None:
        wanted = set()
        if include_clock:
            wanted.add(EdgeKind.CLOCK)
        if include_reset:
            wanted.add(EdgeKind.RESET)
        if not wanted:
            return
        seen = {n.id for n in result}
        for src in self.graph.predecessors(signal_id):
            if src == signal_id or src in seen:
                continue
            for edge in self.graph.get_edges(src, signal_id):
                if edge.kind in wanted:
                    node = self.graph.get_node(src)
                    if node is not None:
                        result.append(node)
                        seen.add(src)
                    break

