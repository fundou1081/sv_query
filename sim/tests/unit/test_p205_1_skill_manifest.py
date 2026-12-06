"""P205.1 — canonical agent skill, manifest and generated mirrors."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CANON = ROOT / "src/sv_query/_assets/agent_skill"
SKILL = CANON / "SKILL.md"
MANIFEST = CANON / "manifest.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_manifest_hashes_match_canonical_skill():
    data = json.loads(MANIFEST.read_text())
    assert data["name"] == "sv-query"
    assert data["schema_version"] == 1
    assert data["skill_sha256"] == _sha(SKILL)
    assert set(data["references_sha256"]) == {
        p.name for p in (CANON / "references").glob("*.md")
    }
    for name, digest in data["references_sha256"].items():
        assert digest == _sha(CANON / "references" / name)


def test_host_mirrors_are_byte_identical():
    canonical = SKILL.read_bytes()
    for rel in ("skills/sv-query/SKILL.md",
                ".agents/skills/query-protocol/SKILL.md",
                ".agents/skills/query-protocol/SKILL.en.md"):
        assert (ROOT / rel).read_bytes() == canonical, rel


def test_sync_check_is_current():
    proc = subprocess.run(
        [sys.executable, "tools/sync_agent_skill.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-500:]
