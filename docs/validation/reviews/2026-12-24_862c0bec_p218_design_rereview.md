# P218 design delta re-review (r2) — independent read-only

- Reviewer: independent read-only DevEco design reviewer (not implementer, no edits)
- Session: `p218_design_rereview`
- Model: `DeepSeek-V4.1-Flash-1017`
- Target HEAD: `862c0bec` (`docs(p218): revise audit hardening design to r2`).
- Revisions: design base `99a2144c` (PLAN rev178); r1 card `c230d4f3`; r1 review recorded at `0c8881d8` (PLAN rev180); r2 card authored at `0c8881d8`, committed in `862c0bec` (which also bumped PLAN rev180→181).
- Review mode: read-only static review. No repo edit, no build, no pytest, no full canonical.
- **Verdict: READY WITH CAVEATS** — P0=0 / P1=0 / P2=12.
- Design gate: **MAY OPEN** (P0=0/P1=0 is met). The P2s below are implementation/acceptance-detail caveats, registered with owners; none blocks the gate under Flow v2.

---

## 1. P1 closure verification

### P1-1 — Oracle derivation (r1) — **CLOSED**

r2 replaces the unsound single-zero-vector probe with an exhaustive truth-table support definition:

- `support_j = { input bit b : ∃ assignment x with value_j(x) != value_j(x with b flipped) }` (`P218_AUDIT_HARDENING.md:169-187`). This is exact Boolean support; it correctly yields `{a[j], b[j]}` for AND/OR/XOR, includes `sel` + data bits for ternary, and includes shift-amount bits for variable shift.
- Constant fill is proven by `support empty` + identical value over all assignments (`:179`), not “all-zero + all-one”.
- Generator self-tests use the r1 counterexamples (`:263-271`); fanout is membership + reversed-absence, not set equality (`:221-225`).
- Independence is specified: new `tools/p218_oracle_gen.py` imports only stdlib + subprocess + templates; AST test + runtime `sys.modules` guard (`:255-262`).

The derivation method is sound. Remaining concerns are target-semantics/scope, not the support math (P2-1/P2-2/P2-3/P2-4 below).

### P1-2 — Mutation executability (r1) — **CLOSED**

r2 removes the “20+5 in one corpus” claim and splits into two executable mechanisms:

- **M-A** SV mutants in the existing `mutation_faults_gate.json` schema (Verilator; query facts), which the existing runner can execute (`:333-338`).
- **M-B** new `tools/run_python_mutation_gate.py` + `python_mutation_gate.json`: isolated temp tree, green-first → apply patch → assert red (`:340-361`). No Verilator.
- Per-task-type dependency is explicit (`:589-590`); the r1 incompatibility (`mutation_faults.py:139-173` mutates SV and checks CLI facts) is acknowledged (`:329-331`).
- A red-first regression requirement now covers all P2 fixes (`:359-361`).

The mechanism is executable in principle. Execution rigor details (assert the *specific* test failed, patch uniqueness, temp-tree contents) remain P2-5.

---

## 2. P2 findings (r2)

| ID | Finding | File:line | Required change |
|---|---|---|---|
| **P2-1** | **Class T support is functional; `trace_fanin` is structural.** They coincide only for “support-clean” expressions. A fixture with a masked/absorbed input (`a & 0`, `a | 1`, `a ^ a`, `(a&b)\|(a&~b)`) has empty/partial functional support but a non-empty structural fanin. The canonical test compares fanin to `data_drivers`, so it can fail on a *correct* structural result (or force drivers to be dropped). The design does not state a fixture-admissibility rule. | `P218:169-187, 208-225, 275-280` | Add a “support-clean fixture” rule (no absorbed/redundant/aliased inputs; every structurally-present data input is in support), or compare only fixtures where structural == functional and put redundant-input cases in a separate documented control. |
| **P2-2** | **Variable/dynamic shift is misclassified as exact.** Class T says it handles “fixed and variable shift” (`:184-186`); the self-test includes `y = a >>> s` (`:269-270`). But sv_query returns no fixed bit mapping for a dynamic shift (`test_p197_4_shift_semantic.py:63-67`: `shift_amount is None`, `_expr_source_bits` None), so the canonical table would expect `data_drivers` where the query is correctly unknown. The exclusion criterion is “too wide” (`:205-206`), not “dynamic”. | `P218:184-186, 205-206, 269-270` | Only **fixed** shift amounts may enter the exact-driver table; add `y = a << s` (variable) to `test_p218_soundness_negatives` as explicit unknown/dynamic-control, never exact. |
| **P2-3** | **Class N applies rules not all proven by Class T.** Class N is rule-derived for wide fixtures (`:189-201`), but the self-tests prove only AND/OR/XOR/ternary/variable-shift (`:263-270`). Copy/part-select/asc-desc/width/signed and width-mismatch signed ternary are Class N rules with no Class T proof. A wrong wide rule would be enforced by the canonical test. | `P218:189-201, 263-270` | Add Class T self-tests for every rule Class N applies (asc/desc, LSB offset, extend/truncate signed/unsigned, part-select, width-mismatch ternary), or restrict Class N fixtures to rules already proven by Class T. |
| **P2-4** | **Independence guard conflicts with the §9.2 command.** `tools/verilator_oracle.py` imports `sv_query` at module scope (`tools/verilator_oracle.py:25-27`). The §9.2 command runs `python3 tools/verilator_oracle.py --matrix p218`, which loads sv_query before delegating; the runtime guard “assert `sv_query` absent from `sys.modules`” (`:260-262`) would then fail. The card says legacy imports “may lazy-import” (optional), which is not enough. | `P218:257-262, 577`; `tools/verilator_oracle.py:25-27` | Make the legacy imports **must** lazy-import (inside the legacy case functions), or invoke `tools/p218_oracle_gen.py` directly in §9.2; keep the runtime guard meaningful. |
| **P2-5** | **Python-mutation harness can pass on an invalid mutant.** “rerun → must fail” (`:354`) does not assert the *targeted test* failed with an assertion; a patch that causes an import/collection error also exits non-zero and would count as detected. The card also omits patch-uniqueness (`old` may match multiple sites; the SV runner checks `count` at `mutation_faults.py:133-135`), temp-tree contents (`run_cli.py`, root conftest/config if the target test uses CLI), and env isolation (`PYTHONPATH`/cwd). | `P218:340-357` | Parse pytest output and require the named test node to fail (not collection/import error); assert exactly one patch site; specify `git archive`/copytree includes `run_cli.py` + needed config; set `PYTHONPATH`/cwd to the temp tree. |
| **P2-6** | **O-1 bounded residual vs the parent/child metadata assertion.** §3.1 has both “packed member ranges within parent width” and “O-1 violations equal the exact multiset” (`:292-306`). The two O-1 fixtures are out of bounds, so a general “within parent width” assertion over all 55 fixtures would fail on the residual; the card does not say the general assertion excludes exactly those two fixtures. Also, if I05/I07 removes O-1 violations, “any removed violation fails” requires an explicit re-pin rule. | `P218:292-306` | State that the parent/child assertion applies to the corpus **minus** the two bounded O-1 fixtures, and that a genuine O-1 reduction re-pins the multiset with an independent reason (no blind refresh). |
| **P2-7** | **Baseline bookkeeping is stale for r2 itself.** The card says “r2 branch HEAD at revision `0c8881d8`” and “Upstream PLAN rev180” (`:13, :54-57`), but the containing commit is `862c0bec` and PLAN is rev181 at that commit (r2 commit bumped 180→181). The card also says “r2 is a docs-only edit to this card” (`:11`), while the containing commit edits PLAN. This is the same class as r1’s P2-9, now milder (the r1 containing-commit explanation is present). | `P218:11, 13, 54-57` | Add: “r2 card committed at `862c0bec`; PLAN rev180→181 is scheduler bookkeeping; authored at `0c8881d8`.” Update “Upstream PLAN rev180” to the HEAD revision or label it as authoring revision. |
| **P2-8** | **Multi-phase content-change version sequence is unspecified.** Content-changing fixes span phases (Q03/Q05 in B1; I05/I06 in B3). §13.1 says “a change bumps 86→87 + recaptures” (`:117-119, 714-731`), but does not say whether each phase bumps again (87→88), whether baselines/fingerprint are recaptured per phase, or one cumulative bump at closure. This matters for independent review and cache invalidation. | `P218:117-119, 714-731` | Define the sequence: per-phase bump + recapture + independent review, or one final bump after all content fixes; state how stale caches miss. |
| **P2-9** | **“Every P2 fix red-first” is ill-defined for L doc-only fixes.** C09/C10 are doc corrections; S06 is no-action. A “regression that fails at the design base” (`:359-361`) has no natural assertion for a prose fix. | `P218:359-361` | Exempt L doc-only fixes explicitly, or require a doc assertion (e.g., `check_docs`/text test) that fails at base; do not let “red-first” become a blanket that cannot be met for docs. |
| **P2-10** | **Observation count mismatch.** §8.0 lists 9 observation rows but says “the summary counts 7” (`the four reports name the rows above`) (`:475-490`); the card does not reconcile 9 vs 7 (some rows are non-defects: OBS-Q2/OBS-C4). | `P218:475-490` | Reconcile the count (e.g., 7 defect observations + 2 no-action observations) and label each row accordingly. |
| **P2-11** | **Checked-in truth tables may be large.** Class T stores the full `truth_table` per fixture (`:229-253`), up to 2^12 = 4096 rows × many fixtures. This can bloat the repo and the canonical JSON load; the schema does not state a size bound or separate artifact. | `P218:229-253` | Bound `K`/fixture count and table size, or store `support`/`data_drivers`/`constant` in the checked-in table and keep the full truth table as a non-canonical artifact. |
| **P2-12** | **Gate wiring/runtime for the new non-canonical checks is not fully stated.** `gen_p218_contract_matrix.py --check` runs `pytest --collect-only -q sim/tests` (`:423-428`) and the Python-mutation harness copies trees; §9.2 says these are “CI-runnable and go in the required gate” (`:586-590`), but §11’s required-gate list does not name them, and the runtime impact on `run_gates.sh` is not budgeted. Also `git archive HEAD` excludes uncommitted WIP (`:350-355`). | `P218:423-428, 586-590, 11, 350-355` | Name the exact `run_gates.sh` steps, budget their runtime, and state that the Python-mutation harness runs on a committed/frozen tree (or copytree the working tree). |

Minor nits (not counted): the card is 838 lines, PLAN says “r2 831 行”; `--check-table` version-string normalization is unspecified; the O-1 cordic pattern `"iteration[1..3]"` relies on fixture scoping (acceptable but should be explicit).

---

## 3. What is correct (verified)

- **P1-1/P1-2 substantively closed** (see §1): exhaustive support, constant proof, self-tests, no-sv_query generator, fanout membership; SV + Python mutation split with per-type dependency.
- **All 15 r1 P2s have a closure-map row** (`:75-94`) and are addressed: no-shadow (`:605-609`), B0 enforced subset (`:273-280`), O-1 bounded residual (`:296-306`), Q07 concrete pin (`:322-325`), I06/I04/Q06 version decisions (`:714-731`), Verilator pin + exit 3 (`:574-590`), runtime measured (`:592-603`), baseline bookkeeping (`:50-68`), S02 version rule (`:506, :815-816`), contract collection (`:423-428`), priority reclassification (`:471-473, :544-552`), D1–D14 (`:789-819`), split checkpoint (`:123-136`).
- **Triage completeness**: 24 P2 + AUDIT-S02 + observations all owned; 22 fix + Q07/S06 no-action; AUDIT-S02 counted once under S02; priority H only S02/I03 (false exact/crash), matching the corrected legend.
- **S06 no-action** remains correct: current `SignalGraph.load_snapshot` validates envelope + payload (`models.py:1182-1194`); the audit finding is about the historical `0442b28e` reader.
- **Q07 pin** matches audit F7: `y[0]` coarse_fallback/bus, `y[1..3]` unsupported unknown, never verified.
- **Q05** preserves dynamic-write taint (`test_trace_dynamic_index.py:135-139`) while adding a read-only boundary.
- **Baseline facts**: 20-task SV corpus; 55 `golden_mini` fixtures; Verilator 5.048 in design env; CI macOS + Python + pyslang with no Verilator; `tools/verilator_oracle.py` imports sv_query at module scope; `mutation_faults.py` is SV-only.
- **Decisions D1–D14 are recorded**, not left to the reviewer: one-leaf + split checkpoint, emit C06/C07, Q07 document+pin, I05/I06 fix+scan, checked-in oracle table, two mutation mechanisms, Verilator pin, B0 subset, O-1 bounded, observations, measured runtime, S02 rule, contract collection, register update.

---

## 4. Decisions check

All D1–D14 are acceptable and consistent with the r1 review’s recommendations:
D2 emit is contract-truthful (single resolution site + runbook/recovery + parity); D3 document+pin is acceptable if the P2-2/P2-5 pin is real; D4 fix + content scan is right (P2-8 still needs the bump sequence); D5 checked-in table + closure regeneration is the right CI trade-off; D6 two mechanisms is the correct P1-2 fix (P2-5 rigor needed); D7 pin/exit 3 is right; D8 B0 subset is right; D9 bounded residual is acceptable if P2-6 is resolved; D10–D14 are complete.

No decision needs to be reversed. The P2s above are specificity/edge-case corrections, not decision reversals.

---

## 5. Commands / evidence used

Read-only only; no build, no pytest, no full canonical.

```bash
git rev-parse HEAD                       # 862c0bec
git log --oneline -6
git show --stat --oneline HEAD           # r2 commit also bumps PLAN rev180→181
git show --stat --oneline 0c8881d8
git diff 0c8881d8..HEAD -- PLAN.md
git show <rev>:PLAN.md | grep -n "plan revision"
wc -l docs/dev/P218_AUDIT_HARDENING.md   # 838
sed/grep on docs/dev/P218_AUDIT_HARDENING.md
grep -n "dynamic_shift\|shift_amount is None" sim/tests/unit/test_p197_4_shift_semantic.py
grep -n "count != int\|replace(old" tools/agent/mutation_faults.py
sed -n '22,28p' tools/verilator_oracle.py
```

No gate/test was run; runtime and table-size findings are design estimates.

---

## 6. Design gate

**Design gate may open.** P0=0/P1=0 is met; P1-1 and P1-2 are substantively closed. The 12 P2s are implementation/acceptance-detail caveats with owners; they do not block the gate under Flow v2, but P2-1 (support vs structural fanin), P2-2 (dynamic shift), and P2-3 (Class N rule coverage) must be resolved in the implementation design before the oracle table is treated as authoritative.

No source/tests/tools/PLAN/CLAIMS/INDEX edit was made by this review.
