#!/usr/bin/env python3
"""P207.1 — mechanical pre-tag release preflight.

Blocks a tag unless the release candidate is frozen, reviewed at the same SHA,
version-consistent, docs/plan-clean, tag-absent, and optionally wheel-clean.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET_RE = re.compile(r"\b[0-9a-f]{7,40}\b", re.IGNORECASE)


def _run(args: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def head_sha() -> str:
    return _run(["git", "rev-parse", "HEAD"]).stdout.strip()


def is_clean() -> bool:
    return not _run(["git", "status", "--porcelain"]).stdout.strip()


def tag_exists(tag: str) -> bool:
    return _run(["git", "tag", "--list", tag]).stdout.strip() == tag


def review_target(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:30]:
        lower = line.lower()
        if "target" in lower or "head:" in lower or lower.startswith("head"):
            match = TARGET_RE.search(line)
            if match:
                return match.group(0).lower()
    return None


BOOKKEEPING_AFTER_REVIEW = (
    "docs/INDEX.md", "RELEASE.md", "CHANGELOG.md", "TESTING.md",
    "CURRENT_TODO.md", "README.md",
)


def artifact_only_after_review(files: list[str]) -> bool:
    return all(
        f.startswith("docs/validation/reviews/") or f in BOOKKEEPING_AFTER_REVIEW
        for f in files
    )


def review_target_ok(target: str | None, head: str) -> tuple[bool, str]:
    """Exact head, or an artifact-only commit after the reviewed code SHA."""
    if not target or not head:
        return False, "missing target/head"
    if head.startswith(target):
        return True, "target == HEAD"
    diff = _run(["git", "diff", "--name-only", target, head])
    files = [line for line in diff.stdout.splitlines() if line.strip()]
    if diff.returncode == 0 and files and artifact_only_after_review(files):
        return True, "review target is code SHA; HEAD adds only review/bookkeeping docs"
    return False, f"review={target} head={head[:12]}"


def review_verdict(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:80]:
        if "verdict" in line.lower():
            return "FAIL" if "fail" in line.lower() else "PASS"
    return None


def check_versions(tag: str) -> tuple[str | None, str]:
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import check_release_version
        version, _ = check_release_version.check_versions(ROOT, tag)
        return version, ""
    except (OSError, ValueError, KeyError) as exc:
        return None, str(exc)
    finally:
        sys.path.pop(0)


def build_check() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="svq-preflight-") as tmp:
        proc = _run([sys.executable, "-m", "build", "--outdir", tmp])
        if proc.returncode != 0:
            return False, (proc.stderr or proc.stdout)[-500:]
        files = list(Path(tmp).glob("*"))
        proc = _run([sys.executable, "-m", "twine", "check", *map(str, files)])
        if proc.returncode != 0:
            return False, (proc.stderr or proc.stdout)[-500:]
    return True, "build + twine PASSED"


def preflight(tag: str, review: Path, *, build: bool = False) -> list[dict]:
    checks: list[dict] = []
    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    head = head_sha()
    add("clean_tree", is_clean(), head or "git rev-parse failed")
    if not tag_exists(tag):
        add("tag_absent", True, tag)
        version, err = check_versions(tag)
        add("version", version is not None,
            f"{version or 'unknown'}" + (f": {err}" if err else ""))
        readme = (ROOT / "README.md").read_text(encoding="utf-8", errors="replace")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8", errors="replace")
        add("readme_version", version is not None and version in readme,
            f"README mentions {version}")
        add("changelog_version", version is not None and version in changelog,
            f"CHANGELOG mentions {version}")
    else:
        add("tag_absent", False, f"tag already exists: {tag}")

    target = review_target(review)
    add("review_exists", review.is_file(), str(review))
    target_ok, target_detail = review_target_ok(target, head)
    add("review_target", target_ok, target_detail)
    verdict = review_verdict(review)
    add("review_verdict", verdict == "PASS", f"verdict={verdict or 'missing'}")

    for name, args in (
        ("docs", [sys.executable, "tools/check_docs.py", "--strict"]),
        ("plan", [sys.executable, "tools/check_plan.py"]),
    ):
        proc = _run(args)
        add(name, proc.returncode == 0, (proc.stdout or proc.stderr)[-300:])

    if build:
        ok, detail = build_check()
        add("wheel", ok, detail)

    return checks


def main() -> int:
    ap = argparse.ArgumentParser(description="pre-tag release preflight")
    ap.add_argument("--tag", required=True, help="vX.Y.Z")
    ap.add_argument("--review", required=True, type=Path,
                    help="committed independent review artifact")
    ap.add_argument("--build", action="store_true", help="build wheel/sdist and twine-check")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    checks = preflight(args.tag, args.review, build=args.build)
    ok = all(item["ok"] for item in checks)
    if args.json:
        print(json.dumps({"ok": ok, "tag": args.tag, "checks": checks},
                         indent=2, ensure_ascii=False))
    else:
        for item in checks:
            print(f"[{'ok' if item['ok'] else 'FAIL'}] {item['name']}: {item['detail']}")
        print(f"release preflight: {'PASS' if ok else 'FAIL'} ({args.tag})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
