# ==============================================================================
# extractors/assign_extractor.py - continuous assign 语句 driver 边提取
#
# [ARCHITECTURE_TODOLIST #1 Step 4 2026-08-28]
# 从 driver_extractor.py 拆出 assign phase 全部 5 个方法 + 2 个专属 helper (580 行):
#   - _create_assign_edges              (25 行) 主入口, 4-way dispatch
#   - _handle_concat_assign             (90 行) 5a: Concatenation 拼接赋值
#   - _handle_call_assign               (27 行) 5b: RHS 是 CallExpression
#   - _handle_binary_invocation_assign  (26 行) 5c: Binary 含 Invocation
#   - _handle_normal_assign            (329 行) 5d: 其他 (最大, 见下方 TODO)
#   - _extract_assign_lr                (14 行) assign 专属: 解包 .left/.right
#   - _extract_ternary_condition        (69 行) assign 专属: 三元条件提取
#
# ── 为什么用 AssignHelpers 打包而不是逐个传 Callable ────────────────────────
# 本模块依赖 driver_extractor 的 13 个共享 helper。Step 1+2/3b 只需 2-6 个,
# 直接做关键字参数即可; 到 13 个时逐个传会让每个 handler 签名膨胀到 15 行,
# 且 handler 之间互调要层层转发 —— 比拆分前更难读, 违背"函数应简洁"。
#
# 故打包成 AssignHelpers (dataclass): 调用方构造一次, 内部统一 h.xxx 访问。
# 这些 helper 仍**留在 driver_extractor**, 因为它们是全文件共享基础设施
# (_get_signal 33 处调用; _parse_assign / _expr_is_compile_time /
#  _filter_signal_conditions_by_module / _build_signal_source 被
#  _create_always_edges 共用 —— 属 Step 6 范围, 不能提前搬走)。
#
# ── 行为契约 (必须 1:1 跟原方法一致, 测试保护) ──────────────────────────────
# - dispatch 顺序必须是 concat → call → binary_invocation → normal (短路 return True)
# - 每个 assign 独立取 genvar_ctx (generate-for 内 acc[i+1] 需 substitute i → N)
# - 所有边 assign_type="continuous", kind=EdgeKind.DRIVER
# - _handle_normal_assign 内 ScopedName (tb.data) 要建 instance 路径上所有父节点
#
# ── TODO (不在 Step 4 范围) ─────────────────────────────────────────────────
# _handle_normal_assign 有 329 行, 远超 AGENTS.md 的 ~50 行阈值。内部有 4 个
# 清晰分段 (ScopedName 处理 / wrapper unwrap / conditional fallback / expr tree),
# 可进一步拆成子函数。但那是**行为重构**, 与本次"搬文件"混在一个 commit 会
# 难以归因回归。已单独记录, 建议 Step 4b 处理。
# ==============================================================================
import logging
from dataclasses import dataclass, replace
from typing import Any, Callable

from ..ast_utils import kind_matches, unwrap
from ..graph.conditional_branch import destination_is_selected, mark_conditional_branch
from ..graph.endpoints import RepeatRef
from ..graph.models import EdgeKind, NodeKind, TraceNode
from ..semantic.driver_contract import DriverRef, ResolvedDriver, attach_resolved_driver
from ..semantic.layout_resolver import (
    STATUS_NOT_DECLARED,
    apply_port_layout,
    apply_ref_layout,
    port_layout,
    repair_known_layout,
    signal_layout,
)
from ..semantic.scope_resolver import RefMeta, ScopeContext, resolve_expr
from ._common import (
    conditional_core,
    system_cast_name,
    ternary_arm_conditions,
    ternary_branch_signals,
    ternary_constant_branches,
    trailing_bit_slice,
)

logger = logging.getLogger(__name__)


@dataclass
class AssignHelpers:
    """[Step 4 2026-08-28] driver_extractor 共享 helper 的注入包.

    由 DriverExtractor._create_assign_edges 薄壳构造并传入。
    字段名去掉了原方法的下划线前缀 (self._get_signal → h.get_signal)。
    """

    adapter: Any
    store_expr_tree: Callable
    get_signal: Callable
    get_all_signals: Callable
    get_all_real_signals: Callable
    build_signal_source: Callable
    append_edge: Callable
    handle_invocation: Callable
    find_invocations: Callable
    parse_assign: Callable
    expr_is_compile_time: Callable
    filter_compile_time_signal_names: Callable
    filter_signal_conditions_by_module: Callable
    signal_visitor: Any = None
    edge_factory: Any = None


def _assignment_location(assign, h):
    from ..assignment_source import assignment_source_location
    return assignment_source_location(h.adapter, assign)


def _single_lhs_ref(lhs, ctx) -> DriverRef | None:
    """Return the one resolved LHS ref, or None for concat/unsupported LHS."""
    if lhs is None:
        return None
    resolved = resolve_expr(lhs, ctx)
    if len(resolved.ref_meta) != 1:
        return None
    return DriverRef.from_meta(resolved.ref_meta[0])


def _replication_ref(rhs_expr, ctx):
    # Assignment context may wrap a width-mismatched replication in an
    # implicit Conversion (wider/truncated destination).  The conversion is
    # transparent for identity; explicit signed/unsigned casts stay Calls and
    # are refused here until they get their own policy.
    rhs_expr = unwrap(rhs_expr)
    if not kind_matches(rhs_expr, "Replication"):
        return None
    concat = getattr(rhs_expr, "concat", None)
    operands = getattr(concat, "operands", None) or []
    if len(operands) != 1:
        return None
    operand = unwrap(operands[0])
    if not kind_matches(operand, "NamedValue", "IdentifierName",
                        "RangeSelect", "ElementSelect"):
        return None
    resolved = resolve_expr(operand, ctx)
    if len(resolved.ref_meta) != 1:
        return None
    ref = resolved.ref_meta[0]
    if ref.dynamic or ref.array_element:
        return None
    # A whole multidimensional packed value has no flat bit identity yet; its
    # RefMeta width is only the outer dimension, so binding a repeat would
    # silently build the wrong number of bits.  Explicit element/range selects
    # (select is not None) keep their declared selection.
    if getattr(ref, "packed_dims", 1) > 1 and ref.select is None:
        return None
    return ref


def _repeat_bounds(ref, result):
    if ref.select is not None:
        msb = getattr(ref.select, "msb", None)
        lsb = getattr(ref.select, "lsb", None)
        return (msb, lsb) if msb is not None and lsb is not None else None
    if ref.width is not None:
        return int(ref.width[0]), int(ref.width[1])
    node = next((n for n in result.nodes if n.id == ref.id), None)
    width = getattr(node, "width", None)
    if not isinstance(width, (tuple, list)) or len(width) < 2:
        return None
    return int(width[0]), int(width[1])


def _repeat_count(rhs_expr):
    rhs_expr = unwrap(rhs_expr)
    count = getattr(getattr(rhs_expr, "count", None), "value", None)
    try:
        repeat = int(count)
    except (TypeError, ValueError):
        return None
    return repeat if repeat >= 1 else None


def _replication_endpoint(rhs_expr, resolved, result, ctx):
    ref = _replication_ref(rhs_expr, ctx)
    if ref is None:
        return None
    bounds = _repeat_bounds(ref, result)
    repeat = _repeat_count(rhs_expr)
    if bounds is None or repeat is None:
        return None
    return RepeatRef(ref.base_id or ref.id, bounds[0], bounds[1], repeat)


def _driver_for_edge(edge, ref, resolved, dst_ref, segments=()):
    """Build (driver, src_ref) for one edge; None = not attributable."""
    if ref is not None:
        src_ref = DriverRef.from_meta(ref)
        driver = ResolvedDriver(
            dst=edge.dst, dst_ref=dst_ref, refs=(src_ref,),
            condition=edge.condition, source_text=resolved.source_text,
            direct_copy=resolved.direct, segments=segments,
        )
        return driver, src_ref
    if edge.src in resolved.constants:
        driver = ResolvedDriver(
            dst=edge.dst, dst_ref=dst_ref, constants=(edge.src,),
            condition=edge.condition, source_text=resolved.source_text,
            direct_copy=True, segments=segments)
        return driver, None
    return None


def _edge_resolved_ref(edge, meta, resolved, result):
    ref = meta.get(edge.src)
    if ref is not None:
        return ref
    candidates = [m for m in resolved.ref_meta
                  if m.dynamic and m.array_element
                  and m.base_id == edge.src and m.id != edge.src]
    if len(candidates) != 1:
        return None
    ref = candidates[0]
    edge.src = ref.id
    existing = _existing_node(result, ref.id)
    if existing is None:
        result.nodes.append(TraceNode(
            id=ref.id, name=ref.id, module=result.nodes[0].module
            if result.nodes else "", kind=NodeKind.SIGNAL, width=ref.width,
            is_signed=ref.signed))
    else:
        repair_known_layout(existing, ref.width, ref.signed)
    return ref


_RETARGETABLE_SELECT_KINDS = frozenset({"bit", "range"})


def _select_is_concretely_retargetable(dst_ref) -> bool:
    """The resolved LHS select is a concrete numeric bit/range."""
    select = getattr(dst_ref, "select", None)
    if not select or len(select) < 3:
        return False
    if select[0] not in _RETARGETABLE_SELECT_KINDS:
        return False
    return isinstance(select[1], int) and isinstance(select[2], int)


def _retargetable_resolved_id(edge, driver, dst_ref):
    """P222 A07: the concrete destination id a driver edge may be moved to.

    Only the audited class is retargetable: the RHS is unresolved (driver
    carries an ``unsupported`` reason), the resolved LHS select is concrete
    numeric, the resolved id differs from the raw id, and it is not a
    synthesized child of an already-concrete destination.  A literal-RHS
    assignment (``y[P]=a[4]``) resolves its driver and therefore keeps its
    already-correct typed child; a symbolic range (``select=('range',None,2)``)
    is never retargetable.
    """
    if driver is None or dst_ref is None:
        return None
    if not getattr(driver, "unsupported", ""):
        return None
    if not _select_is_concretely_retargetable(dst_ref):
        return None
    resolved_id = getattr(dst_ref, "id", "")
    if not resolved_id or resolved_id == edge.dst:
        return None
    # A synthesized child of an already-concrete destination (e.g. a concat
    # per-bit edge ``top.z[7:4][0]``) already belongs to that destination;
    # never move it up onto the parent (that would duplicate slice edges).
    if edge.dst[:len(resolved_id) + 1] == resolved_id + "[":
        return None
    return resolved_id


def _drop_orphan_node(result, node_id) -> None:
    """Remove a placeholder destination that no edge references any more."""
    if any(e.src == node_id or e.dst == node_id for e in result.edges):
        return
    # A surviving child (``node.parent == node_id``) keeps the node alive even
    # when no edge mentions it (P222 B22); dropping it would orphan the parent ref.
    if any(getattr(n, "parent", None) == node_id for n in result.nodes):
        return
    result.nodes[:] = [n for n in result.nodes if n.id != node_id]


def _retarget_resolved_destination(edge, driver, dst_ref, result, module_name):
    """P222 A07: move an unresolved-RHS DRIVER edge to its typed destination."""
    resolved_id = _retargetable_resolved_id(edge, driver, dst_ref)
    if resolved_id is None:
        return None
    if not any(n.id == resolved_id for n in result.nodes):
        result.nodes.append(TraceNode(
            id=resolved_id, name=_relative_id(resolved_id, module_name),
            module=module_name, kind=NodeKind.SIGNAL,
            width=tuple(dst_ref.width) if dst_ref.width else None,
            is_signed=dst_ref.signed))
    return replace(driver, dst=resolved_id)


def _attach_driver_contract(assign, module, module_name, genvar_ctx,
                           result, start: int, *, h) -> None:
    """Attach ResolvedDriver metadata to existing assign edges.

    Endpoint writing belongs to EndpointBinder (P215.2.3). This function
    only attaches the semantic driver used by that pass.
    """
    lhs, rhs_expr = _extract_assign_lr(assign)
    if rhs_expr is None:
        return
    ctx = ScopeContext.from_legacy_ctx(module_name, genvar_ctx, module)
    resolved = resolve_expr(rhs_expr, ctx)
    dst_ref = _single_lhs_ref(lhs, ctx)
    repeat = _replication_endpoint(rhs_expr, resolved, result, ctx)
    segments = ({"kind": "repeat", "base_id": repeat.signal_id,
                 "msb": repeat.msb, "lsb": repeat.lsb,
                 "count": repeat.count},) if repeat is not None else ()
    meta = {m.id: m for m in resolved.ref_meta}
    for edge in result.edges[start:]:
        if edge.kind != EdgeKind.DRIVER:
            continue
        ref = _edge_resolved_ref(edge, meta, resolved, result)
        built = _driver_for_edge(edge, ref, resolved, dst_ref, segments)
        if built is not None:
            driver, _src_ref = built
            if driver.dst_ref is None:
                driver = ResolvedDriver(
                    dst=driver.dst, refs=driver.refs,
                    constants=driver.constants,
                    condition=driver.condition,
                    source_text=driver.source_text,
                    direct_copy=driver.direct_copy,
                    unsupported="lhs_not_single_ref",
                    segments=driver.segments)
        elif repeat is not None:
            driver = ResolvedDriver(
                dst=edge.dst, dst_ref=dst_ref, condition=edge.condition,
                source_text=resolved.source_text, segments=segments)
        else:
            driver = ResolvedDriver(
                dst=edge.dst, dst_ref=dst_ref, condition=edge.condition,
                source_text=resolved.source_text,
                unsupported="unresolved_source")
        retargeted = _retarget_resolved_destination(
            edge, driver, dst_ref, result, module_name)
        if retargeted is not None:
            old_dst = edge.dst
            if edge.extra is None:
                edge.extra = {}
            edge.extra["retargeted_from"] = old_dst
            edge.dst = retargeted.dst
            driver = retargeted
            _drop_orphan_node(result, old_dst)
        attach_resolved_driver(edge, driver)


def _apply_assignment_location(result, start: int, location) -> None:
    if location is None:
        return
    from ..graph.models import EdgeKind
    for edge in result.edges[start:]:
        if edge.kind == EdgeKind.DRIVER and edge.source_location is None:
            edge.source_location = location


def create_assign_edges(module, result, module_name, *, h: 'AssignHelpers'):
    """[REFACTOR 2026-06-26] 处理所有 continuous assign 语句.

    4 sub-phase dispatch:
    - 5a: _handle_concat_assign (LHS/RHS 是 Concatenation)
    - 5b: _handle_call_assign (RHS 是 CallExpression)
    - 5c: _handle_binary_invocation_assign (Binary 含 Invocation)
    - 5d: _handle_normal_assign (其他)
    """
    for assign in h.adapter.get_assignments(module):
        # [G1 iter_038] Plan F1: 从 assign 拿 genvar_ctx (generate for 内的 iteration)
        #   gen_accum[1] → ctx={'i': 1}, acc[i+1] RHS 里 'i' substitute 成 '1'
        try:
            genvar_ctx = h.adapter.get_genvar_context(assign) or {}
        except Exception:
            genvar_ctx = {}
        raw_lhs, raw_rhs = _extract_assign_lr(assign)
        start = len(result.edges)
        handled = _handle_concat_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx, h=h)
        if not handled:
            handled = _handle_call_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx, h=h)
        if not handled:
            handled = _handle_binary_invocation_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx, h=h)
        if not handled:
            _handle_normal_assign(assign, module, result, module_name, genvar_ctx, h=h)
        _attach_driver_contract(assign, module, module_name, genvar_ctx,
                                result, start, h=h)
        _apply_assignment_location(result, start, _assignment_location(assign, h))



def _concat_roots(raw_lhs, raw_rhs):
    from ..expression_builder import build_expr

    def _unwrap(expr):
        while expr.op == "Cast" and expr.children:
            expr = expr.children[0]
        return expr

    return _unwrap(build_expr(raw_lhs)), _unwrap(build_expr(raw_rhs))


def _handle_concat_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx: dict | None = None, *, h: 'AssignHelpers') -> bool:
    """[REFACTOR 2026-06-26] 5a: 处理 Concatenation 拼接赋值. 处理了 return True (已 dispatch), 否则 False."""
    if raw_lhs is None or raw_rhs is None:
        return False
    lhs_ir, rhs_ir = _concat_roots(raw_lhs, raw_rhs)
    if lhs_ir.op == "Concat" and rhs_ir.op != "Concat":
        # A function-call RHS has no concat IR layout and stays the P215.3.3c
        # synthetic placeholder boundary (handled by _handle_call_assign).
        if rhs_ir.op == "Call":
            return False
        from .concat_materialize import materialize_concat_lhs_nonconcat
        if materialize_concat_lhs_nonconcat(raw_lhs, raw_rhs, module_name, result):
            return True
        # incompatible/dynamic LHS concat: explicit unknown, no fabrication.
        # Keep declared destination identities but mark them refused so a bit
        # query maps to unresolved_layout (never a synthetic exact node).
        for op in (getattr(raw_lhs, "operands", None)
                   or getattr(raw_lhs, "expressions", None) or ()):
            name = h.get_signal(op) if not isinstance(op, str) else None
            if not name:
                continue
            dst_id = f"{module_name}.{name}"
            width, signed = _declared_layout(h, module, name)
            _install_destination_node(result, dst_id, name, module_name,
                                      width, signed,
                                      preserve_existing=False)
            node = _existing_node(result, dst_id)
            if node is not None:
                node.extra["layout_source"] = "unknown"
        result.unknowns.append({
            "kind": "concat_layout", "module": module_name,
            "lhs": str(raw_lhs), "rhs": str(raw_rhs),
            "reason": "concat LHS width mismatch/dynamic/unsupported",
        })
        return True
    if lhs_ir.op != "Concat" or rhs_ir.op != "Concat":
        return False
    # 提取 LHS 拼接中的所有位选信号
    lhs_elements = []
    lhs_operands = getattr(raw_lhs, "operands", None) or getattr(raw_lhs, "expressions", None)
    if lhs_operands and hasattr(lhs_operands, "__iter__") and not isinstance(lhs_operands, str):
        for op in lhs_operands:
            op_kind = getattr(op, "kind", None)
            if not op_kind or "Token" in str(op_kind):
                continue
            if "ElementSelect" in str(op_kind) or "RangeSelect" in str(op_kind):
                name = h.get_signal(op)
                if name:
                    lhs_elements.append(name)
            elif "Identifier" in str(op_kind) or "NamedValue" in str(op_kind):
                name = h.get_signal(op)
                if name:
                    lhs_elements.append(name)

    # 提取 RHS 拼接中的所有信号
    # [FIX 2026-06-26] 当 LHS 是 concat 但 RHS 不是 (e.g. CallExpression),
    # return False 让 _handle_call_assign 接着处理 (跟原代码 if-elif chain 行为一致)
    # [P198.4] typed bit-layout pairing. Only use it when both sides have
    # known widths and identical total width; otherwise fall through to the
    # legacy path (which is explicitly tracked as debt until P198.7).
    from ..concat_layout import pair, signal_part

    def _suffix(rng):
        if rng is None:
            return ""
        if rng[0] == rng[1]:
            return f"[{rng[0]}]"
        return f"[{rng[0]}:{rng[1]}]"

    layout = pair(lhs_ir, rhs_ir)
    if layout is not None:
        for item in layout:
            lhs_part = signal_part(item.lhs.expr)
            rhs_part = signal_part(item.rhs.expr)
            if lhs_part is None or rhs_part is None:
                result.unknowns.append({
                    "kind": "concat_segment_unknown",
                    "module": module_name,
                    "lhs": str(item.lhs.expr.to_dict()),
                    "rhs": str(item.rhs.expr.to_dict()),
                    "reason": item.lhs.expr.reason or item.rhs.expr.reason
                    or "unsupported concat segment",
                })
                continue
            lhs_base, lhs_range = lhs_part
            rhs_base, rhs_range = rhs_part
            lhs_name = lhs_base + _suffix(lhs_range)
            rhs_name = rhs_base + _suffix(rhs_range)
            dst_id = f"{module_name}.{lhs_name}"
            src_id = f"{module_name}.{rhs_name}"
            for nid, name, width in ((dst_id, lhs_name, item.lhs.width),
                                     (src_id, rhs_name, item.rhs.width)):
                if nid not in [n.id for n in result.nodes]:
                    result.nodes.append(TraceNode(
                        id=nid, name=name, module=module_name,
                        kind=NodeKind.SIGNAL, width=(width - 1, 0)))
            h.append_edge(result, src=src_id, dst=dst_id,
                          kind=EdgeKind.DRIVER, assign_type="continuous",
                          expression="")
        from .concat_materialize import materialize_concat_pair
        materialize_concat_pair(raw_lhs, raw_rhs, module_name, result)
        if raw_lhs is not None:
            lst = h.get_signal(raw_lhs)
            if lst and raw_rhs is not None:
                h.store_expr_tree(lst, raw_rhs, module_name, result, genvar_ctx=genvar_ctx)
        return True
    # [P198.4] No valid layout: explicit unknown, never legacy leaf zip.
    result.unknowns.append({
        "kind": "concat_layout",
        "module": module_name,
        "lhs": str(raw_lhs),
        "rhs": str(raw_rhs),
        "reason": "width mismatch, dynamic select, or unsupported concat segment",
    })
    return True
    # Legacy leaf-zip path is intentionally unreachable; kept below only as
    # historical reference until P198.6 removes it.
    rhs_signals = []
    rhs_operands = getattr(raw_rhs, "operands", None) or getattr(raw_rhs, "expressions", None)
    if rhs_operands and hasattr(rhs_operands, "__iter__") and not isinstance(rhs_operands, str):
        for op in rhs_operands:
            op_kind = getattr(op, "kind", None)
            if not op_kind or "Token" in str(op_kind):
                continue
            signals = h.get_all_signals(op)
            if signals:
                rhs_signals.extend(signals)

    # 为 LHS 的每个元素创建节点 (即使 RHS 对应位置是常量, 节点也要存在)
    for lhs_name in lhs_elements:
        dst_node_id = f"{module_name}.{lhs_name}"
        if dst_node_id not in [n.id for n in result.nodes]:
            result.nodes.append(
                TraceNode(
                    id=dst_node_id,
                    name=lhs_name,
                    module=module_name,
                    kind=NodeKind.SIGNAL,
                    width=None,
                )
            )

    # [iter_101] 缺陷 C 修复: LHS/RHS 拼接按**位置**对齐映射 (zip).
    # 原实现是嵌套循环 (对每个 lhs 元素遍历全部 rhs_signals) = 笛卡尔积 —
    # `{y_hi, y_lo} = {a, b}` 产生 4 条边 (a→y_hi, a→y_lo, b→y_hi, b→y_lo),
    # 位置对应关系 (a→y_hi, b→y_lo) 丢失. 修复后 rhs_signals[i]→lhs_elements[i].
    for lhs_name, rhs_sig in zip(lhs_elements, rhs_signals, strict=False):
        dst_node_id = f"{module_name}.{lhs_name}"
        if rhs_sig and not rhs_sig[0].isalpha() and not rhs_sig.startswith("_"):
            # [V4] factory 统一入口 (常量路径, src 是字面量字符串)
            h.append_edge(
                result,
                src=rhs_sig,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
            )
        else:
            src_node_id = f"{module_name}.{rhs_sig}"
            if src_node_id not in [n.id for n in result.nodes]:
                result.nodes.append(
                    TraceNode(
                        id=src_node_id,
                        name=rhs_sig,
                        module=module_name,
                        kind=NodeKind.SIGNAL,
                        width=None,
                    )
                )
            # [V4] factory 统一入口
            h.append_edge(
                result,
                src=src_node_id,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
            )
    # [REFACTOR 2026-08-07 A计划] 拼接赋值: assign y = {a, b};
    # raw_rhs 是 Concat semantic 节点，.syntax 构建 Concat 树
    if raw_lhs is not None:
        lst = h.get_signal(raw_lhs)
        if lst and raw_rhs is not None:
            h.store_expr_tree(lst, raw_rhs, module_name, result, genvar_ctx=genvar_ctx)
    return True



def _is_whole_declaration_destination(raw_lhs, lhs: str, result, module_name: str) -> bool:
    """True when ``lhs`` is one whole non-port declaration (P215.3.3c claim).

    Bool-only by design: the caller keeps its existing per-handler placeholder
    policy for the non-claimed shapes (selected/element/port/concat), so no
    distinct reason enum is threaded. A ``lhs`` with a trailing select is
    rejected via the shared ``trailing_bit_slice`` helper (same boundary 5d
    uses) as a defense against a select-shaped canonical name.
    """
    if not lhs or raw_lhs is None:
        return False
    if trailing_bit_slice(lhs):
        return False
    if kind_matches(raw_lhs, "Concatenation", "AssignmentPattern"):
        return False
    if kind_matches(raw_lhs, "RangeSelect", "ElementSelect"):
        return False
    existing = _existing_node(result, f"{module_name}.{lhs}")
    if existing is not None and getattr(existing, "is_port", False):
        return False
    return True


def _handle_call_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx: dict | None = None, *, h: 'AssignHelpers') -> bool:
    """[REFACTOR 2026-06-26] 5b: 处理 RHS 是 CallExpression (函数调用)."""
    if not (raw_rhs and hasattr(raw_rhs, "kind") and "Call" in str(raw_rhs.kind)):
        return False
    if system_cast_name(raw_rhs) is not None:
        return False  # value conversion, not a user function invocation
    # 5b destination identity/layout: same canonical path as normal assign 5d.
    lhs_name, _rhs, _rhs_expr, _dst = _prepare_lhs_and_dst(
        assign, module, result, module_name, genvar_ctx, h=h,
        call_destination=True, raw_lhs=raw_lhs)
    # 调用 _handle_invocation,传入 lhs_name 作为目标
    h.handle_invocation(raw_rhs, {}, module, module_name, result, lhs_name)
    # [REFACTOR 2026-08-07 A计划] 函数调用赋值: assign y = func(a,b);
    if lhs_name and raw_rhs is not None:
        h.store_expr_tree(lhs_name, raw_rhs, module_name, result, genvar_ctx=genvar_ctx)
    return True



def _handle_binary_invocation_assign(assign, raw_lhs, raw_rhs, module, result, module_name, genvar_ctx: dict | None = None, *, h: 'AssignHelpers') -> bool:
    """5c: 处理 BinaryExpression 包含 InvocationExpression.

    例: assign result = a & my_func(b);
    raw_lhs/raw_rhs 由 _create_assign_edges 经 _extract_assign_lr 解包传入
    (与其他 handler 签名一致).

    [FIX 2026-08-07] case19 overflow 孤立根因:
    之前内部用 `assign.assignments[0].left` 重新提取 raw_lhs, 对语义 AST
    ContinuousAssignSymbol 只有 .assignment 无 .assignments → raw_lhs=None
    → lhs_name=None → 不建 sat_add→overflow 返回边 + 不存 expr_tree
    → overflow 输出节点孤立. 已改为直接接收解包的 raw_lhs.
    """
    if not (raw_rhs and hasattr(raw_rhs, "kind") and "Binary" in str(raw_rhs.kind)):
        return False
    invocations_found = h.find_invocations(raw_rhs)
    if not invocations_found:
        return False
    # 5c destination identity/layout: same authority as 5b (P215.3.3c).
    lhs_name, _rhs, _rhs_expr, _dst = _prepare_lhs_and_dst(
        assign, module, result, module_name, genvar_ctx, h=h,
        call_destination=True, raw_lhs=raw_lhs)
    for invocation in invocations_found:
        h.handle_invocation(invocation, {}, module, module_name, result, lhs_name)
    # [REFACTOR 2026-08-07 A计划] 二元+函数调用赋值: assign y = a & func(b);
    if lhs_name and raw_rhs is not None:
        h.store_expr_tree(lhs_name, raw_rhs, module_name, result, genvar_ctx=genvar_ctx)
    return True



def _handle_normal_assign(assign, module, result, module_name, genvar_ctx: dict | None = None, *, h: 'AssignHelpers') -> None:
    """[REFACTOR 2026-06-26] 5d: 默认 assign 处理 (call/concat/binary-invocation 之外的).

    [Step 4b 2026-08-28] 行为重构 (搬文件结果不变):
    原实现 329 行内联 4 个阶段 — lhs/dst 准备 / rhs_signals+has_conditional 解析 /
    conditional 边生成 / 非 conditional 边生成。拆为 4 个具名 helper, 主函数仅保留
    控制流 (~14 行)。每个 helper 自带 docstring 记录原位置与行为契约,
    行为 1:1 一致, 探针 byte-identical 验证。
    """
    raw_lhs, raw_rhs = _extract_assign_lr(assign)
    lhs, rhs, rhs_expr, dst_node_id = _prepare_lhs_and_dst(
        assign, module, result, module_name, genvar_ctx, h=h,
        raw_lhs=raw_lhs,
    )
    if not (lhs and (rhs or rhs_expr is not None)):
        return
    rhs_signals, has_conditional, check_expr, ternary_condition, expr_str = _resolve_rhs_signals(
        rhs_expr, rhs, module, genvar_ctx, h=h,
    )
    ref_meta = _ref_meta_map(rhs_expr, module, module_name, genvar_ctx)
    if has_conditional:
        queue_selected = destination_is_selected(raw_lhs)
        _build_ternary_edge_signals(
            check_expr, rhs_signals, ternary_condition, expr_str,
            dst_node_id, module_name, module, result, genvar_ctx,
            destination_selected=queue_selected, h=h, ref_meta=ref_meta,
        )
    else:
        _build_simple_edge_signals(
            rhs_signals, ternary_condition, expr_str, rhs_expr,
            dst_node_id, module_name, module, result, h=h, ref_meta=ref_meta,
        )
    # P215.4d M1: a concat RHS materializes canonical declared destination
    # bits and shared literal/signal facts (one concat plan authority).
    if raw_rhs is not None:
        from .concat_materialize import materialize_concat_rhs
        materialize_concat_rhs(raw_rhs, dst_node_id, module_name, result)
    # [REFACTOR 2026-08-07 A计划] 从完整 rhs 构建表达式树 (assign y = rhs)
    # rhs_expr 是完整 semantic 表达式，.syntax 建整棵树（含三元/嵌套运算）
    if lhs and rhs_expr is not None:
        h.store_expr_tree(lhs, rhs_expr, module_name, result, genvar_ctx=genvar_ctx)


def _declared_layout(h, module, name):
    """Authoritative semantic width/signedness from the shared layout resolver.

    A trailing select/element reference is not a whole declaration key; selected
    refs get their own ``RefMeta`` from the per-leaf walk (P215.3.2e) and this
    helper is whole-declaration-only.  The trailing parser stays display-only.
    """
    return signal_layout(h.adapter, module, name)


def _relative_id(node_id: str, module_name: str) -> str:
    """Strip a leading ``module_name.`` using a structural slice compare."""
    prefix = module_name + "."
    return node_id[len(prefix):] if node_id[:len(prefix)] == prefix else node_id


def _ref_meta_map(rhs_expr, module, module_name, genvar_ctx) -> dict[str, RefMeta]:
    """Per-leaf ``RefMeta`` keyed by module-relative ref id."""
    if rhs_expr is None:
        return {}
    ctx = ScopeContext.from_legacy_ctx(module_name, genvar_ctx, module)
    resolved = resolve_expr(rhs_expr, ctx)
    out: dict[str, RefMeta] = {}
    for meta in resolved.ref_meta:
        out.setdefault(_relative_id(meta.id, module_name), meta)
    return out


def _ensure_node_for(result, module_name: str):
    """Node factory used by ``apply_ref_layout`` to materialize parents."""
    def ensure(node_id: str, _meta: RefMeta):
        node = _existing_node(result, node_id)
        if node is None:
            node = TraceNode(id=node_id,
                             name=_relative_id(node_id, module_name),
                             module=module_name, kind=NodeKind.SIGNAL,
                             width=None)
            result.nodes.append(node)
        return node
    return ensure


def _source_select_meta(meta: RefMeta | None) -> RefMeta | None:
    """Only selected refs use the per-leaf fact for node creation.

    Whole declarations keep the single declaration-layout path so the P215.3.3b
    explicit-unknown contract (adapter map miss -> None) is preserved.
    """
    if meta is None:
        return None
    if meta.select is not None or meta.parents:
        return meta
    return None


def _apply_source_layout(result, module_name: str, src_node_id: str,
                         meta: RefMeta | None) -> None:
    """Apply a per-leaf semantic fact through the sole writer."""
    if meta is None:
        return
    node = _existing_node(result, src_node_id)
    if node is None:
        node = TraceNode(id=src_node_id,
                         name=_relative_id(src_node_id, module_name),
                         module=module_name, kind=NodeKind.SIGNAL, width=None)
        result.nodes.append(node)
    apply_ref_layout(node, meta, ensure_node=_ensure_node_for(result, module_name))


def _ensure_source_node(result, module_name, rhs_name, ref_meta, h, module) -> str:
    """Create/repair one RHS source node; selected refs use the sole writer."""
    src_node_id = f"{module_name}.{rhs_name}"
    meta = _source_select_meta((ref_meta or {}).get(rhs_name))
    if meta is not None:
        _apply_source_layout(result, module_name, src_node_id, meta)
        return src_node_id
    width, signed = _declared_layout(h, module, rhs_name)
    existing = _existing_node(result, src_node_id)
    if existing is None:
        result.nodes.append(TraceNode(
            id=src_node_id, name=rhs_name, module=module_name,
            kind=NodeKind.SIGNAL, width=width, is_signed=signed))
    else:
        repair_known_layout(existing, width, signed)
    return src_node_id


def _selected_destination_meta(raw_lhs, h, module, module_name, genvar_ctx):
    """Return the semantic fact for a selected 5d LHS, or None.

    Whole declarations keep the declaration-layout path; a declared-port base
    keeps the P215.3.3d authority (no element repair).
    """
    if raw_lhs is None:
        return None
    ctx = ScopeContext.from_legacy_ctx(module_name, genvar_ctx, module)
    resolved = resolve_expr(raw_lhs, ctx)
    if len(resolved.ref_meta) != 1:
        return None
    meta = resolved.ref_meta[0]
    if meta.select is None:
        return None
    base = meta.base_id or ""
    rel_base = _relative_id(base, module_name) if base else ""
    if rel_base:
        status = port_layout(h.adapter, module, rel_base).status
        if status != STATUS_NOT_DECLARED:
            return None
    return meta


def _maybe_apply_selected_destination(result, module_name, dst_node_id,
                                      raw_lhs, h, module, genvar_ctx,
                                      call_destination) -> bool:
    """Apply the selected 5d destination fact; True when it was handled."""
    if call_destination:
        return False
    meta = _selected_destination_meta(
        raw_lhs, h, module, module_name, genvar_ctx)
    if meta is None:
        return False
    _apply_source_layout(result, module_name, dst_node_id, meta)
    return True


def _existing_node(result, node_id: str):
    for node in result.nodes:
        if node.id == node_id:
            return node
    return None


def _port_kind_for_direction(direction: str | None):
    if direction == "output":
        return NodeKind.PORT_OUT
    if direction == "inout":
        return NodeKind.PORT_INOUT
    return NodeKind.PORT_IN


def _install_destination_node(result, dst_node_id: str, lhs: str,
                              module_name: str, width, signed,
                              *, preserve_existing: bool,
                              port_result=None) -> None:
    """Create the destination node, or repair an existing one.

    ``preserve_existing`` keeps a pre-existing node untouched (non-claimed
    5b/5c placeholder policy); otherwise a known layout repairs None/(1,0)
    through ``repair_known_layout`` and never overwrites known data.

    When ``port_result`` is a declared-port authority result, a missing
    destination is created as an ``is_port`` node and an existing one is
    idempotently re-applied (P215.3.3d; port destinations are not 3.3c claims).
    """
    if port_result is not None and port_result.status != STATUS_NOT_DECLARED:
        existing = _existing_node(result, dst_node_id)
        if existing is None:
            node = TraceNode(
                id=dst_node_id, name=lhs, module=module_name,
                kind=_port_kind_for_direction(port_result.direction),
                width=None, is_port=True, is_signed=None)
            diagnostic = apply_port_layout(node, port_result)
            if diagnostic is not None:
                result.unknowns.append(diagnostic)
            result.nodes.append(node)
        else:
            diagnostic = apply_port_layout(existing, port_result)
            if diagnostic is not None:
                result.unknowns.append(diagnostic)
        return
    existing = _existing_node(result, dst_node_id)
    if existing is None:
        result.nodes.append(TraceNode(
            id=dst_node_id, name=lhs, module=module_name,
            kind=NodeKind.SIGNAL, width=width, is_signed=signed))
    elif not preserve_existing:
        repair_known_layout(existing, width, signed)


def _prepare_lhs_and_dst(assign, module, result, module_name, genvar_ctx, *,
                         h: 'AssignHelpers', call_destination: bool = False,
                         raw_lhs=None):
    """[Step 4b 2026-08-28] 解构 assign + 准备 dst 节点.

    - 解构 lhs / rhs / rhs_expr (h.parse_assign, same canonical identity path
      as normal assign, producing a module-relative id)
    - 早返: 若 lhs 为空且 rhs/rhs_expr 均空 → 返回 None 元组
    - 处理 ScopedName (tb.data) → 在 instance 路径上建所有缺失父节点 (kind=PORT_IN)
    - 创建/修复 dst TraceNode

    ``call_destination`` selects the P215.3.3c policy for 5b/5c:
    - claimed whole declaration: canonical module-relative id + ``signal_layout``
      (explicit None on unresolved); create or repair via ``repair_known_layout``
    - non-claimed shape (selected/element/port/concat): width/signed ``None``
      placeholder only, never write declaration layout, never overwrite known.

    5d (``call_destination=False``) keeps its existing ``_declared_layout``
    placeholder policy unchanged.

    返回 (lhs, rhs, rhs_expr, dst_node_id); 任一为 None 时主函数早返。
    """
    lhs, rhs, rhs_expr = h.parse_assign(assign, genvar_ctx)
    if not (lhs and (rhs or rhs_expr is not None)):
        # 行为 1:1: 原函数此时 `return` (空函数提前返回, 不算 dst_node_id 等后续)。
        # 主函数检测 lhs 为 None 时早返。
        return None, None, None, None
    # [FIX] ScopedName: tb.data → 创建 instance 路径上的所有父节点
    if "." in lhs:
        lhs_parts = lhs.split(".")
        for i in range(1, len(lhs_parts)):
            parent_name = ".".join(lhs_parts[:i])
            parent_id = f"{module_name}.{parent_name}"
            if parent_id not in [n.id for n in result.nodes]:
                result.nodes.append(
                    TraceNode(
                        id=parent_id,
                        name=parent_name,
                        module=module_name,
                        kind=NodeKind.PORT_IN,
                        width=None,
                    )
                )
        # [Plan E1.3 2026-08-10] 删除错误的 BIT_SELECT 边生成.
        #
        # 旧代码对所有 '.' 分隔的路径生成 BIT_SELECT 边, 包括
        # instance 路径 (e.g., u_scale.din → u_scale). 但 u_scale 是
        # module 实例名, 不是信号, 这条边没语义意义.
        #
        # 真 BIT_SELECT (e.g., data[7:0] → data, din[3:0] → din)
        # 由 bit_select_handler._create_hierarchical_bit_nodes() 处理,
        # 那里只对含 '[..]' 的 bit slice 节点生成, 是正确的.
        #
        # 修后效果:
        # - case26 (golden_hier_top) 错 BIT_SELECT 边从 12 个 → 0
        # - viz.edges 减少 12 条无效边
        # - checker E1 filter 不再需要 filter 这类误报
    dst_node_id = f"{module_name}.{lhs}"
    port_result = port_layout(h.adapter, module, lhs)
    if _maybe_apply_selected_destination(
            result, module_name, dst_node_id, raw_lhs, h, module,
            genvar_ctx, call_destination):
        return lhs, rhs, rhs_expr, dst_node_id
    if call_destination:
        if not _is_whole_declaration_destination(raw_lhs, lhs, result, module_name):
            # Non-claimed 5b/5c shape (selected/element/port/concat): explicit
            # width/signed None placeholder, never declaration layout, never
            # overwrite an existing node.  A declared port still takes its
            # authority layout (ports are not 3.3c claims).
            _install_destination_node(result, dst_node_id, lhs, module_name,
                                      None, None, preserve_existing=True,
                                      port_result=port_result)
            return lhs, rhs, rhs_expr, dst_node_id
        width, signed = signal_layout(h.adapter, module, lhs)
    else:
        width, signed = _declared_layout(h, module, lhs)
    _install_destination_node(result, dst_node_id, lhs, module_name,
                              width, signed, preserve_existing=False,
                              port_result=port_result)
    return lhs, rhs, rhs_expr, dst_node_id


def _resolve_rhs_signals(rhs_expr, rhs, module, genvar_ctx, *, h: 'AssignHelpers'):
    """[Step 4b 2026-08-28] 解析 RHS, 决定是否走 ternary 边生成.

    行为 1:1 跟原 _handle_normal_assign 中段一致 (原行号 ~288-349)。
    处理 4 类情况:
      1. EqualsValueClause (枚举常量) → rhs_signals=[]
      2. 三元 (含 `$signed(ternary)` 解包) → has_conditional=True,
         check_expr 是解包后的 ConditionalOp
      3. compile-time 符号 (parameter/localparam) → rhs_signals=[], 不创建 driver
      4. 普通 RHS → rhs_signals 从 visitor 提取

    Returns:
        (rhs_signals, has_conditional, check_expr, ternary_condition, expr_str)
    """
    rhs_kind = str(getattr(rhs_expr, "kind", "")) if rhs_expr else ""
    if "EqualsValueClause" in rhs_kind:
        rhs_signals = []
    else:
        rhs_signals = h.get_all_real_signals(rhs_expr, module=module, genvar_ctx=genvar_ctx) if rhs_expr else [rhs]

    ternary_condition = _extract_ternary_condition(rhs_expr)

    # [V6.3+3 2026-07-27] Use ast_utils for wrapper unwrap and kind
    # matching. Replaces 4 duplicated unwrap blocks across this file.
    conditional = conditional_core(rhs_expr)
    has_conditional = conditional is not None
    check_expr = conditional if conditional is not None else rhs_expr

    if not rhs_signals:
        # [Phase 8 / Fix F 2026-7-14] If rhs_expr is a compile-time symbol (parameter,
        # enum value, localparam), don't fall back to [rhs] - that would re-add
        # the parameter as a fake driver.
        # [FIX 2026-7-15] Pass module for Syntax AST resolution.
        if rhs_expr is not None and h.expr_is_compile_time(rhs_expr, module=module):
            rhs_signals = []  # Stay empty, no driver
        elif has_conditional:
            # [V6.9] rhs_expr wrapped (e.g. $signed(ternary)): use unwrapped check_expr
            rhs_signals = h.get_all_real_signals(check_expr, module=module, genvar_ctx=genvar_ctx) or []
        else:
            rhs_signals = [rhs]

    # [V6.9] If has_conditional but rhs_signals still empty after above fallback,
    # try one more time with the unwrapped ternary expression
    if has_conditional and not rhs_signals:
        rhs_signals = h.signal_visitor._extract_signals_from_expr(
                check_expr, genvar_ctx) or []
        rhs_signals = h.filter_compile_time_signal_names(check_expr, rhs_signals, module=module)
    if rhs_expr:
        try:
            expr_str = h.signal_visitor.get_source_text(rhs_expr) or str(rhs_expr)  # [iter_101] 去重复调用
        except (UnicodeDecodeError, TypeError):
            expr_str = "<expr:non-utf8>"
    else:
        expr_str = rhs or ""
    return rhs_signals, has_conditional, check_expr, ternary_condition, expr_str


def _build_ternary_edge_signals(
    check_expr, rhs_signals, ternary_condition, expr_str,
    dst_node_id, module_name, module, result, genvar_ctx=None,
    destination_selected: bool = False, *, h: 'AssignHelpers',
    ref_meta: dict[str, RefMeta] | None = None,
):
    """[Step 4b 2026-08-28] 为 ternary RHS 生成 DRIVER 边.

    行为 1:1 跟原 _handle_normal_assign 的 `if has_conditional:` then 块段一致
    (原行号 ~351-517)。包含 3 个原内嵌函数: _collect_cond_signals /
    _collect_branch_signals / _build_ternary_cond_map (递归构造每条 leaf
    信号的 cond_path_list)。

    每条边走 edge_factory.make_edge (含 sig_cond / condition /
    condition_chain 三种条件字段, 与 viz 层契约一致)。
    """
    # [Phase 8 / Fix F.6 2026-7-15] Filter compile-time symbols
    # (localparam/parameter) from ternary branch signals.
    # [V6.3+4 2026-07-28] Pass UNWRAPPED check_expr to
    # get_signals_with_conditions so the visitor sees the
    # ConditionalOp directly (not the outer ParenthesizedExpression).
    # This mirrors V6.3+1 fix in _create_always_edges bug #2.
    #
    # [V6.9 FIX] semantic_adapter returns list[str] (ALL signals).
    # Must separate condition signals (g, h) from leaf signals (x0, x1).
    all_signals = h.signal_visitor._extract_signals_from_expr(
        check_expr, genvar_ctx) or []

    # Branch leaves exclude every nested ternary's condition, including a
    # conditional hidden under a recognized system cast.
    branch_sigs = ternary_branch_signals(
        check_expr,
        lambda arm: h.signal_visitor._extract_signals_from_expr(
            arm, genvar_ctx) or [],
    )

    # [iter_101] 缺陷 D: localparam/parameter 引用 → 常量值 (如 'ZERO' → '8'd0').
    # 提取到函数级, 供 _extract_arm_signals (arm key) 与 leaf 过滤共用.
    def _resolve_const_value(name: str) -> str | None:
        """localparam/parameter 名 → 常量值字符串; 非编译期常量返回 None."""
        try:
            body = getattr(module, "body", None)
            if body is None or not hasattr(body, "lookupName"):
                return None
            sym = body.lookupName(name)
            if sym is None:
                return None
            sk = str(getattr(sym, "kind", "")).split(".")[-1]
            if sk not in ("Parameter", "LocalParameter",
                          "EnumValue", "Specparam", "Genvar"):
                return None
            val = getattr(sym, "value", None)
            vs = str(val).strip() if val is not None else ""
            return vs or None
        except Exception:
            return None

    # Leaf signals = 在分支中出现的信号 (包含同时在条件中出现的 — 它们仍然驱动输出)
    # [iter_101] 缺陷 D: leaf 里的编译期常量名解析为常量值, 才能与 cond_map key 对齐
    leaf_signals = [(_resolve_const_value(s) or s) for s in all_signals if s in branch_sigs]

    # One semantic traversal owns leaf extraction for all arm shapes
    # (named values, conversions/casts, selects, nested ternaries).
    cond_map = ternary_arm_conditions(
        check_expr,
        lambda ce: (h.get_signal(ce, genvar_ctx)
                    or h.signal_visitor.get_source_text(ce) or ""),
        lambda arm: h.signal_visitor._extract_signals_from_expr(
            arm, genvar_ctx) or [],
        _resolve_const_value,
    )
    # cond_map: {signal_name: (cond_path_list, arm_ast)}
    signal_conditions = [(s, cond_map[s][0], cond_map[s][1]) for s in leaf_signals if s in cond_map]

    signal_conditions = h.filter_signal_conditions_by_module(
        signal_conditions, module=module
    )
    existing = {(s, tuple(c for c in conds if c))
                for s, conds, _arm in signal_conditions}
    if destination_selected:
        for literal, path in ternary_constant_branches(
                check_expr,
                lambda ce: h.get_signal(ce, genvar_ctx) or str(ce)):
            clean_path = [c for c in path if c]
            key = (literal, tuple(clean_path))
            if key in existing:
                continue
            existing.add(key)
            signal_conditions.append((literal, clean_path, None))
    for rhs_name, sig_cond_list, arm_ast in signal_conditions:
        if not rhs_name:
            continue
        sig_cond_str = " && ".join(sig_cond_list) if sig_cond_list else ""
        bit_slice = trailing_bit_slice(rhs_name)
        if rhs_name and not rhs_name[0].isalpha() and not rhs_name.startswith("_"):
            edge = h.edge_factory.make_edge(
                src=rhs_name,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
                expression=rhs_name,
                bit_slice=bit_slice,
                sig_cond=sig_cond_str,
                condition=sig_cond_str,
                condition_chain=sig_cond_list if sig_cond_list else [],
            )
            if destination_selected:
                mark_conditional_branch(edge)
            result.edges.append(edge)
        else:
            src_node_id = _ensure_source_node(
                result, module_name, rhs_name, ref_meta, h, module)
            # [V6.5] 结构化驱动源 — 用保留下来的子表达式 AST 检测 source_op
            ds = h.build_signal_source(rhs_name, arm_ast, expr_str)
            edge = h.edge_factory.make_edge(
                src=src_node_id,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
                expression=expr_str,
                bit_slice=bit_slice,
                sig_cond=sig_cond_str,
                condition=sig_cond_str,
                condition_chain=sig_cond_list if sig_cond_list else [],
                source=ds,
            )
            if destination_selected:
                mark_conditional_branch(edge)
            result.edges.append(edge)


def _build_simple_edge_signals(
    rhs_signals, ternary_condition, expr_str, rhs_expr,
    dst_node_id, module_name, module, result, *, h: 'AssignHelpers',
    ref_meta: dict[str, RefMeta] | None = None,
):
    """[Step 4b 2026-08-28] 为非 ternary RHS 生成 DRIVER 边.

    行为 1:1 跟原 _handle_normal_assign 的 `else:` 块段一致 (原行号 ~519-567)。
    区分"lhs 首字符是数字/下划线" (裸常量名, 直接走 edge_factory) 与
    "普通信号名" (先确保 src 节点存在 + 通过 build_signal_source 提取
    结构化源信息)。
    """
    for rhs_name in rhs_signals:
        if not rhs_name:
            continue
        bit_slice = trailing_bit_slice(rhs_name)
        if rhs_name and not rhs_name[0].isalpha() and not rhs_name.startswith("_"):
            # [V4] factory 统一入口
            chain = [ternary_condition] if ternary_condition else []
            h.append_edge(
                result,
                src=rhs_name,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
                expression=rhs_name,
                bit_slice=bit_slice,
                condition=ternary_condition,
                condition_chain=chain,
            )
        else:
            src_node_id = _ensure_source_node(
                result, module_name, rhs_name, ref_meta, h, module)
            # [V6.5] 结构化驱动源
            ds = h.build_signal_source(rhs_name, rhs_expr, expr_str)
            # [V4] factory 统一入口
            chain = [ternary_condition] if ternary_condition else []
            h.append_edge(
                result,
                src=src_node_id,
                dst=dst_node_id,
                kind=EdgeKind.DRIVER,
                assign_type="continuous",
                expression=expr_str,
                bit_slice=bit_slice,
                condition=ternary_condition,
                condition_chain=chain,
                source=ds,
            )


def _extract_assign_lr(assign) -> tuple:
    """[语义 AST] 从 assign 节点提取 (raw_lhs, raw_rhs).

    get_assignments() 只返回 SymbolKind.ContinuousAssign, 其结构固定:
    - .assignment → AssignmentExpression (含 .left/.right)
    - 本身无 .left/.right/assignments
    [重构 2026-08-07] 激进精简: 删除历史语法树 fallback (assignments/right),
    它们在新 pipeline (纯语义 AST) 下是死代码.
    """
    ass = getattr(assign, "assignment", None)
    if ass is None:
        return None, None
    return getattr(ass, "left", None), getattr(ass, "right", None)



def _extract_ternary_condition(expr) -> str:
    """从三元运算符表达式提取条件字符串

    例如: assign y = en ? d : 0;
    返回 "en"

    Args:
        expr: RHS 表达式，可能包含 ConditionalOp

    Returns:
        条件表达式字符串，如果非三元则返回空字符串
    """
    if expr is None:
        return ""

    # [V6.3+4 2026-07-28] Refactored to use ast_utils for wrapper unwrap
    # and kind matching. Replaces 6 lines of substring checks and ad-hoc
    # operand/expr unwrap with a single unwrap() call.
    current = expr
    for _ in range(5):  # 最多解包5层 (was 3, increased to match _create_always_edges)
        if current is None:
            return ""

        # [V6.3+4] Use kind_matches instead of substring "ConditionalOp" in str(kind)
        # to handle pyslang 10/11 SyntaxKind.ConditionalExpression (and any future
        # enum renames via _KIND_ALIASES).
        if kind_matches(current, "ConditionalOp", "ConditionalExpression"):
            # 提取条件
            conditions = getattr(current, "conditions", None)
            if conditions and len(conditions) > 0:
                cond = conditions[0]
                cond_expr = getattr(cond, "expr", None)
                if cond_expr:
                    # 尝试从 syntax 获取可读字符串
                    syntax = getattr(cond_expr, "syntax", None)
                    if syntax:
                        try:
                            s = str(syntax).strip()
                            if s:
                                return s
                        except (UnicodeDecodeError, TypeError) as _e:
                            logger.debug("表达式文本提取失败: %s", _e)
                    # 尝试获取符号名
                    if hasattr(cond_expr, "symbol"):
                        sym = getattr(cond_expr, "symbol", None)
                        if sym:
                            try:
                                name = sym.name
                            except (UnicodeDecodeError, TypeError, Exception):
                                name = None
                            if name:
                                try:
                                    return str(name).strip()
                                except (UnicodeDecodeError, TypeError):
                                    return "<id:non-utf8>"
                    try:
                        return str(cond_expr).strip()
                    except (UnicodeDecodeError, TypeError):
                        return "<id:non-utf8>"
            return ""

        # [V6.3+4] Use ast_utils.unwrap() instead of ad-hoc operand/expr getattr
        inner = unwrap(current)
        if inner is None or inner is current:  # 防止无限循环
            return ""
        current = inner

    return ""
