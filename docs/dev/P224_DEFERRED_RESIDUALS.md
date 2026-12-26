# P224 — post-P223 deferred semantic residuals (design card r2)

Status: **CLOSED (2026-12-27)** — design r2 implemented; code frozen `a6ab4c15`; full canonical **4883 passed / 0 failed / 126 deselected** (log sha `0487d0fd…`); static PASS log sha `02c79886…`; closure review READY WITH CAVEATS P0=0/P1=0/P2=3 (docs-only; folded) at `docs/validation/reviews/2026-12-27_d2691f67_p224_closure.md`. WIP review history and closure gates in §14/§16 below.
Base design tree: `fe75ecb0` (source/test/tool tree identical at review target
`abbcedec`; PLAN rev230 P224).
Review r1: `/tmp/p224_design_review.md` — NOT READY P0=0/P1=5/P2=8/P3=3; all P1s
closed and P2/P3 dispositions recorded in §15.
Scope: **only** the eight P223-deferred residuals: **B01, B03, B04, B05, B06,
B08, B21, B02-snapshot**. Out of scope: P216 (external-blocked); P223 fixed items;
B07 (no-action); `is_dynamic_index` numeric-base-literal rule-15 audit item (see
§9); P222 A01–A08 reopened claims; new CLI/session surface expansion.
Evidence mode: read-only probes at the design tree under `/tmp/p224probe/` with
`PYTHONPATH=src python3 run_cli.py … --json` + `UnifiedTracer` inspection;
r2 re-verified P1/P2 claims against source/tests (§12, §13). No implementation.
**Not closed.**

---

## 0. Thesis and decisions

All eight deferred items are **FIX now**; none is a genuine documented limitation
at the current tree. The P223 deferral deferred them as *modelling work*, not as
accepted scope. The fixes share three small authorities instead of eight local
branches (AGENTS rule 16):

1. **bit projection / constant-fold authority** (core query) — used by B03, B05,
   B06, B21 (and by B01's classification-precedence contract);
2. **bit-driver fact authority** (one canonical per-bit/scalar-whole driver fact
   with its producing edge + condition + condition-path composition + assignment
   identity) — used by traversal, stats, conflict, condition attachment, concat
   granularity, and load contrast;
3. **snapshot metadata authority** — additive `instance_parameters` capture +
   hydrate, mirroring P223 B18's `top_modules` tri-state legacy rule (B02-snapshot).

| ID | Decision | Verified current behavior | Expected semantic truth |
|---|---|---|---|
| B01 | **FIX** | `loads req_i --depth 1` / no-depth → `precision=unknown`, `count=0`, `query_unknown.kind=unknown_layout`; dynamic child `req_i[ptr]` hits chain-mismatch `unknown_layout` before the `dynamic_index` marker (`marker_kind` has no reader). | Chain-mismatch dynamic child classifies as **explicit `unknown` with `make_unknown("dynamic_index")`** (`NodeLayout("unknown", make_unknown("dynamic_index"), marker)`), so loads/consistency record `dynamic_index`; generic marker-only dynamic nodes (`mem`, `mem[i]`) keep current `unknown=None, marker_kind=dynamic_index` (no row `query_unknown`, `trace_batch` golden neutral). Q05 static-sibling exactness preserved. |
| B03 | **FIX** | Bus `y=en?a:b` → conditions `['en','!(en)']`, conflict `proven_exclusive_2state`; bit `y[0]` → same drivers but conditions `[]`, conflict `possible`. Scalar whole fixture `y[0]=en?a[0]:b[0]` queried as `top.y` → `_find_drivers=[]`, reached only via `_expand_incoming_bit_select`; no direct edge to `top.y`. | Bit-level and scalar-whole driver facts carry the producing edge(s) and composed condition paths (nested bit ternary matches bus composition); bit/scalar-whole conflict/conditions match bus (`en` vs `!(en)` → `proven_exclusive_2state`; multi-hop `en && en2`). |
| B04 | **FIX** | `assign y_concat={a[3:0],b[7:4]}` raw `_collect_all_drivers`/`_find_drivers` are already `[a[3:0], b[7:4]]`; **`whole_target.project_whole_target_overrides`/`_override_source_nodes` injects the 8 materialized bit sources** because concat-materialized bit edges lack `typed_applicability_parent`; final = 10 drivers, `driver_count=10`. | Canonical concat granularity: coarse concat-segment sources cover their materialized bit children (grouped by assignment identity + source-slice coverage; coarse slice edges themselves carry no concat markers) → whole-bus result **ordered `[top.a[3:0], top.b[7:4]]`, count=2, driver_count=2, `multi_driver=true`, conflict `possible`**. Bit queries stay bit-exact; literal/partial concat preserves `{c, 4'hA}` whole `["top.c","4'd10"]`. Q04 count derives from canonical distinct exact drivers. |
| B05 | **FIX** | `assign y_c0=1'b0 ? a : b` → bus `[a,b]`, conditions `["1'b0","!(1'b0)"]`, conflict `possible`; bit `[a[0],b[0]]`; `loads a` → `y_c0`. Nested `1'b1 ? (en?c:d) : b` gives `c` condition `"1'b1 && en"` chain `("1'b1","en")`, `d` `"1'b1 && !(en)"`, `b` `"!(1'b1)"`. | Evaluate the **complete condition conjunction**: false if **any** element/whole condition is provably false; unconditionally contributing only if **all** elements are provably true; otherwise conservative. `1'b0?a:b` → only `b`; `1'b1?a:b` → only `a`; nested `1'b1 ? (en?c:d) : b` → `b` dropped, `c`/`d` keep `en`/`!(en)` (NOT unconditional). `1'bx`/`1'bz` never folded. |
| B06 | **FIX** | `yshl=a<<2` bit 0/1 → `drivers=[]`; `yshr=a>>2` bit 7 → `[]`; `y[7]=a<<2` (`shift_only`) → `[]`; no `1'b0` node in shift graph. Existing tests pin fill lanes `[]` in P218 Q03/Q04 and P197.13 slice fan-in. | In-result-width fill positions are constant `1'b0` (signed arith right sign bit as existing sign rule), resolved through a query-local CONST when the graph lacks the node; out-of-result-width queries stay `[]` (no such output bit). Legacy helper `_expr_source_bits`/`_expr_dst_bits` keeps list-only contract (constants dropped) via adapter; query-level fill lanes are explicitly re-pinned (§7.2). Dynamic shift stays explicit unknown. |
| B08 | **FIX** | 500-stage fanin raises `RecursionError` → `E_INTERNAL`; tracer threshold ~500; 400 stages OK. | Iterative traversal completes 500/1000-stage fanin exactly, deterministic, no recursion error; **byte-identical result/order vs current recursion at 100/200/400 stages**; budgets remain visible (`condition_truncated`/`max_depth`), explicit failures still fail loudly. |
| B21 | **FIX** | Scalar `assign y0=(a0&b0)&1'b0` → `[a0,b0]`; `assign y2=a0&1'b0` → `[a0]`; `loads a0` → includes `y2`. Bus `a & 8'h00` bit query already yields `1'b0`. | Scalar 1-bit target (`precision=bit`, no parent bit metadata) projects IR at bit 0 exactly like an explicit bit: `…&1'b0` → `1'b0`, count 1; `a0&b0` stays `[a0,b0]` (canonical scalar ids, no `[0]` drift); loads drop constant-forced consumer. Explicit-metadata consumers (`semantic_bit_index` in packed/fanout targeting) stay unchanged. |
| B02-snapshot | **FIX** | Fresh snapshot has no parameter metadata; `params top --from-snapshot` errors “requires live sources”; session `GraphSession(from_snapshot=…).scope("top")["parameters"]` → `[]`; live `params top.u` has `module_type="child"` but hydrated `_module_type` returns `None`. | Fresh `snapshot save` persists additive `instance_parameters` (rows + `module_type`) captured from live source metadata; snapshot `params` (full result parity incl. `module_type`) and session/CLI `scope.parameters`/`parameters_authoritative` equal live; legacy snapshots (missing key) stay explicit unknown/limitation (`parameters_authoritative=false`, params error), never fabricated; malformed metadata explicit invalid snapshot. |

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
  root width `(3,0)`; `classify_node` (`:903-922`) returns a non-None chain unknown
  **before** the `marker is not None` branch. The marker is computed but discarded.
- **NodeLayout field subtlety (r1 P1-1):** `NodeLayout.marker_kind` has **no
  reader** in `src/sv_query` (only the dataclass field and the local `label` in
  `_classify_pre_typed`). Consumers read `layout.unknown`:
  `signal_traversal.py:58-60` `_load_unknown_blocks` (blocks any unknown except
  `dynamic_index`), `:1362-1366` `_find_loads`, `:1602-1606`
  `_trace_loads_recursive`, `_find_drivers` (`layout.unknown.kind not in
  MARKER_DRIVER_KINDS → return []`), and `session_ops.py:169-189`
  `_consistency_signal_target` (returns `layout.unknown.kind`). Returning
  `NodeLayout("unknown", None, "dynamic_index")` would therefore produce **no**
  `query_unknown`, no block, and `count=0` with no unknown — the forbidden silent
  exact-empty shape.
- Existing generic dynamic nodes: probe on `mem[idx]` / `dyn_sibling.sv` gives
  `NodeLayout(precision='unknown', unknown=None, marker_kind='dynamic_index')`
  for `top.mem`, `top.mem[idx]`, `top.y`; static `top.mem[1]` is `bus`/exact. This
  works only because the marker branch (`if marker is not None: return
  NodeLayout("unknown", None, marker)`) precedes the **valid** chain-bus return.
  `sim/tests/golden/trace_batch/fanin_2signals.json` pins a dynamic driver
  `uart_top.rx_fifo.mem` with `precision=unknown`, `dynamic_index=true`, and **no**
  row `query_unknown`. Do not change the generic marker-only branch to
  `make_unknown(...)`: `_trace_direct_driver_edge` treats any `sid_layout.unknown`
  as unknown and only appends marker nodes for
  `MARKER_DRIVER_KINDS={runtime_system_call, function_call}`, which could drop
  `mem` from the driver list and churn goldens.
- Consumers of the dynamic child: `_dynamic_element_children` (`:1272`) already
  enumerates dynamic children by `is_dynamic_index` + `parent`; `req_i[ptr]` has
  only `BIT_SELECT` edges back to `req_i`/module (the `case` condition lives on
  the `ptr -> grant_idx_o` DRIVER edge `condition="1'b1 == req_i[ptr]"`), so no
  data-edge consumer node is modelled.
- Q05 invariant to preserve: dynamic-**write** taint and read-only taint boundary
  in `marking.py:624-633` / `trace_common.py:245-255`; static sibling `mem[1]`
  stays exact (`test_p218_b1_bit_semantics.py:112`).
- Duplicate predicate: `query_provenance.py:584` and `trace_common.py:267` each
  implement `is_dynamic_index`; both accept the same bracket-suffix patterns.
  B01 converges `trace_common` onto the core predicate without changing accepted
  forms (numeric-base-literal rule-15 item stays out-of-scope residual §9).

### 1.2 B03 — bit-level ternary condition/conflict

- Bus fixture `assign y = en ? a : b;` (`[7:0]`): graph DRIVER edges
  `top.a -> top.y` (`condition='en'`, `condition_chain=['en']`) and
  `top.b -> top.y` (`condition='!(en)'`); no direct edges to `top.y[0]`.
- Bit `top.y[0]` drivers `[top.a[0], top.b[0]]` are produced by parent-bit
  candidates through `bit_driver_candidates` (`expr_bit_mapping` IR ternary
  mapping). The driver nodes are reported without their producing edge.
- Root cause: `trace_common.py:1278` `attach_edge_conditions` only inspects graph
  edges directly between the item (`top.a[0]`) and root (`top.y[0]`); none exist,
  so `_direct_paths` is empty and `_apply_paths` writes `condition=""`,
  `condition_status="unknown"`, `conditions=[]`. `driver_conflict_analysis`
  (`condition_analysis.py:302`) sees empty conditions → `possible`. Bus query
  works because its item nodes are the edge sources. Note
  `trace_common._driver_is_conditional` (`:696-705`) is referenced only by
  `_exact_subset_stats` (`:706-720`), which has **no call site in `src/`** — it is
  not the live defect and must not be attributed as root cause.
- **Scalar-whole shape (r1 P1-4):** deferred invariant fixture
  `assign y[0] = en ? a[0] : b[0];` (`scalar y`, query `top.y`) has graph
  `DRIVER top.a[0] -> top.y[0]` (`cond='en'`), `DRIVER top.b[0] -> top.y[0]`
  (`cond='!(en)'`), `BIT_SELECT top.y[0] -> top.y`; `_find_drivers('top.y')` is
  `[]`; no-depth fanin reaches `a[0]`,`b[0]` only through
  `_expand_incoming_bit_select` (`signal_traversal.py:397-411`).
  `bit_driver_candidates(graph,'top.y',0)` yields nothing (scalar whole node has
  no parent and no direct drivers into `top.y`). Authority B must therefore
  subsume scalar-whole materialized-child enumeration, not only
  `bit_driver_candidates`.
- **Transitive condition path (r1 P1-4/P2-5):** for nested bit ternary
  (`y[0]` where a driver source is itself ternary-driven), attaching only each
  item's immediate producing edge would drop the outer condition; bus queries
  compose paths (`en && en2`). Bit/scalar-whole condition paths must use the
  same composed-path authority.
- Expected truth: bit-level facts reuse the same producing edge(s) and condition
  composition, so `top.a[0]`/`top.b[0]` carry `en`/`!(en)` and conflict is
  `proven_exclusive_2state` (same syntactic 2-state confidence as bus,
  `four_state_safe=false`).

### 1.3 B04 — concat granularity

- Fixture `assign y_concat = {a[3:0], b[7:4]};` (`a,b` `[7:0]`).
- Graph has coarse segment DRIVER edges `top.a[3:0] -> top.y_concat` and
  `top.b[7:4] -> top.y_concat` (these coarse edges carry **no**
  `concat_materialized`/`concat_group` extra), **and** materialized bit DRIVER
  edges `top.a[0..3] -> top.y_concat[4..7]`, `top.b[4..7] -> top.y_concat[0..3]`,
  each carrying `concat_materialized=True`,
  `concat_group='concat:top.y_concat:10'`, no `typed_applicability_parent`.
- **Verified r1 P1-2 root cause:** raw `_collect_all_drivers('top.y_concat')` and
  `_find_drivers('top.y_concat')` are already `['top.a[3:0]','top.b[7:4]']`.
  `_dedup_child_drivers`/`_concat_child_covered_by_parent`
  (`signal_traversal.py:96-160`) never see the materialized bits; its parent-only
  rule is not the mechanism. `trace_fanin_outcome` calls `finalize_fanin_result`
  (`whole_target.py:63-71`), which calls `project_whole_target_overrides`
  (`:130-141`) → `_override_source_nodes` (`:106-118`) → `_is_override_edge`
  (`:121-128`); every non-`typed_applicability_parent` DRIVER edge into a target
  bit child is treated as an explicit override. Concat-materialized bit edges
  qualify, so the 8 bit sources are appended. Probe: `_override_source_nodes` =
  `[b[4],b[5],b[6],b[7],a[0],a[1],a[2],a[3]]`; final 10 items.
- `drivers top.y_concat` returns 10 items: `top.a[0]`, `a[1]`, `a[2]`,
  `a[3:0]`, `a[3]`, `b[4]`, `b[5]`, `b[6]`, `b[7:4]`, `b[7]`; `count=10`,
  `driver_count=10`, `multi_driver=true`, conflict `possible`. Bit
  `drivers top.y_concat[0]` is already exact `[top.b[4]]`, count 1.
- Existing literal-concat whole-target behavior to preserve:
  `test_p215_4d_phase2.py::test_concat_rhs_literal_exact_bits_and_whole`
  (`assign h={c,4'hA}` whole `h` → `["top.c","4'd10"]`) and
  `test_concat_struct_member_literal_facts` (`top.p` → `["top.x","8'd0"]`) rely
  on literal materialized bit edges carrying `typed_applicability_parent`
  (skipped by `_is_override_edge`) plus whole/aggregate literal facts.
- P223 `test_p223_driver_count_q04.py:49` pins 10 with the comment “B04
  granularity not yet folded (P224)”; deliberate re-pin to 2 expected.

### 1.4 B05 — constant-false ternary

- Fixture `assign y_c0 = 1'b0 ? a : b;` (`[7:0]`).
- Bus: drivers `[top.a, top.b]`, conditions `["1'b0", "!(1'b0)"]`, conflict
  `possible`; bit `y_c0[0]`: `[top.a[0], top.b[0]]`, conditions `[]`; `loads
  top.a` → `['top.y_c0']`; same for `1'b1 ? a : b` (both arms kept).
- Nested probe `assign z = 1'b1 ? (en ? c : d) : b;`: edges
  `c->z condition="1'b1 && en" chain=("1'b1","en")`,
  `d->z condition="1'b1 && !(en)" chain=("1'b1","!(en)")`,
  `b->z condition="!(1'b1)" chain=("!(1'b1)",)`.
- Root cause: `bit_mapping._res_ternary` and `_in_ternary` always union both arms
  and ignore `expr.children[0]`; graph builder keeps both conditional DRIVER
  edges; traversal/loads/condition facts never evaluate the constant condition;
  `condition_analysis.py` can simplify `!(1'b0)`→`1'b1`, but only as a derived
  annotation after selection. **A chain-prefix rule is unsound for nested
  conditions:** first element `1'b1` of `["1'b1","en"]` must not make `c`
  unconditional.
- Four-state boundary: `1'bx ? a : b` must **not** be folded; existing probe
  shows bus conflict `proven_exclusive_2state` for `1'bx`/`!(1'bx)` via syntactic
  complement — that latent conservatism is out of scope and must not worsen.

### 1.5 B06 — shift fill constants

- Fixture `yshl = a << 2; yshr = a >> 2;` (`[7:0]`). Graph has only coarse DRIVER
  edges `a -> yshl` (`expr='a << 2'`) and `a -> yshr` (`expr='a >> 2'`); no
  `1'b0` CONST node in this graph.
- `drivers yshl[0]`, `yshl[1]`, `yshr[7]` → `[]`, `precision=bit`,
  `query_unknown=null`, conflict `none` (silently suggests no driver).
- Verified fixtures: `fixed_shift.sv` (`y=a<<2`, 4-bit) `top.y[0]` and
  `top.y[1]` both `([], None)`; `shift_only.sv` (`y[7]=a<<2`) edge IR is
  `Cast(width=1, ShiftLeft(width=8))`, query `y[7]` → `([], None)`; bit-0 of the
  cast is the low fill position of `a<<2`, semantically constant 0.
- Root cause: `bit_mapping._res_shift` maps out-of-range source bits through
  `_result(child, delta)`; `_result` returns `[]` (no dependency) when
  `delta < 0` or `delta >= child.width`. `[]` is overloaded as both “constant
  fill” and “known no dependency”; `_result` also returns `[]` when
  `out_bit >= expr.width` (out-of-result-width query — must stay `[]`, distinct
  from in-result-width fill). `endpoint_compiler._fill_bit` (`:131`) already
  names `1'b0`/sign fill for typed literal/repeat paths, but the expression-IR
  shift path does not; `_with_constants` only handles `And/Or/Xor/Xnor` literal
  operands. A related binary `&0` bit query works via `_with_constants` and
  graph CONST node `1'b0` (probe: and0 `y[0]` → `["1'b0"]`).
- **Graph-build boundary (r1 P2-4):** `endpoint_compiler.py:738-744,800-807`
  calls `constant_bits`/`output_source_bits` at graph-build time via
  `compile_edge`/`compile_graph`. Authority A must keep graph-build callers on
  the legacy list-only adapter (no materialized fill CONST nodes, no new edges)
  or a `GRAPH_SEMANTICS_VERSION` bump/re-baseline is required. Query-time
  consumers resolve `1'b0` through a query-local CONST resolver.
- **Existing tests that pin fill lanes `[]` (r1 P1-3):**
  - `sim/tests/regression/test_p218_b1_bit_semantics.py:64-71`
    (`test_q03_fixed_shift_exact_and_constant_low_bit`): `fixed_shift.sv`
    `top.y[0]` asserts `low_ids == []`, `unknown is None`; B06 →
    `["1'b0"]` (also `top.y[1]`).
  - `sim/tests/regression/test_p218_b1_bit_semantics.py:98-104`
    (`test_q04_driver_count_matches_empty_exact_subset`): `shift_only.sv`
    `top.y[7]` asserts drivers `[]`, `driver_count/count=0`; B06 →
    `["1'b0"]`, count/driver_count 1 (bit 0 of `a<<2` is constant 0).
  - `sim/tests/unit/test_p197_13_shift_direction.py:56-80,88-101`
    (`test_ascending_slice_destination_preserves_dependencies`,
    `test_descending_slice_destination_preserves_dependencies`): query lanes via
    `trace_fanin` assert fill lanes `top.y[4]`/`[5]` and `[2]`/`[3]` are `[]`;
    B06 → `["1'b0"]`.
  - Legacy helper tests calling `_expr_source_bits`/`_expr_dst_bits` directly
    (`test_p197_13_shift_direction.py` helper assertions, `test_p197_17_sign_fill.py`,
    `test_p198_5_bit_mapping.py`, `test_p197_19_nested_shift.py`,
    `test_p197_4_shift_semantic.py`) keep their `[]`/destination-absence contract
    through the legacy adapter (constants dropped). Explicitly pinned in §4/§7.2.
  - `test_p215_3_2c_bus_fill_policy.py:70` is whole-bus truncation, not shift
    fill; unchanged.

### 1.6 B08 — deep recursion

- Generated chain `top.s1..s520` (`assign sN=s(N-1)`): CLI `trace fanin top.s520`
  → `ok=false`, `error_code=E_INTERNAL`, empty error text; tracer threshold:
  480 OK, 500/520 `RecursionError` inside `_collect_all_drivers` →
  `_trace_drivers_recursive` → `_trace_direct_driver_edge` →
  `_trace_drivers_recursive` (`signal_traversal.py:87,195,619`).
- Root cause: Python recursion depth on the driver traversal stack; recursion is
  the implementation, not an intended depth limit (`max_depth=None` means full
  fanin). `trace_fanout`/loads has the symmetric recursive
  `_trace_loads_recursive` (`:1578`). `_find_paths` in CLI metadata is a shallow
  bounded DFS (`MAX_PATH_DEPTH=20`) and should remain visible truncation, not
  error.
- Recursive call seams to preserve in order: `_trace_drivers_recursive` calls
  `_expand_incoming_bit_select`, `_expand_bit_children`, `_maybe_lift_to_parent_bus`,
  packed parent step, predecessor loop (`_handle_self_loop`,
  `_handle_connection_source`, `_trace_direct_driver_edge`, `_recurse_if_unseen`),
  and `_trace_parent_bit_drivers`; helpers recurse directly at their point of
  use, so traversal is depth-first pre-order with immediate child completion
  before siblings.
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
  scalar id (no new `[0]` suffix drift). `semantic_bit_index` remains
  explicit-metadata-only for packed/fanout member targeting (`signal.py:215-233`,
  `_packed_parent_step`), unchanged by B21.

### 1.8 B02-snapshot — snapshot top parameters from source metadata

- Fresh snapshot `p224top` (`top_param.sv`: `module top #(W=8,D=4)`): JSON keys
  contain `top_modules` but no parameter metadata.
- `params top --from-snapshot p224top` → `ok=false`, error “parameter lookup
  requires live sources (snapshot has no symbol bodies)”; live `params top` works
  (`W=8,D=4`); live `params top.u` has `module_type="child"` while hydrated
  `_module_type("top.u")` returns `None`.
- Session `GraphSession(from_snapshot="p224top").scope("top")` → `ok` scope object
  with `parameters: []` (silent empty; not flagged unknown); live scope returns
  the two rows.
- Root cause: `SnapshotManager.save` (`snapshot_manager.py:213`) persists graph,
  MIG, `top_modules` only; `load_snapshot` (`unified_tracer.py:840-885`) has no
  parameter state; `session_ops.params_for_instance` (`:335`) requires an emitted
  instance wrapper or `compiler.get_root().topInstances` (absent in hydrated
  tracer); `params.py:59` rejects all hydrated tracers and `_module_type`
  (`params.py:28-40`) scans only `adapter.get_module_instances()`; `_scope_parameters`
  (`:361`) returns `params_for_instance(...) or []`, turning absence into empty.
  `scope.py::_params_for` is a dead duplicate resolver (not called by
  `scope_cmd`) and must not become a second authority.
- B18 precedent: additive top-level metadata, missing = legacy/unknown, no
  envelope version bump; `SNAPSHOT_SURFACE.md` must be updated with the new field
  and command matrix row. `validate_graph_payload` is the shared validation entry
  for `SnapshotManager.load`, `_list_snapshots`/`show`, CLI `--from-snapshot`,
  and `GraphSession(from_snapshot=…)`.

---

## 2. Shared-authority design

### 2.1 Authority A — bit projection / constant-fold (core query)

New neutral helper module (core query, no CLI import), e.g.
`src/sv_query/trace/core/query/constant_fold.py`, plus owned use in
`trace/core/bit_mapping.py` and `trace/core/query/expr_bit_mapping.py`:

- **Constant truth of a full condition** (4-state safe):
  `constant_condition_truth(whole_condition) -> True | False | None`
  - accepts only a condition that **entirely** parses as provable `0`/`1` using
    existing `parse_const_token` + negation/conjunction of provable literals;
    `x/z`, signals, unknown parse → `None` (no fold).
  - **Conjunction rule (r1 P1-5):** for a condition-expression conjunction /
    `condition_chain`, evaluate **every** element:
    - `False` if **any** element is provably false (so the whole conjunction is
      false);
    - `True` only if **all** elements are provably true;
    - `None` otherwise (conservative).
    Never use a single chain prefix/first element. `edge.condition` may be
    evaluated only when the whole text is a constant expression (e.g. `"1'b0"`,
    `"!(1'b0)"`, `"1'b1"`), not partial matching inside `"1'b1 && en"`.
  - condition text source is graph metadata already derived from elaboration;
    this is constant folding of an existing literal condition, not RTL semantic
    inference (rule 11). CLI `condition_analysis.py` imports/reuses the same
    predicate for `_is_true/_is_false`/mutex so bus/bit/CLI agree (no second
    parser).
- **Bit outcome distinction**: extend bit mapping result from `list | None` to an
  outcome that distinguishes:
  - `sources: list[SourceBit]` (data dependencies),
  - `constants: list[str]` (folded constant ids such as `1'b0`),
  - `unknown: kind | None` (`None` never fabricated),
  - `fill` handled as constant `1'b0` for in-result-width fill positions:
    `ShiftLeft`/`ShiftLeftArithmetic` low fill (`delta < 0`), `ShiftRight`/
    unsigned `ShiftRightArithmetic` high fill (`delta >= child.width`), signed
    `ShiftRightArithmetic` sign-bit fill (existing `_shift_sign_fill`/`_res_cast`
    sign rules preserved), and casts/truncations that place a shift fill bit at
    the selected output index (e.g. `Cast(width=1, ShiftLeft(8))` bit 0 →
    `1'b0`). Out-of-result-width queries (`out_bit >= expr.width`) remain `[]`
    (no output bit). Keep `None` = unsupported; empty = only genuine no
    dependency.
  - **Legacy adapter:** `_expr_source_bits` and `_expr_dst_bits` keep returning
    list-only mappings with constants dropped for the existing direct helper
    callers and **graph-build callers** (`endpoint_compiler.py`). The query-time
    traversal/stats/condition/load paths consume the outcome (with constants and
    query-local resolver); builder graphs therefore stay byte-identical.
- **Ternary folding** (`_res_ternary`, `_in_ternary`):
  - evaluate `expr.children[0]` with the authority; `True` → left only, `False` →
    right only, `None` → both arms.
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
  width=(0,0))` (never mutates `graph`). All query-time traversal/stats/condition/
  load/verify/path/evidence consumers go through it. Graph-build callers stay on
  the legacy adapter; tests cover query-local CONST nodes in `drivers`/stats/
  conflict/verify-claim/paths/evidence JSON. If a graph with a literal node
  exists, behavior is unchanged.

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

**Enumeration must cover both target shapes (r1 P1-4):**

1. **explicit bit target** (`semantic_bit_index` present or parent bit metadata):
   existing `bit_driver_candidates(graph, node_id, bit)` union (direct/parent/
   slice), preserving Q04/concat/P222 A06 behavior;
2. **scalar whole target** (`classify_node` precision `bit`, no parent bit
   metadata, e.g. `assign y[0]=en?a[0]:b[0]` queried as `top.y`): materialized
   bit-child nodes attached via `BIT_SELECT` predecessors (and child bit nodes
   whose DRIVER edges are the producing edges), subsuming
   `_expand_incoming_bit_select` / `_expand_bit_children` enumeration. The fact's
   `edge` is the child's DRIVER edge (condition `en`/`!(en)`), and the child's
   own recursion path is the existing traversal recursion. `bit_driver_candidates`
   alone is insufficient and must not be the only enumeration.
3. **whole-bus target**: existing direct-edge/coarse behavior, unchanged.

**Condition path composition (r1 P1-4/P2-5):** a fact carries the producing edge,
and bit/scalar-whole condition attachment must compose multi-hop paths through
producing edges the same way bus `attach_edge_conditions`/`_path_condition`
composes `en && en2` (build a virtual bit-edge path from item to target using
fact edges instead of requiring direct graph edges). Do not attach only the
immediate edge. Add nested bit ternary test (`y[0]`/scalar-whole) matching bus
composition.

Consumers: `_find_drivers`/`_trace_direct_driver_edge` (traversal), per-bit
condition attachment (`attach_edge_conditions`/`_apply_paths`), condition facts
for conflict/conditional metadata, concat granularity, and load contrast. No
CLI-local edge lookup or second condition inference. Dead
`trace_common._driver_is_conditional`/`_exact_subset_stats` are not cited as live
consumers; do not revive them as a second authority. Ordering is deterministic:
candidate order then nearest-hop/dedup as today. Existing `_driver_sets`
structural counts still feed Q04 as the upper bound; only the canonical exact
driver set changes.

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

- **Capture (single helper in `session_ops`, e.g.
  `collect_instance_parameters(tracer)`)** from **live** elaboration only, using
  the **same path enumerator** as the live resolver: emitted-instance symbols from
  `adapter.get_module_instances()` (keyed by `symbol.hierarchicalPath`) plus
  `root.topInstances` (keyed by `hierarchicalPath` / `name` aliases as
  `_find_instance_symbol` accepts), deduped/sorted. Do not enumerate via MIG
  `get_instances()` alone (MIG and adapter enumeration can diverge, e.g. generate
  scopes/unnamed instances). For each path, call the existing single resolver
  `params_for_instance` and record `module_type` from the same live source used by
  `params._module_type` (emitted wrapper `type.value`; for top-native instances
  preserve live value/null); include instances with `[]` parameters so a miss is
  “not captured/unknown”, not an empty signal. Save path passes it through
  `SnapshotManager.save(..., instance_parameters=...)`; single CLI save site
  `cli/core/state/snapshot.py:185` captures before save.
- **Validation (r1 P2-2, strict schema chosen):** place in the shared
  `snapshot_schema.validate_graph_payload` so `SnapshotManager.load`,
  `_list_snapshots`/`show`, CLI `--from-snapshot`, and
  `GraphSession(from_snapshot=…)` all enforce it. Absent/null key = legacy
  unknown. Present key must be an object mapping non-empty string path → object
  with **only** allowed keys `module_type` (string or null) and `parameters`
  (list); each parameter item is an object with **only** allowed keys `name`
  (string), `value` (string or null), `is_overridden` (bool), `is_local_param`
  (bool). Wrong types, missing required fields, non-list/object, or unknown extra
  keys → explicit `ValueError("invalid snapshot: …")`; no coercion/partial accept.
  No `SNAPSHOT_VERSION` bump (2.0 additive, B18 precedent).
- **Hydration/consumers:** `UnifiedTracer.load_snapshot` stores the mapping and
  exposes `parameters_authoritative()` (live True; fresh snapshot True when key
  present; legacy snapshot False). `params_for_instance(tracer, path)` gains a
  snapshot branch: authoritative → return rows + persisted module_type;
  legacy/absent → explicit tri-state miss (no fabricated list). CLI `params`
  (`params_cmd`) and its `_module_type` consume the persisted `module_type` when
  authoritative so the **full result** equals live (including
  `module_type="child"` for `top.u`); on non-authoritative snapshot it emits the
  explicit limitation error (reworded: missing metadata/re-save + live sources),
  never fabricated rows. `_scope_parameters` uses the same authoritative resolver;
  every `scope` branch (instance/class/generate/fallback in `scope()` and
  `_scope_fallback`) adds `parameters_authoritative: bool` (true live/fresh, false
  legacy) with `parameters: []` on legacy (non-fabricated, explicit flag); update
  `cli/_registry.py` `scope_result`, generated schema/capabilities. Delete/delegate
  the dead `scope.py::_params_for` duplicate to the shared resolver.

---

## 3. Per-ID fix design (minimal root-cause)

### 3.1 B01 — dynamic-index child classification + read-only taint

- In `query_provenance.py`:
  - `classify_node`: when `_classify_array_chain` returns a **chain-mismatch
    unknown** (`unknown_layout`) and the node is a dynamic-index marker, return
    **`NodeLayout("unknown", make_unknown("dynamic_index"), marker)`** (explicit
    unknown kind `dynamic_index`, not `unknown=None`). Scope this to the
    chain-mismatch dynamic path (e.g. chain unknown and `marker ==
    "dynamic_index"`), or skip chain mismatch for that marker and return the
    explicit unknown. Do **not** change the generic existing marker-only branch
    `if marker is not None: NodeLayout("unknown", None, marker)` used by valid
    dynamic array elements/bases (`mem[idx]`, `mem`, `y` in `dyn_sibling.sv`) or
    other markers; that branch has no row `query_unknown` and must stay so for
    `trace_batch`/`trace_snapshot` golden neutrality.
  - Do not rely on `NodeLayout.marker_kind` as a consumer signal; it has no
    reader. All promised outcomes flow through `layout.unknown`.
  - Static array-chain validation unchanged. Converge
    `trace_common.is_dynamic_index` onto the core predicate (single implementation;
    same accepted bracket-suffix semantics; numeric-base rule-15 item §9).
- Consumers to verify/cover:
  - `signal_traversal._load_unknown_blocks` (`:58-60`) returns False for
    `dynamic_index`, so loads recurse dynamic children and record the unknown;
    `_record_load_layout`/`_find_loads`/`_trace_loads_recursive` record
    `core make_unknown("dynamic_index")`; `_find_drivers` returns the explicit
    unknown for the child (`kind dynamic_index` not in `MARKER_DRIVER_KINDS` →
    empty driver list + unknown); `session_ops._consistency_signal_target`
    returns `dynamic_index`.
  - Expected: `loads arb_inst.req_i --depth 1` / no-depth → `precision=unknown`,
    `query_unknown.kind=dynamic_index`, count 0 (no fabricated consumer node);
    never `count=0/precision=bus/query_unknown=null`; dynamic children classify
    `unknown=dynamic_index`; consistency at that node reports `dynamic_index` (not
    `unknown_layout`).
  - Static siblings (`mem[1]`) remain exact; marking pass unmodified (Q05).
  - Explicit non-claim: condition-consumer modelling (`case (req_i[ptr])`
    condition on `ptr->grant_idx_o`) is not added; consumer fact stays data-edge
    only with explicit unknown. Never fabricate a load node from condition text.
  - Golden-neutrality assertion: existing `mem`/`mem[i]`/`y` outcomes and
    `sim/tests/golden/trace_batch/fanin_2signals.json` (`uart_top.rx_fifo.mem`
    precision unknown/dynamic true/no row `query_unknown`) stay unchanged.

### 3.2 B03 — bit-level and scalar-whole ternary condition/conflict

- Consume Authority B in traversal/condition attachment:
  - Authority B supplies producing edge(s) for explicit bit targets (direct typed
    edge if present, else parent/slice candidate) **and scalar whole targets**
    (materialized bit-child DRIVER edges/BIT_SELECT expansion) — see §2.2.
  - `trace_common.attach_edge_conditions` for a queried bit/scalar-whole target
    builds each item's path/condition from the authoritative fact edge(s) and
    composes multi-hop condition paths (same `_path_condition` / `_apply_paths`
    semantics as whole-bus targets: combined `&&` of path conditions; item
    `condition`/`conditions`/`condition_path`/`condition_status`/simplified
    analysis). Preserve whole-bus path enumeration unchanged.
  - Do not use the dead `_driver_is_conditional`/`_exact_subset_stats` as the
    root-cause mechanism; condition metadata for conflict comes from the shared
    `_apply_paths` item fields; `conditional_drivers` structural stats remain as
    they are where already true.
- Conflict: `driver_conflict_facts`/`driver_conflict_analysis` consume item
  conditions from the same facts; `en`/`!(en)` → `proven_exclusive_2state`,
  `four_state_safe=false`; nested bit ternary composes `en && en2` etc.; no
  change to bus rows, Q03 exactness, P222 A02 mutex rules, or `1'bx` existing
  behavior.
- Expected: bus fixture bit `y[0]` conditions `['en','!(en)']`, item statuses
  conditional, conflict `proven_exclusive_2state`; scalar-whole fixture query
  `top.y` reaches `[a[0],b[0]]` with the same conditions/conflict; nested bit
  ternary conditions equal composed bus conditions; depth=1/snapshot parity.

### 3.3 B04 — concat granularity canonicalization

- **Root-cause fix location (r1 P1-2):**
  `whole_target.project_whole_target_overrides` / `_override_source_nodes`
  (`whole_target.py:106-141`) must not treat concat-materialized bit edges as
  explicit bit overrides, or a canonical concat granularity pass must run after
  override injection. Design:
  - Add one granularity resolver in `whole_target`/Authority B, called within
    `finalize_fanin_result` at the override seam: before appending override
    sources, skip a bit-child source whose incoming DRIVER edge has
    `extra.get("concat_materialized")` **when** a canonical coarse concat-segment
    source in the current result/fact set covers that bit; alternatively run
    canonicalization after `project_whole_target_overrides` and remove
    materialized bit children covered by coarse segment sources. The cleaner
    minimal rule: exclude concat-materialized bit edges (with
    `concat_group`/`concat_materialized`) from `_override_source_nodes` when
    their owning concat assignment already has its coarse segment source(s)
    present; never drop when no coarse replacement exists (partial/literal
    segments).
  - **Grouping/coverage metadata:** coarse slice DRIVER edges in this shape have
    no `concat_group`/`concat_materialized` extra, so do not require coarse group
    markers. Pair materialized bit facts to coarse segment sources via
    `assignment_identity(edge)` (same assignment statement/source_location) +
    declared source-slice bit coverage (slice node `parent_bit_start/end` or
    `src_end` range) and target-bit position; use existing concat layout/bit
    algebra metadata, no id-string slicing heuristics.
  - Keep bit-target queries unchanged (they already return `[top.b[4]]`).
  - Preserve literal/partial whole-target behavior: `{c,4'hA}` whole `h` →
    `["top.c","4'd10"]`, `p={x,8'h00}` whole `p` → `["top.x","8'd0"]`; literal
    materialized bits carry `typed_applicability_parent` and remain skipped, and
    aggregate literal facts remain.
  - Stats/Q04: `driver_stats_outcome` receives the canonical outcome; Q04
    `_reconcile_exact_count` unchanged (self excluded, literals-only
    multiplicity, `min(structural srcs, distinct exact)` ordinary path,
    `exact_expands` only bit-select parent-bus expansion). For the concat row,
    `_bit_select_source_expansion` is currently true because coarse slice sources
    have parents (`trace_common.py:782-798`), so reconcile yields `len(unique)=2`
    once the outcome is canonical; pre-commit the row in §4.
- Expected pre-committed row: `drivers top.y_concat` →
  `['top.a[3:0]', 'top.b[7:4]']` (order), `count=2`, `driver_count=2`,
  `multi_driver=true`, `driver_conflict=possible`; `driver_count ==
  len(distinct canonical drivers)`; bit `y_concat[0]` → `['top.b[4]']`.

### 3.4 B05 — constant-false/true ternary with conjunction rule

- Authority A evaluates ternary condition:
  - `bit_mapping._res_ternary`/`_in_ternary`: constant false → only right child,
    constant true → only left child, unknown → both.
  - Graph-edge path (bus target, scalar whole, loads, condition facts):
    evaluate the **full condition conjunction** of each conditional DRIVER edge
    with the all-elements rule (§2.1). For graph ternary edges:
    - any element/whole condition provably false → edge is not a driver/load fact;
    - all elements provably true → edge is unconditionally contributing (keep raw
      condition text; analysis `tautology=true`, condition status unconditional
      for selection/conflict; do not rewrite raw `condition_path` text);
    - otherwise (e.g. `1'b1 && en`, `1'b1 && !(en)`) → keep conservative, never
      mark unconditional/tautological; outer constant may still be simplified in
      derived fields by existing condition_analysis only when logically valid
      (`1'b1 && en` may simplify to `en`, `!(1'b1) → 1'b0`).
  - Shared by traversal, loads, condition attachment, conflict; no per-surface
    literal check, no graph mutation.
- Four-state: only provably `0`/`1` literals fold; `x`/`z` stay both arms
  conservative (do not alter existing `1'bx` mutex behavior).
- Expected: `1'b0?a:b` → drivers `[b]` (bus) / `[b[0]]` (bit), conflict none,
  `loads a` empty, `loads b` includes target; `1'b1?a:b` → only `a`; nested
  `1'b1 ? (en?c:d) : b` → `b` dropped, `c`/`d` have `en`/`!(en)` conditions
  (not unconditional/tautology).

### 3.5 B06 — shift fill constants

- Authority A shift mapping returns constant fill `1'b0` (signed arithmetic right
  sign bit as existing sign rule) for in-result-width fill positions instead of
  empty list; empty list remains only for genuine no-dependency; out-of-result
  width queries remain `[]`.
- Traversal/stats/condition/load/verify/path/evidence consumers resolve `1'b0`
  through `constant_node(graph, "1'b0")` (graph node if present, else query-local
  CONST node; no graph mutation). Graph-build callers (`endpoint_compiler.py`)
  stay on legacy list-only adapter so no fill CONST nodes are materialized at
  build; graph content/fingerprint neutral.
- Binary `&0`/`|1` continuous paths keep existing `_with_constants` result (graph
  CONST node already present); scalar bit 0 uses same authority (B21).
- Dynamic shift (non-literal amount) stays explicit
  `unsupported_expression_mapping` unknown (no change).
- Expected: `yshl[0]`, `yshl[1]`, `yshr[7]`, `fixed_shift y[0]/y[1]`,
  `shift_only y[7]`, P197.13 slice fill lanes → drivers `[1'b0]` (count 1,
  conflict none, no `query_unknown`); `yshl[2]`→`a[0]`, `yshr[0]`→`a[2]`
  unchanged; signed arithmetic right sign fill unchanged (`P197.17` helper
  assertions stay via adapter; query-level lanes become sign-bit source where
  applicable, not `1'b0`).

### 3.6 B08 — iterative deep traversal

- Replace recursive `_trace_drivers_recursive` and helper recursion with an
  explicit stack engine in the shared traversal mixin, and convert the symmetric
  loads recursion (`_trace_loads_recursive`/`_collect_all_loads` helpers) to the
  same pattern.
- **Frame/order equivalence contract (r1 P2-6):**
  - Frame fields: `(signal_id, current_depth, max_depth, allow_cross_module,
    scope_prefix, bit_filter, unknowns, continuation_phase, iterator_state)`.
  - Execute the same phases in the same order as the recursive function
    (`depth/scope/existence checks` → `layout/unknown checks` → `seen_ids.add`
    at node entry → own-bit/CLASS_PROPERTY checks → `expand_incoming_bit_select`
    → `expand_bit_children` (condition: bit_filter None and not drivers and no
    incoming connection) → `maybe_lift_to_parent_bus` → packed parent step →
    predecessor loop in graph predecessor order (`self_loop`, `pick_edge`,
    bit-range filter, non-driver/control/connection/direct-driver handling) →
    `parent_bit_drivers`).
  - When a helper recurses, push a continuation frame for the remaining
    phases/siblings/edges and push the child frame; since a LIFO stack executes
    the child immediately before resuming, the observable depth-first pre-order
    append order matches recursion. If a phase expands multiple children in a
    loop (e.g., `_expand_bit_children`, predecessor loop), do not push all
    children eagerly: push one child + continuation at the same loop position
    (or reverse-push with identical skip/seen checks) so `seen_ids` timing and
    pruning match exactly.
  - Preserve `seen_ids` timing: added at node entry before helpers (current
    `:254`), `_append_source`/`_trace_direct_driver_edge` add source/sid before
    recursing; `_recurse_if_unseen` checks `src not in seen_ids` at call time.
  - Preserve depth-boundary unknown probe P222 A06b at the `max_depth` gate and
    all unknown marker/append order (knows list order). Keep no new depth cap;
    budgets visible (`condition_truncated`/`MAX_PATH_DEPTH`, explicit failure
    rows).
  - CLI metadata `_find_paths` remains bounded DFS depth ≤20 (safe);
    `attach_edge_conditions`/`attach_distances`/`detect_cycles` already
    iterative/BFS.
- **Matrix requirement:** before/after byte-identical comparison of raw
  driver/load result IDs, order, distances, conditions, unknown kind/order for
  100/200/400-stage chains (same fixtures/inputs); 500/1000-stage success exact,
  deterministic twice; retained depth-boundary A06b probe test.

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
  unchanged. Explicit-metadata consumers (`semantic_bit_index` in
  `_packed_parent_step`/`_fanout_member_targets`, `signal.py:215-233`) stay
  unchanged; verify no member-targeting flip.

### 3.8 B02-snapshot — snapshot params from source metadata

- Authority C above. Implementation touchpoints:
  - `SnapshotManager.save` optional `instance_parameters`; `snapshot_schema`
    strict validation in `validate_graph_payload`;
    `cli/core/state/snapshot.py` capture via `collect_instance_parameters` using
    live resolver enumerator; `UnifiedTracer.load_snapshot` hydrate +
    `parameters_authoritative()`; `session_ops.params_for_instance` /
    `_scope_parameters` snapshot branch; `params.py` persisted `module_type` for
    full result parity and error only when non-authoritative; `scope` all
    branches add `parameters_authoritative`; remove/delegate dead
    `scope.py::_params_for`.
  - `docs/dev/SNAPSHOT_SURFACE.md` matrix; `cli/_registry.py` scope result schema
    (`parameters_authoritative` boolean); regenerate capabilities/result schema.
- Expected: fresh save includes `instance_parameters`; live vs snapshot full
  `params` result equals for `top` and `top.u` (rows + `module_type`); session
  `scope` `parameters` equals live and `parameters_authoritative=true` (fresh/live;
  class/generate branches true with [] params); legacy snapshot: params explicit
  limitation error (no fabricated rows), session scope `parameters=[]` +
  `parameters_authoritative=false`; malformed `instance_parameters` explicit
  invalid-snapshot error; `top_modules` B18 unchanged; no snapshot version bump.

---

## 4. Red-first test matrices

All under `sim/tests/`; **no skips/xfail/allowlist**. Every row must fail on the
design tree before the fix and pass after; deferred-invariant tests are re-pinned,
not deleted.

| File / row | ID | Base (red) | New (green) |
|---|---|---|---|
| `unit/test_p224_dynamic_index.py`: `loads req_i --depth 1`/no-depth | B01 | kind `unknown_layout`; child `classify_node` unknown_layout | kind `dynamic_index`, precision unknown, count 0, never false exact; child `NodeLayout.unknown.kind=dynamic_index`; consistency node unknown `dynamic_index`; Q05 `dyn_sibling` static `z`/`z[0]` exact bus/bit, dynamic `y` unknown; dynamic-write taint pin unchanged; **existing `mem`/`mem[i]`/`y` outcomes and `trace_batch/fanin_2signals.json` golden byte-identical (mem precision unknown/dynamic true/no row `query_unknown`)** |
| `unit/test_p224_bit_ternary.py`: bus fixture `y=en?a:b` bit `y[0]` | B03 | conditions `[]`, conflict `possible` | conditions `['en','!(en)']`, conflict `proven_exclusive_2state`, item statuses conditional; bus row unchanged; depth=1/snapshot parity |
| `unit/test_p224_bit_ternary.py`: scalar-whole `y[0]=en?a[0]:b[0]` query `top.y` | B03 | conditions `[]`/unknown, conflict possible; `_find_drivers=[]` (no-depth only) | drivers `[a[0],b[0]]`, conditions `['en','!(en)']`, conflict `proven_exclusive_2state`; depth=1 and no-depth |
| `unit/test_p224_bit_ternary.py`: nested bit ternary (`y[0]` where arm source ternary-driven) | B03 | immediate-only conditions / empty | composed condition paths matching bus (`en && en2` etc.), conflict consistent; whole-bus row unchanged |
| `unit/test_p224_concat_granularity.py`: whole-bus `{a[3:0],b[7:4]}` | B04 | 10 drivers incl. slice+bits; Q04 test 10 | drivers `['top.a[3:0]','top.b[7:4]']`, count=2, driver_count=2, `multi_driver=true`, conflict `possible`, `driver_count == len(distinct)`; bit query `['top.b[4]']`; literal/partial concat regression `{c,4'hA}` whole → `['top.c','4\'d10']`, `p={x,8'h00}` whole → `['top.x','8\'d0']`; Q04 deep/bitwise/self-loop unchanged |
| `unit/test_p224_const_ternary.py`: `1'b0?a:b` / `1'b1?a:b` bus+bit | B05 | both arms kept; loads a includes target | constant-false → only `b`; constant-true → only `a`; loads drop impossible arm; `1'bx`/`1'bz` not folded (conservative both arms; existing mutex behavior unchanged) |
| `unit/test_p224_const_ternary.py`: nested `1'b1 ? (en?c:d) : b` | B05 | all arms kept | `b` dropped; `c`/`d` conditions `'1'b1 && en'`/`'1'b1 && !(en)'` chain all elements; NOT unconditional/tautology; simplification derived only; `1'b0` outer similarly drops inner arms |
| `unit/test_p224_shift_fill.py`: `yshl[0]`/`yshl[1]`/`yshr[7]` | B06 | `[]`, no unknown | `['1\'b0']`, count 1, conflict none, no unknown; signed arith right sign-bit fill preserved; dynamic shift explicit `unsupported_expression_mapping`; out-of-result-width query `[]`; **query-local CONST consumer JSON rows**: drivers/stats/conflict/verify-claim/paths/evidence |
| `unit/test_p224_scalar_bit_exact.py`: scalar `&1'b0`/`a0&b0`/loads | B21 | `y0=(a0&b0)&1'b0` → `[a0,b0]`; `y2=a0&1'b0` → `[a0]`; loads a0 includes y2 | both → `['1\'b0']`, count1; `y1=a0&b0` → `[a0,b0]` (no `[0]` drift); loads a0 excludes y2; bus `y[0]`/`y` unchanged; explicit-metadata packed/fanout target tests unchanged |
| `regression/test_p224_longchain_iterative.py`: 100/200/400 before-vs-after equivalence; 500/1000 success | B08 | 500-stage CLI `E_INTERNAL` RecursionError | 500/1000-stage fanin `ok=true` exact nodes, no unknown/error, deterministic twice; 500-stage fanout/loads parity; **100/200/400-stage raw node order/distances/conditions/unknowns byte-identical to recursive reference**; A06b depth-boundary unknown probe retained; condition truncation visible not silent; explicit budget row still explicit failure |
| `unit/test_p224_snapshot_params.py`: fresh/legacy/malformed + full result | B02-s | fresh params error; session scope [] | fresh save has `instance_parameters`; live==snapshot full `params` result for `top` and `top.u` **incl. `module_type`**; session/CLI scope top parameters equal live, `parameters_authoritative=true`; fresh class/generate scope `parameters_authoritative=true`; legacy missing key → params explicit limitation / scope `parameters=[]`+`parameters_authoritative=false`; malformed/unknown extra key/wrong type → explicit invalid snapshot at load/list/show/CLI/GraphSession; top_modules B18 unchanged; snapshot surface key test updated |

Deliberate re-pins (see §7.2 for full list):

- `sim/tests/unit/test_p223_deferred_invariants.py`: B01 kind `unknown_layout` →
  `dynamic_index`; B03 conservative row → fixed conditions/conflict for both bus
  bit and scalar-whole fixture; B05 both arms → only surviving arm; B06 empty →
  `1'b0`; B21 conservative row → `1'b0`. Keep positive “never false
  exact/proven exclusive fabricated” assertions.
- `sim/tests/unit/test_p223_driver_count_q04.py:49` concat 10 → 2 (comment
  updated); all other Q04 rows byte-identical (deep 3, bitwise 2, direct 1, self
  loop count1/list2, unknown 0, chain 1, ternary identity 2), **except B06
  `shift_only` pin in P218 Q04 below**.
- `sim/tests/regression/test_p218_b1_bit_semantics.py`:
  `test_q03_fixed_shift_exact_and_constant_low_bit` `top.y[0]`/`top.y[1]`
  `[]` → `["1'b0"]`; `test_q04_driver_count_matches_empty_exact_subset`
  `shift_only` `top.y[7]` `[]`/count0 → `["1'b0"]`/count1/driver_count1.
- `sim/tests/unit/test_p197_13_shift_direction.py` slice fan-in lanes
  (`top.y[4]`/`[5]`, descending `top.y[2]`/`[3]`) `[]` → `["1'b0"]`; direct
  `_expr_source_bits`/`_expr_dst_bits` helper assertions stay `[]` via legacy
  adapter; any other query-level shift-fill `[]` pin found by the implementer's
  global diff is listed/re-pinned with rationale.
- `sim/tests/regression/test_p223_longchain_visibility.py:test_500_stage_fanin_fails_loudly_not_ok_empty`
  → success exact at 500; add separate explicit-failure budget row; 51-edge/paths
  rows unchanged.
- `sim/tests/unit/test_p223_top_params.py:test_snapshot_mode_reports_live_source_limitation`
  → fresh snapshot succeeds equals live; legacy snapshot (key removed) keeps
  explicit limitation, no fabricated rows.
- `sim/tests/unit/test_p223_snapshot_top_metadata.py` additive metadata; no
  top_modules change expected.
- `sim/tests/unit/test_p158_9_2_snapshot_surface.py` add `instance_parameters`
  to fresh snapshot key checks (legacy missing key still loads); exact snapshot
  payload/golden tests that enumerate top-level keys updated for the additive key
  only.

Parity/durability gates: CLI vs `GraphSession` for drivers/loads/verify/scope on
new fixtures; snapshot round-trip parity for B01/B03/B04/B05/B06/B21 (query
authority runs on hydrated graph; Authority A/B use graph metadata only); P222
A01/A03/A06/A08, P218 Q03/Q04/Q05/Q06/Q07, P223 B10/B12/B14/B19 regressions
must stay green. Golden trace snapshots (`trace_filters`, `trace_batch`,
`trace_snapshot`) expected byte-identical; if any changes, stop and enumerate the
rationale (no blind refresh).

---

## 5. Task card, phases, readiness

**Item:** P224 post-P223 deferred semantic residuals. Pre-req P223 satisfied
(PLAN rev230, current item). Independent review mandatory (semantic/query/
snapshot changes). Design-only worker: this card only; no source/test/tool/PLAN
edits, no commit.

### Phase 1 — shared projection authority + B03/B04/B05/B06/B21
Authority A + Authority B, per-ID fixes, red-first tests, re-pins (deferred
invariants + Q04 concat + shift fill P218/P197.13). Graph content neutral;
fingerprint neutral; targeted semantics + affected regressions + static gates.
Land as one coherent batch so `bit_mapping`/traversal/stats/conflict do not pass
through half-migrated state.

### Phase 2 — B01 dynamic-index classification/taint
Chain-mismatch explicit `dynamic_index` unknown, preserve generic marker-only
branch, shared predicate, traversal/consistency unknown, Q05 regression,
deferred-invariant re-pin, golden-neutrality assertion. Query-only, graph neutral.

### Phase 3 — B08 iterative traversal
Iterative driver/loads engine, frame/order equivalence, before/after 100/200/400
byte-identical comparison, 500/1000-chain red-first regression, longchain re-pin,
determinism/perf check. Query-only, graph neutral.

### Phase 4 — B02-snapshot metadata
Authority C, strict validator, additive snapshot field + hydration +
params/scope/module_type surfacing, schema/registry/docs updates, snapshot
fresh/legacy/malformed tests, P223 limitation re-pin.

### Phase 5 — docs/closure
Docs/contract/schema pack (§6), capabilities/registry regen, freeze tree, full
`bash tools/run_gates.sh`, independent read-only closure review, fix P0/P1 and
re-review (max two rounds), then implementation-side C-claim/PLAN/INDEX/
CURRENT_TODO closure.

**Readiness:** r2 ready for design re-review; probes complete; no code readiness
claimed (implementation not started).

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
| `docs/dev/SEMANTIC_CONTRACTS.md` | §4.5 Q04 concat note updated (B04 canonical granularity; concat rows `driver_count == len(distinct canonical drivers)` and count from canonical distinct exact drivers; self-exclusion/min rule unchanged); add clauses: dynamic-index classification/read-only taint (B01), bit-ternary conditions/conflict incl. scalar-whole/nested composition (B03), constant ternary conjunction selection (B05), shift fill constant + out-of-result-width boundary (B06), scalar-bit projection (B21), iterative fanin/order equivalence (B08), snapshot instance parameters additive/tri-state (B02-s). |
| `docs/KNOWN_LIMITATIONS.md` | Update the **P223 practical-use audit section** (`### 3.31 P223 practical-use audit …` at line ~886, **not** the earlier duplicate `### 3.31 evidence event-control …` at line ~805): move B01/B03–B06/B08/B21 + B02-s from deferred to fixed; retain explicit boundaries: dynamic-index condition-consumer modelling not inferred (explicit unknown), legacy snapshots lack parameter metadata, `is_dynamic_index` numeric-base-literal rule-15 item still open/out-of-scope; B07 no-action unchanged. |
| `docs/dev/SNAPSHOT_SURFACE.md` | §1 add `instance_parameters` additive field + strict schema/legacy=unknown/malformed=invalid rule; §2 `params` row fresh snapshot supported incl. module_type parity, legacy explicit limitation; `scope.parameters_authoritative` note; `snapshot save` stores it. |
| `docs/USER_GUIDE.md` / EN | `params <top>` snapshot mode: fresh snapshot includes persisted parameter metadata (rows + module_type); legacy snapshot explicit limitation; top params live already fixed; scope `parameters_authoritative`. |
| `docs/agent/CAPABILITIES_GENERATED.md`, `docs/agent/*` | Regenerate capabilities (params from-snapshot description, scope schema field). |
| `src/sv_query/cli/_registry.py` | `scope_result` add `parameters_authoritative` boolean (all scope branches); params desc/snapshot note; regenerate descriptors/skill mirrors if hints change. |
| `docs/dev/CLAIMS.md` | Implementation side: new P224 claim (facts, canonical counts, versions, re-pins, residual list) at closure; amend Q04/C-265 wording for B04 count and B02 snapshot support. |
| `docs/dev/P224_DEFERRED_RESIDUALS.md` | Implementation/closure side: update header status + add CLOSED status/closure segment (gate log hash, tree hashes, WIP history, closure review verdict, residuals) per P223 closure review P2-1 convention; this r2 is design status only. |
| `docs/INDEX.md`, `PLAN.md`, `CURRENT_TODO.md` | Implementation owner only; design worker does not edit. Add P224 item row/card link and closure evidence. |
| `TESTING.md` | Add P224 matrices/gates to canonical notes (implementation side). |

---

## 7. Version / fingerprint / re-pin stance

### 7.1 Version stance
- **No graph payload change** is expected for B01/B03/B04/B05/B06/B08/B21:
  all fixes are query/projection-time using existing graph metadata
  (`condition`/`condition_chain`, `concat_materialized`/`concat_group`,
  expression IR, `parent`/bit metadata, marking). Explicitly: Authority A keeps
  graph-build callers (`endpoint_compiler.py`) on the legacy list-only adapter
  (no materialized fill CONST nodes/edges); Authority A/B query-time constant
  resolution uses a query-local node. Therefore expected:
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
   fixed assertions (§4), including scalar-whole B03 row.
2. `sim/tests/unit/test_p223_driver_count_q04.py` concat row 10 → 2; every other
   Q04 pin unchanged except the P218 Q04 shift_only pin item 3 below.
3. Shift-fill re-pins (r1 P1-3):
   - `sim/tests/regression/test_p218_b1_bit_semantics.py`
     `test_q03_fixed_shift_exact_and_constant_low_bit` (`top.y[0]` and
     `top.y[1]` → `["1'b0"]`) and
     `test_q04_driver_count_matches_empty_exact_subset` (`shift_only` `top.y[7]`
     → `["1'b0"]`, count/driver_count 1, no unknown);
   - `sim/tests/unit/test_p197_13_shift_direction.py` slice fan-in lanes
     (`top.y[4]`/`[5]`, descending `top.y[2]`/`[3]` → `["1'b0"]`); direct
     `_expr_source_bits`/`_expr_dst_bits` assertions stay `[]` via legacy
     adapter;
   - implementer enumerates any additional query-level shift-fill `[]` pins
     found by the global diff and records them with rationale; legacy helper
     tests (`test_p197_13` direct helper lines, `test_p197_17_sign_fill.py`,
     `test_p198_5_bit_mapping.py`, `test_p197_19_nested_shift.py`,
     `test_p197_4_shift_semantic.py`) must remain green unchanged through the
     adapter.
4. `sim/tests/regression/test_p223_longchain_visibility.py` 500-stage failure →
   exact success + separate explicit-budget failure row; add before/after
   100/200/400 order-equivalence regression.
5. `sim/tests/unit/test_p223_top_params.py` snapshot limitation row → fresh
   snapshot success + legacy snapshot explicit limitation.
6. Any exact snapshot payload test that enumerates sorted top-level keys (add
   `instance_parameters`); `test_p158_9_2_snapshot_surface.py` fresh key checks.
   Do not re-pin any unrelated snapshot field.
7. No re-pin for P218 Q03 bitwise/ternary or Q04 deep/bitwise/self-loop/etc.
   beyond §7.2 item 3, P218 Q05/Q06/Q07, P222 A01–A08, P223 B10–B19/B22/B23, or
   trace goldens expected; `trace_batch/fanin_2signals.json` must stay neutral.

---

## 8. Required gates, closure criteria, review

- Red-first: all new P224 tests prove failing on the design tree (record
  base-red evidence), green after fixes; no skips/xfail/allowlist; deferred
  invariants converted to positive fixed assertions.
- Targeted gates per phase: affected unit/regression subsets, CLI/session parity,
  snapshot round-trip parity, semantic-regex scanner (`check_semantic_regex.py`;
  no new regex/allowlist; Authority A uses `parse_const_token`, not string
  heuristics), CRAP/line budget, mypy/ruff/lint, docs/plan/ledger checks, graph
  fingerprint, descriptor/result-schema generation checks,
  `check_envelope_contract`.
- Explicit static/docs gates required in closure/final list:
  `./svq-plan check`, `./svq-ledger check --base process-2026-12-15.3`,
  `python3 tools/check_docs.py --strict`, `python3 tools/check_agent_docs.py`
  (plus the rest of `tools/run_gates.sh`).
- Final closure: freeze tree → run full `bash tools/run_gates.sh` (`-p no:
  randomly`), record log sha; independent read-only closure review against frozen
  SHA (semantic/query/snapshot/session changes → mandatory per AGENTS rule 14);
  fix P0/P1 and re-review; P0=0/P1=0 with any P2 owned; implementation-side claim
  + docs/PLAN/INDEX/CURRENT_TODO closure; record evidence (probes, base-red,
  final-green, fingerprint, re-pins, residual list).
- Closure criteria: all 8 IDs dispositioned and fixed with red-first tests; no
  false exact/uncertainty regression; Q04/Q05/Q03/P222/P223 invariants green;
  graph neutral or bump explicitly enumerated; B02 fresh snapshot works and
  legacy explicit; docs/contract/schema/capabilities consistent; full canonical
  + static green; independent review P0=0/P1=0.

---

## 9. Risks / residuals / out of scope

| Risk / residual | Mitigation / owner |
|---|---|
| Authority A/B refactor ripples into Q03/Q04/bitwise/ternary/shift pins or profile/evidence/goldens. | Land Authority A+B as one batch; enumerate every changed pin before re-pin (§7.2 incl. shift-fill list); global diff assertion; stop on unintended diff. |
| B01 explicit `dynamic_index` vs generic marker-only split regresses existing dynamic `mem`/`mem[i]` rows or `trace_batch` golden. | Change only chain-mismatch dynamic path to `make_unknown("dynamic_index")`; keep generic marker-only `unknown=None`; golden-neutrality assertion; Q05 regression. |
| B04 canonical granularity changes `multi_driver`/conflict or literal concat. | Fix at `project_whole_target_overrides` seam; pre-commit row (2/multi true/possible); preserve `{c,4'hA}`/struct literal whole facts; bit queries unchanged. |
| B05 constant fold could alter `1'bx`/4-state conservative rows or nested conditions. | Only full-conjunction provable 0/1 folds; all-elements rule; nested constant-true outer fixture; explicit x/z test; raw-text preservation; no new allowlist. |
| B06 synthesized query-local CONST node absent from graph breaks distance/claim/stats consumers, or builder materialization changes graph. | Keep builder on legacy list adapter (no graph change); query-local resolver used by all query consumers; consumer JSON tests; if materializing nodes chosen instead, bump/quarantine explicitly. |
| B01 classification relabel does not model condition consumers. | Explicit unknown `dynamic_index`; never fabricate loads; document boundary; Q05 read-only taint boundary regression. |
| B08 iterative rewrite changes traversal order/short-circuit/unknown order. | Frame/order equivalence contract (§3.6); before/after byte-identical 100/200/400 test in matrix; determinism test; A06b probe retained. |
| B02 additive snapshot field could become half-state or break old readers. | Strict schema validation in shared payload validator; tri-state absent=legacy unknown; module_type parity; scope flag all branches; snapshot surface matrix/tests; no version bump. |
| `is_dynamic_index` numeric base literal heuristic (`32'd55:12`). | P223 §11 registered rule-15/16 audit item; **out of scope** here; B01 only converges duplicate predicate semantics unchanged; track separately (do not silently fix/re-pin). |
| B07 default-depth sizing. | P223 no-action; out of scope. |
| P216 external-blocked. | Unchanged; out of scope. |

---

## 10. Design-review readiness

- [x] All 8 deferred IDs verified read-only at the design tree with concrete
      probes and file/line root causes (§1, §12, §13).
- [x] FIX/NO-ACTION decision per ID with expected semantic truth (all FIX; no
      undocumented limitation accepted; explicit non-claims recorded for B01
      condition consumers and legacy snapshot params).
- [x] Shared authorities named and corrected for r1 P1s (explicit dynamic unknown
      representation; B04 override seam; Authority B scalar-whole/nested
      composition; full-condition conjunction; B06 adapter/re-pin boundary).
- [x] Q04/Q05/Q03/P222/P223 invariants explicitly preserved; deliberate re-pin
      list complete (incl. shift-fill tests).
- [x] Version/fingerprint stance (graph neutral; snapshot additive 2.0) and
      fallback bump rules.
- [x] Red-first matrices, phases, split policy, closure criteria, gates,
      independent review, docs/contract/schema changes, risks/residuals listed.
- [x] Design-only boundary honoured: no source/tests/tools/PLAN/CURRENT_TODO/
      CLAIMS/INDEX edits; no commit; no closure claimed.

---

## 11. Open questions / blockers

None. Both r1 open design choices are now pre-committed:
1. **B04 concat row:** canonical order `[top.a[3:0], top.b[7:4]]`, count=2,
   `driver_count=2`, `multi_driver=true`, conflict `possible`
   (`_bit_select_source_expansion` true for slice sources with parents → Q04
   yields `len(unique)=2`).
2. **B02 scope field:** additive `parameters_authoritative: bool` on every scope
   branch (instance/class/generate/fallback), true live/fresh, false legacy
   snapshot; schema/registry/docs updated; legacy params remain explicit
   limitation error.

---

## 12. Read-only probe appendix (design tree, `/tmp/p224probe/`)

Fixtures: `b01.sv`, `minimal_arbiter/filelist.f`, `b03.sv`, `b03bit`
(`assign y[0]=en?a[0]:b[0]`), `b04.sv`, `b05.sv`, nested ternary
(`1'b1 ? (en?c:d) : b`), `ternary_true.sv`, `ternary_x.sv`, `b06.sv`,
`scalar_and.sv`, `b21.sv`, `and0.sv`, `bus_and0.sv`, `b08.sv` (520-stage chain),
`top_param.sv`, `child_param.sv`, `mem`/`dyn_sibling.sv`.

Commands/observations (all read-only; no repo edits):

```text
loads req_i --filelist sim/tests/fixtures/minimal_arbiter/filelist.f --depth 1
  → precision=unknown count=0 query_unknown.kind=unknown_layout
child nodes req_i[ptr]/[ptr+1]/[ptr+2]:
  marker=dynamic_index, classify_node=unknown_layout (probe script inspect_b01.py)
existing dynamic mem_sv:
  top.mem / top.mem[idx] → NodeLayout(unknown, unknown=None, marker_kind=dynamic_index)
  static top.mem[1] → NodeLayout(precision=bus, unknown=None, marker=None)

drivers top.y -f b03.sv        → [top.a, top.b], conditions [en, !(en)], conflict proven_exclusive_2state
drivers top.y[0] -f b03.sv     → [top.a[0], top.b[0]], conditions [], conflict possible,
                                 item condition_status unknown
scalar-whole b03bit: _find_drivers('top.y') → []; no-depth fanin → [top.a[0], top.b[0]];
  edges: top.a[0]->top.y[0] cond=en, top.b[0]->top.y[0] cond=!(en),
         top.y[0]->top.y BIT_SELECT

B04 probe (read-only Python):
  _collect_all_drivers('top.y_concat') → ['top.a[3:0]', 'top.b[7:4]']
  _find_drivers('top.y_concat')        → ['top.a[3:0]', 'top.b[7:4]']
  _override_source_nodes('top.y_concat') → [b[4],b[5],b[6],b[7],a[0],a[1],a[2],a[3]]
  final trace_fanin_outcome → 10 items incl. a[3:0],b[7:4] + 8 bits

drivers top.y_c0 -f b05.sv     → [top.a, top.b], conditions ["1'b0","!(1'b0)"], conflict possible
drivers top.y_c0[0]            → [top.a[0], top.b[0]], conditions []
loads top.a -f b05.sv          → ['top.y_c0']
nested 1'b1 ? (en?c:d) : b edges:
  c->z cond "1'b1 && en" chain ("1'b1",en)
  d->z cond "1'b1 && !(en)" chain ("1'b1","!(en)")
  b->z cond "!(1'b1)" chain ("!(1'b1)",)
drivers top.y -f ternary_true.sv → both arms kept (same condition shape)

drivers top.yshl[0] -f b06.sv  → [], precision bit, query_unknown null
drivers top.yshr[7] -f b06.sv  → [], precision bit, query_unknown null
fixed_shift.sv top.y[0]/[1] → ([], None); shift_only y[7] → ([], None)
  shift_only edge IR Cast(width=1, ShiftLeft(width=8)))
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
params top.u live module_type="child"; hydrated _module_type("top.u") → None
GraphSession(from_snapshot=p224top).scope("top").parameters → []
```

All probes were read-only against the working tree; only the design card is
written under `docs/dev/`.

---

## 13. Source/test verification notes for r2

- Verified at review target (`abbcedec`, identical source/test/tool tree to design
  base): `NodeLayout.marker_kind` reader scan; `project_whole_target_overrides`
  probe; `b03bit` graph/enumeration probe; nested ternary edge chain probe;
  `mem`/`mem[idx]` classification probe; `fixed_shift`/`shift_only` outcomes/IR
  probe; `test_p215_4d_phase2.py` literal concat expectations;
  `test_p218_b1_bit_semantics.py`, `test_p197_13_shift_direction.py`,
  `test_p197_17_sign_fill.py`, `test_p197_19_nested_shift.py`,
  `test_p198_5_bit_mapping.py` fill assertions; `params.py _module_type` /
  `scope_result` schema; `KNOWN_LIMITATIONS` duplicate `### 3.31` headings
  (`:805`, `:886`); `validate_graph_payload` shared validation entry;
  `_bit_select_source_expansion` predicate.
- No implementation, no full canonical, no gate runs (design-only).

---

## 14. Closure status

**CLOSED (2026-12-27).** Final code freeze `a6ab4c15`; closure-review target
`d2691f67`; full canonical 4883 passed / 0 failed / 126 deselected (log
`/tmp/gate_p224_full2.log`, sha `0487d0fd…`); static PASS (sha `02c79886…`);
closure gates oracle 20 / contract 11 / Python mutation RC0 / SV 20/20 (log sha
`9a6e1295…`); WIP review r1 READY WITH CAVEATS P2=6 → delta P2=2 → closure
READY WITH CAVEATS P0=0/P1=0/P2=3 docs-only; all eight P224 IDs fixed, no
P224 deferred residual. Evidence:
`docs/validation/reviews/2026-12-27_d2691f67_p224_closure.md`.

## 15. Design review r1 disposition (r2 changes)

| Review ID | r2 disposition |
|---|---|
| **P1-1** B01 dynamic unknown mechanism | **Closed:** §3.1 specifies chain-mismatch dynamic child returns `NodeLayout("unknown", make_unknown("dynamic_index"), marker)`, relies only on `layout.unknown` consumers (`_load_unknown_blocks`/`_record_load_layout`/loads/traversal/consistency), explicitly keeps generic marker-only branch `unknown=None` for `mem`/`mem[idx]`/golden (`trace_batch/fanin_2signals` `uart_top.rx_fifo.mem` no row `query_unknown`), and notes `marker_kind` has no reader. |
| **P1-2** B04 root cause | **Closed:** §1.3/§3.3 name `whole_target.project_whole_target_overrides`/`_override_source_nodes`/`_is_override_edge` as root cause (validated probe: raw collect/find already 2; override_sources 8 bits); fix at override seam or post-override; coarse slices lack concat markers so pairing uses assignment identity + slice coverage; preserve literal/partial concat (`{c,4'hA}`, struct literal). |
| **P1-3** B06 re-pin list / semantics | **Closed:** §1.5/§4/§7.2 enumerate P218 Q03 `fixed_shift` y[0]/[1], P218 Q04 `shift_only` y[7], P197.13 slice fan-in lanes; explicit in-result-width fill `1'b0` vs out-of-result-width `[]`; legacy `_expr_source_bits`/`_expr_dst_bits` helper tests stay `[]` via adapter; builder stays legacy adapter. |
| **P1-4** B03 scalar fixture / Authority B | **Closed:** §1.2/§2.2/§3.2 Authority B enumerates scalar whole targets via materialized bit children/BIT_SELECT expansion (subsumes `_expand_incoming_bit_select`), composes transitive bit condition paths matching bus; scalar-whole B03 and nested bit ternary rows added to matrix. |
| **P1-5** B05 nested conditional fold | **Closed:** §2.1/§2.1-same/§3.4 full-condition conjunction all-elements rule (false if any element false; true only if all true; else None), never chain prefix; nested `1'b1 ? (en?c:d) : b` fixture and x/z regression added. |
| **P2-1** B02 module_type parity | **Closed:** §2.3/§3.8/§4 persist `module_type` and consume it in `params`/`_module_type` when authoritative; full-result parity test incl. `module_type="child"`. |
| **P2-2** B02 capture/validation/scope | **Closed:** §2.3 capture uses live resolver path enumerator (`adapter.get_module_instances` + `root.topInstances`), not MIG-only; strict schema validation placed in `validate_graph_payload` shared entry; `parameters_authoritative` added to every scope branch incl. fallback/class/generate with fresh/legacy tests. |
| **P2-3** B04 multi/order pre-commit | **Closed:** §3.3/§4/§11 pre-commit order `[a[3:0], b[7:4]]`, count/driver_count 2, multi true, conflict possible; note `_bit_select_source_expansion` true → reconcile len(unique)=2. |
| **P2-4** B06 builder boundary/consumers | **Closed:** §1.5/§2.1/§3.5/§7.1 explicit legacy adapter keeps `endpoint_compiler` build-time list-only (no graph change); query-local CONST resolver test rows for drivers/stats/conflict/verify-claim/paths/evidence. |
| **P2-5** B03 dead helper/transitive paths | **Closed:** §1.2 notes `_driver_is_conditional`/`_exact_subset_stats` have no live call site; live defect is `attach_edge_conditions`/`_apply_paths`+bit facts; multi-hop bit composition + nested test specified. |
| **P2-6** B08 frame/order contract | **Closed:** §3.6 explicit frame fields/phases/continuation/push order/seen_ids timing/pre-order equivalence/A06b probe; before/after byte-identical 100/200/400 test in matrix. |
| **P2-7** Red-first matrix gaps | **Closed:** §4 adds scalar-whole/nested B03, nested B05, shift re-pins, literal/partial concat, fresh snapshot flag/module_type/class/generate, query-local CONST consumers, B01 existing dynamic/mem + trace_batch golden neutrality. |
| **P2-8** Docs/closure pack | **Closed:** §6 includes P224 card status/closure segment; points at P223 `### 3.31` (~886) not earlier duplicate (~805); §8 explicitly lists `svq-plan check`, `svq-ledger check`, `check_docs --strict`, `check_agent_docs`. |
| **P3-1** is_dynamic_index equivalence/rule-15 | **Addressed:** §1.1 states identical bracket-suffix acceptance; numeric-base rule-15 residual stays open/out of scope (§9). |
| **P3-2** B21 explicit-metadata consumers | **Addressed:** §1.7/§3.7 state `semantic_bit_index` remains explicit-metadata-only for packed/fanout member targeting (`signal.py:215-233`, `_packed_parent_step`), with regression. |
| **P3-3** concat `driver_count == len(distinct canonical drivers)` wording | **Addressed:** §3.3/§6/§7.1 require SEMANTIC_CONTRACTS §4.5 wording update. |

---

## 16. Implementation closure-prep / WIP P2 dispositions

- **P2-1 docs/claims/contracts pack**: KNOWN_LIMITATIONS P223 audit moved
  B01/B03-B06/B08/B21/B02-snapshot to Fixed(P224) with retained boundaries;
  SEMANTIC_CONTRACTS §4.5 + P224 clauses; SNAPSHOT_SURFACE additive
  instance_parameters/strict schema/legacy tri-state/scope authoritative matrix;
  USER_GUIDE/EN snapshot params/scope; TESTING P224 matrices; CLAIMS C-266 + C-265
  amendment; card status/closure-prep (PLAN/CURRENT_TODO/INDEX scheduler-owned).
- **P2-2 Q04 literal-only**: contract amendment — single folded assignment collapses
  by assignment identity to distinct exact; multiple assignment identities/distinct
  literals/conditional arms preserve structural multiplicity; Q04 regressions added.
- **P2-3 B05 metadata**: folded false edges skipped from structural stats; surviving
  provably-true arms report unconditional, `condition_analysis.tautology=true`,
  `conditional_drivers=false`, raw condition_path kept; unconditional+true path
  composition fixed; tests/verify-claim arms added.
- **P2-4 B06 consumers/delta**: query-local CONST resolution wired into verify-claim
  (verified) and paths (`1'b0 -> bit` virtual edge JSON), drivers/stats/conflict/
  profile/evidence covered; whole-bus shift_only override projection returns
  `["1'b0"]` (count/dc 1, conflict none) pinned; out-of-result-width IR `[]` asserted.
- **P2-5 B08**: longchain asserts exact order/distances/condition contract/repeat
  byte-equality, exact counts 501/1001, A06b probe retained, paths truncation
  visible, 500-stage slice-chain loads/fanout smoke; `_find_loads`/
  `_collect_all_loads`/static-slice recursion converted to iterative generator
  trampoline.
- **Fingerprint recapture**: `graph_sha` stayed `8343bebc3304`; `query_sha` was
  recaptured (was stale from P218) because B05 metadata alignment now reports
  `condition_analysis.tautology=true` for the unconditional `calc_chain.s5 <- calc_chain.s4`
  driver; enumerated diff is exactly that one boolean (drivers query only; evidence
  and verify unchanged). Also removed the silent broad `except Exception` fallback in
  `whole_target._override_fact_nodes`; `bit_driver_facts` handles absent/unknown inputs
  explicitly, so the handler only masked real errors and now propagates them.
- **P2-6 matrix gaps**: golden mem row explicit no-query_unknown/precision/dynamic;
  snapshot null legacy/missing keys/class+generate authoritative; surface fresh key;
  B06 verify/paths/evidence/out-of-width; B21 packed metadata; B05 tautology/
  conditional_drivers assertions.
- **Closed**: full canonical `bash tools/run_gates.sh` on frozen tree, independent closure review, scheduler-owned PLAN/CURRENT_TODO/INDEX closure completed 2026-12-27.
