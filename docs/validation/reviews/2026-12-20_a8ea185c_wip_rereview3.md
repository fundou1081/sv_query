# P215.4f — Independent WIP Delta Re-Review, Round 3 (bounded)

- **Reviewer**: independent read-only WIP reviewer (this CLI session; not the implementer)
- **Model**: `deveco/DeepSeek-V4.1-Flash-1017`
- **Target HEAD**: `a8ea185cfabf8f7291795851a90f8ca49361a434` (main; fix `4410a69c` for the round-2 P1 root cause)
- **WIP delta**: `d13d340c..a8ea185c` (rewrite `_is_literal_token` to whole-token Verilog literal grammar; split `base[select]` before literal detection; +2 tests)
- **Prior round**: WIP delta r2 at `d13d340c` NOT READY P0=0/P1=1/P2=9.
- **Rule Card**: D1–D12, T1–T22, I1–I12, N1–N7, F1–F10, M-FORMAL/M-CALLDEST/M-SUPPRESS/M-UNKNOWN, C1–C12.
- **Verdict**: **READY WITH CAVEATS — P0=0 / P1=0 / P2=10.** The round-2 P1 (cross-module fabricated select node) is fixed and the new tests are non-vacuous. Remaining items are tracked P2 residuals to close/annotate before frozen-tree closure.

---

## 1. Round-2 P1 closure (verified)

**P1 (cross-module `i[2'b1]` fabrication) — FIXED.**
`_is_literal_token` (`function_extractor.py:570`) is now a whole-token Verilog grammar (`_size_scan_end` → optional `'` → `_is_literal_body` with base/fill/hex chars), and `_resolve_task_rhs` splits `base[select]` **before** literal detection.

Two-module probe (the round-2 repro):
```
unscoped nodes: []                       (previously: single shared "i[2'b1]")
fan a.ay = ["a.ai[2'b1]"]   fan b.by = ["b.bi[2'b1]"]   (separate; no merge)
```
Single-module / grammar probes:
```
o=i[0]     → ["top.a[0]"]        o=i[3:0]   → ["top.a[3:0]"]
o=i[2'd1]  → ["top.a[2'b1]"]     o=i[8'h05] → ["top.a[8'd5]"]
o=2'd1     → ["2'd1"]            o=8'b1010  → ["8'd10"]        o='1 → ["8'd255"]
o=b (signal named b) → ["top.b"] (not misclassified as a literal)
```
No module-unscoped node is created; the round-2 regression and cross-module merge are gone.

**New tests (non-vacuous):**
`test_indexed_literal_select_keeps_scope_and_does_not_merge_modules` asserts `top.ua.ai[2'b1]` vs `top.ub.bi[2'b1]`, `a_ay != b_by`, and absence of `i[2'b1]`/`i[2'd1]`/`ai[2'b1]`/`bi[2'b1]` — would fail on the round-2 code. `test_whole_literal_still_resolves_as_literal_control` asserts `o=2'd1` → `["2'd1"]` and no `top.2'd1` — a control that would fail if the grammar over-rejected literals. File now has **27 tests** (was 25).

---

## 2. P0/P1 findings

**P0: none. P1: none.** No new fabrication/misclassification found in the rewritten grammar (checked selects, sized/unsized/hex/binary/decimal literals, and signal names sharing literal-like prefixes such as `b`, `d`, `b1`).

---

## 3. P2 findings (tracked; unchanged residuals + one newly-noted literal-value gap)

- **P2-1 (newly noted, pre-existing within 4f) — Unary-minus literal loses its sign.** `o = -1;` → fanin `["32'd1"]` (value 1), not the two's-complement `-1`/low-8 `8'hFF`. Root cause: `_literal_token` walks a `UnaryMinusExpression` to its positive `IntegerLiteral` operand and drops the sign. Not introduced by this delta (present since literal support in the 4f F1 work), but it is a wrong exact literal. Recommend handling unary minus in `_literal_token` (or emitting an explicit `task_formal_unmodeled` for unary-minus constants) before frozen-tree closure; if the project's bar treats any wrong exact literal as release-blocking, elevate to P1 and scope it.
- **P2-2 — Dynamic-task parity split (D7 not achieved on the dynamic axis).** Task `o=i[idx]` → `call_completeness=COMPLETE`, claim `y←a` **verified**; equivalent function → `PARTIAL`/`dynamic_index`/unknown. (Unchanged from r2.)
- **P2-3 — Mixed runtime task output drops `$random`.** `o=i+$random` → `COMPLETE`, fanin `["top.a"]`; the random contributor is absent. Pure `o=$random` is correctly `task_formal_unmodeled`. (Unchanged.)
- **P2-4 — Actual→formal input-binding edge absent.** `fanin(top.copy.i)=[]`; M-CALLDEST bullet 1 / T1 list the "actual→formal (call-site binding)" edge. Output/local fanin fixed; input side is exact-empty. (Unchanged.)
- **P2-5 — Spurious `legacy_expression_mapping` unknown on a modeled local-select chain.** `o=tmp[0]` → `fanin(top.t.o)=['top.t.tmp[0]']` with `unknown.kind=legacy_expression_mapping`. (Unchanged.)
- **P2-6 — `procedural_layout` metadata inconsistent for formals.** Adopted-with-select formals get `"formal_arg"`; fresh formals without a select get `None`. (Unchanged.)
- **P2-7 — Complexity.** `mark_function_calls` CC 66→81 (`_create_invocation_edges` 102→104), reported non-blocking.
- **P2-8 — Fingerprint/baseline corpus excludes subroutines.** Payload not covered by `tools/graph_fingerprint_baseline.json` / graph_baseline fixtures (fingerprint legitimately unchanged).
- **P2-9 — Unit-coverage partial.** 27 tests now; still no F-FORMAL-CONTROL/STRUCT/PARAM/UNKNOWN-TYPE/CHAIN/INITIAL/UNRESOLVED_CALLEE (some covered by adapted tests/manual probes).
- **P2-10 — Recursion T16 still no explicit `task_formal_unmodeled`** (recorded residual; no hang / no false verify in probes).

---

## 4. Gate, versions, fingerprint (independently reproduced)

- `/tmp/gate_p215_4f_required3.log` sha256 = `4e0e1a7ce7227713527261fe3c92f2f9256775cb14675c01b7af750b776b868a` — **matches**.
- Log: `474 passed, 1 deselected` + `PYTEST_EXIT:0`; static `STATIC_EXIT:0`, "All checks passed!".
- I re-ran the identical required pytest selection on this worktree: **474 passed, 1 deselected in 88.00s** — reproduced.
- `tools/check_graph_fingerprint.py` → **PASS (3864e016aeb8)**; `CACHE_VERSION=5.28`, `GRAPH_SEMANTICS_VERSION=85`, `SNAPSHOT_VERSION=1.0`.
- No `skip`/`xfail` added in the delta; source change confined to `function_extractor.py` + the 4f test file.

---

## 5. What correct

- Round-2 P1 fixed; whole-token literal grammar is correct for selects and the common literal forms; signal names are not misclassified.
- New regressions are targeted and non-vacuous; the whole-literal control guards against over-rejection.
- Plain/slice/local select RHS, constant/global/local task outputs, and the formal internal subgraph remain correct (e.g. `o=i[0]`→`top.a[0]`, `top.copy.i→top.copy.o`, `top.f.x→top.f`).
- Versions/fingerprint stable; gate genuinely green and reproduced.

---

## 6. Commands / results

```
shasum -a 256 /tmp/gate_p215_4f_required3.log → 4e0e1a7c… (matches)
PYTHONPATH=$PWD/src python3 -m pytest <required selection> -q -p no:randomly \
  -k 'not test_ascending_part_select_bit_fanin_drops_duplicate_aggregate'  → 474 passed, 1 deselected
python3 -m pytest sim/tests/unit/test_p215_4f_task_formal_producer.py      → 27 passed
python3 tools/check_graph_fingerprint.py                                   → PASS (3864e016aeb8)
Probes: two-module indexed select (no unscoped/merge), literal grammar (dec/sized/unsized/hex/bin/signal-name), round-2 P2 residuals re-confirmed.
```
No repo file edited; temp only under `/tmp`.

---

## 7. Merge recommendation

**WIP merge: acceptable — P0/P1 = 0.** This bounded round-3 closes the round-2 P1 and adds non-vacuous regressions; the gate is green and reproduced. Before frozen-tree closure, fix or explicitly record with an owner:
- **P2-1** (unary-minus literal sign) — recommend a small `_literal_token` fix or explicit `task_formal_unmodeled`; the only newly-noted wrong-value edge.
- **P2-2/P2-3** (task D7 dynamic / mixed-runtime completeness) — close or record as explicit residuals.
- **P2-4** (input-binding edge) — decide add-vs-residual.

P2-5..P2-10 are tracked; P2-8/P2-9/P2-10 are acceptable recorded residuals. No full canonical; P215.5/P215.6 not started.
