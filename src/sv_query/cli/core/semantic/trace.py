# ==============================================================================
# trace.py - trace fanin / fanout / impact subcommands
# ============================================================================
"""
Usage:
  python run_cli.py trace fanin top.clk -f top.sv
  python run_cli.py trace fanout top.data -f top.sv
  python run_cli.py trace impact top.changed_signal -f top.sv
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import typer

# 添加 src 到 path 以便 import sv_query.trace
from sv_query.cli._paths import PROJECT_ROOT, ensure_on_path  # noqa: E402

ensure_on_path(PROJECT_ROOT)

# [Stage 5] evidence helper (cdc/verify/risk/dataflow/controlflow 复用)
import logging

from sv_query.cli._common import PREPROCESS_OPTION, _build_pruned_tracer
from sv_query.cli._evidence_helpers import (
    format_fanin_human as _format_fanin_human,
)
from sv_query.cli._evidence_helpers import (
    format_fanout_human as _format_fanout_human,
)
from sv_query.cli._output import emit_json
from sv_query.trace.core.covergroup_extractor import CovergroupExtractor
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.query.query_provenance import (
    QueryOutcome,
    merge_unknown,
    resolve_target,
    unknown_dict,
)
from sv_query.trace.core.sva_extractor import SVAExtractor
from sv_query.trace.unified_tracer import UnifiedTracer

logger = logging.getLogger(__name__)


# JSON 输出格式化函数
from sv_query.cli.core.semantic._bit_args import normalize_endpoint, parse_bits  # [iter_309 P15]
from sv_query.cli.core.semantic._bit_hints import bit_hint_payload
from sv_query.cli.core.semantic._request_params import request_params
from sv_query.cli.core.semantic.condition_analysis import (
    driver_conflict_analysis,
    driver_conflict_facts,
)
from sv_query.cli.core.semantic.trace_common import (
    SignalResolutionError,
    _apply_filters,
    _collect_signals,
    _generate_trace_dot,
    _load_tracer_from_snapshot,
    _node_to_dict,
    attach_distances,  # noqa: E402
    attach_edge_conditions,  # [iter_318 P22.1]
    attach_edge_evidence,  # [iter_333 P37.1]
    detect_cycles,  # [iter_321 P26.1]
    driver_stats_outcome,
    node_has_dynamic_control,
    node_is_function_call,
    node_is_runtime_system_call,  # [iter_322 P26.2]
    node_or_parent_dynamic,
    query_precision,  # [iter_303 P13.2]
    resolution_error_message,
    resolution_fields,
    resolve_node_id,  # [iter_307 P13.6]
    resolve_signal,  # [iter_329 P33.1]
    truncated_by_depth,
)


def output_text(data: dict, human: bool = False, tree: bool = False) -> None:
    """纯文本输出

    Args:
        data: 命令返回的 dict
        human: True 时用人类友好箭头格式 (--human flag)
        tree: True 强制竖向 tree 输出 (--tree flag, 链 > 6 自动)
    """
    command = data.get("command", "")
    result = data.get("result", {})

    if command == "trace_fanin":
        # [B1 2026-07-03] Batch mode: result.signals = [{signal, drivers, ...}, ...]
        #                 Single mode: result.drivers = [...] (legacy)
        signals_result = result.get("signals")
        if signals_result is not None:
            # [FIX 2026-07-05] Single signal backward compat: 输出 legacy 'Fanin of' 格式
            if len(signals_result) == 1 and not human:
                sig_entry = signals_result[0]
                signal = sig_entry["signal"]
                drivers = sig_entry["drivers"]
                print(f"Fanin of '{signal}':")
                if sig_entry.get("resolution") in ("not_found", "ambiguous"):
                    print(f"  error: {sig_entry.get('error', sig_entry.get('resolution'))}")
                    for cand in sig_entry.get("candidates", [])[:8]:
                        print(f"    candidate: {cand}")
                    return
                if not drivers:
                    print("  (no drivers)")
                for d in drivers:
                    dist = d.get("distance", "")
                    kind = d.get("kind", "")
                    print(f"  [{dist}] {d['id']} ({kind})")
                return
            # Batch output (multi-signal 或 --human)
            total = len(signals_result)
            for sig_entry in signals_result:
                sig = sig_entry["signal"]
                drivers = sig_entry["drivers"]
                i = sig_entry["index"] + 1
                print(f"signal {i}/{total}: {sig}")
                if sig_entry.get("resolution") in ("not_found", "ambiguous"):
                    print(f"  error: {sig_entry.get('error', sig_entry.get('resolution'))}")
                    for cand in sig_entry.get("candidates", [])[:8]:
                        print(f"    candidate: {cand}")
                    if i < total:
                        print()
                    continue
                if human:
                    ev = sig_entry.get("evidence")
                    print(_format_fanin_human(sig, drivers, evidence_map={sig: ev} if ev else None, tree=tree))
                else:
                    if not drivers:
                        print("  (no drivers)")
                    for d in drivers:
                        dist = d.get("distance", "")
                        kind = d.get("kind", "")
                        print(f"  [{dist}] {d['id']} ({kind})")
                if i < total:
                    print()
        else:
            # Single-signal legacy mode
            signal = data.get("params", {}).get("signal", "")
            drivers = result.get("drivers", [])
            if human:
                ev = result.get("evidence")
                print(_format_fanin_human(signal, drivers, evidence_map={signal: ev} if ev else None, tree=tree))
            else:
                print(f"Fanin of '{signal}':")
                if not drivers:
                    print("  (no drivers)")
                for d in drivers:
                    dist = d.get("distance", "")
                    kind = d.get("kind", "")
                    print(f"  [{dist}] {d['id']} ({kind})")

    elif command == "trace_fanout":
        # [B1 2026-07-03] Batch mode
        signals_result = result.get("signals")
        if signals_result is not None:
            total = len(signals_result)
            for sig_entry in signals_result:
                sig = sig_entry["signal"]
                loads = sig_entry["loads"]
                i = sig_entry["index"] + 1
                print(f"signal {i}/{total}: {sig}")
                if sig_entry.get("resolution") in ("not_found", "ambiguous"):
                    print(f"  error: {sig_entry.get('error', sig_entry.get('resolution'))}")
                    for cand in sig_entry.get("candidates", [])[:8]:
                        print(f"    candidate: {cand}")
                    if i < total:
                        print()
                    continue
                if human:
                    ev = sig_entry.get("evidence")
                    print(_format_fanout_human(sig, loads, evidence_map={sig: ev} if ev else None, tree=tree))
                else:
                    if not loads:
                        print("  (no loads)")
                    for load in loads:
                        dist = load.get("distance", "")
                        kind = load.get("kind", "")
                        print(f"  [{dist}] {load['id']} ({kind})")
                if i < total:
                    print()
        else:
            # Single-signal legacy mode
            signal = data.get("params", {}).get("signal", "")
            loads = result.get("loads", [])
            if human:
                ev = result.get("evidence")
                print(_format_fanout_human(signal, loads, evidence_map={signal: ev} if ev else None, tree=tree))
            else:
                print(f"Fanout of '{signal}':")
                if not loads:
                    print("  (no loads)")
                for load in loads:
                    dist = load.get("distance", "")
                    kind = load.get("kind", "")
                    print(f"  [{dist}] {load['id']} ({kind})")

    elif command == "trace_impact":
        if human:
            _output_impact_human(data, tree=tree)
        else:
            _output_impact_text(data)


def _output_impact_text(data: dict) -> None:
    """输出 impact 结果"""
    result = data.get("result", {})
    signal = data.get("params", {}).get("signal", "")
    # [FIX 2026-07-05] paths 在 result.signals[].paths, NOT result.paths
    signals_list = result.get("signals", [])
    paths = []
    for sig_entry in signals_list:
        for p in sig_entry.get("paths", []):
            paths.append(p)
    if not paths:
        paths = result.get("paths", []) or []
    modules = result.get("modules", [])
    high_risk = result.get("high_risk_count", 0)
    total_paths = result.get("total_paths", 0) or len(paths)

    print("=== Impact Summary ===")
    print(f"Signal: {signal}")
    print(f"Paths: {total_paths} total, {high_risk} high-risk")

    if not paths:
        print("\n  (no impact paths found)")
        return

    print(f"\nModules: {', '.join(modules) if modules else 'N/A'}")

    print(f"\n{'=' * 60}")

    for i, path in enumerate(paths, 1):
        risk = path.get("risk", "")
        risk_icon = "🔴" if risk == "HIGH" else ("🟡" if risk == "MEDIUM" else "✅")

        print(f"\n  {i}. {risk_icon} {risk} - {path.get('path_type', 'path')}")
        print(f"     Path: {' → '.join(path.get('path', []))}")
        print(f"     Fanout: {path.get('fanout', 0)} downstream loads")

        # 覆盖状态
        coverage = path.get("coverage", {})
        sva_status = coverage.get("sva", "NONE")
        cov_status = coverage.get("covergroup", "NONE")

        if sva_status == "covered" or cov_status == "covered":
            print("     Coverage: ✓ SVA covered" if sva_status == "covered" else "")
            print("     Coverage: ✓ Covergroup covered" if cov_status == "covered" else "")
        else:
            print(f"     ⚠️  No coverage (SVA: {sva_status}, Covergroup: {cov_status})")


def _output_impact_human(data: dict, tree: bool = False) -> None:
    """[Stage 6] impact 人类友好输出: 箭头链 + 风险 / 覆盖 tag

    tree: True 强制竖向 tree 输出 (--tree flag)
    """
    result = data.get("result", {})
    signal = data.get("params", {}).get("signal", "")
    # [FIX 2026-07-05] paths 在 result.signals[].paths, NOT result.paths
    # aggregate paths from all signals (batch mode 可能多个 signal)
    signals_list = result.get("signals", [])
    paths = []
    for sig_entry in signals_list:
        for p in sig_entry.get("paths", []):
            paths.append(p)
    # also fallback to top-level paths (legacy mode)
    if not paths:
        paths = result.get("paths", []) or []
    modules = result.get("modules", [])
    high_risk = result.get("high_risk_count", 0)
    total_paths = result.get("total_paths", 0) or len(paths)

    # ANSI color re-import in this scope (避免乱动模块顶部 import)
    from sv_query.cli._evidence_helpers import (
        _ANSI_BOLD,
        _ANSI_CYAN,
        _ANSI_DIM,
        _ANSI_GREEN,
        _ANSI_RED,
        _ANSI_YELLOW,
        _ARROW,
        _color,
    )

    print(f"Impact of {_color(signal, _ANSI_BOLD)}")
    print(f"  {total_paths} paths, {high_risk} high-risk, {len(modules)} modules")
    if modules:
        print(f"  modules: {_color(', '.join(modules), _ANSI_DIM)}")
    print()

    if not paths:
        print(f"  {_color('(no impact paths)', _ANSI_DIM)}")
        return

    from sv_query.cli._evidence_helpers import render_signal_tree, should_use_tree

    for i, path in enumerate(paths, 1):
        risk = (path.get("risk", "") or "").upper()
        if risk == "HIGH":
            risk_str = _color("HIGH", _ANSI_RED)
        elif risk == "MEDIUM":
            risk_str = _color("MEDIUM", _ANSI_YELLOW)
        else:
            risk_str = _color(risk or "LOW", _ANSI_GREEN)

        chain = path.get("path", [])
        cond = path.get("condition", "")
        cov = path.get("coverage", {})
        sva = cov.get("sva", "none")
        cg = cov.get("covergroup", "none")
        sug = path.get("suggestion", "")

        # tree 模式 / 自动转 tree
        if should_use_tree(len(chain), tree):
            print(f"  {i}. (tree)")
            tree_out = render_signal_tree(
                chain,
                title=None,
                risk_marker=risk if risk in ("HIGH", "MEDIUM") else None,
                terminal_meta=f"when {cond}" if cond else None,
            )
            for ln in tree_out.split("\n"):
                print(f"     {ln}")
        else:
            if chain:
                chain_str = " ".join(
                    [_color(chain[0], _ANSI_BOLD)] + [_ARROW] + [_color(s, _ANSI_CYAN) for s in chain[1:]]
                )
            else:
                chain_str = "(empty)"
            print(f"  {i}. {chain_str}  [{risk_str}]")

        cov_str = f"sva={sva}, covergroup={cg}"
        cond_str = f"  when {_color(cond, _ANSI_DIM)}" if cond else ""
        print(f"     {cov_str}  fanout={path.get('fanout', 0)}{cond_str}")
        if sug:
            print(f"     {_color('└─ ' + sug, _ANSI_DIM)}")

        # 条件/时钟信息
        if path.get("condition"):
            print(f"     Condition: {path['condition']}")
        if path.get("clock_domain"):
            print(f"     Clock: {path['clock_domain']}")

        # 建议
        suggestion = path.get("suggestion", "")
        if suggestion:
            print(f"     💡 {suggestion}")

    # 总结建议
    if high_risk > 0:
        print(f"\n{'=' * 60}")
        print(f"⚠️  High-risk: {high_risk} paths lack coverage")
        print("💡  Review these paths before making changes")


trace_app = typer.Typer(help="Trace signal drivers (fanin) and loads (fanout)")


def _validate_trace_modes(file, filelist, top, from_snapshot):
    if from_snapshot and (file or filelist):
        raise ValueError("--from-snapshot is mutually exclusive with --file/--filelist")
    if from_snapshot and top:
        raise ValueError("--top cannot be used with --from-snapshot")


def _validate_prune_modes(filelist, top, prune, from_snapshot):
    if prune and (from_snapshot or not filelist):
        raise ValueError("--prune requires --filelist (and is incompatible with --from-snapshot)")
    if prune and not top:
        raise ValueError("--prune requires --top")


def _validate_trace_inputs(file, filelist, top, prune, from_snapshot):
    _validate_trace_modes(file, filelist, top, from_snapshot)
    _validate_prune_modes(filelist, top, prune, from_snapshot)

def _build_trace_tracer(file, filelist, top, prune, from_snapshot,
                        preprocess_macros, no_cache):
    if from_snapshot:
        tracer = _load_tracer_from_snapshot(
            from_snapshot, log_level="ERROR",
            preprocess_macros=preprocess_macros)
    elif filelist and prune:
        tracer = _build_pruned_tracer(
            filelist, top, log_level="ERROR",
            preprocess_macros=preprocess_macros, use_cache=not no_cache)
    elif filelist:
        tracer = UnifiedTracer(
            filelist=filelist, log_level="ERROR",
            preprocess_macros=preprocess_macros,
            top_modules=[top] if top else None)
    else:
        if file is None:
            raise ValueError("Either --file, --filelist, or --from-snapshot must be provided")
        with open(str(file)) as f:
            source = f.read()
        tracer = UnifiedTracer(
            sources={str(file): source}, log_level="ERROR",
            preprocess_macros=preprocess_macros,
            top_modules=[top] if top else None)
    if tracer.get_graph() is None:
        _ = tracer.build_graph(use_cache=not no_cache, required_capabilities={"graph", "mig"})
    return tracer


def _prepare_trace_tracer(file, filelist, top, prune, from_snapshot,
                          preprocess_macros, no_cache):
    """Shared validation/tracer construction for drivers + loads (P171.4)."""
    _validate_trace_inputs(file, filelist, top, prune, from_snapshot)
    tracer = _build_trace_tracer(
        file, filelist, top, prune, from_snapshot, preprocess_macros, no_cache)
    tops = tracer.list_top_modules()
    if tracer.top_modules_authoritative():
        top_list = tops
        top_ambiguous = len(tops) > 1 and top is None
    else:
        # Legacy snapshot without persisted tops: absence is unknown, not false.
        top_list = [top] if top else None
        top_ambiguous = None
    return tracer, top_list, top_ambiguous

@dataclass
class _TraceFacts:
    items: list[dict]
    count: int
    pre_filter_count: int
    precision: str
    coarse_fallback: bool
    conditions: list[dict]
    condition_truncated: bool
    cycles_detected: bool
    truncated_by_depth: bool
    dynamic_index: bool
    dynamic_control: bool
    function_call: bool
    runtime_system_call: bool
    query_unknown: dict | None = None
    driver_stats: object | None = None


def _query_trace_outcome(tracer, direction, query_sig, depth,
                         include_clock, include_reset, include_control):
    method = ("trace_fanin_outcome" if direction == "fanin"
              else "trace_fanout_outcome")
    if hasattr(tracer, method):
        if direction == "fanin":
            return getattr(tracer, method)(
                query_sig, depth=depth, include_clock=include_clock,
                include_reset=include_reset, include_control=include_control)
        return getattr(tracer, method)(
            query_sig, depth=depth, include_clock=include_clock,
            include_reset=include_reset, include_control=include_control)
    if direction == "fanin":
        raw = tracer.trace_fanin(
            query_sig, depth=depth, include_clock=include_clock,
            include_reset=include_reset, include_control=include_control)
    else:
        raw = tracer.trace_fanout(
            query_sig, depth=depth, include_clock=include_clock,
            include_reset=include_reset, include_control=include_control)
    return QueryOutcome(tuple(n for n in raw if hasattr(n, "id")), None)


def _query_trace_items(tracer, direction, query_sig, depth,
                       include_clock, include_reset, include_control):
    outcome = _query_trace_outcome(
        tracer, direction, query_sig, depth,
        include_clock, include_reset, include_control)
    meta = unknown_dict(outcome.unknown)
    return [_node_to_dict(n, tracer.get_graph() if hasattr(tracer, "get_graph") else None)
            for n in outcome.nodes], meta


def _attach_trace_metadata(graph, direction, sig, query_sig, items, depth):
    reverse = direction == "fanin"
    root = resolve_node_id(graph, query_sig)
    root_node = graph.get_node(root) if root else None
    attach_distances(graph, query_sig, items, reverse=reverse)
    if reverse:
        conditions = attach_edge_conditions(
            graph, items, [sig, query_sig], reverse=True, depth=depth)
    else:
        conditions = attach_edge_conditions(
            graph, items, [query_sig, root], reverse=False, depth=depth)
    flags = {
        "dynamic_index": (node_or_parent_dynamic(graph, root_node)
                          or any(x.get("dynamic_index") for x in items)),
        "function_call": (node_is_function_call(root_node)
                          or any(x.get("function_call") for x in items)),
        "runtime_system_call": (node_is_runtime_system_call(root_node)
                                or any(x.get("runtime_system_call") for x in items)),
        "dynamic_control": (node_has_dynamic_control(root_node)
                            or any(x.get("dynamic_control") for x in items)),
    }
    return {
        "root": root,
        "conditions": conditions,
        "condition_truncated": any(x.get("condition_truncated") for x in items),
        "cycles_detected": detect_cycles(graph, root, reverse=reverse),
        "truncated_by_depth": truncated_by_depth(
            graph, items, depth, reverse=reverse),
        **flags,
    }


def _filter_and_cap(items, type_filter, module_filter, width_min,
                    width_max, exclude, max_results):
    pre_filter_count = len(items)
    items = _apply_filters(
        items, type_filter=type_filter, module_filter=module_filter,
        width_min=width_min, width_max=width_max, exclude=exclude)
    truncated = False
    if max_results is not None and len(items) > max_results:
        items = items[:max_results]
        truncated = True
    return items, pre_filter_count, truncated


def _trace_signal_facts(tracer, direction, sig, query_sig, depth,
                        include_clock, include_reset, include_control,
                        type_filter, module_filter, width_min, width_max,
                        exclude, max_results, evidence, res=None):
    graph = tracer.get_graph()
    target = resolve_target(graph, query_sig)
    outcome = _query_trace_outcome(
        tracer, direction, query_sig, depth,
        include_clock, include_reset, include_control)
    unknown = merge_unknown(target.unknown, outcome.unknown)
    if unknown is None and res is not None:
        unknown = res.get("query_unknown")
    items = [_node_to_dict(n, graph) for n in outcome.nodes]
    meta = _attach_trace_metadata(graph, direction, sig, query_sig, items, depth)
    if direction == "fanin":
        stats = driver_stats_outcome(graph, query_sig, QueryOutcome(
            outcome.nodes, unknown))
    else:
        stats = None
    precision, coarse_fallback = query_precision(
        query_sig, list(items), graph, target=target, unknown=unknown)
    items, pre_filter_count, truncated = _filter_and_cap(
        items, type_filter, module_filter, width_min, width_max,
        exclude, max_results)
    if evidence:
        attach_edge_evidence(graph, query_sig, items,
                             reverse=(direction == "fanin"))
    if (meta["dynamic_index"] or meta["function_call"]
            or meta["runtime_system_call"]):
        precision = "unknown"
    return _TraceFacts(
        items=items, count=len(items), pre_filter_count=pre_filter_count,
        precision=precision, coarse_fallback=coarse_fallback,
        conditions=meta["conditions"],
        condition_truncated=meta["condition_truncated"],
        cycles_detected=meta["cycles_detected"],
        truncated_by_depth=meta["truncated_by_depth"],
        dynamic_index=meta["dynamic_index"],
        dynamic_control=meta["dynamic_control"],
        function_call=meta["function_call"],
        runtime_system_call=meta["runtime_system_call"],
        query_unknown=unknown_dict(unknown),
        driver_stats=stats,
    ), truncated


def _success_row(direction, sig, index, res, facts, truncated,
                 tops, top_ambiguous):
    """Build a success row; driver_stats is pre-filter, conflict is post-filter."""
    key = "drivers" if direction == "fanin" else "loads"
    base = {
        "signal": sig, "index": index, key: facts.items,
        "count": facts.count, "pre_filter_count": facts.pre_filter_count,
        "truncated": truncated, "precision": facts.precision,
        "coarse_fallback": facts.coarse_fallback, "top_modules": tops,
        "top_ambiguous": top_ambiguous,
        "bit_fallback": res.get("status") == "bit_unknown",
    }
    if facts.query_unknown is not None:
        base["query_unknown"] = facts.query_unknown
    if direction == "fanin":
        stats = facts.driver_stats
        driver_count = stats.count
        multi_driver = stats.multi_driver
        conditional = stats.conditional
        if stats.unknown is not None:
            conflict = {
                "status": "unknown", "method": "query_unknown",
                "confidence": "unknown", "four_state_safe": False,
                "tautology": False, "unsat": False,
                "analysis_incomplete": True, "error": None,
            }
        else:
            conflict_items = facts.items
            if facts.precision == "bit":
                conflict_items = driver_conflict_facts(facts.items, driver_count)
            conflict = driver_conflict_analysis(conflict_items)
        base.update({
            "driver_count": driver_count, "multi_driver": multi_driver,
            "driver_conflict": conflict["status"],
            "driver_conflict_analysis": conflict,
            "conditional_drivers": conditional,
        })
    base.update({
        "dynamic_index": facts.dynamic_index,
        "dynamic_control": facts.dynamic_control,
        "function_call": facts.function_call,
        "runtime_system_call": facts.runtime_system_call,
        "conditions": facts.conditions,
        "condition_truncated": facts.condition_truncated,
        "truncated_by_depth": facts.truncated_by_depth,
        "cycles_detected": facts.cycles_detected, "error": "",
        **resolution_fields(res),
    })
    return base


def _error_value(err, res, attr, key, default=None):
    return (getattr(err, attr, None)
            or (res or {}).get(key, default))


def _error_row(direction, sig, index, err_data, res, tops, top_ambiguous):
    key = "drivers" if direction == "fanin" else "loads"
    err = err_data.get("_error")
    resolved = _error_value(err, res, "resolved", "resolved")
    resolution = _error_value(err, res, "resolution", "status", "internal")
    candidates = _error_value(err, res, "candidates", "candidates", [])
    suggestions = _error_value(err, res, "suggestions", "suggestions", [])
    row = {
        "signal": sig, "index": index, key: [], "count": 0,
        "pre_filter_count": 0, "truncated": False, "precision": "unknown",
        "coarse_fallback": False, "top_modules": tops,
        "top_ambiguous": top_ambiguous, "bit_fallback": False,
    }
    if direction == "fanin":
        row.update({"driver_count": 0, "multi_driver": False,
                    "conditional_drivers": False})
    row.update({
        "dynamic_index": False, "function_call": False,
        "runtime_system_call": False, "conditions": [],
        "condition_truncated": False, "truncated_by_depth": False,
        "cycles_detected": False, "error": err_data["error"],
        "resolved_signal": resolved, "resolution": resolution,
        "candidates": candidates, "suggestions": suggestions,
        "error_code": err_data.get("error_code", "E_INTERNAL"),
        "hint": err_data.get("hint"), "next": err_data.get("next"),
        "doc": err_data.get("doc"), "retryable": err_data.get("retryable"),
    })
    return row


def _trace_one_row(direction, tracer, sig, index, tops, top_ambiguous, args):
    res = None
    try:
        res = resolve_signal(tracer.get_graph(), sig)
        if not res["ok"]:
            raise SignalResolutionError(
                resolution_error_message(sig, res),
                error_code=("E_SIGNAL_AMBIGUOUS" if res["status"] == "ambiguous"
                            else "E_SIGNAL_NOT_FOUND"),
                resolution=res["status"], candidates=res.get("candidates"),
                suggestions=res.get("suggestions"),
            )
        query_sig = res["resolved"]
        facts, truncated = _trace_signal_facts(
            tracer, direction, sig, query_sig, args["depth"],
            args["include_clock"], args["include_reset"], args["include_control"],
            args["type_filter"], args["module_filter"], args["width_min"],
            args["width_max"], args["exclude"], args["max_results"],
            args["evidence"], res=res)
        row = _success_row(direction, sig, index, res, facts, truncated,
                           tops, top_ambiguous)
        return row, None
    except Exception as sig_err:
        from sv_query.cli.errors import code_for_exception, make_error
        err_data = make_error(
            code_for_exception(sig_err), str(sig_err),
            command=f"trace_{direction}")
        err_data["_error"] = sig_err
        err = {"signal": sig, "index": index, "error": err_data["error"],
               "error_code": err_data.get("error_code", "E_INTERNAL")}
        return _error_row(direction, sig, index, err_data, res,
                          tops, top_ambiguous), err


def _execute_trace_rows(direction, signals, tracer, tops, top_ambiguous, args):
    rows = []
    errors = []
    total_count = 0
    total_pre_filter = 0
    truncated_global = False
    for i, sig in enumerate(signals):
        row, err = _trace_one_row(
            direction, tracer, sig, i, tops, top_ambiguous, args)
        rows.append(row)
        if err is not None:
            errors.append(err)
            continue
        total_count += row["count"]
        total_pre_filter += row["pre_filter_count"]
        truncated_global = truncated_global or row["truncated"]
    return rows, errors, total_count, total_pre_filter, truncated_global


_COMPACT_ROW = (
    "signal", "index", "count", "pre_filter_count", "truncated", "precision",
    "coarse_fallback", "top_modules", "top_ambiguous", "bit_fallback",
    "driver_count", "multi_driver", "driver_conflict", "conditional_drivers",
    "resolved_signal", "resolution", "error", "error_code",
    "hint", "next", "doc", "retryable", "query_unknown",
    # uncertainty/truncation markers are never optional in compact mode
    "dynamic_index", "dynamic_control", "function_call", "runtime_system_call",
    "truncated_by_depth", "condition_truncated", "cycles_detected",
)
_COMPACT_ITEM = (
    "id", "kind", "module", "distance", "width_msb", "width_lsb", "width",
    "precision", "is_signed", "parent", "bit_range", "dynamic_index",
    "function_call", "runtime_system_call",
    "condition", "condition_unconditional", "condition_status", "condition_simplified",
    "condition_truncated", "condition_analysis_incomplete",
    "resolution", "evidence", "source_location",
)


def _compact_trace_data(data: dict) -> dict:
    """P194.5a: narrow the default trace payload without changing its meaning."""
    result = data.get("result") or {}
    key = "drivers" if data.get("command") == "trace_fanin" else "loads"
    compact_rows = []
    for row in result.get("signals") or []:
        compact = {k: row[k] for k in _COMPACT_ROW if k in row}
        compact[key] = [
            {k: item[k] for k in _COMPACT_ITEM if k in item}
            for item in row.get(key, [])
        ]
        for extra in ("bit_nodes", "bit_node_count"):
            if extra in row:
                compact[extra] = row[extra]
        compact_rows.append(compact)
    result["signals"] = compact_rows
    result["compact"] = True
    return data


def _build_trace_data(direction, signal, batch_file, batch, file, depth,
                      evidence, filelist, top, prune, include_clock,
                      include_reset, include_control, preprocess_macros,
                      max_results, type_filter, module_filter, width_min,
                      width_max, exclude, from_snapshot, no_cache,
                      compact=False):
    signals = _collect_signals(signal, batch_file, batch)
    tracer, tops, top_ambiguous = _prepare_trace_tracer(
        file, filelist, top, prune, from_snapshot, preprocess_macros, no_cache)
    args = {
        "depth": depth, "evidence": evidence, "include_clock": include_clock,
        "include_reset": include_reset, "include_control": include_control,
        "max_results": max_results, "type_filter": type_filter,
        "module_filter": module_filter, "width_min": width_min,
        "width_max": width_max, "exclude": exclude,
    }
    rows, errors, total_count, total_pre_filter, truncated_global = (
        _execute_trace_rows(direction, signals, tracer, tops,
                            top_ambiguous, args))
    hint_direction = "drivers" if direction == "fanin" else "loads"
    graph = tracer.get_graph()
    if graph is not None:
        for row in rows:
            resolved = row.get("resolved_signal") or row.get("signal")
            if not resolved:
                continue
            hint = bit_hint_payload(graph, resolved, hint_direction)
            if "bit_nodes" in hint:
                row.update(hint)
    data = {
        "ok": not errors,
        "command": f"trace_{direction}",
        "params": request_params(
            file, filelist, signals=signals, depth=depth,
            max_results=max_results, batch_file=batch_file,
            batch=batch, type=type_filter, module=module_filter,
            width_min=width_min, width_max=width_max,
            exclude=exclude, from_snapshot=from_snapshot,
            no_cache=no_cache,
        ),
        "result": {
            "signals": rows, "total_signals": len(signals),
            "total_count": total_count,
            "total_pre_filter": total_pre_filter,
            "truncated": truncated_global, "failed_signals": len(errors),
        },
        "errors": errors,
    }
    if errors:
        data["error_code"] = errors[0].get("error_code")
    if prune:
        data["prune"] = getattr(tracer, "_svq_prune_info", None)
    if compact:
        data["params"]["compact"] = True
        return _compact_trace_data(data)
    return data


def _emit_dot(direction, data, depth, output):
    signals = data["params"]["signals"]
    key = "drivers" if direction == "fanin" else "loads"
    all_items = [item for row in data["result"]["signals"]
                 for item in row.get(key, [])]
    node_kinds = {}
    for item in all_items:
        kind = item.get("kind", "")
        if isinstance(kind, dict):
            kind = kind.get("name", "SIGNAL")
        node_kinds[item.get("id", "")] = str(kind)
    dot_content = _generate_trace_dot(
        signal=signals[0] if signals else "",
        drivers_or_loads=all_items, direction=direction,
        depth=depth, node_kinds=node_kinds)
    if not output:
        typer.echo(dot_content)
        return
    Path(output).write_text(dot_content)
    if output.endswith(".png"):
        import subprocess
        try:
            subprocess.run(["dot", "-Tpng", "/dev/stdin", "-o", output],
                           input=dot_content, text=True, check=True, timeout=30)
        except Exception as e:
            typer.echo(f"Warning: failed to render PNG: {e}", err=True)
    typer.echo(f"✓ DOT written: {output}")


def _emit_trace_output(direction, data, json_output, format, pretty,
                       human, tree, output, depth):
    if json_output:
        emit_json(data, pretty)
    elif format == "dot":
        _emit_dot(direction, data, depth, output)
    elif format == "json":
        emit_json(data)
    else:
        output_text(data, human=human, tree=tree)


def fanin(
    signal: str = typer.Argument(None, help="Signal to trace (e.g., top.clk). Optional when --batch or --batch-file is used."),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    depth: int | None = typer.Option(None, "--depth", "-d", help="Max trace depth (None=unlimited)"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON format"),
    evidence: bool = typer.Option(False, "--evidence", help="[iter_333] attach per-driver edge evidence"),
    compact: bool = typer.Option(False, "--compact", help="[P194.5a] narrow result fields"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    human: bool = typer.Option(False, "--human", "-H", help="Human-friendly arrow output (default off)"),
    tree: bool = typer.Option(False, "--tree", "-T", help="Tree-style vertical output (default off; auto for chains > 6)"),
    filelist: str = typer.Option(None, "--filelist", help="Path to filelist (.f/.fl) for multi-file projects"),
    top: str = typer.Option(None, "--top", help="[P71] 多 top filelist 时指定顶层模块"),
    prune: bool = typer.Option(False, "--prune", help="[P91] 先按 --top 裁剪 filelist；失败自动回退完整 filelist"),
    include_clock: bool = typer.Option(False, "--include-clock", help="[P171.4] Include direct CLOCK sensitivity edges"),
    include_reset: bool = typer.Option(False, "--include-reset", help="[P171.4] Include direct RESET sensitivity edges"),
    include_control: bool = typer.Option(False, "--include-control", help="[UNSUPPORTED] no CONTROL edges are emitted; returns explicit error"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    max_results: int | None = typer.Option(None, "--max-results", "-N", help="[C1 2026-06-28 LLM] Cap number of results per signal (None=unlimited). Returns truncated=true if any signal capped."),
    batch_file: str = typer.Option(None, "--batch-file", help="[B1 2026-07-03] Path to file with one signal per line (# comment, blank skipped)."),
    batch: str = typer.Option(None, "--batch", help="[B1 2026-07-03] Inline batch of signals, comma-separated (e.g., 'top.clk,top.rst_n')."),
    type_filter: str = typer.Option(None, "--type", help="[B2 2026-07-03] Filter by node kind, comma-separated (e.g., 'REG,PORT_IN')."),
    module_filter: str = typer.Option(None, "--module", help="[B2 2026-07-03] Filter by module name, fnmatch glob (e.g., 'uart_*')."),
    width_min: int = typer.Option(None, "--width-min", help="[B2 2026-07-03] Minimum signal bit width (inclusive)."),
    width_max: int = typer.Option(None, "--width-max", help="[B2 2026-07-03] Maximum signal bit width (inclusive)."),
    exclude: str = typer.Option(None, "--exclude", help="[B2 2026-07-03] Exclude by signal id, fnmatch glob (e.g., '*_int')."),
    from_snapshot: str = typer.Option(None, "--from-snapshot", help="[B4 2026-07-03] Load graph from saved snapshot tag (skip SV parse). Mutually exclusive with --file/--filelist."),
    no_cache: bool = typer.Option(False, "--no-cache", help="[A1 2026-07-04] Disable AST cache (default: cache enabled for repeat invocations)."),
    format: str = typer.Option("text", "--format", help="[Phase 2 2026-07-09] Output format: text/json/dot (dot = generate DOT graph)"),
    output: str = typer.Option(None, "--output", "-o", help="[Phase 2 2026-07-09] Output file path (for --format dot)"),
) -> None:
    """谁驱动这个信号 —— 上游 drivers (DRIVER 边反向遍历)

    [iter_231 P1] 规范入口: `sv_query drivers` (顶层)。
    `sv_query trace fanin` 是同一实现的兼容别名 (老名保留, 输出完全一致)。

    [iter_240] 跨模块: **不给 --module 时**会跨实例端口继续追 (输入→端口→模块内→端口→输出);
    给了 --module 则限定在该模块内 (不越界)。

    单信号: sv_query drivers top.clk -f top.sv
            (等价老写法: sv_query trace fanin top.clk -f top.sv)
    Batch:        sv_query trace fanin --batch 'top.clk,top.rst_n' -f top.sv
                  sv_query trace fanin --batch-file signals.txt -f top.sv

    [Phase 2 2026-07-09] Graphical output:
                  sv_query trace fanin top.a --format dot -o /tmp/fanin.dot
                  sv_query trace fanin top.a --format dot -o /tmp/fanin.png  # auto-renders
    """
    try:
        data = _build_trace_data(
            "fanin", signal, batch_file, batch, file, depth, evidence,
            filelist, top, prune, include_clock, include_reset,
            include_control, preprocess_macros, max_results, type_filter,
            module_filter, width_min, width_max, exclude, from_snapshot,
            no_cache, compact=compact)
        _emit_trace_output("fanin", data, json_output, format, pretty,
                           human, tree, output, depth)
    except Exception as e:
        from sv_query.cli.errors import code_for_exception, make_error
        data = make_error(code_for_exception(e), str(e), command="trace_fanin")
        if json_output:
            emit_json(data)
        elif format == "dot":
            print("Error: failed to generate DOT", file=sys.stderr)
        else:
            print(f"Error: {e}", file=sys.stderr)
        raise typer.Exit(code=1) from None


def fanout(
    signal: str = typer.Argument(None, help="Signal to trace (e.g., top.data). Optional when --batch or --batch-file is used."),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    depth: int | None = typer.Option(None, "--depth", "-d", help="Max trace depth (None=unlimited)"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON format"),
    evidence: bool = typer.Option(False, "--evidence", help="[iter_333] attach per-load edge evidence"),
    compact: bool = typer.Option(False, "--compact", help="[P194.5a] narrow result fields"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    human: bool = typer.Option(False, "--human", "-H", help="Human-friendly arrow output (default off)"),
    tree: bool = typer.Option(False, "--tree", "-T", help="Tree-style vertical output (default off; auto for chains > 6)"),
    filelist: str = typer.Option(None, "--filelist", help="Path to filelist (.f/.fl) for multi-file projects"),
    top: str = typer.Option(None, "--top", help="[P71] 多 top filelist 时指定顶层模块"),
    prune: bool = typer.Option(False, "--prune", help="[P91] 先按 --top 裁剪 filelist；失败自动回退完整 filelist"),
    include_clock: bool = typer.Option(False, "--include-clock", help="[Req-12] Include CLOCK edges (sensitivity list)"),
    include_reset: bool = typer.Option(False, "--include-reset", help="[Req-12] Include RESET edges"),
    include_control: bool = typer.Option(False, "--include-control", help="[UNSUPPORTED] no CONTROL edges are emitted; use graph subgraph --edge-kinds branch"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    max_results: int | None = typer.Option(None, "--max-results", "-N", help="[C1 2026-06-28 LLM] Cap number of results per signal (None=unlimited). Returns truncated=true if any signal capped."),
    batch_file: str = typer.Option(None, "--batch-file", help="[B1 2026-07-03] Path to file with one signal per line (# comment, blank skipped)."),
    batch: str = typer.Option(None, "--batch", help="[B1 2026-07-03] Inline batch of signals, comma-separated (e.g., 'top.clk,top.rst_n')."),
    type_filter: str = typer.Option(None, "--type", help="[B2 2026-07-03] Filter by node kind, comma-separated (e.g., 'REG,PORT_OUT')."),
    module_filter: str = typer.Option(None, "--module", help="[B2 2026-07-03] Filter by module name, fnmatch glob (e.g., 'sync_*')."),
    width_min: int = typer.Option(None, "--width-min", help="[B2 2026-07-03] Minimum signal bit width (inclusive)."),
    width_max: int = typer.Option(None, "--width-max", help="[B2 2026-07-03] Maximum signal bit width (inclusive)."),
    exclude: str = typer.Option(None, "--exclude", help="[B2 2026-07-03] Exclude by signal id, fnmatch glob (e.g., '*_int')."),
    from_snapshot: str = typer.Option(None, "--from-snapshot", help="[B4 2026-07-03] Load graph from saved snapshot tag (skip SV parse). Mutually exclusive with --file/--filelist."),
    no_cache: bool = typer.Option(False, "--no-cache", help="[A1 2026-07-04] Disable AST cache (default: cache enabled for repeat invocations)."),
    format: str = typer.Option("text", "--format", help="[Phase 2 2026-07-09] Output format: text/json/dot (dot = generate DOT graph)"),
    output: str = typer.Option(None, "--output", "-o", help="[Phase 2 2026-07-09] Output file path (for --format dot)"),
) -> None:
    """这个信号被谁使用 —— 下游 loads (DRIVER 边正向遍历)

    [iter_231 P1] 规范入口: `sv_query loads` (顶层)。
    `sv_query trace fanout` 是同一实现的兼容别名 (老名保留, 输出完全一致)。

    [iter_240] 跨模块: **不给 --module 时**会跨实例端口继续追 (输入→端口→模块内→端口→输出);
    给了 --module 则限定在该模块内 (不越界)。

    [ADD 2026-06-11 Req-12 Issue 19] 默认只走 DRIVER+CONNECTION 边, 不含 CLOCK/RESET/CONTROL.
    用 --include-clock/reset/control flag 可加入. 完整视图请用 'visualize graph'.

    Single signal: sv_query trace fanout top.data -f top.sv
    Batch:        sv_query trace fanout --batch 'top.clk,top.data' -f top.sv
    """
    try:
        data = _build_trace_data(
            "fanout", signal, batch_file, batch, file, depth, evidence,
            filelist, top, prune, include_clock, include_reset,
            include_control, preprocess_macros, max_results, type_filter,
            module_filter, width_min, width_max, exclude, from_snapshot,
            no_cache, compact=compact)
        _emit_trace_output("fanout", data, json_output, format, pretty,
                           human, tree, output, depth)
    except Exception as e:
        from sv_query.cli.errors import code_for_exception, make_error
        data = make_error(code_for_exception(e), str(e), command="trace_fanout")
        if json_output:
            emit_json(data)
        else:
            print(f"Error: {e}", file=sys.stderr)
        raise typer.Exit(code=1) from None


@trace_app.command(hidden=True)
def impact(
    signal: str = typer.Argument(None, help="Signal to analyze impact (e.g., top.rst_ni). Optional when --batch or --batch-file is used."),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    min_risk: float = typer.Option(30.0, "--min-risk", "-r", help="Minimum risk score for high-risk"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON format"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    human: bool = typer.Option(False, "--human", "-H", help="Human-friendly arrow output (default off)"),
    tree: bool = typer.Option(False, "--tree", "-T", help="Tree-style vertical output (default off; auto for chains > 6)"),
    filelist: str = typer.Option(None, "--filelist", help="Path to filelist (.f/.fl) for multi-file projects"),
    top: str = typer.Option(None, "--top", help="[P71] 多 top filelist 时指定顶层模块"),

    preprocess_macros: bool = PREPROCESS_OPTION,
    batch_file: str = typer.Option(None, "--batch-file", help="[B1 2026-07-03] Path to file with one signal per line (# comment, blank skipped)."),
    batch: str = typer.Option(None, "--batch", help="[B1 2026-07-03] Inline batch of signals, comma-separated (e.g., 'top.clk,top.rst_n')."),
    from_snapshot: str = typer.Option(None, "--from-snapshot", help="[B4 2026-07-03] Load graph from saved snapshot tag. Mutually exclusive with --file/--filelist."),
    bits: str = typer.Option(
        None, "--bits",
        help="[iter_309 P15] 位级信号: 单个位索引（单信号）或逗号列表（batch，与 signals 对齐）；"
             "位节点缺失/布局未知时输出显式 unknown"),
    no_cache: bool = typer.Option(False, "--no-cache", help="[A1 2026-07-04] Disable AST cache (default: cache enabled for repeat invocations)."),
) -> None:
    """Analyze impact of changing a signal

    Traces downstream loads (fanout) and assesses:
    - Impact paths and their risk levels
    - Coverage status (SVA/Covergroup)
    - Suggestions for safe modification

    [iter_266] 风险分的口径必须说清: 它是**人工给定的启发式** (`_calculate_risk`),
    权重未用真实项目标定 —— 路径长度 ×5 / 扇出 ×2 / 无覆盖 +20 / 高扇出 +15(>10)
    或 +10(>5) / 信号名含 clk|clock +20 / 有条件 +10;
    再按 `--min-risk` (默认 30) 切成 HIGH / MEDIUM(×0.6) / LOW。
    它回答的是"相对排序", **不是**"改动风险有多大"的绝对值 —— 见
    docs/KNOWN_LIMITATIONS.md §3.4。

    Single signal: sv_query trace impact top.rst_ni -f top.sv
    Batch:        sv_query trace impact --batch 'top.clk,top.rst_ni' -f top.sv
    """
    try:
        signals = _collect_signals(signal, batch_file, batch)
        # [B4 2026-07-03] Mutually exclusive: --from-snapshot vs --file/--filelist
        if from_snapshot and (file or filelist):
            raise ValueError("--from-snapshot is mutually exclusive with --file/--filelist")
        if from_snapshot and top:
            raise ValueError("--top cannot be used with --from-snapshot")
        if from_snapshot:
            tracer = _load_tracer_from_snapshot(from_snapshot, log_level="ERROR", preprocess_macros=preprocess_macros)
        elif filelist:
            tracer = UnifiedTracer(filelist=filelist, log_level="ERROR",
                                   preprocess_macros=preprocess_macros,
                                   top_modules=[top] if top else None)
        else:
            if file is None:
                raise ValueError("Either --file, --filelist, or --from-snapshot must be provided")
            with open(str(file)) as f:
                source = f.read()
            tracer = UnifiedTracer(sources={str(file): source}, log_level="ERROR",
                                   preprocess_macros=preprocess_macros,
                                   top_modules=[top] if top else None)
        graph = tracer.build_graph(use_cache=not no_cache, required_capabilities={"graph", "mig"})

        # [iter_309/P15 + iter_314/P18.3] --bits 归一化（与 signals 对齐）
        try:
            _spec = parse_bits(bits, names=("signal",))
        except ValueError as e:
            raise ValueError(str(e)) from None
        if _spec.named:
            if len(signals) != 1:
                raise ValueError("--bits signal=<...> 只适用于单个 signal")
            _bits = [_spec.named["signal"]]
        else:
            _bits = list(_spec.positional)
            if not _bits:
                _bits = [None] * len(signals)
            elif len(_bits) == 1 and len(signals) == 1:
                pass
            elif len(_bits) != len(signals):
                raise ValueError(
                    f"--bits 数量 ({len(_bits)}) 与 signals 数量 ({len(signals)}) 不一致")
        # 提取 SVA 和 Coverage 信息 (shared across batch)
        if filelist or from_snapshot:
            # [BUGFIX 2026-07-03] c.sources 是 dict (不是 callable!), 之前 .sources() 错
            # [B4 2026-07-03] from_snapshot 时 c.sources 是空 dict (snapshot 不存 SV 源)
            sources_for_extractors = tracer._get_compiler().sources
        else:
            with open(str(file)) as f:
                source = f.read()
            sources_for_extractors = {str(file): source}
        sva_extractor = SVAExtractor(sources_for_extractors)
        sva_data = sva_extractor.extract()
        cov_extractor = CovergroupExtractor(sources_for_extractors)
        cov_data = cov_extractor.extract()

        sva_signals = set()
        for prop in sva_data.properties.values():
            sva_signals.update(prop.signals)

        cov_signals = set()
        for cg in cov_data:
            for cp in cg.coverpoints:
                cov_signals.add(cp.signal)

        # [B1 2026-07-03] Batch mode
        # [A3 2026-07-04] Per-signal try/except: failed signals go to errors[], continue on others
        signals_result = []
        per_signal_errors = []
        total_paths_all = 0
        total_high_risk_all = 0
        for i, sig in enumerate(signals):
            try:
                _res = resolve_signal(graph, sig)
                if not _res["ok"]:
                    raise SignalResolutionError(
                        resolution_error_message(sig, _res),
                        error_code=("E_SIGNAL_AMBIGUOUS" if _res["status"] == "ambiguous"
                                    else "E_SIGNAL_NOT_FOUND"),
                        resolution=_res["status"], candidates=_res.get("candidates"),
                        suggestions=_res.get("suggestions"),
                    )
                ep = normalize_endpoint(graph, _res["resolved"], _bits[i])
                resolved = ep["resolved"]
                unknown_ep = (ep.get("precision") == "unknown"
                              or resolved is None)
                if unknown_ep:
                    row = {
                        "signal": sig,
                        "index": i,
                        "resolved_signal": None,
                        "resolution": ep.get("kind", "unresolved_layout"),
                        "error": "",
                        "candidates": _res.get("candidates", []),
                        "suggestions": _res.get("suggestions", []),
                        "requested_bit": ep.get("requested_bit"),
                        "requested_range": ep.get("requested_range"),
                        "precision": "unknown",
                        "coarse_fallback": False,
                        "total_paths": 0,
                        "high_risk_count": 0,
                        "modules": [],
                        "paths": [],
                    }
                    if ep.get("query_unknown") is not None:
                        row["query_unknown"] = ep["query_unknown"]
                    signals_result.append(row)
                    continue
                load_nodes = tracer.trace_fanout(resolved, depth=None)
                paths = _build_impact_paths(resolved, load_nodes, graph, sva_signals, cov_signals, min_risk)
                modules = _extract_modules(paths)
                risk_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
                paths.sort(key=lambda x: risk_order.get(x.get("risk", "LOW"), 2))
                high_risk_count = sum(1 for p in paths if p.get("risk") == "HIGH")
                signals_result.append({
                    "signal": sig,
                    "index": i,
                    "resolved_signal": resolved,
                    "resolution": _res["status"],
                    "error": "",
                    "candidates": _res.get("candidates", []),
                    "suggestions": _res.get("suggestions", []),
                    "requested_bit": ep["requested_bit"],
                    "requested_range": ep.get("requested_range"),
                    "precision": ep["precision"],
                    "coarse_fallback": ep["coarse_fallback"],
                    "total_paths": len(paths),
                    "high_risk_count": high_risk_count,
                    "modules": modules,
                    "paths": paths,
                })
                total_paths_all += len(paths)
                total_high_risk_all += high_risk_count
            except Exception as sig_err:
                # [A3 2026-07-04] Per-signal failure → record error, continue
                from sv_query.cli.errors import code_for_exception, make_error
                err_data = make_error(
                    code_for_exception(sig_err), str(sig_err), command="trace_impact",
                )
                per_signal_errors.append({
                    "signal": sig,
                    "index": i,
                    "error": err_data["error"],
                    "error_code": err_data.get("error_code", "E_INTERNAL"),
                })
                signals_result.append({
                    "signal": sig,
                    "index": i,
                    "resolved_signal": getattr(sig_err, "resolved", None),
                    "resolution": getattr(sig_err, "resolution", "internal"),
                    "candidates": getattr(sig_err, "candidates", []),
                    "suggestions": getattr(sig_err, "suggestions", []),
                    "requested_bit": _bits[i] if i < len(_bits) else None,
                    "precision": "unknown",
                    "coarse_fallback": False,
                    "total_paths": 0,
                    "high_risk_count": 0,
                    "modules": [],
                    "paths": [],
                    "error": err_data["error"],
                })

        data = {
            "ok": per_signal_errors == [],
            "command": "trace_impact",
            "params": request_params(file, filelist, signals=signals, bits=bits, min_risk=min_risk, batch_file=batch_file, batch=batch, from_snapshot=from_snapshot, no_cache=no_cache),
            "result": {
                # [iter_266] 显式标注风险分的模型, 避免消费方把启发式当成标定过的度量
                "risk_model": "heuristic_v1 (未标定; 仅用于相对排序)",
                "signals": signals_result,
                "total_signals": len(signals),
                "total_paths": total_paths_all,
                "total_high_risk_count": total_high_risk_all,
                "failed_signals": len(per_signal_errors),
            },
            "errors": per_signal_errors,
        }
        if per_signal_errors:
            data["error_code"] = per_signal_errors[0].get("error_code")
        if json_output:
            emit_json(data, pretty)
        elif format == "json":
            # [iter_203] `--format json` 是旧别名, 过去落到 text 分支 → stdout 变成
            # **被 JSON 转义的字符串** (实测 `"Fanin of '...':\n  (no drivers)\n"`),
            # 不是结构化 JSON。现与 `--json` 走同一路径 (单一实现)。
            emit_json(data)
        else:
            output_text(data, human=human, tree=tree)

    except Exception as e:
        data = {"ok": False, "command": "trace_impact", "error": str(e), "errors": [str(e)]}
        if json_output:
            emit_json(data)
        else:
            print(f"Error: {e}", file=sys.stderr)
        raise typer.Exit(code=1) from None


def _build_impact_paths(
    signal: str, load_nodes: list, graph, sva_signals: set, cov_signals: set, min_risk: float
) -> list:
    """构建影响路径列表（从信号向下游追溯）

    Args:
        signal: 目标信号
        load_nodes: 下游负载节点列表（来自 trace_fanout）
        graph: 信号图
        sva_signals: 有 SVA 覆盖的信号集合
        cov_signals: 有 Covergroup 覆盖的信号集合
        min_risk: 最小风险分数（低于此值为 LOW）

    Returns:
        list: 影响路径列表
    """
    paths = []
    seen_paths = set()

    for node in load_nodes:
        node_id = node.id if hasattr(node, "id") else str(node)

        # 构建路径字符串
        path_nodes = [signal, node_id]

        # 递归向下追溯获取完整路径
        full_path = _get_full_load_path(node_id, graph, set())
        if len(full_path) > 1:
            path_nodes = [signal] + full_path

        path_key = " → ".join(path_nodes)
        if path_key in seen_paths:
            continue
        seen_paths.add(path_key)

        # 计算扇出
        downstream_fanout = len(
            [
                d
                for d in graph.successors(node_id)
                if graph.get_edge(node_id, d) and graph.get_edge(node_id, d).kind == EdgeKind.DRIVER
            ]
        )

        # 获取边的条件信息
        edge = graph.get_edge(signal, node_id)
        condition = edge.condition if edge and edge.condition else ""
        clock_domain = edge.clock_domain if edge and edge.clock_domain else ""
        assign_type = edge.assign_type if edge and edge.assign_type else ""

        # 计算风险分数
        risk_score = _calculate_risk(
            path_nodes, downstream_fanout, condition, clock_domain, sva_signals, cov_signals, signal
        )
        risk_level = _risk_to_level(risk_score, min_risk)

        # 检查覆盖状态
        target_covered = signal in sva_signals or signal in cov_signals
        node_covered = node_id in sva_signals or node_id in cov_signals

        coverage = {
            "sva": "covered" if node_id in sva_signals else "none",
            "covergroup": "covered" if node_id in cov_signals else "none",
        }

        # 生成建议
        suggestion = _generate_suggestion(path_nodes, risk_level, target_covered, node_covered, downstream_fanout)

        # 分类路径类型
        path_type = "combinational"
        if condition:
            path_type = "conditional"
        if assign_type == "nonblocking":
            path_type = "clocked"

        paths.append(
            {
                "path": path_nodes,
                "path_type": path_type,
                "risk": risk_level,
                "risk_score": risk_score,
                "fanout": downstream_fanout,
                "coverage": coverage,
                "condition": condition,
                "clock_domain": clock_domain,
                "suggestion": suggestion,
            }
        )

    return paths


def _get_full_load_path(signal_id: str, graph, visited: set) -> list:
    """递归获取完整的负载路径

    Args:
        signal_id: 当前信号 ID
        graph: 信号图
        visited: 已访问的节点集合（用于避免循环）

    Returns:
        list: 从当前信号开始的下游路径
    """
    if signal_id in visited:
        return []
    visited.add(signal_id)

    result = [signal_id]

    # 查找这个信号驱动的下游信号
    for succ in graph.successors(signal_id):
        edge = graph.get_edge(signal_id, succ)
        if edge and edge.kind == EdgeKind.DRIVER:
            sub_path = _get_full_load_path(succ, graph, visited)
            # 避免重复：只添加还没在 result 中的节点
            for node in sub_path[1:]:
                if node not in result:
                    result.append(node)

    return result


def _calculate_risk(
    path_nodes: list, fanout: int, condition: str, clock_domain: str, sva_signals: set, cov_signals: set, signal: str
) -> float:
    """计算路径风险分数

    Args:
        path_nodes: 路径节点列表
        fanout: 当前节点的扇出数
        condition: 驱动条件
        clock_domain: 时钟域
        sva_signals: SVA 覆盖的信号集合
        cov_signals: Covergroup 覆盖的信号集合
        signal: 目标信号

    Returns:
        float: 风险分数
    """
    score = 0.0

    # 路径长度风险
    score += len(path_nodes) * 5

    # 扇出风险
    score += fanout * 2

    # 无覆盖风险
    last_node = path_nodes[-1] if path_nodes else signal
    if last_node not in sva_signals and last_node not in cov_signals:
        score += 20

    # 高扇出风险
    if fanout > 10:
        score += 15
    elif fanout > 5:
        score += 10

    # 时钟/复位信号额外风险
    signal_name = signal.split(".")[-1].lower()
    if "clk" in signal_name or "clock" in signal_name:
        score += 20

    # 驱动条件复杂性
    if condition:
        score += 10

    return score


def _risk_to_level(score: float, min_risk: float) -> str:
    """将风险分数转换为等级"""
    if score >= min_risk:
        return "HIGH"
    elif score >= min_risk * 0.6:
        return "MEDIUM"
    else:
        return "LOW"


def _generate_suggestion(path_nodes: list, risk: str, target_covered: bool, node_covered: bool, fanout: int) -> str:
    """生成优化建议"""
    suggestions = []

    signal_name = path_nodes[-1].split(".")[-1] if path_nodes else ""

    if risk == "HIGH":
        if not node_covered:
            suggestions.append("Add SVA or coverage for this critical path")
        if fanout > 10:
            suggestions.append(f"High fanout ({fanout}), consider local buffering")

    if "clk" in signal_name.lower():
        if fanout > 50:
            suggestions.append("Clock network too heavy, consider clock gating")

    if not node_covered and len(path_nodes) > 2:
        suggestions.append("Long path without coverage, add intermediate checks")

    return "; ".join(suggestions)


def _extract_modules(paths: list) -> list:
    """提取所有涉及的模块"""
    modules = set()
    for path in paths:
        for node in path.get("path", []):
            parts = node.split(".")
            if len(parts) > 1:
                modules.add(parts[0])
    return sorted(list(modules))





# ==============================================================================
# [iter_231 P1] 命令注册: 规范入口在顶层 (`sv_query drivers` / `sv_query loads`, 方豆 2026-09-09 方案 a),
# 老名 `trace fanin` / `trace fanout` 作为**兼容别名**保留 —— 同一个函数对象, 无双份实现/双份签名。
# 顶层注册见 src/sv_query/cli/main.py (app.command("drivers")(fanin))。
# ==============================================================================
trace_app.command("fanin")(fanin)
trace_app.command("fanout")(fanout)

# [iter_253 T3-3] evidence / overview 拆到独立模块; 命令仍注册在 trace_app 上
from sv_query.cli.core.semantic.constraints import (  # noqa: E402
    constraint_chain_cmd,  # noqa: E402
    constraint_neighborhood_cmd,
    constraints_cmd,
)
from sv_query.cli.core.semantic.covergroups import (  # noqa: E402
    covergroup_cmd,
    covergroups_cmd,
    coverpoints_cmd,
)
from sv_query.cli.core.semantic.frontier import frontier_cmd  # noqa: E402
from sv_query.cli.core.semantic.tb_join import tb_join_cmd  # noqa: E402
from sv_query.cli.core.semantic.trace_evidence import evidence  # noqa: E402
from sv_query.cli.core.semantic.trace_lookup import lookup  # noqa: E402
from sv_query.cli.core.semantic.trace_manifest import manifest  # noqa: E402
from sv_query.cli.core.semantic.trace_overview import overview  # noqa: E402
from sv_query.cli.core.semantic.trace_profile import profile  # noqa: E402

trace_app.command("evidence")(evidence)
trace_app.command("overview", hidden=True)(overview)
trace_app.command("constraints")(constraints_cmd)
trace_app.command("constraint-neighborhood")(constraint_neighborhood_cmd)
trace_app.command("tb-join")(tb_join_cmd)
trace_app.command("frontier")(frontier_cmd)
trace_app.command("constraint-chain")(constraint_chain_cmd)
trace_app.command("covergroups")(covergroups_cmd)
trace_app.command("coverpoints")(coverpoints_cmd)
trace_app.command("covergroup")(covergroup_cmd)
trace_app.command("profile")(profile)
trace_app.command("lookup")(lookup)
trace_app.command("manifest")(manifest)
