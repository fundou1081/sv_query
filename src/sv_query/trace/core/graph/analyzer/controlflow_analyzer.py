# ControlFlow Analyzer - 控制流分析器
# 基于 SignalGraph 的边 condition 信息进行控制流分析

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from ...graph_builder import GraphBuilder
from ..dataflow import DataFlowResult
from ..models import EdgeKind, TraceEdge

# CLOCK/RESET are timing annotations and BIT_SELECT/MEMBER_SELECT are
# structural; none is a conditional data driver.  Branch/case condition
# edges remain legitimate controlflow inputs.
_NON_CONDITION_EDGES = frozenset({
    EdgeKind.CLOCK, EdgeKind.RESET,
    EdgeKind.BIT_SELECT, EdgeKind.MEMBER_SELECT,
})


def _is_condition_edge(edge) -> bool:
    return getattr(edge, "kind", None) not in _NON_CONDITION_EDGES


def _incoming_condition_edges(graph, u: str, v: str) -> list:
    """Condition data/branch edges; CLOCK/RESET are never conditional drivers."""
    return [e for e in graph.get_edges(u, v) if _is_condition_edge(e)]


def _timing_only_targets(graph) -> set[str]:
    return {v for u, v in graph.edges()
            if any(getattr(e, "condition", "") for e in graph.get_edges(u, v)
                   if getattr(e, "kind", None) in (EdgeKind.CLOCK, EdgeKind.RESET))}


def _timing_condition_edges(graph, signal: str) -> list:
    """CLOCK/RESET edges carrying a condition (used only for warnings)."""
    rows = []
    for u, v in graph.edges():
        if v != signal:
            continue
        rows.extend(e for e in graph.get_edges(u, v)
                    if getattr(e, "kind", None) in (EdgeKind.CLOCK, EdgeKind.RESET)
                    and getattr(e, "condition", ""))
    return rows


@dataclass
class ConditionInfo:
    """条件信息"""

    expr: str  # 条件表达式 "rst_n && en"
    edge: TraceEdge  # 对应的边

    @property
    def signals(self) -> list[str]:
        """提取条件中的信号"""
        # 简化: 用字符串提取变量名
        # 后续可以用 SignalExpressionVisitor
        signals = []
        current = ""
        for c in self.expr:
            if c.isalnum() or c == "_":
                current += c
            else:
                if current and current not in ("0", "1"):
                    signals.append(current)
                current = ""
        if current and current not in ("0", "1"):
            signals.append(current)
        return signals


@dataclass
class ConditionedDriver:
    """同一目标的多个条件驱动边"""

    to_node: str  # 目标节点 "top.q"
    edges: list[TraceEdge]  # 所有到达该节点的边

    @property
    def conditions(self) -> list[ConditionInfo]:
        """获取所有条件"""
        return [ConditionInfo(expr=e.condition, edge=e) for e in self.edges if e.condition]

    @property
    def has_branches(self) -> bool:
        """是否有多个分支"""
        return len([e for e in self.edges if e.condition]) > 1

    def get_coverage_info(self) -> dict[str, Any]:
        """获取覆盖信息"""
        conds = self.conditions
        return {
            "total_branches": len(conds),
            "conditions": [c.expr for c in conds],
        }


@dataclass
class ControlFlowAnalysis:
    """控制流分析结果"""

    signal: str

    # 条件驱动信息
    conditioned_drivers: list[ConditionedDriver] = field(default_factory=list)

    # 分析警告
    warnings: list[str] = field(default_factory=list)
    # [P77] complete = 有数据边且 control 已知；unknown = 无边/未建模
    condition_status: str = "unknown"
    condition_scope: str = "if_case_conditioned_drivers_only"


class ControlFlowAnalyzer:
    """控制流分析器 - 直接从 SignalGraph 读取"""

    def __init__(self, graph_builder: GraphBuilder | None = None):
        self.graph_builder = graph_builder

    def analyze(self, signal: str) -> ControlFlowAnalysis:
        """
        分析信号的控制流

        Args:
            signal: 信号名，如 "top.q"

        Returns:
            ControlFlowAnalysis: 控制流分析结果
        """
        result = ControlFlowAnalysis(signal=signal)

        if self.graph_builder is None or self.graph_builder.graph is None:
            return result

        graph = self.graph_builder.graph

        # 1. 找到所有指向该信号的边
        incoming_edges = self._get_incoming_edges(graph, signal)

        if not incoming_edges:
            return result
        result.condition_status = "complete"

        # 2. 按源节点分组，找条件驱动
        by_source: dict[str, list[TraceEdge]] = defaultdict(list)
        for edge in incoming_edges:
            by_source[edge.src].append(edge)

        # 3. 构建 ConditionedDriver
        for _to_node, edges in by_source.items():
            # 检查是否有条件
            conditional_edges = [e for e in edges if e.condition]
            if conditional_edges:
                result.conditioned_drivers.append(ConditionedDriver(to_node=signal, edges=conditional_edges))

        # [P76] 端口连接里的 ternary 可能被折叠成无 condition 的 wrapper edge。
        self._mark_unmodeled_control(incoming_edges, result)

        # 4. 检查警告
        self._check_warnings(result)
        self._check_timing_mutex(graph, signal, result)
        self._label_unmodeled_inline(result, incoming_edges)

        return result

    def analyze_dataflow_conditions(self, df_result: DataFlowResult) -> ControlFlowAnalysis:
        """
        从 DataFlow 结果中提取控制流信息

        Args:
            df_result: DataFlow 分析结果

        Returns:
            ControlFlowAnalysis: 控制流分析结果
        """
        result = ControlFlowAnalysis(signal=df_result.from_signal)

        # 从 DataFlowResult 中提取条件
        # df_result.all_conditions 是 List[str]
        if hasattr(df_result, "all_conditions"):
            for cond in df_result.all_conditions:
                if cond:
                    result.warnings.append(f"路径条件: {cond}")

        # 从 segments 中提取条件
        if hasattr(df_result, "segments"):
            for seg in df_result.segments:
                if hasattr(seg, "condition") and seg.condition:
                    result.warnings.append(f"段条件: {seg.condition}")

        return result

    def find_conditioned_signals(self, module: str | None = None) -> list[str]:
        """
        找出模块中所有有条件驱动的信号

        Args:
            module: 模块名

        Returns:
            List[str]: 有条件驱动的信号列表
        """
        if self.graph_builder is None or self.graph_builder.graph is None:
            return []

        graph = self.graph_builder.graph
        conditioned_signals = set()
        data_targets = set()

        # 遍历所有边，找有 condition 的边
        # [FIX] 使用 get_edges 获取所有边（可能有多个不同 condition）
        for u, v in graph.edges():
            for edge in _incoming_condition_edges(graph, u, v):
                if (edge and hasattr(edge, "condition") and edge.condition):
                    conditioned_signals.add(v)
                    data_targets.add(v)

        # CLOCK/RESET-only register branches are still conditional control
        # even when the constant RHS has no data DRIVER edge.
        conditioned_signals |= _timing_only_targets(graph) - data_targets
        return sorted(conditioned_signals)

    def get_conditions_for_signal(self, signal: str) -> list[str]:
        """
        获取信号的所有条件

        Args:
            signal: 信号名

        Returns:
            List[str]: 条件列表
        """
        if self.graph_builder is None or self.graph_builder.graph is None:
            return []

        graph = self.graph_builder.graph
        conditions = []

        # 找所有指向该信号的边
        # [FIX] 使用 get_edges 获取所有边
        for u, v in graph.edges():
            if v == signal:
                for edge in _incoming_condition_edges(graph, u, v):
                    if (edge and hasattr(edge, "condition") and edge.condition):
                        conditions.append(edge.condition)

        return conditions

    _INLINE_OPS = frozenset({
        "Equality", "Inequality", "LessThan", "LessThanEqual",
        "GreaterThan", "GreaterThanEqual", "LogicalAnd", "LogicalOr",
        "LogicalNot", "Conditional", "Ternary",
        # driver_extractor.inner_ops stores symbols, not enum names
        "==", "!=", "<", ">", "<=", ">=", "&&", "||", "?",
    })

    @classmethod
    def _looks_like_inline_condition(cls, expr: str, edge=None) -> bool:
        expr = (expr or "").strip()
        source = getattr(edge, "source", None)
        op = str(getattr(source, "op", "") or "")
        if op in cls._INLINE_OPS:
            return True
        inner = getattr(source, "inner_ops", ()) or ()
        if any(str(item) in cls._INLINE_OPS for item in inner):
            return True
        if not expr:
            return False
        # Non-inline top-level op can still contain a nested comparison; keep
        # the textual fallback rather than short-circuiting on the root op.
        if re.search(r"(==|!=|<=|>=|&&|\|\||\?|\bcase\b)", expr):
            return True
        # bare comparisons, but not shift operators `<<`/`>>`
        return bool(re.search(r"(?<![<>])(?:<|>)(?![<>])", expr))

    def _label_unmodeled_inline(self, result, incoming_edges) -> None:
        """Never call a signal complete when any inline condition is unmodeled."""
        inline = [
            edge for edge in incoming_edges
            if not getattr(edge, "condition", "")
            and self._looks_like_inline_condition(
                getattr(edge, "expression", ""), edge)
        ]
        if not inline:
            return
        if result.conditioned_drivers:
            result.condition_status = "partial"
            result.warnings.append(
                "mixed controlflow: some drivers are if/case-conditioned, but "
                "inline expression control is not modeled")
        else:
            result.condition_status = "not_modeled"
            result.warnings.append(
                "inline expression condition not modeled by controlflow; "
                "controlflow covers if/case-conditioned drivers only "
                "(use trace evidence for the inline source)")

    @staticmethod
    def _mark_unmodeled_control(incoming_edges, result) -> None:
        """[P76] 无 condition 的 wrapper edge 不能当成“无条件”。"""
        for edge in incoming_edges:
            if (getattr(edge, "assign_type", "") == "wrapper_passthrough"
                    and not getattr(edge, "condition", "")):
                result.condition_status = "unknown"
                result.warnings.append(
                    "unmodeled_control: wrapper_passthrough edge has no condition; "
                    "port-expression ternary/CONTROL may be flattened (source check required)"
                )
                return

    def _get_incoming_edges(self, graph, signal: str) -> list[TraceEdge]:
        """获取所有指向信号的边"""
        edges = []
        for u, v in graph.edges():
            if v == signal:
                # [FIX] 使用 get_edges 获取所有边
                edge_list = _incoming_condition_edges(graph, u, v)
                if edge_list:
                    edges.extend(edge_list)
        return edges

    def _check_timing_mutex(self, graph, signal: str,
                            result: ControlFlowAnalysis) -> None:
        timing_conds = [e.condition for e in _timing_condition_edges(graph, signal)]
        if not timing_conds:
            return
        data_conds = [c.expr for cd in result.conditioned_drivers
                      for c in cd.conditions]
        for tc in timing_conds:
            for dc in data_conds:
                if (tc != dc and self._is_negation(tc, dc)
                        and self._is_simple_identifier_pair(tc, dc)):
                    result.warnings.append(
                        f"[Mutex] if/else 互斥分支: {tc} vs {dc} "
                        "(reset/clock branch has no data DRIVER edge; "
                        "condition from timing edge)")

    @staticmethod
    def _canon_cond(text: str) -> str:
        return (text or "").replace(" ", "")

    def _check_warnings(self, result: ControlFlowAnalysis):
        """Warn on contradictions, but recognize legal if/else mutex branches.

        Conditions are aggregated across source drivers: a reset branch may be
        a compile-time constant (RESET_STATE) and the data branch a signal, so
        per-source grouping would miss the `reset` vs `!reset` pair.
        """
        conds = [c for cd in result.conditioned_drivers for c in cd.conditions]
        # P222 A02: de-duplicate condition expressions first so an identical
        # repeated arm is never paired with itself, then classify every
        # distinct unordered pair with one rule.
        unique: list = []
        seen_exprs: set[str] = set()
        for c in conds:
            expr = self._canon_cond(c.expr)
            if expr in seen_exprs:
                continue
            seen_exprs.add(expr)
            unique.append(c)
        mutex_keys: set[tuple[str, str]] = set()
        contradiction_keys: set[tuple[str, str]] = set()
        for i, c1 in enumerate(unique):
            for c2 in unique[i + 1:]:
                if not self._is_negation(c1.expr, c2.expr):
                    continue
                ea = self._canon_cond(c1.expr)
                eb = self._canon_cond(c2.expr)
                key: tuple[str, str] = (ea, eb) if ea <= eb else (eb, ea)
                if self._is_simple_identifier_pair(c1.expr, c2.expr):
                    if key in mutex_keys:
                        continue
                    mutex_keys.add(key)
                    result.warnings.append(
                        f"[Mutex] if/else 互斥分支: {c1.expr} vs {c2.expr} (合法设计, 非矛盾)")
                else:
                    if key in contradiction_keys:
                        continue
                    contradiction_keys.add(key)
                    result.warnings.append(
                        f"矛盾条件检测: {c1.expr} vs {c2.expr}")

    def _is_simple_identifier_pair(self, expr1: str, expr2: str) -> bool:
        """检查两个表达式是否都是简单标识符 (a vs !a 形式)

        过滤 'a && b' vs '!a' 这种不是 if/else mutex 的情况.
        """
        def extract_identifier(expr: str) -> str | None:
            expr = expr.strip()
            # !a → a
            if expr.startswith("!"):
                expr = expr[1:]
            # 必须是单个标识符 (字母数字下划线, 不含 &&, ||, ==, != 等)
            if "&&" in expr or "||" in expr or "==" in expr or "!=" in expr or "+" in expr or "-" in expr:
                return None
            if expr.isidentifier() or (expr.replace("_", "").replace("0", "").replace("1", "").replace("2", "").replace("3", "").replace("4", "").replace("5", "").replace("6", "").replace("7", "").replace("8", "").replace("9", "").isalnum()):
                return expr
            return None

        id1 = extract_identifier(expr1)
        id2 = extract_identifier(expr2)
        return id1 is not None and id2 is not None and id1 == id2

    def _is_negation(self, expr1: str, expr2: str) -> bool:
        """P222 A02: complement only.

        ``X`` vs ``X`` is never a negation.  Complement means exactly one
        operand is the other with a single leading ``!`` after whitespace
        normalization.  ``!!a`` vs ``a`` and ``!(a&&b)`` vs ``(a&&b)`` are
        deliberately not reported (conservative: prefer no false
        contradiction).
        """
        n1 = self._canon_cond(expr1)
        n2 = self._canon_cond(expr2)
        if n1 == n2:
            return False
        if (n1[:1] == "!" and n1[1:2] != "!" and n1[1:2] != "("):
            return n1[1:] == n2
        if (n2[:1] == "!" and n2[1:2] != "!" and n2[1:2] != "("):
            return n2[1:] == n1
        return False
