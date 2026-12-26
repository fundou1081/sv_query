# P224 design review (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only design reviewer
- **Session**: `p224-design-review` (this session)
- **Model**: DeepSeek-V4.1-Flash-1214
- **Target HEAD**: `abbcedec6adbf750eb317c1d2b2df864f93c7583` (`docs(p224): add deferred residual design r1`)
- **Design base claimed**: `fe75ecb0`; source/test/tool tree is identical at `abbcedec`
  (HEAD only adds `PLAN.md`/`docs/INDEX.md`/`docs/dev/P224_DEFERRED_RESIDUALS.md`).
- **Artifact reviewed**: `docs/dev/P224_DEFERRED_RESIDUALS.md` r1 (789 lines), against
  PLAN rev230 P224, `docs/dev/P223_LOW_RISK_TRIAGE_HARDENING.md` deferred rows,
  `docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md`, P222/P223 closure reviews, and current
  source/tests.
- **Scope**: exactly `B01, B03, B04, B05, B06, B08, B21, B02-snapshot`.
- **Mode**: read-only design review. No repo edits, no implementation, no full canonical.

---

## Verdict

**NOT READY** — **P0=0, P1=5, P2=8, P3=3**.

The card has the right scope, decision stance (all 8 FIX), shared-authority direction,
red-first structure, phase split, closure gates and version/fingerprint framing. But
several proposed mechanisms/expected behaviors contradict verified source facts, and
the re-pin list misses existing shift tests that B06 necessarily breaks. These are
design-level blockers that must be corrected in r2 before implementation.

---

## P0

None.

---

## P1 — design-correctness blockers

### P1-1 — B01 `NodeLayout("unknown", None, marker)` cannot produce the promised `dynamic_index` unknown; it would produce a silent exact-empty

**Design:** `docs/dev/P224_DEFERRED_RESIDUALS.md:340-351`, `:361-364`; compare `:66-69`.
**Source:** `src/sv_query/trace/core/query/query_provenance.py:573-583`, `:694-712`,
`:903-922`; `src/sv_query/trace/core/query/signal_traversal.py:58-60`,
`:1351-1468`, `:1578-1607`; `src/sv_query/trace/core/query/session_ops.py:169-189`.

The card proposes skipping `_classify_array_chain` for dynamic-index nodes and returning
`NodeLayout("unknown", None, marker)` (unknown=None, marker_kind="dynamic_index"), then
claims "consumers that already allow marker-kind traversal ... continue to record explicit
`dynamic_index` via `node_marker_kind`/`make_unknown("dynamic_index")`".

Verified at HEAD:
- `NodeLayout.marker_kind` has **no reader anywhere in `src/sv_query`** (grep only finds
  the dataclass field at `query_provenance.py:615` and the `label` in `_classify_pre_typed`).
- `_load_unknown_blocks` (`signal_traversal.py:58-60`), `_find_loads`/`_trace_loads_recursive`
  (`:1362-1366`, `:1602-1606`) and `_consistency_signal_target`
  (`session_ops.py:180-186`) all read **`layout.unknown`**, not `marker_kind`.
- Therefore `unknown=None` means: `loads req_i` sees no blocking unknown and no recorded
  unknown; the dynamic child recurses over its outgoing `BIT_SELECT` edges (not data edges)
  and the row becomes `count=0`, `precision=bus` (or unknown via dynamic flag only),
  `query_unknown` absent — exactly the silent false-exact shape the red-first matrix says
  must never occur (`:521`, `:361-364`). `verify consistency` also returns no
  `dynamic_index` reason.
- Existing dynamic nodes confirm why this is subtle: probing `mem`, `mem[i]`, and `y` in a
  dynamic read gives `NodeLayout(precision='unknown', unknown=None,
  marker_kind='dynamic_index')` today only because the marker branch already precedes the
  valid-array-chain `bus` return. `trace_batch/fanin_2signals.json` pins a dynamic driver
  (`uart_top.rx_fifo.mem`) with `precision=unknown`, `dynamic_index=true`, and **no**
  row `query_unknown`. A blanket switch of the marker branch to
  `make_unknown("dynamic_index")` would change that golden and can drop `mem` from the
  driver list (`_trace_direct_driver_edge` treats any `sid_layout.unknown` as unknown and
  only appends nodes for `MARKER_DRIVER_KINDS = {runtime_system_call, function_call}`).

**Required r2 correction:** state that the chain-mismatch dynamic-index child returns
`NodeLayout("unknown", make_unknown("dynamic_index"), marker)` (or an explicitly named
equivalent) and that this path is distinguished from the generic marker-only branch so
existing `mem`/`mem[i]`/golden behavior is unchanged; enumerate the consumers that must
record it (`_load_unknown_blocks`/`_record_load_layout`, loads/traversal, consistency) and
add a golden-neutrality assertion for `trace_batch`/`trace_snapshot`. Do not rely on a dead
`marker_kind` field.

---

### P1-2 — B04 empirical root cause is wrong: the 8 materialized bit drivers are injected by `project_whole_target_overrides`, not by `_dedup_child_drivers`/`_concat_child_covered`

**Design:** `docs/dev/P224_DEFERRED_RESIDUALS.md:113-120`, `:389-412`, `:406-411`.
**Source:** `src/sv_query/trace/core/query/whole_target.py:63-141`;
`src/sv_query/trace/core/query/signal_traversal.py:73-100`, `:101-160`.

Read-only probe on `assign y_concat = {a[3:0], b[7:4]};`:
- `_collect_all_drivers('top.y_concat')` raw result is already `['top.a[3:0]', 'top.b[7:4]']`.
- `_find_drivers('top.y_concat')` depth-1 is also `['top.a[3:0]', 'top.b[7:4]']`.
- `_dedup_child_drivers` therefore never sees the materialized bit children at all; its
  parent-only `_concat_child_covered_by_parent` (`signal_traversal.py:148-160`) is not the
  mechanism.
- The 10-item result comes from `finalize_fanin_result` calling
  `project_whole_target_overrides` (`whole_target.py:63-71`, `:130-141`), whose
  `_override_source_nodes` (`:106-118`) treats every non-`typed_applicability_parent`
  DRIVER edge into a target bit child as an explicit override. Concat-materialized bit
  edges in the slice-source concat shape have `concat_materialized=True`,
  `concat_group=concat:top.y_concat:10`, and no `typed_applicability_parent`, so
  `_is_override_edge` (`:121-128`) accepts them and appends `a[0..3]`/`b[4..7]`.

The card's proposed coverage check in `_dedup_child_drivers`/`finalize_fanin_result` at the
existing pre-override position would not remove these bits unless the implementation also
excludes `concat_materialized` edges from override enumeration or moves the canonical
granularity pass **after** `project_whole_target_overrides`. Also, the coarse slice edges
in this shape have **no** `concat_group`/`concat_materialized` extra (probe), so grouping
must use assignment identity/slice coverage, not assume coarse group markers.

**Required r2 correction:** name `whole_target._override_source_nodes`/`_is_override_edge`
as the root-cause site (or explicitly canonicalize after override), specify how coarse
concat slices cover materialized bits via metadata (same assignment identity + source
slice coverage), and preserve existing literal-concat whole-target behavior
(`test_p215_4d_phase2.py:19-29`: `{c, 4'hA}` whole `h` → `["top.c", "4'd10"]`; its
materialized bit edges carry `typed_applicability_parent` and are skipped).

---

### P1-3 — B06 re-pin list is incomplete and contradicts "no re-pin for P218 Q03/Q04"; existing shift tests each pin fill lanes as `[]`

**Design:** `docs/dev/P224_DEFERRED_RESIDUALS.md:438-448`, `:526`, `:539-541`,
`:621-624`, `:646-660` (esp. `:659-660` "No re-pin for P218 Q03/Q04...").
**Tests (verified by read-only probes/reading):**
- `sim/tests/regression/test_p218_b1_bit_semantics.py:64-71`
  (`test_q03_fixed_shift_exact_and_constant_low_bit`): `fixed_shift.sv`
  (`y = a << 2`, 4-bit) `top.y[0]` asserts `low_ids == []` and `unknown is None`.
  Probe at HEAD: `y[0] -> ([], None)`, `y[1] -> ([], None)`. B06 makes these
  `["1'b0"]`, so this test **must** be re-pinned (not "no re-pin").
- `sim/tests/regression/test_p218_b1_bit_semantics.py:98-104`
  (`test_q04_driver_count_matches_empty_exact_subset`): `shift_only.sv`
  (`y[7] = a << 2`) asserts drivers `[]`, count/driver_count `0`, no unknown.
  Probe: the edge IR is `Cast(ShiftLeft(a,2))` width 1; `_dst_ir_bit` returns 0;
  fill constant at bit 0 should become `["1'b0"]` (count 1), so this Q04 empty-exact pin
  also changes (or must explicitly remain empty only if the high-out-of-range left-shift
  fill rule is deliberately excluded — that would be a semantic inconsistency with
  low-bit shift fill).
- `sim/tests/unit/test_p197_13_shift_direction.py:56-80` and `:88-101`
  (`test_ascending_slice_destination_preserves_dependencies`,
  `test_descending_slice_destination_preserves_dependencies`): query lanes via
  `trace_fanin` assert fill lanes `top.y[4]`/`[5]` (and `[2]`/`[3]`) are `[]`; B06 changes
  them to `["1'b0"]`.
- Unit tests that call the legacy helper `_expr_source_bits`/`_expr_dst_bits`
  (`test_p197_17_sign_fill.py:38-67`, `test_p198_5_bit_mapping.py:20-47`,
  `test_p197_19_nested_shift.py`) assert fill `[]`/destination absence; they stay green
  **only if** the "small adapter" keeps the legacy list-only contract (constants dropped)
  for those callers. The card mentions an adapter (`:243-244`) but does not explicitly
  bind these tests/re-pin disposition to it.

**Required r2 correction:** enumerate every shift-fill re-pin (P218 Q03/Q04, P197.13 slice
lanes, and any others the implementer's global diff finds), decide the high-out-of-range
left-shift fill semantics explicitly (constant `1'b0` vs no-dependency), and state that
legacy `_expr_source_bits`/`_expr_dst_bits` tests keep their `[]` contract via the adapter.

---

### P1-4 — B03's deferred re-pin fixture queries a scalar whole node (`assign y[0] = en ? a[0] : b[0]; query top.y`), but Authority B `bit_driver_facts`/`bit_driver_candidates` has no candidates for that shape

**Design:** `docs/dev/P224_DEFERRED_RESIDUALS.md:366-385`, `:522`, `:532-534`.
**Source:** `src/sv_query/trace/core/query/bit_drivers.py:194-216`;
`src/sv_query/trace/core/query/signal_traversal.py:1107-1218`;
`src/sv_query/cli/core/semantic/trace_common.py:1278-1322`.
**Test:** `sim/tests/unit/test_p223_deferred_invariants.py:42-56`.

Read-only probes:
- Fixture `b03` (`assign y = en ? a : b`, bus `[7:0]`): parent edges `a->y`/`b->y`
  carry `cond='en'`/`'!(en)'`, bit query `top.y[0]` has no direct edges;
  `attach_edge_conditions` direct-edge fallback yields `[]` — matches the card.
- Fixture `b03bit` (`assign y[0] = en ? a[0] : b[0];`, scalar `y`, query `top.y`):
  graph has `DRIVER top.a[0] -> top.y[0]` (`cond='en'`), `DRIVER top.b[0] -> top.y[0]`
  (`cond='!(en)'`), and `BIT_SELECT top.y[0] -> top.y`; `_find_drivers('top.y')` is `[]`;
  no-depth fanin reaches `a[0]`, `b[0]` only through `_expand_incoming_bit_select`.
- `bit_driver_candidates(graph, 'top.y', 0)` yields nothing (scalar whole node has no
  parent, and no direct drivers into `top.y`). So an Authority B keyed strictly on
  `bit_driver_facts(node_id, bit)` cannot supply the producing edges for the deferred
  invariant test's query, even though the card re-pins that test to fixed
  conditions/conflict (`:532-534`).
- Also, §3.2 attaches only each item's immediate producing edge; for nested bit ternary
  (`y[0]` bit query where `a` is itself ternary-driven), transitive bit items would get
  only their immediate condition rather than the bus-like composed path (`en && en2`).
  The card preserves path composition only for whole-bus targets (`:372-374`), so bit and
  bus condition fields would diverge on multi-hop cases.

**Required r2 correction:** define Authority B enumeration for scalar whole targets with
materialized bit children (subsume the `_expand_incoming_bit_select` path, not just
`bit_driver_candidates`), and specify bit path/condition composition for transitive
drivers (or record an explicit boundary + test). Add the scalar-whole B03 re-pin row and a
nested bit-ternary row to the matrix.

---

### P1-5 — B05 "condition_chain first condition" can falsely fold a nested condition to unconditional

**Design:** `docs/dev/P224_DEFERRED_RESIDUALS.md:230-233`, `:415-427`.
**Probe:** For `assign z = 1'b1 ? (en ? c : d) : b;` the graph edges are:
- `top.b -> top.z` `cond="!(1'b1)"`, `condition_chain=["!(1'b1)"]`
- `top.c -> top.z` `cond="1'b1 && en"`, `condition_chain=["1'b1", "en"]`
- `top.d -> top.z` `cond="1'b1 && !(en)"`, `condition_chain=["1'b1", "!(en)"]`

If Authority A evaluates "condition_chain first condition" (`["1'b1", "en"]` → first is
`1'b1` = true) and applies "provably true condition → edge is unconditionally contributing;
... condition status unconditional for selection/conflict", the `c` arm would be reported
unconditional/tautological even though it still depends on `en` — a false-certainty
regression. Evaluating `edge.condition` text `"1'b1 && en"` with a literal/negation-only
predicate yields `None` (safe), so the two statements in the card are inconsistent.

**Required r2 correction:** evaluate the complete condition conjunction with an all-elements
rule (false if **any** chain element is provably false; unconditionally contributing only if
**all** elements are provably true; otherwise `None`/conservative), or restrict folding to a
whole `edge.condition` that parses entirely as literal/negation and never use a single
chain prefix. Add the nested constant-true-outer fixture and a `1'bx`/`1'bz` regression row.
(Existing `1'bx`/`!(1'bx)` 2-state mutex behavior must remain unchanged; the card notes this
but the predicate boundary should be explicit in tests.)

---

## P2 — design gaps and incomplete precision

### P2-1 — B02-snapshot `module_type` parity gap
**Design:** `:290-331`, `:492-509`. Authority C persists per-instance `module_type`, but
`params.py` computes `module_type` live via `_module_type(tracer, path)`
(`cli/core/semantic/params.py:28-40`), which on hydrated snapshots returns `None`.
Verified probe: live `params top.u` has `module_type="child"`; hydrated snapshot
`_module_type("top.u")` is `None`. The card's expected "snapshot `params` equal live" is
false for the full `params` result for child instances unless params/scope consume the
persisted `module_type` when authoritative. Specify this consumer touchpoint and test full
result equality (including `module_type`), not just parameter rows.

### P2-2 — B02-snapshot capture/validation/scope surface under-specified
**Design:** `:307-331`.
- Capture enumerates `list_top_modules()` + `get_instances()` paths; `_find_instance_symbol`
  uses `adapter.get_module_instances()` + `root.topInstances`. MIG `get_instances()` and
  adapter enumeration can diverge (e.g., generate scopes/unnamed instances); capture should
  use the same enumerator as the live resolver or prove equality for all live-resolvable
  paths.
- Validation wording is self-ambiguous ("unknown extra keys ignored? keep strict schema:
  reject malformed"); choose one schema rule, and place the validator where
  `SnapshotManager.load`, `_list_snapshots`/`show`, CLI `--from-snapshot`, and
  `GraphSession(from_snapshot=...)` all call it (currently `validate_graph_payload` is the
  shared entry point).
- `parameters_authoritative` must be added to every `scope` branch (instance/class/
  generate/fallback, including `_scope_fallback` dicts in `session_ops.py:413-455`), plus
  registry/result schema/generated capabilities; the matrix does not explicitly pin fresh
  `parameters_authoritative=true`, legacy `false`, or class/generate branches.

### P2-3 — B04 `multi_driver`/conflict/order left to implementation (§11 open Q1)
**Design:** `:406-411`, `:728-732`. Pre-commit the expected row: canonical order
`[top.a[3:0], top.b[7:4]]`, `count=2`, `driver_count=2`, `multi_driver=true`,
`driver_conflict=possible`, and note that `_bit_select_source_expansion` is currently true
because coarse slice sources have parents (`trace_common.py:779-798`), so
`_reconcile_exact_count` yields `len(unique)=2` once the outcome is canonical. Pin these in
the matrix instead of "pin whatever the authority derives".

### P2-4 — B06 legacy/builder boundary must be explicit for graph neutrality
**Design:** `:240-244`, `:433-441`, `:623-638`. `endpoint_compiler.py:738-744,800-807`
calls `constant_bits`/`output_source_bits` at graph-build time. Authority A must keep the
builder on the legacy list adapter (no materialized fill CONST nodes), otherwise graph
content/fingerprint changes and the contingency bump (90→91 and re-baseline) is required.
State this explicitly alongside the query-local CONST resolver and add consumer tests for
the query-local `1'b0` node in `drivers`/stats/conflict/verify-claim/paths/evidence JSON.

### P2-5 — B03 root-cause attribution includes a dead helper; transitive bit paths unhandled
**Design:** `:95-97`, `:377-380`. `_driver_is_conditional`
(`cli/core/semantic/trace_common.py:696-705`) is referenced only by
`_exact_subset_stats` (`:706-720`), which itself has no call site in `src/`. The live
condition/conflict defect is `attach_edge_conditions`/`_apply_paths` + bit-item facts.
Also specify multi-hop bit condition composition (see P1-4), and test a nested bit ternary
so bus/bit condition semantics truly match.

### P2-6 — B08 iterative rewrite needs an explicit frame/order equivalence contract
**Design:** `:450-474`, `:697`. `_trace_drivers_recursive` recurses from many helpers
(`_expand_incoming_bit_select`, `_expand_bit_children`, `_maybe_lift_to_parent_bus`,
`_trace_parent_bit_drivers`, `_handle_connection_source`, `_append_source`,
`_trace_direct_driver_edge`) and `_trace_loads_recursive` recurses in several branches.
The card names frame fields and equivalence in prose but not the exact stack-push order,
`seen_ids` timing (currently added before recursion; `_append_source` also adds before
recursing), or pre-order append equivalence at each helper. Require the before/after
byte-identical comparison at 100/200/400 stages and the retained depth-boundary A06b probe
to be part of the red-first/green matrix, not only risks.

### P2-7 — Red-first matrix gaps
**Design:** `:519-546`. Add: nested bit/condition-chain cases (B03/B05), scalar-whole
`y[0]` B03 row, all shift re-pins (P1-3), literal/partial concat whole-bus regression
(`test_p215_4d_phase2`), fresh snapshot `parameters_authoritative=true` + module_type
parity + class/generate fallback, and query-local CONST consumer JSON rows. For B01 add an
explicit assertion that existing dynamic `mem`/`mem[i]` rows and `trace_batch` golden stay
unchanged.

### P2-8 — Docs/closure pack misses the P224 card status/closure segment
**Design:** `:604-617`, `:585-589`. P223 closure review P2-1 required the design card to
carry a CLOSED status/closure segment at closure; §6 does not list
`docs/dev/P224_DEFERRED_RESIDUALS.md` itself (header status + closure evidence). Also note
`KNOWN_LIMITATIONS.md` currently has two `### 3.31` headings (`:805`, `:886`); point the
update at the P223 section (`:886`). Explicitly list `./svq-plan check`,
`./svq-ledger check`, `python3 tools/check_docs.py --strict`,
`python3 tools/check_agent_docs.py` in the gate list (some are implied by "docs checks").

---

## P3 — nits

- B01 predicate convergence: quantified `is_dynamic_index` equivalence was spot-checked
  (`query_provenance.py:586-596` vs `trace_common.py:223,267-269`); both accept the same
  bracket-suffix patterns. Good, but state that the numeric-base-literal rule-15 item stays
  open (already in §9).
- B21: the proposed source canonicalization (1-bit whole node stays scalar id, explicit bit
  children keep `[bit]`) matches `_source_fastpath`/`_map_source_ir`; verify that changing
  scalar target bit_index at loads does not flip `_packed_parent_step`/fanout member
  targeting (`signal.py:215-233`) — those use `semantic_bit_index` directly and should stay
  explicit-metadata-only.
- `test_p201`-style docs/claim wording: mention `driver_count == len(distinct canonical
  drivers)` for concat rows explicitly in `SEMANTIC_CONTRACTS` §4.5 (the current sentence
  says count stays `len(distinct)` until B04).

---

## What is correct (verified)

- **Scope/decision:** exactly the eight P223-deferred IDs, all FIX, B07 remains no-action,
  P216/A01–A08 out of scope. No re-opening of closed P222/P223 claims.
- **Verified currents:** B01 dynamic marker vs chain precedence (`query_provenance.py:694`,
  `:903-922`); B03 missing direct bit edges/condition attachment
  (`trace_common.py:1278-1322`); B04 probe 10 items includes slice+bit; B05 constant
  ternary graph edges `1'b0`/`!(1'b0)`; B06 `_res_shift`/`_result` out-of-range returns `[]`
  and graph has no `1'b0` node for shift fixtures; B08 recursion path named; B21 scalar
  `(0,0)` classifies `bit` via `_width_len == 1` and `_direct_source_plan` short-circuits
  `bit_filter is None`; B02 snapshot lacks `instance_parameters`, `params --from-snapshot`
  reports live-source error, hydrated session scope parameters `[]`, and
  `scope.py::_params_for` is dead.
- **Shared authorities A/B/C** are the right convergence direction (one projection/
  constant-fold authority, one per-bit driver fact authority, one snapshot metadata
  authority); graph-neutral query-time stance is viable once P1-2/P1-5/P2-4 are corrected.
- **Version/fingerprint/snapshot stance** is sound: snapshot additive 2.0 mirrors P223 B18
  tri-state precedent; missing key = legacy/unknown, no version bump; fingerprint/query_sha
  neutrality reasoning holds for `golden_mini` queries (`calc_chain.s5` only).
- **Existing invariants** (Q03 bitwise/ternary, Q05 static sibling exact, P222 A01/A03/
  A06/A07, P223 B02 live top params, B10–B19) are acknowledged as regression gates; plain
  copy scalar/integer IDs stay stable via `_source_fastpath`.
- **Phases/split/closure/gates:** four independently landable batches with natural
  P224.snapshot split seam; red-first requirement; independent closure review; full
  `bash tools/run_gates.sh` on frozen tree; no allowlist/skip; docs/claims/registry update
  plan mostly complete.

---

## Commands run (read-only; no repo edits)

```
git rev-parse HEAD; git log --oneline -8; git show --stat HEAD
wc -l docs/dev/P224_DEFERRED_RESIDUALS.md PLAN.md docs/dev/P223_LOW_RISK_TRIAGE_HARDENING.md docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md
grep/sed inspections of:
  docs/dev/P224_DEFERRED_RESIDUALS.md (full 789 lines)
  PLAN.md P224 leaves/current item; P223 design deferred rows; P223 closure reviews
  src/sv_query/trace/core/query/{query_provenance,signal_traversal,bit_drivers,whole_target,expr_bit_mapping,signal,session_ops,consistency}.py
  src/sv_query/trace/core/bit_mapping.py
  src/sv_query/cli/core/semantic/{trace,trace_common,condition_analysis,params,scope}.py
  src/sv_query/trace/core/{snapshot_manager,snapshot_schema}.py; snapshot CLI; unified_tracer.py
  sim/tests/unit/test_p223_deferred_invariants.py, test_p223_driver_count_q04.py,
  test_p223_top_params.py, test_p223_snapshot_top_metadata.py,
  test_p218_b1_bit_semantics.py, test_p197_13_shift_direction.py,
  test_p197_17_sign_fill.py, test_p197_19_nested_shift.py,
  test_p198_5_bit_mapping.py, test_p215_4d_phase2.py, test_p222_a07_param_lhs_index.py,
  test_p208_1_scalar_bit_width.py, test_p200_02_bit_layout.py,
  test_trace_dynamic_index.py, test_p223_longchain_visibility.py
Read-only Python probes (PYTHONPATH=src, temp fixtures under /tmp only, --no-cache/no repo writes):
  shift fixed_shift/shift_only/arith_shift/dyn_shift outcomes and IR widths
  concat {a[3:0],b[7:4]}: collect_all/find_drivers/override_sources/final outcome;
    literal concat {c,4'hA} graph + whole outcome
  nested ternary conditions/chains (1'b0, 1'b1 outer, en inner)
  dynamic memory mem/mem[i]/y classification + marker_kind
  snapshot save/hydrate probe: params_for_instance top/top.u/child, _module_type live vs snapshot, scope top
  B03 b03/b03bit graph edges + find_drivers/fanout
```

No implementation, no full canonical, no gate runs.

---

## Design gate

**DESIGN GATE: CLOSED (NOT READY)** — P0=0, P1=5, P2=8, P3=3.

Re-review after r2 closes P1-1 through P1-5 (B01 unknown representation/consumer contract,
B04 root-cause/fix location, B06 complete re-pin + semantics, B03 scalar-whole/nested
facts, B05 full-condition conjunction) and dispositions P2-1..P2-8. Do not start
implementation on r1.

## Explicit unverified limits

- Did not run pytest/canonical or any `tools/run_gates.sh`/fingerprint/scanner/docs gate.
- Did not exhaustively enumerate every existing test touching scalar-bit, concat, or shift
  queries; the listed missed re-pins are verified instances, not a claimed complete census.
- Did not inspect every consumer of query-local CONST nodes or every snapshot metadata
  reader beyond params/scope/load/list/show.
- Did not verify B08 iterative performance/order empirically (design-only).
- Did not verify generated capabilities/descriptor checks or `check_graph_fingerprint.py`
  execution; version neutrality was reasoned from query/fixture inspection.
- Line numbers in the card refer to `fe75ecb0`; source files are unchanged at `abbcedec`
  per `git show --stat HEAD`, but distinct-documentation line numbers in `KNOWN_LIMITATIONS`
  (duplicate §3.31) were only spot-checked.
