"""Process ledger: hash chain, review triggers, reflection markers."""
from __future__ import annotations

import json

from tools.process_ledger import (
    append_event,
    artifact_marker_errors,
    compute_markers,
    load_events,
)


def _review(**over):
    event = {
        "kind": "review",
        "item": "P1",
        "slice": "slice",
        "review_class": "WIP",
        "round": 1,
        "verdict": "changes_required",
        "p0": 0,
        "p1": 0,
        "p2": 0,
        "predicate": "predicate",
        "new_axis": False,
        "process_version": "test",
        "artifact": "docs/validation/reviews/r.md",
    }
    event.update(over)
    return event


def _reflection(**over):
    event = {
        "kind": "reflection",
        "item": "P1",
        "predicate": "predicate",
        "trigger": "consecutive_p1",
        "decision": "fix_code",
        "summary": "reflect",
        "process_version": "test",
    }
    event.update(over)
    return event


def test_hash_chain_and_consecutive_p1_marker(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    append_event({"kind": "process_version", "version": "v1",
                  "tag": "process-v1", "summary": "seed"}, ledger, at="t1")
    append_event(_review(p1=0), ledger, at="t1")
    append_event(_review(round=2, p1=1), ledger, at="t2")
    append_event(_review(round=3, p1=1), ledger, at="t3")
    events, errors = load_events(ledger)
    assert not errors
    markers = compute_markers(events)
    assert len(markers["reflection_required"]) == 1
    assert markers["reflection_required"][0]["reason"] == "consecutive_p1"
    append_event(_reflection(), ledger, at="t4")
    events, errors = load_events(ledger)
    assert not errors
    assert compute_markers(events)["reflection_required"] == []


def test_new_axis_and_process_update_markers(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    append_event(_review(new_axis=True), ledger, at="t1")
    markers = compute_markers(load_events(ledger)[0])
    assert markers["reflection_required"][0]["reason"] == "new_axis"
    append_event(_reflection(decision="update_process"), ledger, at="t2")
    markers = compute_markers(load_events(ledger)[0])
    assert markers["reflection_required"] == []
    assert len(markers["process_update_required"]) == 1
    append_event({
        "kind": "process_update", "version": "v2",
        "baseline_tag": "process-v1", "rollback": "git restore ...",
        "expected_metric": "fewer review rounds", "summary": "update",
    }, ledger, at="t3")
    markers = compute_markers(load_events(ledger)[0])
    assert markers["process_update_required"] == []


def test_tampered_event_fails_hash_chain(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    append_event(_review(p1=1), ledger, at="t1")
    lines = ledger.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["p1"] = 0
    lines[0] = json.dumps(record, sort_keys=True, separators=(",", ":"))
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _, errors = load_events(ledger)
    assert any("event_hash mismatch" in error for error in errors)


def test_review_artifact_parity_requires_event():
    events = [{"kind": "review",
               "artifact": "docs/validation/reviews/a.md"}]
    errors = artifact_marker_errors(events, [
        "docs/validation/reviews/a.md",
        "docs/validation/reviews/b.md",
    ])
    assert errors == ["unrecorded review artifact: docs/validation/reviews/b.md"]
