#!/usr/bin/env python3
"""P204.4 — ratchet against new test path hacks / private graph access."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "sim" / "tests"
BASELINE = ROOT / "tools" / "test_hygiene_baseline.json"

PATTERNS = {
    "sys_path": re.compile(r"\bsys\.path\.(?:insert|append)\s*\("),
    "edge_data": re.compile(r"\._edge_data\b"),
}


def scan(root: Path = TESTS) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        row = {name: len(regex.findall(text)) for name, regex in PATTERNS.items()}
        if any(row.values()):
            try:
                key = str(path.relative_to(ROOT))
            except ValueError:
                key = str(path.relative_to(root))
            counts[key] = row
    return counts


def load_baseline(path: Path = BASELINE) -> dict[str, dict[str, int]]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text())
    return {str(k): {n: int(v) for n, v in row.items()}
            for k, row in data.get("files", {}).items()}


def growth(current: dict[str, dict[str, int]],
           baseline: dict[str, dict[str, int]]) -> list[tuple[str, str, int, int]]:
    rows = []
    for file, counts in sorted(current.items()):
        for name, count in sorted(counts.items()):
            was = baseline.get(file, {}).get(name, 0)
            if count > was:
                rows.append((file, name, was, count))
    return rows


def totals(counts: dict[str, dict[str, int]]) -> dict[str, int]:
    out = {name: 0 for name in PATTERNS}
    for row in counts.values():
        for name, count in row.items():
            out[name] += count
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    current = scan()
    if args.init:
        BASELINE.write_text(json.dumps(
            {"version": 1, "files": dict(sorted(current.items())),
             "totals": totals(current)}, indent=2, ensure_ascii=False) + "\n")
        print(f"initialized {BASELINE} {totals(current)}")
        return 0

    baseline = load_baseline()
    new = growth(current, baseline)
    if args.update_baseline:
        if new:
            for file, name, was, now in new:
                print(f"refusing baseline growth: {file} {name} {was}->{now}",
                      file=sys.stderr)
            return 1
        BASELINE.write_text(json.dumps(
            {"version": 1, "files": dict(sorted(current.items())),
             "totals": totals(current)}, indent=2, ensure_ascii=False) + "\n")
        print(f"updated {BASELINE} {totals(current)}")
        return 0

    if new:
        for file, name, was, now in new:
            print(f"new test hygiene debt: {file} {name} {was}->{now}",
                  file=sys.stderr)
        print("Use conftest/package imports and public graph APIs for new tests.",
              file=sys.stderr)
        return 1
    print(f"test hygiene: PASS {totals(current)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
