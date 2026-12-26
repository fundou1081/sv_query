# P215.4f — Independent Design Re-Review, Round 2 (r2 delta)

- **Reviewer**: independent read-only design reviewer (this CLI session; not the implementer)
- **Model**: `deveco/DeepSeek-V4.1-Flash-1017`
- **Target HEAD**: `a9498d4c03d9b956393f0e4f227819ecb6e990ba` (detached worktree `/tmp/svq_p215_4f_review`)
- **Artifact reviewed**: `docs/dev/P215_4F_TASK_FORMAL_PRODUCER.md` r2 (737 lines), delta vs r1 `4c763773`
- **Prior review**: r1 at `4c763773` — NOT READY, P0=0 / P1=3 / P2=8 (`docs/validation/reviews/2026-12-19_4c763773_design.md`)
- **Phase**: pre-implementation design re-review; design-only; no repo edits
- **Verdict**: **READY WITH CAVEATS — P0=0 / P1=0 / P2=5.** All three r1 P1s are genuinely closed (verified in code/semantics, not just in prose). Remaining items are precision/process caveats to pin at WIP freeze; none block implementation.

---

## 1. What r2 changed (delta scope)

r1→r2 touched only `docs/dev/P215_4F_TASK_FORMAL_PRODUCER.md` plus scheduler status files (PLAN r85→r86, CURRENT_TODO, INDEX) and the r1 review artifact — **no source/test/tool code** (`git diff --stat 4c763773..HEAD`). The card adds D10–D12, T19–T22, I11–I12, N6–N7, F9–F10, P14–P16 probes, an explicit `CallCompleteness` authority (§5.1), and a 24-row matrix / 22 T-rows.

---

## 2. P1 closure verification

### P1-1 (typed-layout authority) — **CLOSED**
r2 routes layout through `symbol_layout(formal)` / `type_layout(formal.type)` and forbids `type_layout(formal.declaredType)` (`:23,48,186,398-400`).
Verified: `symbol_layout(formal)` returns the unwrapped type; `type_layout(formal.declaredType)` is `(None,None)` for every formal. Probe:
```
function f(input [7:0] x, input logic s, input pair_t s2, input logic [W-1:0] w, ref logic [7:0] r)
x  sym_layout ((7,0),False,False,1)   type_layout(type) ((7,0),False)
s  sym_layout ((0,0),False,False,0)   ← scalar → (0,0) as card asserts
s2 sym_layout ((15,0),False,False,0)  ← packed struct whole width
w  sym_layout ((7,0),False,False,1)   ← parameter elaborated
r  sym_layout ((7,0),False,False,1)   direction = ArgumentDirection.Ref
```
Scalar `(0,0)` matches I4; unresolved → `None`. Correct and feasible.

### P1-2 (symbol-scope suppression / module collision) — **CLOSED**
r2: extend `BitSelectHit` with `base_symbol_scope`/`base_symbol_kind`, stop `_base_symbol_path` blanking `formalargument`, resolve formal/local selects under `<sub>.<formal>`; T19/I11/N6 + F-FORMAL-MODULE-COLLISION + F-FORMAL-LOCAL-ADOPT (`:44,228-241,289-290,321-338,522-525`).
Verified feasibility: a formal/local symbol already carries a **canonical subroutine path** in `hierarchicalPath`:
```
function f(...) formal x  → hierarchicalPath = top.f.x
task cp(...)     formal i/o → top.cp.i / top.cp.o
local tmp (selected)       → structural nodes top.f.tmp (width None), top.f.tmp[0] (0,0)
```
So the minimal correct fix (unblank `formalargument`, use the symbol path) yields `top.f.x`/`top.f.x[k]` directly, while a **module** signal `x` keeps `top.x` — the two never merge (the `nested` heuristic in `_prefixed_chain` already keys on the symbol path's extra scope). The r1 P0-severity module-signal corruption (`logic [3:0] x` + `formal [7:0] x` → `top.x (7,0)/formal_arg`) is now a named probe (P14), decision row (T19), invariant (I11), negative control (N6, both directions), and variant (F-FORMAL-MODULE-COLLISION). Local adoption (P16) matches the observed `top.f.tmp`/`top.f.tmp[0]` ids. Correct and feasible.

### P1-3 (`CallCompleteness` authority) — **CLOSED**
r2 defines one ordered classifier COMPLETE / PARTIAL / UNRESOLVED_CALLEE / NO_BINDING (§5.1) consumed by marking/verification/stats/profile/evidence; `function_call` only for non-COMPLETE; complete calls verify, partial stay unknown; blanket `mark_function_calls` (`marking.py:640/808`) is explicitly replaced; F9/F10 forbid wholesale marker removal and text shortcuts (`:45,243-257,433-467,324-325,351-354`).
Feasibility: `mark_function_calls` runs as a graph pass after extraction/dynamic-provenance (`graph_builder.py:249-252`) with the full graph + adapter, so a per-call completeness record can be computed and consulted; body-modelability (dynamic index / runtime syscall / unsupported IR / virtual dispatch) is inspectable from the callee's internal driver facts. The step ordering (body modelability before COMPLETE) prevents the false-verified failure mode. Correct and feasible. One precision caveat remains (P2-A/P2-B below).

**P1 re-check result: 0 open.** No new P0/P1 introduced.

---

## 3. P2 dispositions (r1 → r2)

| r1 P2 | r2 status | Evidence |
|---|---|---|
| P2-1 adapted-test inventory | **Closed** | §8 now names exact re-pins: `test_function_task_truth.py:54-60/62-78/100-103/110-113` (bare `x/x[7]`, BIT_SELECT, task `==1`), plus 3.2e/2.6/3.2g. Matches the r1 findings. |
| P2-2 nested/initial states | **Closed** | T21/T22, F-TASK-CHAIN/F-TASK-INITIAL, axis 7. |
| P2-3 snapshot guard | **Closed (feasible)** | D12 additive 1.0 family-level marker. Verified the repo already has exactly this extensible pattern: `_PROVENANCE_FAMILIES` + `apply_snapshot_provenance` (`graph/models.py:57-101`); a new family entry with `SNAPSHOT_VERSION` still `1.0` is idiomatic, no new enum kind. |
| P2-4 `is_automatic` source | **Closed** | D11 `defaultLifetime == VariableLifetime.Automatic`; verified `.Automatic`/`.Static` values. |
| P2-5 F1/F2 ordering | **Closed** | Suppression moved to F2 only (§0.3); F1 does not remove structural nodes. |
| P2-6 token trigger | **Closed** | §3.6: `task_formal_unmodeled` only on the M1/M5-unsupported branch, never alongside exact. |
| P2-7 matrix count/freeze | **Closed** | §7.1: exactly 24 rows, one deterministic outcome per exact-or-unknown fixture at freeze. Count verified = 24; T-rows = 22. |
| P2-8 consumer omissions | **Closed** | §6 adds `resolve_target`/`classify_node` and `expr_bit_mapping`. |

---

## 4. New / residual findings

**P0: none. P1: none.**

### P2-A — §5.1 step 2 branches to two outcomes without an ordered sub-rule (classifier determinism)
`P215_4F_TASK_FORMAL_PRODUCER.md:440-442`: *"every supplied actual maps…? no → `NO_BINDING` (reason `unresolved_endpoint`) **or** `PARTIAL` (reason `unknown_layout`)."* The whole point of P1-3 is a deterministic authority, but this step leaves the choice to the implementer. Both outcomes are unknown (so no false-verified), but consumers could diverge on the reason token.
**Action (at WIP freeze):** split into ordered sub-steps — missing/extra actual or absent formal → `NO_BINDING`; formal present but direction/type unresolved → `PARTIAL`. Assert both in F-CALL-COMPLETENESS.

### P2-B — §5.1 step 4 applies `task_formal_unmodeled` regardless of function/task
`:447-448`: PARTIAL on "actual-level fact not produced" → reason `task_formal_unmodeled`. For a **function** with complete binding this task-named token is semantically wrong and conflicts with §5.1 step 1/§3.6 (function → `function_call`).
**Action:** make step-4 reason kind-aware (`task_formal_unmodeled` for task; `function_call`/`unsupported_expression_mapping` for function).

### P2-C — D12 legacy-formal-target detection rule not pinned; guard against over-broad unknown
I9/D12 require old-snapshot formal targets → explicit unknown, never `not_found`. The mechanism (family flag) is feasible, but "known-subroutine formal target" detection is unspecified. In an old snapshot the formal node is absent; the only structural anchor is the existing function **return** node (`top.f`). If the rule is "any missing id prefixed by a known subroutine path", it could over-report unknown for an unrelated not_found and must not convert ordinary missing signals to unknown.
**Action:** pin the rule to "missing node whose id is under a known subroutine return-node path AND a known formal slot can be established", and keep ordinary missing = `not_found` (C5).

### P2-D — Artifact/process accuracy: r2 commit changes scheduler files while the card asserts it did not
The card states (twice) "No … `PLAN.md`, `CURRENT_TODO.md`, `CLAIMS.md`, `INDEX.md` or review artifact is edited by this worker; no commit/push" (`:7-9,735-737`). But commit `a9498d4c` ("revise 4f design to r2") itself changes `PLAN.md` (r85→r86), `CURRENT_TODO.md`, `docs/INDEX.md`. Substantively these are **status-only** ("design r2 revised; re-review pending"), no closure/claim overreach — `./svq-plan check` = PASS, CLAIMS has no P215.4f row, `.4f` stays `<进行中>`. So this is bookkeeping, not a correctness/closure violation.
**Action:** correct the card's self-statement to attribute the scheduler status stamp, or split scheduler edits into the scheduler commit. Also reconcile the r1 count bookkeeping: the committed status/PLAN/CURRENT_TODO say "P2=7" while the r1 artifact and the r2 card say "P2=8" (the artifact has 8). Harmless but should be consistent.

### P2-E — packed-struct formals report `packed_dims=0` (verify member projection does not rely on >0)
Probe: a `struct packed {…}` formal returns `symbol_layout = ((15,0),False,False,0)` (packed_dims 0), unlike a packed vector (1) / array (2). If M-FORMAL records `extra.packed_dims` and downstream `_packed_dimensions`-style logic treats `0` as "unpacked", struct-member projection (T8) could misbehave.
**Action:** at freeze, drive struct-member projection from the existing struct-member table, not from `packed_dims`; add an F-FORMAL-STRUCT assertion that packed-struct width is exact (`(15,0)`) and members resolve.

---

## 5. Determinism / feasibility / split scope

- **Determinism:** T-rows are now total over axes 1–8; exact-vs-unknown rows are explicitly one-outcome-per-fixture at freeze (§7.1). Residual determinism risk is P2-A (classifier sub-branch) only.
- **Feasibility:** every mechanism r2 relies on exists in the current tree — `symbol_layout` typed output, canonical formal `hierarchicalPath`, `defaultLifetime`, the `_PROVENANCE_FAMILIES` snapshot pattern, and a post-extraction marking pass. No phantom APIs.
- **Split scope:** F1 (correctness/contract, no structural removal) is self-contained and does not require formal frames; F2 (frame + symbol-scope suppression + local adoption) correctly owns suppression, avoiding the r1 "suppress-before-own" regression window. One leaf with internal F1/F2 phases is acceptable; the recorded `P215.4f`+`P215.4g` fallback remains available if F2 is over budget.
- **Version/snapshot:** D9 + §9 correct — payload-phase cache+graph bump, snapshot 1.0, additive family flag, P215.5 owns v2, no full canonical.

---

## 6. What correct (verified, not accepted)

- r1 P1 probes P1/P2/P8/P9/P11 reproduce at HEAD (carried from r1, re-confirmed by the r2 probe table and repair code paths).
- New probes P14/P15/P16 are accurate: P15 `declaredType→(None,None)` vs `type/symbol_layout` typed; P16 `top.f.tmp` (None)/`top.f.tmp[0]` (0,0) exist; P14 module `top.x` corrupted by same-name formal.
- Formal/task canonical scope (`top.f.x`, `top.cp.o`), `ArgumentDirection.{In,Out,InOut,Ref}`, scalar `(0,0)`, parameter elaboration, packed struct width, and `defaultLifetime` all confirmed.
- D10/D11/D12, T19–T22, I11–I12, N6–N7, F9–F10 close the r1 gaps coherently; consumer inventory and adapted-test re-pins are now concrete; `_PROVENANCE_FAMILIES` confirms D12 is additive and v2-free.
- PLAN r86, `./svq-plan check` PASS; 4d/4e `<已完成>`, 4f `<进行中>`; no premature CLAIMS/closure.

---

## 7. Commands / probes run (read-only; temp only under /tmp)

Clean env `PYTHONPATH=$PWD/src python3` (Python 3.11). Public API only:
- `UnifiedTracer(sources=..., log_level="ERROR").build_graph(use_cache=False)`
- `scope_resolver.symbol_layout(formal)` / `type_layout(formal.type)` / `type_layout(formal.declaredType)`
- symbol introspection: `hierarchicalPath`, `direction`, `defaultLifetime`, `parentScope`
- graph node/edge inspection for `top.f.tmp`/`top.f.tmp[0]`, struct/param/array/ref formals
- `./svq-plan status --json` / `./svq-plan check`
- `git diff/show --stat 4c763773..HEAD`, `a9498d4c`, `19e47a27`

No repo file modified; no commit/push; this artifact is the only output.

---

## 8. Implementation gate

Design r2 clears P0/P1. Implementation (F1 → F2) may proceed with P2-A..P2-E tracked/pinned at WIP freeze. Stage gate (not full canonical):

```
PYTHONPATH=$PWD/src python3 -m pytest \
  sim/tests/unit/test_p215_4f_task_formal_producer.py \
  sim/tests/unit/test_p215_3_2e_function_always_layout.py \
  sim/tests/unit/test_p215_3_2e_element_select_layout.py \
  sim/tests/test_function_task_truth.py \
  sim/tests/unit/test_p215_2_6_parity.py \
  sim/tests/unit/test_p215_3_2g_legacy_deletion.py \
  sim/tests/regression/test_graph_baseline.py \
  -q -p no:randomly
```
plus touched-surface static gates (scanner, CRAP, docs, plan, fingerprint, `mypy`/`ruff`). Each payload phase recaptures the graph baseline with an enumerated node/edge delta; snapshot stays 1.0. **Full canonical deferred to P215.6.** WIP and frozen-tree closure reviews still required (CODE_REVIEW_PROTOCOL §3/§4).
