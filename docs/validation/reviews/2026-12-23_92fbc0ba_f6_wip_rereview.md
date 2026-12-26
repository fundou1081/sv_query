# P215.6 F6 implementation — WIP delta re-review round 2

- Reviewer/session/model: independent read-only DevEco reviewer; P215.6-F6 WIP delta review; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `92fbc0babef843377713fc43542c7a174098afdd` (docs-only `055f2779`, from `57edea3d`).
- Prior review: `3056ea28` = NOT READY P0=0/P1=1/P2=6 (C-243/class_three conflict unresolved).
- WIP class: F6 endpoint-helper re-pins + C-243 claim reconciliation (F7–F9 and full canonical not in scope).
- Rule cards reviewed: P215.6 r2 §1 S1–S5/R1–R5 and §4 F6/A7; CLAIMS C-243; P215.4c typed-first; P215.3.2d class-3.
- Gate evidence: `/tmp/gate_p215_6_f6_main2.log` sha256 `1ef89b21cb61ec331b85e0e7f3c36dbe7f86b4016734b32bae4785e20313b7d2` (matches); **763 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`.
- Diff sha: `3056ea28..92fbc0ba` docs-only (CLAIMS/CARD/PLAN/INDEX/review); no source/test/tool change.
- Constraints honoured: no repo edits, no full canonical, clean env; only `/tmp` probes and this report.

## Verdict

**READY WITH CAVEATS** (P0=0, P1=0, P2=7). The prior P1 is closed: the scheduler chose Option A, the card F6 row records the old→new evidence, and the C-243 row now states that C-243 is dispatch-class authority and does not forbid materialized typed facts for port/always/ascending-literal destinations when a complete typed plan exists. The gate is unchanged at 763 + static 0. One documentation contradiction remains inside the C-243 row (the old “remain legacy/boundary” phrase is still present before the appended reconciliation); that is a P2 clarity/claim-review item, not an F6 blocker.

## P0 / P1

None. Prior P1 closed:

- `docs/dev/CLAIMS.md` C-243 now appends the P215.6 F6 Option A reconciliation: dispatch-class authority remains, typed facts are allowed when a complete typed plan exists, legacy is only the no-plan fallback.
- `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md:208` F6 row records “C-243 P2-4 reconciled (Option A …)” with the old→new re-pin evidence and no source/test revert.
- `test_class_three_negative_boundaries_and_option_a_takeover` passes under Option A; F6 targeted 32 passed; gate 763 passed + static 0.

## P2 findings

1. **C-243 is still internally contradictory.** The row retains the original phrase “explicit casts/negative literals/ports/always/ascending destinations, element-only destinations and parameterized repeat counts remain legacy/boundary” before the appended Option A reconciliation. Amend the original sentence (not just append) so a reader cannot read “ports/always/ascending remain legacy” as active claim text; record the independent claim re-review of the edited row.
2. **`_bit_edges` still excludes class-3 `typed_parent` edges.** `test_p215_3_2c_bus_fill_policy.py:36-44` requires `typed_applicability_parent`; class-3 typed edges use `typed_parent`. Either include both markers or document that 3_2c is class-2-only and keep separate class-3 coverage.
3. **`test_concat_lhs_stays_untyped` remains misnamed.** `test_p213_2_assign_endpoints.py:134-145` now asserts typed LHS bit edges and no aggregate; rename it to the typed LHS concat contract.
4. **3_2d still lacks a complete per-row old→new table.** Many bus/slice ids move to `b[0]`/`s1[0]`, but `top.cq`/`top.cqn` remain bus and `top.r[4]` becomes `driver_count=3`; add the row-by-row evidence (especially the 3-count case) so the re-pin is auditable.
5. **F5 typed-child coverage P2 remains.** `test_bit_select_truth` excludes typed single-bit children from the exact node set without a separate presence/count assertion.
6. **F4 residuals remain.** Audit-only `procedural_ir_error`, missing bit-mapping negative control, F4 re-pins not re-bucketed, no dedicated dataflow dedup control, post-pipeline interface bridge, `AssignmentExpr(lhs=root,rhs=root)` placeholder, and wrapper-passthrough `direct_copy` guard are unchanged.
7. **Residuals outside F6 remain.** `integer_width`/`advanced_sv_features` REG accounting, graph/query fingerprint delta, F3b `test_bit_bridge_cache`, scanner B6 (2546 vs 2717), c2 >105 s/F9, and the deferred `p198_10`/F8b remain. The 763-test gate is scoped, not full canonical.

## What is correct

- P1 is closed at the decision level: Option A is recorded in both CLAIMS and the acceptance card; no source/tests reverted to legacy; the class_three test passes.
- Gate: **763 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`; semantic-regex `new 0`; graph fingerprint `0c472271130e`; no skip/xfail additions.
- F6 focused **66 passed**; targeted class_three/helper set **32 passed**.
- The F6 re-pins remain directionally correct: typed edges selected by `dst_end is not None` + marker, `RangeRef("top.a", 3, 0)`, synthetic concat children skipped, LHS concat typed edges, class-3 bus/slice ids mostly exact bits.
- Docs-only delta: no production-source or test behavior change in this fix; the existing 763 gate remains valid.
- No P0/P1 regressions observed.

## Commands / probes executed

```text
git rev-parse HEAD                                             -> 92fbc0ba…
git diff --stat 3056ea28..92fbc0ba                             -> 6 docs files only
shasum -a 256 /tmp/gate_p215_6_f6_main2.log                    -> 1ef89b21… (matches)
python3 -m pytest test_class_three... test_p215_3_2c test_p213_2 -q -> 32 passed
grep new skip/xfail in delta                                   -> 0 (doc text only)
```

No full canonical was run. No repo files were modified.

## Next

- Amend the C-243 original sentence (P2-1) and add the pending P2 controls; no F6 re-work required.
- **F7 can start** under the 763-test gate; acceptance remains blocked by F7–F9, F3b, scanner B6/c2, p198_10/F8b, and full canonical.
