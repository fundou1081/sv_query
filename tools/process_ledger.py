#!/usr/bin/env python3
"""Append-only, hash-chained process review/reflection ledger.

The ledger is the mechanical memory of the process loop:

* every review round can be recorded with its P0/P1/P2 counts and predicate;
* a repeated P1 on the same predicate, a new semantic axis, or an explicitly
  recorded no-progress round leaves a REFLECTION_REQUIRED marker;
* a reflection that chooses process change leaves a PROCESS_UPDATE_REQUIRED
  marker until a process update is recorded;
* events are linked by hashes, so editing or removing earlier events is
  detected by `check`. Git tags/commits are the immutable version anchors for
  rollback and comparison.

Use `record-review`, `record-reflection`, `record-process-update` and
`record-process-version` to append events. `check` validates the chain and fails
while a marker is open; it is part of the canonical gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs/dev/PROCESS_LEDGER.jsonl"
ZERO_HASH = "0" * 64
PROCESS_VERSION_RE = re.compile(r"Process version\*\*: `([^`]+)`")

REVIEW_CLASSES = {"design", "WIP", "closure", "process"}
DECISIONS = {"fix_code", "update_process", "dependency", "rehome"}
EVENT_FIELDS = {
    "process_version": (
        {"version", "tag", "summary"}, {"commit"}),
    "review": (
        {"item", "slice", "review_class", "round", "verdict", "p0", "p1",
         "p2", "predicate", "new_axis", "process_version", "artifact"},
        {"no_progress", "notes"}),
    "reflection": (
        {"item", "predicate", "trigger", "decision", "summary",
         "process_version"},
        {"baseline_tag", "rollback", "expected_metric"}),
    "process_update": (
        {"version", "baseline_tag", "rollback", "expected_metric", "summary"},
        {"tag", "item", "predicate"}),
}


class LedgerError(ValueError):
    """The event or ledger is structurally invalid."""


def current_process_version() -> str:
    playbook = ROOT / "docs/dev/REPAIR_PLAYBOOK.md"
    if not playbook.is_file():
        return ""
    match = PROCESS_VERSION_RE.search(playbook.read_text(encoding="utf-8"))
    return match.group(1) if match else ""


def _nonempty(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_common(event: dict, kind: str) -> None:
    required, optional = EVENT_FIELDS[kind]
    keys = set(event) - {"kind"}
    missing = required - keys
    extra = keys - required - optional
    if missing:
        raise LedgerError(f"{kind}: missing fields {sorted(missing)}")
    if extra:
        raise LedgerError(f"{kind}: unknown fields {sorted(extra)}")
    for key in required:
        if key in {"p0", "p1", "p2", "round", "new_axis", "no_progress"}:
            continue
        if not isinstance(event[key], str) or not event[key].strip():
            raise LedgerError(f"{kind}.{key} must be a non-empty string")


def validate_event(event: dict) -> None:
    kind = event.get("kind")
    if kind not in EVENT_FIELDS:
        raise LedgerError(f"unknown kind: {kind!r}")
    _validate_common(event, kind)
    if kind == "process_version":
        return
    if kind == "review":
        if event["review_class"] not in REVIEW_CLASSES:
            raise LedgerError(f"invalid review_class: {event['review_class']!r}")
        for key in ("p0", "p1", "p2"):
            if not isinstance(event[key], int) or event[key] < 0:
                raise LedgerError(f"review.{key} must be a non-negative integer")
        if not isinstance(event["round"], int) or event["round"] < 1:
            raise LedgerError("review.round must be a positive integer")
        for key in ("new_axis", "no_progress"):
            if key in event and not isinstance(event[key], bool):
                raise LedgerError(f"review.{key} must be boolean")
        if not event["verdict"].strip() or not event["predicate"].strip():
            raise LedgerError("review verdict/predicate must be non-empty")
    elif kind == "reflection":
        if event["decision"] not in DECISIONS:
            raise LedgerError(f"invalid reflection decision: {event['decision']!r}")
    elif kind == "process_update":
        for key in ("version", "baseline_tag", "rollback", "expected_metric"):
            if not _nonempty(event[key]):
                raise LedgerError(f"process_update.{key} must be non-empty")


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _event_hash(record: dict) -> str:
    body = {key: value for key, value in record.items() if key != "event_hash"}
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()


def load_events(path: Path = LEDGER) -> tuple[list[dict], list[str]]:
    """Read and verify the hash chain; return (events, errors)."""
    if not path.is_file():
        return [], [f"ledger not found: {path}"]
    events: list[dict] = []
    errors: list[str] = []
    previous_hash = ZERO_HASH
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"line {lineno}: invalid JSON: {exc}")
            continue
        if record.get("seq") != len(events) + 1:
            errors.append(f"line {lineno}: seq must be {len(events) + 1}")
        if record.get("prev_hash") != previous_hash:
            errors.append(f"line {lineno}: prev_hash mismatch")
        if record.get("event_hash") != _event_hash(record):
            errors.append(f"line {lineno}: event_hash mismatch")
        try:
            event = {key: value for key, value in record.items()
                     if key not in {"seq", "at", "prev_hash", "event_hash"}}
            validate_event(event)
        except LedgerError as exc:
            errors.append(f"line {lineno}: {exc}")
        events.append(record)
        previous_hash = record.get("event_hash", "")
    return events, errors


def append_event(payload: dict, path: Path = LEDGER,
                 *, at: str | None = None) -> dict:
    """Append one event after validating the existing chain."""
    if path.is_file():
        _, errors = load_events(path)
        if errors:
            raise LedgerError("refusing to append: " + "; ".join(errors[:5]))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    validate_event(payload)
    existing, _ = load_events(path) if path.is_file() else ([], [])
    record = dict(payload)
    record["seq"] = len(existing) + 1
    record["at"] = at or datetime.now(UTC).replace(
        microsecond=0).isoformat().replace("+00:00", "Z")
    record["prev_hash"] = existing[-1]["event_hash"] if existing else ZERO_HASH
    record["event_hash"] = _event_hash(record)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(_canonical(record) + "\n")
    return record


def _git(args: list[str], root: Path) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True,
                            text=True, check=False)
    if result.returncode:
        raise LedgerError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def changed_review_artifacts(base_ref: str, root: Path = ROOT) -> list[str]:
    """Review artifacts added/modified since a baseline (working tree included)."""
    tracked = _git(["diff", "--name-only", "--diff-filter=AMR", base_ref, "--",
                    "docs/validation/reviews"], root)
    untracked = _git(["ls-files", "--others", "--exclude-standard", "--",
                      "docs/validation/reviews"], root)
    paths = {line.strip() for line in (tracked + untracked).splitlines()
             if line.strip().endswith(".md")}
    paths.discard("docs/validation/reviews/README.md")
    return sorted(paths)


def artifact_marker_errors(events: list[dict], artifacts: list[str]) -> list[str]:
    """Every changed review artifact needs a matching ledger review event."""
    recorded = {
        event.get("artifact") for event in events
        if event.get("kind") == "review" and event.get("artifact")
    }
    return [f"unrecorded review artifact: {path}"
            for path in artifacts if path not in recorded]


def compute_markers(events: list[dict]) -> dict:
    """Return the markers still open after replaying ledger events."""
    reflection_required: dict[tuple[str, str], dict] = {}
    process_update_required: list[dict] = []
    last_p1: dict[tuple[str, str], int] = {}
    for event in events:
        kind = event.get("kind")
        if kind == "review":
            key = (event["item"], event["predicate"])
            previous = last_p1.get(key, 0)
            reason = ""
            if event.get("new_axis"):
                reason = "new_axis"
            elif event.get("no_progress"):
                reason = "no_progress"
            elif previous > 0 and event["p1"] > 0:
                reason = "consecutive_p1"
            if reason:
                reflection_required[key] = {
                    "marker": "REFLECTION_REQUIRED",
                    "item": event["item"],
                    "predicate": event["predicate"],
                    "reason": reason,
                    "seq": event.get("seq"),
                }
            last_p1[key] = event["p1"]
        elif kind == "reflection":
            key = (event["item"], event["predicate"])
            reflection_required.pop(key, None)
            if event["decision"] == "update_process":
                process_update_required.append({
                    "marker": "PROCESS_UPDATE_REQUIRED",
                    "item": event["item"],
                    "predicate": event["predicate"],
                    "seq": event.get("seq"),
                })
        elif kind == "process_update":
            item = event.get("item")
            predicate = event.get("predicate")
            if item and predicate:
                process_update_required = [
                    marker for marker in process_update_required
                    if (marker["item"], marker["predicate"]) != (item, predicate)
                ]
            else:
                process_update_required = []
    return {
        "reflection_required": list(reflection_required.values()),
        "process_update_required": process_update_required,
    }


def _print_markers(markers: dict) -> None:
    for marker in markers["reflection_required"]:
        print(f"{marker['marker']} {marker['item']} {marker['predicate']} "
              f"({marker['reason']}, seq {marker['seq']})")
    for marker in markers["process_update_required"]:
        print(f"{marker['marker']} {marker['item']} {marker['predicate']} "
              f"(seq {marker['seq']})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def review_args(cmd):
        cmd.add_argument("--item", required=True)
        cmd.add_argument("--slice", required=True)
        cmd.add_argument("--review-class", required=True, choices=sorted(REVIEW_CLASSES))
        cmd.add_argument("--round", type=int, required=True)
        cmd.add_argument("--verdict", required=True)
        cmd.add_argument("--p0", type=int, required=True)
        cmd.add_argument("--p1", type=int, required=True)
        cmd.add_argument("--p2", type=int, required=True)
        cmd.add_argument("--predicate", required=True)
        cmd.add_argument("--artifact", required=True)
        cmd.add_argument("--process-version", default=current_process_version())
        cmd.add_argument("--new-axis", action="store_true")
        cmd.add_argument("--no-progress", action="store_true")

    review = sub.add_parser("record-review")
    review_args(review)

    reflection = sub.add_parser("record-reflection")
    reflection.add_argument("--item", required=True)
    reflection.add_argument("--predicate", required=True)
    reflection.add_argument("--trigger", required=True)
    reflection.add_argument("--decision", required=True, choices=sorted(DECISIONS))
    reflection.add_argument("--summary", required=True)
    reflection.add_argument("--baseline-tag", default="")
    reflection.add_argument("--rollback", default="")
    reflection.add_argument("--expected-metric", default="")
    reflection.add_argument("--process-version", default=current_process_version())

    update = sub.add_parser("record-process-update")
    update.add_argument("--version", required=True)
    update.add_argument("--baseline-tag", required=True)
    update.add_argument("--rollback", required=True)
    update.add_argument("--expected-metric", required=True)
    update.add_argument("--summary", required=True)
    update.add_argument("--tag", default="")
    update.add_argument("--item", default="")
    update.add_argument("--predicate", default="")

    version = sub.add_parser("record-process-version")
    version.add_argument("--version", required=True)
    version.add_argument("--tag", required=True)
    version.add_argument("--summary", required=True)
    version.add_argument("--commit", default="")

    check = sub.add_parser("check")
    check.add_argument("--path", type=Path, default=LEDGER)
    check.add_argument("--json", action="store_true")
    check.add_argument("--allow-open", action="store_true")
    check.add_argument("--base", default=None,
                       help="require a review event for every review artifact changed since this ref")

    status = sub.add_parser("status")
    status.add_argument("--path", type=Path, default=LEDGER)
    status.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "check" or args.command == "status":
        events, errors = load_events(args.path)
        markers = compute_markers(events)
        if getattr(args, "base", None):
            try:
                artifacts = changed_review_artifacts(args.base)
            except LedgerError as exc:
                errors.append(str(exc))
            else:
                errors.extend(artifact_marker_errors(events, artifacts))
        if args.json:
            print(json.dumps({"events": len(events), "errors": errors,
                              "markers": markers}, indent=2, ensure_ascii=False))
        else:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            _print_markers(markers)
            print(f"ledger: {len(events)} events, {len(errors)} errors, "
                  f"{len(markers['reflection_required'])} reflection marker(s), "
                  f"{len(markers['process_update_required'])} process-update marker(s)")
        if errors:
            return 1
        if args.command == "check" and not args.allow_open and (
                markers["reflection_required"] or markers["process_update_required"]):
            return 1
        return 0

    payload: dict = {"kind": args.command.removeprefix("record-")}
    if args.command == "record-review":
        payload.update({
            "kind": "review", "item": args.item, "slice": args.slice,
            "review_class": args.review_class, "round": args.round,
            "verdict": args.verdict, "p0": args.p0, "p1": args.p1,
            "p2": args.p2, "predicate": args.predicate,
            "new_axis": args.new_axis, "process_version": args.process_version,
        })
        payload["artifact"] = args.artifact
        if args.no_progress:
            payload["no_progress"] = True
    elif args.command == "record-reflection":
        payload = {
            "kind": "reflection", "item": args.item,
            "predicate": args.predicate, "trigger": args.trigger,
            "decision": args.decision, "summary": args.summary,
            "process_version": args.process_version,
        }
        for key in ("baseline_tag", "rollback", "expected_metric"):
            value = getattr(args, key)
            if value:
                payload[key] = value
    elif args.command == "record-process-update":
        payload = {
            "kind": "process_update", "version": args.version,
            "baseline_tag": args.baseline_tag, "rollback": args.rollback,
            "expected_metric": args.expected_metric, "summary": args.summary,
        }
        for key in ("tag", "item", "predicate"):
            value = getattr(args, key)
            if value:
                payload[key] = value
    else:
        payload = {
            "kind": "process_version", "version": args.version,
            "tag": args.tag, "summary": args.summary,
        }
        if args.commit:
            payload["commit"] = args.commit
    record = append_event(payload)
    print(f"recorded seq {record['seq']} kind {record['kind']} "
          f"hash {record['event_hash']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
