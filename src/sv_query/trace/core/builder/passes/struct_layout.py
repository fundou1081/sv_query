from __future__ import annotations

import logging

from ...graph.models import EdgeKind, TraceEdge
from ...semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
    get_resolved_driver,
)
from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


def collect_struct_members(ctx: GraphBuildContext):
    """收集所有 struct 变量的成员信息

    通过分析节点名模式 xxx.member 来识别 struct 类型变量的成员。
    例如: test_interface.pkt1.addr, test_interface.pkt1.data 等。

    启发式: 如果一个路径如 test_interface.pkt1 存在，且有子节点如
    test_interface.pkt1.addr/test_interface.pkt1.data，则 test_interface.pkt1 是 struct。
    """
    import re

    # 先收集所有可能的 (parent, member) 对
    potential_members = []
    for node_id in list(ctx.graph.nodes()):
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
        if parent_path in ctx.graph.nodes() and len(members) > 1:
            # parent_path 是一个节点，且有多个成员，它可能是 struct
            ctx.struct_members[parent_path] = members


def apply_packed_member_layout(ctx: GraphBuildContext):
    """packed struct/union 成员：宽度 + signedness + 在父聚合中的位段。

    节点名模式 `module.var.member`；语义符号 `.hierarchicalPath` 与节点 id 对齐。
    """
    symbols = {}
    try:
        instances = []
        root = getattr(ctx.adapter, "root", None)
        if root is not None:
            instances.extend(getattr(root, "topInstances", []) or [])
        for wrapper in ctx.adapter.get_module_instances():
            sym = getattr(wrapper, "_symbol", None)
            if sym is not None:
                instances.append(sym)
        def _add_symbol(member, allow_leaf: bool = False) -> None:
            hp = str(getattr(member, "hierarchicalPath", "") or "")
            if not hp:
                return
            symbols[hp] = member
            if allow_leaf and hp not in ctx.graph.nodes():
                leaf = hp.rsplit(".", 1)[-1]
                hits = [nid for nid in ctx.graph.nodes()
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
    for node_id in list(ctx.graph.nodes()):
        if "." not in node_id:
            continue
        parent_path, member_name = node_id.rsplit(".", 1)
        if parent_path in ctx.graph.nodes():
            parent_members.setdefault(parent_path, set()).add(member_name)

    # [iter_300/P12 + iter_305/P13.4] 覆盖未被引用的 struct 变量，并递归建
    # 嵌套成员（o.inner.a）：每层 offset 相对直接父成员，parent 链供查询换算。
    MAX_MEMBER_NODES = 5000
    created = 0

    def _sync_member_refs(node_id: str, width, signed) -> None:
        """Refresh resolved DriverRefs that point at this member node.

        Manual always/function producers may have captured the pre-layout
        ``(1,0)`` placeholder before the struct pass knew the member width.
        Only refs for this member id with a placeholder/unknown width move.
        """
        if width is None or width == (1, 0):
            return
        for dst in ctx.graph.successors(node_id):
            for edge in ctx.graph.get_edges(node_id, dst):
                driver = get_resolved_driver(edge)
                if driver is None or not driver.refs:
                    continue
                updated = False
                refs = []
                for ref in driver.refs:
                    if ref.id == node_id and (ref.width is None
                                              or ref.width == (1, 0)):
                        ref = DriverRef.from_node_fact(
                            node_id=ref.id, base_id=ref.base_id,
                            width=width, signed=signed,
                            array_element=ref.array_element,
                            select=ref.select, packed_dims=ref.packed_dims,
                            dynamic=ref.dynamic)
                        updated = True
                    refs.append(ref)
                if updated:
                    attach_resolved_driver(edge, ResolvedDriver(
                        dst=driver.dst, dst_ref=driver.dst_ref,
                        refs=tuple(refs), constants=driver.constants,
                        condition=driver.condition,
                        source_text=driver.source_text,
                        direct_copy=driver.direct_copy,
                        unsupported=driver.unsupported,
                        segments=driver.segments))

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
            ctx.struct_layouts.setdefault(parent_id, {})[item["name"]] = (off, w)
            br = f"[{off}]" if w == 1 else f"[{off + w - 1}:{off}]"
            node = ctx.graph.get_node(node_id)
            if node is None:
                from ...graph.models import NodeKind, TraceNode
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
                ctx.graph.add_trace_node(node)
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
            _sync_member_refs(node_id, node.width, node.is_signed)
            walk(item.get("children") or [], node_id, node)

    def _resolve_struct_target(path: str) -> str:
        return path if path in ctx.graph.nodes() else ""

    targets: dict[str, object] = {}
    for path, sym in symbols.items():
        target = _resolve_struct_target(path)
        if target:
            targets[target] = sym
    for parent_path in set(parent_members) | set(targets):
        sym = targets.get(parent_path)
        if sym is None or parent_path not in ctx.graph.nodes():
            continue
        tree = ctx.adapter.get_packed_member_tree(sym)
        if not tree:
            continue
        walk(tree, parent_path, ctx.graph.get_node(parent_path))


def expand_struct_assignments(ctx: GraphBuildContext):
    """按 packed 位偏移展开 struct 整体赋值，而不是按 member 名字。

    `p2 = p1` 是整块 packed value 的逐位拷贝。若两个 struct 的成员顺序
    不同，按名字连接会产生错误的驱动；这里用 member 的 LSB offset 对齐。
    """
    # 成员节点的 offset/width 由 packed layout pass 提供；提前跑一次，
    # 让本 pass 与最终布局使用同一份语义数据。
    apply_packed_member_layout(ctx)
    active_structs: set[str] = set()

    def _layout(struct_id: str) -> dict[str, tuple[int, int]]:
        layout = dict(ctx.struct_layouts.get(struct_id) or {})
        if layout:
            return layout
        for nid, node in ctx.graph._node_data.items():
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
            if src_member_id not in ctx.graph.nodes() or \
                    dst_member_id not in ctx.graph.nodes():
                blocked_members.setdefault(dst_struct, set()).add(member)
                continue
            edge = TraceEdge(
                src=src_member_id, dst=dst_member_id,
                kind=orig.kind,
                assign_type=getattr(orig, "assign_type", "continuous"),
                expression=f"{src_struct}.{chosen[0]}",
                condition=getattr(orig, "condition", "") or "",
                condition_chain=list(getattr(orig, "condition_chain", ()) or ()),
                source_location=getattr(orig, "source_location", None))
            if edge.kind == EdgeKind.DRIVER:
                src_node = ctx.graph.get_node(src_member_id)
                dst_node = ctx.graph.get_node(dst_member_id)
                src_extra = getattr(src_node, "extra", None) or {}
                dst_extra = getattr(dst_node, "extra", None) or {}
                attach_resolved_driver(edge, ResolvedDriver(
                    dst=dst_member_id,
                    dst_ref=DriverRef.from_node_fact(
                        node_id=dst_member_id, base_id=dst_member_id,
                        width=getattr(dst_node, "width", None),
                        signed=getattr(dst_node, "is_signed", None),
                        array_element=bool(dst_extra.get("array_element", False)),
                        select=None,
                        packed_dims=int(dst_extra.get("packed_dims", 1))),
                    refs=(DriverRef.from_node_fact(
                        node_id=src_member_id, base_id=src_member_id,
                        width=getattr(src_node, "width", None),
                        signed=getattr(src_node, "is_signed", None),
                        array_element=bool(src_extra.get("array_element", False)),
                        select=None,
                        packed_dims=int(src_extra.get("packed_dims", 1))),),
                    source_text=f"{src_struct}.{chosen[0]}",
                    direct_copy=True))
            ctx.graph.add_trace_edge(edge)
            added += 1
        return added

    blocked_members: dict[str, set[str]] = {}
    processed: set[tuple[str, str, str]] = set()
    for _round in range(32):
        progress = False
        for src_id, dst_id in list(ctx.graph.edges()):
            for orig in ctx.graph.get_edges(src_id, dst_id):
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
        layout = ctx.struct_layouts.get(sid)
        if layout:
            ctx.struct_members.setdefault(sid, set(layout))

    # [NEW] 为所有 struct 变量创建 MEMBER_SELECT 边
    # 类似 BIT_SELECT: data_out.data → data_out
    # 这允许从成员追溯到父 struct
    for struct_id, members in ctx.struct_members.items():
        if struct_id not in ctx.graph.nodes():
            continue

        for member in members:
            if member in blocked_members.get(struct_id, set()):
                continue
            member_id = f"{struct_id}.{member}"
            if member_id in ctx.graph.nodes():
                # 检查 MEMBER_SELECT 边是否已存在
                existing = ctx.graph.get_edge(member_id, struct_id)
                if not existing:
                    member_edge = TraceEdge(
                        src=member_id,
                        dst=struct_id,
                        kind=EdgeKind.BIT_SELECT,  # 复用 BIT_SELECT 类型
                        assign_type="internal",
                        expression=member,
                    )
                    ctx.graph.add_trace_edge(member_edge)


