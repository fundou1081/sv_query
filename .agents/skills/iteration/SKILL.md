---
name: svq-iteration
description: Project-local iteration and debug control for sv_query. Use for repeated fix-and-verify cycles, failed gates, repeated review P1s, new semantic axes, parameter sweeps, or when an attempt budget is near exhaustion. Requires per-iteration records and run scripts, preserves negative evidence, and stops on budget, no-progress, review, or dependency conditions. Does not authorize runs or bypass project gates.
---

# svq-iteration — project-local iteration debug protocol

This is the single-file project version of the iteration-debug protocol. It owns
**iteration discipline**; the task/profile still chooses the command, test,
verification criteria, and authorization boundary. Follow project launchers,
rules, and stricter stop conditions over this procedure.

Use it for more than one materially different implementation, compile, test,
query, or parameter-sweep attempt. For normal first attempts or the RTL query
facts themselves, use the task profile / [query-protocol](../query-protocol/SKILL.md).

## Project references

- [AGENTS.md](../../../AGENTS.md) — hard rules and entry;
- [PLAN.md](../../../PLAN.md) — current item and current-task block;
- [dev_loop.md](../../../docs/dev/dev_loop.md) — generic loop and `max_iterations`;
- [loop_profiles/](../../../docs/dev/loop_profiles/) — `issue_fix=3`,
  `new_feature=5`, `arch_update=8`;
- [REPAIR_PLAYBOOK.md](../../../docs/dev/REPAIR_PLAYBOOK.md) — semantic Rule Card,
  two-strike redesign, process reflection;
- [PROCESS_LEDGER.jsonl](../../../docs/dev/PROCESS_LEDGER.jsonl) — review/reflection/
  process-update markers.

## Tracking root and startup

Resolve the task tracking root before the first new run. In this repository the
default is:

```text
sim/iter_track/<task-name>/
```

Other projects may define another root; keep it outside the skill directory.
For a task, create before the first new attempt:

```text
summary.md
iter00_record.md
run_iter00.sh
```

Zero-pad iteration numbers (`iter00`, `iter01`). If a trustworthy baseline
already exists, cite and record it rather than spending resources to reproduce it.

Before submitting a run, state:

1. one primary hypothesis or decision;
2. the controlled change;
3. the observable pass/fail criteria.

Use the project-local launcher or command named by the task/profile. Do not
replace it with a generic command or silently switch shell/interpreter. For this
repository that usually means pytest, `run_cli.py`, or a named `tools/` gate;
follow the current task card.

## Required iteration record

Every `iterNN_record.md` contains exactly these five evidence roles:

```markdown
# Iteration NN

## Purpose

State one primary hypothesis or decision.

## Conditions

- Project/PRD:
- HEAD/build/C-model:
- Simulator and dependency versions:
- Testlist/case/seed:
- Source changes:
- Compile options:
- Run options:

## Check Method

- Evidence command or observation:
- Pass criteria:
- Failure criteria:

## Result

PASS / FAIL / CRASH / TIMEOUT / NOT RUN

Include the job/hash ID, log or waveform path, and the smallest decisive excerpt.

## Findings

Record confirmed and disproved hypotheses, side effects, and the evidence-based
next step or stopping reason.
```

The result vocabulary is exactly `PASS`, `FAIL`, `CRASH`, `TIMEOUT`, `NOT RUN`.

## Summary

Keep `summary.md` beside the records and update it after every attempt. Negative
evidence is evidence and must not be discarded:

```markdown
# Iteration Summary

| Iteration | Purpose | Controlled change | Result | Key evidence | Decision |
|---|---|---|---|---|---|
| 00 | Baseline | None | | | |
```

Use the summary to select the next hypothesis; do not design the next run only
from memory.

## Run script requirements

Each `run_iterNN.sh` must:

1. identify the task, iteration, and purpose;
2. source or verify the intended project environment;
3. print or record the live versions and controlled inputs;
4. run the exact project-local compile/test/query/simulation command;
5. extract the decisive post-run evidence or point to the status command;
6. fail clearly when a precondition is absent.

Choose the shell required by the project; do not silently translate between
shells. A placeholder where a project command belongs is better than inventing a
command that bypasses the task card. Generated logs and bulk simulation data
belong outside the skill directory.

## Iteration state before retrying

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

Authoritative sources: `PLAN.md` current item/current-task block, the task card,
the current profile, and the previous `iterNN_record.md` + `summary.md`. If no
iteration line exists, add `iteration: 0/<max_iterations>` to the task card or
current-task block. Do not use source-history comments such as `[iter_123]` as
the attempt counter; they are archaeology and are ratcheted by
[check_iter_markers.py](../../../tools/check_iter_markers.py).

## Decision table

| Situation | Required action |
|---|---|
| First attempt, no failure | Implement the smallest change; record it; do not escalate yet. |
| Same root cause, budget remaining, no new axis | Record failure evidence in the next record/script; fix that root cause; increment `iteration`. |
| Two attempts with no measurable progress | Stop; re-evaluate root cause or narrow scope; do not silently retry. |
| Same predicate gets P1 in two consecutive reviews | Two-strike rule: stop patching the helper; rewrite Semantic Rule Card/design; if producer/class is missing, block/split/rehome. |
| Review finds a new semantic axis | Stop code; update Rule Card and negative-space controls; design review; then rework. |
| Missing producer/class/metadata fact | Block/split/rehome to the dependency; do not fake it in query code. |
| `iteration == max_iterations` | Stop; re-evaluate root cause/architecture. If repeated/no-progress, write a Process Reflection Card and consider a process update. |
| Gate/tool bug | Fix or record the tool defect; never silently retry against a known-wrong baseline. |

### Stop conditions (all five)

Stop when any of these is true:

1. the defined completion evidence passes;
2. the next action needs user authority or expands the requested scope;
3. required artifacts, licenses, or external dependencies are unavailable;
4. the same blocking condition repeats without a new evidence-producing action;
5. the next run cannot distinguish between the remaining hypotheses.

Also stop when the owning project's stricter condition fires (`max_iterations`
exhausted, P0/P1 open, artifact parity/process-ledger marker open, two-strike
rule, or full-gate/release freeze violation). Do not retry an identical failing
command merely to create another iteration.

## Review and process records

Task iteration, review round, process iteration, and source-history markers are
different counters:

- task iteration: implementation/verification attempts within one task;
- review round: independent review events in `PROCESS_LEDGER.round`;
- process iteration: process version tag (`process-YYYY-MM-DD.N`);
- source-history marker: code comments for archaeology only, not RTL semantics.

After archiving an independent review artifact verbatim, record it:

```bash
./svq-ledger record-review \
  --item <ITEM> --slice <slice> --review-class <design|WIP|closure|process> \
  --round <n> --verdict <verdict> --p0 <n> --p1 <n> --p2 <n> \
  --predicate <semantic-predicate> \
  --artifact docs/validation/reviews/<artifact>.md \
  [--new-axis] [--no-progress]
```

`REFLECTION_REQUIRED` means consecutive P1 on the same predicate, a new axis,
or no progress. `PROCESS_UPDATE_REQUIRED` means reflection chose `update_process`
and no process update is recorded. If reflection/process change is chosen:

```bash
./svq-ledger record-reflection \
  --item <ITEM> --predicate <semantic-predicate> \
  --trigger <consecutive_p1|new_axis|no_progress|max_iterations> \
  --decision <fix_code|update_process|dependency|rehome> \
  --summary "<reason and the one process/artifact to change>" \
  [--baseline-tag <tag> --rollback "<command>" --expected-metric "<metric>"]
```

Then verify with:

```bash
./svq-ledger status
./svq-ledger check --base process-2026-12-15.3
```

Do not edit old ledger lines or alter a review artifact to remove a marker. WIP
review is advisory and is not a closure/full-gate review.

## Working method

1. Record an existing baseline or run `iter00`.
2. Read the evidence before editing.
3. Select the smallest change that distinguishes the leading hypothesis.
4. Write the next record and run script before submitting.
5. Run, collect evidence, complete the record, and update `summary.md`.
6. Stop, or choose the next hypothesis from accumulated evidence.
7. When the target passes, clean debug instrumentation and run final proof.

Prefer one primary hypothesis per iteration. When coupled changes cannot be
separated, record the coupling and do not claim which individual change caused
the result.

## Finish cleanly

Before final verification, disable, remove, or gate debug instrumentation added
by the investigation:

- investigation-only debug prints/logging (`print`, `logging`, HDL `$display`/
  `$write` in allowed fixtures);
- temporary per-cycle/per-sample dump loops or high-volume output;
- temporary test filters, skips, xfails, or altered evidence commands;
- temporary debug binaries/elaborations or generated data committed by mistake.

Rebuild the clean artifact or re-elaborate, record its identity, and run a final
smoke/target proof. Keep logs and generated data outside the skill directory.

## Hard rules and boundaries

1. Never retry more than the profile's `max_iterations` without a new decision.
2. Never hide a failed gate, weaken tests, refresh golden, or skip/xfail to
   "try again".
3. Never treat a new semantic axis as another similar repro.
4. Never use process reflection as a substitute for fixing a known P1 or running
   the eventual full gate.
5. Never make the same failed attempt twice with only a wording change.
6. At a snapshot boundary, `PLAN`/task card, failed command, root cause, decision,
   and (when relevant) ledger marker state must be readable by the next agent.
7. This procedure is not approval: it authorizes no run and outranks no project
   launcher, rule, or stop condition. When the project defines a stricter stop
   condition, the stricter one wins.

## Project lesson

The P215.4 nested packed-member WIP showed this exact pattern: successive WIP
review rounds found DRIVER successor, directly-driven nested member, reverse
parent source, parent/ancestor bit-select source, and packed-union overlap. Each
was a new semantic axis, not a new minimal repro. That is the trigger for Rule
Card redesign + design review, not for a sixth call-site condition. Use the
ledger markers to stop that loop earlier.
