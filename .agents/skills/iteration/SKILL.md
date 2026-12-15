---
name: svq-iteration
description: Project-local iteration and retry control for sv_query. Use when a task fails a gate, a review P1 recurs, a semantic axis is newly discovered, an attempt budget may be exhausted, or a process reflection/update decision is needed. Enforces stop/replan/reflect instead of silent retries; do not use it to bypass reviews, gates, or branch protection.
---

# svq-iteration — iteration budget, failure record, and stop/reflect protocol

This is the **project-local iteration skill**. It is the agent-side companion to:

- [AGENTS.md](../../../AGENTS.md) — hard rules and entry;
- [PLAN.md](../../../PLAN.md) — current item and current-task block;
- [dev_loop.md](../../../docs/dev/dev_loop.md) — generic loop and `max_iterations`;
- [loop_profiles/](../../../docs/dev/loop_profiles/) — profile budgets
  (`issue_fix=3`, `new_feature=5`, `arch_update=8`);
- [REPAIR_PLAYBOOK.md](../../../docs/dev/REPAIR_PLAYBOOK.md) — semantic rule card,
  two-strike redesign, process reflection;
- [PROCESS_LEDGER.jsonl](../../../docs/dev/PROCESS_LEDGER.jsonl) — review /
  reflection / process-update markers.

## 0. When to load this skill

Load it when any of these is true:

- the current task has already failed a gate (test, static, review, or targeted check);
- the same root cause was not fixed on the last attempt;
- a review reports P1/MUST-FIX or a repeated semantic axis;
- you are about to say "try again" without changing the plan/evidence;
- an attempt count may reach the profile's `max_iterations`;
- you need to decide whether to **fix, redesign, block/rehome, or reflect on the process**.

Do **not** use it for:

- a normal first attempt with no failure yet;
- answering RTL/query facts (use the query-protocol skill);
- bypassing a failed gate or making a claim pass by wording;
- replacing process-ledger/reflection artifacts or independent review.

## 1. Stop state before retrying

Before any retry, read and write down:

```text
item / slice:
profile / max_iterations:
iteration: current/max       # task implementation attempts, not review rounds
last attempt changed:
failed gate (command/artifact):
root cause changed?          # yes / no / new semantic axis
next decision:               # fix / redesign / block / reflect
```

Find the authoritative state in:

- `PLAN.md` current item/current-task block and task card;
- current task doc (for P215 examples: `docs/dev/P215_*_RESIDUALS.md` when present);
- profile config: `docs/dev/loop_profiles/<profile>.md`.

If no iteration line exists in the task card/current-task block, add:

```text
iteration: 0/<max_iterations>
```

Do not use code comments such as `[iter_123]` as the attempt counter. Those are
historical archaeology and are ratcheted by [check_iter_markers.py](../../../tools/check_iter_markers.py).

## 2. Decision table

| Situation | Required action |
|---|---|
| First attempt, no failure | Implement the smallest change; no iteration escalation yet. |
| Same root cause, budget remaining, no new axis | Record failure evidence; fix that root cause; increment `iteration`. |
| Two attempts with no measurable progress | Stop; re-evaluate root cause or narrow scope; do not silently retry. |
| Same predicate gets P1 in two consecutive reviews | Apply the two-strike rule: stop patching the helper; rewrite Semantic Rule Card / design; if producer/class is missing, block/split/rehome. |
| Review finds a **new semantic axis** | Stop code; update Rule Card and negative-space controls; design review; then rework. |
| Missing producer/class/metadata fact | Block/split/rehome to the dependency; do not fake it in query code. |
| `iteration == max_iterations` | Stop; re-evaluate root cause/architecture. If repeated failure pattern or no progress, write Process Reflection Card and consider process update. |
| Gate/tool bug | Fix or record the tool defect; never retry against a known-wrong baseline silently. |

Review rounds are **not** task iterations:
- task iteration: implementation/verification attempts within one task;
- review round: independent review events recorded in `PROCESS_LEDGER` with
  `round`, trigger consecutive-P1/reflection markers;
- process iteration: process version tag (`process-YYYY-MM-DD.N`);
- source-history iteration markers: code comments for archaeology only.

## 3. Record the failure

For every failed attempt, record in the task card or current-task block:

```text
attempt N:
  changed: <what actually changed>
  failed: <gate/command + failing assertion>
  root cause: <unchanged | changed | new axis>
  next: <fix | redesign | block | reflect>
```

For an independent review, after archiving its verbatim artifact, record the event:

```bash
./svq-ledger record-review \
  --item <ITEM> --slice <slice> --review-class <design|WIP|closure|process> \
  --round <n> --verdict <verdict> --p0 <n> --p1 <n> --p2 <n> \
  --predicate <semantic-predicate> \
  --artifact docs/validation/reviews/<artifact>.md \
  [--new-axis] [--no-progress]
```

Do not edit old ledger lines or alter the review artifact to remove a marker.

## 4. Decide and record stop/reflect

Use the same shared definitions as [REPAIR_PLAYBOOK.md](../../../docs/dev/REPAIR_PLAYBOOK.md):

- `REFLECTION_REQUIRED` — consecutive P1 on the same predicate, new axis, or no progress;
- `PROCESS_UPDATE_REQUIRED` — reflection chose `update_process` but no process update recorded;
- two-strike rule — stop adding helper conditions; redesign or rehome.

If reflection/process change is chosen, record a reflection:

```bash
./svq-ledger record-reflection \
  --item <ITEM> --predicate <semantic-predicate> \
  --trigger <consecutive_p1|new_axis|no_progress|max_iterations> \
  --decision <fix_code|update_process|dependency|rehome> \
  --summary "<reason and the one process/artifact to change>" \
  [--baseline-tag <tag> --rollback "<command>" --expected-metric "<metric>"]
```

If process change is made, create a process baseline tag and record its update;
then verify:

```bash
./svq-ledger status
./svq-ledger check --base process-2026-12-15.3
```

Do not claim closure or mark a P0/P1 fixed from a WIP review; WIP review is
advisory and is not a closure/full-gate review.

## 5. Hard rules

1. Never retry more than the profile's `max_iterations` without a new decision.
2. Never hide a failed gate, weaken tests, refresh golden, or skip/xfail to
   "try again".
3. Never treat a new semantic axis as another similar repro; it is a Rule Card
   redesign trigger.
4. Never use process reflection as a substitute for fixing a known P1 or
   running the eventual full gate.
5. Never make the same failed attempt twice with only a wording change.
6. At the snapshot boundary: `PLAN`/task card, failed command, root cause,
   decision, and (when relevant) ledger marker state must be readable by the
   next agent.

## 6. Project lesson

The P215.4 nested packed-member WIP showed this exact failure pattern: multiple
WIP review rounds successively discovered DRIVER successor, directly-driven
nested member, reverse parent source, parent/ancestor bit-select source and
packed-union overlap. Each was a new semantic axis, not a new minimal repro.
That is the trigger for Rule Card redesign + design review, not for adding a
sixth call-site condition. Use the ledger markers to stop that loop earlier.
