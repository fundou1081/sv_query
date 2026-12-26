"""
core/semantic/ports.py — [iter_237] 模块端口总览 (`sv_query ports <模块名>`)

回答: "这个模块有哪些端口、方向、位宽、各连了几条边?" ——
数据来自信号图的 PORT_IN/PORT_OUT/PORT_INOUT 节点 (+ 出入边计数)。
比 `connections <模块>` 更"表格式": 一行一个端口, 适合 agent 直接消费。
"""
from __future__ import annotations

import logging
from pathlib import Path

import typer

from sv_query.cli._common import PREPROCESS_OPTION
from sv_query.cli.core.semantic._common import build_tracer, emit, fail
from sv_query.cli.core.semantic.trace_common import _load_tracer_from_snapshot
from sv_query.trace.core.graph.models import NodeKind

_PORT_KINDS = {NodeKind.PORT_IN, NodeKind.PORT_OUT, NodeKind.PORT_INOUT}
_DIRECTIONS = ("input", "output", "inout", "ref", "interface", "unknown")
_KIND_FALLBACK = {NodeKind.PORT_OUT: "output", NodeKind.PORT_INOUT: "inout"}


def _module_port_directions(tracer, module: str) -> dict[str, str]:
    """Fallback directions for top-level output-reg ports without extra metadata."""
    try:
        adapter = tracer._get_adapter()
        for mod in adapter.get_modules():
            if adapter.get_module_name(mod) != module:
                continue
            out = {}
            for port in adapter.get_port_declarations(mod):
                name, direction = adapter.get_port_name_and_direction(port)
                if direction in _DIRECTIONS:
                    out[name] = direction
            return out
    except Exception as e:
        import logging
        logging.getLogger(__name__).debug("port direction fallback failed: %s", e)
    return {}


def _resolve_port_scopes(tracer, module: str) -> list[str]:
    """Resolve a module name or elaborate instance path to graph scopes."""
    graph = tracer.get_graph()
    try:
        instances = list(tracer.get_instances())
    except Exception as e:
        logging.getLogger(__name__).debug("ports instance lookup failed: %s", e)
        instances = []
    for inst in instances:
        if inst.full_path == module:
            return [module]
    by_type = sorted({i.full_path for i in instances if i.module_type == module})
    if by_type:
        return by_type
    by_name = sorted({i.full_path for i in instances if i.name == module})
    if by_name:
        return by_name
    if any(getattr(graph.get_node(nid), "module", None) == module
           for nid in graph.nodes()):
        return [module]
    return []


def _scope_module_type(tracer, scope: str) -> str:
    try:
        for inst in tracer.get_instances():
            if inst.full_path == scope:
                return inst.module_type
    except Exception as e:
        logging.getLogger(__name__).debug("scope module type lookup failed: %s", e)
    return scope


def _port_direction(graph, port, declared: dict[str, str]) -> str:
    """Closed-enum direction from the M5 fact/record, never NodeKind proof."""
    extra_direction = (getattr(port, "extra", {}) or {}).get("direction")
    if extra_direction in _DIRECTIONS:
        return extra_direction
    try:
        records = graph.connection_records.for_port_node(port.id)
    except Exception:
        records = []
    for record in records:
        if record.direction in _DIRECTIONS:
            return record.direction
    declared_direction = declared.get(getattr(port, "name", ""))
    if declared_direction in _DIRECTIONS:
        return declared_direction
    return _KIND_FALLBACK.get(port.kind, "unknown")


def _port_row(graph, nid: str, port, scope: str,
              declared: dict[str, str]) -> dict | None:
    port_name = getattr(port, "name", "")
    if port.kind not in _PORT_KINDS and not getattr(port, "is_port", False):
        return None
    direction = _port_direction(graph, port, declared)
    return {
        "port": port_name,
        "id": port.id,
        "instance": scope,
        "direction": direction,
        "width": list(port.width) if port.width else None,
        "in_edges": len(list(graph.predecessors(nid))),
        "out_edges": len(list(graph.successors(nid))),
    }


def _collect_port_rows(graph, scopes: list[str],
                       declared_cache: dict[str, dict[str, str]]) -> list[dict]:
    rows = []
    for scope in scopes:
        declared = declared_cache[scope]
        for nid in graph.nodes():
            port = graph.get_node(nid)
            if port is None or getattr(port, "module", None) != scope:
                continue
            row = _port_row(graph, nid, port, scope, declared)
            if row is not None:
                rows.append(row)
    return rows


def _by_direction(rows: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in rows:
        out[row["direction"]] = out.get(row["direction"], 0) + 1
    return out


def ports_cmd(
    module: str = typer.Argument(..., help="模块名 (如 dma_top)"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    from_snapshot: str = typer.Option(None, "--from-snapshot", help="load graph from snapshot tag"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """模块端口一览 (方向/位宽/入边数/出边数)。

注意: in_edges/out_edges 是**信号图原始邻接计数**, 不是语义上的 driver/load 判定
(要看语义用 `sv_query connections <模块>` / `sv_query drivers`)。
"""
    tracer = (_load_tracer_from_snapshot(from_snapshot) if from_snapshot
              else build_tracer(file, filelist, log_level,
                                preprocess_macros=preprocess_macros))
    if tracer is None:
        return

    graph = tracer.get_graph()
    scopes = _resolve_port_scopes(tracer, module)
    if not scopes:
        fail("module has no ports (or module not found)", json_output, pretty, module=module,
             hint="用 `sv_query instances --json` / `sv_query hierarchy --json` 确认模块名")
    declared_cache = {scope: _module_port_directions(
        tracer, _scope_module_type(tracer, scope)) for scope in scopes}
    rows = _collect_port_rows(graph, scopes, declared_cache)
    if not rows:
        fail("module has no ports (or module not found)", json_output, pretty, module=module,
             hint="用 `sv_query instances --json` / `sv_query hierarchy --json` 确认模块名")
    rows.sort(key=lambda r: (r["direction"], r["port"] or "", r["instance"]))
    result = {"ok": True, "module": module, "count": len(rows),
              "by_direction": _by_direction(rows), "resolved_scopes": scopes,
              "ambiguous": len(scopes) > 1, "ports": rows}
    emit(result, json_output, pretty)
