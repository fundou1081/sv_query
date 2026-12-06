#!/usr/bin/env python3
"""P204.5 — mypy coverage ratchet: configured scope may grow, never shrink."""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"
BASELINE = ROOT / "tools" / "mypy_coverage_baseline.json"


def configured_files(pyproject: Path = PYPROJECT) -> list[str]:
    with pyproject.open("rb") as fh:
        data = tomllib.load(fh)
    files = data.get("tool", {}).get("mypy", {}).get("files", [])
    return sorted(str(item) for item in files)


def load_baseline(path: Path = BASELINE) -> list[str]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text())
    return sorted(str(item) for item in data.get("files", []))


def missing_from_scope(baseline: list[str], configured: list[str]) -> list[str]:
    return sorted(set(baseline) - set(configured))


def unrecorded_growth(baseline: list[str], configured: list[str]) -> list[str]:
    return sorted(set(configured) - set(baseline))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    configured = configured_files()
    baseline = load_baseline()
    missing = missing_from_scope(baseline, configured)
    if args.init:
        BASELINE.write_text(json.dumps(
            {"version": 1, "files": configured}, indent=2) + "\n")
        print(f"initialized {BASELINE} ({len(configured)} files)")
        return 0
    if args.update_baseline:
        if missing:
            print("refusing to shrink mypy scope: " + ", ".join(missing),
                  file=sys.stderr)
            return 1
        BASELINE.write_text(json.dumps(
            {"version": 1, "files": configured}, indent=2) + "\n")
        print(f"updated {BASELINE} ({len(configured)} files)")
        return 0
    if missing:
        print("mypy scope shrank; restore: " + ", ".join(missing),
              file=sys.stderr)
        return 1
    added = unrecorded_growth(baseline, configured)
    if added:
        print("mypy scope grew without a baseline update: " + ", ".join(added),
              file=sys.stderr)
        print("Run: python3 tools/check_mypy_coverage.py --update-baseline",
              file=sys.stderr)
        return 1
    print(f"mypy coverage: PASS ({len(configured)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
