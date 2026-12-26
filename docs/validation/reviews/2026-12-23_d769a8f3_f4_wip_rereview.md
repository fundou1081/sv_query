# P215.6 F4 implementation — WIP delta re-review round 2

- Reviewer/session/model: independent read-only DevEco reviewer; P215.6-F4 WIP delta review; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `d769a8f3c2ea2e9cd32184adf71dd44f0d09749f` (fix `61f7049a`, cherry-picked from `886317d3`).
- Prior review: `d6c27b87` = NOT READY P0=0/P1=1/P2=8 (procedural IR attachment silently swallowed `build_expr` exceptions).
- WIP class: F4 delta only; F5–F9 and full canonical not in scope.
- Rule cards reviewed: P215.6 r2 §1 S1–S5/R1–R5 and §4 F4; AGENTS explicit-failure rules; P215.4c typed-first; P215.5 snapshot/IR.
- Gate evidence: `/tmp/gate_p215_6_f4_main10.log` sha256 `1ebec9fc78993539bd269e044252fb4526a0cc9f5d21377a5e6f9c9863307825` (matches); **627 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`.
- Diff sha: `d6c27b87..d769a8f3 -- src sim tools` = `a608ffcc0e94f26326e18b7c2251b63a067675f91a6b052be9ff42d805dbbbc9`; full = `019cd81c39984ddd1edcf0c20e8b1871a0318a6ffdc65e798a23baa9e21d1858`.
- Constraints honoured: no repo edits, no full canonical, clean env; only `/tmp` probes and this report.

## Verdict

**READY WITH CAVEATS** (P0=0, P1=0, P2=8). The prior P1 is closed, the new negative control passes, and the F4 gate is green at 627 passed + static 0. F5 can start. The remaining P2s are accounting/coverage/hardening items, not F4 blockers.

## P0 / P1

None. Prior P1 closed:

- `_attach_procedural_ir` now imports `build_expr` outside the `try` and catches only `(ValueError, TypeError)`, recording `procedural_ir_error="ir_build_failed"` + `procedural_ir_error_detail` and no `procedural_expr_root`; all other exceptions propagate (`always_extractor.py:94-110`).
- New negative control `test_procedural_ir_build_failure_is_explicit` monkeypatches `build_expr` to raise `ValueError` and asserts the marker exists and no root is attached; it passes.
- F4 focused: **91 passed / 2 failed**, the 2 being the explicitly deferred `p198_10` ascending tests (F8b). Gate: **627 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`; no skip/xfail added.

## P2 findings

1. **The new IR error marker is audit-only, not query-visible.** `procedural_ir_error` is written to `edge.extra` but no consumer reads it. A failed IR build may still fall through to `legacy_expression_mapping`/empty without a structured query unknown. Add a consumer/projection test (or explicitly document that the marker is the only required audit surface).
2. **`test_verify_consistency_snapshot` still lacks the bit-mapping negative control.** The F4 re-pin changes `bit_mapping` from unknown/0 to pass/checked>0 for a typed snapshot, while the legacy test above only checks `connection`. Add an untyped/pre-typed snapshot control that still returns `unknown` for `bit_mapping`.
3. **F4 re-pins are still not re-bucketed in the card.** `edge_case_driveload`, `instance_scope`, `verify_consistency_snapshot` and `p200_02` remain REG/probe rows while F4 re-pins them (`P215_6_END_TO_END_ACCEPTANCE.md:99,119,150,117`). Re-bucket to STALE/UPDATE/probe-verdict with old→new diffs.
4. **DataFlowGraph dedup has no dedicated 4-path/genfor control.** `dataflow.py:146-175` canonicalizes to the top parent and keeps the highest bit-node score; add a genfor 4-path positive and a distinct-bit-paths negative control.
5. **Interface bridge remains a post-pipeline pass.** `graph_builder.py:265-272` runs `bridge_interface_member_signals` after `pipeline.run()`; `stage_order` does not include it. Record it as an explicit post-pipeline stage or add a stage so fingerprint/order/typed coverage is auditable.
6. **Procedural `AssignmentExpr(lhs=root, rhs=root)` is a placeholder.** `expression_ir.py:122-135` stores the RHS as both lhs and rhs for `proc:` assignments. Snapshot roundtrip passes, but consumers must not treat `lhs` as a real destination; document or build a real LHS.
7. **`attach_alias_contracts` marks `wrapper_passthrough` as `direct_copy=True` without a conditional/coarse guard.** Add a conditional/width-mismatch wrapper/alias control so it cannot become false-exact.
8. **Residuals remain.** `integer_width`/`advanced_sv_features` are still REG in the card; the `graph_sha`/`query_sha` delta (`1f7575…`/`7222f1…`→`0c4722…`/`c6d40f…`) lacks an enumerated graph diff; F3b `test_bit_bridge_cache` still fails; scanner B6 (2546 vs 2717), the c2 >105 s hang/F9, and the deferred `p198_10` (F8b) remain. The F4 gate excludes `p198_10`; record that deferral in F4/F8b evidence.

## What is correct

- P1 fix is precise: only expected `ValueError`/`TypeError` degrade with an explicit marker; unexpected exceptions propagate.
- Negative control is real (monkeypatched `build_expr`), not a re-pin.
- F4 focused **91 passed**; the only 2 failures are the deferred `p198_10` tests (F8b).
- Gate **627 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`; mypy/docs/command-surface/fingerprint/CRAP/lint/line-budget/plan/ledger green; semantic `new 0`; no skip/xfail.
- Parity comment now correctly enumerates `79→87→89`; the previous P2 is closed.
- Prior F4 contracts remain green (4a/4c/4d + snapshot v2 + p200_09) and the source delta touches only three files.
- No P0/P1 regressions observed.

## Commands / probes executed

```text
git rev-parse HEAD                                             -> d769a8f3…
git diff --stat d6c27b87..d769a8f3 -- src sim tools             -> 3 files, 31+/9-
git diff d6c27b87..d769a8f3 -- src sim tools | shasum -a 256   -> a608ffcc… (matches)
shasum -a 256 /tmp/gate_p215_6_f4_main10.log                   -> 1ebec9fc… (matches)
python3 -m pytest test_p200_02_bit_layout test_integer_width test_advanced_sv_features -q -> 27 passed
python3 -m pytest <F4 focused set> -q                          -> 91 passed, 2 failed (p198_10 only)
grep new skip/xfail in delta                                   -> 0
```

No full canonical was run. No repo files were modified.

## Next

- **F5 can start.** Keep the 627-test gate as the working gate and carry the P2s above.
- Before acceptance/closure: F5–F9, F7 re-pins, F3b, scanner B6, c2/F9, p198_10/F8b, full canonical + static. No “177 → 0” claim yet.
