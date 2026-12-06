#!/usr/bin/env python3
"""P204.7.5 — shrink-only line budget for known monolith files."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "tools" / "line_budget_baseline.json"

BUDGETED = (
    "src/sv_query/trace/core/graph_builder.py",
    "src/sv_query/trace/core/query/signal.py",
    "src/sv_query/trace/core/driver_extractor.py",
)


def counts() -> dict[str, int]:
    return {rel: len((ROOT / rel).read_text(encoding="utf-8").splitlines())
            for rel in BUDGETED}


def load(path: Path = BASELINE) -> dict[str, int]:
    if not path.is_file():
        return {}
    return {str(k): int(v) for k, v in json.loads(path.read_text()).get("files", {}).items()}


def growth(current: dict[str, int], baseline: dict[str, int]) -> list[tuple[str, int, int]]:
    return [(f, baseline.get(f, 0), n) for f, n in sorted(current.items())
            if n > baseline.get(f, 0)]


def write(current: dict[str, int]) -> None:
    BASELINE.write_text(json.dumps(
        {"version": 1, "files": dict(sorted(current.items()))},
        indent=2) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    current = counts()
    if args.init:
        write(current)
        print(f"initialized {BASELINE} {current}")
        return 0
    baseline = load()
    new = growth(current, baseline)
    if args.update_baseline:
        if new:
            for f, was, now in new:
                print(f"refusing line growth: {f} {was}->{now}", file=sys.stderr)
            return 1
        write(current)
        print(f"updated {BASELINE} {current}")
        return 0
    if new:
        for f, was, now in new:
            print(f"line budget exceeded: {f} {was}->{now}", file=sys.stderr)
        return 1
    print(f"line budget: PASS ({sum(current.values())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
