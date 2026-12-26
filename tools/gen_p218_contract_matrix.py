#!/usr/bin/env python3
"""P218 — contract traceability matrix checker.

Every positive/negative test reference must exist in a fresh pytest collection,
every oracle reference must resolve to a checked-in fixture, and every
unsupported surface row must carry a reason and a coverage owner.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs/dev/p218_contract_matrix.json"
ORACLE = ROOT / "tools/oracle/p218_bit_oracle.json"


def _collect() -> set[str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "sim/tests"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=900)
    ids = set()
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "::" in line and not line.startswith("="):
            ids.add(line[2:] if line.startswith("./") else line)
    if not ids:
        raise SystemExit(f"pytest collection produced no test ids\n"
                         f"{proc.stdout[-1000:]}\n{proc.stderr[-1000:]}")
    return ids


def _exists(ref: str, ids: set[str]) -> bool:
    return any(n == ref or n.startswith(ref + "[") for n in ids)


def check() -> list[str]:
    errors: list[str] = []
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    fixtures = {f["id"] for f in oracle["fixtures"]}
    ids = _collect()
    for row in matrix["rows"]:
        clause = row.get("clause", "")
        if not clause:
            errors.append("row missing clause")
        for key in ("positive", "negative"):
            ref = row.get(key, "")
            if not ref:
                errors.append(f"{clause}: empty {key}")
            elif not _exists(ref, ids):
                errors.append(f"{clause}: {key} not collected: {ref}")
        oracle_ref = row.get("oracle", "")
        path, _, fid = oracle_ref.partition("#")
        if not (ROOT / path).is_file():
            errors.append(f"{clause}: oracle file missing: {path}")
        elif fid not in fixtures:
            errors.append(f"{clause}: oracle fixture missing: {fid}")
        for unsupported in row.get("unsupported", []):
            if not unsupported.get("reason", "").strip():
                errors.append(f"{clause}: unsupported surface without reason")
            if not unsupported.get("coverage_owner", "").strip():
                errors.append(f"{clause}: unsupported surface without owner")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.parse_args(argv)
    errors = check()
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, "rows": len(
        json.loads(MATRIX.read_text(encoding="utf-8"))["rows"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
