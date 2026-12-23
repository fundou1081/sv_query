# P215.6 — final independent acceptance / closure review

- Reviewer/session/model: independent read-only DevEco reviewer; final acceptance/closure; `deveco/DeepSeek-V4.1-Flash-1017`.
- Target HEAD: `3d56aad035e389f35828c642cb48ed26ecc8595d` (docs/evidence head).
- Frozen code/test/tool tree: `3cf3972e`; `git diff 3cf3972e..3d56aad0 -- src sim tools` = 0 bytes.
- Artifact reviewed: `docs/validation/P215_6_ACCEPTANCE_EVIDENCE.md`, sha256 `95422426cfdf8703486295cd30ba1fe8d681b5434d23e4b278b453f059022d56`.
- Gate log: `/tmp/gate_p215_6_final.log`, sha256 `e615315f6a9add30bbf0b61750c7df97bd378dcee0b1eadf757064f611dfa1ea` (matches): **4469 passed / 0 failed / 126 deselected**, 35 subtests; all static gates PASS; fingerprint `0c472271130e`.
- GPGPU: `/tmp/p215_6_gpgpu_smoke.json`, sha256 `9cea6793c3b3da4719e8835945c4257d763df8d838fc34a1a8a87cf570cdd1f2` (matches): `ok=true`, commit `ca3817b4`, modules 34, nodes 200252, all checks true.
- B/D logs: `/tmp/p215_6_acceptance_b.log` sha `ae407aef…` (19 pass), `/tmp/p215_6_acceptance_d.log` sha `c735a73a…` (51 pass) — both match the evidence.
- Constraints honoured: read-only; no full canonical rerun; no repo edits; only this report written.

## Verdict

**READY WITH CAVEATS — SAFE TO CLOSE as PLAN item; P215 root phase can close.**

P0=0, P1=0, P2=7. A–E are independently supported by the frozen-tree evidence: full canonical 4469/0 with all static gates, GPGPU pinned smoke, 19/19 scope, seven exact CLI probes, D1/D2 clean, D3/D4 51 pass, and no skip/xfail. The 177→0 triage is complete in the final gate. The post-F9 canonical triage changes (35→0) were audited here (they were not separately WIP-reviewed); no P0/P1 was found, but several P2 evidence/consistency items remain. Closure requires only docs/status updates (no code/test/tool change).

## P0

None.

## P1

None.

## P2 findings

1. **Duplicate helper in `layout_resolver`.** `src/sv_query/trace/core/semantic/layout_resolver.py:354` and `:414` define the same `_accepts_declared_layout` helper twice. It is identical, so no behavior divergence, but it violates “one semantic → one implementation” (AGENTS §3.8). Register as a P2 code cleanup; do not fix it in a docs-only closure commit (it would invalidate the frozen full-canonical evidence and require a re-gate).
2. **Final-triage contract reversals are not recorded in the card/claims.** The 35→0 triage changes pure-bus port connections from coarse to exact typed CONNECTION (`test_bit_bridge_f4`, `test_bit_precision`, `test_p212_4`, `test_accuracy_a1_a2`) and changes `p198_10` from `b[1]` to `b[0]` (equal-width ascending same-index, superseding the F8 review artifact). These are consistent with P215.4e/C-255 and the final canonical tests, but the F5/F8 review text and acceptance card should record the supersession explicitly.
3. **Closure docs are stale.** `docs/INDEX.md:22` still says P215.6 canonical “NOT passed / 177 failed” and `:87` still says “closure blocked”; `CURRENT_TODO.md` still says canonical 4158 and P215.6 current; `PLAN.md:37` still marks P215.6 `<进行中>`; the evidence doc status says “independent final review pending.” These are docs-only closure updates after this review.
4. **No P215.6 CLAIMS row.** CLAIMS ends at C-257 (P215.5); the final acceptance needs a P215.6 claim row (A–E evidence hashes, 4469/0, fingerprint, versions, review artifact) for public claim discipline.
5. **Triage reconciliation is summary-only in the evidence.** The 177→0 statement is correct but not accompanied by the final per-bucket/per-file reconciliation table; add the card’s final matrix/zero state or a link to it so “all 177 accounted for” is auditable in one place.
6. **Graph baselines were recaptured in final triage without an enumerated diff.** `generate_forms`, `minimal_3module`, `minimal_arbiter`, `scheduler_minimal`, `wrapper_chain` changed substantially (wrapper_chain ~7.3k lines). The final gate/fingerprint pass, but the evidence should carry the node/edge delta rationale (typed bits/connection records), not only the new fingerprint.
7. **F1–F9 P2 residuals remain registered.** D12 leaf-value comparison, F5 typed-child coverage, F6 C-243 original sentence/3_2d row table, F4 IR marker/negative controls, F3b edge/kind mode control, F9 cold-build evidence, and scanner/c2 comment cleanups are non-blocking P2s. They do not affect the acceptance facts.

## What is correct

- **E (canonical):** 4469 passed / 0 failed / 126 deselected / 35 subtests; all static gates pass; log sha matches; no skip/xfail. The 126 deselected are the documented opensource suite.
- **A (GPGPU):** ok=true, pinned commit, modules 34, nodes 200252, `stats_ok`/`cta_bus_control`/`ev_unknown_data` all true; sha matches.
- **B (scope):** 19 passed, 0 xfail, 0 skip; independently rerun 19 passed; log sha matches.
- **C (CLI):** all seven probes exact (signed/zero/truncation/literal/repeat), evidence table matches the implementation.
- **D:** D1/D2 greps clean; D3 2g census 25 + D4 snapshot 26 = 51 pass; independently rerun 51 pass; log sha matches.
- **Versions/claims:** snapshot 2.0 / graph 2.0 / cache 5.29 / graph semantics 85 / IR 3; C-104 scanner 2545/10 allowed/0 new; C-39 37 core files; C-149/C-158 23-stage supersession; C-243 Option A reconciliation present.
- **Freeze integrity:** `3cf3972e..3d56aad0` code/test/tool diff empty; docs/INDEX/TESTING/evidence updated after freeze.
- **Post-F9 triage audit:** the 35→0 source/test changes (exact typed connections, array/struct element precision, structural dedup, manifest virtual bit profiling, layout-resolver placeholder handling, baseline recapture) show no P0/P1; the 3_2b element-refusal and p198_10 b[0] final expectations pass.

## Commands / probes executed

```text
git rev-parse HEAD                                             -> 3d56aad0…
git diff 3cf3972e..3d56aad0 -- src sim tools                   -> empty
shasum -a 256 evidence/gate/GPGPU/B/D logs                     -> all match
grep 4469 /tmp/gate_p215_6_final.log                           -> 4469 passed / 0 failed
grep "All checks passed" /tmp/gate_p215_6_final.log            -> PASS
python3 -m pytest test_p211_scope_contract.py -q               -> 19 passed
python3 -m pytest test_p215_3_2g + snapshot v2 + p200_09 -q    -> 51 passed
D1/D2 greps                                                    -> no hits
python3 tools/check_semantic_regex.py --json                   -> 2545 (2536 known + 10 allowed), new 0
python3 tools/check_core_except.py                             -> 37 core files
python3 -m pytest test_p198_10 test_p215_3_2b -q               -> 16 passed
```

No full canonical rerun. No repo files were modified.

## Docs-only closure follow-up (no code/test/tool change)

1. Mark P215.6 and P215 root `<已完成>` in `PLAN.md`; update the current-item block and revision checks (no hand-edited review numbers).
2. Update `docs/INDEX.md` canonical row and remove/refresh the 2026-12-20 “177 failed / P215.6 not passed” warning and the P215_6 row’s “closure blocked” status.
3. Update `CURRENT_TODO.md` canonical baseline to 4469/0 and current status to P215.6 closed.
4. Add a P215.6 CLAIMS row (A–E hashes, 4469/0, fingerprint 0c472271130e, versions, final review artifact).
5. Update the evidence doc status from “independent final review pending” to PASS with this review’s artifact path/sha.
6. Record the F5/F8 supersessions (pure-bus exact typed connection; p198_10 b[0]) and the final-triage 177→0/baseline recapture rationale.
7. Keep the P2s (duplicate layout-resolver helper, D12 leaf-value, F5/F6/F4/F3b/F9 residuals) as registered follow-ups; any code fix requires a new freeze + full gate.

## Safe-to-close statement

**Yes.** P215.6 is safe to close as a PLAN item, and the P215 root phase can close, on this frozen tree. No P0/P1 remains; A–E acceptance is evidenced and independently spot-checked; the code/test/tool tree is identical to the full-canonical freeze. Closure should be docs-only and must not alter `src/`, `sim/tests/`, or `tools/`.

**Verdict: READY WITH CAVEATS (P0=0/P1=0/P2=7) — safe to close.**
