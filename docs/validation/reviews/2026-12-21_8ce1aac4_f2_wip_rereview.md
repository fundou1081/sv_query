# P215.6 F2 implementation — WIP delta re-review round 2

- Reviewer/session/model: independent read-only DevEco reviewer; P215.6-F2 WIP delta review; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `8ce1aac48eb028da3b3e78ff16e7918a80735175` (fixes `8ce36143`/`8ce1aac4`).
- Prior review: `c15cbe9d` = NOT READY P0=1/P1=1/P2=8 (5 P215.4c + 2 P215.4a/4d reds outside the gate).
- WIP class: F2a confidence, F2b D7 COMPLETE re-pins, F2c port-ternary/dynamic-write; F3–F9 and full canonical not in scope.
- Rule cards reviewed: P215.6 r2 §1 S1–S5/R1–R5 and §4 F2a–c; P215.4c typed-first exactness; P215.4f D7; P215.5 snapshot/IR; P215.3.2g single producer.
- Gate evidence: `/tmp/gate_p215_6_f2_main4.log` sha256 `34548a9c74041d2b934b4275a3b704fe907645b127069de3034a2928663e0205` (matches); 448 passed, `PYTEST_EXIT:0`, `STATIC_EXIT:0`.
- Diff sha: `c15cbe9d..8ce1aac4 -- src sim tools` = `1c91e9e25c0647ad9f89631e7b2a4b7aeb9b5744073a70e28dc8b045b5a9b7ac`; full = `a55d24e308d76c1d7b01f1f52975cfeffb2976d9364cbbce4c04b8b35d5324f4`.
- Constraints honoured: no repo edits, no full canonical, clean env; only `/tmp` probes and this report.

## Verdict

**READY WITH CAVEATS** (P0=0, P1=0, P2=9). Both prior blockers are closed and independently verified. The gate now includes P215.4a/c/d and is green at 448 passed / static 0. F2 can advance to F3; acceptance/closure is still not claimed (full canonical, F3–F9, F7 re-pins and the P2s below remain).

## P0 / P1

None. Prior closure verified:

- **P0-1 (P215.4c) closed.** `test_p215_4c_typed_first_query.py` now passes in the combined 119-test run of 4a/4c/4d (`5 failed` before → **0 failed**). Unknown absorption, `query_unknown`, `uncertain` confidence, empty exact drivers, `driver_count=0`, and `unresolved_layout` child resolution are restored. Source: `query_provenance.unknown_forces_uncertain`, unknown-layout child guard; `endpoint_compiler._materializable_ir` now refuses non-structural ops (no fabricated destination bits).
- **P1-1 (P215.4a/4d) closed.** `test_p215_4a_query_provenance` and `test_p215_4d_phase0a/0b/1/2/3` pass in the same 119-test run. `_typed_parent_source_facts` now projects only scalar declared port buses (`whole_target._scalar_bus_with_driver`), so the extra `top.u.y` parent is no longer injected; conservative/depth-1 expectations hold.
- **Gate validity.** `/tmp/gate_p215_6_f1.sh` now includes 4a/4c/4d; log 448 passed + static 0. The previous 329-test gate did not cover the 7 reds; this one does.

## P2 findings

1. **Empty-result re-pins omit the unknown assertion.** `test_p198_5_cli_session_parity.py:33-38` changes the shift bit fanin from count 1 to count 0/`drivers=[]` and `test_p212_4_bit_parity.py:40-44` changes fanout to `set()`, but neither asserts `query_unknown`/precision. The comment says “explicit unknown”; add the assertion so an accidental silent empty result cannot pass.
2. **F1 exactness re-pins are now superseded by P215.4c.** `test_bit_precision.py` and `test_expr_bit_mapping.py` revert F1’s exact `{s[3],a[3],b[3]}`/no-unknown expectations to `{s[3]}` + `legacy_expression_mapping`, and `test_p198_5`/`p212_4` revert to empty. This is contract-correct under P215.4c, but it means the earlier F1 WIP “exactness” acceptance evidence is stale; record the supersession in the F1 closure/PLAN, not only in test comments.
3. **D7 condition/DPI/macro rows remain unreconciled.** `test_trace_function_call.py` still expects `function_call=True`/`precision='unknown'` for `if (f(a))`, DPI, macro, interface-condition and package-condition calls (lines 154-172, 204-205, 267-289, 307-308). Either these calls are non-COMPLETE (assert `call_completeness` per row) or D7 is incompletely applied. The module docstring (`:1-7`) also still says all calls are marked unknown.
4. **Port-ternary `direct_copy=True` needs a negative control.** `port_ternary.py:127-148` attaches `ResolvedDriver(... direct_copy=True, condition=cond ...)`; F2c passes, but confirm `_precision_allows_compile` cannot turn a conditional port-ternary into an unconditional exact bit edge. Add a condition/exactness assertion.
5. **M3 scalar-bus restriction needs a documented control.** `whole_target._scalar_bus_with_driver` now restricts parent projection to scalar declared port buses. This fixes 4a/4d, but confirm vector/multidim bus parents are intentionally not projected and that genuine parent-bus facts are not under-reported.
6. **Fingerprint baseline changed again without an enumerated delta.** `tools/graph_fingerprint_baseline.json` moves `aaed1ef753f3`→`1f7575e252bf` after the materialization change. The gate passes, but the F1/F2 evidence should carry the old→new node/edge delta; `test_p204_7_1` still expects 21 and remains a known F7 red.
7. **Scalar const dedup still keys by value only.** `signal_traversal._dedup_scalar_constants` collapses same-value const nodes regardless of assignment/condition. Probe: two conditional `q=1'b0` assignments yield one `1'b0` with combined condition `(a)||(b)`. If intended, add a test that distinct same-value assignments are intentionally merged; otherwise key by assignment identity.
8. **F1 P2s remain open.** `integer_width`/`advanced_sv_features` are still counted REG in `P215_6_END_TO_END_ACCEPTANCE.md:140,145`; broadened COARSE `direct_copy` compile, concat promotion dedup/perf, scanner B6 (2546 vs 2717), and the c2 >105 s hang remain.
9. **Gate is still scoped, not canonical.** 448 passed covers the F1/F2 + 4a/c/d required set, not full canonical; F3 baseline is 10 failed/57 passed and untouched. Do not infer acceptance from this gate.

## What is correct

- P215.4c authority is restored: unknown absorption and confidence are explicit again; non-structural expressions no longer materialize destination bits; source bits are not fabricated.
- P215.4a/4d parent projection is constrained to scalar declared port buses; the 7 prior reds are green in the expanded gate.
- F2 focused remains **74 passed** (complex_conditions, advanced_grammar, complex_sequential, case_multi_branch_v2, function_call, compact, marking, dynamic provenance, trace_batch, port_ternary).
- Gate: **448 passed**, `PYTEST_EXIT:0`, `STATIC_EXIT:0`; mypy/docs/command-surface/fingerprint/CRAP/lint/line-budget/plan/ledger green; semantic regex `new 0`; no test skip/xfail added.
- Independent checks: 4a/4c/4d = **119 passed**; 4b/4e/4f + snapshot/v2 + p200_09 + 2g + scope = **144 passed**; snapshot/IR contracts intact.
- D7 re-pins align with P215.4f; port-ternary/dynamic-write F2c changes remain consistent.
- No P0/P1 regressions observed in the expanded gate.

## Commands / probes executed

```text
git rev-parse HEAD                                             -> 8ce1aac4…
git diff --stat c15cbe9d..8ce1aac4                             -> 14 files, 242+/82-
git diff c15cbe9d..8ce1aac4 -- src sim tools | shasum -a 256   -> 1c91e9e2… (matches)
shasum -a 256 /tmp/gate_p215_6_f2_main4.log                    -> 34548a9c… (matches)
python3 -m pytest test_p215_4a test_p215_4c test_p215_4d_phase0a/0b/1/2/3 -q -> 119 passed
python3 -m pytest <F2 focused 10-file set> -q                  -> 74 passed
python3 -m pytest test_p215_4b test_p215_4e test_p215_4f test_p215_5_snapshot_v2 test_p200_09_snapshot_json test_p215_3_2g test_p211_scope -q -> 144 passed
grep new skip/xfail in fix diff                                -> 0
```

No full canonical was run. No repo files were modified.

## Next

- **F3 can start** (baseline 10 failed/57 passed unchanged), with the P2s above carried as F7/F1 residuals.
- Keep the expanded 448-test gate as the working gate; add the P215.4a/c/d suites to the final acceptance evidence.
- Before acceptance/closure: full canonical + static, F7 re-pins, scanner B6, c2 hang/F9, and the P2 controls above. No “177 → 0” claim yet.
