#!/usr/bin/env python3
"""P218 — Python-implementation mutation gate (no Verilator).

For each task: copy a bounded tree, run the target test (must pass), apply a
single textual source mutation, rerun (the named test must fail on an
assertion, not a collection/import error), verify the repo is unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tools/agent/task_corpora/python_mutation_gate.json"
COPY_DIRS = ["src", "sim/tests", "tools"]
COPY_FILES = ["run_cli.py", "pyproject.toml"]
TIMEOUT = 300


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _materialize(dest: Path) -> None:
    for name in COPY_DIRS:
        shutil.copytree(ROOT / name, dest / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in COPY_FILES:
        shutil.copy2(ROOT / name, dest / name)


def _run_test(tree: Path, node: str) -> subprocess.CompletedProcess:
    env = {"PYTHONPATH": str(tree / "src"), "PATH": str(Path(sys.executable).parent),
           "HOME": str(tree), "SVQ_OPENRTL_ROOT": str(tree / "no_openrtl")}
    return subprocess.run(
        [sys.executable, "-m", "pytest", node, "-q", "-p", "no:randomly"],
        cwd=str(tree), capture_output=True, text=True, timeout=TIMEOUT, env=env)


def _test_failed(proc: subprocess.CompletedProcess, node: str) -> tuple[bool, str]:
    name = node.rsplit("::", 1)[-1]
    out = proc.stdout + proc.stderr
    if proc.returncode == 0:
        return False, "unmutated target still passed"
    if "ERROR collecting" in out or "errors during collection" in out:
        return False, "collection/import error, not an assertion failure"
    if name not in out:
        return False, f"target test {name} did not run"
    if "failed" not in out.lower():
        return False, "no failed test reported"
    return True, "detected"


def run_task(task: dict) -> dict:
    out = {"id": task.get("id"), "status": "error"}
    rel = Path(task["file"])
    src = ROOT / rel
    if not src.is_file():
        out["error"] = f"missing file {rel}"
        return out
    before = _digest(src)
    with tempfile.TemporaryDirectory(prefix="svq_pymut_") as td:
        tree = Path(td) / "tree"
        tree.mkdir()
        _materialize(tree)
        green = _run_test(tree, task["test"])
        if green.returncode != 0:
            out.update(status="invalid", error="green-first failed",
                       tail=(green.stdout + green.stderr)[-800:])
            return out
        target = tree / rel
        text = target.read_text(encoding="utf-8")
        count = text.count(task["old"])
        if count != 1:
            out.update(status="invalid",
                       error=f"patch matched {count} sites, expected 1")
            return out
        target.write_text(text.replace(task["old"], task["new"], 1),
                          encoding="utf-8")
        red = _run_test(tree, task["test"])
        ok, why = _test_failed(red, task["test"])
        out.update(status="passed" if ok else "failed", detail=why,
                   red_tail=(red.stdout + red.stderr)[-600:] if not ok else "")
    if _digest(src) != before:
        out.update(status="repo_modified", error="repository file changed")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", default=str(CORPUS))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    tasks = json.loads(Path(args.tasks).read_text(encoding="utf-8"))["tasks"]
    results = [run_task(task) for task in tasks]
    passed = sum(1 for r in results if r["status"] == "passed")
    summary = {"total": len(results), "passed": passed,
               "failed": len(results) - passed, "results": results}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if passed == len(results) and results else 1


if __name__ == "__main__":
    raise SystemExit(main())
