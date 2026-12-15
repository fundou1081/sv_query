"""Driver/load traversal mixin for SignalTracer (P204.7.6)."""
from __future__ import annotations

import logging
import re

from ..graph.contracts import CONTROL_EDGE_KINDS, DATA_EDGE_KINDS
from ..graph.models import EdgeKind, NodeKind, TraceNode
from .bit_algebra import declared_width_pair, node_width
from .bit_drivers import (
    assignment_identity,
    bit_driver_candidates,
    direct_driver_candidates,
    direct_edge_superseded,
)
from .expr_bit_mapping import (
    ExprBitMapper,
    has_typed_child_from,
    packed_member_source_participates,
)

logger = logging.getLogger(__name__)


class SignalTraversal(ExprBitMapper):
    """Graph traversal internals; SignalTracer is the public facade."""

    def _collect_all_drivers(self, signal_id: str, max_depth: int | None = None,
                             allow_cross_module: bool = True,
                             scope_prefix: str | None = None) -> list[TraceNode]:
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
                                      allow_cross_module=allow_cross_module, scope_prefix=scope_prefix)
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
                return drivers
        ids = {d.id for d in drivers}
        origins = self._driver_origins(target_id) if target_id else {}
        return [d for d in drivers
                if not self._is_redundant_child(d, ids, origins)]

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
    ):
        """递归追溯驱动 —— **编排层**（规则实现见下方 `_rule_*` / `_handle_*`）。

        [iter_281 / PLAN P0.2] 原 343 行巨型函数按 6 类规则拆开：
          ① 节点缺失/位查询回退   → `_trace_missing_node`
          ② BIT_SELECT 位提升     → `_expand_incoming_bit_select` + `_maybe_lift_to_parent_bus`
          ③ 自环分类              → `_handle_self_loop`
          ④ 边类型过滤            → `_is_control_edge`
          ⑤ 连接边源分类          → `_handle_connection_source`
          ⑥ 驱动边追加/递归       → `_append_source` + `_recurse_if_unseen`

        行为与原实现逐项一致（由 `sim/tests/golden/graph_baseline` 与全量门禁证明）。
        """
        # ① depth / 命名空间 / 节点存在性（含位查询回退）
        if max_depth is not None and current_depth >= max_depth:
            return
        if scope_prefix and not self._in_scope(signal_id, scope_prefix):
            return
        if signal_id not in self.graph.nodes():
            self._trace_missing_node(signal_id, drivers, seen_ids,
                                     current_depth, max_depth, allow_cross_module)
            return

        seen_ids.add(signal_id)

        # [iter_294 / PLAN P6.1] 位节点自动带位上下文：表达式驱动按位映射
        # （`s[3]` 或回退到总线 s 且 bit_filter=3 时，s[i]←操作数位）
        _own_bit = self._bit_index_of(signal_id)
        if _own_bit is not None and bit_filter is None:
            bit_filter = _own_bit

        # 类型级 class 属性 = 结构宿主非数据端点（iter_154 C4-A / D3）
        _node = self.graph.get_node(signal_id)
        if _node is not None and _node.kind.name == "CLASS_PROPERTY":
            return

        # ② 位级：先看"位 → 本节点"的子节点，再看"本节点 → 父总线"的提升
        has_driver_edge = self._has_incoming_driver(signal_id)
        if not has_driver_edge:
            self._expand_incoming_bit_select(signal_id, drivers, seen_ids,
                                             current_depth, max_depth, allow_cross_module,
                                             bit_filter)
            if bit_filter is None and not drivers:
                self._expand_bit_children(signal_id, drivers, seen_ids,
                                          current_depth, max_depth,
                                          allow_cross_module)
        self._maybe_lift_to_parent_bus(signal_id, has_driver_edge, drivers, seen_ids,
                                       current_depth, max_depth, allow_cross_module,
                                       bit_filter)

        # [iter_300 / PLAN P12] packed 成员位：换到父聚合位后继续追（p.a[1] → p[5]）
        if (bit_filter is not None and not has_driver_edge
                and not self._has_incoming_connection(signal_id)):
            step = self._packed_parent_step(signal_id, bit_filter)
            if step is not None:
                parent_id, parent_bit = step
                if parent_id not in seen_ids:
                    self._trace_drivers_recursive(
                        parent_id, drivers, seen_ids, current_depth + 1, max_depth,
                        allow_cross_module, bit_filter=parent_bit)
                if drivers:
                    return

        # [iter_296 / PLAN P8.1] 字面量位（常量没有源边，需要按表达式补）
        if bit_filter is not None:
            for cid in self._literal_bits_at(signal_id, bit_filter):
                if cid in seen_ids:
                    continue
                cnode = self._node_any(cid)
                if cnode is not None:
                    drivers.append(cnode)
                    seen_ids.add(cid)

        # ③~⑥ 只遍历本信号的前驱（O(入度)，不是全图 O(E)）
        direct_by_src = {}
        for candidate in direct_driver_candidates(self.graph, signal_id):
            direct_by_src.setdefault(candidate.src, []).append(candidate.edge)
        for src in self.graph.predecessors(signal_id):
            dst = signal_id

            # ③ 自环（state = state）
            if src == signal_id:
                self._handle_self_loop(src, drivers)
                continue

            direct = direct_by_src.get(src)
            edge = direct[0] if direct else self._pick_driver_edge(src, dst)

            # [iter_290 / P5.1 F1] 位级回退时, 父总线的 BIT_SELECT 子节点只取
            # 覆盖该位的那个切片 —— 否则 y[5] 会把 y[3:0] 的驱动也带回来。
            if (bit_filter is not None and edge is not None
                    and edge.kind == EdgeKind.BIT_SELECT
                    and not self._bit_in_range(src, bit_filter)):
                continue

            # 边不存在：按"其他边类型"继续向上追溯（原实现行为）
            if edge is None:
                self._recurse_if_unseen(src, drivers, seen_ids,
                                        current_depth + 1, max_depth, allow_cross_module)
                continue

            if edge.kind != EdgeKind.DRIVER:
                # ④ 控制类边（时钟/复位/分支/case）：不 append、不递归
                if self._is_control_edge(edge.kind):
                    continue
                # ⑤ 连接边：按源节点类别分流
                if edge.kind == EdgeKind.CONNECTION:
                    self._handle_connection_source(
                        src, drivers, seen_ids, current_depth, max_depth, allow_cross_module)
                    continue
                self._recurse_if_unseen(src, drivers, seen_ids,
                                        current_depth + 1, max_depth, allow_cross_module)
                continue

            # ⑥ 驱动边：共享 resolver 已枚举该 (src,dst) 的全部 DRIVER 边。
            for direct_edge in (direct if direct else [edge]):
                if (bit_filter is not None
                        and direct_edge.kind == EdgeKind.DRIVER
                        and direct_edge_superseded(
                            self.graph, signal_id, direct_edge)):
                    continue
                self._trace_direct_driver_edge(
                    src, direct_edge, signal_id, bit_filter, drivers, seen_ids,
                    current_depth, max_depth, allow_cross_module)

        # [iter_295 / PLAN P7.1] 位节点已有自己的位驱动（多驱动/位覆盖）时，
        # F2 的父总线提升不会触发；这里补父总线的表达式/拷贝驱动（按位映射），
        # 保证多驱动场景两个源都在（如 assign y=a; assign y[3]=1'b1）。
        if bit_filter is not None and has_driver_edge:
            self._trace_parent_bit_drivers(
                signal_id, drivers, seen_ids, current_depth, max_depth, allow_cross_module)

    # ------------------------------------------------------------------
    # 6 类规则的具体实现
    # ------------------------------------------------------------------

    def _bit_in_bus_range(self, signal_id: str) -> bool:
        if ":" in signal_id or "[" not in signal_id:
            return False
        bit = self._bit_index_of(signal_id)
        if bit is None:
            return False
        base = signal_id.rsplit("[", 1)[0]
        node = self.graph.get_node(base)
        extra = (getattr(node, "extra", {}) or {}) if node is not None else {}
        if extra.get("is_array"):
            return False  # array index, not a packed bit
        pair = declared_width_pair(node)
        if pair is None or pair in ((0, 0), (1, 0)) or extra.get("placeholder"):
            return True  # unknown/placeholder width: do not prune conservatively
        return min(pair) <= bit <= max(pair)

    def _trace_missing_node(self, signal_id, drivers, seen_ids,
                            current_depth, max_depth, allow_cross_module):
        """节点不在图里：part-select 范围保持空答；位查询回退到父总线。

        [iter_290 / P5.1] 回退时把**位索引**传下去：父总线的 BIT_SELECT 子节点
        只取覆盖该位的切片，避免跨位污染。
        """
        if ":" in signal_id:
            return  # [iter_126] part-select 范围 [a:b] 保持空答 (locked truth)
        bit = self._bit_index_of(signal_id)
        if bit is None or not self._bit_in_bus_range(signal_id):
            return
        base = signal_id.rsplit("[", 1)[0]
        if base in self.graph.nodes() and base not in seen_ids:
            self._trace_drivers_recursive(base, drivers, seen_ids, current_depth,
                                          max_depth, allow_cross_module, bit_filter=bit)

    def _has_incoming_driver(self, signal_id: str) -> bool:
        """是否存在指向本节点的 DRIVER 边（BIT_SELECT 不算）。"""
        for src in self.graph.predecessors(signal_id):
            if any(edge.kind == EdgeKind.DRIVER
                   for edge in self.graph.get_edges(src, signal_id)):
                return True
        return False

    def _expand_bit_children(self, signal_id: str, drivers: list[TraceNode], seen_ids: set,
                             current_depth: int, max_depth: int | None,
                             allow_cross_module: bool) -> None:
        """No driver on a packed bus -> aggregate drivers of its bit nodes.

        Some packed-bus assignments only create bit-slice nodes (e.g.
        ``packed_bus[12] <- ...``) and no incoming edge on the parent
        bus.  For fanin of the bus, recurse into direct ``bus[`` children.
        This is a query-level aggregation; it does not add synthetic graph
        edges (and therefore does not change path semantics).
        """
        for nid in list(self.graph.nodes()):
            node = self.graph.get_node(nid)
            if node is None or nid == signal_id or nid in seen_ids:
                continue
            if not self._is_bit_child_node(node, signal_id, nid):
                continue
            self._trace_drivers_recursive(
                nid, drivers, seen_ids, current_depth + 1, max_depth,
                allow_cross_module)

    @staticmethod
    def _is_bit_child_node(node, signal_id: str, nid: str) -> bool:
        parent = getattr(node, "parent", None)
        if parent == signal_id:
            return node.bit_range is not None or node.parent_bit_start is not None
        # Unresolved parameterized ids (`gray_out[WIDTH-1:0]`) have no parent
        # metadata; retain the structural prefix fallback for them.
        prefix = signal_id + "["
        return parent is None and nid.startswith(prefix) and "]" in nid[len(prefix):]

    def _expand_incoming_bit_select(self, signal_id, drivers, seen_ids,
                                    current_depth, max_depth, allow_cross_module,
                                    bit_filter=None):
        """无 DRIVER 时，先追"位 → 本节点"的 BIT_SELECT 子节点（如 modport 实例）。

        [iter_290 / P5.1] `bit_filter` 给定时只追覆盖该位的切片。
        """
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
            self._trace_drivers_recursive(src, drivers, seen_ids, current_depth,
                                          max_depth, allow_cross_module,
                                          bit_filter=child_bit)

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

    def _legacy_parent_bus_target(self, signal_id: str) -> str | None:
        liftable = {"SIGNAL", "PORT_OUT", "PORT_IN", "REG"}
        for dst in self.graph.successors(signal_id):
            edge = self.graph.get_edge(signal_id, dst)
            if edge is None or edge.kind != EdgeKind.BIT_SELECT:
                continue
            dst_node = self.graph.get_node(dst)
            if dst_node is not None and dst_node.kind.name in liftable:
                return dst
        return None

    def _parent_bus_target(self, signal_id: str) -> str | None:
        """Resolve the semantic parent bus for a leaf/bit node lift.

        The node's own ``parent`` metadata is authoritative. Hierarchy/scope
        aggregate nodes also receive BIT_SELECT edges (generate scopes contain
        every member bit), so scanning successors can lift a leaf bit into its
        enclosing scope and pull in sibling signals. Legacy nodes without
        parent metadata keep the BIT_SELECT-successor fallback.
        """
        node = self.graph.get_node(signal_id)
        parent = getattr(node, "parent", None) if node is not None else None
        if parent and parent != signal_id:
            return self._declared_parent_bus(parent)
        return self._legacy_parent_bus_target(signal_id)

    def _packed_parent_participates(self, member_id: str, parent: str):
        """True/False: proven participation; unknown is conservatively True."""
        member = self.graph.get_node(member_id)
        if member is None or not (member.extra or {}).get("packed_member"):
            return True
        results = []
        for candidate in direct_driver_candidates(self.graph, parent):
            results.append(packed_member_source_participates(
                self.graph, candidate.edge, member))
        if not results:
            return True
        return any(result is not False for result in results)

    def _maybe_lift_to_parent_bus(self, signal_id, has_driver_edge, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module,
                                  bit_filter=None):
        """位级查询提升：叶子位（无任何真实来源）沿 BIT_SELECT 出边提到父总线。

        三个否定条件缺一不可（iter_126/128/132 的教训，详见 git 历史）：
          - 无 incoming DRIVER：有直接驱动就不该绕到父 struct/总线（会带回兄弟字段）
          - 无 incoming CONNECTION：generate per-entry 位有真实来源，提升会把各 entry 串起来
          - drivers 为空：递归中间节点不提升（否则 seen 污染兄弟位）
        提升目标限 data 类节点，避免把 interface 实例（INSTANTIATED_MODULE）当总线。
        """
        if has_driver_edge or ":" in signal_id:
            return
        if self._has_incoming_connection(signal_id):
            return
        node = self.graph.get_node(signal_id)
        packed_member = (node is not None
                         and bool((node.extra or {}).get("packed_member")))
        if packed_member:
            parent = getattr(node, "parent", None)
            if (not parent or not self._has_real_incoming(parent)
                    or not self._has_bit_select_edge(signal_id, parent)):
                return
            if bit_filter is not None and not drivers:
                step = self._packed_parent_step(signal_id, bit_filter)
                if step is not None:
                    parent_id, parent_bit = step
                    if parent_id not in seen_ids:
                        self._trace_drivers_recursive(
                            parent_id, drivers, seen_ids, current_depth + 1,
                            max_depth, allow_cross_module,
                            bit_filter=parent_bit)
                    return

        # [iter_290 / PLAN P5.2 F2] 位节点死胡同：递归到这里时 drivers 已含该位节点
        # （它只是"别人驱动列表里的一项"），但位节点本身没有 incoming 驱动
        # （典型: assign s = a & b; assign y = s[3]; 的 s[3]）。
        # 旧规则 "drivers 非空就不提升" 会停在死胡同, 丢掉 s 的真实驱动。
        # 现在: 位节点 + 父总线**本身有 incoming** 时才补追父总线（总线粒度）;
        # 父总线没有 incoming（顶层输入位）不提升, 保持原行为。
        # 提升目标是节点声明的父总线，不是任意 BIT_SELECT 后继（generate scope
        # 也聚合成员位；沿后继会把叶子位提升进 scope 并带出兄弟信号）。
        own_bit = self._bit_index_of(signal_id)
        if drivers and own_bit is None and not packed_member:
            return
        parent = self._parent_bus_target(signal_id)
        if parent is None or parent in seen_ids:
            return
        if (packed_member
                and self._packed_parent_participates(signal_id, parent) is not True):
            return
        if drivers and not self._has_any_incoming(parent):
            return
        self._trace_drivers_recursive(parent, drivers, seen_ids, current_depth + 1,
                                      max_depth, allow_cross_module,
                                      bit_filter=own_bit)

    # [iter_294 / PLAN P6.1] 表达式运算符 → 位依赖规则







    def _packed_parent_step(self, node_id: str, bit: int):
        """[iter_300 / PLAN P12] packed 成员位 → 父聚合位的一步换算。

        返回 (parent_id, parent_bit) 或 None：
          - 成员总线（p.a，extra.packed_member）: p.a[k] ↔ p[lo + k]
          - 成员的位节点（p.a[1]）: 父是成员总线 → (p.a, 1)
        非 packed 成员返回 None（不改变普通信号语义）。
        """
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
        # 成员的位节点（F3 建出）：id 的位索引就是成员内绝对位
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

    def _rel_bit(self, node_id: str, bit: int) -> int:
        """[iter_294] 把"信号内的绝对位索引"换算成**该节点内的相对位**。

        位节点（宽 1）的绝对索引是它在父总线里的位置，映射到自身时相对位 = 0；
        切片节点 `a[7:4]` 的相对位 = bit - 4；普通总线原样返回。
        """
        node = self.graph.get_node(node_id)
        if node is None:
            return bit
        if (node.extra or {}).get("array_element"):
            return bit
        if node_width(node) == 1 and node.parent_bit_start is not None:
            return 0
        import re as _re

        m = _re.match(r"^(.*)\[(\d+):(\d+)\]$", node_id)
        if m:
            return bit - min(int(m.group(2)), int(m.group(3)))
        # 单 bit 节点（ElementSelect 未设 parent_bit_start）→ 相对位 0
        if _re.match(r"^.*\[\d+\]$", node_id):
            return 0
        return bit

    def _parent_driver_sources(self, node_id: str):
        """[iter_294 / PLAN P6.1] 位节点的**父总线** incoming DRIVER 边。

        表达式驱动挂在总线上（`s = a & b` 的边是 `a → s`），不在 `s[3]` 上；
        depth=1 的位查询也要按运算符映射这些父总线边。
        """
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
        """[iter_294 / PLAN P6.2] 位节点的**父总线** outgoing DRIVER 边。

        表达式负载挂在总线上（`a & b` 的边是 `a → s`），不在 `a[3]` 上；
        位查询 fanout 时必须把父总线的表达式边按位映射过来。
        返回 [(succ, edge), ...]，排除自环与节点自身。
        """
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
        """从节点 id 取单 bit 索引（`top.y[3]` → 3）；slice/总线/array 元素返回 None。

        [iter_307 / PLAN P13.6] unpacked array 元素 id 也是 `mem[1]`，但它是
        完整元素（宽度=元素宽度），不能当位节点；宽度 >1 的节点同理。
        """
        node = self.graph.get_node(node_id)
        if node is not None:
            if (node.extra or {}).get("array_element"):
                return None
            start = getattr(node, "parent_bit_start", None)
            end = getattr(node, "parent_bit_end", None)
            if start is not None and end is not None:
                return start if start == end else None
        m = re.search(r"\[(\d+)\]$", node_id)
        if not m:
            return None
        return int(m.group(1))

    def _bit_in_range(self, child_id: str, bit: int) -> bool:
        """`child_id` 这个切片是否覆盖父信号的 `bit` 位（无法判定时保守返回 True）。"""
        node = self.graph.get_node(child_id)
        if node is not None and node.parent_bit_start is not None:
            end = node.parent_bit_end if node.parent_bit_end is not None else node.parent_bit_start
            return node.parent_bit_start <= bit <= end

        m = re.search(r"\[(\d+)(?::(\d+))?\]$", child_id)
        if not m:
            return True
        hi = int(m.group(1))
        lo = int(m.group(2)) if m.group(2) is not None else hi
        return min(lo, hi) <= bit <= max(lo, hi)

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

    def _direct_source_plan(self, src, edge, signal_id, bit_filter):
        """Source plan for one direct DRIVER edge (shared by query paths).

        ``mapped`` means the edge maps to these exact operand ids.
        ``fallback`` means the coarse source is also a dependency (unknown
        mapping or a partly missing mapped bit node).  ``none`` means this
        operand is known not to contribute (for example a fill).
        """
        if bit_filter is None:
            return "fallback", []
        mapped = self._expr_source_bits(edge, signal_id, bit_filter)
        if mapped is None:
            return "fallback", []
        if not mapped:
            return "none", []
        ids = []
        missing = False
        for sid in mapped:
            if self._node_any(sid) is None:
                missing = True
            else:
                ids.append(sid)
        return ("fallback" if missing else "mapped"), ids

    def _trace_direct_driver_edge(self, src, edge, signal_id, bit_filter,
                                  drivers, seen_ids, current_depth, max_depth,
                                  allow_cross_module):
        plan, ids = self._direct_source_plan(src, edge, signal_id, bit_filter)
        if plan == "none":
            return
        for sid in ids:
            if sid in seen_ids:
                continue
            node = self._node_any(sid)
            if node is None:
                continue
            drivers.append(node)
            seen_ids.add(sid)
            if sid in self.graph.nodes():
                self._trace_drivers_recursive(
                    sid, drivers, seen_ids, current_depth + 1, max_depth,
                    allow_cross_module, bit_filter=self._bit_index_of(sid))
        if plan == "fallback":
            self._append_source(src, drivers, seen_ids,
                                current_depth, max_depth, allow_cross_module)

    def _trace_parent_bit_drivers(self, signal_id, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module):
        """[iter_295 / PLAN P7.1] 位节点：父总线与重叠切片驱动并入。

        用于多驱动/位覆盖（`assign y = a; assign y[3] = 1'b1;`）：
        位节点 y[3] 已有自己的驱动，F2 不会提升到父总线，但 y 的总线拷贝
        仍然是 y[3] 的一个（同索引）驱动。

        共享 resolver 同时给出未在 bit 级物化的重叠切片驱动（表达式 RHS
        无法由 legacy expansion 展开的情况）；父总线驱动继续按位映射，
        切片驱动保留 legacy 粒度（其源节点），两者都按 assignment 身份去重。
        """
        bit = self._bit_index_of(signal_id)
        if bit is None:
            return
        parent = getattr(self.graph.get_node(signal_id), "parent", None)
        for candidate in bit_driver_candidates(self.graph, signal_id, bit):
            if candidate.owner == "bit":
                continue  # direct bit drivers are traversed by the caller
            psrc, pedge = candidate.src, candidate.edge
            if candidate.owner == "slice":
                # Coarse slice driver: either unexpanded expression RHS or a
                # non-class-3 copy. It is a direct driver of this bit.
                self._append_source(psrc, drivers, seen_ids,
                                    current_depth, max_depth, allow_cross_module)
                continue
            if "[" in psrc and ":" in psrc:
                continue  # part-select aggregate duplicates the precise bit edge
            if has_typed_child_from(
                    self.graph, signal_id, pedge,
                    parent=parent):
                continue  # exact typed bit children supersede the coarse parent
            # 父总线边的 dst 是总线本身；位位置用绝对索引（y[1] → 1）
            mapped = self._expr_source_bits(pedge, pedge.dst, bit)
            if mapped is None or not mapped:
                # None = no bit mapping; [] = known no dependency (e.g. fill).
                continue
            handled = False
            missing = False
            for sid in mapped:
                if sid in seen_ids:
                    handled = True   # 依赖已由别的边满足，不再回退总线
                    continue
                node = self._node_any(sid)
                if node is None:
                    missing = True
                    continue
                drivers.append(node)
                seen_ids.add(sid)
                if sid in self.graph.nodes():
                    self._trace_drivers_recursive(
                        sid, drivers, seen_ids, current_depth + 1, max_depth,
                        allow_cross_module, bit_filter=self._bit_index_of(sid))
                handled = True
            if missing or not handled:
                if psrc in self.graph.nodes() and psrc not in seen_ids:
                    node = self.graph.get_node(psrc)
                    if node is not None:
                        drivers.append(node)
                        seen_ids.add(psrc)
                    self._trace_drivers_recursive(
                        psrc, drivers, seen_ids, current_depth + 1, max_depth,
                        allow_cross_module)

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

    def _append_source(self, src, drivers, seen_ids, current_depth, max_depth, allow_cross_module):
        """DRIVER 边的源：字面量是叶子（只追加），其他追加后继续向上追溯。"""
        node = self.graph.get_node(src)
        if node is not None and node.kind == NodeKind.CONST:
            if node.id not in seen_ids:
                drivers.append(node)
                seen_ids.add(node.id)
            return
        if node is not None and node.id not in seen_ids:
            drivers.append(node)
        self._recurse_if_unseen(src, drivers, seen_ids, current_depth + 1,
                                max_depth, allow_cross_module)

    def _recurse_if_unseen(self, src, drivers, seen_ids, next_depth, max_depth, allow_cross_module):
        if src in self.graph.nodes() and src not in seen_ids:
            self._trace_drivers_recursive(src, drivers, seen_ids, next_depth,
                                          max_depth, allow_cross_module)

    def _handle_connection_source(self, src, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module):
        """CONNECTION 边的源节点分流：实例输出端口 / 外部输入 / 中间线网 / 其他。"""
        node = self.graph.get_node(src)
        kind = node.kind.name if node is not None else None
        args = (src, drivers, seen_ids, current_depth, max_depth, allow_cross_module)
        if kind == "PORT_OUT" and src.count(".") >= 2:
            self._handle_port_out_source(*args)
        elif kind == "PORT_IN":
            self._handle_port_in_source(*args)
        elif kind == "SIGNAL":
            self._handle_wire_source(*args)
        else:
            # 其他类别（REG 等）按"其他边类型"继续向上追（原实现 fallthrough 行为）
            self._recurse_if_unseen(src, drivers, seen_ids, current_depth + 1,
                                    max_depth, allow_cross_module)

    def _handle_port_out_source(self, src, drivers, seen_ids,
                                current_depth, max_depth, allow_cross_module):
        """实例输出端口 = 透明映射点（可能跨 wrapper 兄弟实例）。"""
        node = self.graph.get_node(src)
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)
        inst_path, port_name = src.rsplit(".", 1)

        # 触发器 q/d 互补端口
        mate = {"q": "d", "d": "q"}.get(port_name)
        if mate:
            mate_id = f"{inst_path}.{mate}"
            if mate_id in self.graph.nodes() and mate_id not in seen_ids:
                self._trace_drivers_recursive(mate_id, drivers, seen_ids,
                                              current_depth + 1, max_depth, allow_cross_module)

        if self._has_internal_driver(src):
            # 实例内部有驱动：只沿 wrapper_passthrough 源继续
            # （continuous/nonblocking = 真模块内部 assign，粒度停在此端口）
            for ps in self._wrapper_passthrough_sources(src):
                # The wrapper passthrough source is a real driver-node itself;
                # append it before recursing so transitive fanin includes it.
                self._append_source(ps, drivers, seen_ids, current_depth + 1,
                                    max_depth, allow_cross_module)
        else:
            # 真 wrapper 端口（无内部驱动）：跨到同模块类型的兄弟实例同名端口
            for sib in self._sibling_ports(inst_path, port_name):
                self._recurse_if_unseen(sib, drivers, seen_ids, current_depth + 1,
                                        max_depth, allow_cross_module)

    def _handle_port_in_source(self, src, drivers, seen_ids,
                               current_depth, max_depth, allow_cross_module):
        """外部输入端口（无前驱）才是有效驱动源；有前驱则不追加也不递归。

        （与旧实现一致：PORT_IN 分支自带 `continue`，不再落到"其他边类型"追溯。）
        """
        node = self.graph.get_node(src)
        if list(self.graph.predecessors(node.id)):
            return
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)

    def _handle_wire_source(self, src, drivers, seen_ids,
                            current_depth, max_depth, allow_cross_module):
        """中间线网：位桥中间节点继续追内部；普通线网作为驱动停靠。"""
        node = self.graph.get_node(src)
        bus_parent = src.rsplit("[", 1)[0] if "[" in src else None
        bus_node = self.graph.get_node(bus_parent) if bus_parent else None
        if (bus_node is not None and bus_node.kind.name == "PORT_OUT"
                and src in self.graph.nodes() and src not in seen_ids):
            self._trace_drivers_recursive(src, drivers, seen_ids, current_depth + 1,
                                          max_depth, allow_cross_module)
            return
        if node.id not in seen_ids:
            drivers.append(node)
            seen_ids.add(node.id)

    def _has_internal_driver(self, src: str) -> bool:
        """该实例端口是否有真实内部驱动（任意非 internal 的 DRIVER 边指向它）。"""
        for p in self.graph.predecessors(src):
            for e in self.graph.get_edges(p, src):
                if e.kind == EdgeKind.DRIVER and e.assign_type != "internal":
                    return True
        return False

    def _wrapper_passthrough_sources(self, src: str) -> list[str]:
        """指向 src 的 wrapper_passthrough DRIVER 源（graph_builder 后处理加的直通边）。"""
        out = []
        for ps in self.graph.predecessors(src):
            for pe in self.graph.get_edges(ps, src):
                if (pe.kind == EdgeKind.DRIVER and pe.assign_type == "wrapper_passthrough"
                        and ps in self.graph.nodes()):
                    out.append(ps)
                    break
        return out

    def _incoming_pairs(self, signal_id: str):
        """Yield only edges into signal_id (O(indegree))."""
        for src in self.graph.predecessors(signal_id):
            yield src, signal_id

    def _outgoing_pairs(self, signal_id: str):
        """Yield only edges out of signal_id (O(outdegree))."""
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
                      scope_prefix: str | None = None) -> list[TraceNode]:
        """[兼容] 直接驱动"""
        if signal_id not in self.graph.nodes():
            return []
        # [iter_154 C4-A] 类型级 class 属性非数据端点 (D3) — depth=1 同守卫
        _kn = self.graph.get_node(signal_id)
        if _kn is not None and _kn.kind.name == "CLASS_PROPERTY":
            return []

        drivers = []
        # [iter_296 / PLAN P8.1] depth=1 也补字面量位
        _want = self._bit_index_of(signal_id)
        if _want is not None:
            for cid in self._literal_bits_at(signal_id, _want):
                cnode = self._node_any(cid)
                if cnode is not None and cnode.id not in {d.id for d in drivers}:
                    drivers.append(cnode)
        # [iter_272] 不再注入 MIG 虚拟对端 (实例级图跨模块是普通图边)。
        direct_by_src = {}
        for candidate in direct_driver_candidates(self.graph, signal_id):
            direct_by_src.setdefault(candidate.src, []).append(candidate.edge)
        for src, dst in self._incoming_pairs(signal_id):
            if dst == signal_id:
                _edges = self.graph.get_edges(src, dst)
                if not any(e.kind in DATA_EDGE_KINDS for e in _edges):
                    continue
                _direct = direct_by_src.get(src)
                _edge = (_direct[0] if _direct else
                         next((e for e in _edges if e.kind == EdgeKind.DRIVER),
                              _edges[0]))
                if self._is_dangling_bit_alias(signal_id, src, _edge):
                    continue
                # [iter_127 A3] 与 _trace_drivers_recursive 同规则: 跳过
                # 实例输出端口 "模块内部驱动" internal 自环标记 (非真实源).
                if src == dst:
                    _loop_edges = self.graph.get_edges(src, dst)
                    if any(
                        getattr(e, "assign_type", "") == "internal"
                        and e.kind == EdgeKind.DRIVER
                        for e in _loop_edges
                    ):
                        continue
                # [iter_294 / PLAN P6.1] 直接驱动统一走同一 source plan
                if _edge is not None and _edge.kind == EdgeKind.DRIVER:
                    for driver_edge in (_direct if _direct else [_edge]):
                        if direct_edge_superseded(
                                self.graph, signal_id, driver_edge):
                            continue
                        plan, ids = self._direct_source_plan(
                            src, driver_edge, signal_id,
                            self._bit_index_of(signal_id))
                        if plan == "none":
                            continue
                        run_ids = {d.id for d in drivers}
                        for sid in ids:
                            node = self._node_any(sid)
                            if node is not None and node.id not in run_ids:
                                drivers.append(node)
                                run_ids.add(node.id)
                        if plan == "fallback":
                            node = self.graph.get_node(src)
                            if (node and self._in_scope(node.id, scope_prefix)
                                    and node.id not in run_ids):
                                drivers.append(node)
                    continue
                node = self.graph.get_node(src)
                if node and self._in_scope(node.id, scope_prefix):
                    drivers.append(node)

        # [iter_294 / PLAN P6.1] 位节点：父总线表达式驱动与重叠切片驱动。
        want_bit = self._bit_index_of(signal_id)
        if want_bit is not None:
            for candidate in bit_driver_candidates(self.graph, signal_id, want_bit):
                if candidate.owner == "bit":
                    continue  # direct bit edges already handled above
                psrc, pedge = candidate.src, candidate.edge
                if candidate.owner == "slice":
                    node = self.graph.get_node(psrc)
                    if (node and self._in_scope(node.id, scope_prefix)
                            and node.id not in {d.id for d in drivers}):
                        drivers.append(node)
                    continue
                if "[" in psrc and ":" in psrc:
                    continue  # precise bit edge already carries this part-select
                mapped = self._expr_source_bits(pedge, pedge.dst, want_bit)
                if mapped is None or not mapped:
                    # None = no bit mapping; [] = known no dependency (e.g. fill).
                    continue
                existing = [self.graph.get_node(m) for m in mapped
                            if m in self.graph.nodes()]
                existing = [n for n in existing if n is not None]
                if existing:
                    for n in existing:
                        if n.id not in {d.id for d in drivers}:
                            drivers.append(n)
                else:
                    node = self.graph.get_node(psrc)
                    if (node and self._in_scope(node.id, scope_prefix)
                            and node.id not in {d.id for d in drivers}):
                        drivers.append(node)
        if not drivers and any(
                self._is_dangling_bit_alias(
                    signal_id, src, self.graph.get_edge(src, signal_id))
                for src in self.graph.predecessors(signal_id)):
            # Depth 1 hit a dangling full-range alias (e.g. gray_out[31:0]).
            # Alias traversal is structural, so allow the next data level.
            return self._collect_all_drivers(
                signal_id, max_depth=2, allow_cross_module=allow_cross_module,
                scope_prefix=scope_prefix)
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

    def _lift_missing_bit(self, signal_id: str) -> str | None:
        """[iter_285 / PLAN P2.1] 位查询落到**不存在的位节点** → 提升到父总线。

        与 fanin 的 `_trace_missing_node` 对称：纯总线直连（子模块 `.y(y)`）
        没有 per-bit 节点时，`fanout(top.din[3])` 应回答 `top.din` 的总线级负载，
        而不是空集。带 `:` 的 part-select 保持空答（与 fanin 契约一致）。
        """
        if signal_id in self.graph.nodes():
            return signal_id
        if ":" in signal_id:
            return None
        m = re.match(r"^(.*)\[\d+\]$", signal_id)
        if not m:
            return None
        base = m.group(1)
        return base if base in self.graph.nodes() else None

    def _has_data_out(self, node_id: str) -> bool:
        return any(dst != node_id
                   and any(e.kind in DATA_EDGE_KINDS
                           for e in self.graph.get_edges(node_id, dst))
                   for dst in self.graph.successors(node_id))

    def _dynamic_children(self, signal_id: str):
        for child in self.graph.nodes():
            node = self.graph.get_node(child)
            if node is None or node.parent != signal_id:
                continue
            if (node.extra or {}).get("dynamic") or "[" in child:
                yield child

    def _dynamic_element_fallback(self, signal_id: str) -> str:
        """Query a base array through its dynamic element load."""
        if signal_id not in self.graph.nodes() or self._has_data_out(signal_id):
            return signal_id
        for child in self._dynamic_children(signal_id):
            if self._has_data_out(child):
                return child
        return signal_id

    def _load_bus_fallback(self, signal_id: str) -> str:
        """[iter_292 / PLAN P5.6] 位节点无 load 边 → 用父总线的负载（与 fanin F2 对称）。

        背景：F3 会把切片两侧展开成逐位节点，但负载可能仍挂在**总线**上
        （如 `assign z = w` 读整条总线）。此时 `fanout(w[4])` 若只看位节点会空答。
        规则：位节点存在、但没有任何 DRIVER/CONNECTION 出边（不含自环）→
        若存在 BIT_SELECT 父总线且有负载，则改用父总线。
        """
        node = self.graph.get_node(signal_id)
        if node is None or node.parent is None:
            return signal_id
        has_load = any(
            dst != signal_id
            and any(e.kind in DATA_EDGE_KINDS
                    for e in self.graph.get_edges(signal_id, dst))
            for dst in self.graph.successors(signal_id)
        )
        if has_load:
            return signal_id
        parent = node.parent
        if parent in self.graph.nodes() and any(True for _ in self.graph.successors(parent)):
            return parent
        return signal_id

    @staticmethod
    def _in_scope(node_id: str, scope_prefix: str | None) -> bool:
        """[iter_271] 限定查询的作用域判定 (实例级图下的 "只看这个实例内部")。

        实例级图里跨模块是普通图边, 单靠 `allow_cross_module=False` 已经挡不住
        (那只关掉 MIG 虚拟跳)。这里按**命名空间前缀**过滤。
        """
        if not scope_prefix:
            return True
        return node_id == scope_prefix or node_id.startswith(scope_prefix + ".")

    def _find_loads(self, signal_id: str, allowed_kinds: set | None = None,
                    allow_cross_module: bool = True,
                    scope_prefix: str | None = None,
                    bit_index: int | None = None) -> list[TraceNode]:
        if signal_id not in self.graph.nodes():
            return []
        _node = self.graph.get_node(signal_id)
        if _node is not None and _node.kind == NodeKind.CONST:
            return []  # constants have no loads; do not fan out from literals

        if bit_index is None:
            bit_index = self._bit_index_of(signal_id)

        loads = []
        seen_ids = set()

        # [P199.8] default data-edge policy is single-sourced from contracts.
        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)

        for succ in self.graph.successors(signal_id):
            if succ == signal_id:
                # [iter_271] 图里存在自环 (端口直通/位桥产生的 x→x)。
                # 自环不是"loads": 返回自己会让 depth=1 与 depth=2 不单调
                # (实测: depth=1 含 self, depth=2 不含)。
                continue
            edge = self.graph.get_edge(signal_id, succ)
            if edge and edge.kind not in allowed_kinds:
                continue

            # [iter_294 / PLAN P6.2] depth=1 也做表达式按位映射
            if (bit_index is not None and edge is not None
                    and edge.kind == EdgeKind.DRIVER and edge.source is not None):
                mapped = self._expr_dst_bits(edge, bit_index)
                if mapped is not None:
                    existing = [self.graph.get_node(m) for m in mapped
                                if m in self.graph.nodes()]
                    existing = [n for n in existing if n is not None]
                    if existing:
                        for n in existing:
                            if n.id not in seen_ids and self._in_scope(n.id, scope_prefix):
                                loads.append(n)
                                seen_ids.add(n.id)
                    else:
                        node = self.graph.get_node(succ)
                        if (node and node.id not in seen_ids
                                and self._in_scope(node.id, scope_prefix)):
                            loads.append(node)
                            seen_ids.add(node.id)
                    continue

            node = self.graph.get_node(succ)
            if node and node.id not in seen_ids and self._in_scope(node.id, scope_prefix):
                loads.append(node)
                seen_ids.add(node.id)

        # [iter_294 / PLAN P6.2] depth=1 也把父总线上的表达式负载按位映射过来
        if bit_index is not None:
            for _succ, pedge in self._parent_driver_loads(signal_id):
                # [iter_300 / PLAN P12] packed 成员的位要换到父聚合位再映射父边
                _node = self.graph.get_node(signal_id)
                _rel = bit_index
                if (_node is not None and (_node.extra or {}).get("packed_member")
                        and _node.parent_bit_start is not None):
                    _rel = min(_node.parent_bit_start, _node.parent_bit_end) + bit_index
                mapped = self._expr_dst_bits(pedge, _rel)
                if not mapped:
                    continue
                for did in mapped:
                    if did in seen_ids:
                        continue
                    node = self._node_any(did)
                    if node and self._in_scope(node.id, scope_prefix):
                        loads.append(node)
                        seen_ids.add(node.id)

        # [iter_272] 不再注入 MIG 虚拟对端: 图恒为实例级, 跨模块边本来就在图里。

        return loads

    def _collect_all_loads(self, signal_id: str, max_depth: int | None = None, allowed_kinds: set | None = None,
                           allow_cross_module: bool = True,
                           scope_prefix: str | None = None,
                           bit_index: int | None = None) -> list[TraceNode]:
        """递归收集所有后继(被这个信号驱动的所有节点)

        Args:
            signal_id: 信号 ID
            max_depth: None=无限递归, N=最多递归 N 层
            allowed_kinds: [Req-12] 允许的边类型集合, None=默认 DRIVER+CONNECTION
        """
        _node = self.graph.get_node(signal_id) if signal_id in self.graph.nodes() else None
        if _node is not None and _node.kind == NodeKind.CONST:
            return []  # constants have no loads; do not fan out from literals
        loads = []
        seen_ids = set()
        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)
        # [iter_240] 不再需要"零结果时补一条 MIG"的兜底 —— 跨模块跳转已是遍历的一步
        # (跨模块边已在图里)。
        self._trace_loads_recursive(signal_id, loads, seen_ids, current_depth=0, max_depth=max_depth,
                                    allowed_kinds=allowed_kinds, allow_cross_module=allow_cross_module,
                                    scope_prefix=scope_prefix, bit_index=bit_index)
        return loads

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
    ):
        """递归追溯负载(被 signal_id 驱动的节点)

        [iter_294 / PLAN P6.2] `bit_index` 给定时，按运算符把 a[j] 映射到结果位
        （`s = a & b` → `a[j]` 只影响 `s[j]`；加法影响 `s[j..W-1]`）。

        Args:
            signal_id: 当前信号 ID
            loads: 结果列表(inout)
            seen_ids: 已访问节点集合(inout)
            current_depth: 当前递归深度
            max_depth: None=无限递归, N=最多递归 N 层
            allowed_kinds: [Req-12] 允许的边类型集合, None=默认 DRIVER+CONNECTION
        """
        if bit_index is None:
            bit_index = self._bit_index_of(signal_id)

        if max_depth is not None and current_depth >= max_depth:
            return
        if signal_id in seen_ids:
            return
        # [iter_271] 限定查询的命名空间守卫 (见 _trace_drivers_recursive 同款注释)
        if scope_prefix and not self._in_scope(signal_id, scope_prefix):
            return
        if signal_id not in self.graph.nodes():
            return
        seen_ids.add(signal_id)

        if allowed_kinds is None:
            allowed_kinds = set(DATA_EDGE_KINDS)

        for src, dst in self._outgoing_pairs(signal_id):
            if src == signal_id:
                edge = self.graph.get_edge(src, dst)
                if edge and edge.kind not in allowed_kinds:
                    continue
                if not self._in_scope(dst, scope_prefix):
                    continue

                # [iter_294 / PLAN P6.2] 表达式按位映射（fanout 方向）
                if (bit_index is not None and edge is not None
                        and edge.kind == EdgeKind.DRIVER and edge.source is not None):
                    mapped = self._expr_dst_bits(edge, bit_index)
                    if mapped is not None:
                        handled = False
                        missing = False
                        for did in mapped:
                            if did in seen_ids:
                                handled = True
                                continue
                            dnode = self._node_any(did)
                            if dnode is None:
                                missing = True
                                continue
                            loads.append(dnode)
                            if did in self.graph.nodes():
                                self._trace_loads_recursive(
                                    did, loads, seen_ids, current_depth + 1, max_depth,
                                    allowed_kinds, allow_cross_module, scope_prefix,
                                    bit_index=self._bit_index_of(did))
                            handled = True
                        if missing:
                            node = self.graph.get_node(dst)
                            if node and node.id not in seen_ids:
                                loads.append(node)
                            if dst in self.graph.nodes():
                                self._trace_loads_recursive(
                                    dst, loads, seen_ids, current_depth + 1, max_depth,
                                    allowed_kinds, allow_cross_module, scope_prefix)
                            handled = True
                        if handled or not mapped:
                            continue

                node = self.graph.get_node(dst)
                if node and node.id not in seen_ids:
                    loads.append(node)
                if dst in self.graph.nodes():
                    self._trace_loads_recursive(dst, loads, seen_ids, current_depth + 1, max_depth,
                                                allowed_kinds, allow_cross_module, scope_prefix)

        # [iter_294 / PLAN P6.2] 位节点：父总线上的表达式负载按位映射
        if bit_index is not None:
            for succ, pedge in self._parent_driver_loads(signal_id):
                if not self._in_scope(succ, scope_prefix):
                    continue
                _node = self.graph.get_node(signal_id)
                _rel = bit_index
                if (_node is not None and (_node.extra or {}).get("packed_member")
                        and _node.parent_bit_start is not None):
                    _rel = min(_node.parent_bit_start, _node.parent_bit_end) + bit_index
                mapped = self._expr_dst_bits(pedge, _rel)
                if mapped is None:
                    continue
                handled = False
                for did in mapped:
                    if did in seen_ids:
                        handled = True
                        continue
                    dnode = self._node_any(did)
                    if dnode is None:
                        continue
                    loads.append(dnode)
                    if did in self.graph.nodes():
                        self._trace_loads_recursive(
                            did, loads, seen_ids, current_depth + 1, max_depth,
                            allowed_kinds, allow_cross_module, scope_prefix,
                            bit_index=self._bit_index_of(did))
                    handled = True
                if not handled and not mapped:
                    continue
                if not handled:
                    node = self.graph.get_node(succ)
                    if node and node.id not in seen_ids:
                        loads.append(node)
                        self._trace_loads_recursive(
                            succ, loads, seen_ids, current_depth + 1, max_depth,
                            allowed_kinds, allow_cross_module, scope_prefix)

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

