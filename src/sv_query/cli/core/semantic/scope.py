"""[iter_344 / PLAN P44.3] scope 聚合：一个 scope 里有什么。

Scope 是入口/上下文层，不追因果：
- 实例类型/父/子
- 端口方向/宽度/canonical id/internal
- 生效参数
"""
from __future__ import annotations

from pathlib import Path

import typer

from sv_query.cli._common import PREPROCESS_OPTION, _build_tracer, handle_compilation_error
from sv_query.cli._output import emit_json
from sv_query.trace.core.compiler import CompilationError


def _params_for(tracer, path: str) -> list[dict]:
    try:
        adapter = tracer._get_adapter()
        for w in adapter.get_module_instances():
            sym = getattr(w, "_symbol", None)
            if getattr(sym, "hierarchicalPath", None) != path:
                continue
            body = getattr(sym, "body", None)
            rows = []
            for p in getattr(body, "parameters", []) or []:
                val = getattr(p, "value", None)
                try:
                    text = val.toString() if hasattr(val, "toString") else str(val)
                except Exception:
                    text = None
                rows.append({"name": str(getattr(p, "name", "")),
                             "value": text,
                             "is_overridden": bool(getattr(p, "isOverridden", False)),
                             "is_local_param": bool(getattr(p, "isLocalParam", False))})
            return rows
    except Exception:
        return []
    return []


def _signals_under(tracer, path: str) -> list[dict]:
    """[iter_345 / PLAN P44.5] scope 的直接子信号/端口（不展开因果）。"""
    graph = tracer.get_graph()
    prefix = path + "."
    out = []
    for nid in graph.nodes():
        if not nid.startswith(prefix):
            continue
        rest = nid[len(prefix):]
        if not rest or "." in rest:
            continue
        node = graph.get_node(nid)
        if node is None:
            continue
        kind = getattr(getattr(node, "kind", None), "name", "")
        if kind in ("INSTANTIATED_MODULE", "GENERATE_BLOCK"):
            continue
        direction = ""
        if kind == "PORT_IN":
            direction = "input"
        elif kind == "PORT_OUT":
            direction = "output"
        elif kind == "PORT_INOUT":
            direction = "inout"
        out.append({"name": rest, "canonical_id": nid, "kind": kind,
                    "width": list(node.width) if node.width else None,
                    "is_port": bool(getattr(node, "is_port", False))
                    or kind.startswith("PORT_"),
                    "direction": direction})
    out.sort(key=lambda x: x["name"])
    return out


def scope_cmd(
    path: str = typer.Argument(..., help="实例路径 (如 top.u_dut)"),
    file: Path = typer.Option(None, "--file", "-f", help="SystemVerilog source file"),
    filelist: str = typer.Option(None, "--filelist", help="filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    log_level: str = typer.Option("WARNING", "--log-level"),
) -> None:
    """一个 scope 的聚合清单：类型/父/子/端口/参数（不做因果追踪）。"""
    from sv_query.trace.core.query.session_ops import (
        SessionQueryError,
        normalize_scope_path,
    )
    from sv_query.trace.core.query.session_ops import (
        scope as session_scope,
    )

    params = {"path": path, "file": str(file) if file else None,
              "filelist": filelist}
    try:
        tracer = _build_tracer(file=file, filelist=filelist, log_level=log_level,
                               preprocess_macros=preprocess_macros)
        tracer.build_graph()
        path = normalize_scope_path(tracer, path)
        result = session_scope(tracer, path)
        data = {"ok": True, "command": "scope", "params": params,
                "result": result, "errors": []}
        if json_output:
            emit_json(data, pretty)
        else:
            print(f"scope: {path} ({result.get('module_type')})")
            print(f"children: {len(result.get('children', []))} "
                  f"ports: {len(result.get('ports', []))}")
    except typer.Exit:
        raise
    except CompilationError as e:
        handle_compilation_error(e)
    except SessionQueryError as exc:
        data = {"ok": False, "command": "scope", "params": params,
                "error": "scope not found", "error_code": exc.error_code,
                "result": None,
                "errors": [{"error": "scope not found", "path": path,
                            "hint": ("RTL scope 只支持 module/instance；"
                                     "class instance (如 top.e) 请用 `sv_query class <type>` "
                                     "或 `sv_query trace covergroup <cg> --instance top.e`")}]}
        if json_output:
            emit_json(data, pretty)
        else:
            print(f"Error: scope not found: {path}")
        raise typer.Exit(code=1) from None
    except Exception as e:
        data = {"ok": False, "command": "scope", "error": str(e),
                "params": params, "result": None, "errors": [str(e)]}
        if json_output:
            emit_json(data, pretty)
        else:
            print(f"Error: {e}")
        raise typer.Exit(code=1) from None
