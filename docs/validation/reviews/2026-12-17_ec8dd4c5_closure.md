# P215.3.2g — independent frozen-tree closure review

- **Reviewer / session**: independent read-only OpenCode MiniMax reviewer (`p215-3-2g-review`); no repo edits, no commit/push.
- **Model**: DeepSeek-Flash (MiniMax Token Plan; provider `minimax-cn-coding-plan`).
- **Target HEAD**: `ec8dd4c539c78e9394c5a286bd39f77a1912d08e` (`opencode/p215-3-2g-review`).
- **Closure class**: final frozen-tree closure review (targeted tests + static no-pytest gate only; full canonical deferred to P215.6 per user instruction — **not run**).
- **Gate log hash**: `/tmp/gate_p215_3_2g_required3.log` sha256 `a1f27addf22a3d478de4c1126ef87360c63674de5150c2f62ca8616984fd240c` — **matches**.
- **Tree binding**: `git diff d298fa65..ec8dd4c5 -- src sim/tests tools` sha256 `4e86771937e498645db56af3fb3fd7181158fcbaa3363b92c736339e67b52177`; full diff sha256 `1b489274dc8fbd90f346941c4bf4f64d860f18b81af04944d4e5c97e9acc2428` — **both match**.
- **Semantic Rule Card reviewed**: yes — design r2 at `d298fa65` (folded re-review P2s): edge taxonomy §2.0, decision table §2.1, I1–I10 / N-G1..N-G9, executed census §3.2a, closure criteria C1–C10.

## Verdict

**ready with caveats** — **P0=0 / P1=0 / P2=4** (all non-blocking; docs-only closure bookkeeping remains). P215.3.2g is **safe to close as a PLAN item** at `ec8dd4c5` once the docs-only closure steps below are done. No code/test/tool change is required.

## Findings

### P0
None.

### P1
None. All prior WIP P1/P2 items are closed or explicitly registered:
- WIP round 1 (`819dd979`, P0=0/P1=0/P2=8) P2-1..P2-8 are disposed by `a4e3f07d` (card census/§3.2a, unknown-claim test, fixtures, strict Z1, concat-remainder registration, `SVQ_BIT_BRIDGE` docs/CLI, C-197/C-211 cleanup).
- WIP round 2 (`a4e3f07d`, P0=0/P1=0/P2=1) optional P2-A remains an optional test-strength item, not a blocker.

### P2 (non-blocking)

**P2-1 — Docs-only closure/status bookkeeping is still pending (expected pre-closure state).**
- `CURRENT_TODO.md:6,8,14` still says "尚未实现代码/测试", records the earlier 438-passed/1-failed gate blocker and quota interruption; stale versus `ec8dd4c5`.
- Design card header still says "design r2, pre-implementation / No source/test/tool/PLAN/CLAIMS/INDEX edit exists", and there is no §13 closure section yet (implementation record ends at §12).
- `PLAN.md` revision 42 still has P215.3.2g `<进行中>` / current item P215.3.2g; `docs/INDEX.md:78` and baseline row, `TESTING.md:3` and baseline table, and `CURRENT_TODO.md` still describe WIP.
- No `C-252` in `docs/dev/CLAIMS.md` (last claim is C-251); no closure ledger event (ledger currently 56 events).
- Fix in docs-only closure (list below); no source edit needed.

**P2-2 — Active graph spec stage list is stale.**
- `docs/SIGNAL_GRAPH_SPEC.md:207` lists `slice_bits` and omits `typed_applicability` in the GraphBuilder stage sequence (while the prose says "21 Stage"). The actual order is 21 stages: `... bit_nodes -> typed_applicability -> array_elements ...` with no `slice_bits` (matches `tools/graph_fingerprint_baseline.json`). Update docs-only; no code issue.

**P2-3 — Optional test-strength note (carried P2-A): new refusal fixtures assert census-green, not direct refusal/coarse-only.**
- The added `paramrep` / `unknown_width` / `missing_driver` / `taskformal` tests in `test_p215_3_2g_legacy_deletion.py` assert `_unmarked_synthesized_bits == set()` and `_assert_census_green`, but do not directly assert `compile_edge(...) is None/[]` plus a coarse DRIVER edge. Independent probes confirm they are genuinely refused (0 typed, plan `None`, one coarse DRIVER edge each), so the rows are non-vacuous. Optional hardening only; if tests are touched after freeze, re-freeze and re-run the required gate.

**P2-4 — Evidence/wording nits (informational).**
- `sim/tests/unit/test_p215_3_2d_constant_repeat.py` comments (~734, 800, 871) still call the deleted constant-ternary per-bit `1'b1` identities "fabricate/fabrication", whereas card §3.2a correctly classifies them as value-correct **exact→coarse/unknown** behavior changes owned by P215.4. Non-semantic comment wording; optional docs-only/card already authoritative (do not edit tests without re-gate).
- The required gate log's 6 deselected cases are 4 baseline-identical pre-existing failures (`test_pure_bus_port_connection_stays_coarse`, `test_non_direct_rhs_is_coarse_and_keeps_both_endpoints[top.f0]`, `[top.f1]`, `test_ascending_part_select_bit_fanin_drops_duplicate_aggregate`) plus 2 **passing** params (`[top.g0]`, `[top.c0]`) excluded because `-k` excludes the whole parameterized function. No new failure is hidden; phrase the closure artifact accurately.

## What is correct (independently verified)

- **Legacy DRIVER producer fully removed (root-cause deletion, no second authority):**
  - `bit_expansion.py` no longer contains `expand_slice_bit_nodes`, `_add_driver`, `_ensure_bit`, `_bus_bit`, `_slice_bit`, `_whole_multidim_packed_*`, the DRIVER bridge branch, or removed imports (`re`, `is_conditional_branch`, `get_resolved_driver`, `signal_packed_dims`, `has_typed_parent_marker`).
  - `typed_bit_layout.py` deleted; `endpoint_compiler.apply_endpoint_graph` deleted; the `slice_bits` stage and its token in `packed_member_layout.requires` removed; stage order is 21.
  - `src` has zero references to removed symbols (`expand_slice_bit_nodes|_add_driver|_bus_bit|_slice_bit|typed_bit_layout|layout_resolved_edges|expand_slice_and_typed|apply_endpoint_graph|SVQ_TYPED_DRIVER|slice_bits` — only comments/negative-test tokens/docs history remain).
- **Single synthesized producer / preserved passes:**
  - `typed_applicability` remains the only synthesized DRIVER bit producer (`apply_typed_applicability` over `compile_edge`, marked children).
  - `create_hierarchical_bit_nodes` is structural only (no DRIVER); `expand_bus_conn_bit_bridges` and `synthesize_missing_bit_bridges` are CONNECTION-only (`EdgeKind.CONNECTION` hard-coded; DRIVER-only groups skipped), so `SVQ_BIT_BRIDGE=one|full` cannot re-enable a DRIVER producer (verified test F-G-BRIDGE-FULL).
  - Explicit RTL select edges remain legitimate unmarked carriers and are distinguished from synthesized legacy bits (taxonomy tests F-G-EXPLICIT-BIT/SLICE, `_unmarked_synthesized_bits` plan-carrier carve-out, N-G9).
- **Census / non-applicable shapes / query safety:**
  - At HEAD, DRIVER identity counts reconcile with the stated census (prompt numbers are distinct `(src,dst)` identities; edge-record totals differ only where multiple edges share a pair): `golden_mini` 155 pairs (189 DRIVER records) unchanged; `scheduler_minimal` 256 pairs / 256 records (264→256 pre→post); `scope_contract` 86 pairs (88 DRIVER records) unchanged (design's earlier "8 legacy bits" corrected to 0); `generate_forms` 10/10 unchanged; unary `~slice` 1 coarse only (pre-change 4 unmarked legacy per-bit + 1 coarse = 5 per WIP report).
  - `_assert_census_green` now enforces strict Z1 equality (`actual == planned`), Z2 no marked child beside refusal, and Z3/Z4 zero unmarked synthesized DRIVER bit edges on named corpora + fixtures. New suite 25 tests.
  - Non-applicable fixtures (`multidim`, `element`, `dynamic`, `concat`, `cast`, `paramrep`, `unknown_width`, `missing_driver`, `taskformal`) keep coarse only; independent probes: each of paramrep/unknown-width/taskformal has 0 typed edges, `compile_edge == None`, one coarse DRIVER edge. Concat remainder empty fanin cannot verify (`test_p2_7...`). No false verified observed.
  - Stale snapshot guard: `TYPED_APPLICABILITY_AUTHORITY = "p215.3.2g-v1"`; any pre-g/absent authority loads `legacy_typed_applicability=True`; `_legacy_typed_applicability_claim_unknown` now fails closed on any bit-level DRIVER claim (bit node with `parent`, or non-bit node driven by a parented bit via DRIVER), regardless of typed marker; non-legacy control verifies (`test_p2_4...` non-vacuous). Fresh `p215.3.2g-v1` stays fresh. (Over-unknown on stale snapshots is accepted fail-closed behavior; P215.5 owns v2.)
- **Step-0 enumeration / graph baseline recapture:**
  - Old vs new `scheduler_minimal.json` exact diff: summary nodes 326→318, edges 536→528, SIGNAL 258→250, DRIVER 264→256; every other kind unchanged. Removed nodes exactly 8 `Scheduler_minimal.Listbuffer_dut.buf_q[0][0..7]`; removed edges exactly 8 DRIVER `data_in[k] -> buf_q[0][k]` (`continuous`, empty condition/expression). Zero added nodes/edges, zero changed properties. Raw diff 4 insertions / 252 deletions (formatting identical). Coarse `data_in -> buf_q[0]` retained; matches card §12 / §3.2a NA9 unpacked-element exact→coarse row owned by P215.4. `graph_snapshot.py verify` exit 0 with zero diff. No unexplained delta.
- **Versions / cache / snapshot / fingerprint:**
  - `CACHE_VERSION = "5.22"`, `GRAPH_SEMANTICS_VERSION = "79"`, `SNAPSHOT_VERSION = "1.0"`, authority `p215.3.2g-v1`; `tools/graph_fingerprint_baseline.json` has 21 stages and fingerprint `02d725af5728`; tests assert the bumped versions and old-cache rejection (graph semantics 77/78 rejected, 79 accepted).
- **WIP closure / test integrity / boundaries:**
  - No `skip`/`xfail` added; no assertions removed or weakened without documented adaptation; test changes correspond to card-authorized behavior changes (constant-ternary coarse literals, concat coarse segments/empty remainder fanin, struct-member dead parallel producer removal, explicit carrier retention, deletion of stale `SVQ_TYPED_DRIVER` scaffolding). P2-1 scope row corrected in card; §3.2a enumerates deleted identities.
  - C-197/C-211 in `docs/dev/CLAIMS.md` are consistent: they no longer cite deleted `typed_bit_layout.py` as current evidence; C-197 points to `typed_applicability.py` / `endpoint_compiler.py` / rewritten `test_p212_3_bit_layout.py`; C-211 carries a historical deletion note.
  - Scope boundaries intact: no P215.4 query fallback/provenance redesign, no P215.5 snapshot v2/re-save/golden refresh, no P215.6 full canonical/GPGPU smoke implementation; residuals (task-formal/no-resolved-driver, concat remainder lift, constant-ternary/unpacked-element/concat exact→coarse recovery, stale-legacy over-unknown refinement, snapshot v2) are registered to P215.4/P215.5/P215.6.

## Commands / results

```text
git rev-parse HEAD -> ec8dd4c539c78e9394c5a286bd39f77a1912d08e
git status --porcelain -> only pre-existing harness-injected " M AGENTS.md"
  (git diff HEAD -- . ':(exclude)AGENTS.md' -> empty; no reviewer repo edits)

sha256sum /tmp/gate_p215_3_2g_required3.log
  -> a1f27addf22a3d478de4c1126ef87360c63674de5150c2f62ca8616984fd240c (matches)
git diff d298fa65..ec8dd4c5 -- src sim/tests tools | sha256sum
  -> 4e86771937e498645db56af3fb3fd7181158fcbaa3363b92c736339e67b52177 (matches)
git diff d298fa65..ec8dd4c5 | sha256sum
  -> 1b489274dc8fbd90f346941c4bf4f64d860f18b81af04944d4e5c97e9acc2428 (matches)
Gate log content: 439 passed, 6 deselected, PYTEST_EXIT:0; static no-pytest gate all pass, STATIC_EXIT:0
  (mypy coverage, result-schema, docs strict, semantic regex, CRAP, PLAN check, ledger 56/0, fingerprint 02d725af5728)

Independent targeted runs (clean env, PYTHONDONTWRITEBYTECODE=1, PYTHONPATH=$PWD/src,
/Users/fundou/miniconda3/bin/python3 -m pytest ... -p no:randomly -p no:cacheprovider):
  test_p215_3_2g_legacy_deletion.py -> 25 passed
  sim/tests/regression/test_graph_baseline.py -> 10 passed
  12 adapted/regression files (3.2f, p212_3, p212_4, p194_2a, p204_7_1, p204_7_4,
    p212_2, p213_2, p213_3, p214_3, p215_3_2e, p215_3_3c; pre-existing reds excluded)
    -> 168 passed, 5 deselected
  test_p215_3_2d_constant_repeat.py + test_p198_4_concat_layout.py (ascending excluded)
    -> 49 passed, 1 deselected
  p215_2_3/2_5/2_6/2_drivers, p215_3_3_layout_authority, p213_4_endpoint_fallback,
    p200_01_claim_authority -> 47 passed
  pre-existing red probes at HEAD: 4 failed, 2 passed
    (pure_bus_port_connection_stays_coarse; non_direct_rhs[f0], [f1]; ascending_part_select)
    matches archived WIP baseline-identical proof on e06cc9d6.

Independent probes:
  DRIVER pair/record census at HEAD:
    golden_mini 155 pairs / 189 records; scheduler_minimal 256/256;
    scope_contract 86/88; generate_forms 10/10; unary 1/1 (coarse only)
  scheduler baseline JSON diff: 8 nodes removed (buf_q[0][k]), 8 DRIVER edges removed
    (data_in[k]->buf_q[0][k]), 0 added/changed; summary 326/536 -> 318/528
  tools/graph_snapshot.py verify --snapshot .../scheduler_minimal.json --filelist ...
    -> exit 0, zero node/edge/attribute diff
  tools/check_graph_fingerprint.py --check -> PASS (02d725af5728)
  tools/check_docs.py --strict -> PASS; ./svq-plan check -> PASS (revision 42, current P215.3.2g);
  ./svq-ledger check --base process-2026-12-15.3 -> 56 events, 0 errors;
  tools/check_semantic_regex.py -> no new hits; tools/check_crap.py --base d298fa65 -> PASS
  refusal probes (paramrep/unknown_width/taskformal) -> 0 typed, plan None, 1 coarse DRIVER each
  stale snapshot probe: f-v2 / absent authority -> legacy_typed_applicability=True and
    bit node layout unknown True; fresh g-v1 authority -> legacy False
```

## Docs-only closure follow-up (scheduler/implementer; not edited by this review)

1. Archive this review verbatim as `docs/validation/reviews/2026-12-17_ec8dd4c5_closure.md` and add it to `docs/INDEX.md` with its sha256.
2. Add **C-252** to `docs/dev/CLAIMS.md` (`code/test`, `verified`) with: legacy DRIVER producer deletion (`expand_slice_bit_nodes`/helpers/DRIVER bridge/dead `typed_bit_layout`/`slice_bits` stage+requires), `typed_applicability` sole synthesized producer, explicit-RTL carrier taxonomy, census results (golden 155, scheduler 264→256 DRIVER pairs/8 unpacked-element removals, scope_contract 86 pairs/0 legacy bits, generate_forms 10, unary 5→1), cache 5.22 / graph 79 / snapshot 1.0 + `p215.3.2g-v1`, fingerprint `02d725af5728`, stage 21, 25 new tests, required gate 439 passed/6 deselected baseline-identical + static pass (log `/tmp/gate_p215_3_2g_required3.log` sha256 `a1f27add…`), tree hashes `4e867719…` / `1b489274…`, WIP round1/round2 and closure verdict, residuals and full-canonical deferral.
3. Update design card `docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md`: header status to CLOSED at `ec8dd4c5`, add §13 closure record (gate-log hash, tree hashes, versions/fingerprint, required gate 439/6, P0=0/P1=0/P2=4, closure verdict, residual ownership).
4. `PLAN.md`: mark P215.3.2g `已完成`; move current item to **P215.4** (preconditions now satisfied; P215.5 remains blocked on P215.4/P215.3.2g), bump revision via `./svq-plan begin-update` → stamp → `./svq-plan check`.
5. Update `docs/INDEX.md`, `TESTING.md`, `CURRENT_TODO.md` (remove stale quota/438-failed/"尚未实现" text): P215.3.2g closed, next P215.4, versions 5.22/79/1.0, required gate 439 + static, full canonical deferred to P215.6; also fix `docs/SIGNAL_GRAPH_SPEC.md:207` stage list to 21 stages with `typed_applicability` and without `slice_bits`.
6. Append a process-ledger closure event (next seq 57) with artifact path/hash, verdict, P0=0/P1=0/P2=4, and gate/tree evidence; ensure `./svq-ledger check` passes.
7. Keep residuals registered: P215.4 (non-applicable bit recovery/query unknown, concat remainder empty fanin, constant-ternary/unpacked-element/concat exact→coarse, task-formal, no-resolved-driver), P215.5 (snapshot v2 / re-save / stale-legacy over-unknown refinement), P215.6 (full canonical + GPGPU pinned smoke), plus optional test-strength P2-3 and comment/spec wording P2-2/P2-4.
8. This is docs-only closure. Do **not** modify `src/`, `sim/tests/`, or `tools/`; if any such change is made, re-freeze at the new SHA, re-run the required gate, and obtain a final addendum review per RELEASE_DISCIPLINE.

## Safe-to-close statement

**Safe to close P215.3.2g as a PLAN item** at `ec8dd4c5`: P0=0, P1=0, the required targeted/static gate evidence is bound by matching gate-log and tree hashes, the legacy DRIVER producer is fully deleted, `typed_applicability` is the sole synthesized producer with explicit-RTL carriers distinguished, non-applicable shapes remain coarse/explicit unknown with no false verified, the stale-snapshot guard fails closed, the scheduler_minimal baseline recapture is fully explained (8 expected unpacked-element copies only), and versions/cache/fingerprint are correct. Remaining work is docs-only closure bookkeeping (P2-1..P2-4); full canonical and GPGPU smoke remain deferred to P215.6 per the incremental-series instruction.
