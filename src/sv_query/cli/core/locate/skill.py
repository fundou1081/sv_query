"""P205.2 — inspect/install the packaged agent skill."""
from __future__ import annotations

import hashlib
import json
import os
from importlib import resources
from pathlib import Path

import typer

ASSET_PACKAGE = "sv_query._assets.agent_skill"
ASSET_FILES = ("SKILL.md", "manifest.json")
REFERENCE_DIR = "references"


def _asset_text(name: str) -> str:
    return (resources.files(ASSET_PACKAGE) / name).read_text(encoding="utf-8")


def _asset_bytes(name: str) -> bytes:
    return (resources.files(ASSET_PACKAGE) / name).read_bytes()


def _manifest() -> dict:
    return json.loads(_asset_text("manifest.json"))


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _emit(data: dict, json_output: bool) -> None:
    if not data.get("ok") and data.get("error_code"):
        from sv_query.cli._recovery import recovery_for
        data = {**data, **recovery_for(data["error_code"])}
    if json_output:
        typer.echo(json.dumps(data, indent=2, sort_keys=True))
        return
    if data.get("ok"):
        result = data.get("result", {})
        typer.echo(f"skill: {data['command']}")
        for key in ("version", "status", "target", "skill_sha256"):
            if key in result:
                typer.echo(f"  {key}: {result[key]}")
        if result.get("files"):
            typer.echo("  files: " + ", ".join(result["files"]))
    else:
        typer.echo(f"skill: error: {data.get('error')}", err=True)


def _install(target: Path, force: bool) -> dict:
    target = target.expanduser()
    if target.exists() and any(target.iterdir()) and not force:
        return {"ok": False, "command": "skill install",
                "error": f"target is not empty: {target} (use --force)",
                "error_code": "E_SKILL_TARGET_EXISTS"}
    target.mkdir(parents=True, exist_ok=True)
    refs = resources.files(ASSET_PACKAGE) / REFERENCE_DIR
    ref_target = target / REFERENCE_DIR
    ref_target.mkdir(parents=True, exist_ok=True)
    written = []
    for name in ("SKILL.md", "manifest.json"):
        body = _asset_bytes(name)
        (target / name).write_bytes(body)
        written.append(name)
    for name in sorted(os.listdir(refs)):
        if not name.endswith(".md"):
            continue
        source = refs / name
        if not source.is_file():
            continue
        (ref_target / name).write_bytes(source.read_bytes())
        written.append(f"{REFERENCE_DIR}/{name}")
    return {"ok": True, "command": "skill install",
            "result": {"target": str(target), "version": _manifest()["version"],
                       "files": sorted(written)}}


def _check(target: Path) -> dict:
    target = target.expanduser()
    skill = target / "SKILL.md"
    manifest = target / "manifest.json"
    if not skill.is_file() or not manifest.is_file():
        return {"ok": False, "command": "skill check",
                "error": f"no installed skill at {target}",
                "error_code": "E_SKILL_NOT_FOUND"}
    expected = _manifest()
    actual_manifest = json.loads(manifest.read_text(encoding="utf-8"))
    actual_sha = _sha(skill.read_bytes())
    reasons = []
    if actual_sha != expected["skill_sha256"]:
        reasons.append("SKILL.md")
    if actual_manifest.get("version") != expected["version"]:
        reasons.append("manifest.version")
    for name, digest in expected.get("references_sha256", {}).items():
        path = target / REFERENCE_DIR / name
        if not path.is_file() or _sha(path.read_bytes()) != digest:
            reasons.append(f"references/{name}")
    return {"ok": True, "command": "skill check",
            "result": {"target": str(target), "status": "current" if not reasons else "stale",
                       "version": actual_manifest.get("version"),
                       "installed_version": expected["version"],
                       "skill_sha256": actual_sha,
                       "expected_skill_sha256": expected["skill_sha256"],
                       "stale_reasons": reasons}}


def skill(
    print_skill: bool = typer.Option(False, "--print", help="Print the packaged SKILL.md"),
    install: Path | None = typer.Option(None, "--install", help="Install skill assets into DIR"),
    check: Path | None = typer.Option(None, "--check", help="Check an installed skill DIR"),
    force: bool = typer.Option(False, "--force", help="Overwrite a non-empty install target"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Emit a JSON envelope"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="[JSON] indent"),
) -> None:
    """Inspect, install, or verify the packaged agent skill (read-only unless --install)."""
    actions = [bool(print_skill), install is not None, check is not None]
    if sum(actions) != 1:
        from sv_query.cli._recovery import emit_usage_error
        emit_usage_error("choose exactly one of --print, --install, --check",
                         json_output=json_output, command="skill")
    if print_skill:
        if json_output:
            _emit({"ok": True, "command": "skill print",
                   "result": {"skill": _asset_text("SKILL.md"),
                              "manifest": _manifest()}}, True)
        else:
            typer.echo(_asset_text("SKILL.md"), nl=False)
        return
    if install is not None:
        data = _install(install, force)
        _emit(data, json_output)
        if not data.get("ok"):
            raise SystemExit(1)
        return
    data = _check(check)
    if json_output and pretty:
        typer.echo(json.dumps(data, indent=2, sort_keys=True))
    else:
        _emit(data, json_output)
    if not data.get("ok") or data.get("result", {}).get("status") != "current":
        raise SystemExit(1)
