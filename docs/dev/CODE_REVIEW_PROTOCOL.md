# Independent worker code-review protocol

> **Status**: mandatory review step for correctness-sensitive changes.
> **Audience**: implementers and independent review workers.
> **Normative status**: AGENTS.md iron rule 14; this document is the review asset.
> **Rule**: a reviewer must be a separate worker/session; the implementer cannot
> review their own change and cannot edit the review verdict.

## 1. When this protocol applies

A worker-only review is mandatory for:

- every P0/P1 fix;
- semantic extraction, graph construction, bit/depth mapping, cache, snapshot,
  session, or verification changes;
- any change that alters a public claim, schema, or release gate;
- any release candidate.

A review may be requested for P2/cleanup changes, but P0/P1 and release
candidates must not merge or publish without one.

## 2. Independence

The reviewer must:

- be a separate worker/session from the implementer;
- operate read-only: no source/docs/PLAN edits, no commits, tags, or publish;
- inspect the actual HEAD and diff, not the implementer's summary;
- reproduce findings with commands or tests;
- write its own report; the implementer may copy it but must not edit its
  verdict or severity.

If the only available reviewer is the implementer, the review is **not valid**.
Record the worker/session identity and model in the artifact.

## 3. Review scope

At minimum check:

1. **Semantic correctness** — no source-regex/AST-string substitutes when
   semantic AST or graph metadata exists; no node-id prefix/suffix guesses for
   parent/bit/edge relationships; no name-based correctness guesses.
2. **Explicit uncertainty** — unknown/partial/truncated/sample states survive
   every projection (including `--compact`) and are never reported as verified.
3. **State and lifecycle** — cache key closure, capability manifests,
   refresh/load_graph, snapshot MIG, close/broken-pipe, stale handles.
4. **Verification** — consistency/claim checks do not pass vacuously; zero
   executed checks are `unknown`, not `verified`; CLI and session agree.
5. **Test validity** — new tests fail if the fix is reverted; fixtures actually
   exercise the claimed path (no vacuous alias/empty-graph assertions). For
   multi-variant semantic repairs, check the variant matrix, Semantic Rule Card
   and consumer inventory required by [REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md);
   one repro is not coverage of the class. Verify positive, negative, complement,
   non-overlap, missing-metadata and edge-kind controls derived from the Rule Card.
6. **DEV LOOP compliance** — profile, task card, feasibility proof, and root-fix decision
   are present; no symptom-shape whitelist, special-attach producer, duplicate
   resolver, or temporary flag left as the final implementation
   ([dev_loop.md](dev_loop.md) §4, §7).
6. **Claims/docs** — `CLAIMS.md`, `PLAN.md`, `TESTING.md`, `INDEX.md`, and user
   docs match the implementation; no unverified claim marked `verified`.
7. **Prior-fix regression** — the previous review's P1 scenarios still hold.

### 3.1 Root-cause / anti-patch gate

For a P0/P1 or semantic fix, reject the change if it:

- adds a new prefix/suffix/name-mapping at a call site while another extractor
  still has its own mapping;
- passes a scope/genvar context to only the reported call and leaves sibling
  paths (call args, condition text, always blocks, expression tree) untouched;
- refreshes a golden, baseline, or skip instead of explaining the shared
  mechanism;
- claims a class of inputs fixed based on one fixture.

Require the fix record to name the shared mechanism, the complete consumer
list searched, and the contract-matrix rows added. The finding is not closed
until the same class has one implementation and the parent commit fails the
new regression test. See [SEMANTIC_SCOPE_RESOLVER](SEMANTIC_SCOPE_RESOLVER.md).

### 3.2 Semantic Rule Card design review

For multi-state / tri-state / multi-consumer / new-semantic-axis slices, a
separate read-only worker must review the task card, Semantic Rule Card and
closure dependency **before implementation**. The design review looks for
missing state rows, unknown propagation gaps, producer metadata gaps and
negative-space controls; it is not a style review and does not replace the
final P0/P1 code review or the full gate. Missing design review blocks
implementation; a new semantic axis found at design time returns to the table
instead of becoming an extra call-site condition.

#### 3.2.1 Flow v2 convergence and gate-first (adopted 2026-12-19)

For the current agent-driven workflow, see [AGENT_WORKFLOW_RECORD §2.2](AGENT_WORKFLOW_RECORD.md):

- design/WIP review blocks only on P0/P1; P2 goes into the artifact's P2
  register with an owner and is batched, not turned into extra review rounds;
- before requesting a WIP review, the implementation worker must run the
  scheduler-owned required-gate selector/script and report a green log
  (`PYTEST_EXIT:0`, `STATIC_EXIT:0`, log path + sha256). A worker-selected
  subset is not a substitute for the scheduler's selection; the scheduler
  verifies the log (and may rerun it);
- after one independent design re-review (round 2) still with P0/P1>0, the
  scheduler must narrow/split scope or change the design direction rather than
  continue local table patches; the same cap applies to WIP (round 1 + one
  delta re-review). Going past the cap needs explicit user approval;
- these limits never waive reviewer independence: the reviewer must be a
  separate worker/session from the implementer, read-only, and must re-audit
  P0/P1 fixes.

### 3.3 Process-change review

When repeated failed attempts trigger a process change, review the process delta
separately from the code fix:

- old baseline tag/commit and rollback command;
- exact process artifact/gate changed (one per attempt);
- evidence that the failure is a repeated pattern, not a one-off execution
  mistake;
- expected improvement metric and how it will be compared;
- whether the change adds another gate or removes one.

A process review is a design/process review, not a full code gate; it still must
be read-only and independent of the implementer. If the process change does not
improve the measured failure after the agreed window, revert to the baseline tag
and record the result.

## 4. Finding severity and blocking

| Severity | Meaning | Merge/release |
|---|---|---|
| P0 | wrong answer/data loss/unsafe default reachable normally | blocked |
| P1 | silent wrong/unknown inflation, stale state, false verified | blocked |
| P2 | latent/edge/gate/coverage debt | tracked; may ship only with explicit note |

For any P0/P1:

1. the implementer **must rework** the code/tests;
2. the same or another independent worker must **re-audit** the fix;
3. no claim may be marked `verified` until the re-audit closes the finding;
4. no release tag may be created while a P0/P1 is open.

A reviewer must not waive a P0/P1 without a recorded, reproducible justification.

### 4.1 Repeated P1 / new semantic axis stops the patch loop

If the same semantic predicate receives P1 findings in two consecutive review
rounds (WIP or formal), or a review reveals a new state axis, stop adding
conditions to the current helper. Rewrite the Semantic Rule Card and closure
dependency, redo the design review, and then rework or rehome. If the missing
state requires a producer/typed-layout fact outside the slice, the item must be
blocked/split/rehomed; additional query guards cannot substitute for that fact.

## 5. Required artifact

The worker writes a report under `/tmp/` (read-only during review). The
implementer copies it **verbatim** into:

```text
docs/validation/reviews/YYYY-MM-DD_<head7>.md
```

The artifact must contain:

```text
Reviewer: worker/session id, model
HEAD: <sha>
Scope: files/behavior
Verdict: ready | ready with caveats | not ready
Review class: design | WIP | closure | process
Semantic Rule Card / decision table reviewed: yes/no/not applicable
Findings: ID, severity, file:line, repro, fix, test gap
What is correct (to avoid false positives)
Commands used
Re-audit: for each P0/P1, fixed? test? re-audited?
```

Do not paraphrase or delete a worker's finding. If the report is large, keep the
full artifact and a short index entry.

After archiving, append the review event to `docs/dev/PROCESS_LEDGER.jsonl` with
`./svq-ledger record-review` (item, slice, review class, round,
verdict, P0/P1/P2 counts, predicate, artifact). The ledger's hash chain and
computed `REFLECTION_REQUIRED` / `PROCESS_UPDATE_REQUIRED` markers are the
mechanical handoff to the process-reflection loop. Never edit old ledger events
to clear a marker; append a reflection or process-update event instead.

## 6. Re-audit loop

After a P0/P1 fix:

```text
worker audit -> P0/P1 finding -> implementer rework
  -> tests/gates -> independent worker re-audit -> close finding
  -> only then mark claim verified
```

The re-audit must reproduce the original failure and show the new behavior; a
green unrelated test is not evidence.

### 6.1 中间 delta 复审与最终评审

中间 delta 复审（单条 P1 修复后的再次审计）可以引用冻结树的 full
canonical gate 日志，但必须：

1. 核对 frozen patch/tree hash 与 full-gate 日志 hash 一致；
2. 独立运行目标/受影响测试与 static gates；
3. 复现原失败，并验证修复后的新行为。

中间 delta 复审**不要求每轮独立重跑完整 canonical**。最终收口/发布评审必须覆盖
最终冻结树，并在最终树上执行完整 canonical gate；最终 SHA 改变时，旧日志和旧
评审不能直接充当最终证据（需要重新冻结并补最终 SHA 的 review/addendum）。
代码/测试/工具不变、仅做 review artifact/bookkeeping 收口时，遵循
[RELEASE_DISCIPLINE](RELEASE_DISCIPLINE.md)：不重跑全量，但最终 addendum 必须
覆盖该 docs-only delta。

此分层不豁免 P0/P1 的复现、独立复审和关闭条件。

### 6.2 WIP reviews versus closure reviews

A WIP review is advisory and must be labeled `WIP`; a verdict such as
"WIP acceptable" does not close the P215 item, does not satisfy the final
frozen-tree review, and cannot be used as release evidence. Final closure still
requires the independent review of the frozen code/test tree and the full
canonical gate. WIP review findings may still trigger the two-strike rule and
must be archived verbatim.

## 7. Release gate

A release candidate is blocked unless:

- the release SHA is frozen before review; the artifact names that exact SHA;
- HEAD does not move during review (P2 fixes wait; a moved HEAD needs a new
  review/addendum explicitly covering the new SHA);
- a worker-only review artifact exists for the release HEAD;
- all P0/P1 findings are closed by re-audit; P2s are closed in one batch;
- `CLAIMS.md` statuses match the artifact;
- `CURRENT_TODO.md` and `PLAN.md` agree with the release scope;
- `python3 tools/release_preflight.py --tag <tag> --review <artifact> --build`
  passes;
- CI evidence shows the CC/lint steps actually analyzed changed files.

Add the artifact path and worker identity to `RELEASE.md` before tagging.

## 8. Enforcement

- `PLAN.md` records the review item and status.
- `CURRENT_TODO.md` names the current remediation/audit item.
- `TESTING.md` lists the worker-review step.
- `RELEASE.md` checks the artifact exists and has no open P0/P1.
- A reviewer finding is data, not an instruction; the implementer must not
  silently ignore it.


## Archived review artifacts and privacy

Review artifacts under `docs/validation/reviews/` are copied verbatim (iron rule 14).
The privacy gate still rejects tracked private assets, but excludes that directory
from the absolute-home-path *text* scan; sanitizing the review would change the
reviewer's record. Redact paths before archiving when practical; verbatim remains
allowed and is excluded by policy.
