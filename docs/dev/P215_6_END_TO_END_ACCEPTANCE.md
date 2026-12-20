# P215.6 — end-to-end acceptance + failure triage card

Date: 2026-12-20
Status: **DESIGN / ACCEPTANCE WORKER OUTPUT — NOT CLOSED.**
Branch: `worker/p215-6-acceptance` @ base `c3eb65d3` (PLAN rev104).
Profile: [arch_update](loop_profiles/arch_update.md), parent [dev_loop](dev_loop.md).
Upstream: [P215 root](P215_ROOT_TYPED_REPLACEMENT.md) §5; [P215.5 closure](P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md) §16;
[P215.4d](P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md), [P215.4e](P215_4E_PORT_CONNECTION_PROVENANCE.md),
[P215.4f](P215_4F_TASK_FORMAL_PRODUCER.md) closures; [P215.4b residuals](P215_4B_RESIDUALS.md).

> This card records triage of the first full canonical run since the P215
> cutover. It does **not** claim P215.6 complete, does **not** weaken any test,
> and does **not** edit source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX.

## 0. Task card

```text
goal:              prove the original issue is fixed end-to-end (not unit parity):
                   GPGPU pinned corpus + 13-row scope matrix + CLI bit-layout probes
                   + architecture/census checks + full canonical green + independent review.
inputs:            base c3eb65d3; PLAN rev104; P215 root §5; P215.5/4e/4f closures;
                   /tmp/gate_p215_6_full1.log sha256 bbed88e5… (4287 passed / 177 failed /
                   126 deselected / 35 subtests passed; script stopped before static gates).
deliverables:      this card: triage matrix + fix matrix + acceptance procedure/commands
                   + closure evidence requirements + design-review readiness.
in scope:          triage/classification of the 177 reds at c3eb65d3; acceptance procedure;
                   architecture census scoping; owner/proof assignments.
out of scope:      editing source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX; commits;
                   implementing fixes; registry/INDEX registration (scheduler).
forbidden:         --no-strict; skip/xfail masking; blind golden refresh; re-pin an
                   actual regression; string/suffix/width guesses; a second producer.
```

## 1. Semantic / acceptance rule card

State/unknown axes (inherited from P215 root §2, §7 and P215.4d/e):

```text
S1  EndpointCompiler is the only DRIVER bit-edge producer (2g retains structural
    bit-NODE creation and CONNECTION bit-bridges only).
S2  Unknown is explicit (None / COARSE / structured reason); never "the other
    producer handles it".
S3  One expression->endpoint producer; no shape whitelist; no legacy oracle/env switch.
S4  Snapshot: 1.0 loads, 2.0 loads, old reader rejects 2.0 by VERSION (not kind).
S5  Clock/reset are not data edges; sample/truncated never written as verified.
```

Acceptance rows (root §5 A–E) and their hard invariants:

| Row | Requirement | Pass condition | Negative control |
|---|---|---|---|
| A | GPGPU pinned corpus smoke | `stats_ok`, `cta_done_count` bus/control, `ev_bypass` unknown/data | missing corpus must fail explicitly, not silently pass |
| B | Scope matrix | `test_p211_scope_contract.py` = 19 collected / 0 xfail / 0 skip / all pass (13-row matrix is rows 1–13) | any xfail/skip fails |
| C | CLI bit-layout probes | signed ext, zero ext, truncation, literal/repeat show exact typed bits | wrong bit / fabricated bit fails |
| D | Architecture census | (D1) no `bit_expansion` DRIVER producer call path; (D2) no `is_target_edge`/`target_cutover`/`SVQ_P214_LEGACY_ORACLE` call path; (D3) single DRIVER bit producer; (D4) v1.0 and v2.0 load, old reader rejects v2.0 by version | a call path to any forbidden symbol fails |
| E | Full canonical + review | `bash tools/run_gates.sh` green (pytest + all static); independent review P0=0/P1=0 | any pytest/static failure fails the row |

Determinism rules for this leaf:

```text
R1  Each red is classified into exactly one bucket:
    STALE (pre-P215 semantics), UPDATE (deterministic re-pin/tooling), REG
    (actual regression), ENV (environment/unrelated), KNOWN (documented P215.6-owned red).
R2  STALE/UPDATE re-pins require a recorded old→new diff + a semantic invariant
    justifying the new value; "update the golden" alone is not evidence.
R3  REG must be fixed in source; it may never be closed by re-pinning the test.
R4  Every group must name owner, files, proof criterion, and negative control.
R5  No test may be skipped/xfailed to hide a red (P215 root §7 last line).
```

## 2. Triage of the 177 reds (base c3eb65d3)

Bucket totals (sum = 177):

| Bucket | Count | Meaning |
|---|---:|---|
| REG | 102 | actual regression: expected bit / driver / provenance evidence is now empty, downgraded, or wrong |
| STALE | 40 | stale test asserting pre-P215 semantics (whole-signal exact truth, coarse-only expectations, inflated thresholds) |
| UPDATE | 31 | deterministic test/tooling re-pin: endpoint representation, frozen baseline/API table, docs/claims counts, stage order |
| ENV | 1 | environment/timing (`p191_2` CLI subprocess `TimeoutExpired`) |
| KNOWN | 3 | documented P215.6-owned reds (2 trace `bit_parent`, 1 ascending part-select) |

Per-file matrix (root-cause grouping; count = failures in file):

| File | n | Bucket split | Root cause (evidence from log) | Kind |
|---|---:|---|---|---|
| `regression/test_accuracy_a1_a2.py` | 11 | REG 8 / STALE 3 | typed bit endpoints replace bus passthrough (STALE); missing inst-internal driver, member bridge, genfor aggregation, per-entry isolation (REG) | mixed |
| `unit/test_p215_3_2c_bus_fill_policy.py` | 9 | UPDATE 9 | `_bit_edges` filters `edge.dst_end is None`; P215.5 now sets `dst_end` → empty set | endpoint rep |
| `regression/test_bit_precision.py` | 9 | REG 6 / STALE 3 | expression/ternary/member fanin empty (REG); coarse→bit takeover (STALE) | mixed |
| `integration/test_complex_conditions.py` | 9 | REG 9 | branch condition confidence `high`→`low` across if/case/mixed patterns | query/cond |
| `regression/test_packed_struct.py` | 7 | REG 7 | packed/union member bit bridge nodes missing (`set() == {'top.x[5]'}` etc.) | producer |
| `test_concat_truth.py` | 6 | STALE 6 | exact node/edge set: expected 2 DRIVER edges, actual 18 (typed bits) | exact-truth pre-P215 |
| `test_case_branch_truth.py` | 6 | STALE 6 | exact node set now includes typed bit nodes; condition edges differ | exact-truth pre-P215 |
| `cli/test_trace_function_call.py` | 5 | REG 5 | function-call provenance lost: precision `unknown`→`bus`, `function_call` flag False | query |
| `unit/test_p215_3_2d_constant_repeat.py` | 4 | UPDATE 4 | `_typed_edges` filters `dst_end/src_end is None`; typed edges now carry endpoints | endpoint rep |
| `unit/test_d2_run_json_failure.py` | 4 | UPDATE 4 | v2 reader validates version first: `unsupported snapshot version None … [1.0, 2.0]` preempts kind/message assertions | contract order |
| `unit/test_d12_error_envelope.py` | 4 | UPDATE 4 | capabilities success baseline drifted (new/renamed keys) | frozen baseline |
| `test_clock_reset_truth.py` | 4 | STALE 4 | exact edge counts/CLOCK edges inflated by typed expansion | exact-truth pre-P215 |
| `regression/test_edge_case_driveload.py` | 4 | STALE 3 / REG 1 | bus→bit takeover (STALE); `trace_fanin('top.bf.gnt')==[]` (REG) | mixed |
| `integration/test_advanced_syntax.py` | 4 | REG 4 | `$random`/`$time` produce 0 drivers; cross-module/alias drivers missing | producer |
| `unit/test_p213_2_assign_endpoints.py` | 3 | UPDATE 3 | `RangeRef(…) == SignalRef(id='top.a[3:0]')`; endpoint class moved | endpoint rep |
| `unit/test_p212_4_bit_parity.py` | 3 | STALE 1 / REG 2 | pure-bus coarse expectation (STALE); expression load empty + struct member mapping (REG) | mixed |
| `unit/test_p191_1_bit_hints.py` | 3 | REG 3 | split bit range `[]`; `bit_nodes` KeyError; hint requires edge False | query/API |
| `unit/test_load_tracer_adapter.py` | 3 | STALE 1 / REG 2 | short name now `top.d` (STALE); transitive chain missing `u_adder.sum` (REG) | mixed |
| `regression/test_signedness.py` | 3 | STALE 1 / REG 2 | sign-bit fanout bit takeover (STALE); const-in-`and` deps missing (REG) | mixed |
| `regression/test_memory_bit_precision.py` | 3 | REG 3 | `top.mem[1][3]`/`top.y[3]` bit nodes absent; fanin/fanout empty | producer |
| `regression/test_bit_precision_p8.py` | 3 | REG 3 | const/bitwise bit nodes missing (`set() == {"1'b0"}`) | producer |
| `regression/test_bit_precision_p7.py` | 3 | STALE 3 | copy/concat coarse→bit pre-P215 expectation | exact-truth pre-P215 |
| `regression/test_bit_bridge_f4.py` | 3 | STALE 3 | pure bus / mode-switch coarse expectations | exact-truth pre-P215 |
| `unit/test_p200_13_claims_docs.py` | 2 | UPDATE 2 | CLAIMS scanner count 2548 vs 2717; C-39 34 vs 37 files | docs count |
| `unit/test_p200_02_bit_layout.py` | 2 | REG 1 / STALE 1 | overlapping part-select dropped `top.d[0]` (REG); mixed bus expectation (STALE) | mixed |
| `unit/test_p198_10_depth_authority.py` | 2 | REG 2 | part-select bit offset `top.a[4]` vs `top.a[5]`; mixed driver keeps wrong bits | bit offset |
| `unit/test_p191_2_trace_bit_hints.py` | 2 | ENV 1 / UPDATE 1 | CLI subprocess timeout (ENV); `has_bit_select_drivers` key now present (UPDATE) | mixed |
| `unit/test_instance_scope.py` | 2 | REG 2* | literal nodes (`1'b0`,`8'd171`) at instance scope (probe: may be legitimate typed literals) | probe |
| `unit/test_cross_module_traversal.py` | 2 | REG 2 | chain missing `inst_demo.u_adder.sum` | producer/query |
| `regression/test_replication_fix.py` | 2 | REG 2 | LHS/triple replication 0 drivers | producer |
| `regression/test_project_adaptation.py` | 2 | REG 2 | marked chain 0/2; boundary vs ambiguous | probe |
| `regression/test_boundary.py` | 2 | REG 2 | function 3≠2 drivers; unprefixed short name high≠uncertain | mixed |
| `cli/test_trace_dynamic_index.py` | 2 | REG 2 | dynamic read fanout `[]`; static memory `unknown`≠`bit` | query |
| `cli/test_open_source_validation.py` | 2 | STALE 2 | node count 83>60; DRIVER 22.8%<25% (typed inflation) | threshold |
| `unit/test_semantic_adapter_api_surface.py` | 1 | UPDATE 1 | new methods `get_instance_port_connections`, `_descriptor_legacy_pairs` | frozen API |
| `unit/test_p215_3_3a_layout_resolver.py` | 1 | REG 1* | net initializer synthesizes flat `top.w[0]` (probe contract) | probe |
| `unit/test_p211_dynamic_contract.py` | 1 | REG 1 | `trace_fanout('top.mem')` returns `[]` for hand-built edge (endpoint-less edge dropped) | query applicability |
| `unit/test_p208_1_scalar_bit_width.py` | 1 | REG 1 | whole unpacked array `bit`≠`bus` | query |
| `unit/test_p204_7_5_line_budget.py` | 1 | UPDATE 1 | `ExtractorResult` re-export reappeared | tooling |
| `unit/test_p204_7_3_marking_pass.py` | 1 | REG 1 | `function_call` marking absent on real graph | marking |
| `unit/test_p204_7_1_fingerprint.py` | 1 | UPDATE 1 | stage order 23≠21 tail passes | tooling |
| `unit/test_p200_11_control_dataflow.py` | 1 | REG 1 | `Graph` has no `get_node` in timeout probe | API |
| `unit/test_p199_1_edge_authority.py` | 1 | REG 1 | verify_driver rejects clock: `unknown`≠`contradicted` | verify |
| `unit/test_p198_5_cli_session_parity.py` | 1 | REG 1 | CLI/session bit fanin parity 0≠1 | parity |
| `unit/test_p198_4_concat_layout.py` | 1 | KNOWN 1 | ascending part-select `top.a[4]` vs `top.a[5]` | documented red |
| `unit/test_p194_5i_depth_alias.py` | 1 | REG 1 | dangling full-range alias not skipped | query |
| `unit/test_p194_5a_compact.py` | 1 | REG 1 | compact drops `function_call` unknown | compact |
| `unit/test_dynamic_provenance_serialization.py` | 1 | REG 1 | `function_call` flag `None` after roundtrip | serialization |
| `unit/test_advanced_sv_features.py` | 1 | REG 1 | struct-member param access `(0,0)`≠`(6,0)` | producer |
| `test_spec_unsupported_syntax.py` | 1 | STALE 1 | RHS replication got 13 DRIVER vs 1 (typed bits) — probe cross-product | stale/probe |
| `test_bit_select_truth.py` | 1 | STALE 1 | exact node set includes typed bits | exact-truth pre-P215 |
| `regression/test_rhs_syntax.py` | 1 | REG 1 | LHS replication 0 drivers | producer |
| `regression/test_module_hierarchy_fix.py` | 1 | REG 1 | cross-module `top.a` driver missing | producer |
| `regression/test_integer_width.py` | 1 | REG 1 | bit query `set()`≠`{'top.i'}` | query |
| `regression/test_expr_bit_mapping.py` | 1 | REG 1 | `legacy_expression_mapping`≠`bit_node_missing` | producer |
| `regression/test_concat_multiple.py` | 1 | REG 1 | replication returns source 0≠1 | producer |
| `regression/test_concat_lhs.py` | 1 | REG 1 | LHS concat driver unexpectedly None | producer |
| `regression/test_case_multi_branch_v2.py` | 1 | REG 1 | case precision low≠high | query/cond |
| `regression/test_verify_consistency_snapshot.py` | 1 | REG 1* | bit/connection status `True is not false` (probe) | probe |
| `regression/test_agent_task_regression.py` | 1 | UPDATE 1 | corpus metrics/empty payload drift | frozen metric |
| `regression/test_bit_bridge_cache.py` | 1 | REG 1 | mode rebuild 37,37 not `>` | cache/mode |
| `regression/test_bit_select_hierarchical.py` | 1 | REG 1 | `top.data[0]` bit child appears when no select expected | producer |
| `cli/test_per_edge_evidence.py` | 1 | REG 1 | `paths_per_hop` `found=False` | query/evidence |
| `cli/test_picorv32_validation.py` | 1 | STALE 1 | node-count threshold (typed inflation) | threshold |
| `cli/test_port_ternary.py` | 1 | REG 1 | conditional driver missing from fanin `{}` | producer |
| `cli/test_trace_batch.py` | 1 | REG 1 | golden lost conditions + driver_count 1≠2 | producer/cond |
| `cli/test_trace_manifest.py` | 1 | KNOWN 1 | `exact`≠`bit_parent` (documented) | documented red |
| `cli/test_trace_lookup.py` | 1 | KNOWN 1 | `exact`≠`bit_parent` (documented) | documented red |
| `cli/test_trace_runtime_system_call.py` | 1 | REG 1 | `$random` missing from drivers | producer |
| `cli/test_verify_structural.py` | 1 | REG 1 | symmetry evidence 6≠3 (duplicate) | verify |
| `cli/test_waveform_end_to_end.py` | 1 | REG 1 | manifest `NoneType` | manifest |
| `integration/test_advanced_grammar.py` | 1 | REG 1 | for-loop confidence uncertain≠high | query/cond |
| `integration/test_aliases.py` | 1 | REG 1 | alias 0 drivers | producer |
| `integration/test_bit_select.py` | 1 | REG 1 | negative index low∉[high,uncertain] | probe |
| `integration/test_complex_sequential.py` | 1 | REG 1 | while/ff confidence low∉{high,medium,uncertain} | query/cond |
| `integration/test_concat_and_hierarchy.py` | 1 | REG 1 | replication 0≥1 | producer |

`*` = probe-required within the REG bucket (classification may flip to STALE /
UPDATE after the source-vs-contract check; see §6 ambiguity list).

## 3. Representative Before → expected (from the log)

| Group | Before at c3eb65d3 (observed) | Expected (post-P215) | Evidence |
|---|---|---|---|
| p215_3_2c truncation | `_bit_edges == set()` | `{(top.a[i], top.b[i]) for i in 0..3}` | test helper filters `edge.dst_end is None`; P215.5 sets `dst_end` |
| concat truth | 18 DRIVER edges | exact 2 (pre-P215) or re-pinned typed set with diff | `test_no_cross_edges: 18 != 2` |
| case truth node set | extra typed bit nodes | exact set + recorded diff | `Items in first set but not second` |
| complex conditions (9) | `confidence='low'` | `'high'` | `AssertionError: 'low' != 'high'` |
| function call | `precision='bus'`, `function_call=False` | `'unknown'`, `True` | `assert 'bus' == 'unknown'`, `False is True` |
| p211 dynamic fanout | `[]` | `['top.y']` | hand-built DT edge dropped |
| static memory bits | `top.mem[1][3]` absent | present; fanin `{y[3],mem[1][3],d[3]}` | `assert 'top.mem[1][3]' in <graph>` |
| packed struct bridge | `set()` | `{'top.x[5]'}` etc. | `assert set() == {'top.x[5]'}` |
| claims C-39 | 37 files | 34 or re-pinned count | `assert 37 = len(...)`, row says 34 |
| claims scanner | 2548 fingerprints | 2717 (pinned) | `assert 2548 == 2717` |
| stage order | 23 passes | 21 (pinned) or re-pinned | `assert 23 == 21` |
| trace bit_parent (KNOWN) | `'exact'` | `'bit_parent'` | log lines 2174–… |
| p198_4 ascending (KNOWN) | `{'top.a[4]'}` | `{'top.a[5]'}` | documented baseline red |
| d2 corrupt snapshot | `unsupported snapshot version None … [1.0, 2.0]` | kind/malformed parser message at the parser layer | version-first validation preempts |
| p191_2 c2 (ENV) | `subprocess.TimeoutExpired` | completes within budget or explicit timeout diagnostic | CLI run |

## 4. Fix matrix (owner / action / proof)

Owners are role labels; scheduler assigns workers. `src` = source fix; `pin` =
deterministic test re-pin (must carry diff); `doc` = docs/claims; `tool` = gate
tooling; `env` = environment/probe.

| # | Groups (files) | Bucket | Owner | Action | Proof / negative control |
|---|---|---|---|---|---|
| F1 | p211_dynamic, bit_precision(expr/ternary/member), memory, packed_struct, p212_4(expr/struct), bit_precision_p8, signedness(const), integer_width, p199_1, p198_5, p194_5i, p194_5a, advanced_sv_features, cross_module, dynamic_provenance, marking, expr_bit_mapping | REG | producer/query src | restore typed bit production + typed-first query traversal on endpoint-less / expression / member / const paths (single authority) | each test green; no skip; targeted + full canonical |
| F2 | complex_conditions(9), advanced_grammar, complex_sequential, case_multi_branch_v2, trace_batch, port_ternary, function_call(5) | REG | producer src | restore condition/provenance marking (confidence `high`, `function_call`, conditional drivers) | assert confidence/flag exact; negative control stays low for genuinely unknown |
| F3 | replication_fix, rhs_syntax, concat_lhs, concat_multiple, module_hierarchy, aliases, advanced_syntax, runtime_system_call, bit_bridge_cache, bit_select_hierarchical | REG | producer src | replication/alias/system-call/cross-module DRIVER endpoints + mode rebuild | driver-count assertions; cross-product negative control |
| F4 | accuracy_a1_a2, edge_case_driveload, project_adaptation, verify_consistency, p200_02(overlap), p198_10, instance_scope*, p215_3_3a* | REG/probe | producer src + probe | fix missing bridges/scopes; confirm literal-node policy vs contract before deciding | recorded probe verdict per ambiguous item |
| F5 | test_concat_truth, test_case_branch_truth, test_clock_reset_truth, test_bit_select_truth, bit_precision_p7, bit_bridge_f4, open_source/picorv32 thresholds, spec_unsupported | STALE | test pin | re-pin exact sets/counts/thresholds to typed graph **with old→new diff + semantic reason**; never loosen an invariant silently | new values + diff artifact; negative that a fabricated edge still fails |
| F6 | p215_3_2c, p215_3_2d, p213_2 | UPDATE | test pin | update helpers to new endpoint representation (`src_end`/`dst_end`/`RangeRef`) instead of `dst_end is None` / `SignalRef` | same assertions on new representation |
| F7 | d2_run_json_failure, d12_error_envelope, semantic_adapter_api_surface, p191_2(plain), p200_13_claims_docs, p204_7_1, p204_7_5, agent_task_regression | UPDATE | tool/doc/pin | re-pin baselines, frozen API table, claims counts, stage order, line-budget; add v2-before-kind case | baseline diff; no semantic change to runtime |
| F8 | trace_lookup, trace_manifest, p198_4 | KNOWN | producer src + pin | fix `bit_parent` resolution and ascending part-select offset; re-pin only if contract says so | documented red turns green; no unrelated change |
| F9 | p191_2 c2 | ENV | env/probe | re-run with larger timeout; if it recurs, treat as perf regression | reproducible pass or explicit diagnostic |

**Rule:** F5–F7 are the only legal re-pins. F1–F4, F8 are source fixes. F9 may
not be re-pinned.

## 5. Recommended first fix order

```text
1. F1 (largest REG cluster: typed bit production / typed-first query). Root-cause
   the empty/downgraded results before touching any STALE test — many STALE files
   share files with REG (bit_precision, edge_case_driveload, signedness), so fixing
   F1 first prevents re-pinning against a broken baseline.
2. F2 (condition/provenance) and F3 (replication/alias/system-call).
3. F4 ambiguous probes (instance_scope, p215_3_3a, verify_consistency,
   project_adaptation, negative_index) — decide src-fix vs pin with recorded verdict.
4. F8 documented reds (bit_parent, ascending part-select).
5. F5–F7 deterministic re-pins only after source fixes freeze (so goldens reflect
   the final tree), each with a diff artifact.
6. F9 env re-run.
7. Static gates + full canonical on the frozen fix tree; independent review.
```

Rationale: re-pinning before source fixes would bake wrong values into goldens
and violates R3/R5.

## 6. Ambiguity list (probe before classifying)

These are counted in REG for now; each needs a recorded source-vs-contract check:

```text
A1 test_instance_scope (2): are typed literal nodes (`1'b0`, `8'd171`) expected at
   instance scope, or a leak? If expected -> STALE.
A2 test_p215_3_3a (1): is flat-bit synthesis for a net initializer forbidden by
   contract (-> REG) or expected typed output (-> STALE)?
A3 test_verify_consistency_snapshot (1): "True is not false" status semantics.
A4 test_project_adaptation (2): boundary recomposition vs ambiguity contract.
A5 integration/test_bit_select::negative_index (1): negative index confidence band.
A6 accuracy_a1_a2 i2c multidriver (1): expected vs actual source set.
A7 test_p215_3_2d class_three (in UPDATE): confirm `_typed_edges` filter is the only cause.
A8 test_spec_unsupported_syntax replication (STALE): confirm 13 edges are typed
   expansion, not a cross-product defect.
A9 root §5 D wording vs P215.3.2g: "no bit_expansion producer call path" must be
   read as "no bit_expansion DRIVER emitter"; `create_hierarchical_bit_nodes`,
   `expand_bus_conn_bit_bridges`, `synthesize_missing_bit_bridges` (CONNECTION/
   structural only) are retained by 2g rows 9/10/12. Scheduler must confirm this
   scoping in the acceptance census.
```

## 7. P215.6 acceptance procedure / commands

Run from the frozen fix tree (not the c3eb65d3 triage tree). Record every log
with `sha256`.

### 7.0 Freeze + environment

```bash
git rev-parse HEAD                       # freeze SHA; review target == HEAD
export SVQ_GATE_BASE=c3eb65d3            # diff base == triage base for CRAP/lint
```

### A. GPGPU pinned corpus smoke (external; not bundled)

Corpus is fetched at pinned commit `ca3817b4f19e8cadedbf68ccb3e6bb8fd2bf4285`
from `https://github.com/ai4chipc/gpgpum.git`. Requires network + cache dir.
If unavailable, the smoke must fail explicitly (no silent pass).

```bash
python3 tools/gpgpum_corpus.py smoke --dir /tmp/gpgpum
# expected: ok=true; modules>=30; nodes>=9000;
#   cta_done_count: precision=bus, dynamic_index=false, dynamic_control=true;
#   ev_bypass: precision=unknown, dynamic_index=true
```

### B. Scope matrix (13-row, extended to 19)

```bash
python3 -m pytest sim/tests/unit/test_p211_scope_contract.py -q -p no:randomly
# expected: 19 passed; 0 xfailed; 0 skipped (13-row matrix = rows 1-13)
```

### C. CLI bit-layout probes

Use a temp probe file (do not add fixtures to the repo):

```bash
cat > /tmp/p215_6_probe.sv <<'SV'
module top(input logic signed [3:0] sia, input logic [2:0] ua,
           output logic [7:0] iy, output logic [3:0] it);
  assign iy = sia;      // signed extension -> iy[7] <- sia[3]
  assign it = ua;       // truncation      -> it[2] <- ua[2]
endmodule
module ztop(input logic [2:0] ua, output logic [7:0] zy);
  assign zy = ua;       // zero extension  -> zy[7] <- 1'b0
endmodule
SV
python3 run_cli.py trace fanin top.iy[7]   --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ztop.zy[7]  --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin top.it[2]   --file /tmp/p215_6_probe.sv --no-cache --json
```

Expected: signed `iy[7] -> top.sia[3]`; zero `zy[7] -> 1'b0`; truncation
`it[2] -> top.ua[2]`. Literal/repeat probes: cover with
`sim/tests/unit/test_p215_3_2d_constant_repeat.py` (explicit typed bits).

### D. Architecture / census checks

```bash
# D1: no bit_expansion DRIVER emitter (structural/CONNECTION per 2g rows 9/10/12 OK)
! grep -rn "EdgeKind.DRIVER" src/sv_query/trace/core/builder/passes/bit_expansion.py
# D2: no forbidden migration call paths (docstring mentions allowed only)
! grep -rnE "is_target_edge\(|target_cutover\(|SVQ_P214_LEGACY_ORACLE" src/ tools/
# D3: single DRIVER bit producer = typed_applicability stage
grep -rn "apply_typed_applicability" src/sv_query/trace/core/graph_builder.py
# D4: snapshot reader compatibility (v1 loads, v2 loads, old reader rejects v2 by version)
python3 -m pytest sim/tests/unit/test_p215_5_snapshot_v2.py \
  sim/tests/unit/test_p200_09_snapshot_json.py -q -p no:randomly
```

Scheduler must confirm A9 scoping before D1 is declared pass.

### E. Full canonical + static gates

```bash
SVQ_GATE_BASE=c3eb65d3 bash tools/run_gates.sh 2>&1 | tee /tmp/gate_p215_6_final.log
sha256sum /tmp/gate_p215_6_final.log    # (or shasum -a 256 on macOS)
```

Expected: pytest exit 0 (all not-opensource), then mypy, docs, command surface,
graph fingerprint, plan/ledger, CRAP, lint — all exit 0. The triage run stopped
before static gates; static status at c3eb65d3 is **unknown** and must be obtained.

### F. Docs / report requirements

```text
D-1 Update CLAIMS.md with the P215.6 row (versions snapshot 2.0 / graph 2.0 /
    cache 5.29 / graph semantics 85 / IR 3; canonical log sha; fingerprint).
D-2 docs/INDEX.md status text; PLAN current item; CURRENT_TODO (scheduler only).
D-3 Evidence report under docs/validation/ with: freeze SHA, base, gate log
    sha, triage table (this card updated to final counts), diff artifacts for
    every STALE/UPDATE re-pin, and the GPGPU smoke JSON.
D-4 No absolute paths / counts drift in new docs (check_docs --strict).
```

### G. Closure evidence requirements

```text
C-1 Full canonical green on frozen HEAD (pytest + static), log sha recorded.
C-2 GPGPU smoke ok=true (or explicit documented blocker).
C-3 Scope matrix 19/19, 0 xfail, 0 skip.
C-4 CLI probes all exact; architecture D1-D4 pass with A9 scoping recorded.
C-5 Every one of the 177 reds accounted for: fixed or re-pinned with a diff
    artifact; no skip/xfail; counts reconcile (177 -> 0).
C-6 Independent review (see H) P0=0/P1=0.
```

### H. Independent review

P0/P1 and semantics/cache/session/verification changes require an **independent
read-only worker** ([CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md)). This design
worker's self-review does not count. Review artifact under
`docs/validation/reviews/`, immutable.

## 8. Dependencies, residuals, blockers

```text
deps:      P215.5 closed (0a2fa3d6); P215.4e/f closed; P215.3.2g closed.
           P215.6 is last; no new semantics leaf.
residuals: P2 items from P215.5 (coverage tests, weak old-reader proxy, IR-guard
           placement, test_p194_2a BASE 5.28 fixture, stale pending status text).
blockers:  B1 102 REGs = the P215 cutover is not end-to-end correct; cannot close
             P215.6 until source fixes land and full canonical is green.
           B2 root §5 D "no bit_expansion producer call path" vs 2g retained
             structural/CONNECTION path — needs scheduler scoping decision (A9).
           B3 GPGPU smoke needs network + pinned clone (external, not bundled).
           B4 static-gate status at c3eb65d3 unknown (first run stopped pre-static).
           B5 177-red triage is at c3eb65d3; final counts must be re-derived on the
             frozen fix tree.
```

## 9. Scope split / missing information

```text
split candidate:   P215.6a  source-fix of REG clusters F1-F4/F8 (largest, blocks all).
                   P215.6b  deterministic re-pins F5-F7 + env F9 (after freeze).
                   P215.6c  acceptance evidence + GPGPU + architecture census + review.
                   Recommendation: keep in P215.6 but sequence a->b->c with a gate
                   after (a); if (a) exceeds repair budget, split a/b per REPAIR_PLAYBOOK.
missing info:      - contract verdict for A1-A6 ambiguity list.
                   - scheduler confirmation of A9 (bit_expansion scoping).
                   - GPGPU cache/network availability.
                   - c3eb65d3 static-gate status.
```

## 10. Design-review readiness

Ready for independent **design/acceptance review** with these caveats:

```text
ready:
  - task card, rule card, deterministic 177-red matrix (REG 102 / STALE 40 /
    UPDATE 31 / ENV 1 / KNOWN 3), per-group owners/proof, acceptance commands A-E.
  - representative Before->expected values and log evidence.
not yet:
  - ambiguity verdicts A1-A9 (need source/contract probes and scheduler scoping).
  - final red counts on the frozen fix tree.
  - static-gate status and GPGPU availability.
```

This card **does not claim P215.6 complete**. Recommended next step: independent
design review of §1–§6, then open F1 (typed bit production / typed-first query)
as the first source-fix batch.
