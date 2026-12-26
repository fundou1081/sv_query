# P224 — post-P223 deferred semantic residuals (design card r1)

Status: **DESIGN r1 — ready for independent design review** (design-only; no
source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX edits; no commit).
Base: `fe75ecb0` (`worker/p224-design`, branch off P223 closure); PLAN rev229
P224 (r229).
Scope: **only** the eight P223-deferred residuals: **B01, B03, B04, B05, B06,
B08, B21, B02-snapshot**. Out of scope: P216 (external-blocked); P223 fixed items;
B07 (no-action); `is_dynamic_index` numeric-base-literal rule-15 audit item (see
§9); P222 A01–A08 reopened claims; new CLI/session surface expansion.
Evidence mode: read-only probes at `fe75ecb0` under `/tmp/p224probe/` with
`PYTHONPATH=src python3 run_cli.py … --json` + `UnifiedTracer` inspection (§12).

---

## 0. Thesis and decisions

All eight deferred items are **FIX now**; none is a genuine documented limitation
at the current tree. The P223 deferral deferred them as *modelling work*, not as
accepted scope. The fixes share three small authorities instead of eight local
branches (AGENTS rule 16):

1. **bit projection / constant-fold authority** (core query) — used by B03, B05,
   B06, B21 (and by B01's classification precedence);
2. **bit-driver fact authority** (one canonical per-bit driver record with its
   producing edge + condition + assignment identity) — used by traversal, stats,
   conflict, condition attachment, concat granularity, and load contrast;
3. **snapshot metadata authority** — additive `instance_parameters` capture +
   hydrate, mirroring P223 B18's `top_modules` tri-state legacy rule (B02-snapshot).

| ID | Decision | Verified current behavior at `fe75ecb0` | Expected semantic truth |
|---|---|---|---|
| B01 | **FIX** | `loads req_i --depth 1` and no-depth → `precision=unknown`, `count=0`, `query_unknown.kind=unknown_layout`; dynamic child `req_i[ptr]` classifies `unknown_layout` because array-chain check runs before the `dynamic_index` marker. | Dynamic read is an explicit **`dynamic_index`** unknown (`runtime dynamic index determines value`), never `unknown_layout` and never a false exact. Q05 static-sibling exactness preserved. |
| B03 | **FIX** | Bus `y=en?a:b` → conditions `['en','!(en)']`, conflict `proven_exclusive_2state`; bit `y[0]` → same drivers but conditions `[]`, conflict `possible`, item `condition_status=unknown`. | Bit-level driver facts carry the producing parent/typed edge's condition; bit conflict/conditions match the bus (`en` vs `!(en)` → `proven_exclusive_2state`). |
| B04 | **FIX** | `assign y_concat={a[3:0],b[7:4]}` → 10 drivers: slice nodes `a[3:0]`, `b[7:4]` **plus** all 4 materialized bits each; `driver_count=10`, `multi_driver=true`. | One canonical granularity per concat segment: for whole-bus targets the coarse concat-segment source nodes replace their materialized bit children → 2 logical drivers; bit queries stay bit-exact. Q04 count derives from canonical distinct exact drivers. |
| B05 | **FIX** | `assign y_c0=1'b0 ? a : b` → bus drivers `[a,b]`, conditions `["1'b0","!(1'b0)"]`, conflict `possible`; bit `y_c0[0]` → `[a[0],b[0]]`; `loads a` → `['top.y_c0']`. Same for constant-true `1'b1 ? a : b`. | Provably constant condition selects one arm (`1'b0` → false arm `b`; `1'b1` → true arm `a`); impossible arm is not a driver and not a load. `1'bx`/`1'bz` not folded. |
| B06 | **FIX** | `yshl=a<<2` bit 0/1 → `drivers=[]`, `precision=bit`, no unknown; `yshr=a>>2` bit 7 → `[]`; graph has no `1'b0` node. | Fill bits are constant `1'b0` (one CONST driver `1'b0`), not empty and not unknown; signed arithmetic right shift keeps sign-bit fill; dynamic shift stays explicit `unsupported_expression_mapping`. |
| B08 | **FIX** | 500-stage fanin via CLI raises `RecursionError` → `E_INTERNAL`; tracer threshold ~500; 400 stages OK (0.03 s). | Iterative traversal completes 500/1000-stage fanin exactly, deterministic, no recursion error; budgets remain visible (`condition_truncated`/`max_depth`) and explicit failures still fail loudly. |
| B21 | **FIX** | Scalar `assign y0=(a0&b0)&1'b0` → drivers `[a0,b0]`, count 2, conflict `possible`; `assign y2=a0&1'b0` → drivers `[a0]` (`a0` false dependency); `loads a0` → `['top.y2']`. Bus `a & 8'h00` bit query already yields `1'b0`. | Scalar 1-bit target (`precision=bit`, no parent bit metadata) projects IR at bit 0 exactly like an explicit bit: `…&1'b0` → `1'b0`, count 1; `a0&b0` stays `[a0,b0]` (canonical scalar ids, no `[0]` drift); loads of `a0` drop the constant-forced consumer. |
| B02-snapshot | **FIX** | Fresh snapshot has no parameter metadata; `params top --from-snapshot` → explicit “requires live sources” error; session `GraphSession(from_snapshot=…).scope("top")["parameters"]` → `[]` (silent empty). | Fresh `snapshot save` persists additive instance-parameter metadata captured from live source metadata; snapshot `params <top>/<child>` and session/CLI `scope.parameters` equal live; legacy snapshots (missing key) remain explicit unknown/limitation, never fabricated. |

No NO-ACTION rows among the eight. B07 remains P223's NO-ACTION and is not
revisited. All graph/query invariants from P215–P223 (Q03/Q04/Q05/Q06/Q07, P222
A01–A08, P223 B02 live top params, B10–B19, B22/B23) are regressions, not
re-pins, except the explicit list in §7.2.

---

## 1. Verified currents and root causes (read-only probes)

### 1.1 B01 — dynamic-index child classification/taint

- `sim/tests/fixtures/minimal_arbiter/arbiter.sv` contains `case (1'b1)
  req_i[ptr]` / `req_i[ptr+1]` / `req_i[ptr+2]`.
- Graph nodes `sm2cluster_arb.arb_inst.req_i[ptr]` (and `ptr+1`, `ptr+2`):
  `kind=SIGNAL`, `width=(0,0)`, `parent=…req_i` (bus width `(3,0)`), no
  bit_range/semantic marker. `node_marker_kind` → `dynamic_index`, but
  `classify_node` returns `NodeLayout(precision='unknown',
  unknown=QueryUnknown(kind='unknown_layout'), marker_kind=None)`.
- Root cause: `query_provenance.py:694` `_classify_array_chain` accepts the dynamic
  child as an array-chain candidate (`_array_chain_candidate`: parent present, no
  bit metadata) and `_array_chain_valid` rejects it because child width `(0,0)` ≠
  root width `(3,0)`; `classify_node` (`:903`) returns a non-None chain unknown
  **before** the `marker is not None` branch. The id-based marker is computed but
  discarded.
- Consumers: `signal_traversal.py:56` `_load_unknown_blocks` blocks every unknown
  except `dynamic_index`; because the child is `unknown_layout`, loads of `req_i`
  stop and report `unknown_layout`. `_dynamic_element_children` (`:1272`) already
  enumerates dynamic children by `is_dynamic_index` + `parent`; `req_i[ptr]` has
  only `BIT_SELECT` edges back to `req_i`/module (the `case` condition lives on
  the `ptr -> grant_idx_o` DRIVER edge `condition="1'b1 == req_i[ptr]"`), so no
  data-edge consumer node is modelled.
- Q05 invariant to preserve: dynamic-**write** taint and dynamic read taint
  propagation in `marking.py:624-633` / `trace_common.py:245-255`; static sibling
  `mem[1]` stays exact (`test_p218_b1_bit_semantics.py:112`).
- Duplicate predicate: `query_provenance.py:584` and `trace_common.py:267` each
  implement `is_dynamic_index`; B01 should converge on the shared predicate
  without changing its accepted forms (numeric-base-literal refinement stays
  out-of-scope residual §9).

### 1.2 B03 — bit-level ternary condition/conflict

- Fixture `assign y = en ? a : b;` (`[7:0]`). Graph has DRIVER edges
  `top.a -> top.y` (`condition='en'`, `condition_chain=['en']`) and
  `top.b -> top.y` (`condition='!(en)'`), plus `BRANCH_*` to
  `top.y.ternary_en`; no direct edges to `top.y[0]`.
- Bit `top.y[0]` drivers `[top.a[0], top.b[0]]` are produced by
  `_find_drivers` parent-bit candidates through `bit_driver_candidates`
  (`expr_bit_mapping` IR ternary mapping). The driver nodes are reported without
  their producing edge.
- Root cause: `trace_common.py:1278` `attach_edge_conditions` only inspects graph
  edges directly between the item (`top.a[0]`) and root (`top.y[0]`); none exist,
  so `_direct_paths` is empty and `_apply_paths` writes `condition=""`,
  `condition_status="unknown"`, `conditions=[]`. `_driver_is_conditional`
  (`trace_common.py:_driver_is_conditional`) likewise checks only direct edges
  into the target node; `driver_conflict_analysis` (`condition_analysis.py:302`)
  sees empty conditions → `possible`. Bus query works because its item nodes are
  the edge sources.
- Expected truth: bit-level facts must reuse the same producing edge
  (`condition`/`condition_chain`), so `top.a[0]`/`top.b[0]` carry `en`/`!(en)` and
  conflict is `proven_exclusive_2state` (same syntactic 2-state confidence as
  bus, `four_state_safe=false`).

### 1.3 B04 — concat granularity

- Fixture `assign y_concat = {a[3:0], b[7:4]};` (`a,b` `[7:0]`).
- Graph has: coarse segment DRIVER edges `top.a[3:0] -> top.y_concat` and
  `top.b[7:4] -> top.y_concat`; **and** materialized bit DRIVER edges
  `top.a[0..3] -> top.y_concat[4..7]`, `top.b[4..7] -> top.y_concat[0..3]`,
  each carrying `concat_materialized=True`, `concat_group='concat:top.y_concat:10'`.
- `drivers top.y_concat` returns 10 items: `top.a[0]`, `a[1]`, `a[2]`,
  `a[3:0]`, `a[3]`, `b[4]`, `b[5]`, `b[6]`, `b[7:4]`, `b[7]`; `count=10`,
  `driver_count=10`, `multi_driver=true`, conflict `possible`. Bit
  `drivers top.y_concat[0]` is already exact `[top.b[4]]`, count 1.
- Root cause: `_dedup_child_drivers` (`signal_traversal.py:96-121`) for a
  multi-bit target only calls `_concat_child_covered_by_parent` (`:148`), which
  requires the child's **parent bus** (`top.a`) to be in the driver set; the
  coarse concat source is the **slice node** `top.a[3:0]`, so coverage is never
  recognized. `whole_target._concat_child_covered` has the same parent-only
  rule. Both granularities survive; stats/Q04 count both.
- P223 `test_p223_driver_count_q04.py:49` pins 10 with the comment “B04
  granularity not yet folded (P224)”; deliberate re-pin to 2 expected.

### 1.4 B05 — constant-false ternary

- Fixture `assign y_c0 = 1'b0 ? a : b;` (`[7:0]`).
- Bus: drivers `[top.a, top.b]`, conditions `["1'b0", "!(1'b0)"]`, conflict
  `possible`; bit `y_c0[0]`: `[top.a[0], top.b[0]]`, conditions `[]`; `loads
  top.a` → `['top.y_c0']`; same for `1'b1 ? a : b` (both arms kept).
- Root cause: `bit_mapping._res_ternary` (`bit_mapping.py:_res_ternary`) and
  `_in_ternary` always union both arms and ignore `expr.children[0]`; graph
  builder keeps both conditional DRIVER edges; traversal/loads/condition facts
  never evaluate the constant condition; `condition_analysis.py` can simplify
  `!(1'b0)`→`1'b1`, but only as a derived annotation after selection.
- Four-state boundary: `1'bx ? a : b` must **not** be folded; note the existing
  probe shows bus conflict `proven_exclusive_2state` for `1'bx`/`!(1'bx)` via
  syntactic complement — that latent conservatism is out of scope and must not
  worsen.

### 1.5 B06 — shift fill constants

- Fixture `yshl = a << 2; yshr = a >> 2;` (`[7:0]`). Graph has only coarse DRIVER
  edges `a -> yshl` (`expr='a << 2'`) and `a -> yshr` (`expr='a >> 2'`); no
  `1'b0` CONST node in this graph.
- `drivers yshl[0]`, `yshl[1]`, `yshr[7]` → `[]`, `precision=bit`,
  `query_unknown=null`, conflict `none` (silently suggests no driver).
- Root cause: `bit_mapping._res_shift` maps out-of-range source bits through
  `_result(child, delta)`; `_result` returns `[]` (no dependency) when
  `delta < 0` or `delta >= child.width`. `[]` is overloaded as both “constant
  fill” and “known no dependency”. `endpoint_compiler._fill_bit`
  (`:131`) already names `1'b0`/sign fill for typed literal/repeat paths, but the
  expression-IR shift path does not; `_with_constants` only handles
  `And/Or/Xor/Xnor` literal operands. A related binary `&0` bit query works via
  `_with_constants` and graph CONST node `1'b0` (probe: and0 `y[0]` → `["1'b0"]`).

### 1.6 B08 — deep recursion

- Generated chain `top.s1..s520` (`assign sN=s(N-1)`): CLI `trace fanin top.s520`
  → `ok=false`, `error_code=E_INTERNAL`, empty error text; tracer threshold:
  480 OK (nodes 480), 500/520 `RecursionError` inside
  `_collect_all_drivers` → `_trace_drivers_recursive` →
  `_trace_direct_driver_edge` → `_trace_drivers_recursive`
  (`signal_traversal.py:87,195,619`).
- Root cause: Python recursion depth on the driver traversal stack; recursion is
  the implementation, not an intended depth limit (`max_depth=None` means full
  fanin). `trace_fanout`/loads has the symmetric recursive
  `_trace_loads_recursive` (`:1578`). `_find_paths` in CLI metadata is a shallow
  bounded DFS (`MAX_PATH_DEPTH=20`, iterative-safe depth) and should remain
  visible truncation, not error.
- P223 `test_p223_longchain_visibility.py:test_500_stage_fanin_fails_loudly_not_ok_empty`
  pins current failure; deliberate re-pin to exact success (plus a separate
  explicit-budget failure row for genuinely truncated/budgeted queries).

### 1.7 B21 — scalar-bit `&1'b0` exactness

- Fixtures: `assign y0=(a0&b0)&1'b0;` (`b21.sv`), `assign y1=a0&b0;
  assign y2=a0&1'b0;` (`scalar_and.sv`), all scalar `width=(0,0)`.
- Graph edges `a0 -> y0`, `b0 -> y0` carry `expr="(a0 & b0) & 1'b0"` (IR root
  `And` with literal `1'b0`); graph has CONST `1'b0`. `y0` drivers `[a0,b0]`,
  count 2; `y2` drivers `[a0]`; `loads a0` includes `y2`.
- Root cause: `semantic_bit_index` (`query_provenance.py:974`) returns `None` for
  a scalar whole node (no `parent_bit_start`), so `_bit_index_of` is `None`.
  `_direct_source_plan` (`signal_traversal.py:619`) short-circuits
  `if bit_filter is None: return "exact", [src]` even when the edge carries an
  accepted IR; the IR constant-fold `_with_constants`/`_drop_constant_output_bits`
  runs only when an explicit bit index exists. The same short-circuit affects
  loads (`_find_loads`/`_trace_loads_recursive` when `bit_index is None`).
- Expected truth: a scalar 1-bit node is bit 0; an IR-carrying DRIVER into it must
  be projected at bit 0 (so `…&1'b0` is `1'b0`), while a plain copy keeps the
  scalar id (no new `[0]` suffix drift).

### 1.8 B02-snapshot — snapshot top parameters from source metadata

- Fresh snapshot `p224top` (`top_param.sv`: `module top #(W=8,D=4)`): JSON keys
  contain `top_modules` but no parameter metadata.
- `params top --from-snapshot p224top` → `ok=false`, error “parameter lookup
  requires live sources (snapshot has no symbol bodies)”; live `params top` works
  (`W=8,D=4`).
- Session `GraphSession(from_snapshot="p224top").scope("top")` → `ok` scope object
  with `parameters: []` (silent empty; not flagged unknown); live scope returns
  the two rows.
- Root cause: `SnapshotManager.save` (`snapshot_manager.py:213`) persists graph,
  MIG, `top_modules` only; `load_snapshot` (`unified_tracer.py:840-885`) has no
  parameter state; `session_ops.params_for_instance` (`:335`) requires an emitted
  instance wrapper or `compiler.get_root().topInstances` (absent in hydrated
  tracer); `params.py:59` rejects all hydrated tracers; `_scope_parameters`
  (`:361`) returns `params_for_instance(...) or []`, turning absence into empty.
  Note `scope.py::_params_for` is a dead duplicate resolver (not called by
  `scope_cmd`) and must not become a second authority.
- B18 precedent: additive top-level metadata, missing = legacy/unknown, no
  envelope version bump; `SNAPSHOT_SURFACE.md` must be updated with the new field
  and command matrix row.

---

## 2. Shared-authority design

### 2.1 Authority A — bit projection / constant-fold (core query)

New neutral helper module (core query, no CLI import), e.g.
`src/sv_query/trace/core/query/constant_fold.py`, plus owned use in
`trace/core/bit_mapping.py` and `trace/core/query/expr_bit_mapping.py`:

- **Constant truth of a condition** (4-state safe):
  `constant_condition_truth(value_or_expr_or_text) -> True | False | None`
  - accepts only provably `0`/`1` (literal token via existing `parse_const_token`,
    negation `!`, normalized `1'b0`/`1'b1`/`0`/`1`); `x/z`, signals, unknown
    parse → `None` (no fold).
  - condition text source is graph metadata already derived from elaboration
    (`edge.condition`, `condition_chain` first condition); this is constant folding
    of an existing literal condition, not RTL semantic inference (rule 11).
  - CLI `condition_analysis.py` imports/reuses the same constant predicate for
    `_is_true/_is_false`/mutex so bus/bit/CLI agree (no second parser).
- **Bit outcome distinction**: extend bit mapping result from `list | None` to an
  outcome that distinguishes:
  - `sources: list[SourceBit]` (data dependencies),
  - `constants: list[str]` (folded constant ids such as `1'b0`),
  - `unknown: kind | None` (`None` never fabricated),
  - `fill` handled as constant `1'b0` for `ShiftLeft`/`ShiftLeftArithmetic`
    out-of-range low bits, `ShiftRight`/unsigned `ShiftRightArithmetic`
    out-of-range high bits, signed `ShiftRightArithmetic` sign-bit fill
    (existing `_shift_sign_fill`/`_res_cast` sign rules preserved).
  Keep legacy callers’ contract (`None` = unsupported; empty = no dependency)
  behind a small adapter; constants are never represented as empty.
- **Ternary folding** (`_res_ternary`, `_in_ternary`):
  - evaluate `expr.children[0]` with the authority; `True` → left only, `False` →
    right only, `None` → both arms (existing conservative behavior).
  - `And`/`Or` literal folding (`constant_bits`, `_with_constants`,
    `_drop_constant_output_bits`) remains the single literal-fold path; extend to
    scalar bit 0 via Authority A (no per-call-site `&1'b0` branch).
- **Scalar-bit target projection**:
  - one helper `target_bit_for_projection(graph, node_id)`:
    explicit metadata bit index (`semantic_bit_index`) → that index;
    `classify_node(...).precision == "bit"` with no parent bit metadata (scalar
    whole node) → `0`; otherwise `None` (whole bus).
  - plain-copy edges keep the existing scalar/whole-node id; only accepted
    IR-carrying edges are projected at bit 0. Source id canonicalization: when the
    source node is a 1-bit whole node (`classify_node` precision `bit`, no parent,
    no bit child metadata), the mapped id is the node id itself (not `a0[0]`), so
    `a0 & b0` keeps `[a0,b0]` and no unrelated goldens move.
- **Query-local constant node** for B06: a resolver
  `constant_node(graph, token) -> TraceNode` returns the existing graph CONST node
  when present, otherwise a query-local `TraceNode(id=token, kind=CONST,
  width=(0,0))` (never mutates `graph`). All traversal/stats/condition consumers
  go through it. If a graph with a literal node exists, behavior is unchanged.

### 2.2 Authority B — canonical per-bit driver facts

Extend/replace the split logic in `trace/core/query/bit_drivers.py` with one
resolver, e.g. `bit_driver_facts(graph, node_id, bit) -> list[BitDriverFact]`
where each fact contains:

- `driver_id` (canonical resolved node id; scalar whole-node stays scalar),
- `node` (TraceNode from Authority A constant resolver or graph),
- `edge` (the producing DRIVER edge: direct typed edge wins; else parent-bus /
  overlapping-slice / concat candidate edge),
- `condition`, `condition_chain`, `assignment_identity`, `branch_identity`,
  `distance` (nearest hop),
- `origin` (`bit|parent|slice|constant`).

Consumers: `_find_drivers`/`_trace_direct_driver_edge` (traversal), per-bit
condition attachment, `driver_stats_outcome`/`_driver_is_conditional` (stats
conditional), `driver_conflict_facts`/`driver_conflict_analysis` (conflict),
`finalize_fanin_result` and `_dedup_child_drivers` (granularity canonicalization).
No CLI-local edge lookup or second condition inference. Ordering is deterministic:
candidates in `bit_driver_candidates` order, then nearest-hop/dedup as today.
Existing `_driver_sets` structural counts still feed Q04 as the upper bound; only
the canonical exact driver set changes.

### 2.3 Authority C — snapshot instance-parameter metadata

Additive top-level snapshot key `instance_parameters` (mirrors `top_modules`,
P223 B18):

```json
"instance_parameters": {
  "<instance path>": {
    "module_type": "<str|null>",
    "parameters": [
      {"name": "...", "value": "...", "is_overridden": false,
       "is_local_param": false}
    ]
  }
}
```

- Capture (single helper in `session_ops`, e.g. `collect_instance_parameters(tracer)`)
  from **live** elaboration only: all `tracer.list_top_modules()` plus all
  `tracer.get_instances()` paths (sorted), each via the existing single resolver
  `params_for_instance`; include instances with `[]` parameters so a miss is
  “not captured/unknown”, not an empty signal. Save path passes it through
  `SnapshotManager.save(..., instance_parameters=...)`; `snapshot save` (single
  CLI save site `cli/core/state/snapshot.py:185`) captures before save.
- Validate on load: absent/null → legacy unknown (`_snapshot_instance_parameters =
  None`, `parameters_authoritative() -> False`); present must be a mapping of
  string path → object with `parameters` list of param rows (string/bool/null
  fields, unknown extra keys ignored? keep strict schema: reject malformed with
  explicit `ValueError("invalid snapshot: …")`). No `SNAPSHOT_VERSION` bump
  (2.0 additive, B18 precedent).
- Hydrate in `UnifiedTracer.load_snapshot`; expose
  `parameters_authoritative()` (live True; fresh snapshot True when key present;
  legacy snapshot False). `params_for_instance(tracer, path)` gains a snapshot
  branch that returns persisted rows only when authoritative; when legacy/absent
  returns a tri-state miss (no fabricated list). `_scope_parameters` uses the same
  resolver. CLI `params` keeps explicit failure for non-authoritative snapshot
  (reworded to mention missing metadata/re-save + live sources), never fabricated
  rows; fresh snapshot succeeds. Session/CLI `scope` includes additive
  `parameters_authoritative: bool` in its result so legacy empty `parameters: []`
  is not read as “no parameters”; update registry/result schema/docs.
- Delete/delegate the dead `scope.py::_params_for` duplicate to the shared
  resolver so B02 has one authority.

---

## 3. Per-ID fix design (minimal root-cause)

### 3.1 B01 — dynamic-index child classification + read-only taint

- In `query_provenance.py`:
  - `_classify_array_chain` must not claim dynamic-index marker nodes: skip when
    `node_marker_kind(node) == "dynamic_index"` (marker derived by the shared
    predicate). No change to static array-chain validation.
  - `classify_node` order: pre-typed/typed checks unchanged; if marker is present
    and chain candidate mismatch exists, return `NodeLayout("unknown", None,
    marker)` — for dynamic_index marker this means `precision="unknown",
    unknown=None, marker_kind="dynamic_index"` so consumers that already allow
    marker-kind traversal (`_load_unknown_blocks` `dynamic_index` exception,
    `MARKER_DRIVER_KINDS` unaffected) continue to record **explicit
    `dynamic_index`** via `node_marker_kind`/`make_unknown("dynamic_index")`
    rather than blocking as `unknown_layout`.
  - Converge `trace_common.is_dynamic_index` onto the core predicate (single
    implementation; keep current accepted pattern semantics; do not change
    numeric-base-literal acceptance in this item — residual §9).
- Traversal: `_load_unknown_blocks` already distinguishes `dynamic_index`; after
  classification, `loads req_i` probes dynamic children (`_dynamic_element_children`)
  and reports `query_unknown.kind=dynamic_index`, count 0 (no fabricated consumer
  node). Static siblings (`mem[1]`) remain exact; marking pass unmodified (Q05).
- Explicit non-claim: condition-consumer modelling (`case (req_i[ptr])` condition
  on `ptr->grant_idx_o`) is not added; consumer fact stays data-edge only with
  explicit unknown. Do not fabricate a load node from condition text.
- Expected: `loads arb_inst.req_i --depth 1` / no-depth → `precision=unknown`,
  `query_unknown.kind=dynamic_index`, never `count=0/precision=bus/no unknown`;
  dynamic children classify marker `dynamic_index`; consistency at that node
  reports `dynamic_index` (not `unknown_layout`).

### 3.2 B03 — bit-level ternary condition/conflict

- Consume Authority B in traversal to return attaching edges, and in
  `trace_common.attach_edge_conditions`:
  - for a queried bit/constant-projected target, each item’s `path_infos` is built
    from its producing fact edge(s) (condition/chain; direct typed edge if
    present, else candidate parent edge), not only direct graph edges between item
    and root. Preserve path enumeration for whole-bus targets;
  - set `condition`, `conditions`, `condition_path`, `condition_status`,
    `condition_simplified`/analysis via the existing `_apply_paths`/
    `condition_analysis` authority so bus and bit fields match.
- Stats: `_driver_is_conditional` / `driver_stats_outcome` consume fact edge
  conditions (not direct-edge-only); `conditional_drivers` stays true for
  conditional ternary bit drivers. Conflict uses `driver_conflict_facts` item
  conditions from the same facts; `en`/`!(en)` → `proven_exclusive_2state`,
  `four_state_safe=false` (unchanged confidence model). No change to bus rows,
  Q03 exactness, or P222 A02 mutex rules.
- Expected: bit `y[0]` conditions `['en','!(en)']`, items
  `condition_status=conditional`, conflict `proven_exclusive_2state`,
  `conditional_drivers=true`; depth=1/snapshot parity.

### 3.3 B04 — concat granularity canonicalization

- Implement one granularity resolver (Authority B + `concat_layout`/existing
  `concat_group`/`concat_materialized` edge metadata):
  - Group drivers by concat assignment identity/group. Given a whole-bus target,
    if a concat group has coarse segment source drivers (slice/bus nodes from
    candidate edges covering the materialized bits) that cover the same group’s
    materialized bit children, **drop only those covered bit children** and keep
    the coarse segment sources as canonical. If any materialized bit lacks a
    covering coarse source (e.g. literal segment, unsupported segment), keep that
    bit/constant fact — never drop without a canonical replacement.
  - Coverage check uses existing `concat_group`, `concat_materialized`,
    `assignment_identity`, and declared slice bit coverage; no id-string slicing
    heuristics.
  - Apply in `_dedup_child_drivers`/`finalize_fanin_result` and in
    `driver_stats_outcome` (count from canonical driver set, then Q04
    `_reconcile_exact_count` unchanged: self excluded, literals-only multiplicity,
    `min(structural srcs, distinct exact)` ordinary path, `exact_expands` only
    for multi-bit bit-select parent-bus expansion). Bit-target queries unchanged.
- Expected: `drivers top.y_concat` → `[top.a[3:0], top.b[7:4]]` (2),
  `count=2`, `driver_count=2`, `multi_driver=true` (different assignments? same
  concat assignment but two source segments; multi_driver reflects 2 distinct
  non-self exact drivers — verify with wide target rule; pin both count and
  multi flag per implementation contract), bit `y_concat[0]` → `[top.b[4]]`.
  Keep `driver_count == len(distinct canonical drivers)` for concat rows.

### 3.4 B05 — constant-false ternary

- Authority A evaluates ternary condition:
  - `bit_mapping._res_ternary`/`_in_ternary`: constant false → only right child,
    constant true → only left child, unknown → both.
  - Graph-edge path (bus target, loads, condition facts, stats): apply the same
    constant predicate to `edge.condition`/`condition_chain` for conditional
    DRIVER edges produced by ternary selection:
    - provably false condition → edge is not a driver/load fact;
    - provably true condition → edge is unconditionally contributing; keep raw
      condition text but set analysis `tautology=true`, condition status
      unconditional for selection/conflict (no rewrite of raw `condition_path`
      text; derived fields per condition-analysis contract).
  - Shared by traversal, loads, condition attachment, conflict; no per-surface
    literal check, no graph mutation.
- Four-state: only `1'b0`/`1'b1` (and integer 0/1) fold; `x`/`z` stay both arms
  conservative (do not alter existing `1'bx` mutex behavior).
- Expected: `1'b0?a:b` → drivers `[b]` (bus) / `[b[0]]` (bit), conflict none,
  `loads a` empty, `loads b` includes target; `1'b1?a:b` → only `a`.

### 3.5 B06 — shift fill constants

- Authority A shift mapping returns constant fill `1'b0` (signed arithmetic right
  sign bit as existing sign rule) instead of empty list for out-of-range fill
  positions; empty list remains only for genuine no-dependency.
- Traversal/stats/condition/constant consumers resolve `1'b0` through
  `constant_node(graph, "1'b0")` (graph node if present, else query-local CONST
  node; no graph mutation).
- Binary `&0`/`|1` continuous paths keep existing `_with_constants` result (graph
  CONST node already present); scalar bit 0 uses same authority (B21).
- Dynamic shift (non-literal amount) stays explicit
  `unsupported_expression_mapping` unknown (no change).
- Expected: `yshl[0]`, `yshl[1]`, `yshr[7]` → drivers `[1'b0]`, `precision=bit`,
  `driver_count=1`, conflict `none`, no `query_unknown`; `yshl[2]`→`a[0]`,
  `yshr[0]`→`a[2]` unchanged; `a >>> 2` signed/unsigned fill per sign rule
  (existing `_shift_sign_fill` tests preserved).

### 3.6 B08 — iterative deep traversal

- Replace recursive `_trace_drivers_recursive`/`_trace_direct_driver_edge`/
  `_append_source` recursion with an explicit work stack in the shared traversal
  mixin (one iterative engine, preserving exact semantics):
  - stack frames carry the same inputs (`signal_id`, `current_depth`,
    `bit_filter`, `scope_prefix`, continuation mode) and execute the same rule
    handlers in the same order (pre-order append source then descend; `seen_ids`
    check at pop/push equivalent to current `seen_ids` add; depth-boundary
    unknown probe P222 A06b preserved at `max_depth` gate; `scope_prefix`,
    cross-module port jumps, wrapper passthrough, self-loop/control rules, and
    unknown markers unchanged).
  - convert the symmetric loads recursion (`_trace_loads_recursive` and
    `_collect_all_loads` helper calls) to the same iterative pattern so fanout
    does not have the same defect (same class, one authority).
  - no new depth cap; no recursion-limit raise; if a future budget is added it
    must surface explicit unknown/error (never `ok=true` + empty).
- CLI metadata `_find_paths` remains bounded DFS at depth ≤20 (safe recursion);
  `attach_edge_conditions`/`attach_distances`/`detect_cycles` already iterative/
  BFS. `driver_stats` structural loops are iterative.
- Expected: 500/1000-stage `trace fanin` succeeds exact (`ok=true`, drivers
  include chain + `a`, `query_unknown` absent, no `E_INTERNAL`), two identical
  runs deterministic; condition path enumeration may report visible
  `condition_truncated` (budget 20) — not silent, not an error; P223 51-edge/
  paths/dataflow gates unchanged.

### 3.7 B21 — scalar-bit projection exactness

- Authority A `target_bit_for_projection`: scalar whole node (`precision=bit`,
  no parent bit metadata) projects IR bit 0 instead of `bit_filter=None` direct
  shortcut. In `_direct_source_plan` and loads path: if target is bit-precision
  scalar and edge carries accepted IR (non-plain copy), map at bit 0 through the
  authority; plain copies (`SignalRef`/`Slice` IR or no IR) keep the scalar id.
- Source canonicalization: 1-bit whole source nodes map to their scalar node id
  (not `node[0]`); explicit bit children with parents keep `[bit]` ids. Scalar
  target `&1'b0` returns constant `1'b0` via Authority A/B; `a0&b0` keeps
  `[a0,b0]`; loads of `a0` drop `y2` because IR input/output mapping at bit 0 has
  constant-forced output (shared `_drop_constant_output_bits`).
- Bus behavior unchanged (`a & 8'h00` bit → `1'b0`; scalar/bus copy ids stable);
  Q03 bitwise exactness/regressions preserved; P222 A07 parameterised LHS unknown
  unchanged.

### 3.8 B02-snapshot — snapshot top params from source metadata

- Authority C above. Implementation touchpoints:
  - `SnapshotManager.save` optional `instance_parameters`;
    `cli/core/state/snapshot.py` capture via `collect_instance_parameters`.
  - `UnifiedTracer.load_snapshot` hydrate + `parameters_authoritative()`;
    `session_ops.params_for_instance` / `_scope_parameters` snapshot branch;
    `params.py` error only when non-authoritative; `scope` result add
    `parameters_authoritative`; remove/delegate dead `scope.py::_params_for`.
  - `docs/dev/SNAPSHOT_SURFACE.md` matrix + `cli/_registry.py` scope result
    schema (`parameters_authoritative` boolean, nullable persisted metadata
    semantics); regenerate capabilities/result schema if generated checks require.
- Expected: fresh save includes `instance_parameters`; live vs snapshot `params
  top`, `params top.u`, session `scope top.parameters` equal; legacy snapshot:
  `params` explicit limitation error (no fabricated rows), session `scope`
  `parameters=[]` + `parameters_authoritative=false` (not silent empty); malformed
  `instance_parameters` explicit invalid-snapshot error; `top_modules` B18
  unchanged; no snapshot version bump.

---

## 4. Red-first test matrices

All under `sim/tests/`; **no skips/xfail/allowlist**. Every row must fail on
`fe75ecb0` before the fix and pass after; deferred-invariant tests are re-pinned,
not deleted.

| File | ID | Base (red) | New (green) |
|---|---|---|---|
| `unit/test_p224_dynamic_index.py` | B01 | `loads req_i --depth 1` kind `unknown_layout`; child `classify_node` unknown_layout | kind `dynamic_index`, precision unknown, never false exact; child marker `dynamic_index`; `verify consistency` node unknown `dynamic_index`; Q05 `dyn_sibling` static `z`/`z[0]` exact bus/bit, dynamic `y` unknown; dynamic-write taint pin unchanged |
| `unit/test_p224_bit_ternary.py` | B03 | bit `y[0]` conditions `[]`, conflict `possible` | conditions `['en','!(en)']`, conflict `proven_exclusive_2state`, `conditional_drivers=true`, item statuses conditional; bus row unchanged; depth=1/snapshot parity |
| `unit/test_p224_concat_granularity.py` | B04 | `y_concat` count 10 incl. slice+bits; Q04 test 10 | drivers `[a[3:0], b[7:4]]`, count/driver_count 2, `driver_count == len(distinct)`; bit query `[b[4]]`; literal-segment concat keeps exact bits/constants; Q04 deep/bitwise/self-loop unchanged |
| `unit/test_p224_const_ternary.py` | B05 | `1'b0?a:b` keeps `a,b`; loads a includes target; `1'b1?a:b` keeps both | constant-false → only `b` (bus+bit), loads a empty; constant-true → only `a`; `1'bx` not folded (conservative both arms); conditions analysis tautology/raw preserved |
| `unit/test_p224_shift_fill.py` | B06 | `yshl[0]`/`yshr[7]` empty, no unknown | `[1'b0]`, count 1, conflict none, no unknown, for left/logical-right/unsigned-arith; signed arith keeps sign-bit fill; dynamic shift remains explicit unknown |
| `unit/test_p224_scalar_bit_exact.py` | B21 | `y0=(a0&b0)&1'b0` → `[a0,b0]`; `y2=a0&1'b0` → `[a0]`; loads a0 includes y2 | both → `[1'b0]`, count1; `y1=a0&b0` → `[a0,b0]` (no `[0]` drift); loads a0 excludes y2; bus `y[0]`/`y` rows unchanged |
| `regression/test_p224_longchain_iterative.py` | B08 | 500-stage CLI `E_INTERNAL` RecursionError | 500/1000-stage fanin `ok=true` exact nodes, no unknown/error, deterministic twice; 500-stage fanout/loads parity; condition truncation visible not silent; explicit budget row still explicit failure |
| `unit/test_p224_snapshot_params.py` | B02-s | fresh snapshot params error; session scope [] | fresh save has `instance_parameters`; live==snapshot `params top`/`top.u`/session scope; legacy missing key → explicit limitation / `parameters_authoritative=false`; malformed metadata explicit invalid snapshot; top_modules B18 unchanged |

Deliberate re-pins (see §7.2):

- `sim/tests/unit/test_p223_deferred_invariants.py`: B01 kind `unknown_layout` →
  `dynamic_index`; B03 conservative row → fixed conditions/conflict; B05 both arms
  → only surviving arm; B06 empty → `1'b0`; B21 conservative row → `1'b0`. Keep
  positive “never false exact/proven exclusive fabricated” assertions.
- `sim/tests/unit/test_p223_driver_count_q04.py:49` concat 10 → 2 (comment
  updated); all other Q04 rows byte-identical (deep 3, bitwise 2, direct 1, self
  loop count1/list2, unknown 0, chain 1, ternary identity 2).
- `sim/tests/regression/test_p223_longchain_visibility.py:test_500_stage_fanin_fails_loudly_not_ok_empty`
  → success exact at 500; add separate explicit-failure budget row; 51-edge/paths
  rows unchanged.
- `sim/tests/unit/test_p223_top_params.py:test_snapshot_mode_reports_live_source_limitation`
  → fresh snapshot succeeds equals live; legacy snapshot (key removed) keeps
  explicit limitation, no fabricated rows.
- `sim/tests/unit/test_p223_snapshot_top_metadata.py` additive metadata; no
  top_modules change expected.

Parity/durability gates: CLI vs `GraphSession` for drivers/loads/verify on the
new fixtures; snapshot round-trip parity for B01/B03/B04/B05/B06/B21 (query
authority runs on hydrated graph; authority A/B use graph metadata only); P222
A01/A03/A06/A08, P218 Q03/Q04/Q05/Q06/Q07, P223 B10/B12/B14/B19 regressions
must stay green with no re-pin. Golden trace snapshots (`trace_filters`,
`trace_batch`, `trace_snapshot`) expected byte-identical; if any changes, stop and
enumerate the rationale (no blind refresh).

---

## 5. Task card, phases, readiness

**Item:** P224 post-P223 deferred semantic residuals. Pre-req P223 satisfied
(PLAN r229, current item). Independent review mandatory (semantic/query/snapshot
changes). Design-only worker: this card only; no source/test/tool/PLAN edits, no
commit.

### Phase 1 — shared projection authority + B03/B04/B05/B06/B21
Authority A + Authority B, per-ID fixes, red-first tests, re-pins (deferred
invariants + Q04 concat). Graph content neutral; fingerprint neutral; targeted
semantics + affected regressions + static gates. Land as one coherent batch so
`bit_mapping`/traversal/stats/conflict do not pass through half-migrated state.

### Phase 2 — B01 dynamic-index classification/taint
Marker precedence, shared predicate, traversal explicit dynamic unknown, Q05
regression, deferred-invariant re-pin, consistency regression. Could land
separately (query-only, graph neutral).

### Phase 3 — B08 iterative traversal
Iterative driver/loads engine, 500/1000-chain red-first regression, longchain
re-pin, determinism/perf check (500 stages linear). Query-only, graph neutral.

### Phase 4 — B02-snapshot metadata
Authority C, additive snapshot field + hydration + params/scope surfacing,
schema/registry/docs updates, snapshot fresh/legacy/malformed tests, P223
limitation re-pin.

### Phase 5 — docs/closure
Docs/contract/schema pack (§6), capabilities/registry regen, freeze tree, full
`bash tools/run_gates.sh`, independent read-only closure review, fix P0/P1 and
re-review (max two rounds), then implementation-side C-claim/PLAN/INDEX/
CURRENT_TODO closure.

**Readiness:** design ready for independent review; probes complete; no code
readiness claimed (implementation not started).

**Size / split policy (pre-committed, no PLAN edit here):** four phases are
independently landable batches. If review budget contends (a Phase-1 P0/P1 on
first WIP review, or a repeated P1), split so P224 = Phase 1+2+3 semantic
precision and move Phase 4 to a new **P224.snapshot** leaf (or keep Phase 1
only + move rest) with the same card scope; B02-snapshot is the only additive
snapshot/schema change and is the natural split seam. Do not ship half of
Authority A/B; do not drop any of the eight IDs.

---

## 6. Docs / contract / schema changes (implementation side)

| Artifact | Change |
|---|---|
| `docs/dev/SEMANTIC_CONTRACTS.md` | §4.5 Q04 concat note updated (B04 canonical granularity; count from canonical distinct exact drivers; self-exclusion/min rule unchanged); add clauses: dynamic-index classification/read-only taint (B01), bit-ternary conditions/conflict (B03), constant ternary selection (B05), shift fill constant (B06), scalar-bit projection (B21), iterative fanin (B08), snapshot instance parameters additive/tri-state (B02-s). |
| `docs/KNOWN_LIMITATIONS.md` | §3.31 move B01/B03–B06/B08/B21 + B02-s from deferred to fixed; retain explicit boundary: dynamic-index condition-consumer modelling not inferred (explicit unknown), legacy snapshots lack parameter metadata, `is_dynamic_index` numeric-base-literal rule-15 item still open/out-of-scope; B07 no-action unchanged. |
| `docs/dev/SNAPSHOT_SURFACE.md` | §1 add `instance_parameters` additive field + legacy=unknown/malformed=invalid rule; §2 `params` row fresh snapshot supported, legacy explicit limitation; `scope.parameters_authoritative` note; `snapshot save` stores it. |
| `docs/USER_GUIDE.md` / EN | `params <top>` snapshot mode: fresh snapshot includes persisted parameter metadata; legacy snapshot explicit limitation; top params live already fixed. |
| `docs/agent/CAPABILITIES_GENERATED.md`, `docs/agent/*` | Regenerate capabilities (params from-snapshot description, scope schema field). |
| `src/sv_query/cli/_registry.py` | `scope_result` add `parameters_authoritative` boolean; params desc/snapshot note; if any error hint text changes regenerate descriptors/skill mirrors. |
| `docs/dev/CLAIMS.md` | Implementation side: new P224 claim (facts, canonical counts, versions, re-pins, residual list) at closure; amend Q04/C-265 wording for B04 count and B02 snapshot support. |
| `docs/INDEX.md`, `PLAN.md`, `CURRENT_TODO.md` | Implementation owner only; design worker does not edit. Add P224 item row/card link and closure evidence. |
| `TESTING.md` | Add P224 matrices/gates to canonical notes (implementation side). |

---

## 7. Version / fingerprint / re-pin stance

### 7.1 Version stance
- **No graph payload change** is expected for B01/B03/B04/B05/B06/B08/B21:
  all fixes are query/projection-time using existing graph metadata
  (`condition`/`condition_chain`, `concat_materialized`/`concat_group`,
  expression IR, `parent`/bit metadata, marking). Therefore expected:
  - `GRAPH_SEMANTICS_VERSION` stays **90**; `CACHE_VERSION` stays **5.29**;
    `IR_VERSION` stays **3**; `SNAPSHOT_VERSION` stays **2.0**; graph fingerprint
    `8343bebc3304` neutral (`tools/check_graph_fingerprint.py --check`).
  - `query_sha` expected neutral (golden_mini queries are `calc_chain` depth 1;
    no scalar `&1'b0`, ternary, shift-fill, concat, or dynamic-read shape). If
    `query_sha` changes, stop and triage; only a deliberate, enumerated result
    difference may be re-pinned with rationale.
  - Contingency: if implementation cannot avoid a graph-content change (e.g.
    materializing fill CONST nodes or pruning builder edges), treat as a
    graph-semantic correction: bump `GRAPH_SEMANTICS_VERSION` 90→91 + cache key +
    recapture baseline/fingerprint and enumerate the diff; prefer query-time so no
    bump occurs.
- **B02-snapshot additive metadata**: snapshot envelope stays **2.0**; missing key
  = legacy/unknown, fresh save writes `instance_parameters`; graph payload
  unchanged. Update snapshot surface tests; no `top_modules` golden change
  expected (trace result goldens are query outputs, unaffected unless
  `parameters_authoritative` is added to scope results — scope goldens/schema
  updated explicitly).

### 7.2 Deliberate re-pins (full list; no silent losses)
1. `sim/tests/unit/test_p223_deferred_invariants.py` B01/B03/B05/B06/B21 rows →
   fixed assertions (§4).
2. `sim/tests/unit/test_p223_driver_count_q04.py` concat row 10 → 2; every other
   Q04 pin unchanged (deep `y=s[3]` 3/multi true; bitwise 2; direct 1; self-loop
   count 1/len(drivers) 2; unknown 0; chain 1; ternary identity 2; profile/
   evidence/goldens byte-identical unless enumerated).
3. `sim/tests/regression/test_p223_longchain_visibility.py` 500-stage failure →
   exact success + separate explicit-budget failure row.
4. `sim/tests/unit/test_p223_top_params.py` snapshot limitation row → fresh
   snapshot success + legacy snapshot explicit limitation.
5. Any exact snapshot payload test that enumerates sorted top-level keys (add
   `instance_parameters`); do not re-pin any unrelated snapshot field.
6. No re-pin for P218 Q03/Q04/Q05/Q06/Q07, P222 A01–A08, P223 B10–B19/B22/B23,
   or trace goldens expected.

---

## 8. Required gates, closure criteria, review

- Red-first: all new P224 tests prove failing on `fe75ecb0` (record base-red
  evidence), green after fixes; no skips/xfail/allowlist; deferred invariants
  converted to positive fixed assertions.
- Targeted gates per phase: affected unit/regression subsets, CLI/session parity,
  snapshot round-trip parity, semantic-regex scanner (`check_semantic_regex.py`;
  no new regex/allowlist; Authority A uses `parse_const_token`, not string
  heuristics), CRAP/line budget, mypy/ruff/lint, docs checks, fingerprint,
  descriptor/result-schema generation checks, `check_envelope_contract`.
- Final closure: freeze tree → run full `bash tools/run_gates.sh` (`-p no:
  randomly`), record log sha; independent read-only closure review against frozen
  SHA (semantic/query/snapshot/session changes → mandatory per AGENTS rule 14);
  fix P0/P1 and re-review; P0=0/P1=0 with any P2 owned; implementation-side claim
  + docs/PLAN/INDEX/CURRENT_TODO closure; record evidence (probes, base-red,
  final-green, fingerprint, re-pins, residual list).
- Closure criteria: all 8 IDs dispositioned and fixed with red-first tests;
  no false exact/uncertainty regression; Q04/Q05/Q03/P222/P223 invariants green;
  graph neutral or bump explicitly enumerated; B02 fresh snapshot works and
  legacy explicit; docs/contract/schema/capabilities consistent; full canonical
  + static green; independent review P0=0/P1=0.

---

## 9. Risks / residuals / out of scope

| Risk / residual | Mitigation / owner |
|---|---|
| Authority A/B refactor ripples into Q03/Q04/bitwise/ternary/shift pins or profile/evidence/goldens. | Land Authority A+B as one batch; enumerate every changed pin before re-pin; global `driver_count`/driver list diff assertion; stop on unintended diff. |
| B04 canonical granularity changes `multi_driver`/conflict on concat whole-bus queries. | Pin count, distinct driver ids, multi flag, conflict in matrix; bit-level concat rows unchanged; literal/partial-segment concat keeps bits/constants. |
| B05 constant fold could alter `1'bx`/4-state conservative rows. | Only `0`/`1` literals fold; explicit x/z test; existing condition-analysis raw-text preservation; no new allowlist. |
| B06 synthesized query-local CONST node absent from graph breaks distance/claim/stats consumers. | Resolve through existing graph CONST when present; test stats/conflict/verify/route JSON; no graph mutation; if materializing nodes chosen instead, bump/quarantine explicitly. |
| B01 classification relabel does not model condition consumers. | Explicit unknown `dynamic_index`; never fabricate loads; document boundary in KNOWN_LIMITATIONS/SEMANTIC_CONTRACTS; Q05 read-only taint boundary regression. |
| B08 iterative rewrite changes traversal order/short-circuit/unknown order. | Preserve stack order and rule ordering; determinism test; compare 100/200/400-stage results before/after byte-identical; depth-boundary unknown probe test retained. |
| B02 additive snapshot field could become half-state or break old readers. | Tri-state (`instance_parameters` absent=legacy unknown; malformed invalid); snapshot surface matrix + tests; no version bump; fresh/legacy parity; scope flag prevents silent empty. |
| `is_dynamic_index` numeric base literal heuristic (`32'd55:12`). | P223 §11 registered rule-15/16 audit item; **out of scope** here; B01 only converges duplicate predicate semantics unchanged; track separately (do not silently fix/re-pin). |
| B07 default-depth sizing. | P223 no-action; out of scope. |
| P216 external-blocked. | Unchanged; out of scope. |

---

## 10. Design-review readiness

- [x] All 8 deferred IDs verified read-only at `fe75ecb0` with concrete probes and
      file/line root causes (§1, §12).
- [x] FIX/NO-ACTION decision per ID with expected semantic truth (all FIX; no
      undocumented limitation accepted; explicit non-claims recorded for B01
      condition consumers and legacy snapshot params).
- [x] Shared authorities named (projection/constant fold, bit-driver facts,
      snapshot metadata); no per-shape/local patches; rule-16 convergence.
- [x] Q04/Q05/Q03/P222/P223 invariants explicitly preserved; deliberate re-pin
      list complete.
- [x] Version/fingerprint stance (graph neutral; snapshot additive 2.0) and
      fallback bump rules.
- [x] Red-first matrices, phases, split policy, closure criteria, gates,
      independent review, docs/contract/schema changes, risks/residuals listed.
- [x] Design-only boundary honoured: no source/tests/tools/PLAN/CURRENT_TODO/
      CLAIMS/INDEX edits; no commit; no closure claimed.

---

## 11. Open questions / blockers

None blocking. Two recorded design choices for reviewer confirmation:
1. **B04 `multi_driver` on two concat segments**: canonical driver set has 2
   distinct sources from one concat assignment; expected `multi_driver=true`
   (distinct exact non-self drivers ≥2) with conflict `possible` — if the Q04
   multi rule is assignment-based instead, pin whatever the authority derives and
   document; do not special-case concat.
2. **B02 scope field name**: additive `parameters_authoritative` (boolean) on
   scope result vs reusing only session-level limitation text. Recommend the
   field (mirrors B18 `top_modules_authoritative` tri-state intent) with schema/
   docs update; if reviewer prefers no scope schema change, legacy snapshot must
   still be explicit and non-fabricated (e.g. documented `parameters:[]` +
   authoritative flag remains the minimal truthful option).

---

## 12. Read-only probe appendix (`fe75ecb0`, `/tmp/p224probe/`)

Fixtures: `b01.sv`, `minimal_arbiter/filelist.f`, `b03.sv`, `b04.sv`, `b05.sv`,
`ternary_true.sv`, `ternary_x.sv`, `b06.sv`, `scalar_and.sv`, `b21.sv`,
`and0.sv`, `bus_and0.sv`, `b08.sv` (520-stage chain), `top_param.sv`,
`child_param.sv`.

Commands/observations (all read-only; no repo edits):

```text
loads req_i --filelist sim/tests/fixtures/minimal_arbiter/filelist.f --depth 1
  → precision=unknown count=0 query_unknown.kind=unknown_layout
child nodes req_i[ptr]/[ptr+1]/[ptr+2]:
  marker=dynamic_index, classify_node=unknown_layout (probe script inspect_b01.py)

drivers top.y -f b03.sv        → [top.a, top.b], conditions [en, !(en)], conflict proven_exclusive_2state
drivers top.y[0] -f b03.sv     → [top.a[0], top.b[0]], conditions [], conflict possible,
                                 item condition_status unknown

drivers top.y_concat -f b04.sv → count/driver_count=10,
                                 [a[0],a[1],a[2],a[3:0],a[3],b[4],b[5],b[6],b[7:4],b[7]]
drivers top.y_concat[0]        → [top.b[4]], count 1

drivers top.y_c0 -f b05.sv     → [top.a, top.b], conditions ["1'b0","!(1'b0)"], conflict possible
drivers top.y_c0[0]            → [top.a[0], top.b[0]], conditions []
loads top.a -f b05.sv          → ['top.y_c0']
drivers top.y -f ternary_true.sv → both arms kept (same condition shape)

drivers top.yshl[0] -f b06.sv  → [], precision bit, query_unknown null
drivers top.yshr[7] -f b06.sv  → [], precision bit, query_unknown null
drivers top.y[0] -f and0.sv    → ["1'b0"], count 1 (existing binary constant path)

drivers top.y0 -f b21.sv       → [top.a0, top.b0], count 2, conflict possible
drivers top.y1 -f scalar_and.sv → [top.a0, top.b0]
drivers top.y2 -f scalar_and.sv → [top.a0] (false dependency)
loads top.a0 -f scalar_and.sv  → ['top.y1', 'top.y2']

trace fanin top.s520 -f b08.sv → ok=false error_code=E_INTERNAL (RecursionError)
tracer probe: 400 stages ok (0.03s); 480 ok; 500/520 RecursionError

snapshot save top_param.sv -t p224top → keys include top_modules, no params metadata
params top --from-snapshot p224top   → ok=false "parameter lookup requires live sources"
params top -f top_param.sv           → ok=true W=8, D=4
GraphSession(from_snapshot=p224top).scope("top").parameters → []
```

All probes were read-only against the working tree; only this card was written
under `docs/dev/`.
