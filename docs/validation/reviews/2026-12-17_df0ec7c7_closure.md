# P215.3.2e final frozen-tree closure review (both milestones)

- **Reviewer**: DevEco Code `deveco/DeepSeek-V4.1-Flash-1017`; model `DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `df0ec7c777cff08281eb14e3f8bdf78543f7f774` (clean detached worktree).
- **Review class**: **closure** (P215.3.2e parent item; 3.2e-1 + 3.2e-2). Not a full-canonical gate — deferred to P215.6 per the incremental-series instruction.
- **Required gate log**: `/tmp/gate_p215_3_2e_2_required2.log` sha256 `20edcb1fb843204bbf5ebc3171b160a5e6189089410a90747d7e410eae5dbf93` — **verified**. Log: 290 required tests passed; static no-pytest gate `All checks passed!` / `STATIC_EXIT:0`; iteration markers PASS; line budget PASS (2682); graph fingerprint PASS `3210c995c545`.
- **Tree binding** (all match): 3.2e-2 code/test/tool `e85b568b..df0ec7c7` = `073984aa…`, full = `b74ca0c4…`; overall P215.3.2e `1dbea5b9..df0ec7c7` code/test/tool = `eb359cd3…`, full = `7a5935fa…`.
- **Rule Card reviewed**: yes (design r2 §3/§4/§8; 3.2e-1 + 3.2e-2 rows; P215.2.6 disposition invariant).

## Verdict

**ready with caveats — P215.3.2e is safe to close as a PLAN item.** P0=0 / P1=0. Both milestones' root-cause mechanisms are correct, all prior P1s are closed, versions/fingerprint are consistent, and the only remaining P2s are docs-only/registered residuals. Closure requires the docs-only steps below (C-250, card §16 + task-formal residual, PLAN switch to P215.3.2f, INDEX/TESTING/CURRENT_TODO, artifact/ledger); no code/test/tool change.

## Findings

### P0 / P1
None.

### P2 (caveats, close/register in the docs-only closure)
1. **Task-formal residual (docs-only).** F-TASK-OUT is implemented as the always call-site destination (`top.b=(7,0)`); the pipeline does not model task formal-argument/output nodes (`top.i`/`top.o` do not exist). This is stated in `apply_subroutine_layouts`/tests but is **not yet in the design card/CLAIMS** — record it as an explicit residual (design row F-TASK-OUT is not a formal-node layout).
2. **Conservative legacy snapshot policy (accepted).** Marker-less legacy DRIVER edges without `resolved_driver` force unknown for all such claims, including whole copies (card §14). Accepted per §8.1; `procedural_layout_authority` stale-snapshot guard verified (`_legacy_procedural_claim_unknown`). Owned by P215.4/P215.5 for broader stats/re-save.
3. **Pre-existing non-3.2e ruff debt.** The specific `ValueDriver` F821 is **removed** by `df0ec7c7` (dead `ParameterReplacer` class, no references, ruff passes); other pre-existing `ruff check src` errors are unrelated and not part of the project gate. Note in the closure record if ruff is ever added.

## What is correct

- **3.2e-1 (closed, C-249 verified)**: select-aware element layout `q[0][0]=(7,0)`/`m[0][1]=(7,0)`/`p[0]` COARSE with parent chains, no fabricated bits; single `apply_ref_layout` writer + read-only later passes; per-leaf metadata + `packed_dims=0` round-trip; element/expression markers with consuming stale guard.
- **3.2e-2**: function return packed/signed/scalar/unknown `(7,0)/(0,0)/None`; formal layout; F-GEN-FUNC resolves generate **if/for/case** to canonical `top.g.f`/`top.g[0].f` with semantic return (probe); always-selected parent chain; struct member layout + DriverRef re-sync; class-property semantic `(7,0)`/real+string `None`, duplicate syntax writer deleted, two-build idempotent; manual always/function/struct DriverRefs migrated to `from_node_fact`.
- **W-P1-1 fixed**: `_refresh_return_edge` attaches the return DriverRef, rebinds via `EndpointBinder.bind_edge`, and restores the original disposition on failure; probes show `top.f->top.y`, `top.u.f->top.u.y`, `m_usercall.f->m_usercall.y` all with `src_end/dst_end` set; parity invariant passes; A-SELECTED/S-MEMBER/task fixtures show 0 disposition violations.
- **Markers/versions**: `element/expression/procedural` markers present; cache `5.19` / graph `76` / snapshot `1.0`; fingerprint unchanged `3210c995c545`; baseline/`is_signed` diffs honored; stale procedural/function/class claims forced unknown on marker-less payloads.
- **No test weakening/skip/xfail**; the parity expectation adaptation (bound 57→58) is a legitimate correction and still enforces "bound ⇒ endpoints; unsupported ⇒ no partial endpoints".
- **Boundaries preserved**: P215.4 (query fallback), P215.5 (snapshot v2), P215.3.2f/g (legacy producer deletion) untouched; changed src files are slice-2 only; `df0ec7c7` is a verified dead-code deletion.

## Commands / results (targeted/static; no full canonical)

```
git rev-parse HEAD                         -> df0ec7c7… (clean)
shasum gate log                            -> 20edcb1f… (match)
git diff … | sha256 (3.2e-2 / overall)     -> 073984aa…/b74ca0c4… ; eb359cd3…/7a5935fa…
pytest 3.2e-1+3.2e-2+parity                -> 63 passed
pytest 3.3a/b/c/d + function_expression    -> 86 passed
pytest 3.2b/c/d + 4a/4b + snapshot + class -> 111 passed
check_graph_fingerprint.py --check         -> PASS (3210c995c545)
versions                                   -> 5.19 / 76 / 1.0
check_docs/check_semantic_regex/svq-plan/svq-ledger -> PASS (43 events, 0 errors)
ruff subroutine_expander.py                -> All checks passed (F821 removed)
probes: F-GEN-FUNC if/for/case; function endpoints; disposition invariant (0 violations);
        class property semantic/unknown; element widths; stale procedural claim unknown
```

## Docs-only follow-up (required to close P215.3.2e as a PLAN item)
1. **CLAIMS**: add **C-250** (P215.3.2e-2 / full item) with cache 5.19/graph 76/snapshot 1.0, fingerprint, gate log sha `20edcb1f…`, diff hashes, WIP history (5b27f99f NOT READY P1=1 → 205a475d WIP READY P0=0/P1=0/P2=1, df0ec7c7 cleanup), residual list (task-formal; conservative legacy policy), status `verified`.
2. **Card** `P215_3_2E_CLASS4_LAYOUT.md`: add §16 "milestone 3.2e-2 / parent closure" (gate/target/hashes/artifacts; F-TASK-OUT residual; safe-to-close).
3. **PLAN**: mark `P215.3.2e <已完成>` and switch `current item` to `P215.3.2f`; run `./svq-plan begin-update/stamp/check` (revision bump, r-stamps). `P215.3.2f` prerequisite (`P215.3.2e`) is then satisfied; `P215.3.2g`/`P215.4` remain blocked downstream.
4. **INDEX / TESTING / CURRENT_TODO**: update P215.3.2e to closed, index this closure artifact, fix any "closure pending" text, note the task-formal residual.
5. **Ledger/artifact**: archive the closure review under `docs/validation/reviews/`, record `./svq-ledger record-review --review-class closure … --p2 3`.
6. Confirm no code/test/tool change in the docs-only commit (code/test/tool hash must remain `eb359cd3…`).

## Safe-to-close statement

**P215.3.2e is safe to close as a PLAN item** at `df0ec7c7`: both milestones are implemented and reviewed, the required 290-test/static gate passes on the bound tree, all P1s are closed, and the remaining P2s are docs-only/registered residuals. **`P215.3.2f` remains blocked until the docs-only closure actually marks `P215.3.2e` complete and switches the current item**; `P215.3.2g` and `P215.4` remain blocked downstream. Full canonical remains deferred to P215.6; this review does not replace it.
