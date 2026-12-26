# Cardinal RU Generator Control Loop — recorded example

> **Provenance**: user-provided example loop, saved locally on 2026-12-15.
> Original external path: `crv_manual/iter_track/ru-ini-generator-cardinal/loop/CONTROL_LOOP.md`.
> **Status**: reference/sample only; this is not an active loop and must not be run
> from this repository. The referenced `../CONTEXT.md`, `../summary.md`,
> `scripts/loop_tracker.py`, receipts and artifacts belong to the external
> project and are not included here.
> **Completeness/source note**: the full text was supplied in two parts. The
> first screenshot clipped a few characters at the right edge of the
> `Exit proof` column (for example `nonzero...`); the supplied copy says the
> recognizable parts were supplemented from context. This local copy preserves
> that reconstructed text.

# Cardinal RU Generator Control Loop

This is the active task's executable control contract. Read `../CONTEXT.md`, `../summary.md`, and `scripts/loop_tracker.py status` before continuing. JSON under `state/` is authoritative; the generated ledger is a view. Never edit either manually. V54 history is historical, not current task state.

## Stages

The historical December-03 behaviour-gate redefinition takes precedence over the earlier document-gate table and contradictory CLOSED labels. Keep all three deliverables, but gate downstream entry on behaviour where required.

| Stage | Deliverable/work | Exit proof |
|---|---|---|
| 1: source | Selected PRD/source, glossary, stable rule IDs, file/line/column anchors, positive/negative examples, reviewed scope | Checker rejection controls, independent registry counts, current Cardinal source review and hashed request |
| 2: executable contract | Rule-to-spec mapping, implementation checks, INI binding/encoding, source selection and reviewed overrides | Wiring/generator controls, then REAL C-model/decode exits, provenance, requested decoded axes |
| 3: RTL/coverage | Unchanged Gate-A INI; project Questa launcher; simulator and scheduler evidence | Passing named testcase, exact full bin, nonzero... PRD/HEAD/INI agreement, per-case store/report |

Stage 2 includes implementation/Gate A deliberately: putting all coding in stage 3 would make a real stage-2 gate impossible. Coordinate extraction with the RX glossary task without absorbing its whole backlog. Keep stage-specific plan IDs (`s1.*`, `s2.*`, `s3.*`) and iteration records outside skills.

## Normal Execution

Run from the workspace root. Do not initialize the existing live task again.

```bash
T=crv_manual/iter_track/ru-ini-generator-cardinal/loop/scripts/loop_tracker.py
python3 "$T" status
# Write the iteration record and reproducible run script FIRST.
python3 "$T" begin --coordinate '<exact-full-bin>' --hypothes '<stable-causal-key>' \
  --record crv_manual/iter_track/ru-ini-generator-cardinal/iterNN_record.md
# Execute only the current stage's runner, retain unique raw logs and outputs.
python3 "$T" record --coordinate '<exact-full-bin>' --hypothes '<stable-causal-key>' \
  --result hit --proof '<stage-receipt.json>'
python3 "$T" advance
# Repeat for stage 2. Stage 3 uses the real project regression launcher.
# Stage 3: begin -> run -> record hit; no stage 4 or automatic sign-off.
python3 "$T" next  # verified coordinate only; next work starts at stage 1
```

begin persists one pending attempt and rechecks upstream receipts. A restarted agent collects its outcome rather than launching it again blindly. record must match the pending coordinate/hypothesis/stage. hit at stages 1/2 proves only that stage; only stage 3 marks the coordinate verified. advance rechecks files and advances exactly one stage. --stage asserts state, never changes it. Transactions are locked and JSON writes atomic. A custom --state defaults to an isolated ledger, not the live ledger. For another PRD/HEAD or requalification of a previously verified coordinate, use a separately named campaign state under state/ with explicit --state; initialize only that new file. Do not rename an exact bin or reset the existing campaign to bypass its proof/counters.

On actual failure, record miss with the failure-log receipt, then update the iteration summary. A rejected success receipt leaves the attempt pending: repair the evidence without rerunning or record the failed outcome. Missing inputs/licenses are not an unrun design failure: preserve pending state, name the input/owner, and stop until a distinguishing action is available.

Failure And Recovery

One distinct failure is a new causal hypothesis on the active coordinate, keyed by stage and contract revision. Equivalent recipes, cosmetic renames and extra seeds are repeats; the agent must identify semantic equivalence. One active coordinate prevents unrelated successes diluting its failure debt.

Condition State Required recovery
Stage 3: third distinct miss ROLLBACK_TO_STAGE_2 Changed rule-ID-linked spec, correction controls; resume 2 and re-pass Gate A
Stage 3: fifth distinct miss ROLLBACK_TO_STAGE_1 Source/registry correction with anchors/counterexample; re-pass 1 then 2
Stage 2: third distinct miss ROLLBACK_TO_STAGE_1 Same source/registry recovery
Coordinate stagnation or five equivalent repeats L2_UPSTREAM_AUDIT Changed upstream artifact, or evidence proving upstream innocent
L2 budget exhausted, or upstream innocent L3_PARADIGM_HALT Stop and report diagnosis to user; no agent unlock

Spec recovery preserves the stage-3 three-miss debt. The fourth miss is allowed after a new Gate A; the fifth reaches stage 1. Only stage-3 verification or a proved stage-1 correction clears that debt. Stage-2 success cannot erase it. Source recovery invalidates all stages; spec recovery invalidates 2/3 only. Stage thresholds take priority over ordinary distinct-hypothesis L2; repeats still have their independent cap.

```bash
python3 "$T" resolve-rollback --proof '<rollback-receipt.json>'
# Resume at the TARGET, not the failed stage; re-deliver begin/record/advance.
python3 "$T" resolve-l2 --proof '<audit-receipt.json>' --audit-kind source
python3 "$T" resolve-l2 --proof '<innocent-audit.json>' --audit-kind source --innocent
```

Recovery requires an actual changed artifact, its recorded before SHA256 and causal correction; new SHA256 must differ. Plain text, unchanged documents or renamed cases are refused. L2 does not reset other coordinates. Source/registry audit correction restarts stage 1; spec/generator audit correction invalidates stage 2 onward. Audits never clear L3.

If an earlier failure already refutes a source/spec rule, do not run extra experiments merely to reach a threshold. Before recording that miss, put upstream_stage: 1 or 2 and implicated rule_ids in its failure receipt. Then python3 "$T" rollback --target <1-or-2> --proof '<same-miss-receipt.json>' requests an early upstream stop. Only the latest unchanged failed receipt is accepted; the receipt must identify that target. Recovery still needs a changed contract and ordered redelivery. Early spec recovery retains existing stage-3 debt and does not suppress the normal third-miss threshold.

Evidence Receipts

Receipts are evidence indexes, not signatures or a substitute for reading raw logs/source. Never invent successful check return codes. Machine validation enforces structure, hashes, ordering, existing decode checks and exact Gate-B fields. It cannot establish an arbitrary source predicate or independently interpret every project's scheduler/report format; raw evidence is authoritative.

Each JSON receipt contains kind (stage1, stage2, stage3, miss, rollback, audit), stage, current round from begin, exact coordinate, nonempty claim, and context with project (v55_160 / v55_40), existing bench and actual head. Recovery uses the current round and target stage. artifacts is an array of { "role": "...", "path": "...", "sha256": "..." }. Every file must exist, be nonempty and hash-match. Relative paths are relative to the receipt; prefer absolute paths. Include ONLY current-stage artifacts: pinning a mutable stage-2 spec in stage 1 would freeze it prematurely. Never overwrite logs covered by an accepted proof; use run-unique paths.

Stage Required roles, cumulative
Every outcome prd, attempt_log
1 source, registry, source_review, request
2 spec, generator, manifest, partial_ini, full_ini, validation, control, model
3 coverage_hit, simulation_log, scheduler_log, coverage_report, case_store, launcher
Recovery Stage-1 roles plus corrected spec / registry / source or audit artifact

Passing/recovery receipts have selected rule_ids. source_review is JSON with matching project, head, and anchors; each anchor has rule_id, hashed artifact role, one-based line / column, and reviewed predicate. Selected IDs must occur in registry rows with positive/negative examples, and in the stage-2 spec. This does not promote carried registry rows globally. request is JSON with exact coordinate and expected: this loop currently compares ru_encoded, supported MU/TB format, ltf, nss, rx_bw, and optional a_factor. Unknown axes/formats are refused pending a comparator. Never omit intended MCS/DRU/MRU/sequence/etc. axes to obtain a PASS.

checks is an array of { "name": "...", "argv": ["actual", "command"], "returncode": 0, "log_role": "hashed-log-role" }. Stage 1 requires checker-controls, source-review, registry; stage 2 adds spec-wiring, generator-controls, gate-a; stage 3 adds gate-b, scheduler, exact-bin. Recovery adds correction-controls. Rejection controls must precede trusting checks. Additional logs need their own hashed roles. miss needs no passing checks and retains actual exits/error signatures in its raw attempt log.

Stage-2 case_dir names the actual case with partial/full INIs and validation. Recorded model/decoder exits and input/control/model hashes must agree. Stage-3 coverage_hit.json records status, witness, full_bin, positive count, ini_sha256, project, head, simulator: "questa"; PASSED also requires warning_reviewed: true. Inspect raw passing testcase STATUS, scheduler completion, exact report and testcase association. Gate B preserves Gate A's INIs/model/decode/manifest/spec/generator. verify_case_flow.py --stage b checks stored evidence; it does NOT launch a project regression.

Recovery adds correction: { "role": "spec", "before_sha256": "...", "reason": "counterexample and resulting correction" }. Stage 1 uses registry / source. The before path/hash must come from an accepted proof or the latest failed attempt, not an arbitrary claimed hash.

Evidence And Stops

· A packet PASS without intended decoded axes/target hit is a miss.
· Do not repeat a run unless prior evidence changes its hypothesis or condition.
· Missing Cardinal calibration/census is an explicit missing input, not a permission to fall back silently to V54 data.
· A failed checker self-test blocks its corresponding gate.
· Preserve rule statuses: V54 verified evidence is carried in Cardinal until revalidated. Static citation integrity does not prove behavioral validity.
· Whole-task closure still requires current PRD-scoped census/calibration and 100% in-scope reachable bins with passing named generator witnesses, reviewed exclusions and visible unsupported targets. A coordinate PASS is not sign-off.
· Follow launcher/Perforce/ownership/submission rules. Never broaden scope, reset state, widen limits or stop others' workers. The user's December-03 freeze lift remains effective.

Failed Experience

Beginner Pitfalls

· Importing historical rollback state as current state, or using init to clear a halt; initialization now refuses an existing state.
· record --stage used to allow an unproved stage jump.

Blind Spots for Experts

· Generic document gates cannot observe an INI hitting coverage.
· Clearing debt at soft rollback makes fifth-miss hard rollback unreachable.
· Pinning future mutable artifacts in stage 1 overconstrains later recovery.

Non-Negotiables

· Gate A precedes Gate B; target coordinates and witnesses must agree.
· Never manually widen tracker thresholds or clear a stopped state.
· New upstream artifact, evidence receipt, then ordered redelivery.

Improvement Suggestions

· Add source-specific comparators before qualifying remaining cross axes.
· Extend scheduler/report adapters only against real project fixtures; synthetic loop tests do not qualify a simulator or coverage reader.
