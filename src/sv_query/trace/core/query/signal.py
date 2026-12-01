import logging

# ==============================================================================
# query_signal.py - Simplified Signal Query
# ==============================================================================
from dataclasses import dataclass

from ..graph.contracts import CONDITIONAL_EDGE_KINDS, CONTROL_EDGE_KINDS, DATA_EDGE_KINDS
from ..graph.models import DriverInfo, EdgeKind, NodeKind, SignalGraph, TraceNode

logger = logging.getLogger(__name__)
@dataclass
class SignalChain:
    root: str
    drivers: list[TraceNode]
    loads: list[TraceNode]
    confidence: str


@dataclass
class DriverChain:
    """带详细信息的驱动链"""

    root: str
    drivers: list[DriverInfo]  # [方案C] 使用 DriverInfo 替代 TraceNode
    loads: list[TraceNode]
    confidence: str


class SignalTracer:
    def __init__(self, graph: SignalGraph, mig: object | None = None):
        """[PR3 2026-06-15] Init SignalTracer.

        Args:
            graph: SignalGraph
            mig: ModuleInstanceGraph (optional) - 跨模块 port 映射.
                 设 None 时走纯 graph 路径 (兼容旧调用).
                 设非 None 时, _collect_all_* 会在 0 results 时 fallback 走 MIG.
            [iter_272] MIG fallback 已删除: 图恒为实例级, 跨模块边就在图里。
        """
        self.graph = graph
        # [PR3 2026-06-15] ModuleInstanceGraph 是跨模块 port 映射.
        self.mig = mig

    def _confidence(self, signal_id: str, drivers: list) -> str:
        if not drivers:
            return "uncertain"
        node = self.graph.get_node(signal_id)
        if "[" in signal_id and not (node and (node.extra or {}).get("array_element")):
            coarse = [d for d in drivers
                      if "[" not in getattr(d, "id", "")
                      and getattr(d, "kind", None) is not NodeKind.CONST]
            if coarse:
                return "low"
        return "high"

    def trace(self, signal: str, module: str = None) -> SignalChain:
        """Trace signal drivers and loads"""
        signal_id = self.make_id(signal, module)

        # [铁律3] 不可信则不输出 - 节点不存在时返回 uncertain
        if signal_id not in self.graph.nodes():
            return SignalChain(root=signal_id, drivers=[], loads=[], confidence="uncertain")

        # [iter_240] 作用域: 指定 module = 限定查询 → 不跨模块
        allow_cross = module is None
        drivers = self._collect_all_drivers(signal_id, allow_cross_module=allow_cross)
        loads = self._find_loads(signal_id, allow_cross_module=allow_cross)

        confidence = self._confidence(signal_id, drivers)

        return SignalChain(root=signal_id, drivers=drivers, loads=loads, confidence=confidence)

    def make_id(self, signal: str, module: str = None) -> str:
        """把 (signal, module) 解析成图里的节点 id; module=None 时把 signal 当完整 id.

        [iter_241] 从 _make_id 转正: `LoadTracer` 等需要同一个解析规则的调用方
        必须复用它 —— 自己拼 `f"{module}.{signal}"` 会产生 `"None.sig"` 这种
        永不存在的 id (静默空结果).
        """
        # [方案B修正] 如果 signal 包含 '.',检查是否以 module. 开头
        if module and "." in signal:
            # 如果已经以 module. 开头,认为是完整路径
            if signal.startswith(f"{module}."):
                return signal
            # 否则添加 module 前缀 (相对路径)
            return f"{module}.{signal}"
        if module:
            return f"{module}.{signal}"
        return signal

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
        return drivers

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
        for src in self.graph.predecessors(signal_id):
            dst = signal_id

            # ③ 自环（state = state）
            if src == signal_id:
                self._handle_self_loop(src, drivers)
                continue

            edge = self._pick_driver_edge(src, dst)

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

            # ⑥ 驱动边：先试表达式按位映射（s[i] ← 操作数位），再回退总线
            if bit_filter is not None:
                mapped = self._expr_source_bits(edge, signal_id, bit_filter)
                if mapped is not None:
                    handled = False
                    missing = False
                    for sid in mapped:
                        if sid in seen_ids:
                            handled = True
                            continue
                        node = self._node_any(sid)
                        if node is None:
                            missing = True  # 位节点不存在 → 该操作数回落总线
                            continue
                        drivers.append(node)
                        seen_ids.add(sid)
                        if sid in self.graph.nodes():
                            self._trace_drivers_recursive(
                                sid, drivers, seen_ids, current_depth + 1, max_depth,
                                allow_cross_module, bit_filter=self._bit_index_of(sid))
                        handled = True
                    if missing:
                        # 部分位节点不存在：补该操作数的总线（保持完整，粒度退化为总线）
                        self._append_source(src, drivers, seen_ids,
                                            current_depth, max_depth, allow_cross_module)
                        handled = True
                    if handled or not mapped:
                        continue

            # 追加源节点（字面量是叶子），并继续向上追溯
            self._append_source(src, drivers, seen_ids,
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

    @staticmethod
    def _declared_width_pair(node) -> tuple[int, int] | None:
        width = getattr(node, "width", None) if node is not None else None
        if not (isinstance(width, (tuple, list)) and len(width) >= 2):
            return None
        return int(width[0]), int(width[1])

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
        pair = self._declared_width_pair(node)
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
            edge = self.graph.get_edge(src, signal_id)
            if edge is not None and edge.kind == EdgeKind.DRIVER:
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
        if node is not None and (node.extra or {}).get("packed_member"):
            parent = getattr(node, "parent", None)
            if not parent or not self._has_real_incoming(parent):
                return

        # [iter_290 / P5.2 F2] 位节点死胡同：递归到这里时 drivers 已含该位节点
        # （它只是"别人驱动列表里的一项"），但位节点本身没有 incoming 驱动
        # （典型: assign s = a & b; assign y = s[3]; 的 s[3]）。
        # 旧规则 "drivers 非空就不提升" 会停在死胡同, 丢掉 s 的真实驱动。
        # 现在: 位节点 + 父总线**本身有 incoming** 时才补追父总线（总线粒度）;
        # 父总线没有 incoming（顶层输入位）不提升, 保持原行为。
        own_bit = self._bit_index_of(signal_id)
        if drivers:
            if own_bit is None:
                return
            parent = self._bit_select_parent(signal_id)
            if parent is None or not self._has_any_incoming(parent):
                return
        _liftable = {"SIGNAL", "PORT_OUT", "PORT_IN", "REG"}
        for dst in self.graph.successors(signal_id):
            if dst == signal_id or dst in seen_ids:
                continue
            edge = self.graph.get_edge(signal_id, dst)
            if not edge or edge.kind != EdgeKind.BIT_SELECT:
                continue
            dst_node = self.graph.get_node(dst)
            if dst_node and dst_node.kind.name in _liftable:
                # 位节点提升时把自己的位索引带下去（父总线按位过滤切片）
                own_bit = self._bit_index_of(signal_id)
                self._trace_drivers_recursive(dst, drivers, seen_ids, current_depth + 1,
                                              max_depth, allow_cross_module,
                                              bit_filter=own_bit)
                if drivers:
                    break

    # [iter_294 / PLAN P6.1] 表达式运算符 → 位依赖规则
    _EXPR_SAME_INDEX = frozenset({
        "BinaryAnd", "BinaryOr", "BinaryXor", "BinaryXnor",
        "And", "Or", "Xor", "Xnor",
        "Not", "BitwiseNot", "LogicalNot", "UnaryBitwiseNot",
        # [iter_295 / PLAN P7.1] 直接拷贝 assign y = a（无 op 元数据）
        "DirectCopy",
        # [iter_306 / PLAN P13.5] 三元分支（c ? a : b 的 a/b 边）
        "TernaryBranch",
    })
    _EXPR_PREFIX = frozenset({
        "Add", "Subtract", "Multiply", "Power", "UnaryMinus", "UnaryPlus",
    })
    _EXPR_SHIFT = frozenset({
        "LogicalShiftLeft", "LogicalShiftRight",
        "ArithmeticShiftLeft", "ArithmeticShiftRight",
    })

    def _bit_base(self, node_id: str) -> str:
        """`top.a[7:4]` / `top.a[3]` → `top.a`；普通总线/array 元素原样返回。"""
        import re as _re

        node = self.graph.get_node(node_id)
        if node is not None and (node.extra or {}).get("array_element"):
            return node_id  # mem[1] 是完整元素，`[1]` 不是位索引
        m = _re.match(r"^(.*)\[\d+(?::\d+)?\]$", node_id)
        return m.group(1) if m else node_id

    @staticmethod
    def _lsb_offset_to_physical(node, offset: int) -> int:
        """Map an LSB-based bit offset to a declared packed index."""
        width = getattr(node, "width", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            msb, lsb = int(width[0]), int(width[1])
            if msb == lsb:
                return lsb
            return lsb + offset if msb > lsb else lsb - offset
        return offset

    @staticmethod
    def _physical_to_lsb_offset(node, bit: int) -> int:
        """Map a declared packed index to its LSB-based offset."""
        width = getattr(node, "width", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            msb, lsb = int(width[0]), int(width[1])
            if msb == lsb:
                return 0
            return bit - lsb if msb > lsb else lsb - bit
        return bit

    def _slice_is_ascending(self, node) -> bool:
        """Direction of the *parent declaration* (graph normalizes slice bounds)."""
        parent = self.graph.get_node(getattr(node, "parent", "") or "")
        width = getattr(parent, "width", None) if parent is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return int(width[0]) < int(width[1])
        bit_range = getattr(node, "bit_range", None) or ""
        match = __import__("re").match(r"^\[(\d+):(\d+)\]$", bit_range)
        return bool(match and int(match.group(1)) < int(match.group(2)))

    def _dst_ir_bit(self, dst_node, dst_id: str, want_bit: int, ir) -> int:
        """Map a destination query bit onto the IR root's LSB-based offset."""
        if "[" not in dst_id:
            return self._physical_to_lsb_offset(dst_node, want_bit)
        if ir.width == 1:
            return 0
        width = self._node_width(dst_node)
        if width == 1:
            parent = self.graph.get_node(getattr(dst_node, "parent", "") or "")
            pos = getattr(dst_node, "parent_bit_start", None)
            return self._physical_to_lsb_offset(
                parent, pos if pos is not None else want_bit)
        if self._slice_is_ascending(dst_node):
            return (width or ir.width or 1) - 1 - want_bit
        return want_bit

    @staticmethod
    def _node_width(node) -> int | None:
        w = getattr(node, "width", None)
        if isinstance(w, (tuple, list)) and len(w) >= 2:
            try:
                return abs(int(w[0]) - int(w[1])) + 1
            except (TypeError, ValueError):
                return None
        return None

    @staticmethod
    def _parse_const_token(token: str) -> tuple[int, int, bool] | None:
        """[iter_296/297] 解析常量字面量 → (value, width, signed)。

        支持 `4'hF` / `8'd255` / `4'b1010` / `3'o7` / `4'shF`（有符号）/
        `'0` / `'1` / 无宽度十进制（32 位）。signed 影响加宽时的扩展位。
        """
        import re as _re

        tok = (token or "").strip().replace("_", "")
        m = _re.match(r"^(-?)(\d+)'([sS]?)([bodhBODH])(-?[0-9a-fA-F]+)$", tok)
        if m:
            neg = m.group(1) == "-"
            width = int(m.group(2))
            signed = bool(m.group(3)) or neg
            base = {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(4).lower()]
            digits = m.group(5)
            if digits.startswith("-"):
                neg = not neg
                digits = digits[1:]
            try:
                value = int(digits, base)
            except ValueError:
                return None
            if neg:
                value = (-value) & ((1 << max(width, 1)) - 1)
            return value, width, signed
        m = _re.match(r"^'([01])$", tok)
        if m:
            return (0, 32, False) if m.group(1) == "0" else ((1 << 32) - 1, 32, False)
        m = _re.match(r"^(\d+)$", tok)
        if m:
            return int(m.group(1)), 32, False
        return None

    @staticmethod
    def _const_bit_id(value: int, width: int, pos: int, signed: bool = False) -> str:
        """常量第 `pos` 位的节点 id；越界时 signed → 符号位，否则 1'b0。"""
        if pos < 0:
            return "1'b0"
        if pos >= width:
            if signed and width > 0:
                return f"1'b{(value >> (width - 1)) & 1}"
            return "1'b0"
        return f"1'b{(value >> pos) & 1}"

    def _literal_bits_at(self, node_id: str, bit: int) -> list[str]:
        """[iter_296 / PLAN P8.1] 目标位依赖的**字面量位**（常量没有源边）。

        处理两类表达式：
          - 拼接里的字面量段：`{a, 4'h0}` → s[1] 依赖 1'b0
          - 位运算里的单个常量操作数：`a & 4'hF` → s[1] 依赖 1'b1
        """
        import re as _re

        node = self.graph.get_node(node_id)
        if node is None:
            return []
        out = []
        for src in self.graph.predecessors(node_id):
            edge = self.graph.get_edge(src, node_id)
            if edge is None or edge.kind != EdgeKind.DRIVER:
                continue
            expr = (getattr(edge, "expression", "") or "").strip()
            if expr.startswith("{") and expr.endswith("}"):
                items = self._concat_items(edge, node_id)
                if not items:
                    continue
                for item in items:
                    if (item.get("literal")
                            and item["start"] <= bit < item["start"] + item["width"]):
                        # 拼接内字面量自决定宽度：不做符号扩展（SV 语义）
                        out.append(self._const_bit_id(
                            item["value"], item["width"], bit - item["start"]))
                continue
            if _re.search(r"[&|^]", expr) and not _re.search(r"&&|\|\|", expr):
                toks = _re.findall(r"-?\d+'[sS]?[bdhoBDHO][0-9a-fA-F_]+", expr)
                if len(toks) == 1:
                    parsed = self._parse_const_token(toks[0])
                    if parsed is not None:
                        out.append(self._const_bit_id(parsed[0], parsed[1], bit, parsed[2]))
        return out

    def _node_any(self, node_id: str):
        """图节点或**虚拟常量位节点**（查询层临时节点，不写图）。"""
        node = self.graph.get_node(node_id)
        if node is not None:
            return node
        import re as _re

        if _re.match(r"^1'b[01]$", node_id):
            return TraceNode(id=node_id, name=node_id, module="",
                             kind=NodeKind.CONST, width=(0, 0))
        return None

    def _const_node_bits(self, node_id: str, expression: str = ""):
        """CONST 节点 → (value, width, signed)；非 CONST/不可解析 → None。

        图里的常量 id 会被规范化为无符号二进制（`4'shF` → `4'b1111`），
        所以优先用**边的原始表达式**（若它本身就是一个字面量）恢复 signed。
        """
        node = self.graph.get_node(node_id)
        if node is None or node.kind != NodeKind.CONST:
            return None
        expr = (expression or "").strip()
        if expr:
            parsed = self._parse_const_token(expr)
            if parsed is not None:
                return parsed
        parsed = self._parse_const_token(node.id)
        if parsed is None:
            parsed = self._parse_const_token(getattr(node, "name", "") or "")
        return parsed

    @staticmethod
    def _is_ternary_branch_edge(edge, src_info) -> bool:
        """[iter_306 / PLAN P13.5] `c ? a : b` 的分支操作数边（不是条件边）。

        条件存在 + 表达式含 `?:` + 源 op 为空 + 源名字出现在 `?` 之后的分支部分。
        """
        expr = (getattr(edge, "expression", "") or "")
        if not getattr(edge, "condition", "") or "?" not in expr or ":" not in expr:
            return False
        if src_info is None or (getattr(src_info, "op", "") or "").strip():
            return False
        name = getattr(src_info, "signal", "") or ""
        if not name:
            return False
        import re as _re

        after_q = expr.split("?", 1)[1]
        return _re.search(r"\b" + _re.escape(name) + r"\b", after_q) is not None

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
        if (self._node_width(node) == 1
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
        if self._node_width(node) == 1 and node.parent_bit_start is not None:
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

    def _concat_items(self, edge, dst_id: str):
        """[iter_295 / PLAN P7.2] 解析 `{a, b[3:0], ...}` 的位段布局。

        返回 [{name, base, lo, width, start}]（start = 在 dst 中的起始位，
        LSB 对齐：最右操作数占 start=0）；无法解析（字面量/嵌套/未知宽度）→ None。
        """
        import re as _re

        expr = (getattr(edge, "expression", "") or "").strip()
        if not (expr.startswith("{") and expr.endswith("}")):
            return None
        body = expr[1:-1]
        if "{" in body or "}" in body:
            return None  # 嵌套拼接：v1 不处理
        parts = [p.strip() for p in body.split(",")]
        module = dst_id.rsplit(".", 1)[0] if "." in dst_id else ""

        items = []
        for part in parts:
            lit = self._parse_const_token(part)
            if lit is not None:
                value, width, signed = lit
                items.append({"name": None, "literal": True, "value": value,
                              "signed": signed, "base": None, "lo": 0, "width": width})
                continue
            m = _re.match(r"^([A-Za-z_]\w*)(?:\[(\d+)(?::(\d+))?\])?$", part)
            if not m:
                return None  # 其他表达式：不处理（避免猜宽度）
            name, hi_s, lo_s = m.group(1), m.group(2), m.group(3)
            full = f"{module}.{name}" if module else name
            if full not in self.graph.nodes():
                full = edge.src if edge.src.rsplit(".", 1)[-1] == name else None
            if full is None or full not in self.graph.nodes():
                return None
            if hi_s is None:
                lo, width = 0, self._node_width(self.graph.get_node(full))
            elif lo_s is None:
                lo, width = int(hi_s), 1
            else:
                hi, lo = int(hi_s), int(lo_s)
                lo, width = min(hi, lo), abs(hi - lo) + 1
            if not width:
                return None
            items.append({"name": name, "literal": False, "value": None,
                          "base": full, "lo": lo, "width": width})

        start = 0
        for item in reversed(items):  # 最右操作数在低位
            item["start"] = start
            start += item["width"]
        return items

    @staticmethod
    def _direct_copy_op(edge) -> str | None:
        """[iter_295 / PLAN P7.1] 无运算符但表达式就是源信号本身 → 直接拷贝。

        `assign y = a;` 的 DRIVER 边没有 `source.op`，但 `expression == "a"`
        （源短名）。这种边可以安全地按同索引做位映射。
        """
        expr = (getattr(edge, "expression", "") or "").strip()
        if not expr:
            return None
        short = edge.src.rsplit(".", 1)[-1]
        return "DirectCopy" if expr == short else None

    def _has_array_endpoint(self, edge) -> bool:
        for endpoint in (getattr(edge, "src", ""), getattr(edge, "dst", "")):
            node = self.graph.get_node(endpoint)
            if node is not None and (node.extra or {}).get("array_element"):
                return True
        return False

    def _edge_expression_ir(self, edge):
        eid = getattr(edge, "expr_id", "")
        if not eid:
            return None
        store = getattr(self.graph, "expression_store", None)
        if store is None:
            return None
        try:
            expr = store.get(eid)
        except KeyError:
            return None
        # Constant-only expressions still need the legacy constant/sign
        # extension path; IR bit mapping does not encode constant bits yet.
        if self._has_array_endpoint(edge):
            return None
        node = expr
        while node.op == "Cast" and node.children:
            node = node.children[0]
        # P198.5/P198.9/P198.11: shifts plus parity-proven Slice/Cast/Ternary/Concat.
        # Array-element endpoints stay legacy.
        if node.op not in ("ShiftLeft", "ShiftRight", "ShiftLeftArithmetic",
                           "ShiftRightArithmetic", "Slice", "Cast", "Ternary",
                           "Concat"):
            return None
        return expr

    def _expr_source_bits(self, edge, dst_id: str, want_bit: int) -> list[str] | None:
        """[iter_294 / PLAN P6.1] `s[i]` 依赖的**操作数位节点 id** 列表。

        `want_bit` 是**父总线内的绝对位索引**（位节点 s[3] → 3）。
        来源是总线时用绝对位；来源本身是位/切片节点时用节点内相对位。

        返回:
          - `None`  = 该运算符不做逐位映射（调用方回落总线）
          - `[]`    = 已知该位不依赖此操作数（如移位越界，直接跳过）
          - `[id…]` = 候选操作数位（可能不在图里，调用方过滤）
        """
        src_info = getattr(edge, "source", None)
        src_node = self.graph.get_node(edge.src)
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = self._node_width(dst_node) or 1
        src_w = self._node_width(src_node) or dst_w

        ir = self._edge_expression_ir(edge)
        if ir is not None:
            from ..bit_mapping import output_source_bits
            ir_bit = self._dst_ir_bit(dst_node, dst_id, want_bit, ir)
            mapped = output_source_bits(ir, ir_bit, edge.src)
            if mapped is None:
                return None  # IR exists: unknown must not fall back to legacy
            base = self._bit_base(edge.src)
            if "[" in edge.src:
                return [f"{base}[{b.bit}]" for b in mapped]
            return [f"{base}[{self._lsb_offset_to_physical(src_node, b.bit)}]"
                    for b in mapped]

        abs_pos = want_bit
        rel_pos = self._rel_bit(dst_id, want_bit)
        base = self._bit_base(edge.src)

        # 常量源：按位返回值位（常量边可能没有 source 元数据）
        const = self._const_node_bits(edge.src, getattr(edge, "expression", "") or "")
        if const is not None:
            value, cwidth, csigned = const
            if cwidth <= 0:
                cwidth = max(1, src_w or dst_w)
            # 目标是位/切片节点时用节点内相对位（y[3] ← 1'b1 的位索引是 0）
            pos = abs_pos
            if dst_w == 1 or ("[" in dst_id and dst_w > 1):
                pos = self._rel_bit(dst_id, abs_pos)
            return [self._const_bit_id(value, cwidth, pos, csigned)]

        if src_info is None:
            return None
        op = (getattr(src_info, "op", "") or "").strip()
        if not op:
            op = self._direct_copy_op(edge)
            if op is None:
                if self._is_ternary_branch_edge(edge, src_info):
                    op = "TernaryBranch"
                else:
                    return None

        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        src_is_bus = ("[" not in edge.src) or src_array
        # [iter_297 / PLAN P9.2] 目标是位/切片节点时用节点内相对位（1 位源的广播：
        # clk → out[i] 的位索引是 0，而不是 i；否则会被误判成"加宽零扩展"）
        pos = rel_pos if "[" in dst_id else abs_pos

        if (not src_array and src_info.bit_start is not None
                and src_info.bit_end is not None):
            lo = min(int(src_info.bit_start), int(src_info.bit_end))
            hi = max(int(src_info.bit_start), int(src_info.bit_end))
        else:
            lo, hi = 0, max(0, (src_w or 1) - 1)

        # 拼接表达式优先（操作数边可能是 op=Slice/Concat，expr 以 '{' 开头）
        items = self._concat_items(edge, dst_id)
        if items is not None:
            src_name = getattr(src_info, "signal", "") or ""
            dst_is_slice = "[" in dst_id and dst_w > 1
            pos = self._rel_bit(dst_id, abs_pos) if dst_is_slice else abs_pos
            for item in items:
                if item.get("literal"):
                    if item["start"] <= pos < item["start"] + item["width"]:
                        return [self._const_bit_id(item["value"], item["width"],
                                                   pos - item["start"])]
                    continue
                if item["name"] != src_name:
                    continue
                if not (item["start"] <= pos < item["start"] + item["width"]):
                    return []
                if item["width"] == 1:
                    return [f"{item['base']}[{item['lo']}]"]
                r = pos - item["start"]
                return [f"{item['base']}[{item['lo'] + r}]"]
            return None

        if op in self._EXPR_SAME_INDEX:
            if op == "TernaryBranch" and src_w != dst_w:
                return None
            # [iter_296 / PLAN P8.2] `a & 4'hF` 的高位：常量无符号零扩展 → 该位恒 0，
            # 信号操作数不是依赖（否则会像"污染"一样高估）。
            if op == "BinaryAnd":
                import re as _re

                toks = _re.findall(r"\d+'[sS]?[bdhoBDHO][0-9a-fA-F_]+",
                                   getattr(edge, "expression", "") or "")
                for tok in toks:
                    parsed = self._parse_const_token(tok)
                    # 只有**无符号**常量的零扩展才是恒 0；有符号常量符号扩展后仍依赖信号
                    if parsed is not None and not parsed[2] and parsed[1] <= pos:
                        return []
            if src_w == 1:
                return [f"{base}[{lo}]"]
            bit = lo + pos
            if bit > hi:
                # [iter_297 / PLAN P9.2] 加宽：signed 源 → 符号位；unsigned → 恒 0
                signed = src_is_bus and bool(getattr(src_node, "is_signed", False))
                if signed and hi >= 0:
                    return [f"{base}[{hi}]"]
                return ["1'b0"]
            return [f"{base}[{bit}]"]

        if op in self._EXPR_PREFIX:
            if src_w == 1:
                return [f"{base}[{lo}]"]
            top = min(hi, lo + pos)
            return [f"{base}[{b}]" for b in range(lo, top + 1)]

        if op in self._EXPR_SHIFT:
            k = getattr(src_info, "shift_amount", None)
            if k is None:
                return None
            left = op in ("LogicalShiftLeft", "ArithmeticShiftLeft")
            bit = pos - k if left else pos + k
            if bit < lo or bit > hi:
                return []
            return [f"{base}[{bit}]"]

        if op == "Slice":
            bit = lo + rel_pos
            if bit > hi:
                return []
            return [f"{base}[{bit}]"]

        if op == "Concat":
            items = self._concat_items(edge, dst_id)
            if items is None:
                return None
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                if not (item["start"] <= abs_pos < item["start"] + item["width"]):
                    return []  # 该位属于别的操作数（无依赖）
                r = abs_pos - item["start"]
                return [f"{item['base']}[{item['lo'] + r}]"]
            return None

        return None

    def _expr_dst_bits(self, edge, src_bit: int) -> list[str] | None:
        """[iter_294 / PLAN P6.2] `a[j]` 影响的**结果位节点 id** 列表（fanout 方向）。

        `src_bit` 是源信号在父总线内的绝对位索引；源本身是位/切片时用相对位。

        None = 该运算符不做逐位映射；[] = 已知不影响任何位（移位越界）；
        [id…] = 候选结果位（可能不在图里）。
        """
        dst_id = edge.dst
        if "[" in dst_id:
            return None
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = self._node_width(dst_node) or 0
        ir = self._edge_expression_ir(edge)
        if ir is not None:
            from ..bit_mapping import input_output_bits
            src_node = self.graph.get_node(edge.src)
            if src_node is not None and "[" not in edge.src:
                ir_bit = self._physical_to_lsb_offset(src_node, src_bit)
            else:
                ir_bit = src_bit
            mapped = input_output_bits(ir, edge.src, ir_bit)
            if mapped is None:
                return None
            return [f"{dst_id}[{self._lsb_offset_to_physical(dst_node, b)}]"
                    for b in mapped if 0 <= b < dst_w]

        src_info = getattr(edge, "source", None)
        if src_info is None:
            return None
        op = (getattr(src_info, "op", "") or "").strip()
        if not op:
            op = self._direct_copy_op(edge)
            if op is None:
                if self._is_ternary_branch_edge(edge, src_info):
                    op = "TernaryBranch"
                else:
                    return None
        dst_id = edge.dst
        if "[" in dst_id:
            return None
        dst_node = self.graph.get_node(dst_id)
        if dst_node is None:
            return None
        dst_w = self._node_width(dst_node) or 0
        src_node = self.graph.get_node(edge.src)
        src_w = self._node_width(src_node) or dst_w

        abs_pos = src_bit
        rel_pos = self._rel_bit(edge.src, src_bit)
        src_array = bool(src_node is not None
                         and (src_node.extra or {}).get("array_element"))
        src_is_bus = ("[" not in edge.src) or src_array
        pos = abs_pos if src_is_bus else rel_pos

        items = self._concat_items(edge, dst_id)
        if items is not None:
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                if item["width"] == 1:
                    bit = item["start"]
                else:
                    r = pos
                    if not (0 <= r < item["width"]):
                        return []
                    bit = item["start"] + r
                if bit < 0 or bit >= dst_w:
                    return []
                return [f"{dst_id}[{bit}]"]
            return None

        if op in self._EXPR_SAME_INDEX:
            if op == "TernaryBranch" and src_w != dst_w:
                return None
            bit = 0 if src_w == 1 else pos
            if bit < 0 or bit >= dst_w:
                return []
            # [iter_297 / PLAN P9.2] signed 源的符号位驱动所有扩展高位
            signed = src_is_bus and bool(getattr(src_node, "is_signed", False))
            if signed and dst_w > src_w and bit == src_w - 1:
                return [f"{dst_id}[{b}]" for b in range(bit, dst_w)]
            return [f"{dst_id}[{bit}]"]

        if op in self._EXPR_PREFIX:
            start = max(0, pos)
            return [f"{dst_id}[{b}]" for b in range(start, dst_w)]

        if op in self._EXPR_SHIFT:
            k = getattr(src_info, "shift_amount", None)
            if k is None:
                return None
            left = op in ("LogicalShiftLeft", "ArithmeticShiftLeft")
            bit = pos + k if left else pos - k
            if bit < 0 or bit >= dst_w:
                return []
            return [f"{dst_id}[{bit}]"]

        if op == "Slice":
            bit = rel_pos
            if bit < 0 or bit >= dst_w:
                return []
            return [f"{dst_id}[{bit}]"]

        if op == "Concat":
            items = self._concat_items(edge, dst_id)
            if items is None:
                return None
            src_name = getattr(src_info, "signal", "") or ""
            for item in items:
                if item["name"] != src_name:
                    continue
                r = src_bit - item["lo"]
                if not (0 <= r < item["width"]):
                    return []
                bit = item["start"] + r
                if bit < 0 or bit >= dst_w:
                    return []
                return [f"{dst_id}[{bit}]"]
            return None

        return None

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
        import re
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
        import re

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

    def _trace_parent_bit_drivers(self, signal_id, drivers, seen_ids,
                                  current_depth, max_depth, allow_cross_module):
        """[iter_295 / PLAN P7.1] 位节点：父总线上的驱动按位映射后并入。

        用于多驱动/位覆盖（`assign y = a; assign y[3] = 1'b1;`）：
        位节点 y[3] 已有自己的驱动，F2 不会提升到父总线，但 y 的总线拷贝
        仍然是 y[3] 的一个（同索引）驱动。
        """
        bit = self._bit_index_of(signal_id)
        if bit is None:
            return
        # [P198.10c] If this bit already has a precise direct driver from a
        # part-select aggregate, the aggregate edge is a duplicate, not an
        # additional multi-driver. Bus-copy parents (no slice) keep the old
        # multi-driver behavior.
        for psrc, pedge in self._parent_driver_sources(signal_id):
            if "[" in psrc and ":" in psrc:
                continue  # part-select aggregate duplicates the precise bit edge
            # 父总线边的 dst 是总线本身；位位置用绝对索引（y[1] → 1）
            mapped = self._expr_source_bits(pedge, pedge.dst, bit)
            if mapped is None:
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
        for src, dst in self._incoming_pairs(signal_id):
            if dst == signal_id:
                _edges = self.graph.get_edges(src, dst)
                if not any(e.kind in DATA_EDGE_KINDS for e in _edges):
                    continue
                _edge = next((e for e in _edges if e.kind == EdgeKind.DRIVER),
                             _edges[0])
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
                # [iter_294 / PLAN P6.1] 位查询的直接驱动也按运算符映射到操作数位
                want_bit = self._bit_index_of(signal_id)
                if want_bit is not None:
                    edge = _edge
                    if edge is not None and edge.kind == EdgeKind.DRIVER:
                        mapped = self._expr_source_bits(edge, signal_id, want_bit)
                        if mapped is not None:
                            existing = [self.graph.get_node(m) for m in mapped
                                        if m in self.graph.nodes()]
                            existing = [n for n in existing if n is not None]
                            if existing:
                                for n in existing:
                                    if n.id not in {d.id for d in drivers}:
                                        drivers.append(n)
                            else:
                                node = self.graph.get_node(src)
                                if node and self._in_scope(node.id, scope_prefix):
                                    drivers.append(node)
                            continue
                node = self.graph.get_node(src)
                if node and self._in_scope(node.id, scope_prefix):
                    drivers.append(node)

        # [iter_294 / PLAN P6.1] 位节点：父总线上的表达式驱动按位映射
        want_bit = self._bit_index_of(signal_id)
        if want_bit is not None:
            for psrc, pedge in self._parent_driver_sources(signal_id):
                if "[" in psrc and ":" in psrc:
                    continue  # precise bit edge already carries this part-select
                mapped = self._expr_source_bits(pedge, pedge.dst, want_bit)
                if mapped is None:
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
        import re
        m = re.match(r"^(.*)\[\d+\]$", signal_id)
        if not m:
            return None
        base = m.group(1)
        return base if base in self.graph.nodes() else None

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
        """Trace signal fanout (loads driven by this signal)

        Args:
            signal: signal name
            module: module name (optional, for relative paths)
            depth: 1=direct loads only, N=recursive N levels, None=recursive all
            include_clock: [Req-12 Issue 19] True 时包含 CLOCK 边 (sensitivity list)
            include_reset: [Req-12 Issue 19] True 时包含 RESET 边
            include_control: [Req-12 Issue 19] True 时包含 CONTROL 边 (always 块引用)
            include_conditional: [FIX 2026-08-21 Plan B Step 2] True 时包含 BRANCH_* / CASE_*
                边 (conditional/case 表达式分支), 让 trace 能看到 ?:/case 的两个分支.

        默认只走 DRIVER + CONNECTION 边. 要看全部边, 用 visualize graph.
        """
        # [iter_331 / PLAN P35.1] 图构建器当前不产生 CONTROL 边。
        # 旧实现 allowed_kinds.add(EdgeKind.CONTROL) 会直接 AttributeError；
        # 按“失败显式”原则报 unsupported，而不是静默忽略或伪造边。
        if include_control:
            raise ValueError(
                "include_control is unsupported: graph builder emits no CONTROL edges; "
                "use include_conditional (Python API) or `graph subgraph --edge-kinds branch` for branch conditions"
            )
        signal_id = self.make_id(signal, module)
        # [iter_294 / PLAN P6.2] 记录原始位索引：lift/回退到总线后仍按位映射表达式负载
        _orig_bit = self._bit_index_of(signal_id)
        signal_id = self._lift_missing_bit(signal_id)
        if signal_id is None:
            return []
        # [iter_300 / PLAN P12] packed 成员位：先换到聚合位，避免 _load_bus_fallback
        # 把成员位当成"父总线的同位"（p.a[1] 会错误落到 p[1] 而不是 p[5]）
        _member_top = (self._packed_top_bit(signal_id, _orig_bit)
                       if _orig_bit is not None else None)
        if _member_top is None:
            # [iter_292 / PLAN P5.6 F5] 位节点存在但**没有任何 load 边**时，回退父总线：
            # 与 fanin 的 F2 对称（位节点可能只是切片展开产物，真实负载挂在总线上）。
            signal_id = self._load_bus_fallback(signal_id)
        # [ADD 2026-06-11 Req-12] 计算要包含的边类型
        allowed_kinds = set(DATA_EDGE_KINDS)
        if include_clock:
            allowed_kinds.add(EdgeKind.CLOCK)
        if include_reset:
            allowed_kinds.add(EdgeKind.RESET)
        # [FIX 2026-08-21 Plan B Step 2] 包含 conditional branches (?: / case)
        if include_conditional:
            allowed_kinds.update(CONDITIONAL_EDGE_KINDS)
        # [iter_240] 作用域: 指定了 module (限定查询) → 不跨模块边界, 只答该模块内
        allow_cross = (module is None) if allow_cross_module is None else allow_cross_module
        scope_prefix = self._scope_prefix_for(signal_id, allow_cross)
        # depth=1 用 _find_loads 过滤
        # [iter_300 / PLAN P12] packed 成员位：聚合位 p[5] 的负载也要并入
        extra = []
        extra_seen = set()
        top = _member_top
        if top is not None:
            t_id, t_bit = top
            # [iter_305 / PLAN P13.4] 聚合位的负载既可能在总线上（整总线拷贝），
            # 也可能挂在位子节点上（`assign y[9]=o[9]`）；两者都要并入。
            targets = [t_id]
            bit_child = f"{t_id}[{t_bit}]"
            if bit_child in self.graph.nodes() and bit_child != t_id:
                targets.append(bit_child)
            for target in targets:
                if depth == 1:
                    got = self._find_loads(
                        target, allowed_kinds=allowed_kinds,
                        allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                        bit_index=t_bit)
                else:
                    got = self._collect_all_loads(
                        target, max_depth=depth, allowed_kinds=allowed_kinds,
                        allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                        bit_index=t_bit)
                for n in got:
                    if n.id not in extra_seen:
                        extra.append(n)
                        extra_seen.add(n.id)

        def _merge(main):
            seen = {n.id for n in main}
            for n in extra:
                if n.id not in seen:
                    main.append(n)
                    seen.add(n.id)
            return main

        if depth == 1:
            return _merge(self._find_loads(
                signal_id, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=_orig_bit))
        return _merge(self._collect_all_loads(
            signal_id, max_depth=depth, allowed_kinds=allowed_kinds,
            allow_cross_module=allow_cross, scope_prefix=scope_prefix,
            bit_index=_orig_bit))

    def trace_fanin(self, signal: str, module: str = None, depth: int | None = None,
                    allow_cross_module: bool | None = None,
                    include_clock: bool = False,
                    include_reset: bool = False,
                    include_control: bool = False) -> list[TraceNode]:
        """Trace signal fanin (drivers of this signal)

        Args:
            signal: signal name
            module: module name (optional, for relative paths)
            depth: 1=direct drivers only, N=recursive N levels, None=recursive all
            include_clock/include_reset: include direct CLOCK/RESET sensitivity edges
            include_control: unsupported (no CONTROL edges are emitted)
        """
        if include_control:
            raise ValueError(
                "include_control is unsupported: graph builder emits no CONTROL edges; "
                "use include_conditional (Python API) or `graph subgraph --edge-kinds branch` for branch conditions"
            )
        signal_id = self.make_id(signal, module)
        # [iter_240] 作用域同上 (显式覆盖优先: 内部调用已传完整 id, 不能再按 module 推导)
        allow_cross = (module is None) if allow_cross_module is None else allow_cross_module
        scope_prefix = self._scope_prefix_for(signal_id, allow_cross)
        if depth == 1:
            result = self._find_drivers(signal_id, allow_cross_module=allow_cross,
                                        scope_prefix=scope_prefix)
        else:
            result = self._collect_all_drivers(signal_id, max_depth=depth,
                                               allow_cross_module=allow_cross,
                                               scope_prefix=scope_prefix)
        self._append_control_drivers(signal_id, result, include_clock, include_reset)
        return result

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

    def _driver_full_expression(self, node, edge) -> str:
        if edge is None:
            full = self._resolve_full_expression(node.id)
            if full:
                return full
            if node.id.startswith("4'b") or node.id.startswith("1'b"):
                return node.id
            return ""
        expression = edge.expression
        if expression == node.id or expression.startswith(node.id + "["):
            return self._resolve_full_expression(node.id) or expression
        return expression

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

    def trace_fanin_detailed(self, signal: str, module: str = None, depth: int | None = None,
                             allow_cross_module: bool | None = None) -> list[DriverInfo]:
        """[方案C] Trace signal fanin with detailed driver information

        返回 DriverInfo 列表,包含 condition, clock_domain 等详细信息

        Args:
            signal: signal name
            module: module name (optional, for relative paths)
            depth: 1=direct drivers only, N=recursive N levels, None=recursive all

        Returns:
            List[DriverInfo] - 驱动信息列表
        """
        signal_id = self.make_id(signal, module)

        # 获取所有驱动节点 (作用域透传: None = 按 module 推导)
        driver_nodes = self.trace_fanin(signal_id, depth=depth,
                                        allow_cross_module=allow_cross_module)

        # 构建 driver_id -> DriverInfo 的映射
        driver_infos = []
        seen_ids = set()

        for node in driver_nodes:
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
                distance=1,  # TODO: 计算实际距离
                # expression 仍通过 _resolve_full_expression 获得，优先 source
                _expression_override=expression if not (edge and edge.source) else "",
                target_signal=signal_id,  # [P3-6] 目标信号用于组装完整语句
            )
            # [Plan F2.4.2 2026-08-13] 从 graph._expr_trees 注入结构化 driver 表达式
            # tree_key 格式 = {module_name}.{lhs_name}, 跟 signal_id 完全一致
            # (driver_extractor._store_expr_tree 验证). 如果 graph 没有 _expr_trees 或
            # 该 signal 不在表里, 保持 None (向后兼容).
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

        # [P3-3] 补全缺失的 clock_domain：通过后继节点的 CLOCK 边反推
        if signal_id in self.graph:
            self._infer_clock_reset_for_drivers(signal_id, driver_infos)

        return driver_infos

    def _infer_clock_reset_for_drivers(self, signal_id: str, driver_infos: list[DriverInfo]):
        """ "通过后继节点的 CLOCK/RESET 边反推时钟和复位信息

        如果 DriverInfo 的 clock_domain 为空，通过检查 signal_id 的后继节点
        的 CLOCK/RESET 边来推断时钟域信息。

        Args:
            signal_id: 信号 ID
            driver_infos: DriverInfo 列表 (inout，会被修改)
        """
        # 查找 signal_id 的后继节点的时钟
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

        # 更新所有 clock_domain 为空的 DriverInfo
        for di in driver_infos:
            if not di.clock_domain and inferred_clock:
                di.clock_domain = inferred_clock
            if not di.reset_condition and inferred_reset:
                di.reset_condition = inferred_reset

    def _resolve_full_expression(self, signal_id: str) -> str:
        """递归解析完整表达式

        如果 signal_id 被另一个信号驱动,查找该信号的完整表达式。
        例如: sreg_q 驱动源是 sreg_d,sreg_d 的完整表达式是 {rx, sreg_q[10:1]}

        Args:
            signal_id: 信号 ID

        Returns:
            完整表达式字符串,如果找不到则返回空
        """
        # 避免递归循环
        visited = set()
        return self._resolve_expr_recursive(signal_id, visited)

    def _resolve_expr_recursive(self, signal_id: str, visited: set) -> str:
        """递归解析表达式 (内部方法)"""
        if signal_id in visited or signal_id.startswith(tuple("0123456789")):
            return ""
        visited.add(signal_id)

        # 查找驱动这个信号的边
        for src in self.graph.predecessors(signal_id):
            dst = signal_id
            if dst == signal_id:
                edge = self.graph.get_edge(src, dst)
                if edge and edge.kind.name == "DRIVER":
                    expr = edge.expression if edge else ""

                    # 如果是占位符表达式 (来自 graph_builder 的 str(rhs_expr))
                    # 尝试递归查找更完整的表达式
                    if "Expression(" in expr or expr == src:
                        if expr == src:
                            # expression 等于 src,继续递归查找更完整的表达式
                            recursive_expr = self._resolve_expr_recursive(src, visited)
                            if recursive_expr and "Expression(" not in recursive_expr:
                                return recursive_expr
                        # 如果找不到更好的,返回原 expression
                        return expr

                    # 如果 expression 不是字面量,直接返回
                    if expr and not expr.startswith(tuple("0123456789\"'")):
                        return expr
                    return expr
        return ""

    def trace_detailed(self, signal: str, module: str = None) -> DriverChain:
        """[方案C] Trace signal with detailed driver information

        返回带详细驱动信息的 SignalChain

        Args:
            signal: signal name
            module: module name (optional, for relative paths)

        Returns:
            DriverChain - 包含 DriverInfo 列表
        """
        signal_id = self.make_id(signal, module)

        in_graph = signal_id in self.graph.nodes()
        if not in_graph and not self._bit_in_bus_range(signal_id):
            return DriverChain(root=signal_id, drivers=[], loads=[],
                               confidence="uncertain")

        # [iter_240] 作用域透传 (trace_detailed 也接受 module)
        allow_cross = module is None
        driver_infos = self.trace_fanin_detailed(signal_id, allow_cross_module=allow_cross)
        loads = (self._find_loads(signal_id, allow_cross_module=allow_cross)
                 if in_graph else [])

        confidence = self._confidence(
            signal_id, [d.node for d in driver_infos])

        return DriverChain(root=signal_id, drivers=driver_infos, loads=loads, confidence=confidence)
