# ==============================================================================
# connection_extractor.py - Connection 提取器 (从 graph_builder.py 物理拆分, P1 cycle 9b)
#
# 职责: 解析 SV 模块实例化, 提取端口到内部信号的连接 (CONNECTION) 关系.
# ==============================================================================

import logging
import re  # [iter_117] get_path 父路径索引段检测 (去重 gen_block)

from .._safe import _safe_str, safe_attr
from .extractor_models import ExtractorResult
from .graph.connection_record import make_connection_record
from .graph.endpoints import (
    BitRef,
    LiteralRef,
    Precision,
    RangeRef,
    SignalRef,
    edge_end_to_dict,
)
from .graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from .semantic.connection_provenance import OperandKind
from .semantic.layout_resolver import (
    STATUS_NOT_DECLARED,
    apply_port_layout,
    port_layout,
)
from .semantic_adapter import SemanticAdapter

logger = logging.getLogger(__name__)


def _endpoint_dict(endpoint):
    return edge_end_to_dict(endpoint)


def _segment_dict(segment) -> dict:
    src_id, dst_id, src_end, dst_end = segment
    return {
        "src_end": edge_end_to_dict(src_end),
        "dst_end": edge_end_to_dict(dst_end),
        "precision": "bit",
        "literal_bits": None,
        "element_index": None,
    }


def _declared_bounds(desc) -> dict | None:
    if desc is None or not getattr(desc, "unpacked_count", None):
        return None
    if desc.unpacked_lower is None or desc.unpacked_upper is None:
        return None
    return {"lower": desc.unpacked_lower, "upper": desc.unpacked_upper,
            "count": desc.unpacked_count,
            "direction": desc.unpacked_direction or "ascending"}


def _add_segment(segments, out, parent_bit, port_bit, parent_end, port_end) -> None:
    if out:
        segments.append((port_bit, parent_bit, port_end, parent_end))
    else:
        segments.append((parent_bit, port_bit, parent_end, port_end))


def _add_carrier(carriers, out, port_id, parent_node, parent_end) -> None:
    if out:
        carriers.append((port_id, parent_node, SignalRef(port_id), parent_end))
    else:
        carriers.append((parent_node, port_id, parent_end, SignalRef(port_id)))


def _add_whole_carriers(carriers, out, port_id, whole_sources) -> None:
    seen = set()
    for src_id, src_end in whole_sources:
        if src_id in seen:
            continue
        seen.add(src_id)
        _add_carrier(carriers, out, port_id, src_id, src_end)


def _instance_decl_name(inst) -> str:
    """Extract the declared instance name without relying on undefined locals."""
    instances = getattr(inst, "instances", None) or []
    decl = getattr(instances[0], "decl", None) if instances else None
    name = getattr(decl, "name", None)
    if name:
        return str(name).strip()
    return str(inst).split("(")[0].strip()


class ConnectionExtractor:
    def __init__(self, adapter: SemanticAdapter, root_module_name: str | None = None):
        self.adapter = adapter
        # [Phase 3 2026-07-11] Accept target_module as initial root_module_name.
        # If None (legacy), falls back to auto-detect first top instance.
        self.root_module_name = root_module_name

    def _get_parent_module_name(self, inst) -> str:
        """Safely get parent module name from instance (handles generate blocks)."""
        node = inst
        for _ in range(5):
            if not hasattr(node, "parent") or node.parent is None:
                break
            node = node.parent
            if type(node).__name__ == "ModuleDeclarationSyntax":
                if hasattr(node, "header") and hasattr(node.header, "name"):
                    return node.header.name.rawText.strip()
                elif hasattr(node, "name"):
                    return str(safe_attr(node, "name", "")).strip()
        # Fallback: use parent_module if it's a string (actual parent module name)
        # For top-level instances (parent_module is None), return '__root__'
        if hasattr(inst, "parent_module"):
            if inst.parent_module is None:
                return "__root__"
            if isinstance(inst.parent_module, str) and inst.parent_module:
                return inst.parent_module
        # Fallback to type.value or inst_name
        if hasattr(inst, "type") and hasattr(safe_attr(inst, "type", None), "value") and safe_attr(inst, "type", None).value:
            return safe_attr(inst, "type", None).value
        return getattr(inst, "name", "unknown") or "unknown"

    def _get_generate_block_name(self, inst) -> str:
        """Get the generate block label if instance is inside a generate block."""
        # First try parent chain (works for SyntaxTree)
        node = inst
        for _ in range(5):
            if not hasattr(node, "parent") or node.parent is None:
                break
            node = node.parent
            if type(node).__name__ == "GenerateBlockSyntax":
                if hasattr(node, "beginName") and node.beginName:
                    bn = node.beginName
                    if hasattr(bn, "name") and hasattr(bn.name, "value"):
                        return bn.name.value.strip()

        # [FIX] Fallback: try to extract genblock name from hierarchicalPath
        # For SemanticAdapter instances with hierarchicalPath like 'top.gen[0].u_dut'
        if hasattr(inst, "_symbol"):
            try:
                hp = inst._symbol.hierarchicalPath
            except (UnicodeDecodeError, TypeError, Exception):
                hp = None
            if hp:
                try:
                    hp_str = str(hp)
                except (UnicodeDecodeError, TypeError):
                    hp_str = ""
                # [iter_134 fix] gen_block 必须来自实例的**直接宿主** generate,
                # 而非 hp 里任意 [N] 段。hp 格式 `...<gen>[<i>].<inst>` 时
                # gen 是直接宿主 (generate entry 内实例, e.g. aes_top.ROUND[0].
                # U_ROUND → ROUND[0] 是 U_ROUND 宿主);
                # 但 hp `...ROUND[0].U_ROUND.U_SUB` 时 U_SUB 的直接宿主是
                # Round 模块 (非 generate) — ROUND[0] 只是**祖先** generate
                # (Round 被 ROUND[0] 实例化的展开路径), 取它会让 get_path
                # 拼出假节点 U_ROUND.ROUND[0].U_SUB (aes 351 假节点根因)。
                # 判据: 实例名 = hp 最后一段; 其前一段若形如 name[i] 才是
                # 直接宿主 generate; 否则 (前段是普通实例名/模块路径) → None。
                import re as _re
                _hp_segs = hp_str.split(".")
                if len(_hp_segs) >= 2:
                    _inst_seg = _hp_segs[-1]       # e.g. U_ROUND / U_SUB
                    _prev_seg = _hp_segs[-2]       # 直接宿主候选
                    # 前段形如 name[<digits>] → generate-for entry 直接宿主
                    _m = _re.fullmatch(r"([a-zA-Z_][a-zA-Z0-9_]*)\[(\d+)\]", _prev_seg)
                    if _m and not _re.search(r"\[\d+\]$", _inst_seg):
                        # 确认 inst 不在 generate 内? (inst 名自身带 [i] 是数组
                        # 实例, 前段可能是其 generate; 保守: 仅当 inst 名无 [i])
                        return f"{_m.group(1)}[{_m.group(2)}]"
                # 旧逻辑: hp 里任意第一个 [N] 段 — 保留仅当 inst 名本身带
                # 数组索引且其父是 generate 的兼容路径由上方覆盖; 其余不再
                # 取祖先 generate (iter_134: aes 嵌套 generate 假节点根因).
                return None

    @staticmethod
    def _syntax_declares_module(tree, module_name: str) -> bool:
        found = []

        def walk(node):
            if node is None or found:
                return
            if type(node).__name__ == "ModuleDeclarationSyntax":
                header = getattr(node, "header", None)
                name = getattr(header, "name", None)
                if name is not None and str(name).strip() == module_name:
                    found.append(True)
                    return
            try:
                for child in node:
                    walk(child)
            except TypeError:
                logger.debug("module syntax walk: non-iterable node skipped")
                return

        walk(tree.root)
        return bool(found)

    def _module_source_known(self, module_name: str) -> bool:
        """True if a loaded source actually declares this module.

        Parse loaded source as a syntax tree and inspect module declarations;
        a commented-out ``module foo`` or a raw text match is not enough.
        Port extraction can still fail for a real module (same-name package
        function shadowing), which is why the warning text is neutral.
        """
        from pyslang import syntax

        compiler = getattr(self.adapter, "_compiler", None)
        sources = getattr(compiler, "sources", {}) if compiler is not None else {}
        for path, source in sources.items():
            try:
                tree = syntax.SyntaxTree.fromText(source or "", path)
            except Exception:
                continue
            if self._syntax_declares_module(tree, module_name):
                return True
        return False

    def _missing_module_warning(self, inst_module_name: str, inst_name: str):
        """输出可能缺少文件的警告信息"""
        import logging

        logger = logging.getLogger("sv_query")
        msg = (
            f"[sv_query] 可能缺少文件: 实例 '{inst_name}' 的模块 '{inst_module_name}' "
            f"没有找到端口定义。\n"
            f"  → 可能原因: 解析的文件范围不完整,缺少 '{inst_module_name}' 的定义文件\n"
            f"  → 建议: 确保传入所有相关的 Verilog 文件,或使用 glob 模式匹配整个目录\n"
            f"  → 例如: sv_query 'path/to/**/*.v' (递归) 或 sv_query 'file1.v file2.v' (多文件)"
        )
        logger.warning(msg)
        # 同时记录到 ExtractorResult.warnings 中
        if not hasattr(self, "_warnings"):
            self._warnings = []
        self._warnings.append(
            f"Unresolved module ports: {inst_module_name} (instance: {inst_name})")

    def _ensure_root_module(self) -> None:
        if self.root_module_name is not None:
            return
        trees = getattr(self.adapter.parser, "trees", {})
        if trees:
            tree_key = list(trees.keys())[0]
            actual_modules = [self.adapter.get_module_name(m) for m in self.adapter.get_modules()]
            if tree_key in actual_modules:
                self.root_module_name = tree_key
                return
            instances = self.adapter.get_module_instances()
            instantiated_modules = set()
            for inst in instances:
                typ = safe_attr(inst, "type", None)
                if hasattr(typ, "value"):
                    instantiated_modules.add(safe_attr(inst, "type", None).value.strip())
            for mod in self.adapter.get_modules():
                mod_name = self.adapter.get_module_name(mod)
                if mod_name not in instantiated_modules:
                    self.root_module_name = mod_name
                    return
            self.root_module_name = actual_modules[0] if actual_modules else tree_key
            return
        for mod in self.adapter.get_modules():
            self.root_module_name = self.adapter.get_module_name(mod)
            return

    def _interface_for_port(self, port):
        idef = getattr(port, "interfaceDef", None)
        if idef is None:
            return None
        try:
            iface_name = str(getattr(idef, "name", "")) or ""
            members = self.adapter.get_interface_members(port)
            return (iface_name, list(members)) if iface_name and members else None
        except Exception as exc:
            logger.debug("interface 端口收集失败: %s", exc)
            return None

    def _collect_one_module(self, module):
        module_name = self.adapter.get_module_name(module)
        port_dirs = {}
        iface_ports = {}
        for port in self.adapter.get_port_declarations(module):
            name, direction = self.adapter.get_port_name_and_direction(port)
            port_dirs[name] = direction.strip()
            iface = self._interface_for_port(port)
            if iface is not None:
                iface_ports[name] = iface
        # P215.3.3d: no second port width map; port layout comes from the
        # declaration authority on the elaborated owning scope.
        return module_name, port_dirs, iface_ports

    def _collect_module_metadata(self):
        all_module_ports = {}
        all_interface_ports = {}
        getter = getattr(self.adapter, "get_all_module_definitions",
                         self.adapter.get_modules)
        for module in getter():
            name, ports, ifaces = self._collect_one_module(module)
            all_module_ports[name] = ports
            if ifaces:
                all_interface_ports[name] = ifaces
        return all_module_ports, all_interface_ports

    def _module_name_for_instance(self, inst) -> str:
        typ = safe_attr(inst, "type", None)
        inst_type_value = typ.value.strip() if hasattr(typ, "value") and typ.value else ""
        _def_name = ""
        try:
            _def = getattr(inst, "definition", None)
            if _def is not None:
                _def_name = _safe_str(getattr(_def, "name", ""))
        except Exception as e:
            logger.debug("def_name 提取失败: %s", e)
        if _def_name:
            return _def_name
        if inst_type_value:
            return inst_type_value
        return self._get_parent_module_name(inst)

    def _collect_instances_info(self, instances) -> list[dict]:
        infos = []
        for inst in instances:
            infos.append({
                "inst_module_name": self._module_name_for_instance(inst),
                "inst_name": _instance_decl_name(inst),
                "parent_module": self._get_parent_module_name(inst),
                "gen_block": self._get_generate_block_name(inst),
            })
        return infos

    @staticmethod
    def _prefixed(prefix: str, gen_block: str | None, name: str) -> str:
        return f"{prefix}.{gen_block}.{name}" if gen_block else f"{prefix}.{name}"

    def _path_for_nonroot(self, info, instances_info, parent_mod, gen_block, depth):
        is_submodule = any(
            other["inst_module_name"] == parent_mod for other in instances_info)
        if not is_submodule:
            return self._prefixed(parent_mod, gen_block, info["inst_name"])
        for other_info in instances_info:
            if other_info is info or other_info["inst_module_name"] != parent_mod:
                continue
            parent_path = self._path_for_instance(other_info, instances_info, depth + 1)
            return self._prefixed(parent_path, gen_block, info["inst_name"])
        return self._prefixed(self.root_module_name, gen_block, info["inst_name"])

    @staticmethod
    def _array_self_parent(parent_mod: str, inst_name: str) -> bool:
        return "[" in inst_name and bool(parent_mod) and parent_mod.endswith("." + inst_name)

    def _path_for_instance(self, info, instances_info, depth: int = 0) -> str:
        if depth > 20:
            return f"{self.root_module_name}.{info['inst_name']}"
        parent_mod = info["parent_module"]
        gen_block = info.get("gen_block")
        # Instance-array elements report their own path as parent_module
        # (e.g. top.arr[0]); do not append the element name a second time.
        if self._array_self_parent(parent_mod, info["inst_name"]):
            return parent_mod
        if gen_block and parent_mod and re.search(r"\[\d+\]$", parent_mod):
            gen_block = None
        if parent_mod == "__root__":
            if info["inst_module_name"] == "__root__" and not gen_block:
                return info["inst_name"]
            return self._prefixed(self.root_module_name, gen_block, info["inst_name"])
        if parent_mod == "top":
            return self._prefixed(self.root_module_name, gen_block, info["inst_name"])
        return self._path_for_nonroot(info, instances_info, parent_mod, gen_block, depth)

    def _resolve_instance_paths(self, instances_info: list[dict]) -> list[str]:
        return [self._path_for_instance(info, instances_info) for info in instances_info]

    @staticmethod
    def _instance_signal_scope(inst_path: str) -> str | None:
        segs = inst_path.split(".")
        if len(segs) < 2:
            return None
        mod_segs = segs[:-1]
        while mod_segs and "[" in mod_segs[-1]:
            mod_segs.pop()
        return ".".join(mod_segs) if mod_segs else None

    @staticmethod
    def _normalise_connections(module_ports: dict, conns) -> dict:
        named = {}
        positional = []
        for port_key, signal_name in conns:
            if port_key.startswith("_pos_"):
                positional.append((int(port_key.replace("_pos_", "")), signal_name))
            else:
                named[port_key] = signal_name
        positional.sort(key=lambda item: item[0])
        port_names = list(module_ports.keys())
        for idx, signal_name in positional:
            if idx < len(port_names):
                named[port_names[idx]] = signal_name
        return named

    def _gen_local_names(self, parent_path: str) -> set[str]:
        if not parent_path:
            return set()
        index = getattr(self, "_gen_locals_index", None)
        if index is None:
            getter = getattr(self.adapter, "get_generate_locals_index", None)
            index = getter() if callable(getter) else {}
            self._gen_locals_index = index
        return index.get(parent_path, set())

    def _generate_index(self) -> dict:
        index = getattr(self, "_gen_locals_index", None)
        if index is None:
            getter = getattr(self.adapter, "get_generate_locals_index", None)
            index = getter() if callable(getter) else {}
            self._gen_locals_index = index
        return index

    def _strip_current_generate(self, gen_parent_path: str, gen_block: str) -> str:
        if not gen_parent_path:
            return ""
        leaf = gen_parent_path.rsplit(".", 1)[-1]
        if gen_block and (leaf == gen_block or leaf.startswith(gen_block + "[")):
            return gen_parent_path.rsplit(".", 1)[0] if "." in gen_parent_path else ""
        return ""

    def _module_local_names(self, mod) -> set[str]:
        declarations = (self.adapter.get_data_declarations(mod)
                        + self.adapter.get_net_declarations(mod)
                        + self.adapter.get_port_declarations(mod))
        names = {str(getattr(sym, "name", "") or "") for sym in declarations}
        for param in self.adapter.get_module_parameters(mod):
            if isinstance(param, dict):
                names.add(str(param.get("name", "") or ""))
        return names

    def _module_declares_signal(self, module_name: str, signal_name: str) -> bool:
        cache = getattr(self, "_module_decl_cache", None)
        if cache is None:
            cache = {}
            getter = (getattr(self.adapter, "get_all_module_definitions", None)
                      or getattr(self.adapter, "get_modules", None))
            for mod in (getter() if callable(getter) else ()):
                cache[str(self.adapter.get_module_name(mod))] = self._module_local_names(mod)
            self._module_decl_cache = cache
        names = cache.get(module_name)
        if names is None:
            return False
        return signal_name in names or signal_name.split("[", 1)[0] in names

    def _resolve_signal_scope(self, parent_path: str, signal_name: str,
                              gen_parent_path: str,
                              gen_locals: set[str],
                              gen_block: str = "") -> str:
        """Choose the scope where the connected net is actually declared.

        Walk outward through generate scopes and stop at the first scope that
        declares the net (including an outer generate-local).  A module-scope
        net referenced from nested generate-for must resolve to the module, not
        to the immediate generate parent (P202-A4/F1).
        """
        base_name = signal_name.split("[", 1)[0]
        scope = gen_parent_path or parent_path
        index = self._generate_index()
        module_paths = getattr(self, "_module_paths", {})
        while scope:
            local_names = index.get(scope, set())
            if signal_name in local_names or base_name in local_names:
                return scope
            if scope in module_paths:
                mod = module_paths[scope]
                if self._module_declares_signal(mod, base_name):
                    return scope
            scope = scope.rsplit(".", 1)[0] if "." in scope else ""
        return parent_path
    def _add_generate_node(self, result, gen_path: str, gen_block: str) -> None:
        if any(node.id == gen_path for node in result.nodes):
            return
        gen_module = ".".join(gen_path.rsplit(".", 1)[:-1]) or gen_path.rsplit(".", 1)[0]
        result.nodes.append(TraceNode(
            id=gen_path, name=gen_block, module=gen_module,
            kind=NodeKind.GENERATE_BLOCK
            if hasattr(NodeKind, "GENERATE_BLOCK") else NodeKind.INSTANTIATED_MODULE,
            width=(1, 0), is_port=False))

    def _add_instance_node(self, result, inst_path: str, inst_name: str,
                           inst_module_name: str) -> None:
        result.nodes.append(TraceNode(
            id=inst_path, name=inst_name, module=inst_module_name,
            kind=NodeKind.INSTANTIATED_MODULE, width=(1, 0), is_port=False))

    _DIRECTIONS = ("input", "output", "inout", "ref", "interface", "unknown")

    @staticmethod
    def _port_kind(direction: str):
        if direction == "inout":
            return NodeKind.PORT_INOUT
        if direction == "output":
            return NodeKind.PORT_OUT
        return NodeKind.PORT_IN

    def _build_port_node(self, result, inst_path: str, inst_module_name: str,
                         port_name: str, direction: str, module_ports: dict,
                         owning_scope):
        """Create one connection port node from the declaration authority."""
        if direction not in self._DIRECTIONS:
            direction = "unknown"
        kind = self._port_kind(direction)
        node = TraceNode(
            id=f"{inst_path}.{port_name}", name=port_name, module=inst_path,
            kind=kind, width=None, is_port=True, is_clock=False, is_reset=False,
            is_signed=None, extra={"width": None})
        layout = port_layout(self.adapter, owning_scope, port_name)
        if layout.status == STATUS_NOT_DECLARED:
            # Missing module definition / undeclared connection target: explicit
            # unknown, never the legacy (1,0) neighbour fallback.
            node.width = None
            node.is_signed = None
            node.extra["width"] = None
        diagnostic = apply_port_layout(node, layout)
        if diagnostic is not None:
            result.unknowns.append(diagnostic)
        # M5 is authoritative; apply_port_layout is the sole direction writer.
        if node.extra.get("direction") not in self._DIRECTIONS:
            node.extra["direction"] = "unknown"
        if layout.array_count is not None:
            node.extra["array_count"] = layout.array_count
        return node

    # -- connection record materialization ------------------------------------

    @staticmethod
    def _edge(src, dst, src_end, dst_end, record_id: str, precision) -> TraceEdge:
        return TraceEdge(
            src=src, dst=dst, kind=EdgeKind.CONNECTION, assign_type="connection",
            src_end=src_end, dst_end=dst_end, precision=precision,
            extra={"connection_record_id": record_id})

    def _orient(self, direction: str) -> bool:
        """True when the port is the source side (output/inout)."""
        return direction == "output" or direction == "inout"

    def _build_signal_mapping(self, desc, port_id, port_width):
        base = desc.operands[0].signal_name if desc.operands else None
        return base

    def _plan_segments(self, desc, parent_id: str, port_id: str,
                       port_width: int | None, direction: str):
        """Dispatch to the per-shape connection mapping planner."""
        out = self._orient(direction)
        segments: list[tuple] = []
        carriers: list[tuple] = []
        kind = desc.source_expr_kind
        if kind == "signal":
            return self._plan_signal(desc, parent_id, port_id, port_width,
                                     direction, out, segments, carriers)
        if kind == "constant":
            return self._plan_constant(desc, port_id, port_width, out,
                                       segments, carriers)
        if kind == "part_select":
            return self._plan_part_select(desc, parent_id, port_id, port_width,
                                          out, segments, carriers)
        if kind == "array_element":
            return self._plan_array_element(desc, parent_id, port_id, port_width,
                                            out, segments, carriers)
        if kind == "concat" or kind == "repeat":
            return self._plan_concat(desc, port_id, port_width, out,
                                     segments, carriers)
        return segments, carriers, "unresolved", "unsupported", None

    def _plan_signal(self, desc, parent_id, port_id, port_width, direction,
                     out, segments, carriers):
        parent_endpoint = SignalRef(parent_id)
        if desc.unpacked_count and desc.unpacked_lower is not None:
            return self._plan_unpacked_signal(
                desc, parent_id, port_id, direction, parent_endpoint)
        src_w = desc.width
        if port_width is None or src_w is None:
            _add_carrier(carriers, out, port_id, parent_id, parent_endpoint)
            return segments, carriers, "exact", "unknown_range", parent_endpoint
        if src_w != port_width:
            _add_carrier(carriers, out, port_id, parent_id, parent_endpoint)
            return segments, carriers, "exact", "unknown_width_mismatch", parent_endpoint
        for i in range(port_width):
            _add_segment(segments, out, f"{parent_id}[{i}]", f"{port_id}[{i}]",
                         BitRef(f"{parent_id}[{i}]", i), BitRef(f"{port_id}[{i}]", i))
        _add_carrier(carriers, out, port_id, parent_id, parent_endpoint)
        return segments, carriers, "exact", "exact", parent_endpoint

    def _plan_constant(self, desc, port_id, port_width, out, segments, carriers):
        bits = desc.literal_bits or []
        if not bits or (port_width is not None and len(bits) != port_width):
            return segments, carriers, "unsupported", "unsupported", None
        text = desc.literal_text or bits[0]
        parent_endpoint = LiteralRef(text)
        for i, bit in enumerate(bits):
            _add_segment(segments, out, bit, f"{port_id}[{i}]",
                         LiteralRef(bit), BitRef(f"{port_id}[{i}]", i))
        _add_carrier(carriers, out, port_id, text, parent_endpoint)
        return segments, carriers, "exact", "exact", parent_endpoint

    def _plan_part_select(self, desc, parent_id, port_id, port_width, out,
                          segments, carriers):
        base = desc.range_base
        hi, lo = desc.range_msb, desc.range_lsb
        if base is None or hi is None or lo is None:
            return segments, carriers, "unsupported", "unknown_range", None
        width = abs(hi - lo) + 1
        low = min(hi, lo)
        parent_endpoint = RangeRef(parent_id, hi, lo)
        if not out and port_width is not None and width != port_width:
            # Input narrower/wider than the port: whole coarse fact only; every
            # bit target stays explicit UNKNOWN (design D4/T5).
            _add_carrier(carriers, out, port_id, f"{parent_id}[{hi}:{lo}]",
                         parent_endpoint)
            return segments, carriers, "exact", "unknown_width_mismatch", parent_endpoint
        # Output/inout (or equal width): declared range maps low-aligned exact
        # bits (P215.4d R2 slice offset contract).
        mapped = width if port_width is None else min(width, port_width)
        for k in range(mapped):
            _add_segment(segments, out, f"{parent_id}[{low + k}]",
                         f"{port_id}[{k}]",
                         BitRef(f"{parent_id}[{low + k}]", low + k),
                         BitRef(f"{port_id}[{k}]", k))
        _add_carrier(carriers, out, port_id, f"{parent_id}[{hi}:{lo}]",
                     parent_endpoint)
        return segments, carriers, "exact", "exact", parent_endpoint

    def _plan_array_element(self, desc, parent_id, port_id, port_width, out,
                            segments, carriers):
        if parent_id is None:
            return segments, carriers, "unsupported", "unsupported", None
        parent_endpoint = SignalRef(parent_id)
        if getattr(desc, "element_packed", False):
            index = desc.element_index
            src_bit = f"{parent_id}[{index}]"
            _add_carrier(carriers, out, port_id, parent_id, parent_endpoint)
            if port_width is not None and port_width != 1:
                # One packed element bit to a wider port: bit map unresolved.
                return segments, carriers, "exact", "unknown_width_mismatch", parent_endpoint
            _add_segment(segments, out, src_bit, f"{port_id}[0]",
                         BitRef(src_bit, index), BitRef(f"{port_id}[0]", 0))
            return segments, carriers, "exact", "exact", parent_endpoint
        width = port_width or desc.width or 1
        for i in range(width):
            _add_segment(segments, out, f"{parent_id}[{i}]", f"{port_id}[{i}]",
                         BitRef(f"{parent_id}[{i}]", i), BitRef(f"{port_id}[{i}]", i))
        _add_carrier(carriers, out, port_id, parent_id, parent_endpoint)
        return segments, carriers, "exact", "exact", parent_endpoint

    def _plan_concat(self, desc, port_id, port_width, out, segments, carriers):
        operands = desc.operands
        total = sum((op.width or 0) for op in operands)
        if port_width is not None and total != port_width:
            # Incomplete/unsupported subrange -> T5 explicit UNKNOWN.
            return segments, carriers, "unresolved", "unsupported", None
        offset = 0
        whole_sources: list[tuple[str, object]] = []
        for op in reversed(operands):
            offset = self._plan_concat_operand(
                op, port_id, offset, out, segments, whole_sources)
        _add_whole_carriers(carriers, out, port_id, whole_sources)
        return segments, carriers, "exact", "exact", None

    def _plan_concat_operand(self, op, port_id, offset, out, segments,
                             whole_sources) -> int:
        handlers = {
            OperandKind.SIGNAL: self._concat_signal,
            OperandKind.RANGE: self._concat_range,
            OperandKind.LITERAL: self._concat_literal,
            OperandKind.ELEMENT: self._concat_element,
        }
        handler = handlers.get(op.kind)
        if handler is not None:
            handler(op, port_id, offset, out, segments, whole_sources)
        return offset + (op.width or 0)

    def _concat_signal(self, op, port_id, offset, out, segments, whole_sources) -> None:
        if not op.signal_name:
            return
        src_base = self._descriptor_signal_id(op.signal_name)
        self._add_whole_concat(whole_sources, src_base, SignalRef(src_base),
                               segments, out, port_id, offset, op.width or 0, 0)

    def _concat_range(self, op, port_id, offset, out, segments, whole_sources) -> None:
        if not op.signal_name:
            return
        src_base = self._descriptor_signal_id(op.signal_name)
        self._add_whole_concat(whole_sources, src_base,
                               RangeRef(src_base, op.msb, op.lsb),
                               segments, out, port_id, offset, op.width or 0,
                               min(op.msb, op.lsb))

    def _concat_literal(self, op, port_id, offset, out, segments, whole_sources) -> None:
        if op.literal_bits:
            self._add_literal_concat(segments, out, port_id, offset, op.literal_bits)

    def _concat_element(self, op, port_id, offset, out, segments, whole_sources) -> None:
        if not op.signal_name or op.index is None:
            return
        element_id = self._descriptor_signal_id(f"{op.signal_name}[{op.index}]")
        self._add_whole_concat(whole_sources, element_id, SignalRef(element_id),
                               segments, out, port_id, offset, op.width or 0, 0)

    def _add_whole_concat(self, whole_sources, src_id, src_end, segments, out,
                          port_id, offset, width, low) -> None:
        whole_sources.append((src_id, src_end))
        self._add_concat_bits(segments, out, src_id, port_id, offset, width, low)

    @staticmethod
    def _add_literal_concat(segments, out, port_id, offset, literal_bits) -> None:
        for k, bit in enumerate(literal_bits):
            _add_segment(segments, out, bit, f"{port_id}[{offset + k}]",
                         LiteralRef(bit), BitRef(f"{port_id}[{offset + k}]", offset + k))

    @staticmethod
    def _add_concat_bits(segments, out, src_base, port_id, offset, width, low):
        for k in range(width):
            _add_segment(segments, out, f"{src_base}[{low + k}]",
                         f"{port_id}[{offset + k}]",
                         BitRef(f"{src_base}[{low + k}]", low + k),
                         BitRef(f"{port_id}[{offset + k}]", offset + k))

    def _plan_unpacked_signal(self, desc, parent_id, port_id, direction,
                              parent_endpoint):
        """Per-element mapping for an unpacked-array port connection.

        Element order follows the declared bounds/direction: the first declared
        element of the port maps to the first declared element of the parent
        (ascending ``lower+i``, descending ``upper-i``).
        """
        out = self._orient(direction)
        count = desc.unpacked_count or 0
        if desc.port_array_count:
            count = min(count, desc.port_array_count)
        carriers = []
        descending = desc.unpacked_direction == "descending"
        for i in range(count):
            parent_index = ((desc.unpacked_upper - i) if descending
                            else (desc.unpacked_lower + i))
            port_el = f"{port_id}[{i}]"
            parent_el = f"{parent_id}[{parent_index}]"
            if out:
                carriers.append((port_el, parent_el,
                                 SignalRef(port_el), SignalRef(parent_el)))
            else:
                carriers.append((parent_el, port_el,
                                 SignalRef(parent_el), SignalRef(port_el)))
        return [], carriers, "exact", "exact", parent_endpoint

    def _descriptor_signal_id(self, name: str) -> str:
        scope = getattr(self, "_current_signal_scope", None)
        if scope:
            return f"{scope}.{name}"
        return name

    def _extract_descriptor(self, result, desc, inst_path: str,
                            inst_module_name: str, module_ports: dict,
                            owning_scope, parent_path: str,
                            gen_parent_path: str, gen_locals: set[str],
                            sig_scope: str | None, gen_block: str,
                            iface) -> None:
        port_name = self.adapter.clean_name(desc.port_name)
        direction = desc.direction if desc.direction in self._DIRECTIONS else "unknown"
        inst_port_id = f"{inst_path}.{port_name}"
        node = self._build_port_node(
            result, inst_path, inst_module_name, port_name, direction,
            module_ports, owning_scope)
        result.nodes.append(node)

        layout = port_layout(self.adapter, owning_scope, port_name)
        desc.port_array_count = getattr(layout, "array_count", None)
        port_width = self._resolve_port_width(desc, layout)

        if iface is not None:
            self._extract_interface(
                result, desc, inst_path, port_name, inst_port_id, node, layout,
                sig_scope, parent_path, iface)
            return

        parent_id = self._parent_id_for(desc, parent_path, gen_parent_path,
                                        gen_locals, gen_block)
        self._current_signal_scope = parent_id[0] if isinstance(parent_id, tuple) else None
        try:
            record = self._special_record(
                result, desc, inst_path, port_name, inst_port_id, direction,
                layout, parent_id)
            if record is not None:
                node.extra["connection_record_id"] = record.record_id
                return
            record = self._mapped_record(
                result, desc, inst_path, port_name, inst_port_id, direction,
                layout, parent_id, port_width)
            node.extra["connection_record_id"] = record.record_id
        finally:
            self._current_signal_scope = None

    @staticmethod
    def _resolve_port_width(desc, layout) -> int | None:
        if layout.width is not None:
            return abs(layout.width[0] - layout.width[1]) + 1
        mapped_kinds = ("signal", "constant", "part_select")
        if desc.source_expr_kind in mapped_kinds and desc.width is not None:
            return desc.width
        return None

    def _extract_interface(self, result, desc, inst_path, port_name,
                           inst_port_id, node, layout, sig_scope, parent_path,
                           iface) -> None:
        iface_name, iface_members = iface
        iface_scope = sig_scope if sig_scope else parent_path
        parent_iface = desc.operands[0].signal_name if desc.operands else None
        if parent_iface is None and desc.element_base is not None:
            parent_iface = desc.element_base
        if parent_iface:
            link_prefix = f"{iface_scope}.{parent_iface}"
        else:
            link_prefix = f"{iface_scope}.{port_name}"
        result.interface_links.append(
            (inst_path, port_name, iface_name, list(iface_members), link_prefix))
        record = make_connection_record(
            instance_path=inst_path, port_name=port_name,
            port_node_id=inst_port_id, direction="interface",
            role="interface_link", port_layout=self._layout_dict(layout, desc),
            parent_endpoint=SignalRef(link_prefix),
            port_endpoint=SignalRef(inst_port_id),
            segments=[], whole_status="unsupported", bit_map_status="unsupported",
            reason_kind=None, dependencies=[link_prefix, inst_port_id],
            source_expr_kind="interface")
        result.connection_records.append(record)
        result.edges.append(self._edge(
            inst_port_id, link_prefix, SignalRef(inst_port_id),
            SignalRef(link_prefix), record.record_id, Precision.COARSE))
        node.extra["connection_record_id"] = record.record_id

    def _special_record(self, result, desc, inst_path, port_name,
                        inst_port_id, direction, layout, parent_id):
        kind = desc.source_expr_kind
        if kind == "unconnected":
            record = make_connection_record(
                instance_path=inst_path, port_name=port_name,
                port_node_id=inst_port_id, direction=direction,
                role="unconnected", port_layout=self._layout_dict(layout, desc),
                parent_endpoint=None, port_endpoint=SignalRef(inst_port_id),
                segments=[], whole_status="exact", bit_map_status="exact",
                reason_kind=None, dependencies=[inst_port_id],
                source_expr_kind="unconnected")
        elif kind == "dynamic_select":
            record = make_connection_record(
                instance_path=inst_path, port_name=port_name,
                port_node_id=inst_port_id, direction=direction,
                role="unresolved", port_layout=self._layout_dict(layout, desc),
                parent_endpoint=None, port_endpoint=SignalRef(inst_port_id),
                segments=[], whole_status="unresolved",
                bit_map_status="unresolved_select",
                reason_kind="port_connection_unresolved",
                dependencies=self._dynamic_dependencies(desc, parent_id, inst_port_id),
                source_expr_kind="dynamic_select")
        elif kind == "expression" or kind == "unknown":
            record = make_connection_record(
                instance_path=inst_path, port_name=port_name,
                port_node_id=inst_port_id, direction=direction,
                role="unresolved", port_layout=self._layout_dict(layout, desc),
                parent_endpoint=None, port_endpoint=SignalRef(inst_port_id),
                segments=[], whole_status="unsupported",
                bit_map_status="unsupported",
                reason_kind="port_connection_unresolved",
                dependencies=self._expression_dependencies(desc, parent_id, inst_port_id),
                source_expr_kind="expression")
        elif direction == "unknown":
            record = make_connection_record(
                instance_path=inst_path, port_name=port_name,
                port_node_id=inst_port_id, direction="unknown",
                role="unresolved", port_layout=self._layout_dict(layout, desc),
                parent_endpoint=None, port_endpoint=SignalRef(inst_port_id),
                segments=[], whole_status="unknown_direction",
                bit_map_status="unknown_direction",
                reason_kind="port_connection_unresolved",
                dependencies=[inst_port_id], source_expr_kind=kind)
        else:
            return None
        result.connection_records.append(record)
        return record

    def _mapped_record(self, result, desc, inst_path, port_name, inst_port_id,
                       direction, layout, parent_id, port_width):
        mapping_parent = self._mapping_parent_id(desc, parent_id)
        try:
            segments, carriers, whole_status, bit_status, parent_endpoint = \
                self._plan_segments(desc, mapping_parent, inst_port_id,
                                    port_width, direction)
        finally:
            self._current_signal_scope = None
        record = make_connection_record(
            instance_path=inst_path, port_name=port_name,
            port_node_id=inst_port_id, direction=direction,
            role=self._role_for(direction),
            port_layout=self._layout_dict(layout, desc),
            parent_endpoint=_endpoint_dict(parent_endpoint),
            port_endpoint=SignalRef(inst_port_id),
            segments=[_segment_dict(seg) for seg in segments],
            whole_status=whole_status, bit_map_status=bit_status,
            reason_kind=self._reason_for(whole_status, bit_status),
            dependencies=self._record_dependencies(desc, mapping_parent,
                                                   inst_port_id, young=False),
            source_expr_kind=desc.source_expr_kind,
            array=self._array_fact(desc, layout))
        result.connection_records.append(record)
        self._emit_mapping_edges(result, record, carriers, segments,
                                 whole_status, bit_status)
        return record

    @staticmethod
    def _role_for(direction: str) -> str:
        if direction == "inout":
            return "bidirectional"
        if direction == "output":
            return "port_to_parent"
        return "parent_to_port"

    @staticmethod
    def _reason_for(whole_status: str, bit_status: str) -> str | None:
        if whole_status == "exact" and (bit_status == "exact"
                                        or bit_status == "unknown_width_mismatch"):
            return None
        return "port_connection_unresolved"

    def _emit_mapping_edges(self, result, record, carriers, segments,
                            whole_status, bit_status) -> None:
        for src_id, dst_id, src_end, dst_end in carriers:
            if src_id == dst_id:
                continue
            result.edges.append(self._edge(
                src_id, dst_id, src_end, dst_end, record.record_id,
                Precision.COARSE))
        if whole_status != "exact" or bit_status != "exact":
            return
        for src_id, dst_id, src_end, dst_end in segments:
            if src_id == dst_id:
                continue
            result.edges.append(self._edge(
                src_id, dst_id, src_end, dst_end, record.record_id,
                Precision.BIT))

    @staticmethod
    def _layout_dict(layout, desc=None) -> dict:
        bounds = _declared_bounds(desc)
        return {
            "status": layout.status if hasattr(layout, "status") else "not_declared",
            "width": list(layout.width) if getattr(layout, "width", None) else None,
            "signed": getattr(layout, "signed", None),
            "array_count": getattr(layout, "array_count", None),
            "array_bounds": bounds,
        }

    @staticmethod
    def _array_fact(desc, layout):
        count = getattr(layout, "array_count", None)
        if count is None:
            return None
        if getattr(desc, "unpacked_count", None) and desc.unpacked_lower is not None:
            return {"lower": desc.unpacked_lower, "upper": desc.unpacked_upper,
                    "count": desc.unpacked_count,
                    "direction": desc.unpacked_direction or "ascending",
                    "index": desc.element_index}
        return {"lower": 0, "upper": count - 1, "count": count,
                "direction": "ascending", "index": None}

    def _parent_scope_and_name(self, signal_name: str, parent_path: str,
                               gen_parent_path: str, gen_locals: set[str],
                               gen_block: str):
        scope = self._resolve_signal_scope(
            parent_path, signal_name, gen_parent_path, gen_locals, gen_block)
        return scope, signal_name

    def _parent_id_for(self, desc, parent_path, gen_parent_path, gen_locals,
                       gen_block):
        name = None
        if desc.operands:
            name = desc.operands[0].signal_name
        if name is None:
            name = desc.element_base or desc.range_base or desc.dynamic_base
        if name is None:
            return None
        return self._parent_scope_and_name(
            name, parent_path, gen_parent_path, gen_locals, gen_block)

    def _mapping_parent_id(self, desc, parent_info):
        if parent_info is None:
            return None
        scope, name = parent_info
        if desc.source_expr_kind == "array_element" and desc.element_base:
            if getattr(desc, "element_packed", False):
                return f"{scope}.{desc.element_base}"
            idx = desc.element_index
            return f"{scope}.{desc.element_base}[{idx}]"
        if desc.source_expr_kind == "part_select" and desc.range_base:
            return f"{scope}.{desc.range_base}"
        return f"{scope}.{name}"

    def _dynamic_dependencies(self, desc, parent_info, port_id):
        deps = [port_id]
        if parent_info is not None:
            scope, name = parent_info
            deps.append(f"{scope}.{name}")
        for idx in desc.dynamic_index_names:
            scope = parent_info[0] if parent_info else None
            deps.append(f"{scope}.{idx}" if scope else idx)
        return sorted(set(deps))

    def _expression_dependencies(self, desc, parent_info, port_id, young=False):
        deps = [port_id]
        if parent_info is not None:
            scope, name = parent_info
            deps.append(f"{scope}.{name}")
        for op in desc.operands:
            if op.signal_name:
                scope = parent_info[0] if parent_info else None
                deps.append(f"{scope}.{op.signal_name}" if scope else op.signal_name)
        return sorted(set(deps))

    def _record_dependencies(self, desc, mapping_parent, port_id, young=False):
        deps = {port_id}
        if mapping_parent:
            deps.add(mapping_parent)
        return sorted(deps)

    @classmethod
    def _instance_port_metadata(cls, inst, base_ports: dict, base_widths: dict):
        """Use the elaborated instance's port symbols when module metadata is weak."""
        from .semantic.port_direction import port_direction

        ports = dict(base_ports)
        widths = dict(base_widths)
        symbol = getattr(inst, "_symbol", inst)
        for conn in getattr(symbol, "portConnections", ()) or ():
            port = getattr(conn, "port", None)
            name = str(getattr(port, "name", "") or "")
            if not name:
                continue
            direction = port_direction(port)
            ports[name] = (direction if direction != "unknown"
                           else ports.get(name, "unknown"))
            bw = getattr(getattr(port, "type", None), "bitWidth", None)
            if isinstance(bw, int) and bw > 0:
                widths[name] = (0, 0) if bw == 1 else (bw - 1, 0)
        return ports, widths

    @staticmethod
    def _connection_parent_scope(inst_path: str) -> str:
        parent_path = inst_path.rsplit(".", 1)[0] if "." in inst_path else ""
        leaf = inst_path.rsplit(".", 1)[-1]
        if (parent_path and "." in parent_path and "[" in leaf
                and leaf == parent_path.rsplit(".", 1)[-1]):
            return parent_path.rsplit(".", 1)[0]
        return parent_path

    def _build_module_paths(self, paths, infos) -> dict[str, str]:
        mapping = {p: i["inst_module_name"] for p, i in zip(paths, infos, strict=True)}
        mapping.setdefault(self.root_module_name, self.root_module_name)
        if paths:
            root_prefix = paths[0].split(".", 1)[0]
            mapping.setdefault(root_prefix, root_prefix)
        for p, i in zip(paths, infos, strict=True):
            parent = p.rsplit(".", 1)[0] if "." in p else ""
            leaf = p.rsplit(".", 1)[-1]
            if (parent and "[" in leaf
                    and leaf == parent.rsplit(".", 1)[-1]
                    and parent not in mapping):
                mapping[parent] = i["inst_module_name"]
        return mapping

    def _extract_connections(self, instances, infos, paths, all_ports,
                             all_iface, result) -> None:
        for idx, inst in enumerate(instances):
            info = infos[idx]
            inst_name = info["inst_name"]
            inst_module_name = info["inst_module_name"]
            inst_path = paths[idx]
            gen_block = info.get("gen_block")
            sig_scope = self._instance_signal_scope(inst_path)
            owning_scope = getattr(inst, "_symbol", inst)
            module_ports = all_ports.get(inst_module_name, {})
            descriptors = self.adapter.get_instance_port_connections(inst)
            if not module_ports and descriptors and not self._module_source_known(inst_module_name):
                self._missing_module_warning(inst_module_name, inst_name)
            parent_path = self._connection_parent_scope(inst_path)
            gen_parent_path = parent_path
            gen_locals = self._gen_local_names(gen_parent_path)
            if gen_block:
                self._add_generate_node(result, inst_path.rsplit(".", 1)[0], gen_block)
            self._add_instance_node(result, inst_path, inst_name, inst_module_name)
            self._module_paths = self._build_module_paths(paths, infos)
            iface_info = all_iface.get(inst_module_name, {})
            for desc in descriptors:
                clean_port = self.adapter.clean_name(desc.port_name)
                iface = iface_info.get(clean_port)
                self._extract_descriptor(
                    result, desc, inst_path, inst_module_name, module_ports,
                    owning_scope, parent_path, gen_parent_path, gen_locals,
                    sig_scope, gen_block or "", iface)

    def extract(self) -> ExtractorResult:
        result = ExtractorResult()
        self._warnings = []
        self._ensure_root_module()
        instances = self.adapter.get_module_instances()
        all_ports, all_iface = self._collect_module_metadata()
        infos = self._collect_instances_info(instances)
        paths = self._resolve_instance_paths(infos)
        self._extract_connections(instances, infos, paths, all_ports,
                                  all_iface, result)
        if self._warnings:
            result.warnings = self._warnings
        return result
