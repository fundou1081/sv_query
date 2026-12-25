from __future__ import annotations

from pyslang import ast as _past

from ...graph.contracts import CONTROL_EDGE_KINDS, DATA_EDGE_KINDS
from ..context import GraphBuildContext

_LOOP_CONST_KINDS = {
    "SymbolKind.Parameter", "SymbolKind.Localparam",
    "SymbolKind.Genvar", "SymbolKind.EnumValue",
}


def _loc_key(sym) -> tuple[str, int]:
    loc = getattr(sym, "location", None)
    # pyslang SourceLocation exposes offset; line/column are not properties.
    buffer = getattr(loc, "buffer", None)
    origin = str(getattr(buffer, "fileName", "") or buffer)
    return (origin, int(getattr(loc, "offset", 0) or 0))


def _expr_has_runtime_ref(expr, loop_paths: set[str]) -> bool:
    if expr is None or not hasattr(expr, "visit"):
        return True
    runtime = [False]

    def visit(node) -> bool:
        if type(node).__name__ == "NamedValueExpression":
            sym = getattr(node, "symbol", None)
            if (getattr(sym, "hierarchicalPath", None) not in loop_paths
                    and str(getattr(sym, "kind", "")) not in _LOOP_CONST_KINDS):
                runtime[0] = True
        return True

    expr.visit(visit)
    return runtime[0]


def _reassigns_loop_var(body, loop_paths: set[str]) -> bool:
    if body is None or not hasattr(body, "visit"):
        return False
    found = [False]

    def visit(node) -> bool:
        if type(node).__name__ == "AssignmentExpression":
            left = getattr(node, "left", None)
            sym = getattr(left, "symbol", None)
            if getattr(sym, "hierarchicalPath", None) in loop_paths:
                found[0] = True
        return True

    body.visit(visit)
    return found[0]


def _collect_loop_info(root):
    all_locs: dict[str, set[tuple[str, int]]] = {}
    loop_locs: dict[str, set[tuple[str, int]]] = {}
    loops: list[tuple[set[str], bool]] = []

    def visit(node) -> bool:
        name = type(node).__name__
        path = getattr(node, "hierarchicalPath", None)
        if path:
            # Any symbol (PortSymbol/NetSymbol/VariableSymbol/...) proves the
            # path is not exclusively a procedural loop variable.
            all_locs.setdefault(path, set()).add(_loc_key(node))
        if name == "ForLoopStatement":
            paths = {getattr(v, "hierarchicalPath", None)
                     for v in getattr(node, "loopVars", ()) or ()}
            paths.discard(None)
            for path in paths:
                loop_locs.setdefault(path, set()).add(
                    _loc_key(next(v for v in node.loopVars
                                  if getattr(v, "hierarchicalPath", None) == path)))
            if paths:
                parts = list(getattr(node, "initializers", ()) or ())
                parts.extend(getattr(v, "initializer", None)
                             for v in node.loopVars)
                parts.append(getattr(node, "stopExpr", None))
                parts.extend(list(getattr(node, "steps", ()) or ()))
                constant = (not any(_expr_has_runtime_ref(part, paths)
                                    for part in parts)
                            and not _reassigns_loop_var(
                                getattr(node, "body", None), paths))
                loops.append((paths, constant))
        return True

    root.visit(visit)
    return all_locs, loop_locs, loops


def _collect_procedural_loop_vars(root) -> set[str]:
    """Exact paths of *safe* procedural loop variables.

    Only constant-bound loops qualify, and a path is omitted when the same
    hierarchicalPath also names a non-loop variable (shadowing).
    """
    if root is None or not hasattr(root, "visit"):
        return set()
    all_locs, loop_locs, loops = _collect_loop_info(root)
    return {path for paths, constant in loops if constant for path in paths
            if loop_locs.get(path, set()) >= all_locs.get(path, set())}


_CONST_RE = __import__("re").compile(
    r"^\s*(?:\d+\s*)?'[bdhoBDHO][0-9a-fA-F_xXzZ]+\s*$|^\s*\d+\s*$")


def _expr_is_constant(expr: str) -> bool:
    return bool(_CONST_RE.match(expr or ""))


def _edge_condition_text(edge) -> str:
    parts = [getattr(edge, "condition", "") or "",
             getattr(edge, "effective_condition", "") or ""]
    parts.extend(getattr(edge, "condition_chain", []) or [])
    return " ; ".join(p for p in parts if p)


def _balanced(text: str) -> bool:
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _leading_negation(text: str) -> str | None:
    text = (text or "").strip()
    if not text.startswith("!("):
        return None
    depth = 0
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[:i + 1]
    return None


def _branch_conditions(edge) -> list[str]:
    raw = [getattr(edge, "condition", "") or "",
           getattr(edge, "effective_condition", "") or ""]
    raw.extend(str(x) for x in (getattr(edge, "condition_chain", []) or []))
    prefix = _leading_negation(getattr(edge, "condition", "") or "")
    if prefix:
        raw.append(prefix)
    out = []
    for text in raw:
        text = text.strip()
        if text and _balanced(text) and text not in out:
            out.append(text)
    return out


def _branch_condition_text(edge) -> str:
    chain = getattr(edge, "condition_chain", []) or []
    if chain:
        # The first chain item is the negated outer guard. Together with the
        # branch source it is the stable complement used for mux detection;
        # later items may be precedence-ambiguous concatenations.
        return str(chain[0]).strip()
    condition = (getattr(edge, "condition", "") or "").strip()
    if condition:
        return condition
    effective = (getattr(edge, "effective_condition", "") or "").strip()
    if effective:
        return effective
    return ""


def _is_sequential_target(graph, dst: str) -> bool:
    return any(e.kind.name in {"CLOCK", "RESET"}
               for pred in graph.predecessors(dst)
               for e in graph.get_edges(pred, dst))


def _reset_conditions(graph, dst: str) -> set[str]:
    return {_branch_condition_text(e).strip()
            for pred in graph.predecessors(dst)
            for e in graph.get_edges(pred, dst)
            if e.kind.name == "RESET"}


def _is_negation(a: str, b: str) -> bool:
    return (a == f"!({b})" or b == f"!({a})"
            or (a.startswith("!") and a[1:].strip() == b)
            or (b.startswith("!") and b[1:].strip() == a))


def _split_terms(condition: str) -> list[str]:
    terms: list[str] = []
    depth = 0
    start = 0
    text = condition or ""
    i = 0
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith("&&", i):
            terms.append(text[start:i])
            start = i + 2
            i += 1
        i += 1
    terms.append(text[start:])
    return [x.strip() for x in terms if x.strip()]


def _normalize_term(term: str) -> str:
    text = term.strip()
    while (text.startswith("!(") and text.endswith(")")
           and "&&" not in text[2:-1] and "||" not in text[2:-1]):
        text = "!" + text[2:-1].strip()
    return text


def _split_or(condition: str) -> list[str]:
    terms: list[str] = []
    depth = 0
    start = 0
    text = condition or ""
    i = 0
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith("||", i):
            terms.append(text[start:i])
            start = i + 2
            i += 1
        i += 1
    terms.append(text[start:])
    return [x.strip() for x in terms if x.strip()]


def _disjuncts(term: str) -> list[str]:
    if term.startswith("!(") and term.endswith(")"):
        inner = term[2:-1]
        if _split_terms(inner) != [inner]:
            return ["!" + x.strip() for x in _split_terms(inner)]
    return _split_or(term)


def _negated_disjunction_matches(pa: set[str], pb: set[str]) -> bool:
    for one, other in ((pa, pb), (pb, pa)):
        if len(one) != 1:
            continue
        left = _disjuncts(next(iter(one)))
        right = (_disjuncts(next(iter(other))) if len(other) == 1
                 else list(other))
        if len(left) < 2 or len(left) != len(right):
            continue
        if all(any(_is_negation(a, b) for b in right) for a in left):
            return True
    return False


def _canonicalize_term(term: str) -> str:
    parts = _split_or(term)
    if len(parts) > 1 and all(x.startswith("!") for x in parts):
        return "!(" + " && ".join(x[1:].strip() for x in parts) + ")"
    return term


def _term_matches(a: str, b: str) -> bool:
    return a == b or _is_negation(a, b)


def _simplify_terms(condition: str) -> list[str]:
    terms = list(dict.fromkeys(
        _canonicalize_term(_normalize_term(x)) for x in _split_terms(condition)))
    kept = []
    for term in terms:
        raw_inner = term[2:-1] if term.startswith("!(") and term.endswith(")") else ""
        inner = (_split_or(raw_inner) if len(_split_or(raw_inner)) > 1
                 else _split_terms(raw_inner))
        rest = [x for x in terms if x != term]
        implied = bool(inner) and all(
            any(_term_matches(r, x) for r in rest) for x in inner)
        negated = any(_is_negation(r, x) for r in rest for x in inner)
        if not (implied and negated):
            kept.append(term)
    return sorted(kept)


def _negated_conjunction_matches(pa: set[str], pb: set[str]) -> bool:
    for one, other in ((pa, pb), (pb, pa)):
        if len(one) != 1:
            continue
        term = next(iter(one))
        if term.startswith("!(") and term.endswith(")"):
            if set(_split_terms(term[2:-1])) == other:
                return True
    return False


def _complementary_conditions(a: str, b: str) -> bool:
    pa = set(_simplify_terms(a))
    pb = set(_simplify_terms(b))
    if _negated_conjunction_matches(pa, pb):
        return True
    if _negated_disjunction_matches(pa, pb):
        return True
    common = pa & pb
    ra, rb = pa - common, pb - common
    return (len(ra) == 1 and len(rb) == 1
            and _is_negation(next(iter(ra)), next(iter(rb))))


def _has_complementary_overrides(rows) -> bool:
    for i, (conds_a, expr_a) in enumerate(rows):
        for conds_b, expr_b in rows[i + 1:]:
            if not conds_a or not conds_b:
                continue
            if any(_complementary_conditions(a, b)
                   for a in conds_a for b in conds_b):
                if _expr_is_constant(expr_a) or _expr_is_constant(expr_b):
                    return True
    return False


def _has_unconditional_override(rows, conditional) -> bool:
    default_exprs = {expr.strip() for conds, expr in rows if not conds}
    cond_exprs = {expr.strip() for conds, expr in conditional}
    return bool(default_exprs and cond_exprs and default_exprs != cond_exprs)


def _is_mixed_case(rows) -> bool:
    if len(rows) != 2 or any(not conds for conds, _ in rows):
        return False
    exprs = [(_expr_is_constant(expr), expr) for _conds, expr in rows]
    if not (any(c for c, _ in exprs) and any(not c for c, _ in exprs)):
        return False
    return all(any("==" in c for c in conds) for conds, _ in rows)


def _sequential_select(rows, conditional) -> bool:
    nonconst = {expr.strip() for _conds, expr in rows
                if not _expr_is_constant(expr)}
    constants = {expr.strip() for _conds, expr in rows
                 if _expr_is_constant(expr)}
    if len(nonconst) >= 2:
        return True
    if any("== default" in c for conds, _ in conditional for c in conds):
        return True
    if _has_unconditional_override(rows, conditional):
        return True
    if len(constants) >= 2 or _is_mixed_case(rows):
        return True
    if constants and nonconst:
        return _has_complementary_overrides(conditional)
    return False


def _target_is_value_select(dst: str, rows, graph) -> bool:
    resets = _reset_conditions(graph, dst)
    rows = [(conds, expr) for conds, expr in rows
            if not (conds and expr.strip() and _expr_is_constant(expr)
                    and all(c in resets for c in conds))]
    if any("?" in expr for _conds, expr in rows):
        return True
    conditional = [(conds, expr) for conds, expr in rows if conds]
    if not _is_sequential_target(graph, dst):
        return bool(conditional)
    return _sequential_select(rows, conditional)


def _value_select_targets(graph, data_kinds: set[str]) -> set[str]:
    branches: dict[str, list[tuple[list[str], str]]] = {}
    for (_src, dst), edges in list(graph._edge_data.items()):
        for e in edges:
            if e.kind.name in data_kinds:
                branches.setdefault(dst, []).append(
                    (_branch_conditions(e),
                     getattr(e, "expression", "") or ""))
    return {dst for dst, rows in branches.items()
            if _target_is_value_select(dst, rows, graph)}


def mark_dynamic_provenance(ctx: GraphBuildContext) -> None:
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
    graph_nodes = set(ctx.graph.nodes())
    # [P18.1] 层次化引用退化时（深层 `u.u2.q` 被抽成 `q`）的候选索引
    leaf_index: dict[str, list[str]] = {}
    for nid in graph_nodes:
        leaf_index.setdefault(nid.rsplit(".", 1)[-1], []).append(nid)

    def module_of(nid: str) -> str:
        node = ctx.graph.get_node(nid)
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

    loop_var_paths = _collect_procedural_loop_vars(
        getattr(ctx, "root", None)
        or getattr(getattr(ctx, "adapter", None), "_root", None))

    def runtime_index(text: str, module: str) -> bool:
        """`[...]` 内是否含解析为节点的运行期标识符（含层次路径）。

        Procedural loop variables are excluded: `done_valid[i]` in
        `for (int i...)` is a loop-local index, not a runtime value. Exact
        hierarchicalPath matching avoids source-location/name heuristics.
        """
        for m in brackets.finditer(text or ""):
            refs = node_refs(m.group(1), module, allow_descendant=False)
            if refs - loop_var_paths:
                return True
        return False

    def is_dynamic_id(nid: str) -> bool:
        return runtime_index(nid, module_of(nid))

    cond_text = _edge_condition_text

    data_seeds = set()
    control_seeds: set[str] = set()
    cond_data_targets: dict[str, set[str]] = {}
    cond_control_targets: dict[str, set[str]] = {}
    expr_data_targets: dict[str, set[str]] = {}
    for nid in ctx.graph.nodes():
        if is_dynamic_id(nid):
            data_seeds.add(nid)
    value_select = _value_select_targets(ctx.graph, data_kinds)
    for (_src, dst), edges in list(ctx.graph._edge_data.items()):
        dst_node = ctx.graph.get_node(dst)
        module = getattr(dst_node, "module", "") if dst_node is not None else ""
        for e in edges:
            expr = getattr(e, "expression", "") or ""
            cond = cond_text(e).strip()
            if e.kind.name in data_kinds and runtime_index(expr, module):
                data_seeds.add(dst)
            # [P218 Q05] A dynamic *read* does not taint the array base: that
            # would make static sibling reads false-unknown. Only a dynamic
            # write (handled below via incoming DRIVER) taints base/elements.
            if e.kind.name in data_kinds and dst in value_select:
                for ref in node_refs(expr, module):
                    expr_data_targets.setdefault(ref, set()).add(dst)
            is_data = e.kind.name in data_kinds and dst in value_select
            if runtime_index(cond, module):
                (data_seeds if is_data else control_seeds).add(dst)
            for ref in node_refs(cond, module):
                targets = (cond_data_targets if is_data
                           else cond_control_targets)
                targets.setdefault(ref, set()).add(dst)

    # 动态写（d -> mem[i]）污染数组基址 + 整个元素子树（数据路径）
    children_by_parent: dict[str, list[str]] = {}
    for nid in ctx.graph.nodes():
        node = ctx.graph.get_node(nid)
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

    for nid in list(data_seeds):
        if not is_dynamic_id(nid):
            continue
        has_write = any(
            any(e.kind.name == "DRIVER" for e in ctx.graph.get_edges(pred, nid))
            for pred in ctx.graph.predecessors(nid)
        )
        if not has_write:
            continue
        base = nid.rsplit("[", 1)[0]
        if base in graph_nodes:
            data_seeds.add(base)
            data_seeds.update(descendants(base))

    # 数据动态：只沿 DRIVER/CONNECTION 传播，不把条件/控制门控当成值未知
    data_seen = set(data_seeds)
    frontier = list(data_seeds)
    while frontier:
        cur = frontier.pop()
        for succ in ctx.graph.successors(cur):
            if any(e.kind.name in data_kinds
                   for e in ctx.graph.get_edges(cur, succ)):
                if succ not in data_seen:
                    data_seen.add(succ)
                    frontier.append(succ)

    # 控制动态：条件引用数据/控制动态值，或控制边条件含运行期索引
    def propagate_data(seed_set: set[str]) -> None:
        frontier = list(seed_set)
        while frontier:
            cur = frontier.pop()
            for succ in ctx.graph.successors(cur):
                if any(e.kind.name in data_kinds
                       for e in ctx.graph.get_edges(cur, succ)):
                    if succ not in data_seen:
                        data_seen.add(succ)
                        frontier.append(succ)

    while True:
        before = len(data_seen)
        for ref, targets in cond_data_targets.items():
            if ref in data_seen:
                new = targets - data_seen
                data_seen.update(targets)
                propagate_data(new)
        for ref, targets in expr_data_targets.items():
            if ref in data_seen:
                new = targets - data_seen
                data_seen.update(targets)
                propagate_data(new)
        if len(data_seen) == before:
            break
    control_seen: set[str] = set(control_seeds)
    for src in data_seen:
        for succ in ctx.graph.successors(src):
            if any(e.kind.name in control_kinds
                   for e in ctx.graph.get_edges(src, succ)):
                control_seen.add(succ)
    for ref, targets in cond_control_targets.items():
        if ref in data_seen or ref in control_seen:
            control_seen.update(targets)
    frontier = list(control_seen)
    while frontier:
        cur = frontier.pop()
        for succ in ctx.graph.successors(cur):
            if any(e.kind.name in (data_kinds | control_kinds)
                   for e in ctx.graph.get_edges(cur, succ)):
                if succ not in control_seen:
                    control_seen.add(succ)
                    frontier.append(succ)
        for ref, targets in cond_control_targets.items():
            if ref == cur:
                for target in targets:
                    if target not in control_seen:
                        control_seen.add(target)
                        frontier.append(target)

    for nid in data_seen:
        node = ctx.graph.get_node(nid)
        if node is None:
            continue
        if node.extra is None:
            node.extra = {}
        node.extra["dynamic"] = True
    # A dynamic element edge also tags its declared base (contract C-190). The
    # base tag is metadata for neighbor/dynamic detection; array-element value
    # queries must not inherit it (see node_or_parent_dynamic).
    for nid in data_seeds:
        if not is_dynamic_id(nid):
            continue
        node = ctx.graph.get_node(nid)
        base = getattr(node, "parent", None) if node is not None else None
        base_node = ctx.graph.get_node(base) if base in graph_nodes else None
        if base_node is not None:
            if base_node.extra is None:
                base_node.extra = {}
            base_node.extra["dynamic"] = True
    for nid in control_seen:
        node = ctx.graph.get_node(nid)
        if node is None:
            continue
        if node.extra is None:
            node.extra = {}
        node.extra["dynamic_control"] = True
    ctx.graph._dynamic_nodes = data_seen
    ctx.graph._dynamic_control_nodes = control_seen



_RUNTIME_CALL_NAMES = frozenset({
    "$random", "$urandom", "$urandom_range", "$time", "$stime",
    "$realtime", "$value$plusargs", "$test$plusargs",
})


def _callee_has_runtime_call(body) -> bool:
    """Semantic AST scan: callee body invokes a runtime-valued system call."""
    if body is None or not hasattr(body, "visit"):
        return False
    found = [False]

    def visit(node) -> bool:
        if getattr(node, "kind", None) == _past.ExpressionKind.Call:
            sub = getattr(node, "subroutine", None)
            name = getattr(sub, "name", None) if sub is not None else None
            if name is None:
                name = getattr(node, "subroutineName", None)
            if name in _RUNTIME_CALL_NAMES:
                found[0] = True
        return True

    body.visit(visit)
    return found[0]


def _dynamic_under(ctx: GraphBuildContext, path: str) -> bool:
    dot_prefix = path + "."
    bit_prefix = path + "["
    for nid in ctx.graph.nodes():
        if nid != path and nid[:len(dot_prefix)] != dot_prefix and nid[:len(bit_prefix)] != bit_prefix:
            continue
        node = ctx.graph.get_node(nid)
        extra = getattr(node, "extra", None) or {}
        if extra.get("dynamic") or extra.get("dynamic_control"):
            return True
    return False


def _call_completeness(ctx: GraphBuildContext, path: str, sym) -> tuple[str, str]:
    """D7 single classifier: COMPLETE / PARTIAL / UNRESOLVED_CALLEE / NO_BINDING."""
    if sym is None:
        return "UNRESOLVED_CALLEE", "function_call"
    if _dynamic_under(ctx, path):
        return "PARTIAL", "dynamic_index"
    if _callee_has_runtime_call(getattr(sym, "body", None)):
        return "PARTIAL", "runtime_system_call"
    # A complete call whose body ignores its arguments still has a valid
    # binding; dataflow-edge absence is not a NO_BINDING signal (P2-3).
    return "COMPLETE", ""


def mark_function_calls(ctx: GraphBuildContext) -> None:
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
    function_symbols: dict[str, object] = {}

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
                        function_symbols[path] = member
                        if path in ctx.graph.nodes():
                            seeds.add(path)
                            function_nodes.add(path)
            elif kind_name == "InstanceSymbol":
                collect_functions(getattr(member, "body", None), seen_scopes)

    root = getattr(ctx.adapter, "root", None)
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
        function_symbols[path] = sym
        if path in ctx.graph.nodes():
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
    for (_src, dst), edges in list(ctx.graph._edge_data.items()):
        node = ctx.graph.get_node(dst)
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
        for (_src, dst), edges in list(ctx.graph._edge_data.items()):
            dst_node = ctx.graph.get_node(dst)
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
                local = ctx.graph.get_node(local_id)
                if (local is not None and local_id not in function_nodes
                        and not (local.extra or {}).get("function_call")):
                    continue  # 同 module 有同名真实信号 → 不误报
                seeds.add(dst)
                break

    if not seeds:
        ctx.graph._function_nodes = set()
        return

    # D7: classify each call once; COMPLETE calls are never blanket-marked.
    active_seeds: set[str] = set()
    for path in seeds:
        status, reason = _call_completeness(
            ctx, path, function_symbols.get(path))
        node = ctx.graph.get_node(path)
        if node is not None:
            if node.extra is None:
                node.extra = {}
            node.extra["call_completeness"] = status
            if reason:
                node.extra["call_completeness_reason"] = reason
        if status != "COMPLETE":
            active_seeds.add(path)

    if not active_seeds:
        ctx.graph._function_nodes = set()
        return
    seeds = active_seeds

    children_by_parent: dict[str, list[str]] = {}
    for nid in ctx.graph.nodes():
        node = ctx.graph.get_node(nid)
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
        for succ in ctx.graph.successors(cur):
            if any(e.kind.name in data_kinds for e in ctx.graph.get_edges(cur, succ)):
                nxts.add(succ)
        for nid in nxts:
            if nid not in seen:
                seen.add(nid)
                frontier.append(nid)

    ordered_seeds = sorted(active_seeds)
    seed_extras = []
    for sid in ordered_seeds:
        snode = ctx.graph.get_node(sid)
        if snode is not None:
            seed_extras.append((sid, dict(snode.extra or {})))
    for nid in seen:
        node = ctx.graph.get_node(nid)
        if node is None:
            continue
        if node.extra is None:
            node.extra = {}
        node.extra["function_call"] = True
        if not node.extra.get("call_completeness"):
            for sid, extra in seed_extras:
                if nid == sid or nid[:len(sid) + 1] == sid + ".":
                    node.extra["call_completeness"] = extra.get(
                        "call_completeness")
                    node.extra["call_completeness_reason"] = extra.get(
                        "call_completeness_reason")
                    break
            if not node.extra.get("call_completeness") and seed_extras:
                node.extra["call_completeness"] = seed_extras[0][1].get(
                    "call_completeness")
                node.extra["call_completeness_reason"] = seed_extras[0][1].get(
                    "call_completeness_reason")
    ctx.graph._function_nodes = seen


def mark_runtime_system_calls(ctx: GraphBuildContext) -> None:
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

    for nid in ctx.graph.nodes():
        if nid.startswith("$") and nid[1:] in runtime_names:
            seeds.add(nid)
    for (_src, dst), edges in list(ctx.graph._edge_data.items()):
        for e in edges:
            parts = [getattr(e, "expression", "") or "",
                     getattr(e, "condition", "") or "",
                     getattr(e, "effective_condition", "") or ""]
            parts.extend(getattr(e, "condition_chain", []) or [])
            text = " ; ".join(p for p in parts if p)
            if any(m.group(1) in runtime_names for m in call_re.finditer(text)):
                seeds.add(dst)

    if not seeds:
        ctx.graph._runtime_system_nodes = set()
        return

    children_by_parent: dict[str, list[str]] = {}
    for nid in ctx.graph.nodes():
        node = ctx.graph.get_node(nid)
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
        for succ in ctx.graph.successors(cur):
            if any(e.kind.name in data_kinds for e in ctx.graph.get_edges(cur, succ)):
                nxts.add(succ)
        for nid in nxts:
            if nid not in seen:
                seen.add(nid)
                frontier.append(nid)

    for nid in seen:
        node = ctx.graph.get_node(nid)
        if node is None:
            continue
        if node.extra is None:
            node.extra = {}
        node.extra["runtime_system_call"] = True
    ctx.graph._runtime_system_nodes = seen


