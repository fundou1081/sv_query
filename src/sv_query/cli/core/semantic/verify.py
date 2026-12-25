"""[iter_330 / PLAN P34.1] 客观检查：双向一致性 + claim verification。

只读；所有输出 JSON-first。设计原则：
- verified / contradicted / unknown 三态，不把“无法证明”伪装成 false/true；
- 证据带 graph id / file:line（能拿到的）；
- 不做启发式推断。

命令：
  verify consistency   图/查询双向一致性 (reciprocity / bit / connection)
  verify claim         验证一条 claim (driver/path/connection/bit)
"""
from __future__ import annotations

import json
from pathlib import Path

import typer

from sv_query.cli._common import PREPROCESS_OPTION, _build_tracer, handle_compilation_error
from sv_query.cli._output import emit_json
from sv_query.cli.core.semantic.trace_common import _load_tracer_from_snapshot, resolve_signal
from sv_query.trace.core.compiler import CompilationError
from sv_query.trace.core.query import verification as shared_verify
from sv_query.trace.core.query.consistency import (
    _check_bit_mapping,
    _check_reciprocity,
)
from sv_query.trace.core.query.query_provenance import (
    UNKNOWN_RESOLUTIONS,
    classify_node,
    resolve_target,
)
from sv_query.trace.core.query.session_ops import DEFAULT_CONSISTENCY_CHECKS
from sv_query.trace.core.query.structural import StructuralError, symmetry_findings
from sv_query.trace.core.query.verification import ClaimValidationError

verify_app = typer.Typer(help="客观检查：双向一致性 + claim verification (只读, JSON-first)")


# ----------------------------------------------------------------------------
# 共享
# ----------------------------------------------------------------------------
def _build(file, filelist, log_level: str, from_snapshot: str | None = None,
           preprocess_macros: bool = True):
    if from_snapshot:
        if file or filelist:
            raise ValueError("--from-snapshot is mutually exclusive with --file/--filelist")
        return _load_tracer_from_snapshot(from_snapshot, log_level=log_level)
    if not file and not filelist:
        raise ValueError("Either --file, --filelist, or --from-snapshot must be provided")
    tracer = _build_tracer(file=file, filelist=filelist, log_level=log_level,
                           preprocess_macros=preprocess_macros)
    tracer.build_graph()
    return tracer


def _emit(data: dict, json_output: bool, pretty: bool) -> None:
    if json_output:
        emit_json(data, pretty)
        return
    # 简短人类输出
    if data.get("command") == "verify_structural":
        r = data.get("result", {})
        print(f"structural findings: {r.get('total', 0)}")
        for f in r.get("findings", [])[:20]:
            print(f"  [{f.get('check')}] {f.get('message')}")
            print(f"    seeds: {', '.join(f.get('seeds', []))}")
        return
    if data.get("command") == "verify_claim":
        r = data.get("result", {})
        print(f"claim: {r.get('claim')}")
        print(f"status: {r.get('status')}")
        if r.get("reason"):
            print(f"reason: {r.get('reason')}")
        for ev in r.get("evidence", [])[:5]:
            print(f"  evidence: {ev}")
        return
    r = data.get("result", {})
    print(f"verified: {r.get('verified')}")
    print(f"violations: {r.get('total_violations')}")
    for c in r.get("checks", []):
        print(f"  {c.get('check')}: {c.get('status')} "
              f"(checked={c.get('checked')}, violations={len(c.get('violations', []))}, "
              f"skipped={c.get('skipped', 0)})")
        for v in c.get("violations", [])[:5]:
            print(f"    - {v}")


def _resolve(graph, sig: str):
    r = resolve_signal(graph, sig)
    return r, (r.get("resolved") if r.get("ok") else None)


def _cli_resolve(graph, signal: str):
    result, resolved = _resolve(graph, signal)
    return resolved, (result.get("status") if result else "unknown")


def _check_connections(tracer, graph) -> dict:
    return shared_verify.connection_check(tracer, graph)


def _coverage_complete(results: list[dict]) -> bool:
    return not any(c.get("truncated") is True for c in results) and not any(
        c.get("status") not in ("pass", "fail") for c in results)


def consistency_cmd(
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    from_snapshot: str = typer.Option(None, "--from-snapshot",
                                      help="load snapshot graph; connection check runs when "
                                           "module_graph is present, legacy snapshots report unknown"),
    checks: str = typer.Option(",".join(DEFAULT_CONSISTENCY_CHECKS), "--checks",
                               help="comma-separated: reciprocity,bit,connection"),
    signal: str = typer.Option(None, "--signal", "-s", help="limit reciprocity/bit check to one signal"),
    max_nodes: int = typer.Option(200, "--max-nodes", help="reciprocity sample cap"),
    full: bool = typer.Option(False, "--full", help="check all signal nodes (no sampling)"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """双向一致性检查：fanin/fanout、bit mapping、connection。"""
    try:
        tracer = _build(file, filelist, log_level, from_snapshot=from_snapshot,
                        preprocess_macros=preprocess_macros)
        graph = tracer.get_graph()
        wanted = [c.strip() for c in checks.split(",") if c.strip()]
        unknown = [c for c in wanted if c not in ("reciprocity", "bit", "connection")]
        if unknown:
            raise ValueError(f"unknown check(s): {', '.join(unknown)}")
        signals = None
        resolution_error = ""
        if signal:
            r = resolve_signal(graph, signal)
            if not r["ok"]:
                data = {"ok": False, "command": "verify_consistency",
                        "error": f"signal {signal!r} {r['status']}",
                        "errors": [{"signal": signal, "resolution": r["status"],
                                    "candidates": r.get("candidates", []),
                                    "suggestions": r.get("suggestions", [])}]}
                _emit(data, json_output, pretty)
                raise typer.Exit(code=1)
            target = resolve_target(graph, signal)
            if target.unknown is not None:
                resolution_error = target.unknown.kind
            elif target.resolution in UNKNOWN_RESOLUTIONS:
                resolution_error = target.resolution
            else:
                node = graph.get_node(r["resolved"]) if r.get("resolved") else None
                if node is not None:
                    layout = classify_node(graph, node)
                    if layout.unknown is not None:
                        resolution_error = layout.unknown.kind
                if not resolution_error:
                    from sv_query.trace.core.query.connection_provenance import (
                        connection_unknown,
                    )
                    conn_unknown = connection_unknown(graph, r["resolved"])
                    if conn_unknown is not None:
                        resolution_error = conn_unknown.kind
            signals = [r["resolved"]]
        if not wanted:
            raise ValueError("no checks selected (use --checks reciprocity,bit,connection)")
        results = []
        if resolution_error:
            from sv_query.trace.core.query.session_ops import _resolve_error_results
            results = _resolve_error_results(
                tracer, graph, wanted, signals, max_nodes, full, resolution_error)
        elif "reciprocity" in wanted:
            results.append(_check_reciprocity(tracer, graph, signals, max_nodes, full))
        if not resolution_error:
            if "bit" in wanted:
                results.append(_check_bit_mapping(graph, signals))
            if "connection" in wanted:
                results.append(_check_connections(tracer, graph))
        total = sum(len(c.get("violations", [])) for c in results)
        all_known = all(c.get("status") in ("pass", "fail") for c in results)
        partial_checks = [c["check"] for c in results if c.get("truncated") is True]
        unknown_checks = [c["check"] for c in results
                          if c.get("status") not in ("pass", "fail")]
        coverage_complete = _coverage_complete(results) and not resolution_error
        data = {
            "ok": True,
            "command": "verify_consistency",
            "params": {"file": str(file) if file else None, "filelist": filelist,
                       "from_snapshot": from_snapshot,
                       "checks": wanted, "signal": signal, "max_nodes": max_nodes,
                       "full": full},
            "result": {
                "verified": total == 0 and all_known and coverage_complete,
                "coverage_complete": coverage_complete,
                "partial_checks": partial_checks,
                "total_violations": total,
                "unknown_checks": unknown_checks,
                "checks": results,
                **({"signal_error": resolution_error}
                   if resolution_error else {}),
            },
            "errors": [],
        }
        _emit(data, json_output, pretty)
    except typer.Exit:
        raise
    except CompilationError as e:
        handle_compilation_error(e)
    except Exception as e:
        data = {"ok": False, "command": "verify_consistency", "error": str(e),
                "errors": [str(e)]}
        _emit(data, json_output, pretty)
        raise typer.Exit(code=1) from None


# ----------------------------------------------------------------------------
# verify claim
# ----------------------------------------------------------------------------
def claim_cmd(
    claim: str = typer.Option(None, "--claim", help="JSON claim string"),
    claim_file: Path = typer.Option(None, "--claim-file", help="JSON claim file"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    from_snapshot: str = typer.Option(None, "--from-snapshot",
                                      help="Load graph from a saved snapshot tag (skip SV parse)"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """验证一条 claim；status = verified / contradicted / unknown。"""
    try:
        if not claim and not claim_file:
            raise ClaimValidationError("provide --claim JSON or --claim-file")
        try:
            raw = Path(claim_file).read_text() if claim_file else claim
            obj = json.loads(raw)
        except (OSError, json.JSONDecodeError) as exc:
            raise ClaimValidationError(f"invalid claim JSON: {exc}") from None
        if not isinstance(obj, dict):
            raise ClaimValidationError("claim must be a JSON object")
        shared_verify.validate_claim(obj)
        tracer = _build(file, filelist, log_level, from_snapshot=from_snapshot,
                        preprocess_macros=preprocess_macros)
        result = shared_verify.verify_claim(tracer, obj, _cli_resolve)
        data = {"ok": True, "command": "verify_claim",
                "params": {"file": str(file) if file else None,
                           "filelist": filelist,
                           "from_snapshot": from_snapshot},
                "result": result, "errors": []}
        _emit(data, json_output, pretty)
    except CompilationError as e:
        handle_compilation_error(e)
    except ClaimValidationError as e:
        data = {"ok": False, "command": "verify_claim", "error": str(e),
                "error_code": "E_INVALID_REQUEST",
                "errors": [str(e)]}
        _emit(data, json_output, pretty)
        raise typer.Exit(code=1) from None
    except Exception as e:
        data = {"ok": False, "command": "verify_claim", "error": str(e),
                "errors": [str(e)]}
        _emit(data, json_output, pretty)
        raise typer.Exit(code=1) from None


def structural_cmd(
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) multi-file project"),
    checks: str = typer.Option("symmetry", "--checks",
                               help="comma-separated: symmetry"),
    max_findings: int = typer.Option(100, "--max-findings", help="hard finding cap"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """结构审查：sibling 端口集合对称性；只输出候选 + 证据。"""
    try:
        wanted = [c.strip() for c in checks.split(",") if c.strip()]
        unknown = [c for c in wanted if c != "symmetry"]
        if unknown:
            raise ValueError(f"unknown check(s): {', '.join(unknown)}")
        tracer = _build(file, filelist, log_level)
        graph = tracer.get_graph()
        result = symmetry_findings(graph, max_findings=max_findings)
        data = {
            "ok": True,
            "command": "verify_structural",
            "params": {"file": str(file) if file else None,
                        "filelist": filelist, "checks": wanted,
                        "max_findings": max_findings},
            "result": result,
            "errors": [],
        }
        _emit(data, json_output, pretty)
    except CompilationError as e:
        handle_compilation_error(e)
    except StructuralError as e:
        data = {"ok": False, "command": "verify_structural", "error": str(e),
                "errors": [str(e)]}
        _emit(data, json_output, pretty)
        raise typer.Exit(code=1) from None
    except Exception as e:
        data = {"ok": False, "command": "verify_structural", "error": str(e),
                "errors": [str(e)]}
        _emit(data, json_output, pretty)
        raise typer.Exit(code=1) from None


verify_app.command("consistency")(consistency_cmd)
verify_app.command("claim")(claim_cmd)
verify_app.command("structural")(structural_cmd)
