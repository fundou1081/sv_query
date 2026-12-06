"""P205.3 — bundled first-success demo."""
from __future__ import annotations

import json
from importlib import resources

import typer

from sv_query.trace.unified_tracer import UnifiedTracer


def _demo_path():
    return resources.files("sv_query._assets.demo") / "demo.sv"


def _payload() -> dict:
    with resources.as_file(_demo_path()) as path:
        tracer = UnifiedTracer(files=[str(path)], log_level="ERROR")
        tracer.build_graph()
        rows = tracer.trace_fanin("demo.z", depth=1)
        drivers = [str(getattr(node, "id", node)) for node in rows]
    if drivers != ["demo.y"]:
        return {"ok": False, "command": "demo",
                "error": f"unexpected demo drivers: {drivers}",
                "error_code": "E_DEMO_ASSERTION"}
    return {
        "ok": True,
        "command": "demo",
        "result": {
            "fixture": "sv_query/_assets/demo/demo.sv",
            "module": "demo",
            "query": "drivers demo.z --depth 1",
            "drivers": drivers,
            "expected": ["demo.y"],
            "next": [
                "sv_query capabilities --json",
                "sv_query drivers demo.z --file <your-file> --depth 1 --json",
                "sv_query verify claim --file <your-file> --json --claim '{...}'",
            ],
        },
    }


def demo(
    json_output: bool = typer.Option(False, "--json", "-j", help="Emit a JSON envelope"),
) -> None:
    """Run a bundled first query; proves install/parser/query works without an RTL repo."""
    data = _payload()
    if json_output:
        typer.echo(json.dumps(data, indent=2, sort_keys=True))
        if not data.get("ok"):
            raise SystemExit(1)
        return
    if not data.get("ok"):
        typer.echo(f"demo failed: {data.get('error')}", err=True)
        raise typer.Exit(1)
    result = data["result"]
    typer.echo("sv_query demo")
    typer.echo(f"  fixture: {result['fixture']}")
    typer.echo(f"  query:   {result['query']}")
    typer.echo(f"  drivers: {', '.join(result['drivers'])}")
    typer.echo("  next:")
    for item in result["next"]:
        typer.echo(f"    {item}")
