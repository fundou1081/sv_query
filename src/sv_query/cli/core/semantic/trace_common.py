# ==============================================================================
# trace_common.py — trace 命令的共享 helper
# ==============================================================================
"""
[iter_253 T3-3] 从 `semantic/trace.py` 拆出: 这些 helper 被 fanin/fanout/impact/
evidence/overview 共用。拆开是为了让各命令模块能独立引用, 同时保持
`sv_query.cli.core.semantic.trace` 的既有导入路径 (`_load_tracer_from_snapshot` 被
`cli/_evidence_helpers.py` 引用) —— trace.py 会 re-export。
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from sv_query.cli.core.semantic.condition_analysis import analyze_condition
from sv_query.trace.core.graph.endpoints import LiteralRef, RepeatRef
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.graph.typed_parent import (
    identity_key,
    typed_parent_identities,
    typed_parent_identity,
)
from sv_query.trace.core.query.bit_drivers import (
    assignment_identity,
    bit_driver_candidates,
    bit_virtual_condition_paths,
    conditional_branch_key,
    edge_condition_text,
    slice_assignment_key,
)
from sv_query.trace.core.query.connection_provenance import (
    connection_facts,
    connection_stats_unknown,
)
from sv_query.trace.core.query.constant_fold import edge_condition_truth
from sv_query.trace.core.query.expr_bit_mapping import (
    ExprBitMapper,
    has_typed_child_from,
    packed_member_source_participates,
)
from sv_query.trace.core.query.query_provenance import (
    QueryUnknown,
    classify_node,
    is_dynamic_index,
    resolve_target,
    semantic_bit_index,
    semantic_node_precision,
)
from sv_query.trace.unified_tracer import UnifiedTracer

logger = logging.getLogger(__name__)

def _sanitize_trace_dot_id(s: str) -> str:
    """Sanitize signal ID for DOT. Replace non-alphanumeric with underscore.

    [Phase 2 2026-07-09] Required because trace DOT uses signal IDs as node names.
    E.g. "top.q" → "top_q", "openofdm_tx.dot11_tx.i_clk" → "openofdm_tx_dot11_tx_i_clk".
    """
    return re.sub(r"[^A-Za-z0-9_]", "_", s)


def _format_trace_label(node_id: str, max_len: int = 25) -> str:
    """Format signal ID for DOT label. Truncate if too long."""
    return node_id if len(node_id) <= max_len else "..." + node_id[-(max_len - 3):]


def _generate_trace_dot(
    signal: str,
    drivers_or_loads: list,  # list of driver/load nodes (TraceNode or dict)
    direction: str = "fanin",  # "fanin" or "fanout"
    depth: int | None = None,
    node_kinds: dict | None = None,
) -> str:
    """[Phase 2 2026-07-09] Generate DOT for trace fanin/fanout visualization.

    Layout: 中央 source signal, 多个 drivers/loads as neighbors.
    Edges 标 [+N cycle] 类似 chain (但简化为 +1 each hop).
    REG 节点用粗框 (penwidth=3), CONST 浅绿色, SIGNAL 默认。
    """
    lines = ["digraph trace {"]

    # 标题
    title = (
        f"Trace {direction} of {signal}\\n"
        f"({len(drivers_or_loads)} {'drivers' if direction == 'fanin' else 'loads'}"
    )
    if depth:
        title += f", max-depth={depth}"
    title += ")"
    lines.append(f'  label="{title}";')
    lines.append("  labelloc=t;")
    lines.append("  fontsize=14;")
    lines.append('  fontname="Helvetica-Bold";')
    lines.append("  rankdir=LR;")
    lines.append("  splines=true;")
    lines.append("  bgcolor=white;")
    lines.append("  pad=0.5;")
    lines.append("  nodesep=0.5;")
    lines.append("  ranksep=1.0;")
    lines.append("")

    # 中央 source node
    safe_signal = _sanitize_trace_dot_id(signal)
    short_label = _format_trace_label(signal)
    lines.append(
        f'  "{safe_signal}" [label="{short_label}" '
        f'shape=box style="filled,rounded,bold" '
        f'fillcolor="#3366cc" fontcolor="white" '
        f'fontsize=13 fontname="Helvetica-Bold" penwidth=3];'
    )
    lines.append("")

    # drivers/loads 节点
    target_set = set()
    for item in drivers_or_loads:
        # item may be a dict (from _node_to_dict) or a TraceNode
        if isinstance(item, dict):
            node_id = item.get("id", "")
        else:
            node_id = getattr(item, "id", str(item))

        if not node_id or node_id == signal:
            continue
        target_set.add(node_id)
        safe_id = _sanitize_trace_dot_id(node_id)
        label = _format_trace_label(node_id)

        # kind-based styling
        kind = (node_kinds.get(node_id, "") if node_kinds else "")
        if kind == "REG":
            # REG: 粗框 (penwidth=3)
            color = "#dd8822"
            font_color = "white"
            penwidth = 3
            shape = "box"
        elif kind == "CONST" or node_id.startswith("1'b") or node_id.startswith("32'd"):
            # CONST: 浅绿色
            color = "#ddeedd"
            font_color = "#225522"
            penwidth = 1
            shape = "box"
        elif kind in ("PORT_IN", "PORT_OUT"):
            # PORT: 浅灰色
            color = "#dddddd"
            font_color = "#333333"
            penwidth = 2
            shape = "invhouse"
        else:
            # SIGNAL/default: 白底黑框
            color = "#ffffff"
            font_color = "#000000"
            penwidth = 1
            shape = "box"

        lines.append(
            f'  "{safe_id}" [label="{label}\\n({kind or "SIGNAL"})" '
            f'shape={shape} style="filled,rounded" '
            f'fillcolor="{color}" fontcolor="{font_color}" '
            f'fontsize=11 fontname="Helvetica" penwidth={penwidth}];'
        )

    lines.append("")

    # 边
    for node_id in sorted(target_set):
        safe_id = _sanitize_trace_dot_id(node_id)
        if direction == "fanin":
            # driver -> signal
            lines.append(
                f'  "{safe_id}" -> "{safe_signal}" '
                f'[label="+1 cycle" color="#3366cc" penwidth=1.5 arrowhead=normal];'
            )
        else:
            # signal -> load
            lines.append(
                f'  "{safe_signal}" -> "{safe_id}" '
                f'[label="+1 cycle" color="#3366cc" penwidth=1.5 arrowhead=normal];'
            )

    lines.append("}")
    return "\n".join(lines)


def _collect_signals(
    signal: str | None,
    batch_file: str | None,
    batch: str | None,
) -> list[str]:
    """[B1 2026-07-03] Collect signals from positional + --batch-file + --batch.

    Priority: dedup, preserves first occurrence order.
    Comment lines (#) and empty lines in batch_file are skipped.
    Returns: list of unique signals (at least 1 if any source provided).

    Raises:
        ValueError: batch_file not found, or no signals collected from any source.
    """
    signals: list[str] = []
    if signal:
        signals.append(signal)
    if batch_file:
        try:
            with open(batch_file) as f:
                for line in f:
                    s = line.strip()
                    if not s or s.startswith("#"):
                        continue
                    signals.append(s)
        except FileNotFoundError as e:
            raise ValueError(f"batch file not found: {batch_file}") from e
    if batch:
        for s in batch.split(","):
            s = s.strip()
            if s:
                signals.append(s)
    # dedup, preserve order
    seen: set[str] = set()
    deduped = [s for s in signals if not (s in seen or seen.add(s))]
    if not deduped:
        raise ValueError(
            "No signals: provide SIGNAL, --batch-file PATH, or --batch 'sig1,sig2'"
        )
    return deduped


def node_is_runtime_system_call(node) -> bool:
    """[iter_322 / PLAN P26.2] 运行期系统调用结果节点（$random 等）。"""
    return bool((getattr(node, "extra", None) or {}).get("runtime_system_call"))


def node_is_function_call(node) -> bool:
    """[iter_313 / PLAN P18.2] 函数调用结果节点（图级标记）。"""
    return bool((getattr(node, "extra", None) or {}).get("function_call"))


def node_is_dynamic(node) -> bool:
    """[iter_310 / PLAN P16] 节点值是否动态索引派生（数据路径）。"""
    if node is None:
        return False
    if (getattr(node, "extra", None) or {}).get("dynamic"):
        return True
    return is_dynamic_index(getattr(node, "id", "") or "")


def node_or_parent_dynamic(graph, node) -> bool:
    """Semantic dynamic marker on node or its parent chain."""
    cur = node
    seen = set()
    while cur is not None and getattr(cur, "id", None) not in seen:
        seen.add(getattr(cur, "id", None))
        if node_is_dynamic(cur):
            return True
        # A static array element must not inherit its base's dynamic tag; the
        # element itself is checked above, so dynamic reads still report true.
        if (getattr(cur, "extra", None) or {}).get("array_element"):
            return False
        parent = getattr(cur, "parent", None)
        cur = graph.get_node(parent) if graph is not None and parent else None
    return False


def node_has_dynamic_control(node) -> bool:
    """P208.2c — control-only dynamic provenance (not a value unknown)."""
    return bool((getattr(node, "extra", None) or {}).get("dynamic_control"))


def _neighbor_dynamic(graph, node_id: str, incoming: bool) -> bool:
    neighbors = (graph.predecessors(node_id) if incoming
                 else graph.successors(node_id))
    for other in neighbors:
        if node_is_dynamic(graph.get_node(other)):
            return True
        edge = (graph.get_edge(other, node_id) if incoming
                else graph.get_edge(node_id, other))
        if edge is not None and is_dynamic_index(
                getattr(edge, "expression", "") or ""):
            return True
    return False


def has_dynamic_index(graph, node_id: str | None, incoming: bool = True) -> bool:
    """[iter_308 / PLAN P14.1] 查询涉及的边/节点里是否有动态索引。

    动态 memory 读的图表示是 `mem --(expr="mem[i]")--> y`（目标节点仍是数组），
    所以只看返回节点 id 不够，要扫查询根的直接入射/出射边的 expression，
    也要检查相邻节点自身的 dynamic 标记（P211 元素边表示）。
    """
    if graph is None or node_id is None:
        return False
    if node_is_dynamic(graph.get_node(node_id)):
        return True
    return _neighbor_dynamic(graph, node_id, incoming)


def node_precision(node, graph=None) -> str:
    """Shared semantic node precision (bit | bus | constant | unknown)."""
    if node is None:
        return "unknown"
    if (node_is_function_call(node) or node_is_runtime_system_call(node)
            or node_is_dynamic(node)):
        return "unknown"
    return semantic_node_precision(node, graph)


def _is_scalar_node(node) -> bool:
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    if extra.get("is_array") or extra.get("array_element"):
        return False
    width = getattr(node, "width", None)
    return (isinstance(width, (tuple, list)) and len(width) >= 2
            and int(width[0]) == int(width[1]))


def _precision_from_layout(layout, items: list[dict]) -> tuple[str, bool]:
    if layout.precision == "unknown":
        return "unknown", False
    if layout.precision != "bit":
        return "bus", False
    if not items:
        return "bit", False
    if {it.get("precision", "bus") for it in items} <= {"bit"}:
        return "bit", False
    return "bus", True


def _target_precision(graph, target, items: list[dict]) -> tuple[str, bool]:
    if target.unknown is not None or not target.ok or target.node is None:
        return "unknown", False
    if node_is_dynamic(target.node):
        return "unknown", False
    return _precision_from_layout(classify_node(graph, target.node), items)


def query_precision(signal: str, items: list[dict], graph=None,
                    *, target=None, unknown: QueryUnknown | None = None
                    ) -> tuple[str, bool]:
    """Shared query precision + exact-row coarse_fallback rule (§3.4)."""
    if unknown is not None:
        return "unknown", False
    if target is None and graph is not None:
        target = resolve_target(graph, signal)
    if target is not None:
        return _target_precision(graph, target, items)
    node = graph.get_node(signal) if graph is not None else None
    if node is None:
        return "bus", False
    if node_is_dynamic(node):
        return "unknown", False
    return _precision_from_layout(classify_node(graph, node), items)


def resolve_node_id(graph, signal_id: str) -> str | None:
    """Shared semantic target id for stats/conditions/cycle root."""
    if graph is None:
        return None
    target = resolve_target(graph, signal_id)
    if target.ok and target.node is not None:
        return target.node.id
    return None


def _is_bit_node_for_stats(graph, node, node_id: str) -> bool:
    if semantic_bit_index(graph, node_id) is not None:
        return True
    return (node is not None
            and getattr(node, "parent_bit_start", None) is not None
            and getattr(node, "parent_bit_end", None) is not None
            and node.parent_bit_start == node.parent_bit_end)


def _stats_nodes(graph, node_id: str) -> set[str]:
    """Node ids whose DRIVER edges contribute to a bit/parent stats answer."""
    nodes = {node_id}
    node = graph.get_node(node_id)
    if node is None:
        return nodes
    parent = getattr(node, "parent", None)
    if parent not in graph or (node.extra or {}).get("array_element"):
        return nodes
    is_member = bool((node.extra or {}).get("packed_member"))
    if _is_bit_node_for_stats(graph, node, node_id) or is_member:
        nodes.add(parent)
    return nodes


def _target_physical_bit(node_id: str, node) -> int | None:
    """Metadata-only physical packed index of a bit node."""
    start = getattr(node, "parent_bit_start", None) if node is not None else None
    if start is not None:
        return int(start)
    return None


def _parent_edge_counts(graph, edge, parent: str, bit: int | None,
                        member_id: str | None = None) -> bool:
    """Parent BUS source participates only if it covers the queried member/bit.

    Direct whole/slice copies past an unsigned source's MSB are zero fill
    (constant 1'b0), so the parent source is not a semantic driver of that bit.
    Packed members use the same per-bit mapping across their whole range;
    expression operators, signed fills and unknown layouts stay conservative.
    """
    if bit is None:
        return True
    member = graph.get_node(member_id) if member_id else None
    if member is not None and (member.extra or {}).get("packed_member"):
        participated = packed_member_source_participates(graph, edge, member)
        if participated is False:
            return False
        if participated is True:
            return True
    src_node = graph.get_node(edge.src)
    dst_node = graph.get_node(parent)
    covered = ExprBitMapper.copy_source_covers_bit(
        edge, src_node, dst_node, bit)
    return covered is not False


def _slice_aggregate_range(node):
    """(root, lo, hi) for a multi-bit slice node, else None."""
    if node is None:
        return None
    root = getattr(node, "parent", None)
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if not root or start is None or end is None or start == end:
        return None
    return root, min(int(start), int(end)), max(int(start), int(end))


def _bit_in_aggregate(graph, other: str, root: str, lo: int, hi: int) -> bool:
    onode = graph.get_node(other)
    if onode is None or getattr(onode, "parent", None) != root:
        return False
    if (onode.extra or {}).get("array_element"):
        return False
    bit = _target_physical_bit(other, onode)
    return bit is not None and lo <= bit <= hi


def _aggregate_covered(graph, value: str, values: set[str]) -> bool:
    """A slice aggregate duplicates a bit child from the same root."""
    info = _slice_aggregate_range(graph.get_node(value))
    if info is None:
        return False
    root, lo, hi = info
    return any(other != value and _bit_in_aggregate(graph, other, root, lo, hi)
               for other in values)


def _without_covered_bits(graph, values: set[str]) -> set[str]:
    """Drop bit children covered by a parent bus or slice aggregate."""
    out = set()
    for value in values:
        node = graph.get_node(value)
        root = getattr(node, "parent", None) if node is not None else None
        if root and root in values:
            continue
        if _aggregate_covered(graph, value, values):
            continue
        out.add(value)
    return out


def _parent_edge_redundant(graph, node_id, edge, parent) -> bool:
    if has_typed_child_from(graph, node_id, edge, parent=parent):
        return True
    member_node = graph.get_node(node_id)
    if member_node is None or not (member_node.extra or {}).get("packed_member"):
        return False
    for msrc in graph.predecessors(node_id):
        for medge in graph.get_edges(msrc, node_id):
            if (medge.kind == EdgeKind.DRIVER
                    and (medge.extra or {}).get("concat_materialized")):
                return True
    return False


def _folded_edge_conditional(edge) -> bool | None:
    """Conditional state after constant fold: None = provably-false (skip)."""
    truth = edge_condition_truth(edge)
    if truth is False:
        return None
    if truth is True:
        return False
    return bool(getattr(edge, "condition", ""))


def _driver_edge_state(graph, edge, dst: str, node_id: str, parent: str | None,
                       target_bit: int | None,
                       member_id: str | None = None) -> bool | None:
    """True/False = unconditional/conditional driver edge; None = ignore."""
    if getattr(edge.kind, "name", "") != "DRIVER":
        return None
    if parent is None or dst != parent or node_id == parent:
        return _folded_edge_conditional(edge)
    if _parent_edge_redundant(graph, node_id, edge, parent):
        return None
    if not _parent_edge_counts(graph, edge, parent, target_bit, member_id):
        return None
    return _folded_edge_conditional(edge)


def _typed_driver_keys(graph, edge, node_id: str,
                       parent: str | None) -> set[tuple]:
    """Driver identity keys for class-3 children and their coarse parents."""
    identities = typed_parent_identities(edge.extra)
    if identities:
        return {identity_key(identity) for identity in identities}
    if not isinstance(getattr(edge, "src_end", None), (LiteralRef, RepeatRef)):
        return set()
    if not has_typed_child_from(graph, node_id, edge, parent=parent):
        return set()
    return {identity_key(typed_parent_identity(edge))}


def _driver_sets(graph, stats_nodes: set[str], node_id: str,
                 parent: str | None) -> tuple[int, int, bool]:
    node = graph.get_node(node_id)
    target_bit = _target_physical_bit(node_id, node) if parent is not None else None
    if (target_bit is not None and parent in graph.nodes()
            and _is_single_bit_target(node)):
        return _bit_driver_sets(graph, node_id, parent)
    return _whole_target_driver_sets(graph, stats_nodes, node_id, parent, target_bit)


def _is_single_bit_target(node) -> bool:
    if node is None:
        return False
    extra = getattr(node, "extra", None) or {}
    if extra.get("array_element") or extra.get("is_array"):
        return False
    start = getattr(node, "parent_bit_start", None)
    end = getattr(node, "parent_bit_end", None)
    if start is not None and end is not None:
        return int(start) == int(end)
    width = getattr(node, "width", None)
    return (isinstance(width, (tuple, list)) and len(width) >= 2
            and int(width[0]) == int(width[1]))


def _conditional_candidate_key(candidate) -> tuple | None:
    """Identity for conditional-branch and overlapping-slice candidates.

    Branch and slice groups share one counting set; the leading tag keeps
    their identities disjoint so each group is still counted exactly once.
    Parent-bus candidates keep source-id accounting.
    """
    if candidate.owner == "parent":
        return None
    branch = conditional_branch_key(candidate)
    if branch is not None:
        return ("conditional_branch", branch)
    if candidate.owner == "slice":
        overlap = slice_assignment_key(candidate)
        if overlap is not None:
            return ("slice_assignment", overlap)
    return None


def _bit_driver_sets(graph, node_id: str,
                     parent: str) -> tuple[int, int, bool]:
    legacy_srcs: set[str] = set()
    legacy_unconditional: set[str] = set()
    typed_keys: set[tuple] = set()
    typed_unconditional: set[tuple] = set()
    grouped_keys: set[tuple] = set()
    grouped_unconditional: set[tuple] = set()
    conditional = False
    bit = _target_physical_bit(node_id, graph.get_node(node_id))
    for candidate in bit_driver_candidates(graph, node_id, bit):
        src = candidate.src
        if src in (node_id, parent):
            continue  # skip P71 self/port artifact
        state = _driver_edge_state(graph, candidate.edge, candidate.dst,
                                   node_id, parent, bit, node_id)
        if state is None:
            continue
        # Conditional-branch grouping keeps C-243 one-assignment semantics for
        # typed conditional arms (query authority unchanged; P215.3.2f only
        # widens which edges are typed, not how a branch statement is counted).
        grouped = _conditional_candidate_key(candidate)
        if grouped is not None:
            grouped_keys.add(grouped)
            if state:
                conditional = True
            else:
                grouped_unconditional.add(grouped)
            continue
        keys = _typed_driver_keys(graph, candidate.edge, node_id, parent)
        if keys:
            typed_keys.update(keys)
            if state:
                conditional = True
            else:
                typed_unconditional.update(keys)
            continue
        legacy_srcs.add(src)
        if state:
            conditional = True
        else:
            legacy_unconditional.add(src)
    legacy_srcs = _without_covered_bits(graph, legacy_srcs)
    legacy_unconditional = _without_covered_bits(graph, legacy_unconditional)
    return (len(legacy_srcs) + len(typed_keys) + len(grouped_keys),
            len(legacy_unconditional) + len(typed_unconditional)
            + len(grouped_unconditional), conditional)

def _collect_target_edge_sets(graph, stats_nodes, node_id, parent, target_bit,
                              legacy_srcs, legacy_unconditional,
                              typed_keys, typed_unconditional) -> bool:
    conditional = False
    for src, dst in graph.edges():
        if dst not in stats_nodes or src in (node_id, parent):
            continue  # skip P71 self/port artifact
        for edge in graph.get_edges(src, dst):
            state = _driver_edge_state(graph, edge, dst, node_id, parent,
                                       target_bit, node_id)
            if state is None:
                continue
            keys = _typed_driver_keys(graph, edge, node_id, parent)
            if keys:
                typed_keys.update(keys)
                if state:
                    conditional = True
                else:
                    typed_unconditional.update(keys)
                continue
            legacy_srcs.add(src)
            if state:
                conditional = True
            else:
                legacy_unconditional.add(src)
    return conditional


def _whole_target_needs_overrides(node, parent) -> bool:
    if node is None or parent is not None:
        return False
    width = getattr(node, "width", None)
    extra = node.extra or {}
    return (isinstance(width, (tuple, list))
            and abs(int(width[0]) - int(width[1])) + 1 > 1
            and not extra.get("packed_member") and not extra.get("array_element"))


def _override_bit_children(graph, node_id):
    for nid in list(graph.nodes()):
        cnode = graph.get_node(nid)
        if cnode is not None and getattr(cnode, "parent", None) == node_id:
            yield nid


def _override_child_edges(graph, nid):
    for osrc in graph.predecessors(nid):
        for oedge in graph.get_edges(osrc, nid):
            if (oedge.kind == EdgeKind.DRIVER
                    and not (oedge.extra or {}).get(
                        "typed_applicability_parent")):
                yield osrc, oedge


def _collect_override_facts(graph, node_id, srcs, unconditional) -> bool:
    conditional = False
    for nid in _override_bit_children(graph, node_id):
        for osrc, oedge in _override_child_edges(graph, nid):
            state = _folded_edge_conditional(oedge)
            if state is None:
                continue
            srcs.add(osrc)
            if state:
                conditional = True
            else:
                unconditional.add(osrc)
    return conditional


def _whole_target_driver_sets(graph, stats_nodes: set[str], node_id: str,
                        parent: str | None, target_bit: int | None) -> tuple[int, int, bool]:
    legacy_srcs: set[str] = set()
    legacy_unconditional: set[str] = set()
    typed_keys: set[tuple] = set()
    typed_unconditional: set[tuple] = set()
    override_srcs: set[str] = set()
    override_unconditional: set[str] = set()
    conditional = _collect_target_edge_sets(
        graph, stats_nodes, node_id, parent, target_bit,
        legacy_srcs, legacy_unconditional, typed_keys, typed_unconditional)
    node = graph.get_node(node_id)
    if _whole_target_needs_overrides(node, parent):
        cond = _collect_override_facts(graph, node_id, override_srcs,
                                       override_unconditional)
        conditional = conditional or cond
    legacy_srcs = _without_covered_bits(graph, legacy_srcs)
    legacy_unconditional = _without_covered_bits(graph, legacy_unconditional)
    legacy_srcs |= override_srcs
    legacy_unconditional |= override_unconditional
    return (len(legacy_srcs) + len(typed_keys),
            len(legacy_unconditional) + len(typed_unconditional),
            conditional)

@dataclass(frozen=True)
class DriverStatsResult:
    count: int
    multi_driver: bool
    conditional: bool
    unknown: QueryUnknown | None = None


def _driver_is_conditional(graph, node_id: str, nid: str) -> bool:
    for prev in graph.predecessors(node_id):
        if prev != nid:
            continue
        for edge in graph.get_edges(prev, node_id):
            if getattr(edge, "condition", ""):
                return True
    return False


def _exact_subset_stats(graph, node_id: str, exact_nodes) -> tuple[int, bool, bool]:
    ids = []
    for node in exact_nodes:
        nid = getattr(node, "id", None)
        if nid and nid != node_id and nid not in ids:
            ids.append(nid)
    conditional = False
    unconditional = 0
    for nid in ids:
        if graph.get_node(nid) is not None and _driver_is_conditional(
                graph, node_id, nid):
            conditional = True
        else:
            unconditional += 1
    return len(ids), unconditional >= 2, conditional


def _stats_target_or_early(graph, node_id):
    """Return (stable_id, early_result); early_result set when no exact target."""
    if graph is None or node_id is None:
        return None, DriverStatsResult(0, False, False, None)
    target = resolve_target(graph, node_id)
    if target.unknown is not None:
        return None, DriverStatsResult(0, False, False, target.unknown)
    if not target.ok or target.node is None:
        if target.resolution in ("ambiguous", "not_found"):
            return None, DriverStatsResult(0, False, False, None)
        return None, DriverStatsResult(0, False, False, target.unknown)
    layout = classify_node(graph, target.node)
    if layout.unknown is not None:
        return None, DriverStatsResult(0, False, False, layout.unknown)
    conn_unknown = connection_stats_unknown(graph, target.node.id)
    if conn_unknown is not None:
        return None, DriverStatsResult(0, False, False, conn_unknown)
    return target.node.id, None


def _literal_target_ids(graph, node_id: str) -> list[str]:
    targets = [node_id]
    prefix = node_id + "["
    for nid in graph.nodes():
        if nid[:len(prefix)] != prefix:
            continue
        node = graph.get_node(nid)
        if node is not None and getattr(node, "parent", None) == node_id:
            targets.append(nid)
    return targets


def _target_driver_identities(graph, dst: str):
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                identity = assignment_identity(edge)
                if identity is not None:
                    yield identity


def _literal_assignment_identities(graph, node_id: str | None) -> int:
    if graph is None or not node_id:
        return 0
    identities = set()
    for dst in _literal_target_ids(graph, node_id):
        identities.update(_target_driver_identities(graph, dst))
    return len(identities)


def _reconcile_exact_count(srcs: int, outcome, node_id: str | None = None,
                           exact_expands: bool = False,
                           graph=None) -> int:
    """Blend structural edge count with the exact node subset (Q04).

    The contract is "distinct exact drivers excluding the target/self node": a
    self-loop keeps the driver list (``[a, y]``) but counts ``1``.  An all-
    constant (literal-only) exact subset uses ``min(structural srcs, distinct
    exact)`` (or distinct exact when structural stats see no sources), so a
    constant-folded bitwise target (``(a & b) & 1'b0`` -> ``["1'b0"]``) counts
    the canonical folded literal, not the superseded signal operands.  When a
    whole target is driven by a bit-select source, structural stats see one
    edge while the exact subset expands the bit through its parent bus, so the
    exact subset is authoritative for that expansion.
    """
    if outcome is None:
        return srcs
    unique = {getattr(n, "id", None) for n in outcome.nodes} - {None}
    if node_id is not None:
        unique.discard(node_id)
    if not unique:
        return srcs
    if _all_const_exact(outcome, unique) and outcome.unknown is None:
        return _literal_exact_count(srcs, len(unique), node_id, graph)
    if srcs == 0 or exact_expands:
        return len(unique)
    return min(srcs, len(unique))


def _all_const_exact(outcome, unique) -> bool:
    return all(
        getattr(getattr(n, "kind", None), "name", "") == "CONST"
        for n in outcome.nodes if getattr(n, "id", None) in unique)


def _literal_exact_count(srcs: int, unique_count: int,
                         node_id: str | None, graph) -> int:
    identities = _literal_assignment_identities(graph, node_id)
    if identities <= 1:
        return min(srcs, unique_count) if srcs else unique_count
    return srcs


def _is_multi_bit_node(node) -> bool:
    width = getattr(node, "width", None) if node is not None else None
    return (isinstance(width, (tuple, list)) and len(width) >= 2
            and int(width[0]) != int(width[1]))


def _has_driver_edge(graph, src: str, dst: str) -> bool:
    return any(e.kind == EdgeKind.DRIVER
               for e in graph.get_edges(src, dst))


def _bit_select_source_expansion(graph, node_id: str,
                                 stats_nodes: set[str]) -> bool:
    """True when a multi-bit target has a DRIVER source that is a bit child.

    Structural ``_driver_sets`` counts such a bit-select edge as one source,
    but the exact fanin subset expands the bit via its parent bus drivers.
    """
    if not _is_multi_bit_node(graph.get_node(node_id)):
        return False
    for src, dst in graph.edges():
        if dst not in stats_nodes:
            continue
        snode = graph.get_node(src)
        if snode is None or not getattr(snode, "parent", None):
            continue
        if _has_driver_edge(graph, src, dst):
            return True
    return False


def driver_stats_outcome(graph, node_id: str | None, outcome=None) -> DriverStatsResult:
    """Exact-subset stats with explicit unknown; conservative deps never counted.

    [P218 Q04] The count is derived from the same exact driver subset the query
    returns, so ``driver_count`` can never disagree with ``drivers`` (empty
    drivers => 0; deep/transitive results count every distinct exact driver).
    """
    if outcome is not None and not outcome.nodes:
        return DriverStatsResult(0, False, False, outcome.unknown)
    stable, early = _stats_target_or_early(graph, node_id)
    if early is not None:
        return early
    node = graph.get_node(stable)
    parent = getattr(node, "parent", None) if node is not None else None
    stats_nodes = _stats_nodes(graph, stable)
    srcs, unconditional, conditional = _driver_sets(
        graph, stats_nodes, stable, parent)
    facts = connection_facts(graph, stable)
    if facts:
        srcs += len(facts)
        unconditional += len(facts)
    exact_expands = _bit_select_source_expansion(graph, stable, stats_nodes)
    srcs = _reconcile_exact_count(srcs, outcome, stable, exact_expands,
                                  graph=graph)
    multi = _exact_multi_driver(stable, unconditional, conditional, outcome,
                                exact_expands)
    return DriverStatsResult(srcs, multi, conditional,
                             outcome.unknown if outcome is not None else None)


def _exact_multi_driver(stable, unconditional: int, conditional: bool,
                        outcome, exact_expands: bool = False) -> bool:
    """Q04: deep-expanded exact subset with >=2 non-self drivers is multi."""
    if unconditional >= 2:
        return True
    if conditional or outcome is None or not exact_expands:
        return False
    exact_ids = {getattr(n, "id", None) for n in outcome.nodes} - {None, stable}
    return len(exact_ids) >= 2


def driver_stats(graph, node_id: str | None) -> tuple[int, bool, bool]:
    """Direct driver stats wrapper sharing the target outcome authority."""
    result = driver_stats_outcome(graph, node_id)
    return result.count, result.multi_driver, result.conditional


def detect_cycles(graph, root: str | None, reverse: bool,
                  max_nodes: int = 20000, max_edges: int = 100000) -> bool | None:
    """[iter_321 / PLAN P26.1] 从查询根沿遍历方向检测可达环。

    reverse=True (fanin): 沿 predecessors；False (fanout): successors。
    capped 三态：True=有环；False=无环；None=触顶无法判定（不静默当 false）。
    """
    if graph is None or root is None or root not in graph:
        return False
    color: dict[str, int] = {root: 1}
    neighbor = (lambda n: graph.predecessors(n) if reverse else graph.successors(n))
    stack: list[tuple[str, object]] = [(root, iter(list(neighbor(root))))]
    nodes = 1
    edges = 0
    while stack:
        cur, it = stack[-1]
        advanced = False
        for nxt in it:
            edges += 1
            if edges > max_edges:
                return None
            state = color.get(nxt, 0)
            if state == 0:
                nodes += 1
                if nodes > max_nodes:
                    return None
                color[nxt] = 1
                stack.append((nxt, iter(list(neighbor(nxt)))))
                advanced = True
                break
            if state == 1:
                return True
        if not advanced:
            color[cur] = 2
            stack.pop()
    return False


def truncated_by_depth(graph, items: list[dict], depth: int | None,
                       reverse: bool) -> bool:
    """[iter_321 / PLAN P26.1] depth 边界节点是否仍有未展开的边。"""
    if graph is None or depth is None:
        return False
    neighbor = (lambda n: graph.predecessors(n) if reverse else graph.successors(n))
    for item in items:
        nid = item.get("id")
        if not nid or item.get("distance") != depth or nid not in graph:
            continue
        if next(iter(neighbor(nid)), None) is not None:
            return True
    return False


class SignalResolutionError(ValueError):
    """[iter_329 / PLAN P33.1] 信号无法唯一解析到图节点。"""

    def __init__(self, message: str, *, error_code: str, resolution: str,
                 candidates: list[str] | None = None,
                 suggestions: list[str] | None = None):
        super().__init__(message)
        self.error_code = error_code
        self.resolution = resolution
        self.candidates = candidates or []
        self.suggestions = suggestions or []



_SUGGESTION_RANK = {"same_parent": 0, "segment_gap": 1, "leaf_only": 2}


def _parent_segments(path: str) -> list[str]:
    return path.rsplit(".", 1)[0].split(".") if "." in path else []


def _one_segment_gap(req: list[str], cand: list[str]) -> bool:
    if len(cand) == len(req) + 1:
        return any(cand[:i] + cand[i + 1:] == req for i in range(len(cand)))
    if len(req) == len(cand) + 1:
        return any(req[:i] + req[i + 1:] == cand for i in range(len(req)))
    return False


def _hierarchy_kind(raw: str, candidate: str) -> str:
    req_parent = _parent_segments(raw)
    cand_parent = _parent_segments(candidate)
    if req_parent == cand_parent:
        return "same_parent"
    req_text = ".".join(req_parent)
    cand_text = ".".join(cand_parent)
    if req_text and cand_text.endswith("." + req_text):
        if len(cand_parent) == len(req_parent):
            return "same_parent"
        if len(cand_parent) == len(req_parent) + 1:
            return "segment_gap"
    if cand_text and req_text.endswith("." + cand_text):
        if len(req_parent) == len(cand_parent) + 1:
            return "segment_gap"
    return "segment_gap" if _one_segment_gap(req_parent, cand_parent) else "leaf_only"


def _skip_bit_hint_suggestion(graph, node_id, node, all_nodes) -> bool:
    if node is None:
        return False
    parent = getattr(node, "parent", None)
    if parent not in all_nodes:
        return False
    extra = getattr(node, "extra", None) or {}
    return (semantic_bit_index(graph, node_id) is not None
            or bool(extra.get("array_element"))
            or extra.get("ref_select") in ("bit", "range"))


def signal_suggestions(graph, raw: str, max_suggestions: int = 10) -> list[dict]:
    """Rank leaf-name suggestions by hierarchy closeness (P202.3).

    ``same_parent`` > ``segment_gap`` (exactly one hierarchy segment missing or
    added) > ``leaf_only``.  The strings remain available in ``suggestions``;
    ``suggestion_details`` carries the kind for callers.
    """
    norm = (raw or "").strip()
    if norm.startswith("$root."):
        norm = norm[len("$root."):]
    leaf = norm.split(".")[-1].split("[")[0]
    if not leaf:
        return []
    rows = []
    all_nodes = set(graph.nodes())
    for node_id in all_nodes:
        if leaf.lower() not in node_id.lower():
            continue
        node = graph.get_node(node_id) if hasattr(graph, "get_node") else None
        if _skip_bit_hint_suggestion(graph, node_id, node, all_nodes):
            continue
        kind = _hierarchy_kind(norm, node_id)
        rows.append({
            "id": node_id,
            "suggestion_kind": kind,
            "exact_leaf": node_id.split(".")[-1].split("[")[0].lower() == leaf.lower(),
        })
    rows.sort(key=lambda r: (_SUGGESTION_RANK[r["suggestion_kind"]],
                             0 if r["exact_leaf"] else 1,
                             len(r["id"]), r["id"]))
    return rows[:max_suggestions]

def resolve_signal(graph, raw: str, max_candidates: int = 20,
                   accept_unique_segment_gap: bool = False) -> dict:
    """Shared TargetOutcome-backed signal resolution (identity + query unknown)."""
    if graph is None:
        return {"ok": False, "status": "not_found", "resolved": None,
                "candidates": [], "suggestions": [], "bit_fallback": False,
                "query_unknown": None}
    raw = (raw or "").strip()
    if raw.startswith("$root."):
        raw = raw[len("$root."):]
    target = resolve_target(
        graph, raw, accept_unique_segment_gap=accept_unique_segment_gap)
    if target.resolution == "not_found" and accept_unique_segment_gap:
        details = signal_suggestions(graph, raw)
        gaps = [d for d in details if d["suggestion_kind"] == "segment_gap"]
        if len(gaps) == 1:
            chosen = gaps[0]["id"]
            target = resolve_target(graph, chosen)
            from sv_query.trace.core.query.query_provenance import TargetOutcome
            target = TargetOutcome(
                requested=raw, resolved_signal=chosen,
                resolution="segment_gap_accepted", ok=True,
                node=target.node, unknown=target.unknown)
    candidates = []
    suggestions = []
    suggestion_details = []
    if target.resolution == "ambiguous":
        suffix = "." + raw
        candidates = sorted(n for n in graph.nodes() if n.endswith(suffix))[
            :max_candidates]
    elif target.resolution == "not_found":
        suggestion_details = signal_suggestions(graph, raw)
        suggestions = [d["id"] for d in suggestion_details]
    result = {
        "ok": target.ok,
        "status": target.resolution,
        "resolved": target.resolved_signal,
        "candidates": candidates,
        "suggestions": suggestions,
        "bit_fallback": target.resolution == "bit_unknown",
        "query_unknown": target.unknown,
    }
    if suggestion_details:
        result["suggestion_details"] = suggestion_details
    if target.resolution == "segment_gap_accepted":
        result["accepted_from"] = raw
        result["accepted_kind"] = "segment_gap"
        result["suggestion_details"] = []
    return result


def edge_evidence_dict(edge) -> dict:
    """[iter_333 / PLAN P37.1] 单条边的源码/条件证据（轻量，不重读源码）。"""
    loc = getattr(edge, "source_location", None)
    has_loc = loc is not None and not loc.is_empty()
    return {
        "kind": getattr(getattr(edge, "kind", None), "name", ""),
        "assign_type": getattr(edge, "assign_type", ""),
        "condition": getattr(edge, "condition", "") or getattr(edge, "effective_condition", ""),
        "expression": getattr(edge, "expression", ""),
        "file": loc.file if has_loc else None,
        "line": loc.line_start if has_loc else None,
    }


def attach_edge_evidence(graph, target: str, items: list[dict], reverse: bool) -> None:
    """[iter_333 / PLAN P37.1] 给 fanin/fanout 的每个 driver/load 挂边证据。

    reverse=True: fanin (item.id -> target)
    reverse=False: fanout (target -> item.id)
    """
    for item in items:
        nid = item.get("id")
        if not nid:
            continue
        src, dst = (nid, target) if reverse else (target, nid)
        edges = graph.get_edges(src, dst) if graph is not None else []
        if not edges:
            item["evidence"] = None
            continue
        edge = next((e for e in edges if getattr(e, "condition_ast", None) is not None), edges[0])
        item["evidence"] = edge_evidence_dict(edge)


def resolution_error_message(raw: str, result: dict) -> str:
    status = result.get("status")
    if status == "ambiguous":
        cands = ", ".join(result.get("candidates", [])[:8])
        total = result.get("match_count", len(result.get("candidates", [])))
        return (f"signal {raw!r} is ambiguous ({total} matches); "
                f"use a longer path or one of: {cands}")
    sugg = ", ".join(result.get("suggestions", [])[:8])
    msg = f"signal {raw!r} not found in graph"
    if sugg:
        msg += f"; candidates: {sugg}"
    return msg


def resolution_fields(result: dict) -> dict:
    """把 resolve_signal 结果转成 JSON 字段（trace signal 通用）。"""
    return {
        "resolved_signal": result.get("resolved"),
        "resolution": result.get("status"),
        "candidates": result.get("candidates", []),
        "suggestions": result.get("suggestions", []),
    }


def _edge_condition_text(edge) -> str:
    """Single condition-text authority (bit_drivers.edge_condition_text)."""
    return edge_condition_text(edge)


# [iter_320 / PLAN P24.1] 多路径枚举上限：防止组合爆炸
MAX_PATHS_PER_NODE = 8
MAX_PATH_DEPTH = 20
MAX_PATH_EXPANSIONS = 5000


def _condition_edges(edge) -> bool:
    return getattr(edge.kind, "name", "") in ("DRIVER", "CONNECTION")


def _build_condition_adjacency(graph, reverse: bool) -> dict[str, list[tuple[str, object]]]:
    """条件路径邻接（node→root DFS）。

    fanin (reverse=True): 沿数据流 node→root → 正向邻接 u→v。
    fanout: 路径 root→node，从 node 反向走到 root → 反向邻接 v→(u,edge)。
    """
    adj: dict[str, list[tuple[str, object]]] = {}
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if not _condition_edges(edge):
                continue
            if edge_condition_truth(edge) is False:
                continue
            if reverse:
                adj.setdefault(src, []).append((dst, edge))
            else:
                adj.setdefault(dst, []).append((src, edge))
    return adj


def _find_paths(node: str, root: str, back_adj: dict) -> tuple[list[list], bool]:
    """枚举 node→root 的简单路径（最多 MAX_PATHS_PER_NODE 条）。

    返回 (paths, truncated)。truncated=True 表示命中路径数/深度/展开预算上限。
    """
    paths: list[list] = []
    truncated = False
    expansions = 0
    visited = {node}
    edges: list = []

    def dfs(cur: str) -> None:
        nonlocal truncated, expansions
        if len(paths) >= MAX_PATHS_PER_NODE or expansions >= MAX_PATH_EXPANSIONS:
            truncated = True
            return
        if cur == root:
            paths.append(list(edges))
            return
        if len(edges) >= MAX_PATH_DEPTH:
            truncated = True
            return
        for parent, edge in back_adj.get(cur, ()):  # type: ignore[arg-type]
            if parent in visited:
                continue
            expansions += 1
            if expansions > MAX_PATH_EXPANSIONS:
                truncated = True
                return
            visited.add(parent)
            edges.append(edge)
            dfs(parent)
            edges.pop()
            visited.remove(parent)
            if len(paths) >= MAX_PATHS_PER_NODE:
                truncated = True
                return

    dfs(node)
    return paths, truncated


def _path_condition(path: list, reverse: bool) -> tuple[str | None, list[str]]:
    """一条路径的条件：path 是 node→root 的边序列；fanout 反向成 root→node。

    Returns ``(None, [])`` when any edge condition is provably false.  A path
    whose every edge is provably true is unconditionally contributing: raw
    path text is preserved while the selected condition text is empty.
    """
    ordered = path if reverse else list(reversed(path))
    parts = []
    all_true = True
    for e in ordered:
        truth = edge_condition_truth(e)
        if truth is False:
            return None, []
        text = _edge_condition_text(e)
        if text and truth is not True:
            all_true = False
        if text:
            parts.append(text)
    if all_true:
        return "", parts
    combined = " && ".join(f"({c})" if len(parts) > 1 else c for c in parts)
    return combined, parts


def _or_conditions(conds: list[str]) -> str:
    """条件 OR；为空表示无条件。调用方需先处理空条件路径。"""
    if not conds:
        return ""
    if len(conds) == 1:
        return conds[0]
    return " || ".join(f"({c})" for c in conds)


def _direct_paths(graph, nid: str, eps: list[str], reverse: bool) -> list[dict]:
    """直接边条件（depth=1 / 路径枚举失败时的回退）。"""
    paths: list[dict] = []
    if nid not in graph:
        return paths
    for ep in eps:
        if ep not in graph:
            continue
        src, dst = (nid, ep) if reverse else (ep, nid)
        for edge in graph.get_edges(src, dst):
            if getattr(edge.kind, "name", "") == "BIT_SELECT":
                continue
            truth = edge_condition_truth(edge)
            if truth is False:
                continue
            text = _edge_condition_text(edge)
            raw_path = [text] if text else []
            if truth is True:
                paths.append({"condition": "", "path": raw_path})
            else:
                paths.append({"condition": text, "path": raw_path})
    return paths


def _unconditional_state(path_infos: list[dict]):
    if not path_infos:
        return None
    return any(not x.get("condition") for x in path_infos)


def _condition_status(uncond):
    if uncond is None:
        return "unknown"
    return "unconditional" if uncond else "conditional"


def _condition_text(uncond, conds, simplified):
    if uncond is None or uncond:
        return "", ""
    return _or_conditions(conds), _or_conditions(simplified)


def _apply_paths(item: dict, path_infos: list[dict], truncated: bool) -> list[str]:
    """把路径结果写进 item；原始条件保留，附加化简/分析派生字段。"""
    conds = []
    simplified = []
    analyses = []
    for info in path_infos:
        raw = info.get("condition", "")
        ana = analyze_condition(raw)
        info["simplified"] = ana["simplified"]
        info["analysis"] = ana
        if raw:
            conds.append(raw)
            simplified.append(ana["simplified"])
            analyses.append(ana)
    # [P199.7] Tri-state: no path/edge evidence is unknown, not conditional.
    uncond = _unconditional_state(path_infos)
    condition, condition_simplified = _condition_text(uncond, conds, simplified)
    item["condition_paths"] = path_infos
    item["conditions"] = conds
    item["conditions_simplified"] = simplified
    item["condition_path"] = path_infos[0]["path"] if path_infos else []
    item["condition_unconditional"] = uncond
    item["condition_status"] = _condition_status(uncond)
    item["condition"] = condition
    item["condition_simplified"] = condition_simplified
    item["condition_analysis"] = {
        "changed": any(a["changed"] for a in analyses),
        "method": "local_bool_v1",
        "confidence": ("unknown" if any(a["analysis_incomplete"] for a in analyses)
                       else "atom_identity"),
        "four_state_safe": all(a["four_state_safe"] for a in analyses),
        "tautology": (uncond is True) or any(
            a["tautology"] for a in analyses),
        "unsat": bool(analyses) and all(a["unsat"] for a in analyses),
        "analysis_incomplete": any(a["analysis_incomplete"] for a in analyses),
        "error": None,
    }
    item["condition_analysis_incomplete"] = item["condition_analysis"]["analysis_incomplete"]
    item["condition_truncated"] = truncated
    return conds


def attach_edge_conditions(graph, items: list[dict], endpoints: list[str | None],
                           reverse: bool, depth: int | None = None) -> list[str]:
    """给 fanin/fanout 结果补条件（直接边 + 多路径 OR）。

    每节点输出：
      - condition: 直接边 OR / 多路径 OR（`(p1) || (p2)`）；无条件路径 -> ""
      - conditions: 保留原本多条件（直接边原列表 / 每路径组合）
      - condition_paths: [{condition, path:[原始条件...]}, ...]
      - condition_path: 第一条路径的原始条件（兼容 P23）
      - condition_unconditional: true/false/None; None = no path/edge evidence
      - condition_status: unconditional|conditional|unknown
      - condition_truncated: 路径枚举是否触顶
    depth=1 只取直接边；depth=None/递归才枚举多路径。
    """
    if graph is None:
        return []
    # sig 与 _root 可能是同一节点：去重，避免同一条边被算两次
    eps = list(dict.fromkeys(e for e in endpoints if e))
    root = next((e for e in eps if e in graph), None)
    all_conditions: list[str] = []
    adj = None
    if depth != 1:
        adj = _build_condition_adjacency(graph, reverse)

    for item in items:
        nid = item.get("id")
        path_infos: list[dict] = []
        truncated = False
        if nid and nid != root and root and adj is not None:
            paths, truncated = _find_paths(nid, root, adj)
            for path in paths:
                text, raw = _path_condition(path, reverse)
                if text is None:
                    continue
                path_infos.append({"condition": text, "path": raw})
        if not path_infos:
            # depth=1，或位提升等图上无完整路径：回退直接边（不猜测路径）
            path_infos = _direct_paths(graph, nid, eps, reverse)
            truncated = False
        if not path_infos and nid and root and nid != root:
            for conds in bit_virtual_condition_paths(graph, nid, root):
                parts = [c for c in conds if c]
                combined = " && ".join(
                    f"({c})" if len(parts) > 1 else c for c in parts)
                path_infos.append({"condition": combined, "path": parts})
            truncated = False
        for c in _apply_paths(item, path_infos, truncated):
            if c not in all_conditions:
                all_conditions.append(c)

    return all_conditions


def _node_to_dict(node, graph=None) -> dict:
    """[B2 2026-07-03] Convert TraceNode to dict with module + width info.

    暴露 module (for --module filter) + width_msb/width_lsb/width (for --width-min/max).
    原有 id/kind/distance 字段保留 (向后兼容).
    """
    width_tuple = getattr(node, "width", (0, 0))
    if isinstance(width_tuple, (tuple, list)) and len(width_tuple) >= 2:
        width_msb = width_tuple[0]
        width_lsb = width_tuple[1]
        width = abs(width_msb - width_lsb) + 1
    else:
        width_msb = width_lsb = width = 0
    return {
        "id": node.id,
        "kind": getattr(node, "kind", "UNKNOWN").name if hasattr(node, "kind") else "UNKNOWN",
        "module": getattr(node, "module", ""),
        "width_msb": width_msb,
        "width_lsb": width_lsb,
        "width": width,
        "distance": getattr(node, "distance", 1) if hasattr(node, "distance") else 1,
        # [iter_303 / PLAN P13.2] 结果粒度标记（bit/bus/constant）
        "precision": node_precision(node, graph),
        # [iter_304 / PLAN P13.3] 图元数据（signedness / 位段归属）
        "is_signed": getattr(node, "is_signed", None),
        "parent": getattr(node, "parent", None),
        "bit_range": getattr(node, "bit_range", None),
        # [iter_308 / PLAN P14.1] 动态索引（运行期决定）
        "dynamic_index": node_or_parent_dynamic(graph, node),
        # P208.2c: dynamic update/select condition, value precision may stay known
        "dynamic_control": node_has_dynamic_control(node),
        # [iter_313 / PLAN P18.2] 函数调用结果（未 inline，仅诚实标记）
        "function_call": node_is_function_call(node),
        "runtime_system_call": node_is_runtime_system_call(node),
        # [iter_318 / PLAN P22.1] 由 attach_edge_conditions 填（直接边条件）
        "condition": "",
        "conditions": [],
        "condition_path": [],
        "condition_paths": [],
        "condition_unconditional": None,
        "condition_status": "unknown",
        "condition_truncated": False,
        # [iter_349 / PLAN P48] 派生字段（原始条件不改写）
        "condition_simplified": "",
        "conditions_simplified": [],
        "condition_analysis": {
            "changed": False, "method": "local_bool_v1",
            "confidence": "atom_identity", "four_state_safe": True,
            "tautology": False, "unsat": False, "analysis_incomplete": False,
            "error": None,
        },
        "condition_analysis_incomplete": False,
    }


def attach_distances(graph, root: str, items: list[dict], reverse: bool = False) -> None:
    """[iter_278] 给 loads/drivers 结果填**真实跳数** (就地改 `distance` 字段)。

    历史: `_node_to_dict` 一直写 `distance=1`（KNOWN_LIMITATIONS §3.3-2），因为
    TraceNode 上没有深度信息，而**不能**在共享节点上写属性（同一图会被多次查询）。

    这里在响应组装阶段做一次 BFS（fanout 沿 successors / fanin 沿 predecessors），
    按最短跳数填 distance。只在内存 dict 上写，不碰图节点。
    """
    if graph is None or not items:
        return
    # [iter_303 / P13.2] 位查询可能查"图中不存在的位"（由 fanin 回退父总线回答）；
    # root 不在图里时 BFS 会抛 networkx 错误，这里保持 distance 默认值即可。
    if root not in graph:
        return
    from collections import deque

    adj = (lambda n: list(graph.predecessors(n))) if reverse else (lambda n: list(graph.successors(n)))
    depth = {root: 0}
    q = deque([root])
    remaining = {it["id"] for it in items}
    while q and remaining:
        cur = q.popleft()
        for nxt in adj(cur):
            if nxt in depth:
                continue
            depth[nxt] = depth[cur] + 1
            if nxt in remaining:
                remaining.discard(nxt)
            q.append(nxt)
    for it in items:
        it["distance"] = depth.get(it["id"], it.get("distance", 1))


def _apply_filters(
    items: list[dict],
    type_filter: str | None = None,
    module_filter: str | None = None,
    width_min: int | None = None,
    width_max: int | None = None,
    exclude: str | None = None,
) -> list[dict]:
    """[B2 2026-07-03] Apply 5 filters to driver/load dicts.

    Uses fnmatch (NOT regex - project discipline: no regex in src/sv_query/trace/core/).
    Returns filtered list (preserves order). Empty list if all filtered out.
    """
    import fnmatch
    out = items
    if type_filter:
        types = {t.strip().upper() for t in type_filter.split(",") if t.strip()}
        out = [d for d in out if d.get("kind", "").upper() in types]
    if module_filter:
        # [Phase 8 / Fix F 2026-7-14] Include CONST literal nodes regardless of module
        # Reason: literal drivers like '0', '1' from `q <= 0` are conceptually
        # in the target module (they're the RHS values assigned in that module's
        # always block), but their node.module is empty. They're useful info for
        # trace_fanin queries (e.g., picorv32.trap drivers = [0, 1]).
        out = [
            d for d in out
            if fnmatch.fnmatch(d.get("module", ""), module_filter)
            or d.get("kind") == "CONST"
        ]
    if width_min is not None:
        out = [d for d in out if d.get("width", 0) >= width_min]
    if width_max is not None:
        out = [d for d in out if d.get("width", 0) <= width_max]
    if exclude:
        out = [d for d in out if not fnmatch.fnmatch(d.get("id", ""), exclude)]
    return out


def _load_tracer_from_snapshot(
    tag: str,
    log_level: str = "ERROR",
        preprocess_macros: bool = True,
) -> UnifiedTracer:
    """[B4 2026-07-03] Build UnifiedTracer from saved snapshot, skip SV parse.

    用途: 同一 graph 跑多次 trace 命令, parse 1 次 (snapshot save) + trace N 次.
    加速: 大项目 (50+ SV) 跑 4 子命令各 1 次 = 4× parse, 现在 1×.

    [A2 2026-07-04] Use SignalGraph.from_dict() instead of manual add_trace_node/edge
    (1 line vs 30 lines, prevents field drift).

    Returns: UnifiedTracer with _graph + _signal_tracer pre-populated from snapshot JSON.

    Raises:
        ValueError: snapshot tag not found.
    """
    from sv_query.trace.core.snapshot_manager import SnapshotManager, require_snapshot

    manager = SnapshotManager()
    snap = require_snapshot(manager, tag)

    tracer = UnifiedTracer(
        sources={}, log_level=log_level, preprocess_macros=preprocess_macros,
    )
    tracer.load_snapshot(snap)
    return tracer
