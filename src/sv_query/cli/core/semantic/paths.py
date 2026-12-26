"""
core/semantic/paths.py — [iter_237] 跨模块路径查询 (`sv_query paths <src> <dst>`)

与 `dataflow analyze` 的分工:
  - `dataflow analyze`: 工程语境下的源→目标路径分析 (边语义/条件/风险)
  - `paths`          : **图上的路径枚举**, 含**跨模块端口映射跳转**
                       (进模块 top.u.a→sub.a; 出模块 sub.y→top.u.y)

数据源: `PathResolver` (SignalGraph + ModuleInstanceGraph)。
[iter_237] 同时修了 PathResolver 的跨模块缺陷 (旧实现只"进模块"不"出模块" → 跨模块路径恒为 None)。
"""
from __future__ import annotations

import time
from pathlib import Path

import typer

from sv_query.cli.core.semantic._bit_args import normalize_endpoint, parse_bits
from sv_query.cli.core.semantic._common import build_tracer, emit, fail
from sv_query.cli.core.semantic.trace_common import _load_tracer_from_snapshot, edge_evidence_dict
from sv_query.errors import E_SIGNAL_NOT_FOUND
from sv_query.trace.core.query.bit_projection import bit_projection_unknown
from sv_query.trace.core.query.query_provenance import combine_unknown_payloads, unknown_dict


def _projection_unknown_payload(tracer, spec, src, dst, src_id, dst_id,
                                bit_info, directed, all_paths, canonical,
                                search_result=None):
    """P222 A08: unknown payload, consulted only when the search found nothing.

    A proven data edge/path outranks the projection unknown; the unknown only
    replaces a negative (``found:false``/empty) conclusion.
    """
    if not (spec.positional or spec.named):
        return None
    projection = bit_projection_unknown(tracer, (src_id, dst_id))
    if projection is None:
        return None
    bit_info["coarse_fallback"] = True
    payload = {
        "ok": True, "src": src, "dst": dst,
        "src_resolved": src_id, "dst_resolved": dst_id,
        "bits": bit_info, "directed": directed,
        "mode": "data" if directed else "structural",
        "found": None, "hop_count": None, "path": None,
        "query_unknown": unknown_dict(projection),
    }
    if all_paths:
        payload.update({"count": 0,
                        "truncated": bool(getattr(search_result, "truncated", False)),
                        "truncation_reason": getattr(search_result, "truncation_reason", ""),
                        "expansions": getattr(search_result, "expansions", 0),
                        "all_paths": []})
    elif canonical:
        payload.update({"canonical": True,
                        "canonical_policy": "max_nodes_then_lexicographic",
                        "candidate_count": 0,
                        "candidate_truncated": bool(getattr(search_result, "truncated", False)),
                        "truncated": bool(getattr(search_result, "truncated", False)),
                        "truncation_reason": getattr(search_result, "truncation_reason", ""),
                        "expansions": getattr(search_result, "expansions", 0)})
    else:
        payload.update({"path_src": None, "path_dst": None,
                        "endpoint_normalized": False})
    return payload


def paths_cmd(
    src: str = typer.Argument(..., help="起点信号 id (如 inst_demo.in_a)"),
    dst: str = typer.Argument(..., help="终点信号 id (如 inst_demo.add_out)"),
    all_paths: bool = typer.Option(False, "--all", "-a", help="枚举全部简单路径 (默认只给一条)"),
    canonical: bool = typer.Option(
        False, "--canonical",
        help="[P76] 在多个结构变体中选确定路径: 节点数最多, 再按字典序; "
             "用于消除 wrapper port 折叠/保留的 9 vs 10 hop 歧义"),
    directed: bool = typer.Option(
        False, "--directed", "-d",
        help="[iter_268] 只沿数据流方向搜索 (与 `dataflow analyze` 同一张有向图); "
             "默认无向 = 结构连通性 (逆流也能找到)"),
    evidence: bool = typer.Option(False, "--evidence",
                                  help="[iter_333] attach per-hop edge evidence (file/line/condition)"),
    max_paths: int = typer.Option(50, "--max", "-n", help="--all 时的路径数上限"),
    max_depth: int = typer.Option(50, "--max-depth", help="路径最大节点数 (防无向指数爆炸)"),
    max_expansions: int = typer.Option(
        200_000, "--max-expansions",
        help="[P158.2] 枚举 work budget (展开次数上限); 耗尽时输出 truncated + truncation_reason"),
    timeout: float = typer.Option(
        60.0, "--timeout",
        help="[P158.2] 枚举 wall-clock 上限 (秒); 超时输出 truncated + truncation_reason"),
    bits: str = typer.Option(
        None, "--bits",
        help="[iter_309 P15] 位级端点: 两个逗号分隔位索引（src_bit,dst_bit）；"
             "位节点缺失/布局未知时输出显式 unknown（不回落总线）"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    from_snapshot: str = typer.Option(None, "--from-snapshot",
                                      help="Load graph from saved snapshot tag (skip parse); mutually exclusive with --file/--filelist"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """图上从 src 到 dst 的路径 (跨模块端口可跳转)。

    默认**无向** (结构连通性: 逆着数据流也能找到)；
    `--directed` 只沿**数据边** (DRIVER/CONNECTION) 搜索 —— 与 `dataflow analyze`
    同一策略 (iter_268 起两者结论一致, P158.1 起边分类也一致)。

    **模式标注 (P158.1)**: 输出带 `mode` ——
      - `mode:"data"`      = `--directed`, 数据路径; CLOCK/RESET/BIT_SELECT 不算;
      - `mode:"structural"` = 无向, 结构连通性; **不能**用来证明数据关系。

    `--canonical` 在多个结构变体中选节点数最多的路径（tie-break 字典序），
    输出 `canonical_policy/candidate_count`，避免 10 vs 11 节点歧义。

    **有界性 (P158.2)**: 枚举受 `--max-expansions` (work budget) 与
    `--timeout` (wall-clock) 约束; 触顶时输出 `truncated:true` +
    `truncation_reason`, **不静默截断**, 也不把截断伪装成 `found:false`。

    例: sv_query paths inst_demo.in_a inst_demo.add_out --filelist project.f --json
        sv_query paths in_a add_out --directed --filelist project.f --json
        sv_query paths top.din top.dout --directed --canonical --json
    """
    if from_snapshot and (file or filelist):
        fail("--from-snapshot is mutually exclusive with --file/--filelist",
             json_output, pretty)
        return
    if from_snapshot:
        try:
            tracer = _load_tracer_from_snapshot(from_snapshot)
        except ValueError as e:
            fail(str(e), json_output, pretty)
            return
    else:
        tracer = build_tracer(file, filelist, log_level)
    if tracer is None:
        return

    resolver = tracer.get_path_resolver()
    if resolver is None:
        fail("path resolver unavailable (graph not built?)", json_output, pretty)

    graph = tracer.get_graph()
    try:
        spec = parse_bits(bits, names=("src", "dst"))
        if not spec.named and spec.positional and len(spec.positional) != 2:
            raise ValueError("--bits 需要两个值（src,dst；示例 --bits 1,5 或 7:4,3:0）")
        src_info = normalize_endpoint(graph, src, spec.get(0, "src"))
        dst_info = normalize_endpoint(graph, dst, spec.get(1, "dst"))
    except ValueError as e:
        fail(str(e), json_output, pretty)
        return
    src_id, dst_id = src_info["resolved"], dst_info["resolved"]
    bit_info = {"src": src_info, "dst": dst_info,
                "coarse_fallback": False}
    unknown = (src_info.get("precision") == "unknown"
               or dst_info.get("precision") == "unknown"
               or src_id is None or dst_id is None)
    if unknown:
        query_unknown = combine_unknown_payloads(
            src_info.get("query_unknown"), dst_info.get("query_unknown"))
        mode = "data" if directed else "structural"
        payload = {
            "ok": True, "src": src, "dst": dst,
            "src_resolved": src_info.get("resolved"),
            "dst_resolved": dst_info.get("resolved"),
            "bits": bit_info, "directed": directed,
            "mode": mode, "found": None, "hop_count": None, "path": None,
            "query_unknown": query_unknown,
        }
        if all_paths:
            payload.update({
                "count": 0, "truncated": False,
                "truncation_reason": "", "expansions": 0,
                "all_paths": [],
            })
        elif canonical:
            payload.update({
                "canonical": True,
                "canonical_policy": "max_nodes_then_lexicographic",
                "candidate_count": 0, "candidate_truncated": False,
                "truncated": False, "truncation_reason": "",
                "expansions": 0,
            })
        else:
            # [P217 I01] one-path mode exposes the actual path endpoints.
            payload.update({"path_src": None, "path_dst": None,
                            "endpoint_normalized": False})
        if query_unknown is None:
            payload.pop("query_unknown")
        emit(data=payload, json_output=json_output, pretty=pretty)
        return

    known = set(graph.nodes()) if graph is not None else set()
    from sv_query.trace.core.query.constant_fold import is_constant_id
    from sv_query.trace.core.query.query_provenance import resolve_target
    unknown = [x for x in (src_id, dst_id)
               if x not in known and resolve_target(graph, x).node is None]
    if unknown:
        leaf = unknown[0].rsplit(".", 1)[-1]
        fail("signal id not found in graph", json_output, pretty, unknown=unknown,
             error_code=E_SIGNAL_NOT_FOUND,
             hint="resolve the id first with graph nodes --match, then retry",
             next=(f"sv_query graph nodes --filelist <filelist> "
                   f"--match {leaf} --json"))

    if is_constant_id(src_id) or is_constant_id(dst_id):
        found, path = _constant_path_info(tracer, src_id, dst_id, directed)
        mode = "data" if directed else "structural"
        path_src = path[0] if path else None
        path_dst = path[-1] if path else None
        base = {"ok": True, "src": src, "dst": dst, "src_resolved": src_id,
                "dst_resolved": dst_id, "bits": bit_info, "directed": directed,
                "mode": mode}
        if all_paths:
            data = {**base, "count": 1 if found else 0, "truncated": False,
                    "truncation_reason": "", "expansions": 0,
                    "all_paths_endpoints": ([{
                        "path_src": path_src, "path_dst": path_dst,
                        "endpoint_normalized": bool(path)}] if found else []),
                    "all_paths_schema": "node_id_lists",
                    "all_paths": [path] if found else []}
            emit(data, json_output, pretty)
            return
        if canonical:
            data = {**base, "canonical": True,
                    "canonical_policy": "max_nodes_then_lexicographic",
                    "candidate_count": 1 if found else 0,
                    "candidate_truncated": False, "truncated": False,
                    "truncation_reason": "", "expansions": 0,
                    "found": found,
                    "hop_count": (len(path) - 1) if path else None,
                    "path": path,
                    "path_src": path_src, "path_dst": path_dst,
                    "endpoint_normalized": bool(path)}
            emit(data, json_output, pretty)
            return
        data = {**base, "found": found,
                "hop_count": (len(path) - 1) if path else None,
                "path": path, "path_src": path_src, "path_dst": path_dst,
                "endpoint_normalized": bool(path)}
        emit(data, json_output, pretty)
        return

    # P222 A08: the projection unknown is consulted only after a search finds
    # nothing (see the found:false branches below): a proven data edge/path
    # outranks an unsupported projection, matching A01 and §3.1.

    def _endpoint_projection(path, want_src, want_dst):
        path_src = path[0] if path else None
        path_dst = path[-1] if path else None
        return {"path_src": path_src, "path_dst": path_dst,
                "endpoint_normalized": bool(
                    path and (path_src != want_src or path_dst != want_dst))}

    def _edge_ev(path):
        out = []
        for a, b in zip(path, path[1:]):
            edges = graph.get_edges(a, b)
            out.append(edge_evidence_dict(edges[0]) if edges else None)
        return out

    def _unknown_if_empty(is_empty, search_result=None):
        if not is_empty:
            return None
        return _projection_unknown_payload(
            tracer, spec, src, dst, src_id, dst_id, bit_info,
            directed, all_paths, canonical, search_result=search_result)

    if canonical and all_paths:
        fail("--canonical is mutually exclusive with --all", json_output, pretty)
        return

    # [P158.1] 模式标注: directed = **数据路径** (只走 DRIVER/CONNECTION),
    # 无向 = **结构连通性** (含 CLOCK/RESET/BIT_SELECT, 双向)。
    # 两者语义不同 → 输出必须带 mode, 调用方不得混用。
    mode = "data" if directed else "structural"
    deadline = time.monotonic() + timeout if timeout and timeout > 0 else None

    if all_paths:
        result = resolver.find_all_paths_detailed(
            src_id, dst_id, max_paths=max_paths, max_depth=max_depth,
            directed=directed, max_expansions=max_expansions, deadline=deadline,
        )
        found = result.paths
        unknown_payload = _unknown_if_empty(not found, result)
        if unknown_payload is not None:
            emit(unknown_payload, json_output, pretty)
            return
        data = {"ok": True, "src": src, "dst": dst, "src_resolved": src_id,
                "dst_resolved": dst_id, "bits": bit_info, "directed": directed,
                "mode": mode,
                "count": len(found),
                # [P158.2] 截断必须显式: truncated + truncation_reason
                "truncated": result.truncated,
                "truncation_reason": result.truncation_reason,
                "expansions": result.expansions,
                # per-element endpoint projection (one-path fields are
                # top-level; --all keeps node-list schema and exposes the same
                # endpoint facts positionally).
                "all_paths_endpoints": [
                    _endpoint_projection(p, src_id, dst_id) for p in found],
                "all_paths_schema": "node_id_lists",
                "all_paths": found}
        if evidence:
            data["edge_evidence"] = [_edge_ev(p) for p in found]
        emit(data, json_output, pretty)
        return

    if canonical:
        result = resolver.find_all_paths_detailed(
            src_id, dst_id, max_paths=max_paths, max_depth=max_depth,
            directed=directed, max_expansions=max_expansions, deadline=deadline,
        )
        candidates = result.paths
        # 确定性: 节点数最多, tie-break 用字典序最大; 不依赖图遍历顺序。
        best = max(candidates, key=lambda p: (len(p), tuple(p))) if candidates else None
        unknown_payload = _unknown_if_empty(best is None, result)
        if unknown_payload is not None:
            emit(unknown_payload, json_output, pretty)
            return
        data = {
            "ok": True, "src": src, "dst": dst, "src_resolved": src_id,
            "dst_resolved": dst_id, "bits": bit_info, "directed": directed,
            "mode": mode,
            "canonical": True,
            "canonical_policy": "max_nodes_then_lexicographic",
            "candidate_count": len(candidates),
            "candidate_truncated": result.truncated,
            # [P158.2] canonical 同样必须暴露截断原因 (不能静默 cap)
            "truncated": result.truncated,
            "truncation_reason": result.truncation_reason,
            "expansions": result.expansions,
            "found": best is not None,
            "hop_count": (len(best) - 1) if best else None,
            "path": best,
            **_endpoint_projection(best, src_id, dst_id),
        }
        if evidence and best:
            data["edge_evidence"] = _edge_ev(best)
        emit(data, json_output, pretty)
        return


    one = resolver.find_path(src_id, dst_id, directed=directed,
                 )
    unknown_payload = _unknown_if_empty(one is None)
    if unknown_payload is not None:
        emit(unknown_payload, json_output, pretty)
        return
    path_src = one[0] if one else None
    path_dst = one[-1] if one else None
    endpoint_normalized = bool(
        one and (path_src != src_id or path_dst != dst_id))
    data = {"ok": True, "src": src, "dst": dst, "src_resolved": src_id,
            "dst_resolved": dst_id, "bits": bit_info, "directed": directed,
            "mode": mode,
            "found": one is not None,
            "hop_count": (len(one) - 1) if one else None, "path": one,
            "path_src": path_src, "path_dst": path_dst,
            "endpoint_normalized": endpoint_normalized}
    if evidence and one:
        data["edge_evidence"] = _edge_ev(one)
    emit(data, json_output, pretty)


def _constant_path_info(tracer, src_id, dst_id, directed):
    from sv_query.trace.core.query.constant_fold import is_constant_id
    if is_constant_id(src_id):
        const_id, sig_id, const_is_dst = src_id, dst_id, False
    elif is_constant_id(dst_id):
        const_id, sig_id, const_is_dst = dst_id, src_id, True
    else:
        return None
    if is_constant_id(sig_id):
        return False, None
    trace = getattr(tracer, "trace_fanin_outcome", None)
    if trace is None:
        return False, None
    outcome = trace(sig_id, depth=1)
    drivers = {x.id for x in outcome.nodes}
    found = const_id in drivers
    if found and const_is_dst and directed:
        found = False
    return found, ([src_id, dst_id] if found else None)



