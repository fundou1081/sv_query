# P215.3.2e — Independent design re-review (round 2)

- **Reviewer**: DevEco Code worker/session `deveco/DeepSeek-V4.1-Flash-1017`; model `DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `1cb6d426c7469c135410f7c85e7d1475fabcf1b8` (clean detached worktree `/private/tmp/svq_p215_3_2e_review_design`).
- **Review class**: design re-review (pre-implementation). Not WIP, not closure; does not replace those gates.
- **Scope**: delta `04934c21..1cb6d426 -- docs/dev/P215_3_2E_CLASS4_LAYOUT.md` (r2), plus PLAN/CURRENT_TODO/INDEX delta and the three prior P1s. No repo file modified; report only at `/tmp/p215_3_2e_design_rereview.md`.
- **Semantic Rule Card / decision table reviewed**: **yes** (§3 rows 1–25, §4 matrices, §7, §8).
- **Prior review**: `/tmp/p215_3_2e_design_review.md` at `04934c21` — NOT READY, P0=0 / P1=3 / P2=10 (archived `docs/validation/reviews/2026-12-16_04934c21_design.md`; ledger seq 34).

## Verdict

**ready with caveats** — all three prior P1s are resolved mechanically, P2-1..P2-10 are incorporated or explicitly registered, the split is represented consistently, and the parent blockers are intact. No P0/P1. Six P2 residuals should be tracked/closed in the first implementation batch. Implementation of milestone **3.2e-1 may start**.

---

## Prior P1 status

| Prior P1 | Status | Evidence in r2 |
|---|---|---|
| **P1-1** single element-width writer/transport | **Resolved** | §3 "element/select materialization (single writer)" and §7.4–7.5 designate `apply_ref_layout` as the sole writer, transport on the node (`width/signed`, `extra["layout_source"]`, `extra["layout_ref"]`, no second map), later passes read-only/no-op on width; `IDEMPOTENCE-WIDTH` row + §8.3 before/after-pass and two-build proof (`:281-293, :422, :711-726, :826-830`). |
| **P1-2** marker mapping + stale-snapshot consuming rule | **Resolved** | §8.1 assigns **element + expression** markers to 3.2e-1 and procedural/class-property to 3.2e-2; mandatory consuming rule in `query/verification.py` (missing/unknown/future → explicit unknown or loader refusal), explicitly rejecting an inert marker and citing the unread `port_layout_authority` precedent (`:762-783`); `STALE-SNAPSHOT`/`LIVE-COARSE` rows and regressions (`:428-429, :831-836`). |
| **P1-3** `(0,0)` provenance + duplicate writer deletion | **Resolved** | §3 splits "semantic scalar `(0,0)`" vs "syntax/default placeholder `(0,0)`" via `extra["layout_source"]`; precedence rows explicit (`:330, :344-359`); §5/§7 delete the `bit_select_handler` class writer rather than merge it (`:519, :553-554, :733-735`); `C-PROP-REAL`/`C-PROP-UNKNOWN`/`C-PROP-TWO-BUILD` reach `None` after two builds (`:461-463, :837-838`). |

## P2 disposition (prior round)

P2-1 E-DYNAMIC → pin `(7,0)/dynamic/coarse` (`:413`). P2-2 `packed_dims` serialize when `!= 1` (`:423, :575-577, :706`). P2-3 E-DRIVERREF narrowed to factory + continuous consumer, manual producers deferred to 3.2e-2, class-3 readiness parity (`:421, :844-845`). P2-4 `CLASS3-PARITY` row (`:427`). P2-5 E-PACKED3-BIT current corrected (`:408`). P2-6 trailing-parser consumers enumerated, only `_declared_layout` changes (`:507-512, :972-974`). P2-7 declared-port N-MISSING-PARENT stays 3.3d/P215.5, separate non-port control added (`:639-642, :846-847, :978-980`). P2-8 Stage-3 feasibility probe + residual if infeasible (`:675-681, :912-915, :966-968`). P2-9 E-INTERFACE-ELEM/E-STRUCT-ELEM/E-UNPACKED3/F-RETURN-SIGNED (`:424-426, :451`). P2-10 LIVE-COARSE (`:429, :835-836`). All incorporated or registered.

## Findings

### P0
None.

### P1
None.

### P2 (tracked; close or register in the first implementation batch)

1. **P2-A — Intermediate element-level parent widths are not produced by the stated single writer, yet E-PACKED3-BIT requires them.**
   - `P215_3_2E_CLASS4_LAYOUT.md:281-293, :408, :711-719`.
   - `resolve_expr` returns one `RefMeta` for the outermost select leaf (`_select_full` yields only `base[sel]`, `scope_resolver.py:337-348, :380-381`); the intermediate `q[1]`/`q[1][1]` parents are structural nodes. E-PACKED3-BIT targets `parent (7,0)`, `grandparent (15,0)` (`:408`), but the card's writer is fed only from the outer `RefMeta`, and §7.5 forbids the later passes from writing width. As written, the row cannot be satisfied by the single-writer mechanism.
   - **Required action**: state that `apply_ref_layout` recursively materializes each `value` level (width from `value.type`) when a select node is materialized, or downgrade the grandparent/intermediate-width expectation to a registered residual. Add the corresponding assertion/idempotence.
   - **Test gap**: E-PACKED3-BIT would otherwise pass on identity only while its parent-width clause is unreachable.

2. **P2-B — `parent` is claimed both as apply_ref_layout sole-writer and as an allowed later-pass structural fact.**
   - `:282-283` ("only writer of ... parent") vs `:290-293` / `:720-726` ("may keep structural duties (parent, BIT_SELECT ...)").
   - **Required action**: pick one owner (apply_ref_layout writes parent; later passes only fill-if-absent) or remove `parent` from the sole-writer list. Add a parent-idempotence control to `IDEMPOTENCE-WIDTH`.

3. **P2-C — `(0,0)` provenance scope can misclassify an untagged known scalar.**
   - `:288, :344-359, :716`. `layout_source` is written by `apply_ref_layout` (element/select/class); a whole scalar created by the declaration-layout path can be `(0,0)` without a tag and the generic precedence would read it as a legacy placeholder, so a map-incomplete resolver could rewrite a known scalar to `None` (unknown inflation).
   - **Required action**: scope the "absent provenance ⇒ placeholder ⇒ may write None" rule to element/select/class nodes, or tag every declaration-authority write. Add a control that a known whole scalar is never rewritten to `None` on a map-incomplete build.

4. **P2-D — Card bookkeeping contradicts the commit that carries it.**
   - Card states "No ... PLAN, CLAIMS, INDEX ... change is included" (`:8-9`) and "scheduler owns the actual PLAN edit" (`:894`), but `1cb6d426` bumps `PLAN.md` revision `21→23`, re-stamps every active leaf to `r23`, edits `CURRENT_TODO.md`/`docs/INDEX.md`, and the leaf stays `<待做>` while the main-task block says "进行中".
   - **Required action**: reconcile the wording with reality (either the design worker performed the scheduler-owned restamp, or revert the PLAN edit to the scheduler). Leave status/`<待做>`↔"进行中" to the scheduler. Note: `python3 tools/check_plan.py` passes (1009 items) and `./svq-plan status` reports `revision 23`, `ok=true`, `stale=[]`, so there is **no mechanical plan break** — this is bookkeeping consistency only.

5. **P2-E — Milestone 3.2e-2 has no stale procedural/class-property marker regression.**
   - §8.1 introduces `procedural_layout_authority` (`:765-766`); §8.3 slice-2 list (`:817-822`) has no stale-snapshot/loaded-payload control for the procedural/class fact family analogous to `STALE-SNAPSHOT`.
   - **Required action**: add a `STALE-SNAPSHOT-PROC` control in the 3.2e-2 plan so the second marker is also proven consumed, not inert.

6. **P2-F — Consuming rule names only `query/verification.py`; stats/other claim projections are not covered.**
   - `:772-783`. `driver_stats` (`cli/core/semantic/trace_common.py`) also reads width/array metadata from loaded graphs. P215.4 owns broader stats, but the "single tri-state classifier" rule (REPAIR_PLAYBOOK §1.1/§2) argues for one shared fact-family guard.
   - **Required action**: either state the guard is a single shared helper consumed by verification and any claim/stats projection, or explicitly scope the 3.2e-1 guard to the claim path and register stats for P215.4.

**Wording note (folds into P2-A/B)**: E-PACKED3's negative control "no parent widening" (`:407`) reads against E-PACKED3-BIT's "grandparent `(15,0)`" (`:408`); clarify that "no widening" means "not the whole multidimensional value width" while intermediate element parents take their own semantic element width.

---

## What is correct

- **The three P1s are fixed with concrete mechanisms**, not prose: sole writer + node transport + no-op later passes + idempotence proof; element+expression markers both in milestone 1 with an explicit *consuming* rule that rejects inert markers and cites the exact `(1,0)`-is-not-`None` hole in `query/verification.py:96-134`; `(0,0)` provenance with the duplicate class writer deleted and two-build `None` controls.
- **Split representation is consistent and schedulable**: one leaf `P215.3.2e` with milestones 3.2e-1/3.2e-2, WIP review between them; `P215.3.2f [前置: P215.3.2e]`, `P215.3.2g [前置: P215.3.2f]`, `P215.4 [前置: P215.3.2e, P215.3.2f, P215.3.2g]` all still blocked on the **parent** (`PLAN.md`), never on milestone 3.2e-1.
- **Boundaries preserved**: 3.3d port authority, 3.3c call-assign identity (`_is_whole_declaration_destination` unchanged), 3.2d/class-3 `_destination_layout_ready` unchanged, P215.4 fallback redesign, P215.5 snapshot v2 — all kept with explicit negative controls.
- **Root-cause text and the vector space remain coherent**; no new semantic axis was introduced. `packed_dims` "remaining dims" definition matches the existing `_packed_dimensions` behavior (verified earlier: q[0]=2, q[0][0]=1, q[0][0][3]=0), and `E-DYNAMIC`/`E-PACKED3-BIT`/`C-PROP-REAL` now pin the previously ambiguous expectations.
- **No code/test/tool change** in the delta (`git diff --stat`: only `P215_3_2E_CLASS4_LAYOUT.md`, `PLAN.md`, `CURRENT_TODO.md`, `docs/INDEX.md`, `PROCESS_LEDGER.jsonl`, and the r1 review artifact).

## Commands / results (read-only)

```
git rev-parse HEAD                                   -> 1cb6d426… (clean)
git diff 04934c21..1cb6d426 --stat                   -> design card + PLAN/TODO/INDEX/ledger/review only
read docs/dev/P215_3_2E_CLASS4_LAYOUT.md (r2)        -> §3/§4/§7/§8 + §12 disposition inspected
sed scope_resolver.py (_select_full/_refs_select)    -> nested select emits outermost leaf only (supports P2-A)
python3 tools/check_plan.py                          -> ✅ PLAN.md 通过 (1009 项)
./svq-plan status --json                             -> revision 23, current P215.3.2e, stale [], ok true
```
No full canonical / targeted pytest run: this is a design gate and the delta contains no code/test/tool change; required stage gate remains the 3.3d baseline for implementation.

## Implementation gate

**Open for milestone 3.2e-1.** No P0/P1 remain; the six P2s are tracked. P2-A/B/C should be clarified in the first implementation batch and closed before the 3.2e-1 WIP review; P2-D is a scheduler/card bookkeeping fix outside the code; P2-E belongs to the 3.2e-2 plan; P2-F can be registered to P215.4 if scoped. This re-review does not close the P215.3.2e item and does not authorize repo edits, WIP closure, or release.
