from __future__ import annotations

import logging
from re import match

from .builder.context import GraphBuildContext
from .builder.graph_pipeline import GraphPipeline, Stage
from .builder.passes.bit_expansion import (
    create_hierarchical_bit_nodes,
    expand_bus_conn_bit_bridges,
    synthesize_missing_bit_bridges,
)
from .builder.passes.connection_mapping import (
    map_connection_records,
    validate_connection_records,
)
from .builder.passes.expression_ir import attach_expression_ir
from .builder.passes.generate_block_map import capture_generate_block_map
from .builder.passes.instances import configure_instance_paths, find_target_top
from .builder.passes.interface import (
    materialize_interface_provenance,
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
from .builder.passes.typed_applicability import apply_typed_applicability
from .builder.subroutine_expander import SubroutineExpander
from .connection_extractor import ConnectionExtractor  # [P1 cycle 9b] re-export 保兼容
from .driver_extractor import DriverExtractor  # [P1 cycle 8] re-export 保兼容
from .graph.array_metadata import ArrayInfo, array_bounds
from .graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge
from .semantic.endpoint_binder import EndpointBinder
from .semantic.layout_resolver import has_authoritative_layout
from .semantic_adapter import SemanticAdapter

logger = logging.getLogger(__name__)
__all__ = ["GraphBuilder"]
def _array_element_meta(node_id, node):
    if node is not None and node.parent:
        return node.parent, not node_id.rsplit("[", 1)[-1].rstrip("]").isdigit()
    m = match(r"^(.+)\[([^\]]+)\]$", node_id)
    return (m.group(1), not m.group(2).isdigit()) if m else (None, False)


def _inherit_packed_dims(node, parent) -> None:
    dims = (parent.extra or {}).get("packed_dims")
    if dims and dims > 1:
        node.extra["packed_dims"] = dims

def _backfill_array_element_width(node, parent) -> None:
    """Only a non-authoritative placeholder may take the array parent width."""
    if (node.width in (None, (1, 0), (0, 0))
            and not has_authoritative_layout(node)
            and parent.width not in (None, (1, 0), (0, 0))):
        node.width, node.is_signed = parent.width, parent.is_signed
        node.bit_range = node.parent_bit_start = node.parent_bit_end = None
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
        #: [P215.4e M2] one cached ExtractorResult per extractor per build.
        self._extractor_results: dict[str, object] = {}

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
                "connection_provenance",
                self._validate_connection_records,
                requires={"nodes", "edges", "instances"},
                provides={"connection_provenance"},
                note="[P215.4e M1] validate/normalize the connection record table",
            ),
            Stage(
                "filter_target",
                self._filter_by_target,
                requires={"bit_nodes"},
                provides={"filtered"},
                note="target_module 给定时裁剪子树（无 target 时内部直接返回）",
            ),
            Stage(
                "connection_mapping",
                self._map_connection_records,
                requires={"filtered", "connection_provenance", "bit_nodes",
                          "array_elements"},
                provides={"connection_mapping"},
                note="[P215.4e M2] materialize typed connection endpoints; prune "
                     "records for filtered nodes; no placeholders",
            ),
            Stage(
                "bus_bit_bridges",
                self._expand_bus_conn_bit_bridges,
                requires={"bit_nodes", "filtered", "connection_mapping"},
                provides={"bus_bit_bridges"},
                note="必须在 filter_target 之后：只给最终保留节点建位桥",
            ),
            Stage(
                "bit_bridge_synth",
                self._synthesize_missing_bit_bridges,
                requires={"bus_bit_bridges", "array_elements", "connection_mapping"},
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
                requires={"instances", "nodes", "edges", "special_flags", "bit_nodes",
                     "array_elements", "struct_members", "struct_assigns", "reg_nodes",
                     "port_ternary", "wrapper_passthrough", "filtered", "bus_bit_bridges",
                     "bit_bridge_synth", "gen_block_map", "expression_ir"},
                provides={"packed_member_layout"},
                note="[iter_299 / P11.2] packed member widths/ranges after all nodes exist",
            ),
            Stage("typed_applicability",
                  lambda: apply_typed_applicability(self.graph),
                  requires={"packed_member_layout"},
                  provides={"typed_applicability"},
                  note="[P215.6 F1] typed DRIVER bits after declared member layout"),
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
        from .builder.passes.endpoint_compiler import attach_alias_contracts
        from .builder.passes.interface import bridge_interface_member_signals
        attach_alias_contracts(self.graph)
        bridge_interface_member_signals(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module))
        self._endpoint_bind_stats = EndpointBinder(mark_unsupported=True).bind_graph(self.graph)
        return self.graph

    def _attach_expression_ir(self):
        attach_expression_ir(GraphBuildContext(
            self.graph, self.adapter, instance_paths=self._instance_paths))

    def _validate_connection_records(self):
        validate_connection_records(self.graph)

    def _map_connection_records(self):
        map_connection_records(self.graph)

    def _expand_bus_conn_bit_bridges(self):
        expand_bus_conn_bit_bridges(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))
    def _capture_generate_block_map(self):
        capture_generate_block_map(self.graph, self.target_module,
                                   self._find_target_top)

    def _configure_instance_paths(self):
        self._instance_paths = configure_instance_paths(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            extractors=self._extractors))

    def _find_target_top(self, target_module: str):
        return find_target_top(self.adapter, target_module)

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
                return ArrayInfo(getattr(candidate, "elementType", None),
                                 array_bounds(candidate))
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
    def _mark_array_base(node, info, *, set_width: bool = True) -> None:
        elem = getattr(info, "elem", info)
        bounds = getattr(info, "bounds", None)
        node.extra["is_array"] = True
        from .semantic.scope_resolver import _packed_dimensions
        dims = _packed_dimensions(elem)
        if dims > 1:
            node.extra["packed_dims"] = dims
        if bounds:
            node.extra["array_bounds"] = dict(bounds)
            node.extra["array_count"] = bounds["count"]
        if getattr(node, "is_port", False):  # 3.3d: authority owns port width
            return
        if set_width and isinstance((bw := getattr(elem, "bitWidth", None)), int) and bw > 0:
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
        """[iter_307 / PLAN P13.6] unpacked array 元素宽度回填（仅占位节点；语义/unknown 只读）。"""
        self._mark_unpacked_arrays()
        for node_id in list(self.graph.nodes()):
            node = self.graph.get_node(node_id)
            parent_id, dynamic = _array_element_meta(node_id, node)
            parent = self.graph.get_node(parent_id) if parent_id else None
            if node is None or parent is None or not (parent.extra or {}).get("is_array"):
                continue
            _backfill_array_element_width(node, parent)
            node.parent = parent_id
            node.extra.setdefault("array_element", True)
            _inherit_packed_dims(node, parent)
            if dynamic:
                node.extra.setdefault("dynamic_element", True)

    def _apply_packed_member_layout(self):
        apply_packed_member_layout(GraphBuildContext(
            self.graph, self.adapter, struct_members=self._struct_members,
            struct_layouts=self._struct_layouts))
        from .extractors.concat_materialize import materialize_concat_member_facts, repair_concat_member_unknown
        materialize_concat_member_facts(self.graph)
        repair_concat_member_unknown(self.graph)

    def _expand_struct_assignments(self):
        expand_struct_assignments(GraphBuildContext(
            self.graph, self.adapter, struct_members=self._struct_members,
            struct_layouts=self._struct_layouts))

    def _create_hierarchical_bit_nodes(self):
        from .bit_select_handler import apply_declared_signal_widths
        apply_declared_signal_widths(self.adapter, self.graph)  # P215.3.2f P2-6
        create_hierarchical_bit_nodes(GraphBuildContext(
            self.graph, self.adapter, target_module=self.target_module,
            root=getattr(self.adapter, "_root", None)))

    def get_extractor(self, name: str) -> object | None:
        return self._extractors.get(name)

    def _extractor_result(self, name, extractor):
        """[P215.4e M2] extract each extractor exactly once per build."""
        cached = self._extractor_results.get(name)
        if cached is None:
            cached = extractor.extract()
            self._extractor_results[name] = cached
        return cached

    def _extract_all_nodes(self):
        markers: list[tuple[str, dict]] = []
        for name, extractor in self._extractors.items():
            result = self._extractor_result(name, extractor)
            for node in result.nodes:
                self.graph.add_trace_node(node)
            markers.extend(getattr(result, "node_markers", ()) or ())
        for node_id, patch in markers:
            node = self.graph.get_node(node_id)
            if node is not None:
                extra = dict(node.extra or {})
                extra.update(patch)
                node.extra = extra

    def _extract_all_edges(self):
        for name, extractor in self._extractors.items():
            result = self._extractor_result(name, extractor)
            self._absorb_extractor_result(result)
        from .semantic.endpoint_binder import EndpointBinder
        self._endpoint_bind_stats = EndpointBinder().bind_graph(self.graph)
        # [P0-3] 设置 interface 信号的 modport_dir
        self._set_interface_modport_dirs()
        # P215.4e M2: single record-driven interface member materialization.
        self._materialize_interface_provenance()

    def _absorb_extractor_result(self, result) -> None:
        for record in getattr(result, "connection_records", ()) or ():
            self.graph.add_connection_record(record)
        for edge in result.edges:
            self.graph.add_trace_edge(edge)
        self._absorb_semantic_metadata(result)
        for unknown in getattr(result, "unknowns", ()) or ():
            self.graph.add_unknown(unknown)
        # [iter_129] interface 成员桥需要 connection 结果里的端口连接信息
        links = getattr(result, "interface_links", None)
        if links:
            if not hasattr(self.graph, "_interface_links"):
                self.graph._interface_links = []
            self.graph._interface_links.extend(links)

    def _absorb_semantic_metadata(self, result) -> None:
        # [REFACTOR 2026-08-07 A计划] 收集 expr_trees/const_map/func_info (从 semantic AST, 消灭 viz 源码重读)
        for attr, target in (("expr_trees", self.graph._expr_trees),
                             ("const_map", self.graph._const_map),
                             ("func_info", self.graph._func_info)):
            value = getattr(result, attr, None)
            if value:
                target.update(value)

    def _materialize_interface_provenance(self):
        materialize_interface_provenance(GraphBuildContext(self.graph, self.adapter))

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
            root=getattr(self.adapter, "_root", None), instance_paths=self._instance_paths))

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
