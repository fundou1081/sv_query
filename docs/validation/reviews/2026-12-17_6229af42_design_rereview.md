# P215.3.2f — independent design re-review (round 2)

- Reviewer: independent read-only DevEco worker (fresh session), model `DeepSeek-V4.1-Flash-1017`
- Target HEAD: `6229af42` (clean detached worktree; `git status` empty)
- Review class: **design re-review r2** (pre-implementation); profile `arch_update`
- Scope: revised `docs/dev/P215_3_2F_CUTOVER_DELETION.md` (774 lines), delta `e531246e..6229af42`, prior r1 report, PLAN r33 bookkeeping, and the current cutover/bit-expansion/compiler/binder/typed-marker code.
- Semantic Rule Card reviewed: **yes** (§2.1–§2.5 now complete: state axes, decision table, producer preconditions, unknown propagation, negative controls).
- Full canonical: not run (design gate only; deferred to P215.6).

## Verdict

**ready with caveats** — all five r1 P1 findings are closed by design; no open **P0/P1**. Seven **P2** refinements remain and must be tracked/recorded during implementation and closure. Implementation may start.

## Prior P1 status

| r1 finding | Status at r2 | Evidence |
|---|---|---|
| P1-1 element-only refusal in compiler | **closed by design** | §2.2 lines 211–218 moves the refusal into `_compile_edge` before literal/repeat dispatch; §4.1/§4.2 P4; F-PLAN-REFUSED; N-6. Predicate (`select[0]=="element"` or `array_element`) is correct: explicit element-range `md[1][3:0]` (`select=('range',3,0)`, `array_element=False`) is **not** refused; whole element `arr2[1]`/`md2[1]` are. |
| P1-2 Option A / mandatory cache | **closed** | §1 lines 143–148, Q1 lines 746–749, §6 lines 586–598: A decided, B is a PLAN re-scope, 5.20/77 mandatory by construction. |
| P1-3 conditional rows/fixtures/dedupe | **closed by design** | State axes + rows 11–12; I8; P6; F-ALWAYS-COND/F-CASE-MULTIBRANCH; branch-aware dedupe required at §2.2 lines 235–237 and §3.1 line 372. |
| P1-4 expansion-level skip/dedupe | **closed by design** | §2.2 lines 239–249 defines `_add_driver` typed-marker dedupe and/or all-identities-typed group skip; F-MIXED-GROUP expected counts; I2. |
| P1-5 3.2g re-scope | **closed** | §3.4 lines 434–442 (G1/G2), C5, R3/B5, §9: remainder ownership assigned; no “legacy body dead” claim. |
| P2-1..P2-5 | **incorporated** | Query consumers §3.1/§6/P7/C10; snapshot marker + stale rule §6; stage name `typed_applicability`; GPGPU smoke F-GPGPU-SMOKE; rule-card sections §2.2/§2.5. |

## Findings

### P0
None.

### P1
None open. (The r1 P1-1 hazard would still be P0 if the compiler refusal were not implemented; the card now makes it a mandatory precondition, so it is a design-complete requirement, not an open finding.)

### P2 (tracked, non-blocking)

**P2-1 — Branch dedupe identity omits `condition_chain`.**
- `P215_3_2F_CUTOVER_DELETION.md:229-231` defines identity as src+dst+assign_type+condition+source_location; `graph/typed_parent.py:13-32` likewise omits `condition_chain`.
- Nested branches that share the same leaf `condition` and `source_location` but differ only in `condition_chain` can still collapse. Current corpora are safe (probe: 133/133 conditional plan edges have a non-null source_location and chain length 1), so this is latent.
- Action: include a canonical `condition_chain` (or branch id) in the typed dedupe identity, or explicitly scope I8 to “different condition or location”. Add a nested-chain fixture.

**P2-2 — Conditional literal/repeat takeover lacks an explicit fixture.**
- Decision rows 5 + 11 logically cover it, but the matrix has no `F-COND-LITERAL`/`F-COND-REPEAT` row. Probe: `golden_mini` has **67** conditional non-target literal plan edges (e.g. `complex_op.overflow`, `orphan_07.mask[k]`); they become typed under A.
- Action: add a conditional-literal fixture and assert condition/chain/branch preservation; update the class-3 adaptation list (currently “port/always/ascending rows only”).

**P2-3 — F-MIXED-GROUP expected-count wording is ambiguous / fixture constructibility.**
- `:564` says “legacy edge count = the non-applicable bit identities only; typed edge count = applicable identities”. For a same-`(src,dst)` group the bit-identity set is shared; the non-applicable driver has no distinct identities. The correct assertion is **one producer per `(src_bit,dst_bit)` identity** (total 1), not two disjoint sets.
- Probe: mixed applicable+non-applicable groups = 0 on golden_mini/scheduler/scope today; a concrete RTL or synthetic two-edge fixture is needed.
- Action: state the per-identity uniqueness assertion and give a constructible fixture; pick one of the “and/or” dedupe mechanisms to avoid divergent implementations.

**P2-4 — Element-only refusal predicate should mirror P-4’s `packed_dims > 1` clause.**
- §2.2 line 213 lists only `select[0]=="element"` / `array_element`; `_destination_layout_ready` also refused `packed_dims > 1`. For non-literal edges precision/whole-multidim handling covers it; for literal/repeat a `packed_dims > 1` with a non-element select could leak. Probe: 0 such edges in the three corpora.
- Action: add `packed_dims > 1` (select present) to the compiler refusal, or state why the two clauses are equivalent.

**P2-5 — Snapshot consuming rule has no concrete load/claim consumer.**
- §6 lines 600–606 chooses `typed_applicability_authority = "p215.3.2f-v1"` but does not name the module that consumes it. `snapshot_manager.py:31-40` only validates version; `save()` needs a new marker parameter and the claim/load path needs the unknown/refuse rule.
- Action: name the consumer (claim path / loader) and its behavior for missing/unknown/future markers; otherwise the marker is inert (the card forbids that).

**P2-6 — Endpoint-bind stage order should be documented and asserted.**
- The card says the binder is the sole writer “at build end (`graph_builder.py:249`)”; there is also an early `EndpointBinder().bind_graph` at `graph_builder.py:675-676` (inside `extract_edges`), and the final bind preserves existing endpoints (`endpoint_binder.py:51-53`). The typed stage therefore sees the early-bind endpoints. This is stable today, but the card should say so.
- Action: require F-CENSUS to run after the final bind and assert typed child identities match final endpoints; if a later layout pass can change a bound endpoint, move/re-run the typed stage.

**P2-7 — 3.2g G1/G2 choice leaves PLAN wording to be updated.**
- §3.4/§9 correctly re-scope 3.2g, but `PLAN.md` still says “delete bit_expansion legacy producer”. G1 (delete taken-over path only) or G2 (census + keep non-applicable) are not equivalent to that wording.
- Action: scheduler bookkeeping at re-stamp should align the 3.2g title/criteria with G1/G2 and record the remainder owner.

## What is correct
- P1-1 is now a real precondition: the refusal lives in the single applicability source before literal/repeat dispatch, with a direct `compile_edge == []/None` proof and a “plan non-empty but contract-refused = 0” census. The predicate does not over-refuse explicit element-ranges.
- P1-2 resolved: Option A is the only in-scope choice; cache 5.20/77 is mandatory, not measurement-dependent.
- P1-3 materially improved: condition/chain/branch-multiplicity axes, rows 11–12, branch-aware dedupe, `driver_count/multi_driver/conflict` assertions, and the `_record_existing_typed` collapse warning are all present.
- P1-4 mechanism is now at the correct level (expansion dedupe, not per-driver marker), and the `_add_driver` typed-marker filter is correctly identified as insufficient.
- P1-5 is honestly re-scoped (G1/G2 + remainder ownership); the absolute “legacy body dead” claim is gone.
- P2-1..P2-5 dispositions are present; the consumer inventory, snapshot policy, stage name, GPGPU smoke and rule-card sections are materially better.
- The scoped ownership boundary (4-class + compilable-edge, with task-formal/no-driver/non-applicable residuals) is sound and explicitly not an absolute claim.

## Commands / probes / results
- `git rev-parse HEAD` → `6229af42`; `git status --short` → empty.
- `git diff e531246e..6229af42 --stat` → card + PLAN/CURRENT_TODO/INDEX/ledger/review artifact; card delta reviewed.
- Python (`PYTHONPATH=src /Users/fundou/miniconda3/bin/python3`, clean env) over `sim/tests/fixtures/{golden_mini,scheduler_minimal,scope_contract}`:
  - element-only: `orphan_23.data_out[k]` literal → `compile_edge` 8 COARSE mappings, `is_target_edge` false (the P1-1 hazard); `arr2[1]`/`md2[1]` element → refused by the proposed predicate; `md[1][3:0]` range → not refused (correct).
  - conditional: `golden_mini` 133 conditional plan-non-empty edges (67 literal, 66 direct), all with source_location, chain length 1; scope 3.
  - packed_dims>1 literal plans: 0 on all three corpora.
  - mixed applicable+non-applicable groups: 0 on all three corpora.
- No pytest/static gates run (design gate only).

## Open-question recommendations
- Q1: A (already decided) — confirmed.
- Q2: `typed_applicability` (22) or remove (21); do not reuse `typed_bit_layout` — confirmed.
- Q3: durable branch-aware marker + expansion-level dedupe — confirmed; specify one dedupe mechanism (P2-3).
- Q4: port DRIVER typed, CONNECTION coarse — confirmed by `endpoint_binding`/P215.1 §5.
- Q5: prove ascending LSB-first before enabling — keep.
- Q6: 5.20/77 mandatory; snapshot 1.0 marker + named consumer (P2-5).
- Q7: split R6 leftovers to 3.2g — confirmed.

## Implementation gate
**Open with caveats.** P0=0 / P1=0; the design gate passes and implementation may start. Track P2-1..P2-7 in the card/implementation record and close or explicitly disposition them before frozen-tree closure. WIP and closure reviews remain per CODE_REVIEW_PROTOCOL; full canonical remains deferred to P215.6.
