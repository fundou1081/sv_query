# P215.3.2g — WIP delta re-review (round 2)

- **Reviewer**: independent read-only worker `deveco-code/p215-3-2g-wip-rereview`; no repo edits, no commit/push.
- **Model**: DeepSeek-V4.1-Flash-1017
- **Target HEAD**: `a4e3f07d` (parent `2e57bafc`); clean detached worktree.
- **Review class**: **WIP delta** (targeted/static only; full canonical deferred to P215.6).
- **Delta**: `819dd979..a4e3f07d` — tests/docs/CLI-help only; the only `src/` change is `cli/_registry.py` help text. No core semantic/version code changed.
- **Prior WIP round 1**: READY WITH CAVEATS P0=0/P1=0/P2=8 at `819dd979` (artifact `/tmp/p215_3_2g_wip_review.md`, archived verbatim as `docs/validation/reviews/2026-12-17_819dd979_wip.md`).

## Verdict: **ready with caveats** (WIP acceptable)

**P0=0, P1=0, P2=1 (optional test-strength note).** All eight prior P2s are closed or registered in this delta. No new P0/P1, no test weakening, no skip/xfail, versions/fingerprint unchanged. Remaining work is scheduler-owned docs bookkeeping (C-197/C-211).

---

## Prior P2 disposition (verified in delta)

| Prior | Status | Evidence |
|---|---|---|
| P2-1 scope_contract "8 legacy bits" | **closed** | Card §0/§3.2/row corrected to "0 legacy bits, 88→88 DRIVER"; confirmed pristine==HEAD 88 DRIVER. |
| P2-2 "fabricated" mislabel | **closed** | New §3.2a enumerates each deleted identity as exact→coarse/unknown, owner P215.4. |
| P2-3 census enumeration gap | **closed** | §3.2a lists scheduler element (8), constant-ternary arm, concat per-bit/remainder, unary (4); notes old L3 "ternary emits nothing" superseded. |
| P2-4 deleted-bit claim unknown test | **closed** | `test_p2_4_n_g3_deleted_element_bit_claim_is_unknown_not_verified` + fresh control asserting the same graph *would* verify (non-vacuous). |
| P2-5 missing fixtures | **closed** | Added F-G-NONAPP-PARAMREP / UNKNOWN-WIDTH / MISSING-DRIVER / TASKFORMAL; N-G3 folded into P2-4. Probed: all genuinely non-applicable (0 typed, empty plan, 1 coarse DRIVER). |
| P2-6 strict Z1 | **closed** | `_assert_census_green` now asserts `actual == planned` (catches extra marked identities). |
| P2-7 concat remainder empty fanin | **closed** | R3 registration + `test_p2_7_concat_remainder_empty_fanin_cannot_verify`. |
| P2-8 docs/`SVQ_BIT_BRIDGE` | **closed** | `_registry.py` help + `KNOWN_LIMITATIONS.md` now CONNECTION-only; 3.2f test renamed to `test_f_typed_disabled_emits_no_synthesized_driver_bits`. |

## Findings

### P2-A (optional) — P2-5 fixture assertions are census-green only, not explicit-refusal
The new PARAMREP/UNKNOWN-WIDTH/TASKFORMAL tests assert `_unmarked_synthesized_bits == set()` and census green, but not an explicit `compile_edge in (None, [])` / coarse-only assertion. Probes confirm they are genuinely refused today (0 typed, empty plan, 1 coarse DRIVER edge), so the rows are non-vacuous; adding the direct refusal assertion would harden them against a future accidental takeover. Non-blocking for WIP.

### Remaining (scheduler-owned, not a finding)
`docs/dev/CLAIMS.md:216` (C-197) and `:230` (C-211) still cite the deleted `typed_bit_layout.py` as an artifact path. Correctly left out of this commit; the scheduler owns CLAIMS bookkeeping before closure.

## What is correct (verified)

- Delta scope is clean: no core `src` change beyond CLI help; no version/semantic drift.
- Versions unchanged and correct: `CACHE_VERSION 5.22`, `GRAPH_SEMANTICS_VERSION 79`, `SNAPSHOT_VERSION 1.0`, `TYPED_APPLICABILITY_AUTHORITY p215.3.2g-v1`.
- Fingerprint `check_graph_fingerprint --check` → **PASS (02d725af5728)**.
- New 3.2g suite **25/25 pass**; no `skip`/`xfail` introduced; no assertions removed or weakened (the p198_4 `pairs` rewrite is behavior-equivalent; p215_3_2f rename only).
- `test_p215_3_2g_legacy_deletion.py` + adapted files: 154 pass, with only the already-proven pre-existing red `test_p198_4::test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` (`{top.a[4]} == {top.a[5]}`, baseline-identical at `e06cc9d6` from round 1).
- Static gates: `check_docs --strict` PASS, `svq-plan check` PASS, `check_semantic_regex` no new hits, `ruff` clean.
- Boundaries intact: no P215.4/5/6 changes; task-formal/no-resolved-driver/GPGPU remain residuals; `SVQ_BIT_BRIDGE` documented CONNECTION-only.

## Commands / results (PYTHONPATH pinned to the reviewed worktree)

```text
git rev-parse HEAD -> a4e3f07d ; clean
pytest test_p215_3_2g_legacy_deletion.py -> 25 passed
pytest 3.2g + 3.2f + p198_4 + p215_3_2d + 3.2e + p212_3 + p214_3 -> 154 passed, 1 pre-existing fail
versions: CACHE 5.22 / GRAPH 79 / SNAPSHOT 1.0 / authority p215.3.2g-v1
check_graph_fingerprint --check -> PASS (02d725af5728)
check_docs --strict / svq-plan check / check_semantic_regex / ruff -> PASS
probe paramrep/unknown-width/taskformal -> 0 typed, plan empty, 1 coarse DRIVER (non-vacuous)
git diff delta src -> only cli/_registry.py (help)
```

## Merge recommendation

**Proceed as WIP / merge acceptable for the series.** All prior P2s are closed or registered; no P0/P1. Before the frozen-tree closure review, only the scheduler-owned CLAIMS C-197/C-211 `typed_bit_layout` references remain (plus optionally hardening the P2-5 fixtures with explicit refusal assertions). Full canonical stays deferred to P215.6.
