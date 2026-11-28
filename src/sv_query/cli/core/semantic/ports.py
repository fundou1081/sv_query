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

from sv_query.cli.core.semantic._common import build_tracer, emit, fail
from sv_query.cli.core.semantic.trace_common import _load_tracer_from_snapshot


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
                raw = str(direction).lower()
                if "inout" in raw:
                    out[name] = "inout"
                elif "out" in raw:
                    out[name] = "output"
                elif "in" in raw:
                    out[name] = "input"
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


def ports_cmd(
    module: str = typer.Argument(..., help="模块名 (如 dma_top)"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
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
              else build_tracer(file, filelist, log_level))
    if tracer is None:
        return

    from sv_query.trace.core.graph.models import NodeKind

    graph = tracer.get_graph()
    port_kinds = {NodeKind.PORT_IN, NodeKind.PORT_OUT, NodeKind.PORT_INOUT}
    scopes = _resolve_port_scopes(tracer, module)
    if not scopes:
        fail("module has no ports (or module not found)", json_output, pretty, module=module,
             hint="用 `sv_query instances --json` / `sv_query hierarchy --json` 确认模块名")
    declared_cache = {scope: _module_port_directions(
        tracer, _scope_module_type(tracer, scope)) for scope in scopes}
    rows = []
    for scope in scopes:
        declared = declared_cache[scope]
        for nid in graph.nodes():
            n = graph.get_node(nid)
            if n is None or getattr(n, "module", None) != scope:
                continue
            if n.kind not in port_kinds and not getattr(n, "is_port", False):
                continue
            direction = {NodeKind.PORT_IN: "input", NodeKind.PORT_OUT: "output",
                         NodeKind.PORT_INOUT: "inout"}.get(n.kind)
            if direction is None:
                direction = (getattr(n, "extra", {}) or {}).get("direction", "")
            if direction not in {"input", "output", "inout"}:
                direction = declared.get(n.name, "")
            if direction not in {"input", "output", "inout"}:
                continue
            rows.append({
                "port": n.name,
                "id": n.id,
                "instance": scope,
                "direction": direction,
                "width": list(n.width) if n.width else None,
                "in_edges": len(list(graph.predecessors(nid))) if nid in graph else 0,
                "out_edges": len(list(graph.successors(nid))) if nid in graph else 0,
            })
    if not rows:
        fail("module has no ports (or module not found)", json_output, pretty, module=module,
             hint="用 `sv_query instances --json` / `sv_query hierarchy --json` 确认模块名")
    rows.sort(key=lambda r: (r["direction"], r["port"] or "", r["instance"]))
    by_dir: dict[str, int] = {}
    for r in rows:
        by_dir[r["direction"]] = by_dir.get(r["direction"], 0) + 1
    result = {"ok": True, "module": module, "count": len(rows),
              "by_direction": by_dir, "resolved_scopes": scopes,
              "ambiguous": len(scopes) > 1, "ports": rows}
    emit(result, json_output, pretty)
