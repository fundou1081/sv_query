# P215.6 acceptance/triage card — delta re-review round 2

- Reviewer/session/model: independent read-only DevEco reviewer; P215.6 r2 delta re-review; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `1138acedc7675e47b83e5f9612e686a7100d105c` (detached worktree; `36cc7e75..1138aced` is docs-only: card + PLAN/INDEX/CURRENT_TODO).
- Artifact reviewed: `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md` r2 (509 lines), plus r1 evidence `/tmp/gate_p215_6_full1.log` (sha256 `bbed88e5…`, 177 failed / 4287 passed / 126 deselected / 35 subtests).
- Prior review: r1 at `36cc7e75` = READY WITH CAVEATS P0=0/P1=5/P2=10.
- Constraints honoured: no repo edits, no full canonical, clean env; only `/tmp` probes and this report.

## Verdict

**READY WITH CAVEATS for implementation; NOT READY for acceptance/closure.**

r2 genuinely closes P1-1..P1-5 and the ten recorded P2 dispositions are mostly correct. All acceptance commands A–D are executable and currently green at this tree (except A, not run because it needs network). However, r2 still leaves **8 files / 14 reds with no fix-matrix owner** and leaves **13 STALE failures in mixed-bucket files without a pin owner**; that is a new P1 completeness gap against R4/C-5. Implementation can start on the explicitly assigned F1/F2/F3/F4/F7 batches; acceptance cannot close until the unassigned set is triaged and the card is re-reviewed.

P0 = 0. P1 = 1 (new). P2 = 9. P1-1..P1-5 from r1 are closed.

## Findings

### P0

None.

### P1

**P1-6 (new). The fix matrix does not cover 8 files / 14 reds.**

Card: fix matrix `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md:198-216`; triage rows at `:108`, `:109`, `:123`, `:124`, `:129`, `:154`, `:161`, `:162`. The following appear only in the triage matrix, never in an F-group:

| File | n | Bucket | Line |
|---|---:|---|---:|
| `unit/test_p191_1_bit_hints.py` | 3 | REG 3 | 108 |
| `unit/test_load_tracer_adapter.py` | 3 | REG 2 / STALE 1 | 109 |
| `regression/test_boundary.py` | 2 | REG 2 | 123 |
| `cli/test_trace_dynamic_index.py` | 2 | REG 2 | 124 |
| `unit/test_p208_1_scalar_bit_width.py` | 1 | REG 1 | 129 |
| `cli/test_per_edge_evidence.py` | 1 | REG 1 | 154 |
| `cli/test_verify_structural.py` | 1 | REG 1 | 161 |
| `cli/test_waveform_end_to_end.py` | 1 | REG 1 | 162 |

That is 14 failures (13 REG + 1 STALE) with no owner, proof criterion, or negative control. R4 requires every group to name owner/files/proof; C-5 requires all 177 accounted for. `p191_1` is query/bit-hint, `load_tracer_adapter` is query/traversal, `trace_dynamic_index` is query, `p208_1` is query, `per_edge_evidence` is query/evidence, `boundary` is query/cond, `verify_structural` is verify, `waveform_end_to_end` is manifest — they are not subsumed by F1's listed “endpoint-less / expression / member / const” paths.

Required action: assign each to an existing group (likely F1/F2a/F4/F7) or add F-groups with owner + proof + negative control, then reconcile the matrix again. Do not declare the triage “every red accounted for” until this is done.

### P2

1. **Mixed-bucket STALE failures have no explicit pin owner.** F5 (`:207`) lists only fully-STALE files; these files are owned by REG groups (F1/F4) with no re-pin action:
   - `accuracy_a1_a2` STALE 3 (`:92`), `bit_precision` STALE 3 (`:94`), `p212_4` STALE 1 (`:107`), `signedness` STALE 1 (`:110`), `p200_02` STALE 1 (`:115`), `edge_case_driveload` STALE 3 (`:104`), `load_tracer_adapter` STALE 1 (`:109`) = **13**.
   Required: state that the F1/F4 owner also carries the STALE subset to F5 with an old→new diff, or add the files to F5.
2. **`p200_13` bucket is provisional and the counts may move.** Card `:115`/`:185`/`:209` calls it UPDATE 2, while B6 (`:432-433`) says the 2717→2548 delta is unproven. If 2717→2548 is a scanner-coverage regression rather than intentional removal, `p200_13` must be REG, changing counts to REG 104 / UPDATE 30. Record the conditional and re-triage before C-5.
3. **Unresolved placeholder in the representative table.** Card `:184` still says `34 or re-proven count (P2-…: record file delta)`. C-39 is 37 files in `check_core_except.CORE_FILES` vs 34 in CLAIMS/test; no owner/decision is named. Resolve the `P2-…` placeholder and record the 37-vs-34 file delta.
4. **`p204_7_5` root-cause wording is still wrong.** Card `:130` says “`ExtractorResult` re-export reappeared”, but the actual failure is the substring `ExtractorResult` in a comment (`graph_builder.py:95`), while no re-export exists. The test (`test_p204_7_5_line_budget.py:16-19`) should assert no re-export/import, not ban the identifier in a comment. Fix the wording/action so F7 does not remove a legitimate comment or miss a real re-export.
5. **Scope declaration contradicts the r2 commit.** Card `:15` and `:30` say the card does not edit PLAN/CURRENT_TODO/INDEX, but commit `1138aced` changes all three (PLAN rev105→107, CURRENT_TODO r2, INDEX r1-review row). If the scheduler made those edits, record that authorship; otherwise the card’s out-of-scope claim is false.
6. **`§7.0` evidence command ordering is not executable as written.** Card `:277-278` hashes `/tmp/gate_p215_6_final.log` before E creates it (`:375-377`). Run the SHA-binding command after E, or use a placeholder and state the order.
7. **`F9` owner may be too narrow.** Card `:212` assigns `producer/perf src + diagnosis`; the >20 s/>105 s hang could be graph-build, query traversal, or cache. Define a diagnosis gate that permits a query/perf owner and records the phase before declaring a producer fix.
8. **`d2` is conditional where the contract is already settled.** Card `:101`/`:189` says “UPDATE only if contract confirmed”. P215.5 already confirms missing/unknown envelope rejection (`sim/tests/unit/test_p215_5_snapshot_v2.py:200-211`, `snapshot_schema.py:48-54`); the stale fixture update is mandatory, provided a real v1/v2 valid-compare control is kept. Remove the conditional or cite the confirming test.
9. **GPGPU expected output does not bind the pinned commit.** Card `:287-296` names commit `ca3817b4…`, but the acceptance condition does not require the smoke JSON’s returned `commit` to equal it. Require `commit == ca3817b4f19e8cadedbf68ccb3e6bb8fd2bf4285` in C-2/G evidence.

## What is correct

- **Counts reconcile.** 76 file rows sum to 177; buckets `REG 102 / STALE 40 / UPDATE 32 / ENV 0 / KNOWN 3` sum to 177. The two r2 moves net to zero REG and +1 UPDATE, as stated (`:79-86`).
- **P1-1 closed.** c2 is REG/perf/hang, F9 forbids enlarging the timeout (`:118`, `:212`). At HEAD the c2 command still exceeds 20 s (and previously >105 s); B7 correctly keeps it as a source/closure blocker.
- **P1-2 closed as a card defect.** The card no longer pins 2717; it records `2548 = 2538 known + 10 allowed`, baseline 2617, CLAIMS 2717, and requires proof of the 169-delta before updating/restoring (`:185`, `:209`, B6 `:432-433`).
- **P1-3 closed and independently verified.** All seven CLI probes produce exactly the card’s expected bits: `xtop.iy[7] -> xtop.ia[2]`, `ztop.iy[7] -> 1'b0`, `ttop.iy[2] -> ttop.ia[2]`, `ltop.y[1] -> 1'b1`, `ltop.y[2] -> 1'b0`, `ltop.r[3] -> ltop.b[1]`, `ltop.r[0] -> ltop.b[0]`.
- **P1-4 closed.** F1 no longer owns function-call/provenance; F2a is query-confidence rooted at `signal.py:73-76`, F2b is one marking/provenance batch, F2c is condition-driver production (`:200-203`). F3b/F8a/F8b ownership splits are also correct (`:205`, `:210-211`).
- **P1-5 closed and verified.** D1 is the precise no-DRIVER-emitter check with 2g rows 9/12; D3 is the behavioural census, which I ran: **25 passed**. D1/D2 greps pass; A9 is recorded as resolved by 2g (`:259-264`, `:345-371`).
- **P2 dispositions 1-10 are substantively addressed** except the residual issues above: p200_11 REG→UPDATE, p198_10/p198_4 CLI-path distinction, d2 missing-envelope cause, A7 C-243 reconciliation, F5 typed-aware invariants, F3b cache owner, F8a/b split, clock wording, HEAD stamp, B4 static-status caveat.
- **No source/test/tool changes** between r1 and r2 (`git diff 36cc7e75..HEAD -- src sim tools` empty), so the r1 failure evidence still applies.
- **No skip/xfail/weakening** is proposed; source fixes precede re-pins; A–D green does not make E-ready (B4 retained).

## Commands / probes executed

```text
git rev-parse HEAD                                             -> 1138aced…
git diff --stat 36cc7e75..HEAD -- src sim tools                -> empty (docs-only)
count reconciliation script                                    -> 76 files / 177 / REG102 STALE40 UPDATE32 KNOWN3
python3 -m pytest test_p215_3_2g_legacy_deletion.py -q          -> 25 passed
D1 grep EdgeKind.DRIVER in bit_expansion.py                     -> none (PASS)
D2 grep forbidden migration symbols in src/ tools/              -> none (PASS)
python3 -m pytest test_p211_scope_contract.py test_p215_5_snapshot_v2.py test_p200_09_snapshot_json.py -q
                                                                -> 45 passed (19 + 26)
CLI probes (7) on /tmp/p215_6_probe_r2.sv                       -> all exact (listed above)
python3 tools/check_semantic_regex.py --json                    -> 2548 findings = 2538 known + 10 allowed; baseline 2617
python3 tools/check_graph_fingerprint.py --check                -> PASS 68843dc2fe7f
p191_2 c2 CLI probe                                             -> still >20 s at HEAD (hang unresolved)
```

No full canonical was run. No repo files were modified.

## Implementation gate

- **Open:** F1, F2a, F2b, F2c, F3, F3b, F4, F7, F8a, F8b, F9 as assigned. Re-derive counts on the frozen fix tree; do not re-pin before source fixes freeze.
- **Blocked until r3:** the 14 unassigned reds (P1-6) and the 13 mixed STALE subsets (P2-1) must be assigned; `p200_13` conditional bucket and C-39 placeholder must be resolved; then independent delta re-review.
- **Acceptance/closure remains closed:** E (full canonical + static), A (GPGPU), B6 scanner delta, B7 c2 hang, A1–A6/A8 verdicts, and final counts are still required. Do not claim “177 → 0” or P215.6 complete.
