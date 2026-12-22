import logging

# ==============================================================================
# extractors/always_extractor.py - always 块 driver/clock/reset 边提取
#
# [ARCHITECTURE_TODOLIST #1 Step 6 2026-08-28]
# 从 driver_extractor.py 拆出 always 相关 9 个方法 (~790 行):
#   - _extract_clock_from_always / _extract_clock_from_event_ctrl (50 行)
#     时钟提取链 (被 _collect_stmts_with_context 调用)
#   - _create_always_edges            (453 行) 主入口 — always_ff/comb/latch
#   - _add_condition_drivers          ( 81 行) [Phase 7.6] 已 disabled
#   - _collect_signals_from_ast       ( 48 行) AST 遍历提取 cond signals
#   - _is_valid_signal_name           ( 15 行) SV 标识符检查
#   - _collect_stmts_with_context     ( 62 行) statement + ctx 收集
#   - _extract_reset_from_always      ( 41 行) reset 提取
#   - _get_always_body_items          ( 24 行) always body 展平入口
#
# ── 保留在 driver_extractor 的共享 helper (通过 AlwaysHelpers 注入) ────────
# _is_compile_time_symbol / _is_sv_literal_token 被 always 块**外**的
# _expr_is_compile_time / _filter_signal_conditions_by_module 调用,
# 是 assign/always/function 共享的基础设施, 不能随 always 块搬走。
#
# ── 依赖设计 ──────────────────────────────────────────────────────────────────
# AlwaysHelpers dataclass 注入 (沿用 Step 4 AssignHelpers 模式):
#   10 个共享 helper + signal_visitor/edge_factory/adapter/cond_ast_by_str。
#
# ── 行为契约 ──────────────────────────────────────────────────────────────────
# - _create_always_edges 453 行**本次只搬不拆** (行为重构独立 commit, 便于归因)。
# - 副作用仅通过 (1) append result.nodes/result.edges (2) 写 cond_ast_by_str。
# - 内部互调 _xxx(...) 带 h=h 自动转发。
# ==============================================================================
from dataclasses import dataclass
from typing import Any, Callable

from pyslang.pyslang.ast import ExpressionKind, StatementKind, UnaryOperator  # [V6.9] semantic AST only

from ..graph.conditional_branch import destination_is_selected, mark_conditional_branch
from ..graph.models import EdgeKind, NodeKind, TraceNode
from ..semantic.driver_contract import DriverRef, ResolvedDriver, attach_resolved_driver, get_resolved_driver
from ..semantic.layout_resolver import (
    STATUS_NOT_DECLARED,
    apply_port_layout,
    apply_ref_layout_result,
    port_layout,
)
from ..semantic.scope_resolver import ScopeContext, resolve_expr
from ._common import (  # [iter_141] symbol 名安全提取 (非 utf8 防护)
    conditional_core,
    join_conditions,
    safe_symbol_name,
    system_cast_name,
    ternary_arm_conditions,
    ternary_branch_signals,
    ternary_constant_branches,
    trailing_bit_slice,
)

logger = logging.getLogger(__name__)


@dataclass
class AlwaysHelpers:
    """[Step 6 2026-08-28] driver_extractor 共享 helper 注入包.

    与 AssignHelpers 同构, 字段名去下划线前缀 (self._get_signal → h.get_signal)。
    """

    adapter: Any
    get_signal: Callable
    get_all_real_signals: Callable
    parse_assign: Callable
    store_expr_tree: Callable
    handle_invocation: Callable
    build_signal_source: Callable
    expr_is_compile_time: Callable
    filter_signal_conditions_by_module: Callable
    flatten_semantic: Callable
    is_sv_literal_token: Callable
    signal_visitor: Any = None
    edge_factory: Any = None
    cond_ast_by_str: dict = None


_EXCLUDED_SYMBOL_KINDS = {
    "Parameter",        # parameter [2:0] cpu_state_trap = 3'd0;
    "EnumValue",       # enum value (same as Parameter effectively)
    "TypeParameter",    # type parameter
    "Specparam",        # specparam
    "Genvar",           # generate variable (compile-time)
}



def _attach_procedural_ir(edge, rhs_expr) -> None:
    """Attach the raw procedural RHS expression tree for typed bit mapping."""
    if edge is None or rhs_expr is None:
        return
    from ..expression_builder import build_expr
    try:
        root = build_expr(rhs_expr)
    except (ValueError, TypeError) as exc:
        # Explicit degradation: unsupported procedural RHS keeps an auditable
        # marker; it is never silently treated as a typed expression.
        edge.extra = edge.extra or {}
        edge.extra["procedural_ir_error"] = "ir_build_failed"
        edge.extra["procedural_ir_error_detail"] = str(exc)
        return
    edge.extra = edge.extra or {}
    edge.extra["procedural_expr_root"] = root

def _extract_clock_from_always(n, *, h: 'AlwaysHelpers',
                               exclude: set[str] | None = None) -> str:
    """从 always_ff @(posedge clk) 提取时钟信号名。"""
    s = getattr(n, "statement", None) or getattr(n, "body", None)
    if not s:
        return ""
    # [FIX] pyslang TimedStatement uses .timing, not .timingControl
    tc = getattr(s, "timing", None) or getattr(s, "timingControl", None)
    if tc:
        return _extract_clock_from_event_ctrl(tc, h=h, exclude=exclude)
    return ""




def _extract_clock_from_event_ctrl(n, *, h: 'AlwaysHelpers',
                                   exclude: set[str] | None = None) -> str:
    """从 TimingControl 提取时钟,处理 or 连接的多个事件。"""
    # [FIX] EventList has events, not expr
    if hasattr(n, "events"):
        for evt in n.events:
            leaf, _edge = _event_signal(evt, h)
            if exclude and leaf in exclude:
                continue
            clock = _extract_clock_from_event_ctrl(evt, h=h, exclude=exclude)
            if clock:
                return clock
        return ""

    e = getattr(n, "expr", None)
    if not e:
        return ""
    i = getattr(e, "expr", None) or e

    def find_clock(expr: object) -> str:
        if expr is None:
            return ""
        # [FIX] NamedValueExpression with symbol - extract name directly
        if hasattr(expr, "symbol"):
            sym = getattr(expr, "symbol", None)
            # [iter_141] hasattr/str(sym.name) 在非 utf8 identifier 触发 pybind
            # UnicodeDecodeError (CVA6) — safe_symbol_name 防护 (失败返 "")
            _cn = safe_symbol_name(sym)
            if _cn:
                return _cn
        # [iter_315 / PLAN P19.1] 函数调用当时钟表达式：f(a) → 函数名 f
        # （后续 function_call 传播会标 q；不再直接丢弃 clock 边）
        _kind = str(getattr(expr, "kind", ""))
        if "Call" in _kind or "Invocation" in _kind:
            sub = getattr(expr, "subroutine", None)
            name = getattr(sub, "name", None) if sub is not None else None
            if name is None:
                name = getattr(expr, "subroutineName", None)
            if name:
                return str(name).strip()
        if hasattr(expr, "left") and hasattr(expr, "right"):
            left_res = find_clock(expr.left)
            return left_res if left_res else find_clock(expr.right)
        edge_str = str(getattr(expr, "edge", ""))
        # [FIX] EdgeKind.PosEdge -> 'PosEdge', check both lowercase and the enum name
        if "posedge" in edge_str.lower() or "PosEdge" in edge_str or "NegEdge" in edge_str:
            ce = getattr(expr, "expr", None)
            if ce and hasattr(ce, "symbol"):
                sym = getattr(ce, "symbol", None)
                _cn = safe_symbol_name(sym)
                if _cn:
                    return _cn
            return str(ce).strip() if ce else ""
        return ""

    return find_clock(i)




def _always_scope(module, module_name, ga, genvar_ctx):
    if ga is None:
        return None
    scope_path = str(ga.get("scope_path", "") or "")
    if not scope_path:
        return None
    local_scopes = ga.get("local_scopes", {}) or {}
    return ScopeContext(
        module_path=module_name,
        scope_path=scope_path,
        locals={str(name): str(scope) for name, scope in local_scopes.items()},
        genvars=genvar_ctx or {},
        module=module,
    )


def _scope_name(scope, name):
    if scope is None or not name:
        return name
    return scope.relative_name(name)


def _scope_ctx(scope, ctx):
    if scope is None:
        return ctx
    out = dict(ctx)
    out["__scope_path__"] = scope.scope_path
    out["__scope_local_map__"] = dict(scope.locals)
    return out


def _always_expr_ctx(module, module_name, scope, genvar_ctx):
    if scope is not None:
        return scope
    return ScopeContext(module_name, "", {}, genvar_ctx or {}, module)


def _apply_always_ref_layouts(result, module_name, resolved):
    """Apply selected-ref layout facts for always RHS expressions.

    Only element/select refs with their own semantic fact (or intermediate
    parents) go through the sole writer, mirroring the assign path; whole
    declarations keep their existing declaration-layout authority.
    """
    if resolved is None:
        return
    for meta in resolved.ref_meta or ():
        if getattr(meta, "select", None) is None and not getattr(meta, "parents", ()):
            continue
        if not getattr(meta, "id", ""):
            continue
        apply_ref_layout_result(result, module_name, meta.id, meta)


def _driver_inputs(edge, resolved, result):
    refs = []
    if resolved is not None:
        refs = [m for m in resolved.ref_meta
                if m.id == edge.src or m.base_id == edge.src]
    constants = (edge.src,) if resolved is not None and edge.src in resolved.constants else ()
    node = next((n for n in result.nodes if n.id == edge.src), None)
    if not refs and not constants:
        extra = getattr(node, "extra", None) or {}
        refs = [DriverRef.from_node_fact(
            node_id=edge.src, base_id=edge.src,
            width=getattr(node, "width", None),
            signed=getattr(node, "is_signed", None),
            array_element=bool(extra.get("array_element", False)),
            select=None,
            packed_dims=int(extra.get("packed_dims", 1)),
        )]
    return refs, constants, node


def _always_dst_ref(lhs, ctx):
    if lhs is None:
        return None
    resolved = resolve_expr(lhs, ctx)
    if len(resolved.ref_meta) != 1:
        return None
    return DriverRef.from_meta(resolved.ref_meta[0])


def _always_driver(edge, resolved, result, dst_ref=None):
    refs, constants, node = _driver_inputs(edge, resolved, result)
    drivers = []
    for m in refs:
        width = m.width if m.width is not None else getattr(node, "width", None)
        signed = (m.signed if m.signed is not None
                  else getattr(node, "is_signed", None))
        drivers.append(DriverRef.from_node_fact(
            node_id=m.id, base_id=m.base_id, width=width, signed=signed,
            array_element=bool(getattr(m, "array_element", False)),
            select=(m.select.kind, m.select.msb, m.select.lsb) if m.select else None,
            packed_dims=int(getattr(m, "packed_dims", 1)),
            dynamic=bool(getattr(m, "dynamic", False)),
        ))
    direct = bool(resolved is not None and resolved.direct and len(refs) == 1)
    return ResolvedDriver(dst=edge.dst, dst_ref=dst_ref, refs=tuple(drivers),
                          constants=constants, condition=edge.condition,
                          direct_copy=direct)


def _source_matches(entry, edge):
    return any(m.id == edge.src or m.base_id == edge.src
               for m in entry[0].ref_meta)


def _constant_matches(entry, edge):
    return edge.src in entry[0].constants


def _exact_entry(entries, edge):
    return [e for e in entries if e[1] == edge.condition
            and (_source_matches(e, edge) or _constant_matches(e, edge))]


def _only_match(entries):
    return entries[0] if len(entries) == 1 else None


def _select_driver_entry(entries, edge):
    exact = _exact_entry(entries, edge)
    if exact:
        return exact[-1]
    by_source = _only_match([e for e in entries if _source_matches(e, edge)])
    if by_source:
        return by_source
    by_constant = _only_match([e for e in entries if _constant_matches(e, edge)])
    if by_constant:
        return by_constant
    by_condition = [e for e in entries if e[1] == edge.condition]
    return by_condition[-1] if by_condition else None


def _attach_always_drivers(result, start, resolved_by_dst):
    for edge in result.edges[start:]:
        if edge.kind != EdgeKind.DRIVER or get_resolved_driver(edge) is not None:
            continue
        entry = _select_driver_entry(resolved_by_dst.get(edge.dst, []), edge)
        resolved = entry[0] if entry else None
        dst_ref = entry[2] if entry else None
        attach_resolved_driver(edge, _always_driver(edge, resolved, result, dst_ref))


def _create_always_edges(module, result, module_name, genvar_ctx: dict | None = None, *, h: 'AlwaysHelpers'):
    """[REFACTOR 2026-06-26] 处理 always 块 (含 always_ff/always_comb/always_latch).

    遍历 always 块的语句, 处理:
    - INVOCATION: 调 _handle_invocation
    - Assignment + InvocationExpression RHS: 调 _handle_invocation
    - 普通 Assignment: 解析 lhs/rhs, 创建 DRIVER edge + CLOCK/RESET edge
    """
    # [#8 2026-08-28] 顶层 always + generate-for 内展开的 always 一起处理.
    # get_always_blocks 只遍历 module.body 顶层; generate-for 内的 always 块
    # (e.g. `for(i...) begin: gen always_ff @(posedge clk) acc[i] <= data_in; end`)
    # 在 GenerateBlockArray.entries 里, 需要 get_generate_always_blocks 补上,
    # 否则 generate 内所有 procedural 赋值没有 DRIVER 边。
    edge_start = len(result.edges)
    resolved_by_dst = {}
    all_always = [(a, None, None) for a in h.adapter.get_always_blocks(module)]
    for ga in h.adapter.get_generate_always_blocks(module):
        all_always.append((ga["always"], ga["genvar_ctx"], ga))

    for item_ga in all_always:
        always, ga_ctx, ga = item_ga
        scope = _always_scope(module, module_name, ga, ga_ctx)
        # [铁律29] 使用 _collect_stmts_with_context 包装方法
        # 内部使用 StatementCollectorVisitor
        stmts_ctx = _collect_stmts_with_context(always, h=h, genvar_ctx=ga_ctx)
        for item in stmts_ctx:
            # [铁律29] StatementCollectorVisitor 返回 (node, ctx, ItemType)
            stmt, ctx, item_type = item
            call_ctx = _scope_ctx(scope, ctx)
            from ..edge_factory import set_assignment_context
            set_assignment_context(ctx.get("source_location"))
            # [#8 2026-08-28] 把 genvar_ctx 塞进 adapter._genvar_context (id-keyed),
            # 保证 _parse_assign → adapter.get_genvar_context(stmt) 命中并 substitute.
            # _collect_stmts_with_context 返回的 stmt 与 get_assignments 遍历到的
            # 可能不是同一对象 (id 不可靠), 这里用当前 stmt 的真实 id 重新登记。
            gv = ctx.get("_genvar")
            if gv:
                try:
                    h.adapter._ast_ctx_refs.append(stmt)  # [P158.3] keep id() unique
                    h.adapter._genvar_context[id(stmt)] = dict(gv)
                except Exception as e:
                    logger.debug("genvar 登记失败: %s", e)

            # 如果是 invocation,暂不处理赋值
            if False:  # [V6.9] ItemType removed
                # [NEW] 处理 task/function 调用
                h.handle_invocation(stmt, call_ctx, module, module_name, result)
                continue

            # [FIX] 检测 RHS 是否为函数调用InvocationExpression
            rhs_kind = str(getattr(stmt, "kind", None)) if stmt else ""
            if "Assignment" in rhs_kind:
                raw_rhs = getattr(stmt, "right", None) or getattr(stmt, "left", None)
                rhs_kind = str(getattr(raw_rhs, "kind", None)) if raw_rhs else ""
                if (("Invocation" in rhs_kind or "Call" in rhs_kind)
                        and system_cast_name(raw_rhs) is None):
                    # 函数调用 RHS: 提取 lhs 并调用 _handle_invocation
                    raw_lhs = getattr(stmt, "left", None)
                    lhs_name = h.get_signal(raw_lhs) if raw_lhs else None
                    h.handle_invocation(raw_rhs, call_ctx, module, module_name, result, lhs_name)
                    continue

            lhs, rhs, rhs_expr = h.parse_assign(stmt)
            raw_assignment = stmt.expr if hasattr(stmt, "expr") else stmt
            destination_selected = destination_is_selected(
                getattr(raw_assignment, "left", None))
            lhs_scope = _scope_name(scope, lhs)
            if lhs and (rhs or rhs_expr):
                # [FIX] 检测 RHS 是否为函数调用
                rhs_kind = str(getattr(rhs, "kind", None)) if rhs else ""
                if (("Invocation" in rhs_kind or "Call" in rhs_kind)
                        and system_cast_name(rhs) is None):
                    # 函数调用: 调用 _handle_invocation 处理
                    h.handle_invocation(rhs, call_ctx, module, module_name, result, lhs)
                    continue

            if not lhs:
                # [V6.9 fix] _parse_assign 对 InvocationExpression/CallExpression 返回 (None,None,None)
                #          检查 stmt.expr 是否为 Invocation/Call（always_comb/initial 直接调用）
                raw_expr = getattr(stmt, "expr", None)
                if raw_expr:
                    ek = str(getattr(raw_expr, "kind", ""))
                    if "Invocation" in ek or "Call" in ek:
                        h.handle_invocation(raw_expr, call_ctx, module, module_name, result)
                        continue
                # [iter_076 #42/#43] flattener 保留 Call 整体后, stmt 本身可能是
                # CallExpression (无 .expr 包装) — 直接调 handle_invocation
                # 做完整形参映射 (param_map + internal_drivers → output 边).
                stmt_kind = str(getattr(stmt, "kind", ""))
                if "Call" in stmt_kind or "Invocation" in stmt_kind:
                    h.handle_invocation(stmt, call_ctx, module, module_name, result)
                    continue

            if lhs and (rhs or rhs_expr):
                # Only upgrade to REG if there's a clock context (always_ff)
                is_always_ff = bool(ctx.get("clock"))
                dst_node_id = f"{module_name}.{lhs_scope}"
                existing = next((n for n in result.nodes if n.id == dst_node_id), None)
                if existing:
                    if is_always_ff:
                        if existing.kind == NodeKind.SIGNAL:
                            existing.kind = NodeKind.REG
                        elif existing.kind in (NodeKind.PORT_OUT, NodeKind.PORT_IN):
                            was_port = existing.is_port
                            existing.kind = NodeKind.REG
                            existing.is_port = was_port
                else:
                    kind = NodeKind.REG if is_always_ff else NodeKind.SIGNAL
                    port_result = port_layout(h.adapter, module, lhs)
                    if port_result.status != STATUS_NOT_DECLARED:
                        # P215.3.3d: a declared port is authority-owned; never
                        # create a non-port (1,0) shadow (case N-REG-PORT keeps
                        # is_port=True when kind upgrades to REG).
                        direction_kind = {
                            "output": NodeKind.PORT_OUT,
                            "inout": NodeKind.PORT_INOUT,
                        }.get(port_result.direction or "", NodeKind.PORT_IN)
                        if is_always_ff and direction_kind is NodeKind.PORT_OUT:
                            direction_kind = NodeKind.REG
                        node = TraceNode(
                            id=dst_node_id, name=lhs, module=module_name,
                            kind=direction_kind, width=None, is_port=True,
                            is_signed=None)
                        diagnostic = apply_port_layout(node, port_result)
                        if diagnostic is not None:
                            result.unknowns.append(diagnostic)
                        result.nodes.append(node)
                    else:
                        result.nodes.append(
                            TraceNode(id=dst_node_id, name=lhs, module=module_name, kind=kind, width=(1, 0))
                        )

                expr_ctx = _always_expr_ctx(module, module_name, scope, ga_ctx)
                resolved = resolve_expr(rhs_expr, expr_ctx)
                _apply_always_ref_layouts(result, module_name, resolved)
                dst_ref = _always_dst_ref(getattr(stmt, "left", None), expr_ctx)
                if dst_ref is None:
                    node = next((n for n in result.nodes if n.id == dst_node_id), None)
                    dst_extra = getattr(node, "extra", None) or {}
                    dst_ref = DriverRef.from_node_fact(
                        node_id=dst_node_id, base_id=dst_node_id,
                        width=getattr(node, "width", None),
                        signed=getattr(node, "is_signed", None),
                        array_element=bool(dst_extra.get("array_element", False)),
                        select=None,
                        packed_dims=int(dst_extra.get("packed_dims", 1)),
                    )
                resolved_by_dst.setdefault(dst_node_id, []).append(
                    (resolved, ctx.get("condition", ""), dst_ref))

                # [V6.9] 如果 ctx["leaf_name"] 存在, 说明 ternary 已在 _flatten_assignments
                # 中展开。直接使用 leaf_name + ctx["condition"] 创建 edge.

                # [V6.9] 如果 ctx["leaf_name"] 存在, 说明 ternary 已在 _flatten_assignments
                # 中展开。直接使用 leaf_name + ctx["condition"] 创建 edge.
                leaf_from_ctx = ctx.get("leaf_name", "")
                if leaf_from_ctx:
                    sig_cond = ctx.get("condition", "")
                    leaf_scope = _scope_name(scope, leaf_from_ctx)
                    src_node_id = f"{module_name}.{leaf_scope}"
                    if src_node_id not in [n.id for n in result.nodes]:
                        result.nodes.append(
                            TraceNode(
                                id=src_node_id, name=leaf_from_ctx,
                                module=module_name, kind=NodeKind.SIGNAL, width=(1, 0)
                            )
                        )
                    bit_slice = trailing_bit_slice(leaf_from_ctx)
                    result.edges.append(
                        h.edge_factory.make_edge(
                            src=src_node_id, dst=dst_node_id,
                            kind=EdgeKind.DRIVER,
                            assign_type="nonblocking",
                            expression=leaf_from_ctx,
                            bit_slice=bit_slice,
                            clock_domain=ctx.get("clock", ""),
                            sig_cond=sig_cond,
                            condition_chain=ctx.get("condition_chain"),
                        )
                    )
                    # [V6.9] 继续走 clock/reset edge 创建逻辑
                    # leaf edge 已创建, 下面是 clock/reset edges
                    # Create clock edge (mirrors line ~1799)
                    if is_always_ff and ctx.get("clock"):
                        clk_name = ctx["clock"]
                        clk_node_id = f"{module_name}.{clk_name}"
                        if clk_node_id not in [n.id for n in result.nodes]:
                            result.nodes.append(
                                TraceNode(
                                    id=clk_node_id, name=clk_name,
                                    module=module_name, kind=NodeKind.SIGNAL, width=(1, 0)
                                )
                            )
                        result.edges.append(
                            h.edge_factory.make_edge(
                                src=clk_node_id, dst=dst_node_id,
                                expression="",
                                kind=EdgeKind.CLOCK,
                                assign_type="nonblocking",
                                clock_domain=clk_name,
                                ctx=ctx,
                            )
                        )
                    # Create reset edge if present
                    if ctx.get("reset"):
                        rst_name = ctx["reset"]
                        rst_node_id = f"{module_name}.{rst_name}"
                        if rst_node_id not in [n.id for n in result.nodes]:
                            result.nodes.append(
                                TraceNode(
                                    id=rst_node_id, name=rst_name,
                                    module=module_name, kind=NodeKind.SIGNAL, width=(1, 0)
                                )
                            )
                        result.edges.append(
                            h.edge_factory.make_edge(
                                src=rst_node_id, dst=dst_node_id,
                                expression="",
                                kind=EdgeKind.RESET,
                                assign_type="nonblocking",
                                clock_domain=rst_name,
                                ctx=ctx,
                            )
                        )
                    continue  # 跳过后续的 ternary 复杂逻辑和 rhs_signals 提取

                # [REFACTOR 2026-08-07 A计划] 从 procedural assignment 构建表达式树
                # always_comb/always_ff 中 case/if 每个分支的 rhs 是独立 semantic 节点，
                # _store_expr_tree 内部对同一 lhs 多分支做 max 合并（取最复杂代表）
                if lhs and rhs_expr is not None:
                    h.store_expr_tree(lhs, rhs_expr, module_name, result, genvar_ctx=genvar_ctx)

                # [NEW] 使用 rhs_expr (来自 _parse_assign) 提取所有驱动源
                # [FIX 2026-7-15] Pass module for Syntax AST resolution
                rhs_signals = h.get_all_real_signals(rhs_expr, module=module, genvar_ctx=genvar_ctx) if rhs_expr else [rhs]
                rhs_signals = [_scope_name(scope, n) for n in rhs_signals]
                if not rhs_signals:
                    # [Phase 8 / Fix F 2026-7-14] Skip if compile-time symbol
                    # [FIX 2026-7-15] Pass module for Syntax AST resolution
                    if rhs_expr is not None and h.expr_is_compile_time(rhs_expr, module=module):
                        rhs_signals = []
                    else:
                        rhs_signals = [rhs]
                # [P0-2] 计算完整表达式字符串
                if rhs_expr:
                    try:
                        expr_str = h.signal_visitor.get_source_text(rhs_expr) or str(rhs_expr)  # [iter_101] 去重复调用
                    except (UnicodeDecodeError, TypeError):
                        expr_str = "<expr:non-utf8>"
                else:
                    expr_str = rhs or ""

                # [BUG-FIX] 嵌套三元: 为每个信号提取对应条件
                # [V6.3+3 2026-07-27] Refactored to use ast_utils:
                #   - kind_matches handles ConditionalOp/ConditionalExpression aliases
                #   - unwrap strips Paren/Conversion/ImplicitCast wrappers
                # Replaces 13 lines of substring checks and ad-hoc unwrap.
                conditional = conditional_core(rhs_expr)
                has_conditional = conditional is not None
                check_expr = conditional if conditional is not None else rhs_expr

                if has_conditional:
                    # [Phase 8 / Fix F.6 2026-7-15] Filter compile-time symbols
                    # (localparam/parameter) from ternary branch signals.
                    # Use the unwrapped check_expr so ConditionalOp is at top.
                    #
                    # [V6.9 FIX] semantic_adapter returns list[str] (ALL signals).
                    # Must separate condition signals from leaf signals.
                    all_signals2 = h.signal_visitor._extract_signals_from_expr(check_expr) or []
                    branch_signals2 = ternary_branch_signals(
                        check_expr,
                        lambda arm: (
                            h.signal_visitor._extract_signals_from_expr(arm)
                            or []),
                    )
                    leaf_signals2 = [
                        s for s in all_signals2 if s in branch_signals2]

                    # One semantic traversal owns leaf extraction for all arm
                    # shapes, matching continuous assignment attribution.
                    cond_map = ternary_arm_conditions(
                        check_expr,
                        lambda ce: (h.get_signal(ce)
                                    or h.signal_visitor.get_source_text(ce)
                                    or ""),
                        lambda arm: (
                            h.signal_visitor._extract_signals_from_expr(arm)
                            or []),
                    )
                    signal_conditions = [
                        (_scope_name(scope, s),
                         join_conditions(cond_map[s][0])
                         if s in cond_map else "")
                        for s in leaf_signals2]

                    signal_conditions = h.filter_signal_conditions_by_module(
                        signal_conditions, module=module
                    )
                    constant_keys = set()
                    existing_keys = {(name, cond) for name, cond in signal_conditions}
                    if destination_selected:
                        for literal, path in ternary_constant_branches(
                                check_expr,
                                lambda ce: h.get_signal(ce) or str(ce)):
                            clean_path = [c for c in path if c]
                            cond = join_conditions(clean_path)
                            key = (literal, cond)
                            if key in existing_keys:
                                continue
                            existing_keys.add(key)
                            constant_keys.add(key)
                            signal_conditions.append(key)
                    # [V6.3+1 2026-07-27 FIX] combine the outer condition (from
                    # case/if ctx, e.g. "sel_d == 2'd0") with the inner ternary
                    # sig_cond (e.g. "sel_f") so the edge shows the full
                    # guarding condition, not just the inner ternary.
                    outer_cond = ctx.get("condition", "") or ""
                    # [V7.0] 构建完整 condition_chain: 外层 + 内层
                    outer_chain = ctx.get("condition_chain", []) or []
                    for sig_rhs_name, sig_cond in signal_conditions:
                        if not sig_rhs_name:
                            continue
                        # Combine outer AND inner with " && " when both present
                        if outer_cond and sig_cond:
                            combined_cond = f"({outer_cond}) && ({sig_cond})"
                        else:
                            combined_cond = outer_cond or sig_cond
                        # [V7.0] condition_chain 列表: 外层链 + 内层条件
                        if sig_cond:
                            full_chain = (list(outer_chain) if outer_chain else []) + [sig_cond]
                        else:
                            full_chain = list(outer_chain) if outer_chain else []
                        edge_ctx = ctx
                        if destination_selected:
                            edge_ctx = dict(ctx)
                            if combined_cond:
                                edge_ctx["condition"] = combined_cond
                                edge_ctx.pop("effective_condition", None)
                        bit_slice = trailing_bit_slice(sig_rhs_name)
                        if sig_rhs_name and not sig_rhs_name[0].isalpha() and not sig_rhs_name.startswith("_"):
                            edge = h.edge_factory.make_edge(
                                src=sig_rhs_name,
                                dst=dst_node_id,
                                kind=EdgeKind.DRIVER,
                                assign_type="nonblocking",
                                expression=sig_rhs_name,
                                bit_slice=bit_slice,
                                clock_domain=ctx.get("clock", ""),
                                sig_cond=combined_cond,
                                condition_chain=full_chain,
                                ctx=edge_ctx,
                            )
                            if destination_selected:
                                mark_conditional_branch(edge)
                            _attach_procedural_ir(edge, rhs_expr)
                            result.edges.append(edge)
                        else:
                            src_node_id = f"{module_name}.{sig_rhs_name}"
                            if src_node_id not in [n.id for n in result.nodes]:
                                result.nodes.append(
                                    TraceNode(
                                        id=src_node_id,
                                        name=sig_rhs_name,
                                        module=module_name,
                                        kind=NodeKind.SIGNAL,
                                        width=(1, 0),
                                    )
                                )
                            # [V6.5] 结构化驱动源
                            ds = h.build_signal_source(sig_rhs_name, check_expr, expr_str)
                            edge = h.edge_factory.make_edge(
                                src=src_node_id,
                                dst=dst_node_id,
                                kind=EdgeKind.DRIVER,
                                assign_type="nonblocking",
                                expression=expr_str,
                                bit_slice=bit_slice,
                                clock_domain=ctx.get("clock", ""),
                                sig_cond=combined_cond,
                                condition_chain=full_chain,
                                ctx=edge_ctx,
                                source=ds,
                            )
                            if destination_selected:
                                mark_conditional_branch(edge)
                            _attach_procedural_ir(edge, rhs_expr)
                            result.edges.append(edge)
                else:
                    for rhs_name in rhs_signals:
                        if not rhs_name:
                            continue
                        bit_slice = trailing_bit_slice(rhs_name)
                        if rhs_name and not rhs_name[0].isalpha() and not rhs_name.startswith("_"):
                            sig_cond = ctx.get("condition", "")
                            result.edges.append(
                                h.edge_factory.make_edge(
                                    src=rhs_name,
                                    dst=dst_node_id,
                                    kind=EdgeKind.DRIVER,
                                    assign_type="nonblocking",
                                    bit_slice=bit_slice,
                                    expression=rhs_name,
                                    sig_cond=sig_cond,
                                    condition=sig_cond,
                                    condition_chain=[sig_cond] if sig_cond else [],
                                    ctx=ctx,
                                )
                            )
                        else:
                            src_node_id = f"{module_name}.{rhs_name}"
                            if src_node_id not in [n.id for n in result.nodes]:
                                result.nodes.append(
                                    TraceNode(
                                        id=src_node_id,
                                        name=rhs_name,
                                        module=module_name,
                                        kind=NodeKind.SIGNAL,
                                        width=(1, 0),
                                    )
                                )
                            # [V6.5] 结构化驱动源
                            ds = h.build_signal_source(rhs_name, rhs_expr, expr_str)
                            sig_cond = ctx.get("condition", "")
                            edge = h.edge_factory.make_edge(
                                src=src_node_id,
                                dst=dst_node_id,
                                kind=EdgeKind.DRIVER,
                                assign_type="nonblocking",
                                bit_slice=bit_slice,
                                expression=expr_str,
                                sig_cond=sig_cond,
                                condition=sig_cond,
                                condition_chain=[sig_cond] if sig_cond else [],
                                ctx=ctx,
                                source=ds,
                            )
                            _attach_procedural_ir(edge, rhs_expr)
                            result.edges.append(edge)

                # [NEW] CLOCK 边: always_ff 块内创建 clk -> dst (CLOCK) 边
                clock_signal = _scope_name(scope, ctx.get("clock", ""))
                if clock_signal:
                    clock_node_id = f"{module_name}.{clock_signal}"
                    if clock_node_id not in [n.id for n in result.nodes]:
                        result.nodes.append(
                            TraceNode(
                                id=clock_node_id,
                                name=clock_signal,
                                module=module_name,
                                kind=NodeKind.SIGNAL,
                                width=(1, 0),
                            )
                        )
                    result.edges.append(
                        h.edge_factory.make_edge(
                            src=clock_node_id,
                            dst=dst_node_id,
                            expression="",  # CLOCK 边无 expression
                            kind=EdgeKind.CLOCK,
                            assign_type="nonblocking",
                            clock_domain=clock_signal,
                            ctx=ctx,
                        )
                    )

                # [NEW] RESET 边: always_ff 块内创建 rst -> dst (RESET) 边
                reset_signal = _scope_name(scope, ctx.get("reset", ""))
                if reset_signal:
                    reset_node_id = f"{module_name}.{reset_signal}"
                    if reset_node_id not in [n.id for n in result.nodes]:
                        result.nodes.append(
                            TraceNode(
                                id=reset_node_id,
                                name=reset_signal,
                                module=module_name,
                                kind=NodeKind.SIGNAL,
                                width=(1, 0),
                            )
                        )
                    result.edges.append(
                        h.edge_factory.make_edge(
                            src=reset_node_id,
                            dst=dst_node_id,
                            expression="",  # RESET 边无 expression
                            kind=EdgeKind.RESET,
                            assign_type="nonblocking",
                            clock_domain=clock_signal,
                            ctx=ctx,
                        )
                    )


                # [Phase 7.3 / Fix A 2026-07-13] CONDITION-DRIVEN drivers
                # Bug: 在 if-else statement-level conditions 里,
                # q <= literal_only 会被简化为 `literal → q` 边,
                # 但 condition 里的信号 (e.g. cpu_state) 不会作为 driver 出现.
                # 修复: 从 ctx.effective_condition 提取所有信号名, 添加为 DRIVER 边
                # (kind=DRIVER 但带 sig_cond, 让 trace_fanin/dataflow 能找到完整 driver chain).
                _add_condition_drivers(
                    dst_node_id, ctx, module_name, result, h=h
)




    _attach_always_drivers(result, edge_start, resolved_by_dst)


def _add_condition_drivers(dst_node_id: str,
        ctx: dict,
        module_name: str,
        result, *, h: 'AlwaysHelpers') -> None:
    """[Phase 7.6 / Fix E.4 2026-7-14] Disabled: condition signals no longer
    added as DRIVER edges.

    ROOT CAUSE (user verified 2026-7-14):
    Fix A (2026-7-13) added cond signals as DRIVER edges.
    test_case_stmt / test_complex_conditions golden expects "drivers = RHS only":
      - case (sel) 2'b00: y=a;  → drivers = [a, b, 0], NOT sel
      - if (a) q<=b;            → drivers = [b],       NOT a
      - case (1'b1) a: y=1;     → drivers = [1, 0],   NOT a, b
    Fix A violates dataflow semantics: dataflow driver = the actual value
    expression (RHS), condition is only gating context (controlflow).

    REMEDIATION:
    1. condition signals do NOT enter driver list
    2. RHS extraction still produces drivers (test cases pass)
    3. condition still stored in sig_cond context (for controlflow queries)
    4. picorv32.trap trace_fanin improvement comes from more precise RHS
       extraction (separate fix)

    Keep Fix C/D/E.1 infrastructure: _collect_signals_from_ast,
    _is_sv_literal_token still available for controlflow/coverage analysis,
    just don't write DRIVER edges.
    """
    # [Phase 7.6 / Fix E.4] No-op: compute cond_signals for analysis but don't
    # write DRIVER edges. Tests want drivers = RHS only.
    cond_signals: set[str] = set()

    # AST extraction (Fix C/D infrastructure, not used for graph)
    ast_nodes: list = []
    cond_exprs_list = ctx.get("_cond_exprs") or []
    if isinstance(cond_exprs_list, list):
        ast_nodes.extend(cond_exprs_list)
    condition_ast = ctx.get("condition_ast")
    if condition_ast is not None:
        ast_nodes.append(condition_ast)

    for ast_node in ast_nodes:
        if ast_node is None:
            continue
        try:
            _collect_signals_from_ast(ast_node, cond_signals, h=h)
        except Exception as e:
            logger.warning("条件信号收集失败: %s", e)

    # Fallback string scan (Fix E.1 filter applied, but no DRIVER edge written)
    if not cond_signals:
        effective_cond = ctx.get("effective_condition", "")
        if effective_cond:
            current = ""
            for c in effective_cond:
                if c.isalnum() or c == "_":
                    current += c
                elif c == "[":
                    continue
                else:
                    if current and current not in ("0", "1"):
                        if not h.is_sv_literal_token(current):
                            cond_signals.add(current)
                    current = ""
            if current and current not in ("0", "1"):
                if not h.is_sv_literal_token(current):
                    cond_signals.add(current)

    # [Phase 7.6 / Fix E.4] DO NOT write DRIVER edges.
    # Original edge-creation loop removed. Tests expect drivers = RHS only.
    return
    _EXCLUDED_SYMBOL_KINDS = {
    "Parameter",        # parameter [2:0] cpu_state_trap = 3'd0;
    "EnumValue",       # enum value (same as Parameter effectively)
    "TypeParameter",    # type parameter
    "Specparam",        # specparam
    "Genvar",           # generate variable (compile-time)
    }




def _collect_signals_from_ast(ast_node, cond_signals, *, h: 'AlwaysHelpers'):
    """[Phase 7.5 / Fix D 2026-07-13] Traverse AST to extract NamedValueExpression,
    but skip Symbol kind = parameter/enum value (compile-time constants).

    Difference from _signal_visitor.get_all_signals(): this version checks
    symbol.kind to exclude Parameter/EnumValue/etc, keeping only real signals.
    """
    if ast_node is None:
        return

    # NamedValueExpression: simple variable reference
    if hasattr(ast_node, "symbol") and hasattr(ast_node, "kind"):
        sym = getattr(ast_node, "symbol", None)
        if sym is not None:
            # Check symbol kind - skip parameters/enum values
            sym_kind = getattr(sym, "kind", None)
            sym_kind_name = str(sym_kind).split(".")[-1] if sym_kind else ""
            if sym_kind_name in _EXCLUDED_SYMBOL_KINDS:
                return  # Skip this NamedValue, don't recurse
            # Real signal - extract name
            try:
                name = sym.name
            except (UnicodeDecodeError, TypeError, Exception):
                name = None
            if name:
                name = name.strip() if isinstance(name, str) else str(name)
                if _is_valid_signal_name(name, h=h):
                    # Strip bit select suffix [..]
                    if "[" in name:
                        name = name.split("[", 1)[0]
                    if name and _is_valid_signal_name(name, h=h):
                        cond_signals.add(name)
            return  # NamedValue, no need to recurse

    # Recurse into child nodes
    for attr in ("left", "right", "value", "operand", "operand0", "operand1",
                 "expression", "expr", "elements", "operands", "args", "arguments"):
        child = getattr(ast_node, attr, None)
        if child is None:
            continue
        if isinstance(child, list):
            for c in child:
                if c is not None:
                    _collect_signals_from_ast(c, cond_signals, h=h)
        else:
            _collect_signals_from_ast(child, cond_signals, h=h)



def _is_valid_signal_name(name, *, h: 'AlwaysHelpers'):
    """Check if looks like a valid SV identifier (exclude AST noise and literals)"""
    if not name or len(name) < 2:
        return False
    if not (name[0].isalpha() or name[0] == "_"):
        return False
    if not all(c.isalnum() or c == "_" for c in name):
        return False
    if name.isdigit() or name in ("0", "1"):
        return False
    if "'" in name:  # SystemVerilog literal like "2'b10"
        return False
    return True



def _collect_stmts_with_context(n, ctx=None, *, h: 'AlwaysHelpers', genvar_ctx: dict | None = None) -> list[tuple[Any, dict[str, str], Any]]:
    """[V6.9] 用 semantic API 收集 always 块中的语句和 clock context。

    不再依赖已删除的 StatementCollectorVisitor。
    从 syntax AST 获取 clock/reset 信号和 if/case 脉络，
    并用 semantic adapter 获取语句列表。

    [#8 2026-08-28] genvar_ctx: generate-for 内展开的 always 块的
    {genvar_name: entry.arrayIndex} 上下文 (e.g. {'i': 0})。注入每条返回
    item 的 ctx["_genvar"], 供 _create_always_edges 做 lhs genvar substitute。
    """
    if ctx is None:
        ctx = {}

    # 1. 从语义关系提取 reset，再排除 reset 事件后提取 clock；
    #    event-list 顺序不能决定角色。
    reset = _extract_reset_from_always(n, h=h)
    clock = _extract_clock_from_always(
        n, h=h, exclude={reset} if reset else None)
    if clock:
        ctx["clock"] = clock
    if reset:
        ctx["reset"] = reset

    # 2. 从 syntax 层获取语句体 (带条件信息)
    items = _get_always_body_items(n, h=h)
    if not items:
        return items

    # 3. 处理条件脉络（if/case 等）
    #    _flatten_assignments 现在返回 (expr, cond_chain) 或 (expr, cond_chain, leaf_name) 元组
    #    cond_chain 是 list[str] (V7.0), 旧版 cond_str 是字符串
    #    leaf_name != None 表示 ternary 展开后的 leaf 信号（覆盖 rhs 信号提取）
    #    每个 item 带有自己的条件
    result = []
    for item in items:
        if isinstance(item, tuple) and len(item) >= 2:
            expr_node, cond_or_chain = item[0], item[1]
            leaf_name = item[2] if len(item) >= 3 else None
            item_ctx = dict(ctx)  # copy base ctx
            if genvar_ctx:
                item_ctx["_genvar"] = dict(genvar_ctx)
            if isinstance(cond_or_chain, list):
                # [V7.0] condition_chain: list[str]
                item_ctx["condition_chain"] = list(cond_or_chain)
                item_ctx["condition"] = " && ".join(cond_or_chain) if cond_or_chain else ""
            elif cond_or_chain:
                # 旧接口: 字符串 (向后兼容)
                item_ctx["condition"] = cond_or_chain
                item_ctx["condition_chain"] = [cond_or_chain] if " && " not in cond_or_chain else cond_or_chain.split(" && ")
            # [Plan F3-pre 2026-08-13] 回填 condition_ast: 从条件链反查 AST,
            # 取最内层 (最后一个) 条件对应的 AST 节点。修复 graph_builder
            # condition_ast 填充链路断裂 (48 条条件边全 None 的根因).
            chain = item_ctx.get("condition_chain") or []
            cond_ast = None
            for c in reversed(chain):
                ast_node = h.cond_ast_by_str.get(c)
                if ast_node is not None:
                    cond_ast = ast_node
                    break
            if cond_ast is not None:
                item_ctx["condition_ast"] = cond_ast
            if leaf_name:
                item_ctx["leaf_name"] = leaf_name
            if getattr(expr_node, "kind", None) == ExpressionKind.Assignment:
                try:
                    loc = h.adapter.get_source_location(expr_node)
                    if loc[0]:
                        from ..assignment_source import disk_line
                        item_ctx["source_location"] = (
                            loc[0], disk_line(h.adapter, loc[0], loc[1]), loc[2])
                except Exception as e:
                    logger.debug("assignment source location failed: %s", e)
            result.append((expr_node, item_ctx, None))
        else:
            result.append((item, ctx, None))

    return result




def _expr_leaf_name(node, h) -> str:
    sym = getattr(node, "symbol", None)
    if sym is None:
        return ""
    raw = getattr(node, "syntax", None)
    sig = h.get_signal(node) if raw is not None else ""
    if not sig:
        sig = getattr(sym, "name", "") or ""
    return str(sig).rsplit(".", 1)[-1].split("[", 1)[0]


def _expr_children(node):
    for attr in ("operand", "left", "right", "value"):
        child = getattr(node, attr, None)
        if child is not None and child is not node:
            yield child


def _expr_signal_names(expr, h) -> set[str]:
    """Collect signal leaves from a semantic condition expression (no text)."""
    names: set[str] = set()
    if expr is None:
        return names

    def walk(node) -> None:
        if node is None:
            return
        leaf = _expr_leaf_name(node, h)
        if leaf:
            names.add(leaf)
        for child in _expr_children(node):
            walk(child)

    walk(expr)
    return names


def _apply_unary_polarity(expr, h, out: dict[str, set[bool]]) -> bool:
    if "Unary" not in str(getattr(expr, "kind", "")):
        return False
    if getattr(expr, "op", None) not in (
            UnaryOperator.LogicalNot, UnaryOperator.BitwiseNot):
        return False
    operand = getattr(expr, "operand", None)
    sub = _expr_leaf_name(operand, h) if operand is not None else ""
    if not sub:
        return False
    out.setdefault(sub, set()).add(False)
    return True


def _equality_polarity(expr, h, out: dict[str, set[bool]]) -> None:
    op = str(getattr(expr, "op", "")).lower()
    left, right = getattr(expr, "left", None), getattr(expr, "right", None)
    target = _expr_leaf_name(left, h) or _expr_leaf_name(right, h)
    lit = str(getattr(right, "constant", "") or "")
    negated = "inequality" in op
    if not target:
        return
    if lit in ("1'b0", "0", "'0"):
        out.setdefault(target, set()).add(negated)
    elif lit in ("1'b1", "1", "'1"):
        out.setdefault(target, set()).add(not negated)


def _binary_polarities(expr, h, out: dict[str, set[bool]]) -> None:
    op = str(getattr(expr, "op", "")).lower()
    if "and" in op:
        _expr_polarities(getattr(expr, "left", None), h, out)
        _expr_polarities(getattr(expr, "right", None), h, out)
    elif "equality" in op or "inequality" in op:
        _equality_polarity(expr, h, out)


def _expr_polarities(expr, h, out: dict[str, set[bool]]) -> None:
    """Collect (signal -> asserted-high/low) from a semantic guard expression."""
    if expr is None or _apply_unary_polarity(expr, h, out):
        return
    leaf = _expr_leaf_name(expr, h)
    if leaf:
        out.setdefault(leaf, set()).add(True)
        return
    if "Binary" in str(getattr(expr, "kind", "")):
        _binary_polarities(expr, h, out)


def _guard_polarities(n, h) -> dict[str, set[bool]]:
    """Signals and asserted polarity in conditional predicates."""
    out: dict[str, set[bool]] = {}
    body = getattr(n, "body", None)
    if body is None or not hasattr(body, "visit"):
        return out

    def visit(node) -> bool:
        if "Conditional" in str(getattr(node, "kind", "")):
            try:
                conditions = list(getattr(node, "conditions", ()) or ())
            except TypeError:
                conditions = []
            for cond in conditions:
                _expr_polarities(getattr(cond, "expr", None), h, out)
        return True

    try:
        body.visit(visit)
    except Exception as e:
        logger.debug("semantic reset guard walk failed: %s", e)
    return out


def _event_signal(evt, h) -> tuple[str, str]:
    expr = getattr(evt, "expr", None) or getattr(evt, "expression", None)
    if expr is None:
        return "", ""
    sig = h.get_signal(expr) or ""
    leaf = str(sig).rsplit(".", 1)[-1].split("[", 1)[0]
    edge = str(getattr(evt, "edge", ""))
    return leaf, edge


def _extract_reset_from_always(n, *, h: 'AlwaysHelpers') -> str:
    """Reset from semantic relation: event signal must appear in a guard.

    Async reset identity is accepted only when exactly one event-control
    signal is referenced by a conditional predicate. Sync reset, unguarded
    resets, and ambiguous multi-clock/reset event lists return "" (unknown).
    No signal-name substring is used.
    """
    body = getattr(n, "body", None)
    timing = getattr(body, "timing", None) if body else None
    events = list(getattr(timing, "events", ()) or ()) if timing else []
    if not events:
        syntax = getattr(n, "syntax", None)
        tc = getattr(syntax, "timingControl", None) if syntax else None
        events = list(getattr(tc, "events", ()) or ()) if tc else []
    if not events:
        return ""

    guard_polarities = _guard_polarities(n, h)
    if not guard_polarities:
        return ""
    candidates = []
    for evt in events:
        leaf, edge = _event_signal(evt, h)
        polarities = guard_polarities.get(leaf, set())
        expected = (False if "NegEdge" in edge
                    else True if "PosEdge" in edge else None)
        if expected is not None and expected in polarities:
            candidates.append(leaf)
    # Ambiguous (clock and reset both appear in guards) => unknown.
    unique = list(dict.fromkeys(candidates))
    if len(unique) != 1:
        return ""
    return unique[0]


def _get_always_body_items(n, *, h: 'AlwaysHelpers') -> list:
    """[V6.9] 从 semantic AST 获取 flat assignment expressions。

    全部使用 semantic AST (StatementKind/ExpressionKind)。

    - always @(posedge clk): ProceduralBlock.body = TimedStatement → .stmt
    - initial:           ProceduralBlock.body = ExpressionStatement / BlockStatement
    - always_comb:       ProceduralBlock.body = BlockStatement / ExpressionStatement
    """
    sem_body = getattr(n, "body", None)
    if sem_body is None:
        return []

    kind = getattr(sem_body, "kind", None)
    # TimedStatement: unwrap timing wrapper
    if kind == StatementKind.Timed:
        inner = getattr(sem_body, "stmt", None) or getattr(sem_body, "statement", None)
        if inner is None:
            return []
        sem_body = inner

    items = []
    h.flatten_semantic(sem_body, items)
    return items
