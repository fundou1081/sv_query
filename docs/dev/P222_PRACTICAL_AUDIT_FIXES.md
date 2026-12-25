# P222 — post-P221 practical-use audit P0/P1 fix design card

Status: **DESIGN ONLY — not implemented, not reviewed, not closed.**
Base: `dc428cca` (worker/p222-design), off `adf49e31`.
Scope: **A01 (P0) + A02–A08 (P1)** exactly. P223's 19 low-risk items and all P221
closure residuals are **out of scope**.
Issues register: [P222_PRACTICAL_USE_AUDIT_ISSUES.md](P222_PRACTICAL_USE_AUDIT_ISSUES.md).
Evidence: the four `docs/validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_*.md`.

Every root cause below was re-verified read-only in this tree with live
`run_cli.py` / `UnifiedTracer` probes (fixtures under `/tmp/svq_p222_probe/`,
`SVQ_CACHE_DIR=/tmp`). Nothing in the repo was modified except this card.

---

## 0. One-paragraph thesis

Seven of the eight defects are the **same semantic failure**: a bit-level
projection that the typed graph cannot resolve is **silently collapsed into an
exact negative fact** (`contradicted`, `found:false`, `count:0`,
`is_reachable:false`, `verified:false` without an unknown) because the consumer
asks a weaker question than the producer knows the answer to. The producers
(`drivers`/`loads` traversal, `dataflow`, `controlflow`) already carry explicit
`QueryUnknown` / `SearchBudget` / `unsupported` vocabulary, but four consumers
bypass it (`verify claim bit`, `paths --bits`, depth-1 fanin, dataflow cutoff),
and two producers drop the marker at a boundary (depth prune, copy-coverage
filter). P222 therefore converges on **one shared bit-projection authority +
explicit-unknown precedence**, not eight local patches (AGENTS rule 16). A02 and
A05 are independent truthfulness defects (controlflow warning classification;
CLI/session default contract).

---

## 1. Verified root-cause table (file:line in this tree)

| ID | Root cause (verified) | Primary file:line |
|---|---|---|
| A01 | `verify_bit` never consults the bit-driver **outcome** (`trace_fanin_outcome` / `QueryOutcome.unknown`) that `verify_driver` uses; `_bit_edge_result` answers `contradicted` for any missing edge. | `trace/core/query/verification.py:745` `_bit_edge_result`; `:792` `verify_bit`; cf. `:470` `verify_driver` → `_claim_projection` |
| A02 | (a) `_is_negation` strips **all** `!` and compares: `!en`==`!en` → True; (b) >2-condition pair loop lacks the simple-mutex exemption that the `len==2` branch has. | `trace/core/graph/analyzer/controlflow_analyzer.py:384` `_is_negation`; `:341` `_check_warnings` (>2 loop `:353`) |
| A03 | Bus-level `loads` walks only **successors** + dynamic children; static part-select children are **predecessors** (`a[15:8]→a` BIT_SELECT) and are never aggregated → confident empty. | `trace/core/query/signal_traversal.py:1235` `_find_loads`; `:1206` `_dynamic_element_children`; `:1341` `_collect_all_loads` |
| A04 | `_expandable` prunes at the 50-edge cutoff and never `state.note("max_depth_reached")`; no-path branch emits `is_reachable=False` although search didn't finish. | `trace/core/graph/dataflow.py:478` `_expandable`; `:906` default `max_depth=50`; `:976-983` no-path branch; `search_budget.py:30` `_SOFT` |
| A05 | Two independent defaults for the same op: CLI `reciprocity,bit,connection`, session/serve `connection`; capabilities + C-259 pin the session default only. | `cli/core/semantic/verify.py:114`; `graph_session.py:400,450-458`; `session.py:90`; `session_ops.py:150` |
| A06 | Two mechanisms: (a) depth-1 `_find_drivers` silently drops a parent-bus candidate when `copy_source_covers_bit` returns `False` — but that heuristic is **invalid for expression-IR edges** (Concat/Slice/RepeatRef), returning a false "source does not cover this bit"; (b) depth≥2 `_trace_drivers_recursive` returns at the depth gate **before** the parent-bus mapping records `unsupported_expression_mapping`. | (a) `trace/core/query/bit_drivers.py:129-137` `_parent_candidates` + `expr_bit_mapping.py:609` `copy_source_covers_bit`; (b) `signal_traversal.py:213` gate + `:716-722` marker |
| A07 | The DRIVER edge is created at `dst = module.<raw lhs>` (`top.y[P]`), while the **typed resolved destination** `ResolvedDriver.dst_ref.id = 'top.y[2]'` (select `('bit',2,2)`) is available and unused; the bit target is never connected, so `drivers y[2]` is exact-empty while `loads a[4]` is unknown. | `trace/core/extractors/assign_extractor.py:842` `dst_node_id = f"{module_name}.{lhs}"` (`_prepare_lhs_and_dst`); contract at `:226` `_single_lhs_ref`, `:250` fallback `unsupported="unresolved_source"` |
| A08 | `--bits` endpoint resolution classifies `q[7]` as exact `bit` from node layout alone; it does not consult the bit-projection authority, so an unsupported mapping yields `found:false` with no `query_unknown`. | `cli/core/semantic/_bit_args.py:126` `_endpoint_for_target`; `:158` `normalize_endpoint`; `cli/core/semantic/paths.py:118-127` unknown gate |

Probe outputs proving each are quoted in §3 (before/after).

---

## 2. Shared mechanism to introduce (the one authority)

### 2.1 `bit_projection_outcome(graph, tracer, node_id, bit) -> QueryOutcome`

New single helper (planned home: `trace/core/query/bit_projection.py`, consumed
by verification/paths/CLI; no second implementation). It answers **"is the
driver set of this bit exact, and if not, why?"** using exactly the authority
`drivers` already uses:

```
outcome = tracer.trace_fanin_outcome(node_id, depth=1)   # QueryOutcome
if outcome.unknown is not None: return Unknown(kind, deps)
return Exact(nodes)
```

- Producer fix A06 makes `trace_fanin_outcome(bit, depth=1)` itself sound (no
  silent cov-drop), and A07 makes an unresolved-destination bit connected, so
  this helper needs no shape-specific knowledge.
- A01 (`verify_bit`) and A08 (`paths --bits`) both call it on the endpoint(s).
  They never re-derive exactness from `classify_node` alone.

### 2.2 Explicit-unknown precedence (single rule, used by A01/A08)

```
1. endpoint resolution unknown / unresolved      -> unknown
2. a data edge exists (verified / found)         -> verified / found
3. bit_projection_outcome is Unknown             -> unknown (carry query_unknown)
4. edges exist but none is a data edge           -> contradicted (control/metadata only)
5. no relation, outcome Exact and empty          -> contradicted / found:false
```

Rule: **`unknown` outranks `contradicted`/`found:false`.** A claim/path is never
asserted contradicted/absent while any unsupported projection could connect the
endpoints. This is the P0 principle (A01) and is reused verbatim for A08.

### 2.3 Producer-side soundness (A06 + A07)

The traversal must never turn "I pruned / I could not map" into "exact empty":

- **P1 (A06a)** `copy_source_covers_bit` returns `None` (unknown participation)
  for any edge carrying an expression IR; proven `False` remains reserved for
  direct (IR-less) copy edges where the zero/truncation fill is a graph fact.
  Consumers already treat `None` as "keep the candidate / defer".
- **P2 (A06b)** at the traversal depth gate, run a **shallow boundary probe**
  (`classify_node` + parent-bus `_expr_source_bits_outcome` for the queried bit)
  and record the same unknown the full recursion would have recorded, without
  extending depth or appending out-of-depth drivers.
- **P3 (A07)** attach the DRIVER edge to the typed resolved destination id when
  `dst_ref.select` is resolved (`top.y[2]`), not the raw `y[P]`; and make the
  bus→bit mapping shortcut refuse exactness when the source is an unresolved
  bus index (`src_end is None`, no IR, bus source).

No new `QueryUnknown` kind is required: the correct kind is the existing
`unsupported_expression_mapping` (deps = the unresolved base, e.g. `top.y`).
Adding a `depth_limit_reached` kind is **rejected** — for A06 the honest cause is
the unsupported expression mapping, not depth; depth only hid it.

---

## 3. Per-item design

### A01 (P0) — `verify claim bit` contradicted for a true/unsupported relation

**Fixture** `/tmp/svq_p222_probe/sext2.sv`:
```systemverilog
module top(input logic [3:0] a, output logic [7:0] q);
  assign q = {{4{a[3]}}, a};   // q[7]=a[3], q[3:0]=a, upper nibble by repeat
endmodule
```
Graph (verified): `top.a -> top.q` DRIVER (Concat), `a[0..3]->q[0..3]`, **no**
`a[3]->q[7]`. `classify_node(q[7])` = precision `bit`, unknown `None` — endpoint
looks exact; the unknown lives on the projection, which `_bit_edge_result`
ignores.

**Before (this tree)**:
```
verify claim bit source=top.a[3] target=top.q[7]
  -> status=contradicted, reason="no direct edge top.a[3] -> top.q[7]"
     machine.unknown_kind = null
```
**After (design)**: `status=unknown`, `machine.unknown_kind=unsupported_expression_mapping`,
`query_unknown.dependencies=["top.a"]` (or `["top.q"]` per producer); **never**
`contradicted`. (Soundness contract: `KNOWN_LIMITATIONS.md:317-333` /
`q03_repeatref` — RepeatRef bit queries stay explicit unknown, never verified.)

**Fix**: in `verify_bit`, after `connection_claim_unknown` and `_bit_node_unknown`,
if `_bit_edge_result` would be `contradicted`, first consult
`bit_projection_outcome` (§2.1) for the target bit; unknown wins. Implement by
making `_bit_edge_result` return a tri-state (`verified|contradicted|unknown`) or
by preceding it with the authority call — one code path, no per-shape special
case.

**Parameterised variant** `/tmp/svq_p222_probe/p1.sv` (`y[P]=a[Q]`, P=2,Q=4):
- Before: `contradicted "no direct edge top.a[4] -> top.y[2]"`.
- After: `unknown` (kind `unsupported_expression_mapping`, deps `top.y`) — the
  source index `Q` is unresolved in the typed contract (`refs=()`,
  `unsupported=unresolved_source`), so the relation is **not** provable from the
  graph. "Verified" is only acceptable if/when constant substitution resolves
  `dst_ref/refs`; that is not required by P222 (audit accepts "at worst unknown").
- Control `p1c.sv` (`y[2]=a[4]`, literal): unchanged `verified`.

**Why the fixture is not special-cased**: the fix is `verify_bit` using the same
producer outcome as `drivers`; any future unsupported shape inherits it.

---

### A02 (P1) — controlflow false contradictions

**Fixture** `/tmp/svq_p222_probe/acomb2.sv`:
```systemverilog
always_comb begin
  if (en) y = a + b;
  else    y = a - b;
end
```
**Before (this tree)** warnings:
```
['矛盾条件检测: en vs !en', '矛盾条件检测: en vs !en',
 '矛盾条件检测: !en vs en', '矛盾条件检测: !en vs !en',
 '矛盾条件检测: en vs !en']
```
**After**: contradiction list **empty**; exactly **one** `[Mutex] en vs !en
(合法设计, 非矛盾)`. The `!en vs !en` pair is not a negation at all and must not
appear.

**Fix (two defects, one classifier)**:
1. `_is_negation` → complement only when one operand is the other with exactly
   one leading `!` after whitespace normalisation:
   `strip(n) == strip(m)+"!"` / `strip(m) == strip(n)+"!"`; equal operands →
   `False`. Parenthesised/double-negation complements (`!(a&&b)` vs `(a&&b)`,
   `!!a` vs `a`) are **not** reported (conservative: prefer no false contradiction
   over warning — the old behaviour produced false positives; the existing
   `test_complex_negation_still_warns` only asserts "no [Mutex]", so it stays green).
2. Replace the `len==2`-only exemption + unguarded pair loop with **one** pair
   classifier applied to all distinct condition pairs:
   - identical normalized expr → skip
   - complement + `_is_simple_identifier_pair` → `[Mutex]` (dedup once)
   - complement otherwise → contradiction
   Dedup warnings by `(kind, expr_a, expr_b)` so aggregated duplicates collapse.

**Variant matrix** (deterministic; `--log-level ERROR`):

| # | RTL | expected warnings |
|---|---|---|
| V1 | `if(en) y=a+b; else y=a-b;` | 1×`[Mutex] en`; 0 contradiction |
| V2 | `if(a&&b) q<=1; else if(!a) q<=0;` (clk ff) | 0 `[Mutex]`; 0 or 1 contradiction (not asserted) |
| V3 | `if(reset) sync0<=CONST; else sync0<=data;` | contains `[Mutex]` reset (P200 A11) |
| V4 | `if(!x) ... ; if(!x) ...` duplicate arm | **0** warning (identical) |
| V5 | nested ternary `sel==0?a:sel==1?b:c` | 0 contradiction, 0 `[Mutex]` |
| V6 | `if(en&&we) ... else if(!en&&we) ...` | complex pair → contradiction allowed, never `[Mutex]` |

**Red-first**: `sim/tests/unit/test_p222_a02_controlflow_warnings.py` (V1–V6),
plus preserving `test_controlflow_mutex.py`, `test_p200_11_control_dataflow.py::test_a11`.

---

### A03 (P1) — static part-select bus `loads` confident empty

**Fixture** `/tmp/svq_p222_probe/staticsel.sv`:
```systemverilog
input logic [15:0] a; output logic [7:0] y; output logic [3:0] z;
assign y = a[15:8]; assign z = a[3:0];
```
Graph (verified): `a[15:8]->y`, `a[3:0]->z`, `a[15:8]->a`, `a[3:0]->a` BIT_SELECT,
per-bit `a[k]->y|z` legs. Bus `a` has **no outgoing** successor.

**Before**: `loads staticsel.a --depth 1` → `loads=[], count=0, precision=bus,
query_unknown=null` (with additive `has_bit_select_loads=true` hint only).
`loads a[8]` → `y[0]` (works); `drivers y` → `a[15:8]` (works); `--depth 2` also 0.

**After**: `count=2`, `loads=[staticsel.y, staticsel.z]` (bus-level targets,
same convention as whole-bus copy), no unknown; per-bit loads unchanged.

**Fix**: in `_find_loads` **and** `_collect_all_loads`/`_trace_loads_recursive`,
after the successor walk, also aggregate **static part-select child nodes** of
the bus (incoming `BIT_SELECT` children that are not `packed_member` /
`array_element`) by recursing `_find_loads(child, bit_index=None)` and unioning
by `seen_ids`. Guard against double counting when the bus also has a whole-bus
successor edge (dedup already via `seen_ids`). Reuse the same child predicate the
bit-hint uses (`_bit_hints.descendant_bit_nodes`) so hint and truth agree.

**Variant matrix**:

| # | RTL | `loads a` expected |
|---|---|---|
| V1 | `y=a[15:8]; z=a[3:0];` | `{y,z}` |
| V2 | `y=a;` (whole copy) | `{y}` (unchanged) |
| V3 | `y=a[15:8]; y2=a;` | `{y,y2}` (no dup) |
| V4 | `y=a[7+:8]` constant base part-select | `{y}` or explicit unknown (never silent 0) |
| V5 | `y=a[i+:8]` dynamic base | unchanged `dynamic_index` unknown (P223 B01) |
| V6 | packed-multidim bus `loads p` | unchanged (P218 Q07) |

---

### A04 (P1) — `dataflow` 50-edge cutoff reported complete

**Fixture** `/tmp/svq_p222_probe/chain50.sv` (`a→c0→…→c49→y`, **51** edges; generator
in §Appendix). Confirmed boundary: chain48 (50 edges) reachable; chain50 (51)
false.

**Before (this tree)** `dataflow analyze chain_top.a chain_top.y`:
```
is_reachable=false, paths_count=0, truncated=false,
truncation_reason="", expansions=51, search_status="complete"
```
while `paths --directed` → `found=true, hop=51`, `verify claim path` → `verified`.

**After**: `truncated=true, truncation_reason="max_depth_reached"`,
`is_reachable=null` (unknown), never `false`/`complete`. If a path is found within
depth, keep `is_reachable=true, truncated=true` (allowed by contract §3.3).

**Fix**:
- `_expandable` / `_bounded_simple_paths` must call `state.note("max_depth_reached")`
  when it prunes at `cutoff` (state passed in).
- No-path branch: `is_reachable = None if state.truncated else False` (not only
  `hard_truncated`), because soft depth truncation is still an incomplete search
  (SEMANTIC_CONTRACTS §3.3: "超限时不能返回 found:false").
- Expose `--max-depth` on `dataflow analyze` (today rejected) for a user escape;
  do **not** silently raise the default (would mask the boundary).

**Variant matrix**:

| # | edges | expected |
|---|---|---|
| V1 | 49 (chain48) | reachable true, truncated false |
| V2 | 50 | reachable true, truncated false |
| V3 | 51 (chain50) | truncated true, reason max_depth_reached, is_reachable null |
| V4 | 51 + `--max-depth 60` | reachable true, no truncation |
| V5 | diamond12 (many paths) | unchanged `max_paths_reached` |
| V6 | timeout=0 | unchanged `deadline_reached` + null |

---

### A05 (P1) — CLI/session `verify consistency` default divergence

**Before (this tree)** on `scheduler_minimal`:
```
CLI     -> checks=[reciprocity,bit,connection] verified=false coverage_complete=false
session -> checks=[connection]                  verified=true  coverage_complete=true
```

**Decision**: adopt **one shared default = `("reciprocity","bit","connection")`**
as the canonical authority for the op, consumed by CLI, `GraphSession`, and serve.

Rationale: (a) the CLI default is the only honest answer — reporting
`verified=true, coverage_complete=true` while two checks were never run is the
truthfulness defect the audit flags; (b) SEMANTIC_CONTRACTS §4.2/§4.3 require
`coverage_complete=false` whenever any check is unknown; (c) C-259 clause C01 was
about **explicit empty verifying nothing**, not about connection being the right
default, so it is amended, not overturned.

**Fix**:
- New `session_ops.DEFAULT_CONSISTENCY_CHECKS = ("reciprocity","bit","connection")`.
- `session_ops.verify_consistency(checks=DEFAULT...)`, `graph_session.verify_consistency`,
  serve handler absent-key, and CLI `--checks` default all read that constant.
- Session absent key → all three; explicit `[]` → verify nothing (C-259 preserved);
  explicit `["connection"]` → connection only (escape hatch documented).
- CLI `--checks ""` remains an operational error (no silent verify-nothing).

**Re-pin**: `sim/tests/unit/test_p217_session_checks_empty.py::test_absent_checks_defaults_to_connection`
→ rename `..._defaults_to_all_checks`, assert `{"reciprocity","bit","connection"}`.
Update `session.py:90` `.json_contract.session.verify_consistency.default`, C-259
wording (CLAIMS), `LOCAL_GRAPH_SESSION.md`, `AGENT_FEATURE_MAP.md`.

**Variant matrix**:

| # | surface / arg | expected checks |
|---|---|---|
| V1 | CLI default | all three |
| V2 | session absent | all three |
| V3 | session `checks:[]` | none, verified=false |
| V4 | session `checks:["connection"]` | connection only |
| V5 | CLI `--checks connection` | connection only |
| V6 | CLI `--checks ""` | rc=1 operational error (unchanged) |

---

### A06 (P1) — depth drops unknown (two mechanisms)

**Fixtures**:
- `/tmp/svq_p222_probe/sext2.sv` (A01) and `sim/tests/fixtures/p218/mdim2.sv`
  (official).
- Deeper boundary: `/tmp/svq_p222_probe/chain_mdim.sv`
  (`y=b; b=a; a=p[0]; p` is `[1:0][3:0]`) → the unsupported mapping is 3 levels up.

**Before (this tree)**:
```
mdim2  drivers y[1] --depth 1 -> precision=bit, count=0, resolution=exact, query_unknown=null
mdim2  drivers y[1] --depth 2 -> precision=unknown, kind=unsupported_expression_mapping
sext2  drivers q[7] --depth 1 -> bit/0/null ; --depth 2 -> unsupported
chain_mdim y[1] --depth 3 -> bit/2 drivers, query_unknown=null  (WRONG)
chain_mdim y[1] --depth 4 -> unknown unsupported_expression_mapping (correct)
```
Verified cause (a): `bit_driver_candidates` yields **no** parent candidate for
`q[7]`/`y[1]` because `copy_source_covers_bit` returns `False`
(`ExprBitMapper` probe: sext2 `cov(bit=7)=False`, mdim2 `cov(bit=1)=False`),
so `_find_drivers` never reaches `_expr_source_bits_outcome`. Verified cause (b):
at depth 3, `_trace_drivers_recursive(a, current_depth=3, max_depth=3)` returns at
line 213 before `_trace_parent_bit_drivers(a, bit=1)` can record the marker.

**After**: depth 1 (sext2/mdim2) → `precision=unknown, kind=unsupported_expression_mapping`;
depth 3 (chain_mdim) → unknown; depth 4 unchanged; **truly direct** depth-1
drivers stay exact (e.g. `y0[0]←a[4]`, chain_mdim depth-1 `b[1]`).

**Fix** = §2.3 P1 + P2. Specifically:
- P1: `copy_source_covers_bit` gains a typed gate: if the edge has an expression
  IR (`expr_id` present / `_edge_ir_disposition` succeeds) the copy-range
  heuristic is inapplicable → return `None`. Proven `False` stays for IR-less
  direct copies (zero/truncation fill; verified `1'b0->b[4]` still materialized,
  `test_p215_3_2c_bus_fill_policy` stays green). Effect: `_parent_candidates`
  keeps the candidate, `_find_drivers` calls `_expr_source_bits_outcome` → the
  true unknown (probe: `(None,'unsupported_expression_mapping')` for both
  fixtures at the queried bit).
- P2: add `_probe_depth_boundary_unknowns(node, bit_filter, unknowns)` invoked
  **before** the `current_depth >= max_depth` return: classify the node; if it is
  a bit with an unresolved parent-bus expression driver, record the same kind/dep.
  It must **not** append drivers or recurse (depth semantics preserved).

**Variant matrix**:

| # | query | expected |
|---|---|---|
| V1 | sext2 q[7] depth1 | unknown unsupported |
| V2 | mdim2 y[1] depth1 | unknown unsupported |
| V3 | chain_mdim y[1] depth3 | unknown unsupported |
| V4 | chain_mdim y[1] depth1 | exact `b[1]` (direct, correct) |
| V5 | p198 asc `y0[0]` depth1 | exact `a[4]` (unchanged) |
| V6 | zero-extend `b[4]` | exact `1'b0` (unchanged) |
| V7 | snapshot re-run V1/V2 | identical (not a cache artefact) |

**Red-first**: extend `sim/tests/regression/test_p218_soundness_negatives.py`
with `--depth 1` rows for mdim2/sext2 and a new chain_mdim depth-3 row; keep all
existing no-depth rows.

---

### A07 (P1) — parameterised LHS index loses the driver (asymmetric)

**Fixture** `/tmp/svq_p222_probe/p1.sv` (`#(P=2,Q=4)`, `assign y[P]=a[Q]`).
Graph (verified): `top.a -> top.y[P]` DRIVER; `top.y[2] -> top.y` BIT_SELECT;
`top.a[4] -> top.a` BIT_SELECT. Resolved driver on the DRIVER edge:
`dst_ref.id='top.y[2]', base_id='top.y', select=('bit',2,2)`, `refs=()`,
`unsupported='unresolved_source'`.

**Before**: `drivers y[2]` (any depth) → `bit/0/exact/null`; `loads a[4]` →
`unknown unsupported_expression_mapping (dep top.y[P])`; `verify claim` → contradicted.

**After**: `drivers y[2]` → `unknown unsupported_expression_mapping (dep top.y)`;
`loads a[4]` → `unknown unsupported_expression_mapping (dep top.y)` (symmetric);
`verify claim` → unknown; literal control `p1c.sv` unchanged verified.

**Fix** (three coupled, shared):
1. **Destination identity** — `_prepare_lhs_and_dst` computes `dst_node_id` from
   the typed resolved destination when `dst_ref.select` is resolved and
   `dst_ref.id != edge.dst` (verified `top.y[2]`), not raw `y[P]`. Guard against
   the concat-segment case (`m_concat.a->m_concat.y[1]` has `dst_ref.id='m_concat.y'`,
   `select=None` → **no** retarget). Reuse `_single_lhs_ref` (already called in
   `_attach_driver_contract`) — one resolver, no duplicate.
2. **Bus→bit mapping must not be exact for an unresolved source index** — in
   `_expr_dst_bits_outcome`, the `dst precision == "bit" → [dst]` shortcut is
   valid only when the edge source is itself bit/const or has a resolved
   `src_end`/IR; a bus source with `src_end is None` and no IR returns
   `(None, "unsupported_expression_mapping")`. This prevents a **false exact**
   `loads a[4]→y[2]` once the edge is connected (Q may not equal 4 in general).
   Verified direct bit legs (`a[0]->q[0]`, `x_end=BitRef`) and materialized
   bus→bit legs (`a[0]->y`) keep exact behaviour.
3. `verify_bit`/`paths --bits` then inherit unknown via §2.1/§2.2.

**Consumer inventory for the destination-identity change** (rule 8/16):
`_handle_normal_assign`, `_handle_call_assign`, `_handle_binary_invocation_assign`
(all go through `_prepare_lhs_and_dst`) share one change; concat handlers
untouched (`dst_ref.select is None`). No string/name heuristics used —
discriminator is the typed `DriverRef.select`.

**Variant matrix**:

| # | RTL | drivers target | loads src | verify bit |
|---|---|---|---|---|
| V1 | `y[P]=a[Q]` P=2 Q=4 | y[2] unknown | a[4] unknown | unknown |
| V2 | `y[2]=a[4]` literal | verified `a[4]` | exact | verified |
| V3 | generate `y[i]=a[i]` | exact (no drift) | exact | verified |
| V4 | concat `{y[1],y[0]}={a,b}` | exact | exact | verified |
| V5 | packed multidim RHS `y=p[0]` | unchanged unsupported | unchanged | unknown |

---

### A08 (P1) — `paths --bits` false negative

**Fixtures** sext2 (`a[3]→q[7]`) and official mdim2 (`d[1]→y[1]`).

**Before (this tree)**:
```
paths top.a top.q --directed --bits 3,7
  -> found=false, bits.src.precision=bit, bits.dst.precision=bit,
     bits.coarse_fallback=false, no query_unknown
```
while `verify claim` (after A01) would be unknown and the bus-level path exists.

**After**: `found=null` (unknown) + `query_unknown={kind:unsupported_expression_mapping,
dependencies:[...]}`; `bits.coarse_fallback=true` on the affected endpoint (or
`precision:"unknown"`), never a bare `found:false`. For genuinely absent bit
relations with an exact outcome → unchanged `found:false`.

**Fix**: after `src_id/dst_id` resolution, before emitting `found:false`, consult
`bit_projection_outcome` (§2.1) for each endpoint; if any is Unknown, emit the
unknown payload (same shape as the existing `precision:"unknown"` branch at
`paths.py:118-127`). Summarize via `combine_unknown_payloads`. This is the same
precedence as A01, so `paths --bits` and `verify claim bit` stay consistent for
all fixtures (parity invariant).

**Variant matrix**:

| # | query | expected |
|---|---|---|
| V1 | sext2 `--bits 3,7` | unknown unsupported (not found:false) |
| V2 | mdim2 `--bits 1,1` | unknown unsupported |
| V3 | sext2 `--bits 3,3` | found=true (exact bit edge) |
| V4 | asc `y0 --bits 0,4` (P198) | found=true (unchanged) |
| V5 | wide256 `--bits 255,255` missing | unchanged `bit_node_missing` unknown |
| V6 | bus endpoints (no --bits) | unchanged |

---

## 4. Cross-item interaction / overlap

| Interaction | Resolution |
|---|---|
| **A01 ↔ A06 ↔ A07 ↔ A08** | One chain: producers make `trace_fanin_outcome(bit, depth=1)` sound (A06 P1/P2, A07 P1/P2); A01 and A08 consume it. Implementing A01 alone would still see depth-1 exact-empty and stay contradicted → **order A06/A07 before A01/A08** for red-first to turn green; final acceptance tests assert the consumer outcome, not internals. |
| **A01 ↔ A04** | Both are "incomplete search must not assert a negative". Same precedence principle, different authority (`QueryOutcome.unknown` vs `SearchBudget`). Do not merge code; share the written rule in SEMANTIC_CONTRACTS. |
| **A06 ↔ copy_coverage consumer `trace_common._parent_edge_counts`** | Same helper, tri-state change makes expression edges participate (conservative coarse). Must regression `test_p215_3_2c_bus_fill_policy` + driver-count tests; any coarse-inflation is P223-B04 territory, not a P222 blocker, but must be measured. |
| **A03 ↔ A06** | Both in `signal_traversal` but opposite directions (loads child aggregation vs drivers depth unknown). Separate functions; no shared state. |
| **A05 ↔ capabilities/C-259** | Single shared constant; doc + generated capability default must move together. |
| **A02** | Independent of all bit/graph work. |

---

## 5. Re-pin policy (no silent golden refresh)

1. Do **not** regenerate any golden/fingerprint to make a test pass. Any baseline
   movement must be explained line-by-line as a consequence of A03/A06/A07 and
   approved by the independent reviewer.
2. Expected semantic re-pins (intentional, documented in CLAIMS/PLAN):
   - session `verify_consistency` default connection → all three (V2).
   - mdim2/sext2 depth-1 soundness rows flipping exact→unknown (new tests, not
     existing golden changes).
   - `test_p217_session_checks_empty` default assertion.
3. `KNOWN_LIMITATIONS.md` P218 Q03 repeatref / Q07 packed-multidim rows stay
   (unchanged acceptance: never verified); P222 only makes them **unknown** where
   they were wrongly exact/contradicted at low depth.
4. Tests that assert an exact answer for any fixture proven unsupported by the
   audit must be corrected, not the code — but each such correction needs a
   one-line justification in the review artifact.

---

## 6. Graph content / version implications

- **A03, A06a, A06b, A04, A02, A05**: **query-time only** — no graph node/edge
  change, no `GRAPH_SEMANTICS_VERSION` bump, no fingerprint/baseline regen.
- **A07**: graph content changes for the class "continuous assign whose LHS
  index is a compile-time parameter not textually substituted" — the DRIVER edge
  destination moves from `top.y[P]` to `top.y[2]` and the placeholder node
  `top.y[P]` is no longer emitted. **This is a graph-content change**:
  - bump `GRAPH_SEMANTICS_VERSION` (currently `"89"` in
    `trace/core/cache/build_identity.py:15`) and the cache-key/manifest pin
    (P217 precedent 85→86);
  - run `tools/check_graph_fingerprint.py`; if `tools/graph_fingerprint_baseline.json`
    (only fixture `golden_mini`) changes, regenerate **once** with an explicit
    diff audit; if it does not change (no `golden_mini` parameterised LHS index —
    verified: `grep -E "assign\s+\w+\[[A-Z]\w*\]" sim/tests/fixtures` → none),
    record "no drift" evidence instead of regenerating;
  - snapshot compatibility: legacy snapshots keep old `y[P]` shape; the typed
    `resolved_driver` marker + consumer rules still yield unknown (never exact),
    so legacy snapshots are safe but not upgraded.
- **A08** consumes query results only — no graph change.

---

## 7. Documentation / contract changes

| Doc | Change |
|---|---|
| `SEMANTIC_CONTRACTS.md` §3 | add "incomplete search (depth pruned) with no path ⇒ `is_reachable=null`, `truncated=true`" (A04); bit-projection precedence rule (unknown > contradicted/found:false) (A01/A08) |
| `KNOWN_LIMITATIONS.md` | note depth-1/parameterised-index/repeatref now `unknown` not exact/contradicted; parameterised LHS-index destination identity (A07) |
| `C-259` (CLAIMS.md) | amend C01 wording: absent checks default = all three (shared constant); explicit empty verifies nothing |
| `LOCAL_GRAPH_SESSION.md` / `AGENT_FEATURE_MAP.md` | session `verify_consistency` default = all three; connection-only escape |
| `CONTROL_FLOW.md` | contradiction/[Mutex] classification rule (identical ≠ negation; complement-only) |
| `docs/agent/CAPABILITIES_GENERATED.md` / `session.py` `.json_contract` | default checks array |
| `USER_GUIDE` (verify consistency) | document default + `--checks connection` |

---

## 8. Task card

```
P222 post-P221 practical-use audit P0/P1 fixes
前置: P221 收口；adf49e31 4-worker 审计；本设计卡
本步只做: A01–A08（1 P0 + 7 P1）；先 A06a/A06b/A07 生产者 → A01/A08 消费者；
          A02/A03/A04/A05 独立；每项 red-first；不改 P223 low-risk
禁止: 特判 fixture；golden 静默 refresh；新增 allowlist；字符串/信号名启发式；
     把既有 full canonical 当全覆盖；跳过 independent review
完成判据: A01–A08 全绿 + P0/P1=0；A01/A08 消费者与 drivers 同源 unknown；
          A04 51-edge 不再 complete/false；A05 两表面默认一致；gate 通过；
          independent WIP review READY（P0=0/P1=0）
下一步: P222 收口 → P223 triage/hardening → P216
```

## 9. Semantic rule card (new/changed rules)

```
RULE-BIT-UNKNOWN-PRECEDENCE (A01/A08)
  For any bit-level claim/path: unknown(kind,deps) outranks contradicted/found:false.
  Exactness of a bit is decided ONLY by bit_projection_outcome (= drivers authority),
  never by endpoint classify_node alone.

RULE-DEPTH-NOT-NEGATIVE (A06/A04)
  A depth/work cutoff that prunes before completion must surface explicit unknown;
  it may never emit exact-empty / contradicted / is_reachable:false.

RULE-NEGATION-COMPLEMENT (A02)
  X vs X is never a negation. Complement = one operand is the other + exactly one
  leading '!' (whitespace-normalized). Identifier pairs → [Mutex]; else contradiction.

RULE-CONSISTENCY-DEFAULT (A05)
  One shared default for verify_consistency on every surface:
  reciprocity,bit,connection. Explicit [] = verify nothing; explicit subset = that subset.
```

---

## 10. Required tests (red-first, deterministic)

- `sim/tests/unit/test_p222_a01_verify_bit_unknown.py` — sext2/p1/mdim2; assert
  status `unknown` + kind + deps; assert literal control verified; assert never
  `contradicted`.
- `sim/tests/unit/test_p222_a02_controlflow_warnings.py` — V1–V6.
- `sim/tests/unit/test_p222_a03_static_part_select_loads.py` — staticsel V1–V6
  (bus loads = {y,z}; per-bit unchanged; whole-copy unchanged).
- `sim/tests/unit/test_p222_a04_dataflow_cutoff.py` — chain48/50/51 + `--max-depth`
  + diamond12 no-regress.
- `sim/tests/unit/test_p222_a05_consistency_default.py` — CLI vs session parity on
  4 fixtures (scheduler_minimal, wrapper_chain, generate_forms, minimal_arbiter);
  absent/[]/connection escape.
- `sim/tests/regression/test_p218_soundness_negatives.py` — add depth-1 mdim2/sext2
  + chain_mdim depth-3 rows (keep existing rows).
- `sim/tests/unit/test_p222_a07_param_lhs_index.py` — V1–V5 + graph shape
  (`top.y[2]` connected, `top.y[P]` absent) + snapshot parity.
- `sim/tests/unit/test_p222_a08_paths_bits_unknown.py` — V1–V6.
- Keep green: `test_controlflow_mutex`, `test_p200_11_control_dataflow::test_a11`,
  `test_p215_3_2c_bus_fill_policy`, `test_p218_soundness_negatives`,
  `test_p158_11_dataflow_budget`, `test_p198_10_depth_authority`,
  `test_p217_session_checks_empty` (updated), `test_parallel_drivers`/count tests.

## 11. Gates

- Intermediate rounds: targeted new tests + affected regressions + static gates
  (scanner / CRAP / docs / plan / fingerprint; mypy/ruff for touched modules).
- Final closure (frozen tree): `bash tools/run_gates.sh` once on the frozen SHA;
  subsequent code/test/tool edits require re-freeze + re-run.
- **Independent read-only review** (AGENTS rule 14) mandatory — A01 is P0 and A06/
  A07 touch semantic/graph/cache; implementer self-review invalid. Review
  artifact in `docs/validation/reviews/`.

## 12. Closure criteria

1. A01–A08 each have a red-first test that fails on `dc428cca` and passes after.
2. `verify claim bit`, `paths --bits`, `drivers`, `loads` agree on unknown for
   every unsupported-shape fixture (no contradicted/found:false).
3. A04: 51-edge chain → `truncated=true, reason=max_depth_reached, is_reachable=null`.
4. A05: CLI and session identical default and identical `verified/coverage_complete`
   on the 4 fixtures.
5. No golden/fingerprint silently refreshed; A07 version bump + drift evidence.
6. Full gate green on frozen tree; independent review READY (P0=0/P1=0); C-259 /
   SEMANTIC_CONTRACTS / KNOWN_LIMITATIONS / PLAN updated.
7. P0/P1 count for P222 = 0.

## 13. Risks / residuals (explicitly not P222)

- A07 cannot **verify** `y[P]=a[Q]` (parameters unresolved in the typed contract);
  P222 delivers sound `unknown`, not exactness. Constant-substitution of parameter
  indices is a separate feature (P223/backlog).
- A06 `copy_source_covers_bit` tri-state may make some coarse `driver_count`
  include a parent bus that previously vanished (`trace_common._parent_edge_counts`);
  conservative, to be measured; duplicate-granularity counting is P223-B04.
- A04 exposing `--max-depth` changes CLI surface (COMMAND_SURFACE_RATCHET must be
  updated deliberately).
- A05 changes session default verdicts on 4 fixtures (true→false) — intended
  honesty, but downstream consumers relying on cheap connection-only must pass
  `checks:["connection"]`.
- Dynamic/array element LHS and parameterised RHS remain unknown; A03 dynamic
  index unknown (P223-B01) untouched.
- No claim of verification of `q[7]=a[3]` from RTL semantics: the typed graph
  intentionally lacks that bit edge; P222 guarantees **not contradicted**, not
  verified.

## 14. Design-review readiness

This card is ready for independent **design review**. It pins: exact root cause
line references (verified), red-first fixtures and before/after, deterministic
variant matrices, the shared authority + precedence rule, cross-item ordering,
re-pin/version policy, doc/contract deltas, gates and closure criteria, and
explicit residuals. It does **not** claim any item fixed or closed.

---

## Appendix — reproducible probes (read-only)

```bash
export SVQ_CACHE_DIR=/tmp/svq_p222_probe/cache
# A01 / A06 / A08 fixtures
cat > sext2.sv <<'EOF'
module top(input logic [3:0] a, output logic [7:0] q);
  assign q = {{4{a[3]}}, a};
endmodule
EOF
cat > p1.sv <<'EOF'
module top #(parameter P=2, Q=4)(input logic [7:0] a, output logic [7:0] y);
  assign y[P] = a[Q];
endmodule
EOF
cat > staticsel.sv <<'EOF'
module staticsel(input logic [15:0] a, output logic [7:0] y, output logic [3:0] z);
  assign y = a[15:8]; assign z = a[3:0];
endmodule
EOF
# chain50 generator: a->c0->...->c49->y (51 edges)
python3 - <<'PY'
n=50
L=["module chain_top(input logic a, output logic y);","  logic c0;","  assign c0 = a;"]
L+= [f"  logic c{i};" for i in range(1,n)]
L+= [f"  assign c{i} = c{i-1};" for i in range(1,n)]
L+= [f"  assign y = c{n-1};","endmodule"]
open("/tmp/svq_p222_probe/chain50.sv","w").write("\n".join(L)+"\n")
open("/tmp/svq_p222_probe/chain50.sv.f","w").write("chain50.sv\n")
PY
```

Probes that produced the "before" evidence (abbreviated):
```bash
run_cli.py verify claim --claim '{"type":"bit","source":"top.a[3]","target":"top.q[7]"}' -f sext2.sv --json -q
run_cli.py drivers top.y[1] -f sim/tests/fixtures/p218/mdim2.sv --depth 1 --json -q
run_cli.py loads staticsel.a -f staticsel.sv --depth 1 --json -q
run_cli.py dataflow analyze chain_top.a chain_top.y --filelist chain50.sv.f --json
run_cli.py verify consistency --filelist sim/tests/fixtures/scheduler_minimal/filelist.f --json
printf '{"op":"verify_consistency"}\n' | run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
run_cli.py paths top.a top.q --directed --bits 3,7 -f sext2.sv --json -q
run_cli.py controlflow analyze acomb2.y -f acomb2.sv --json -q
```
