# P215.6 — end-to-end acceptance + failure triage card

Date: 2026-12-20
Status: **CLOSED as a PLAN item at 3d56aad0** (code freeze 3cf3972e; final acceptance review READY WITH CAVEATS P0=0/P1=0/P2=7). See §12.
Revision: **r2** (responds to independent review at `36cc7e75`, P0=0/P1=5/P2=10;
see §11). r1 triaged the 177 reds; r2 closes all five P1s and disposes the P2s.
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
| REG | 102 | actual regression: expected bit / driver / provenance evidence is now empty, downgraded, or wrong; includes one performance/hang red (`p191_2` c2, P1-1) |
| STALE | 40 | stale test asserting pre-P215 semantics (whole-signal exact truth, coarse-only expectations, inflated thresholds) |
| UPDATE | 32 | deterministic test/tooling re-pin: endpoint representation, frozen baseline/API table, docs/claims counts, stage order, test stub |
| ENV | 0 | none — the former ENV item is a reproducible hang, reclassified REG (P1-1) |
| KNOWN | 3 | documented P215.6-owned reds (2 trace `bit_parent`, 1 ascending part-select) |

r2 changes vs r1: `p191_2` c2 moved ENV→REG (performance/hang, P1-1);
`test_p200_11` moved REG→UPDATE (test-stub `Graph` lacks `get_node`, P2-1).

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
| `unit/test_d2_run_json_failure.py` | 4 | UPDATE 4 | corrupt-kind rows are preempted by version-first validation; `test_snapshot_compare_valid_snapshots_still_json_ok` fails because `_graph_dict` writes `to_dict()` with no envelope `version` (`test_...:165-178,221-231`) and `snapshot_schema.py:48-54` deliberately rejects missing/unknown envelope → stale fixture UPDATE **only if contract confirmed**; must keep a true valid v1/v2 compare negative control | contract order |
| `unit/test_d12_error_envelope.py` | 4 | UPDATE 4 | capabilities success baseline drifted (new/renamed keys) | frozen baseline |
| `test_clock_reset_truth.py` | 4 | STALE 4 | CLOCK count unchanged (2); DRIVER `3→11` is typed per-bit expansion — re-pin evidence is the DRIVER delta, not CLOCK | exact-truth pre-P215 |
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
| `unit/test_p198_10_depth_authority.py` | 2 | REG 2 | same ascending `y0[0]->a[5]` fixture as `p198_4`; `p198_4` is documented pre-existing KNOWN (`P215_4D…:255`), `p198_10` was green at `f55fb94` (CLI path) → REG here, not KNOWN | bit offset |
| `unit/test_p191_2_trace_bit_hints.py` | 2 | REG 1 / UPDATE 1 | **c2 is a reproducible >105 s hang on a 16-file / 2.1 MB corpus (P1-1) — performance/hang REG, not ENV; do not enlarge timeout**; `has_bit_select_drivers` key now present (UPDATE) | mixed |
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
| `unit/test_p200_11_control_dataflow.py` | 1 | UPDATE 1 | test stub `Graph` lacks `get_node` (`test_...:64-72`); production `SignalGraph.get_node` exists (`models.py:698`) | test-stub |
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
| claims C-39 | 37 files | 34 or re-proven count (P2-…: record file delta) | `assert 37 = len(...)`, row says 34 |
| claims scanner (P1-2) | **2548 findings = 2538 known + 10 allowed**; baseline file 2617; CLAIMS C-104/135/225/246 say 2717 | **must prove the 2717→2548 delta (169 unaccounted) is intentional coverage/findings removal or a scanner-scope regression; then update CLAIMS+test to the proven value or restore — do NOT pin 2717** | `check_semantic_regex --json` at HEAD |
| stage order | 23 passes | 21 (pinned) or re-pinned | `assert 23 == 21` |
| trace bit_parent (KNOWN) | `'exact'` | `'bit_parent'` | log lines 2174–… |
| p198_4 ascending (KNOWN) | `{'top.a[4]'}` | `{'top.a[5]'}` | documented baseline red |
| d2 corrupt snapshot | `unsupported snapshot version None … [1.0, 2.0]`; valid-compare subprocess exits 1 | corrupt rows: parser message at parser layer; valid row: fixture writes no envelope `version` and is rejected by design → re-pin fixture only after contract confirmation, keep a true valid v1/v2 control | version-first validation preempts; `_graph_dict` no envelope |
| p191_2 c2 (REG perf/hang) | >105 s hang on 16-file / 2.1 MB corpus (`p187_cva6…/fl_c2_parent.f`) | completes within a stated budget; **do not enlarge the timeout** | reproduced at HEAD; killed at 120 s |

## 4. Fix matrix (owner / action / proof)

Owners are role labels; scheduler assigns workers. `src` = source fix; `pin` =
deterministic test re-pin (must carry diff); `doc` = docs/claims; `tool` = gate
tooling; `env` = environment/probe.

| # | Groups (files) | Bucket | Owner | Action | Proof / negative control |
|---|---|---|---|---|---|
| F1 | p211_dynamic, bit_precision(expr/ternary/member), memory, packed_struct, p212_4(expr/struct), bit_precision_p8, signedness(const), integer_width, p199_1, p198_5, p194_5i, advanced_sv_features, cross_module, expr_bit_mapping | REG | producer/query src | restore typed bit production + typed-first query traversal on endpoint-less / expression / member / const paths (single authority); split per-cluster owner/variant matrix per REPAIR_PLAYBOOK | each test green; no skip; targeted + full canonical |
| F2a | complex_conditions(9), advanced_grammar, complex_sequential, case_multi_branch_v2 | REG | **query src** | query-confidence defect rooted in `src/sv_query/trace/core/query/signal.py:73-76` (`precision=="bit"` + bus/constant driver → `low`) | confidence exact; negative genuinely-unknown stays low |
| F2b | trace_function_call(5), p194_5a_compact, dynamic_provenance_serialization, p204_7_3_marking_pass | REG | **query/marking** | one missing-`function_call`/provenance marking root cause; do not split across producer/query | flag/precision propagate; compact/roundtrip preserve |
| F2c | trace_batch, port_ternary | REG | producer src | condition-driver extraction (conditional driver / condition list lost) | driver+condition assertions; negative no-cross |
| F3 | replication_fix, rhs_syntax, concat_lhs, concat_multiple, module_hierarchy, aliases, advanced_syntax, runtime_system_call, bit_select_hierarchical | REG | producer src | replication/alias/system-call/cross-module DRIVER endpoints + mode rebuild | driver-count assertions; cross-product negative control |
| F3b | bit_bridge_cache | REG | **cache/mode owner** | mode rebuild `37,37 not >` | mode-switch rebuild assertion |
| F4 | accuracy_a1_a2, edge_case_driveload, project_adaptation, verify_consistency, p200_02(overlap), p198_10, instance_scope*, p215_3_3a* | REG/probe | producer src + probe | fix missing bridges/scopes; confirm literal-node policy vs contract before deciding | recorded probe verdict per ambiguous item |
| F5 | test_concat_truth, test_case_branch_truth, test_clock_reset_truth, test_bit_select_truth, bit_precision_p7, bit_bridge_f4, open_source/picorv32 thresholds, spec_unsupported | STALE | test pin | re-pin exact sets/counts to typed graph with old→new diff + semantic reason; **thresholds require typed-aware replacement invariants (e.g. DRIVER edge count unchanged, bit-node bounds) plus a negative control — not looser numbers** | new values + diff artifact; a fabricated edge still fails |
| F6 | p215_3_2c, p215_3_2d, p213_2 | UPDATE | test pin | update helpers to `src_end`/`dst_end`/`RangeRef` instead of `dst_end is None`/`SignalRef`; **C-243 P2-4 reconciled (Option A, P215.6 F6): C-243 stays dispatch-class authority; materialized typed facts for port/always/ascending-literal destinations coexist when a complete typed plan exists (old→new re-pin), legacy is only the no-plan fallback; no source/tests reverted to legacy** | same assertions on new representation; typed bit ids exact, coarse carriers excluded |
| F7 | d2_run_json_failure, d12_error_envelope, semantic_adapter_api_surface, p191_2(plain), p200_13_claims_docs, p204_7_1, p204_7_5, agent_task_regression, p200_11 | UPDATE | tool/doc/pin | re-pin baselines, frozen API table, stage order, line-budget, test stub; **scanner P1-2: prove 2717→2548 delta then update CLAIMS+test to proven value (or restore), never pin 2717**; d2 keeps a true valid v1/v2 negative control | baseline diff; no runtime semantic change |
| F8a | trace_lookup, trace_manifest | KNOWN | **query/manifest owner** | `bit_parent` resolution (`exact` vs `bit_parent`) | documented red turns green |
| F8b | p198_4 | KNOWN | producer src + pin | ascending part-select offset | documented red turns green; no unrelated change |
| F9 | p191_2 c2 | **REG (perf/hang)** | producer/perf src + diagnosis | reproduce >105 s hang on the 16-file corpus; one controlled diagnosis; **do not enlarge timeout**; if graph-build blow-up after typed expansion, closure blocker needing source fix or user-approved budget | fixed budget met or explicit user-approved performance budget |

**Rule:** F5–F7 are the only legal re-pins. F1–F4 (incl. F2a–c, F3b), F8a, and
F8b are source fixes (F8b may re-pin only if the contract requires); F9 may not be
re-pinned and may not be normalised by raising the timeout.

## 5. Recommended first fix order

```text
1. F1 (typed bit production / typed-first query; per-cluster owner/variant matrix).
   Root-cause empty/downgraded results before touching STALE tests — many STALE
   files share files with REG (bit_precision, edge_case_driveload, signedness).
2. F2a query-confidence, F2b marking/provenance, F2c condition-driver production
   (three distinct mechanisms; do not merge their fixes).
3. F3 (replication/alias/system-call/cross-module) and F3b (cache/mode rebuild).
4. F4 ambiguous probes (instance_scope, p215_3_3a, verify_consistency,
   project_adaptation, negative_index) — decide src-fix vs pin with recorded verdict.
5. F8a query/manifest `bit_parent`, F8b ascending part-select.
6. F9 diagnose p191_2 c2 hang (>105 s; do not enlarge timeout).
7. F5–F7 deterministic re-pins only after source fixes freeze, each with a diff;
   scanner P1-2 and threshold invariants resolved first.
8. Static gates + full canonical on the frozen fix tree; independent review.
```

Rationale: re-pinning before source fixes would bake wrong values into goldens
and violates R3/R5; splitting a single root cause across owners violates
single-mechanism (AGENTS.md §3.16).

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
A7 test_p215_3_2d class_three (in UPDATE): confirm `_typed_edges` filter is the only
   cause **and reconcile the typed port/always/ascending literal expectation with
   CLAIMS C-243** (which calls ports/always/ascending "legacy/boundary"); do not
   re-pin until C-243 and the test agree (P2-4).
A8 test_spec_unsupported_syntax replication (STALE): confirm 13 edges are typed
   expansion, not a cross-product defect.
A9 RESOLVED by P215.3.2g: "no bit_expansion DRIVER emitter" is the correct reading;
   decision-table row 9 (CONNECTION bridge) and row 12 (structural BIT_SELECT/node
   creation) plus the retained table (`P215_3_2G…:285,288,379-381`) explicitly
   retain `expand_bus_conn_bit_bridges` / `create_hierarchical_bit_nodes` /
   `synthesize_missing_bit_bridges` (CONNECTION only) and forbid a DRIVER emitter.
   Scheduler records this scoping; acceptance D1 cites 2g rows 9/12 (not row 10).
```

## 7. P215.6 acceptance procedure / commands

Run from the frozen fix tree (not the c3eb65d3 triage tree). Record every log
with `sha256`.

### 7.0 Freeze + environment

```bash
git rev-parse HEAD                       # freeze SHA; review target == HEAD
export SVQ_GATE_BASE=c3eb65d3            # diff base == triage base for CRAP/lint
# bind the freeze SHA into the same artifact as the log sha:
{ git rev-parse HEAD; shasum -a 256 /tmp/gate_p215_6_final.log; } | tee /tmp/p215_6_evidence.txt
```

The r1 triage log has no commit line of its own; the card's "c3eb65d3" claim is an
assertion only. Final acceptance must bind `git rev-parse HEAD` + log sha in one
artifact (P2-9).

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

### C. CLI bit-layout probes (exact root §5 C, plus CLI literal/repeat)

Root §5 C: signed `iy[7] -> ia[2]`, zero `iy[7] -> 1'b0`, truncation
`iy[2] -> ia[2]`, literal/repeat exact typed bits. Use a 3-bit `ia` so the
signed extension lands on `ia[2]` exactly as the root states; do not substitute
a 4-bit source (r1 defect, P1-3).

```bash
cat > /tmp/p215_6_probe.sv <<'SV'
module xtop(input logic signed [2:0] ia, output logic [7:0] iy);
  assign iy = ia;                 // signed extension -> xtop.iy[7] <- xtop.ia[2]
endmodule
module ztop(input logic [2:0] ia, output logic [7:0] iy);
  assign iy = ia;                 // zero extension   -> ztop.iy[7] <- 1'b0
endmodule
module ttop(input logic [7:0] ia, output logic [2:0] iy);
  assign iy = ia;                 // truncation       -> ttop.iy[2] <- ttop.ia[2]
endmodule
module ltop(input logic [1:0] b, output logic [3:0] y, output logic [5:0] r);
  assign y = 4'b1010;             // literal          -> y[1] <- 1'b1, y[2] <- 1'b0
  assign r = {2{b}};              // repeat           -> r[3] <- b[1], r[0] <- b[0]
endmodule
SV
python3 run_cli.py trace fanin xtop.iy[7] --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ztop.iy[7] --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ttop.iy[2] --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ltop.y[1]  --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ltop.y[2]  --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ltop.r[3]  --file /tmp/p215_6_probe.sv --no-cache --json
python3 run_cli.py trace fanin ltop.r[0]  --file /tmp/p215_6_probe.sv --no-cache --json
```

Expected (all validated at the triage tree): signed `xtop.iy[7] -> xtop.ia[2]`;
zero `ztop.iy[7] -> 1'b0`; truncation `ttop.iy[2] -> ttop.ia[2]`; literal
`ltop.y[1] -> 1'b1`, `ltop.y[2] -> 1'b0`; repeat `ltop.r[3] -> ltop.b[1]`,
`ltop.r[0] -> ltop.b[0]`. The literal/repeat CLI probe is required by root §5 C;
`test_p215_3_2d` is a unit check, not a CLI probe (r1 defect, P1-3).

### D. Architecture / census checks

A9 is **resolved** by P215.3.2g decision-table rows 9 (CONNECTION bridge) and 12
(structural BIT_SELECT/node creation) plus the retained table
(`P215_3_2G…:285,288,379-381`): the retained helpers are structural/CONNECTION and
must emit **no DRIVER**. D1 is therefore "no `bit_expansion` DRIVER emitter", not
"no `bit_expansion` import"; D3 must be a behavioural census, not a grep (r1
defect, P1-5).

```bash
# D1: no bit_expansion DRIVER emitter (structural/CONNECTION retained per 2g rows 9/12)
! grep -rn "EdgeKind.DRIVER" src/sv_query/trace/core/builder/passes/bit_expansion.py
# D2: no forbidden migration call paths (docstring mentions allowed only)
! grep -rnE "is_target_edge\(|target_cutover\(|SVQ_P214_LEGACY_ORACLE" src/ tools/
# D3: executable single-producer census (behavioural, replaces grep-only D3)
python3 -m pytest \
  sim/tests/unit/test_p215_3_2g_legacy_deletion.py \
  -q -p no:randomly
# expected: 25 passed incl. test_f_g_census_named_corpora,
#   test_f_g_connection_bridge_stays_connection,
#   test_f_g_non_applicable_shapes_are_coarse_only,
#   test_f_g_mixed_group_has_one_producer_per_identity
# D4: snapshot reader compatibility (v1 loads, v2 loads, old reader rejects v2 by version)
python3 -m pytest sim/tests/unit/test_p215_5_snapshot_v2.py \
  sim/tests/unit/test_p200_09_snapshot_json.py -q -p no:randomly
```

Scheduler records the A9 scoping decision; D1/D3 are declared pass only with the
2g citation and the 25-pass census on the frozen tree.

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
blockers:  B1 102 REGs (incl. one reproducible >105 s hang) = the P215 cutover is not
             end-to-end correct; cannot close P215.6 until source fixes land and full
             canonical is green.
           B2 RESOLVED by 2g: A9 scoping recorded; D1 = "no bit_expansion DRIVER
             emitter"; D3 = 2g census (25 pass). Scheduler records the decision.
           B3 GPGPU smoke needs network + pinned clone (external, not bundled).
           B4 static-gate status at c3eb65d3 unknown (first run stopped pre-static);
             A–D green does not make E-ready.
           B5 177-red triage is at c3eb65d3; final counts must be re-derived on the
             frozen fix tree.
           B6 scanner count 2717→2548 (169 unaccounted) must be proven intentional
             removal or scanner-scope regression before any CLAIMS/test re-pin.
           B7 p191_2 c2 hang needs a controlled diagnosis; if graph-build blow-up,
             closure blocker (source fix or user-approved performance budget).
```

## 9. Scope split / missing information

```text
split candidate:   P215.6a  source-fix of REG clusters F1/F2a-c/F3/F3b/F4/F8a-b (blocks all).
                   P215.6b  deterministic re-pins F5-F7 after freeze.
                   P215.6c  acceptance evidence + GPGPU + architecture census + review.
                   Recommendation: keep in P215.6 but sequence a->b->c with a gate
                   after (a); if (a) exceeds repair budget, split a/b per REPAIR_PLAYBOOK.
missing info:      - contract verdict for A1-A6, A8 ambiguity list (A7 needs C-243).
                   - scanner 2717->2548 delta attribution (file/kind).
                   - p191_2 c2 hang root cause (perf diagnosis).
                   - GPGPU cache/network availability.
                   - c3eb65d3 static-gate status.
                   - A9 scoping decision recorded by scheduler (interpretation settled by 2g).
```

## 10. Design-review readiness

Ready for independent **design/acceptance re-review** of r2 with these caveats:

```text
ready:
  - task card, rule card, deterministic 177-red matrix (REG 102 / STALE 40 /
    UPDATE 32 / ENV 0 / KNOWN 3), per-group owners/proof, acceptance commands A-E.
  - P1-1..P1-5 closed (hang reclass, scanner delta direction, exact §5 probes +
    CLI literal/repeat, F1/F2 regroup, D1/D3 census + A9 citation).
  - representative Before->expected values, log evidence, validated CLI probes.
not yet:
  - ambiguity verdicts A1-A6/A8; A7 C-243 reconciliation.
  - scanner delta attribution; p191_2 hang diagnosis.
  - final red counts on the frozen fix tree.
  - static-gate status (E) and GPGPU availability.
```

This card **does not claim P215.6 complete**. Recommended next step: independent
design/acceptance re-review of r2, then open F1 (typed bit production / typed-first
query) as the first source-fix batch.

## 11. r2 revision log (review at `36cc7e75`)

### P1 closures

| P1 | Disposition in r2 |
|---|---|
| P1-1 `p191_2` c2 hang | Reclassified ENV→**REG (performance/hang)** in totals and table; §3 records the >105 s reproduction on the 16-file / 2.1 MB `fl_c2_parent.f`; F9 is now a diagnosis/source-fix owner with **do not enlarge timeout** and a user-approved-budget escape only. |
| P1-2 scanner re-pin direction | §3 and F7 now state **2548 = 2538 known + 10 allowed**; baseline 2617; CLAIMS say 2717; the card requires proving the 169-delta attribution before updating CLAIMS/test to the proven value or restoring — it no longer says "pin 2717". |
| P1-3 §5 C probes | §7 C restored to exact root §5: 3-bit signed `ia` so `xtop.iy[7] -> xtop.ia[2]`, zero `-> 1'b0`, truncation `ttop.iy[2] -> ttop.ia[2]`; added a **real CLI literal/repeat probe** (`ltop.y[1] -> 1'b1`, `ltop.r[3] -> ltop.b[1]`). All values validated at the triage tree. |
| P1-4 F1/F2 regroup | F1 no longer owns `function_call`/provenance. New **F2a** query-confidence (owner query; `signal.py:73-76`) and **F2b** marking/provenance (owner query/marking, single root cause), **F2c** condition-driver production (producer). |
| P1-5 architecture census | §7 D1 reworded to "no `bit_expansion` DRIVER emitter" citing 2g rows 9/12; D3 replaced with the executable 2g census (25 passed). A9 recorded as resolved by 2g; B2 updated. |

### P2 dispositions

| P2 | Disposition |
|---|---|
| 1 `p200_11` | Moved REG→UPDATE (test stub lacks `get_node`; `SignalGraph.get_node` exists). |
| 2 `p198_10` vs `p198_4` | Table records the CLI-path distinction (`p198_4` documented KNOWN at `P215_4D…:255`; `p198_10` green at `f55fb94` → REG). Buckets unchanged. |
| 3 d2 valid snapshots | Row records the missing-envelope cause and requires a true valid v1/v2 compare negative control + contract confirmation before UPDATE. |
| 4 `p215_3_2d class_three` | A7 now requires reconciling the port/always/ascending expectation with CLAIMS C-243 before re-pin. |
| 5 F5 thresholds | F5 now requires typed-aware replacement invariants (DRIVER count unchanged, bit-node bounds) + negative control, not looser numbers. |
| 6 `bit_bridge_cache` owner | Moved to new **F3b cache/mode owner**. |
| 7 `bit_parent` owner | Split into **F8a query/manifest owner** (`trace_lookup`/`trace_manifest`) and F8b producer (ascending). |
| 8 clock/reset wording | Table corrected: CLOCK count unchanged (2); DRIVER `3→11` is the typed expansion to re-pin. |
| 9 evidence HEAD stamp | §7.0 binds `git rev-parse HEAD` + log sha into one artifact; notes triage log has no commit line. |
| 10 B4 static status | §8/B4 and §9 keep static-gate status as a closure dependency; §10 states A–D green ≠ E-ready. |

### Reconciliation

Per-file matrix still 76 rows summing to **177**; buckets **REG 102 / STALE 40 /
UPDATE 32 / ENV 0 / KNOWN 3 = 177**. No new contradiction introduced. `p215_3_2d`
remains UPDATE (its failures are the endpoint-representation helper), with the
C-243 reconciliation tracked in A7.



## 12. Final closure

```text
status:          CLOSED as a PLAN item
code freeze:     3cf3972e
docs/evidence:   3d56aad0
full canonical:  gate_p215_6_final.log sha256 e615315f…
                 pytest 4469 passed / 0 failed / 126 deselected; static all PASS
GPGPU:           ok=true; ca3817b4; modules 34; nodes 200252; checks all true
scope:           19 passed
CLI probes:      7/7 exact
architecture:    D1/D2 clean; D3/D4 51 passed
triage:          177 -> 0
final review:    docs/validation/reviews/2026-12-24_3d56aad0_p215_6_final_acceptance.md
                 sha256 4a94183d…; READY WITH CAVEATS P0=0/P1=0/P2=7
C-258:           verified
versions:        snapshot 2.0 / graph 2.0 / cache 5.29 / graph semantics 85 / IR 3
fingerprint:     0c472271130e
P215 root:       <已完成>
final addendum: docs/validation/reviews/2026-12-24_bd85c037_p215_6_final_addendum.md READY WITH CAVEATS P0=0/P1=0/P2=3 (docs-only)
```
