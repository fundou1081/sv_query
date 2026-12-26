from __future__ import annotations

from ...graph.models import EdgeKind
from ..context import GraphBuildContext


def _concat_targets(ctx: GraphBuildContext, lhs_expr, rhs_expr, module_name):
    from ...concat_layout import pair, signal_part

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


def _assignment_parts(ctx: GraphBuildContext, assign, module):
    from ...expression_builder import build_expr
    from ...extractors._common import get_signal

    raw = getattr(assign, "assignment", None)
    if (raw is None or not hasattr(raw, "left") or not hasattr(raw, "right")
            or raw.left is None or raw.right is None):
        return None
    genvar_ctx = ctx.adapter.get_genvar_context(assign) or {}
    lhs_name = get_signal(raw.left, genvar_ctx, current_module=module)
    if not lhs_name:
        return None
    return lhs_name, build_expr(raw.left), build_expr(raw.right)


def _assignment_ir(ctx: GraphBuildContext, assign, module, module_name, store, assignments):
    """Build/store one continuous assignment; return (aid, root_id, targets)."""
    import hashlib

    from ...expression_ir import AssignmentExpr

    parts = _assignment_parts(ctx, assign, module)
    if parts is None:
        return None
    lhs_name, lhs_expr, rhs_expr = parts
    concat = lhs_expr.op == "Concat"
    if concat:
        targets = _concat_targets(ctx, lhs_expr, rhs_expr, module_name)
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


def _assignment_location(ctx: GraphBuildContext, assign):
    """Assignment source location normalized to disk line/column."""
    adapter = getattr(ctx, "adapter", None)
    if adapter is None:
        return None
    from ...assignment_source import assignment_source_location
    return assignment_source_location(adapter, assign)


def _edge_matches_assignment(edge, location) -> bool:
    if location is None:
        return False  # without location evidence, do not guess attribution
    edge_loc = getattr(edge, "source_location", None)
    if edge_loc is None:
        return False
    if edge_loc.file != location.file or edge_loc.line_start != location.line_start:
        return False
    if location.column is not None and edge_loc.column != location.column:
        return False
    return True




def _assign_edges_for_target(graph, target, location, root_id, aid) -> None:
    if target not in graph.nodes():
        return
    for src in graph.predecessors(target):
        for edge in graph.get_edges(src, target):
            if edge.kind != EdgeKind.DRIVER:
                continue
            if not _edge_matches_assignment(edge, location):
                continue
            edge.expr_id = root_id
            edge.assignment_id = aid


def _assign_retargeted_edges(graph, target, location, root_id, aid) -> None:
    """P222 A07: a retargeted DRIVER edge is no longer a predecessor of the raw
    LHS id, so attach the assignment IR through its recorded origin."""
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER:
                continue
            if (edge.extra or {}).get("retargeted_from") != target:
                continue
            if not _edge_matches_assignment(edge, location):
                continue
            edge.expr_id = root_id
            edge.assignment_id = aid


def attach_expression_ir(ctx: GraphBuildContext) -> None:
    """Attach semantic expression IR for continuous assignments (P198.3)."""
    from ...expression_ir import ExpressionStore

    store = ExpressionStore()
    assignments = {}
    modules = ctx.instance_paths or [
        (str(ctx.adapter.get_module_name(m)), m)
        for m in ctx.adapter.get_modules()]
    for instance_path, module in modules:
        module_name = str(instance_path)
        for assign in ctx.adapter.get_assignments(module):
            built = _assignment_ir(ctx,
                assign, module, module_name, store, assignments)
            if built is None:
                continue
            aid, root_id, targets = built
            location = _assignment_location(ctx, assign)
            for target in targets:
                _assign_edges_for_target(ctx.graph, target, location, root_id, aid)
                _assign_retargeted_edges(
                    ctx.graph, target, location, root_id, aid)
    _attach_procedural_store(ctx.graph, store, assignments)
    ctx.graph.set_expression_ir(store, assignments)


def _attach_procedural_store(graph, store, assignments) -> None:
    for src, dst in list(graph.edges()):
        for edge in graph.get_edges(src, dst):
            root = (edge.extra or {}).pop("procedural_expr_root", None)
            if root is None:
                continue
            from ...expression_ir import AssignmentExpr
            eid = store.add(root)
            aid = "proc:" + eid
            assignments[aid] = AssignmentExpr(
                lhs=root, rhs=root, assign_type="always_comb")
            edge.expr_id = eid
            edge.assignment_id = aid
            edge.extra["procedural_ir"] = True


