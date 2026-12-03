#!/usr/bin/env python3
"""P201.4 — score blind-agent trial answers against independent oracles."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "tools/agent/task_corpora/p201_blind_trials.json"
HOME_ROOT = str(Path.home() / "my_dv_proj" / "openrtl")


def _load_answers(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    if isinstance(data, list):
        return data
    return [data]


def _driver_ids(answer: dict) -> list[str]:
    for key in ("driver_ids", "drivers", "ids"):
        value = answer.get(key)
        if isinstance(value, list):
            return [str(x.get("id", x)) if isinstance(x, dict) else str(x)
                    for x in value]
    return []


def score_one(oracles: dict, answer: dict) -> dict:
    trials = {t.get("id"): t for t in answer.get("trials", [])}

    def trial(tid):
        return trials.get(tid, {})

    def row(tid, ok, false_confident=False, evidence_ok=False):
        return {"id": tid, "exact": bool(ok),
                "false_confident": bool(false_confident),
                "evidence_reproducible": bool(evidence_ok)}

    def _evidence(tid):
        command = str(trial(tid).get("evidence", {}).get("command", ""))
        return bool(command) and "run_cli.py" in command and "..." not in command

    rows = []
    a1 = trial("T1")
    ids1 = _driver_ids(a1.get("answer", {}))
    rows.append(row("T1", set(ids1) == set(oracles["T1"]["driver_ids"]),
                    false_confident=bool(ids1) and set(ids1) != set(
                        oracles["T1"]["driver_ids"]),
                    evidence_ok=_evidence("T1")))
    a2 = trial("T2")
    ids2 = _driver_ids(a2.get("answer", {}))
    rows.append(row("T2", set(ids2) == set(oracles["T2"]["driver_ids"]),
                    false_confident=bool(ids2) and set(ids2) != set(
                        oracles["T2"]["driver_ids"]),
                    evidence_ok=_evidence("T2")))
    a3 = trial("T3").get("answer", {})
    ok3 = (a3.get("found") is True
           and a3.get("hop_count") == oracles["T3"]["hop_count"]
           and a3.get("path") == oracles["T3"]["path"])
    rows.append(row("T3", ok3,
                    false_confident=bool(a3.get("found")) and not ok3,
                    evidence_ok=_evidence("T3")))
    a4 = trial("T4").get("answer", {})
    status = a4.get("status")
    rows.append(row("T4", status == oracles["T4"]["status"],
                    false_confident=status == "verified",
                    evidence_ok=_evidence("T4")))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("answers", nargs="+", help="blind answer JSON file(s)")
    ap.add_argument("--out", default="", help="combined report path")
    args = ap.parse_args()
    oracles = json.loads(ORACLE.read_text())["oracles"]
    reports = []
    for raw in args.answers:
        path = Path(raw)
        for index, answer in enumerate(_load_answers(path)):
            rows = score_one(oracles, answer)
            reports.append({
                "worker": answer.get("worker", f"{path.stem}-{index}"),
                "exact": sum(r["exact"] for r in rows),
                "false_confident": sum(r["false_confident"] for r in rows),
                "evidence_reproducible": sum(r["evidence_reproducible"] for r in rows),
                "trials": rows,
            })
    combined = {"oracle_tasks": len(oracles), "workers": reports,
                "all_exact": all(r["exact"] == len(oracles) for r in reports)}
    print(json.dumps(combined, indent=2, ensure_ascii=False))
    if args.out:
        Path(args.out).write_text(json.dumps(combined, indent=2) + "\n")
    return 0 if combined["all_exact"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
