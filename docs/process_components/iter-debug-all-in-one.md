# iter-debug — All-In-One (local reference)

> Saved locally on 2026-12-15 from the user-provided reference.
> This is the **source template for future replication**, not the installed
> project-specific `svq-iteration` skill. The YAML frontmatter inside the marker
> was normalized to valid YAML (separate `name`/`description` lines and `---`
> delimiters) so the install command produces a usable skill; the protocol body
> is preserved.

<!-- ONE FILE. Nothing else is required, and nothing else should be looked for. An agent that can see only this Markdown file has the complete skill: the install step below produces a single self-contained SKILL.md with the protocol, both templates, the stop conditions, and the cleanup checklist inline. -->

## What this file is

This is the entire iteration-debug skill **plus** its install instructions, in a single document. There is no companion file, no `references/` directory, no script to fetch. Do not search the machine for an original copy, and do not compare against one.

## Install (once)

1. Create the directory: `mkdir -p <skills-root>/iter-debug`
2. Copy the region between the two all-caps marker comment lines below into `<skills-root>/iter-debug/SKILL.md`. From a saved copy of this file, the anchored patterns make this exact:

```bash
sed -n '/^<!--BEGIN-ITER-DEBUG-->$/,/^<!--END-ITER-DEBUG-->$/p' \
  iter-debug-all-in-one.md | sed '1d;$d' > <skills-root>/iter-debug/SKILL.md
```

Reading inline instead? Copy by hand from the line after <!--BEGIN-ITER-DEBUG--> through the line before <!--END-ITER-DEBUG-->, excluding both marker lines. The content is plain Markdown carrying its own code fences; copy them exactly as written.

Nothing else is needed. The resulting SKILL.md is one self-contained file. <skills-root> is .codex/skills/ for Codex, .claude/skills/ for Claude, or the target agent's documented skill root. If an inherited umask leaves the file unreadable by teammates, chmod 640 it.

<!--BEGIN-ITER-DEBUG-->
---
name: iter-debug
description: Structure repeated DV debug, fix-and-verify cycles, parameter sweeps, and regression iterations with reproducible run scripts, evidence records, comparison summaries, and explicit stopping conditions.
---

# Iteration Debug Protocol

Use this skill when a DV task expects more than one materially different compile, simulation, debug, or parameter-sweep attempt. The owning project workflow still selects the simulator, command, verification criteria, and authorization boundary; this skill owns only iteration discipline.

## Start the Loop

1. Resolve the project tracking root. One project uses crv_manual/iter_track/<task-name>/; another project may define a different root.
2. Create summary.md, iter00_record.md, and run_iter00.sh before the first new run. If a trustworthy baseline already exists, record and cite it rather than spending resources to reproduce it without need.
3. State one primary hypothesis, the controlled change, and the observable pass/fail criteria before submitting the run.
4. Use the project-local launcher. Do not replace its command policy with a generic simulator command.

## Required Record

Every iteration record contains exactly these five evidence roles:

· Purpose — the hypothesis or decision the iteration tests.
· Conditions — versions, PRD, testlist, seed, source changes, and exact compile/run options.
· Check Method — commands, log patterns, signals, or metrics and their pass criteria.
· Result — PASS, FAIL, CRASH, TIMEOUT, or NOT RUN, with evidence.
· Findings — what was confirmed or disproved and why the next action follows.

Update the cross-iteration summary after every attempt. Negative results are evidence and must not be discarded.

## Iteration Record Template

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

Include the job ID, log or waveform path, and the smallest decisive excerpt.

## Findings

Record confirmed and disproved hypotheses, side effects, and the evidence-based next step or stopping reason.
```

## Summary Template

Keep summary.md beside the records and update it after every iteration:

```markdown
# Iteration Summary

| Iteration | Purpose | Controlled change | Result | Key evidence | Decision |
|---|---|---|---|---|---|
| 00 | Baseline | None | | | |
```

Use it to select the next hypothesis; do not design the next run only from memory. Zero-pad iteration numbers (iter00, iter01).

## Run Script Requirements

Each run_iterNN.sh must:

1. identify the task, iteration, and purpose;
2. source or verify the intended project environment;
3. print or record the live versions and controlled inputs;
4. run the exact project-local compile/simulation command;
5. extract the decisive post-run evidence or point to the status command;
6. fail clearly when a precondition is absent.

Choose the shell required by the project. Do not silently translate a csh launcher into bash or vice versa.

## Control Loop

Repeat only when the prior result changes the next hypothesis, condition, or check. Stop when:

· the defined completion evidence passes;
· the next action needs user authority or expands the requested scope;
· required artifacts, licenses, or external dependencies are unavailable;
· the same blocking condition repeats without a new evidence-producing action;
· the next run cannot distinguish between the remaining hypotheses.

Do not retry an identical failing command merely to create another iteration. Follow the owning orchestration's stricter stop condition when it has one.

## Working Method

1. Record an existing baseline or run iter00.
2. Inspect evidence before editing.
3. Select the smallest change that distinguishes the leading hypothesis.
4. Write the record and script before submitting.
5. Run, collect evidence, complete the record, and update the summary.
6. Stop or choose the next hypothesis from the accumulated evidence.
7. When the target passes, clean debug instrumentation and run final proof.

Prefer one primary hypothesis per iteration. When coupled changes cannot be separated, record the coupling and avoid claiming which individual change was causal.

## Finish Cleanly

Before final verification, disable, remove, or project-appropriately gate debug prints and high-volume dumps added by the investigation:

· Remove or gate investigation-only C/C++ printf, fprintf, or stream output according to project ownership rules.
· Remove or gate investigation-only HDL $display and $write statements.
· Remove or gate per-cycle and per-sample dump loops that materially slow the simulation.
· Rebuild the clean binary or elaborated image.
· Record the clean artifact identity and run a final smoke or target proof.

Keep logs and generated simulation data outside the skill directory.

## Why the Table Matters

A long mismatch investigation may disprove many force, value, or configuration hypotheses before the cause is isolated. The reusable lesson is never the case-specific fix: the comparison table preserves negative evidence and prevents already-tested hypotheses from being repeated.

<!--END-ITER-DEBUG-->

---

## Self-check after install

A dry run proves the contract is operative. Do not spend a simulator run on this.

1. SKILL.md exists as a single file; its frontmatter has only name and description, and name matches the directory (iter-debug).
2. The record template has exactly five headings: Purpose, Conditions, Check Method, Result, Findings.
3. The result vocabulary has exactly five values: PASS, FAIL, CRASH, TIMEOUT, NOT RUN.
4. All five stop conditions are present, and the file forbids substituting a generic simulator command for the project launcher.
5. Run-script requirement 6 is present: an absent precondition fails clearly.
6. Dry run, no simulator: make a throwaway tracking directory (outside the skill tree, e.g. under /tmp), point a run_iter00.sh at a deliberately missing input, and confirm it exits non-zero naming that input and starts no run. A silent success or a stack trace means it was not rebuilt correctly. A placeholder where the project command belongs is correct here — inventing a real simulator command would violate requirement 4.
7. Record that dry run as NOT RUN in an iteration record, with a Findings line naming the missing input. The protocol applies to its own installation.

## Boundaries

This skill is a procedure, not an approval. It grants no scope, authorises no runs, and outranks no project launcher, rule, or stop condition. When the owning orchestration defines a stricter stop condition, the stricter one wins.

It is deliberately one file: a single-file skill cannot develop a dangling internal link or drift out of sync with a companion reference.
