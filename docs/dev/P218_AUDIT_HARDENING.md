# P218 — post-P215.6 audit hardening: durable adversarial acceptance + P2 triage (design card)

Date: 2026-12-24
Status: **DESIGN (r2)** — responds to independent design review r1 at `c230d4f3`
(NOT READY P0=0/P1=2/P2=15; report `/tmp/p218_design_review.md` and
`docs/validation/reviews/2026-12-24_c230d4f3_p218_design.md`). Design-only: no
source / tests / tools / PLAN / CURRENT_TODO / CLAIMS / INDEX edit, no commit.
Branch: `worker/p218-design`. Design base `99a2144c` (PLAN rev178). The r1 card was
committed in `c230d4f3`, which **also** bumped `PLAN.md` rev178→179 and `docs/INDEX.md`
(scheduler containing-commit bookkeeping, not this design worker); `0c8881d8` then
recorded the r1 review and bumped PLAN to rev180. r2 is a docs-only edit to this card.
Profile: [`arch_update`] (acceptance architecture) + bounded [`issue_fix`] batches for P2s.
Upstream: [`PLAN.md`](../../PLAN.md) rev180 P218 block, [`P215_POST_CLOSURE_AUDIT_ISSUES.md`](P215_POST_CLOSURE_AUDIT_ISSUES.md)
(24 P2 + AUDIT-S02 + per-report observations), the four raw audit reports under
`docs/validation/2026-12-24_P215_POST_CLOSURE_AUDIT_*.md`, [`P217_POST_CLOSURE_AUDIT_FIXES.md`](P217_POST_CLOSURE_AUDIT_FIXES.md),
[`TESTING.md`](../../TESTING.md), [`AGENT_WORKFLOW_RECORD.md`](AGENT_WORKFLOW_RECORD.md),
[`CI_PINS.md`](CI_PINS.md), [`CLAIMS.md` C-259](CLAIMS.md), [`CODE_REVIEW_PROTOCOL.md`](CODE_REVIEW_PROTOCOL.md).

> This card records **what must become durable acceptance, how the harness is built, how each P2
> and observation is owned, and the decisions r1 left open**. It does **not** claim any P2 fixed,
> does **not** weaken a gate, and does **not** edit source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX.

---

## 0. Task card

```text
goal:              make semantic-correctness acceptance durable and adversarial (so the same class
                   of miss cannot recur), and give every 24 P2 + AUDIT-S02 + observation an explicit
                   owner/resolution. Never use test count as a full-domain correctness proof.
inputs:            design base 99a2144c (PLAN rev178); P217 closed at 50090985 (code freeze 782da7ab);
                   audit at 5cc12a54 (P0=1/P1=6/P2=24 + observations); 4 audit reports; r1 review
                   at c230d4f3 (P1=2/P2=15); P217 card + reviews + C-259; TESTING.md;
                   AGENT_WORKFLOW_RECORD.md; CI_PINS.md; tools/verilator_oracle.py;
                   tools/agent/mutation_faults.py; tools/run_mutation_gate.py.
scope:             (a) 7 semantic-correctness acceptance areas from PLAN P218; (b) P2 + observation
                   triage with phase ownership; (c) a real, executable mutation mechanism.
out of scope:      new features; re-opening P217 fixes; changing contracts to match bugs; broad
                   Verilator parameterization of unrelated features; PLAN/INDEX bookkeeping (scheduler).
deliverables:      this card only. Implementation produces harness + phase fixes + docs + C-260.
forbidden:         --no-strict; skip/xfail masking; allowlist growth; blind golden/baseline/oracle
                   re-pin; test-count-as-correctness; string/regex semantics; per-callsite special-case
                   fixes; a second authority beside the named shared resolver; an oracle that imports
                   the implementation under test to compute its expected values.
```

Severity rule: `CODE_REVIEW_PROTOCOL.md:131` — a wrong answer reachable by a normal construct is
P0; a false `verified` is P1; audit-round P2s are this leaf's hardening register.

### 0.1 Baseline facts (cited, not re-asserted)

| Fact | Value | Source |
|---|---|---|
| Design base | `99a2144c` (PLAN rev178) | `git log` |
| r1 card containing commit | `c230d4f3` (also bumped PLAN 178→179 + INDEX) | `git show --stat c230d4f3` |
| r1 review recording | `0c8881d8` (PLAN rev180) | `git show --stat 0c8881d8` |
| r2 branch HEAD at revision | `0c8881d8` (docs-only) | `git rev-parse --short HEAD` |
| P217 closure | CLOSED at `50090985` (code freeze `782da7ab`) | `P217…FIXES.md:887-901` |
| P217 full canonical | 4508 passed / 0 failed / 126 deselected + 35 subtests; static all pass; log `04fbf22d…` | `docs/INDEX.md:15`, closure review |
| P217 required gate | 387 passed + `STATIC_EXIT:0`; log `d4f18e4c…` | closure review `:10` |
| P217 closure review | READY `P0=0/P1=0/P2=3` at `50090985` (`af234e1d…`) | `2026-12-24_50090985_p217_closure.md` |
| Versions | cache `5.29`, graph semantics `86`, snapshot `2.0`, IR `3` | `TESTING.md:12`, card §16 |
| Fingerprint | `69e8b0ab144b` | `INDEX.md:15` |
| Post-P215.6 audit | P0=1 / P1=6 / P2=24 + observations at `5cc12a54` | `P215_POST_CLOSURE_AUDIT_ISSUES.md:7` |
| Verilator (design env) | `5.048 2026-04-26` at `/opt/homebrew/bin/verilator` | verified read-only this session |
| CI | macOS + Python 3.11/3.12 + pyslang only; **no Verilator** | `CI_PINS.md`, `TESTING.md:190-194` |
| `golden_mini` size | 55 buildable `.sv`/`.v` | reviewer count / `sim/tests/fixtures/golden_mini` |
| Existing mutation corpus | 20 SV tasks (`mutation_faults_gate.json`) | `tools/agent/task_corpora/mutation_faults_gate.json` |

> P215.6 / P217 closure verdicts are **historical and scoped to their frozen trees**. They do not
> cover the audit counterexamples; P218 must not quote them as proof that the P2 paths are clean.

### 0.2 Revision log r1 → r2 (review closure map)

| Review finding | r2 resolution |
|---|---|
| **P1-1** oracle derivation unsound | §2 rewritten: exhaustive truth-table **support** (Class T) + structural numeric rule cross-checked by Verilator (Class N); constant fill exhaustive/structural; generator has no `sv_query` import; AND/OR/XOR/ternary/shift generator self-tests; fanout multi-destination semantics fixed. |
| **P1-2** Python mutation tasks cannot run in the SV gate | §3.3 rewritten: **two** mechanisms — SV-level mutants in the existing corpus (Verilator) **and** a new Python-mutation harness (no Verilator, copy-tree → green→patch→red); per-task-type dependency stated; the "20+5 in one corpus" claim removed. |
| P2-1 observations not triaged | §8.0 observations table with disposition/owner. |
| P2-2 "shadow" conflicts with no-skip | §1/§9.4: no non-failing test; B0 lands only currently-true assertions; coverage gaps are a report artifact. |
| P2-3 B0 subset vs Q03/Q06 | §2.6/§9.1: explicit B0 enforced subset; bitwise/ternary/shift rows added with the B1 fix + red-first evidence. |
| P2-4 O-1 unbounded residual | §3.1: exact bounded residual multiset (fixture+pattern+count); any change fails. |
| P2-5 Q07 pin inaccurate | §3.2/§8.1: concrete negative test (bit 0 coarse_fallback, bits 1–3 unknown, never exact/verified) + KNOWN_LIMITATIONS per-bit note. |
| P2-6 content-change list omits I06 | §13.1: Q03/Q05/Q06/I05/I06 content-scan decision; I04/Q06 re-pin evidence stated. |
| P2-7 Verilator not pinned / version mismatch | §9.2/§12: `CI_PINS.md` pin `5.048`; `--check-table` version mismatch fails (exit 3) unless a justified regeneration; Verilator gates are manual closure preconditions (CI lacks Verilator). |
| P2-8 runtime optimistic | §9.3: B0 measures and records actuals; one batched testbench per fixture (compile once); scheduler approval if over budget. |
| P2-9 stale baseline/containing commit | header + §0.1: actual containing commit stated; PLAN/INDEX edits are scheduler bookkeeping. |
| P2-10 S02 location ambiguity | §8.2/§13: downgrade only when `data.get("version") == "1.0"`; absent envelope (direct `from_dict`/`from_json`) keeps the marker rule; three tests. |
| P2-11 contract-matrix collection mechanism | §6.1: `tools/gen_p218_contract_matrix.py --check` uses `pytest --collect-only`; unit test validates schema/reasons; unsupported rows require reason. |
| P2-12 priority labels contradict legend | §8 legend + tables reclassified (H only false-exact/crash). |
| P2-13 §15 decisions left open | §15 **records decisions** (no "reviewer should pick"). |
| P2-14 audit register not updated | §12 adds `P215_POST_CLOSURE_AUDIT_ISSUES.md` owner/phase/resolution update; AUDIT-S02 marked under S02. |
| P2-15 vague split trigger | §1.1/§7: pre-declared split checkpoint after B0+B1 with measurable triggers. |
| minor: pseudo-JSON vector, ledger base, fanout wording | §2.4 valid vector schema; §11 ledger `--base`; §2.3 fanout membership. |

---

## 1. Scope and phase plan

P218 is **one PLAN leaf with internal implementation phases**, gated by a pre-declared split
checkpoint (§1.1). Rationale: PLAN rev178 says "P218 收口后仅剩 P216"; creating separate PLAN leaves
is a scheduler/PLAN decision. Internal phases keep each WIP batch reviewable under Flow v2.

```text
B0  Harness (enforced subset only) + oracle generator + soundness/roundtrip/parity/traceability
    skeleton + Python/SV mutation harness scaffolding. Must land first (test-first for B1–B4).
B1  Query/bit semantic completeness (Q03 Q04 Q05 Q06; Q07 documented scope + pin)
B2  Snapshot/IR/cache validation + provenance (S02 S03 S04 S05; S06 contract qualification)
B3  Structural/dataflow invariants (I03 I04 I05 I06 I07 + --all/--canonical field parity)
B4  CLI/session/doc contract truthfulness (C03..C11 + observations folded in)
```

Phase order B0 → B1 → B2 → B3 → B4. Cross-phase rules:

- A P0/P1 discovered by any gate/audit is **isolated** (§7): fix + regression + version/baseline in
  its own WIP, independently reviewed before the remaining batch continues.
- Any serialized graph **content** change (candidate list in §13.1) bumps `GRAPH_SEMANTICS_VERSION`
  and recaptures baselines/fingerprint with an independent reason; order-only changes are covered by
  determinism/permutation tests, no silent re-pin.
- No fix may turn a red test green by editing the expectation; every changed expectation cites an
  independent oracle/contract record (Verilator capture, numeric rule, contract clause).

### 1.1 Pre-declared split checkpoint (P2-15)

After **B0 + B1** required gates are green and their WIP review is `P0=0/P1=0`, the scheduler checks
these measurable triggers **before opening B2**:

```text
S1  B0+B1 not green within the Flow v2 cap (r1 + one delta re-review).
S2  A B1 fix forced graph-content version/baseline churn that delayed B0 acceptance.
S3  Measured B0+B1 canonical runtime exceeds the §9.3 budget (without scheduler approval).
S4  B0+B1 WIP shows a new P0/P1 outside the P2 register.
```

If **any** trigger holds, split B2–B4 into separate PLAN leaves (scheduler edits PLAN); do not
improvise the split mid-flight. If none holds, continue B2–B4 in this leaf.

### 1.2 The 7 required semantic-correctness areas (PLAN) → harness mapping

| # | PLAN area | Durable artifact |
|---|---|---|
| 1 | Verilator differential: copy / part-select / signed-zero-trunc / concat-replicate / bitwise-ternary-shift / ascending-descending / width-delta / signedness / LSB offset; trace fanin/fanout/claim | §2 Class T+N oracle table; §6 matrix |
| 2 | Invariant sweep: endpoints resolve; parent/child bit metadata; driver_count from exact subset; no dangling typed endpoint; fanin/fanout reciprocity; paths vs dataflow; dedup keeps distinct condition | §3.1 |
| 3 | Soundness negatives: dynamic index, legacy IR, layout unknown, truncated/partial, missing contract never verified/exact | §3.2 |
| 4 | Serialization/determinism: load→to_dict→from_json→load provenance; edge order canonical; JSON tuple/list idempotent | §4 |
| 5 | Surface parity: CLI × GraphSession × direct API × snapshot load same conclusion | §5 |
| 6 | Contract traceability: SEMANTIC_CONTRACTS / BETA / QUERY_PROTOCOL / SNAPSHOT_SURFACE → positive + negative + oracle | §6 |
| 7 | Mutation: run_mutation_gate on new regressions; no allowlist growth; coverage matrix / skipped categories written | §3.3 + §9.5 |

---

## 2. Differential bit oracle (area 1) — P1-1 closed

### 2.1 Current state (read-only fact)

`tools/verilator_oracle.py` (201 lines) is a 3-case oracle (`bit`, `struct`, `latency`) with
hand-written SV/TB strings; it imports `sv_query` at module scope (`:25-27`). Its pytest hook
`sim/tests/usage/test_p201_2_verilator_oracle.py` is `@pytest.mark.opensource` +
`skipif(verilator is None)`, so it is **deselected in canonical and skipped when Verilator is
absent**. There is also `tools/agent/verilator_oracle.py` (elaboration oracle) and
`tools/agent/mutation_faults.py` (SV-mutation runner). P218 replaces the silent-skip pattern with a
checked-in table + a separate explicit regeneration gate.

### 2.2 Design — two oracle classes, both independent of sv_query

Expected values are produced **only** by Verilator and by the SystemVerilog numeric rule; the
generator never calls `sv_query` to compute an expected driver.

**Class T — exhaustive truth-table support (bounded free bits).**
Applies when a fixture's total free input bits `N ≤ K` (default `K = 12` → 4096 assignments; the
fixture author declares the free inputs; constants/shift amounts may be fixed parameters). For each
destination bit `j`:

```text
1. Enumerate all 2^N assignments in one Verilator testbench (compiled once; the TB loops the
   assignments and prints a truth table). Python parses the truth table only — the *values* are
   Verilator's; Python does only set math.
2. support_j = { input bit b : exists assignment x with value_j(x) != value_j(x with b flipped) }.
3. constant_j = (support_j empty) and value_j is identical over all assignments; record the value.
4. The fixture template declares control_bits_j (e.g. ternary sel, variable-shift amount).
   data_drivers_j = support_j \ control_bits_j.
```

This is exact Boolean support, not a single zero-vector probe. It handles AND/OR/XOR, ternary, fixed
and variable shift, concat/replicate, and small copy/part-select/signed fixtures. The truth table is
exhaustive, so constant fill is proven (support empty + value constant), not guessed from "all-zero +
all-one".

**Class N — structural numeric/operator rule + Verilator cross-check (wide fixtures).**
Applies when exhaustive enumeration is infeasible (wide buses). Expected mapping is derived from the
SV language rule — **assignment is LSB-aligned; declaration direction only changes which declared
index is the weight bit; out-of-range fill is 0 (unsigned) / the sign bit (signed); same-width
bitwise `& | ^ ~` is same-index; ternary selects the declared data bit per branch** — and
cross-checked with Verilator on walking-one / walking-zero vectors (compile once, loop vectors). This
covers the Q01 axis (copy/part-select/width/signed/asc-desc) and wide bitwise/ternary. It is
rule-derived (independent of `sv_query`) and Verilator-confirmed per fixture.

**Class T proves the operator rule; Class N applies the proven rule.** The Class T exhaustive
self-tests (§2.5) establish, on small fixtures, that same-index bitwise and per-branch ternary are
the correct supports; Class N then applies that proven rule to wide fixtures with a Verilator
cross-check, so "wide bitwise/ternary" is not an unproven structural assumption.

Both classes write the same table schema; the canonical table test (§2.3, §2.6) enforces both. A fixture
that is too wide for Class T is Class N; a fixture that is too wide for Class N's rule (e.g. a wide
variable shift amount) is out of the exact-driver matrix and handled by the soundness negatives
(§3.2) — never silently guessed.

### 2.3 Expected semantics: data drivers vs control, and multi-destination fanout

`trace fanin` reports **data** drivers; control/condition bits are separate contract surface. To avoid
an unsound comparison:

- The table records `support`, `control_bits`, `data_drivers`, and `constant` per destination bit.
- A generator self-test proves `data_drivers ⊆ support` and `support \ data_drivers == control_bits`
  for the authored fixtures, so a hand-declared data set is **proven** by exhaustive support.
- The canonical test compares `sv_query` fanin (normalized: sorted leaf ids; `1'b0`/`1'b1`) to
  `data_drivers`, and constants to `constant`.
- Control bits: where the contract requires condition metadata (procedural if/else), assert it; for
  continuous ternary, condition metadata loss is the pre-existing observation OBS-Q2 (§8.0) and is
  **documented, not newly gated**.
- **Fanout (multi-destination):** for every mapped source bit `s → dst bit d`, assert
  `d ∈ trace_fanout(s)` and that the previously-wrong (reversed) destination is **not** in
  `trace_fanout(s)` for that same mapping. Do **not** assert set equality (one source bit may feed
  many destinations); the table records the expected destination set per source bit and the test
  asserts membership + absence of the reversed mapping.

### 2.4 Fixture, vector, and testbench schema (valid JSON)

```json
{
  "verilator_version": "5.048 2026-04-26",
  "generated_by": "tools/verilator_oracle.py --matrix p218",
  "fixtures": [
    {"id": "and_small", "class": "T",
     "axes": {"op": "bitwise_and", "dir": "descending", "width": "equal", "signed": false},
     "source_sha256": "…",
     "free_inputs": ["a", "b"], "fixed_inputs": {"a_width": 4, "b_width": 4},
     "truth_table": [{"a": 0, "b": 0, "y": 0}, {"a": 0, "b": 1, "y": 0}],
     "expected": {"top.y[3]": {"support": ["top.a[3]", "top.b[3]"],
                               "control_bits": [], "data_drivers": ["top.a[3]", "top.b[3]"],
                               "constant": null}}},
    {"id": "copy_asc_extend_unsigned", "class": "N",
     "axes": {"op": "copy", "dir": "ascending", "width": "extend", "signed": false, "lsb": 0},
     "source_sha256": "…",
     "vectors": [{"a": 0, "y": 0}, {"a": 8, "y": 8}, {"a": 1, "y": 1}],
     "expected": {"top.y[4]": {"support": ["top.a[3]"], "data_drivers": ["top.a[3]"], "constant": null},
                  "top.y[3]": {"support": [], "data_drivers": [], "constant": 0}}}
  ]
}
```

One Verilator testbench per fixture enumerates/loops all vectors/assignments and prints results;
compile once, run once. Do not spawn Verilator per vector.

### 2.5 Generator independence + self-tests (P1-1)

- New module `tools/p218_oracle_gen.py` imports **only** stdlib + `subprocess` (Verilator) + fixture
  templates; it must not import `sv_query`. `tools/verilator_oracle.py --matrix p218` delegates to
  it; the legacy `bit`/`struct`/`latency` cases keep their `sv_query` imports (and may lazy-import).
- `test_p218_oracle_generator_independence` does an AST scan: the p218 generator module has no
  `sv_query` import, and a runtime guard asserts `sv_query` is absent from `sys.modules` at the end
  of a generation call.
- Generator self-tests (`test_p218_oracle_generator_selfcheck`) prove the method itself, using the
  counterexamples from review r1:
  - `y = a & b`: support `= {a[j], b[j]}` (not empty).
  - `y = a | b`: support `= {a[j], b[j]}` (not empty).
  - `y = a ^ b`: support `= {a[j], b[j]}` and `constant is None` (not falsely constant).
  - `y = sel ? a : b`: support includes `sel` and both data bits; `control_bits = {sel}`.
  - `y = a >>> s`: support includes the sign/data bits and the shift-amount bits; fixed shift amount
    gives support `= {data bit}` or constant (F4).
  These self-tests run without `sv_query` and without trusting the table under test.

### 2.6 B0 enforced subset vs B1-added rows (P2-3)

- **B0** generates and enforces only fixtures that are **currently true at design base**: Class N
  copy/part-select/width/signed/asc-desc (Q01 already fixed) and Class T fixtures whose bitwise/
  ternary/shift query path is not yet fixed are **not** in the B0-enforced table.
- **B1** adds the Q03/Q06 bitwise/ternary/shift fixtures + table rows **in the same commit as the
  fix**, with red-first evidence (the new table-test case fails on the pre-fix tree and passes after).
- Until then those rows are in the §9.5 coverage matrix as "uncovered, owner B1", not a skip/xfail.

---

## 3. Invariant sweep, soundness negatives, mutation (areas 2, 3, 7)

### 3.1 Invariant sweep — `sim/tests/regression/test_p218_invariants.py`

One bounded sweep over `golden_mini` (55 buildable) + `fixtures/p218`; metadata only, no Verilator.
Assertions are added **only with the fix that makes them true** (§9.4). Known residuals are asserted
as an **exact bounded multiset**, not excluded:

| Invariant | Assertion | Owner |
|---|---|---|
| Endpoints resolve | every non-`None` typed `src_end`/`dst_end` id is a node; for DRIVER edges `dst_end` names `edge.dst` (or its declared base/bit) | **I05** (14 dangling + 11 function-dst at base) |
| Parent/child bit metadata | packed member ranges within parent width; semantic slices consistent under min/max | gate on fixes |
| O-1 bounded residual | `parent_range_out_of_bounds` violations equal the exact checked-in multiset `{(golden_dataflow_39, "iteration[1..3]", 20), (golden_dataflow_41, {"c[-1]","c[1:-1]","g[0:-1]","p[0:-1]"}, 4)}`; any new/removed violation fails | pre-existing residual, bounded (P2-4) |
| `driver_count` from exact subset | `driver_count == len(distinct exact drivers)`; empty drivers ⇒ 0 | **Q04** |
| Reciprocity | no exception on unknown fanout/fanin; unknown nodes counted, not iterated | **I03** |
| paths vs dataflow | reachability parity on the bus-pair + part-select corpus | P217 I01 (hold; extend `--all`/`--canonical`) |
| Dedup keeps condition | two distinct condition lanes → both conditions represented | **I04** |
| Edge identity | distinct typed endpoints are distinct | **I06** |
| Value identity | `to_dict == from_dict(to_dict)` (tuple/list normalized) | **I07** |

O-1 is a **bounded residual assertion** (fixture + pattern + exact count), not a fixture allowlist:
any change (new fixture, new violation, changed count) fails the test. `KNOWN_LIMITATIONS.md` records
the same residual and its scope.

### 3.2 Soundness negatives — `test_p218_soundness_negatives.py`

For each state, assert the query/claim **never** returns `verified`/`exact`; it must be an explicit
unknown (marker-only where the contract says marker-only):

| Negative state | Fixture | Required outcome |
|---|---|---|
| dynamic index read | `y = mem[idx]` | claim `unknown`, `unknown_kind=dynamic_index`, no `query_unknown` (P217 Q02 held) |
| legacy IR | marker-less payload | `legacy_expression_mapping`, never exact |
| layout unknown | placeholder/`(1,0)` width | explicit unknown kind, not verified |
| truncated/partial | reciprocity sample truncated | `coverage_complete=false`, not `verified` |
| missing contract | claim field absent | `status=unknown`, `unknown_kind=unverifiable` |
| v1 envelope + current IR marker | crafted v1 payload | **legacy** (S02 fix) |
| ambiguous/unknown target | session `drivers`/`loads` | failure code, never `ok:true,count:0` (P217 C02 held) |
| **Q07 packed-multidim** | `mdim2.sv` (`y=p[0]`) | `y[0]` is `coarse_fallback=true`/`precision="bus"` (not exact/verified); `y[1..3]` are `unsupported_expression_mapping` unknown; never `verified`; per-bit inconsistency documented in `KNOWN_LIMITATIONS` |

The Q07 row is the concrete soundness pin (P2-5): it proves the accepted scope cannot silently
upgrade to a false exact/verified answer.

### 3.3 Mutation — two mechanisms (P1-2 closed)

The existing `tools/run_mutation_gate.py` → `tools/agent/mutation_faults.py` **mutates SV source and
runs a CLI query**; it cannot patch Python or run pytest (`mutation_faults.py:139-173`). P218 therefore
uses two distinct, executable mechanisms:

**M-A — SV-level mutants (existing corpus; Verilator required).**
Extend `mutation_faults_gate.json` with tasks whose `source` is an SV fixture and whose
`mutation.old/new` alter RTL, `expect` query facts (the existing schema). Examples: `assign y=a` →
`assign y=b` (oracle must detect the swap); a dynamic-index fixture whose static/dynamic result must
differ. These test the end-to-end query path at the RTL level. `run_mutation_gate.py` stays
`return 2` when Verilator is absent (explicit gate error). **Dependency: Verilator.**

**M-B — Python-implementation mutants (new harness; no Verilator).**
New `tools/run_python_mutation_gate.py` + `tools/agent/task_corpora/python_mutation_gate.json`:

```json
{"id": "p218_dst_reversal",
 "file": "src/sv_query/trace/core/builder/passes/endpoint_compiler.py",
 "old": "<exact snippet>", "new": "<mutant snippet>",
 "test": "sim/tests/regression/test_p218_bit_oracle_table.py::test_ascend_width"}
```

Harness per task (isolated temp copy, never the repo):
1. materialize a temp tree (`git archive HEAD src sim/tests tools pyproject.toml` or a bounded
   copytree of the needed paths);
2. run the unmutated test → must **pass** (green-first);
3. apply the textual `old→new` patch in the temp tree → rerun → must **fail** (red);
4. discard the temp tree; assert the repo is unchanged; timeout per task.
A task whose unmutated test fails is `invalid` (not a pass). No Verilator needed. Runtime is a
closure/required gate, not canonical.

**Red-first regression requirement.** Every P2 fix additionally ships a regression that fails at the
design base and passes after the fix; the phase WIP records the base-fail evidence. This covers fixes
not represented in either mutation corpus.

**No allowlist growth.** New SV tasks are new corpus entries, not allowlist lines; the Python harness
has no skip list (an omitted task is a missing coverage row, not a pass). `check_semantic_regex.py`
allowlist is untouched; any heuristic removal records the count with an independent reason.

---

## 4. Serialization / determinism (area 4) — `test_p218_roundtrip_determinism.py`

| Check | Assertion | Owner |
|---|---|---|
| Provenance preserved | `load_snapshot → to_json → from_json → save → load` stays legacy; fresh stays fresh | P217 S01 (hold); S02 |
| Edge order canonical | live == `from_dict` == cache hit == snapshot for edge order and chosen path | P217 I02 (hold) |
| Value idempotence | `to_dict == from_dict(json roundtrip).to_dict()`; `extra.width`/`func_info` same type (tuple vs list) | **I07** |
| Cache hit vs miss | same source + query → identical evidence; pre-fix cache misses after a content version bump | §13 version rule |
| Permutation | fingerprint sha invariant under edge-list permutation; content change changes it | P217 P1-C (hold) |
| Hash-seed determinism | `paths --all` identical across `PYTHONHASHSEED=1/2/3` | P217 I01 (hold) |

Runtime: small fixture set; only 2 two-process cache probes — measured at B0 (§9.3).

---

## 5. Surface parity (area 5) — `sim/tests/cli/test_p218_surface_parity.py`

Parametrized matrix over a **semantic projection** (not byte equality):

```text
query:   drivers, loads, paths(--directed), dataflow analyze, verify claim, verify consistency
surface: CLI (run_cli.py subprocess) × GraphSession (in-process) × direct API × snapshot-loaded
project: signal id set (sorted), precision/resolution, claim status, error_code, found/is_reachable
```

Cases (minimum): exact bus copy, part-select (I01), dynamic read (soundness), unknown target
(failure parity), empty check set (C01), v1+marker snapshot (S02), cache hit vs snapshot.
Compare the semantic projection because session/CLI envelopes differ by design (`BETA_CONTRACT.md:66-105`,
`LOCAL_GRAPH_SESSION.md`). Unsupported rows (`stats` in session) are recorded with a reason, not
dropped. One CLI process per query group (`--json`); runtime measured at B0.

---

## 6. Contract traceability (area 6) + deterministic matrix

### 6.1 Traceability matrix and collection mechanism (P2-11)

Checked-in `docs/dev/p218_contract_matrix.json`, one row per normative clause:

```json
{"clause": "SEMANTIC_CONTRACTS#4.1 verified",
 "positive": "sim/tests/regression/test_p218_invariants.py::test_driver_count_from_exact_subset",
 "negative": "sim/tests/regression/test_p218_soundness_negatives.py::test_dynamic_claim_unknown",
 "oracle": "tools/oracle/p218_bit_oracle.json#and_small",
 "surface": ["cli", "session", "api", "snapshot"]}
```

Clauses (minimum): `SEMANTIC_CONTRACTS` §4 (verified/contradicted/unknown), §5 (snapshot), §7
(determinism); `BETA_CONTRACT` §4 (bit precision), §6 (snapshot surface), §7 (failure semantics);
`QUERY_PROTOCOL_EN` (unknown vs false, op list); `SNAPSHOT_SURFACE` (field/command matrix). Add a
clause for the query observation: **"`verify consistency verified=true` means the selected checks
found no violation, not that the endpoint semantic mapping is correct"** (OBS-Q1), citing the P0 that
passed consistency but had a wrong mapping.

**Collection mechanism** (not a naive string check): `tools/gen_p218_contract_matrix.py --check`
runs `pytest --collect-only -q sim/tests` (bounded timeout), parses node ids, and asserts every
`positive`/`negative` reference exists, every matrix fixture exists, and every `unsupported` surface
row has a non-empty `reason` and appears in the §9.5 coverage matrix. The lightweight canonical
`test_p218_contract_traceability.py` validates the JSON schema + non-empty positives/negatives +
reasons (no pytest-in-pytest); the heavier `--check` runs in the required gate.

### 6.2 Deterministic matrix (fixtures under `sim/tests/fixtures/p218/`)

Fixed axes (any fuzz uses recorded seeds):

| Axis | Values |
|---|---|
| op | copy, part-select, concat/replicate, bitwise `& \| ^ ~`, ternary, shift `<< >> >>>` |
| direction | descending, ascending, non-zero LSB (`[7:4]`/`[4:7]`) |
| width | equal, dst>src (extend), dst<src (truncate) |
| signedness | unsigned zero-extend, signed sign-extend, literal fill, repeat |
| source shape | input bus, literal, packed struct member, packed-multidim element, static memory read, dynamic memory read |
| surface | drivers, loads, claim(driver/bit/path), consistency |
| representation | live, JSON roundtrip, cache hit, `--from-snapshot` |
| provenance | fresh/exact, legacy-IR, layout-unknown, dynamic, truncated/partial |

Each cell has an expected outcome (exact mapping / explicit unknown / verified-contradicted-unknown),
a test id, and an oracle ref. The matrix is the coverage record; "skipped categories" are listed with
reason (§9.5).

---

## 7. P0-isolation + split discipline (required)

P217's WIP review (`2026-12-24_be46c8f9_p217_wip.md` P2-4) recorded that all 7 fixes landed together
with no P0-only WIP review; closure retroactively re-derived Q01. P218 must not repeat this:

1. If a gate/audit finds a **P0/P1**, freeze the branch, land only that fix + failing→passing
   regression + any version/baseline change, and get an independent read-only review **before**
   resuming P2 batches.
2. Record the review verbatim under `docs/validation/reviews/` + a ledger round; implementer
   self-review is invalid (AGENTS rule 14).
3. Update `AGENT_WORKFLOW_RECORD.md` §3.2 / `CODE_REVIEW_PROTOCOL.md` with this rule for hardening
   leaves (docs-only; scheduler bookkeeping).
4. The pre-declared split checkpoint (§1.1) is checked after B0+B1; a split is a scheduler PLAN edit,
   not an improvisation.
5. P217 deviation stays historical; P218 closure states whether any P0/P1 occurred and how isolated.

---

## 8. P2 triage — all 24 + AUDIT-S02 + observations

Legend (P2-12 fixed): **H** = false `verified`/exact or crash; **M** = wrong/completeness/consistency;
**L** = docs/latent. **Fix** = owned by P218 in the phase; **No-action** = accepted residual with a
written pin (never a silent skip). Line numbers from the audit at `5cc12a54`; re-verify at base.

### 8.0 Per-report observations (P2-1)

| Obs | Source | Disposition | Owner |
|---|---|---|---|
| OBS-S1 deep JSON nesting → `RecursionError`/`E_INTERNAL` on `snapshot list` | snapshot report | Fold into **S05** (depth/shape guard → structured error) | B2 |
| OBS-S2 same invalid snapshot yields `E_INVALID_REQUEST`/`E_INVALID_INPUT`/`E_INTERNAL` | snapshot report | Fold into **C08/S04** (one invalid-snapshot taxonomy) | B2/B4 |
| OBS-Q1 `verify consistency` `verified=true` on the P0 wrong mapping | query report | Contract-traceability clause + `SEMANTIC_CONTRACTS` note ("consistency ≠ semantic mapping") | B0/B4 |
| OBS-Q2 continuous-ternary bit condition/conflict `possible` (existing pin, not new) | query report | **No-action** (documented; `test_p215_3_2d_constant_repeat.py:700+`) | B4 doc |
| OBS-C1 session accepts `capabilities` but it is not in `ops`/`builtin_ops` | CLI report | Fold into **C03** (list serve-only `capabilities` or document it) | B4 |
| OBS-C2 `KNOWN_LIMITATIONS` §3.17 stale (`Session.execute` / `request_id`) | CLI report | Docs fix | B4 |
| OBS-C3 `KNOWN_LIMITATIONS` §3.23 internally contradictory (old `instances` block) | CLI report | Docs fix | B4 |
| OBS-C4 snapshot is point-in-time (no freshness detection) | CLI report | **No-action** (not a defect; docs already say so) | B4 doc |
| OBS-I1 `parent_range_out_of_bounds` reproduces (2 fixtures) | invariants report | **Bounded residual assertion** in §3.1 (+ `KNOWN_LIMITATIONS`) | B0/B3 |

(The summary counts 7 observations; the four reports name the rows above. All are triaged here; none
is left unowned.)

### 8.1 Query / bit semantics (`AUDIT-Q`) — B1

| ID | Sev | Pri | Class | Decision | Rationale / reference |
|---|---|---|---|---|---|
| Q03 | P2 | M | false unknown on supported `& \| ^ ~` / ternary; exactness depends on unrelated source-bit materialization | **Fix** | `endpoint_compiler.py:733-760`, `expr_bit_mapping.py:444-465`, `signal_traversal.py:617-625`; contradictory pins `test_p215_4c:870-894` vs `test_expr_bit_mapping:46-56`. Deterministic source-bit materialization via the shared path; content scan §13.1. |
| Q04 | P2 | M | `drivers=[]` but `driver_count=1` | **Fix** | `trace_common.py:510-517,397-419`, `signal_traversal.py:641-649`, `trace.py:574-595`; P215.4c `:744-746`. Derive count from exact subset. |
| Q05 | P2 | M | dynamic read over-taints static sibling reads (false unknown) | **Fix** | `marking.py:624-633`, `trace_common.py:245-255`, `trace.py:483-484,543-544`; preserve dynamic-**write** taint (`test_trace_dynamic_index.py:135-139`), add a read-only boundary. |
| Q06 | P2 | M | packed-struct 1-bit member unknown despite exact direct constant | **Fix** | `signal_traversal.py:669-712`; P215.4c row 9 `:666`. Direct typed edge wins over parent-concat unknown; re-pin evidence in §13.1. |
| Q07 | P2 | M | packed-multidim element loses per-bit exactness (`y=p[0]`) | **No-action** (documented scope + soundness pin) | `expr_bit_mapping.py:225-233,513-516,401-413`; F7 allows "false unknown **or** documented scope". Concrete pin in §3.2 (bit 0 coarse, bits 1–3 unknown, never verified); `KNOWN_LIMITATIONS` per-bit note. |

### 8.2 Snapshot / IR / cache (`AUDIT-S`) — B2

| ID | Sev | Pri | Class | Decision | Rationale / reference |
|---|---|---|---|---|---|
| **S02** (AUDIT-S02) | P2 | **H** | v1 envelope + current IR marker accepted as fresh → false exact | **Fix** | `models.py:109-117`; contract `P215_5…:202,377-381`. Downgrade only when `data.get("version") == "1.0"`; absent envelope (direct `from_dict`/`from_json`) keeps the marker rule (P2-10). Tests: v1+marker→legacy, direct roundtrip→fresh, v2+marker→fresh. |
| S03 | P2 | M | `save()` coerces explicit `graph_version:null` to 1.0 | **Fix** | `snapshot_manager.py:201` conflates present-null with absent; distinguish; test both. |
| S04 | P2 | M | non-hashable version/kind → `TypeError` not `ValueError` | **Fix** | `snapshot_schema.py:72,107`; type/hashability guard → structured invalid-snapshot error; fold OBS-S2 taxonomy. |
| S05 | P2 | M | malformed `nodes`/`edges` accepted; empty containers → empty graph; deep nesting | **Fix** | `models.py:949,1009`, `snapshot_schema.py:114-116`; structural + depth guard; valid snapshots unaffected; fold OBS-S1. |
| S06 | P2 | L | "old reader rejects v2" false for old public `SignalGraph.load_snapshot` | **No-action** (docs qualification) | old code `0442b28e:models.py:1141-1149`; contract `P215_5…:224-229,242`. Cannot patch released binaries; qualify the matrix (Manager/Tracer/CLI reject; old classmethod does not). |

### 8.3 CLI / session / docs (`AUDIT-C`) — B4

| ID | Sev | Pri | Class | Decision | Rationale / reference |
|---|---|---|---|---|---|
| C03 | P2 | M | `session.request.op` stale 7-op string vs `ops` 10 + builtin | **Fix** | `session.py:65,66,69`; derive from `ops + builtin_ops`; fold OBS-C1 (serve-only `capabilities`); contract test. |
| C04 | P2 | L | descriptor advertises `--no-cache`; `session --serve` has none | **Fix** (descriptor) | `session.py:64`, `session_cmd.py:89-97,60-62`, `LOCAL_GRAPH_SESSION.md:47-49`. Remove `[--no-cache]`; serve cache always on; doc note. |
| C05 | P2 | M | session `dataflow` unresolved → `E_HANDLER_FAILED` | **Fix** | `graph_session.py:336-337` vs `:317-320`; map to `SignalNotFoundError`; parity test. |
| C06 | P2 | M | documented `E_FILELIST_NOT_FOUND` never emitted | **Fix** (emit, decision §15-D2) | `cli/_common.py:76-77`, `cli/errors.py:70,48`, `_recovery.py:53`, `ERROR_RUNBOOK_EN.md:29`. Emit at the single filelist-resolution site; parity test. |
| C07 | P2 | M | documented `E_TARGET_NOT_FOUND` never emitted | **Fix** (emit, decision §15-D2) | `ERROR_RUNBOOK_EN.md:35`; enum/recovery exist. Emit for missing scope/instance targets; parity test. |
| C08 | P2 | M | missing-MIG snapshot: `instances`→`E_SNAPSHOT_NO_MIG`, `drivers`→`E_INTERNAL`/`E_HANDLER_FAILED` | **Fix** | `unified_tracer.py:132-141`, `cli/errors.py:126-130`, `session.py:232-248`, `instances.py:48-50`, `BETA_CONTRACT.md:83-85`. Give `SnapshotCapabilityError` an `error_code`; fold OBS-S2. |
| C09 | P2 | L | USER_GUIDE session verify_consistency text stale | **Fix** (doc) | `USER_GUIDE_EN.md:160-162`; all three checks implemented (`session.py:81-83`, `test_p199_4:54-66`). |
| C10 | P2 | L | `LOCAL_GRAPH_SESSION.md` status contradicts §4 | **Fix** (doc) | `LOCAL_GRAPH_SESSION.md:3` vs `:71-88`. |
| C11 | P2 | M | session `version` accepts non-mapping `arguments` | **Fix** | `session.py:134-135,139,213`; validate like other ops (one contract). |

### 8.4 Structural / path / dataflow invariants (`AUDIT-I`) — B3

| ID | Sev | Pri | Class | Decision | Rationale / reference |
|---|---|---|---|---|---|
| I03 | P2 | **H** | reciprocity `TypeError` on unknown neighbor | **Fix** | `consistency.py:65,86,155`; P215.4c `:804`; guard `None`, count unknown; 8/74 fixtures crash. |
| I04 | P2 | M | dedup drops a distinct condition path | **Fix** | `dataflow.py:158-175,940,980-985`; include condition in the key; assert both; re-pin evidence §13.1. |
| I05 | P2 | M | typed `dst_end` dangling/wrong | **Fix** (graph content, §15-D4) | `endpoint_binder.py:108-109`, `snapshot_schema.py:84-103`; check `driver.dst == edge.dst` + node existence; version bump if content changes. |
| I06 | P2 | L | duplicate predicate ignores endpoints/precision | **Fix** (content scan §15-D4) | `models.py:665-676`; add endpoints/precision to the key; content scan decides version bump. |
| I07 | P2 | M | JSON/cache roundtrip not value-idempotent | **Fix** | `layout_resolver.py:263`, `models.py:858,921,1071`; normalize consistently; equality + cache-hit test. |

### 8.5 Named P217 residuals

| Residual | Decision | Owner | Rationale |
|---|---|---|---|
| `--all`/`--canonical` normalized arrays omit `path_src`/`path_dst`/`endpoint_normalized` | **Fix** | B3 | C-259 / closure `:57-59`; `KNOWN_LIMITATIONS.md:135-139`. Attach per element or a documented mode note. |
| `test_p200_13` comment misattributes 2 scanner removals | **Fix** (L) | B0/B1 | closure addendum P2-2; assertion `2543` is right. |
| C-259 duplicated sentence pair | **Fix** (L) | B4 docs | closure addendum P2-1. |

### 8.6 Triage summary

- **Fix now in P218: 22** (Q03,Q04,Q05,Q06; S02,S03,S04,S05; C03–C11; I03–I07) + the
  `--all`/`--canonical` residual + 2 docs nits + 5 observations folded in.
- **No-action (documented): 2** — **Q07** (documented scope + real soundness pin) and **S06**
  (cannot patch released old binaries; qualify contract). Plus OBS-Q2/OBS-C4 (not defects).
- **AUDIT-S02** = snapshot **S02**; counted once in the 24 and tracked by name; resolved under S02.
- **Priority**: **H** — S02, I03. **M** — Q03,Q04,Q05,Q06,Q07, S03,S04,S05, C03,C05,C06,C07,C08,
  C11, I04,I05,I07. **L** — S06, C04,C09,C10, I06, docs nits.

---

## 9. Gate additions, coverage matrix, runtime

### 9.1 New canonical tests (no Verilator, no skip; B0 enforced subset)

```text
sim/tests/regression/test_p218_bit_oracle_table.py        (Class T+N enforced subset; B1 adds rows)
sim/tests/regression/test_p218_oracle_generator_selfcheck.py   (AND/OR/XOR/ternary/shift)
sim/tests/regression/test_p218_oracle_generator_independence.py (AST: no sv_query import)
sim/tests/regression/test_p218_invariants.py              (incl. exact O-1 residual)
sim/tests/regression/test_p218_soundness_negatives.py     (incl. Q07 pin)
sim/tests/regression/test_p218_roundtrip_determinism.py
sim/tests/cli/test_p218_surface_parity.py
sim/tests/unit/test_p218_contract_traceability.py         (schema/reasons; heavy check is a tool gate)
```

Fixtures `sim/tests/fixtures/p218/`; oracle `tools/oracle/p218_bit_oracle.json`; matrix
`docs/dev/p218_contract_matrix.json`.

### 9.2 Closure/regeneration gates (Verilator / Python; explicit failure, no skip)

```bash
python3 tools/verilator_oracle.py --matrix p218 --check-table   # Verilator; exit 2 absent, 3 version mismatch
python3 tools/run_mutation_gate.py                              # SV mutants; Verilator; exit 2 absent
python3 tools/run_python_mutation_gate.py                       # Python mutants; no Verilator
python3 tools/gen_p218_contract_matrix.py --check               # collect-only + matrix refs
```

- Verilator pin: `CI_PINS.md` records `5.048 …`. `--check-table` compares `verilator --version` to the
  table's stored `verilator_version`; mismatch → exit 3 with a diff, allowed only via
  `--regenerate --justify <reason/sha>` (reviewed), never silent.
- CI has no Verilator; the two Verilator gates are **manual closure preconditions** recorded in the
  closure artifact. The Python-mutation and contract-matrix gates are CI-runnable and go in the
  required gate.
- Dependency per task type is explicit: SV mutants + oracle regeneration need Verilator; Python
  mutants + contract matrix do not.

### 9.3 Runtime (measured at B0, not asserted)

| Suite | Provisional target | Rule |
|---|---|---|
| oracle table (Class T+N subset) | < 10 s | measured; no per-vector Verilator |
| invariants (55 fixtures) | < 60 s | one loop; measured |
| soundness / roundtrip / parity / traceability | < 15 / 20 / 45 / 5 s | measured |
| Verilator regeneration | < 10 min | one TB per fixture, compile once, loop vectors |
| Python mutation | < 2 min | 5 tasks, temp tree |

B0 must publish measured wall times; if over budget, split fixtures or get scheduler approval. Do not
claim a runtime that was not measured.

### 9.4 No silent skips / no allowlist / no special-case fixes

- Every new test runs or fails; `skip`/`xfail` for semantic expectations is forbidden.
- A currently-false invariant gets its assertion **with the fix**; until then it is a P2-register row
  + coverage-matrix "uncovered, owner Bx", never a non-failing "shadow" test (P2-2).
- Verilator-dependent checks are external gate steps with explicit exit codes; the coverage matrix
  records "not run in canonical; required at closure".
- Every fix converges to one shared resolver; multi-site errors require a consumer inventory
  (`REPAIR_PLAYBOOK.md`). No prefix/suffix or per-callsite branch.

### 9.5 Coverage matrix (explicit skipped/uncovered)

A closure table lists construct × surface × outcome × test id × oracle, plus **skipped categories**
with reason. At design time: Q07 packed-multidim exactness (documented scope, soundness pinned),
S06 old-reader compat (docs), O-1 parent-range (bounded residual), OBS-Q2 continuous-ternary
condition (documented), Verilator regeneration (closure gate, not canonical), and B1 bitwise/ternary
rows until their fix lands.

---

## 10. Semantic rule card (extends P217 S1–S10)

```text
A1 Oracle independence: expected semantic values come from Verilator or the SV numeric rule and are
   checked in; they are never computed by the implementation under test at assertion time.
A2 Differential coverage: every accepted/required construct has a positive test, a negative control,
   and a mutation that makes it red (TESTING.md 语义测试 four questions). For Class T, expected is
   exhaustive Boolean support (not a single-vector sensitivity probe); constant fill is exhaustive.
A3 Soundness first: dynamic / legacy / layout-unknown / truncated / missing-contract / v1+marker
   must never be verified/exact; only an explicit unknown (marker-only where the contract says so).
A4 Determinism: same source + query => identical evidence across live / JSON / cache / snapshot; JSON
   value types are idempotent (tuple/list normalized).
A5 Surface parity: CLI / GraphSession / direct API / snapshot agree on the semantic projection.
A6 Traceability: every normative clause maps to positive + negative + oracle; collected, not string-
   matched.
A7 No silent coverage: no skip/xfail/allowlist; an unfixed issue is a documented residual with a
   bounded assertion/soundness pin, not an excluded test.
A8 Root cause: one shared resolver per mechanism; no per-callsite special case.
A9 Oracle regeneration is explicit: recorded Verilator version; missing => exit 2, mismatch => exit 3
   unless justified regeneration; no blind refresh.
A10 Serialized content change => GRAPH_SEMANTICS_VERSION bump + justified baseline/fingerprint
   recapture; order-only change => determinism/permutation tests, no silent re-pin.
A11 Version/scanner/claims pins change only with an independent reason; test count is never a
   correctness proof.
A12 Mutation is executable: SV mutants run through the SV gate (Verilator); Python mutants run through
   the Python gate (copy-tree green→patch→red); neither claim is made for the other.
```

---

## 11. Required gates and closure criteria

Per `TESTING.md` 门禁分层:

- **Each phase (middle):** target Bx tests + affected regressions + static gates
  (`check_semantic_regex.py`, `check_crap.py`, `check_docs.py --strict`, `./svq-plan check`,
  `./svq-ledger check --base process-2026-12-15.3`, `check_graph_fingerprint.py --check`, mypy/ruff
  for touched modules). No full canonical per phase.
- **P0 isolation:** §7.
- **Final closure on the frozen tree:** one full `bash tools/run_gates.sh` + the §9.2 gates
  (Verilator oracle/mutation, Python mutation, contract matrix) + independent **hardening audit**
  (new P0/P1 → reopen the register).

Closure criteria (all mandatory):

1. Checked-in oracle table generated by Verilator 5.048 (recorded); canonical table test green;
   generator self-tests (AND/OR/XOR/ternary/shift) and independence test green; self-mutation of the
   table is detected.
2. Invariant sweep green, incl. no dangling typed endpoint (I05), driver_count from exact subset
   (Q04), reciprocity no crash (I03), dedup conditions (I04), exact O-1 bounded residual, paths/
   dataflow parity (incl. `--all`/`--canonical` field parity).
3. Soundness negatives green: dynamic/legacy/layout/truncated/missing-contract never verified/exact;
   v1+marker (S02) legacy; Q07 pin (coarse/unknown, never verified).
4. Roundtrip/determinism green: provenance preserved, edge order canonical, tuple/list idempotent
   (I07), cache hit == miss.
5. Surface parity green; unsupported rows recorded with reason.
6. Contract matrix complete; `gen_p218_contract_matrix.py --check` green.
7. **Both mutation gates green** — SV mutants (Verilator) and Python mutants (no Verilator), with
   no allowlist growth and a written coverage matrix (incl. skipped categories).
8. All 24 P2 + AUDIT-S02 have owner/resolution; no skip/xfail; Q07/S06 residuals documented in
   `KNOWN_LIMITATIONS`; Q07 pin present; observations owned.
9. Full canonical on the frozen final tree + static all pass; independent closure/hardening audit
   `P0=0/P1=0`; any new P0/P1 reopens the register.
10. Docs/claims updated (§12); C-260 `verified`; INDEX/TESTING baseline updated by scheduler.

---

## 12. Docs updates (scheduler/closure, not this design)

| Doc | Update |
|---|---|
| `TESTING.md` | P218 adversarial-acceptance section: oracle table (canonical, no skip), Class T/N, Verilator regeneration (exit 2/3) + SV mutation + Python mutation gates, invariant/soundness/parity suites, measured runtime, no-skip/no-allowlist, coverage matrix pointer. |
| `AGENT_WORKFLOW_RECORD.md` | P0-isolation rule for hardening leaves; split checkpoint after B0+B1; oracle/mutation gates at closure. |
| `CODE_REVIEW_PROTOCOL.md` | P0/P1 found by a hardening gate ⇒ isolated fix + independent review; no batched close. |
| `CI_PINS.md` | Pin Verilator `5.048`; note CI lacks Verilator, so the two Verilator gates are manual closure preconditions. |
| `CLAIMS.md` | Add **C-260** (P218 hardening): differential coverage, soundness negatives, roundtrip/determinism, surface parity, traceability, mutation; each with gate command + log sha. |
| `KNOWN_LIMITATIONS.md` | Invariant A/③ status; Q07 packed-multidim per-bit scope + pin; S06 old-reader qualification; O-1 bounded residual; `--all`/`--canonical` field note; OBS-Q2/OBS-C4. |
| `SEMANTIC_CONTRACTS.md` | Cross-link A1–A12; "consistency ≠ semantic mapping" clause (OBS-Q1). |
| `SNAPSHOT_SURFACE.md` | Envelope-version/marker rule (S02); malformed-input error contract (S03/S04/S05). |
| `BETA_CONTRACT.md` | §7 error codes actually emitted (C06/C07/C08 decision §15-D2). |
| `QUERY_PROTOCOL_EN/ZH`, `ERROR_RUNBOOK_EN/ZH` | Emitted codes; session op list/`request.op`; `capabilities` serve-only note. |
| `P215_POST_CLOSURE_AUDIT_ISSUES.md` | **Update each P2 row** with owner/phase/resolution (fix/no-action); mark **AUDIT-S02 resolved under S02**; status OPEN → resolutions recorded (P2-14). |
| `docs/INDEX.md` | Index this card and (at closure) gate/closure evidence + baseline. |
| `CURRENT_TODO.md`, `PLAN.md` | Scheduler bookkeeping only. |

---

## 13. Dependencies, residual ownership, risks

### 13.1 Content-change list and version decision (P2-6)

For every fix that can change the serialized graph, run a base scan (node + edge multiset sha) and
record `0/0` (no change) or the change; a change bumps `GRAPH_SEMANTICS_VERSION` (86→87) + recaptures
baselines/fingerprint with an independent reason.

| Fix | Can change graph content? | Decision |
|---|---|---|
| Q03 source-bit materialization | yes (adds source bit nodes/edges) | scan; bump + recapture if changed |
| Q05 dynamic read taint | possible (`extra.dynamic` marking) | scan; bump if changed |
| Q06 packed-member precedence | query-result precedence; likely no graph content | scan; re-pin only if a golden changes |
| I05 binder endpoints | yes (`dst_end` values) | scan; bump + recapture if changed |
| I06 duplicate predicate | yes (retains previously collapsed typed edges) | scan; bump if any fixture has ≥2 distinct typed edges (base sweep says none, record 0/0) |
| I04 dedup conditions | no graph content (query `paths_count`/`all_conditions`) | re-pin with counterfactual evidence (2 paths / `s,t`) |
| I07 tuple/list normalization | no set/content change (value type only) | no version bump; equality test |

I04/Q06 may change existing query goldens; every changed golden cites the independent rationale
(counterfactual / direct typed edge) and no blind refresh.

### 13.2 Dependencies

- P217 closed (done); P216 external remains blocked and independent.
- Verilator 5.048 present at design time; the two Verilator gates are manual closure preconditions
  (CI lacks Verilator).
- Content changes in §13.1 require version/baseline recapture + independent review.
- S02 depends on envelope-version gating (S03/S04/S05 same module) — batch B2.
- `--all`/`--canonical` field parity depends on P217 I01 normalization — B3.
- Docs/claims/INDEX/register edits are scheduler/closure, not this design worker.

### 13.3 Residual ownership

| Residual | Owner | Disposition |
|---|---|---|
| Q07 packed-multidim exactness | B1/B0 doc | accepted scope; soundness pin + `KNOWN_LIMITATIONS` per-bit note |
| S06 old-reader compat | B2 doc | contract qualification; no code |
| O-1 `parent_range_out_of_bounds` | B0/B3 | exact bounded residual multiset + `KNOWN_LIMITATIONS` |
| OBS-Q2 continuous-ternary condition | B4 doc | no-action (existing pin) |
| OBS-C4 point-in-time snapshot | B4 doc | no-action (not a defect) |
| Verilator regeneration | closure | required gate on Verilator env; exit 2/3 |
| P2 fixes | B1–B4 | per §8; each with red-first test + oracle/contract cite |

### 13.4 Risks

| Risk | Mitigation |
|---|---|
| Oracle table stale / fixture drift | fixture `source_sha256` + `verilator_version`; regeneration gate diffs; generator self-tests |
| Oracle self-reference | p218 generator has no `sv_query` import (AST test); values from Verilator/numeric rule |
| Class T fixture too wide | bound `N ≤ K`; else Class N rule or soundness-only |
| Verilator absent in CI / version mismatch | canonical uses the checked-in table; gates exit 2/3; version pinned; record at closure |
| Invariant red on known P2 | assertion added with the fix; unfixed = coverage row, not xfail |
| Graph-content fix churn | §13.1 scan → version bump + recapture + independent review |
| 22 fixes exceed budget | pre-declared split checkpoint after B0+B1 (§1.1) |
| Surface-parity false failures | compare semantic projection; unsupported rows need reason |
| Mutation claim not executable | split into SV (Verilator) + Python (no Verilator) harnesses; no cross-claim |
| Error-code behavior change (C06/C07) | recorded decision §15-D2; parity tests + runbook update |
| Q07 no-action hides completeness | documented scope + real negative pin |

---

## 14. Task card (implementation, per phase)

```text
B0  harness:  p218_oracle_gen.py (no sv_query import) + table (Class T/N enforced subset) +
              selfcheck/independence + invariants (exact O-1) + soundness/roundtrip/parity/
              traceability skeletons + python_mutation harness scaffolding; measured runtime; docs.
B1  query:    Q03/Q04/Q05/Q06 fixes (+Q07 doc/pin); add bitwise/ternary/shift table rows red-first.
B2  snapshot: S02/S03/S04/S05 fixes + S06 doc; envelope/direct-roundtrip/malformed tests.
B3  invariants: I03/I04/I05/I06/I07 + --all/--canonical field parity; content scan → version bump.
B4  CLI/doc:  C03–C11 + observations; error-code/descriptor/doc tests.
closure:      frozen full run_gates.sh + §9.2 gates + independent hardening audit; C-260; scheduler
              updates PLAN/INDEX/TESTING/register.
```

---

## 15. Decisions recorded (r2 — no open choices)

- **D1 One leaf vs split:** one PLAN leaf with B0–B4 internal phases **and** the pre-declared split
  checkpoint after B0+B1 with triggers S1–S4 (§1.1). Split is a scheduler PLAN edit.
- **D2 C06/C07:** **emit** the documented codes (`E_FILELIST_NOT_FOUND`, `E_TARGET_NOT_FOUND`) at the
  single resolution sites; update runbook/recovery + parity tests. (A docs-only correction is a
  weaker fallback, not chosen.)
- **D3 Q07:** **document + soundness pin** (bit 0 coarse, bits 1–3 unknown, never verified);
  `KNOWN_LIMITATIONS` states the per-bit inconsistency. No exactness fix in this leaf.
- **D4 I05/I06:** **fix**; run the §13.1 content scan; bump `GRAPH_SEMANTICS_VERSION` + recapture if
  content changes (I05 expected; I06 recorded 0/0 if no fixture has distinct typed duplicates).
- **D5 Oracle transport:** checked-in Verilator table + canonical table test + explicit Verilator
  regeneration gate (exit 2 absent / exit 3 mismatch). Verilator-in-canonical rejected
  (CI availability/runtime/no-skip).
- **D6 Mutation:** **two** executable mechanisms — SV mutants (existing `run_mutation_gate.py`,
  Verilator) + new Python-mutation harness (`run_python_mutation_gate.py`, no Verilator); both
  closure gates; no cross-claim; red-first regression for every P2 fix.
- **D7 Verilator pin:** `CI_PINS.md` = `5.048`; version mismatch fails unless a reviewed
  `--regenerate --justify`; the two Verilator gates are manual closure preconditions (CI lacks it).
- **D8 B0 enforced subset:** copy/part-select/width/signed/asc-desc only; bitwise/ternary/shift rows
  are added in B1 with the fix + red-first evidence.
- **D9 O-1:** exact bounded residual multiset (fixture+pattern+count), any change fails; documented.
- **D10 Observations:** §8.0 dispositions (OBS-S1→S05, OBS-S2→C08/S04, OBS-Q1→contract clause,
  OBS-Q2/OBS-C4 no-action, OBS-C1→C03, OBS-C2/C3 docs, OBS-I1→bounded residual).
- **D11 Runtime:** B0 measures and records actuals; §9.3 provisional targets; scheduler approval if
  over budget; one batched testbench per fixture (compile once).
- **D12 S02 rule:** downgrade the IR marker only when `data.get("version") == "1.0"`; absent envelope
  (direct `from_dict`/`from_json`) keeps the marker rule; tests for v1+marker, direct roundtrip, v2.
- **D13 Contract matrix:** `tools/gen_p218_contract_matrix.py --check` uses `pytest --collect-only`;
  canonical test validates schema/reasons; unsupported rows need `reason` and coverage listing.
- **D14 Audit register:** update each P2 row + mark AUDIT-S02 under S02 (§12); scheduler/closure edit.

---

## 16. Design-review readiness (r2)

Ready for independent design re-review. Self-assessment: no P0/P1 in this card; no source/tests/
tools/PLAN/CLAIMS/INDEX change; baseline facts cited; P1-1/P1-2 closed with executable mechanisms;
all 15 P2s addressed; all 24 P2 + AUDIT-S02 + observations owned; decisions recorded (no open
choices); split checkpoint pre-declared.

Reviewer must independently: (a) re-check baseline facts against the containing commits; (b) confirm
the Class T support derivation + self-tests are sound for AND/OR/XOR/ternary/shift and the generator
has no `sv_query` import; (c) confirm the two mutation mechanisms are executable and correctly
scoped per dependency; (d) confirm no P2/observation is lost and the Q07/S06 no-action rationale and
pins are sound; (e) confirm the split triggers and version/content rules; (f) confirm the recorded
§15 decisions are acceptable or return P2. Design gate opens only at P0=0/P1=0.

**Not claimed:** no P2 is fixed here; P215.6/P217 closures do not cover the audit counterexamples;
this card is design-only and makes no correctness claim beyond the cited baselines.


## P218 B0–B1 closure and split (2026-12-25)

- B0 harness WIP review READY WITH CAVEATS P0=0/P1=0/P2=9.
- B1 initial WIP review NOT READY P0=1 (P218-B1-P0 nested `Concat & bitwise` false-driver).
- P0 fixed by `d1d29587`; delta WIP review READY P0=0/P1=0/P2=10.
- S4 trigger true → B2–B4 split into P219 (B2), P220 (B3), P221 (B4 + closure).
- P218 B0–B1 marked `<已完成>`; full canonical remains P221 closure gate.


## P218–P221 final closure

P218 B0–B1 (P0 fix), P219 B2, P220 B3, P221 B4 all complete; final full canonical 4703 passed / 0 failed / 126 deselected + static. Remaining P2s recorded in P221 closure review docs/validation/reviews/2026-12-25_eaf2cd4d_p221_closure.md. P216 is the only active leaf (blocked).
