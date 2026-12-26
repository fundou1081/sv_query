# P215.6 F1 implementation — WIP delta re-review round 2

- Reviewer/session/model: independent read-only DevEco reviewer; P215.6-F1 WIP delta review; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `feec7a2f2d59c395e7283da8ed31daf88d4c91e4` (fix commit `35a3985b`, cherry-picked).
- Prior review: `6a8a442d` = NOT READY P0=0/P1=3/P2=9.
- WIP class: F1 typed-bit production + typed-first query; F2–F9 and full canonical not in scope.
- Rule cards reviewed: P215.6 r2 §1 S1–S5 / R1–R5 and §4 F1; P215 root §5; P215.5 snapshot/IR; P215.3.2g single-producer.
- Gate evidence: `/tmp/gate_p215_6_f1_main5.log` sha256 `ca13224b5d9a0c86320cca4353cd85350de380b22ca47639945083abd9b3c961` (matches); 255 passed, `PYTEST_EXIT:0`, `STATIC_EXIT:0`.
- Delta diff sha: `6a8a442d..feec7a2f -- src sim tools` = `b0d310fd72c3c0115725f71b47763cbc9a5b3bfc7751221b0fc66734de6ff0e7`; full = `7a6c442a850d52352667f841f6d72bfdede474de85f1bce423c3cbeec9fbfa23`.
- Constraints honoured: no repo edits, no full canonical, clean env; only `/tmp` probes and this report.

## Verdict

**READY WITH CAVEATS** (P0=0, P1=0, P2=8). All three prior P1s are closed and independently verified. F1 can advance to F7 baseline work and the full canonical gate, but the F1 WIP is not an acceptance closure: several P2 accounting/coverage gaps remain, and the 2 control counts are now F7-owned rather than F1 contract proof.

## P0

None.

## P1

None. Prior P1-1..P1-3 are closed:

1. **P1-1 add_suffix guard restored.** `test_expr_bit_mapping.py:150-161` now asserts `"top.ta" not in ids` and `ids == {"top.ta[1]"}`; the source fix in `signal.py`/`signal_traversal.py` keeps single-bit concat loads per-bit and promotes the whole bus only when the source feeds >=2 materialized concat children. `legacy_expression_mapping` is explicitly accepted by the scheduler as the Add-unsupported kind. This is a source fix, not a test-only re-pin.
2. **P1-2 dangling-alias coverage restored.** `test_p194_5i_depth_alias.py:52-65` restores a real dangling `stray[31:0]` fixture and asserts depth1 skips it; the separate driven-alias test asserts the canonicalized `gray_out[31:0]` has a driver. The original regression premise is preserved.
3. **P1-3 parity controls owned and gated.** `test_p215_2_6_parity.py:54-82` records the F7 deltas `79→87` (bound) and `22→38` (struct tags) with per-kind justification and the `_assert_dispositioned` negative control. The parity file is now in `/tmp/gate_p215_6_f1.sh`; the gate log is 255 passed, static 0.

## P2 findings

1. **REG accounting not re-bucketed.** `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md:145` still counts `integer_width` as REG 1, and `:140` still counts `advanced_sv_features` as REG 1, although both were re-pinned as ruled/typed-width updates. Re-bucket them (STALE/UPDATE) and reconcile REG 102 before acceptance C-5.
2. **Stage-order / fingerprint delta lacks an enumerated graph diff.** `typed_applicability` moves after `packed_member_layout`; `tools/graph_fingerprint_baseline.json` changes `68843dc2…`→`aaed1ef753f3`. The stage move is documented in PLAN, but the baseline refresh should carry the old→new node/edge delta, not just the new hash. `test_p204_7_1` still expects 21 and fails (known F7).
3. **Broadened COARSE compile eligibility needs controls.** `endpoint_compiler.py:314-327` now compiles COARSE `direct_copy` edges when refs are non-dynamic. Existing F1/parity controls pass, but there is no dedicated width-mismatch, multi-driver, or partial-select direct-copy control. Add them or narrow the predicate.
4. **Concat promotion helpers need dedup/perf controls.** `_promote_concat_bus_loads` (`signal.py:63-81`) can append a parent already present in `nodes` without dedup; `_structural_concat_child_covers` (`signal_traversal.py:1072-1085`) scans all graph nodes for each qualifying edge (O(N²)). Add a duplicate-parent/probe test and record the performance impact, especially with the unresolved `p191_2` c2 hang.
5. **New authority paths still lack focused tests.** `_res_binary`/`constant_bits`/`_with_constants`, `materialize_expression_facts`, `_climb_member_bit` (hard-coded 8-level climb), dynamic-element traversal, and concat promotion are covered mainly by re-pinned existing tests. Add positive/negative controls for constant folding (`x&0`, `x|1`, `x^1`), nested-member climb, and the single-vs-multi concat promotion boundary.
6. **Stale test name remains.** `test_expr_bit_mapping.py:107` is still named `test_missing_bits_keep_bus_fallback` while asserting exact bits and no unknown. Rename it to the exact-bits contract; no semantic issue.
7. **Semantic scanner delta remains open for acceptance.** F1 is clean (`new 0`; 2546 findings = 2536 known + 10 allowed; baseline 2617), but r2 B6 (2546 vs CLAIMS 2717) is still unproven. This is an acceptance blocker, not an F1 regression.
8. **F1 gate remains scoped; c2 hang unresolved.** The gate now covers 22 files / 255 tests, not full canonical. `p191_2` c2 is still >105 s (F9/B7) and must be diagnosed before E; do not treat the F1 gate as canonical.

## What is correct

- All three prior P1s are genuinely closed; no test-only re-pin remains for add_suffix or p194_5i.
- The add_suffix fix is in the shared query traversal, not a test-local suffix/size special case; the single-bit vs multi-child promotion is explicit and documented.
- p194_5i retains a real dangling alias as a negative control and adds a separate driven-alias positive case; coverage is better than before.
- Parity deltas are owned by F7, included in the required gate, and carry per-kind counts plus the `_assert_dispositioned` negative control.
- F1 focused / gate: **255 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`; mypy/docs/command-surface/fingerprint/CRAP/lint/line-budget/plan/ledger green; semantic-regex `new 0`.
- Snapshot/IR contracts remain green: `test_p215_5_snapshot_v2.py` + `test_p200_09_snapshot_json.py` = 26 passed.
- Scale/scope: no new skip/xfail/allowlist; the 2g single-producer census (25 passed) and scope matrix (19 passed) remain in the gate.
- No P0 regressions observed; targeted add_suffix + p194_5i + parity + snapshot tests = all pass (8 targeted P1 tests + 26 snapshot).

## Commands / probes executed

```text
git rev-parse HEAD                                             -> feec7a2f…
git diff --stat 6a8a442d..feec7a2f                             -> 10 files, 214+/74-
git diff 6a8a442d..feec7a2f -- src sim tools | shasum -a 256   -> b0d310fd72c3…
shasum -a 256 /tmp/gate_p215_6_f1_main5.log                    -> ca13224b… (matches)
python3 -m pytest test_expr_bit_mapping::test_add_suffix_bits test_p194_5i_depth_alias test_p215_2_6_parity -q
                                                               -> 8 passed
python3 -m pytest test_p215_5_snapshot_v2.py test_p200_09_snapshot_json.py -q
                                                               -> 26 passed
SVQ_WORKTREE=/tmp/svq_p215_6_review bash /tmp/gate_p215_6_f1.sh
                                                               -> static section PASS / STATIC_EXIT:0 (log: 255 passed)
```

No full canonical was run. No repo files were modified.

## Next

- Proceed to F7 baseline re-pin (including `p215_2_6_parity` ownership and the stage-order/fingerprint diff), then full canonical E.
- Keep F2–F4/F9 moving in parallel; F1 WIP is clear, but acceptance remains blocked by B6/B7, the P2 accounting gaps, and the final canonical/static run on the frozen tree.
- Require the P2 controls above before F1 is marked “F1 accepted”; none are P0/P1 blockers to starting F2–F4.
