# P224 WIP delta re-review (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only reviewer
- **Session**: `p224-wip-delta-review` (this session)
- **Model**: DeepSeek-V4.1-Flash-1214
- **Target HEAD**: `f90ed7ad8724b0e8347d3e8760dfa50e89807f6e`
  (`docs(p224): record cleanup and static gate green`)
  - cleanup code `29cb9ac2` (CRAP hotspot split, behavior-preserving); range
    reviewed `54977d77..HEAD`.
  - delta commits: `452762a3` (WIP P2 closure pack), `d3ad3b76` (restore
    KNOWN_LIMITATIONS duplication), `20e64462` (remove silent override fallback +
    query_sha rationale), `29cb9ac2` (CRAP refactor), `f90ed7ad` (gate note).
- **Prior WIP review**: `/tmp/p224_wip_review.md` at `54977d77` — READY WITH
  CAVEATS P0=0/P1=0/P2=6, archived at
  `docs/validation/reviews/2026-12-26_54977d77_p224_wip.md` (identical).
- **Design**: `docs/dev/P224_DEFERRED_RESIDUALS.md` r2 + §16 closure-prep.
- **Mode**: WIP delta review, read-only. No repo edits. No full canonical (`bash
  tools/run_gates.sh` not run). Provided logs verified + targeted P224/re-pin tests
  and probes run on the final tree.

---

## Verdict

**READY WITH CAVEATS** — **P0=0, P1=0, P2=2, P3=4**.

All six prior WIP P2s are substantively closed (five fully; P2-1 has one residual
contradictory KNOWN_LIMITATIONS section, P2-5 has one vacuous new smoke test). No new
P0/P1; implementation behavior is verified good on the final tree (targeted 33 P224
tests + 58 re-pin/contract tests pass; static gate PASS after final cleanup; broad
1150/3 before final cleanup verified). The two residual P2s are docs/test-only and
should be fixed before claiming closure; once fixed and scheduler-owned
INDEX/CURRENT_TODO/P224-CLOSED plus full canonical + independent closure review are
done, the tree is ready for the P224 closure gate.

---

## P0 — none

## P1 — none

No new P0/P1 found in the delta or final cleanup. Verified:

- **P2-1 docs/claims/contracts pack** — mostly landed: `SEMANTIC_CONTRACTS.md:204-220`
  updated Q04 literal-only amendment + P224 clauses; `SNAPSHOT_SURFACE.md` adds
  additive `instance_parameters`/strict schema/legacy tri-state/params+scope rows;
  `USER_GUIDE.md`/`USER_GUIDE_EN.md` snapshot params/scope; `TESTING.md` P224
  matrices/gates; `CAPABILITIES_GENERATED.md` + skill mirror regenerated;
  `CLAIMS.md` C-265 amended and C-266 added (two rows: summary + detailed); P224 card
  status updated to IMPLEMENTATION/not closed + §16 dispositions; PLAN rev237 with
  cleanup note. (Residual contradiction: see P2-1 below.)
- **P2-2 Q04 literal-only** — closed. `type_common._reconcile_exact_count` now uses
  `_literal_assignment_identities` (`trace_common.py:760-835`): single folded
  assignment collapses (`min(srcs, distinct exact)`), multiple assignment
  identities/conditional arms preserve structural multiplicity; `SEMANTIC_CONTRACTS`
  + C-265/C-266 updated; new Q04 tests for single/multi/conditional literal cases
  pass targeted run.
- **P2-3 B05 metadata** — closed. `_folded_edge_conditional` used in
  `_driver_edge_state`/`_collect_override_facts` (`trace_common.py:482-505,650-679`);
  `_apply_paths` sets `tautology` true when unconditional; `_path_condition` fixed
  for unconditional+true path (`:1251-1265`). Test asserts surviving constant-true
  arm `conditional_drivers=false`, `conditions=[]`,
  `condition_status=unconditional`, raw `condition_path` preserved,
  `condition_analysis.tautology=true`; verify-claim arms verified/contradicted. Probe
  and targeted tests confirm `1'b0?a:b`/`1'b1?a:b` metadata now matches r2.
- **P2-4 B06 consumers/delta** — closed. `resolve_target` resolves constant ids via
  `constant_node` (`query_provenance.py:1368-1372`); `verification._verify_constant_driver`
  verifies query-local CONST drivers; `paths._constant_path_info` handles constant
  endpoints; `whole_target._override_fact_nodes` projects override edges through
  `bit_driver_facts` so `shift_only` whole `top.y` is now `["1'b0"]` count/driver_count
  1 conflict none (no stale `top.a`). Test covers verify claim verified, paths
  `1'b0 -> top.yshl[0]` found hop1, evidence, out-of-result-width `[]`, whole-bus
  shift pin; targeted tests pass and independent probe confirmed.
- **P2-5 B08** — closed in implementation/tests except one vacuous slice smoke test
  (P2-2 below). `_find_loads`/`_collect_all_loads`/static-slice recursion converted
  to iterative generator trampoline (`_run_value_gen`, `_find_loads_gen`,
  `_collect_all_loads_gen`, `_collect_static_slice_loads_gen`); longchain test now
  asserts exact order/distances/condition contract/repeat dict equality at
  100/200/400, exact counts 501/1001, 501 fanout, A06b probe retained, paths
  truncation visible. Independent probe with a correctly-named 500-stage slice chain
  (`slice_chain.s0`) returns ok=true count=501 no unknown for loads and fanout (so
  implementation is iterative-sound even though the new test queries the wrong module
  name — see P2-2).
- **P2-6 matrix gaps** — closed. Golden mem row now explicitly asserts no
  query_unknown on row and mem item, precision unknown/dynamic true; snapshot tests add
  explicit null legacy, missing entry/key malformed, fresh class/generate
  authoritative; `test_p158_9_2_snapshot_surface.py` fresh `instance_parameters` key
  assertion; B06 verify/paths/evidence/out-of-width; B21 packed metadata; B05 tautology/
  conditional/verify arms.
- **core-except / fingerprint / CRAP cleanup** — `whole_target._override_fact_nodes`
  silent `except Exception` removed; `bit_driver_facts` inputs explicit (behavior
  unchanged on valid fixtures); static5 log `core-except: PASS (39 core files)`.
  `graph_sha` unchanged `8343bebc3304`; `query_sha` recaptured in
  `tools/graph_fingerprint_baseline.json` with documented rationale (B05 unconditional
  `condition_analysis.tautology` false→true only; graph_sha neutral) and
  `check_graph_fingerprint.py --check` independently PASS at HEAD; `scanner 2527/10
  allowed/0 new` independently PASS; CRAP/lint/mypy/line budget PASS in static5.
- **Cleanup refactor `29cb9ac2`** — split `paths_cmd`/`verification.verify_driver`/
  `trace_common._collect_override_facts`/`signal_traversal` CC hotspots; targeted 33
  P224 tests + 58 re-pin/contract tests pass on final tree; no behavior change found
  (q7/control/target ordering checked: `_q7_contract_claim` already requires ok/nodes,
  so moved dtarget-unknown check is equivalent).
- **Re-pins/claims/logs** — P223 deferred invariants/Q04/P218/P197.13/top-params/
  longchain re-pins intact; C-266 claims P0=0/P1=0/P2=6 closed, fingerprint rationale,
  scanner baseline 5 approved; broad log `/tmp/gate_p224_pytest3.log` sha
  `29dfc24c…` = 1150 passed/3 skipped (pre-final-cleanup, verified); final static log
  `/tmp/gate_p224_static5.log` sha `3fb63a41…` = All checks passed (verified:
  mypy/result-schema/core-except 39/fingerprint/scanner/line budget/plan rev237/ledger
  157); older failing static2/static3 logs predate the core-except/fingerprint fixes.

---

## P2 — small residuals before closure (docs/test-only; no behavior bug)

**P2-1 — `KNOWN_LIMITATIONS.md` still contains the stale P223 "Deferred to P224 (not
fixed)" bullets, contradicting the appended P224 Fixed section and card §16.**
The commit `d3ad3b76` restored the accidental 794k-line duplication from `452762a3`,
but net `docs/KNOWN_LIMITATIONS.md` still has the original P223 audit section
(`:903-911`) saying "**Deferred to P224 (not fixed; owner P224)**" with stale claims
(B01 `unknown_layout`, B04 `driver_count` stays `len(distinct)` until then, B08 ~500
raises error, B02 snapshot no symbol bodies), while a new appended section
(`:927-947`) says "**Fixed (P224)**" for all eight. Card §16 (`:1131-1132`) claims
"KNOWN_LIMITATIONS P223 audit moved B01/B03-B06/B08/B21/B02-snapshot to Fixed(P224)",
which is not true in the final file. Update the P223 bullets to fixed/point at the
P224 section (or remove the stale deferred block) so the doc has one truth; docs-only,
no behavior change.

**P2-2 — `test_500_stage_slice_chain_fanout_loads` is vacuous: it queries nonexistent
`top.s0` on a module named `slice_chain`.**
`sim/tests/regression/test_p224_longchain_iterative.py:83-100` generates
`module slice_chain(...)` but calls `loads top.s0` and `trace fanout top.s0`; at HEAD
both return `ok=false` / `E_SIGNAL_NOT_FOUND` (candidate `slice_chain.s0`), and the
assertions `count >= 0` / `"result" in fan` pass the error envelope, so the promised
500-stage static-slice loads/fanout smoke does not exercise loads/fanout traversal.
Independent probe with `slice_chain.s0` gives `ok=true`, loads count=501, fanout
count=501, no `query_unknown` (implementation itself is sound); fix the signal names
and assert `ok == true`, count 501, no `query_unknown`/error, repeat determinism.
Test-only fix; should be landed before full canonical/closure so the gate is real.
Also `test_500_and_1000_stage_fanin_and_loads` line ~59
`assert row["drivers"] == row["drivers"]` is a no-op tautology (P3).

---

## P3 — nits / bookkeeping

- `docs/INDEX.md:113` P224 row still "design r1; design review pending" (WIP row added
  at `:116`); `CURRENT_TODO.md` still P224 current/待做 — scheduler-owned closure
  update (as card §16 states) expected at P224 closure.
- `paths._constant_path_info` (`paths.py:364-386`) intercepts **existing** graph
  constant nodes as well as query-local ones and only checks depth-1 fanin; existing
  graph-constant transitive path behavior could narrow. Consider special-casing only
  constants not in graph (or delegating existing nodes to normal path search).
- Longchain 100/200/400 test asserts expected contract + repeat equality rather than
  comparing against a stored recursive reference dump; acceptable evidence with
  independent probes/broad gate, but wording in card §16 ("byte-identical") is slightly
  stronger than the stored assertion.
- `docs/dev/P224_DEFERRED_RESIDUALS.md:4` references checkpoint commit `823059e6`
  (object exists but not in current main first-parent log); harmless traceability nit.

---

## What is correct (summary)

- All six prior WIP P2s addressed in code/tests/docs except the two docs/test residuals
  above; no new P0/P1; no false-exact or wrong-driver regression observed.
- `graph_sha` neutral `8343bebc3304`; `query_sha` recapture documented with exact
  one-boolean rationale (B05 `condition_analysis.tautology=false→true` on
  `calc_chain.s5`) and baseline updated; fingerprint/scanner/core-except/CRAP/static
  PASS after final cleanup; broad 1150/3 verified before final cleanup; final-tree
  targeted P224 33 tests + re-pin/contract 58 tests pass.
- Docs/claims/contracts pack mostly complete and consistent (SEMANTIC_CONTRACTS Q04
  amendment matches `_literal_exact_count`; SNAPSHOT_SURFACE/USER_GUIDE/TESTING/
  CAPABILITIES/CLAIMS C-265/C-266/card status §16).
- Re-pins and red-first tests intact; cleanup refactors behavior-preserving on tested
  surfaces; no closure claimed (card says not closed; full canonical + closure review
  remain).

---

## Commands run (read-only; no repo edits, no full canonical)

```
git rev-parse HEAD; git log --oneline -8; git status --short
git diff 54977d77..HEAD --stat / --name-status
git show 20e64462 / d3ad3b76 / 452762a3 / 29cb9ac2 (code/test/docs scopes)
git diff 54977d77..f90ed7ad -- src/sv_query/... (whole_target, query_provenance,
  trace_common, paths, verification, signal_traversal)
git diff 54977d77..f90ed7ad -- docs/... tests/...
ls -lt /tmp/gate_p224*; shasum -a 256 logs
Inspect /tmp/gate_p224_pytest3.log (1150 passed/3 skipped, 29dfc24c…),
  /tmp/gate_p224_static5.log (All checks passed, 3fb63a41…; mypy/result-schema/
  core-except 39/fingerprint/scanner 2527-10-0/line budget/plan rev237/ledger 157)
PYTHONPATH=src python3 tools/check_graph_fingerprint.py --check → PASS 8343bebc3304
PYTHONPATH=src python3 tools/check_semantic_regex.py --json → ok true 2527/10/0
Targeted pytest on final tree:
  33 passed: test_p224_{const_ternary,shift_fill,scalar_bit_exact,concat_granularity,
    bit_ternary,dynamic_index,snapshot_params} + regression/test_p224_longchain_iterative
  58 passed: test_p223_driver_count_q04, test_p223_deferred_invariants,
    test_p218_b1_bit_semantics, test_p197_13_shift_direction,
    test_p223_top_params, test_p158_9_2_snapshot_surface, test_p200_13_claims_docs
Read-only probes:
  slice-chain 500 with correct signal slice_chain.s0 → loads/fanout ok true count 501
    no unknown (test queries top.s0 → E_SIGNAL_NOT_FOUND; vacuous assertion)
  KNOWN_LIMITATIONS current sections :903-911 Deferred vs :927-947 Fixed contradiction
  card §16 claims vs files; INDEX/CURRENT_TODO state
```

No implementation edits; no full canonical/gates run (per instruction).

---

## Readiness for full canonical closure

**READY WITH CAVEATS — fix P2-1/P2-2 (docs-only + test-only) first, then closure
sequence:**

1. Fix `KNOWN_LIMITATIONS.md` stale P223 deferred block (P2-1) and the
   `top.s0`→`slice_chain.s0` vacuous slice smoke test (P2-2), clean the no-op
   `drivers == drivers` assertion (P3-4); no product code change needed.
2. Scheduler-owned closure bookkeeping: `docs/INDEX.md` P224 row,
   `CURRENT_TODO.md`, P224 card CLOSED status/closure segment (gate/tree hashes, WIP
   history, residuals).
3. Freeze tree and run **full canonical** `bash tools/run_gates.sh` (`-p no:randomly`)
   + static gates per r2 §8; record log sha (the 1138/1150 broad runs are not the full
   canonical baseline; broad 1150 predates final cleanup).
4. Independent read-only closure review against frozen SHA (mandatory, AGENTS rule
   14), P0/P1=0; fix/re-review as needed; then implementation-side CLAIMS/PLAN/INDEX/
   CURRENT_TODO closure and final evidence record.

Do not claim P224 closed from this delta checkpoint.

## Explicitly unverified limits

- No full canonical (`bash tools/run_gates.sh`) or closure-gate run; broad 1150/3 was
  before final cleanup (29cb9ac2/f90ed7ad) as stated; final-tree verification is
  static5 PASS + targeted 33/58 tests + probes, not a full pytest rerun.
- Cleanup refactor `29cb9ac2` was reviewed by diff + targeted tests/spot probes; not
  every pre-existing test was re-run after cleanup (broad gate was before it).
- Paths/verify query-local CONST behavior was probed for B06 shift fill and tested in
  the new suite; existing-graph-constant transitive path behavior and mixed constant +
  bit-slice paths were not exhaustively enumerated.
- 500-stage slice-chain loads/fanout was probed with a generated single-module chain
  at correct signal; multi-module/generate/dynamic-index slice-chain scale was not
  exhaustively stressed.
- KNOWN_LIMITATIONS/P224 card/INDEX/CURRENT_TODO doc consistency was checked by grep
  and diffs; `check_docs --strict` passes in static5 despite the P2-1 contradiction
  (no automated check covers that sentence).
