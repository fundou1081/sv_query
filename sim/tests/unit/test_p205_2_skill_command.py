"""P205.2 — packaged skill CLI: print/install/check."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CANON = ROOT / "src/sv_query/_assets/agent_skill/SKILL.md"


def _run(*args: str) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, "run_cli.py", "skill", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout


def test_print_matches_canonical_skill():
    rc, out = _run("--print")
    assert rc == 0
    assert out == CANON.read_text(encoding="utf-8")


def test_install_then_check_current_and_stale(tmp_path):
    target = tmp_path / "sv-query-skill"
    rc, out = _run("--install", str(target), "--json")
    assert rc == 0
    data = json.loads(out)
    assert data["ok"] and (target / "SKILL.md").is_file()
    assert (target / "references" / "commands.md").is_file()
    rc, out = _run("--check", str(target), "--json")
    assert rc == 0 and json.loads(out)["result"]["status"] == "current"
    (target / "SKILL.md").write_text("tampered\n", encoding="utf-8")
    rc, out = _run("--check", str(target), "--json")
    assert rc == 1 and json.loads(out)["result"]["status"] == "stale"


def test_install_refuses_nonempty_target_without_force(tmp_path):
    target = tmp_path / "occupied"
    target.mkdir()
    (target / "keep.txt").write_text("x", encoding="utf-8")
    rc, out = _run("--install", str(target), "--json")
    assert rc == 1
    assert json.loads(out)["error_code"] == "E_SKILL_TARGET_EXISTS"
    assert (target / "keep.txt").read_text() == "x"


def test_manifest_matches_installed_hash(tmp_path):
    target = tmp_path / "installed"
    _run("--install", str(target))
    manifest = json.loads((target / "manifest.json").read_text())
    sha = hashlib.sha256((target / "SKILL.md").read_bytes()).hexdigest()
    assert manifest["skill_sha256"] == sha
