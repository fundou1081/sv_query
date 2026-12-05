# ==============================================================================
# graph_builder.py - Builder Layer
# ==============================================================================

from __future__ import annotations

import logging
import re
from typing import Any

import pyslang

from .._safe import safe_attr, safe_str  # [iter_182]
from .builder.graph_pipeline import GraphPipeline, Stage
from .builder.subroutine_expander import SubroutineExpander
from .connection_extractor import ConnectionExtractor  # [P1 cycle 9b] re-export 保兼容
from .driver_extractor import DriverExtractor  # [P1 cycle 8] re-export 保兼容
from .extractor_models import ExtractorResult  # [P1 cycle 9] 共享 (避免循环 import)
from .graph.contracts import CONTROL_EDGE_KINDS, DATA_EDGE_KINDS
from .graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge, TraceNode
from .semantic_adapter import SemanticAdapter

logger = logging.getLogger(__name__)

# [P1 cycle 9] ExtractorResult 移到了 extractor_models.py
# 这里 re-export 保持向后兼容 (from sv_query.trace.core.graph_builder import ExtractorResult)
__all__ = [
    "ExtractorResult",
    "GraphBuilder",
    "DriverExtractor",
    "ConnectionExtractor",
]

class GraphBuilder:
    def __init__(self, adapter: SemanticAdapter, target_module: str | None = None):
        """[Phase 3 2026-07-11] GraphBuilder + target_module filter.

        Args:
            adapter: SemanticAdapter (semantic AST)
            target_module: [NEW] If set, extractors use this as root_module_name
                           instead of auto-detected first top instance. This ensures
                           instance paths in SignalGraph use user-specified target.
        """
        self.adapter = adapter
        self.target_module = target_module  # [Phase 3]
        # [iter_272] 图**只有实例级**一种模式 (模块定义级路径已删除):
        #   - target_module 给定时: 只建该子树并过滤 (单模块调试)
        #   - 否则: 建所有 top 的实例树 (全设计视图)
        self.graph = SignalGraph()
        self._extractors = {
            "driver": DriverExtractor(adapter),
            "connection": ConnectionExtractor(adapter, root_module_name=target_module),
        }
        # Propagate target_module to other extractors that might need it
        for ext in self._extractors.values():
            if hasattr(ext, 'set_target_module'):
                ext.set_target_module(target_module)
        # SubroutineExpander for function/task call expansion
        self._subroutine_expander = SubroutineExpander(adapter)
        # [FIX] Track struct members for expansion
        # Key: struct variable id (e.g., "module.pkt2")
        # Value: set of member names (e.g., {"addr", "data", "valid"})
        self._struct_members: dict[str, set[str]] = {}
        self._struct_layouts: dict[str, dict[str, tuple[int, int]]] = {}
        # [P198.3] instance paths populated by configure_instances; used to
        # attach expression IR with the same ids as driver edges.
        self._instance_paths: list[tuple[str, object]] = []
        #: Resolved GraphPipeline order for the last build (read-only diagnostics).
        self.stage_order: list[str] = []

    def build(self) -> SignalGraph:
        """建图：extract + 21 个声明式 pass（顺序由 provides/requires 推导）。"""
        pipeline = GraphPipeline([
            Stage(
                "configure_instances",
                self._configure_instance_paths,
                provides={"instances"},
                note="按 target/顶层实例配置 DriverExtractor 的实例路径",
            ),
            Stage(
                "extract_nodes",
                self._extract_all_nodes,
                requires={"instances"},
                provides={"nodes"},
                note="driver/connection extractor 产出节点",
            ),
            Stage(
                "extract_edges",
                self._extract_all_edges,
                requires={"nodes"},
                provides={"edges"},
                note="driver/connection extractor 产出边",
            ),
            Stage(
                "special_signals",
                self._mark_special_signals,
                requires={"nodes", "edges"},
                provides={"special_flags"},
                note="打 clock/reset 标记",
            ),
            Stage(
                "bit_nodes",
                self._create_hierarchical_bit_nodes,
                requires={"nodes", "edges"},
                provides={"bit_nodes"},
                note="按 RTL 位选建位节点",
            ),
            Stage(
                "slice_bits",
                self._expand_slice_bit_nodes,
                requires={"bit_nodes"},
                provides={"slice_bits"},
                note="[iter_291] 切片赋值展开成逐位节点 (LHS/RHS 切片 → 位对位 DRIVER)",
            ),
            Stage(
                "array_elements",
                self._fix_array_element_widths,
                requires={"nodes"},
                provides={"array_elements"},
                note="[iter_307 P13.6] unpacked array 元素节点宽度 = 元素宽度",
            ),
            Stage(
                "struct_members",
                self._collect_struct_members,
                requires={"nodes", "edges"},
                provides={"struct_members"},
            ),
            Stage(
                "struct_assigns",
                self._expand_struct_assignments,
                requires={"struct_members"},
                provides={"struct_assigns"},
                note="struct 整体赋值展开到成员",
            ),
            Stage(
                "upgrade_regs",
                self._upgrade_reg_nodes,
                requires={"bit_nodes"},
                provides={"reg_nodes"},
                note="必须在 bit_nodes 之后",
            ),
            Stage(
                "port_ternary",
                self._lower_port_ternaries,
                requires={"nodes", "edges"},
                provides={"port_ternary"},
                note="[P77] input port 的简单 ternary -> OP_TERNARY + BRANCH_* + 条件 DRIVER",
            ),
            Stage(
                "wrapper_passthrough",
                self._elaborate_wrapper_passthroughs,
                requires={"nodes", "bit_nodes"},
                provides={"wrapper_passthrough"},
                note="wrapper 端口 ↔ 内部同名子端口直通边（纯图实现）",
            ),
            Stage(
                "filter_target",
                self._filter_by_target,
                requires={"bit_nodes"},
                provides={"filtered"},
                note="target_module 给定时裁剪子树（无 target 时内部直接返回）",
            ),
            Stage(
                "bus_bit_bridges",
                self._expand_bus_conn_bit_bridges,
                requires={"bit_nodes", "filtered"},
                provides={"bus_bit_bridges"},
                note="必须在 filter_target 之后：只给最终保留节点建位桥",
            ),
            Stage(
                "bit_bridge_synth",
                self._synthesize_missing_bit_bridges,
                requires={"bus_bit_bridges", "array_elements"},
                provides={"bit_bridge_synth"},
                note="[iter_293] bus↔bus 端口/赋值桥: 缺位一侧合成位节点（模式见 env）",
            ),
            Stage(
                "gen_block_map",
                self._capture_generate_block_map,
                requires={"nodes", "edges"},
                provides={"gen_block_map"},
                note="generate block 真实 label → LHS 基名映射（viz 用）",
            ),
            Stage(
                "expression_ir",
                self._attach_expression_ir,
                requires={"edges"},
                provides={"expression_ir"},
                note="[P198.3] semantic expressions/assignments -> SignalGraph",
            ),
            # The four former imperative tail passes now have an explicit
            # barrier: they require every prior provides token and chain in the
            # historical packed -> dynamic -> function -> runtime order.
            Stage(
                "packed_member_layout",
                self._apply_packed_member_layout,
                requires={"instances", "nodes", "edges", "special_flags", "bit_nodes", "slice_bits",
                     "array_elements", "struct_members", "struct_assigns", "reg_nodes",
                     "port_ternary", "wrapper_passthrough", "filtered", "bus_bit_bridges",
                     "bit_bridge_synth", "gen_block_map", "expression_ir"},
                provides={"packed_member_layout"},
                note="[iter_299 / P11.2] packed member widths/ranges after all nodes exist",
            ),
            Stage(
                "dynamic_provenance",
                self._mark_dynamic_provenance,
                requires={"packed_member_layout"},
                provides={"dynamic_provenance"},
                note="[iter_310 / P16] dynamic index provenance after bit/element nodes",
            ),
            Stage(
                "function_calls",
                self._mark_function_calls,
                requires={"dynamic_provenance"},
                provides={"function_calls"},
                note="[iter_313 / P18.2] function-call honesty marks",
            ),
            Stage(
                "runtime_system_calls",
                self._mark_runtime_system_calls,
                requires={"function_calls"},
                provides={"runtime_system_calls"},
                note="[iter_322 / P26.2] runtime system-call marks ($random)",
            ),
        ])
        self.stage_order = pipeline.run()
        return self.graph

    def _concat_targets(self, lhs_expr, rhs_expr, module_name):
        from .concat_layout import pair, signal_part

        layout = pair(lhs_expr, rhs_expr)
        if layout is None:
            return None
        targets = []
        for item in layout:
            part = signal_part(item.lhs.expr)
            if part is not None:
                base, rng = part
                if rng is None:
                    suffix = ""
                elif rng[0] == rng[1]:
                    suffix = f"[{rng[0]}]"
                else:
                    suffix = f"[{rng[0]}:{rng[1]}]"
                targets.append(f"{module_name}.{base}{suffix}")
        return targets

    def _assignment_parts(self, assign, module):
        from .expression_builder import build_expr
        from .extractors._common import get_signal

        raw = getattr(assign, "assignment", None)
        if (raw is None or not hasattr(raw, "left") or not hasattr(raw, "right")
                or raw.left is None or raw.right is None):
            return None
        genvar_ctx = self.adapter.get_genvar_context(assign) or {}
        lhs_name = get_signal(raw.left, genvar_ctx, current_module=module)
        if not lhs_name:
            return None
        return lhs_name, build_expr(raw.left), build_expr(raw.right)

    def _assignment_ir(self, assign, module, module_name, store, assignments):
        """Build/store one continuous assignment; return (aid, root_id, targets)."""
        import hashlib

        from .expression_ir import AssignmentExpr

        parts = self._assignment_parts(assign, module)
        if parts is None:
            return None
        lhs_name, lhs_expr, rhs_expr = parts
        concat = lhs_expr.op == "Concat"
        if concat:
            targets = self._concat_targets(lhs_expr, rhs_expr, module_name)
            if targets is None:
                return None
        else:
            if "{" in lhs_name:
                return None
            targets = [f"{module_name}.{lhs_name}"]
        assignment = AssignmentExpr(lhs=lhs_expr, rhs=rhs_expr, assign_type="continuous")
        aid = "assign:" + hashlib.sha256(
            f"{module_name}:{lhs_name}:{lhs_expr.expr_id}:{rhs_expr.expr_id}".encode()
        ).hexdigest()[:16]
        assignments[aid] = assignment
        store.add(lhs_expr)
        return aid, store.add(rhs_expr), targets

    def _attach_expression_ir(self) -> None:
        """Attach semantic expression IR for continuous assignments (P198.3)."""
        from .expression_ir import ExpressionStore

        store = ExpressionStore()
        assignments = {}
        modules = self._instance_paths or [
            (str(self.adapter.get_module_name(m)), m)
            for m in self.adapter.get_modules()]
        for instance_path, module in modules:
            module_name = str(instance_path)
            for assign in self.adapter.get_assignments(module):
                built = self._assignment_ir(
                    assign, module, module_name, store, assignments)
                if built is None:
                    continue
                aid, root_id, targets = built
                for target in targets:
                    for edge in self.graph._edge_data_for_dst(target):
                        if edge.kind.name != "DRIVER":
                            continue
                        edge.expr_id = root_id
                        edge.assignment_id = aid
        self.graph.set_expression_ir(store, assignments)

    def _expand_slice_bit_nodes(self) -> None:
        """[iter_291 / PLAN P5.4 F3] 把切片赋值展开成**逐位节点 + 位对位 DRIVER**。

        背景：`assign y[7:4] = a;` 只在图里产生 slice 节点 `y[7:4]` 和一条
        `a → y[7:4]` 的总线 DRIVER，查询 `y[5]` 只能回答 `a`（粗粒度）。
        本 pass 对**显式切片**建逐位节点，让查询能回答 `a[1]`：

          低位对齐（SV 声明序，与 iter_143 一致）:
            LHS 切片 X[hi:lo] (hi>lo)      bit k ← 源 bus/slice 的 bit k
            RHS 切片 S[hi:lo] (hi>lo)      bus[k] ← S[lo+k]

        约束（避免造假节点 / 爆炸）：
          - 只处理**显式切片节点**（id 带 `[hi:lo]`、hi>lo、宽度 = 源宽）
          - 无符号常量源逐位展开；有符号常量/未知宽度 placeholder 保守回退
          - 窄无符号源高位补 1'b0；有符号窄源暂不扩高位（方向未定）
          - 逐位节点**不加 BIT_SELECT 聚合边**（iter_143 的教训：避免父总线提升
            把兄弟位的驱动带回来）
          - 新节点总量上限 20000；超限显式 warning 并停止（不静默截断）
        """
        from .graph.models import NodeKind, TraceEdge

        MAX_NEW_NODES = 20000
        import re as _re

        SLICE_RE = _re.compile(r"^(?P<base>.+?)\[(?P<hi>\d+):(?P<lo>\d+)\]$")
        new_nodes = 0

        def _slice_range(node_id: str):
            m = SLICE_RE.match(node_id)
            if not m:
                return None
            hi, lo = int(m.group("hi")), int(m.group("lo"))
            return m.group("base"), hi, lo

        def _ensure_bit(base: str, bit: int):
            nonlocal new_nodes
            bit_id = f"{base}[{bit}]"
            if bit_id in self.graph._node_data:
                return bit_id
            base_node = self.graph.get_node(base)
            if base_node is None:
                return None
            if new_nodes >= MAX_NEW_NODES:
                logger.warning(
                    "_expand_slice_bit_nodes: 新增位节点达到上限 %d，停止展开（图可能不完整）",
                    MAX_NEW_NODES,
                )
                return None
            self.graph.add_trace_node(TraceNode(
                id=bit_id,
                name=f"{base.rsplit('.', 1)[-1]}[{bit}]",
                module=getattr(base_node, "module", ""),
                kind=NodeKind.SIGNAL,
                width=(0, 0),
                parent=base,
                parent_bit_start=bit,
                parent_bit_end=bit,
                bit_range=f"[{bit}]",
                # [iter_304 / PLAN P13.3] 位节点继承声明 signedness（供输出/扩展判断）
                is_signed=getattr(base_node, "is_signed", None),
            ))
            new_nodes += 1
            return bit_id

        def _width_of(node) -> int | None:
            w = getattr(node, "width", None)
            if isinstance(w, (tuple, list)) and len(w) >= 2:
                try:
                    return abs(int(w[0]) - int(w[1])) + 1
                except (TypeError, ValueError):
                    return None
            return None

        def _slice_bit(msb: int, lsb: int, k: int) -> int:
            return lsb + k if msb > lsb else lsb - k

        def _bus_bit(node, k: int) -> int:
            w = getattr(node, "width", None)
            if isinstance(w, (tuple, list)) and len(w) >= 2:
                return int(w[1]) + k if int(w[0]) > int(w[1]) else int(w[1]) - k
            return k

        def _add_driver(src_bit: str, dst_bit: str, *, edge=None) -> None:
            if src_bit is None or dst_bit is None:
                return
            existing = self.graph._edge_data.get((src_bit, dst_bit), [])
            if any(e.kind == EdgeKind.DRIVER for e in existing):
                return
            edge = edge or {}
            self.graph.add_trace_edge(TraceEdge(
                src=src_bit, dst=dst_bit, kind=EdgeKind.DRIVER,
                assign_type=getattr(edge, "assign_type", "continuous") or "continuous",
                condition=getattr(edge, "condition", "") or "",
                condition_chain=list(getattr(edge, "condition_chain", ()) or ()),
                source_location=getattr(edge, "source_location", None)))

        for (src, dst), edges in list(self.graph._edge_data.items()):
            if not any(e.kind == EdgeKind.DRIVER for e in edges):
                continue
            src_node = self.graph.get_node(src)
            dst_node = self.graph.get_node(dst)
            if src_node is None or dst_node is None:
                continue

            # [iter_352 / PLAN P51.2] 只有“直接拷贝”边才做位展开。
            # expression 是整条 RHS 表达式；例如 full = (... && wr_ptr_reg[4:0] ...)
            # 的 leaf edge expression 仍是长表达式，不能把 wr_ptr_reg[4:0]
            # 当成 full 的 5 位 RHS 展开（否则会造 full[0..4] 假位节点）。
            def _direct_expr(e) -> bool:
                expr = (getattr(e, "expression", "") or "").strip()
                if not expr:
                    return True
                short = src.rsplit(".", 1)[-1]
                return expr in (src, short)

            def _unary_slice_expr(e) -> bool:
                # Exactly `~<src-slice>` / `!<src-slice>` is a bitwise copy of
                # dependencies.  Comparisons/reductions are not.
                if ":" not in src:
                    return False
                expr = (getattr(e, "expression", "") or "").strip()
                if not expr or expr[0] != "~":
                    return False  # `!` is logical, not bitwise copy
                operand = expr[1:].strip()
                return operand in (src, src.rsplit(".", 1)[-1])

            if not any(_direct_expr(e) or _unary_slice_expr(e)
                       for e in edges if e.kind == EdgeKind.DRIVER):
                continue

            driver_edge = next(
                (e for e in edges if e.kind == EdgeKind.DRIVER), None)
            dst_slice = _slice_range(dst)
            src_slice = _slice_range(src)

            def _const_literal(token: str):
                tok = (token or "").strip().replace("_", "")
                m = re.match(
                    r"^(-?)(\d+)'([sS]?)([bodhBODH])([0-9a-fA-F]+)$", tok)
                if not m:
                    return None
                width = int(m.group(2))
                signed = bool(m.group(3)) or m.group(1) == "-"
                base = {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(4).lower()]
                try:
                    value = int(m.group(5), base)
                except ValueError:
                    return None
                if m.group(1) == "-":
                    value = (-value) & ((1 << max(width, 1)) - 1)
                return value, width, signed

            def _const_bit(value: int, width: int, bit: int) -> str:
                if bit < 0 or bit >= width:
                    return "1'b0"
                return f"1'b{(value >> bit) & 1}"

            # --- LHS 切片: X[hi:lo] = source ---
            if dst_slice is not None:
                base, hi, lo = dst_slice
                width = abs(hi - lo) + 1
                if src_slice is not None:
                    sbase, shi, slo = src_slice
                    if (abs(shi - slo) + 1) != width:
                        continue
                    for k in range(width):
                        _add_driver(_ensure_bit(sbase, _slice_bit(shi, slo, k)),
                                    _ensure_bit(base, _slice_bit(hi, lo, k)),
                                    edge=driver_edge)
                elif src_node.kind.name == "CONST":
                    edge_expr = next(
                        (getattr(e, "expression", "") for e in edges
                         if e.kind == EdgeKind.DRIVER and getattr(e, "expression", "")),
                        "")
                    parsed = _const_literal(edge_expr or src)
                    # Signed constants need full SV sign-extension semantics;
                    # do not fabricate zero bits for them.  Unsigned constants
                    # map exactly.
                    if parsed is not None and not parsed[2]:
                        value, cwidth, _signed = parsed
                        for k in range(width):
                            _add_driver(
                                _const_bit(value, cwidth, k),
                                _ensure_bit(base, _slice_bit(hi, lo, k)),
                                edge=driver_edge)
                    continue
                elif src_node.kind.name in ("OP_TERNARY", "OP_CASE"):
                    continue  # 运算节点：值位映射不在本版
                else:
                    if (src_node.extra or {}).get("placeholder"):
                        # Unary/unsized literal placeholders have no trustworthy
                        # width/sign; keep the coarse edge instead of fabricating.
                        continue
                    src_w = _width_of(src_node)
                    signed_src = bool(getattr(src_node, "is_signed", False))
                    limit = min(width, src_w) if src_w else width
                    for k in range(limit):
                        _add_driver(_ensure_bit(src, _bus_bit(src_node, k)),
                                    _ensure_bit(base, _slice_bit(hi, lo, k)),
                                    edge=driver_edge)
                    if width > limit and not signed_src:
                        # Unsigned zero-extension is exact.  Signed extension is
                        # deferred until ascending declaration orientation is
                        # authoritative at this stage.
                        for k in range(limit, width):
                            _add_driver(
                                "1'b0",
                                _ensure_bit(base, _slice_bit(hi, lo, k)),
                                edge=driver_edge)
                continue

            # --- RHS 切片: bus = S[hi:lo] ---
            if src_slice is not None and "[" not in dst:
                sbase, shi, slo = src_slice
                width = abs(shi - slo) + 1
                dst_width = dst_node.width if isinstance(dst_node.width, tuple) else None
                if dst_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                    continue
                dst_w = None
                if dst_width is not None and dst_width[0] != dst_width[1]:
                    dst_w = abs(int(dst_width[0]) - int(dst_width[1])) + 1
                limit = min(width, dst_w) if dst_w is not None else width
                for k in range(limit):
                    _add_driver(_ensure_bit(sbase, _slice_bit(shi, slo, k)),
                                _ensure_bit(dst, _bus_bit(dst_node, k)),
                                edge=driver_edge)

        logger.debug("_expand_slice_bit_nodes: 新增 %d 个位节点", new_nodes)

    def _expand_bus_conn_bit_bridges(self):
        """[iter_137 A2 位对位] 同宽同构 bus↔bus CONNECTION 的位级桥边.

        iter_126 A2 后: 子模块输出总线直连顶层位时 fanin(top.y[3]) 停在总线
        粒度 (top.u_sub.y) — bus CONNECTION (u_sub.y→top.y) 无位级桥, 顶层位
        top.y[3] 只有 BIT_SELECT 出边, 无 incoming 驱动链到 sub 内部位逻辑
        (u_sub.y[3] 由 driver 层按 RTL 位选建的位节点及其 DRIVER 存在, 但
        查询跨不过 bus 边界)。

        修: 对 bus↔bus CONNECTION 边 (两端无 [N]、宽度相等), 若**两侧位节点
        都存在** (driver/_create_hierarchical_bit_nodes 按 RTL 真实位选建的),
        补位级 CONNECTION 边 (u_sub.y[i]→top.y[i]; 输入侧 top.a[i]→
        u_sub.a[i] 同规则)。位节点不存在 (纯 bus 直通, BUSFIX 型) 不建 —
        保持 iter_126 总线粒度契约, 不造假节点 (AGENTS.md §2)。
        切片连接 (.y(y[7:4]) 偏移位映射) 不在本版 — audit 后续项。
        """
        added = 0
        for src, dst in list(self.graph.edges()):
            if "[" in src or "[" in dst:
                continue  # 已位/切片粒度
            snode = self.graph.get_node(src)
            dnode = self.graph.get_node(dst)
            if snode is None or dnode is None:
                continue
            if snode.width is None or dnode.width is None:
                continue
            if snode.width != dnode.width:
                continue  # 非同宽 → 位映射不可同构推断, 跳过 (防错桥)
            # width=(msb,lsb) 方向不定 → min/max 枚举
            lo, hi = min(snode.width), max(snode.width)
            if hi <= lo:
                continue  # 1 位 bus (单 bit) 无需桥
            edges = self.graph.get_edges(src, dst)
            if not any(e.kind == EdgeKind.CONNECTION for e in edges):
                continue
            for i in range(lo, hi + 1):
                src_i = f"{src}[{i}]"
                dst_i = f"{dst}[{i}]"
                if (src_i not in self.graph.nodes()
                        or dst_i not in self.graph.nodes()):
                    continue  # 任一侧无位节点 → 不建 (不造假节点)
                if self.graph.get_edge(src_i, dst_i) is not None:
                    continue  # 已有
                conn_e = next((e for e in edges
                               if e.kind == EdgeKind.CONNECTION), None)
                self.graph.add_trace_edge(TraceEdge(
                    src=src_i, dst=dst_i, kind=EdgeKind.CONNECTION,
                    assign_type=getattr(conn_e, "assign_type", "connection"),
                ))
                added += 1

        # [iter_143 A2 切片偏移桥] 一端 bus 一端切片 (.y(y[7:4]) / [k]) 的
        # CONNECTION: 切片连接隐含每 bit 真实驱动 — bus 侧位节点存在时,
        # 按声明序低位对齐建 bus[blo+off] ↔ slice[slo+off] 位桥 (偏移映射);
        # 切片侧单 bit 节点缺失则创建 (真实位: 由切片连接驱动, 非造假 —
        # iter_137 '不造假节点' 指 bus 直通无真实位逻辑, 与此不同)。
        # 位宽不匹配 (leaf 1 位接 2 位切片等, iter_136 场景) → skip。
        import re as _re
        for src, dst in list(self.graph.edges()):
            s_br = "[" in src
            d_br = "[" in dst
            if s_br == d_br:
                continue  # bus↔bus (上段) 或 bit↔bit
            bus, sl_id = (dst, src) if s_br else (src, dst)
            bnode = self.graph.get_node(bus)
            if bnode is None or bnode.width is None:
                continue
            blo, bhi = min(bnode.width), max(bnode.width)
            _m = _re.match(r"^(.*)\[(\d+):(\d+)\]$", sl_id)
            if _m:
                base, slo, shi = (_m.group(1), int(_m.group(2)),
                                  int(_m.group(3)))
                slo, shi = min(slo, shi), max(slo, shi)
            else:
                _m2 = _re.match(r"^(.*)\[(\d+)\]$", sl_id)
                if not _m2:
                    continue
                base = _m2.group(1)
                slo = shi = int(_m2.group(2))
            if (bhi - blo) != (shi - slo):
                continue  # 宽度不匹配 → 不能序对齐 (防错桥)
            edges = self.graph.get_edges(src, dst)
            conn_e = next((e for e in edges
                           if e.kind == EdgeKind.CONNECTION), None)
            if conn_e is None:
                continue
            for off in range(0, bhi - blo + 1):
                bus_i = f"{bus}[{blo + off}]"
                if bus_i not in self.graph.nodes():
                    continue  # bus 侧无位节点 → 不造 (bus 直通保持粒度)
                sl_i = f"{base}[{slo + off}]"
                if sl_i not in self.graph.nodes():
                    if base not in self.graph.nodes():
                        continue
                    # 只建位节点作查询落点, **不建 BIT_SELECT → base 聚合边**:
                    # 聚合边会让 bus 提升查询 (悬空位 top.y[3] → bus top.y →
                    # BIT_SELECT 子递归) 收到这些位驱动 → 污染 (iter_143 实测
                    # top.y[3] 悬空位 fanin 串入 a[0..3])。位查询本身经桥可达,
                    # 无需聚合边。
                    self.graph.add_trace_node(TraceNode(
                        id=sl_i,
                        name=sl_i.rsplit(".", 1)[-1],
                        module=(base.rsplit(".", 1)[0]
                                if "." in base
                                else (self.target_module or "")),
                        kind=NodeKind.SIGNAL,
                        width=None,
                    ))
                # 桥方向 = 原 CONNECTION 方向 (切片 src → bus dst, 反之亦然)
                e_src, e_dst = ((sl_i, bus_i) if s_br else (bus_i, sl_i))
                if self.graph.get_edge(e_src, e_dst) is None:
                    self.graph.add_trace_edge(TraceEdge(
                        src=e_src, dst=e_dst, kind=EdgeKind.CONNECTION,
                        assign_type=getattr(conn_e, "assign_type", "connection"),
                    ))
                    added += 1
        if added:
            logger.debug(f"_expand_bus_conn_bit_bridges: added {added} bit edges")

    def _capture_generate_block_map(self):
        """[V16.11.1 2026-08-18] Capture pyslang GenerateBlockArray/GenerateBlock.name → LHS base signal mapping.

        V16.10.3 用启发式 (信号名 bufN → gen_stageN):
          - 仅凑巧对 case29 有效 (3 个 generate block 恰好叫 gen_stage1/2/3)
          - 对 case27 (gen_accum 块, acc[] 信号) 完全失败: 0 个 genblk 分组

        V16.11 用 pyslang native API 真读 GenerateBlockArray.name (for-loop 型):
          - 遍历 target_top.body 找 GenerateBlockArray.name (e.g. 'gen_accum', 'gen_stage1')
          - 遍历 entries → ContinuousAssign → assignment.left (ElementSelect) → .value.symbol.name
          - 存入 graph._gen_block_map: {signal_short_name → gen_block_real_label}

        V16.11.1 扩展 (case30/case31):
          - 新增 GenerateBlock (if/case 型) 处理 — case30/31 的 generate 不是 Array, 直接 iterate item
          - 新增 NamedValue LHS 支持 — case30/31 的 LHS 是简单信号 (e.g. result) 而非 ElementSelect (e.g. buf[i])

        用法: viz_data_builder 把 graph._gen_block_map 复制到 viz.meta.datapath.gen_block_map,
             elk_bridge 用真值替代启发式归位.
        """
        def _extract_lhs_base_signal(left_expr):
            """从 LHS 表达式提取 base signal 短名.

            支持三种 pyslang LHS 形态:
            - ElementSelect (arr[i]): case27/29 for-loop generate 内的 buf[i+1]
              → left.value.symbol (NamedValue→NetSymbol)
            - NamedValue (x): case30/31 if/case generate 内的 result = ...
              → left.symbol (NetSymbol) 或 left.expression.symbol
            - 其他 (e.g. HierarchicalReference 链): 防御性 fallback 拿名字
            """
            if left_expr is None:
                return ''
            kind_str = str(getattr(left_expr, 'kind', ''))
            sym = None
            if 'ElementSelect' in kind_str:
                base = getattr(left_expr, 'value', None) or getattr(left_expr, 'base', None)
                if base is not None:
                    sym = getattr(base, 'symbol', None)
            elif 'NamedValue' in kind_str:
                sym = getattr(left_expr, 'symbol', None)
                if sym is None:
                    expr = getattr(left_expr, 'expression', None)
                    if expr is not None:
                        sym = getattr(expr, 'symbol', None)
            if sym is None:
                return ''
            sig_name = getattr(sym, 'name', '') or ''
            if not sig_name:
                sig_name = str(sym).strip().strip()
            return sig_name

        def _extract_lhs_constant_index(left_expr):
            """[V16.14 F-N3 2026-08-19] 从 ElementSelect.selector 提取 élaboré constant index.

            pyslang 11.x 在 semantic AST 中会 fold genvar 表达式到 constant. 例如:
              case27 src: assign acc[i+1] = acc[i] + prod; (genvar i loop)
              entry[0].selector.constant = 1   (i=0 → 0+1=1)
              entry[1].selector.constant = 2
              ...
            通过 left.selector.constant 拿 constant, 转 int 返. 失败返 None.
            """
            if left_expr is None:
                return None
            if 'ElementSelect' not in str(getattr(left_expr, 'kind', '')):
                return None
            sel = getattr(left_expr, 'selector', None)
            if sel is None:
                return None
            cv = getattr(sel, 'constant', None)
            if cv is None:
                return None
            try:
                if hasattr(cv, 'integer'):
                    return int(cv.integer)
                if hasattr(cv, 'value'):
                    return int(cv.value)
                return int(str(cv))
            except (TypeError, ValueError):
                return None

        try:
            target_top = self._find_target_top(self.target_module or '')
            if target_top is None:
                return
            # [V16.11 2026-08-18] 1st pass: GenerateBlockArray (for-loop 型)
            # entries[i].sub 里的 ContinuousAssign, case27/29 都走这条路
            for item in target_top.body:
                kind = str(getattr(item, 'kind', ''))
                if 'GenerateBlockArray' not in kind:
                    continue
                gb_name = getattr(item, 'name', '')
                if not gb_name:
                    continue
                entries = getattr(item, 'entries', None)
                if not entries:
                    continue
                for entry_idx, entry in enumerate(entries):
                    for sub in entry:
                        sk = str(getattr(sub, 'kind', ''))
                        if 'ContinuousAssign' not in sk and 'Assign' not in sk:
                            continue
                        asg = getattr(sub, 'assignment', None)
                        if asg is None:
                            continue
                        left = getattr(asg, 'left', None)
                        sig_name = _extract_lhs_base_signal(left)
                        if not sig_name:
                            continue
                        # [V16.14 F-N3 2026-08-19] 提取 LHS element constant index (pyslang selector.constant)
                        # 并存 _gen_iter_map. key 策略:
                        #  - 有 constant (case27): 用 per-element key 'acc[1]', 'acc[2]'.
                        #    elk_bridge 顶层按 dst_short='acc[1]' 查 → entry_idx=0,
                        #    'acc[2]' → entry_idx=1 → 4 个独立 cluster (gen_accum i=0/1/2/3)
                        #  - 无 constant (case30 NamedValue 'result' / case29 退化): 仍存 base 名,
                        #    case29 里所有 sub-iter (chain_out dst) 都查到 base 'buf3' → entry_idx=0,
                        #    累加语义由 viz_data_builder regex 提供 (gen_stage1 i=0/1/2)
                        const_idx = _extract_lhs_constant_index(left)
                        self.graph._gen_block_map[sig_name] = gb_name
                        if const_idx is not None:
                            # per-element key (case27 主路径)
                            full_pattern = f'{sig_name}[{const_idx}]'
                            self.graph._gen_iter_map[full_pattern] = entry_idx
                            # 总是也存 base (兼容 case30 NamedValue 退化路径)
                            self.graph._gen_iter_map.setdefault(sig_name, entry_idx)
                        else:
                            # NamedValue / 其他 (case30/31 result, case29 buffer buf3 退化)
                            self.graph._gen_iter_map.setdefault(sig_name, entry_idx)

            # [V16.11.2 2026-08-18] 2nd pass: GenerateBlock (if/case 型, case30/case31)
            # 不是 GenerateBlockArray, 直接 iterate item 拿 sub
            # 优雅修复: 用 pyslang 原生 isUninstantiated 过滤 inactive branch
            # (case30 MODE=1 时 gen_subtractor.isUninstantiated=True → skip)
            # (case31 SEL=2 时 gen_adder/gen_default isUninstantiated=True → skip)
            for item in target_top.body:
                kind = str(getattr(item, 'kind', ''))
                if 'GenerateBlockArray' in kind:
                    continue  # 已在 1st pass 处理
                if 'GenerateBlock' not in kind:
                    continue
                # [V16.11.2] pyslang 提供 isUninstantiated 属性优雅区分 active vs inactive branch
                if getattr(item, 'isUninstantiated', False):
                    continue  # inactive branch: pyslang 已经决定排除, 不 capture
                gb_name = getattr(item, 'name', '')
                if not gb_name:
                    continue
                try:
                    for sub in item:
                        sk = str(getattr(sub, 'kind', ''))
                        if 'ContinuousAssign' not in sk and 'Assign' not in sk:
                            continue
                        asg = getattr(sub, 'assignment', None)
                        if asg is None:
                            continue
                        sig_name = _extract_lhs_base_signal(getattr(asg, 'left', None))
                        if not sig_name:
                            continue
                        self.graph._gen_block_map[sig_name] = gb_name
                except Exception as e:
                    logger.warning("gen_block 映射写入失败: %s", e)

            import sys
            if self.graph._gen_block_map:
                print(
                    f"[V16.11.1] captured {len(self.graph._gen_block_map)} generate block labels: "
                    f"{dict(list(self.graph._gen_block_map.items())[:5])}{'...' if len(self.graph._gen_block_map) > 5 else ''}",
                    file=sys.stderr,
                )
        except Exception as e:
            # [P0 核实 2026-08-29] 失败显式记录 (原 print 调试残留)
            logger.warning("_capture_generate_block_map failed: %s", e)

    def _all_top_instances(self) -> list[tuple[str, Any]]:
        """所有顶层实例 (name, symbol), 供全设计 walk。

        来源: SemanticAdapter 的 root.topInstances (elaborated)。取不到就返回空,
        由调用方决定是否降级 (本函数不静默造假)。
        """
        root = getattr(self.adapter, "_root", None)
        if root is None:
            logger.warning("adapter 没有 _root, 无法枚举顶层实例")
            return []
        tops = []
        for top in getattr(root, "topInstances", []) or []:
            try:
                name = str(getattr(top, "name", ""))
            except (UnicodeDecodeError, TypeError) as e:
                logger.debug("top instance 名字不可读, 跳过: %s", e)
                continue
            if name:
                tops.append((name, top))
        return tops

    def _configure_instance_paths(self):
        """[Phase 4 2026-07-11] Walk target instance tree, configure extractors.

        Builds a list of (instance_path, instance_symbol) pairs for all instances
        within the user-specified target. Passes to DriverExtractor so signal
        IDs include full instance paths.

        [iter_113 修复] generate 分支必须真正下钻到 entry 内的实例:
        旧实现 GenerateBlockArray → walk(entry=GenerateBlock, path), 而 walk 只认
        safe_attr(inst, "body", []) — GenerateBlockSymbol 是 scope 无 .body → 永不下钻 → generate 内
        实例 (cordic.genblk1[i].U / toplevel.u_cla.generators[i].u_cell4) 从未进
        driver paths → 实例内部逻辑 (always/assign) 零提取 (CLA 摸底缺口:
        toplevel.cout 无驱动; inst==type 时 connection 侧再叠递归假节点)。
        iter_109 的 get_modules collect_instances 只覆盖无-target 旧路径。

        修复: generate 块内实例用 child.hierarchicalPath 作为完整路径 (pyslang
        自动带 target 前缀 + generate 块名/索引, 如 'cordic.genblk1[0].U' /
        'toplevel.u_cla.generators[2].u_cell4') — 与 connection extractor
        (get_module_instances hp 路径) 命名一致, 两边节点才对得上。
        """
        try:
            # [iter_272] 无 target → walk **所有** top 的实例树 (全设计视图);
            # 有 target → 只 walk 该子树 (单模块调试)。
            if not self.target_module:
                roots = self._all_top_instances()
            else:
                target_top = self._find_target_top(self.target_module)
                if target_top is None:
                    return
                roots = [(self.target_module, target_top)]

            if not roots:
                return

            paths = []

            def walk(inst, path):
                paths.append((path, inst))
                body = getattr(inst, 'body', None)
                if body is None:
                    return
                try:
                    for child in body:
                        kind = str(getattr(child, 'kind', ''))
                        # [iter_112] 门级原语是叶子, 不进 driver paths
                        if 'PrimitiveInstance' in kind:
                            continue
                        # [GAP-2] InstanceArray 含 'Instance' 子串, 须先于普通实例
                        if 'GenerateBlockArray' in kind:
                            entries = getattr(child, 'entries', None) or list(child)
                            for entry in entries:
                                if 'GenerateBlock' in str(getattr(entry, 'kind', '')):
                                    _walk_gen_block(entry)
                        elif 'GenerateBlock' in kind:
                            _walk_gen_block(child)
                        elif 'InstanceArray' in kind:
                            # 数组实例元素各有独立 hp (含 [k]) — 逐个下钻
                            elements = getattr(child, 'elements', None) or list(child)
                            for elem in elements:
                                if 'Instance' in str(getattr(elem, 'kind', '')) \
                                        and 'PrimitiveInstance' not in str(getattr(elem, 'kind', '')):
                                    _walk_inst(elem)
                        elif 'Instance' in kind:
                            try:
                                name = str(child.name)
                            except Exception:
                                name = '_anon'
                            walk(child, f"{path}.{name}")
                except Exception as e:
                    logger.warning("gen_block 映射写入失败: %s", e)

            def _hp(child):
                """generate 块内实例的完整路径 (hp, 含 generate 块名+索引)."""
                try:
                    hp = getattr(child, 'hierarchicalPath', None)
                    if hp:
                        return str(hp)
                except (UnicodeDecodeError, TypeError) as e:
                    logger.debug("%s: 忽略 (UnicodeDecodeError, TypeError): %s", __name__, e)
                try:
                    return f"{getattr(child, 'name', '_anon')}"
                except Exception:
                    return '_anon'

            def _walk_inst(inst_sym):
                """用 hp 路径下钻实例 (generate entry 内 / 数组元素)."""
                walk(inst_sym, _hp(inst_sym))

            def _walk_gen_block(block):
                """下钻 GenerateBlock(Array entry) 的实例 children (含嵌套 generate).

                GenerateBlockSymbol 是 semantic scope, 直接 __iter__ 得成员;
                实例用其 hierarchicalPath (如 'cordic.genblk1[0].U') 全路径,
                不再拼 path.name (会丢 generate 块名/索引段)。
                """
                try:
                    for sub in block:
                        sk = str(getattr(sub, 'kind', ''))
                        if 'PrimitiveInstance' in sk:
                            continue
                        if 'InstanceArray' in sk:
                            elements = getattr(sub, 'elements', None) or list(sub)
                            for elem in elements:
                                if 'Instance' in str(getattr(elem, 'kind', '')) \
                                        and 'PrimitiveInstance' not in str(getattr(elem, 'kind', '')):
                                    _walk_inst(elem)
                        elif 'GenerateBlockArray' in sk:
                            for entry in (getattr(sub, 'entries', None) or list(sub)):
                                if 'GenerateBlock' in str(getattr(entry, 'kind', '')):
                                    _walk_gen_block(entry)
                        elif 'GenerateBlock' in sk:
                            _walk_gen_block(sub)
                        elif 'Instance' in sk:
                            _walk_inst(sub)
                except Exception as e:
                    logger.warning("generate 块下钻失败: %s", e)

            for root_name, root_sym in roots:
                walk(root_sym, root_name)


            self._instance_paths = list(paths)
            # Pass to DriverExtractor
            driver = self._extractors.get('driver')
            if driver is not None and hasattr(driver, 'set_instance_paths'):
                driver.set_instance_paths(paths)

            from .compiler import is_quiet
            if not is_quiet():                      # [iter_202] --quiet 必须真的安静
                import sys
                print(
                    f"[Phase 4] target={self.target_module!r}: "
                    f"configured {len(paths)} instance paths for DriverExtractor",
                    file=sys.stderr,
                )
        except Exception as e:
            # [P0 核实 2026-08-29] 失败显式记录 (原 print 调试残留)
            logger.warning("_configure_instance_paths failed: %s", e)

    def _find_target_top(self, target_module: str):
        """[Phase 4 2026-07-11] Find target in topInstances."""
        try:
            # [D5] v11 always has topInstances on RootSymbol
            root = self.adapter.root
            if not root or not root.topInstances:
                return None
            for top in root.topInstances:
                try:
                    if str(safe_str(safe_attr(top, "name", ""))) == target_module:
                        return top
                except Exception:
                    continue
        except Exception as e:
            logger.warning("generate 遍历失败: %s", e)
        return None

    def _drop_literal_nodes(self):
        """[REVERTED 2026-07-11 Phase 4] Don't drop CONST nodes.

        Original fix tried to drop CONST (literal) nodes from graph, but this
        broke 14 regression tests that depend on edges like '8'd0 -> ifc.data'.

        Instead, fix should be at viz layer: skip CONST nodes when rendering DOT.
        See pipeline_viz.py / timing_analyzer.py / dataflow_viz.py.

        Kept as no-op for backward compat.
        """

    def _filter_by_target(self):
        """[Phase 3 2026-07-11] Drop nodes whose path doesn't start with target.

        Strategy:
        - KEEP: nodes where node_id starts with '{target}.'
        - KEEP: nodes where node_id == '{target}' (top-level)
        - KEEP: literal/constant nodes (no '.', or starts with digit)
        - DROP: type-level nodes like 'darkriscv.XRES' (when 'darkriscv' != target
                and 'darkriscv' isn't a sub-instance of target)

        We use a simple heuristic: if node_id contains '.' and first segment
        is NOT target and NOT a known sub-instance path within target, drop it.
        """
        if not self.target_module:
            return
        target = self.target_module
        # Collect all instance paths within target via pyslang
        target_sub_paths = set()
        target_sub_paths.add(target)
        try:
            from .semantic_adapter import SemanticAdapter
            sa = SemanticAdapter(self.adapter.root, target_module=target)
            for inst in sa.get_module_instances():
                sym = getattr(inst, '_symbol', None)
                if sym:
                    try:
                        hp = str(sym.hierarchicalPath)
                        if hp:
                            target_sub_paths.add(hp)
                    except Exception as e:
                        logger.warning("hierarchicalPath 提取失败: %s", e)
        except Exception as e:
            logger.warning("子路径遍历失败: %s", e)

        # Filter nodes
        nodes_to_drop = []
        for node_id in list(self.graph.nodes()):
            if not isinstance(node_id, str) or not node_id:
                continue
            # [FIX 2026-07-11] Drop CONST (literal) nodes — they're noise.
            # add_trace_edge creates CONST nodes for literals like '4'b1011',
            # '32'd3735928559', '0', '1' which clutter dataflow/timing/chain DOTs.
            # These should stay as edge attributes, not graph nodes.
            # [Phase 8 / Fix F 2026-7-14] KEEP CONST (literal) nodes in graph
            # Reason: trace_fanin queries need literal drivers (e.g., picorv32.trap
            # drivers = [0, 1] from RHS literals). Dropping them causes fanin=0.
            # Viz layer (pipeline_viz.py / dataflow_viz.py) already filters CONST
            # nodes from DOT rendering to avoid clutter, so graph can keep them.
            # (Removed the unconditional CONST drop here.)
            # [Phase 8 / Fix F 2026-7-14] KEEP literal/constant nodes per docstring intent
            # Strategy: nodes without "." or starting with digit are literal-like.
            # These are needed as driver endpoints for trace_fanin (e.g., picorv32.trap
            # drivers = [0, 1] from RHS literals).
            if "." not in node_id or (node_id and node_id[0].isdigit()):
                continue  # Keep literal-like nodes
            # Skip target itself and its sub-instances
            if node_id in target_sub_paths:
                continue
            # Check if starts with any target sub-path
            is_within_target = any(
                node_id == p or node_id.startswith(p + ".")
                for p in target_sub_paths
            )
            if not is_within_target:
                nodes_to_drop.append(node_id)

        # Drop from graph
        for node_id in nodes_to_drop:
            try:
                self.graph.remove_node(node_id)
            except Exception as e:
                logger.warning("节点删除失败: %s", e)

        if nodes_to_drop:
            from .compiler import is_quiet
            if not is_quiet():                      # [iter_202] --quiet 必须真的安静
                import sys
                print(
                    f"[Phase 3] target={target!r}: filtered {len(nodes_to_drop)} "
                    f"out-of-target nodes (kept {len(list(self.graph.nodes()))} "
                    f"within target)",
                    file=sys.stderr,
                )

    def _collect_struct_members(self):
        """收集所有 struct 变量的成员信息

        通过分析节点名模式 xxx.member 来识别 struct 类型变量的成员。
        例如: test_interface.pkt1.addr, test_interface.pkt1.data 等。

        启发式: 如果一个路径如 test_interface.pkt1 存在，且有子节点如
        test_interface.pkt1.addr/test_interface.pkt1.data，则 test_interface.pkt1 是 struct。
        """
        import re

        # 先收集所有可能的 (parent, member) 对
        potential_members = []
        for node_id in list(self.graph.nodes()):
            # 匹配 xxx.member 模式
            match = re.match(r"^(.+)\.([^.]+)$", node_id)
            if match:
                parent_path = match.group(1)  # e.g., test_interface.pkt1
                member_name = match.group(2)  # e.g., addr, data, valid
                potential_members.append((parent_path, member_name))

        # 找所有可能是 struct 变量的路径
        # 条件: parent_path 本身也是一个节点，且有多个成员
        parent_counts = {}
        for parent_path, member_name in potential_members:
            if parent_path not in parent_counts:
                parent_counts[parent_path] = set()
            parent_counts[parent_path].add(member_name)

        # 只有当 parent_path 本身也是一个节点时，才认为它是 struct
        for parent_path, members in parent_counts.items():
            if parent_path in self.graph.nodes() and len(members) > 1:
                # parent_path 是一个节点，且有多个成员，它可能是 struct
                self._struct_members[parent_path] = members

        # [DEBUG]
        # print(f"[DEBUG] _collect_struct_members: {self._struct_members}")

    def _mark_dynamic_provenance(self):
        """[iter_310/P16 + iter_311/P17 + iter_312/P18.1] 动态索引递归标注。

        种子：
          - 动态索引节点（`mem[i]`）
          - 表达式/条件含运行期索引的边目标（条件见 edge.condition/chain）
        传播：
          - 数据边 DRIVER/CONNECTION；分支/选择 BRANCH_*/CASE_*；时钟/复位 CLOCK/RESET
          - 条件引用了已标记 dynamic 的信号 → 目标也 dynamic
          - 动态写（有 DRIVER 入射的 `mem[i]`）污染数组元素子树

        [P18.1] 条件里的层次化引用（`u.q` / `u.sub.q` / `top.u.q`）按**实例路径**
        解析到真实节点；参数/常量名不是节点，仍不误报。
        """
        import re as _re

        brackets = _re.compile(r"\[([^\]]*)\]")
        hier = _re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
        ident = _re.compile(r"[A-Za-z_]\w*")
        # [P158.1] edge 分类的唯一实现是 sv_query.trace.core.graph.contracts。
        # 动态值传播 = 数据边 + 控制边 (时钟/复位 → 下游时序行为运行期决定)。
        data_kinds = {k.name for k in DATA_EDGE_KINDS}
        control_kinds = {k.name for k in CONTROL_EDGE_KINDS}
        graph_nodes = set(self.graph.nodes())
        # [P18.1] 层次化引用退化时（深层 `u.u2.q` 被抽成 `q`）的候选索引
        leaf_index: dict[str, list[str]] = {}
        for nid in graph_nodes:
            leaf_index.setdefault(nid.rsplit(".", 1)[-1], []).append(nid)

        def module_of(nid: str) -> str:
            node = self.graph.get_node(nid)
            return getattr(node, "module", "") if node is not None else ""

        def resolve_ref(ref: str, module: str) -> str | None:
            """标识符/层次路径 → 图中节点 id（相对当前 module 或绝对路径）。"""
            if ref in graph_nodes:
                return ref
            if module:
                candidate = f"{module}.{ref}"
                if candidate in graph_nodes:
                    return candidate
            return None

        def descendant_refs(name: str, module: str) -> set[str]:
            """[P18.1] 同 module 下叶名匹配的后代节点（层次引用退化兜底）。

            例如深层 `u.u2.q` 在条件字符串里退化成 `q`，用叶名 `q` 找回
            `top.u.q`/`top.u.u2.q`；参数名不在图里，仍解析不到。
            """
            out = set()
            for cand in leaf_index.get(name, ()):
                if module and not cand.startswith(module + "."):
                    continue
                out.add(cand)
            return out

        def node_refs(text: str, module: str,
                      allow_descendant: bool = True) -> set[str]:
            """文本里能解析为节点的标识符/层次路径。

            `u.q > 0` → {top.u.q}；`mem[i]` → {top.mem, top.i}；
            参数名（树里没有节点）忽略。简单名解析失败且不在 `[...]` 内时，
            回退到同 module 下同叶名的后代（仅条件文本）。
            """
            raw = text or ""
            refs: set[str] = set()
            hier_spans: list[tuple[int, int]] = []
            bracket_spans = [m.span() for m in brackets.finditer(raw)]
            for m in hier.finditer(raw):
                hier_spans.append(m.span())
                resolved = resolve_ref(m.group(0), module)
                if resolved:
                    refs.add(resolved)
            for m in ident.finditer(raw):
                pos = m.start()
                if any(a <= pos < b for a, b in hier_spans):
                    continue
                resolved = resolve_ref(m.group(0), module)
                if resolved:
                    refs.add(resolved)
                elif allow_descendant and not any(a <= pos < b for a, b in bracket_spans):
                    refs.update(descendant_refs(m.group(0), module))
            return refs

        def runtime_index(text: str, module: str) -> bool:
            """`[...]` 内是否含解析为节点的运行期标识符（含层次路径）。"""
            for m in brackets.finditer(text or ""):
                if node_refs(m.group(1), module, allow_descendant=False):
                    return True
            return False

        def is_dynamic_id(nid: str) -> bool:
            return runtime_index(nid, module_of(nid))

        def cond_text(edge) -> str:
            parts = [getattr(edge, "condition", "") or "",
                     getattr(edge, "effective_condition", "") or ""]
            parts.extend(getattr(edge, "condition_chain", []) or [])
            return " ; ".join(p for p in parts if p)

        seeds = set()
        cond_targets: dict[str, set[str]] = {}
        for nid in self.graph.nodes():
            if is_dynamic_id(nid):
                seeds.add(nid)
        for (_src, dst), edges in list(self.graph._edge_data.items()):
            dst_node = self.graph.get_node(dst)
            module = getattr(dst_node, "module", "") if dst_node is not None else ""
            for e in edges:
                expr = getattr(e, "expression", "") or ""
                cond = cond_text(e)
                if runtime_index(expr, module) or runtime_index(cond, module):
                    seeds.add(dst)
                for ref in node_refs(cond, module):
                    cond_targets.setdefault(ref, set()).add(dst)

        # 动态**写**（d -> mem[i]）污染数组基址 + 整个元素子树
        children_by_parent: dict[str, list[str]] = {}
        for nid in self.graph.nodes():
            node = self.graph.get_node(nid)
            parent = getattr(node, "parent", None) if node is not None else None
            if parent:
                children_by_parent.setdefault(parent, []).append(nid)

        def descendants(root: str) -> set[str]:
            out = set()
            stack = [root]
            while stack:
                cur = stack.pop()
                for child in children_by_parent.get(cur, []):
                    if child not in out:
                        out.add(child)
                        stack.append(child)
            return out

        for nid in list(seeds):
            if not is_dynamic_id(nid):
                continue
            has_write = any(
                any(e.kind.name == "DRIVER" for e in self.graph.get_edges(pred, nid))
                for pred in self.graph.predecessors(nid)
            )
            if not has_write:
                continue
            base = nid.rsplit("[", 1)[0]
            if base in graph_nodes:
                seeds.add(base)
                seeds.update(descendants(base))

        # 不动点传播：数据边 + 分支/选择/时钟/复位 + 条件依赖
        seen = set(seeds)
        frontier = list(seeds)
        while frontier:
            cur = frontier.pop()
            nxts = set()
            for succ in self.graph.successors(cur):
                if any(e.kind.name in (data_kinds | control_kinds)
                       for e in self.graph.get_edges(cur, succ)):
                    nxts.add(succ)
            nxts.update(cond_targets.get(cur, ()))
            for nid in nxts:
                if nid not in seen:
                    seen.add(nid)
                    frontier.append(nid)

        for nid in seen:
            node = self.graph.get_node(nid)
            if node is None:
                continue
            if node.extra is None:
                node.extra = {}
            node.extra["dynamic"] = True
        self.graph._dynamic_nodes = seen

    def _mark_function_calls(self):
        """[iter_313 / PLAN P18.2] 函数调用结果节点诚实标记（不 inline）。

        函数调用在图上的形态：`a --(expr="f(a)")--> f --(expr="f")--> y`，
        其中 `f` 是伪信号节点（SIGNAL，宽度可能拍成 1）。
        这里标记调用结果节点 `extra["function_call"]=True`，并沿数据流/位子树传播，
        让下游/位查询都得到 precision=unknown，而不是把 `f` 当普通总线。
        """
        import re as _re

        call_re = _re.compile(r"^\s*([A-Za-z_]\w*)\s*\(")
        seeds = set()
        function_names: set[str] = set()
        function_nodes: set[str] = set()

        def function_leaf(path: str) -> str:
            leaf = path.rsplit(".", 1)[-1]
            return leaf.rsplit("::", 1)[-1]

        # 1) 语义符号：Function 的 hierarchicalPath 就是伪信号节点 id。
        #    能覆盖无参调用（图上可能没有 "f()" 表达式边）。
        def collect_functions(body, seen_scopes):
            """遍历 SymbolBody：Function 符号 + 递归 InstanceSymbol 的 body。"""
            if body is None or id(body) in seen_scopes:
                return
            seen_scopes.add(id(body))
            for member in body or ():
                kind_name = type(member).__name__
                if kind_name == "SubroutineSymbol":
                    if "Function" in str(getattr(member, "subroutineKind", "")):
                        path = str(getattr(member, "hierarchicalPath", "") or "").strip()
                        if path:
                            leaf = function_leaf(path)
                            function_names.add(leaf)
                            if path in self.graph.nodes():
                                seeds.add(path)
                                function_nodes.add(path)
                elif kind_name == "InstanceSymbol":
                    collect_functions(getattr(member, "body", None), seen_scopes)

        root = getattr(self.adapter, "root", None)
        for top in getattr(root, "topInstances", ()) or ():
            collect_functions(getattr(top, "body", None), set())

        # package 内函数（`p::f` / import p::*）不在 module body 里；
        # 条件文本只剩叶名 f，需要把 package 函数名也纳入已知集合。
        compilation = getattr(root, "compilation", None)
        get_packages = getattr(compilation, "getPackages", None)

        def collect_from_visit(sym):
            if type(sym).__name__ != "SubroutineSymbol":
                return
            if "Function" not in str(getattr(sym, "subroutineKind", "")):
                return
            path = str(getattr(sym, "hierarchicalPath", "") or "").strip()
            if not path:
                return
            leaf = function_leaf(path)
            function_names.add(leaf)
            if path in self.graph.nodes():
                seeds.add(path)
                function_nodes.add(path)

        if callable(get_packages):
            for pkg in get_packages() or ():
                visit = getattr(pkg, "visit", None)
                if callable(visit):
                    visit(collect_from_visit)

        # DPI import / `$unit` 作用域函数：不在 module body 或 package 里，
        # 但条件里同样可能只剩叶名。遍历 compilation units 收集。
        for cu in getattr(compilation, "getCompilationUnits", lambda: [])() or ():
            visit = getattr(cu, "visit", None)
            if callable(visit):
                visit(collect_from_visit)

        # interface/class 等更深作用域内的函数：root.visit 全量兜底
        # （实测 verilog-axi 177k symbols 仅 +0.12s，相对建图可忽略）
        visit_root = getattr(root, "visit", None)
        if callable(visit_root):
            visit_root(collect_from_visit)

        # 2) 边表达式兜底：package/外部函数等符号路径可能不是图节点 id。
        for (_src, dst), edges in list(self.graph._edge_data.items()):
            node = self.graph.get_node(dst)
            if node is None or node.kind.name != "SIGNAL":
                continue
            leaf = dst.rsplit(".", 1)[-1]
            for e in edges:
                if e.kind.name not in ("DRIVER", "CONNECTION"):
                    continue
                m = call_re.match(getattr(e, "expression", "") or "")
                if m and m.group(1) == leaf:
                    seeds.add(dst)
                    break
        # 3) 函数只出现在条件里（图上可能没有结果节点）：条件文本含函数名 → 目标标记。
        if function_names:
            name_res = [
                (_re.compile(rf"(?<![\w$]){_re.escape(n)}(?![\w])"), n)
                for n in sorted(function_names, key=len, reverse=True)
            ]
            for (_src, dst), edges in list(self.graph._edge_data.items()):
                dst_node = self.graph.get_node(dst)
                if dst_node is None:
                    continue
                module = getattr(dst_node, "module", "") or ""
                for e in edges:
                    parts = [getattr(e, "condition", "") or "",
                             getattr(e, "effective_condition", "") or ""]
                    parts.extend(getattr(e, "condition_chain", []) or [])
                    cond = " ; ".join(p for p in parts if p)
                    if not cond:
                        continue
                    matched = next((n for rx, n in name_res if rx.search(cond)), None)
                    if matched is None:
                        continue
                    local_id = f"{module}.{matched}" if module else matched
                    local = self.graph.get_node(local_id)
                    if (local is not None and local_id not in function_nodes
                            and not (local.extra or {}).get("function_call")):
                        continue  # 同 module 有同名真实信号 → 不误报
                    seeds.add(dst)
                    break

        if not seeds:
            self.graph._function_nodes = set()
            return

        children_by_parent: dict[str, list[str]] = {}
        for nid in self.graph.nodes():
            node = self.graph.get_node(nid)
            parent = getattr(node, "parent", None) if node is not None else None
            if parent:
                children_by_parent.setdefault(parent, []).append(nid)

        def descendants(root: str) -> set[str]:
            out = set()
            stack = [root]
            while stack:
                cur = stack.pop()
                for child in children_by_parent.get(cur, []):
                    if child not in out:
                        out.add(child)
                        stack.append(child)
            return out

        # [P158.1] 见 contracts: 数据边 + 控制边 (函数结果当时钟/复位 →
        # 下游时序行为运行期决定)。
        data_kinds = {k.name for k in (DATA_EDGE_KINDS | CONTROL_EDGE_KINDS)}
        seen = set(seeds)
        frontier = list(seeds)
        while frontier:
            cur = frontier.pop()
            nxts = set(descendants(cur))
            for succ in self.graph.successors(cur):
                if any(e.kind.name in data_kinds for e in self.graph.get_edges(cur, succ)):
                    nxts.add(succ)
            for nid in nxts:
                if nid not in seen:
                    seen.add(nid)
                    frontier.append(nid)

        for nid in seen:
            node = self.graph.get_node(nid)
            if node is None:
                continue
            if node.extra is None:
                node.extra = {}
            node.extra["function_call"] = True
        self.graph._function_nodes = seen

    def _mark_runtime_system_calls(self):
        """[iter_322 / PLAN P26.2] 运行期系统调用标记（$random/$urandom 等）。

        这些调用每次求值不同（或依赖仿真时间），结果不能当确定值：
        节点标 `runtime_system_call`，下游/位子树传播，CLI 强制 precision=unknown。
        `$clog2/$bits` 等 elaboration/常量内建不在集合内，不标。
        """
        import re as _re

        runtime_names = {
            "random", "urandom", "urandom_range",
            "time", "stime", "realtime",
            "value$plusargs", "test$plusargs",
        }
        call_re = _re.compile(r"\$([A-Za-z_]\w*)")
        seeds = set()

        for nid in self.graph.nodes():
            if nid.startswith("$") and nid[1:] in runtime_names:
                seeds.add(nid)
        for (_src, dst), edges in list(self.graph._edge_data.items()):
            for e in edges:
                parts = [getattr(e, "expression", "") or "",
                         getattr(e, "condition", "") or "",
                         getattr(e, "effective_condition", "") or ""]
                parts.extend(getattr(e, "condition_chain", []) or [])
                text = " ; ".join(p for p in parts if p)
                if any(m.group(1) in runtime_names for m in call_re.finditer(text)):
                    seeds.add(dst)

        if not seeds:
            self.graph._runtime_system_nodes = set()
            return

        children_by_parent: dict[str, list[str]] = {}
        for nid in self.graph.nodes():
            node = self.graph.get_node(nid)
            parent = getattr(node, "parent", None) if node is not None else None
            if parent:
                children_by_parent.setdefault(parent, []).append(nid)

        def descendants(root: str) -> set[str]:
            out = set()
            stack = [root]
            while stack:
                cur = stack.pop()
                for child in children_by_parent.get(cur, []):
                    if child not in out:
                        out.add(child)
                        stack.append(child)
            return out

        # [P158.1] 见 contracts: 数据边 + 控制边
        data_kinds = {k.name for k in (DATA_EDGE_KINDS | CONTROL_EDGE_KINDS)}
        seen = set(seeds)
        frontier = list(seeds)
        while frontier:
            cur = frontier.pop()
            nxts = set(descendants(cur))
            for succ in self.graph.successors(cur):
                if any(e.kind.name in data_kinds for e in self.graph.get_edges(cur, succ)):
                    nxts.add(succ)
            for nid in nxts:
                if nid not in seen:
                    seen.add(nid)
                    frontier.append(nid)

        for nid in seen:
            node = self.graph.get_node(nid)
            if node is None:
                continue
            if node.extra is None:
                node.extra = {}
            node.extra["runtime_system_call"] = True
        self.graph._runtime_system_nodes = seen

    @staticmethod
    def _array_element_type(member):
        typ = getattr(member, "type", None)
        declared = getattr(getattr(member, "declaredType", None), "type", None)
        for candidate in (typ, declared):
            if candidate is not None and bool(getattr(candidate, "isUnpackedArray", False)):
                return getattr(candidate, "elementType", None)
        return None

    def _semantic_array_symbols(self) -> dict[str, dict[str, object]]:
        cached = getattr(self, "_array_symbols_cache", None)
        if cached is not None:
            return cached
        arrays: dict[str, dict[str, object]] = {}
        try:
            modules = self.adapter.get_modules()
        except Exception as e:
            logger.debug("unpacked array scan failed: %s", e)
            return arrays
        for module in modules:
            module_type = self.adapter.get_module_name(module)
            for member in getattr(module, "body", ()):
                elem = self._array_element_type(member)
                name = getattr(member, "name", None)
                if elem is not None and name:
                    arrays.setdefault(module_type, {})[str(name)] = elem
        self._array_symbols_cache = arrays
        return arrays

    @staticmethod
    def _mark_array_base(node, elem, *, set_width: bool = True) -> None:
        node.extra["is_array"] = True
        bw = getattr(elem, "bitWidth", None)
        if set_width and isinstance(bw, int) and bw > 0:
            node.width = (0, 0) if bw == 1 else (bw - 1, 0)
            node.is_signed = bool(getattr(elem, "isSigned", False))

    def _mark_unpacked_arrays(self) -> None:
        for module_type, leaves in self._semantic_array_symbols().items():
            for leaf, elem in leaves.items():
                node = self.graph.get_node(f"{module_type}.{leaf}")
                if node is not None:
                    self._mark_array_base(node, elem, set_width=False)

    def _fix_instance_array_metadata(self, module_graph) -> None:
        """Mark arrays on instance-qualified nodes (`top.u1.mem`)."""
        arrays = self._semantic_array_symbols()
        if not arrays:
            return
        for inst in getattr(module_graph, "instances", {}).values():
            leaves = arrays.get(getattr(inst, "module_type", ""))
            if not leaves:
                continue
            prefix = getattr(inst, "id", "")
            for leaf, elem in leaves.items():
                node = self.graph.get_node(f"{prefix}.{leaf}")
                if node is not None:
                    self._mark_array_base(node, elem)
        self._fix_array_element_widths()

    def _fix_array_element_widths(self):
        """[iter_307 / PLAN P13.6] unpacked array 元素节点宽度回填。

        `logic [7:0] mem [0:3];` 的元素节点 `mem[1]` 之前是 (1,0)（懒建默认），
        这里用父数组的元素宽度/ signedness 回填，后续 F4 位桥才能按 8 位工作。
        """
        import re as _re

        self._mark_unpacked_arrays()
        for node_id in list(self.graph.nodes()):
            m = _re.match(r"^(.+)\[(\d+)\]$", node_id)
            if not m:
                continue
            parent_id = m.group(1)
            parent = self.graph.get_node(parent_id)
            if parent is None or not (parent.extra or {}).get("is_array"):
                continue
            node = self.graph.get_node(node_id)
            if node is None:
                continue
            if node.width in (None, (1, 0)) and parent.width not in (None, (1, 0)):
                node.width = parent.width
                node.is_signed = parent.is_signed
            node.parent = parent_id
            node.extra.setdefault("array_element", True)

    def _apply_packed_member_layout(self):
        """packed struct/union 成员：宽度 + signedness + 在父聚合中的位段。

        节点名模式 `module.var.member`；语义符号 `.hierarchicalPath` 与节点 id 对齐。
        """
        symbols = {}
        try:
            instances = []
            root = getattr(self.adapter, "root", None)
            if root is not None:
                instances.extend(getattr(root, "topInstances", []) or [])
            for wrapper in self.adapter.get_module_instances():
                sym = getattr(wrapper, "_symbol", None)
                if sym is not None:
                    instances.append(sym)
            def _add_symbol(member, allow_leaf: bool = False) -> None:
                hp = str(getattr(member, "hierarchicalPath", "") or "")
                if not hp:
                    return
                symbols[hp] = member
                if allow_leaf and hp not in self.graph.nodes():
                    leaf = hp.rsplit(".", 1)[-1]
                    hits = [nid for nid in self.graph.nodes()
                            if nid.rsplit(".", 1)[-1] == leaf]
                    if len(hits) == 1:
                        symbols.setdefault(hits[0], member)

            def _collect_generate(sym) -> None:
                def _blocks_of(node) -> list:
                    """GenerateBlockSyntax leaves, including else-if chains."""
                    if "GenerateBlock" in str(getattr(node, "kind", "")):
                        return [node]
                    out = []
                    block = getattr(node, "block", None)
                    if block is not None:
                        out.extend(_blocks_of(block))
                    for item in getattr(node, "items", ()) or ():
                        item_block = (getattr(item, "block", None)
                                      or getattr(item, "clause", None))
                        if item_block is not None:
                            out.extend(_blocks_of(item_block))
                    else_clause = getattr(node, "elseClause", None)
                    if else_clause is not None:
                        clause = getattr(else_clause, "clause", None)
                        if clause is not None:
                            out.extend(_blocks_of(clause))
                    return out

                def _walk_block(block_sym, block_syn) -> None:
                    for node in getattr(block_syn, "members", ()) or ():
                        kind = str(getattr(node, "kind", ""))
                        if "DataDeclaration" in kind:
                            for decl in getattr(node, "declarators", ()) or ():
                                raw = getattr(getattr(decl, "name", None), "value", None)
                                if raw is None:
                                    continue
                                found = block_sym.lookupName(str(raw))
                                if found is not None:
                                    _add_symbol(found)
                            continue
                        blocks = _blocks_of(node)
                        for nested in blocks:
                            clause = getattr(nested, "beginName", None)
                            label = getattr(getattr(clause, "name", None), "value", None)
                            child = (block_sym.lookupName(str(label))
                                     if label else block_sym)
                            if child is None:
                                child = block_sym
                            if str(getattr(child, "kind", "")) == "SymbolKind.GenerateBlockArray":
                                for entry in getattr(child, "entries", ()) or ():
                                    if getattr(entry, "isUninstantiated", False):
                                        continue
                                    _walk_block(entry, getattr(entry, "syntax", nested))
                            else:
                                _walk_block(child, nested)

                syn = getattr(sym, "syntax", None)
                if syn is not None:
                    _walk_block(sym, syn)

            def _collect_from_body(body) -> None:
                for member in body:
                    kind = str(getattr(member, "kind", ""))
                    if kind in ("SymbolKind.Variable", "SymbolKind.Net",
                                "SymbolKind.Port"):
                        _add_symbol(member)
                        continue
                    if "GenerateBlockArray" in kind:
                        for entry in getattr(member, "entries", ()) or ():
                            if not getattr(entry, "isUninstantiated", False):
                                _collect_generate(entry)
                        continue
                    if "GenerateBlock" in kind:
                        if not getattr(member, "isUninstantiated", False):
                            _collect_generate(member)
                        continue
                    if "Procedural" not in kind and "StatementBlock" not in kind:
                        continue
                    inner = getattr(member, "body", None)
                    if inner is None or not hasattr(inner, "visit"):
                        continue

                    def visit(node) -> bool:
                        if "Variable" in str(getattr(node, "kind", "")):
                            sym = getattr(node, "symbol", None)
                            if sym is not None:
                                _add_symbol(sym, allow_leaf=True)
                        return True
                    try:
                        inner.visit(visit)
                    except Exception as exc:
                        logger.debug("packed block-local walk failed: %s", exc)

            for sym in instances:
                body = getattr(sym, "body", None)
                if body is not None:
                    _collect_from_body(body)
        except Exception as e:
            logger.debug("%s: packed 成员符号收集失败: %s", __name__, e)
            return

        # 重新扫描当前图（成员节点可能晚建），按 "父节点存在 + 至少 2 个成员" 识别
        parent_members: dict[str, set] = {}
        for node_id in list(self.graph.nodes()):
            if "." not in node_id:
                continue
            parent_path, member_name = node_id.rsplit(".", 1)
            if parent_path in self.graph.nodes():
                parent_members.setdefault(parent_path, set()).add(member_name)

        # [iter_300/P12 + iter_305/P13.4] 覆盖未被引用的 struct 变量，并递归建
        # 嵌套成员（o.inner.a）：每层 offset 相对直接父成员，parent 链供查询换算。
        MAX_MEMBER_NODES = 5000
        created = 0

        def walk(members, parent_id, parent_node):
            nonlocal created
            for item in members:
                if created >= MAX_MEMBER_NODES:
                    logger.warning(
                        "_apply_packed_member_layout: 成员节点达到上限 %d，停止补齐",
                        MAX_MEMBER_NODES,
                    )
                    return
                node_id = f"{parent_id}.{item['name']}"
                w = item["width"]
                off = item["offset"]
                self._struct_layouts.setdefault(parent_id, {})[item["name"]] = (off, w)
                br = f"[{off}]" if w == 1 else f"[{off + w - 1}:{off}]"
                node = self.graph.get_node(node_id)
                if node is None:
                    from .graph.models import NodeKind, TraceNode
                    node = TraceNode(
                        id=node_id, name=item["name"],
                        module=getattr(parent_node, "module", "") if parent_node else "",
                        kind=NodeKind.SIGNAL,
                        width=(w - 1, 0) if w > 1 else (0, 0),
                        bit_range=br,
                        is_signed=item["signed"],
                        parent=parent_id,
                        parent_bit_start=off + w - 1,
                        parent_bit_end=off,
                        extra={"packed_member": True},
                    )
                    self.graph.add_trace_node(node)
                    created += 1
                else:
                    node.width = (w - 1, 0) if w > 1 else (0, 0)
                    node.is_signed = item["signed"]
                    node.parent = parent_id
                    node.parent_bit_start = off + w - 1
                    node.parent_bit_end = off
                    node.bit_range = br
                    if node.extra is None:
                        node.extra = {}
                    node.extra["packed_member"] = True
                walk(item.get("children") or [], node_id, node)

        def _resolve_struct_target(path: str) -> str:
            return path if path in self.graph.nodes() else ""

        targets: dict[str, object] = {}
        for path, sym in symbols.items():
            target = _resolve_struct_target(path)
            if target:
                targets[target] = sym
        for parent_path in set(parent_members) | set(targets):
            sym = targets.get(parent_path)
            if sym is None or parent_path not in self.graph.nodes():
                continue
            tree = self.adapter.get_packed_member_tree(sym)
            if not tree:
                continue
            walk(tree, parent_path, self.graph.get_node(parent_path))

    def _expand_struct_assignments(self):
        """按 packed 位偏移展开 struct 整体赋值，而不是按 member 名字。

        `p2 = p1` 是整块 packed value 的逐位拷贝。若两个 struct 的成员顺序
        不同，按名字连接会产生错误的驱动；这里用 member 的 LSB offset 对齐。
        """
        # 成员节点的 offset/width 由 packed layout pass 提供；提前跑一次，
        # 让本 pass 与最终布局使用同一份语义数据。
        self._apply_packed_member_layout()
        active_structs: set[str] = set()

        def _layout(struct_id: str) -> dict[str, tuple[int, int]]:
            layout = dict(self._struct_layouts.get(struct_id) or {})
            if layout:
                return layout
            for nid, node in self.graph._node_data.items():
                if getattr(node, "parent", None) != struct_id:
                    continue
                if node.parent_bit_start is None:
                    continue
                w = getattr(node, "width", None)
                if not isinstance(w, (tuple, list)) or len(w) < 2:
                    continue
                width = abs(int(w[0]) - int(w[1])) + 1
                off = (node.parent_bit_end if node.parent_bit_end is not None
                       else node.parent_bit_start)
                layout[nid.rsplit(".", 1)[-1]] = (int(off), width)
            return layout

        def _expand_pair(src_struct: str, dst_struct: str, orig) -> int:
            src_layout = _layout(src_struct)
            dst_layout = _layout(dst_struct)
            if not src_layout or not dst_layout:
                return 0
            added = 0
            for member, (doff, dwidth) in sorted(
                    dst_layout.items(), key=lambda item: item[1][0]):
                candidates = [
                    (sname, soff, sw)
                    for sname, (soff, sw) in src_layout.items()
                    if soff <= doff and doff + dwidth <= soff + sw
                ]
                if not candidates:
                    blocked_members.setdefault(dst_struct, set()).add(member)
                    continue
                exact = [c for c in candidates if c[1] == doff and c[2] == dwidth]
                if exact:
                    chosen = exact[0]
                elif len(candidates) == 1 and candidates[0][2] == dwidth:
                    chosen = candidates[0]
                else:
                    blocked_members.setdefault(dst_struct, set()).add(member)
                    continue
                src_member_id = f"{src_struct}.{chosen[0]}"
                dst_member_id = f"{dst_struct}.{member}"
                if src_member_id not in self.graph.nodes() or \
                        dst_member_id not in self.graph.nodes():
                    blocked_members.setdefault(dst_struct, set()).add(member)
                    continue
                self.graph.add_trace_edge(TraceEdge(
                    src=src_member_id, dst=dst_member_id,
                    kind=orig.kind,
                    assign_type=getattr(orig, "assign_type", "continuous"),
                    expression=f"{src_struct}.{chosen[0]}",
                    condition=getattr(orig, "condition", "") or "",
                    condition_chain=list(getattr(orig, "condition_chain", ()) or ()),
                    source_location=getattr(orig, "source_location", None)))
                added += 1
            return added

        blocked_members: dict[str, set[str]] = {}
        processed: set[tuple[str, str, str]] = set()
        for _round in range(32):
            progress = False
            for src_id, dst_id in list(self.graph.edges()):
                for orig in self.graph.get_edges(src_id, dst_id):
                    key = (src_id, dst_id, orig.kind.name)
                    if key in processed:
                        continue
                    processed.add(key)
                    if orig.kind not in (EdgeKind.DRIVER, EdgeKind.CONNECTION):
                        continue
                    if not _layout(src_id) or not _layout(dst_id):
                        continue
                    active_structs.update((src_id, dst_id))
                    if _expand_pair(src_id, dst_id, orig):
                        progress = True
            if not progress:
                break

        for sid in active_structs:
            layout = self._struct_layouts.get(sid)
            if layout:
                self._struct_members.setdefault(sid, set(layout))

        # [NEW] 为所有 struct 变量创建 MEMBER_SELECT 边
        # 类似 BIT_SELECT: data_out.data → data_out
        # 这允许从成员追溯到父 struct
        for struct_id, members in self._struct_members.items():
            if struct_id not in self.graph.nodes():
                continue

            for member in members:
                if member in blocked_members.get(struct_id, set()):
                    continue
                member_id = f"{struct_id}.{member}"
                if member_id in self.graph.nodes():
                    # 检查 MEMBER_SELECT 边是否已存在
                    existing = self.graph.get_edge(member_id, struct_id)
                    if not existing:
                        member_edge = TraceEdge(
                            src=member_id,
                            dst=struct_id,
                            kind=EdgeKind.BIT_SELECT,  # 复用 BIT_SELECT 类型
                            assign_type="internal",
                            expression=member,
                        )
                        self.graph.add_trace_edge(member_edge)

    def _create_hierarchical_bit_nodes(self):
        """方案C: 为位选择节点创建父子关系
        - 识别 data[3] / data[3:0] 形式的节点
        - 创建/找到父节点 data
        - 设置 child.parent = data
        - 创建聚合边 child → data (BIT_SELECT)
        - 重命名边: 所有引用 child 的边保持不变

        [ARCHITECTURE_TODOLIST #2 G3 Option 3 (通用方案 a) 2026-08-28 07:23]
        集成 pyslang native API (`_common.iter_bit_selects` + BitSelectHit).
        - helper 返回 BitSelectHit (full_id + base_chain + msb/lsb via pyslang eval)
        - 走 base_chain 创建多条 BIT_SELECT 边 (处理 struct.field.[] 嵌套场景):
          * chain=['top.data', 'top.data[3:0]'] -> 1 边 (top.data[3:0] -> top.data)
          * chain=['top.pkt', 'top.pkt.addr', 'top.pkt.addr[3:0]'] -> 2 边:
            (top.pkt.addr -> top.pkt) + (top.pkt.addr[3:0] -> top.pkt.addr)
        - 设 RangeSelect 4 属性 (bit_range / parent_bit_start / parent_bit_end / width)
        - ElementSelect 只创 BIT_SELECT 边, 不设 4 属性 (跟路径 A 一致)
        """
        from sv_query.trace.core.extractors._common import iter_bit_selects

        # [G3 Option 3 2026-08-28] target_module 为空时 (trace_signal 内部 build_graph 无 target),
        # 用首个 top instance 的实际名字当前缀, 跟 DriverExtractor 的 top.out[0] 前缀一致.
        # 否则产生 bare 'out[0]' duplicate 节点族, 破坏 driver trace 聚合 (for-loop 回归).
        instance_path = ''
        pyslang_root = None
        adapter_root = getattr(self.adapter, '_root', None)
        if adapter_root is not None:
            if hasattr(adapter_root, 'get_root'):
                pyslang_root = adapter_root.get_root()
            elif hasattr(adapter_root, 'topInstances'):
                pyslang_root = adapter_root

        if pyslang_root is None:
            # [2026-08-28 纪律修正] 原为 `return` (静默跳过全部位选处理)。
            # SemanticAdapter.__init__ 恒设 self._root, 故 None 只可能是调用方传错
            # adapter 类型 —— 静默 return 会让整张图的 BIT_SELECT 边凭空消失,
            # 且与"该设计本来就没有位选"无法区分。依 AGENTS.md 纪律 #2 改为显式报错。
            raise ValueError(
                f"GraphBuilder._create_hierarchical_bit_nodes: 无法从 adapter "
                f"({type(self.adapter).__name__}) 取得 pyslang root。"
                "位选处理需要 semantic root; 静默跳过会导致 BIT_SELECT 边全部缺失。"
            )

        if self.target_module:
            instance_path = self.target_module
        else:
            # 无 target: 用第一个 top instance 名当前缀 (匹配 DriverExtractor 行为)
            toplevel = pyslang_root.topInstances
            if len(toplevel) > 0:
                # [iter_184 加, iter_185 定性] safe_attr 兜住 name getter 异常 —
                # 真因 (SourceManager 生命周期, iter_185) 已修, 此处保留为廉价防御。
                tname = safe_str(safe_attr(toplevel[0], "name", ""))
                instance_path = tname if tname else ''

        # [G3 Option 3] Step 2: 遍历所有 top instance 拿 BitSelectHit
        # [iter_352 / PLAN P51.2] 每个 top 用自己的 hierarchicalPath/name；
        # 共用第一个 top 的 instance_path 会把 axi_crossbar 的位选错挂到
        # axi_adapter 命名空间，制造跨模块 parent 越界。
        top = pyslang_root.topInstances
        for i in range(len(top)):
            mod = top[i]
            instance_path = (safe_str(safe_attr(mod, "hierarchicalPath", ""))
                             or safe_str(safe_attr(mod, "name", "")) or "")

            for hit in iter_bit_selects(mod, instance_path=instance_path):
                # [G3 Option 3 2026-08-28] 符号下标 (e.g. for-loop 里 q[i] / generate out[i]):
                # index=None (变量 i 非字面量), 但仍要走 base_chain 创 BIT_SELECT 边 + 设 parent
                # (pre-G3 regex helper 无条件为 graph 已有节点反推 parent, 保持对齐).
                if hit.select_kind == 'RangeSelect' and (hit.msb is None or hit.lsb is None):
                    # 参数位选边界不 evaluate (节点 ID 用 raw text), 仍走 BIT_SELECT 边
                    pass

                # base_chain 最后一位是 immediate parent 含 sel 后缀
                # 前面是 ancestor chain
                # 走链上每个相邻对创 BIT_SELECT 边
                chain = hit.base_chain
                if len(chain) < 2:
                    # 只有 immediate 没 ancestor (e.g. simple RangeSelect 都在 chain[0])
                    continue

                # 创各 chain entry 对应的 TraceNode (如果不存在)
                # 从 ancestor 到 immediate 逐一创节点 + 创 BIT_SELECT 边
                for j in range(1, len(chain)):
                    parent_id = chain[j - 1]
                    child_id = chain[j]

                    # [G3 Option 3 2026-08-28] 符号下标 (e.g. for-loop q[i], i 是变量):
                    # _extract_base_chain 把 sel 转成 [?] placeholder 但 graph 实际节点是 q[i] (raw text).
                    # 用 hit.full_id (保留原始 [i]) 覆盖末位 child_id, 才能匹配 DriverExtractor 建的节点.
                    # [FIX iter_071 2026-08-29] 只在 chain 末位含 '?' placeholder 时覆盖 —
                    # 多级 ElementSelect (data_o[i][j]) 的 chain 末位已完整 ('top.data_o[2][1]'),
                    # 无条件下用 full_id 首个 '[' 起的整个 select 文本追加, 会错拼成
                    # data_o[0][0][0] (多一个维度), 导致 data_o[i][j] → data_o[i] 聚合边缺失
                    # (test_sub_bytes_genvar_iteration 失败根因).
                    if j == len(chain) - 1 and hit.full_id and '?' in child_id:
                        # full_id 是 'q[i]' (无 instance_path 前缀), child_id 是 'top.q[?]' (有前缀)
                        # 用 full_id 的 select 文本替换 chain 末位的 placeholder
                        bracket = hit.full_id.find('[')
                        if bracket > 0:
                            sel_text = hit.full_id[bracket:]  # '[i]' or '[3:0]'
                            base_no_sel = child_id.rsplit('[', 1)[0] if '[' in child_id else child_id
                            child_id = f"{base_no_sel}{sel_text}"

                    # 确保 parent 节点存在
                    if parent_id not in self.graph.nodes():
                        parent_node = TraceNode(
                            id=parent_id,
                            name=parent_id.rsplit('.', 1)[-1],
                            module=instance_path or '',
                            kind=NodeKind.SIGNAL,
                            width=None,
                            file='',
                            line=0,
                        )
                        self.graph.add_trace_node(parent_node)

                    # [P194.5.17] The elaborated select proves the parent is at
                    # least this wide; driver width extraction can miss
                    # parameterized generate widths (SERV cnt_lsb[2:0]).
                    if (j == len(chain) - 1 and hit.msb is not None
                            and hit.lsb is not None):
                        parent_node = self.graph.get_node(parent_id)
                        want = max(hit.msb, hit.lsb)
                        if parent_node is not None and parent_node.width:
                            have = abs(int(parent_node.width[0])
                                       - int(parent_node.width[1])) + 1
                            if want + 1 > have:
                                parent_node.width = (want, 0)

                    # 确保 child 节点存在
                    child_node = self.graph.get_node(child_id)
                    if child_node is None:
                        child_node = TraceNode(
                            id=child_id,
                            name=child_id.rsplit('.', 1)[-1],
                            module=instance_path or '',
                            kind=NodeKind.SIGNAL,
                            width=None,
                            file='',
                            line=hit.line,
                        )
                        self.graph.add_trace_node(child_node)

                    # 设 child.parent
                    child_node.parent = parent_id

                    # [G3 Option 3] RangeSelect 4 属性 (只在最末位 child, 即 hit.full_id 对应节点)
                    if j == len(chain) - 1 and hit.select_kind == 'RangeSelect' and hit.msb is not None and hit.lsb is not None:
                        msb, lsb = hit.msb, hit.lsb
                        child_node.bit_range = f"[{msb}:{lsb}]"
                        child_node.parent_bit_start = min(msb, lsb)
                        child_node.parent_bit_end = max(msb, lsb)
                        child_node.width = (max(msb, lsb), min(msb, lsb))

                    if child_node.kind is None:
                        child_node.kind = NodeKind.SIGNAL

                    # 创 BIT_SELECT 边
                    agg_edge = TraceEdge(
                        src=child_id,
                        dst=parent_id,
                        kind=EdgeKind.BIT_SELECT,
                    )
                    self.graph.add_trace_edge(agg_edge)

    def get_extractor(self, name: str) -> object | None:
        return self._extractors.get(name)

    def _extract_all_nodes(self):
        for _name, extractor in self._extractors.items():
            result = extractor.extract()
            for node in result.nodes:
                self.graph.add_trace_node(node)

    def _extract_all_edges(self):
        for _name, extractor in self._extractors.items():
            result = extractor.extract()
            for edge in result.edges:
                self.graph.add_trace_edge(edge)
            # [REFACTOR 2026-08-07 A计划] 收集 expr_trees/const_map/func_info (从 semantic AST, 消灭 viz 源码重读)
            if getattr(result, 'expr_trees', None):
                self.graph._expr_trees.update(result.expr_trees)
            if getattr(result, 'const_map', None):
                self.graph._const_map.update(result.const_map)
            if getattr(result, 'func_info', None):
                self.graph._func_info.update(result.func_info)
            for unknown in getattr(result, 'unknowns', ()) or ():
                self.graph.add_unknown(unknown)
            # [iter_129] interface 成员桥需要 connection 结果里的端口连接信息
            if getattr(result, 'interface_links', None):
                if not hasattr(self.graph, "_interface_links"):
                    self.graph._interface_links = []
                self.graph._interface_links.extend(result.interface_links)

        # [P0-3] 设置 interface 信号的 modport_dir
        self._set_interface_modport_dirs()
        # [iter_129] interface 成员级桥 (实例端口成员 ↔ interface 实例成员)
        self._bridge_interface_member_signals()

    def _bridge_interface_member_signals(self):
        """[iter_129 候选3] interface 成员级连接桥.

        connection_extractor 收集 interface 端口连接 (interface_links):
        (inst_path, port_name, iface_name, members, parent_member_prefix).
        例: writer u_w(.b(bf)) → ('top.u_w', 'b', 'bus_if', ['addr','data'],
        'top.bf')。

        此 pass 在 driver 边全部就绪后执行, 对每个成员信号建**单向桥**:
        - 实例内部驱动该成员 (实例侧成员有 incoming DRIVER, e.g. writer 内
          assign b.addr=a → top.u_w.b.addr ← top.u_w.a) → 桥方向
          实例成员 → interface 实例成员 (top.u_w.b.addr → top.bf.addr),
          fanin(top.bf.addr) 能穿透到 writer 内部驱动链。
        - 实例只读该成员 (无 incoming DRIVER, e.g. slave assign l=b.addr) →
          桥方向 interface 实例成员 → 实例成员 (top.bf.addr → top.u_slv.b.addr),
          fanin(实例内部读方) 能跨回 interface 线。
        双向线本质: 两侧都建会让 fanin(端口成员) 把无驱动的 interface 线当
        假源 (实测 [a, bf.addr, u_w.a]); 按"谁驱动谁"单向建模与普通端口一致。
        """
        from sv_query.trace.core.graph.models import EdgeKind, TraceEdge

        links = getattr(self.graph, "_interface_links", [])
        for (inst_path, port_name, _iface_name, members, parent_prefix) in links:
            inst_member_base = f"{inst_path}.{port_name}"
            for member in members:
                inst_member_id = f"{inst_member_base}.{member}"
                parent_member_id = f"{parent_prefix}.{member}"
                if inst_member_id not in self.graph._node_data:
                    continue
                # 实例侧成员是否被实例内部驱动 (非自环 DRIVER incoming)
                inst_driven = any(
                    (src, dst) != (inst_member_id, inst_member_id)
                    and any(e.kind == EdgeKind.DRIVER and e.assign_type != "internal"
                            for e in self.graph._edge_data.get((src, dst), []))
                    for src, dst in list(self.graph.edges())
                    if dst == inst_member_id
                )
                if parent_member_id not in self.graph._node_data:
                    # 占位: 未出现的 interface 实例成员 (顶层未引用) 也建,
                    # 让桥稳定存在 (只读方 fanin 需要目标节点)
                    from sv_query.trace.core.graph.models import NodeKind, TraceNode
                    # [iter_285 / PLAN P2.1] TraceNode.width 是必填; 这里原先漏传 →
                    # 带 interface 的设计直接 TypeError 崩溃 (P2.1 边缘回归暴露)。
                    # 位宽优先沿用实例侧成员, 退化时用 (0, 0) sentinel。
                    _inst_node = self.graph.get_node(inst_member_id)
                    self.graph.add_trace_node(TraceNode(
                        id=parent_member_id,
                        name=member,
                        module=parent_prefix,
                        kind=NodeKind.SIGNAL,
                        width=_inst_node.width if _inst_node is not None else (0, 0),
                    ))
                # 单向桥: 驱动方 → 观察方
                if inst_driven:
                    # 实例内部驱动成员 (writer 型): 实例成员 → interface 成员
                    if (inst_member_id, parent_member_id) not in self.graph._edge_data:
                        self.graph.add_trace_edge(TraceEdge(
                            src=inst_member_id, dst=parent_member_id,
                            kind=EdgeKind.CONNECTION, assign_type="connection"))
                else:
                    # 实例只读 (slave 型): interface 成员 → 实例成员
                    if (parent_member_id, inst_member_id) not in self.graph._edge_data:
                        self.graph.add_trace_edge(TraceEdge(
                            src=parent_member_id, dst=inst_member_id,
                            kind=EdgeKind.CONNECTION, assign_type="connection"))

    def _set_interface_modport_dirs(self):
        """设置 interface 信号的 modport_dir 属性

        [P2] 同时为未被驱动的 interface 信号创建 placeholder 节点
        """
        # Build interface_ports map for each module
        for module in self.adapter.get_modules():
            module_name = self.adapter.get_module_name(module)

            interface_ports = {}  # port_name -> (interface_name, modport_name)
            interface_signals = {}  # (port_name, signal_name) -> direction

            try:
                # [FIX] Navigate through InstanceSymbol -> body -> definition -> syntax
                # InstanceSymbol doesn't have direct 'header' attribute
                module_header = None
                if hasattr(module, "body") and safe_attr(module, "body", []):
                    definition = getattr(safe_attr(module, "body", []), "definition", None)
                    if definition and hasattr(definition, "syntax") and definition.syntax:
                        module_header = getattr(definition.syntax, "header", None)

                if module_header and hasattr(module_header, "ports") and hasattr(module_header.ports, "ports"):
                    for item in module_header.ports.ports:
                        if not hasattr(item, "kind") or item.kind != pyslang.SyntaxKind.ImplicitAnsiPort:
                            continue
                        try:
                            h = getattr(item, "header", None)
                            decl = getattr(item, "declarator", None)
                        except AttributeError:
                            continue
                        if h is None or decl is None:
                            continue
                        if hasattr(h, "kind") and "InterfacePortHeader" in str(h.kind):
                            port_name = safe_str(safe_attr(decl, "name", "")).value if hasattr(safe_str(safe_attr(decl, "name", "")), "value") else str(safe_str(safe_attr(decl, "name", "")))
                            interface_name = None
                            if hasattr(h, "nameOrKeyword"):
                                nk = h.nameOrKeyword
                                interface_name = nk.rawText if hasattr(nk, "rawText") else str(nk)
                            modport_name = None
                            if hasattr(h, "modport") and hasattr(h.modport, "member"):
                                member_val = h.modport.member
                                # [iter_183] safe_attr (hasattr 不吞 UnicodeDecodeError)
                                modport_name = safe_str(safe_attr(member_val, "name", "")) or str(member_val)
                            if port_name and interface_name:
                                interface_ports[port_name.strip()] = (interface_name, modport_name)

                                # 获取该 modport 的所有信号及其方向
                                modport_signals = self.adapter.get_interface_modport_signals(
                                    interface_name, modport_name
                                )
                                for sig_name, sig_dir in modport_signals.items():
                                    interface_signals[(port_name.strip(), sig_name)] = sig_dir
            except (ValueError, AttributeError, TypeError) as _e:
                logger.debug("提取失败 ((ValueError, AttributeError, TypeError)): %s", _e)

            # For each node in the graph that's in this module
            existing_interface_signals = set()
            for node_id, node in self.graph._node_data.items():
                if node.module != module_name:
                    continue

                # Check if node is an interface signal (e.g., "top.m.data")
                # node_id format: module.port.signal
                if "." in node_id:
                    parts = node_id.split(".")
                    # port is the second part (index 1): e.g., 'm' from 'top.m.data'
                    if len(parts) >= 2 and parts[1] in interface_ports:
                        port_name = parts[1]
                        # signal is the third part (index 2): e.g., 'data' from 'top.m.data'
                        signal_name = parts[2] if len(parts) >= 3 else parts[1]
                        interface_name, modport_name = interface_ports[port_name]

                        # Get signal direction from interface
                        signal_dir = self.adapter.get_interface_modport_signals(interface_name, modport_name).get(
                            signal_name
                        )
                        if signal_dir:
                            node.modport_dir = signal_dir
                            existing_interface_signals.add((port_name, signal_name))

            # [P2] 为未被驱动的 interface 信号创建 placeholder 节点
            for (port_name, signal_name), signal_dir in interface_signals.items():
                if (port_name, signal_name) in existing_interface_signals:
                    continue

                node_id = f"{module_name}.{port_name}.{signal_name}"
                if node_id in self.graph._node_data:
                    continue

                # 创建 placeholder 节点
                from sv_query.trace.core.graph.models import NodeKind, TraceNode

                placeholder = TraceNode(
                    id=node_id, name=signal_name, module=module_name, kind=NodeKind.SIGNAL, width=(0, 0)
                )
                placeholder.modport_dir = signal_dir
                self.graph.add_trace_node(placeholder)

    def _upgrade_reg_nodes(self):
        """Upgrade node kind to REG if it's driven by a CLOCK edge.
        Only upgrade the direct target, NOT bit-select parents."""
        for (_src, dst), edges in self.graph._edge_data.items():
            # [FIX] edges 是 List[TraceEdge]，需要遍历
            for edge in edges:
                if edge.kind == EdgeKind.CLOCK:
                    # Only upgrade the direct target
                    if "[" not in dst:  # Not a bit-select
                        node = self.graph._node_data.get(dst)
                        if node and node.kind != NodeKind.REG:
                            was_port = getattr(node, "is_port", False)
                            node.kind = NodeKind.REG
                            if was_port:
                                node.is_port = True

    def _synthesize_missing_bit_bridges(self) -> None:
        """[iter_293 / PLAN P5.5 F4] bus↔bus 连接/赋值的位桥（缺位一侧合成位节点）。

        iter_137/143 的位桥只在**两侧位节点都已存在**时补边；纯总线连接
        （`sub .y(w)`、`assign y = a`）两侧都没有位节点 → 位查询停在总线。

        本 pass 的两种模式（环境变量 `SVQ_BIT_BRIDGE`）：
          - `one`（默认）: 只处理**一侧已有位节点**的连接 —— 给缺位一侧补位节点，
            再建位对位边。不改 iter_126 的"纯总线不造假节点"契约。
          - `full`: 纯总线连接也两侧合成位节点（`i ↔ i` 同索引），位查询可全贯通；
            图会变大（verilog-axi 实测见迭代记录），需显式开启。

        覆盖两类边：CONNECTION（端口/网络连接）与 DRIVER（`assign bus = bus`）。
        合成节点**不加 BIT_SELECT 聚合边**（防父总线提升污染），并受总量上限保护。
        """
        import os as _os

        from .graph.models import NodeKind, TraceEdge

        mode = (_os.environ.get("SVQ_BIT_BRIDGE") or "one").strip().lower()
        if mode not in ("one", "full"):
            logger.warning("SVQ_BIT_BRIDGE 取值非法 (%r)，用默认 one", mode)
            mode = "one"

        MAX_NEW_NODES = 30000
        new_nodes = 0
        new_edges = 0

        def width_of(node) -> int | None:
            w = getattr(node, "width", None)
            if isinstance(w, (tuple, list)) and len(w) >= 2:
                try:
                    return abs(int(w[0]) - int(w[1])) + 1
                except (TypeError, ValueError):
                    return None
            return None

        def has_bits(base: str, width: int) -> bool:
            return any(f"{base}[{i}]" in self.graph._node_data for i in range(width))

        def ensure_bit(base: str, bit: int) -> str | None:
            nonlocal new_nodes
            bit_id = f"{base}[{bit}]"
            if bit_id in self.graph._node_data:
                return bit_id
            base_node = self.graph.get_node(base)
            if base_node is None:
                return None
            if new_nodes >= MAX_NEW_NODES:
                logger.warning(
                    "_synthesize_missing_bit_bridges: 新节点达到上限 %d，停止（图可能不完整）",
                    MAX_NEW_NODES,
                )
                return None
            self.graph.add_trace_node(TraceNode(
                id=bit_id,
                name=f"{base.rsplit('.', 1)[-1]}[{bit}]",
                module=getattr(base_node, "module", ""),
                kind=NodeKind.SIGNAL,
                width=(0, 0),
                parent=base,
                parent_bit_start=bit,
                parent_bit_end=bit,
                bit_range=f"[{bit}]",
                # [iter_304 / PLAN P13.3] 位节点继承声明 signedness（供输出/扩展判断）
                is_signed=getattr(base_node, "is_signed", None),
            ))
            new_nodes += 1
            return bit_id

        def add_edge(a: str | None, b: str | None, kind) -> None:
            nonlocal new_edges
            if a is None or b is None:
                return
            if any(e.kind == kind for e in self.graph._edge_data.get((a, b), [])):
                return
            self.graph.add_trace_edge(TraceEdge(src=a, dst=b, kind=kind, assign_type="continuous"))
            new_edges += 1

        # 最多 3 轮：合成位节点会让"另一侧有位"的 pair 变为可处理（端口/内部
        # DRIVER 的先后顺序不应影响结果）。稳定或达上限即停。
        def _is_bit_like(nid: str) -> bool:
            """[iter_307 / PLAN P13.6] 位节点 vs unpacked array 元素节点。

            array 元素 id 也带 `[index]`（mem[1]），但它本身是完整元素（宽度=元素宽度），
            应参与位桥；真正的位/切片节点才跳过。
            """
            if "[" not in nid:
                return False
            node = self.graph.get_node(nid)
            return not (node is not None and (node.extra or {}).get("array_element"))

        for _round in range(3):
            before_nodes, before_edges = new_nodes, new_edges
            for (src, dst), edges in list(self.graph._edge_data.items()):
                if _is_bit_like(src) or _is_bit_like(dst):
                    continue
                kinds = {e.kind for e in edges}
                is_conn = EdgeKind.CONNECTION in kinds
                is_drv = EdgeKind.DRIVER in kinds
                if not (is_conn or is_drv):
                    continue
                src_node = self.graph.get_node(src)
                dst_node = self.graph.get_node(dst)
                if src_node is None or dst_node is None:
                    continue
                if src_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                    continue
                if dst_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                    continue
                w = width_of(src_node)
                if not w or w <= 1 or w != width_of(dst_node):
                    continue

                # DRIVER 只对**直接拷贝**（assign y = a）做同索引位桥：
                # 算术/逻辑表达式（s = a + b）的位映射不是同索引（进位/移位），
                # 合成会给出错误的位依赖。CONNECTION 是网络连接，同索引恒成立。
                if is_drv and not is_conn:
                    src_short = src.rsplit(".", 1)[-1]
                    drv_edges = [e for e in edges if e.kind == EdgeKind.DRIVER]
                    if not drv_edges or any((e.expression or "") != src_short for e in drv_edges):
                        continue
                    # dst 已有位级驱动（多驱动/部分赋值）→ 不做，避免把总线拷贝
                    # 混进已有位驱动（语义是多驱动解析，不是同索引覆盖）
                    if any(f"{dst}[{i}]" in self.graph._node_data
                           and any(True for _ in self.graph.predecessors(f"{dst}[{i}]"))
                           for i in range(w)):
                        continue

                src_has = has_bits(src, w)
                dst_has = has_bits(dst, w)
                if src_has and dst_has:
                    continue  # iter_137 已处理
                if mode != "full" and not (src_has or dst_has):
                    continue  # one 模式：纯总线不合成

                edge_kind = EdgeKind.CONNECTION if is_conn else EdgeKind.DRIVER
                for i in range(w):
                    sb = ensure_bit(src, i) if (mode == "full" or src_has or dst_has) else None
                    db = ensure_bit(dst, i) if (mode == "full" or src_has or dst_has) else None
                    add_edge(sb, db, edge_kind)

            if (new_nodes, new_edges) == (before_nodes, before_edges):
                break

        if new_nodes or new_edges:
            logger.info(
                "_synthesize_missing_bit_bridges (%s): +%d 位节点 / +%d 位边",
                mode, new_nodes, new_edges,
            )

    def _lower_port_ternaries(self):
        """[P77] 把 input port 上的简单 ternary lower 成表达式子图。

        根因: ConnectionExtractor 只保留 port->signal_name，丢掉 ConditionalOp。
        这里从 semantic AST 取回 expression，生成:
          cond -> OP_TERNARY (BRANCH_CONDITION)
          true/false branch -> OP_TERNARY (BRANCH_TRUE/FALSE)
          OP_TERNARY -> target (BRANCH_RESULT)
        同时给真实数据分支加 conditional DRIVER，保持 fanin/controlflow 一致。
        """
        from .graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode

        lowered = 0
        for wrapper in self.adapter.get_module_instances():
            inst = getattr(wrapper, "_symbol", wrapper)
            try:
                hp = str(inst.hierarchicalPath)
            except (AttributeError, UnicodeDecodeError, TypeError):
                continue
            host = hp.rsplit(".", 1)[0] if "." in hp else "top"
            for pc in getattr(inst, "portConnections", []):
                lowered += self._lower_one_port_ternary(
                    pc, hp, host, EdgeKind, NodeKind, TraceEdge, TraceNode)
        if lowered:
            logger.debug("_lower_port_ternaries: lowered %d", lowered)

    def _lower_one_port_ternary(self, pc, hp, host, EdgeKind, NodeKind,
                                TraceEdge, TraceNode) -> int:
        target, expr, cond = self._port_ternary_info(pc, hp)
        if target is None:
            return 0
        branches = self._port_ternary_branches(expr, host, cond)
        if branches is None:
            return 0
        self._emit_port_ternary(target, host, cond, expr, branches,
                                EdgeKind, NodeKind, TraceEdge, TraceNode)
        return 1

    @staticmethod
    def _port_ternary_signal(expr) -> str | None:
        """简单 signal ref：NamedValue / Conversion / Unary(~d) -> d。"""
        if expr is None:
            return None
        if getattr(expr, "symbol", None) is not None:
            try:
                return str(expr.symbol.name)
            except (UnicodeDecodeError, TypeError):
                return None
        if "Conversion" in str(getattr(expr, "kind", "")):
            return GraphBuilder._port_ternary_signal(getattr(expr, "operand", None))
        if "Unary" in str(getattr(expr, "kind", "")):
            return GraphBuilder._port_ternary_signal(getattr(expr, "operand", None))
        return None

    def _port_ternary_info(self, pc, hp):
        """返回 (target, expr, cond)，不满足简单 ternary 则 target=None。"""
        try:
            port = str(pc.port.name)
        except (AttributeError, UnicodeDecodeError, TypeError):
            return None, None, None
        target = f"{hp}.{port}"
        tnode = self.graph.get_node(target)
        if tnode is None or getattr(tnode.kind, "name", "") != "PORT_IN":
            return None, None, None
        expr = getattr(pc, "expression", None)
        if "Conditional" not in str(getattr(expr, "kind", "")):
            return None, None, None
        conds = getattr(expr, "conditions", None) or []
        cond = self._port_ternary_signal(conds[0].expr) if conds else None
        return (target, expr, cond) if cond else (None, None, None)

    def _port_ternary_branches(self, expr, host, cond):
        """简单分支 -> (true_id, false_id)；不支持返回 None。"""
        true_sig = self._port_ternary_signal(expr.left)
        false_sig = self._port_ternary_signal(expr.right)
        if not true_sig or not false_sig:
            return None
        ids = (f"{host}.{true_sig}", f"{host}.{false_sig}")
        if any(i not in self.graph for i in ids):
            return None
        return ids

    def _emit_port_ternary(self, target, host, cond, expr, branches,
                           EdgeKind, NodeKind, TraceEdge, TraceNode) -> None:
        true_id, false_id = branches
        op_id = f"{target}.ternary_{cond}"
        if op_id in self.graph:
            return
        cond_id = f"{host}.{cond}"
        tnode = self.graph.get_node(target)
        if not hasattr(self.graph, "_port_ternary_targets"):
            self.graph._port_ternary_targets = set()
        self.graph._port_ternary_targets.add(target)
        self.graph.add_trace_node(TraceNode(
            id=op_id, name=f"?: ({cond})", module=host,
            kind=NodeKind.OP_TERNARY, width=getattr(tnode, "width", (0, 0)),
            extra={"op": "Ternary", "sel_label": cond},
        ))
        for src, kind in ((cond_id, EdgeKind.BRANCH_CONDITION),
                          (true_id, EdgeKind.BRANCH_TRUE),
                          (false_id, EdgeKind.BRANCH_FALSE)):
            self.graph.add_trace_edge(TraceEdge(src=src, dst=op_id, kind=kind))
        self.graph.add_trace_edge(TraceEdge(
            src=op_id, dst=target, kind=EdgeKind.BRANCH_RESULT))
        self._add_port_ternary_driver(true_id, target, cond, str(expr.left), TraceEdge, EdgeKind)
        self._add_port_ternary_driver(false_id, target, f"!({cond})", str(expr.right), TraceEdge, EdgeKind)

    def _add_port_ternary_driver(self, src: str, dst: str, cond: str,
                                 text: str, TraceEdge, EdgeKind) -> None:
        if any(e.kind == EdgeKind.DRIVER and e.assign_type != "port_ternary"
               for e in self.graph.get_edges(src, dst)):
            return
        self.graph.add_trace_edge(TraceEdge(
            src=src, dst=dst, kind=EdgeKind.DRIVER,
            assign_type="port_ternary", condition=cond,
            condition_chain=[cond], expression=text,
        ))

    def _elaborate_wrapper_passthroughs(self):
        """[iter_276] wrapper 直通边 —— **纯图 + 实例路径**实现。

        旧实现遍历"模块定义端口"(如 `axi_ram_wr_rd_if.s_axi_awready`), 靠
        `port_to_module_type` 的 short name 字符串把实例对上。那是双命名空间时代的
        产物: 它要求模块定义端口节点存在, 于是 Load/Clock extractor 造出的影子节点
        反过来成了它的前提 —— 这也是"阴影节点清理 pass"删不掉的根因。

        新实现只看图里的实例端口节点 (id 形如 `top.G[0].u_mid.y`):
          对每个实例端口 P = `I.p` (至少两级实例路径, 排除顶层 `top.p`),
          找同一实例子树下**同名**的端口 D = `I.<...>.p`:
            - P 是 PORT_OUT: D --DRIVER(wrapper_passthrough)--> P
            - P 是 PORT_IN : P --DRIVER(wrapper_passthrough)--> D
          仅当 (src,dst) 还没有 DRIVER 边时补。

        语义不变: "wrapper 端口由内部同名的子实例端口直通驱动"。
        """
        from .graph.models import TraceEdge

        nodes = list(self.graph._node_data)
        added = 0

        for port_id in nodes:
            parts = port_id.split(".")
            if len(parts) < 3:            # 顶层端口 (top.a) 不算 wrapper
                continue
            node = self.graph._node_data.get(port_id)
            if node is None:
                continue
            kind = node.kind.name
            if kind not in ("PORT_OUT", "PORT_IN"):
                continue
            if port_id in getattr(self.graph, "_port_ternary_targets", set()):
                continue

            inst_path, port_name = port_id.rsplit(".", 1)
            prefix = inst_path + "."
            suffix = "." + port_name
            for deep_id in nodes:
                if deep_id == port_id or not deep_id.startswith(prefix):
                    continue
                if not deep_id.endswith(suffix):
                    continue
                deep_node = self.graph._node_data.get(deep_id)
                if deep_node is None or deep_node.kind.name not in ("PORT_OUT", "PORT_IN"):
                    continue
                if deep_id in getattr(self.graph, "_port_ternary_targets", set()):
                    continue
                edge_src, edge_dst = (
                    (port_id, deep_id) if kind == "PORT_IN" else (deep_id, port_id)
                )
                already = any(
                    e.kind == EdgeKind.DRIVER
                    for e in self.graph._edge_data.get((edge_src, edge_dst), [])
                )
                if already:
                    continue
                self.graph.add_trace_edge(TraceEdge(
                    src=edge_src, dst=edge_dst,
                    kind=EdgeKind.DRIVER, assign_type="wrapper_passthrough",
                ))
                added += 1

        logger.debug("_elaborate_wrapper_passthroughs: added %d passthrough edges", added)

    def _semantic_clock_nodes(self) -> set[str]:
        nodes: set[str] = set()
        for edges in self.graph._edge_data.values():
            nodes.update(e.src for e in edges if e.kind == EdgeKind.CLOCK)
        return nodes

    def _propagate_connection_clock(self, clock_nodes: set[str]) -> None:
        queue = list(clock_nodes)
        while queue:
            nid = queue.pop()
            node = self.graph.get_node(nid)
            if node is not None:
                node.is_clock = True
            for (src, dst), edges in self.graph._edge_data.items():
                if src != nid and dst != nid:
                    continue
                other = dst if src == nid else src
                if (other not in clock_nodes
                        and any(e.kind == EdgeKind.CONNECTION for e in edges)):
                    clock_nodes.add(other)
                    queue.append(other)

    def _clock_alias_targets(self, clock_nodes: set[str]) -> set[str]:
        targets: set[str] = set()
        for (src, dst), edges in self.graph._edge_data.items():
            if src not in clock_nodes and dst not in clock_nodes:
                continue
            leaf = src.rsplit(".", 1)[-1]
            if any(e.kind == EdgeKind.DRIVER and not e.condition
                   and e.expression.strip() == leaf for e in edges):
                targets.update((src, dst))
        return targets

    def _mark_special_signals(self):
        # Clock identity comes only from semantic CLOCK edges + direct-copy
        # DRIVER aliases + CONNECTION propagation; names never decide it.
        clocks = self._semantic_clock_nodes()
        while True:
            self._propagate_connection_clock(clocks)
            aliases = self._clock_alias_targets(clocks)
            if aliases <= clocks:
                break
            clocks |= aliases

        # [P199.22] Reset identity comes only from semantic RESET edges.
        for edges in self.graph._edge_data.values():
            for edge in edges:
                if edge.kind != EdgeKind.RESET:
                    continue
                node = self.graph.get_node(edge.src)
                if node is not None:
                    node.is_reset = True

    def stats(self) -> dict:
        return {"nodes": self.graph.number_of_nodes(), "edges": self.graph.number_of_edges(), **self.graph.stats()}


# ==============================================================================
# [补丁] 修复多事件敏感信号列表的时钟提取 (2026-05-09)
# 原因: 27690eb commit 删除了 _extract_reset_from_event_ctrl,导致
#       @(posedge clk_a or negedge rst_a_n) 只能提取到 clk_a
# ==============================================================================
