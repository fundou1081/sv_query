import logging

# ==============================================================================
# query_signal.py - Simplified Signal Query
# ==============================================================================
from dataclasses import dataclass

from ..graph.contracts import CONDITIONAL_EDGE_KINDS, DATA_EDGE_KINDS
from ..graph.models import DriverInfo, EdgeKind, NodeKind, SignalGraph, TraceNode
from .endpoint_fallback import (
    EndpointFallback,
    ambiguous_bit,
    typed_bit_drivers,
    typed_bit_loads,
)
from .signal_traversal import SignalTraversal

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


class SignalTracer(SignalTraversal):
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
        # P213.4.1: explicit metadata for the last typed-endpoint fallback.
        self.last_endpoint_fallback: EndpointFallback | None = None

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

    def _typed_bit_load_fallback(self, signal_id: str, orig_bit: int | None,
                                 depth: int | None) -> list[TraceNode] | None:
        if orig_bit is None or depth != 1:
            return None
        typed = typed_bit_loads(self.graph, signal_id)
        if typed is None:
            return None
        self.last_endpoint_fallback = typed
        return list(typed.nodes)

    def _typed_bit_driver_fallback(self, signal_id: str,
                                   depth: int | None) -> list[TraceNode] | None:
        if depth != 1:
            return None
        typed = typed_bit_drivers(self.graph, signal_id)
        if typed is not None:
            self.last_endpoint_fallback = typed
            return list(typed.nodes)
        if self._bit_index_of(signal_id) is not None:
            self.last_endpoint_fallback = ambiguous_bit(self.graph, signal_id)
        return None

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
        self.last_endpoint_fallback = None
        signal_id = self.make_id(signal, module)
        # [iter_294 / PLAN P6.2] 记录原始位索引：lift/回退到总线后仍按位映射表达式负载
        _orig_bit = self._bit_index_of(signal_id)
        signal_id = self._lift_missing_bit(signal_id)
        if signal_id is None:
            return []
        # [iter_300 / PLAN P12] packed 成员位：先换到聚合位，避免 _load_bus_fallback
        # 把成员位当成"父总线的同位"（p.a[1] 会错误落到 p[1] 而不是 p[5]）
        typed_loads = self._typed_bit_load_fallback(signal_id, _orig_bit, depth)
        if typed_loads is not None:
            return typed_loads
        _member_top = (self._packed_top_bit(signal_id, _orig_bit)
                       if _orig_bit is not None else None)
        if _member_top is None:
            # [iter_292 / PLAN P5.6 F5] 位节点存在但**没有任何 load 边**时，回退父总线：
            # 与 fanin 的 F2 对称（位节点可能只是切片展开产物，真实负载挂在总线上）。
            signal_id = self._load_bus_fallback(signal_id)
        signal_id = self._dynamic_element_fallback(signal_id)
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
            main = self._find_loads(
                signal_id, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=_orig_bit)
        else:
            main = self._collect_all_loads(
                signal_id, max_depth=depth, allowed_kinds=allowed_kinds,
                allow_cross_module=allow_cross, scope_prefix=scope_prefix,
                bit_index=_orig_bit)
        result = _merge(main)
        if not result:
            fallback = typed_bit_loads(self.graph, signal_id)
            if fallback is not None:
                self.last_endpoint_fallback = fallback
                result = list(fallback.nodes)
            elif self._bit_index_of(signal_id) is not None:
                self.last_endpoint_fallback = ambiguous_bit(self.graph, signal_id)
        return result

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
        self.last_endpoint_fallback = None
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
        if not result:
            typed = self._typed_bit_driver_fallback(signal_id, depth)
            if typed is not None:
                result = typed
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
