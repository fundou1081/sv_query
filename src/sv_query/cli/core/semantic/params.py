"""
core/semantic/params.py — [iter_237] 实例参数生效值查询 (`sv_query params <实例路径>`)

回答: "这个实例的 `#(.WIDTH(8))` 到底生效成什么?" ——
pyslang 的 `InstanceSymbol.body.parameters` 给出**求值后**的参数 (ConstantValue),
并能区分 **被 override** 与 **用默认值** (`isOverridden`)。
"""
from __future__ import annotations

import logging
from pathlib import Path

import typer

from sv_query.cli.core.semantic._common import build_tracer, emit, fail


def params_cmd(
    path: str = typer.Argument(..., help="实例路径 (如 top.u_dut)"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    from_snapshot: str = typer.Option(None, "--from-snapshot",
                                      help="load snapshot graph (parameters require live sources; explicit limitation)"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """实例的**生效参数值** (含是否被 override)。

    例: sv_query params top.u_child --filelist project.f --json
    """
    if from_snapshot:
        if file or filelist:
            fail("--from-snapshot is mutually exclusive with --file/--filelist",
                 json_output, pretty)
        from sv_query.cli.core.semantic.trace_common import _load_tracer_from_snapshot
        tracer = _load_tracer_from_snapshot(from_snapshot, log_level=log_level)
    else:
        tracer = build_tracer(file, filelist, log_level)
        if tracer is None:
            return

    if getattr(tracer, "_hydrated_without_sources", False):
        fail("parameter lookup requires live sources (snapshot has no symbol bodies)",
             json_output, pretty, path=path,
             hint="run against --file/--filelist instead of --from-snapshot")

    from sv_query.trace.core.query.session_ops import params_for_instance
    rows = params_for_instance(tracer, path)
    if rows is None:
        fail("instance not found", json_output, pretty, path=path,
             hint="用 `sv_query instances --json` 列可用实例")

    target_sym = None
    try:
        adapter = tracer._get_adapter()
        for w in adapter.get_module_instances():
            sym = getattr(w, "_symbol", None)
            if getattr(sym, "hierarchicalPath", None) == path:
                target_sym = sym
                break
    except Exception as exc:
        logging.getLogger(__name__).debug("module type lookup failed: %s", exc)
    mtype = getattr(getattr(target_sym, "type", None), "value", None)
    emit({"ok": True, "instance": path, "module_type": str(mtype) if mtype else None,
          "count": len(rows), "parameters": rows}, json_output, pretty)
