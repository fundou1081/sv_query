# P215.4c — typed-first query fallback removal: explicit unknown only

> **Status**: design r1, **design-only**. No source/test/tool/PLAN/CURRENT_TODO/
> CLAIMS/INDEX edit, no commit, no push. Implementation must wait for an
> independent read-only design review that closes P0/P1.
> **Branch / base**: `opencode/p215-4c-design` at `6a5aedb7`.
> **Parent item**: P215.4 (in progress). Prerequisites P215.3.2e, P215.3.2f,
> P215.3.2g, P215.4a, P215.4b are closed.
> **Profile**: `arch_update` (multi-consumer query/verification/session semantic
> contract; tri-state unknown propagation; no graph-producer change).
> **Baseline**: P215.3.2g closure required gate 439 passed / 6 deselected +
> static gates; cache `5.22` / graph semantics `79` / snapshot `1.0` /
> authority `p215.3.2g-v1` / 21 pipeline stages; fingerprint
> `02d725af5728`. Full canonical is deferred to P215.6 per the incremental-series
> instruction. Read-only probes in §2 were run with pyslang 11.0.0 on this base.
> **Baseline contradictions observed**: P215.4a/b and P215.3.2g left query
> fallbacks that can return non-unknown answers from coarse/legacy metadata
> (see §2), and they left exactly the producer/exactness residuals that cannot
> be closed by query deletion alone (see §5). This card states the necessary
> split explicitly rather than silently re-homing them to closed items.

---

## 0. Scope decision and split

```text
P215.4c (this leaf, after design review):
  Remove query-layer legacy fallback paths and make explicit unknown the only
  fallback outcome.
  In scope:
    - query-time recompile fallback (`query/endpoint_fallback.py`)
    - missing-bit base-bus fallback (resolution + fanin/fanout/profile/verify)
    - legacy expression/string/`edge.source.op` bit mapping + virtual node
      fabrication (`query/expr_bit_mapping.py`, traversal callers)
    - coarse-source substitution as if it were an exact bit answer
    - id-string bit-suffix/name heuristics for node/precision/stats identity
    - shared query-unknown propagation into trace CLI/session/compact,
      driver_stats/precision/conflict, and claim verification
    - explicit unknown contract for legacy-snapshot guards already present and
      for stale provenance facts (consume them in trace/stats too, not just
      claims)
  Out of scope (not silently claimed closed):
    - adding typed graph producers/nodes/edges or changing graph shape
      (concat typed destinations/source segments/literal nodes, outer bridge
      metadata, positive/nested packed-member layout)
    - target-level whole-bus driver-fact resolver (whole-target override
      exposure, whole-bus chain conflict metadata)
    - snapshot v2 payload/normalization/re-save, pre-5.13 IR snapshot
      invalidation, one-time golden refresh, contract sync (P215.5)
    - full canonical / GPGPU smoke / end-to-end acceptance (P215.6)
    - 3.2f R6 graph/cleanup leftovers unless they directly block a query
      fallback deletion (see §12)

P215.4c closure consequence:
  P215.4c can close the *query fallback removal / explicit unknown* slice only.
  It must NOT mark the graph-dependent exactness residuals closed. A concrete
  follow-up is required so P215.4 parent can eventually close honestly:
    PROPOSED P215.4d (new leaf under P215.4; scheduler replan required):
      typed-first exact recovery for graph-producer / target-fact gaps:
      concat segments/literals, outer bridge metadata, positive/nested packed
      member layout, whole-target override/whole-bus-chain driver facts,
      port connection typed claims, bit-to-range concat remainder lift.
      Requires graph/cache/golden changes and must coordinate with P215.5.
  If the scheduler/user declines a new leaf, those residuals remain explicit
  registered residuals blocking P215.4 parent completion and P215.6 acceptance;
  P215.4c still closes only by converting any legacy-fallback result for them
  to explicit unknown and must not claim their exact semantics.
```

---

## 1. Task card

```text
id / profile:        P215.4c / arch_update
title:               typed-first query fallback removal: explicit unknown only
input / requirement: after P215.4a/b and P215.3.2g the graph contains typed bit
                     nodes/edges for applicable shapes and coarse edges only
                     for non-applicable shapes, but query/verification still
                     contain legacy fallback paths that derive bit/precision/
                     stats/claim answers from parent-bus substitution, legacy
                     expression strings/op metadata, virtual nodes, or
                     id-suffix heuristics. Remove those fallbacks so a query
                     consumes graph facts only: exact typed facts, or explicit
                     unknown with a structured reason; never a name/width guess,
                     never a virtual node, never a false verified/contradicted.
observed / current:  read-only probes at 6a5aedb7 (§2) show:
                     - `and_expr` (`s=a&b; y=s[3]`): `top.s[3]` reports
                       drivers `top.a/top.b` with precision `bus`,
                       coarse_fallback=true, driver_count=2, multi_driver=true;
                       claims `top.s[3] <- top.a` and `top.y <- top.a`
                       transitive verify via legacy `source.op` bit mapping.
                     - `concat_off` (`h={c,4'hA}`): `top.h[8]`/`top.h[11]` return
                       literal `1'b0`/`1'b1` with precision `bit` and
                       resolution `bit_base_fallback`; `top.h[12]` returns
                       coarse `[top.c]` with precision `bus`, from legacy
                       expression/regex mapping.
                     - `packedmd` (`logic [1:0][3:0] arr; arr[1]=x`):
                       `top.arr[1]` (a 4-bit packed element) is classified
                       precision `bit` by `_BIT_SUFFIX_RE` and claims
                       `top.arr[1] <- top.x[0]` verify.
                     - `slice_missing` (`y[7:4]=a`, query `top.y[3]`): depth-1
                       returns `[]`/resolution `bit_base_fallback`/
                       `endpoint_fallback=bus_fallback/no_bit_driver`; depth=None
                       returns empty unknown; recursive missing-bit on scalar
                       target differs from depth=1 (depth-1 `[]` vs recursive
                       parent mapping).
                     - `portbus`: bit nodes exist and typed port bits are
                       resolved; A02 instance-port claim unknown guard remains.
                     - `wire_ext`: whole `top.b` returns `[4'b1010, top.a]`
                       with dc=1/conflict possible (whole-bus chain residual).
                     - `override`: whole `top.w` returns `[top.a, top.a[3]]`,
                       explicit override `a[4]` appears only at `top.w[3]`.
                     - `missing_struct`: `top.p.b[0]` returns virtual `1'b0`
                       with dc=0 from query-side virtual constant/literal
                       mapping; `top.p.b` is empty.
                     - `bridge`: outer `top.y[4]` returns two alias facts with
                       dc=0/conflict possible; claims are unknown via layout.
expected / target:   one query semantic authority: graph facts only.
                     - exact typed/unambiguous graph bit queries keep their
                       exact drivers/loads/stats/claims (direct copies, fills,
                       typed children, explicit RTL bit/slice carriers,
                       conditional branches).
                     - when a bit query cannot be established from graph facts
                       (missing bit node, legacy expression/op/string-only
                       mapping, non-applicable coarse edge, legacy snapshot
                       provenance, unresolved member/port/layout), return
                       explicit unknown: `precision="unknown"`, structured
                       reason, empty or explicitly conservative-coarse
                       dependency list (no invented ids/nodes), claims
                       `unknown`, never verified and never contradicted.
                     - whole-bus queries keep graph-based coarse semantics;
                       no bit-mapping fallback is used for them.
                     - no query module imports/re-runs `compile_graph`;
                       no virtual `1'b0`/`1'b1` node synthesis; no id-suffix
                       bit identity; no `source.op`/expression-string bit
                       mapping; no parent-bus bit substitution; no `(1,0)`/name
                       default.
scope:               query traversal / bit mapping / provenance / driver stats
                     / precision / claim & consistency verification / trace
                     profile/lookup/impact/dataflow `--bits` surfaces where they
                     consume the same fallback; registry/JSON descriptions and
                     targeted tests; no graph producer or golden/cache change.
non-goals:           add typed concat/bridge/member/whole-target producers;
                     change graph shape/cache/graph semantics; snapshot v2 or
                     pre-4b IR re-save (P215.5); full canonical/GPGPU (P215.6);
                     edit PLAN/CURRENT_TODO/CLAIMS/INDEX; commit/push; re-open
                     closed P215.3.2e/f/g or P215.4a/b semantics beyond explicit
                     disposition in §5.
acceptance fixture:  F-1..F-18 and N-1..N-16 in §7, especially:
                     F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN,
                     F-CONCAT-UNKNOWN, F-PACKEDMD-PRECISION, F-VIRTUAL-NODE,
                     F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS,
                     F-LEGACY-SNAPSHOT-UNKNOWN, F-PORT-A02-UNKNOWN,
                     F-STATS-UNKNOWN, F-COMPACT-SESSION-PARITY, and N-*.
baseline gate:       P215.3.2g closure required gate (439 passed / 6 deselected
                     + static gates; cache 5.22 / graph 79 / snapshot 1.0;
                     fingerprint 02d725af5728). This design card is not a gate.
variant matrix:      §7 (executable fixture ideas; before/after + controls).
consumer inventory:  §8 (exact files/functions, callers, tests, contracts).
shared mechanism:    one query provenance/unknown authority over semantic graph
                     facts (semantic bit identity from node metadata; typed
                     edge/IR mapping only; tri-state exact/no-dependency/unknown
                     consumed by traversal, stats/precision and verification).
                     One reason vocabulary; no call-site special cases.
version/snapshot:    no cache/graph/snapshot version bump is assumed or required
                     by a query-only behavior change. Rationale and conditions
                     in §11; snapshot stays 1.0; P215.5 owns v2/re-save/golden.
closure dependency:  depends on closed P215.3.2e/f/g and P215.4a/b for graph
                     facts and current provenance. P215.4c cannot close residuals
                     that require producer/target-fact facts (P215.4d proposal) or
                     snapshot v2 (P215.5) or full acceptance (P215.6). See §5,
                     §12. Missing dependency -> explicit unknown, never patch.
design-review req.:  independent read-only pre-implementation design review of
                     this card + Rule Card + closure dependency; P0/P1 must be
                     closed before implementation; WIP and closure reviews
                     follow CODE_REVIEW_PROTOCOL.md.
```

---

## 2. Observed baseline probes (read-only, base `6a5aedb7`)

Commands used a temp SV file per shape and `python3 run_cli.py trace fanin
<pin>` / `verify claim ... --json --no-cache`. Key outputs:

| Fixture | Probe | Observed at `6a5aedb7` |
|---|---|---|
| `and_expr`: `wire [7:0] s; assign s=a&b; assign y=s[3];` | `trace fanin top.s[3]` | `resolution=exact`, `precision=bus`, `coarse_fallback=true`, `driver_count=2`, `multi_driver=true`, `driver_conflict=possible`, drivers `[top.a, top.b]` (from legacy `_EXPR_SAME_INDEX` op mapping; no `a[3]`/`b[3]` nodes exist) |
| same | `verify claim` `top.s[3] <- top.a` / `top.y <- top.a` transitive | **verified** |
| `concat_off`: `logic [3:0] c; logic [15:8] h; assign h={c,4'hA};` | `trace fanin top.h[8]` / `top.h[11]` | `resolution=bit_base_fallback`, `precision=bit`, `driver_count=1`, drivers `["1'b0"]`/`["1'b1"]` (legacy `_literal_bits_at` regex over expression string) |
| same | `trace fanin top.h[12]` / `top.h[15]` | `resolution=bit_base_fallback`, `precision=bus`, `coarse_fallback=true`, drivers `[top.c]` |
| `packedmd`: `logic [1:0][3:0] arr; arr[1]=x; x=m; m=4'hA;` | `trace fanin top.arr[1]` | `resolution=exact`, `precision=bit` (wrong: `arr[1]` is a 4-bit packed element), drivers `["1'b0", top.m[0], top.x[0]]`; claims `top.arr[1] <- top.x[0]` / `<- top.m[0]` transitive verified |
| `slice_missing`: `y[7:4]=a` | `trace fanin top.y[3]` depth=1 vs default | depth=1 `[]`, `precision=unknown`, `resolution=bit_base_fallback`, `endpoint_fallback={precision:bus_fallback, reason:no_bit_driver}`; default `[]`, `precision=unknown`, `resolution=bit_base_fallback`, `endpoint_fallback=None` |
| `depth_missing`: `b=a[0]; b=a[1];` | `trace fanin top.b[0]` | depth=2/default returns `[top.a[0], top.a[1]]` with conflict possible; depth=1 returns `[]`/unknown |
| `portbus`: `sub u(.a(a),.y(y))` | `trace fanin top.y[3]` / `top.u.y[3]` | exact bit nodes/drivers `[top.a[3], top.u.a[3]]` / `[top.a[3], top.u.a[3]]`; A02 instance-port claims remain unknown |
| `wire_ext`: `a=4'b1010; b=a;` | `trace fanin top.b` | `[4'b1010, top.a]`, `precision=bus`, `dc=1`, `conflict=possible` |
| `override`: `w=a; w[3]=a[4];` | `trace fanin top.w` / `top.w[3]` | whole `top.w`: `[top.a, top.a[3]]`, conflict possible; bit `top.w[3]`: `[top.a[3], top.a[4]]`, conflict possible |
| `missing_struct`: `p={x,8'h00};` | `trace fanin top.p.b[0]` | `resolution=bit_base_fallback`, `precision=bit`, drivers `["1'b0"]`, `driver_count=0`, claim unknown |
| `bridge`: `sub u_sub(.y(y[7:4]))` | `trace fanin top.y[4]` | `[top.a[0], top.u_sub.a[0]]`, `dc=0`, `conflict=possible`, claims unknown layout |
| `and_expr` / `packedmd` | graph inspection | `top.s` edges have `expr_id` IR root `And`; `bit_mapping` has no handler; `_expr_source_bits` falls into legacy `source.op` branch. `top.arr[1]` has `width=(3,0)`, `extra.ref_select="element"`, no `parent_bit_start`. |

These probes are evidence for the matrix in §7. They are not a claim that the
list of legacy paths below is complete without the §4 source inventory.

---

## 3. Semantic Rule Card

```text
Input facts:
  nodes:     TraceNode id/kind/width/parent/parent_bit_start/parent_bit_end/
             bit_range/extra(layout_source, ref_select, array_element,
             packed_member, dynamic, function_call, port_derived,
             procedural_layout).
  edges:     TraceEdge kind (DRIVER/CONNECTION/BIT_SELECT/CLOCK/RESET/...),
             precision, src_end/dst_end, source(SignalSource), expression,
             expr_id + ExpressionStore Expr, extra.resolved_driver,
             extra.typed_parent*/typed_applicability* markers, condition,
             condition_chain, assignment_id, source_location.
  graph:     SignalGraph node/edge set, expression_store, legacy snapshot
             flags (legacy_port_layout, legacy_element_layout,
             legacy_expression_layout, legacy_procedural_layout,
             legacy_typed_applicability), typed_applicability_authority.
  query:     requested signal id + optional --bits / depth / module scope;
             direction fanin/fanout; CLI / GraphSession / compact / profile /
             lookup / impact / dataflow --bits; driver_stats / precision /
             claim verification / consistency.

State axes:
  target kind        = whole bus | scalar 1-bit signal | explicit packed bit
                       node | packed slice/range node | packed multidim element
                       | unpacked array element | packed struct member | missing
                       bit node | dynamic select | generate/scope node
  node identity      = semantic metadata present (parent_bit_start/end,
                       width, layout_source/ref_select) | extractor explicit
                       RTL select node | synthesized typed child (marker) |
                       type-only unknown width/None | legacy placeholder
                       (1,0) ((1,0) may be a legitimate known 2-bit layout vs
                       legacy placeholder, P215.3.3b) | missing node
  edge provenance    = exact typed endpoint/IR (supported Expr op + matching
                       assignment provenance) | direct graph bit/scalar/CONST
                       edge | typed child marker/missing_driver | expression
                       string/op metadata only (legacy) | unsupported/default
                       (!is_target_edge) coarse edge | CONNECTION bridge |
                       BIT_SELECT structural | control edge | legacy snapshot
  mapping state      = EXACT (per-bit mapping/list) | NO_DEPENDENCY ([]) |
                       UNKNOWN (None/missing metadata/unsupported/legacy
                       string-only/legacy snapshot/unresolved member/port)
  query depth        = depth=1 | depth=N/default/None | recursive
  unknown propagation= exact result | conservative dependency list explicitly
                       marked unknown | empty explicit unknown
  snapshot state     = fresh g authority | pre-g legacy flags | pre-4b IR
                       payload | future/unknown marker

Decision table (the only mapping/unknown decision):
| # | target / graph state | input mapping state | result | claim result |
|---|---|---|---|---|
| 1 | bit/scalar node exists; direct bit/scalar/CONST edge or typed child represents it | exact graph fact | exact drivers/loads; bit precision if all exact; stats count exact assignments | verified/contradicted allowed from exact graph facts |
| 2 | bit node exists; direct typed IR/endpoint mapping found | EXACT / NO_DEPENDENCY | exact mapped ids; no fabricated ids outside graph; NO_DEPENDENCY contributes nothing | verified/contradicted allowed |
| 3 | bit node exists; only coarse edge or legacy `source.op`/expression string/unsupported IR op | UNKNOWN | explicit unknown: precision=unknown; conservative graph nodes allowed only as explicitly unknown dependencies (never virtual/bit-id nodes); conflict/stat fields conservative, not proof | **unknown only**; never verified or contradicted |
| 4 | bit node missing (`x[i]` not in graph), base bus exists or not | UNKNOWN | explicit unknown: resolution status explicit-unknown bit marker; drivers/loads empty; **no parent-bus traversal/mapping**; precision=unknown | unknown (not not_found/contradicted) |
| 5 | whole bus/slice/member/unpacked element query | graph edges cover target | bus-level graph traversal (coarse edge is a valid whole-target fact); precision=bus unless unknown layout/dynamic/legacy | structural/driver claims use whole-target graph facts; no bit mapping |
| 6 | direct typed literal/fill child (`1'b0`/`1'b1` real CONST node) | EXACT graph fact | exact bit value; stats count 1 assignment identity; no virtual synthesis | verified for real typed edge; fill is semantic |
| 7 | non-applicable coarse shape (whole-multidim, element-only, concat, cast/unary, dynamic, missing_driver, task-formal, unknown width) | coarse only / UNKNOWN | whole query coarse bus; bit query explicit unknown (no fabricated bits) | unknown for bit claims; no false verified |
| 8 | packed member parent mapping proven nonparticipating | NO_DEPENDENCY | parent source excluded; true member source preserved; proven absence may be contradicted | proven contradicted allowed only when mapping is proven False |
| 9 | packed member mapping undecidable (unknown function/operator/layout) | UNKNOWN | conservative parent drivers may remain only with precision=unknown; no false exact conflict/claim | unknown; never verified/contradicted |
| 10 | legacy snapshot fact family flag is true | UNKNOWN for that family | trace/profile/stats/claims explicit unknown; never precise from stale layout | unknown regardless of edge markers |
| 11 | port typed A02 instance connection unresolved | UNKNOWN (coarse CONNECTION) | bit claim/path across instance port unknown; not inflated | unknown; retain explicit guard |
| 12 | dynamic/function/runtime system call | UNKNOWN | precision=unknown; no bit mapping guess | unknown where deciding fact is opaque |
| 13 | name ends `[N]` but node metadata is element/wide/non-bit | not a bit query | semantic metadata decides; e.g. packed multidim element is bus/element, never bit precision | no bit-level verified claim |
| 14 | `resolution` missing bit / legacy fallback metadata requested | explicit unknown marker | consistent across CLI/session/compact/impact/profile | same status everywhere (parity) |

Unknown / missing propagation:
  required fact missing -> explicit unknown reason from one vocabulary:
    bit_node_missing | legacy_expression_mapping | unsupported_expression_mapping
    | coarse_non_applicable_edge | legacy_snapshot_<family>
    | port_connection_unresolved | packed_member_unknown_mapping
    | missing_driver_contract | task_formal_unmodeled | no_resolved_driver
    | unknown_layout | dynamic_index | function_call | runtime_system_call
  A bit query with UNKNOWN mapping:
    - precision = "unknown" (never "bit"/"bus" with coarse_fallback=false)
    - must carry structured unknown reason (additive query_unknown object or
      equivalent single shared field; compact/session/profile projections carry
      the same state; see Q1)
    - drivers/loads contain only real graph node ids (no `_node_any` virtual
      `1'b0`/`1'b1`, no `f"{base}[i]"` fabricated ids); conservative coarse
      dependencies, if kept for visibility, are explicitly marked by the
      unknown state and never counted/claimed as exact
    - claims are status=unknown; never verified and never contradicted
    - coincidence/conflict metadata is not an exact proof (precision unknown
      must gate conflict interpretation; no false verified)
  missing bit node: resolution status is an explicit-unknown bit marker; no
    parent-bus traversal, no base-node profile substitution, no parent stats.
  legacy snapshot: guard is shared by trace/profile/stats/claims (not claim-only).
  known-proven absence (NO_DEPENDENCY, nonparticipation False, direct edge
    absent for an exact node) may yield contradicted/[]; UNKNOWN never yields
    contradicted.

Producer preconditions (query may rely only on these):
  P-1 semantic node identity: node exists with metadata; bit identity =
      width==1 with parent_bit_start==parent_bit_end, or semantic single-bit
      range metadata; no id-suffix/name inference. Missing metadata -> unknown.
  P-2 typed edge mapping: direct graph bit/scalar/CONST edge or edge with
      accepted ExpressionStore IR + matching assignment provenance (expr_id and
      _edge_has_provenance); otherwise unknown. Expression string/`source.op`
      alone is not a producer fact for query bit mapping.
  P-3 typed child provenance: `typed_parent*`/`typed_applicability_*` markers
      and source/dst nodes establish materialized bit identity; `missing_driver`
      on synthesized children is not itself unknown when the typed plan/edge and
      node layout are known (P215.4a scalar fill verified).
  P-4 whole-target graph facts: graph DRIVER/CONNECTION edges define whole
      bus/slice answers; no bit projection applied when target is not a bit.
  P-5 legacy snapshot flags are authoritative UNKNOWN facts for their family
      unless snapshot authority is fresh.
  P-6 no graph mutation, no query-time compile_graph, no new graph producer.

Invariants:
  I1  No query module imports or calls `endpoint_compiler.compile_graph`
      (or `apply_endpoint_graph`) after P215.4c.
  I2  No virtual TraceNode is fabricated in query code; every driver/load id
      returned exists in the graph (or the result is explicit unknown).
  I3  No legacy expression-string bit mapping (`_literal_bits_at`,
      `_concat_items`, `_direct_copy_op`, source.op op tables) remains on any
      live query path.
  I4  No missing-bit query substitutes the parent bus, parent drivers, parent
      loads, or parent stats; depth=1 and recursive/default agree on explicit
      unknown for the same missing node.
  I5  Semantic bit identity/precision comes from node/edge metadata, never from
      `_BIT_SUFFIX_RE` / id-suffix regex or `"[" in id` heuristics.
  I6  Every UNKNOWN bit query forces precision=unknown and claim status unknown
      across CLI, JSON compact, GraphSession/session ops, profile, consistency;
      no false verified/contradicted.
  I7  Exact typed rows (direct copies, fills, typed literal/repeat, explicit
      RTL bits/slices, conditional branches, port typed direct bits that are
      proven) keep their existing exact drivers/stats/claims; controls must
      fail if the fix removes them.
  I8  Legacy snapshot guards apply to trace/profile/stats as well as claims.
  I9  Real conflicts stay reported; proven nonparticipation/NO_DEPENDENCY may
      still be contradicted; UNKNOWN must not be collapsed to either.
  I10 No graph/cache/golden delta is introduced by P215.4c; no snapshot v2.

Forbidden patterns:
  F1  Keep `endpoint_fallback.py`/`compile_graph` behind a flag or fallback
      "for stale graphs"; or re-run endpoint compiler at query time under a new
      name.
  F2  Add a call-site special case for one shape (e.g., only suppress
      concat, only fix `top.arr[1]`, only fix depth=1) instead of one shared
      semantic identity/mapping/unknown resolver.
  F3  Reintroduce `(1,0)`/`(0,0)`/name/width default, `"[" in id`/suffix regex,
      or `"Expression("`/literal-prefix text checks as semantic evidence.
  F4  Keep virtual `1'b0`/`1'b1` nodes or fabricated `base[bit]` ids as if they
      were graph nodes.
  F5  Convert UNKNOWN into coarse bus answer with `coarse_fallback=false`, or
      convert UNKNOWN into contradicted/verified claims.
  F6  Add new graph nodes/edges/cache version/snapshot version/golden refresh in
      P215.4c to hide a missing producer; route to P215.4d/P215.5.
  F7  Delete explicit-unknown guards (legacy snapshot flags, port A02 guard,
      width-None layout guard, packed-member unknown guard) to make tests pass.
  F8  Refresh golden/baseline, skip/xfail, or suppress the warning instead of
      enumerating changed expected values.
  F9  Claim exact concat/bridge/member/whole-target semantics or close P215.4
      parent while §5/§12 residuals have no owner.
  F10 Duplicate semantic bit identity in CLI and session (`query_precision`,
      `_resolve`, `resolve_signal`, `_bit_index_of`) instead of one shared helper.
```

---

## 4. Exhaustive remaining query legacy fallback inventory (after 4a/4b + 3.2g)

Classification legend:

```text
LEG-PRODUCER   query-time re-derivation/second producer or virtual fabrication
LEG-MAP        legacy expression/string/source-op mapping not backed by typed IR
LEG-FALLBACK   missing-bit/parent-bus/coarse substitution presented as answer
LEG-HEURISTIC  id-suffix/name/width string classification used as semantic fact
EXPL-UNKNOWN   legitimate explicit-unknown guard (retain, possibly share reason)
RETAIN-FACT    graph/structure fact or semantic resolver, not a fallback
RESIDUAL       non-fallback exactness gap (see §5/§12; do not claim closed)
```

### 4.1 Query-time recompile fallback (LEG-PRODUCER)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace/core/query/endpoint_fallback.py:1-113` | imported by `signal.py:10`; `fallback_drivers` called at `signal.py:246-250` when `trace_fanin` returns empty; `fallback_loads` at `signal.py:206-210` when `trace_fanout` empty; `signal.py:133-146` computes `_orig_bit`/query id; `fallback_*` require `orig_bit is not None`, depth=1 (`:84-85`,`:102-103`) | `_typed_mappings:24-35` calls `compile_graph(graph:464)` at query time; `typed_bit_drivers/loads:47-60` return mapped source/destination nodes; `ambiguous_bit:63-65` returns `EndpointFallback("bus_fallback","no_bit_driver")`; sets `last_endpoint_fallback` (`signal.py:47`,`unified_tracer.py:1285-1287`), surfaced as `endpoint_fallback` (`trace.py:442-445`,`574-575`) | **DELETE** module and query-time `compile_graph` import/callers. Replace empty-result path with shared explicit-unknown state (`query_unknown`, reason `bit_node_missing`/`unsupported_expression_mapping` etc); keep `compile_graph` only as compiler test API (no production query caller). Adapt `test_p213_4_endpoint_fallback.py` to assert no query-time recompile and explicit unknown. |

### 4.2 Missing-bit / parent-bus / dynamic-redirect fallback (LEG-FALLBACK)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace/core/query/signal_traversal.py:270-285` `_trace_missing_node` | target `signal_id` not in graph; non-`:` and `_bit_in_bus_range` true; called from `_trace_drivers_recursive:136-139` | recurses into base bus (`signal_id.rsplit("[",1)[0]`) with `bit_filter=bit` | **DELETE** parent recursion; missing bit target -> explicit unknown (no parent traversal). Keep early return for part-select `:` (empty/unknown, existing locked truth). |
| `signal_traversal.py:1060-1075` `_lift_missing_bit` | `trace_fanout` (`signal.py:134`) bit id not in graph, no `:`, matches `^(.*)\[\d+\]$`, base in graph | returns base bus id; fanout then reads bus loads | **DELETE**; missing bit fanout -> explicit unknown (no base redirect). |
| `signal_traversal.py:1100-1122` `_load_bus_fallback` | `trace_fanout` (`signal.py:145`) bit node exists but has no data out; parent has successors | switches query target to parent bus | **DELETE** parent substitution; bit node with no loads returns empty exact? If node exists and has no loads, exact empty is a known fact (no load), not unknown; do not redirect to parent bus. |
| `signal_traversal.py:1091-1098` `_dynamic_element_fallback` + `_dynamic_children:1083-1089` | `trace_fanout` (`signal.py:146`) base array no data out; child with `extra.dynamic` or `"[" in child` has data out | switches query to a dynamic element child | **DELETE** redirect/name heuristic; base query stays base; dynamic child query uses explicit unknown/dynamic marker. |
| `signal.py:134-146` fanout pipeline | composes `_lift_missing_bit`, `_packed_top_bit`, `_load_bus_fallback`, `_dynamic_element_fallback`; `trace_fanin:232-250` fallback_drivers | parent/aggregate redirect before traversal; fallback recompile after empty | **REPLACE** with semantic target resolution + explicit unknown state; no redirect. |
| `signal_traversal.py:472-512` `_packed_parent_step` / `_packed_top_bit` | packed member bit query (`trace_fanin:169-179`, fanout `signal.py:140-141`, `_maybe_lift_to_parent_bus:430-439`, loads `1192-1209`,`1331-1367`) | maps member bit to parent aggregate bit; uses metadata then `_bit_index_of` regex fallback (`:497`) | **RETAIN metadata-only** member mapping for existing member nodes (participation/known parent); remove regex fallback; missing bit node must return unknown before this step; if parent mapping unknown -> explicit unknown. |
| `trace_common.py:802-818` `resolve_signal` | requested id not in nodes, regex `^(.*)(\[[^\]]+\])$`, recurses base; `:811-818` returns `{ok:true,status:"bit_base_fallback",resolved:candidate,bit_fallback:true}` | caller (`trace.py:617-626`) treats as found, then traversal falls back internally | **KEEP identity parsing only** (it is query input shape), but return explicit-unknown bit status and do **not** resolve to parent/traverse parent. Update consumers/tests; no base answer. |
| `trace/core/query/session_ops.py:54-69` `_resolve` | session verify/consistency: id missing, `"[" in signal`, unique base match -> `(base, "bit_base_fallback")` | session claims/consistency treat as explicit unknown already (`verification.py:429-440`: unknown; `session_ops.py:135-139`: signal_error unknown) | **RETAIN explicit-unknown behavior**, align status/reason vocabulary; no base node substitution. |
| `cli/core/semantic/trace_profile.py:321-324` `_profile_signal` | resolved node None and status `bit_base_fallback` -> replaces `node_id` with `res.get("base")` | profiles base bus and synthesizes `bit` metadata (`select/offset`) | **DELETE** base substitution; missing bit profile must be explicit unknown/error shape (no fake bit metadata). |
| `cli/core/semantic/trace.py:549`, `_COMPACT_ROW:669` | `bit_fallback = res.status == "bit_base_fallback"` | surfaces bit_fallback true with old wording "answer uses parent bus" in registry `_registry.py:456-459`; compact keeps it | **UPDATE semantics** to "bit node missing; explicit unknown, no parent-bus answer"; update registry/JSON docs; keep compact parity. |
| `trace/core/query/verification.py:429-440,504-506,610-615` | driver/path/bit verify resolves via injected resolver; if either endpoint status `bit_base_fallback` -> unknown "bit node missing; only parent bus exists" | unknown claim | **RETAIN explicit-unknown verdict**; update reason/status if Q1 rename; ensure no fallback path bypasses it. |
| `cli/core/semantic/verify.py:139-149` consistency signal check | `resolve_signal` status bit_base_fallback sets `resolution_error` -> unknown coverage | unknown consistency | **RETAIN/UPDATE** status vocabulary; no fallback deletion needed. |
| `session_ops.py:130-140` `_consistency_signal_target` | same resolution status -> signal_error | unknown consistency | **RETAIN/UPDATE**; add shared unknown guard. |
| `cli/core/semantic/_bit_args.py:104-146` `normalize_endpoint` | paths/dataflow/impact `--bits`: bit node missing but base exists -> `kind=bit_fallback`/`range_fallback`, `coarse_fallback=true`, resolved=base; if base missing -> `bit_unknown`/`range_unknown` | returns base bus with coarse flag; base missing already explicit unknown | **CONVERT or explicitly split (Q3)**: preferred P215.4c converts missing bit/range node to `precision=unknown`, `kind=bit_unknown`/`range_unknown`, `coarse_fallback=false`; no base substitution. If scope review defers, register explicit residual owner (P215.4d/P215.6) — do not leave unowned. |
| `cli/core/semantic/trace_lookup.py:89-124` `_lookup` | exact/alias miss, regex suffix, base in graph/alias -> `resolution="bit_parent"`, `bit_suffix`, `canonical=base` | waveform lookup maps missing bit path to base canonical + explicit `bit_parent`/`bit_suffix` metadata | **RETAIN as identity lookup only** (no driver/load/claim fact); document it is not semantic bit provenance; do not feed resolved base into fanin/verify as if bit. |

### 4.3 Legacy expression/string/source-op bit mapping and virtual nodes (LEG-MAP / LEG-PRODUCER)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace/core/query/expr_bit_mapping.py:228-265` `_literal_bits_at` | called `signal_traversal.py:182-189` (recursive) and `:917-922` (depth-1) when `bit_filter` not None; regex `\{...\}`/`[&|^]` on `edge.expression`, `_concat_items`, `parse_const_token` | returns constant bit ids (`1'b0`/`1'b1`) for concat/bitwise expressions even when no graph node exists | **DELETE** expression-string extraction and its calls; typed CONST direct edges/IR only. Missing mapping -> explicit unknown. |
| `expr_bit_mapping.py:267-277` `_node_any` | everywhere traversal resolves mapped ids (`signal_traversal.py:186,650,664,720,946,961,994,1006,1206,1301,1349`) | returns graph node or fabricates virtual `1'b0`/`1'b1` TraceNode with width `(0,0)` | **DELETE virtual synthesis**; return only real graph nodes. If id not in graph -> missing dependency/unknown (never fabricate). |
| `expr_bit_mapping.py:279-296` `_const_node_bits` | `_expr_source_bits:642` constant source mapping; falls back to parsing `node.id`/`node.name` strings | recovers `(value,width,signed)` from expression or node id string | **REPLACE** with graph CONST node facts where needed for direct literal edges; delete expression/node-id parsing fallback; direct edge source CONST node is already the exact driver. |
| `expr_bit_mapping.py:298-348` `_concat_items` | `_expr_source_bits:666,728`, `_expr_dst_bits:806,857`, `_literal_bits_at:248` | regex-parses `{a, b[3:0], ...}` from `edge.expression` string; uses `dst_id.rsplit(".",1)[0]` name heuristic and `edge.src` fallback (`:326-330`) | **DELETE** string parser. Typed IR `Concat` path (`bit_mapping._res_concat`/`_in_concat`) is the only concat mapping; missing IR/unresolved segment -> explicit unknown. |
| `expr_bit_mapping.py:350-361` `_direct_copy_op` | called `_copy_source_bounds:379`, `_expr_source_bits:653`, `_expr_dst_bits:783` | returns `DirectCopy` when `edge.expression == edge.src short name` (string equality) | **DELETE** string equality fallback. Direct graph edges/typed endpoints/resolved_driver are facts; missing provenance -> unknown. |
| `expr_bit_mapping.py:442-468` `_edge_expression_ir` | `_expr_source_bits:617`, `_expr_dst_bits:762`; rejects ops outside Shift/Slice/Cast/Ternary/Concat, no expr_id/store, missing own provenance, array endpoints | returns typed IR only for accepted ops; other ops fall through to legacy branch | **RETAIN accepted typed IR path** (graph fact); delete legacy fallthrough below (see `_expr_source_bits`/`_expr_dst_bits`). Note: extending IR handlers to legacy op set (And/Add etc) is **not** in P215.4c; see Q2 — recommended keep explicit unknown. |
| `expr_bit_mapping.py:595-741` `_expr_source_bits` legacy branches | IR branch `:617-632` returns None on unsupported IR (`:623`); then `:634-741`: const-from-string `:641-647`, `src_info.op` string tables `:649-658`, `_concat_items` `:665-685`, `_EXPR_SAME_INDEX` (`_same_index_source_bit`) `:687-703`, `_EXPR_PREFIX` `:705-709`, `_EXPR_SHIFT` `:711-719`, `Slice` `:721-725`, `Concat` `:727-739`; calls from `signal_traversal.py:641,710,990` | map to `base[bit]` ids from legacy `SignalSource.op`/expression text; may fabricate ids not in graph; returns None for unknown op | **DELETE all non-IR legacy branches**; keep/refactor typed IR branch using shared semantic bit identity/offset; return `None` -> explicit unknown. Also remove `_EXPR_SAME_INDEX/_PREFIX/_SHIFT` tables (`:159-176`), `_same_index_source_bit:478-494`, `_bit_base:178-186` regex (replace with parent metadata), `_concat_items` etc. |
| `expr_bit_mapping.py:743-873` `_expr_dst_bits` legacy branches | called `signal_traversal.py:1168,1200,1293,1341`; `:752`/`:790` `if "[" in dst_id: return None`; `:778-873` legacy op/concat same-index/shift/slice flows | maps of source bit to `dst_id[bit]` strings from source.op/expression; may fabricate ids | **DELETE legacy branches and `"[" in dst_id` heuristic**; retain typed IR branch (`:762-776`) with semantic dst node check; unknown -> None/explicit unknown. |
| `expr_bit_mapping.py:39-152` source bounds/sign helpers | used by copy mapping/packed member participation and IR path | uses node metadata first; falls back to `src_info.bit_start/bit_end` and width defaults (`fallback_width`), `_node_sign_bit`; `_selected_source_bounds:52-65` legacy source metadata | **RETAIN semantic metadata path**; audit `fallback_width`/`src_info` legacy fallback: if layout missing -> explicit unknown (return None) rather than default width; no `(1,0)`/width guess. |
| `expr_bit_mapping.py:188-226` `_slice_is_ascending`, `_dst_ir_bit`, `_target_lsb_offset` | used IR bit mapping and literal mapping | parses `bit_range` regex fallback; uses `_rel_bit` regex | **RETAIN metadata fields**, replace regex/`_rel_bit` with shared semantic offset helper; missing metadata -> None/unknown. |
| `expr_bit_mapping.py:904-963` packed member participation/unknown | `_member_source_scan` calls `_expr_source_bits` per bit; `packed_member_source_participates:918-938`; `packed_member_has_unknown_parent_mapping:954-963`; callers `signal_traversal.py:394-405`, `verification.py:404`, `trace.py:521`, `trace_common.py:428` | True/False/None tri-state; None keeps conservative drivers and precision/claims unknown | **RETAIN tri-state** (P215.4b explicit-unknown pattern); after legacy mapping deletion `None` becomes more common and must propagate unknown; never collapse None to True/False or drop unknown marker. |
| `signal.py:254-265,409-438` expression text fallback (`_driver_full_expression`, `_resolve_expr_recursive`) | `trace_fanin_detailed` DriverInfo expression; checks `node.id.startswith("4'b"/"1'b")`, `"Expression(" in expr`, `expr == src`, digit prefixes | pretty text fallback, not driver identity; can loop/guess expression text | **CLASSIFY secondary**; retain display only if it cannot affect drivers/claims/stats; if it influences identity/evidence, convert to `edge.expression`/IR only or explicit unknown. Record as P2 cleanup in implementation if unchanged. |
| `signal.py:267-287` `_driver_fallback_meta` / `_driver_detail_metadata` | `trace_fanin_detailed` when `graph.get_edge(node.id, signal_id)` is None (e.g., transitive/bit source) | picks first predecessor DRIVER edge for condition/clock/assign_type metadata | **RETAIN as provenance metadata fallback only** if not claiming edge-specific fact; preferably resolve via shared edge/assignment identity and mark condition unknown if ambiguous; no effect on driver set/claims. |
| `signal.py:49-59` `_confidence` | `SignalChain`/`DriverChain` confidence | `if "[" in signal_id and ...` string heuristic | **REPLACE** with semantic node metadata/precision; no name heuristic. |

### 4.4 Coarse-source substitution / unknown-as-answer paths (LEG-FALLBACK)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `signal_traversal.py:631-653` `_direct_source_plan` | every direct DRIVER edge in `_trace_direct_driver_edge:658` and `_find_drivers:954`; `bit_filter` not None | `<mapped>` ids; `fallback` when mapping None or mapped id missing; `none` for fill | **REPLACE**: EXACT/NO_DEPENDENCY/UNKNOWN; on UNKNOWN emit unknown state; do not turn missing mapped bits/unsupported op into exact coarse source. Direct graph bit/scalar/CONST source is P-2 exact fact, not fallback. |
| `signal_traversal.py:655-675` `_trace_direct_driver_edge` | recursive direct DRIVER edge handling | appends mapped ids; if plan fallback appends `src` coarse node and recurses | **UPDATE**: exact mapped/typed direct -> append; UNKNOWN -> record unknown reason; conservative dependency only if explicitly unknown, never precision bit/verified. |
| `signal_traversal.py:677-739` `_trace_parent_bit_drivers` | after bit node has own driver (`:246-248`); candidates from `bit_driver_candidates` parent/slice; `:703` `"[" in psrc and ":" in psrc` heuristic; `:710` `_expr_source_bits`; `:731-739` appends coarse `psrc` on missing/not handled | adds parent-bus/overlapping-slice drivers mapped by legacy expression; coarse fallback appends parent source | **UPDATE**: keep semantic parent/slice candidates; remove string check; UNKNOWN mapping -> unknown state, no fabricated bit ids; no silent coarse append as exact. |
| `signal_traversal.py:905-1015` `_find_drivers` depth-1 | direct drivers for depth=1; `:965-969` appends coarse `src` on plan fallback; `:982-1005` overlapping slice/parent candidates; `:988` `"[" in psrc and ":" in psrc`; `:1001-1005` else append psrc; `:1006-1014` dangling alias retry `_collect_all_drivers(max_depth=2)` | depth-1 mirrors recursive mapping, with legacy coarse fallback; dangling full-range alias triggers depth-2 retry | **UPDATE** with shared resolver/unknown state; remove string heuristic; retry only for structural dangling alias if retained as RETAIN-FACT (depth semantics: depth=1 should not silently become depth=2; document/adapt test). |
| `signal_traversal.py:1135-1213` `_find_loads` | depth=1 fanout; `:1166-1184` `_expr_dst_bits` mapping; if mapped empty/no existing -> appends `succ`; `:1192-1209` parent bus expr loads via `_expr_dst_bits` | maps bit source to dst bit or falls back to coarse `succ`/parent load | **UPDATE**: typed/IR only; UNKNOWN -> explicit unknown state; no fabricated dst bit ids or silent coarse answer. |
| `signal_traversal.py:1240-1368` `_trace_loads_recursive` | recursive fanout; `:1291-1322` `_expr_dst_bits` + coarse `dst` fallback on missing; `:1331-1367` parent expr loads | same legacy mapping/fallback at depth>1 | **UPDATE** same shared behavior as `_find_loads`; depth parity with depth=1. |
| `signal_traversal.py:407-462` `_maybe_lift_to_parent_bus` | bit leaf without driver/connection and optional packed member | lifts to declared parent bus / legacy successor fallback (`_legacy_parent_bus_target:368-392`); packed unknown parent step | **DELETE legacy successor fallback** (`_legacy_parent_bus_target` + `:392`); retain semantic parent metadata lift for known member/bit nodes only where parent participation/provenance is established; if parent mapping unknown -> unknown. |
| `signal_traversal.py:514-535` `_rel_bit` | relative bit offset across expression mapping/fanout/IR | `node_width==1`/`parent_bit_start` metadata; regex `[hi:lo]$` / `[N]$` fallback | **REPLACE** with semantic offset helper (metadata only); missing metadata -> None/unknown. |
| `signal_traversal.py:577-608` `_bit_index_of` / `_bit_in_range` | used widely for bit_filter/range/expand/lift | metadata if present; else `re.search(r"\[(\d+)\]$")` and `\[(\d+)(?::(\d+))?\]$`; `_bit_in_range` returns True when cannot determine (`:597-608`) | **REPLACE** with semantic node metadata; missing metadata -> None/unknown (not conservative True); no id parsing for absent nodes (missing node handled by explicit unknown target resolution). |
| `bit_drivers.py:129-138` `_parent_candidates` + `expr_bit_mapping.copy_source_covers_bit:397-419` | per-bit driver candidates; stats `_parent_edge_counts:415-437`; packed member participation | `copy_source_covers_bit is False` skip; `None` (unknown copy/expr) conservatively included; stats `covered is not False` -> True | **RETAIN tri-state but propagate UNKNOWN**: False excludes; True includes; None includes only with unknown reason/precision/claims unknown (not silently exact). |
| `bit_drivers.py:53-68` `_covers_bit` | overlapping slice coverage | metadata; else edge selected range; no ranges -> False (coverage unknown not fabricated) | **RETAIN explicit-unknown-safe** (False = cannot establish coverage, not sibling leak); maybe distinguish `unknown` reason for visibility. |
| `bit_drivers.py:102-121` `_materialized_at_bit` | candidate de-dup; `assignment_identity:82-91` | typed-child marker or same assignment identity; unknown identity None -> False | **RETAIN**; no fallback producer. |
| `signal_traversal.py:295-324` `_expand_bit_children` / `_is_bit_child_node` | parent bus has no driver; `_trace_drivers_recursive:160-163` | aggregates child bit drivers; parent metadata `parent==signal`, else prefix `signal_id + "["` fallback | **RETAIN aggregation of real typed children** (graph fact); **DELETE prefix name fallback**; unresolved metadata child -> not silently aggregated/unknown. Adapt `test_p197_9_bit_heuristics.py`. |
| `trace_common.py:414-650` driver_stats & `_BIT_SUFFIX_RE` | `trace.py:507-508`, `resolve_node_id:344-388`, `_stats_nodes:391-401`, `_target_physical_bit:404-412`, `_driver_sets:512-519`, `_bit_driver_sets:556-602`, `_legacy_driver_sets:604-636` | bit-node detection via `parent_bit_start` **or** `_BIT_SUFFIX_RE`; missing bit root falls back to base (`resolve_node_id:379-388`); `_legacy_driver_sets` source-id accounting; `_without_covered_bits` drops child covered by parent | **UPDATE**: semantic bit identity only; missing bit root -> no parent stats (return 0/unknown state); keep whole-target change for known targets; rename/document `_legacy_driver_sets` as whole-target accounting (non-fallback); fix packed-multidim precision; resolve whole-target override residual separately (P215.4d) — do not claim closed. |
| `trace_common.py:317-341` `query_precision` | `trace.py:508`; `_BIT_SUFFIX_RE` on query string; uses item node precision | bit query all bit -> bit; mixed bus/constant -> bus + `coarse_fallback=true`; empty -> unknown | **UPDATE**: shared unknown state overrides (UNKNOWN -> precision unknown, structured reason); semantic target kind from graph node metadata, not regex; exact bit mixed stays bit; coarse whole query stays bus. |
| `trace_common.py:274-303` `node_precision` | `_node_to_dict:1145`; all trace output | array_element -> bus; dynamic/function/runtime -> unknown; regex `1'b`/const width / `_BIT_SUFFIX_RE` or width 1 -> bit; else bus | **UPDATE**: semantic node/const classification; `arr[1]` width 4 -> bus, not bit; constants use CONST token semantics; no suffix heuristic. |
| `trace_common.py:780-841` `resolve_signal` bit_base_fallback | query id resolution; CLI/session/profile/verify | missing bit returns `ok=true,status=bit_base_fallback,resolved=candidate,bit_fallback=true` | **KEEP status/identity contract but explicit-unknown only**; no base traversal; Q1 rename; update registry/tests. |
| `trace_common.py:1038-1120` condition path fallback `_direct_paths` | `attach_edge_conditions` when path enumeration fails/empty | direct edge conditions | **RETAIN-FACT** (condition text only; not driver/bit fallback); add unknown reason if no condition evidence (already `condition_status=unknown`). |
| `trace_common.py:1093-1120` `attach_edge_conditions` etc | after trace items | conditions for conservative items | **RETAIN**, but unknown bit rows may have no condition path -> condition_status unknown (already tri-state). |
| `signal.py:206-210` / `246-250` fallback calls | empty fanout/fanin | `fallback_loads`/`fallback_drivers` recompile | **DELETE** fallback calls; set explicit unknown reason when bit query empty for unknown reason vs exact empty no-load/no-driver? Need distinguish: existing bit node with no drivers is known empty (not unknown); missing bit node/unsupported mapping is unknown. Shared resolver supplies state. |

### 4.5 Id-string/name/width heuristics (LEG-HEURISTIC)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace_common.py:210-214` `_BIT_SUFFIX_RE`, `_CONST_WIDTH_RE`, `_DYNAMIC_INDEX_RE` | imported through `node_precision`, `is_dynamic_index`, `query_precision`, `resolve_node_id`, `_stats_nodes`, `_target_physical_bit`; dynamic detection uses regex on edge expression/id | classifies node id suffixes/constant text/dynamic index by string | **DELETE `_BIT_SUFFIX_RE` from semantic bit decision**; keep constant token parsing via canonical CONST (if needed) or semantic node width; dynamic index remains explicit semantic unknown if expression regex is only available? `node_is_dynamic` has `extra.dynamic` flag; prefer semantic flag and keep regex only as documented dynamic-query input heuristic if no semantic flag (register). |
| `trace_common.py:344-388` `resolve_node_id` | `trace.py:452` root for conditions/stats; `_driver_sets` etc | bit node parent fallback; `"[" in signal_id` -> `rsplit("[",1)[0]` base if in graph; dynamic parent fallback | **REPLACE** semantic root: node exists -> node; missing bit -> None/unknown (no base fallback); dynamic parent only with semantic `parent.extra.dynamic` (currently keeps parent explicit unknown). |
| `trace_common.py:391-412` `_stats_nodes`/`_target_physical_bit` | driver_stats bit stats | bit-node detection via `parent_bit_start` or regex; physical bit via metadata or regex | **REPLACE** semantic bit identity; missing metadata -> no bit stats/unknown. |
| `signal_traversal.py:254-268` `_bit_in_bus_range` | `_trace_missing_node:280` | `":"`/`"["` string parse; base `rsplit`; width pair fallback unknown/placeholder -> True | **DELETE** (no missing-node base fallback); if kept for query-input validation, no semantic answer. |
| `signal_traversal.py:316-324` `_is_bit_child_node` | `_expand_bit_children:310` | parent metadata or prefix `signal_id + "["` + `]` fallback | **DELETE prefix fallback**; semantic parent/range metadata only. |
| `signal_traversal.py:368-392` `_legacy_parent_bus_target` / `_parent_bus_target` | `_maybe_lift_to_parent_bus:452` | scans BIT_SELECT successors if node.parent missing; returns first liftable kind | **DELETE legacy successor fallback**; node.parent metadata only; missing -> no lift/unknown. |
| `signal_traversal.py:596-608` `_bit_in_range` | BIT_SELECT filtering / expansion | metadata; regex fallback; returns True when undecidable | **REPLACE** metadata; unknown -> no exact contribution/unknown reason (never conservative True for exact inclusion). |
| `signal_traversal.py:849` `_handle_wire_source` | CONNECTION wire traversal | `src.rsplit("[",1)[0]` heuristics find port bus parent | **RETAIN structural connection traversal** or classify as secondary heuristic; not bit/unknown mapping fallback; do not use for semantic bit decisions. |
| `signal.py:49-59` `_confidence` | trace confidence | `"[" in signal_id` coarse-driver heuristic | **REPLACE** with semantic node precision; no string heuristic. |
| `query/consistency.py:15-21` `_is_bit_like` | reciprocity exclusion | `parent`/`bit_range` or regex `\[[^\]]+\]$` on id | **REPLACE** with semantic node metadata; otherwise bit-like element may be excluded as bit (arr[1] etc). |
| `query/consistency.py:143` note | reciprocity coverage text | "bit/slice nodes use parent-bus fallback" | **UPDATE text** after fallback removal; no claim of parent-bus fallback. |
| `query/consistency.py:201-218` `_bit_range_mismatch` | consistency check | regex parses node.bit_range `[hi:lo]` metadata field | **RETAIN** semantic metadata parse (not name guess); optionally shared parser. |
| `trace/core/query/bit_drivers.py:194-206` `conditional_branch_key` | docstring mentions legacy expander | grouping conditional branches for stats; still valid for typed conditional arms | **UPDATE comment**; retain grouping (needed for typed conditional arms). |
| `query/query/frontier.py:24-27` `_owner` | frontier probe suggestions | `"[" in base` split owner | **CLASSIFY secondary**: frontier structural hint only; not semantic driver/claim fact; can stay or move to metadata; not P0/P1. |
| `cli/core/semantic/dataflow.py:266` / `paths.py:111` | `--bits` coarse fallback propagation | coarse_fallback from `_bit_args` | Follows `_bit_args` decision (Q3); mark unknown if converted. |
| `trace_common.py:1221-1223` etc | no index regex in comments? | — | no action. |

### 4.6 Legitimate explicit-unknown guards (EXPL-UNKNOWN, retain/share)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `query/verification.py:85-180` `_legacy_port_claim_unknown`, `_legacy_element_claim_unknown`, `_legacy_expression_claim_unknown`, `_legacy_procedural_claim_unknown`, `_legacy_typed_applicability_claim_unknown` | stale snapshot fact-family flags; called by provenance/layout guards `:183-239`; `verify_driver`/`verify_bit`/`verify_path` | forces claim `unknown` (explicit unknown), never verified | **RETAIN**; extend same flags to trace/profile/stats precision/unknown state (P215.3.2e P2-F says projection/stats ownership P215.4); P215.5 may move to loader/v2. |
| `verification.py:193-239` `_node_layout_unknown`, `_node_layout_authority_unknown`, `_ref_layout_unknown` | width None node/parent chain, selected ref layout, legacy flags | explicit unknown layout | **RETAIN**; share reason vocabulary with query unknown. |
| `verification.py:242-299` `_driver_edge_target_refs_unknown`, `_driver_edge_source_refs_unknown`, `_claim_has_unknown_driver_ref` | claim-relevant driver refs; `driver is None` only unknown if `legacy_expression_layout`; `driver.unsupported == missing_driver` only unknown if source layout unknown | mixed explicit unknown; on fresh graph missing DriverRef/missing_driver can continue | **AUDIT/FIX**: no silent continuation when a deciding edge/ref fact is missing on a fresh graph; but do not mark typed fill children (missing_driver with known source) unknown. Use P-3; add negative control for missing provenance on a claim-relevant fresh edge. |
| `verification.py:302-319` `_claim_has_unknown_layout` | claim endpoint/ref layout | explicit unknown | **RETAIN**; add shared query unknown state reason. |
| `verification.py:322-395` `_typed_applicability_only_edge`, `_bit_port_parent`, `_port_typed_fallback_unknown`, `_port_typed_bit_unknown` | P215.3.2f A02: typed applicability-only edge across instance port (no `typed_kind`) | explicit unknown claim/path ("instance port connection is unresolved until P215.4") | **RETAIN explicit-unknown guard**; exact port connection claim closure is residual producer/provenance work (P215.4d/P215.5); do not remove guard to fake success. |
| `verification.py:398-418` `_claim_unknown_layout_reason`, function-call layout | chain of unknown reasons | unknown | **RETAIN** and feed shared unknown reason; ordering stable. |
| `verification.py:581-626` `_bit_edge_result`, `verify_bit` | direct bit claim data edge; control/metadata edges not proof | verified/contradicted/unknown | **RETAIN**; add semantic bit endpoint unknown state; no fallback parent. |
| `trace.py:515-522` dynamic/function/runtime/packed unknown flags | query precision override | precision unknown | **RETAIN**; unify with shared unknown state and legacy flags. |
| `trace_common.py:411-437` `copy_source_covers_bit` tri-state; `packed_member_source_participates` | unknown expression/packed member mapping | None -> conservative | **RETAIN tri-state**, ensure None propagates unknown rather than being treated as True exact (see §4.4). |
| `trace/core/query/endpoint_fallback.py:63-65` `ambiguous_bit` | no typed bit driver | `EndpointFallback("bus_fallback","no_bit_driver")` | **REPLACE** with shared explicit unknown reason; module deleted. |

### 4.7 Non-fallback exactness/stat residuals (RESIDUAL; reconcile in §5/§12)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace_common.py:604-636` `_legacy_driver_sets` (name) | whole bus / multi-bit target stats | source-id accounting merged with typed keys; not fallback producer | Rename/document as whole-target accounting; do not claim fallback removal via deleting it. Whole-target override behavior remains residual (P215.4d). |
| `trace_common.py:472-483` `_without_covered_bits` / `_aggregate_covered` | stats dedup parent bus/slice aggregate | drops covered child; `top.w` whole stats/override behavior includes base-derived a[3] | **RETAIN** documented residual; whole-target override exposure P215.4d. |
| `condition_analysis.py:281-299` `driver_conflict_facts`; `trace.py:552-561` | conflict analysis post-filter; nearest distance selection; bridge alias dc=0 untouched | `possible`/`none`/`proven_exclusive_2state` | **RETAIN**; unknown precision should not be presented as exact conflict; outer bridge/whole chain residuals P215.4d. |
| `bit_drivers.py:53-68` `_covers_bit`; `bit_drivers.py:219-230` `direct_edge_superseded` | overlap/typed child supersession | semantic coverage; false when coverage unproven | **RETAIN**; part of shared resolver. |
| `trace_common.py:780-841` resolve_signal relative/ambiguous/suggestions; `trace_lookup.py` alias/bit_parent | identity only | resolution metadata | **RETAIN** identity behavior; not semantic fallback. |
| `query/session_ops.py:327-376` `_scope_fallback`; `trace_evidence.py:201-235` snapshot authority merge | scope/evidence metadata | structural scope/evidence fallback | Out of bit-fallback scope; retain unless shared-review proves it feeds semantic bit facts. |
| `_bit_args.py` `--bits` coarse fallback | §4.2 row | base bus with coarse flag | Decide Q3: preferred include in P215.4c explicit unknown; if deferred register residual owner. |

---

## 5. Reconciliation of P215.4a / P215.4b / legacy-card residuals

Every residual from `P215_4_QUERY_PROVENANCE.md` (§Scope and residuals),
`P215_4B_RESIDUALS.md` (§Scope boundaries) and P215.3.2g §10 is listed. No
residual is silently dropped.

| Residual (source) | Observed evidence / current shape | P215.4c action | Disposition / owner |
|---|---|---|---|
| Legacy fallback paths + typed BUS bit-edge provenance (`missing_driver` synthesized) (`4a` scope) | `endpoint_fallback`, missing-bit parent mapping, expression string mapping, virtual nodes still exist (§4) | Delete query fallback paths; explicit unknown only. Consume typed markers/direct graph facts; retain `missing_driver` handling for typed fill where edge/node exact (P215.4a scalar fill claim verified) | **P215.4c closes query fallback deletion**; typed edge provenance full `DriverRef` for synthesized bits remains producer metadata if needed (P215.4d residual) |
| Whole-BUS wire/constant-chain provenance (`wire_ext`: whole `top.b` `[4'b1010, top.a]`, `dc=1`, conflict `possible`) (`4a`; `4b` W1) | Probed §2; conflict from transitive provenance not fallback producer | Not a fallback path; do not silently fix via query guess. Ensure no false verified/contradicted changes for whole-target? Existing test guard stays; register explicit residual | **Split / P215.4d** target-level driver-fact resolver; P215.4c retains (`RESIDUAL`); not claimed closed |
| Legacy explicit-slice extension `assign b=a[3:0]` (`4a`: `top.b[4]` `[]` unknown; `4b` E1) | Superseded by P215.3.2f class-2 typed slice fill: `test_p215_4a_query_provenance.py:384-391` expects `1'b0`, precision bit/exact | **No longer residual**; exact typed path must remain a positive control | **Closed by P215.3.2f**; P215.4c control |
| Missing source bit nodes `h={c,4'hA}` `top.h[12]`/`[15]` coarse `[top.c]` (`4a`; `4b` L2) | Probed: legacy expression/regex maps to coarse `top.c`; `top.h[8]/[11]` literal from legacy parser | Delete legacy expression/literal mapping and missing-bit parent fallback -> both `h[8]/[11]` and `h[12]/[15]` explicit unknown (`drivers=[]`, precision unknown, no synthetic const/coarse); claims unknown | **P215.4c converts to explicit unknown**; typed concat destination/source/segment/literal nodes exactness **P215.4d** (producer + cache/golden; not P215.4c) |
| Direct literal-target resolution/claim (`4a` P2-1) closed by P215.3.2d; concat literal targets still `bit_base_fallback`/unknown (`4a`; `4b` L1) | Direct `top.d[11]`/`top.e[12]` exact/verified; concat `top.h[8]/[11]` currently `1'b0`/`1'b1` bit/exact-ish resolution fallback/claim unknown | Keep direct literal exact/verified positive control; delete `_literal_bits_at`/virtual const so concat literal target becomes explicit unknown with empty drivers (no quasi-correct synthetic answer) | **P215.4c explicit unknown**; concat typed producer/claim **P215.4d** |
| Packed-struct read member over whole concat (`4a` P2-4; `4b` L3/S5/S6/B2) | `p.a` true source; `p.b` nonparticipating blocked (contradicted); `p.b[0]` virtual `1'b0` dc=0; unknown function/operator keeps conservative drivers + precision/claim unknown | Retain participation tri-state and unknown packed-member precision/claims; delete virtual `_node_any`/missing-bit parent mapping so `p.b[0]` is explicit unknown (no virtual literal); positive typed member layout (`p.b` literal zero, exact `p.a` segment, member stats/claims) remains explicit unknown until produced | **P215.4c retains explicit-unknown part**; positive/nested/known bit-child typed member layout **P215.4d** (needs producer layout; not P215.4c) |
| Bit-chain conflict metadata (`4a` P2-3; `4b` C1/C2) | P215.4b fixed nearest-hop facts; depth-1 missing-bit discrepancy remains (`b=a[0];b=a[1]` depth=1 `[]` vs recursive drivers) | Keep P215.4b conflict fix; remove recursive missing-bit parent mapping so depth=1/default agree on explicit unknown; no false verified | **P215.4c closes depth/missing-bit parity**; whole-bus chain residual as above |
| Whole-bus override boundary (`4a`; `4b` U1/U2) | `u=a; u[1:0]=a[7:6]` whole `u` hides override; `w=a; w[3]=a[4]` whole `w` base-derived `a[3]`, override only bit `w[3]` | Not a fallback path; do not add call-site target patch in P215.4c; preserve current boundary tests and register required target-level driver-fact resolver | **Split / P215.4d**; P215.4c retains documented residual (`RESIDUAL`) |
| Outer bridge `top.y[4]/[7]` alias metadata (`4a` P2-5; `4b` B1) | `[top.a[0],top.u_sub.a[0]]`, `dc=0`, conflict `possible`, claims unknown via layout | Not fallback; synthetic bridge nodes lack width/parent/bit metadata; producer gap. Preserve test boundary/claims unknown; no invented dedup/conflict resolution | **Split / P215.4d** producer bridge typed metadata (or new cleanup leaf); P215.4c retains (`RESIDUAL`) |
| Nonzero-LSB expression/generate-slice/always_ff queries coarse/unknown; list representative not exhaustive (`4a`) | Current matrix/probes; legacy expression mapping and missing-bit paths remain | P215.4c must run exhaustive inventory/census over all query paths after edits; convert every legacy-derived bit result to exact graph fact or explicit unknown; list exact expected changes in implementation record | **P215.4c** fallback conversion; any exact producer gap **P215.4d** |
| Four `"["` checks in fanout mapping (`_expr_dst_bits` and same-index/concat helper) (`4a`) | Before P215.4c; `_expr_dst_bits:752,790` and other string heuristics §4.3/4.5 | Delete legacy `_expr_dst_bits` and replace with semantic metadata/IR only; no string checks for semantic decisions | **P215.4c closes** |
| Multi-source IR same-location/elaborated identity residual risk (`4b`) | Builder IR attribution fixed for source-location-bearing continuous assignments; same-location/elaborated identity risk remains | Not query fallback deletion; do not change builder/IR attribution or claim exact same-location behavior; query treats missing/mismatched provenance as unknown | **Residual P215.5/P215.4d** (IR/snapshot); P215.4c guard only |
| Pre-4b snapshot target-wide IR metadata / snapshot 1.0 not invalidated (`4b`) | Stale snapshots may retain target-wide IR; cache 5.13 did not invalidate snapshot v1 | P215.4c keeps legacy snapshot guards and extends stale provenance unknown to trace/stats/profile; does not implement snapshot v2/re-save | **P215.5** snapshot v2/normalization/re-save/invalidation; P215.4c no v2 |
| `query_precision`/`_BIT_SUFFIX_RE` treats bracketed packed-multidim/generate-scope IDs as bit-like; semantic conflict gate inherits (`4b`) | `top.arr[1]` precision bit; claims verified via fabricated `x[0]` mapping | Replace `_BIT_SUFFIX_RE`/id heuristics with shared semantic bit identity/precision; packed element is bus/element; claims no bit-level verified; update `test_p215_4b_residuals.py::test_multibit_bracket_id_keeps_rel_bit_parity` deliberately | **P215.4c closes** |
| Task-formal/output not modeled (`3.2g` R1) | Coarse edge only, no typed plan | Explicit unknown for query/claims; never guess node/width; no producer added | **P215.4c query unknown**; producer unmodeled residual **P215.4d/P215.5** (not claimed owned) |
| Conservative no-resolved-driver policy (`3.2g` R2) | Coarse/missing_driver edges; layout unknown guards | Explicit unknown propagation for deciding claims; keep declaration-authority guards; no new fallback | **P215.4c**; P215.4d/P215.5 for any richer driver contract |
| Non-applicable bit recovery concat/cast/unary/unknown-width/element/multidim + exact→coarse changes + concat-remainder bit→range lift (`3.2g` R3) | Coarse edges from 3.2g; query legacy recovery still returns coarse/literal/unknown answers | Delete query recovery to explicit unknown for bit queries; keep coarse whole-bus graph answer; no bit→range lift invention in P215.4c; claims unknown | **P215.4c query explicit unknown**; concat-remainder lift/typed recovery **P215.4d** |
| CONNECTION coarse bridge contract / port A02 (`3.2g` R4; `3.2e/3.3d`; `4b` test A02) | Port typed DRIVER bit claims across instance connection remain unknown guard | Retain explicit unknown port guard; do not infer connection provenance; no false verified | **P215.4c retains guard**; typed port/connection claim provenance **P215.4d** (graph/producer) |
| Snapshot v2 / pre-g authority / pre-3.3b/d snapshots (`3.2g` R5; `3.3b/c/d`; `3.2e`) | Legacy flags force claim unknown; snapshot 1.0; authority `p215.3.2g-v1` | No snapshot v2; keep guards; unify stale flags into query unknown state; P215.5 owns re-save/normalization/golden | **P215.5**; P215.4c no version change |
| Dead parallel producer cleanup (3.2g R6) | `typed_bit_layout` / `apply_endpoint_graph` / `SVQ_TYPED_DRIVER` removed in 3.2g (test N-G8/N-G1) | Not re-opened | **Closed by 3.2g** |
| 3.2f R6 leftovers (`extract_port_width`, module-definition shadow-node cleanup, `_instance_port_metadata` census, `(1,0)` provenance cleanup, trailing-parser scanner visibility, `_iter_children` silent shrink, C-133 instance-array/generate namespace) (`3.2g` R7) | Not query fallback; separate graph/cleanup debt | Do not absorb unless a query fallback deletion directly depends on one (e.g., `(1,0)` provenance); inventory must name any dependency rather than silently fix | **P215.6 / separate cleanup item** (scheduler); P215.4c residual list records none closed |
| Full canonical / GPGPU pinned smoke (`3.2g` R8) | Deferred incremental series | Not run in P215.4c; targeted tests/static gates only | **P215.6** |

---

## 6. Deletion strategy and sequencing

### 6.1 Replacement contract: structured explicit unknown only

```text
Single shared query authority (design names; implementation may rename within
review):
  semantic bit identity helper:
    semantic_bit_index(graph, node_id) -> int | None
      uses node metadata only: width==1 scalar/bit rules, parent_bit_start/
      parent_bit_end equality, semantic bit_range/ref_select; array_element/
      packed element wide/multidim are never bit; missing node -> None.
    is_semantic_bit_node(node) / semantic_node_precision(node) ->
      bit | bus | constant | unknown.
  mapping result:
    EXACT(ids) | NO_DEPENDENCY | UNKNOWN(reason)
    Only graph DIRECTOR/CONNECTION/bits/typed IR accepted; no expression
    string/`source.op` fallback; no virtual node creation.
  query unknown reason vocabulary:
    bit_node_missing, legacy_expression_mapping, unsupported_expression_mapping,
    coarse_non_applicable_edge, legacy_snapshot_<family>,
    port_connection_unresolved, packed_member_unknown_mapping,
    missing_driver_contract, task_formal_unmodeled, no_resolved_driver,
    unknown_layout, dynamic_index, function_call, runtime_system_call.
  propagation:
    SignalTraversal/mapping records per-query unknown reason (reset each query);
    trace CLI/session/compact/profile/verification/driver_stats/consistency read
    the same result. A bit query with UNKNOWN:
      - precision="unknown";
      - resolution explicit-unknown marker for missing bit; never base answer;
      - additive structured field (query_unknown; compact keeps it) — Q1;
      - drivers/loads: real graph nodes only or empty; conservative coarse
        dependency nodes allowed only as unknown-tagged (no virtual ids);
      - claims: status=unknown (both verified and contradicted forbidden for
        UNKNOWN); claims may be contradicted only on proven NO_DEPENDENCY /
        nonparticipation / exact-node absent edge;
      - driver_stats/conflict: conservative only; precision unknown gates any
        exact interpretation; never false verified.
  whole-bus queries:
    graph DRIVER/CONNECTION traversal remains valid; precision bus unless
    dynamic/function/legacy/unknown layout; no expression bit mapping invoked.
  typed direct edges:
    direct graph bit/scalar/CONST source or typed child marker -> exact P-2
    fact (not fallback). No coarse-source substitution when a bit mapping is
    UNKNOWN.
```

### 6.2 Sequencing (each step has an executable gate)

```text
Step 0 (before any deletion): freeze base 6a5aedb7; run a read-only census of
  all query consumers over canonical fixtures + §2/§7 shapes:
    classify each query result as exact typed / explicit unknown / legacy
    fallback (with path reason) / residual; assert no unclassified row.
  Gate: census table matches §4/§5 baseline; any missing legacy path updates
  this card before coding.

Step 1: introduce the shared semantic identity + mapping/unknown authority and
  wire it read-only into traversal/CLI/verification (reason vocabulary,
  unknown-state reset/propagation; no behavior change yet where old path
  produced exact result). Gate: existing targeted tests unchanged except where
  explicitly marked (§9); static import graph shows one authority.

Step 2: delete query-time recompile fallback (`endpoint_fallback.py`, callers in
  signal.py, endpoint_fallback output contract); empty-bit path now carries
  explicit unknown reason; `compile_graph` has no query import. Gate:
  `test_p213_4_endpoint_fallback.py` adapted non-vacuously; grep zero query
  imports.

Step 3: delete missing-bit / dynamic-redirect / parent-bus fallbacks
  (`_trace_missing_node` recursion, `_lift_missing_bit`, `_load_bus_fallback`,
  `_dynamic_element_fallback`, profile base substitution, resolve/status base
  answering, stats root parent fallback). Gate: F-MISSING-BIT, F-DEPTH-PARITY,
  profile/session/compact parity; exact no-load bit-node control remains exact
  empty; legacy claims unknown-only.

Step 4: delete legacy expression/string/op mapping + virtual nodes
  (`expr_bit_mapping` legacy tables/branches, `_literal_bits_at`, `_concat_items`,
  `_direct_copy_op`, `_node_any` virtual synthesis, `_const_node_bits` string
  fallback; `_expr_source_bits/_expr_dst_bits` typed-IR only). Gate:
  F-LEGACY-EXPR-UNKNOWN, F-CONCAT-UNKNOWN, F-VIRTUAL-NODE; typed IR tests
  (Slice/Ternary/Shift/Concat) stay exact; direct typed edges stay exact.

Step 5: replace id-string bit classification (`_BIT_SUFFIX_RE` semantic uses,
  `_bit_index_of`, `_rel_bit`, `_bit_in_range`, `_bit_base`, `_bit_in_bus_range`,
  `_is_bit_child_node` prefix, `_confidence`, consistency `_is_bit_like`,
  `_stats_nodes`/`_target_physical_bit` regex) with semantic metadata helper;
  missing metadata -> unknown/no bit classification. Gate: F-PACKEDMD-PRECISION,
  negative name `[0]` non-bit control, exact typed bit controls.

Step 6: unify stats/precision/conflict and legacy snapshot guards across
  trace/profile/compact/consistency/verification; remove coarse-append-as-exact
  paths; propagate UNKNOWN to precision/claims. Gate: F-STATS-UNKNOWN,
  F-LEGACY-SNAPSHOT-UNKNOWN, F-CLAIM-UNKNOWN-ONLY (verified/contradicted
  negative), `test_p200_01_claim_authority.py` A02 retained, compact parity.

Step 7: align secondary consumers: `trace_profile` base fallback deletion;
  `_bit_args.normalize_endpoint` decision (Q3); trace_lookup identity-only
  wording; registry/JSON contract descriptors and capabilities text updates
  required for behavior changes (implementation edit; P215.5 contract sync
  follows). Gate: profile/lookup/impact/dataflow paths tests updated; no
  parent-bus semantic answer.

Step 8: adapt tests only where this card explicitly supersedes old fallback
  expectations (enumerate each row in implementation record; no blanket golden
  refresh/skip/xfail); add new `sim/tests/unit/test_p215_4c_typed_first_query.py`
  matrix; run targeted tests + affected regressions + static gates; freeze for
  WIP/closure independent review. Full canonical deferred to P215.6.

Rollback / regression controls:
  R1  Each deletion step is behavior-local and independently reviewable; no
      runtime/env switch re-enables a fallback. Reverting the slice returns to
      the base commit where old tests pass; do not add hidden switch.
  R2  Keep the P215.3.2g exact controls (typed direct copies, fills, literal/
      repeat, explicit RTL bit/slice carriers, conditional branches, P215.4a/b
      fixed cases) as frozen positive baselines; any change is a regression.
  R3  Every new/changed row test must fail on base 6a5aedb7 (or be an explicit
      control that proves a kept typed path); record pre-fix failures.
  R4  Do not delete a fallback path until its replacement explicit-unknown reason
      and all consumers are wired (avoid unclassified silent empty); unknown
      must not be confused with exact empty.
  R5  If implementation discovers it needs a graph-producer/target-fact fact,
      stop and route to P215.4d/P215.5; do not add a call-site guess or widen
      P215.4c silently.
  R6  Do not refresh goldens/cache/snapshot versions to hide a delta; P215.4c
      expects no graph/cache/golden change. P215.5 owns one-time golden refresh.
```

### 6.3 Proof obligations (no legacy fallback / no false verified)

```text
P1  grep/import census: no query module imports/calls endpoint_compiler.
    compile_graph/apply_endpoint_graph; no `_node_any` virtual node; no
    `_literal_bits_at`/`_concat_items`/`_direct_copy_op`/`_EXPR_SAME_INDEX`/
    `_EXPR_PREFIX`/`_EXPR_SHIFT`/`_bit_base`/`_rel_bit` legacy mapping; no
    `_BIT_SUFFIX_RE` semantic decision; no parent-bus fallback in `_trace_missing_node`,
    `_lift_missing_bit`, `_load_bus_fallback`, `_dynamic_element_fallback`,
    `_legacy_parent_bus_target`, profile base substitution, stats root base.
P2  Every query result item id is a node in graph (or explicit unknown empty);
    no fabricated `1'b0`/`1'b1`/`base[bit]` ids.
P3  Every legacy shape in §7 returns explicit unknown across fanin/fanout
    depth 1/default, CLI JSON, compact, session/GraphSession verify/drivers/
    loads, profile/consistency; every claim is unknown (no verified, no
    contradicted); precision=unknown; reason structured.
P4  Exact positive controls still pass with exact drivers/stats/claims; no
    false unknown inflation on typed direct/fill/literal/repeat/conditional/
    port-proved rows.
P5  Legacy snapshot flag tests show unknown in trace/precision/stats/claims,
    not just claims.
P6  Negative controls N-1..N-16 in §7 are executable; at least one row per
    deletion step fails on base and passes after.
P7  Static gates: targeted pytest, semantic string scanner, mypy/ruff if
    touched surface requires, check_docs/svq-plan/svq-ledger no accidental
    edits; no full canonical.
```

---

## 7. Variant matrix (executable fixture ideas)

`Before` is observed at `6a5aedb7` (probe or existing test); `After` is the
P215.4c target. Existing exact rows are controls; all changed rows must fail
pre-fix and pass post-fix.

| ID | RTL / setup / query | Before P215.4c | Expected after P215.4c | Control / assertion |
|---|---|---|---|---|
| F-MISSING-BIT | `logic [7:0] a; logic [7:0] y; assign y[7:4]=a; trace fanin top.y[3]` depth=1 and default | depth=1 `[]`, precision unknown, resolution `bit_base_fallback`, endpoint fallback reason; default `[]` unknown | both: `[]`, precision=`unknown`, explicit bit-missing resolution/status, structured `query_unknown`, `bit_fallback` semantics explicit unknown, no parent mapping | assert depth=1 == default; assert no `top.a`/`top.y` parent answer; negative N-1 |
| F-DEPTH-PARITY | `logic [3:0] a; logic b; assign b=a[0]; assign b=a[1]; trace fanin top.b[0]` depth=1/2/default | depth=1 `[]` unknown; depth=2/default `[a[0],a[1]]` conflict possible | all depths explicit unknown (no recursive parent mapping); whole `top.b` query still exact `[a[0],a[1]]` bus precision | exact whole scalar control remains; N-2 |
| F-LEGACY-EXPR-UNKNOWN | `wire [7:0] s; assign s=a&b; assign y=s[3]; trace fanin top.s[3]` and `verify claim top.s[3] <- top.a`, `top.y <- top.a` transitive | precision bus, coarse_fallback=true, drivers `[top.a,top.b]`, driver_count=2, multi=true; claims **verified** | explicit unknown: precision unknown, structured reason `legacy_expression_mapping`/`unsupported_expression_mapping`; conservative dependencies optional/marked unknown; **all claims unknown** (verified/contradicted forbidden) | N-3 asserts claim != verified and != contradicted for wrong driver too; typed IR control (Slice/Ternary/Shift) keeps exact |
| F-CONCAT-UNKNOWN | `h={c,4'hA}`; queries `top.h[8]`, `top.h[11]`, `top.h[12]`, `top.h[15]` | `[1'b0]`/`[1'b1]` precision bit; `[top.c]` precision bus; resolution bit_base_fallback | all explicit unknown: no `1'b0`/`1'b1`/`top.c` synthetic answer; drivers `[]`; precision unknown; claims unknown | N-4 asserts no virtual const and no coarse c answer; direct typed literal `d[11]` remains exact/verified control |
| F-VIRTUAL-NODE | `struct packed p; p={x,8'h00}; trace fanin top.p.b[0]`; plus direct literal/fill queries | `p.b[0]` drivers `["1'b0"]`, dc=0; direct fill `b[4]` real CONST `1'b0` exact | `p.b[0]` explicit unknown (no virtual node; no driver id outside graph); direct fill still exact real CONST node `1'b0`, dc=1/claim verified | N-5 assert every returned driver id exists in graph; direct typed fill control |
| F-PACKEDMD-PRECISION | `logic [1:0][3:0] arr; x; m; assign m=4'hA; assign x=m; assign arr[1]=x;` query `top.arr[1]` | precision bit; drivers `[1'b0, m[0], x[0]]`; claims `arr[1]<-x[0]`/`m[0]` verified | element query precision bus; no bit-suffix classification; drivers graph-level (`top.m`/`top.x` per graph traversal, no fabricated `[0]`); claims not bit-level verified for `x[0]`; conflict not gated as bit | positive typed bit query on `top.x[3]` remains bit exact; N-6 name `[0]` on non-bit node |
| F-ENDPOINT-FALLBACK-GONE | `test_p213_4` synthetic typed graph (`top.a` whole -> `top.y` with endpoints, no direct bit edge) `trace fanin top.y[0]` depth=1; also fanout | `endpoint_fallback` returns `top.a[0]`/`top.y[0]` via query-time `compile_graph` | explicit unknown (no query-time compile_graph; no endpoint fallback answer); `compile_graph` has no query caller | N-7 asserts no `endpoint_fallback` legacy answer; grep/import check |
| F-TYPED-EXACT-CONTROLS | direct copy `assign b=a`; scalar extension `b[4]`; nonzero-LSB copy `d[8]`; typed literal `d[11]`; repeat `{2{a}}`; conditional branches; explicit RTL bit `y[3]=a[3]`; explicit slice carrier; port typed direct bits | exact/verified existing values (P215.4a/b/3.2b/c/d/e/g) | **unchanged exact** drivers/stats/claims; no false unknown inflation | positive controls must fail if fallback removal breaks typed path; include P215.4a scalar fill verified, P215.3.2g census |
| F-LEGACY-SNAPSHOT-UNKNOWN | stale snapshot with legacy_port/element/expression/procedural/typed_applicability flags; query trace/profile/stats/verify | claims unknown via guards; trace precision/stats can still report non-unknown (P2-F ownership) | all surfaces report explicit unknown/precision unknown; claims unknown regardless of marker; fresh graph control unchanged | N-8; no snapshot v2; P215.5 owns re-save |
| F-PORT-A02-UNKNOWN | `json_contract/struct.sv` instance port claim; `top.u.y[3] <- top.u.a[3]` CLI + GraphSession | unknown (`unknown_kind=unverifiable`), `_port_typed_fallback_unknown` guard | unchanged explicit unknown; no false verified; top-level known port direct control preserved | N-9; do not remove guard |
| F-STATS-UNKNOWN | `and_expr` / `p.b[0]` / stale snapshot query `driver_count/multi_driver/driver_conflict/precision` | stats and conflict can look exact (`dc=2/multi=true/possible`, precision bus/bit) | precision unknown + structured unknown; conservative stats explicitly not proof; claims unknown; conflict analysis not presented exact for UNKNOWN | N-10; real conflict exact control `y=a; y[12]=c` remains dc=2/multi/conflict possible |
| F-EXACT-EMPTY-VS-UNKNOWN | existing bit node with no drivers/loads (e.g., input bit `top.a[0]` fanin; bit node with no loads) vs missing bit node | both may be empty; only missing has bit_base_fallback | existing node no drivers = exact empty (precision bit/unknown? per existing semantics, no false unknown); missing node = explicit unknown with reason/marker; distinction asserted | N-11 ensures unknown not collapsed to empty without reason; exact empty remains |
| F-PROFILE-PARITY | `sync_fifo.data_out[3]` profile where bit node missing vs ordinary bus profile | profile falls back to base node and synthesizes `bit.select=3/offset=3` | missing bit profile explicit unknown/no base metadata; ordinary bus profile unchanged; no invented bit fact | N-12; update `test_trace_profile.py` row |
| F-BITS-ARGS | `paths`/`dataflow` `--bits 1,3` with missing bit node vs existing node | missing -> resolved base bus, precision bus, coarse_fallback true | Q3 decision; preferred: `resolved` not base fake, precision unknown, `kind=bit_unknown`/`range_unknown`, coarse_fallback false; existing bit exact unchanged | N-13; if Q3 defers, register explicit residual owner rather than leave untested |
| F-NAME-NONBIT | generate scope/name ending `[0]`, packed multidim element `arr[1]`, array element `mem[1]`, signal literally named `foo[0]` non-bit metadata | `_BIT_SUFFIX_RE`/`[` heuristics treat as bit-like or array exception inconsistent | semantic metadata decides: element/scope/mem = bus/scope, not bit; bit node only metadata/width; no false bit precision/conflict gate | N-14; include negative id-named shapes |
| F-SCOPE-NO-LEAK | generate multi-instance `h[i].b` / packed member nonparticipating `p.b` | P215.4a/b fixed no sibling leak; unknown packed member conservative unknown | unchanged exact for participating `p.a`/sibling separation; unknown packed member precision/claim unknown; no sibling leak | positive/negative relation controls from P215.4a/b stay |
| F-WHOLE-BUS-RESIDUALS | `wire_ext`; `override`; `bridge`; `task-formal`; `no resolved driver` | wire_ext `[4'b1010, top.a]` dc=1/conflict possible; override boundary; bridge dc=0/conflict possible; task/no-resolved coarse unknown | non-fallback residuals remain documented with explicit status; task/no-resolved bit query explicit unknown never verified; P215.4c does not fabricate fixes | N-15; scheduler must route exact residuals (§5/§12) |
| F-UNKNOWN-CLAIM-NEG | claim a wrong driver on an UNKNOWN bit query (`top.s[3] <- top.zzz`, `top.h[8] <- 1'b1`) | could be contradicted/verified depending fallback | both status unknown (not contradicted/verified) because mapping unknown; only proven NO_DEPENDENCY/exact absence may contradict | N-16 |
| N-1 | no query import `compile_graph`/`endpoint_fallback` | — | grep test fails if reintroduced | code inventory test |
| N-2 | no parent-bus traversal on missing bit node | — | graph probe asserts parent bus not visited/returned | instrument/negative |
| N-3 | no fabricated virtual node/bit id | — | every returned id in graph; no `_node_any` | unit/graph assertion |
| N-4 | no id-suffix bit classification | — | `arr[1]` bus precision; metadata-less `[N]` not bit | unit test |
| N-5 | no `precision=bit/bus` for UNKNOWN bit query | — | precision unknown + reason | matrix assertion |
| N-6 | no false verified/contradicted on UNKNOWN | — | claim status unknown both directions | claim tests |
| N-7 | legacy snapshot guard applied to stats/profile/trace | — | unknown in all projections | snapshot test |
| N-8 | port A02 guard retained | — | instance port claim unknown | P200 A02 |
| N-9 | exact positive controls unchanged | — | P215.4a/b/3.2d/g controls exact | regression set |
| N-10 | real conflict preserved | — | `y=a; y[12]=c` bit conflict possible, dc=2, multi true | P215.4a control |
| N-11 | proven nonparticipation still contradicted | — | `p.b <- top.x` transitive contradicted | P215.4b control |
| N-12 | direct literal/fill exact verified | — | `d[11]` literal verified, `b[4]` fill verified | P215.4a/3.2d controls |
| N-13 | no golden/cache/snapshot bump | — | versions unchanged unless separately approved; graph shape unchanged | build identity test |
| N-14 | no call-site shape whitelist | — | code inventory: one semantic bit/mapping/unknown authority; no per-shape suppression | static review |
| N-15 | no full canonical rerun per small change | — | stage gate targeted/static; full canonical P215.6 | process check |
| N-16 | no claims closure beyond §5/§12 | — | exact residuals remain registered/unowned-blocking | closure checklist |

---

## 8. Consumer inventory

```text
Query core / traversal:
  trace/core/query/signal.py             SignalTracer, trace_fanin/fanout,
                                         last_endpoint_fallback, _confidence,
                                         _driver_* metadata fallback
  trace/core/query/signal_traversal.py   recursive/depth-1 traversal, missing
                                         node/bit lift/load/dynamic redirect,
                                         expression mapping callers, stats-adjacent
                                         source plans, packed member steps
  trace/core/query/expr_bit_mapping.py   IR mapping, legacy expression/string
                                         mapping, virtual const, packed member
                                         participation, source bounds/sign
  trace/core/query/bit_drivers.py        per-bit candidate resolver, coverage,
                                         assignment identity, direct supersession
  trace/core/query/endpoint_fallback.py  query-time compile_graph fallback
  trace/core/query/verification.py       shared claim/connection semantics,
                                         legacy snapshot guards, A02 port guard,
                                         layout/ref/missing_driver guards,
                                         path/bit/driver verdicts
  trace/core/query/session_ops.py        session resolve (bit_base_fallback),
                                         consistency signal target, verify_claim
  trace/core/query/consistency.py        reciprocity/bit_mapping checks,
                                         _is_bit_like, coverage notes
  trace/core/query/load.py               thin LoadTracer adapter (no own fallback)
  trace/core/query/frontier.py           structural frontier/owner (secondary)
  trace/core/query/endpoint_compiler.py  compiler API retained for tests/build;
                                         compile_graph no longer query consumer
CLI / projections:
  cli/core/semantic/trace.py             _query_trace_items, _trace_signal_facts,
                                         query_precision, driver_stats,
                                         conflict gating, bit_fallback field,
                                         endpoint_fallback output, compact rows
  cli/core/semantic/trace_common.py      _BIT_SUFFIX_RE/_CONST/_DYNAMIC regex,
                                         node_precision, query_precision,
                                         resolve_node_id, _stats_nodes,
                                         _target_physical_bit, driver_stats
                                         sets, resolve_signal, conditions
  cli/core/semantic/verify.py            verify consistency/claim CLI resolve,
                                         bit_base_fallback/port A02 resolution
  cli/core/semantic/trace_profile.py     profile base-node fallback, driver/
                                         load counts, bit metadata
  cli/core/semantic/trace_lookup.py      alias/bit_parent identity lookup
  cli/core/semantic/trace_evidence.py    resolution/evidence projection
  cli/core/semantic/_bit_args.py         --bits endpoint normalization
  cli/core/semantic/_bit_hints.py        descendant bit hints (name-derived
                                         hint only; check semantic wording)
  cli/core/semantic/dataflow.py          --bits coarse_fallback projection
  cli/core/semantic/paths.py             --bits coarse_fallback projection
  cli/core/semantic/trace.py impact      --bits/coarse_fallback projection
  cli/_registry.py                       JSON_CONTRACT/BIT_PRECISION descriptions
                                         (resolution, bit_fallback, coarse_fallback,
                                         precision, endpoint/unknown contract)
  cli/core/locate/demo.py                trace_fanin consumer
Session / API:
  graph_session.py                       drivers/loads/paths/dataflow/verify_claim/
                                         verify_consistency handlers (no fallback
                                         list allowed; empty/unknown parity)
  trace/unified_tracer.py                last_endpoint_fallback property,
                                         trace fanin/fanout delegation
  session.py / _session_ops.py           library/session facade parity
Contracts / docs (implementation updates where behavior changes; no P215.4c
edits to PLAN/CLAIMS/INDEX/CURRENT_TODO now):
  SEMANTIC_CONTRACTS, ENVELOPE_* / JSON contract descriptions, SNAPSHOT_SURFACE,
  CACHE_CONTRACT, CAPABILITIES_GENERATED, P215_3_2_COVERAGE.md,
  P215_4_QUERY_PROVENANCE.md, P215_4B_RESIDUALS.md, P215_3_2G_LEGACY_PRODUCER_DELETION.md,
  P215_3_2E_CLASS4_LAYOUT.md, P215_3_3A/B/C/D cards (residual linkage)
Tests (new/adapted):
  new sim/tests/unit/test_p215_4c_typed_first_query.py
  adapt test_p213_4_endpoint_fallback.py
  adapt test_p215_4a_query_provenance.py / test_p215_4b_residuals.py
  adapt test_trace_precision_markers.py / test_trace_driver_stats.py /
        test_signal_resolution.py / test_agent_reliability.py /
        test_trace_profile.py / test_bit_endpoint_args.py /
        test_expr_bit_mapping.py / test_conditional_bit_mapping.py /
        test_p197_9_bit_heuristics.py / test_p197_24_array_precision.py
  keep P215.3.2b/c/d/e/g controls, P215.4a fixed rows, P215.4b fixed rows,
       P200 claim authority A01/A02, P197 parity, P198 IR shape tests
  static: semantic string scanner, mypy/ruff on touched paths, check_docs (new
       doc indexing is scheduler/bookkeeping; not run as strict gate by design
       worker), svq-plan check, svq-ledger check, no full canonical
```

---

## 9. Test plan (required stage gate for implementation)

```text
New: sim/tests/unit/test_p215_4c_typed_first_query.py
  Matrix rows F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN,
  F-CONCAT-UNKNOWN, F-VIRTUAL-NODE, F-PACKEDMD-PRECISION,
  F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS, F-LEGACY-SNAPSHOT-UNKNOWN,
  F-PORT-A02-UNKNOWN, F-STATS-UNKNOWN, F-EXACT-EMPTY-VS-UNKNOWN,
  F-PROFILE-PARITY, F-BITS-ARGS, F-NAME-NONBIT, F-SCOPE-NO-LEAK,
  F-WHOLE-BUS-RESIDUALS, F-UNKNOWN-CLAIM-NEG, N-1..N-16.
  Include direct unit tests for shared semantic bit identity helper (metadata
  precedence; wide packed element; array element; missing metadata; packed
  member; generate/scope) and unknown reason vocabulary/parity.

Non-vacuous pre-fix evidence:
  Run the new tests on base 6a5aedb7 before implementation; record failing rows
  (expected: F-LEGACY-EXPR-UNKNOWN/F-CONCAT/F-PACKEDMD/F-VIRTUAL/F-MISSING-BIT/
  F-ENDPOINT-FALLBACK-GONE/F-STATS/F-UNKNOWN-CLAIM-NEG and negative controls);
  passing rows must be explicit controls, not tautologies.

Adapt existing tests only for rows deliberately superseded by this card:
  test_p213_4_endpoint_fallback.py (rewrite to explicit unknown/no recompile)
  test_p215_4a_query_provenance.py (known residual concat/wire_ext/override/
      struct rows; keep fixed exact rows)
  test_p215_4b_residuals.py (depth-1, p.b[0] virtual literal, packedmd
      precision/claims, unknown struct member expectations if reason/status)
  test_trace_precision_markers.py (coarse fallback -> explicit unknown where
      bit node missing/unknown mapping; exact bit/bus controls unchanged)
  test_trace_driver_stats.py / test_signal_resolution.py /
      test_agent_reliability.py / test_trace_profile.py /
      test_bit_endpoint_args.py (status/unknown marker/projection parity)
  test_expr_bit_mapping.py / test_conditional_bit_mapping.py (legacy
      And/Add/branch fallback rows -> explicit unknown; IR-supported shift/
      slice/ternary/concat rows remain exact)
  test_p197_9_bit_heuristics.py (metadata-only bit identity; prefix fallback
      removed; update to assert unknown/non-bit)
  test_p197_24_array_precision.py (keep array element bus control)
  Do not skip/xfail; list every changed expected value in implementation record.

Run (targeted stage gate; full canonical deferred to P215.6):
  new P215.4c test file
  P215.4a/b tests, P215.3.2b/c/d/e/f/g tests, P215.3.3a/b/c/d tests
  P200 claim authority, P197 parity/claim/IR shape tests, trace precision/
      stats/profile/signal resolution/bit endpoint tests
  P214/bit producer controls touched by fallback removal
  static gates: semantic scanner (no new string heuristics), mypy/ruff touched
      surface, check_docs (expected new-doc index bookkeeping is scheduler),
      svq-plan check, svq-ledger check, check_graph_fingerprint --check
      (expected unchanged; no graph change)
```

---

## 10. Closure criteria

```text
C1  All §4.1-§4.5 legacy fallback paths in P215.4c scope are deleted/replaced
    (grep/import proof): no query compile_graph, no endpoint_fallback, no
    virtual node synthesis, no legacy expression/string/source-op bit mapping,
    no missing-bit parent-bus/dynamic redirect, no coarse-substitution-as-exact,
    no id-suffix/name semantic bit classification.
C2  One shared query semantic identity/mapping/unknown authority exists;
    traversal, stats/precision/conflict, CLI/compact/session/profile/consistency
    and verification consume it; no duplicate resolver/call-site shape patches.
C3  Every UNKNOWN bit query returns explicit unknown with structured reason,
    precision=unknown, real graph nodes only, claims unknown (never verified or
    contradicted); depth=1/default parity; existing exact node empty control
    distinguished from missing-node unknown.
C4  Exact typed controls (P215.3.2g/P215.4a/b/P215.3.2d/P215.3.2e/P215.3.3)
    remain exact and verified where previously proven; no false unknown inflation.
C5  Legacy snapshot guards and A02 port guard are retained and consumed by
    trace/profile/stats as well as claims; stale snapshot bit facts never
    precise/verified.
C6  §5 reconciliation is honored: concat/bridge/member/whole-target/port/
    whole-bus-chain residuals are not silently closed; each is either
    explicitly converted to unknown in P215.4c or assigned to proposed P215.4d /
    P215.5 / P215.6 with scheduler-visible ownership; P215.4 parent closure is
    not claimed while residuals are unowned.
C7  No cache/graph/snapshot version bump or golden refresh is made by P215.4c;
    build identity/graph fingerprint unchanged; snapshot stays 1.0; P215.5
    owns v2/re-save/golden; no P215.5 scope implemented early.
C8  New/adapted tests satisfy non-vacuity (pre-fix failures recorded); no
    skip/xfail; targeted tests + affected regressions + static gates pass.
C9  Full canonical/GPGPU remains deferred to P215.6 per scheduler instruction.
C10 Independent design review (pre-implementation), WIP review, and frozen-tree
    closure review have no open P0/P1; review artifacts archived per protocol.
C11 No PLAN/CURRENT_TODO/CLAIMS/INDEX edit is made by this design-only worker;
    scheduler performs bookkeeping/relay of split at implementation/closure.
```

---

## 11. Cache, snapshot, version and build-identity impact

```text
Graph/cache:
  P215.4c is query-layer only; it creates/deletes no graph node/edge and changes
  no extractor/builder/endpoint-compiler output. No CACHE_VERSION or
  GRAPH_SEMANTICS_VERSION bump is assumed or required. If implementation finds
  it needs a graph metadata/producer fact, that is out of scope: stop and route
  to P215.4d/P215.5; do not silently bump cache/graph or add fallback.
Snapshot:
  SNAPSHOT_VERSION stays 1.0; authority p215.3.2g-v1 unchanged. Do not
  implement snapshot v2 payload/normalization/re-save (P215.5). Existing legacy
  snapshot flags (legacy_port/element/expression/procedural/typed_applicability)
  remain the explicit-unknown guards; P215.4c extends their unknown consumption
  to trace/profile/stats and keeps claims unknown. Pre-4b target-wide IR
  snapshots and same-location elaborated-loop identity remain P215.5/P215.4d
  residuals; P215.4c must not claim old snapshots as exact bit evidence.
Fingerprint/golden:
  Graph fingerprint/stage list unchanged (21 stages, no bit producer change);
  no golden refresh. P215.5 owns one-time golden refresh and contract sync.
Query JSON / capabilities contract:
  P215.4c changes meanings/fields of query results (explicit unknown reason,
  bit-missing status, precision/coarse_fallback guarded by unknown). Update
  cli/_registry.py JSON contract/BIT_PRECISION descriptions and any generated
  capability docs during implementation (P215.5 contract sync verifies);
  document the additive/renamed field decision from Q1. No cache/snapshot
  version change follows from a query JSON contract update; schema tests and
  capabilities tests are part of the targeted gate.
Build identity:
  no build-identity key change; no new environment/runtime switch.
```

---

## 12. Residual ownership and proposed split plan

```text
P215.4c (this leaf):
  - query fallback deletion / explicit unknown contract / shared query
    authority / legacy-snapshot guard propagation to trace+stats+claims
  - convert fallback-derived results in §4 to explicit unknown and prove no
    false verified; preserve exact typed controls
  - no graph producer, target-level resolver, snapshot v2, golden refresh

PROPOSED P215.4d (new leaf under P215.4, scheduler replan required before
P215.4 parent closure; concrete scope):
  - typed concat endpoint/segment/literal destination/source bit nodes and
    exact claims (L1/L2, `top.h[8]/[11]/[12]/[15]`)
  - outer bridge semantic width/parent/bit metadata and typed bridge endpoints
    (`top.y[4]/[7]` conflict/count/claim)
  - positive/nested packed-member layout, member stats/claims, known bit-child
    parent projection (`p.b` literal zero, `p.a` exact segment, `p.b[0]` stats)
  - target-level whole-bus driver-fact resolver for whole-target override
    exposure (`w=a; w[3]=a[4]`) and whole-bus chain conflict/provenance
    (`wire_ext`)
  - port/instance CONNECTION typed provenance (A02 exact claim closure)
  - concat-remainder empty-fanin bit→range lift (P215.3.2g R3)
  - any producer metadata required for these; coordinates cache/graph/golden
    with P215.5; must be independently designed/reviewed (not P215.4c)

P215.5:
  - snapshot v2 payload/version/normalization, invalidation/re-save of pre-5.13
    IR snapshots, one-time golden refresh, contract sync, legacy marker
    migration/loader policy; P215.4c keeps guards and no v2
  - pre-4b snapshot IR metadata stale evidence handling
P215.6:
  - full canonical gate, GPGPU pinned smoke, end-to-end acceptance, final
    independent review; 3.2f R6 cleanup leftovers / separate cleanup item unless
    scheduler folds them
Task-formal/output not modeled / no-resolved-driver:
  - query remains explicit unknown; producer ownership unmodeled residual
    (P215.4d/P215.5 or explicit accepted limitation); never claimed exact
Unknown-residual rule:
  - P215.4c may close only when every residual has an explicit owner above
    (proposed P215.4d or P215.5/P215.6/cleanup) and no claim implies exactness
    for a converted-unknown shape.
```

---

## 13. Blockers, open questions, readiness

```text
Q1  Resolution/unknown JSON contract naming: recommended explicit status
    rename `bit_base_fallback` -> `bit_unknown` (or `bit_node_missing`) and
    update `bit_fallback` description to "missing bit node; explicit unknown,
    no parent-bus answer", plus additive `query_unknown={kind,reason,...}`
    preserved in compact/session/profile. Decision needed before implementation:
    rename tokens (clean; update `_registry.py`, CLI tests) vs keep token names
    as compatibility aliases with redefined semantics. Either way no parent-bus
    answer and claims unknown; recommend clean rename to prevent future
    "fallback" ambiguity.
Q2  Typed IR op coverage: recommended P215.4c keeps existing accepted IR
    ops (Shift/Slice/Cast/Ternary/Concat) exact and converts legacy op/string
    mapping (And/Add/Or/etc and concat string parsing) to explicit unknown.
    Extending `bit_mapping.py` handlers to recover legacy op bit mapping is a
    semantic query expansion, not fallback removal; if desired, split to
    P215.4d or approve explicitly. Existing `test_expr_bit_mapping.py` rows
    using And/Add need deliberate adaptation (and capabilities precise_forms
    wording updated) — confirm no hidden expectation that P215.4c preserves
    those coarse-expression bit answers.
Q3  Secondary `--bits` endpoint fallback (`_bit_args.py`, paths/dataflow/impact):
    recommended include conversion to explicit unknown in P215.4c (same
    semantic rule; small surface). If review wants narrower P215.4c, register
    it explicitly to P215.4d/P215.6; do not leave silent base resolution.
Q4  Producer/target-fact residuals: scheduler must either add proposed P215.4d
    (or approve another explicit leaf) before P215.4 parent can close, or
    approve a documented residual-acceptance scope. P215.4c alone cannot close
    concat/bridge/member/whole-target/port exact claims without violating
    closure-dependency gate (AGENTS rule 16 / REPAIR_PLAYBOOK §1.2).
Q5  `test_p197_9_bit_heuristics.py` and `test_p215_4b_residuals.py` currently
    encode legacy id-suffix/virtual-literal expectations (e.g. metadata-less
    `top.b[9]` -> 9; `p.b[0]` -> virtual `1'b0`). Confirm they are adapted as
    boundary rows (no name guess/virtual node), not preserved as legacy
    semantics; same for `_confidence`/consistency note text.
Q6  Fresh-graph `driver is None` / `missing_driver` claim guard audit:
    P215.3.3b guard is declaration-authority scoped; P215.4a scalar fill typed
    child has `missing_driver` but verified. Design keeps typed fill exact and
    makes truly missing claim-relevant provenance unknown; verify no regression
    in P200 A01/A02, P215.3.2d/SPI/P215.4a/b known-node claims.
Q7  Snapshot/legacy flag behavior: P215.4c extends legacy flags to trace/stats/
    profile unknown; confirm no P215.5 snapshot v2/loader refusal is expected
    early. No version bump assumed; if design review requires an additive
    snapshot marker for unknown query semantics, treat as P215.5 scope (not
    P215.4c) and register explicitly.
Q8  Capabilities contract: `BIT_PRECISION` still claims expressions/concats/
    constants precise and "source bit node absent -> falls back to bus".
    P215.4c implementation must update these descriptions/tests or combine with
    P215.5 contract sync; confirm release discipline allows P215.4c doc/registry
    wording update at closure (expected yes; no PLAN/CLAIMS/INDEX edits by
    design worker now).

Blockers / cautions:
  B1 P215.4c cannot honestly close parent P215.4 while §5/§12 producer/target
     residuals have no new owner; scheduler replan needed for P215.4d (or
     explicit user scope decision).
  B2 Do not use `_trace_missing_node`/`_load_bus_fallback`/`_dynamic_element_fallback`
     or virtual `_node_any` removal to "fix" exactness gaps by returning empty
     and calling it verified; explicit unknown reason + claim unknown required.
  B3 Do not remove legacy snapshot/A02 guards as collateral; they are the
     existing explicit-unknown safety net.
  B4 No full canonical in this leaf; only targeted/affected + static gates;
     full canonical and GPGPU remain P215.6.

Readiness:
  Design-only card is ready for independent read-only design review after the
  reviewer resolves/clarifies Q1-Q8. All observed fallback paths and residuals
  are enumerated with dispositions; no source/test/tool/PLAN/CURRENT_TODO/
  CLAIMS/INDEX file was modified; no commit/push. Implementation must not start
  until independent design review closes P0/P1 and the scheduler/owner records
  the Q2/Q3/Q4 decisions.
```
