# P215.3.2g — final docs-only closure addendum review

- **Reviewer / session**: independent read-only OpenCode MiniMax reviewer (`p215-3-2g-review`); no repo edits, no commit/push.
- **Model**: DeepSeek-Flash (MiniMax Token Plan; provider `minimax-cn-coding-plan`).
- **Target HEAD**: `49e1ba75d6cae5640458ea5961d69d0b88206547` (detached worktree; only pre-existing harness-injected `AGENTS.md` modification, no reviewer repo edits).
- **Review class**: docs-only closure addendum (no full canonical; code/test/tool frozen unchanged).
- **Docs-only commit**: `49e1ba75` = `docs(p215): close 3.2g and select P215.4c`; parent `ec8dd4c5`; touches exactly 9 paths, all docs/closure artifact:
  `CURRENT_TODO.md`, `PLAN.md`, `TESTING.md`, `docs/INDEX.md`, `docs/SIGNAL_GRAPH_SPEC.md`, `docs/dev/CLAIMS.md`, `docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md`, `docs/dev/PROCESS_LEDGER.jsonl`, `docs/validation/reviews/2026-12-17_ec8dd4c5_closure.md` (new, 129 lines).
- **Gate log hash**: `/tmp/gate_p215_3_2g_required3.log` sha256 `a1f27addf22a3d478de4c1126ef87360c63674de5150c2f62ca8616984fd240c` — **matches** (unchanged frozen-tree gate evidence).
- **Closure artifact hash**: `docs/validation/reviews/2026-12-17_ec8dd4c5_closure.md` sha256 `8b3c218cc2fa1c1311036256cce1020d2e0029c7d9f0ba2287c5ccd7c950a2bd` — **matches** the archived `/tmp/p215_3_2g_final_closure_review.md` verbatim (`cmp` identical) and is indexed in `docs/INDEX.md:315` with `8b3c218c…`.

## Code/test/tool unchanged proof

```text
git diff ec8dd4c5..49e1ba75 -- src sim/tests tools pyproject.toml .github
  -> empty (0 bytes)
git diff d298fa65..49e1ba75 -- src sim/tests tools | sha256sum
  -> 4e86771937e498645db56af3fb3fd7181158fcbaa3363b92c736339e67b52177  (matches frozen 4e867719…)
git diff d298fa65..ec8dd4c5 | sha256sum
  -> 1b489274dc8fbd90f346941c4bf4f64d860f18b81af04944d4e5c97e9acc2428  (frozen-tree full hash 1b489274…, unchanged)
git diff ec8dd4c5..49e1ba75 | sha256sum
  -> 538c14e26c01487733f29611600d477fb6f4074e5e3225f3a8db87d8a4bc626b  (docs-only delta)
```

Note on the requested “full hash 1b489274…”: `1b489274…` is the full diff `d298fa65..ec8dd4c5` of the reviewed frozen tree and remains the valid frozen-tree binding. The accumulated full diff `d298fa65..49e1ba75` is `fd00a21c236f3ea5ea75ce6f85e17e32bacb17da4d756807ada4e79e1cbe91a7` solely because this docs-only commit changes 8 docs files + adds the closure artifact; no code/test/tool byte changed.

## Verdict

**ready with caveats** — **P0=0 / P1=0 / P2=3** (all minor docs wording nits; no code/test/tool issue). The docs-only closure addendum is accepted; P215.3.2g is closed, and **P215.4c is correctly selected as the current leaf** with completed prerequisites and no parent/leaf status inconsistency.

## Findings

### P0
None.

### P1
None.

### P2 (non-blocking docs wording/consistency)

**P2-1 — `docs/INDEX.md:15` describes the 6 deselected cases as “pre-existing”.**
- It says `required gate 439 tests / 6 deselected pre-existing + static pass`, whereas the closure review, PLAN note, C-252, and card §13 correctly state **4 baseline-identical pre-existing failures + 2 passing params** (`top.g0`, `top.c0`) excluded only because `-k` excludes the whole parameterized function `test_non_direct_rhs_is_coarse_and_keeps_both_endpoints`. Optional docs-only wording correction; no hidden failure.

**P2-2 — `next` wording names parent `P215.4` instead of selected leaf `P215.4c`.**
- `docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md` §13 says `next: PLAN current item P215.4; P215.5/P215.6 follow`; `PLAN.md` current-main-task line says `先建 P215.4 task card`. The authoritative PLAN current item, active leaf, comment, CURRENT_TODO, INDEX and closure-artifact index row all correctly say **P215.4c** (with P215.4 parent `<进行中>`). Non-blocking wording nit; PLAN tree itself is correct.

**P2-3 — `TESTING.md` mirror baseline row not refreshed (pre-existing drift).**
- `TESTING.md:3` header is updated to P215.3.2g closed / required gate 439 + static / full canonical deferred; its quoted baseline table row remains the older 2026-12-16 P215.3.3c/3.3d snapshot (TESTING explicitly says INDEX is the single source of truth and the table is only a mirror). Optional docs-only refresh; INDEX baseline row is correctly updated (source/test size counts verified: 194 files/62,755 lines; 603 test files/89,901 lines; 196 SV/V fixtures).

## What is correct (verified)

- **Docs-only scope**: exactly 9 changed paths, all docs/artifact; `src`, `sim/tests`, `tools`, `pyproject.toml`, `.github` diff empty. No code/test/tool change since frozen tree `ec8dd4c5`; no re-freeze/full canonical required.
- **Gate / artifact binding**: gate log sha `a1f27add…` matches; closure artifact sha `8b3c218c…` matches and is verbatim archive; indexed in `docs/INDEX.md:315`; ledger has 57 events, 0 errors (seq 57 closure event, prev_hash chain valid).
- **C-252**: present in `docs/dev/CLAIMS.md:271`, status `verified`, evidence includes legacy producer deletion, `typed_applicability` sole producer, Step-0 census numbers, cache 5.22 / graph 79 / snapshot 1.0 + `p215.3.2g-v1`, fingerprint `02d725af5728`, stage 21, 25 tests, WIP/closure chain, gate sha `a1f27add…`, tree binding `4e867719…`/`1b489274…`, and residuals.
- **PLAN revision 43 structure** (`./svq-plan check` PASS; `./svq-plan status/audit --json` current=P215.4c, errors=[], stale=[]):
  - `P215.3.2g ... <已完成>` (leaves the historical review stamp `r42` like other completed items; `svq-plan audit` reports no stale active leaf).
  - `P215.4c ... [前置: P215.3.2e, P215.3.2f, P215.3.2g, P215.4a, P215.4b] [复核: r43] <待做>` is the **current leaf** (`active_leaves` contains P215.4c, not parent P215.4; `ready=true`), and all five prerequisites are independently confirmed `<已完成>` (`P215.3.2e`, `P215.3.2f`, `P215.3.2g`, `P215.4a`, `P215.4b`).
  - `P215.4 ... <进行中>` is the parent (not a leaf, not claimed complete); its children 4a/4b are `<已完成>` and 4c `<待做>` carries the remaining typed-first query scope.
  - `P215.3 ... <已完成>` and `P215.3.2 ... <已完成>`: all descendants are completed; no active leaf remains under either parent; `P215 root ... <进行中>` remains active for P215.4c/P215.5/P215.6.
  - `P215.5 ... [前置: P215.3.2g, P215.4] <待做>` (not ready because P215.4 parent/4c is incomplete) and `P215.6 ... [前置: P215.5] <待做>` remain dependency-intact; PLAN revision note explicitly documents the P215.4c structural correction and why parent P215.4 is not marked complete.
- **CURRENT_TODO**: no stale `438`-failed / quota / `尚未实现` / “P215.4 阻塞” text; updated to P215.3.2g CLOSED, current leaf P215.4c, parent P215.4 `<进行中>`, required gate 439/6 + static, cache 5.22 / graph 79, closure review verdict at `ec8dd4c5`.
- **Card**: header now `CLOSED as a PLAN item at ec8dd4c5`; §13 closure record added with gate sha `a1f27add…`, 439/6 (4 pre-existing failures + 2 passing params), static pass, fingerprint `02d725af5728`, versions 5.22/79/1.0 + `p215.3.2g-v1`, stage 21, closure artifact sha, tree binding, C-252 verified, residuals.
- **SIGNAL_GRAPH_SPEC**: `docs/SIGNAL_GRAPH_SPEC.md:207` now lists the 21-stage order with `typed_applicability` and no `slice_bits`, matching `tools/graph_fingerprint_baseline.json`.
- **INDEX**: baseline row records P215.3.2g closed/required gate/C-252/cache 5.22/graph 79; design card row says CLOSED at `ec8dd4c5`/current leaf P215.4c; closure artifact row indexed with sha; source/test sizes match actual counts.
- **Checks**: `tools/check_docs.py --strict` PASS; `tools/check_plan.py` PASS (1010 plan items); `./svq-plan check` PASS; `./svq-ledger check --base process-2026-12-15.3` PASS (57/0); `tools/check_privacy.py` PASS; `tools/check_agent_docs.py` PASS; `tools/check_stats_completeness.py` PASS.

## Residuals / next leaf

- **Current next leaf**: **P215.4c** — `typed-first query fallback removal: explicit unknown only`, status `<待做>`, prerequisites all completed; P215.4 parent remains `<进行中>` until 4c closes.
- **Residual ownership preserved**: P215.4 query/unknown recovery (concat remainder empty fanin, constant-ternary/unpacked-element/concat exact→coarse, task-formal/no-resolved-driver, non-applicable bit claims), P215.5 snapshot v2/re-save/stale-legacy refinement, P215.6 full canonical + GPGPU pinned smoke. Prior closure P2-3 optional refusal assertions and P2-2/P2-4 wording notes remain registered (not to be changed post-freeze without re-gating tests).

## Explicit docs consistency statement

The docs-only closure commit `49e1ba75` is **consistent with the frozen `ec8dd4c5` tree and with the PLAN restructure**: C-252 is `verified`, the closure artifact is archived verbatim and indexed, ledger is 57 events / 0 errors, PLAN revision 43 correctly closes P215.3.2g / marks P215.3 and P215.3.2 complete / keeps P215.4 parent `<进行中>` with new current leaf **P215.4c** carrying the exact prerequisite set `[P215.3.2e, P215.3.2f, P215.3.2g, P215.4a, P215.4b]`, and P215.5/P215.6 dependencies are intact. Only minor docs wording nits remain (P2-1..P2-3), none affects code, tests, gate evidence, or plan correctness. No full canonical was run or required for this docs-only addendum.

**Safe to accept the P215.3.2g final docs-only closure addendum at `49e1ba75`: yes (ready with caveats, P0=0/P1=0/P2=3 docs wording only).**
