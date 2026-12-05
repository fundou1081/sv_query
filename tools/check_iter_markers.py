#!/usr/bin/env python3
"""P204.3 — ratchet against new iteration-archaeology markers in src/ comments.

Existing markers are baselined; the baseline may shrink but not grow. Marker
tokens are counted independently of file location so moving an existing comment
during a refactor does not create a false failure.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BASELINE = ROOT / "tools" / "iter_markers_baseline.json"

MARKER_RE = re.compile(
    r"\[(?:iter_[0-9A-Za-z_.-]+|P(?:[0-9]{2,}(?:\.[0-9]+)*|[0-9]+\.[0-9]+)"
    r"|Phase\s+[0-9][^\]]*|FIX(?:\s+[0-9]{4}-[0-9]{2}-[0-9]{2})?"
    r"|REFACTOR(?:\s+[0-9]{4}-[0-9]{2}-[0-9]{2})?)\]"
)


def scan(root: Path = SRC) -> Counter[str]:
    counts: Counter[str] = Counter()
    for path in sorted(root.rglob("*.py")):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            counts.update(MARKER_RE.findall(line))
    return counts


def load_baseline(path: Path = BASELINE) -> dict[str, int]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text())
    return {str(k): int(v) for k, v in data.get("markers", {}).items()}


def growth(current: Counter[str], baseline: dict[str, int]) -> list[tuple[str, int, int]]:
    return [(marker, baseline.get(marker, 0), count)
            for marker, count in sorted(current.items())
            if count > baseline.get(marker, 0)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    current = scan()
    if args.init:
        BASELINE.write_text(json.dumps(
            {"version": 1, "markers": dict(sorted(current.items()))},
            indent=2, ensure_ascii=False) + "\n")
        print(f"initialized {BASELINE} ({sum(current.values())} markers)")
        return 0

    baseline = load_baseline()
    new = growth(current, baseline)
    if args.update_baseline:
        if new:
            for marker, was, now in new:
                print(f"refusing baseline growth: {marker} {was}->{now}",
                      file=sys.stderr)
            return 1
        BASELINE.write_text(json.dumps(
            {"version": 1, "markers": dict(sorted(current.items()))},
            indent=2, ensure_ascii=False) + "\n")
        print(f"updated {BASELINE} ({sum(current.values())} markers)")
        return 0

    if new:
        for marker, was, now in new:
            print(f"new iteration marker: {marker} ({was}->{now})", file=sys.stderr)
        print("Use a current-behavior comment; keep history in git/PLAN.", file=sys.stderr)
        return 1
    print(f"iteration markers: PASS ({sum(current.values())} baselined)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
