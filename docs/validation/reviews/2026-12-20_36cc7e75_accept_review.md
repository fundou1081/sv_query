# P215.6 acceptance/triage — independent read-only review

- Reviewer/session/model: independent read-only DevEco reviewer; current session; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `36cc7e756e809d66052e8f8f1ecc1e8b2a791512` (detached worktree `/tmp/svq_p215_6_review`; docs-only commit on top of triage base `c3eb65d3`, source identical).
- Artifact reviewed: `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md` r1 (413 lines) + `/tmp/gate_p215_6_full1.log` (`sha256 bbed88e516699335663ab758b96456c38a5ee8116906fe7473d17743bbf044bb`; 177 failed / 4287 passed / 126 deselected / 35 subtests, stopped before static gates).
- Constraints honoured: clean env, no full canonical, no repo edits (only `/tmp/p215_6_probe.sv` and this report written).

## Verdict

**READY WITH CAVEATS for starting F1/F3/F4 source fixes; NOT READY for acceptance/closure.**

The triage is directionally sound and the headline arithmetic is exact, but it contains one likely misclassified hang/perf failure, one wrong re-pin direction on a security-scanner count, one silent acceptance-contract change, and two fix-grouping/owner defects. These are P1 design/procedure defects: implementation of producer fixes may start in parallel, but the card needs an r2 before F5–F7 re-pins, final canonical acceptance, or closure.

P0 = 0. P1 = 5. P2 = 10.

## What is correct

- 177 reconciles exactly: per-file matrix 76 rows, sum 177; buckets REG 102 / STALE 40 / UPDATE 31 / ENV 1 / KNOWN 3 = 177. Per-file failure counts match the log exactly (verified programmatically).
- Representative REGs are credible: `test_packed_struct` (7 empty bridge sets), `test_trace_function_call` (precision `bus` vs `unknown`, `function_call` False), `test_memory_bit_precision` (absent `top.mem[1][3]`), `test_complex_conditions` (`low` vs `high`).
- Representative STALE/UPDATE calls are credible: `test_concat_truth` 2→18 is typed per-bit expansion (16 bit + 2 aggregate); `test_p215_3_2c`/`_3_2d` helpers filter `dst_end/src_end is None`; `test_clock_reset_truth` driver count 3→11 is typed expansion.
- No skip/xfail/weakening is proposed as a closure mechanism; F5–F7 are the only re-pins; known reds are scheduled for source fix (F8).
- Acceptance A, B, C (probes), D1–D3 greps, D4 and graph-fingerprint are already green at this tree: scope matrix 19 passed / 0 xfail / 0 skip; snapshot tests 26 passed; CLI signed/zero/truncation probes exact; forbidden-symbol grep 0 hits; fingerprint PASS `68843dc2fe7f`.
- The log sha cited by the card is correct.

## P1 findings (block r2 / final acceptance)

### P1-1 `p191_2` c2 is not an ENV failure; it reproduces as a >105 s hang on a tiny corpus
- Card: `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md:113`, `:185`, `:203` (ENV, "re-run with larger timeout").
- Reproduced at HEAD: `run_cli.py drivers p187_mmu_top.u_mmu.lsu_dtlb_ppn_o --filelist docs/validation/p187_cva6_2026-11-19/fl_c2_parent.f --json` did not finish in 105 s (also killed at the tool's 120 s limit). The corpus is 16 files / 2.1 MB; the test allows 120 s.
- Required action: reclassify as REG (performance/hang) pending one controlled diagnosis; do **not** normalise by enlarging the timeout. If it is a graph-build blow-up after typed expansion, it is a closure blocker and needs a source fix or an explicit, user-approved performance budget. F9 must not be "env re-run" only.

### P1-2 Scanner-count re-pin direction is wrong / unaccounted loss of 169 findings
- Card: `:110`, `:180` ("expected 2717 (pinned)"), `:201` (F7).
- At HEAD the scanner reports **2548** findings (2538 known + 10 allowed); baseline file holds 2617 known entries; CLAIMS C-104/C-135/C-225/C-246 all say 2717. The card's table places `2717 (pinned)` under "Expected (post-P215)", which would misdirect F7 to restore/pin 2717.
- Required action: prove whether 2717→2548 is intentional removal of scanner coverage/findings or a scanner-scope regression; record file/kind delta. Then update CLAIMS and the test to the proven value (currently 2548), or restore the missing findings. A security/discipline scanner count must not be re-pinned without an explained delta.

### P1-3 Acceptance row C silently changes the root §5 C contract
- Root: `docs/dev/P215_ROOT_TYPED_REPLACEMENT.md:110-112` (`signed extension iy[7] -> ia[2]`; `truncation iy[2] -> ia[2]`).
- Card: `P215_6_END_TO_END_ACCEPTANCE.md:289-305` uses a 4-bit `sia` and expects `iy[7] -> sia[3]`; truncation is tested as `it[2] -> ua[2]`. The arithmetic is correct for the new probe, but the acceptance expectation no longer matches truth source §5 and no approval/correction is recorded.
- Required action: either use a 3-bit signed `ia` so `iy[7] -> ia[2]` matches the root exactly, or record an explicit root-wording correction (PLAN/CLAIMS + user/scheduler approval). Also add the root-required CLI literal/repeat probe; delegating it to `test_p215_3_2d` is not a CLI bit-layout probe (`:304-305`).

### P1-4 F1/F2 split the same `function_call` root cause and mis-own the confidence cluster
- Card: F1 at `:195` contains `p194_5a`, `dynamic_provenance`, `marking`; F2 at `:196` contains `function_call(5)` and is owned by "producer src".
- `test_p194_5a_compact`, `test_dynamic_provenance_serialization`, `test_p204_7_3_marking_pass` and `test_trace_function_call` are one missing-marking root cause; splitting them across F1/F2 violates the single-mechanism rule (AGENTS.md §3.16) and invites duplicate fixes.
- Separately, the 9 `test_complex_conditions` failures plus `advanced_grammar`/`complex_sequential` are query-confidence failures rooted in `src/sv_query/trace/core/query/signal.py:73-76` (`precision == "bit"` + bus/constant driver → `low`), not "producer src". F2's owner is wrong.
- Required action: regroup all `function_call`/provenance failures into one query/marking batch; create a separate query-confidence batch owned by query; keep producer marking separate.

### P1-5 Architecture acceptance is grep-only; B2/A9 is resolvable now and must be recorded
- Card D1/D3: `:310-315`; B2/A9: `:244-248`, `:374-375`.
- D1 (`! grep EdgeKind.DRIVER bit_expansion.py`) only proves a string is absent, not that every synthesized DRIVER bit edge has a single producer. D3 only greps that `apply_typed_applicability` exists. Neither proves root §5 D "endpoint compiler is the only bit producer".
- A9 is in fact already resolved by P215.3.2g: decision-table rows 9/12 and the retained table (`docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md:285`, `:288`, `:379-381`) explicitly retain CONNECTION/structural paths and forbid a DRIVER emitter. The card cites "rows 9/10/12"; row 10 is explicit RTL, not those helpers. Minor citation error, substantive interpretation correct.
- Required action: amend D1 wording to "no bit_expansion DRIVER emitter" with the 2g row 9/12 citation; replace/augment D3 with the executable census `sim/tests/unit/test_p215_3_2g_legacy_deletion.py` (e.g. `test_f_g_census_named_corpora`, `test_f_g_connection_bridge_stays_connection`, `test_f_g_non_applicable_shapes_are_coarse_only`) so the single-producer invariant is behaviourally checked. Scheduler must record the A9 scoping decision.

## P2 findings (fix in r2 or register)

1. **`test_p200_11` is over-classified as REG.** Card `:128`. The failure is the test's fake `Graph` lacking `get_node` (`sim/tests/unit/test_p200_11_control_dataflow.py:64-72`) while production `SignalGraph` has it (`models.py:698`). Bucket should be UPDATE (test stub), not REG.
2. **`p198_10` vs `p198_4` same fixture, different buckets.** Card `:112` (REG 2) and `:131` (KNOWN 1). Both assert `y0=a[2:5]` ascending mapping `y0[0]->a[5]`. `p198_4` is documented pre-existing (`P215_4D...:255`); `p198_10` was green at `f55fb94` (`docs/validation/reviews/2026-11-25_f55fb94.md:90`). Record that CLI-path distinction or the triage looks internally inconsistent.
3. **d2 "valid snapshots" row rationale is incomplete.** Card `:96`, `:184`. `test_snapshot_compare_valid_snapshots_still_json_ok` fails because `_graph_dict` writes `graph.to_dict()` without envelope `version` (`test_d2_run_json_failure.py:165-178`, `:221-231`), while `snapshot_schema.py:48-54` deliberately rejects a missing/unknown envelope. This is a stale fixture (UPDATE) only if the contract is confirmed; the card must preserve a true valid v1/v2 compare negative control and state the missing-envelope decision.
4. **`test_p215_3_2d class_three` hides a contract conflict.** Card `:95`, `:241` (A7). The test expects typed port/always/ascending literal destinations (`test_p215_3_2d_constant_repeat.py:321-325`), while CLAIMS C-243 says ports/always/ascending remain "legacy/boundary". A7 only checks the helper filter; it must also reconcile the port expectation with C-243 before re-pinning.
5. **F5 threshold re-pins risk weakening.** Card `:120`, `:150`, `:199`. Lowering strict-UART 20–60 nodes / >25% DRIVER and picorv32 node thresholds because of typed inflation is not a semantic invariant. Require typed-aware replacement invariants (e.g. DRIVER edge count unchanged; bit-node bounds) plus a negative control, not just new looser numbers.
6. **F3 owner for `bit_bridge_cache` is wrong.** Card `:197`. `test_bit_bridge_cache` is a cache/mode rebuild regression (`37,37 not >`), not "producer src"; assign cache/mode owner.
7. **F8 owner for `bit_parent` is wrong.** Card `:202`. `trace_lookup`/`trace_manifest` `exact` vs `bit_parent` is query/manifest resolution, not producer; split owner.
8. **`test_clock_reset_truth` wording is inaccurate.** Card `:98` says "CLOCK edges inflated"; the log shows CLOCK 2 unchanged and DRIVER 3→11. Fix the rationale (typed DRIVER expansion) so the re-pin evidence is defensible.
9. **Evidence log has no HEAD stamp.** Card `:22`, `:257-261`. The triage log contains no commit line; only the card asserts `c3eb65d3`. Final acceptance must bind `git rev-parse HEAD` + log sha in one artifact (the procedure already says this; the triage evidence itself cannot prove it).
10. **B4 static status is still unknown and is a closure dependency.** Card `:377`. I verified scanner/fingerprint/scope/snapshot/CLI/grep are green, but not mypy/docs/CRAP/lint. Do not treat A–D green as E-ready; final E needs the full static half on the frozen tree.

## Answers to the review questions

1. **Triage accuracy:** Mostly credible but **over-classified**. 177 and bucket sums are exact; top REG clusters (packed struct, memory, function-call, expression) are real. At least `p200_11` is a test-stub UPDATE, `p191_2` c2 is a reproducible hang (not ENV), and several starred probes (`instance_scope`, `p215_3_3a`, `verify_consistency`, `project_adaptation`, negative index) may flip. Expect REG closer to ~95 than 102. The `p198_10`/`p198_4` inconsistency is the clearest internal contradiction.
2. **Acceptance plan vs root §5 A–E:** All five rows are represented, but C does not match root's signed-extension example, C lacks a real CLI literal/repeat probe, D1/D3 are grep-only, and A9/B2 is left open despite 2g resolving it. Known-red policy is correct (source fix, no skip); no weakening is allowed in principle, but F5 thresholds need typed-aware invariants.
3. **Sufficient to start fixes?** Yes for F1/F3/F4 producer work **after** the F1/F2 regroup correction; no for F5–F7 re-pins and no for acceptance/closure. Fix order F1→F2/F3→F4→F8→F5/F6/F7→F9 is directionally right; add the P1-4 regroup and resolve A1–A6 probes first. F1 is too broad (17 groups across expression/member/const/memory/struct/alias/provenance) and needs a per-cluster owner/variant matrix per REPAIR_PLAYBOOK; B2/A9 is not a technical blocker to F1, only to D1 sign-off.
4. **Verdict:** ready with caveats; implementation gate open only for producer source fixes; acceptance/closure gate closed pending r2 + independent re-review.

## Commands and probes run (all read-only)

```text
shasum -a 256 /tmp/gate_p215_6_full1.log                         -> bbed88e5… (matches card)
matrix/bucket reconciliation script                               -> 177 / 76 files / REG102 STALE40 UPDATE31 ENV1 KNOWN3
python3 -m pytest sim/tests/unit/test_p211_scope_contract.py -q   -> 19 passed
python3 -m pytest test_p215_5_snapshot_v2.py test_p200_09_snapshot_json.py -q -> 26 passed
CLI probe: top.iy[7] -> top.sia[3]; ztop.zy[7] -> 1'b0; top.it[2] -> top.ua[2]
grep D1 (EdgeKind.DRIVER in bit_expansion.py)                     -> 0 hits
grep D2 (is_target_edge/target_cutover/SVQ_P214_LEGACY_ORACLE)    -> 0 hits
python3 tools/check_semantic_regex.py --json                      -> 2548 findings (2538 known + 10 allowed), ok=true; baseline 2617
python3 tools/check_graph_fingerprint.py --check                  -> PASS 68843dc2fe7f
p191_2 c2 CLI probe                                               -> did not finish in 105 s (tool killed at 120 s)
```

No repo files were modified.

## Implementation gate

- **Open:** F1/F3/F4 producer/source fixes, provided F1/F2 are regrouped (function_call/provenance together; confidence batch owned by query) and A1–A6 probes are recorded.
- **Closed:** F5–F7 re-pins, F9 closure, D1/A9 acceptance sign-off, full canonical E, and P215.6 closure until the five P1s are fixed in card r2 and independently re-reviewed.
