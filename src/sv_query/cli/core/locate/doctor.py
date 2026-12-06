"""P205.3 — environment doctor."""
from __future__ import annotations

import hashlib
import json
import platform
import sys
import tempfile
from importlib import metadata, resources

import typer

from sv_query.session import PACKAGE_VERSION


def _check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": ok, "detail": detail}


def _payload() -> dict:
    checks = [
        _check("python", sys.version_info >= (3, 11),
               platform.python_version()),
        _check("sv_query", True, PACKAGE_VERSION),
    ]
    try:
        pyslang_version = metadata.version("pyslang")
        checks.append(_check("pyslang", True, pyslang_version))
    except metadata.PackageNotFoundError:
        checks.append(_check("pyslang", False, "not installed"))

    skill = resources.files("sv_query._assets.agent_skill") / "SKILL.md"
    manifest = json.loads(
        (resources.files("sv_query._assets.agent_skill") / "manifest.json")
        .read_text(encoding="utf-8"))
    sha = hashlib.sha256(skill.read_bytes()).hexdigest()
    checks.append(_check(
        "agent_skill", sha == manifest.get("skill_sha256"),
        f"sha256={sha[:12]} version={manifest.get('version')}"))

    demo = resources.files("sv_query._assets.demo") / "demo.sv"
    checks.append(_check("demo_fixture", demo.is_file(), "bundled demo.sv"))

    try:
        with tempfile.NamedTemporaryFile(prefix="svq-doctor-", delete=True) as fh:
            fh.write(b"ok")
            fh.flush()
        checks.append(_check("cache_dir", True, "temporary directory writable"))
    except OSError as exc:
        checks.append(_check("cache_dir", False, str(exc)))

    return {"ok": all(item["ok"] for item in checks), "command": "doctor",
            "result": {"version": PACKAGE_VERSION, "checks": checks}}


def doctor(
    json_output: bool = typer.Option(False, "--json", "-j", help="Emit a JSON envelope"),
) -> None:
    """Check the installed runtime, parser, skill assets and demo fixture."""
    data = _payload()
    if json_output:
        typer.echo(json.dumps(data, indent=2, sort_keys=True))
    else:
        typer.echo(f"sv_query doctor ({data['result']['version']})")
        for item in data["result"]["checks"]:
            typer.echo(f"  [{'ok' if item['ok'] else 'FAIL'}] {item['name']}: {item['detail']}")
    if not data["ok"]:
        raise typer.Exit(1)
