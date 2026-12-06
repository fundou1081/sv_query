# ==============================================================================
# graph_builder.py - Builder Layer
# ==============================================================================

from __future__ import annotations

import logging
from typing import Any

from .._safe import safe_attr, safe_str  # [iter_182]
from .builder.context import GraphBuildContext
from .builder.graph_pipeline import GraphPipeline, Stage
from .builder.passes.bit_expansion import (
    create_hierarchical_bit_nodes,
    expand_bus_conn_bit_bridges,
    expand_slice_bit_nodes,
    synthesize_missing_bit_bridges,
)
from .builder.passes.expression_ir import attach_expression_ir
from .builder.passes.interface import (
    bridge_interface_member_signals,
    set_interface_modport_dirs,
)
from .builder.passes.marking import (
    mark_dynamic_provenance,
    mark_function_calls,
    mark_runtime_system_calls,
)
from .builder.passes.port_ternary import lower_port_ternaries
from .builder.passes.struct_layout import (
    apply_packed_member_layout,
    collect_struct_members,
    expand_struct_assignments,
)
from .builder.subroutine_expander import SubroutineExpander
from .connection_extractor import ConnectionExtractor  # [P1 cycle 9b] re-export 保兼容
from .driver_extractor import DriverExtractor  # [P1 cycle 8] re-export 保兼容
from .extractor_models import ExtractorResult  # [P1 cycle 9] 共享 (避免循环 import)
from .graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge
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

    def _attach_expression_ir(self):
        attach_expression_ir(GraphBuildContext(
            self.graph, self.adapter, instance_paths=self._instance_paths))

    def _expand_slice_bit_nodes(self):
        expand_slice_bit_nodes(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))

    def _expand_bus_conn_bit_bridges(self):
        expand_bus_conn_bit_bridges(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))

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
        collect_struct_members(GraphBuildContext(
            self.graph, self.adapter,
            struct_members=self._struct_members,
            struct_layouts=self._struct_layouts))

        # [DEBUG]
        # print(f"[DEBUG] _collect_struct_members: {self._struct_members}")

    def _mark_dynamic_provenance(self):
        mark_dynamic_provenance(GraphBuildContext(self.graph, self.adapter))

    def _mark_function_calls(self):
        mark_function_calls(GraphBuildContext(self.graph, self.adapter))

    def _mark_runtime_system_calls(self):
        mark_runtime_system_calls(GraphBuildContext(self.graph, self.adapter))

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
        apply_packed_member_layout(GraphBuildContext(
            self.graph, self.adapter,
            struct_members=self._struct_members,
            struct_layouts=self._struct_layouts))

    def _expand_struct_assignments(self):
        expand_struct_assignments(GraphBuildContext(
            self.graph, self.adapter,
            struct_members=self._struct_members,
            struct_layouts=self._struct_layouts))

    def _create_hierarchical_bit_nodes(self):
        create_hierarchical_bit_nodes(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))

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
        bridge_interface_member_signals(GraphBuildContext(self.graph, self.adapter))

    def _set_interface_modport_dirs(self):
        set_interface_modport_dirs(GraphBuildContext(self.graph, self.adapter))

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

    def _synthesize_missing_bit_bridges(self):
        synthesize_missing_bit_bridges(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))

    def _lower_port_ternaries(self):
        lower_port_ternaries(GraphBuildContext(self.graph, self.adapter))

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
