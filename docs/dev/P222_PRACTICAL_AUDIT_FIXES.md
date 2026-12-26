# P222 — post-P221 practical-use audit P0/P1 fix design card (r3)

Status: **CLOSED at 0a9f6613 (code freeze f7805341); independent closure review READY WITH CAVEATS P0=0/P1=0/P2=3.**
Revision: **r3** revises r2 after independent design re-review r2 (`afd7de6b`,
NOT READY P0=0/P1=1/P2=3; report
`docs/validation/reviews/2026-12-25_afd7de6b_p222_design_rereview.md`). r2 in turn
revised r1 (`674abb02`, P0=0/P1=3/P2=12). See §15 (r1→r2) and §16 (r2→r3); all
open P1/P2 are addressed.
Base: `dc428cca` (worker/p222-design), off `adf49e31`.
Scope: **A01 (P0) + A02–A08 (P1)** exactly. P223's 19 low-risk items and all P221
closure residuals are **out of scope**.
Issues register: [P222_PRACTICAL_USE_AUDIT_ISSUES.md](P222_PRACTICAL_USE_AUDIT_ISSUES.md).
Evidence: the four `docs/validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_*.md`.

Every root cause below was re-verified read-only in this tree with live
`run_cli.py` / `UnifiedTracer` probes (fixtures under `/tmp/svq_p222_probe/` and
`/tmp/svq_p222_r3/`, `SVQ_CACHE_DIR=/tmp`). Nothing in the repo was modified
except this card. r2 additionally re-verified: `descendant_bit_nodes('staticsel.a')`
over-collects (14 nodes incl. per-bit leaves); `p1litR.sv` (`#(P=2) y[P]=a[4]`)
already has a typed `a[4]→y[2]` edge; the p1 DRIVER edge carries `expr_id` with
IR root `Slice`, `src_end=None`. r3 additionally re-verified:
`mixedbit.sv` (`z=a[8]` contained in `a[15:8]`) and `overlap.sv`
(`z=a[11:4]` overlapping `a[15:8]`) both give `loads a` `count=0` while
`loads a[8]` = `[y[0],z]`; `prange.sv` (`#(P=2) y[P+1:P]=a[5:4]`) already has the
resolved `a[5:4]→y[3:2]` edge with symbolic `dst_ref='top.y[P + :2]'`
(`select=('range',None,2)`, not a graph node); literal `y[2]=a[4]` uses
`dst_end=BitRef(top.y,2)`, not `SignalRef`.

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
- A01 (`verify_bit`) and A08 (`paths --bits`) both call it. **r2 parity scope
  (review P2-1): A01 consults the helper for BOTH endpoints (source and
  target), not target-only**, so the "same unknown authority" parity claim is
  literally true; if either endpoint's fanin is unknown, the claim is unknown.
  Both consumers therefore never re-derive exactness from `classify_node` alone.
  **r3 residual (review P2-3)**: the helper is a *fanin* authority; a path's
  source-side exactness is really a **fanout/load projection**, not fanin. For
  the P222 fixtures the unknown is target-side (`q[7]`, `y[1]`, `y[2]`), so this
  is not a false fact today; source-side-only unsupported projections are a
  known conservatism/coverage residual (R7), optionally closed later by adding a
  shared fanout-outcome check. P222 does not claim source-side fanout coverage.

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
  `dst_ref.select` is resolved (`top.y[2]`), not the raw `y[P]` **and only when
  no typed child/edge already reaches it**; and make `_expr_dst_bits_outcome`
  bypass the bit shortcut whenever an accepted IR exists (map through IR),
  reserving the shortcut for IR-less direct copies with a bit/const source or a
  resolved `src_end`.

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
`query_unknown.dependencies=["top.a"]` (target-side pin; see A07/P2-3); **never**
`contradicted`. (Soundness contract: `KNOWN_LIMITATIONS.md:317-333` /
`q03_repeatref` — RepeatRef bit queries stay explicit unknown, never verified.)

**Fix (r2)**: in `verify_bit`, after `connection_claim_unknown` and
`_bit_node_unknown`, if `_bit_edge_result` would be `contradicted`, first consult
`bit_projection_outcome` (§2.1) for **both** `sid` and `tid` (parity with A08,
review P2-1); unknown wins. Implement by making `_bit_edge_result` return a
tri-state (`verified|contradicted|unknown`) or by preceding it with the authority
call — one code path, no per-shape special case.

**Parameterised variant** `/tmp/svq_p222_probe/p1.sv` (`y[P]=a[Q]`, P=2,Q=4):
- Before: `contradicted "no direct edge top.a[4] -> top.y[2]"`.
- After: `unknown` (kind `unsupported_expression_mapping`, deps `top.a`) — the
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
   Dedup warnings by an **unordered/canonicalized** key
   `(kind, tuple(sorted((expr_a, expr_b))))` (review P2-6) so `en vs !en` and
   `!en vs en` collapse to one; additionally de-duplicate the condition list
   itself by normalized expression before pairing. An order-sensitive key would
   emit two `[Mutex]` for acomb2 and fail V1's "exactly one".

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

**Fix (r3 — recurse ALL direct static slices; review P1-A03n)**:

- **Do NOT reuse `_bit_hints.descendant_bit_nodes` as the recursion set.** Probe
  (verified): for `staticsel.a` it returns `a[0..15]` **and** `a[15:8]`/`a[3:0]`
  (14 nodes). Recursing all of them unions `{y,z,y[0..7],z[0..3]}` — duplicate
  bus+bit granularity (the P223-B04 class), so V1 would **not** be `{y,z}`.
- **Child set = ALL direct static part-select slices (r3 fix).** From the bus's
  direct incoming `BIT_SELECT` children, recurse **every** static slice — both
  maximal slices and slices *contained* in another slice — excluding only
  `packed_member` / `array_element` / dynamic-index nodes. **Maximality is used
  only to order/dedupe, never to exclude a slice from traversal.** A contained
  slice can have its own distinct consumer; probe (verified):
  `y=a[15:8]; z=a[8]` → `loads a[8] = [y[0], z]` while `loads a[15:8] = [y]`,
  so a maximal-only rule would silently drop `z` (same class as the audited
  defect). Likewise overlapping slices `y=a[15:8]; z=a[11:4]` both retain their
  consumers.
- **Then project to bus granularity.** For each static slice child `c`, compute
  `_find_loads(c, bit_index=None)`; for every returned load `n`, project `n` up
  to its ancestor bus *only when that ancestor is a real bus node and not the
  queried bus* (so `y[0]` → `y`), otherwise keep `n` (true bit/scalar target).
  Dedupe by projected id with `seen_ids`. This yields `{y,z}` for V1, V11 and V12
  and never mixes bit and bus rows for the same consumer. A single-bit static
  slice (`assign y = a[8]`) is a direct slice and is included like any other.
- **Unknown propagation** is inherited from `_find_loads(c)` (unsupported slice
  mapping → unknown, never a silent empty).
- **Depth semantics** (`_collect_all_loads` / `_trace_loads_recursive`): the
  static-slice aggregation happens **once at the queried bus**, not as a
  per-child depth reset. The direct slice children are at depth 1 of the queried
  bus; recursing them must consume the *remaining* budget (`max_depth - 1` when
  set), because today `_collect_all_loads` restarts each child at
  `current_depth=0` (`:1365-1373`), which would let part-select consumers escape
  `--depth`. Keep this child depth contract explicit in the shared helper.
  (A `BIT_SELECT` hop itself is not a data hop, consistent with the
  `depth==1 → _find_loads` dispatch.)

**Variant matrix** (r3 — adds contained-slice and overlap cases):

| # | RTL | `loads a` expected |
|---|---|---|
| V1 | `y=a[15:8]; z=a[3:0];` | `{y,z}` (no `y[..]`/`z[..]` rows) |
| V2 | `y=a;` (whole copy) | `{y}` (unchanged) |
| V3 | `y=a[15:8]; y2=a;` | `{y,y2}` (no dup, no bit rows) |
| V4 | `y=a[7+:8]` constant base part-select | `{y}` or explicit unknown (never silent 0) |
| V5 | `y=a[i+:8]` dynamic base | unchanged `dynamic_index` unknown (P223 B01) |
| V6 | packed-multidim bus `loads p` | unchanged (P218 Q07) |
| V7 | single-bit static slice `y=a[8]` | `{y}` (included like any direct slice) |
| V8 | `y=a[8]; z=a[9];` | `{y,z}` (single-bit slices aggregated, projected up) |
| V9 | `--depth 1` vs no-depth on V1 | identical `{y,z}` (depth contract) |
| V10 | `--depth 1` where slice consumer is 2 hops | truncated/depth semantics fixed, not silently returned |
| **V11** | **`y=a[15:8]; z=a[8];`** (contained single-bit slice) | **`{y,z}`** (must not be dropped by maximal-only) |
| **V12** | **`y=a[15:8]; z=a[11:4];`** (overlapping slices) | **`{y,z}`** (both retained, no duplicate bus row) |

---

### A04 (P1) — `dataflow` 50-edge cutoff reported complete

**Fixture** `sim/tests/fixtures/p222/chain49.sv.f` (51 edges — the audited boundary)
and `chain48.sv.f` (50 edges, pass); generator `gen_chain.py` in §Appendix.
Convention (audit-compatible, review P2-12): `chainN.sv` = `a→c0→…→cN→y`, i.e.
`N+1` intermediate nodes and **N+2** driver edges. So `chain48` = 50 edges
(pass), `chain49` = 51 edges (fail), `chain47` = 49 edges.

**Before (this tree)** `dataflow analyze chain_top.a chain_top.y`:
```
is_reachable=false, paths_count=0, truncated=false,
truncation_reason="", expansions=51, search_status="complete"
```
while `paths --directed` → `found=true, hop=51`, `verify claim path` → `verified`.

**After**: `truncated=true, truncation_reason="max_depth_reached"`,
`is_reachable=null` (unknown), never `false`/`complete`. If a path is found within
depth, keep `is_reachable=true, truncated=true` (allowed by contract §3.3).

**Fix (r2)**:
- `_expandable` / `_bounded_simple_paths` must call `state.note("max_depth_reached")`
  **only on the depth term** `len(current)-1 >= cutoff` (with `nxt != target` /
  `target not in current`, which are the same predicate's other disjuncts). A
  literal "note on any `False`" would mark every successful search truncated
  (review P2-4); the predicate is `_expandable` returning False **because**
  `len(current)-1 >= cutoff`, not because it reached the target.
- No-path branch: `is_reachable = None if state.truncated else False` (not only
  `hard_truncated`), because soft depth truncation is still an incomplete search
  (SEMANTIC_CONTRACTS §3.3: "超限时不能返回 found:false").
- Expose `--max-depth` on `dataflow analyze` (today rejected) for a user escape;
  do **not** silently raise the default (would mask the boundary).
- **Contract vocabulary (r2, review P2-11)**: SEMANTIC_CONTRACTS §3.3 currently
  says over-limit → `ok:false + unknown_kind:"search_budget_exhausted"` or
  `found:true+truncated`. P222's dataflow payload uses
  `truncation_reason:"max_depth_reached"` (a `SearchBudget._SOFT` reason) with
  `is_reachable:null`. Reconcile by amending §3.3 to the actual closed vocabulary:
  budget reasons are `deadline_reached | max_expansions_reached |
  max_paths_reached | max_depth_reached`; an exhausted-or-pruned search with no
  path returns `is_reachable:null` + `truncated:true` + the matching reason
  (equivalently `ok:false`/unknown at the CLI where a payload is not produced).
  `search_budget_exhausted` is the umbrella `unknown_kind` only on surfaces that
  emit a query-unknown, not the dataflow reason string. Pin this wording in the
  same change as the code.

**Variant matrix** (r2 — one naming scheme; review P2-12):

`chainN.sv` = `a → c0 → … → cN → y`, i.e. **N+2** driver edges. `chain48` = 50
edges (pass); `chain49` = 51 edges (the red-first boundary row).

| # | fixture | edges | expected |
|---|---|---|---|
| V1 | `chain48` | 50 | reachable true, truncated false |
| V2 | `chain49` | 51 | truncated true, reason max_depth_reached, is_reachable null |
| V3 | `chain49` + `--max-depth 60` | 51 | reachable true, no truncation |
| V4 | `chain47` | 49 | reachable true, truncated false |
| V5 | diamond12 (many paths) | n/a | unchanged `max_paths_reached` |
| V6 | timeout=0 | n/a | unchanged `deadline_reached` + null |
| V7 | short reachable (3 hops) in a 60-edge dead-end DAG | >cutoff branch | reachable true (may be truncated true), never null-only |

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

**Fix (r2)**:
- New `session_ops.DEFAULT_CONSISTENCY_CHECKS = ("reciprocity","bit","connection")`.
- `session_ops.verify_consistency(checks=DEFAULT...)`, `graph_session.verify_consistency`,
  serve handler absent-key, and CLI `--checks` default all read that constant.
- Session absent key → all three; explicit `[]` → verify nothing (C-259 preserved);
  explicit `["connection"]` → connection only (escape hatch documented).
- **Explicit `null` (review P2-7)**: today the serve handler maps `checks:null → ()`
  (`graph_session.py:450-458`). P222 **keeps `null` = verify nothing** (same as
  `[]`), because `null` is an explicit request value and C-259's "explicit empty
  verifies nothing" extends to it; it is **not** an error and **not** absent-key.
  Document it in `LOCAL_GRAPH_SESSION.md` next to `[]`.
- CLI `--checks ""` remains an operational error (no silent verify-nothing).

**Re-pin**: `sim/tests/unit/test_p217_session_checks_empty.py::test_absent_checks_defaults_to_connection`
→ replace with a **new** `test_absent_checks_defaults_to_all_checks` that asserts
`{c["check"] for c in result["checks"]} == {"reciprocity","bit","connection"}`
(the old test only asserts `"connection" in checks` and is green pre-fix, so it is
**not** a red-first assertion; review P2-8). Add a separate pre-fix-red test that
asserts set equality and `verified is False` on scheduler_minimal.
Update `session.py:90` `.json_contract.session.verify_consistency.default`, C-259
wording (CLAIMS), `LOCAL_GRAPH_SESSION.md`, `AGENT_FEATURE_MAP.md`.

**Variant matrix** (r2):

| # | surface / arg | expected checks |
|---|---|---|
| V1 | CLI default | all three |
| V2 | session absent | all three |
| V3 | session `checks:[]` | none, verified=false |
| V4 | session `checks:null` | none, verified=false (explicit, same as `[]`) |
| V5 | session `checks:["connection"]` | connection only |
| V6 | CLI `--checks connection` | connection only |
| V7 | CLI `--checks ""` | rc=1 operational error (unchanged) |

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
  **before** the `current_depth >= max_depth` return. It must reuse the **same
  suppression** as the normal per-bit path so it never fabricates unknown for a
  materialized bit child: call `bit_driver_candidates(node, bit_filter)` and skip
  a candidate when `has_typed_child_from(...)` or `direct_edge_superseded(...)`
  holds (this is exactly what `_trace_parent_bit_drivers`/`_find_drivers` already
  apply; it must not be a second, weaker enumeration). It must operate on the
  node's **`bit_filter`** (the gate can fire on a bus node whose `bit_filter` is
  set), not "if the node is a bit". For a surviving parent-bus candidate, call
  the same `_expr_source_bits_outcome`; if it returns `None`, record that kind/dep.
  It must **not** append drivers or recurse (depth semantics preserved). This
  guard is what keeps `test_p198_10_depth_authority` (exact `a[4]`/`b[0]`) and
  driver-count pins green (review P2-5).

**Variant matrix** (r2 — adds chain_mdim depth 2 and suppression guards):

| # | query | expected |
|---|---|---|
| V1 | sext2 q[7] depth1 | unknown unsupported |
| V2 | mdim2 y[1] depth1 | unknown unsupported |
| V3 | chain_mdim y[1] depth3 | unknown unsupported |
| V4 | chain_mdim y[1] depth2 | unknown unsupported (probe boundary: `a[1]`'s parent mapping is unsupported) |
| V5 | chain_mdim y[1] depth1 | exact `b[1]` (direct, correct) |
| V6 | p198 asc `y0[0]` depth1 | exact `a[4]` (unchanged) |
| V7 | zero-extend `b[4]` | exact `1'b0` (unchanged) |
| V8 | materialized typed child present | exact (probe suppressed, no false unknown) |
| V9 | snapshot re-run V1/V2 | identical (not a cache artefact) |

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

**After**: `drivers y[2]` → `unknown unsupported_expression_mapping (dep top.a)`;
`loads a[4]` → `unknown unsupported_expression_mapping (dep top.y[2])` (symmetric
kind, direction-specific dep); `verify claim` → unknown; literal control
`p1c.sv` unchanged verified.

**Fix (r2 — review P1-2/P1-3, P2-2/P2-3/P2-9)** (four coupled, shared):

1. **Destination identity — reuse the existing selected-destination authority
   (P2-2), and retarget only when the bit is not already connected (P1-2).**
   `_prepare_lhs_and_dst` already has the authority `_selected_destination_meta`
   (`assign_extractor.py:700`, used by `_maybe_apply_selected_destination`
   `:725`) which resolves the selected LHS through `ScopeContext` and returns a
   `RefMeta` **with `select`**. Use that same resolver (not a second
   `resolve_expr` path; keep `_single_lhs_ref` as the shared ref extractor) to
   obtain the resolved destination id. Then retarget the DRIVER edge to
   `dst_ref.id` **only when all of**:
   - `dst_ref.select` is **concrete numeric** on both ends — a bit
     `('bit', i, i)` or a range with numeric `msb`/`lsb` (`select[1]` and
     `select[2]` are ints). A symbolic range (`select=('range', None, 2)`, e.g.
     `y[P + :2]`) is **not** retargetable (review P2-1); and
   - `dst_ref.id in graph.nodes()` — the resolved id must already be a concrete
     node. If `dst_ref.id` is symbolic/nonexistent, do **not** retarget (leaving
     the already-correct resolved edge in place), and `dst_ref.id != raw_dst`; and
   - **this same assignment is not already materialized at `dst_ref.id`** —
     either `has_typed_child_from(graph, dst_ref.id, edge, parent=...)`, or an
     incoming DRIVER edge to `dst_ref.id` with the **same assignment identity**
     (`assignment_identity`: source location + assign_type; the shared helper in
     `bit_drivers.py`) exists. The identity scoping is essential: it skips the
     **duplicate** edge but must NOT suppress the unknown when a *different*
     assignment also drives `dst_ref.id` (V7 below). Probe (verified):
     `#(P=2) assign y[P]=a[4]` (`p1litR.sv`) already contains the same-assignment
     `top.a[4] -> top.y[2]`; `drivers y[2]` is exact/verified and multiplicity is
     1. Without this guard the retarget would **duplicate** that edge, inflating
     counts and drifting the graph.
   - **Range V8 is a no-retarget case (review P2-1).** Probe (verified)
     `#(P=2) y[P+1:P]=a[5:4]`: the DRIVER edge is **already** the resolved
     `top.a[5:4] -> top.y[3:2]`; `dst_ref.id='top.y[P + :2]'` is symbolic
     (`select=('range',None,2)`, not a graph node), `unsupported='binding_unavailable'`.
     `drivers y[3:2]` / `loads a[5:4]` are already exact at slice granularity.
     Retargeting would move the edge onto a nonexistent node → graph corruption.
     So the concrete-id guard **skips** it; unknown (if any) is surfaced only at
     the bit-verification layer (`verify claim bit a[4]→y[2]` → unknown), never by
     moving the slice edge.
   - The concat-segment case is excluded twice: `dst_ref.select is None` and the
     destination already has its typed child (`m_concat.a->m_concat.y[1]`).
   Also apply the same destination id in `_attach_driver_contract` so the
   edge endpoint and the `ResolvedDriver.dst_ref` never disagree. **Reuse the
   existing typed endpoint convention — `dst_end` is a `BitRef`/`RangeRef`, not a
   hand-built `SignalRef`** (review P2-2). Probe (verified) literal `y[2]=a[4]`:
   `dst_end = BitRef(signal_id='top.y', index=2)`, `src_end = BitRef(...)`, and
   `bit_drivers._edge_selected_range`/coverage helpers key on `BitRef`/`RangeRef`.
   A `SignalRef('top.y[2]')` would change slice-coverage/round-trip behaviour and
   break the P215 invariant "typed `dst_end` must name `edge.dst`". Let
   `EndpointBinder` produce `dst_end` from the (same) resolved `dst_ref`, so
   `edge.dst == dst_ref.id` and `dst_end` is the typed `BitRef`/`RangeRef`.
   The class is **narrower** than r1 stated: the defect requires the **RHS index
   to be unresolved too** (`a[Q]`), so no typed child is materialized. If only
   the LHS is parameterised and the RHS is literal (`y[P]=a[4]`), the graph is
   already correct and **must not change** (new variant V6).

2. **Bus→bit mapping — bypass the bit shortcut whenever an accepted IR exists
   (P1-3).** In `_expr_dst_bits_outcome`
   (`expr_bit_mapping.py:555-575`) the `dst precision == "bit" → [dst]`
   shortcut currently runs **before** IR disposition. Probe (verified): the p1
   DRIVER edge has `expr_id` (IR root `Slice`), `src_end=None`, source `a`
   (bus). Under r1's "bit/const source **or** resolved src_end/IR" wording the
   shortcut would stay valid and return `[top.y[2]]` exact — a false fact
   (`Q != 4` in general). r2 rule:
   - if `_edge_ir_disposition(edge)` yields an **accepted IR** → **never** take
     the bit shortcut; map through `_map_source_ir` / `input_output_bits`
     (so an unsupported IR yields `(None, "unsupported_expression_mapping")`).
   - the bit shortcut is reserved for **IR-less direct copies** whose source is
     a bit/const node (`src_end` is a `BitRef`/`RangeRef` or the src node is
     bit/const). Materialized bus→bit legs (`a[0]->y`, `a[3]->q[3]`) and
     per-bit legs (`a[0]->q[0]`) keep exact behaviour.
   - `_expr_source_bits_outcome` already maps through IR for bus sources; no
     change beyond ensuring it consults the same disposition.

3. **Unknown dependency pin (P2-3)**: the target-side unknown's dependency is
   `top.a` (the unresolved-projection source base), matching the observed
   depth-2 driver outcome (`dependencies:["top.a"]`). The `loads` side may use
   `top.y[2]`/`top.y`; tests pin the **kind** plus each direction's dep
   explicitly, and do not accept "or".

4. `verify_bit`/`paths --bits` then inherit unknown via §2.1/§2.2.

**Consumer inventory for the destination-identity change** (rule 8/16):
`_handle_normal_assign`, `_handle_call_assign`, `_handle_binary_invocation_assign`
(all go through `_prepare_lhs_and_dst`) share one change; the existing
`_selected_destination_meta`/`_maybe_apply_selected_destination` resolver is the
single authority for "selected LHS" and is reused, not duplicated; concat
handlers untouched (`dst_ref.select is None` and typed child present). No
string/name heuristics — discriminators are `DriverRef.select`, the resolved
id, and the typed-child/incoming-edge guard.

**Variant matrix** (r3 — adds the no-duplicate guard, IR gate, and concrete-id/no-retarget rule):

| # | RTL | drivers target | loads src | verify bit | graph change |
|---|---|---|---|---|---|
| V1 | `#(P=2,Q=4) y[P]=a[Q]` | y[2] unknown (dep `top.a`) | a[4] unknown | unknown | retarget (no typed child) |
| V2 | `y[2]=a[4]` literal | verified `a[4]` | exact | verified | none |
| V3 | generate `y[i]=a[i]` | exact (no drift) | exact | verified | none |
| V4 | concat `{y[1],y[0]}={a,b}` | exact | exact | verified | none |
| V5 | packed multidim RHS `y=p[0]` | unchanged unsupported | unchanged | unknown | none |
| V6 | `#(P=2) y[P]=a[4]` (RHS literal) | **exact `a[4]`, multiplicity 1** | exact | verified | **none (guard skips; no duplicate)** |
| V7 | `#(P=2,Q=4) y[P]=a[Q]` + a **different** assignment drives `y[2]` | unknown (unresolved relation attached; other driver retained) | unknown | unknown | retarget adds the unresolved edge (not a dup: different assignment) |
| V8 | `#(P=2) y[P+1:P]=a[5:4]` (symbolic range) | **slice granularity exact `a[5:4]`** (already resolved) | **exact `y[3:2]`** | bit `a[4]→y[2]` unknown | **none (no retarget; symbolic id)** |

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
  index is a compile-time parameter not textually substituted **and whose RHS is
  not already materialized as a typed child**" — the DRIVER edge destination
  moves from `top.y[P]` to `top.y[2]`. (With a literal RHS, `y[P]=a[4]`, the
  typed `a[4]→y[2]` edge already exists and the guard skips retarget; no graph
  change — see A07 V6.) **This is a graph-content change**:
  - bump `GRAPH_SEMANTICS_VERSION` (currently `"89"` in
    `trace/core/cache/build_identity.py:15`) and the cache-key/manifest pin
    (P217 precedent 85→86). **Literal pins that will fail and must be
    re-pinned intentionally (review P2-9)**:
    `sim/tests/unit/test_p217_q01_cache_version.py:11,16,19`;
    `sim/tests/unit/test_p194_2a_build_identity.py:55,88,109`;
    `sim/tests/unit/test_p215_3_2f_cutover_deletion.py:335,494`;
    `sim/tests/unit/test_p215_3_3c_call_assign_layout.py:409,413`;
    `sim/tests/unit/test_p215_5_snapshot_v2.py:92`.
    These are expected re-pins ("89"→"90"), recorded in the review artifact,
    not silent edits. (`test_p215_2_6_parity.py:66 == 89` is a *bind count*, not
    the version — do not touch it.)
  - run `tools/check_graph_fingerprint.py`; if `tools/graph_fingerprint_baseline.json`
    (only fixture `golden_mini`) changes, regenerate **once** with an explicit
    diff audit; if it does not change (no `golden_mini` **unresolved** parameter
    LHS index — verified: genvar `buf1[i+1]` exists but resolves; the
    `grep -E "assign\s+\w+\[[A-Z]\w*\]"` scan finds none), record "no drift"
    evidence instead of regenerating;
  - preserve the P215 invariant "typed `dst_end` must name `edge.dst`" — after
    retarget they coincide (`edge.dst == dst_ref.id`);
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

RULE-DEPTH-NOT-NEGATIVE (A06 unsupported projections / A04 path enumeration)
  Scope (review P2-10): the rule applies to (i) an UNSUPPORTED bit projection
  reached at a depth boundary, and (ii) INCOMPLETE path enumeration (dataflow).
  It does NOT change documented depth-1 driver authority: a direct exact bit edge
  at depth 1 (e.g. a[4], b[0]) stays exact. Depth is not a work budget for
  fanin; only the missing supported-mapping fact becomes unknown.
  Concretely: a depth cutoff that prunes an unsupported projection may not emit
  exact-empty; a path search that stops early may not emit is_reachable:false.

RULE-NEGATION-COMPLEMENT (A02)
  X vs X is never a negation. Complement = one operand is the other + exactly one
  leading '!' (whitespace-normalized). Identifier pairs → [Mutex]; else contradiction.
  Warning de-dup is on the unordered pair (sorted operands), one per distinct pair.

RULE-CONSISTENCY-DEFAULT (A05)
  One shared default for verify_consistency on every surface:
  reciprocity,bit,connection. Explicit [] or null = verify nothing; explicit subset = that subset.
```

---

## 10. Required tests (red-first, deterministic)

- `sim/tests/unit/test_p222_a01_verify_bit_unknown.py` — sext2/p1/mdim2; assert
  status `unknown` + kind + deps; assert literal control verified; assert never
  `contradicted`.
- `sim/tests/unit/test_p222_a02_controlflow_warnings.py` — V1–V6.
- `sim/tests/unit/test_p222_a03_static_part_select_loads.py` — staticsel V1–V12
  (bus loads = {y,z}, no bit-grain rows; contained slice V11 and overlapping
  slices V12 both retain consumers; single-bit static slice; depth contract;
  per-bit unchanged; whole-copy unchanged).
- `sim/tests/unit/test_p222_a04_dataflow_cutoff.py` — chain47/48/49 (49/50/51
  edges) + `--max-depth` + diamond12 no-regress + short-in-deep + unreachable
  finite DAG stays false.
- `sim/tests/unit/test_p222_a05_consistency_default.py` — CLI vs session parity on
  4 fixtures (scheduler_minimal, wrapper_chain, generate_forms, minimal_arbiter);
  absent/[]/null/connection escape; **new pre-fix-red set-equality assertion**
  (the old `"connection" in checks` test is not red-first).
- `sim/tests/regression/test_p218_soundness_negatives.py` — add depth-1 mdim2/sext2
  + chain_mdim depth-2/depth-3 rows + materialized-child suppression row (keep
  existing rows).
- `sim/tests/unit/test_p222_a07_param_lhs_index.py` — V1–V8 + graph shape
  (`top.y[2]` connected, `top.y[P]` absent when V1), **V6 no-duplicate
  multiplicity == 1**, IR-gate (`loads a[4]` unknown not exact), snapshot parity.
- `sim/tests/unit/test_p222_a08_paths_bits_unknown.py` — V1–V6.
- Keep green: `test_controlflow_mutex`, `test_p200_11_control_dataflow::test_a11`,
  `test_p215_3_2c_bus_fill_policy`, `test_p218_soundness_negatives`,
  `test_p158_11_dataflow_budget`, `test_p198_10_depth_authority`,
  `test_p217_session_checks_empty` (updated), `test_parallel_drivers`/count tests,
  and the version-literal pins listed in §6 (re-pinned intentionally).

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
   every unsupported-shape fixture (no contradicted/found:false). A01 consults
   **both** endpoints, so the parity claim is literal (not target-only);
   source-side fanin conservatism remains residual R7 (not claimed as fanout
   coverage).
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
- **R7 (source-side projection, review P2-3)**: `bit_projection_outcome` is a
  *fanin* authority. A01/A08 consult it for both endpoints, but a source
  endpoint's exactness is semantically a fanout/load projection. P222's
  fixtures are target-side; source-side-only unsupported projections are not
  covered and remain conservative (no false fact). Optional follow-up: add a
  shared fanout-outcome helper and use it for the source endpoint. Do not
  overclaim source-side authority in P222 closure.

## 14. Design-review readiness

r3 addresses the design re-review r2 (`afd7de6b`, P0=0/P1=1/P2=3). It pins: exact
root cause line references (verified), red-first fixtures and before/after,
deterministic variant matrices, the shared authority + precedence rule,
cross-item ordering, re-pin/version policy (incl. literal version pins), doc/
contract deltas, gates and closure criteria, and explicit residuals. It does
**not** claim any item fixed or closed. r3 is ready for independent design
review round 3.

## 15. r1 → r2 change log (review dispositions)

| Review ID | Sev | Disposition in r2 |
|---|---|---|
| P1-1 (A03) | P1 | **Fixed (superseded by r3 P1-A03n).** Rejected `descendant_bit_nodes` as the recursion set (probe: 14 nodes incl. per-bit leaves). Child set = **maximal static part-select slices**; project bit hits up to the bus parent; explicit single-bit slice case; bus+grain dedupe acceptance `{y,z}`; depth contract stated (`_collect_all_loads` child budget is `max_depth-1`, not reset). Variants V1–V10. **r3 correction: maximal-only excluded contained slices; see §16.** |
| P1-2 (A07) | P1 | **Fixed.** Retarget guard: only when `dst_ref.select` resolved, `dst_ref.id != raw`, **and this same assignment is not already materialized at `dst_ref.id`** (typed child or same-identity incoming edge; identity-scoped so a different assignment does not suppress the unknown). New V6 `#(P=2) y[P]=a[4]` (graph unchanged, multiplicity 1) and V7 (different assignment → unknown retained). Class narrowed to "RHS index also unresolved". |
| P1-3 (A07) | P1 | **Fixed.** Shortcut gate rewritten: **accepted IR ⇒ bypass bit shortcut, map through IR**; shortcut reserved for IR-less direct copies with bit/const source or resolved `src_end`. (Verified p1 edge has IR root `Slice`, `src_end=None`.) |
| P2-1 (A01/A08 parity) | P2 | **Fixed.** A01 consults the helper for **both** endpoints; closure/§2.1 parity scope made literal. |
| P2-2 (selected-dest resolver) | P2 | **Fixed.** Reuse `_selected_destination_meta`/`_maybe_apply_selected_destination` as the single selected-LHS authority; `_single_lhs_ref` remains the ref extractor. |
| P2-3 (A07 deps) | P2 | **Fixed.** Pin target-side dep `top.a`; loads-side dep direction-specific; no "or". |
| P2-4 (A04 note only depth term) | P2 | **Fixed.** `state.note` only on `len(current)-1 >= cutoff`; "note on any False" explicitly rejected. |
| P2-5 (A06b guards) | P2 | **Fixed.** Probe reuses `bit_driver_candidates` suppression (`has_typed_child_from`, `direct_edge_superseded`), operates on `bit_filter` (not "is bit"); chain_mdim depth-2 row added (V4) and materialized-child exact row (V8). |
| P2-6 (A02 dedup order) | P2 | **Fixed.** Unordered/canonicalized dedup key + condition-list dedupe; V1 "exactly one" holds. |
| P2-7 (A05 null) | P2 | **Fixed.** `checks:null` = verify nothing (same as `[]`), documented; not an error/absent. |
| P2-8 (A05 red-first cosmetic) | P2 | **Fixed.** New pre-fix-red **set-equality** test; old `"connection" in checks` test acknowledged non-red-first. |
| P2-9 (version pins) | P2 | **Fixed.** All literal `"89"` pins enumerated for intentional re-pin (`test_p217_q01_cache_version`, `test_p194_2a_build_identity`, `test_p215_3_2f_cutover_deletion`, `test_p215_3_3c_call_assign_layout`, `test_p215_5_snapshot_v2`); `test_p215_2_6_parity:66` explicitly excluded (bind count). |
| P2-10 (RULE-DEPTH scope) | P2 | **Fixed.** Rule scoped to unsupported projection + incomplete path enumeration; explicit "does not change exact depth-1 authority". |
| P2-11 (A04 vocabulary) | P2 | **Fixed.** §3.3 reconciliation text: reasons `deadline_reached|max_expansions_reached|max_paths_reached|max_depth_reached`; `search_budget_exhausted` only as umbrella query-unknown. |
| P2-12 (A04 labeling) | P2 | **Fixed.** `chainN` = N+2 edges (audit-compatible); boundary 51 = `chain49`; matrix/tests one scheme. |

All r1 root-cause lines were confirmed correct by the reviewer; r2 changes only
the fix specs / matrices / policy (no root-cause revisions except the A06 dual
mechanism already present in r1).

## 16. r2 → r3 change log (re-review dispositions)

| Review ID | Sev | Disposition in r3 |
|---|---|---|
| P1-A03n | P1 | **Fixed.** Recurse **ALL direct static slices** (maximal *and* contained); maximality only orders/dedupes, never excludes. Project to bus parent + dedupe; single-bit slice included. New variants **V11** `y=a[15:8]; z=a[8]` → `{y,z}` and **V12** `y=a[15:8]; z=a[11:4]` → `{y,z}`. Probe re-verified `loads a[8]=[y[0],z]`, `loads a` currently 0. |
| P2-1 (A07 V8) | P2 | **Fixed.** Retarget requires **concrete numeric `select` (int msb+lsb) and `dst_ref.id in graph.nodes()`**; symbolic range (`select=('range',None,2)`, `top.y[P + :2]`) is **no-retarget**, leaving the already-resolved `a[5:4]→y[3:2]` slice edge. V8 corrected to exact slice granularity + bit-claim unknown. |
| P2-2 (A07 dst_end) | P2 | **Fixed.** Removed `SignalRef(...)`; `dst_end` must be the existing typed `BitRef`/`RangeRef` produced by EndpointBinder from the same `dst_ref`. Probe: literal control uses `dst_end=BitRef(top.y,2)`. |
| P2-3 (source-side) | P2 | **Fixed (stated residual).** A01/A08 both-endpoint parity uses a fanin authority; source-side exactness is a fanout projection, not covered by P222. Recorded as residual R7 and removed from closure claims; optional follow-up helper. |

Prior r2 P1-2/P1-3 were accepted closed by the re-review; no rework. All prior
r1 P2s remain addressed.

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
# chainN generator: a->c0->...->cN->y  =>  N+2 driver edges
python3 - <<'PY'
for N in (47, 48, 49):
    L=["module chain_top(input logic a, output logic y);"]
    L+= [f"  logic c{i};" for i in range(0, N+1)]
    L+= ["  assign c0 = a;"]
    L+= [f"  assign c{i} = c{i-1};" for i in range(1, N+1)]
    L+= [f"  assign y = c{N};", "endmodule"]
    open(f"/tmp/svq_p222_probe/chain{N}.sv","w").write("\n".join(L)+"\n")
    open(f"/tmp/svq_p222_probe/chain{N}.sv.f","w").write(f"chain{N}.sv\n")
# chain47=49 edges, chain48=50 edges (pass), chain49=51 edges (fail boundary)
PY
```

Probes that produced the "before" evidence (abbreviated):
```bash
run_cli.py verify claim --claim '{"type":"bit","source":"top.a[3]","target":"top.q[7]"}' -f sext2.sv --json -q
run_cli.py drivers top.y[1] -f sim/tests/fixtures/p218/mdim2.sv --depth 1 --json -q
run_cli.py loads staticsel.a -f staticsel.sv --depth 1 --json -q
run_cli.py dataflow analyze chain_top.a chain_top.y --filelist chain49.sv.f --json
run_cli.py verify consistency --filelist sim/tests/fixtures/scheduler_minimal/filelist.f --json
printf '{"op":"verify_consistency"}\n' | run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
run_cli.py paths top.a top.q --directed --bits 3,7 -f sext2.sv --json -q
run_cli.py controlflow analyze acomb2.y -f acomb2.sv --json -q
# r3 A03 contained/overlap slices (probe: current loads m.a = 0):
run_cli.py loads m.a -f mixedbit.sv --depth 1 --json -q      # must become {y,z}
run_cli.py loads 'm.a[8]' -f mixedbit.sv --depth 1 --json -q # [y[0], z]
run_cli.py loads m.a -f overlap.sv --depth 1 --json -q       # must become {y,z}
# r3 A07 symbolic range (already resolved; no retarget):
run_cli.py drivers 'top.y[3:2]' -f prange.sv --depth 1 --json -q   # exact a[5:4]
run_cli.py loads 'top.a[5:4]' -f prange.sv --depth 1 --json -q     # exact y[3:2]
run_cli.py verify claim --claim '{"type":"bit","source":"top.a[4]","target":"top.y[2]"}' -f prange.sv --json -q  # unknown
```
