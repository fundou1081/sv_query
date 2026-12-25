# P221 final frozen-tree closure review — independent read-only

- Reviewer: independent read-only DevEco closure reviewer (not implementer, no edits)
- Session: `p221_final_closure_review`
- Model: `DeepSeek-V4.1-Flash-1017`
- Target HEAD: `eaf2cd4d` (`docs(p221): record final full canonical pass`)
- Code freeze: `0d2a570b`; code/test/tool diff `653a9cbe..0d2a570b` sha **`450fe7b8…`** (matches); docs-only after (PLAN rev204).
- Evidence: `/tmp/gate_p221_full2.log` sha **`41e7c9fa…`**; `/tmp/gate_p221_closure_gates.log` sha **`68840211…`**.
- Review mode: read-only; evidence/logs and targeted tree inspected; no full canonical re-run, no edits.
- **Verdict: READY WITH CAVEATS** — P0=0 / P1=0 / P2=5.
- **P221 is safe to close** and the planning/docs-only closure can complete with the residual P2s registered; the Q04 deep `driver_count` regression is the one new P2 that must be recorded as a follow-up.

---

## 1. Full canonical and closure gates — evidence matches

- `/tmp/gate_p221_full2.log`: **4703 passed / 0 failed / 126 deselected / 35 subtests passed** in 777 s; static all pass; `PLAN.md check: PASS`; fingerprint/CRAP/line-budget/docs/test-hygiene/semantic-regex pass.
- `/tmp/gate_p221_closure_gates.log`: oracle **20 ok**, contract **11 rows**, Python mutation **pass**, SV mutation **20/20** (`detection_rate 1.0`).
- Code frozen at `0d2a570b`; `653a9cbe..0d2a570b` code/test/tool sha `450fe7b8…`; `0d2a570b..eaf2cd4d` is PLAN-only; no code/test/tool change after the freeze.
- The full canonical on the frozen tree is green; the earlier 46-failure run was superseded by the triage (`49746a2d`) + refactor (`14e8b169`/`0d2a570b`).

---

## 2. 46-failure triage correctness

- **Root causes** (from `49746a2d`): Q06 guard narrowed to packed members; plain SignalRef/Slice/Cast fast path restored (multi-source Concat& per-bit preserved); `driver_count` reconciliation; EndpointBinder summary parent-bus `dst_ref` bound to the exact child `edge.dst`; filtered/plain-expression re-pins with contract evidence.
- **Justified re-pins** (sampled): Q03 exact-bit/identity-literal/fixed-shift (`test_accuracy`, `bit_precision_p8`, `signedness`, `generate_if`, `test_p197_13`, `test_p212_4`, `test_p215_4d`); C07 E_TARGET (`test_p200_08`); I05 summary `dst_end=None` (`test_p215_2_5`, `2_6`, `3_2e`); I07 `extra["width"]` list (`test_p215_3_3d`); Q04 distinct-exact 4→3 (`test_p215_4b`). These are consistent with the P218/P220 contracts.
- **One triage regression (new P2)**: the deep `top.y` case (`s=a&b; y=s[3]`) now reports **drivers `{a[3], b[3], s[3]}` (3), `driver_count=1`, `multi_driver=False`**; `test_p215_4c` was re-pinned 3→1 with a “structural multiplicity” rationale. That contradicts the P218 Q04 contract “`driver_count == len(distinct exact drivers)`” (should be 3) and reintroduces the exact class of internal contradiction the Q04 audit flagged. The B1 `test_q04_driver_count_matches_deep_subset` only covers the `bitwise_and` bus (2/2), so this transitive case is not guarded.

---

## 3. Residual P2s

| ID | Residual | Evidence |
|---|---|---|
| **P2-1** | **Q04 deep `driver_count` vs drivers** (drivers 3, count 1, multi False) — triage regression; the 3→1 `test_p215_4c` re-pin needs either a fix to exact-subset counting or an explicit contract amendment. | `test_p215_4c_typed_first_query.py:748-757`; triage `49746a2d`; design Q04 |
| **P2-2** | **Public error vocabulary/type**: `SESSION_ERROR_CODES`/`ERROR_TYPES` still omit E_TARGET/E_FILELIST/E_SNAPSHOT; `error.type` falls back to `HandlerFailed`; `test_p196_2` accepts the fallback. | `sv_query/errors.py:33-60`; `session.py:256-259, :317` |
| **P2-3** | **C07 CLI still hard-codes `E_TARGET_NOT_FOUND`** in `instances.py`/`scope.py` instead of using the shared `TargetNotFoundError` (single-site rule half-applied). | `cli/core/semantic/instances.py:145`; `scope.py:114` |
| **P2-4** | **C08 `loads` envelope not tested** (the `trace._build_trace_data` fix is generic, but only `drivers` is asserted). | `test_p221_b4_contracts.py` P3 test; `trace.py:786-789` |
| **P2-5** | **P221 closure claim missing.** `CLAIMS.md` has C-260/C-261/C-262 (consistent with their phases) but no **C-263** for the P221 B4/final full canonical/closure; the P221 closure should add it (4703/0/126/35 + static + oracle 20/contract 11/mutation 20/20 + residual P2s). | `CLAIMS.md:279-281`; PLAN P221 closure |

The P221 closure note (PLAN says “3 new P2 留 closure note”) should record P2-2..P2-5 plus the new P2-1.

---

## 4. Claims and split consistency

- **C-260** (P218 B0–B1: 254, graph 87, fingerprint `8343bebc3304`, split to P219/P220/P221, full canonical at P221), **C-261** (P219 B2: 265, scanner 2542, `5432ea55`), **C-262** (P220 B3: 505/3 skips, graph 88, `762a63cf`) are internally consistent with their phase artifacts.
- **Missing**: C-263 (P221 B4/final closure) is not in CLAIMS; the final full canonical (4703, graph 89, fingerprint `8343bebc3304`) and the closure gates are not yet claimed. Add it in the docs-only closure.
- **P218→P221 split**: P218/P219/P220 are `<已完成>`; P221 is `<待做>` pending this closure; the split is fully closed once P221 is marked complete. No P216 work is unblocked (P216 remains externally blocked).

---

## 5. Verdict / next docs-only closure steps

**P221 is safe to close with caveats.** The frozen full canonical and all closure gates are green and match the logged evidence; the 46-failure triage is largely root-caused, with the Q04 deep `driver_count` regression (P2-1) and the four carry-over P2s recorded.

Docs-only closure steps (scheduler):
1. Add **C-263** for P221 B4 + final full canonical/closure (4703/0/126/35, graph 89, fingerprint `8343bebc3304`, oracle 20, contract 11, Python mutation, SV mutation 20/20, log shas `41e7c9fa…`/`68840211…`; residual P2-1..P2-4).
2. Mark P221 `<已完成>` in PLAN; close the P218→P221 split; note P216 remains blocked.
3. Update `docs/INDEX.md` / `TESTING.md` baseline to 4703/0/126/35 + the new fingerprint/version pins; record the review artifact + ledger.
4. Record the residual P2s (Q04 deep count, error vocabulary, C07 CLI single-site, C08 loads) with owners; the Q04 P2-1 is a contract follow-up, not a closure blocker.
5. Add this closure review artifact under `docs/validation/reviews/`.

No full canonical was re-run in this review; no repo edits were made.
