from __future__ import annotations

import logging

import pyslang

from ...._safe import safe_attr, safe_str
from ...semantic.layout_resolver import (
    apply_port_layout,
    port_member_layout,
    signal_layout,
)
from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


def _interface_instance_member_layout(ctx: GraphBuildContext, parent_prefix: str,
                                     member: str):
    """Declaration layout for an interface-instance member, if resolvable."""
    try:
        instances = ctx.adapter.get_module_instances()
    except Exception:
        return None, None
    for inst in instances:
        sym = getattr(inst, "_symbol", None)
        if sym is None:
            continue
        try:
            hp = str(getattr(sym, "hierarchicalPath", "") or "")
        except (UnicodeDecodeError, TypeError):
            continue
        if hp == parent_prefix:
            return signal_layout(ctx.adapter, sym, member)
    return None, None


def bridge_interface_member_signals(ctx: GraphBuildContext) -> None:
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

    links = getattr(ctx.graph, "_interface_links", [])
    for (inst_path, port_name, _iface_name, members, parent_prefix) in links:
        inst_member_base = f"{inst_path}.{port_name}"
        for member in members:
            inst_member_id = f"{inst_member_base}.{member}"
            parent_member_id = f"{parent_prefix}.{member}"
            if inst_member_id not in ctx.graph._node_data:
                continue
            # 实例侧成员是否被实例内部驱动 (非自环 DRIVER incoming)
            inst_driven = any(
                (src, dst) != (inst_member_id, inst_member_id)
                and any(e.kind == EdgeKind.DRIVER and e.assign_type != "internal"
                        for e in ctx.graph._edge_data.get((src, dst), []))
                for src, dst in list(ctx.graph.edges())
                if dst == inst_member_id
            )
            if parent_member_id not in ctx.graph._node_data:
                # 占位: 未出现的 interface 实例成员 (顶层未引用) 也建,
                # 让桥稳定存在 (只读方 fanin 需要目标节点)
                from sv_query.trace.core.graph.models import NodeKind, TraceNode
                # P215.3.3d P2-3: resolve the member through the interface
                # instance declaration authority; never copy a neighbour width
                # or fall back to a fabricated (0,0).
                width, signed = _interface_instance_member_layout(
                    ctx, parent_prefix, member)
                node = TraceNode(
                    id=parent_member_id,
                    name=member,
                    module=parent_prefix,
                    kind=NodeKind.SIGNAL,
                    width=width,
                    is_signed=signed,
                    extra={"port_derived": True},
                )
                ctx.graph.add_trace_node(node)
            # 单向桥: 驱动方 → 观察方
            if inst_driven:
                # 实例内部驱动成员 (writer 型): 实例成员 → interface 成员
                if (inst_member_id, parent_member_id) not in ctx.graph._edge_data:
                    ctx.graph.add_trace_edge(TraceEdge(
                        src=inst_member_id, dst=parent_member_id,
                        kind=EdgeKind.CONNECTION, assign_type="connection"))
            else:
                # 实例只读 (slave 型): interface 成员 → 实例成员
                if (parent_member_id, inst_member_id) not in ctx.graph._edge_data:
                    ctx.graph.add_trace_edge(TraceEdge(
                        src=parent_member_id, dst=inst_member_id,
                        kind=EdgeKind.CONNECTION, assign_type="connection"))


def set_interface_modport_dirs(ctx: GraphBuildContext) -> None:
    """设置 interface 信号的 modport_dir 属性

    [P2] 同时为未被驱动的 interface 信号创建 placeholder 节点
    """
    # Build interface_ports map for each module
    for module in ctx.adapter.get_modules():
        module_name = ctx.adapter.get_module_name(module)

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
                            modport_signals = ctx.adapter.get_interface_modport_signals(
                                interface_name, modport_name
                            )
                            for sig_name, sig_dir in modport_signals.items():
                                interface_signals[(port_name.strip(), sig_name)] = sig_dir
        except (ValueError, AttributeError, TypeError) as _e:
            logger.debug("提取失败 ((ValueError, AttributeError, TypeError)): %s", _e)

        # For each node in the graph that's in this module
        existing_interface_signals = set()
        for node_id, node in ctx.graph._node_data.items():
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
                    signal_dir = ctx.adapter.get_interface_modport_signals(interface_name, modport_name).get(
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
            if node_id in ctx.graph._node_data:
                continue

            # 创建 placeholder 节点 (P215.3.3d: explicit member-key authority,
            # never a (0,0) default).
            from sv_query.trace.core.graph.models import NodeKind, TraceNode

            placeholder = TraceNode(
                id=node_id, name=signal_name, module=module_name,
                kind=NodeKind.SIGNAL, width=None,
            )
            layout = port_member_layout(
                ctx.adapter, module, f"{port_name}.{signal_name}")
            diagnostic = apply_port_layout(placeholder, layout)
            if diagnostic is not None:
                ctx.graph.add_unknown(diagnostic)
            placeholder.modport_dir = signal_dir
            ctx.graph.add_trace_node(placeholder)


