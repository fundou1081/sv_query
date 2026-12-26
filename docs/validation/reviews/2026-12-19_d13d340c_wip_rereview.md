# P215.4f — Independent WIP Delta Re-Review, Round 2

- **Reviewer**: independent read-only WIP reviewer (this CLI session; not the implementer)
- **Model**: `deveco/DeepSeek-V4.1-Flash-1017`
- **Target HEAD**: `d13d340c0eac619eb4215a918df43517b2df9a57` (main; worker fix `8a67bfe9` cherry-picked onto `1d3fbe92`)
- **WIP delta**: `87ff560c..d13d340c` (13 files; P1 select-RHS + formal internal edges + P2 fixes + tests)
- **Prior round**: WIP r1 at `87ff560c` NOT READY P0=0/P1=2/P2=11.
- **Rule Card**: D1–D12, T1–T22, I1–I12, N1–N7, F1–F10, M-FORMAL/M-CALLDEST/M-SUPPRESS/M-UNKNOWN, C1–C12.
- **Verdict**: **NOT READY — P0=0 / P1=1 / P2=9.** Both round-1 P1s are genuinely fixed, but the new literal-token heuristic introduces one cross-module fabrication (P1). It is narrow and has a small fix; per Flow v2 this delta review reports it rather than running another blind round.

---

## 1. Gate evidence (independently reproduced)

- `/tmp/gate_p215_4f_required2.log` exists; `shasum -a 256` = `e5f780e12efd613e4d2a7c0928d22542fabd22f1336befef6cd48d12b7b4bf91` — **matches**.
- Log: `472 passed, 1 deselected` + `PYTEST_EXIT:0`; static `STATIC_EXIT:0`, "All checks passed!"; complexity deltas reported (non-blocking).
- I re-ran the identical required pytest selection on this worktree: **472 passed, 1 deselected in 87.89s** — reproduced.
- `tools/check_graph_fingerprint.py` → **PASS (3864e016aeb8)**; versions `CACHE_VERSION=5.28`, `GRAPH_SEMANTICS_VERSION=85`, `SNAPSHOT_VERSION=1.0`.
- No new `skip`/`xfail` in the delta.

---

## 2. Round-1 P1 closure (verified)

### P1-1 (select-suffixed formal/local RHS) — **FIXED for the reported shapes**
`_resolve_task_rhs` now splits the select (`_split_select`/`_with_select`) and routes the base through `param_map`/`internal_drivers`/`formal_names`.
```
o=i[0]    → fanin top.y = ['top.a[0]']; no top.i[0]
o=i[3:0]  → fanin top.y = ['top.a[3:0]']
o=tmp[0]  → fanin top.y = ['top.a[0]']; no top.tmp[0]; top.t.tmp[0] present
```
The round-1 regression (`o=i[0]` → `top.i[0]`) is cleared; no bare `top.i[0]`/`top.tmp[0]`.

### P1-2 (formal/internal edges) — **FIXED**
`produce_formal_frames` now calls `_attach_internal_edges` with `subroutine_internal=True` DRIVER edges:
```
task copy:  top.copy.i → top.copy.o ; fanin(top.copy.o) = ['top.copy.i']
function f: top.f.x → top.f        ; fanin(top.f) includes top.f.x
local tmp:  top.t.i → top.t.tmp → top.t.o ; fanin(top.t.o) = ['top.t.tmp','top.t.i']
stats(top.y) = (1, False, False)   ; fanout(top.a) = ['top.y'] ; internal edge not leaked
snapshot round-trip preserves the internal edge (1)
```
Internal edges are excluded from the census iterators (`test_p215_2_6_parity`, `test_p215_3_2g` filter `subroutine_internal`), satisfying D4/I5. *Residual*: actual→formal input-binding edge is still absent (see P2-3).

---

## 3. P0/P1 findings

### P1-1 (new) — `_is_literal_token` misclassifies a sized-literal select as a literal → module-unscoped fabricated node that merges across modules
**Where:** `src/sv_query/trace/core/extractors/function_extractor.py:570` (`_is_literal_token` returns True if the token contains `'`), used by `_resolve_task_rhs`.
**Repro (HEAD, two modules):**
```
module a(...) task t(input i, output o); o=i[2'd1]; ...  → edge i[2'b1] → a.ay
module b(...) task u(input i, output o); o=i[2'd1]; ...  → edge i[2'b1] → b.by
nodes include a single "i[2'b1]" (NO module prefix) driving BOTH a.ay and b.by
```
**Impact:** a legal (if uncommon) sized-literal index fabricates a node id with no module scope and **cross-module merges** two independent outputs — silent wrong answer / data corruption. It is a delta-introduced regression: at round-1 `87ff560c` the same fixture produced module-scoped `a.i[2'b1]` (bare formal, but not cross-module).
**Root cause:** the quote heuristic treats `i[2'b1]` as a literal instead of running it through `_split_select` → `param_map`/local/formal resolution (the P1-1 path).
**Required fix (small, root-cause):** either (a) detect literals by a real literal grammar (e.g. `^\d*'[bodh]\w+$` / `_as_literal`) instead of "contains `'`", and run `_split_select` before literal detection so `i[2'b1]` → base `i` + suffix `[2'b1]` → `top.a[2'b1]`; or (b) declare sized-literal indices out of P215.4f scope with an explicit recorded residual and a negative control. Add a regression test asserting no module-unscoped node and no cross-module merge.

---

## 4. P2 findings (tracked)

- **P2-1 — Dynamic-task parity still split (D7 not achieved on the dynamic axis).** Task `o=i[idx]` → `call_completeness=COMPLETE`, claim `y←a` **verified**; the equivalent function → `PARTIAL`/`dynamic_index`/unknown. Round-1 P2-1 partially fixed (complete tasks now marked); dynamic tasks are not classified PARTIAL. Recommend classifying task bodies with `_callee_has_runtime_call`/dynamic detection like functions.
- **P2-2 — Mixed runtime task output silently drops `$random`.** `o=i+$random` → `call_completeness=COMPLETE`, fanin `['top.a']` (the random contributor is absent). Pure `o=$random` is correctly `task_formal_unmodeled`; the mixed shape should be `PARTIAL`/`runtime_system_call`.
- **P2-3 — Actual→formal input-binding edge absent.** `top.copy.i` / `top.f.x` have no call-site binding edge (`fanin=[], unknown=None`), though M-CALLDEST bullet 1 requires "Input: edge actual→formal (call-site binding) in subroutine scope" and T1 lists "actual→formal". Output/local fanin fixed; input side is still exact-empty. Decide: emit binding edge or record as explicit residual.
- **P2-4 — Spurious `legacy_expression_mapping` unknown on a modeled local-select chain.** `o=tmp[0]` → `fanin(top.t.o)=['top.t.tmp[0]']` with `unknown.kind=legacy_expression_mapping`; the internal chain is known, so this is unknown inflation.
- **P2-5 — `procedural_layout` metadata inconsistent for formals.** Adopted-with-select formals get `"formal_arg"`; fresh formals without a select (e.g. `top.t.i`) get `None` (only adopted nodes call `apply_procedural_layout`). Not required by D3, but inconsistent.
- **P2-6 — Complexity.** `mark_function_calls` CC 66→81 and `_create_invocation_edges` 102→104 (reported, already over threshold, non-blocking).
- **P2-7 — Fingerprint/baseline corpus still excludes subroutines.** `tools/graph_fingerprint_baseline.json` filelist and the six `graph_baseline` fixtures contain no functions/tasks, so the payload change is uncovered (fingerprint legitimately unchanged). Add a subroutine fixture (recorded residual).
- **P2-8 — New-test coverage still partial.** 25 tests now (up from 19) including select-RHS, internal edges, completeness, runtime, unused-arg; still no F-FORMAL-CONTROL/STRUCT/PARAM/UNKNOWN-TYPE/CHAIN/INITIAL/UNRESOLVED_CALLEE (some covered by adapted tests/manual probes).
- **P2-9 — Recursion T16 still no explicit `task_formal_unmodeled`.** Recorded residual (no hang; recursive `o=t` verifies, constant-base recursion contradicted). F-FORMAL-RECURSE conformance remains open.

---

## 5. What correct (verified)

- Gate genuine and reproduced (472/1 + static; sha matches); fingerprint PASS; versions 5.28/85/1.0.
- **P1-1 fixed** for plain/slice/local-select RHS (actual-bit mapping, no bare `top.i[0]`/`top.tmp[0]`).
- **P1-2 fixed**: subroutine-scope internal DRIVER subgraph for tasks/functions/locals, flagged `subroutine_internal`, excluded from actual stats/fanout/census, preserved in snapshots.
- P2 fixes verified: task `call_completeness=COMPLETE` on the actual; pure `$random` task → `task_formal_unmodeled`/PARTIAL; const function with unused arg → COMPLETE; formal `module` metadata now root module; task literal id now `8'd170`; local `procedural_layout="local"`.
- Claim parity for the common cases: complete function/task both `verified`; dynamic **function** `unknown dynamic_index`; nested chain `fanin(t2)=['top.t1','top.a']`; recursion no hang.
- Adapted tests correctly re-pinned (function_task_truth internal edges; parity/3.2g exclude `subroutine_internal`; literal id); no skip/xfail; D12 unchanged and non-vacuous.

---

## 6. Commands / results

```
shasum -a 256 /tmp/gate_p215_4f_required2.log → e5f780e1… (matches)
PYTHONPATH=$PWD/src python3 -m pytest <required selection> -q -p no:randomly \
  -k 'not test_ascending_part_select_bit_fanin_drops_duplicate_aggregate'  → 472 passed, 1 deselected
python3 -m pytest sim/tests/unit/test_p215_4f_task_formal_producer.py      → 25 passed
python3 tools/check_graph_fingerprint.py                                   → PASS (3864e016aeb8)
git archive 87ff560c | tar -x   (round-1 baseline compare: a.i[2'b1] vs HEAD i[2'b1])
Probes: P1-1 select RHS; P1-2 internal edges/stats/fanout/snapshot; cross-module sized-literal merge; task/function completeness; claim parity; recursion; chain.
```
No repo file edited; temp only under `/tmp`.

---

## 7. Merge recommendation

**Not ready as-is — one P1.** Per Flow v2 this delta re-review reports it rather than authorizing another blind round. The P1 is narrow with a small root-cause fix; acceptable dispositions:

1. **Tiny fix** `_is_literal_token` (literal grammar + `_split_select` before literal detection) + a two-module regression test asserting no module-unscoped node and no cross-module merge; then re-run the required gate and request a short fix-review.
2. **Narrow scope**: declare sized-literal select indices out of P215.4f, register an explicit residual + negative control, and record it in the card/PLAN.

P2-1/P2-2 (task dynamic/runtime completeness) and P2-3 (input-binding edge) should be fixed or explicitly recorded as residuals with an owner before frozen-tree closure. P2-4..P2-9 are tracked; P2-7/P2-8/P2-9 recorded residuals are acceptable.

No full canonical; P215.5/P215.6 not started.
