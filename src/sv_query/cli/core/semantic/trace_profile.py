from __future__ import annotations

import logging
import re
from pathlib import Path

import typer

from sv_query.cli._common import PREPROCESS_OPTION, _build_tracer, handle_compilation_error
from sv_query.cli._output import emit_json
from sv_query.cli.core.semantic.trace_common import (
    SignalResolutionError,
    _collect_signals,
    resolution_error_message,
    resolve_signal,
)
from sv_query.trace.core.compiler import CompilationError
from sv_query.trace.core.graph.models import TraceNode
from sv_query.trace.core.query.query_provenance import (
    candidate_bit_meta,
    classify_node,
    merge_unknown,
    unknown_dict,
)
from sv_query.trace.core.source_assignment import (
    compiled_line_shift,
    condition_literal_value,
    find_functional_assignment,
)
from sv_query.trace.core.trace_evidence import TraceEvidenceResolver

logger = logging.getLogger(__name__)


def _declaration_line(tracer, node) -> int:
    line = max(0, getattr(node, "line", 0))
    if not line:
        return 0
    try:
        sources = tracer._get_compiler().sources
    except Exception as exc:
        logger.debug("profile compiler sources unavailable: %s", exc)
        return max(1, line)
    text = sources.get(node.file, "")
    if not text:
        for key, value in sources.items():
            if Path(key).name == Path(node.file).name:
                text = value
                break
    return max(1, line - compiled_line_shift(node.file, text))


def _first_source(edge) -> tuple[str, int | None]:
    loc = getattr(edge, "source_location", None)
    if loc is not None and not loc.is_empty():
        return loc.file, loc.line_start
    return "", None


def _edge_of(text: str, signal: str) -> str | None:
    if not text or not signal:
        return None
    leaf = signal.split(".")[-1]
    m = re.search(rf"\b(posedge|negedge)\s+{re.escape(leaf)}\b", text)
    return m.group(1) if m else None


def _active_low(cond: str, signal: str) -> bool | None:
    if not signal:
        return None
    leaf = signal.split(".")[-1]
    c = (cond or "").replace(" ", "")
    if re.search(rf"!\b{re.escape(leaf)}\b", c):
        return True
    value = condition_literal_value(c)
    if value is not None:
        return value == 0
    if re.search(rf"\b{re.escape(leaf)}\b", c):
        return False
    return None

def _bit_meta(node, graph, requested: str | None = None) -> dict:
    """Semantic bit metadata only (no id-suffix synthesis)."""
    meta = candidate_bit_meta(graph, node)
    return meta if meta is not None else {}


def _build_stage_index(graph) -> dict[str, int]:
    """[iter_339 / PLAN P40.2] REG -> pipeline stage（每图一次）。

    只给 detect_pipeline 识别出的 pipeline reg 映射；状态机/控制/组合不做猜测。
    """
    try:
        from sv_query.trace.core.graph.analyzer.pipeline_viz import detect_pipeline
        from sv_query.trace.core.graph.analyzer.signal_classifier import classify_graph
        classification = classify_graph(graph)
        info = detect_pipeline(graph, classification)
        out = {}
        for stage in getattr(info, "stages", []):
            for rid in getattr(stage, "reg_nodes", []):
                out[rid] = int(getattr(stage, "stage_id", 0))
        return out
    except Exception as exc:
        logger.debug("pipeline detection unavailable: %s", exc)
        return {}


def _build_type_lookup(adapter):
    """[iter_338 / PLAN P40.1] node -> semantic type metadata.

    只解析 module/instance 内的 Port/Variable；class/constraint 暂不伪装。
    """
    modules = {}
    for m in getattr(adapter, "get_modules", lambda: [])():
        hp = getattr(m, "hierarchicalPath", None)
        if hp:
            modules[hp] = m
    symbol_cache = {}
    path_symbols: dict[str, object] = {}

    def _walk_scope(scope, seen):
        sid = id(scope)
        if sid in seen:
            return
        seen.add(sid)
        body = getattr(scope, "body", None)
        if body is None:
            try:
                body = list(scope)
            except TypeError:
                body = []
        for member in body:
            hp = getattr(member, "hierarchicalPath", None)
            kind = str(getattr(member, "kind", ""))
            if hp and (("Port" in kind) or ("Variable" in kind) or ("Net" in kind)):
                path_symbols[hp] = member
            if "GenerateBlockArray" in kind:
                for entry in getattr(member, "entries", []) or []:
                    _walk_scope(entry, seen)
            elif "GenerateBlock" in kind:
                _walk_scope(member, seen)

    for _m in modules.values():
        _walk_scope(_m, set())

    def _symbols(mod):
        key = id(mod)
        if key in symbol_cache:
            return symbol_cache[key]
        out = {}
        for member in getattr(mod, "body", []) or []:
            name = getattr(member, "name", None)
            if not name:
                continue
            out[str(name).strip()] = member
        symbol_cache[key] = out
        return out

    def lookup(node):
        nid = getattr(node, "id", "") or ""
        direct = path_symbols.get(re.sub(r"\[[^\]]+\]$", "", nid).strip())
        if direct is not None:
            return direct
        base = (getattr(node, "name", "") or "").split("[")[0].strip()
        if not base:
            return None
        mod = modules.get(getattr(node, "module", "") or "")
        if mod is None:
            return None
        return _symbols(mod).get(base)

    def member_info_for(module_path: str, base: str):
        if "." not in base:
            return None
        mod = modules.get(module_path or "")
        if mod is None:
            return None
        parts = base.split(".")
        sym = _symbols(mod).get(parts[0])
        if sym is None:
            return None
        try:
            layout = adapter.get_packed_member_layout(sym) or []
        except Exception:
            return None
        name = ".".join(parts[1:])
        for m in layout:
            if m.get("name") == name:
                return {"parent_type": str(getattr(sym, "type", "") or ""),
                        **m}
        return None

    def member_info(node):
        """[iter_340 / PLAN P41.1] struct 成员类型：从父 symbol layout 推导。"""
        base = (getattr(node, "name", "") or "").split("[")[0].strip()
        return member_info_for(getattr(node, "module", "") or "", base)

    lookup.member_info = member_info
    lookup.member_info_for = member_info_for
    return lookup


def _type_meta(node, type_lookup, adapter=None) -> dict:
    kind = getattr(getattr(node, "kind", None), "name", "")
    base = {"kind": kind, "known": False, "name": None, "canonical": None,
            "is_enum": False, "is_struct": False, "is_union": False,
            "is_unpacked_array": False, "is_packed_array": False,
            "is_array": False, "array_element": None,
            "bit_width": None, "is_signed": None,
            "member_of": None, "member_offset": None,
            "enum_values": [], "packed_members": []}
    if type_lookup is None:
        return base
    sym = type_lookup(node)
    if sym is None:
        info = getattr(type_lookup, "member_info", lambda _n: None)(node)
        if info is None and getattr(node, "parent", None):
            base_name = (getattr(node, "name", "") or "").split("[")[0].strip()
            parent_name = str(node.parent).rsplit(".", 1)[-1]
            info = getattr(type_lookup, "member_info_for", lambda *_a: None)(
                getattr(node, "module", "") or "", f"{parent_name}.{base_name}")
        if info is None:
            return base
        return {
            **base,
            "known": True,
            "name": f"{info.get('parent_type', '')}.{info.get('name', '')}",
            "canonical": info.get("parent_type"),
            "bit_width": info.get("width"),
            "is_signed": info.get("signed"),
            "member_of": info.get("parent_type"),
            "member_offset": info.get("offset"),
        }
    t = getattr(sym, "type", None)
    if t is None:
        return base
    ct = getattr(t, "canonicalType", None) or t
    name = str(t) if t is not None else None
    canonical = str(ct) if ct is not None else None
    values = []
    if bool(getattr(ct, "isEnum", False)):
        m = re.search(r"enum\s*\{(.*?)\}", canonical or "")
        if m:
            for part in m.group(1).split(","):
                if "=" in part:
                    n, v = part.split("=", 1)
                    values.append({"name": n.strip(), "value": v.strip()})
    members = []
    if adapter is not None and (bool(getattr(ct, "isStruct", False))
                                or bool(getattr(ct, "isPackedUnion", False))):
        try:
            members = adapter.get_packed_member_layout(sym) or []
        except Exception:
            members = []
    return {
        **base,
        "known": True,
        "name": name,
        "canonical": canonical,
        "is_enum": bool(getattr(ct, "isEnum", False)),
        "is_struct": bool(getattr(ct, "isStruct", False)),
        "is_union": bool(getattr(ct, "isPackedUnion", False)),
        "is_unpacked_array": bool(getattr(ct, "isUnpackedArray", False)),
        "is_packed_array": bool(getattr(ct, "isPackedArray", False)),
        "is_array": bool(getattr(ct, "isUnpackedArray", False)
                         or getattr(ct, "isAssociativeArray", False)
                         or getattr(ct, "isQueue", False)
                         or getattr(ct, "isDynamicallySizedArray", False)),
        "array_element": (str(getattr(ct, "elementType", None))
                          if getattr(ct, "elementType", None) is not None else None),
        "bit_width": getattr(t, "bitWidth", None),
        "is_signed": bool(getattr(t, "isSigned", False)),
        "member_of": None,
        "member_offset": None,
        "enum_values": values,
        "packed_members": members,
    }


def _unknown_profile_node_fields(node) -> dict:
    if node is None:
        return {"width": None, "is_signed": None, "kind": "", "module": ""}
    return {
        "width": list(node.width) if node.width else None,
        "is_signed": getattr(node, "is_signed", None),
        "kind": getattr(getattr(node, "kind", None), "name", ""),
        "module": getattr(node, "module", ""),
    }


def _unknown_profile_row(sig: str, res: dict, *, node=None,
                         unknown=None) -> dict:
    if unknown is None:
        unknown = res.get("query_unknown")
    node_id = res.get("resolved")
    resolution = res.get("status", "exact")
    payload = unknown_dict(unknown)
    fields = _unknown_profile_node_fields(node)
    row = {
        "signal": sig, "index": 0,
        "resolved_signal": node_id if node is not None or node_id else None,
        "resolution": resolution,
        "aliases": [], "width": fields["width"],
        "is_signed": fields["is_signed"],
        "kind": fields["kind"],
        "module": fields["module"],
        "type": {}, "bit": None, "source": {}, "role": {},
        "clock_domains": [], "clocks": [], "resets": [],
        "sequential": {"is_sequential": False, "assign_types": [],
                       "stage": None, "stage_known": False,
                       "stage_source": None, "stage_unknown_reason": None,
                       "sample": None, "sample_unknown_reason": None,
                       "always": None},
        "precision": "unknown",
        "driver_count": 0, "load_count": 0,
        "error": "",
    }
    if payload is not None:
        row["query_unknown"] = payload
    return row


def _profile_signal(tracer, graph, sig: str, evidence_resolver=None, type_lookup=None, adapter=None, stage_index=None) -> dict:
    res = resolve_signal(graph, sig)
    if not res["ok"]:
        raise SignalResolutionError(
            resolution_error_message(sig, res),
            error_code=("E_SIGNAL_AMBIGUOUS" if res["status"] == "ambiguous"
                        else "E_SIGNAL_NOT_FOUND"),
            resolution=res["status"], candidates=res.get("candidates"),
            suggestions=res.get("suggestions"),
        )
    node_id = res["resolved"]
    node: TraceNode | None = graph.get_node(node_id) if node_id else None
    if node is None:
        if res["status"] in (
                "bit_unknown", "packed_element_missing",
                "array_element_missing", "unresolved_layout"):
            return _unknown_profile_row(sig, res)
        raise SignalResolutionError(
            f"resolved signal {node_id!r} has no graph node",
            error_code="E_SIGNAL_NOT_FOUND", resolution=res["status"],
        )
    layout = classify_node(graph, node)
    if res.get("query_unknown") is not None or layout.unknown is not None:
        unknown = res.get("query_unknown") or layout.unknown
        return _unknown_profile_row(sig, res, node=node, unknown=unknown)

    clocks: list[dict] = []
    resets: list[dict] = []
    assign_types: list[str] = []
    driver_file, driver_line = "", None
    for pred in sorted(graph.predecessors(node_id)):
        for edge in graph.get_edges(pred, node_id):
            kind = getattr(getattr(edge, "kind", None), "name", "")
            cond = getattr(edge, "condition", "") or getattr(edge, "effective_condition", "")
            if kind == "CLOCK":
                clocks.append({"signal": pred, "condition": cond,
                               "clock_domain": getattr(edge, "clock_domain", "")})
            elif kind == "RESET":
                resets.append({"signal": pred, "condition": cond})
            elif kind == "DRIVER":
                at = getattr(edge, "assign_type", "")
                if at and at not in assign_types:
                    assign_types.append(at)
                if driver_line is None:
                    driver_file, driver_line = _first_source(edge)

    clock_domains = sorted({c.get("clock_domain") or c["signal"] for c in clocks})
    is_seq = bool(clocks or resets) or any(
        t in ("always_ff", "always_ff_nonblocking", "nonblocking") for t in assign_types)
    # 用 evidence resolver 修正 driver 源码行（edge.source_location 常是条件行）
    always_text = ""
    always_loc = None
    if evidence_resolver is not None:
        try:
            ev = evidence_resolver.resolve(node_id)
            loc = getattr(ev, "source_location", None)
            if loc is not None and not loc.is_empty():
                driver_file, driver_line = loc.file, loc.line_start
                snippet = getattr(ev, "enclosing_always", None)
                if snippet is not None and driver_file:
                    try:
                        text = Path(driver_file).read_text(errors="ignore")
                        found = find_functional_assignment(
                            node_id, text,
                            getattr(snippet, "line_start", 0),
                            getattr(snippet, "line_end", 0))
                        if found is not None:
                            driver_line = found[0]
                    except OSError as exc:
                        logger.debug("profile source read failed for %s: %s", driver_file, exc)
            snippet = getattr(ev, "enclosing_always", None)
            if snippet is not None:
                always_text = getattr(snippet, "text", "") or ""
                always_loc = getattr(snippet, "location", None)
        except Exception as ev_err:
            logger.debug("profile evidence driver loc failed for %s: %s", node_id, ev_err)
    for c in clocks:
        c["edge"] = _edge_of(always_text, c["signal"])
    for r in resets:
        r["edge"] = _edge_of(always_text, r["signal"])
        r["async"] = r["edge"] is not None
        r["active_low"] = _active_low(r.get("condition", ""), r["signal"])
    # [iter_339 / PLAN P40.2] stage / sample：有证据才给，组合/多 clock 显式 unknown
    stage = None
    stage_known = False
    stage_reason = None
    stage_source = None
    if node.kind.name == "REG":
        if stage_index and node_id in stage_index:
            stage = stage_index[node_id]
            stage_known = True
            stage_source = "pipeline_detect"
        else:
            stage_reason = ("no_pipeline_detected" if not stage_index
                            else "not_pipeline_reg")
    else:
        stage_reason = "combinational"
    sample = None
    sample_reason = None
    if is_seq:
        uniq_clocks = {c["signal"] for c in clocks}
        if len(uniq_clocks) == 1 and clocks:
            edge = clocks[0].get("edge")
            if edge:
                sample = f"{edge} {clocks[0]['signal']}"
            else:
                sample_reason = "clock_edge_unknown"
        elif len(uniq_clocks) > 1:
            sample_reason = "multi_clock"
        else:
            sample_reason = "no_clock"
    else:
        sample_reason = "combinational"

    aliases = []
    for a in (node.id, node.name,
              node.id.split(".", 1)[1] if "." in node.id else ""):
        if a and a not in aliases:
            aliases.append(a)

    fin = (tracer.trace_fanin_outcome(node_id, depth=1)
           if hasattr(tracer, "trace_fanin_outcome") else None)
    fan = (tracer.trace_fanout_outcome(node_id, depth=1)
           if hasattr(tracer, "trace_fanout_outcome") else None)
    if fin is None:
        from sv_query.trace.core.query.query_provenance import QueryOutcome
        fin = QueryOutcome(tuple(tracer.trace_fanin(node_id, depth=1)), None)
    if fan is None:
        from sv_query.trace.core.query.query_provenance import QueryOutcome
        fan = QueryOutcome(tuple(tracer.trace_fanout(node_id, depth=1)), None)
    fin_unknown = merge_unknown(fin.unknown, fan.unknown)
    precision = ("unknown" if fin_unknown is not None
                 else layout.precision)
    from .trace_common import driver_stats_outcome
    stats = driver_stats_outcome(graph, node_id, fin)
    driver_count = stats.count
    load_count = 0 if fin_unknown is not None else len(fan.nodes)
    return {
        "signal": sig,
        "index": 0,
        "resolved_signal": node_id,
        "resolution": res["status"],
        "aliases": aliases,
        "width": list(node.width) if node.width else None,
        "is_signed": node.is_signed,
        "kind": getattr(getattr(node, "kind", None), "name", ""),
        "module": node.module,
        "type": _type_meta(node, type_lookup, adapter),
        "bit": _bit_meta(node, graph, res.get("resolved")),
        "source": {
            "file": getattr(node, "file", ""),
            "line": _declaration_line(tracer, node),
            "declaration": (f"{node.file}:{_declaration_line(tracer, node)}"
                            if getattr(node, "file", "") and getattr(node, "line", 0) else ""),
            "driver": ({"file": driver_file, "line": driver_line}
                       if driver_line is not None else None),
        },
        "role": {
            "is_clock": bool(node.is_clock),
            "is_reset": bool(node.is_reset),
            "is_enable": bool(node.is_enable),
            "is_port": bool(node.is_port),
            "modport_dir": node.modport_dir,
        },
        "clock_domains": clock_domains,
        "clocks": clocks,
        "resets": resets,
        "sequential": {
            "is_sequential": is_seq,
            "assign_types": assign_types,
            "stage": stage,
            "stage_known": stage_known,
            "stage_source": stage_source,
            "stage_unknown_reason": stage_reason,
            "sample": sample,
            "sample_unknown_reason": sample_reason,
            "always": ({"file": always_loc.file, "line": always_loc.line_start}
                       if always_loc is not None and not always_loc.is_empty() else None),
        },
        "precision": precision,
        "driver_count": driver_count,
        "load_count": load_count,
        "error": "",
        **({"query_unknown": unknown_dict(fin_unknown)}
           if unknown_dict(fin_unknown) is not None else {}),
    }


def _profile_envelope(signals, out, errors, params) -> dict:
    data = {
        "ok": not errors,
        "command": "trace_profile",
        "params": params,
        "result": {"signals": out, "total_signals": len(signals),
                   "failed_signals": len(errors)},
        "errors": errors,
    }
    if errors:
        data["error_code"] = errors[0].get("error_code")
    return data


def profile(
    signal: str = typer.Argument(None, help="Signal to profile (e.g., top.q). Optional with --batch/--batch-file."),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    batch_file: str = typer.Option(None, "--batch-file", help="one signal per line"),
    batch: str = typer.Option(None, "--batch", help="comma-separated signals"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """信号 profile：canonical/aliases/位映射/clock/reset/sequential/source。"""
    try:
        signals = _collect_signals(signal, batch_file, batch)
        tracer = _build_tracer(file=file, filelist=filelist, log_level=log_level, preprocess_macros=preprocess_macros)
        graph = tracer.build_graph()
        out = []
        errors = []
        try:
            _adapter = tracer._get_adapter()
            evidence_resolver = TraceEvidenceResolver(graph=graph, adapter=_adapter)
            type_lookup = _build_type_lookup(_adapter)
        except Exception:
            evidence_resolver = None
            type_lookup = None
        stage_index = _build_stage_index(graph)
        for i, sig in enumerate(signals):
            try:
                item = _profile_signal(tracer, graph, sig, evidence_resolver,
                                       type_lookup, _adapter, stage_index)
                item["index"] = i
                out.append(item)
            except Exception as e:
                errors.append({
                    "signal": sig, "index": i,
                    "error": str(e),
                    "error_code": getattr(e, "error_code", "E_INTERNAL"),
                    "resolution": getattr(e, "resolution", "internal"),
                    "candidates": getattr(e, "candidates", []),
                })
                out.append({
                    "signal": sig, "index": i,
                    "resolved_signal": None,
                    "resolution": getattr(e, "resolution", "internal"),
                    "aliases": [], "width": None, "is_signed": None, "kind": "",
                    "module": "", "bit": None, "source": {}, "role": {},
                    "clock_domains": [], "clocks": [], "resets": [],
                    "sequential": {"is_sequential": False, "assign_types": [],
                                   "stage": None, "stage_known": False},
                    "precision": "unknown",
                    "driver_count": 0, "load_count": 0,
                    "error": str(e),
                })
        params = {"signals": signals, "file": str(file) if file else None,
                  "filelist": filelist, "batch_file": batch_file, "batch": batch}
        data = _profile_envelope(signals, out, errors, params)
        if json_output:
            emit_json(data, pretty)
        else:
            for item in out:
                print(f"{item['signal']} -> {item.get('resolved_signal')}")
                print(f"  width={item.get('width')} signed={item.get('is_signed')} "
                      f"clock={item.get('clock_domains')} reset={[r['signal'] for r in item.get('resets', [])]} "
                      f"sequential={item.get('sequential', {}).get('is_sequential')}")
    except CompilationError as e:
        handle_compilation_error(e)
    except Exception as e:
        data = {"ok": False, "command": "trace_profile", "error": str(e),
                "errors": [str(e)]}
        if json_output:
            emit_json(data, pretty)
        else:
            print(f"Error: {e}", file=__import__("sys").stderr)
        raise typer.Exit(code=1) from None
