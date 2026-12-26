from __future__ import annotations

import logging

from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


def lower_port_ternaries(ctx: GraphBuildContext) -> None:
    """[P77] 把 input port 上的简单 ternary lower 成表达式子图。

    根因: ConnectionExtractor 只保留 port->signal_name，丢掉 ConditionalOp。
    这里从 semantic AST 取回 expression，生成:
      cond -> OP_TERNARY (BRANCH_CONDITION)
      true/false branch -> OP_TERNARY (BRANCH_TRUE/FALSE)
      OP_TERNARY -> target (BRANCH_RESULT)
    同时给真实数据分支加 conditional DRIVER，保持 fanin/controlflow 一致。
    """
    from ...graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode

    lowered = 0
    for wrapper in ctx.adapter.get_module_instances():
        inst = getattr(wrapper, "_symbol", wrapper)
        try:
            hp = str(inst.hierarchicalPath)
        except (AttributeError, UnicodeDecodeError, TypeError):
            continue
        host = hp.rsplit(".", 1)[0] if "." in hp else "top"
        for pc in getattr(inst, "portConnections", []):
            lowered += _lower_one_port_ternary(ctx,
                pc, hp, host, EdgeKind, NodeKind, TraceEdge, TraceNode)
    if lowered:
        logger.debug("_lower_port_ternaries: lowered %d", lowered)


def _lower_one_port_ternary(ctx: GraphBuildContext, pc, hp, host, EdgeKind, NodeKind,
                            TraceEdge, TraceNode) -> int:
    target, expr, cond = _port_ternary_info(ctx, pc, hp)
    if target is None:
        return 0
    branches = _port_ternary_branches(ctx, expr, host, cond)
    if branches is None:
        return 0
    _emit_port_ternary(ctx, target, host, cond, expr, branches,
                            EdgeKind, NodeKind, TraceEdge, TraceNode)
    return 1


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
        return _port_ternary_signal(getattr(expr, "operand", None))
    if "Unary" in str(getattr(expr, "kind", "")):
        return _port_ternary_signal(getattr(expr, "operand", None))
    return None


def _port_ternary_info(ctx: GraphBuildContext, pc, hp):
    """返回 (target, expr, cond)，不满足简单 ternary 则 target=None。"""
    try:
        port = str(pc.port.name)
    except (AttributeError, UnicodeDecodeError, TypeError):
        return None, None, None
    target = f"{hp}.{port}"
    tnode = ctx.graph.get_node(target)
    if tnode is None or getattr(tnode.kind, "name", "") != "PORT_IN":
        return None, None, None
    expr = getattr(pc, "expression", None)
    if "Conditional" not in str(getattr(expr, "kind", "")):
        return None, None, None
    conds = getattr(expr, "conditions", None) or []
    cond = _port_ternary_signal(conds[0].expr) if conds else None
    return (target, expr, cond) if cond else (None, None, None)


def _port_ternary_branches(ctx: GraphBuildContext, expr, host, cond):
    """简单分支 -> (true_id, false_id)；不支持返回 None。"""
    true_sig = _port_ternary_signal(expr.left)
    false_sig = _port_ternary_signal(expr.right)
    if not true_sig or not false_sig:
        return None
    ids = (f"{host}.{true_sig}", f"{host}.{false_sig}")
    if any(i not in ctx.graph for i in ids):
        return None
    return ids


def _emit_port_ternary(ctx: GraphBuildContext, target, host, cond, expr, branches,
                       EdgeKind, NodeKind, TraceEdge, TraceNode) -> None:
    true_id, false_id = branches
    op_id = f"{target}.ternary_{cond}"
    if op_id in ctx.graph:
        return
    cond_id = f"{host}.{cond}"
    tnode = ctx.graph.get_node(target)
    if not hasattr(ctx.graph, "_port_ternary_targets"):
        ctx.graph._port_ternary_targets = set()
    ctx.graph._port_ternary_targets.add(target)
    ctx.graph.add_trace_node(TraceNode(
        id=op_id, name=f"?: ({cond})", module=host,
        kind=NodeKind.OP_TERNARY, width=getattr(tnode, "width", (0, 0)),
        extra={"op": "Ternary", "sel_label": cond},
    ))
    for src, kind in ((cond_id, EdgeKind.BRANCH_CONDITION),
                      (true_id, EdgeKind.BRANCH_TRUE),
                      (false_id, EdgeKind.BRANCH_FALSE)):
        ctx.graph.add_trace_edge(TraceEdge(src=src, dst=op_id, kind=kind))
    ctx.graph.add_trace_edge(TraceEdge(
        src=op_id, dst=target, kind=EdgeKind.BRANCH_RESULT))
    _add_port_ternary_driver(ctx, true_id, target, cond, str(expr.left), TraceEdge, EdgeKind)
    _add_port_ternary_driver(ctx, false_id, target, f"!({cond})", str(expr.right), TraceEdge, EdgeKind)


def _add_port_ternary_driver(ctx: GraphBuildContext, src: str, dst: str, cond: str,
                             text: str, TraceEdge, EdgeKind) -> None:
    if any(e.kind == EdgeKind.DRIVER and e.assign_type != "port_ternary"
           for e in ctx.graph.get_edges(src, dst)):
        return
    from ...semantic.driver_contract import DriverRef, ResolvedDriver, attach_resolved_driver
    src_node = ctx.graph.get_node(src)
    dst_node = ctx.graph.get_node(dst)
    dst_ref = DriverRef(
        id=dst, base_id=dst,
        width=getattr(dst_node, "width", None),
        signed=getattr(dst_node, "is_signed", None),
        array_element=False, dynamic=False, select=None, packed_dims=0)
    src_ref = DriverRef(
        id=src, base_id=src,
        width=getattr(src_node, "width", None),
        signed=getattr(src_node, "is_signed", None),
        array_element=False, dynamic=False, select=None, packed_dims=0)
    edge = TraceEdge(
        src=src, dst=dst, kind=EdgeKind.DRIVER,
        assign_type="port_ternary", condition=cond,
        condition_chain=[cond], expression=text,
    )
    attach_resolved_driver(edge, ResolvedDriver(
        dst=dst, dst_ref=dst_ref, refs=(src_ref,), condition=cond,
        source_text=text, direct_copy=True, segments=()))
    ctx.graph.add_trace_edge(edge)


