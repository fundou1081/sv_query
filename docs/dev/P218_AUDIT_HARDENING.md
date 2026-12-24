# P218 — post-P215.6 audit hardening: durable adversarial acceptance + P2 triage (design card)

Date: 2026-12-24
Status: **DESIGN (r1)** — design-only. No source / tests / tools / PLAN / CURRENT_TODO /
CLAIMS / INDEX edit, no commit. Ready for independent design review.
Branch: `worker/p218-design` @ `99a2144c` (PLAN rev178).
Profile: [`arch_update`] (acceptance architecture) + bounded [`issue_fix`] batches for P2s.
Upstream: [`PLAN.md`](../../PLAN.md) rev178 P218 block (`:37-58`, `:2287-2305`),
[`P215_POST_CLOSURE_AUDIT_ISSUES.md`](P215_POST_CLOSURE_AUDIT_ISSUES.md) (24 P2 + AUDIT-S02),
the four raw audit reports under `docs/validation/2026-12-24_P215_POST_CLOSURE_AUDIT_*.md`,
[`P217_POST_CLOSURE_AUDIT_FIXES.md`](P217_POST_CLOSURE_AUDIT_FIXES.md),
[`TESTING.md`](../../TESTING.md), [`AGENT_WORKFLOW_RECORD.md`](AGENT_WORKFLOW_RECORD.md),
[`CLAIMS.md` C-259](CLAIMS.md), [`CODE_REVIEW_PROTOCOL.md`](CODE_REVIEW_PROTOCOL.md).

> This card records **what must become durable acceptance, how the harness is built, and how
> each P2 is owned**. It does **not** claim any P2 fixed, does **not** weaken a gate, and does
> **not** edit source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX.

---

## 0. Task card

```text
goal:              make the semantic-correctness acceptance durable and adversarial (so the same
                   class of miss cannot recur), and give every one of the 24 P2 + AUDIT-S02 an
                   explicit owner/resolution. No claim of full-domain correctness from test count.
inputs:            base 99a2144c (PLAN rev178); P217 closed at 50090985 (code freeze 782da7ab);
                   audit at 5cc12a54 (P0=1/P1=6/P2=24); 4 audit reports; P217 card + reviews;
                   TESTING.md; AGENT_WORKFLOW_RECORD.md; tools/verilator_oracle.py;
                   tools/run_mutation_gate.py.
scope:             (a) 7 semantic-correctness acceptance areas from PLAN P218 (Verilator differential,
                   invariant/soundness negatives, roundtrip/determinism, surface parity, contract
                   traceability, mutation/coverage matrix); (b) P2 triage + phase ownership.
out of scope:      new features; re-opening P217 fixes; changing contracts to match bugs; broad
                   Verilator parameterization of unrelated features; PLAN/INDEX bookkeeping (scheduler).
deliverables:      this card only. Implementation phase produces harness + phase fixes + docs + C-260.
forbidden:         --no-strict; skip/xfail masking; allowlist growth; blind golden/baseline/oracle
                   re-pin; test-count-as-correctness; string/regex semantics; per-callsite special-case
                   fixes; a second authority beside the named shared resolver.
```

Severity rule: `CODE_REVIEW_PROTOCOL.md:131` — a wrong answer reachable by a normal construct is
P0; a false `verified` is P1; audit-round P2s are this leaf's hardening register.

### 0.1 Baseline facts (cited, not re-asserted)

| Fact | Value | Source |
|---|---|---|
| Design base HEAD | `99a2144c`, branch `worker/p218-design` | `git log` |
| PLAN revision / current item | rev178, P218 `[前置: P217] <待做>` | `PLAN.md:31,37` |
| P217 closure | CLOSED at `50090985` (code freeze `782da7ab`) | `P217…FIXES.md:887-901` |
| P217 full canonical | 4508 passed / 0 failed / 126 deselected + 35 subtests; static all pass; log `04fbf22d…` | `docs/INDEX.md:15`, closure review |
| P217 required gate | 387 passed + `STATIC_EXIT:0`; log `d4f18e4c…` | closure review `:10` |
| P217 closure review | READY `P0=0/P1=0/P2=3` at `50090985` (`af234e1d…`) | `2026-12-24_50090985_p217_closure.md` |
| Versions | cache `5.29`, graph semantics `86`, snapshot `2.0`, IR `3` | `TESTING.md:12`, card §16 |
| Fingerprint | `69e8b0ab144b` | `INDEX.md:15` |
| Post-P215.6 audit | P0=1 / P1=6 / P2=24 at `5cc12a54` | `P215_POST_CLOSURE_AUDIT_ISSUES.md:7` |
| Verilator (design env) | `5.048 2026-04-26` at `/opt/homebrew/bin/verilator` | verified read-only this session |
| P218 current code change | none (design-only) | `git status` empty |

> P215.6 / P217 closure verdicts are **historical and scoped to their frozen trees**. They do not
> cover the audit counterexamples; P218 must not quote them as proof that the P2 paths are clean.

---

## 1. Scope and phase plan

P218 is **one PLAN leaf with four internal implementation phases plus a harness phase**. Rationale:
PLAN rev178 states "P218 收口后仅剩 P216"; splitting into separate PLAN leaves is a scheduler/PLAN
decision this worker cannot make. Internal phases keep each WIP batch reviewable under Flow v2
(r1 + one delta re-review), and let the scheduler split a leaf later if a batch exceeds budget or
surfaces P0/P1. Splitting is **recommended only if** phase B2/B3 shows graph-content change requiring
independent version/baseline churn that would delay B0 acceptance.

```text
B0  Harness + oracle + invariant/soundness/parity/traceability skeleton (shadow + enforced set)
    — must land first so B1..B4 fixes are test-first, not "fix then add test".
B1  Query/bit semantic completeness P2s        (Q03 Q04 Q05 Q06; Q07 documented scope)
B2  Snapshot/IR/cache validation + provenance  (S02 S03 S04 S05; S06 contract qualification)
B3  Structural/dataflow invariants             (I03 I04 I05 I06 I07 + --all/--canonical parity)
B4  CLI/session/doc contract truthfulness      (C03..C11)
```

Phase order is B0 → B1 → B2 → B3 → B4. Cross-phase rules:

- A P0/P1 discovered by any gate/audit during B1..B4 is **isolated**: fix + regression + any
  version/baseline change land in their own WIP and get an independent review **before** the
  remaining P2 batch continues (see §7). This is the P217 process correction, not optional.
- Any change that alters serialized graph **content** (possible in Q03/Q05/Q06/I05) must bump
  `GRAPH_SEMANTICS_VERSION` and recapture baselines/fingerprint with an independent reason; an
  order-only change must be covered by the determinism/permutation tests and not silently re-pin.
- No P2 fix may be "make the test green" by editing the expectation; every changed expectation
  must cite an independent oracle/contract record (Verilator capture, numeric rule, or contract
  clause), per P217 re-pin discipline.

### 1.1 The 7 required semantic-correctness areas (PLAN `:2288-2305`) → harness mapping

| # | PLAN area | Durable artifact (this card) |
|---|---|---|
| 1 | Verilator differential: copy / part-select / signed-zero-trunc / concat-replicate / bitwise-ternary-shift / ascending-descending / width-delta / signedness / LSB offset; trace fanin/fanout/claim | §2 parameterized differential + checked-in oracle table; §6 matrix |
| 2 | Invariant sweep: endpoints resolve; parent/child bit metadata; driver_count from exact subset; no dangling typed endpoint; fanin/fanout reciprocity; paths vs dataflow; dedup keeps distinct condition | §3 invariant sweep |
| 3 | Soundness negatives: dynamic index, legacy IR, layout unknown, truncated/partial, missing contract never verified/exact | §3.2 soundness negatives |
| 4 | Serialization/determinism: load→to_dict→from_json→load provenance; edge order canonical; JSON tuple/list idempotent | §4 roundtrip/determinism |
| 5 | Surface parity: CLI × GraphSession × direct API × snapshot load same conclusion | §5 surface parity |
| 6 | Contract traceability: SEMANTIC_CONTRACTS / BETA / QUERY_PROTOCOL / SNAPSHOT_SURFACE → positive + negative + oracle | §6 traceability |
| 7 | Mutation: run_mutation_gate on new regressions; no allowlist growth; coverage matrix / skipped categories written | §3.3 mutation + §9 coverage matrix |

---

## 2. Differential bit oracle (area 1) — reuse/expand `tools/verilator_oracle.py`

### 2.1 Current state (read-only fact)

`tools/verilator_oracle.py` (201 lines) is a 3-case oracle (`bit`, `struct`, `latency`) with
hand-written SV/TB strings and no parameter matrix. Its pytest hook
`sim/tests/usage/test_p201_2_verilator_oracle.py` is `@pytest.mark.opensource` +
`skipif(verilator is None)`, so it is **deselected in canonical and skipped when Verilator is
absent** — exactly the "silent coverage" pattern P218 must remove. There is a separate
`tools/agent/verilator_oracle.py` (elaboration oracle) and `tools/run_mutation_gate.py`
(20-task repo-only mutation corpus; explicit `return 2` when Verilator is missing).

### 2.2 Design — two-layer oracle

**Layer A: Verilator-derived checked-in oracle table (authoritative expected values).**
A generator (extend `tools/verilator_oracle.py`, new `--matrix p218`) emits a deterministic
table from a fixed fixture matrix (§6):

```text
tools/oracle/p218_bit_oracle.json
{
  "verilator_version": "5.048 2026-04-26",
  "generated_by": "tools/verilator_oracle.py --matrix p218",
  "fixtures": [
    {"id": "copy_asc_extend_unsigned",
     "axes": {"op":"copy","dir":"ascending","width":"extend","signed":false,
              "lsb":0,"src":"input","dst":"input"},
     "source_sha256": "…",
     "vectors": [[a=0x0,b=0x0],[a=0xF,b=0x0],[a=0x1,b=0x0],…],
     "expected": {"top.y[4]": ["top.a[3]"], "top.y[3]": ["1'b0"], …},
     "oracle": "verilator|numeric_lsb_align"}
  ]
}
```

Derivation is **independent of sv_query**:
- For each destination bit `j`, drive one candidate source bit `k=1` with all other input bits 0,
  simulate, and observe `dst[j]`. Toggling `k` that flips `j` proves a dependency. Constant fill is
  proved by all-zero and all-one vectors together. This yields the expected per-bit driver set.
- Record the numeric rule it embodies (SV assignment is LSB-aligned; declaration direction only
  changes which declared index is the weight bit) so the table is auditable without rerunning
  Verilator.
- The table is generated **only** with Verilator present; missing Verilator → explicit
  `return 2` / `RuntimeError` (never a skip, never a fabricated table).

**Layer B: canonical differential test (no Verilator required).**
`sim/tests/regression/test_p218_bit_oracle_table.py` builds every fixture through
`UnifiedTracer`, queries `trace_fanin` for every destination bit, normalizes leaf ids
(sorted; `1'b0`/`1'b1` constants canonicalized), and compares to the checked-in table. It also
asserts `source_sha256` of each fixture matches, so a fixture edit without regeneration fails
loudly. This test is **not** `opensource`, never skips, and is the durable acceptance that runs in
every full canonical.

**Harness self-check (true-positive).**
A test mutates one table row in memory (swap a source bit / remove a driver) and asserts the
comparator reports a mismatch. This proves the differential test can fail (the "mutation" question
in `TESTING.md` §语义测试), so it is not a tautology.

### 2.3 Coverage beyond fanin (trace fanout + claims)

For every fixture the same test asserts, in addition to fanin:
- **fanout**: `trace_fanout(src_bit) ⊇ {dst_bit}` exactly for the oracle dependency (and no
  reversed `dst`), catching the Q01 fanout half.
- **claims**: a driver claim and a bit claim for one true pair → `verified`; the reversed pair →
  `contradicted`; a dynamic fixture → `unknown` (soundness, §3.2). Claim checks reuse the checked-in
  expected mapping; no second oracle.

### 2.4 Why this is durable and time-sane

- Canonical runtime: pure in-process graph builds over a bounded matrix (~40 fixtures × ≤16 dst
  bits) — target < 10 s; no Verilator in canonical.
- Oracle regeneration is a **closure gate** on a Verilator-capable environment (this design env:
  5.048), recorded with version + table sha in the closure artifact.
- No silent skip: absence of Verilator makes the regeneration gate exit 2 (explicit gate failure),
  and the canonical table test still enforces the semantic expectations.

---

## 3. Invariant sweep, soundness negatives, mutation (areas 2, 3, 7)

### 3.1 Invariant sweep — `sim/tests/regression/test_p218_invariants.py`

One bounded sweep over `sim/tests/fixtures/golden_mini` (55 buildable fixtures) + `sim/tests/fixtures/p218`
matrix; metadata only, no Verilator. Assertions are added **only together with the fix that makes
them true** (see §9.4 "no allowlist / no xfail"):

| Invariant | Assertion | Current owner |
|---|---|---|
| Endpoints resolve | every non-`None` typed `src_end`/`dst_end` id is a graph node, and for DRIVER edges `dst_end` names `edge.dst` (or its declared base/bit) | **I05** (currently 14 dangling + 11 function-dst mismatches → fix in B3) |
| Parent/child bit metadata | packed member `parent_bit_start/end` within parent width; semantic range slices consistent under min/max | gate on fixes; O-1 `parent_range_out_of_bounds` stays the already-documented residual (`json_contract_2026-10-31.md:745`) |
| `driver_count` from exact subset | `driver_count == len(distinct exact drivers)`; empty drivers ⇒ 0 | **Q04** |
| Reciprocity | no exception on unknown fanout/fanin outcome; unknown nodes counted, not iterated | **I03** |
| paths vs dataflow | reachability parity on the bus-pair + part-select corpus | P217 I01 (hold the line; extend to `--all`/`--canonical`) |
| Dedup keeps condition | two distinct condition lanes → both conditions represented (`all_conditions`) | **I04** |
| Edge identity | duplicate predicate treats distinct typed endpoints as distinct | **I06** |
| Graph/serialization identity | `to_dict == from_dict(to_dict)` value-identical (tuple/list normalized) | **I07** |

The sweep is a single test function looping the corpus so runtime stays bounded (target < 30 s).
A known-broken invariant is **not** written as `xfail`/skip: it is documented in the P2 register and
the coverage matrix as "owned by Bx, gate flips at Bx"; the assertion is introduced in the Bx commit.

### 3.2 Soundness negatives — `sim/tests/regression/test_p218_soundness_negatives.py`

For each state, assert the query/claim **never** returns `verified`/`exact`; it must be an explicit
unknown (marker-only where the contract says marker-only):

| Negative state | Fixture shape | Required outcome |
|---|---|---|
| dynamic index (read) | `y = mem[idx]` | claim `unknown`, `unknown_kind=dynamic_index`, no `query_unknown` (P217 Q02 held) |
| legacy IR | marker-less graph payload | `legacy_expression_mapping` / explicit unknown, never exact |
| layout unknown | placeholder/`(1,0)` sentinel width | explicit unknown kind, not verified |
| truncated / partial | reciprocity sample truncated | `coverage_complete=false`, not `verified` |
| missing contract | claim field absent | `status=unknown`, `unknown_kind=unverifiable` |
| v1 envelope + current IR marker | crafted v1 payload | **legacy** (S02 fix) — currently fresh |
| ambiguous/unknown target | session `drivers`/`loads` | failure code, never `ok:true,count:0` (P217 C02 held) |

This suite is the durable guard against the P0/P1 class "false verified", independent of the
positive differential.

### 3.3 Mutation — `tools/run_mutation_gate.py` (no allowlist growth)

Extend the repo-only corpus `tools/agent/task_corpora/mutation_faults_gate.json` with mutation tasks
that target the **new semantic regressions** (not allowlist entries):

| New mutation task | Mutation | Must turn red |
|---|---|---|
| `p218_dst_reversal` | re-introduce a width-mismatch destination reversal in a local probe copy | `test_p218_bit_oracle_table` (ascending extend) |
| `p218_dynamic_guard` | remove/disable dynamic claim guard | `test_p218_soundness_negatives` (dynamic) |
| `p218_provenance` | stop applying provenance in `from_dict` | `test_p218_roundtrip_determinism` |
| `p218_checks_empty` | restore `checks or ("connection",)` | surface-parity/session test |
| `p218_path_norm` | disable typed-bit normalization in directed path | `test_p218_invariants` (parity) |

The mutation gate remains `return 2` when Verilator is absent, so it is a **closure/regeneration
gate**, not a canonical pytest. The corpus count is asserted by an updated gate test; no `-k`
exclusion and no allowlist file is added. `check_semantic_regex.py` allowlist is untouched; if a fix
removes a string heuristic, record the count change with an independent reason.

---

## 4. Serialization / determinism (area 4) — `test_p218_roundtrip_determinism.py`

| Check | Assertion | Owner |
|---|---|---|
| Provenance preserved | `load_snapshot → to_json → from_json → save → load` stays legacy; fresh stays fresh | P217 S01 (hold); S02 (v1+marker) |
| Edge order canonical | live == `from_dict` == cache hit == snapshot for edge order and chosen path | P217 I02 (hold) |
| Value idempotence | `to_dict == from_dict(json roundtrip).to_dict()`; `extra.width` and `func_info` stay same type (tuple vs list) | **I07** |
| Cache hit vs miss | same source + query returns identical evidence; pre-fix cache misses after a content version bump | version rule §1 |
| Permutation | fingerprint sha invariant under edge-list permutation; content change still changes it | P217 P1-C (hold) |
| Hash-seed determinism | `paths --all` identical across `PYTHONHASHSEED=1/2/3` | P217 I01 (hold) |

Runtime: reuse a small fixture set; only 2 two-process cache probes (miss then hit) — target < 20 s.

---

## 5. Surface parity (area 5) — `sim/tests/cli/test_p218_surface_parity.py`

A parametrized matrix over a **semantic projection** (not byte equality):

```text
query:   drivers, loads, paths(--directed), dataflow analyze, verify claim, verify consistency
surface: CLI (run_cli.py subprocess) × GraphSession (in-process) × direct API × snapshot-loaded
project: signal id set (sorted), precision/resolution, claim status, error_code, found/is_reachable
```

Cases (minimum): exact bus copy, part-select (I01 parity), dynamic read (soundness), unknown target
(failure parity), empty check set (C01), v1+marker snapshot (S02), cache hit vs snapshot.

Rules:
- Compare the **semantic projection**, because session/CLI envelopes differ by design
  (`BETA_CONTRACT.md:66-105`, `LOCAL_GRAPH_SESSION.md`); a shape difference is not a parity failure.
- If a surface legitimately lacks an op (`stats` in session), the matrix row records
  `unsupported` with a reason — it is not silently dropped.
- Keep subprocess count small (one CLI process per query group, `--json`), target < 30 s.

---

## 6. Contract traceability (area 6) + deterministic matrix

### 6.1 Traceability matrix

New checked-in `docs/dev/p218_contract_matrix.json` (or a section of this card promoted to a doc),
one row per normative clause:

```json
{"clause":"SEMANTIC_CONTRACTS#4.1 verified",
 "positive":"sim/tests/...::test_...",
 "negative":"sim/tests/...::test_...",
 "oracle":"tools/oracle/p218_bit_oracle.json#fixture_id | contract_citation",
 "surface":["cli","session","api","snapshot"]}
```

Clauses to cover (minimum): `SEMANTIC_CONTRACTS` §4 (verified/contradicted/unknown), §5 (snapshot),
§7 (determinism); `BETA_CONTRACT` §4 (bit precision), §6 (snapshot surface), §7 (failure semantics);
`QUERY_PROTOCOL_EN` (unknown vs false, op list); `SNAPSHOT_SURFACE` (field/command matrix).

`sim/tests/unit/test_p218_contract_traceability.py` validates that every referenced test id exists
and every referenced oracle fixture exists, and that no clause row has an empty positive/negative.
This prevents the matrix from being documentation-only. (No heavy tool: a JSON + existence test.)

### 6.2 Deterministic matrix (fixtures under `sim/tests/fixtures/p218/`)

Axes (fixed, not random; any fuzz uses recorded seeds):

| Axis | Values |
|---|---|
| op | copy, part-select, concat/replicate, bitwise `& | ^ ~`, ternary, shift `<< >> >>>` |
| direction | descending, ascending, non-zero LSB (`[7:4]`/`[4:7]`) |
| width | equal, dst>src (extend), dst<src (truncate) |
| signedness | unsigned zero-extend, signed sign-extend, literal fill, repeat |
| source shape | input bus, literal, packed struct member, packed-multidim element, static memory read, dynamic memory read |
| surface | drivers, loads, claim(driver/bit/path), consistency |
| representation | live, JSON roundtrip, cache hit, `--from-snapshot` |
| provenance | fresh/exact, legacy-IR, layout-unknown, dynamic, truncated/partial |

Every cell has an expected outcome (exact mapping / explicit unknown / verified-contradicted-unknown)
and a test id + oracle ref. The matrix is the coverage record; "skipped categories" are listed with
reason (e.g., Q07 packed-multidim element exactness = documented scope, §8.1).

---

## 7. P0-isolation process discipline (required)

P217's WIP review (`2026-12-24_be46c8f9_p217_wip.md` P2-4) recorded that all 7 fixes landed together
and no P0-only WIP review existed; the closure review retroactively re-derived Q01. P218 must not
repeat this:

1. If a gate/audit finds a **P0 or P1**, freeze the branch, land only that fix + its failing→passing
   regression + any version/baseline change, and get an independent read-only review of that WIP
   **before** resuming P2 batches.
2. Record the review in `docs/validation/reviews/` verbatim and a ledger round; implementer
   self-review is invalid (AGENTS rule 14).
3. Update `AGENT_WORKFLOW_RECORD.md` §3.2 / `CODE_REVIEW_PROTOCOL.md` with this isolation rule for
   hardening leaves (docs-only; scheduler bookkeeping).
4. The P217 deviation stays historical; P218 closure must state whether any P0/P1 occurred and how
   it was isolated.

---

## 8. P2 triage — all 24 + AUDIT-S02

Legend: **Fix** = owned by P218 in the phase shown; **No-action** = accepted residual with a written
rationale + a soundness/coverage pin (never a silent skip); **Defer** = not used here (PLAN keeps only
P216 open). Priority: H = soundness/wrong-answer or contract-false; M = completeness/consistency;
L = docs/latent. All line numbers are from the audit at `5cc12a54`; re-verify at implementation base.

### 8.1 Query / bit semantics (`AUDIT-Q`) — phase B1

| ID | Sev | Class | Decision | Phase | Rationale / reference |
|---|---|---|---|---|---|
| Q03 | P2 | false unknown on supported `& | ^ ~` / ternary; exactness depends on unrelated source-bit materialization | **Fix** | B1 | `endpoint_compiler.py:733-760`, `expr_bit_mapping.py:444-465`, `signal_traversal.py:617-625`; repo pins two contradictory outcomes (`test_p215_4c:870-894` vs `test_expr_bit_mapping:46-56`). Fix by deterministic source-bit materialization in the shared path; may bump graph semantics. |
| Q04 | P2 | `drivers=[]` but `driver_count=1` (internal contradiction) | **Fix** | B1 | `trace_common.py:510-517,397-419`, `signal_traversal.py:641-649`, `trace.py:574-595`; P215.4c `:744-746` defines driver_count from the exact subset. Derive count from exact subset; no semantic change. |
| Q05 | P2 | dynamic read over-taints static sibling reads (false unknown) | **Fix** | B1 | `marking.py:624-633`, `trace_common.py:245-255`, `trace.py:483-484,543-544`; `test_trace_dynamic_index.py:135-139` blesses dynamic-**write** taint, not input-read siblings. Add read-only taint boundary; do not widen the dynamic-write rule. |
| Q06 | P2 | packed-struct 1-bit member unknown despite an exact direct constant driver | **Fix** | B1 | `signal_traversal.py:669-712`; P215.4c row 9 `:666`. Let a direct typed edge win over a parent-concat unknown; add the control. |
| Q07 | P2 | packed-multidim element source loses per-bit mapping (`y=p[0]`) | **No-action** (explicit unknown is sound; document scope) | B0/B1 doc + pin | `expr_bit_mapping.py:225-233,513-516,401-413`; audit F7 says "false unknown **or** a documented scope boundary". Pin that it stays explicit `unsupported_expression_mapping` / `coarse_fallback` and never `verified`; add to `KNOWN_LIMITATIONS`. Revisit as a feature, not a hidden fix. |

### 8.2 Snapshot / IR / cache (`AUDIT-S`) — phase B2

| ID | Sev | Class | Decision | Phase | Rationale / reference |
|---|---|---|---|---|---|
| **S02** (AUDIT-S02) | P2 | v1 envelope + current IR marker accepted as fresh → false exact via crafted payload | **Fix** (H) | B2 | `models.py:109-117`; contract `P215_5…:202,377-381`. Gate the IR marker on envelope version in `validate_graph_payload`/provenance; add a legacy test. Named residual in P217/C-259. |
| S03 | P2 | `save()` coerces explicit `graph_version:null` to 1.0; load rejects it | **Fix** | B2 | `snapshot_manager.py:201` conflates present-null with absent. Distinguish absence from null; test both. |
| S04 | P2 | non-hashable version/kind → raw `TypeError`, not `ValueError` | **Fix** | B2 | `snapshot_schema.py:72,107`. Type/hashability guard before membership; structured invalid-snapshot error; test. |
| S05 | P2 | malformed `nodes`/`edges` containers accepted; empty containers silently yield an empty graph | **Fix** | B2 | `models.py:949,1009`, `snapshot_schema.py:114-116`; pre-existing at `0442b28e`. Structural shape validation; explicit error; test valid snapshots unaffected. |
| S06 | P2 | "old reader rejects v2 by version" false for the old public `SignalGraph.load_snapshot` | **No-action** (docs/contract qualification) | B2 doc | old code at `0442b28e:models.py:1141-1149`; contract `P215_5…:224-229,242`. Cannot fix released old binaries. Qualify the matrix: Manager/Tracer/CLI reject; old classmethod does not, and old code has no IR guard. No code change. |

### 8.3 CLI / session / docs (`AUDIT-C`) — phase B4

| ID | Sev | Class | Decision | Phase | Rationale / reference |
|---|---|---|---|---|---|
| C03 | P2 | `session.request.op` stale 7-op string vs `ops` 10 + `builtin_ops` | **Fix** (M) | B4 | `session.py:65,66,69`; derive `request.op` from `ops + builtin_ops`; contract test over the actual constants. |
| C04 | P2 | descriptor advertises `--no-cache`; `session --serve` has no option | **Fix** (L, descriptor) | B4 | `session.py:64`, `session_cmd.py:89-97,60-62`, `LOCAL_GRAPH_SESSION.md:47-49`. Remove `[--no-cache]` from the descriptor (serve cache is always on) or add the option; prefer descriptor removal + doc note. |
| C05 | P2 | session `dataflow` unresolved endpoint → `E_HANDLER_FAILED` not `E_SIGNAL_NOT_FOUND` | **Fix** (M) | B4 | `graph_session.py:336-337` vs `:317-320`; map to `SignalNotFoundError`; parity test with CLI/session `paths`. |
| C06 | P2 | documented `E_FILELIST_NOT_FOUND` never emitted; missing filelist → `E_FILE_NOT_FOUND` | **Fix** (M; see §10 choice) | B4 | `cli/_common.py:76-77`, `cli/errors.py:70,48`, `_recovery.py:53`, `ERROR_RUNBOOK_EN.md:29`. Preferred: emit the documented code at the single filelist-resolution site + test. Alternative: correct the runbook. |
| C07 | P2 | documented `E_TARGET_NOT_FOUND` never emitted; missing scope/instances → `E_INVALID_REQUEST` | **Fix** (M; see §10 choice) | B4 | `ERROR_RUNBOOK_EN.md:35`; enum/recovery exist but no producer. Emit the specific code for missing scope/instance targets + test; alternative: correct the runbook. |
| C08 | P2 | missing-MIG snapshot: `instances` → `E_SNAPSHOT_NO_MIG`, `drivers` → `E_INTERNAL`/`E_HANDLER_FAILED` | **Fix** (M) | B4 | `unified_tracer.py:132-141`, `cli/errors.py:126-130`, `session.py:232-248`, `instances.py:48-50`, `BETA_CONTRACT.md:83-85`. Give `SnapshotCapabilityError` an `error_code` and map consistently. |
| C09 | P2 | `USER_GUIDE_EN` says session verify_consistency only implements `connection` | **Fix** (L, doc) | B4 | `USER_GUIDE_EN.md:160-162`; `session.py:81-83`, `test_p199_4:54-66` show all three (reciprocity sampling may be unknown). Doc-only. |
| C10 | P2 | `LOCAL_GRAPH_SESSION.md` status says verify/scope/instances unsupported, contradicts §4 | **Fix** (L, doc) | B4 | `LOCAL_GRAPH_SESSION.md:3` vs `:71-88`. Doc-only. |
| C11 | P2 | session `version` accepts non-mapping `arguments`; other ops reject | **Fix** (L) | B4 | `session.py:134-135,139,213`. Validate `arguments` for `version` like other ops (or document the exemption); prefer validation for one contract. |

### 8.4 Structural / path / dataflow invariants (`AUDIT-I`) — phase B3

| ID | Sev | Class | Decision | Phase | Rationale / reference |
|---|---|---|---|---|---|
| I03 | P2 | `verify consistency --checks reciprocity` `TypeError` on unknown neighbor (`{2{a}}`) | **Fix** (H, crash) | B3 | `consistency.py:65,86,155`; P215.4c `:804`. Guard `None`; count unknown nodes, exclude; 8/74 fixtures crash per audit. |
| I04 | P2 | dedup drops a distinct condition-bearing bit path (`all_conditions` loses `t`) | **Fix** (M) | B3 | `dataflow.py:158-175,940,980-985`; F4 WIP P2-4. Include condition in the dedup key or keep distinct; assert both conditions. |
| I05 | P2 | typed endpoint `dst_end` dangling (14) / wrong function LHS (11) | **Fix** (M; graph content) | B3 | `endpoint_binder.py:108-109`, `snapshot_schema.py:84-103`. Required by the invariant "no dangling typed endpoint"; check `driver.dst == edge.dst` + node existence; may bump `GRAPH_SEMANTICS_VERSION`. |
| I06 | P2 | `add_trace_edge` duplicate predicate ignores `src_end`/`dst_end`/`precision` | **Fix** (L, API) | B3 | `models.py:665-676`; add endpoint/precision to the duplicate key; unit test 2 distinct bits survive. |
| I07 | P2 | JSON/cache roundtrip not value-idempotent (tuple→list `extra.width`, `func_info`) | **Fix** (M) | B3 | `layout_resolver.py:263`, `models.py:858,921,1071`; normalize consistently on serialize/load; equality test + cache-hit test. |

### 8.5 Named residual carried from P217

| Residual | Decision | Owner | Rationale |
|---|---|---|---|
| `--all`/`--canonical` normalized arrays omit `path_src`/`path_dst`/`endpoint_normalized` (single-path mode has them) | **Fix** (M) | B3 | C-259 / closure review `:57-59`; `KNOWN_LIMITATIONS.md:135-139`. Attach the three fields per element (or a documented mode note) so cross-mode parity is truthful. Low risk; do not leave it only in a code comment. |
| `test_p200_13` comment misattributes the 2 scanner removals (docs-only, frozen during P217) | **Fix** (L) | first code/test touch (B0/B1) | closure addendum `2026-12-24_0a6baa71…` P2-2. Correct the comment; assertion `2543` is right. |
| C-259 duplicated sentence pair (docs) | **Fix** (L) | first docs touch (B4) | closure addendum P2-1. Dedupe; no semantic effect. |

### 8.6 Triage summary

- **Fix now in P218: 22** (Q03,Q04,Q05,Q06; S02,S03,S04,S05; C03–C11; I03–I07) plus the
  `--all`/`--canonical` residual and the two docs nits.
- **No-action (documented): 2** — **Q07** (packed-multidim exactness is an accepted scope boundary;
  soundness pin added) and **S06** (cannot fix released old binaries; qualify the contract).
- **AUDIT-S02** is the same finding as snapshot **S02**; it is counted once in the 24 and also
  tracked by name in P217/C-259. Triage above resolves it under S02 (fix, B2).
- **Priority**: H — S02, I03, Q03/Q04/Q06; M — Q05, S03/S04/S05, C03/C05/C06/C07/C08/C11,
  I04/I05/I07; L — C04/C09/C10, I06, S06, docs nits.

---

## 9. Gate additions, coverage matrix, runtime

### 9.1 New canonical tests (no Verilator, no skip)

```text
sim/tests/regression/test_p218_bit_oracle_table.py        (≈10 s)
sim/tests/regression/test_p218_invariants.py              (≈30 s)
sim/tests/regression/test_p218_soundness_negatives.py     (≈15 s)
sim/tests/regression/test_p218_roundtrip_determinism.py   (≈20 s)
sim/tests/cli/test_p218_surface_parity.py                 (≈30 s)
sim/tests/unit/test_p218_contract_traceability.py         (≈2 s)
```

Total added canonical budget target **< ~110 s**. Fixtures under `sim/tests/fixtures/p218/`;
oracle table `tools/oracle/p218_bit_oracle.json`; contract matrix `docs/dev/p218_contract_matrix.json`.

### 9.2 Closure/regeneration gates (Verilator; explicit exit 2 if absent)

```bash
python3 tools/verilator_oracle.py --matrix p218 --check-table   # regenerate vs checked-in
python3 tools/run_mutation_gate.py                              # 20 + 5 new tasks; no allowlist
```

Both print an explicit error and exit 2 when Verilator is missing; they are **not** pytest skips.
Record Verilator version + table/corpus sha in the closure artifact (design env: 5.048).

### 9.3 Static gates (unchanged)

The existing `tools/run_gates.sh` static list stays; add nothing that is a suppression. Any scanner
count change must carry an independent reason (P217 C-104 precedent). Do not touch the semantic-regex
allowlist.

### 9.4 No silent skips / no allowlist / no special-case fixes

- A new test must run or fail; `skip`/`xfail` for semantic expectations is forbidden.
- If an invariant is currently false, its assertion is added **with the fix**; until then it is a
  P2-register row + coverage-matrix "uncovered, owned by Bx", not a hidden skip.
- Verilator-dependent checks are external gate steps with exit 2, and the coverage matrix records
  "not run in canonical; required at closure".
- Every fix converges to one shared resolver (e.g., expression materialization, error taxonomy,
  bit-select expansion); replicate the P217 `bit_select_expand` pattern. No prefix/suffix or
  per-callsite branch. Multi-site errors require a consumer inventory per `REPAIR_PLAYBOOK.md`.

### 9.5 Coverage matrix (explicit skipped/uncovered categories)

A closure table lists: construct × surface × outcome × test id × oracle, plus a **skipped
categories** section with reason. At design time the known "uncovered/owned" rows are: Q07
packed-multidim exactness (documented scope, soundness pinned), S06 old-reader compat (docs only),
O-1 `parent_range_out_of_bounds` (pre-existing residual), and Verilator regeneration (closure gate,
not canonical).

---

## 10. Semantic rule card (extends P217 S1–S10)

```text
A1 Oracle independence: expected semantic values come from Verilator or the SV numeric rule and are
   checked in; they are never generated by the implementation under test at assertion time.
A2 Differential coverage: every accepted/required construct has a positive test, a negative control,
   and a mutation that makes it red (TESTING.md 语义测试 four questions).
A3 Soundness first: dynamic / legacy / layout-unknown / truncated / missing-contract / v1+marker
   must never be verified/exact; only an explicit unknown (marker-only where the contract says so).
A4 Determinism: same source + same query => identical evidence across live / JSON / cache / snapshot;
   JSON value types are idempotent (tuple/list normalized).
A5 Surface parity: CLI / GraphSession / direct API / snapshot-loaded agree on the semantic
   projection (ids, precision, status, error_code), not on envelope bytes.
A6 Traceability: every normative clause maps to positive + negative + oracle; the matrix is checked.
A7 No silent coverage: no skip/xfail/allowlist; an unfixed issue is a documented residual with a
   soundness pin, not an excluded test.
A8 Root cause: one shared resolver per mechanism; no per-callsite special case.
A9 Oracle regeneration is explicit: recorded Verilator version; missing Verilator => exit 2, never a
   pass or a fabricated table; no blind refresh.
A10 Serialized content change => GRAPH_SEMANTICS_VERSION bump + justified baseline/fingerprint
   recapture; order-only change => determinism/permutation tests, no silent re-pin.
A11 Version/scanner/claims pins change only with an independent reason; test-count is never a
   correctness proof.
```

---

## 11. Required gates and closure criteria

Per `TESTING.md` 门禁分层:

- **Each phase (middle):** target Bx tests + affected regressions + static gates
  (`check_semantic_regex.py`, `check_crap.py`, `check_docs.py --strict`, `./svq-plan check`,
  `./svq-ledger check`, `check_graph_fingerprint.py --check`, mypy/ruff for touched modules).
  No full canonical per phase.
- **P0 isolation:** §7 applies; a P0/P1 fix + regression + version/baseline is independently reviewed
  before the next P2 batch.
- **Final closure on the frozen tree:** one full `bash tools/run_gates.sh` + the two Verilator
  regeneration gates (§9.2) + an independent **hardening audit** (new P0/P1 → reopen the register
  and re-fix/re-review).

Closure criteria (all mandatory):

1. Checked-in oracle table generated by Verilator 5.048 (recorded), canonical table test green,
   harness self-check proves it can fail.
2. Invariant sweep green, including no dangling typed endpoint (I05), driver_count from exact subset
   (Q04), reciprocity no crash (I03), dedup conditions (I04), paths/dataflow parity (incl.
   `--all`/`--canonical` field parity).
3. Soundness negatives green: dynamic/legacy/layout/truncated/missing-contract never verified/exact;
   v1+marker (S02) is legacy.
4. Roundtrip/determinism green: provenance preserved, edge order canonical, tuple/list idempotent
   (I07), cache hit == miss.
5. Surface parity green for the matrix projection; unsupported rows recorded with reason.
6. Contract traceability matrix complete and its existence test green.
7. Mutation gate green (Verilator) with no allowlist growth; coverage matrix + skipped categories
   written.
8. All 24 P2 + AUDIT-S02 have owner/resolution recorded; no skip/xfail; accepted residuals
   (Q07, S06) documented in `KNOWN_LIMITATIONS`; Q07 soundness pin present.
9. Full canonical on the frozen final tree + static all pass; independent closure/hardening audit
   `P0=0/P1=0`; any new P0/P1 reopens the register.
10. Docs/claims updated (§12); C-260 `verified`; INDEX/TESTING baseline updated by scheduler.

---

## 12. Docs updates (scheduler/closure, not this design)

| Doc | Update |
|---|---|
| `TESTING.md` | Add P218 "adversarial acceptance" section: oracle table (canonical, no skip), Verilator regeneration + mutation gates (exit 2), invariant/soundness/parity suites, runtime budget, no-skip/no-allowlist rule, coverage matrix pointer. |
| `AGENT_WORKFLOW_RECORD.md` | Add §7-style P0-isolation rule for hardening leaves; oracle/mutation gate at closure; P217 deviation as historical. |
| `CODE_REVIEW_PROTOCOL.md` | P0/P1 found by a hardening gate ⇒ isolated fix + independent review; no batched close. |
| `CLAIMS.md` | Add **C-260** (P218 hardening): differential coverage, soundness negatives, roundtrip/determinism, surface parity, traceability, mutation; each with gate command + log sha. |
| `KNOWN_LIMITATIONS.md` | Invariant A/③ status; Q07 packed-multidim scope + soundness pin; S06 old-reader qualification; O-1 parent-range residual; `--all`/`--canonical` field note. |
| `SEMANTIC_CONTRACTS.md` | Cross-link adversarial acceptance (A1–A11) and the contract matrix. |
| `SNAPSHOT_SURFACE.md` | Envelope-version/marker rule (S02); malformed-input error contract (S03/S04/S05). |
| `BETA_CONTRACT.md` | §7 error codes actually emitted (C06/C07/C08) after the decision in §10. |
| `QUERY_PROTOCOL_EN/ZH`, `ERROR_RUNBOOK_EN/ZH` | Update to emitted codes; session op list/`request.op`. |
| `docs/INDEX.md` | Index this card and (at closure) the gate/closure evidence + new baseline. |
| `CURRENT_TODO.md`, `PLAN.md` | Scheduler bookkeeping only (not this worker). |

---

## 13. Dependencies, residual ownership, risks

### 13.1 Dependencies

- P217 closed (done); P216 external remains blocked and independent.
- Verilator 5.048 present at design time; regeneration/mutation gates require it at closure.
- Graph-content changes (Q03/Q05/Q06/I05) require `GRAPH_SEMANTICS_VERSION` bump + baseline/fingerprint
  recapture + independent review; sequence per §1.
- S02 depends on envelope-version gating (S03/S04/S05 same module) — batch B2.
- `--all`/`--canonical` field parity depends on the P217 I01 normalization surface — B3.
- Docs/claims/INDEX edits are scheduler/closure, not this design worker.

### 13.2 Residual ownership

| Residual | Owner | Disposition |
|---|---|---|
| Q07 packed-multidim exactness | B1/B0 doc | accepted scope; soundness pin + `KNOWN_LIMITATIONS` |
| S06 old-reader compat | B2 doc | contract qualification; no code |
| O-1 `parent_range_out_of_bounds` | pre-existing | documented residual (`json_contract_2026-10-31.md:745`) |
| Verilator regeneration | closure | required gate on Verilator env; explicit exit 2 |
| P2 fixes | B1–B4 | per §8 phases; each with test + oracle/contract cite |

### 13.3 Risks

| Risk | Mitigation |
|---|---|
| Oracle table stale / fixture drift | fixture `source_sha256` + `verilator_version`; regeneration gate diffs; harness self-check mutates a row |
| Verilator absent in CI | canonical uses the checked-in table; regeneration gate exits 2 at closure; record version |
| Invariant gate red on known P2 | add assertion with the fix; unfixed = coverage-matrix row, not xfail/skip |
| Graph-content fix churn | version bump + baseline recapture + independent review; sequence B0 before B1 |
| 22 fixes exceed one leaf budget | internal phases + Flow v2 two-round cap; scheduler may split a leaf (PLAN) |
| Surface-parity false failures from envelope shape | compare semantic projection, not bytes; record unsupported rows with reason |
| Mutation/oracle runtime | oracle table canonical < 10 s; Verilator gates are closure-only |
| Error-code behavior change (C06/C07) | see §10 choice; if chosen, version/notes + parity tests |
| Q07 no-action hides a completeness gap | explicit documented scope + soundness pin (never verified); revisit as feature |

---

## 14. Task card (implementation, per phase)

```text
B0  harness:  extend tools/verilator_oracle.py --matrix p218; generate checked-in table;
              add the 6 canonical suites (skeleton: soundness + currently-true invariants enforced);
              add contract matrix + existence test; add mutation tasks (with B1 fixes); update docs.
B1  query:    Q03/Q04/Q05/Q06 fixes (+Q07 doc/pin); tests first; possible graph-version bump.
B2  snapshot: S02/S03/S04/S05 fixes + S06 doc; malformed-input + envelope tests; no cache launder.
B3  invariants: I03/I04/I05/I06/I07 + --all/--canonical field parity; graph-version bump if I05.
B4  CLI/doc:  C03–C11 fixes + docs; contract/error-code tests; no behavior change beyond documented.
closure:      frozen tree full run_gates.sh + Verilator oracle/mutation gates + independent audit;
              C-260 verified; scheduler updates PLAN/INDEX/TESTING.
```

---

## 15. Blockers / choices for the design reviewer

1. **One leaf vs split.** Recommend **one PLAN leaf with B0–B4 internal phases** (PLAN says only P216
   remains). Split is a scheduler/PLAN decision if a phase exceeds budget or a P0/P1 isolates.
2. **C06/C07: emit the documented codes vs correct the runbook.** Recommend **emit**
   `E_FILELIST_NOT_FOUND` / `E_TARGET_NOT_FOUND` at the single resolution sites (documents already
   promise them; one taxonomy). Alternative: docs-only correction. Reviewer should pick.
3. **Q07: fix exactness vs documented scope.** Recommend **documented scope + soundness pin** for
   this leaf (explicit unknown is sound; fixing packed-multidim exactness is feature-sized).
4. **I05: fix binder (graph content) vs treat endpoints as advisory.** Recommend **fix** because the
   P218 invariant explicitly requires "no dangling typed endpoint"; carry the version/baseline churn.
5. **Oracle transport.** Recommend **checked-in Verilator table + canonical table test + explicit
   Verilator regeneration gate**; reject Verilator-in-canonical (CI availability/runtime/no-skip).
6. **Mutation gate at closure.** Recommend **yes** (Verilator; exit 2 when absent), with 5 new
   semantic tasks and no allowlist growth.
7. **No blockers** for design; implementation depends on Verilator 5.048 (present) and graph-version
   decisions in §13.1.

---

## 16. Design-review readiness

Ready for independent design review (r1). Self-assessment: no P0/P1 in this card; no source/tests/
tools/PLAN/CLAIMS/INDEX change; baseline facts are cited from the audit/closure artifacts; P2
triage is complete (24 + AUDIT-S02 with owner/phase/rationale); the harness, gates, closure criteria,
docs updates, dependencies, risks and choices are specified.

Reviewer must independently: (a) re-check the baseline facts against `99a2144c`; (b) confirm no P2 is
lost and the Q07/S06 no-action rationale is sound; (c) confirm the harness is not self-referential
(Verilator table, not implementation-generated) and has no skip/xfail/allowlist; (d) confirm the
phase order and version/baseline rules; (e) confirm the C06/C07 and Q07 choices are acceptable or
return P2. Design gate opens only at P0=0/P1=0; P2s are registered with owner per Flow v2.

**Not claimed:** no P2 is fixed here; P215.6/P217 closures do not cover the audit counterexamples;
this card is design-only and makes no correctness claim beyond the cited baselines.
