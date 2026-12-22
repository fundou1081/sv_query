"""
[iter_091] T5: concat RHS 1:1 truth (+ iter_101 缺陷 C: LHS 位置映射)

1:1 truth 金标准: RHS 拼接 `y = {a, b}` 的精确图结构 — 拼接的每个操作数都必须
驱动目标 (a→y, b→y), 且**不产生跨边** (a→y 只一条, 无 a→其他目标)。
[iter_101] 缺陷 C 修复后追加 LHS 拼接: `{y_hi, y_lo} = {a, b}` 按**位置**对齐
(a→y_hi, b→y_lo), 无笛卡尔积跨边。

Fixtures:
- golden_dataflow_4_concat.sv (with_concat): assign y = {a, b};
- golden_dataflow_36_lhs_concat.sv (lhs_concat): assign {y_hi, y_lo} = {a, b};

1:1 预期:
- with_concat: 3 节点 / 2 条 DRIVER 边 (a→y, b→y, 总边数 2)
- lhs_concat: 4 节点 / 2 条 DRIVER 边 (a→y_hi, b→y_lo, 总边数 2)

⚠️ 缺陷 C (iter_091 发现, **iter_101 已修**): LHS 拼接原实现嵌套循环 = 笛卡尔积
4 条边, 位置映射丢失 — 修复后按 zip 位置对齐, 本文件已补断言。
"""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "src"))

import unittest  # noqa: E402

from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIXTURE_DIR = _REPO_ROOT / "sim" / "tests" / "fixtures" / "golden_mini"


def _build_graph(fn: str):
    path = FIXTURE_DIR / fn
    tracer = UnifiedTracer(sources={str(path): path.read_text()}, log_level="ERROR")
    return tracer.build_graph(use_cache=False)




def _whole_nodes(graph) -> set[str]:
    return {n for n in graph.nodes() if getattr(graph.get_node(n), "parent", None) is None}


def _bus_edges(graph) -> set[tuple[str, str, str]]:
    return {(s, d, e.kind.name) for s, d in graph.edges()
            for e in graph._edge_data.get((s, d), []) if "[" not in s and "[" not in d}


class TestWithConcatTruth(unittest.TestCase):
    """[1:1 truth] golden_dataflow_4_concat: RHS 拼接"""

    @classmethod
    def setUpClass(cls):
        cls.g = _build_graph("golden_dataflow_4_concat.sv")
        cls.m = "with_concat"

    def test_node_set_exact(self):
        """节点集精确: a, b, y (拼接本身不产生节点)."""
        # [P215.6 F5 re-pin] whole-signal truth unchanged; typed bit children
        # are canonical P215 facts and are validated by the edge invariants.
        expected = {f"{self.m}.a", f"{self.m}.b", f"{self.m}.y"}
        self.assertEqual(_whole_nodes(self.g), expected, "with_concat 节点集偏离")
        self.assertEqual(sum(1 for n in self.g.nodes()
                             if getattr(self.g.get_node(n), "parent", None)), 32)

    def test_edge_set_exact(self):
        """边集精确: a→y + b→y 两条 DRIVER (拼接操作数都驱动目标)."""
        m = self.m
        expected = {(f"{m}.a", f"{m}.y", "DRIVER"), (f"{m}.b", f"{m}.y", "DRIVER")}
        self.assertEqual(_bus_edges(self.g), expected, "with_concat 总线边集偏离")
        typed = [(s, d) for s, d in self.g.edges() if "[" in s or "[" in d]
        self.assertEqual(len(typed), 16, "typed 位边应为 16 条 (8+8)")

    def test_no_cross_edges(self):
        """总边数 = 2 — 无跨目标/跨 kind 多余边."""
        self.assertEqual(len(_bus_edges(self.g)), 2,
                         "拼接总线边应恰好 2 条")
        typed = [(s, d) for s, d in self.g.edges() if "[" in s or "[" in d]
        self.assertEqual(len(typed), 16, "typed 位边应为 16 条, 无跨操作数")


class TestLhsConcatTruth(unittest.TestCase):
    """[1:1 truth] golden_dataflow_36_lhs_concat: LHS 拼接位置映射 (缺陷 C)"""

    @classmethod
    def setUpClass(cls):
        cls.g = _build_graph("golden_dataflow_36_lhs_concat.sv")
        cls.m = "lhs_concat"

    def test_node_set_exact(self):
        """节点集精确: a, b, y_hi, y_lo."""
        expected = {f"{self.m}.a", f"{self.m}.b", f"{self.m}.y_hi", f"{self.m}.y_lo"}
        self.assertEqual(_whole_nodes(self.g), expected, "lhs_concat 节点集偏离")
        self.assertEqual(sum(1 for n in self.g.nodes()
                             if getattr(self.g.get_node(n), "parent", None)), 32)

    def test_positional_mapping(self):
        """位置映射精确: {y_hi,y_lo} = {a,b} → a→y_hi, b→y_lo (非笛卡尔积)."""
        m = self.m
        expected = {(f"{m}.a", f"{m}.y_hi", "DRIVER"), (f"{m}.b", f"{m}.y_lo", "DRIVER")}
        self.assertEqual(_bus_edges(self.g), expected,
                         "LHS 拼接总线位置映射偏离 (缺陷 C)")
        typed = [(s, d) for s, d in self.g.edges() if "[" in s or "[" in d]
        self.assertEqual(len(typed), 16, "LHS typed 位边应为 16 条")

    def test_no_cross_product(self):
        """无笛卡尔积: a→y_lo / b→y_hi 不应存在, 总边数 = 2."""
        m = self.m
        actual = set(self.g.edges())
        self.assertNotIn((f"{m}.a", f"{m}.y_lo"), actual, "a→y_lo 不应存在 (跨边)")
        self.assertNotIn((f"{m}.b", f"{m}.y_hi"), actual, "b→y_hi 不应存在 (跨边)")
        bus = [(s, d) for s, d in actual if "[" not in s and "[" not in d]
        self.assertEqual(len(bus), 2, "LHS 拼接总线边应恰好 2 条")


if __name__ == "__main__":
    unittest.main()
