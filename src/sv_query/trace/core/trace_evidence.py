import logging

# ==============================================================================
# trace_evidence.py - Trace Evidence Resolver (Stage 2)
#
# 职责: 给定一个信号, 返回其 driver edge 的完整源码证据:
# - enclosing always_ff 块 (完整源码)
# - enclosing if 块 (完整源码, 如有)
# - source_location (行号, 文件)
# - source_text (该行源码)
# - parent_chain (完整 enclosing scope 链)
# - credibility_score (0-1, 借鉴 sv-trace)
#
# 架构:
# - 不递归 walk syntax tree, 改用 pyslang semantic API + .syntax.sourceRange
# - snippet 用 offset 切片 (text[start.offset:end.offset]) 而非按行号切割
# - 借鉴 sv-trace 的 credibility scoring (0-1 量化)
# ==============================================================================
from dataclasses import dataclass, field
from pathlib import Path

from .coverage_models import SourceLocation, SourceSnippet
from .graph.contracts import is_data_edge
from .graph.models import NodeKind, TraceEdge
from .source_assignment import (
    compiled_line_shift as _compiled_line_shift,
)
from .source_assignment import (
    find_assignment_near,
    find_functional_assignment,
    line_is_lhs,
    signal_token_present,
    source_expr_present,
)

logger = logging.getLogger(__name__)




@dataclass
class Evidence:
    """完整源码证据

    Attributes:
        signal: 查询的信号 ID
        source_location: 该行源码位置 (file, line_start, line_end, column)
        source_text: 该行源码文本
        source_expr: 驱动表达式 (RHS), 用于 cross-validation (sv-trace 借鉴)
        enclosing_always: enclosing always_ff 块 (back-compat, also always_comb)
        enclosing_always_comb: enclosing always_comb 块
        enclosing_if: enclosing if 块
        enclosing_assign: enclosing continuous assign 块
        enclosing_class: enclosing class declaration
        enclosing_constraint: enclosing constraint block
        enclosing_chain: 完整 enclosing scope 链 (从内到外, 列表)
    """
    signal: str
    assignment_signal: str | None = None  # authoritative LHS signal (may differ for aliases)
    semantic_assignment: bool = False  # found by semantic AssignmentExpression, not text
    assignment_line: int | None = None
    source_location: SourceLocation | None = None
    source_text: str = ""
    source_expr: str = ""  # [V4] 驱动表达式 (cross-validation 用)
    enclosing_always: SourceSnippet | None = None
    enclosing_always_comb: SourceSnippet | None = None
    enclosing_initial: SourceSnippet | None = None
    enclosing_if: SourceSnippet | None = None
    enclosing_assign: SourceSnippet | None = None
    enclosing_class: SourceSnippet | None = None
    enclosing_constraint: SourceSnippet | None = None
    enclosing_chain: list[SourceSnippet] = field(default_factory=list)

    # ------------------------------------------------------------------
    # [V4] Cross-validation 字段 (借鉴 sv-trace M5.1)
    # ------------------------------------------------------------------
    @property
    def matches_signal_name(self) -> bool:
        """主 evidence snippet 中能找到 signal_name (LHS)"""
        if not self.signal:
            return False
        # 在每个 enclosing_* 中查找
        for snippet in [
            self.enclosing_always,
            self.enclosing_always_comb,
            self.enclosing_initial,
            self.enclosing_if,
            self.enclosing_assign,
            self.enclosing_class,
            self.enclosing_constraint,
        ]:
            if snippet and snippet.text and signal_token_present(self.signal, snippet.text):
                return True
        return False

    @property
    def matches_source_expr(self) -> bool:
        """主 evidence snippet 中能找到 source_expr (RHS)"""
        if not self.source_expr:
            return False
        for snippet in [
            self.enclosing_always,
            self.enclosing_always_comb,
            self.enclosing_initial,
            self.enclosing_if,
            self.enclosing_assign,
            self.enclosing_class,
            self.enclosing_constraint,
        ]:
            if snippet and snippet.text and source_expr_present(
                    self.source_expr, snippet.text):
                return True
        return False

    @property
    def verification_basis(self) -> str:
        """What the primary source line proves: assignment vs condition/none."""
        if self.enclosing_class or self.enclosing_constraint:
            return "declaration"
        if self.semantic_assignment:
            return "assignment"
        if not self.source_text:
            return "none"
        if line_is_lhs(self.source_text, self.assignment_signal or self.signal):
            return "assignment"
        return "condition"

    @property
    def assignment_authority(self) -> str:
        if self.enclosing_class or self.enclosing_constraint:
            return "declaration"
        if self.semantic_assignment:
            return "semantic"
        if (self.source_text
                and line_is_lhs(self.source_text, self.assignment_signal or self.signal)):
            return "text"
        return "none"

    @property
    def is_verified(self) -> bool:
        """evidence 是否交叉验证通过

        借鉴 sv-trace: snippet_present + (matches_source_expr OR matches_signal_name)
        """
        snippet_present = any(
            s and s.text
            for s in [
                self.enclosing_always,
                self.enclosing_always_comb,
                self.enclosing_initial,
                self.enclosing_if,
                self.enclosing_assign,
                self.enclosing_class,
                self.enclosing_constraint,
            ]
        )
        return (self.verification_basis in ("assignment", "declaration")
                and snippet_present
                and (self.matches_source_expr or self.matches_signal_name))

    @property
    def credibility_score(self) -> float:
        """可信度量化 0-1 (借鉴 sv-trace)

        - snippet_present: 0.2
        - matches_source_expr: 0.4
        - matches_signal_name: 0.2
        - cross-validation 额外加分: 0.2
        """
        score = 0.0
        any_snippet = any(
            s and s.text
            for s in [
                self.enclosing_always,
                self.enclosing_always_comb,
                self.enclosing_initial,
                self.enclosing_if,
                self.enclosing_assign,
                self.enclosing_class,
                self.enclosing_constraint,
            ]
        )
        if any_snippet:
            score += 0.2
        if self.verification_basis == "declaration":
            return max(0.6, score) if self.matches_signal_name else min(0.4, score)
        if self.verification_basis != "assignment":
            return min(0.4, score)
        if self.matches_source_expr:
            score += 0.4
        if self.matches_signal_name:
            score += 0.2
        # 交叉验证 (既 match expr 又 match signal): 0.2
        if self.matches_source_expr and self.matches_signal_name:
            score += 0.2
        return min(1.0, score)


# ==============================================================================
# TraceEvidenceResolver - 重构版 (semantic API + offset slicing)
# ==============================================================================

class TraceEvidenceResolver:
    """Trace evidence 解析器 - 重构版 (V4)

    重构要点:
    1. 不递归 walk syntax tree, 改用 pyslang semantic API
       - ClassDefinition: 走 compilation.getRoot().compilationUnits
       - ContinuousAssign: 走 module.body
       - AlwaysCombBlock: 走 module.body
    2. snippet 用 offset 切片 (text[start.offset:end.offset])
       不再 split('\n') 按行号切割
    3. 添加 credibility_score 借鉴 sv-trace M5.1
    """

    def __init__(self, graph, adapter):
        self.graph = graph
        self.adapter = adapter

    # ==================================================================
    # 主入口: resolve()
    # ==================================================================

    @staticmethod
    def _first_lhs_line(text: str, signal_id: str) -> tuple[int, str]:
        first = ""
        for idx, raw in enumerate(text.splitlines()):
            if not first and raw.strip():
                first = raw.strip()
            if line_is_lhs(raw, signal_id):
                return idx, raw.strip()
        return 0, first

    def _apply_syntax_location(self, ev: Evidence, syn, signal_id: str) -> None:
        if syn is None:
            return
        try:
            fname, line, col, _ = self.adapter.get_source_location(syn)
        except Exception as e:
            logger.debug("syntax source location failed: %s", e)
            return
        if not fname or not line:
            return
        text = self.adapter.get_source_text(syn) or ""
        offset, first = self._first_lhs_line(text, signal_id)
        ev.source_location = SourceLocation(
            file=fname, line_start=line + offset, line_end=line + offset,
            column=col)
        if first:
            ev.source_text = first

    def _source_line_from_file(self, ev: Evidence) -> None:
        if ev.source_text or ev.source_location is None:
            return
        loc = ev.source_location
        try:
            from pathlib import Path
            text = Path(loc.file).read_text(errors="ignore")
            lines = text.splitlines()
            if 1 <= loc.line_start <= len(lines):
                ev.source_text = lines[loc.line_start - 1].strip()
        except OSError as e:
            logger.debug("evidence source line read failed: %s", e)

    def _semantic_assignment_line(self, fname: str, line: int,
                                  syntax_text: str, lhs_name: str) -> int | None:
        """Correct pyslang's line offset, accepting only a real LHS line."""
        first = next((x.strip() for x in (syntax_text or "").splitlines()
                      if x.strip()), "")
        if not first:
            return None
        try:
            lines = Path(fname).read_text(errors="ignore").splitlines()
        except OSError:
            return None
        for delta in (0, -1, 1, -2, 2, -3, 3):
            candidate = line + delta
            if not (1 <= candidate <= len(lines)):
                continue
            text = lines[candidate - 1]
            if first in text and line_is_lhs(text, lhs_name):
                return candidate
        return None

    @staticmethod
    def _semantic_assignments_for_block(member, lhs_name: str):
        found = []

        def visit(node):
            if "Assignment" not in str(getattr(node, "kind", "")):
                return True
            left = getattr(node, "left", None)
            sym = getattr(left, "symbol", None)
            if sym is None:
                value = getattr(left, "value", None)
                sym = getattr(value, "symbol", None)
            name = str(getattr(sym, "name", "")) if sym is not None else ""
            if name == lhs_name:
                found.append(node)
            return True

        try:
            member.visit(visit)
        except Exception as e:
            logger.debug("semantic assignment visit failed: %s", e)
        return found

    def _semantic_candidate_for_node(self, node, want_file: str, lhs_name: str):
        try:
            fname, line, _col, _ = self.adapter.get_source_location(
                getattr(node, "syntax", None))
        except Exception:
            return None
        syntax_text = getattr(
            self.adapter, "get_source_text", lambda _x: ""
        )(getattr(node, "syntax", None)) or ""
        line = self._semantic_assignment_line(fname, line, syntax_text, lhs_name)
        if line is None:
            return None
        if want_file and not str(fname).endswith(Path(str(want_file)).name):
            return None
        return (fname, line, node)

    def _semantic_assignment_candidates(self, lhs_name: str, want_file: str):
        candidates = []
        try:
            getter = getattr(self.adapter, "get_all_module_definitions", None)
            modules = (getter() if getter is not None
                       else self.adapter.get_modules())
        except Exception as e:
            logger.debug("semantic assignment module lookup failed: %s", e)
            return candidates
        for module in modules:
            for member in getattr(module, "body", ()):
                if "ProceduralBlock" not in str(getattr(member, "kind", "")):
                    continue
                for node in self._semantic_assignments_for_block(member, lhs_name):
                    cand = self._semantic_candidate_for_node(node, want_file, lhs_name)
                    if cand is not None:
                        candidates.append(cand)
        return candidates

    @staticmethod
    def _rhs_is_literal(node) -> bool:
        rhs = getattr(node, "right", None)
        if rhs is None:
            return True
        if "Literal" in str(getattr(rhs, "kind", "")):
            return True
        return bool(getattr(rhs, "constant", None))

    @classmethod
    def _pick_semantic_assignment(cls, candidates, want_line: int):
        if not candidates:
            return None
        functional = [c for c in candidates
                      if not cls._rhs_is_literal(c[2])] or candidates
        if want_line:
            for fname, line, node in functional:
                if line == want_line:
                    return fname, line, node
        return functional[0][0], functional[0][1], functional[0][2]

    def _find_semantic_assignment(self, signal_id: str, edge):
        """Find the semantic AssignmentExpression for this driver and signal.

        Prefer an assignment with a non-literal RHS (usually the functional
        branch); reset identity is not inferred here. This is line selection,
        not verification authority.
        """
        if edge is None or edge.assign_type == "continuous":
            return None
        lhs_name = signal_id.split(".")[-1] if signal_id else ""
        lhs_name = lhs_name.split("[", 1)[0]
        if not lhs_name:
            return None
        loc = getattr(edge, "source_location", None)
        want_file = getattr(loc, "file", "") or ""
        want_line = getattr(loc, "line_start", 0) or 0
        candidates = self._semantic_assignment_candidates(lhs_name, want_file)
        return self._pick_semantic_assignment(candidates, want_line)

    def resolve(self, signal_id: str, _seen: set[str] | None = None) -> Evidence:
        """解析单个信号的 evidence

        步骤 (V4 重构):
        1. class/constraint 节点 → semantic API 路径
        2. 其他 → edge + semantic API 路径
        """
        seen = _seen or set()
        if signal_id in seen:
            return Evidence(signal=signal_id)
        seen = {*seen, signal_id}
        ev = Evidence(signal=signal_id, assignment_signal=signal_id)

        # 0. [V4] class/constraint 节点特殊处理
        if self._is_class_or_constraint_node(signal_id):
            return self._resolve_class_or_constraint_evidence_via_semantic(signal_id, ev)

        # 1. 找 incoming edge
        edge = self._find_incoming_edge(signal_id)
        if edge is None:
            return ev

        # 1b. CONNECTION edge: follow the source port to the actual driver.
        if getattr(edge, "assign_type", "") == "connection" and getattr(edge, "src", ""):
            source_ev = self.resolve(edge.src, seen)
            if source_ev.source_location is not None or source_ev.source_text:
                source_ev.signal = signal_id
                return source_ev

        # 2. 存 source_expr 供 cross-validation 用
        # [V6.9] 优先从 edge.source.full_expression 取 (semantic AST signal source)
        #        但 source.full_expression 在 always block 场景下可能是整个文件文本
        #        此时用 edge.condition (if/else 条件) 或 edge.expression
        source_expr = ""
        if edge.source:
            fe = getattr(edge.source, "full_expression", "")
            # 如果 full_expression 是整个源文件 (>200 chars 或含 \`timescale/newline),
            # 则回退到 edge.condition / edge.expression
            if fe and len(fe) < 200 and "\n" not in fe:
                source_expr = fe
            elif edge.condition:
                source_expr = edge.condition
            elif edge.expression and len(edge.expression) < 200:
                source_expr = edge.expression
        else:
            source_expr = edge.condition or edge.expression or ""
        ev.source_expr = source_expr

        # 2b. [P199.17] semantic assignment authority for procedural assigns.
        sem = self._find_semantic_assignment(signal_id, edge)
        if sem is not None:
            fname, line, _node = sem
            ev.semantic_assignment = True
            ev.assignment_line = line
            ev.source_location = SourceLocation(
                file=fname, line_start=line, line_end=line, column=0)
            try:
                lines = Path(fname).read_text(errors="ignore").splitlines()
                if 1 <= line <= len(lines):
                    ev.source_text = lines[line - 1].strip()
            except OSError as e:
                logger.debug("semantic assignment source read failed: %s", e)
            ev.assignment_signal = signal_id

        # 3. source_location + source_text (从 edge)
        if not ev.semantic_assignment:
            ev.source_location = edge.source_location
            if ev.source_location and not ev.source_location.is_empty():
                # [V4-FIX] 用 edge.condition_ast (semantic) 拿 source text
                full_text = (self.adapter.get_source_text(edge.condition_ast)
                             if edge.condition_ast else "")
                if full_text:
                    ev.source_text = self._extract_line_by_offset(
                        full_text, ev.source_location)

        # 4. 找 start_syn (用于 walk parent chain)
        # V4: 优先用 condition_ast.syntax, fallback 用 semantic API
        # Prefer the assignment line over the condition expression line: the
        # same condition text (`cpu_state == cpu_state_trap`) also appears in
        # debug statements and must not become the driver's source location.
        start_syn = None
        scope = self._module_scope(signal_id)
        if edge.assign_type == "continuous":
            start_syn = (self._find_continuous_assign_syntax_semantic(signal_id, scope)
                         or self._find_always_block_syntax_semantic(signal_id, scope))
        elif self._is_always_kind(edge.assign_type):
            start_syn = (self._find_always_block_syntax_semantic(signal_id, scope)
                         or self._find_continuous_assign_syntax_semantic(signal_id, scope))
        if start_syn is None and edge.condition_ast is not None:
            start_syn = getattr(edge.condition_ast, "syntax", None)

        if start_syn is None:
            self._source_line_from_file(ev)
            return ev
        if not ev.semantic_assignment:
            self._apply_syntax_location(ev, start_syn, signal_id)

        # 5. 走 parent chain
        chain_syn = self._walk_parent_chain(start_syn, max_depth=8)
        ev.enclosing_chain = [self._snippet_from_syntax(n) for n in chain_syn if n is not None]
        ev.enclosing_chain = [s for s in ev.enclosing_chain if s is not None]

        # 6. 分类检测 enclosing_*
        for n in chain_syn:
            if n is None:
                continue
            kind = str(getattr(n, "kind", ""))
            snippet = self._snippet_from_syntax(n)
            if snippet is None:
                continue
            if "Initial" in kind and ev.enclosing_initial is None:
                ev.enclosing_initial = snippet
            elif "AlwaysFF" in kind and ev.enclosing_always is None:
                ev.enclosing_always = snippet
            elif "AlwaysComb" in kind:
                if ev.enclosing_always is None:
                    ev.enclosing_always = snippet
                if ev.enclosing_always_comb is None:
                    ev.enclosing_always_comb = snippet
            elif kind == "SyntaxKind.ConditionalStatement" and ev.enclosing_if is None:
                ev.enclosing_if = snippet
            elif "ContinuousAssign" in kind and ev.enclosing_assign is None:
                ev.enclosing_assign = snippet
            elif "ClassDeclaration" in kind and ev.enclosing_class is None:
                ev.enclosing_class = snippet
            elif "ConstraintDeclaration" in kind and ev.enclosing_constraint is None:
                ev.enclosing_constraint = snippet

        # 6b. [V6.9-FIX] ConditionalStatement 是 SequentialBlockStatement 的 child，
        # parent chain 找不到。如果 enclosing_if 还没找到，在 always block 内做一次
        # descendant 搜索
        if ev.enclosing_if is None and self._is_always_kind(edge.assign_type):
            always_syn = self._find_always_block_syntax_semantic(signal_id, self._module_scope(signal_id))
            if always_syn is not None:
                cond_snippet = self._find_conditional_statement_in(always_syn)
                if cond_snippet is not None:
                    ev.enclosing_if = cond_snippet

        # 6c. [iter_327 / PLAN P32] condition_ast 存在时 parent chain 可能不包含
        # always 块；只要 assign_type 是 always 且还没找到 enclosing_always，就补。
        if ev.enclosing_always is None and self._is_always_kind(edge.assign_type):
            always_syn = self._find_always_block_syntax_semantic(signal_id, self._module_scope(signal_id))
            if always_syn is not None:
                snippet = self._snippet_from_syntax(always_syn)
                if snippet is not None:
                    ev.enclosing_always = snippet
                    if "AlwaysComb" in str(getattr(always_syn, "kind", "")):
                        if ev.enclosing_always_comb is None:
                            ev.enclosing_always_comb = snippet

        # 7. source_text fallback（优先真正的 LHS 赋值行，而不是 if 条件行）
        lhs_name = signal_id.split(".")[-1] if signal_id else ""
        if ev.semantic_assignment:
            return ev
        if ev.source_location is not None and ev.source_location.file:
            text, line_no = self._assignment_line_from_file(
                ev.source_location.file, ev.source_location.line_start, lhs_name)
            if text and line_no:
                ev.source_text = text
                loc = ev.source_location
                ev.source_location = SourceLocation(
                    file=loc.file, line_start=line_no, line_end=line_no,
                    column=loc.column,
                )
        preferred = (ev.enclosing_always, ev.enclosing_always_comb, ev.enclosing_assign)
        for snippet in ([] if ev.source_text else preferred):
            text = ""
            line_no = None
            if snippet is not None and snippet.location.file:
                text, line_no = self._assignment_line_from_file(
                    snippet.location.file, snippet.location.line_start, lhs_name)
            if not text:
                text, line_no = self._assignment_line_in_snippet(snippet, lhs_name)
            if text:
                ev.source_text = text
                if snippet is not None and line_no:
                    loc = snippet.location
                    ev.source_location = SourceLocation(
                        file=loc.file, line_start=line_no, line_end=line_no,
                        column=loc.column,
                    )
                break

        if ev.source_text == "" and ev.source_location is not None and start_syn is not None:
            line_text = self._line_text_from_syntax(start_syn, ev.source_location.line_start)
            if line_text:
                ev.source_text = line_text
        if ev.source_text == "":
            for snippet in (ev.enclosing_if, ev.enclosing_always,
                            ev.enclosing_always_comb, ev.enclosing_assign):
                if snippet is not None and snippet.text:
                    ev.source_location = snippet.location
                    ev.source_text = snippet.text.split("\n")[0].strip()
                    break

        return ev

    def _assignment_line_from_file(self, file: str, hint_line: int, lhs_name: str):
        """Find the nearest functional LHS assignment line for a signal."""
        if not file or not lhs_name:
            return "", None
        try:
            text = Path(file).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return "", None
        found = find_assignment_near(lhs_name, text, int(hint_line or 1))
        if found is None:
            return "", None
        line_no, line = found
        return line, line_no

    def _assignment_line_in_snippet(self, snippet, lhs_name: str):
        """Find an LHS assignment inside an enclosing snippet."""
        if snippet is None or not getattr(snippet, "text", ""):
            return "", None
        lines = snippet.text.splitlines()
        found = find_functional_assignment(lhs_name, snippet.text, 1, len(lines))
        if found is None:
            return "", None
        line_no, line = found
        return line, snippet.location.line_start + line_no - 1

    def _line_text_from_syntax(self, syn, line_no: int) -> str:
        """[iter_327 / PLAN P32] 按 sourceLocation 从 sourceManager 取整行文本。"""
        if syn is None or not line_no or line_no <= 0:
            return ""
        sr = getattr(syn, "sourceRange", None)
        if sr is None:
            return ""
        try:
            sm = self._get_source_manager()
            if sm is None:
                return ""
            full = sm.getSourceText(sr.start.buffer) or ""
            if full.endswith("\x00"):
                full = full[:-1]
            lines = full.splitlines()
            if 1 <= line_no <= len(lines):
                return lines[line_no - 1].strip()
        except Exception:
            return ""
        return ""

    def resolve_chain(self, signal_id: str, max_depth: int = 5) -> list[Evidence]:
        """递归解析 driver 链上每一步的 evidence"""
        result = []
        visited = set()
        self._resolve_chain_recursive(signal_id, result, visited, depth=0, max_depth=max_depth)
        return result

    def _resolve_chain_recursive(self, signal_id, result, visited, depth, max_depth):
        if signal_id in visited or depth > max_depth:
            return
        visited.add(signal_id)
        ev = self.resolve(signal_id)
        result.append(ev)
        for driver_id in self._get_drivers(signal_id):
            self._resolve_chain_recursive(driver_id, result, visited, depth + 1, max_depth)

    # ==================================================================
    # V4: Edge 查找 (保留 V3 逻辑)
    # ==================================================================

    def _find_incoming_edge(self, signal_id: str) -> TraceEdge | None:
        """Find the incoming data edge for evidence; CLOCK/RESET are not drivers."""
        if self.graph is None:
            return None
        candidates = [e for edges in self.graph._edge_data.values()
                      for e in edges
                      if e.dst == signal_id and is_data_edge(e)]
        if not candidates:
            return None
        # Multi-driver: choose the earliest data assignment line deterministically.
        # (Reset branch selection is not inferred at this layer.)
        return min(candidates, key=lambda e: (
            getattr(getattr(e, "source_location", None), "line_start", 0),
            getattr(e, "condition_ast", None) is not None))

    def _get_drivers(self, signal_id: str) -> list[str]:
        if self.graph is None:
            return []
        drivers = []
        for _key, edges in self.graph._edge_data.items():
            for edge in edges:
                if (edge.dst == signal_id and is_data_edge(edge)
                        and edge.src not in drivers):
                    drivers.append(edge.src)
        return drivers

    def _is_always_kind(self, assign_type: str) -> bool:
        return assign_type in ("nonblocking", "blocking") or "always" in assign_type

    # ==================================================================
    # V4: Snippet 构造 (offset-based slicing)
    # ==================================================================

    def _snippet_from_syntax(self, syn) -> SourceSnippet | None:
        """[V4] 从 syntax 节点构造 SourceSnippet

        用 offset 切片: text[start.offset:end.offset] 替代按行号 split
        优势:
        - 单次切片, 性能更好
        - 不受 line 准确性影响 (跨多行 always 块)
        - 保留原始格式 (无 leading newline)
        """
        if syn is None:
            return None
        sr = getattr(syn, "sourceRange", None)
        if sr is None:
            return None
        try:
            sm = self._get_source_manager()
            if sm is None:
                return None
            filename = sm.getFileName(sr.start) or ""
            start_line = sm.getLineNumber(sr.start)
            start_col = sm.getColumnNumber(sr.start)
            end_line = sm.getLineNumber(sr.end)
            sm.getColumnNumber(sr.end)
        except Exception:
            return None
        if not filename:
            return None

        # V4: offset-based slicing (替代 _extract_lines)
        try:
            buffer_id = sr.start.buffer
            full_text = sm.getSourceText(buffer_id)
            if full_text:
                # 去掉 pyslang 在 in-memory 文本末尾加的 \x00
                if full_text.endswith('\x00'):
                    full_text = full_text[:-1]
                start_off = sr.start.offset
                end_off = sr.end.offset
                # pyslang offsets are UTF-8 byte offsets; Python str indexes
                # code points, so slice bytes and decode back.
                text = full_text.encode("utf-8")[start_off:end_off].decode(
                    "utf-8", errors="replace")
                shift = _compiled_line_shift(filename, full_text)
                start_line = max(1, start_line - shift)
                end_line = max(1, end_line - shift)
            else:
                text = ""
        except Exception:
            text = ""

        # [iter_327 / PLAN P32] pyslang syntax range 常从关键字之后开始
        # （AlwaysFF 从 @ 开始、ContinuousAssign 从赋值体开始）；补回关键字，
        # 保证 enclosing snippet 是完整源码块而不是半行。
        kind = str(getattr(syn, "kind", ""))
        stripped = text.lstrip()
        if kind and "ContinuousAssign" in kind and not stripped.startswith("assign"):
            text = "assign " + stripped
        elif "AlwaysComb" in kind and not stripped.startswith("always"):
            text = "always_comb " + stripped
        elif "AlwaysFF" in kind and not stripped.startswith("always"):
            text = "always_ff " + stripped
        elif "Always" in kind and not stripped.startswith("always"):
            text = "always " + stripped

        return SourceSnippet(
            location=SourceLocation(
                file=filename,
                line_start=start_line,
                line_end=end_line,
                column=start_col,
            ),
            text=text,
        )

    def _get_source_manager(self):
        """从 adapter 拿 SourceManager (兼容不同 adapter 结构)"""
        try:
            comp = self.adapter._compiler.get_compilation()
            return comp.sourceManager
        except Exception:
            return None

    def _get_source_text_for_location(self, loc: SourceLocation) -> str:
        """从 location 拿 source text"""
        if not loc or not loc.file:
            return ""
        try:
            sm = self._get_source_manager()
            if sm is None:
                return ""
            # 找该文件对应的 buffer
            # 用 filename 反查 buffer_id (pyslang 内部映射)
            # 简化: 从已有 location 反查 buffer
            # 这里用 line 拿
            return sm.getSourceText(getattr(loc, 'buffer_id', 0)) or ""
        except Exception:
            return ""

    def _extract_line_by_offset(self, full_text: str, loc: SourceLocation) -> str:
        """从 full_text 提取 loc.line_start 那一行 (legacy, 仅做 fallback)"""
        if not full_text or loc.line_start <= 0:
            return ""
        lines = full_text.split("\n")
        if loc.line_start > len(lines):
            return ""
        return lines[loc.line_start - 1].strip()

    # ==================================================================
    # V4: 父链 walk (保留)
    # ==================================================================

    def _walk_parent_chain(self, start_syn, max_depth: int = 8) -> list:
        """走 syntax parent 链"""
        chain = []
        cur = start_syn
        d = 0
        while cur is not None and d < max_depth:
            chain.append(cur)
            cur = getattr(cur, "parent", None)
            d += 1
        return chain

    def _find_conditional_statement_in(self, syn) -> SourceSnippet | None:
        """[V6.9-FIX] 在 syn 的子树中搜索 ConditionalStatement 并返回 snippet"""
        if syn is None:
            return None
        kind = str(getattr(syn, "kind", ""))
        if "ConditionalStatement" in kind:
            return self._snippet_from_syntax(syn)
        # DFS 搜索 children
        for child in getattr(syn, "__iter__", lambda: [])():
            if child is None or isinstance(child, str):
                continue
            child_kind = str(getattr(child, "kind", ""))
            if child_kind.startswith("Token"):
                continue
            result = self._find_conditional_statement_in(child)
            if result is not None:
                return result
        return None

    # ==================================================================
    # V4: Class / Constraint 节点 — 改用 Semantic API
    # ==================================================================

    def _is_class_or_constraint_node(self, signal_id: str) -> bool:
        """检查是否是 class/constraint 节点"""
        if self.graph is None:
            return False
        node = self.graph.get_node(signal_id)
        if node is None:
            return False
        return node.kind in {
            NodeKind.CLASS_PROPERTY,
            NodeKind.CLASS_INSTANCE_PROPERTY,
            NodeKind.CONSTRAINT_BLOCK,
            NodeKind.CONSTRAINT_EXPR,
            NodeKind.CONSTRAINT_IF,
            NodeKind.CONSTRAINT_ELSE,
        }

    def _resolve_class_or_constraint_evidence_via_semantic(self, signal_id: str, ev: Evidence) -> Evidence:
        """[V4 重构] 用 semantic API 拿 class/constraint evidence

        不递归 walk syntax tree:
        - Class: compilation.getRoot().compilationUnits[i].compilationUnit[j]
        - Class members: class.syntax.items (1 hop, 不递归)
        - Snippet: offset-based slicing
        """
        node = self.graph.get_node(signal_id)
        if node is None:
            return ev

        # 拆 signal_id: "packet.addr" → class="packet", name="addr"
        parts = signal_id.split(".")
        if len(parts) < 2:
            return ev
        class_name = parts[0]
        name = parts[-1]

        # [V4] 用 semantic API 找 class symbol
        class_symbol = self._find_class_symbol_semantic(class_name)
        if class_symbol is None:
            return ev

        # class 自身的 evidence
        class_syn = class_symbol.syntax
        if class_syn is None:
            return ev

        class_snippet = self._snippet_from_syntax(class_syn)
        if class_snippet is not None:
            ev.enclosing_class = class_snippet
            ev.source_location = class_snippet.location
            if class_snippet.text:
                ev.source_text = class_snippet.text.split("\n")[0].strip()

        # class items 的 snippets (不递归, 直接 items)
        class_items_chain = []
        for sitem in getattr(class_syn, 'items', []):
            snip = self._snippet_from_syntax(sitem)
            if snip:
                class_items_chain.append(snip)

        # [V4] 对 CLASS_PROPERTY / CONSTRAINT_EXPR, 找 enclosing_constraint
        if node.kind in (NodeKind.CLASS_PROPERTY, NodeKind.CONSTRAINT_EXPR):
            # 在 class items 中找 ConstraintDeclaration with matching name
            constraint_snip = None
            for sitem in getattr(class_syn, 'items', []):
                kind_str = str(getattr(sitem, 'kind', ''))
                if 'ConstraintDeclaration' in kind_str:
                    sitem_name = self._get_syn_name(sitem)
                    # 优先按 name 匹配, fallback 按 property 引用匹配
                    if sitem_name == name:
                        constraint_snip = self._snippet_from_syntax(sitem)
                        break
                    # fallback: 字符串包含
                    if constraint_snip is None and self._snippet_contains_text(sitem, name):
                        constraint_snip = self._snippet_from_syntax(sitem)
            if constraint_snip is not None:
                ev.enclosing_constraint = constraint_snip

        # [V4] 对 CONSTRAINT_BLOCK 节点, 自身就是 constraint
        elif node.kind == NodeKind.CONSTRAINT_BLOCK:
            for sitem in getattr(class_syn, 'items', []):
                kind_str = str(getattr(sitem, 'kind', ''))
                if 'ConstraintDeclaration' in kind_str:
                    sitem_name = self._get_syn_name(sitem)
                    if sitem_name == name:
                        ev.enclosing_constraint = self._snippet_from_syntax(sitem)
                        break

        # 构造 enclosing_chain: class items + class
        ev.enclosing_chain = class_items_chain
        if ev.enclosing_class is not None:
            ev.enclosing_chain.append(ev.enclosing_class)

        if ev.enclosing_class is not None:
            leaf = signal_id.rsplit(".", 1)[-1]
            prop = next((p for p in getattr(class_symbol, "properties", ())
                         if getattr(p, "name", "") == leaf), None)
            if prop is not None and getattr(prop, "syntax", None) is not None:
                snip = self._snippet_from_syntax(prop.syntax)
                if snip is not None:
                    ev.source_location = snip.location
                    try:
                        lines = Path(snip.location.file).read_text(
                            errors="ignore").splitlines()
                        if 0 < snip.location.line_start <= len(lines):
                            ev.source_text = lines[snip.location.line_start - 1].strip()
                    except OSError as exc:
                        logger.debug("class property source read failed: %s", exc)

        return ev

    def _find_class_symbol_semantic(self, class_name: str):
        """[V6.9] 用 semantic API 找指定 class name 的 ClassType

        通过 root.visit() 遍历所有节点找 ClassType (语义 AST)。
        compilationUnits 路径在 semantic AST 下不可靠。
        """
        try:
            comp = getattr(self.adapter, '_compiler', None)
            if comp and hasattr(comp, 'get_compilation'):
                root = comp.get_compilation().getRoot()
            elif comp and hasattr(comp, 'get_root'):
                root = comp.get_root()
            else:
                root = self.adapter.root
        except Exception:
            return None

        if root is None:
            return None

        # Use visit() pattern to find ClassType
        result = [None]
        def visitor(node):
            kind = str(getattr(node, 'kind', ''))
            if 'ClassType' in kind or 'Class' in str(type(node).__name__):
                if str(getattr(node, 'name', '')) == class_name:
                    result[0] = node
        try:
            root.visit(visitor)
        except Exception as e:
            logger.debug("evidence visitor 失败: %s", e)
        return result[0]

    def _get_syn_name(self, syn) -> str:
        """从 syntax 节点拿名字 (兼容 value/identifier/str)"""
        if not hasattr(syn, 'name') or syn.name is None:
            return ""
        n = syn.name
        if hasattr(n, 'value') and n.value is not None:
            return str(n.value).strip()
        if hasattr(n, 'identifier') and n.identifier is not None:
            return str(n.identifier).strip()
        return str(n).strip()

    def _snippet_contains_text(self, syn, text: str) -> bool:
        """检查 syntax 节点的 snippet 是否包含 text"""
        snip = self._snippet_from_syntax(syn)
        return snip is not None and text in (snip.text or "")

    # ==================================================================
    # V4: Continuous Assign — 改用 Semantic API
    # ==================================================================

    def _module_scope(self, signal_id: str) -> str:
        node = self.graph.get_node(signal_id) if self.graph is not None else None
        module = getattr(node, "module", "") if node is not None else ""
        return str(module).rsplit(".", 1)[-1] if module else ""

    @classmethod
    def _scoped_modules(cls, modules, scope: str):
        if not scope:
            return modules
        scoped = []
        for module in modules:
            name = str(getattr(module, "name", "") or "")
            if name.rsplit(".", 1)[-1] == scope:
                scoped.append(module)
        return scoped or modules

    def _find_continuous_assign_syntax_semantic(self, signal_id: str, scope: str = ""):
        """[V4] 用 semantic API 找驱动 signal_id 的 ContinuousAssignSyntax

        不递归 walk syntax tree:
        - 走 module.body 找 ContinuousAssignSymbol
        - 从 symbol.assignment.syntax.sourceRange 拿范围
        """
        lhs_name = signal_id.split(".")[-1] if signal_id else ""
        if not lhs_name:
            return None
        try:
            comp = self.adapter._compiler.get_compilation()
            root = comp.getRoot()
        except Exception:
            return None
        modules = []
        try:
            getter = getattr(self.adapter, "get_all_module_definitions",
                             self.adapter.get_modules)
            modules = getter()
        except Exception as e:
            logger.debug("module list for continuous evidence failed: %s", e)
        if not modules:
            modules = list(root.topInstances)
        modules = self._scoped_modules(modules, scope)
        for module in modules:
            for member in getattr(module, 'body', ()):
                if 'ContinuousAssign' in str(getattr(member, 'kind', '')):
                    if self._continuous_assign_drives_name(member, lhs_name):
                        return getattr(member.assignment, 'syntax', None)
        return None

    def _continuous_assign_drives_name(self, continuous_assign_sym, lhs_name: str) -> bool:
        """检查 ContinuousAssignSymbol 是否驱动 lhs_name"""
        if not hasattr(continuous_assign_sym, 'assignment'):
            return False
        ass = continuous_assign_sym.assignment
        if ass is None or not hasattr(ass, 'left'):
            return False
        # ass.left 可能是 NamedValueExpression, .symbol 是 target variable
        left = ass.left
        # 多种方式拿名字: .name (string), .symbol.name, str(left)
        candidate = None
        if hasattr(left, 'symbol') and left.symbol is not None:
            candidate = str(getattr(left.symbol, 'name', '')).strip()
        if not candidate and hasattr(left, 'name'):
            candidate = str(getattr(left, 'name', '')).strip()
        if not candidate:
            # fallback: str() 整个 left
            candidate = str(left).strip()
        return candidate == lhs_name

    # ==================================================================
    # V4: Always Block (always_comb / always_ff) — 改用 Semantic API
    # ==================================================================

    def _find_always_block_syntax_semantic(self, signal_id: str, scope: str = ""):
        """[V4] 用 semantic API 找驱动 signal_id 的 always 块

        走 module.body 找 ProceduralBlockSymbol:
        - kind == SymbolKind.ProceduralBlock
        - procedureKind: AlwaysComb / AlwaysFF / Initial
        - 走 symbol.syntax.sourceRange 拿范围
        """
        lhs_name = signal_id.split(".")[-1] if signal_id else ""
        if not lhs_name:
            return None
        try:
            comp = self.adapter._compiler.get_compilation()
            root = comp.getRoot()
        except Exception:
            return None
        modules = []
        try:
            getter = getattr(self.adapter, "get_all_module_definitions",
                             self.adapter.get_modules)
            modules = getter()
        except Exception as e:
            logger.debug("module list for always evidence failed: %s", e)
        if not modules:
            modules = list(root.topInstances)
        modules = self._scoped_modules(modules, scope)
        for module in modules:
            for member in getattr(module, 'body', ()):
                if 'ProceduralBlock' not in str(getattr(member, 'kind', '')):
                    continue
                proc_kind = str(getattr(member, 'procedureKind', None) or "")
                if 'Always' not in proc_kind and 'Initial' not in proc_kind:
                    continue
                syn = getattr(member, 'syntax', None)
                text = self.adapter.get_source_text(syn) if syn is not None else ""
                if any(line_is_lhs(raw, lhs_name) for raw in text.splitlines()):
                    return syn
        return None

    def _lhs_in_always_syntax(self, proc_block_sym, lhs_name: str) -> bool:
        """检查 always 块 (ProceduralBlockSymbol) 的 syntax 是否包含 lhs_name"""
        syn = getattr(proc_block_sym, 'syntax', None)
        if syn is None:
            return False
        # statement 是 BlockStatementSyntax, 用 .body
        stmt = getattr(syn, 'statement', None)
        if stmt is None:
            return False
        return lhs_name in str(stmt)
