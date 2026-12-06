#!/usr/bin/env python3
"""P205.1 — sync the canonical agent skill to host mirrors and manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANON = ROOT / "src" / "sv_query" / "_assets" / "agent_skill"
SKILL = CANON / "SKILL.md"
MANIFEST = CANON / "manifest.json"
MIRRORS = (
    ROOT / "skills" / "sv-query",
    ROOT / ".agents" / "skills" / "query-protocol",
)
# `.en.md` is kept as a host-friendly alias of the same canonical skill.
ALIASES = (ROOT / ".agents" / "skills" / "query-protocol" / "SKILL.en.md",)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _expected() -> tuple[dict[Path, bytes], dict]:
    skill = SKILL.read_bytes()
    refs = {p.name: p.read_bytes() for p in sorted((CANON / "references").glob("*.md"))}
    files: dict[Path, bytes] = {}
    for mirror in MIRRORS:
        files[mirror / "SKILL.md"] = skill
        for name, body in refs.items():
            files[mirror / "references" / name] = body
    for alias in ALIASES:
        files[alias] = skill

    sys.path.insert(0, str(ROOT / "src"))
    try:
        from sv_query.session import PACKAGE_VERSION
    finally:
        sys.path.pop(0)
    manifest = {
        "schema_version": 1,
        "name": "sv-query",
        "version": PACKAGE_VERSION,
        "min_cli_version": PACKAGE_VERSION,
        "capabilities_schema_version": "1",
        "skill_sha256": hashlib.sha256(skill).hexdigest(),
        "references_sha256": {
            name: hashlib.sha256(body).hexdigest() for name, body in refs.items()
        },
    }
    return files, manifest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files, manifest = _expected()
    stale = []
    for path, body in files.items():
        if not path.exists() or path.read_bytes() != body:
            stale.append(path.relative_to(ROOT))
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    if not MANIFEST.exists() or MANIFEST.read_text() != manifest_text:
        stale.append(MANIFEST.relative_to(ROOT))

    if args.check:
        if stale:
            for path in stale:
                print(f"stale agent skill artifact: {path}", file=sys.stderr)
            print("Run: python3 tools/sync_agent_skill.py", file=sys.stderr)
            return 1
        print(f"agent skill: PASS ({len(files)} mirrors, {len(manifest['references_sha256'])} refs)")
        return 0

    for path, body in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    MANIFEST.write_text(manifest_text)
    print(f"agent skill: wrote {len(files)} mirrors + manifest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
