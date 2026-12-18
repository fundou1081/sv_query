# P215.4c — typed-first query fallback removal: explicit unknown only

> **Status**: **CLOSED** as a PLAN item at `623320be` (implementation
> `8c106862` plus gate fixes `a014927d`/`569d6e06`; WIP round2 READY;
> closure review READY WITH CAVEATS P0=0/P1=0/P2=4). See §18 for closure
> evidence and residual ownership.
> **Branch / base**: `opencode/p215-4c-design-free` at `501a335b`; r1 reviewed
> at `d7b5a704` (`/tmp/p215_4c_design_review.md`, NOT READY P0=0/P1=5/P2=6);
> r2 reviewed at `14c882cc` (`/tmp/p215_4c_design_rereview_free.md`, NOT READY
> P0=0/P1=1/P2=7); r3 reviewed at `dd4a266a`
> (`/tmp/p215_4c_design_review3.md`, NOT READY P0=0/P1=1/P2=2); r4 reviewed at
> `d7c282b8` (`/tmp/p215_4c_design_review4.md`, NOT READY P0=0/P1=1/P2=2).
> This r5 addresses r4 P1-1 and P2-1/P2-2; r2 dispositions are §14
> (historical), r3 dispositions are §15 (historical), r4 dispositions are §16
> (historical/superseded), r5 dispositions are §17.
> **Parent item**: P215.4 (in progress). Prerequisites P215.3.2e, P215.3.2f,
> P215.3.2g, P215.4a, P215.4b are closed.
> **Profile**: `arch_update` (multi-consumer query/verification/session semantic
> contract; tri-state unknown propagation; no graph-producer change).
> **Baseline**: P215.3.2g closure required gate 439 passed / 6 deselected +
> static gates; cache `5.22` / graph semantics `79` / snapshot `1.0` /
> authority `p215.3.2g-v1` / 21 pipeline stages; fingerprint
> `02d725af5728`. Full canonical is deferred to P215.6 per the incremental-series
> instruction. Read-only probes in §2 were run with pyslang 11.0.0 on this base;
> declaration-width/array-element rows re-probed at `6828942e` (code unchanged);
> packed-member/nested-array/parented-slice rows re-probed at `501a335b`
> (r5, code unchanged).

---

## 0. Scope decision and split

```text
P215.4c (this leaf, after design re-review):
  Remove query-layer legacy fallback paths and make explicit unknown the only
  fallback outcome, with ONE concrete query-outcome authority and one projection
  contract across every consumer.
  In scope:
    - query-time recompile fallback (`query/endpoint_fallback.py`)
    - missing-bit base-bus fallback; missing packed-element / unpacked-array
      element / unknown-layout resolution states with distinct statuses
    - legacy expression/string/`edge.source.op` bit mapping + virtual node
      fabrication (`query/expr_bit_mapping.py`, traversal callers)
    - coarse-source substitution as if exact; conservative dependencies are
      separated from exact drivers/loads (P1-2)
    - id-string/name heuristics: `_BIT_SUFFIX_RE`, `_bit_index_of`, `_rel_bit`,
      `_bit_base`, `_bit_in_range`, `_confidence`, `consistency._is_bit_like`,
      `_bit_identity`, `trace_profile._bit_meta` id-suffix metadata, bit hints
    - shared query-unknown result/state propagated through traversal,
      verification (driver/bit/path), CLI/compact, GraphSession/session,
      profile, driver_stats, consistency, trace evidence
    - legacy-snapshot guard predicates/reasons extended to trace/profile/stats
    - `--bits` (paths/dataflow/impact) and profile explicit-unknown shapes
    - shared semantic bit identity/metadata precedence incl. width None,
      scalar-without-parent, and `(1,0)` (P1-5)
  Out of scope (not silently claimed closed):
    - adding typed graph producers/nodes/edges or changing graph shape
      (concat typed destinations/source segments/literal nodes, outer bridge
      metadata, positive/nested packed-member layout)
    - target-level whole-bus driver-fact resolver (whole-target override
      exposure, whole-bus chain conflict metadata)
    - expression/ref metadata completeness beyond current accepted IR/policy
    - snapshot v2 payload/normalization/re-save, pre-5.13 IR snapshot
      invalidation, one-time golden refresh, contract sync (P215.5)
    - full canonical / GPGPU smoke / end-to-end acceptance (P215.6)
    - P215.3.2f R6 graph/cleanup leftovers unless directly blocking a query
      fallback deletion

SPLIT DECISION (accepted by design reviewer; scheduler replan required):
  P215.4c closes only the query-fallback-removal / explicit-unknown contract.
  PROPOSED P215.4d (new leaf under P215.4; precondition P215.4c; coordinates
  with P215.5 for cache/golden/snapshot):
    - typed concat endpoints/segments/literals and exact claims
    - outer bridge semantic width/parent/bit metadata and typed bridge endpoints
    - positive/nested/known bit-child packed-member layout, member stats/claims
    - target-level whole-target override / whole-bus chain driver facts
    - typed port/instance CONNECTION provenance (A02 exact claim closure)
    - concat-remainder empty-fanin bit->range lift
    - task-formal / no-resolved-driver producer ownership
    - expression/per-ref `DriverRef` metadata completeness residual (3.3b)
  P215.4 parent MUST NOT close and P215.6 acceptance cannot close while P215.4d
  residuals are unowned. P215.4c converts any legacy-fallback result for these
  shapes to explicit unknown; it must not claim their exact semantics.
```

---

## 1. Task card

```text
id / profile:        P215.4c / arch_update
title:               typed-first query fallback removal: explicit unknown only
input / requirement: after P215.4a/b and P215.3.2g the graph contains typed bit
                     nodes/edges for applicable shapes and coarse edges only
                     for non-applicable shapes, but query/verification still
                     derive bit/precision/stats/claim answers from parent-bus
                     substitution, legacy expression strings/op metadata,
                     virtual nodes, or id-suffix heuristics. Remove those
                     fallbacks so a query consumes graph facts only: exact typed
                     facts, or explicit unknown with a deterministic reason;
                     never a name/width guess, never a virtual node, never a
                     false verified/contradicted.
observed / current:  read-only probes at 6a5aedb7 (§2) show:
                     - and_expr (s=a&b; y=s[3]): top.s[3] reports precision bus,
                       coarse_fallback=true, drivers [top.a, top.b], dc=2,
                       multi=true, conflict possible; claims top.s[3] <- top.a
                       and transitive top.y <- top.a verify via legacy op map.
                     - concat_off (h={c,4'hA}): top.h[8]/top.h[11] return
                       virtual/literal 1'b0/1'b1 precision bit with
                       resolution bit_base_fallback; top.h[12] returns coarse
                       [top.c] precision bus.
                     - packedmd internal (logic [1:0][3:0] arr; arr[1]=x):
                       top.arr[1] (4-bit element) is precision bit via
                       _BIT_SUFFIX_RE and claims arr[1] <- x[0] verify.
                     - packedmd output-port variant (output logic [1:0][3:0]):
                       top.arr[1] node exists with width=None extra={} and a
                       direct edge; trace reports precision bit/virtual drivers;
                       profile _bit_meta fabricates bit select/offset.
                     - missing_struct: p.b[0] returns virtual 1'b0 dc=0 from
                       query-side concat/virtual const; p.b empty.
                     - slice_missing/depth_missing: missing bit resolution
                       bit_base_fallback; depth=1 []/unknown while recursive
                       maps parent bus (depth inconsistency).
                     - portbus: typed port bits exact; A02 instance-port claim
                       guard remains unknown.
                     - wire_ext whole top.b [4'b1010, top.a] dc=1 conflict
                       possible; override whole top.w hides a[4]; bridge
                       top.y[4] two alias facts dc=0 conflict possible.
                     - GraphSession.drivers top.arr[1] returns list/count only
                       (no precision/resolution/unknown); top.arr[0] known-empty
                       indistinguishable from unknown-empty.
                     - profile top.arr[1] internal returns fake
                       bit={"select":"1","kind":"bit","offset":1,...}.
expected / target:   ONE concrete shared query-outcome authority (immutable
                     QueryOutcome = exact graph facts + QueryUnknown) consumed by
                     traversal, verification, CLI/compact, session/GraphSession,
                     profile, driver_stats, consistency, evidence, --bits/paths/
                     dataflow/impact. Exact results use exact graph facts only;
                     conservative coarse dependencies live only in query_unknown.
                     dependencies. UNKNOWN absorbs the query result (even mixed
                     exact-local + unknown-transitive) for precision/claims, with
                     deterministic reason precedence. verify_driver/verify_bit/
                     verify_path consult UNKNOWN before membership/edge/
                     reachability and return unknown, never verified/contradicted.
                     No query recompile, no virtual node, no id-suffix bit
                     identity, no legacy expression string/op bit mapping, no
                     parent-bus bit substitution, no placeholder-(1,0)/name/
                     width default (unmarked top-level numeric widths incl.
                     [1:0]=(1,0) and [3:0]=(3,0) with parent None are known
                     whole buses; unmarked write-only array_element (1,0)
                     children inherit authoritative parent semantic array
                     layout/declared packed width as known element buses).
scope:               query traversal / bit mapping / provenance / driver stats
                     / precision / claims & consistency / profile/evidence /
                     GraphSession/session / --bits impact/paths/dataflow /
                     legacy-snapshot predicates / semantic bit identity /
                     registry+capabilities descriptors / targeted tests; no graph
                     producer/cache/golden/snapshot change.
non-goals:           add typed concat/bridge/member/whole-target producers;
                     expand IR op handlers beyond accepted Shift/Slice/Cast/
                     Ternary/Concat; graph shape/cache/graph-semantics bump;
                     snapshot v2 or pre-4b IR re-save (P215.5); full canonical/
                     GPGPU (P215.6); edit PLAN/CURRENT_TODO/CLAIMS/INDEX;
                     commit/push; re-open closed P215.3.2e/f/g or P215.4a/b.
acceptance fixture:  §7 F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN,
                     F-CONCAT-UNKNOWN, F-VIRTUAL-NODE, F-PACKEDMD-PRECISION,
                     F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS,
                     F-LEGACY-SNAPSHOT-UNKNOWN (per-flag), F-PORT-A02-UNKNOWN,
                     F-STATS-UNKNOWN, F-EXACT-EMPTY-VS-UNKNOWN, F-PROFILE-PARITY,
                     F-BITS-ARGS, F-NAME-NONBIT, F-SCOPE-NO-LEAK, F-ARRAY-MISSING,
                     F-DYNAMIC-REGEX, F-BIT-HINT-ELEMENT, F-CONFIDENCE-UNKNOWN,
                     F-TRACE-DETAILED-UNKNOWN, F-EVIDENCE-UNKNOWN,
                     F-CONSISTENCY-UNKNOWN, F-WHOLE-BUS-RESIDUALS,
                     F-UNKNOWN-CLAIM-NEG (driver+bit+path), N-1..N-20.
baseline gate:       P215.3.2g closure required gate (439 passed / 6 deselected
                     + static gates; cache 5.22 / graph 79 / snapshot 1.0;
                     fingerprint 02d725af5728). This design card is not a gate.
variant matrix:      §7 (before/after + controls; all changed rows fail pre-fix).
consumer inventory:  §8 (exact files/functions/callers/projections/tests).
shared mechanism:    one `QueryOutcome`/`QueryUnknown` + shared semantic bit
                     identity/metadata precedence resolver; deterministic reason
                     table + merge rule; no call-site special cases.
version/snapshot:    no cache/graph/snapshot version bump; snapshot stays 1.0;
                     P215.5 owns v2/re-save/golden/contract sync; rationale §11.
closure dependency:  closed P215.3.2e/f/g + P215.4a/b give graph facts. P215.4c
                     cannot close producer/target-fact residual (P215.4d),
                     snapshot v2 (P215.5) or full acceptance (P215.6). See §5,
                     §12. Missing dependency -> explicit unknown, never patch.
design-review req.:  independent read-only pre-implementation design re-review
                     of this revised card + Rule Card + closure dependency;
                     P0/P1 closed before implementation; WIP/closure reviews per
                     CODE_REVIEW_PROTOCOL.md.
```

---

## 2. Observed baseline probes (read-only, base `6a5aedb7`; declaration-width and array-element rows re-probed at `6828942e` (r3), packed-member/nested-array/slice rows at `501a335b` (r5), code unchanged)

| Fixture | Probe | Observed at `6a5aedb7` |
|---|---|---|
| `and_expr`: `wire [7:0] s; assign s=a&b; assign y=s[3];` | `trace fanin top.s[3]` | `resolution=exact`, `precision=bus`, `coarse_fallback=true`, `driver_count=2`, `multi_driver=true`, `driver_conflict=possible`, drivers `[top.a, top.b]` (legacy op mapping; no `a[3]`/`b[3]` nodes) |
| same | `trace fanin top.y` depth=1 vs default | depth=1 drivers `[top.s[3]]` exact direct; default drivers `[top.a, top.b, top.s[3]]`, precision bit, conflict possible |
| same | `verify claim` `top.s[3] <- top.a`; `top.y <- top.a` transitive | both **verified** |
| `concat_off`: `logic [3:0] c; logic [15:8] h; assign h={c,4'hA};` | `trace fanin top.h[8]`/`[11]` | `resolution=bit_base_fallback`, `precision=bit`, drivers `["1'b0"]`/`["1'b1"]` from legacy `_literal_bits_at` expression regex |
| same | `trace fanin top.h[12]`/`[15]` | `resolution=bit_base_fallback`, `precision=bus`, `coarse_fallback=true`, drivers `[top.c]` |
| `packedmd` internal | `trace fanin top.arr[1]` | `resolution=exact`, `precision=bit` (wrong: 4-bit element), drivers `["1'b0", top.m[0], top.x[0]]`; claims `arr[1] <- top.x[0]`/`<- top.m[0]` transitive verified |
| `packedmd` output-port variant | graph + trace + profile | node `top.arr[1]` width=`None`, `extra={}`, `parent=top.arr`, direct edge `top.x -> top.arr[1]`; trace precision bit/virtual drivers; profile `bit={"select":"1","kind":"bit","offset":1,...}`; claim unknown via width-None guard |
| `slice_missing`: `y[7:4]=a` | `trace fanin top.y[3]` depth=1 vs default | depth=1 `[]`/unknown/bit_base_fallback/endpoint_fallback bus_fallback; default `[]`/unknown/bit_base_fallback |
| `depth_missing`: `b=a[0]; b=a[1];` | `trace fanin top.b[0]` | depth=1 `[]`; depth=2/default maps `[a[0],a[1]]` conflict possible (depth mismatch) |
| `missing_struct`: `p={x,8'h00};` | `trace fanin top.p.b[0]` | `bit_base_fallback`, precision bit, drivers `["1'b0"]`, `driver_count=0`, claim unknown; `top.p.b` empty |
| `portbus`: `sub u(.a(a),.y(y))` | `trace fanin top.y[3]` / `top.u.y[3]` | exact bit nodes/drivers; A02 instance-port claims unknown |
| `wire_ext`: `a=4'b1010; b=a;` | `trace fanin top.b` | `[4'b1010, top.a]`, precision bus, `dc=1`, `conflict=possible` |
| `override`: `w=a; w[3]=a[4];` | `trace fanin top.w` / `top.w[3]` | whole `[top.a, top.a[3]]` conflict possible; bit `[top.a[3], top.a[4]]` conflict possible |
| `bridge`: `sub u_sub(.y(y[7:4]))` | `trace fanin top.y[4]` | `[top.a[0], top.u_sub.a[0]]`, `dc=0`, `conflict=possible`, claims unknown layout |
| `dynamic`/array | `trace fanin top.mem[15]` / session | missing unpacked array element currently classified via bit_base_fallback path; GraphSession drivers/loads no precision/unknown fields |
| declaration widths / placeholders / slice (r3 P1 evidence, fresh graph, all legacy flags false) | node metadata + `trace fanin`/claim | `logic [1:0] q` -> `top.q width=(1,0) parent=None extra={}`; `output logic [1:0] sel` -> `top.sel width=(1,0) parent=None extra={}`; `logic [1:0] fsm_state` (always_ff) -> `width=(1,0) parent=None extra={}`; `logic [3:0] w` -> `width=(3,0) parent=None extra={}`; `logic [1:0][3:0] arr; arr[1]=x` -> `top.arr width=(7,0) parent=None extra={}` (no is_array/layout_source), `top.arr[1] width=(1,0) parent=top.arr extra={}` (placeholder); output-port variant `top.arr[1] width=None parent=top.arr extra={}`; `top.a[1:0]` range slice -> `width=(1,0) parent=top.a extra={layout_source:semantic, ref_select:range}`; current fresh exact: `top.q` bus drivers `[top.a[1:0]]` dc=1, `top.fsm_state` bus drivers `[top.d]` dc=1, claim `top.fsm_state <- top.d` verified |
| unpacked array element shapes (r4 P1/P2-1 evidence; shape-dependent, fresh graph, all legacy flags false) | node metadata + `trace fanin`/claim | `logic [1:0] mem4 [0:3]` read/referenced element (`assign o=mem4[2]`): `top.mem4 width=(1,0) parent=None extra={is_array:true, layout_source:semantic, layout_ref:top.mem4}`; `top.mem4[2] width=(1,0) parent=top.mem4 extra={layout_source:semantic, layout_ref:top.mem4[2], ref_select:element, array_element:true}` (semantic-marked). Write-only element (`always_comb mem4[0]=d`, never read): `top.mem4[0] width=(1,0) parent=top.mem4 extra={array_element:true}` (NO per-node semantic marker; parent authoritative semantic array layout/declared packed width). Write-only-only array (`logic [1:0] m [0:3]; always_comb m[0]=d;`, element never read): `top.m width=(1,0) parent=None extra={is_array:true}` (no layout_source semantic), `top.m[0] width=(1,0) parent=top.m extra={array_element:true}`. Output unpacked array write-only (`output logic [1:0] mo [0:3]`): `top.mo width=(1,0) extra={array_count:4, is_array:true}`, `top.mo[0] width=(1,0) parent=top.mo extra={array_element:true}`. Current fresh exact for both write-only `top.m[0]` (mem write-only fixture m[0]=d) and read `top.m[1]`: resolution exact, precision bus, coarse_fallback false, drivers `[top.d]`, dc=1, conflict none, query_unknown None; claim `top.m[0] <- top.d` verified. Scalar unpacked array `logic s [0:3]`: parent `top.s width=(0,0) extra={is_array:true}`, elements `(0,0) extra={array_element:true}` (known numeric scalar, not (1,0)) |
| packed-member shapes (r5 P1 evidence; fresh graph, all legacy flags false) | node metadata + `trace fanin`/claim | packed struct `typedef struct packed { logic [1:0] f; logic g; } s_t; s_t s; always_comb s.f=d; assign o=s.f` (plus write-only variant without the read): `top.s width=(2,0) parent=None extra={}`; `top.s.f width=(1,0) parent=top.s bit_range='[2:1]' parent_bit_start=2 parent_bit_end=1 extra={packed_member:true}`; `top.s.g width=(0,0) parent=top.s bit_range='[0]' pbs=0 pbe=0 extra={packed_member:true}`; nested packed struct `inner_t i; outer_t s; always_comb s.i.f=d`: `top.s.i width=(2,0) parent=top.s bit_range='[4:2]' pbs=4 pbe=2 packed_member`, `top.s.i.f width=(1,0) parent=top.s.i bit_range='[2:1]' pbs=2 pbe=1 packed_member`, `top.s.i.g width=(0,0) packed_member`; unpacked struct `typedef struct { logic [1:0] f; logic g; } su_t; su_t s; always_comb s.f=d`: `top.s width=None parent=None extra={}`, `top.s.f width=(1,0) parent=top.s bit_range='[1:0]' pbs=1 pbe=0 packed_member`, `top.s.g width=(0,0) parent=top.s bit_range='[2]' pbs=2 pbe=2 packed_member`; struct array `s_t s [0:3]; always_comb s[0].f=d`: `top.s[0] width=(2,0) parent=top.s extra={array_element:true}`, `top.s[0].f width=(1,0) parent=None extra={}` (ordinary unmarked 2-bit bus). Current fresh exact: `top.s.f` read and write-only resolution exact, precision bus, coarse_fallback false, bit_fallback false, dc=1, multi_driver false, conflict none, query_unknown None, drivers `[top.d]`, claim `top.s.f <- top.d` verified; `top.s.i.f` exact bus drivers `[top.d]`; `top.s.g` exact bit dc=1 conflict none drivers `[top.d]` claim verified; unpacked struct `top.s.f` trace exact bus dc=1 drivers `[top.d]` (current claim unknown via legacy parent width-None guard; shared resolver r5 classifies it known member bus) |
| nested array chains + parented slice (r5 P1/P2-1 sanity; fresh graph, all legacy flags false) | node metadata + `trace fanin`/claim | 2D write-only `logic [1:0] m [0:1][0:3]; always_comb m[0][0]=d;`: `top.m width=(1,0) parent=None extra={is_array:true}`, `top.m[0] width=None parent=top.m extra={array_element:true}`, `top.m[0][0] width=(1,0) parent=top.m[0] bit_range/pbs/pbe=None extra={}`; 2D read+write `always_comb begin m[0][0]=d; m[0][1]=d; end assign o=m[0][1];`: `top.m[0] width=(1,0) parent=top.m extra={layout_source:semantic, layout_ref:top.m[0], ref_select:element, array_element:true}`, `top.m[0][0] width=(1,0) parent=top.m[0] extra={}`, read `top.m[0][1] width=(1,0) parent=top.m[0] extra={layout_source:semantic, layout_ref:top.m[0][1], ref_select:element}` (no array_element flag); 3D write-only `logic [1:0] m [0:1][0:2][0:3]; always_comb m[0][0][0]=d;`: root `top.m width=(1,0) is_array`, `top.m[0] width=None array_element`, `top.m[0][0] width=None parent=top.m[0] extra={}`, leaf `top.m[0][0][0] width=(1,0) parent=top.m[0][0] br/pbs/pbe=None extra={}`; 3D read snapshot same plus semantic-marked read leaf; nested scalar array `logic m [0:1][0:3]`: root `(0,0) is_array`, `top.m[0] (0,0) ref_select=element array_element`, element `top.m[0][0] (0,0) br='[0]' pbs=0 pbe=0 extra={}`, bit child `top.m[0][0][1] (0,0) ref_select=bit br='[1]' pbs=1 pbe=1`; parented slice `logic [7:0] w; always_comb w[1:0]=d;`: `top.w width=(7,0) parent=None extra={}`, `top.w[1:0] width=(1,0) parent=top.w br='[1:0]' pbs=0 pbe=1 extra={}` (known slice bus, NOT placeholder). Current fresh exact: 2D/3D write-only+read elements resolution exact, precision bus, coarse_fallback true (legacy bracket heuristic; r5 §3.4 exact-row expects false for whole element bus), bit_fallback false, dc=1, multi_driver false, conflict none, query_unknown None, drivers `[top.d]`, claims `top.m[0][0] <- top.d`/`top.m[0][1] <- top.d`/`top.m[0][0][0] <- top.d` verified; parented slice `top.w[1:0]` exact bus, coarse_fallback false, dc=0 (current stats quirk; drivers `[top.d]`), claim verified; internal packedmd `top.arr[1] width=(1,0) parent=top.arr br/pbs/pbe=None extra={}` (no is_array/array_element/packed_member on node/parent) is the placeholder negative control |

---

## 3. Semantic Rule Card

### 3.1 Input facts

```text
nodes:   TraceNode id/kind/width/parent/parent_bit_start/parent_bit_end/
         bit_range/extra(layout_source, layout_ref, ref_select, array_element,
         is_array, packed_member, dynamic, function_call, port_derived,
         procedural_layout).
edges:   TraceEdge kind (DRIVER/CONNECTION/BIT_SELECT/CLOCK/RESET/...),
         precision, src_end/dst_end, source(SignalSource), expression,
         expr_id + ExpressionStore Expr, extra.resolved_driver,
         extra.typed_parent*/typed_applicability* markers, condition,
         condition_chain, assignment_id, source_location.
graph:   SignalGraph node/edge set, expression_store, legacy snapshot flags
         (legacy_port_layout, legacy_element_layout, legacy_expression_layout,
         legacy_procedural_layout, legacy_typed_applicability), authority
         markers.
query:   requested signal id + optional --bits / depth / module scope;
         direction; CLI/compact/GraphSession/profile/evidence/impact/paths/
         dataflow/consistency; claims driver/bit/path/connection.
```

### 3.2 One concrete shared result API (P1-1)

```text
New shared module (name may change only if one authority remains):
  trace/core/query/query_provenance.py

@dataclass(frozen=True)
class QueryUnknown:
    kind: str                  # closed 21-kind enum, reason table below
    reason: str                # deterministic constant from kind->text map
    dependencies: tuple[str, ...] = ()   # sorted conservative graph ids only

@dataclass(frozen=True)
class QueryOutcome:
    nodes: tuple[TraceNode, ...]   # EXACT graph facts only (no conservative)
    unknown: QueryUnknown | None   # None = exact; non-None absorbs query result
    @property
    def exact(self) -> bool: return self.unknown is None

Resolution/identity result (shared by resolve_signal and all callers):
@dataclass(frozen=True)
class TargetOutcome:
    requested: str
    resolved_signal: str | None    # canonical id or requested canonical id
    resolution: str                # exact|relative|segment_gap_accepted|
                                   # bit_unknown|packed_element_missing|
                                   # array_element_missing|unresolved_layout|
                                   # not_found|ambiguous|internal
    ok: bool                       # true = query valid (may be explicit unknown)
    node: TraceNode | None
    unknown: QueryUnknown | None   # explicit unknown for missing/unknown target
```

Resolution / kind naming rule (P2-1/P2-5; single rule, no per-surface drift):

```text
TargetOutcome.resolution closed enum:
  exact | relative | segment_gap_accepted | bit_unknown |
  packed_element_missing | array_element_missing | unresolved_layout |
  not_found | ambiguous | internal
- An EXISTING graph node keeps identity resolution exact/relative/
  segment_gap_accepted even when QueryOutcome.unknown is non-None; UNKNOWN is
  carried by precision="unknown" + query_unknown (or retained marker), never
  by rewriting identity. Consumers MUST check precision/query_unknown before
  treating resolution as an exact outcome; resolution=exact alone never proves
  exact.
- A missing target or unresolved base layout uses the matching enum token
  bit_unknown / packed_element_missing / array_element_missing /
  unresolved_layout (identity errors use not_found/ambiguous ok=false).
- trace rows, trace compact, trace profile, GraphSession, evidence and claim
  target resolution all use TargetOutcome.resolution. `--bits`
  normalize_endpoint `kind` uses bit|range|bus for an exact span; for UNKNOWN
  it uses the SAME missing/unresolved tokens:
    missing packed bit OR missing packed range      -> bit_unknown
    missing packed-multidimensional element         -> packed_element_missing
    missing unpacked array element                  -> array_element_missing
    missing target base layout unresolved, OR
      existing node whose outcome is UNKNOWN
      (width None / layout_source unknown / extra.placeholder /
       closed placeholder shape / legacy flag) -> unresolved_layout
  --bits unknown emits resolved:null, precision:"unknown",
  coarse_fallback:false, query_unknown.kind = actual reason; removed tokens:
  bit_base_fallback, bit_fallback as kind, range_fallback, range_unknown,
  array_element_unknown.
- Mapping for an existing node with UNKNOWN outcome:
    trace/profile/GraphSession/evidence resolution = exact|relative (identity)
      + precision:"unknown" + query_unknown.kind = <reason> (unknown_layout or
      legacy_snapshot_* etc.)
    --bits/impact endpoint guard kind/resolution = unresolved_layout
      + resolved/resolved_signal null + precision:"unknown" +
      query_unknown.kind = same <reason>
  Both surfaces report the same query_unknown.kind/reason and never traverse
  the unknown target or base bus. F-PACKEDMD-PRECISION /
  F-LEGACY-SNAPSHOT-UNKNOWN / F-PROFILE-PARITY / F-BITS-ARGS assert this exact
  split.
```

```text
Propagation / reset / read ordering (no mutable last_* semantic authority):
  - SignalTracer.trace_fanin_outcome(...) / trace_fanout_outcome(...) return an
    immutable QueryOutcome; UnifiedTracer exposes the same outcome methods;
    trace_fanin_detailed_outcome(...) returns (DriverInfo exact-only list,
    QueryOutcome); no profile/fanin-fanout ordering dependence (profile calls
    fanout then reads its returned outcome; no shared last_* state).
  - Public list APIs trace_fanin/trace_fanout/trace_fanin_detailed and
    LoadTracer.trace return ONLY outcome.nodes (exact graph facts); SignalChain/
    DriverChain/LoadChain gain optional query_unknown field (and precision for
    chain) so public detailed APIs expose unknown. trace_fanin/trace_fanout
    continue to be compatibility wrappers; semantic consumers (CLI, verify,
    profile, session, driver_stats, consistency) MUST use outcome APIs or the
    shared resolver, never last_* attributes.
  - Existing last_endpoint_fallback is removed with endpoint_fallback.py; any
    transient compatibility accessor is not a semantic input.
  - Shared query_provenance helpers:
      semantic_bit_index(graph, node_id) -> int | None  (metadata only)
      semantic_node_precision(node) -> bit|bus|constant|unknown
      resolve_target(graph, raw) -> TargetOutcome (query-input shape parsing
        only; no parent-bus answer)
      evaluate_unknown(graph, node_id/ref/edge, context) -> QueryUnknown | None
      merge_unknown(a, b) -> deterministic winner (reason rank, §3.3)
      target_outcome(graph, ...) / bit_mapping_outcome(graph, ...)
  - UNKNOWN absorption across recursion: if any visited deciding mapping/
    dependency/endpoint is UNKNOWN, the returned QueryOutcome.unknown is
    non-None, even if a local direct edge is exact (mixed exact-local + unknown-
    transitive row). Quantum of scope: depth=1 stops at direct graph edges and
    does not expand a source's parent mapping; default/deeper recursion absorbs
    UNKNOWN when expanding that source.
  - Exact vs conservative representation (P1-2):
      QueryOutcome.nodes / outcome exact lists contain exact graph nodes only.
      Conservative coarse dependency nodes are NEVER in drivers/loads; they are
      sorted ids in QueryUnknown.dependencies (only when nonempty).
      On an UNKNOWN outcome, exact nodes collected from exact local edges may
      remain in outcome.nodes (partial exact subset), but the row is precision
      unknown and every claim returns unknown before membership (so members do
      not prove anything). Conservative deps never enter stats/membership.
  - Deterministic reason selection (P2-5):
      closed enum ranked; if multiple UNKNOWN apply, merge_unknown picks the
      lowest rank number; within one kind text is constant.
      Rank order (highest priority first):
        1 legacy_snapshot_port_layout
        2 legacy_snapshot_element_layout
        3 legacy_snapshot_expression_layout
        4 legacy_snapshot_procedural_layout
        5 legacy_snapshot_typed_applicability
        6 bit_node_missing
        7 packed_element_missing
        8 array_element_missing
        9 unresolved_layout
       10 unknown_layout
       11 port_connection_unresolved
       12 packed_member_unknown_mapping
       13 legacy_expression_mapping
       14 unsupported_expression_mapping
       15 missing_driver_contract
       16 task_formal_unmodeled
       17 no_resolved_driver
       18 dynamic_index
       19 function_call
       20 runtime_system_call
       21 coarse_non_applicable_edge
      legacy_expression_mapping vs unsupported_expression_mapping precedence:
        - edge/expression has no accepted typed IR (op outside Shift/Slice/Cast/
          Ternary/Concat or no expr_id/store) and relies on legacy source.op/
          expression-string/concat parsing -> legacy_expression_mapping;
        - edge/expression has accepted IR but output_source_bits/
          input_output_bits returns None or mapping cannot be established ->
          unsupported_expression_mapping.
```

Closed reason enum (no `<family>` placeholder; P1-4/P2-5):

| kind | deterministic reason text | primary trigger |
|---|---|---|
| `legacy_snapshot_port_layout` | `legacy snapshot port layout is untrusted` | `legacy_port_layout` + port/port_derived node/ref/endpoint |
| `legacy_snapshot_element_layout` | `legacy snapshot element layout is untrusted` | `legacy_element_layout` + non-semantic element/select node |
| `legacy_snapshot_expression_layout` | `legacy snapshot expression layout is untrusted` | `legacy_expression_layout` + driver missing or ref.select != None |
| `legacy_snapshot_procedural_layout` | `legacy snapshot procedural layout is untrusted` | `legacy_procedural_layout` + class/function/formal node |
| `legacy_snapshot_typed_applicability` | `legacy snapshot typed applicability is untrusted` | `legacy_typed_applicability` + bit-level DRIVER query/claim |
| `bit_node_missing` | `bit node missing; explicit unknown (no parent-bus fallback)` | missing packed bit/range target |
| `packed_element_missing` | `packed element node missing; explicit unknown` | missing packed multidim element target |
| `array_element_missing` | `unpacked array element missing; explicit unknown` | missing unpacked array element target |
| `unresolved_layout` | `target layout is unresolved; explicit unknown` | missing node whose base layout cannot classify bit/element/range |
| `unknown_layout` | `node layout is unknown; explicit unknown` | existing node width None, `layout_source=="unknown"`, `extra.placeholder` truthy, legacy flag, unresolved CLOSED placeholder shape (typed array-chain/packed-member context with non-authoritative/unknown/broken/ambiguous root/parent/width-missing/mismatch, or residual unmarked bit-metadata-less (1,0) parent non-None packedmd placeholder shape such as `top.arr[1]` with non-array/non-semantic parent), or missing/placeholder layout metadata; NOT unmarked top-level declaration numeric widths `[1:0]`/`[3:0]`, NOT semantic/ref_select-marked (1,0) ranges/bits, NOT unmarked write-only array_element/nested array-chain (1,0) child inheriting authoritative parent semantic array root/declared packed width, NOT complete typed `packed_member` (read or write-only; packed or unpacked struct parent), NOT parented slice/bit with bit_range/pbs/pbe metadata (`top.w[1:0]` known slice bus) |
| `port_connection_unresolved` | `instance port connection is unresolved until typed connection provenance` | fresh A02 port typed fallback |
| `packed_member_unknown_mapping` | `packed member parent mapping is unresolved` | packed member source participation None |
| `legacy_expression_mapping` | `legacy expression mapping has no typed provenance; explicit unknown` | unsupported/string-only legacy op mapping |
| `unsupported_expression_mapping` | `expression mapping is unsupported by typed IR; explicit unknown` | accepted IR op but mapping None |
| `missing_driver_contract` | `driver contract is missing; explicit unknown` | claim-relevant missing_driver without proven layout/typed fill |
| `task_formal_unmodeled` | `task formal/output is not modeled; explicit unknown` | task-formal shape |
| `no_resolved_driver` | `no resolved driver is available; explicit unknown` | no-resolved-driver coarse shape |
| `dynamic_index` | `runtime dynamic index determines value; unknown` | dynamic value path |
| `function_call` | `function call layout/value is unresolved` | function-call result/condition |
| `runtime_system_call` | `runtime system call determines value; unknown` | $random/etc |
| `coarse_non_applicable_edge` | `coarse non-applicable shape has no typed bit mapping; explicit unknown` | non-applicable coarse edge bit query |

### 3.3 Node metadata precedence (P1-5)

```text
The shared semantic bit-identity resolver is the ONLY authority. No id-suffix,
name, or default width decides bit identity. Precedence for a queried node:

1. Legacy snapshot guard predicate (per-flag table §3.5) applies -> UNKNOWN
   with that exact legacy_snapshot_* kind (rank 1-5), no exact drivers/loads.
2. Target node missing (node None):
   a. base id absent/ambiguous -> resolution not_found/ambiguous (identity error,
      ok=false, not query unknown; existing suggestions/candidates behavior).
   b. base is unpacked array (`extra.is_array` on base or array_element parent
      chain) or suffix is a non-packed element index -> resolution
      `array_element_missing`, ok=true, precision unknown,
      kind array_element_missing; NEVER parent-bus bit fallback.
   c. base semantic layout is packed multidim element (shared layout resolver /
      ref_select=element / packed_dims) -> resolution `packed_element_missing`,
      ok=true, kind packed_element_missing; no fabricated flat bit.
   d. base is known packed declaration and suffix is a valid bit/range syntax
      (query-input parsing only) -> resolution `bit_unknown`, ok=true,
      bit_fallback=true, kind bit_node_missing; NO parent-bus traversal.
   e. base exists but layout metadata is None / `layout_source=="unknown"` /
      extra.placeholder / closed placeholder shape / unknown -> resolution `unresolved_layout`,
      ok=true, bit_fallback=false (base layout unknown, not a proven missing
      packed bit), kind unresolved_layout; no base answer.
   f. suffix contains runtime/dynamic index -> kind dynamic_index (existing
      dynamic marker preserved; no bit fallback).
3. Node exists: evaluate metadata in this order:
   a. Explicit authoritative unknown marker: `extra.layout_source=="unknown"`
      (LAYOUT_SOURCE_UNKNOWN; has_authoritative_layout true) -> UNKNOWN
      unknown_layout regardless of any leftover non-None width; never widened/
      backfilled/classified bit or bus (P2-6).
   b. Typed element/member resolution: node has typed element/member
      metadata (`extra.array_element` truthy with parent node, OR unmarked
      nested array-chain leaf, OR `extra.packed_member` truthy with parent
      node). No unmarked node with `parent is not None` ALONE enters this step.
      1. array_element with per-node semantic marker present
         (`extra.layout_source=="semantic"` or `extra.layout_ref`/`ref_select`
         present): element-level bus if semantic width known (e.g.
         read/referenced `logic [1:0] mem4 [0:3]` node `top.mem4[2]`
         width=(1,0), parent=top.mem4, extra={layout_source:semantic,
         layout_ref:top.mem4[2], ref_select:element, array_element:true} =>
         known element bus); semantic width None -> unknown_layout; never bit.
         Semantic-marked nested read leaves (`ref_select:element`, no
         array_element flag) are also classified by step 3c as known element
         bus (width>1) or step 3c bit metadata when ref_select:bit.
      2. array_element without per-node semantic marker, OR unmarked nested
         array-chain leaf (fresh write-only element, e.g.
         `extra={'array_element': True}` only, or nested 2D/3D leaf
         `top.m[0][0]`/`top.m[0][0][0]` with width=(1,0), parent
         top.m[0]/top.m[0][0], extra={}): resolve declared packed width by
         walking the parent chain to the authoritative unpacked-array root.
         Chain shape:
           - target has no per-node semantic marker and no packed_member flag;
             target width known numeric non-None; target eq root declared
             packed width. Unmarked nested-chain leaf has no bit-select
             metadata (bit_range/pbs/pbe None); array_element flag path still
             applies when present.
           - each ancestor between target and root is a structural element
             wrapper: existing graph node; `layout_source != "unknown"`; not
             legacy snapshot flag UNKNOWN (§3.5); no bit-select metadata
             (bit_range/pbs/pbe all None); `extra.array_element` truthy OR
             `ref_select=="element"` OR unmarked width-None wrapper (extra
             free of conflicting semantic/typed flags such as function_call/
             dynamic/placeholder); a known numeric width on an intermediate
             MUST equal root declared packed width; width None is allowed for
             the wrapper.
           - root is the authoritative unpacked-array layout: existing graph
             node; `extra.is_array` truthy OR `extra.layout_source=="semantic"`
             (packed-multidim parent extra={} is NOT an authoritative array
             root); `layout_source != "unknown"`; not legacy snapshot flag
             UNKNOWN (§3.5); root declared packed width known numeric non-None
             (root width==(1,0) with is_array is a valid declared 2-bit width,
             not a placeholder sentinel; (0,0) scalar root valid).
           Direct 1D element: parent is root. Nested 2D
           `top.m[0][0]`: `top.m[0]` width=None array_element -> root `top.m`
           width=(1,0) is_array. Nested 3D `top.m[0][0][0]`: `top.m[0][0]`
           width=None unmarked wrapper -> `top.m[0]` width=None array_element
           -> root `top.m` width=(1,0) is_array.
           Classification: root authoritative AND target width known numeric
           non-None AND target width equals root declared packed width ->
           KNOWN element: width (1,0) or >1 => element bus (exact whole-target
           precision bus); width (0,0) => known scalar element; unmarked is
           NOT placeholder; no per-node marker required; never bit projection
           for width>1.
           Otherwise (no authoritative root; parent/missing node; unknown or
           legacy root/intermediate; non-structural intermediate; parent/
           target width None/placeholder/unknown; target/root width mismatch;
           ambiguous chain) -> UNKNOWN unknown_layout; never bit. Internal
           packedmd `top.arr[1]` (parent top.arr extra={} no is_array/
           layout_source) has no authoritative root -> unknown_layout;
           output-port width None -> unknown_layout.
      3. packed_member typed member resolution (`extra.packed_member` truthy;
         packed struct `top.s.f`/`top.s.g`/nested `top.s.i.f`, unpacked
         struct `top.s.f`/`top.s.g`): complete typed member layout is
         authoritative without a semantic marker. Valid iff:
           - parent node exists in graph; parent.extra.layout_source !=
             "unknown"; parent not legacy snapshot flag UNKNOWN (§3.5);
           - node width known numeric non-None; bit_range non-None;
             parent_bit_start and parent_bit_end both ints non-None;
           - width length abs(msb-lsb)+1 equals member span length
             abs(parent_bit_start-parent_bit_end)+1;
           - if parent declared width is known numeric non-None, member span
             [min(pbs,pbe), max(pbs,pbe)] is within parent offsets
             0..abs(parent_msb-parent_lsb) (parent (2,0) -> 0..2; member
             [2:1] and [0] in bounds). Parent width None is accepted when the
             typed member metadata itself is complete/consistent: unpacked
             struct parent `top.s` width None, `top.s.f` width=(1,0) br=[1:0]
             pbs=1 pbe=0 packed_member -> known 2-bit member bus (current trace
             exact bus); `top.s.g` (0,0) br=[2] pbs=2 pbe=2 -> known bit.
           Valid complete member: width (1,0) or >1 => known member bus (exact
           whole-target precision bus); width (0,0)/length 1 => known bit
           (`top.s.g`/`top.s.i.g`). Never unknown when complete typed metadata;
           no parent-non-None heuristic.
           Otherwise (missing/unknown/legacy parent; width None; missing
           bit_range/pbs/pbe; width-length/span mismatch; span out of parent
           bounds; ambiguous metadata) -> UNKNOWN unknown_layout; never bit.
      4. Otherwise (typed array_element/packed_member context invalid/
         unknown/ambiguous as above) -> UNKNOWN unknown_layout; never bit.
   c. Semantic layout marker (`extra.layout_source=="semantic"` or
      `extra.layout_ref`/`ref_select` present) OR known numeric width tuple
      (not None, not closed placeholder (1,0)), excluding typed
      array_element/packed_member nodes already classified by step 3b:
        - width None with semantic marker -> unknown_layout UNKNOWN (even if
          direct edge exists).
        - width equal scalar (msb==lsb, e.g. (0,0)) with parent None or scalar
          context -> semantic 1-bit scalar (exact control `assign q=a`).
        - width==1 (abs(msb-lsb)+1==1) or parent_bit_start==parent_bit_end or
          semantic single-bit bit_range/ref_select bit -> semantic bit.
        - width >1 / range / element / struct member bus -> semantic bus/element
          (not bit; no bit-level exact claim without typed bit mapping).
        - a semantic/ref_select marker makes a known range/element width (e.g.
          `top.a[1:0]` width=(1,0) + ref_select range) a known bus, not the
          placeholder sentinel.
   d. Existing node without a semantic marker and not resolved by 3b
      (no layout_source semantic/layout_ref/ref_select; no typed array_element/
      packed_member/array-chain context), classify by numeric width + CLOSED
      placeholder predicate:
        - width None -> unknown_layout UNKNOWN (captures output-port packed
          multidim element `arr[1]` width=None with direct edge: not bit, not
          bus; any metadata-less width None).
        - CLOSED placeholder predicate (no blanket `parent is not None`):
          (i) `extra.layout_source=="unknown"` (already 3a) or legacy snapshot
              flag predicate (§3.5) matches this node (already step 1);
          (ii) `extra.ref_select` present (not None) without valid semantic
               marker classification (already 3b/3c);
          (iii) `extra.placeholder` truthy (edge-placeholder node);
          (iv) `extra.array_element` truthy or array-chain shape that failed
               3b validation (non-authoritative/unknown/ambiguous/legacy root,
               broken/non-structural chain, width None/mismatch);
          (v) `extra.packed_member` truthy that failed 3b validation (missing/
              unknown/legacy parent, width None, incomplete/inconsistent
              member metadata, width/span mismatch, out-of-bounds span);
          (vi) residual internal packedmd element placeholder shape:
               width==(1,0) AND `parent is not None` AND bit_range,
               parent_bit_start and parent_bit_end ALL None AND no semantic
               marker AND not array_element/packed_member/array-chain AND
               parent chain has no authoritative array root (e.g. internal
               packedmd `top.arr[1]` width=(1,0), parent=top.arr, extra={},
               parent packed-multidim extra={} has no is_array/layout_source
               marker). This is the ONLY residual parent-based placeholder
               shape; closed to unmarked bit-metadata-less (1,0) nodes with
               no typed array/member authority. `parent is not None` alone is
               NOT placeholder context: complete packed_member (3b.3),
               unpacked array element/nested array-chain (3b.1/3b.2), parented
               slice/bit (`top.w[1:0]` bit_range='[1:0]', pbs=0, pbe=1,
               width=(1,0) -> known slice bus; `top.d[0]` br='[0]', pbs=pbe=0
               -> known bit), and struct-array member `top.s[0].f` parent None
               (known unmarked 2-bit bus) are NEVER placeholder context.
          In this context (1,0) and width None are unknown_layout sentinels,
          never defaulted to 1-bit scalar or 2-bit bus; never bit.
        - width==(1,0) WITHOUT closed placeholder context -> KNOWN 2-bit whole
          bus: parent None, no array_element/ref_select/packed_member, no
          layout_source unknown, no legacy flag. Fresh declarations
          `logic [1:0] q`, `output logic [1:0] sel`, `logic [1:0] fsm_state`,
          `input logic [1:0] d`, struct-array member `top.s[0].f` all store
          width=(1,0), parent=None, extra={}; exact whole-bus targets (never
          unknown).
        - width==(0,0) with parent None and no array metadata -> canonical known
          scalar (P215.3.3b) -> semantic bit control.
        - width tuple known numeric >1 with parent None and no array metadata
          -> known whole bus (e.g. `logic [3:0] a`/`logic [3:0] w`
          width=(3,0), parent=None, bit_range=None, extra={}). `parent`/
          `bit_range`/`array_element` metadata are NOT required for whole-bus
          exactness: they only classify the element/slice/range/member subtype.
          Unmarked known width>1 with parent None is a known whole bus (exact
          whole-target traversal per P-4; no bit projection; no false unknown).
        - width tuple known numeric (not None, not unresolved placeholder
          (1,0)) with parent/bit_range metadata -> known range/slice/element/
          member subtype (e.g. `top.a[1]` width=(0,0) pbs=pbe=1 -> bit;
          `top.y[7:4]` width=(7,4) parent=top.y br=[7:4] -> slice bus;
          `top.w[1:0]` width=(1,0) parent=top.w br='[1:0]' pbs=0 pbe=1 ->
          known slice bus, not placeholder; array element resolved by 3b ->
          element bus; packed member resolved by 3b.3 -> member bus); exact
          whole-target graph facts per P-4; no bit projection. Missing
          parent/bit_range is normal for top-level declarations, never unknown;
          only width None / layout_source unknown / closed placeholder
          predicate (incl. residual bit-metadata-less (1,0) parent shape) /
          legacy flag yield unknown_layout.
   e. direct edge does NOT override unknown node layout: existing width-None
      node, layout_source=="unknown" node, or unresolved closed-placeholder
      node (incl. residual internal packedmd `top.arr[1]` shape / failed typed
      array/member context) with direct edge yields outcome UNKNOWN
      unknown_layout, exact drivers/loads empty, no fabricated bit identity;
      claims unknown (known array_element/nested array-chain/packed-member
      resolved by 3b is exact, not unknown).
4. Query-input suffix parsing distinguishes missing packed bit vs missing
   unpacked array element vs missing packed element vs unresolved layout by the
   base node semantic metadata above, never by treating every `[...]` as bit.
   Unmarked top-level declaration widths `[1:0]` (width=(1,0), parent None) and
   `[3:0]` (width=(3,0), parent None) are known whole buses (positive controls),
   not placeholder UNKNOWN; unmarked write-only array_element (1,0) and nested
   array-chain elements inheriting authoritative parent semantic array layout/
   declared packed width (step 3b.2) are known element buses positive controls,
   not placeholder UNKNOWN; complete typed packed_member (read/write-only;
   packed or unpacked struct; step 3b.3) is a known member bus/bit positive
   control, not placeholder UNKNOWN; parented slice/bit with bit metadata
   (`top.w[1:0]`) is a known bus/bit positive control. Only failed typed
   array/member context (non-authoritative/unknown/ambiguous/legacy parent/root,
   width-missing/mismatch, broken chain) and the residual unmarked bit-
   metadata-less (1,0) parent-non-None packedmd placeholder shape are
   placeholder UNKNOWN unknown_layout.
   Resolver status taxonomy is closed:
     exact | relative | segment_gap_accepted | bit_unknown |
     packed_element_missing | array_element_missing | unresolved_layout |
     not_found | ambiguous | internal
   (`bit_base_fallback` is removed; staged `bit_fallback` JSON boolean is
   retained: true ONLY for resolution bit_unknown, false otherwise. Existing
   nodes with UNKNOWN outcome preserve identity resolution exact/relative; the
   UNKNOWN state is carried by precision/query_unknown per §3.2 rule.)
```

### 3.4 Decision table (with basis and positive/negative fixtures; P2-5)

```text
| # | State | Basis (依据) | Result | Claims | Fixtures |
|---|---|---|---|---|---|
| 1 | known semantic bit/scalar node + exact direct graph edge/typed child (incl. real CONST fill) | P-1/P-2/P-3 graph fact | EXACT: exact node(s); bit precision; exact stats; no query_unknown | verified/contradicted allowed | F-TYPED-EXACT-CONTROLS, F-VIRTUAL-NODE fill, N-12 |
| 2 | existing semantic bit node + accepted typed IR mapping EXACT/NO_DEPENDENCY | P-2 accepted IR | EXACT/NO_DEP; exact mapped graph ids; no fabricated ids | verified/contradicted allowed | IR positive controls (Slice/Ternary/Shift/Concat), F-NAME-NONBIT negative |
| 3 | existing semantic bit node + legacy op/string/concat-only mapping (no accepted IR) | P-2 legacy map absent typed provenance | UNKNOWN `legacy_expression_mapping`; exact drivers exact-only subset (often []); conservative deps in query_unknown.dependencies; precision unknown; coarse_fallback=false; stats exact-subset; conflict unknown | unknown only (verified/contradicted forbidden) | F-LEGACY-EXPR-UNKNOWN, N-3, N-6 |
| 4 | existing semantic bit node + accepted IR op returns None/unmappable | P-2 accepted IR incomplete | UNKNOWN `unsupported_expression_mapping`; same representation as row 3 | unknown only | IR unknown control (test_p198_5), N-6 |
| 5 | exact local direct edge + UNKNOWN transitive dependency in recursive/default traversal | P-1/P-2 UNKNOWN absorption | UNKNOWN absorbing; exact local nodes remain in drivers/loads; conservative deps in query_unknown; precision unknown; stats exact direct subset; conflict unknown | any claim on recursive outcome unknown **before membership**; depth=1 direct-only claim can verify | F-LEGACY-EXPR-UNKNOWN `top.y` depth1 vs default, N-3/N-6 |
| 6 | existing semantic node, coarse non-applicable edge (no typed bit mapping) | P-2 coarse only | UNKNOWN `coarse_non_applicable_edge`; no bit mapping; exact-only []/graph facts; precision unknown | bit-level/subdriver claims unknown, not contradicted | known 2-bit array element (read mem4[2] or write-only mem4[0] inherited/nested chain) or packed struct member top.s.f bit-subdriver claim, F-WHOLE-BUS-RESIDUALS, N-6 |
| 7 | existing node layout unknown: width None OR layout_source=="unknown" OR extra.placeholder OR legacy flag OR closed placeholder predicate (failed typed array_element/nested array-chain/packed_member context: non-authoritative/unknown/ambiguous/legacy root/parent, width missing/mismatch, incomplete/inconsistent member metadata; OR residual internal packedmd unmarked bit-metadata-less (1,0) parent non-None shape `top.arr[1]`) OR direct edge on unknown layout | P-1 unknown layout | UNKNOWN `unknown_layout`; exact drivers/loads []; precision unknown; no bit metadata; coarse_fallback=false; resolution exact/relative identity (exists) + precision unknown + query_unknown | unknown only | F-PACKEDMD-PRECISION internal+output-port, F-PROFILE-PARITY, N-5 |
| 8 | existing known scalar node (msb==lsb scalar, parent None, e.g. (0,0)) | P-1 canonical scalar | semantic bit EXACT/control; exact driver from graph edge | verified allowed | F-TYPED-EXACT-CONTROLS scalar, F-NAME-NONBIT negative |
| 9 | existing known bit node (width1 / pbs equal / semantic bit range / complete packed-member bit `top.s.g`) | P-1 | semantic bit exact or UNKNOWN by edge mapping rows 3-6 | per outcome | F-NAME-NONBIT, F-PACKEDMD-PRECISION bit control, F-PACKED-MEMBER bit control |
| 10 | existing whole bus/slice/range/element/member/unpacked array element with known layout (incl. unmarked top-level declaration widths [1:0]=(1,0) parent None, [3:0]=(3,0) parent None, parented slice `top.w[1:0]` width=(1,0) br=[1:0] pbs=0 pbe=1, read/referenced semantic array element mem4[2]/nested `top.m[0][1]` width=(1,0), unmarked write-only 2-bit array element mem4[0]/top.m[0] and nested 2D/3D `top.m[0][0]`/`top.m[0][0][0]` inheriting authoritative parent semantic array root/declared packed width, and complete typed packed-member read/write-only `top.s.f`/nested `top.s.i.f`/unpacked `top.s.f` member bus) | P-4 whole-target | bus/element/member graph traversal (coarse edge valid whole fact); precision bus; no bit mapping; exact stats as whole target; fresh declaration widths, parented slice, unmarked write-only/nested array element under authoritative array root, and complete packed-member types are known buses/elements/members never UNKNOWN | whole direct claims verified; bit-subdriver claim through coarse edge unknown (row 6) | F-TYPED-EXACT-CONTROLS [1:0]/[3:0] + slice + write-only/nested 2-bit unpacked element + packed struct member, F-PACKED-MEMBER read+write-only + nested + unpacked struct, F-ARRAY-MISSING read+write-only mem[0] + nested 2D/3D controls, F-SCOPE-NO-LEAK |
| 11 | missing packed bit target | P-1 / resolution precedence 2d | resolution `bit_unknown`, bit_fallback=true, precision unknown, drivers/loads [], query_unknown `bit_node_missing`; no parent-bus traversal; depth1/default same | driver/bit/path claims unknown, never contradicted | F-MISSING-BIT, F-DEPTH-PARITY, F-CONCAT-UNKNOWN, F-VIRTUAL-NODE, N-1/N-2/N-4 |
| 12 | missing packed multidim element target | resolution 2c | resolution `packed_element_missing`, bit_fallback=false, precision unknown, query_unknown `packed_element_missing`; no flattened bit/base | unknown only | F-NAME-NONBIT packed element missing, F-ARRAY-MISSING, N-4 |
| 13 | missing unpacked array element target | resolution 2b | resolution `array_element_missing`, bit_fallback=false, precision unknown, query_unknown `array_element_missing`; no bit fallback/silent known-empty | unknown only | F-ARRAY-MISSING, N-4 |
| 14 | missing target with base layout unresolved/unknown/unresolved placeholder shape (1,0)/width None | resolution 2e | resolution `unresolved_layout`, precision unknown, query_unknown `unresolved_layout`; no bit/bus default | unknown only | F-NAME-NONBIT metadata-less, F-UNKNOWN-LAYOUT, N-5 |
| 15 | missing base / unrelated id | resolver identity | resolution not_found/ambiguous, ok=false (identity error, not bit unknown); suggestions/candidates unchanged | unknown kind unresolved_endpoint (claim-only token, no query_unknown) | existing resolution tests |
| 16 | legacy snapshot flag family predicate (§3.5) | P-5 stale snapshot | UNKNOWN with exact `legacy_snapshot_*` kind; exact drivers/loads []; precision unknown; existing node resolution identity exact/relative + precision unknown + query_unknown; no invented layout; stats 0/false/conflict unknown | unknown regardless of marker | F-LEGACY-SNAPSHOT-UNKNOWN (5 flags), N-7 |
| 17 | fresh A02 port typed fallback | P-? explicit guard | UNKNOWN `port_connection_unresolved`; explicit guard retained; query_unknown emitted; machine.unknown_kind = port_connection_unresolved = query_unknown.kind | unknown | F-PORT-A02-UNKNOWN, N-8 |
| 18 | packed-member mapping undecidable | P-? tri-state None | UNKNOWN `packed_member_unknown_mapping`; conservative parent deps only in query_unknown.dependencies; no exact driver/claim | unknown | unknown struct/func tests, N-11 |
| 19 | dynamic / function call / runtime system call without legacy/bit unknown | P-? existing markers | precision unknown; existing dynamic_index/function_call/runtime_system_call markers preserved; no query_unknown emitted for marker-only rows (golden compatibility); claim unknown_kind may be the marker kind (no query_unknown) or existing verifiable guard | unknown where deciding fact opaque; existing guards | F-DYNAMIC-REGEX, existing P208.2c/P194.5a controls, N-16 golden |
| 20 | packed member proven nonparticipating / exact node absent edge | NO_DEPENDENCY | proven empty/excluded; may be contradicted | contradicted allowed only when proven | P215.4b `p.b <- top.x`, N-11 |
```

```text
Producer preconditions (query may rely only on these):
  P-1 semantic node identity/metadata precedence §3.3 (width None /
      layout_source=="unknown" / extra.placeholder / closed placeholder
      predicate (failed typed array_element/nested array-chain/packed_member
      context or residual bit-metadata-less (1,0) parent-non-None packedmd
      placeholder shape) / missing metadata -> UNKNOWN; unmarked top-level
      numeric widths incl. (1,0) parent None and (3,0) parent None are known
      whole buses; unmarked write-only array_element (1,0) and nested 2D/3D
      array-chain elements inheriting authoritative parent semantic array
      root/declared packed width are known element buses; complete typed
      packed_member (read/write-only; packed or unpacked struct parent) is a
      known member bus/bit; parented slice/bit with bit_range/pbs/pbe metadata
      is known slice/bit; scalar/bit/bus/element/member classified from
      metadata only; no id-suffix/name/placeholder default; no blanket
      `parent is not None` placeholder).
  P-2 typed edge mapping: direct bit/scalar/CONST graph edge or accepted
      ExpressionStore IR with matching assignment provenance. Accepted IR ops
      are Shift/Slice/Cast/Ternary/Concat only (keep exact). Legacy source.op/
      expression-string/concat parsing is NOT a producer fact.
  P-3 typed child markers/provenance: typed_parent*/typed_applicability_* and
      direct graph edges establish materialized bit identity; missing_driver on
      a proven typed fill/layout is exact (P215.4a scalar fill verified), while
      truly missing deciding provenance on a fresh claim is UNKNOWN.
  P-4 whole-target graph facts: DRIVER/CONNECTION graph edges define whole
      bus/slice/element/member/named-array answers; no bit projection for
      non-bit targets.
  P-5 legacy snapshot flag predicates §3.5 are authoritative UNKNOWN for their
      family; fresh graphs exempt.
  P-6 no graph mutation, no query-time compile_graph, no new graph producer.

Unknown / missing propagation and numeric semantics (P1-2):
  - For any UNKNOWN outcome:
      precision = "unknown";
      coarse_fallback = false (conservative bus deps are in query_unknown.
        dependencies, not a bus answer);
      resolution = existing-node identity exact/relative/segment_gap_accepted
        OR missing/unresolved enum token (bit_unknown/packed_element_missing/
        array_element_missing/unresolved_layout); never rewrite existing-node
        identity (rule §3.2);
      bit_fallback = true only when resolution == "bit_unknown";
      drivers/loads = outcome exact-only list (may be partial exact subset);
      query_unknown = {"kind": ..., "reason": constant text,
                       "dependencies": sorted conservative graph ids (may [])}
        emitted conditionally only for NEW_QUERY_UNKNOWN_KINDS = {
        legacy_snapshot_port_layout, legacy_snapshot_element_layout,
        legacy_snapshot_expression_layout, legacy_snapshot_procedural_layout,
        legacy_snapshot_typed_applicability, bit_node_missing,
        packed_element_missing, array_element_missing, unresolved_layout,
        unknown_layout, port_connection_unresolved,
        packed_member_unknown_mapping, legacy_expression_mapping,
        unsupported_expression_mapping, missing_driver_contract,
        task_formal_unmodeled, no_resolved_driver, coarse_non_applicable_edge}
        (dynamic_index/function_call/runtime_system_call marker-only rows keep
        their existing markers and emit no query_unknown; if a new kind wins
        precedence it is emitted and existing markers stay);
        claim machine.unknown_kind closed set = the 21 QueryUnknown kinds
        (NEW_QUERY_UNKNOWN_KINDS 18 above + marker-only dynamic_index/
        function_call/runtime_system_call) + claim-only legacy tokens
        {unresolved_endpoint, unverifiable}; when machine.query_unknown is
        emitted, unknown_kind MUST equal query_unknown.kind and
        query_unknown.kind is in NEW_QUERY_UNKNOWN_KINDS (18 kinds, excludes
        the 3 marker-only kinds); unresolved_endpoint/unverifiable appear ONLY
        without query_unknown;
      count = len(drivers/loads after filters) exact item count;
      driver_count = number of distinct exact driver identities in the exact
        subset (0 if none; never counts query_unknown.dependencies);
      multi_driver = exact unconditional identity count >= 2 from exact subset;
      conditional_drivers = any exact conditional identity in exact subset;
      driver_conflict = "unknown";
      driver_conflict_analysis = {"status":"unknown","method":"query_unknown",
        "confidence":"unknown","four_state_safe":false,...};
      driver_stats returns DriverStatsResult(count, multi_driver, conditional,
        unknown=outcome.unknown); exact-subset semantics above; never adds
        conservative dependencies;
      profile driver_count/load_count = exact outcome counts with same
        semantics; profile row query_unknown/precision present;
      consistency/evidence/claim projection per §3.6/§3.7.
  - For exact outcomes: driver_count/multi_driver/conditional_drivers/
    driver_conflict use existing exact semantics; no query_unknown;
    coarse_fallback is true ONLY for an exact bit/range query (semantic bit/
    range target) whose exact outcome drivers/loads contain a graph node with
    semantic_node_precision in {"bus","constant"} (mixed-granularity exact
    graph fact); false for whole-bus targets, empty exact results, pure
    semantic-bit lists (e.g. direct 1'b1 CONST is bit, so false), and ALL
    UNKNOWN rows. coarse_fallback never marks a conservative dependency (those
    live only in UNKNOWN query_unknown.dependencies) and never coexists with
    query_unknown.
  - UNKNOWN never yields verified or contradicted claims; proven NO_DEPENDENCY/
    nonparticipation/exact absent edge may yield contradicted (row 20).
```

### 3.5 Legacy snapshot guard predicate table (P1-4)

```text
Flags are read from Graph; predicates are shared by trace/profile/stats/claims/
consistency/evidence. Fresh-graph controls: all flags false => no legacy kind.
Affected rows with an existing node keep identity resolution exact/relative +
precision unknown + query_unknown per §3.2 naming rule.

| flag | predicate (affected node/ref/edge) | exact reason token | projections |
|---|---|---|---|
| legacy_port_layout | node.is_port or extra.port_derived on target/endpoint or deciding ref; whole port node also affected | legacy_snapshot_port_layout | trace/profile/stats/claim/evidence/consistency unknown; drivers/loads [] exact-only; precision unknown; stats 0/false/conflict unknown |
| legacy_element_layout | node/ref target not semantic (`extra.layout_source != "semantic"`) and (extra.array_element or node.parent is not None or ref.select is not None for element/select) | legacy_snapshot_element_layout | same; no bit metadata invented; profile bit null |
| legacy_expression_layout | deciding DRIVER edge has resolved_driver None OR any deciding DriverRef.select is not None OR selected/element ref lacks semantic expression marker | legacy_snapshot_expression_layout | same; claims unknown even whole copy with missing DriverRef |
| legacy_procedural_layout | node.kind == CLASS_PROPERTY OR extra.procedural_layout OR function-return/formal node (existing graph._func_info predicate) | legacy_snapshot_procedural_layout | same |
| legacy_typed_applicability | bit-level DRIVER query/claim: node.parent is not None OR incoming DRIVER from source with parent; any bit-level DRIVER claim regardless typed markers | legacy_snapshot_typed_applicability | same; whole unrelated non-bit query exempt |

Precedence among flags when several apply: port > element > expression >
procedural > typed_applicability (matches §3.3 rank). Unrelated signals/nodes
not matching predicate are NOT poisoned (fresh-exempt control). No snapshot
version bump; P215.5 owns v2/re-save/marker migration.
```

### 3.6 Projection contract (P1-1/P1-2/P1-3/P2-1/P2-2/P2-3)

```text
| Surface | Emitted fields (new/changed) | UNKNOWN behavior |
|---|---|---|
| trace fanin/fanout row (CLI JSON) | resolution enum TargetOutcome.resolution (bit_base_fallback removed); precision; bit_fallback staged; coarse_fallback (exact row rule §3.4); conditional query_unknown; drivers/loads exact-only; count; driver_count/multi_driver/conditional_drivers/driver_conflict/analysis | existing-node UNKNOWN keeps identity resolution exact/relative/segment_gap_accepted + precision unknown + query_unknown; missing/unresolved target uses bit_unknown/packed_element_missing/array_element_missing/unresolved_layout; drivers/loads exact-only subset; query_unknown set (new kinds); conflict "unknown"; endpoint_fallback field removed; error="" ok stays true for valid query with explicit unknown; exit 0 |
| trace compact | _COMPACT_ROW adds query_unknown (only present on unknown rows); preserves precision/resolution/bit_fallback/coarse_fallback/driver_* fields | query_unknown preserved; exact/golden-covered rows emit no query_unknown; resolution naming same as trace row |
| GraphSession.drivers/loads | add precision, resolution, bit_fallback, coarse_fallback, conditional query_unknown; drivers/loads exact-only; count exact | missing bit -> resolution bit_unknown, precision unknown, drivers [], query_unknown bit_node_missing; existing node unknown layout/legacy -> resolution exact/relative identity + precision unknown + query_unknown; known exact empty -> resolution exact, precision bit/bus, no query_unknown; parity with CLI |
| trace profile row | add precision, conditional query_unknown; bit metadata from semantic metadata only (`kind` bit/range/element/null; select/offset only semantic metadata, else null); driver_count/load_count exact outcome counts | missing target -> success row (ok stays true unless identity error), resolution bit_unknown/packed_element_missing/array_element_missing/unresolved_layout, precision unknown, query_unknown, bit=null; existing node width None/layout_source unknown/closed placeholder predicate/legacy -> resolution exact/relative identity + precision unknown + query_unknown (unknown_layout/legacy_snapshot_*), bit=null, no invented select/offset; internal packedmd arr[1] residual placeholder shape (1,0) parent and output-port width None both unknown_layout/bit null; known array element (read/referenced semantic-marked mem4[2] or write-only unmarked mem4[0] and nested 2D/3D `top.m[0][0]`/`top.m[0][0][0]` inheriting authoritative parent semantic array root/declared packed width) -> resolution exact, precision bus, bit.kind="element", select/offset null; known complete packed-member read/write-only `top.s.f`/nested `top.s.i.f` -> resolution exact, precision bus, member metadata only/no invented bit select; packed bit member `top.s.g` -> bit exact select/offset from bit metadata; parented slice `top.w[1:0]` -> resolution exact, precision bus, kind range, no fake element |
| driver_stats | driver_stats_outcome(..., outcome) -> DriverStatsResult(count, multi_driver, conditional, unknown); driver_stats wrapper computes shared target outcome | unknown -> exact-subset counts above, unknown attached, conflict handled as "unknown" by caller; conservative deps never counted |
| consistency | --signal resolution statuses use TargetOutcome; signal_error/check error = kind or stable reason; bit_mapping/reciprocity use semantic metadata; reciprocity uses outcome APIs and tracks per-node UNKNOWN (rule below); coverage note updated | stale snapshot/unknown signal -> check status unknown, error kind, coverage_complete=false, verified=false; no base traversal; reciprocity: any visited node whose depth=1 fanin OR fanout outcome is UNKNOWN is excluded from violation derivation, counted in excluded.unknown, listed in unknown_nodes [{node, kind, reason}]; violations derived only from nodes whose fanin and fanout outcomes are both exact; status = violated if any exact-derived violation else unknown if unknown_nodes nonempty or truncated else passed; coverage_complete=false and coverage note updated (no parent-bus fallback); no reciprocity violation is ever derived from an UNKNOWN set |
| verify_claim driver/bit/path/connection | machine={"status":"unknown","unknown_kind":<closed claim enum>,"query_unknown":{kind,reason,dependencies}?}; reason stable text; claim unknown_kind closed set = 21 QueryUnknown kinds + claim-only {unresolved_endpoint, unverifiable}; when query_unknown present unknown_kind == query_unknown.kind and query_unknown.kind in NEW_QUERY_UNKNOWN_KINDS; unresolved_endpoint/unverifiable ONLY without query_unknown; marker-only rows emit no query_unknown (unknown_kind may be dynamic_index/function_call/runtime_system_call or existing verifiable guard) | verify_driver/verify_bit/verify_path consult target/outcome UNKNOWN BEFORE membership/edge/reachability; return unknown never verified/contradicted; connection structural unchanged; identity errors unresolved_endpoint; A02 -> port_connection_unresolved in both unknown_kind and query_unknown.kind |
| trace evidence | resolution/query_unknown/precision fields on row; evidence [] | missing bit/array/unknown -> row success with empty evidence, error="", explicit resolution/unknown; no base resolver call; resolution rule §3.2 |
| trace_lookup | retain identity-only bit_parent lookup (documented, never input to fanin/verify) | not a semantic unknown; doc/registry update |
| covergroup sampling chain (query/covergroup.py:180; cli/core/semantic/covergroups.py:45-52) | SamplingInfo.drivers = exact-only union via trace_fanin_outcome; add SamplingInfo.query_unknown list entries {signal, kind, reason, dependencies} for sampled signals whose depth=1 outcome is UNKNOWN; _sampling_dict emits query_unknown only when nonempty | unknown sampled signal -> exact-only drivers (no conservative deps), query_unknown preserved, informational only never claim verified; explicit missing/error logging retained, no silent conservative drop |
| --bits normalize_endpoint | see §3.7; kind names aligned with TargetOutcome tokens (§3.2) | resolved null, precision unknown, coarse_fallback false, kind bit_unknown/packed_element_missing/array_element_missing/unresolved_layout, conditional query_unknown (actual reason); never base bus; existing-node unknown uses unresolved_layout + resolved null + query_unknown.kind actual |
| paths / dataflow / impact | see §3.7 unknown result shapes; impact resolution/kind aligned with --bits; help/registry text updated | structured unknown result, exit 0, no base path/search; impact existing-node UNKNOWN resolution unresolved_layout + resolved_signal null + query_unknown actual kind |
```

### 3.7 `--bits` / paths / dataflow / impact explicit-unknown shape (P2-2)

```text
normalize_endpoint(graph, signal, span) returns:
  exact node: {"requested_bit": int|null, "requested_range": str|null,
               "resolved": node_id, "precision": "bit|bus",
               "coarse_fallback": false, "kind": "bit|range|bus"} (no unknown)
  unknown:   {"requested_bit": int|null, "requested_range": str|null,
               "resolved": null, "precision": "unknown",
               "coarse_fallback": false,
               "kind": "bit_unknown|packed_element_missing|
                        array_element_missing|unresolved_layout",
               "query_unknown": {"kind": ..., "reason": ..., "dependencies": []}}
  kind mapping (aligned with TargetOutcome.resolution, §3.2):
    missing packed bit OR missing packed range        -> bit_unknown
    missing packed-multidimensional element           -> packed_element_missing
    missing unpacked array element                    -> array_element_missing
    missing target base layout unresolved, OR existing node whose outcome is
      UNKNOWN (width None / layout_source=="unknown" / extra.placeholder /
      closed placeholder predicate (failed typed array_element/nested array-
      chain/packed_member context or residual bit-metadata-less (1,0) parent
      non-None packedmd placeholder shape) / legacy snapshot) -> unresolved_layout
      (resolved null; query_unknown.kind carries actual reason such as
      unknown_layout or legacy_snapshot_*)
    removed tokens: bit_base_fallback, bit_fallback (as normalizer kind),
      range_fallback, range_unknown, array_element_unknown
  span is None (whole endpoint): missing node -> existing not_found error path;
  exact known node -> bus as before; existing node width None/layout_source
  == "unknown"/closed placeholder predicate/legacy flag -> unknown
  shape above with kind unresolved_layout (resolved null) so commands never
  traverse unknown endpoints. Fresh unmarked top-level declaration widths
  [1:0]/(1,0) and [3:0]/(3,0) with parent None are exact known buses; unmarked
  write-only array_element (1,0) and nested array-chain elements inheriting
  authoritative parent semantic array root/declared packed width are exact
  known element buses; complete typed packed_member (read/write-only, packed/
  unpacked struct) are exact known member buses/bits; parented slice/bit
  `top.w[1:0]` is exact known slice bus.
  No base-bus substitution; if either endpoint unknown no graph search is run.

paths:
  exit 0, ok true, src/dst echoed, src_resolved/dst_resolved = node id or null
  for unknown endpoint, bits={src info, dst info, coarse_fallback:false},
  found: null (tri-state bool|null; true/false unchanged when known),
  path: null, count: 0, truncated: false, mode as requested,
  mode-specific unknown values: one -> found:null, hop_count:null, path:null;
  all -> count:0, truncated:false, all_paths:[];
  query_unknown: winning QueryUnknown (or absent if neither unknown).
  tests/schema updated to accept found:null; no base path.

dataflow analyze:
  exit 0, ok true, result:
    from_resolved/to_resolved = id or null,
    bits={src info, dst info, coarse_fallback:false},
    is_reachable: null, search_status: "unknown",
    truncated: false, truncation_reason: "", expansions: 0,
    paths_count: 0, paths: [], intermediate_signals: [],
    elapsed_s: 0.0, query_unknown: winning QueryUnknown (if unknown);
    deterministic defaults for latency/clock/timing fields matching existing
    types; no DataFlowGraph.analyze call on missing/base id; errors [].

impact:
  top-level ok true; per-signal row:
    signal/index/resolution = endpoint guard settlement aligned with --bits
      kind (bit_unknown|packed_element_missing|array_element_missing|
      unresolved_layout),
    resolved_signal: null, precision: "unknown", coarse_fallback: false,
    query_unknown present (carries exact actual kind/reason; existing-node
    UNKNOWN -> query_unknown.kind unknown_layout/legacy_snapshot_*),
    total_paths: 0, high_risk_count: 0,
    modules: [], paths: [], requested_bit/requested_range echoed per schema,
    error: ""; no trace_fanout call; exact impact rows unchanged.
  Registry delta (cli/_registry.py): impact_signal adds query_unknown
  (optional object), requested_range (string|null), resolved_signal becomes
  string|null, resolution enum extended with bit_unknown/packed_element_missing/
  array_element_missing/unresolved_layout/segment_gap_accepted and
  bit_base_fallback removed; bit_endpoint resolved becomes string|null, kind
  enum updated to bit|range|bus|bit_unknown|packed_element_missing|
  array_element_missing|unresolved_layout; paths_modes.one.found becomes
  boolean|null; paths_result/dataflow_result add optional query_unknown;
  update _bit_args/paths/dataflow/trace help text (remove "回落总线" wording).
```

### 3.8 Invariants and negative controls

```text
I1  No query module imports/calls endpoint_compiler.compile_graph/
    apply_endpoint_graph after P215.4c.
I2  No virtual TraceNode fabricated; every returned driver/load exists in graph.
I3  No legacy expression-string/source.op bit mapping on live query paths;
    accepted IR ops (Shift/Slice/Cast/Ternary/Concat) only.
I4  No missing-bit parent-bus/dynamic redirect; depth=1 and recursive/default
    agree on UNKNOWN status/reason for missing bit targets.
I5  Semantic bit identity/classification uses shared metadata precedence §3.3;
    never `_BIT_SUFFIX_RE`, `_bit_index_of` regex, `_bit_meta` suffix, `"["
    in id`, width default, or placeholder (1,0) default; unmarked top-level
    declaration widths [1:0]=(1,0) parent None and [3:0]=(3,0) parent None are
    known whole buses; unmarked write-only array_element (1,0) child of an
    authoritative parent semantic array layout/root inherits declared packed
    width as a known element bus, not placeholder/unknown; unmarked nested
    2D/3D array-chain elements inheriting authoritative array root do the same;
    complete typed packed_member (read/write-only packed or unpacked struct)
    is a known member bus/bit; parented slice/bit with bit_range/pbs/pbe
    metadata is known; blanket `parent is not None` is never placeholder
    context.
I6  Every UNKNOWN outcome forces precision=unknown, query_unknown reason,
    exact-only drivers/loads, conflict=unknown, and unknown claims; CLI/compact/
    GraphSession/profile/stats/consistency/evidence/--bits parity; resolution
    naming rule §3.2 (existing node identity preserved, missing target enum
    token).
I7  Exact typed rows keep drivers/stats/claims; controls fail if removed;
    unmarked [1:0]/[3:0] declarations stay exact whole buses; read and
    write-only 2-bit unpacked array elements under authoritative semantic array
    root (1D + nested 2D/3D chains) stay exact element buses; read and
    write-only 2-bit packed struct members (`top.s.f`/`top.s.i.f`/unpacked
    `top.s.f`) stay exact member buses; parented slice `top.w[1:0]` stays
    exact slice bus.
I8  Legacy snapshot flags force UNKNOWN in trace/profile/stats/consistency/
    claims with exact reason token; fresh controls and unrelated signals
    unaffected.
I9  Proven conflicts stay reported; proven nonparticipation/NO_DEPENDENCY may
    contradict; UNKNOWN never collapses to verified/contradicted.
I10 No graph/cache/golden/snapshot delta; snapshot 1.0 no v2; no golden refresh.
I11 Conservative dependencies never enter drivers/loads/stats/membership;
    UNKNOWN absorption applies across recursion; claims consult outcome.unknown
    before membership/edge/reachability.
I12 Resolution/kind naming rule §3.2 is single authority: existing-node UNKNOWN
    keeps identity resolution + precision unknown + query_unknown (never read
    resolution=exact as exact outcome); missing/unresolved target uses enum
    token; --bits/impact unknown kind tokens aligned; claim unknown_kind equals
    query_unknown.kind when query_unknown exists.
I13 Reciprocity/consistency derives no violation from an UNKNOWN fanin/fanout
    outcome; per-node unknown excluded with explicit count/list and status rule
    §3.6.

Forbidden patterns:
 F1  Keep endpoint_fallback/compile_graph behind flag or new name; re-run
     compiler at query time.
 F2  Call-site shape special cases instead of one shared outcome/identity
     authority (e.g., only concat or only packedmd).
 F3  Placeholder (1,0)/name/width default, treating genuine unmarked top-level
     [1:0]/(1,0) declarations, unmarked write-only 2-bit array_element/nested
     array-chain elements under authoritative array root, complete typed
     packed_member (read/write-only packed or unpacked struct), or parented
     slice/bit (`top.w[1:0]`) as unknown/placeholder; using blanket
     `parent is not None` as placeholder context; placeholder (1,0) as 1-bit
     scalar/2-bit bus; suffix regex, `"[" in id`, `"Expression("`/literal-
     prefix text as semantic evidence.
 F4  Virtual 1'b0/1'b1 nodes or fabricated base[bit] ids.
 F5  UNKNOWN -> coarse bus with coarse_fallback=false, or UNKNOWN -> verified/
     contradicted; membership before UNKNOWN check.
 F6  Add graph nodes/edges/cache/snapshot/golden in P215.4c to hide a gap;
     route to P215.4d/P215.5.
 F7  Delete explicit-unknown guards (legacy flags, A02 port, width-None layout,
     packed-member unknown) to pass tests.
 F8  Refresh golden/baseline or skip/xfail; unconditionally adding query_unknown
     to golden-covered dynamic/function rows.
 F9  Claim exact concat/bridge/member/whole-target semantics or close P215.4
     parent while §5/§12 residuals are unowned.
 F10 Duplicate semantic bit identity in CLI/session/profile/--bits.
 F11 Conservative dependency ids in drivers/loads or counted in driver_count.
```

---

## 4. Exhaustive remaining query legacy fallback inventory (after 4a/4b + 3.2g)

Classification: `LEG-PRODUCER` query-time re-derivation/virtual fabrication;
`LEG-MAP` legacy expression/string/source.op mapping; `LEG-FALLBACK`
missing-bit/parent-bus/coarse substitution as answer; `LEG-HEURISTIC`
id-suffix/name/heuristic semantic classification; `EXPL-UNKNOWN` legitimate
explicit-unknown guard (retain/share); `RETAIN-FACT` graph/structure fact;
`RESIDUAL` non-fallback exactness gap (P215.4d etc).

### 4.1 Query-time recompile fallback (LEG-PRODUCER)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace/core/query/endpoint_fallback.py:1-113` | `signal.py:10` import; `fallback_drivers` called `signal.py:246-250`, `fallback_loads` `signal.py:206-210`; depth=1/`orig_bit` conditions `:84-85`,`:102-103` | `_typed_mappings:24-35` calls `compile_graph(graph:464)` at query time; returns mapped source/dst nodes; `ambiguous_bit:63-65`; `last_endpoint_fallback` (`signal.py:47`, `unified_tracer.py:1285-1287`); trace `endpoint_fallback` field `trace.py:442-445,574-575` | **DELETE** module/callers/output field; replace with immutable `QueryOutcome.unknown` (`bit_node_missing`/`unsupported_expression_mapping` etc); `compile_graph` no query consumer; update `test_p213_4_endpoint_fallback.py`. |

### 4.2 Missing-bit / parent-bus / dynamic redirect / target resolution (LEG-FALLBACK / LEG-HEURISTIC)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `signal_traversal.py:270-285` `_trace_missing_node` | target id not in graph; non-`:`; `_bit_in_bus_range` true; called `_trace_drivers_recursive:136-139` | recurses into base bus `rsplit("[",1)[0]` with `bit_filter` | **DELETE** recursion; missing target -> TargetOutcome explicit unknown; no parent bus. |
| `signal_traversal.py:1060-1075` `_lift_missing_bit` | `trace_fanout` `signal.py:134` missing bit id, regex `^(.*)\[\d+\]$`, base in graph | returns base bus; fanout reads bus loads | **DELETE**; missing bit fanout -> TargetOutcome explicit unknown (no base). |
| `signal_traversal.py:1100-1122` `_load_bus_fallback` | `trace_fanout` `signal.py:145` bit node no data out, parent has successors | switches target to parent bus | **DELETE**; existing node with no loads = exact empty (no redirect). |
| `signal_traversal.py:1091-1098` `_dynamic_element_fallback` + `_dynamic_children:1083-1089` | `signal.py:146` base array no data out; child `extra.dynamic` or `"[" in child` has data out | switches to dynamic child | **DELETE** redirect/name heuristic; base query stays base/exact; dynamic child uses shared dynamic marker/unknown. |
| `signal.py:134-146`, `232-250` | fanout pipeline compositions; fanin fallback calls | parent/aggregate redirect + recompile fallback | **REPLACE** with `trace_fanin_outcome`/`trace_fanout_outcome`; exact-only list wrappers + outcome methods. |
| `signal_traversal.py:472-512` `_packed_parent_step`/`_packed_top_bit` | packed member queries (`signal.py:140-141`, `_maybe_lift_to_parent_bus:430-439`, loads `1192-1209,1331-1367`) | metadata then `_bit_index_of` regex `:497` | **RETAIN metadata-only** packed member step for existing semantic member nodes; delete regex; missing bit returns unknown before step; parent mapping unknown -> UNKNOWN. |
| `trace_common.py:802-818` `resolve_signal` | CLI/session/profile/evidence/verify/impact/constraints/covergroups/locate/frontier | missing `base[...]` -> `ok=true,status=bit_base_fallback,resolved=candidate,bit_fallback=true` (treats any suffix including unpacked array element as bit) | **REPLACE** with shared `TargetOutcome`: status taxonomy §3.3; no base answer; `bit_base_fallback` removed; update all consumers §8. |
| `trace_common.py:780-841` `resolve_signal` identity | exact/relative/segment_gap/ambiguous/not_found | identity resolution | **RETAIN** identity behavior; add new statuses/reasons; only query-input suffix parsing. |
| `trace/core/query/session_ops.py:54-69` `_resolve` | session verify/consistency | any `[` base match -> `(base,"bit_base_fallback")` | **REPLACE** independent suffix logic with shared resolver/TargetOutcome; missing array element distinct; no bit fallback; align verify/consistency. |
| `trace_profile.py:310-328` `_profile_signal` | resolved node None + status bit_base_fallback -> base substitution | profiles base bus and fake bit metadata | **DELETE** base substitution; missing/unknown target returns explicit-unknown success row per §3.6; no fake bit metadata; test updated. |
| `trace_evidence.py:294-311` | resolve ok then resolver on missing id | missing bit currently no explicit unknown field; evidence empty | **UPDATE** to TargetOutcome; explicit unknown row with resolution/query_unknown/precision, evidence=[], error="", no base resolver call. |
| `cli/core/locate/graph.py:184-200` `_resolve_subgraph_seeds` | seeds resolve | accepts only ok+resolved in graph; missing bit falls to errors | **UPDATE**: unknown target -> error entry status/reason, never valid seed; shared resolver. |
| `covergroups.py:214-228` | coverpoint signal resolve | unknown -> fail unless class-relative property | **UPDATE**: explicit unknown status -> failure/unknown diagnostics (no base); class-relative unchanged. |
| `constraints.py:67-77,167` | constraint property resolve | ok+resolved in graph else class/property fallback | **UPDATE**: use TargetOutcome; unknown target not accepted as graph node; class-relative path unchanged. |
| `frontier.py:25-27` | frontier signal resolve | requires ok+resolved in graph | **UPDATE**: unknown status -> explicit error "signal unknown: reason" (no base). |
| `trace.py:1046-1078` impact | uses resolve_signal + normalize_endpoint | missing bit falls to base/coarse | **UPDATE** to §3.7 explicit-unknown row; no fanout on unknown. |
| `cli/core/semantic/verify.py:83-91,130-149` | claim/consistency resolve | missing bit status unknown; consistency signal_error | **UPDATE** status tokens; shared TargetOutcome; no fallback. |
| `trace_profile.py:75-114` `_bit_meta`, call `:435` | any profile row; regex `\[([^\]]+)\]$` on `requested or node.id` derives select/kind/offset; invents bit for packed md element | probe: internal top.arr[1] -> bit select "1"/kind bit/offset 1 | **REPLACE** with shared semantic bit metadata (P1-3): kind bit/range/element/null only from node metadata; select/offset from semantic metadata else null; no parent/requested synthesis; unknown layout/missing -> bit null; add profile fixtures. |
| `trace_profile.py:466-467` driver_count/load_count | raw `len(trace_fanin/fanout)` | counts conservative/virtual nodes without unknown marker | **REPLACE** with outcome APIs: exact counts + precision/query_unknown row fields; parity with trace. |
| `_bit_args.py:104-146` normalize_endpoint | `--bits` missing bit/range -> base bus `bit_fallback/range_fallback` coarse true | base bus with coarse flag | **CONVERT P215.4c** per §3.7: resolved null, precision unknown, kind bit_unknown/packed_element_missing/array_element_missing/unresolved_layout (range_unknown/array_element_unknown removed; missing range -> bit_unknown; existing unknown node -> unresolved_layout + resolved null + query_unknown actual kind), query_unknown; no base substitution; update paths/dataflow/impact. |
| `trace/core/query/covergroup.py:145-191` `trace_sampling_chain`, `:180` `info.drivers.extend(r.id for r in self._tr.trace_fanin(sid))`; `SamplingInfo:31-38`; `cli/core/semantic/covergroups.py:45-52` `_sampling_dict` | coverpoint sampled signal fanin drivers | plain `trace_fanin` list; with exact-only lists conservative deps silently dropped; no unknown marker | **UPDATE** to `trace_fanin_outcome`; drivers exact-only union; add `SamplingInfo.query_unknown` list `{signal, kind, reason, dependencies}` per sampled signal whose depth=1 outcome is UNKNOWN; `_sampling_dict` emits query_unknown only when nonempty; informational only, never verified; keep explicit missing/failure logging; fixture F-TRACE-DETAILED-UNKNOWN covergroup assertion. |

### 4.3 Legacy expression/string/source-op bit mapping and virtual nodes (LEG-MAP / LEG-PRODUCER)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `expr_bit_mapping.py:228-265` `_literal_bits_at` | `signal_traversal.py:182-189,917-922` when bit_filter set; regex `\{...\}`/`[&|^]` on expression, `_concat_items` | literal bit ids even absent graph nodes | **DELETE** string extraction; typed CONST/IR facts only; UNKNOWN otherwise. |
| `expr_bit_mapping.py:267-277` `_node_any` | traversal whenever mapping resolves ids (`signal_traversal.py:186,650,664,720,946,961,994,1006,1206,1301,1349`) | returns graph node or fabricates virtual 1'b0/1'b1 TraceNode | **DELETE virtual synthesis**; only real graph nodes; missing -> UNKNOWN/dependency. |
| `expr_bit_mapping.py:279-296` `_const_node_bits` | `_expr_source_bits:642` | parses expression/node-id strings for value/width/signed | **REPLACE** with graph CONST node facts/direct edge; delete string fallback. |
| `expr_bit_mapping.py:298-348` `_concat_items` | `_expr_source_bits:666,728`, `_expr_dst_bits:806,857`, `_literal_bits_at:248` | regex expression concat parser; module name heuristic `dst_id.rsplit(".",1)[0]`, `edge.src` fallback | **DELETE**; typed IR Concat path only; missing/unmapped -> UNKNOWN (`legacy_expression_mapping` if only string/op metadata). |
| `expr_bit_mapping.py:350-361` `_direct_copy_op` | `_copy_source_bounds:379`, `_expr_source_bits:653`, `_expr_dst_bits:783` | `DirectCopy` when expression == edge.src short name | **DELETE** string equality; graph edges/resolved_driver/IR facts only. |
| `expr_bit_mapping.py:442-468` `_edge_expression_ir` | `_expr_source_bits:617`, `_expr_dst_bits:762` | accepts Shift/Slice/Cast/Ternary/Concat IR only; others fall to legacy | **RETAIN accepted IR exact**; delete legacy fallthrough; accepted IR map None -> `unsupported_expression_mapping`; no op expansion in P215.4c (Q2 accepted). |
| `expr_bit_mapping.py:159-176,478-494,595-741` `_expr_source_bits` legacy tables/branches | `signal_traversal.py:641,710,990` | `_EXPR_SAME_INDEX/_PREFIX/_SHIFT`, `_same_index_source_bit`, const/string/concat/op mapping produce base[bit] ids | **DELETE all non-IR legacy branches/tables**; keep/refactor IR branch with shared semantic identity/offset; return EXACT/NO_DEP/UNKNOWN. |
| `expr_bit_mapping.py:743-873` `_expr_dst_bits` legacy branches + `:752,790` `"[" in dst_id` | `signal_traversal.py:1168,1200,1293,1341` | legacy dst bit ids from source.op/expression; string check | **DELETE legacy branches/string heuristic**; IR branch with semantic dst node only; unknown -> UNKNOWN. |
| `expr_bit_mapping.py:39-152` source bounds/sign helpers | copy mapping/packed member/IR | metadata first; falls back to legacy `src_info.bit_start/bit_end`, `fallback_width`, `_node_sign_bit` | **RETAIN semantic metadata**; missing layout -> None/UNKNOWN, no width default. |
| `expr_bit_mapping.py:188-226` `_slice_is_ascending`/`_dst_ir_bit`/`_target_lsb_offset` | IR/literal mapping | `bit_range` regex fallback; `_rel_bit` regex | **RETAIN metadata fields**, replace regex/`_rel_bit` with shared semantic offset; missing -> UNKNOWN. |
| `expr_bit_mapping.py:904-963` packed member participation/unknown | `_member_source_scan` -> `_expr_source_bits`; callers `signal_traversal.py:394-405`, `verification.py:404`, `trace.py:521`, `trace_common.py:428` | tri-state True/False/None; None keeps conservative drivers + unknown precision/claims | **RETAIN tri-state**; None -> `packed_member_unknown_mapping`; conservative deps in query_unknown.dependencies only; claims unknown. |
| `signal.py:254-265,409-438` expression text fallback | `trace_fanin_detailed` DriverInfo expression | `startswith("4'b"/"1'b")`, `"Expression("`, `expr==src`, digit prefixes | **SECONDARY**: display-only; must not affect identity/stats/claims; simplify to edge.expression/IR only or mark unknown; add inventory test no semantic reliance. |
| `signal.py:267-287` `_driver_fallback_meta`/`_driver_detail_metadata` | detailed fanin when no direct edge | picks first predecessor edge metadata | **RETAIN metadata-only**, mark condition/assign unknown if ambiguous; no driver-set/claim effect. |
| `signal.py:49-59` `_confidence` | `SignalChain`/`DriverChain` confidence | `"[" in signal_id` coarse-driver text heuristic | **REPLACE** with outcome-based confidence: uncertain if unknown/no drivers; low if exact bit target has mixed coarse/bus exact drivers; high otherwise; fixture F-CONFIDENCE-UNKNOWN; add chain query_unknown field. |
| `signal.py:14-29,440-468` `trace_detailed`/`SignalChain`/`DriverChain` | public APIs used tests P197.16/18/20/22 | plain lists + confidence; no unknown state | **UPDATE**: use outcome APIs; add optional query_unknown to chain/dataclasses; drivers/loads exact-only; F-TRACE-DETAILED-UNKNOWN. |

### 4.4 Coarse-source substitution / unknown-as-answer paths (LEG-FALLBACK)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `signal_traversal.py:631-653` `_direct_source_plan` | every direct DRIVER edge in `_trace_direct_driver_edge:658` and `_find_drivers:954` | mapped ids; `fallback` when mapping None/missing mapped id; `none` fill | **REPLACE** with EXACT/NO_DEPENDENCY/UNKNOWN; direct bit/scalar/CONST edge exact; unknown no coarse-as-exact; conservative into query_unknown.dependencies. |
| `signal_traversal.py:655-675` `_trace_direct_driver_edge` | recursive direct edge | appends mapped ids; plan fallback appends coarse src | **UPDATE** outcome API: exact nodes only; UNKNOWN absorbs; conservative deps only. |
| `signal_traversal.py:677-739` `_trace_parent_bit_drivers` | after bit node own driver `:246-248`; `:703` `"[" in psrc and ":" in psrc`; `:710` legacy mapping; `:731-739` coarse append | parent/slice mapped via legacy; coarse fallback | **UPDATE** semantic candidates; remove string check; UNKNOWN -> outcome unknown/deps only. |
| `signal_traversal.py:905-1015` `_find_drivers` depth-1 | `:965-969` coarse src; `:982-1005` slice/parent; `:988` string; `:1001-1005` psrc append; `:1006-1014` dangling alias retry depth2 | legacy depth-1 fallback; depth-2 retry | **UPDATE** shared resolver; remove string; no silent depth=1->depth=2; structural alias retry retained only if documented/depth semantics preserved. |
| `signal_traversal.py:1135-1213` `_find_loads` | `:1166-1184` `_expr_dst_bits`; `:1192-1209` parent expr loads | mapped dst bits or coarse succ fallback | **UPDATE** typed/IR only; UNKNOWN outcome/deps; no fabricated dst ids/coarse-as-exact. |
| `signal_traversal.py:1240-1368` `_trace_loads_recursive` | `:1291-1322` mapping + dst fallback; `:1331-1367` parent loads | same fallback depth>1 | **UPDATE** same as `_find_loads`; depth parity. |
| `signal_traversal.py:407-462` `_maybe_lift_to_parent_bus` + `_legacy_parent_bus_target:368-392` | bit leaf no driver/connection; packed member | semantic parent lift; legacy BIT_SELECT successor fallback | **DELETE legacy successor fallback**; semantic parent metadata only where known; unknown parent -> UNKNOWN. |
| `signal_traversal.py:514-608` `_rel_bit`/`_bit_index_of`/`_bit_in_range` | mapping/range/expand/lift | metadata then id regex; `_bit_in_range` True when undecidable | **REPLACE** shared semantic offset/identity; missing -> None/UNKNOWN, never conservative True. |
| `bit_drivers.py:129-138` `_parent_candidates` + `expr_bit_mapping.copy_source_covers_bit:397-419`; `trace_common.py:415-437` | per-bit stats/candidates | False skip; None conservative include / covered is not False -> True | **RETAIN tri-state**; None -> UNKNOWN `unsupported_expression_mapping`/coarse; not exact inclusion/count. |
| `bit_drivers.py:53-68` `_covers_bit`; `102-121` `_materialized_at_bit`; `219-230` superseded | overlap/typed de-dupe | metadata coverage; False unknown coverage; assignment identity fallback None -> False | **RETAIN** shared resolver; unknown coverage -> UNKNOWN reason not leaked sibling. |
| `signal_traversal.py:295-324` `_expand_bit_children`/`_is_bit_child_node` | parent bus no driver | aggregates child drivers; parent metadata OR prefix `signal_id+"["` fallback | **RETAIN semantic child aggregation**; **DELETE prefix fallback**; adapt test_p197_9. |
| `trace_common.py:391-650` driver_stats & `_BIT_SUFFIX_RE` | `trace.py:507-508`, `resolve_node_id:344-388`, `_stats_nodes:391-401`, `_target_physical_bit:404-412`, `_driver_sets:512-519`, `_bit_driver_sets:556-602`, `_legacy_driver_sets:604-636` | bit detection via parent_bit_start OR suffix regex; missing root base fallback; source-id accounting | **REPLACE** with shared semantic identity + `driver_stats_outcome`; remove suffix/regex/base fallback; exact counts/unknown semantics §3.4; rename/document `_legacy_driver_sets` as whole-target accounting (residual whole override P215.4d). |
| `trace_common.py:274-341` `node_precision`/`query_precision`/`_is_scalar_node` | `_node_to_dict:1145`, `trace.py:508` | regex constants/suffixes; bit query mixed bus -> bus+coarse; scalar detection width equality | **REPLACE** with `semantic_node_precision` + shared target kind/outcome; width None / layout_source=="unknown" / extra.placeholder / closed placeholder predicate (failed typed array_element/nested array-chain/packed_member context or residual bit-metadata-less (1,0) parent non-None packedmd placeholder shape) / legacy -> unknown; unmarked top-level declaration [1:0]=(1,0) parent None and [3:0]=(3,0) parent None -> known whole bus; internal packedmd arr[1] residual placeholder (1,0) parent non-array/non-semantic -> unknown_layout; array element (read semantic-marked mem4[2] or unmarked write-only mem4[0] and nested 2D/3D elements inheriting authoritative array root) -> element bus; complete typed packed_member (read/write-only, packed or unpacked struct) -> member bus/bit; parented slice `top.w[1:0]` -> slice bus; scalar (0,0) parent None bit; query unknown absorbs; exact-row coarse_fallback rule §3.4; no suffix. |
| `trace_common.py:780-841` `resolve_signal`/`_resolve` missing array/bit statuses | see §4.2 | bit_base_fallback for all suffixes | **REPLACE** shared TargetOutcome status taxonomy (§3.3); missing array distinct; no base. |

### 4.5 Id-string/name/width heuristics and secondary APIs (LEG-HEURISTIC)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace_common.py:210-214` `_BIT_SUFFIX_RE`, `_CONST_WIDTH_RE`, `_DYNAMIC_INDEX_RE` | precision/resolve/stats/dynamic | suffix/constant text/dynamic regex | **DELETE `_BIT_SUFFIX_RE` semantic uses**; constant via CONST semantic token helper; `_DYNAMIC_INDEX_RE`: **RETAIN as registered dynamic-query/text fallback** (extra.dynamic semantic primary; regex-only node -> dynamic unknown marker, never exact bit), add scanner registration and F-DYNAMIC-REGEX. |
| `trace_common.py:227-257` `node_is_dynamic`/`is_dynamic_index`/`_neighbor_dynamic` | trace precision/dynamic markers | extra.dynamic first then id/expression regex (`_DYNAMIC_INDEX_RE`) | **RETAIN with explicit registration** (iron rule 15): semantic flag primary; regex fallback only to mark dynamic_index unknown (precision unknown); existing golden dynamic row stays byte-identical (no query_unknown for marker-only dynamic). |
| `trace_common.py:241-243,250-256` dynamic expression regex | edge expression neighbor | marks dynamic | same as above; add inventory registration/negative test. |
| `trace_common.py:344-412` `resolve_node_id`/`_stats_nodes`/`_target_physical_bit` | stats/conditions root | parent fallback via suffix/base; regex physical bit | **REPLACE** semantic identity; missing root -> None/unknown stats; no base. |
| `signal_traversal.py:254-268` `_bit_in_bus_range` | `_trace_missing_node:280` | string suffix base/width fallback True | **DELETE** with missing-node recursion. |
| `signal_traversal.py:316-324` `_is_bit_child_node` | `_expand_bit_children:310` | parent metadata or prefix fallback | **DELETE prefix fallback**; metadata only; adapt `test_p197_9_bit_heuristics.py` (metadata-less `top.b[9]` is not semantic bit -> unknown/none, no regex). |
| `signal_traversal.py:368-392` `_legacy_parent_bus_target` | `_parent_bus_target:392` | BIT_SELECT successor scan | **DELETE**; node.parent metadata only. |
| `signal_traversal.py:514-608` `_rel_bit`/`_bit_index_of`/`_bit_in_range` regex | mapping/expand | regex suffix offsets/range; conservative True | **REPLACE** shared semantic identity/offset; missing -> None/UNKNOWN. |
| `signal.py:49-59` `_confidence` | chain confidence | `"[" in id` heuristic | **REPLACE** outcome-based §4.3; fixtures F-CONFIDENCE-UNKNOWN. |
| `query/consistency.py:15-21` `_is_bit_like` | reciprocity exclusion | parent/bit_range or regex id suffix | **REPLACE** semantic node precision/identity helper. |
| `query/consistency.py:93-147` `_check_reciprocity` | fanin/fanout sets via `trace_fanin/trace_fanout(depth=1)` list APIs | exact-only lists would silently drop conservative deps and could fabricate fanout_not_reciprocal from UNKNOWN sets | **UPDATE** to outcome APIs (`trace_fanin_outcome`/`trace_fanout_outcome` depth=1); any visited node whose fanin or fanout outcome is UNKNOWN excluded from violation derivation, counted in `excluded.unknown`, listed in `unknown_nodes [{node, kind, reason}]`; violations only from nodes with both outcomes exact; status violated > unknown > passed (§3.6); coverage_complete=false when unknown_nodes nonempty; fixture F-CONSISTENCY-UNKNOWN node case. |
| `query/consistency.py:143` coverage note | reciprocity coverage | "bit/slice nodes use parent-bus fallback" | **UPDATE** text to explicit unknown/no parent-bus fallback and excluded unknown count. |
| `query/consistency.py:220-225` `_bit_identity` | bit mapping check | `n.startswith(parent+".")` or `n.startswith(parent+"[")` string prefix | **REPLACE** with shared canonical child identity helper (`canonical_child_id(parent, child metadata)`) or document as structural canonical identity check; no semantic bit classification; fixture F-CONSISTENCY-UNKNOWN. |
| `_bit_hints.py:11-57` `split_bit_range`/`descendant_bit_nodes`/`bit_hint_payload` | trace row additive hints `trace.py:733-735` | prefix `bus_id+"["` matches any bracketed descendant (incl. packed elements) | **RETAIN hint-only** but gate `descendant_bit_nodes` to shared semantic bit nodes (`semantic_bit_index` not None / semantic bit/range metadata); packed element must not appear as bit hint; fixture F-BIT-HINT-ELEMENT; docs wording hint-only. |
| `cli/core/semantic/frontier.py:24-27` `_owner` | frontier probe suggestions | `"[" in base` ids split | **SECONDARY/RETAIN structural hint** only; no semantic driver/claim fact; inventory registration. |
| `trace_lookup.py:89-124` `_lookup` | waveform canonical lookup | suffix base -> resolution bit_parent/bit_suffix | **RETAIN identity-only**; document/registry update, never feed into fanin/verify; test no traversal. |
| `cli/core/semantic/_bit_args.py:96-103` regex `\[\d+(?::\d+)?\]$` | guard signal already has bit suffix | input validation only | **RETAIN query-input validation**; not semantic identity. |
| `trace_profile.py:75-114` `_bit_meta` | profile bit metadata | suffix regex invents select/kind/offset | **REPLACE** semantic metadata per §4.2/P1-3. |

### 4.6 Legitimate explicit-unknown guards (EXPL-UNKNOWN, retain/share)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `verification.py:85-180` five legacy snapshot guards | graph legacy flags; called `:183-239` | claim unknown | **RETAIN**; generalize predicates per §3.5 across trace/profile/stats/evidence/consistency; exact tokens; P215.5 v2 later. |
| `verification.py:193-239` `_node_layout_unknown`/`_node_layout_authority_unknown`/`_ref_layout_unknown` | width None parent chain, refs, legacy flags | unknown layout | **RETAIN**; share reason vocabulary/unknown layout precedence; return `unknown_layout`/legacy kind deterministically. |
| `verification.py:242-299` driver refs unknown | claim-relevant refs; `driver None` unknown only if legacy flag; missing_driver continue unless layout unknown | mixed; fresh missing provenance can continue | **AUDIT/FIX**: typed fill with proven layout exact retained; truly missing claim-relevant provenance -> `missing_driver_contract`/`unknown_layout` unknown; add fresh negative control; no conservative inclusion. |
| `verification.py:302-319` `_claim_has_unknown_layout` | endpoint/ref layout | unknown | **RETAIN**; consume QueryOutcome unknown before membership. |
| `verification.py:322-395` A02 port guards | typed applicability-only edge across instance port | unknown claim/path | **RETAIN** explicit guard/token port_connection_unresolved; exact port claims P215.4d. |
| `verification.py:398-418` layout reason/function call | reason chain | unknown | **RETAIN**; map to closed reason enum, deterministic precedence. |
| `verification.py:421-454` `verify_driver` | membership `did in drivers` after layout reason | gaps: ignores trace UNKNOWN -> contradicted/verified | **UPDATE**: call outcome API first; if outcome.unknown or endpoint TargetOutcome unknown -> claim unknown BEFORE membership; only exact outcome uses exact nodes membership; add driver/bit/path fixtures. |
| `verification.py:479-499` `_reachable_path` / `verify_path` | path resolver reachability/explicit edges | no query unknown check | **UPDATE**: resolve endpoints/nodes via TargetOutcome; if any UNKNOWN -> unknown before reachability/edge checks; never contradicted when UNKNOWN. |
| `verification.py:581-626` `verify_bit`/`_bit_edge_result` | direct data edge | contradicted for missing edge | **UPDATE**: consult TargetOutcome/bit mapping outcome unknown before edge result; unknown only; proven NO_DEPENDENCY/exact absence may contradict. |
| `trace.py:515-522` dynamic/function/runtime/packed override | query precision | unknown | **RETAIN**; new unknown state absorbs; marker-only dynamic rows no query_unknown (golden). |
| `trace_common.py:411-437` copy coverage tri-state; packed member participation | unknown expression/member | None conservative | **RETAIN tri-state**; None -> UNKNOWN reason/deps; never exact count. |
| `endpoint_fallback.py:63-65` ambiguous_bit | no typed bit driver | bus_fallback marker | **DELETE module**, replace QueryUnknown. |

### 4.7 Non-fallback exactness/stat residuals (RESIDUAL; §5/§12)

| Path / lines | Condition & callers | Current return | Disposition |
|---|---|---|---|
| `trace_common.py:604-636` `_legacy_driver_sets` name | whole bus/multi-bit stats | source-id accounting + typed keys | Rename/download as whole-target accounting; not fallback deletion; whole-target override residual P215.4d. |
| `trace_common.py:472-483` `_without_covered_bits`/`_aggregate_covered` | stats dedup parent/slice | hides covered child; whole top.w base a[3] | **RETAIN residual** P215.4d. |
| `condition_analysis.py:281-319` conflict facts/analysis; `trace.py:552-561` | conflict gating | possible/none/proven_exclusive | **RETAIN**; UNKNOWN outcome sets conflict unknown; bridge/whole-chain residual P215.4d. |
| `query/session_ops.py:327-376` `_scope_fallback`; `trace_evidence.py:201-235` snapshot authority merge | scope/evidence metadata | structural/evidence fallback | Out of bit-fallback scope; retain unless shared review proves bit fact; document. |

---

## 5. Reconciliation of P215.4a / P215.4b / 3.2g / 3.3 residuals

Every residual is listed; no silent drop.

| Residual (source) | Evidence / current shape | P215.4c action | Owner / disposition |
|---|---|---|---|
| Query fallback paths + typed BUS `missing_driver` provenance (4a) | §4 fallback modules; typed fill `missing_driver` exact verified | Delete fallbacks; explicit unknown; retain typed fill exact control | P215.4c closes fallback; full DriverRef producer metadata P215.4d if needed |
| Whole-BUS wire/constant chain (`wire_ext`: `[4'b1010, top.a]`, dc=1, conflict possible) (4a; 4b W1) | probe §2; non-fallback transitive/provenance fact | Preserve boundary; no query guess; record residual | Split / P215.4d target-fact resolver; P215.4c retains |
| Legacy explicit-slice extension `assign b=a[3:0]` (4a; 4b E1) | 3.2f typed class-2 gives `b[4]`=`1'b0` exact/bit in test_p215_4a | No longer residual; positive exact control | Closed by P215.3.2f; P215.4c control |
| Missing source bit nodes concat `h={c,4'hA}` h[12]/[15] coarse `[top.c]` (4a; 4b L2) | probe; legacy concat/regex mapping | Delete legacy map + missing-bit parent fallback -> explicit unknown bit_unknown/bit_node_missing; drivers [] no coarse c | P215.4c explicit unknown; typed concat producer exactness P215.4d |
| Direct literal-target closed by 3.2d; concat literal h[8]/[11] fallback/unknown (4a P2-1; 4b L1) | probe virtual 1'b0/1; direct d[11] exact verified | Keep direct literal exact/verified; delete `_literal_bits_at`/virtual -> explicit unknown empty drivers | P215.4c explicit unknown; typed concat claim P215.4d |
| Packed-struct read member over concat (4a P2-4; 4b L3/S5/S6/B2) | p.a true; p.b blocked contradicted; p.b[0] virtual 1'b0 dc=0; unknown func/op conservative unknown | Retain participation tri-state/unknown; remove virtual node/missing-bit mapping -> p.b[0] explicit unknown; positive typed member layout remains unknown | P215.4c explicit-unknown part; positive/nested/known layout P215.4d |
| Bit-chain conflict metadata (4a P2-3; 4b C1/C2); depth-1 vs recursive (`b[0]`) | nearest-hop facts fixed; missing bit depth inconsistent | Keep conflict fix; shared missing-bit resolution depth1/default both bit_unknown; no parent map | P215.4c closes depth/missing-bit parity; whole-bus chain P215.4d |
| Whole-bus override boundary (`u=a;u[1:0]=a[7:6]`; `w=a;w[3]=a[4]`) (4a; 4b U1/U2) | whole u hides override; whole w base a[3], override only bit | Not fallback; preserve boundary tests; no target patch | Split / P215.4d target-level driver-fact resolver; P215.4c residual |
| Outer bridge `top.y[4]/[7]` alias metadata (4a P2-5; 4b B1) | two alias facts dc=0 conflict possible claims unknown layout | Not fallback; preserve test; no invented metadata/dedup | Split / P215.4d bridge typed metadata; P215.4c residual |
| Nonzero-LSB expression/generate-slice/always_ff coarse/unknown list representative (4a) | probes; legacy expression/missing bit paths | Exhaustive post-edit inventory/census; convert every legacy result to exact graph fact or explicit unknown; enumerate changed rows | P215.4c conversion; producer exactness P215.4d |
| Four `"["` checks in fanout mapping (`_expr_dst_bits`, helper) (4a) | §4.3; `_expr_dst_bits:752,790` | Delete legacy mapping/string checks; semantic metadata/IR only | P215.4c closes |
| Multi-source IR same-location/elaborated identity risk (4b) | builder attribution fixed for normal locations; same-location risk | Do not change builder; missing/mismatched provenance -> explicit unknown; guard only | Residual P215.4d/P215.5 |
| Pre-4b snapshot target-wide IR metadata / snapshot 1.0 not invalidated (4b) | stale snapshot may keep target-wide IR; cache 5.13 doesn't invalidate snapshot 1.0 | Keep legacy snapshot guard predicates/reasons, extend to trace/profile/stats/evidence/claims; no v2/re-save | P215.5 snapshot v2/invalidation/re-save; P215.4c no v2 |
| `_BIT_SUFFIX_RE`/`query_precision` packed-multidim/generate-scope bit-like (4b) | top.arr[1] precision bit; claim x[0] verified; profile fake bit meta | Replace with shared semantic identity/metadata precedence; internal arr[1] placeholder (1,0) parent and output-port width None both unknown_layout (no fabricated exact element); array element controls (read semantic-marked mem4[2] + unmarked write-only mem4[0] inheriting authoritative parent semantic array layout/declared packed width) exact element bus; bit-subdriver claims unknown; profile no fake bit meta | P215.4c closes |
| Task-formal/output not modeled (3.2g R1) | coarse only | Explicit unknown task_formal_unmodeled; never guess | P215.4c query unknown; producer unmodeled P215.4d/P215.5 |
| Conservative no-resolved-driver policy (3.2g R2) | coarse/missing_driver | Explicit unknown; keep declaration guards; no fallback | P215.4c; richer contract P215.4d/P215.5 |
| Non-applicable bit recovery concat/cast/unary/unknown-width/element/multidim + exact->coarse + concat remainder bit->range lift (3.2g R3) | coarse edges; query recovery still answers coarse/literal | Delete recovery -> explicit unknown; whole bus graph answer kept; no bit->range lift in P215.4c | P215.4c; concat-remainder/typed recovery P215.4d |
| CONNECTION coarse bridge / port A02 (3.2g R4; 3.2e/3.3d; 4b A02) | port claims across instance connection unknown guard | Retain A02 explicit unknown token; no inferred connection provenance | P215.4c retains; typed port/connection claims P215.4d |
| Snapshot v2 / pre-g / pre-3.3b/d snapshots (3.2g R5; 3.3b/c/d; 3.2e) | legacy flags; snapshot 1.0 authority g-v1 | No v2; guard predicates/reasons §3.5; P215.5 re-save/golden | P215.5; P215.4c no bump |
| Dead parallel producer cleanup (3.2g R6) | removed 3.2g N-G1/G8 | Not reopened | Closed 3.2g |
| 3.2f R6 leftovers (`extract_port_width`, shadow-node cleanup, `_instance_port_metadata` census, `(1,0)` provenance cleanup, trailing-parser scanner visibility, `_iter_children` shrink, C-133 instance/generate namespace) (3.2g R7) | graph/cleanup debt | Do not absorb unless query fallback deletion directly depends; Rule Card handles `(1,0)` unknown, remaining not closed here | P215.6/cleanup item; P215.4c residual records none closed |
| Full canonical / GPGPU (3.2g R8) | deferred | Not run P215.4c; targeted + static gate only | P215.6 |
| 3.3a query confidence `"["` text residual (3.3a P2-3) | `signal.py:49-59` `_confidence` | Replace with outcome-based confidence; F-CONFIDENCE-UNKNOWN | P215.4c closes |
| 3.3a unpacked-array net-init whole-bus driver residual | P215.3.3a §R-P2-1 | Query bit query on unknown element -> explicit unknown; whole bus coarse graph answer retained; no guess | P215.4c explicit unknown; producer/whole-target fact P215.4d/P215.3.2e closed boundary |
| 3.3a snapshot payload/node-id consumers not re-versioned | snapshot 1.0 | No v2; guard predicates; P215.5 re-save | P215.5 |
| 3.3b expression/per-ref `DriverRef` width/signed None transitive claim residual | known-node authority keeps existing claims; per-ref metadata None can allow transitive verify | Preserve existing known-node authority controls (P215.4a/b/P215.3.2d/SPI); do not loosen; deciding ref missing/unknown -> explicit unknown guard; metadata completeness residual not claimed closed | **P215.4d** (expression/ref metadata completeness) / P215.5 snapshot; P215.4c explicit guard only |
| 3.3b `(1,0)` provenance cleanup / class-property width fallback | P215.3.3b/P215.3.2e | Rule Card treats ONLY closed placeholder shapes (failed typed array_element/nested array-chain/packed_member context or residual unmarked bit-metadata-less (1,0) parent-non-None internal packedmd placeholder; plus width None/extra.placeholder/layout_source unknown/legacy) as unknown_layout, never default; unmarked top-level declaration [1:0]=(1,0) parent None is a known 2-bit whole bus; unmarked write-only array_element (1,0) and nested 2D/3D array-chain elements inheriting authoritative parent semantic array root/declared packed width are known element buses; complete typed packed_member (read/write-only packed or unpacked struct) is a known member bus/bit; parented slice/bit with bit metadata (`top.w[1:0]`) is known; no blanket `parent is not None` placeholder; full (1,0) declaration-vs-placeholder provenance marker cleanup remains P215.6/cleanup; class-property width fallback remains P215.3.2e residual (closed milestone) not query fallback | P215.4c metadata precedence; cleanup residual owner P215.6/cleanup |
| 3.3c multi-target concat LHS layout residual | call-assign selected concat | Not query fallback; do not claim exact; query unknown if typed mapping absent | P215.4d |
| 3.3d port endpoint stats / `P-ENDPOINT-STATS` / port connection claims residual | A02 guard; port endpoints exact/unknown | Retain A02 unknown; port layout/stats producer facts not claimed closed | P215.4d (port/connection provenance) / P215.5 docs |
| 3.3d textual query confidence for bracketed canonical names | `_confidence` / bit hints | Semantic confidence/bit hints gate; no suffix heuristic | P215.4c closes |
| 3.3d `P2-7 collect_one_module` / `P2-8 bitWidth census` | graph extraction/census (closed 3.3d/P215.3.2f?) | Not query fallback; do not absorb; note residual ownership unchanged | P215.6/cleanup if still open (not claimed closed by P215.4c) |

---

## 6. Deletion strategy and sequencing

### 6.1 Replacement authoritative contract

```text
One shared module/API: query_provenance.py QueryOutcome/QueryUnknown/TargetOutcome
+ semantic bit identity/metadata precedence §3.3 + deterministic reason table
§3.2/§3.3. Traversal, CLI/compact, GraphSession/session, profile, driver_stats,
consistency, evidence, --bits/paths/dataflow/impact, and verification consume
it. Conservative dependencies go ONLY in QueryUnknown.dependencies; exact
nodes/stats/claims never include them. UNKNOWN absorbs recursive results;
claims check unknown before membership/edge/reachability.
```

### 6.2 Sequencing (executable gates)

```text
Step 0 (before deletion): freeze 6a5aedb7; role census of every query consumer
  over canonical fixtures + §7 shapes: classify exact / explicit unknown
  (kind) / legacy fallback / residual; assert §4/§5 baseline; record pre-fix
  failing matrix rows.
Step 1: add query_provenance module (QueryOutcome/QueryUnknown/TargetOutcome,
  semantic identity metadata precedence §3.3, reason table/merge rank, shared
  resolvers) and outcome APIs on SignalTracer/UnifiedTracer; wire consumers
  read-only (no behavior change for exact controls); update JSON contract
  optional field and tests in same batch. Gate: existing exact controls; no
  golden delta; reason determinism unit tests.
Step 2: delete endpoint_fallback.py + callers + endpoint_fallback output;
  replace with QueryOutcome. Gate: F-ENDPOINT-FALLBACK-GONE, grep no query
  compile_graph, P213 tests updated.
Step 3: replace missing-bit/parent-bus/dynamic redirect/profile base/stats root
  fallback with TargetOutcome resolution taxonomy; delete _trace_missing_node
  recursion, _lift_missing_bit, _load_bus_fallback, _dynamic_element_fallback,
  profile base substitution, resolve_signal base answering. Gate: F-MISSING-BIT,
  F-DEPTH-PARITY, F-ARRAY-MISSING, F-PROFILE-PARITY, F-EVIDENCE-UNKNOWN,
  session parity, depth1==default.
Step 4: delete legacy expression/string/op mapping + virtual nodes and replace
  with accepted IR only; unknown reason precedence legacy vs unsupported. Gate:
  F-LEGACY-EXPR-UNKNOWN, F-CONCAT-UNKNOWN, F-VIRTUAL-NODE, IR positive controls,
  no virtual node ids.
Step 5: replace id/name/suffix heuristics with shared metadata precedence:
  _BIT_SUFFIX_RE semantic uses, _bit_index_of, _rel_bit, _bit_base, _bit_in_range,
  _confidence, profile _bit_meta, consistency _is_bit_like/_bit_identity, bit
  hints gating, dynamic regex registration. Gate: F-PACKEDMD-PRECISION (both
  internal semantic and output-port width-None), F-PACKED-MEMBER (read+
  write-only packed struct member, nested packed member, unpacked struct
  member, packed bit member; internal packedmd negative control), F-NAME-NONBIT,
  F-ARRAY-MISSING (read semantic-marked + write-only unmarked parent-inherited
  2-bit 1D + nested 2D/3D array element controls + parented slice control),
  F-FUNCTIONAL metadata precedence (scalar/(0,0)/top-level [1:0]=(1,0) and
  [3:0]=(3,0), unmarked write-only 1D/nested array chain under authoritative
  array root, complete packed_member, parented slice/bit exact vs closed
  placeholder shapes (failed typed array/member context or residual
  bit-metadata-less (1,0) parent non-None internal packedmd placeholder)),
  F-CONFIDENCE-UNKNOWN, F-BIT-HINT-ELEMENT, F-TRACE-DETAILED-UNKNOWN.
Step 6: propagate UNKNOWN through stats/precision/conflict/claims with exact-only
  representation; verification driver/bit/path consult outcome/target unknown
  before membership/edge/reachability; legacy snapshot predicates/reasons
  applied to trace/profile/stats/evidence/consistency. Gate: F-STATS-UNKNOWN,
  F-LEGACY-SNAPSHOT-UNKNOWN (per flag), F-UNKNOWN-CLAIM-NEG (driver/bit/path),
  F-PORT-A02-UNKNOWN, exact conflict/literal/fill controls.
Step 7: --bits/paths/dataflow/impact/profile/evidence/consistency/GraphSession/
  lookup shapes per §3.6/§3.7; registry/capabilities wording updates; gate
  F-BITS-ARGS, F-CONSISTENCY-UNKNOWN, F-EVIDENCE-UNKNOWN, F-PROFILE-PARITY,
  JSON contract/golden no-delta assertions.
Step 8: adapt tests enumerated §9 only where card supersedes old fallback rows;
  add new test file; run targeted/affected + static gates; freeze for WIP/closure
  review. Full canonical deferred P215.6.

Rollback / controls:
  R1 behavior-local steps; no runtime/env switch; revert step returns base.
  R2 freeze P215.3.2g/P215.4a/b exact controls as positive baselines; any change
     is regression.
  R3 every changed matrix row fails pre-fix or is explicit control; record
     pre-fix failures.
  R4 no deletion before replacement unknown reason/consumer wiring; exact empty
     distinguished from unknown empty by resolution/query_unknown.
  R5 discovered producer/target-fact need -> P215.4d/P215.5, not call-site guess.
  R6 no golden/cache/snapshot refresh; golden-covered row no-delta assertion.
  R7 conservative deps never enter drivers/loads/stats even during migration.
```

### 6.3 Proof obligations

```text
P1 grep/import: zero query compile_graph/apply_endpoint_graph; zero endpoint_fallback;
   zero _node_any virtual node; zero legacy mapping helpers/tables; zero
   _BIT_SUFFIX_RE semantic decision; zero missing-bit parent/dynamic/base profile/
   stats root fallback; zero _bit_meta suffix-derived select/offset.
P2 every returned driver/load id exists in graph (or exact/unknown lists empty).
P3 all §7 legacy/unknown shapes: CLI/compact/session/profile/stats/consistency/
   evidence/--bits paths/dataflow/impact report explicit unknown consistently
   with deterministic kind/reason; driver/bit/path claims unknown (not verified/
   contradicted); precision unknown; exact-only lists; stats exact-subset values
   and conflict unknown; compact preserves query_unknown.
P4 exact controls pass with same exact drivers/stats/claims; no false unknown.
P5 per-flag legacy snapshot fixtures prove trace/profile/stats/evidence/claim
   unknown; fresh and unrelated controls exact.
P6 missing packed bit vs missing packed element vs missing unpacked array element
   vs unresolved layout statuses/reasons distinct; no bit fallback for array.
P7 golden-covered dynamic/function/runtime rows remain byte-identical (no
   query_unknown marker-only addition); JSON contract optional field test updated
   and passes.
P8 static gates targeted pytest, semantic scanner (new regex allowances registered),
   mypy/ruff touched, check_docs/svq-plan/svq-ledger; no full canonical.
```

---

## 7. Variant matrix (executable fixture ideas)

`Before` observed at 6a5aedb7; `After` P215.4c. Changed rows must fail pre-fix.
Exact fields defined in §3.4/§3.6/§3.7.

| ID | RTL / setup / query | Before | Expected after | Control / assertions |
|---|---|---|---|---|
| F-MISSING-BIT | `y[7:4]=a`; `trace fanin top.y[3]` depth=1/default; CLI + GraphSession | depth1 []; default []; precision unknown; resolution bit_base_fallback; endpoint_fallback marker | both: drivers [], resolution `bit_unknown`, bit_fallback true, precision unknown, coarse_fallback false, query_unknown {kind:bit_node_missing, reason constant, dependencies:[]}, no parent map; claims driver/bit/path unknown | F-UNKNOWN-CLAIM-NEG; N-1/N-2/N-4 |
| F-DEPTH-PARITY | `b=a[0]; b=a[1]; trace fanin top.b[0]` depth=1/2/default; whole top.b control | depth1 []; depth2/default `[a[0],a[1]]` conflict possible | missing bit all depths drivers []/bit_unknown/unknown; whole scalar `top.b` exact drivers `[a[0],a[1]]` bus/bit control | exact whole control; N-2 |
| F-LEGACY-EXPR-UNKNOWN | `s=a&b; y=s[3]`; `trace fanin top.s[3]`; `trace fanin top.y` depth1 vs default; claims driver `top.s[3]<-top.a`, transitive `top.y<-top.a`, nontransitive `top.y<-top.s[3]` | top.s[3] bus/coarse true, drivers [top.a,top.b], dc=2 multi true; claims verified; top.y default [a,b,s3] | top.s[3]: drivers [] exact-only, query_unknown {kind:legacy_expression_mapping, dependencies:[top.a,top.b]}, precision unknown, dc=0 multi false conditional false conflict unknown; claims unknown. top.y depth1: exact [top.s[3]], precision bit, no unknown; nontransitive claim verified. top.y default: exact drivers [top.s[3]], deps [top.a,top.b], precision unknown, query_unknown legacy_expression_mapping, dc=1 multi false conflict unknown; transitive claims unknown (membership ignored because outcome unknown) | N-3/N-6; IR positive controls |
| F-CONCAT-UNKNOWN | `h={c,4'hA}`; queries h[8],h[11],h[12],h[15]; direct literal d[11] control | h[8]/[11] `["1'b0"/"1'b1"]` precision bit; h[12]/[15] `[top.c]` bus | all: resolution `bit_unknown`, bit_fallback true, drivers [], deps [], precision unknown, query_unknown bit_node_missing, dc=0 conflict unknown; claims unknown. direct `d[11]` exact `1'b1`, resolution exact, bit_fallback false, dc=1 conflict none, claim verified | N-4/N-12 |
| F-VIRTUAL-NODE | `p={x,8'h00}`; `top.p.b[0]`; typed fill `b[4]` control | p.b[0] drivers `["1'b0"]` dc=0 virtual; fill real const exact | p.b[0]: resolution bit_unknown, drivers [], truthful query_unknown, no id outside graph; fill exact real CONST node `1'b0`, dc=1 verified | N-5/N-12 every returned id in graph |
| F-PACKEDMD-PRECISION | internal `logic [1:0][3:0] arr; arr[1]=x` (node arr[1] width=(1,0) parent=top.arr extra={}; parent top.arr extra={} no is_array/layout_source) vs output-port `output logic [1:0][3:0] arr` (node width=None parent=top.arr extra={}); positive element control read/referenced `logic [1:0] mem4 [0:3]; assign o=mem4[2]` (top.mem4[2] semantic array_element width=(1,0); write-only top.mem4[0] control in F-ARRAY-MISSING/F-TYPED-EXACT-CONTROLS); queries fanin/profile/claims `arr[1]`, claim `<-x[0]` | internal precision bit drivers virtual-ish; output-port width None precision bit; profile fake bit select 1; claim x[0] verified | internal arr[1]: residual closed placeholder shape (bit-metadata-less (1,0) parent non-None, parent top.arr extra={} no is_array/layout_source, node not array_element/packed_member/array-chain, parent chain no authoritative array root) -> resolution exact identity + precision unknown + query_unknown {kind:unknown_layout}, drivers [] exact-only, profile bit=null (no fake select/offset), bit-subdriver claim unknown_layout not verified/contradicted. output-port width None: same unknown_layout shape (resolution exact identity + precision unknown + query_unknown unknown_layout, drivers [], profile bit null). Positive controls read mem4[2], nested write-only/read 2D/3D elements, packed struct member top.s.f, and parented slice top.w[1:0]: resolution exact, precision bus, bit.kind element/range appropriate, select/offset null where element/member; internal top.arr[1] negative remains unknown so packed-member/array/slice exemptions cannot swallow it. Bit query control on known bit stays bit exact | N-4/N-5/N-6/N-12; identical query_unknown.kind across trace/profile |
| F-PACKED-MEMBER | packed struct read+write-only `typedef struct packed { logic [1:0] f; logic g; } s_t; s_t s; always_comb s.f=d;` with and without `assign o=s.f`; nested packed struct `inner_t i; outer_t s; always_comb s.i.f=d`; packed bit member `always_comb s.g=d; assign o=s.g`; unpacked struct `typedef struct { logic [1:0] f; logic g; } su_t; su_t s; always_comb s.f=d`; struct array `s_t s [0:3]; always_comb s[0].f=d`; internal packedmd negative control `logic [1:0][3:0] arr; always_comb arr[1]=x;`; queries fanin/profile/claims `top.s.f` (read+write-only), `top.s.i.f`, `top.s.g`, `top.s[0].f`, `top.s.f` unpacked, `top.arr[1]` | fresh `top.s.f` width=(1,0) parent=top.s br=[2:1] pbs=2 pbe=1 extra={packed_member:true}; read+write-only CLI exact bus drivers [top.d] dc=1 conflict none query_unknown None claim verified; nested `top.s.i.f` exact bus; `top.s.g` exact bit; unpacked struct trace exact bus drivers [top.d] (current claim unknown via legacy parent width-None guard); internal packedmd arr[1] currently exact bus (must become unknown_layout) | read+write-only 2-bit packed struct member `top.s.f`: known member bus resolution exact, precision bus, bit_fallback false, coarse_fallback false, drivers [top.d], dc=1, multi_driver false, conflict none, query_unknown None, claim `top.s.f <- top.d` verified; nested `top.s.i.f` same exact member bus drivers [top.d]; packed bit `top.s.g` width=(0,0) br=[0] pbs=pbe=0 exact bit dc=1 drivers [top.d] claim verified; struct-array member `top.s[0].f` parent=None width=(1,0) unmarked exact 2-bit whole bus; unpacked struct `top.s.f` width=(1,0) parent=top.s (parent width=None extra={}) complete typed member metadata br=[1:0] pbs=1 pbe=0 -> known member bus trace exact bus drivers [top.d] and claim verified via shared layout authority (legacy parent width-None guard removed); internal `top.arr[1]` negative remains resolution exact identity + precision unknown + query_unknown {kind:unknown_layout}, drivers [] exact-only, profile bit null | N-4/N-5/N-6/N-12; BOTH read and write-only packed struct member controls asserted; nested + unpacked struct sanity asserted; internal placeholder negative control cannot be swallowed by packed_member exemption |
| F-ENDPOINT-FALLBACK-GONE | P213 synthetic typed graph without direct bit edge; fanin/fanout depth1 | endpoint_fallback returns mapped nodes via compile_graph; endpoint_fallback metadata | resolution bit_unknown, drivers [], query_unknown bit_node_missing; no endpoint_fallback field; no compile_graph import/call | N-7 grep/import |
| F-TYPED-EXACT-CONTROLS | direct copy, scalar extension/fill, nonzero-LSB, typed literal/repeat, conditional branches, explicit RTL bit/slice, port typed direct bits, `assign q=a` scalar parent None; r3 declaration-width exact controls: `logic [1:0] q; assign q=a[1:0]`, `output logic [1:0] sel`, `logic [1:0] fsm_state; always_ff @(posedge clk) fsm_state<=d`, `logic [3:0] w; assign w=a` (fresh nodes width=(1,0)/(3,0), parent None, extra={}, all legacy flags false); r4 write-only 2-bit unpacked element controls: `logic [1:0] m [0:3]; always_comb begin m[0]=d; m[1]=d; end assign o=m[1];` read/referenced `top.m[1]` semantic-marked extra={layout_source:semantic, layout_ref:top.m[1], ref_select:element, array_element:true} and write-only `top.m[0]` unmarked extra={array_element:true} parent=top.m (parent width=(1,0) is_array+layout_source semantic) both width=(1,0); write-only-only variant `logic [1:0] m2 [0:3]; always_comb m2[0]=d;` parent top.m2 extra={is_array:true} width=(1,0) no layout_source semantic; output unpacked array write-only `output logic [1:0] mo [0:3]` top.mo[0] unmarked parent top.mo is_array width=(1,0); r5 packed-member/nested/slice exact controls: packed struct read+write-only `s.f` (width=(1,0) parent=top.s extra={packed_member:true} br=[2:1] pbs=2 pbe=1), nested `top.s.i.f`, unpacked struct `top.s.f`, nested 2D/3D unpacked arrays write-only+read (`top.m[0][0]`/`top.m[0][1]`/`top.m[0][0][0]`/`top.m[0][0][1]` width=(1,0) extra={} under authoritative is_array root), parented write-only slice `logic [7:0] w; always_comb w[1:0]=d;` top.w[1:0] width=(1,0) parent=top.w br=[1:0] pbs=0 pbe=1 extra={} | exact/verified existing values; fresh probes top.q/fsm_state exact bus dc=1, claim fsm_state<-d verified; write-only top.m[0] and read top.m[1] both current exact bus drivers [top.d] dc=1 conflict none query_unknown None, claim top.m[0]<-top.d verified; packed struct top.s.f read+write-only exact bus drivers [top.d] dc=1 claim verified; nested struct top.s.i.f exact bus; unpacked struct trace exact bus (claim verification shared authority); nested 2D/3D element CLI exact bus drivers [top.d] dc=1 claims verified but current coarse_fallback true (legacy bracket heuristic); write-only slice top.w[1:0] exact bus drivers [top.d] dc=0 claim verified | unchanged exact drivers/stats/claims; no query_unknown; precision bus (buses)/bit (scalar/bit) as appropriate, bit_fallback false, resolution exact; scalar `(0,0)` parent None exact bit; `top.q` exact bus drivers `[top.a[1:0]]` dc=1 claim `top.q <- top.a[1:0]` verified; `top.sel` port exact bus; `top.fsm_state` exact bus drivers `[top.d]` dc=1 conflict none claim `top.fsm_state <- top.d` verified; `top.w` exact whole bus (width=(3,0)) claim verified; r4 write-only 2-bit unpacked elements (both fixture shapes incl. write-only-only parent is_array without layout_source semantic and output unpacked array) exact element bus: resolution exact, precision bus, bit_fallback false, coarse_fallback false, drivers `[top.d]`, dc=1, conflict none, query_unknown none, claim `top.m[0] <- top.d`/`top.m[1] <- top.d` verified; r5 exact controls: read+write-only packed struct member top.s.f/nested top.s.i.f/nested 2D+3D write-only/read unpacked elements exact element/member bus resolution exact, precision bus, bit_fallback false, coarse_fallback false (fixes legacy bracket-heuristic true), drivers `[top.d]`, dc=1, conflict none, query_unknown none, claims verified; parented slice `top.w[1:0]` exact slice bus resolution exact, precision bus (NOT unknown/placeholder despite parent non-None), coarse_fallback false, drivers `[top.d]`, no query_unknown, claim verified; closed placeholder controls (internal `top.arr[1]` residual shape, width-None output-port) remain unknown_layout (N-5/F-PACKEDMD-PRECISION) | positive controls fail if broken; no false unknown; both read and write-only array element shapes + packed member shapes + nested 2D/3D chains + parented slice asserted |
| F-LEGACY-SNAPSHOT-UNKNOWN | five flag fixtures (port/element/expression/procedural/typed_applicability) + unrelated signal + fresh graph; trace/profile/stats/claims | claims unknown; trace/profile/stats can report non-unknown | each affected target: resolution exact/relative (identity; node exists) + precision unknown + query_unknown exact token (5 tokens), drivers [], stats 0/false/conflict unknown, profile no invented layout/bit, claims unknown; consumers never infer exact from resolution; unrelated/fresh signals exact controls | per-flag fixtures N-7; exact token assertions |
| F-PORT-A02-UNKNOWN | struct.sv instance port claim CLI+session; top-level known port control | unknown unverifiable guard | unchanged explicitly unknown; machine.unknown_kind = port_connection_unresolved = machine.query_unknown.kind; top-level known port exact control | N-8; do not delete guard |
| F-STATS-UNKNOWN | `top.s[3]`, `top.y` recursive, missing-bit, legacy snapshot; exact real conflict control | stats/conflict look exact on fallback | unknown rows deterministic fields: s[3] dc=0 multi false cond false conflict unknown; top.y recursive drivers [s3], dc=1 multi false conflict unknown; missing dc=0 conflict unknown; query_unknown present; exact conflict `y=a;y[12]=c` dc=2 multi true conflict possible | N-10/N-11 |
| F-EXACT-EMPTY-VS-UNKNOWN | existing input bit `top.a[0]` fanin vs missing bit `top.y[3]`; GraphSession drivers/loads | both []/count0 without distinction | existing node: resolution exact, precision bit (known empty), drivers [], no query_unknown, bit_fallback false; missing: resolution bit_unknown, precision unknown, query_unknown, bit_fallback true; session fields match | N-11 |
| F-PROFILE-PARITY | sync_fifo.data_out[3] missing bit profile; existing bit profile; known array element profile (read semantic-marked mem4[2] + write-only unmarked mem4[0] + nested 2D/3D write-only/read elements inheriting authoritative array root/declared packed width); complete packed struct member profile (top.s.f read/write-only, nested top.s.i.f, packed bit top.s.g); parented slice top.w[1:0] profile; internal packedmd residual placeholder (1,0) profile; width-None port element | base fallback profile with fake bit select/offset | missing -> success unknown row (resolution bit_unknown, precision unknown, query_unknown, bit=null, driver_count/load_count exact 0); existing bit -> semantic select/offset; known array element read mem4[2], write-only mem4[0], nested top.m[0][0] -> resolution exact, precision bus, bit.kind="element", select/offset null; packed struct member top.s.f/nested top.s.i.f -> resolution exact, precision bus, no invented bit select; packed bit top.s.g -> bit kind select/offset semantics; parented slice top.w[1:0] -> resolution exact, precision bus, bit.kind="range", select/offset null; internal residual placeholder (1,0) and width-None -> resolution exact identity + precision unknown + query_unknown unknown_layout, bit null | N-12; profile schema fields asserted |
| F-BITS-ARGS | paths/dataflow/impact `--bits` missing bit, missing range, existing bit, missing packed element, missing array element, width-None/unresolved closed placeholder (1,0)/legacy existing node, exact read/write-only array element, exact nested array chain, exact packed struct member, exact parented slice | missing -> base bus resolved, precision bus, coarse_fallback true; paths found via base | normalize endpoint resolved null, precision unknown, coarse false, kind bit_unknown (missing bit/range)|packed_element_missing|array_element_missing|unresolved_layout (existing unknown node; query_unknown.kind actual unknown_layout/legacy_snapshot_*), query_unknown; paths found=null/path=null/count0/exit0/query_unknown, one: hop_count:null/path:null, all: count:0/all_paths:[]; dataflow is_reachable=null/search_status unknown/paths[]/query_unknown/exit0; impact row precision unknown/resolved null/total_paths0/query_unknown/exit0, resolution aligned with --bits kind; exact bit/range/bus unchanged and declaration-width exact endpoint exact and read/write-only/nested array element, packed struct member, parented slice exact endpoints bus | N-13 command-level assertions |
| F-NAME-NONBIT | unpacked array element mem[1] (read semantic-marked and write-only unmarked parent-inherited), nested 2D/3D elements `top.m[0][0]`/`top.m[0][0][0]` (unmarked chain to authoritative is_array root), complete packed struct member `top.s.f` read+write-only (packed_member typed metadata), parented slice `top.w[1:0]` (bit_range/pbs/pbe, not element/placeholder), packed element `arr[1]` residual placeholder (1,0) parent non-array/non-semantic, generate scope name `g[0]`, metadata-less synthetic `top.b[9]`; `_bit_index_of` unit | suffix regex treats bracketed as bit/fallback | semantic metadata/parent/typed layout only: mem array element (read semantic marker or write-only parent inheritance) element bus exact, nested 2D/3D chain element bus exact, packed struct member `top.s.f` member bus exact, parented slice `top.w[1:0]` slice bus exact, packed arr[1] residual placeholder -> resolution exact identity + precision unknown + query_unknown unknown_layout (not bit), generate scope not bit, metadata-less id -> None/not semantic bit; no false bit precision/conflict/claim | N-4/N-14 |
| F-ARRAY-MISSING | `logic [1:0] mem [0:3]`; `always_comb begin mem[0]=d; mem[1]=d; end assign o=mem[1];`; `top.mem[9]` missing unpacked element; trace/GraphSession/evidence/verify; pinned existing-element positive controls BOTH shapes: (A) read/referenced `mem[1]` node width=(1,0) parent=top.mem extra={layout_source:semantic, layout_ref:top.mem[1], ref_select:element, array_element:true}; (B) write-only `mem[0]` node width=(1,0) parent=top.mem extra={array_element:true} ONLY (unmarked; parent top.mem width=(1,0) is_array+layout_source semantic authoritative); plus write-only-only variant `logic [1:0] m [0:3]; always_comb m[0]=d;` parent top.m extra={is_array:true} width=(1,0) no layout_source semantic; r5 nested chain controls: 2D write-only+read `logic [1:0] m [0:1][0:3]; always_comb begin m[0][0]=d; m[0][1]=d; end assign o=m[0][1];` (`top.m[0]` width=None array_element for write-only-only variant or width=(1,0) semantic element for read+write; `top.m[0][0]` width=(1,0) parent=top.m[0] extra={} unmarked; `top.m[0][1]` semantic ref_select element); 3D write-only+read `logic [1:0] m [0:1][0:2][0:3]; always_comb begin m[0][0][0]=d; m[0][0][1]=d; end assign o=m[0][0][1];` (`top.m[0]` width=None array_element, `top.m[0][0]` width=None unmarked wrapper, leaves width=(1,0) extra={}/semantic element) | bit_base_fallback path; trace_detailed empty/uncertain; no explicit unknown; nested element current CLI exact bus but coarse_fallback true | missing `top.mem[9]`: resolution `array_element_missing`, bit_fallback false, precision unknown, query_unknown array_element_missing, drivers [], evidence row explicit unknown, claims unknown; no parent bit fallback; ALL existing element controls (A read semantic-marked mem[1], B write-only unmarked mem[0], write-only-only m[0], nested 2D/3D write-only+read `top.m[0][0]`/`top.m[0][1]`/`top.m[0][0][0]`/`top.m[0][0][1]`) exact element bus: resolution exact, precision bus, bit_fallback false, coarse_fallback false (per §3.4 exact-row rule for whole-target element; fixes legacy nested coarse true), drivers `[top.d]` dc=1 conflict none no query_unknown, claims `top.mem[1] <- top.d` / `top.mem[0] <- top.d` / nested claims verified, profile bit.kind="element" select/offset null; positive control asserts A/B shapes AND nested 2D/3D chains so 1D/read-only passing cannot hide write-only or nested failures; internal packedmd `top.arr[1]` residual negative remains unknown_layout | N-4; read+write-only 1D+nested fixture shapes pinned |
| F-DYNAMIC-REGEX | regex-only dynamic id node lacking extra.dynamic vs semantic extra.dynamic node; golden dynamic whole-bus row | regex marks dynamic_index/precision unknown | semantic extra primary; regex fallback registered and sets dynamic_index/precision unknown marker; golden dynamic row byte-identical without query_unknown; no bit/known exact from regex | N-16 golden no-delta |
| F-BIT-HINT-ELEMENT | `bit_hint_payload` on packed multidim bus with element `arr[1]` and real bit nodes | every bracketed descendant listed as bit_nodes | only semantic bit nodes listed; packed element excluded; hint remains additive hint-only | N-4 |
| F-CONFIDENCE-UNKNOWN | provenance/confidence tests: exact bit precise; mixed parent-bus bit (exact list contains bus/constant-precision node => coarse_fallback true per §3.4); unknown outcome; empty known | `"[" in id` heuristic low/high/uncertain | outcome-based: unknown/no-driver uncertain; exact bit mixed coarse low; exact precise/whole high (coarse_fallback false); chain/dataclasses expose query_unknown | N-14 |
| F-TRACE-DETAILED-UNKNOWN | `trace_detailed`/`trace_fanin_detailed`/`SignalChain`/`DriverChain`/`LoadChain` on UNKNOWN and exact; covergroup sampling chain on unknown sampled signal (`query/covergroup.py:180`) | plain lists/confidence; no unknown state; covergroup drivers silently use list | exact-only lists + optional query_unknown/precision field; unknown outcome marked; SamplingInfo.drivers exact-only + SamplingInfo.query_unknown `{signal,kind,reason,dependencies}` emitted only when nonempty, no conservative deps; out-of-graph/array tests updated | N-13 |
| F-EVIDENCE-UNKNOWN | `trace evidence` on missing bit and exact bit | missing bit ok with empty evidence/no unknown field | missing: row success resolution bit_unknown/precision unknown/query_unknown, evidence [], error ""; exact evidence unchanged; no resolver on missing id | N-13 |
| F-CONSISTENCY-UNKNOWN | `verify consistency --signal` missing/legacy snapshot/known; structural checks; reciprocity graph containing a node whose depth=1 fanin or fanout outcome is UNKNOWN (e.g. width-None layout or missing bit reference) | bit_base_fallback signal_error; legacy not applied to checks; exact-only list sets could fabricate reciprocity violation | unknown signal/legacy -> check status unknown/error kind, coverage_complete false verified false; semantic bit-like/consistency checks; coverage note updated; reciprocity node with UNKNOWN outcome excluded from violation derivation, counted in excluded.unknown, listed in unknown_nodes [{node,kind,reason}], status unknown (or violated only from exact-derived violation), coverage_complete false, no fanout_not_reciprocal fabricated from UNKNOWN set; known control passes | N-7/N-14 |
| F-WHOLE-BUS-RESIDUALS | wire_ext whole; override whole/bit; bridge outer; task-formal; no-resolved-driver | wire_ext/override/bridge boundaries; task/no-resolved coarse | non-fallback residuals remain documented; task/no-resolved bit query explicit unknown never verified; no fabricated fixes; P215.4c does not claim closed | N-15 scheduler owns P215.4d |
| F-UNKNOWN-CLAIM-NEG | UNKNOWN bit queries (top.s[3], top.h[8], missing bit): claims driver (right/wrong), bit claim, path claim (explicit nodes and reachability) via CLI+GraphSession; identity missing endpoint negative | can verify/contradict via fallback | ALL return status unknown; query-driven unknown has machine.unknown_kind == machine.query_unknown.kind in NEW_QUERY_UNKNOWN_KINDS (never verified/contradicted); identity error uses unresolved_endpoint with no query_unknown; direct depth1 exact claim control verified | driver+bit+path claim fixtures required; unknown_kind enum/token aligned |
| N-1 | no query compile_graph/endpoint_fallback | — | grep/import test fails if reintroduced | static |
| N-2 | no missing-bit parent traversal | — | parent bus not returned; depth parity | unit/instrument |
| N-3 | no legacy expression/string mapping | — | grep helpers/tables absent; UNKNOWN reason legacy_expression_mapping vs unsupported distinct | static/fixture |
| N-4 | no fabricated id/virtual node | — | every driver/load id in graph; no `_node_any` | unit |
| N-5 | no metadata-less/width-None/placeholder-(1,0) default; no blanket `parent is not None` placeholder | — | CLOSED placeholder shapes only -> unknown_layout, not bit/bus exact: width None / extra.placeholder / layout_source=="unknown" / legacy flag; failed typed array_element/nested array-chain (no authoritative is_array/semantic root, broken/non-structural chain, width None/mismatch, unknown/legacy root/intermediate); failed packed_member typed layout (missing/unknown/legacy parent, incomplete/mismatched width/span/out-of-bounds); residual unmarked bit-metadata-less (1,0) parent non-None internal packedmd placeholder shape (`top.arr[1]`, parent extra={} non-array/non-semantic). NOT placeholder/unknown: unmarked top-level [1:0]=(1,0) parent None and [3:0]=(3,0) parent None exact whole buses; unmarked write-only 1D array_element and nested 2D/3D array-chain elements inheriting authoritative array root/declared packed width exact element buses; complete typed packed_member read/write-only packed or unpacked struct exact member bus/bit (`top.s.f`/`top.s.i.f`/`top.s.g`); parented slice/bit with bit_range/pbs/pbe metadata (`top.w[1:0]`) exact bus/bit; read+write-only 1D/nested element and packed-member controls pass (F-TYPED-EXACT-CONTROLS/F-PACKED-MEMBER/F-ARRAY-MISSING); internal packedmd arr[1] residual shape remains unknown_layout | unit |
| N-6 | no false verified/contradicted on UNKNOWN | — | driver/bit/path claim unknown both directions | claim suite |
| N-7 | legacy snapshot per-flag projections + A02 retained | — | trace/profile/stats/evidence/claims unknown with exact tokens; fresh controls exact | snapshot suite |
| N-8 | no conservative deps in drivers/loads/stats | — | query_unknown.dependencies only; dc excludes | unit |
| N-9 | exact positive controls unchanged | — | P215.4a/b/3.2d/3.2g controls exact | regression |
| N-10 | real conflict preserved | — | `y=a;y[12]=c` dc=2/multi/conflict possible | P215.4a |
| N-11 | proven nonparticipation contradicted; known-empty exact | — | `p.b<-top.x` contradicted; input bit exact empty | P215.4b/control |
| N-12 | direct literal/fill exact verified | — | `d[11]`/`b[4]` verified; fill real CONST | P215.4a/3.2d |
| N-13 | JSON/golden compatibility | — | exact/dynamic golden rows unchanged; contract optional field; no golden refresh | test_json_contract/test_trace_batch |
| N-14 | one shared authority/no call-site special cases; resolution/kind rule §3.2 | — | code inventory one resolver; no shape whitelist; existing-node UNKNOWN identity resolution + precision/query_unknown; --bits kind aligned; no drift | static review |
| N-15 | no full canonical per small change | — | targeted/static stage gate; full P215.6 | process |
| N-16 | dynamic/function/runtime marker rows preserved | — | no query_unknown for marker-only rows; markers unchanged | golden/control |
| N-17 | profile `_bit_meta` no suffix fabrication | — | internal packedmd residual placeholder element and width-None -> bit null; known array element (read semantic-marked or unmarked write-only 1D/nested array-chain inheriting authoritative array root) -> kind element/select offset null; complete packed struct member top.s.f/nested top.s.i.f -> member bus no invented bit select (packed bit top.s.g -> bit metadata); parented slice top.w[1:0] -> kind range no fake element; no select/offset invented | profile suite |
| N-18 | consistency/capabilities wording updated | — | note/registry/BIT_PRECISION tests adapted | docs/contract tests |
| N-19 | no claims closure beyond §5/§12 | — | exact residuals registered/unowned blocking | closure checklist |
| N-20 | no snapshot/cache version bump | — | versions unchanged; no graph shape | build identity |

---

## 8. Consumer inventory

```text
Query core / traversal:
  query/signal.py                      SignalTracer list + outcome APIs, chains,
                                       confidence, driver metadata fallback
  query/signal_traversal.py            recursive/depth1 traversal, missing/bit
                                       lift/load/dynamic redirects, expression
                                       mapping callers, packed member, stats path
  query/expr_bit_mapping.py            IR accepted ops, legacy map/virtual const,
                                       packed member participation, bounds/sign
  query/bit_drivers.py                 per-bit candidate resolver, coverage,
                                       assignment identity, direct supersession
  query/endpoint_fallback.py           DELETE (query-time compile_graph)
  query/verification.py                claim/connection semantics, legacy flags,
                                       layout/ref/A02/missing_driver guards,
                                       outcome-first driver/bit/path guidance
  query/session_ops.py                 session resolve shared TargetOutcome,
                                       consistency signal target, verify_claim
  query/consistency.py                 reciprocity/bit_mapping, _is_bit_like,
                                       _bit_identity, coverage note,
                                       per-node UNKNOWN exclusion/status
  query/covergroup.py                  trace_sampling_chain :180 trace_fanin
                                       consumer -> outcome API, SamplingInfo
                                       exact-only drivers + query_unknown
  query/load.py                        LoadChain adapter -> outcome/query_unknown
  query/frontier.py                    frontier structural hint/owner
  endpoint_compiler.py                 compiler API retained; no query consumer
CLI / projections:
  cli/core/semantic/trace.py           _query_trace_items outcome, facts,
                                       query_precision, stats/conflict, compact,
                                       bit_fallback, query_unknown, impact
  cli/core/semantic/trace_common.py    regexes, node_precision/query_precision,
                                       resolve_node_id/_stats_nodes/physical bit,
                                       driver_stats_outcome, resolve_signal ->
                                       TargetOutcome, conditions
  cli/core/semantic/verify.py          claim/consistency resolve statuses
  cli/core/semantic/trace_profile.py   _bit_meta semantic metadata, profile
                                       outcome row/query_unknown, counts
  cli/core/semantic/trace_lookup.py    identity-only alias/bit_parent lookup
  cli/core/semantic/trace_evidence.py  evidence unknown row/resolution
  cli/core/semantic/_bit_args.py       normalize_endpoint unknown shape
  cli/core/semantic/_bit_hints.py      hint-only semantic-bit gating
  cli/core/semantic/paths.py           --bits unknown result shape
  cli/core/semantic/dataflow.py        --bits unknown result shape
  cli/core/semantic/constraints.py     resolve_signal caller disposition
  cli/core/semantic/covergroups.py     resolve_signal caller disposition;
                                       _sampling_dict query_unknown emission
  cli/core/semantic/frontier.py        resolve_signal caller disposition
  cli/core/locate/graph.py             resolve_signal seed disposition
  cli/core/semantic/trace.py impact    --bits/impact unknown row
  cli/_registry.py                     JSON_CONTRACT optional query_unknown,
                                       resolution enum/kind names, bit_fallback/
                                       coarse desc, impact_signal requested_range+
                                       nullable resolved_signal, paths_modes.one.
                                       found boolean|null, dataflow query_unknown,
                                       BIT_PRECISION precise/coarse/marker text
Session / API:
  graph_session.py                     drivers/loads precision/resolution/unknown;
                                       verify_claim/consistency parity
  session.py / _session_ops.py         library/session facade parity
  trace/unified_tracer.py              outcome delegation; remove semantic last_*
Contracts/docs (implementation updates where behavior changes; no design edit to
PLAN/CLAIMS/INDEX/CURRENT_TODO):
  SEMANTIC_CONTRACTS, ENVELOPE_*/JSON contract docs, CAPABILITIES_GENERATED,
  SNAPSHOT_SURFACE, CACHE_CONTRACT, P215_3_2_COVERAGE/P215_4_QUERY_PROVENANCE/
  P215_4B_RESIDUALS/P215_3_2G/P215_3_2E/P215_3_3A-D linkage
Tests:
  §9 full list incl. new test_p215_4c_typed_first_query.py
```

---

## 9. Test plan (required stage gate; P2-6 expanded)

```text
New: sim/tests/unit/test_p215_4c_typed_first_query.py
  §7 rows F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN,
  F-CONCAT-UNKNOWN, F-VIRTUAL-NODE, F-PACKEDMD-PRECISION (internal+output-port),
  F-PACKED-MEMBER (read+write-only packed member, nested packed, unpacked
  struct, packed bit, struct-array member, internal packedmd negative),
  F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS, F-LEGACY-SNAPSHOT-UNKNOWN
  (5 flags), F-PORT-A02-UNKNOWN, F-STATS-UNKNOWN, F-EXACT-EMPTY-VS-UNKNOWN,
  F-PROFILE-PARITY, F-BITS-ARGS, F-NAME-NONBIT, F-ARRAY-MISSING,
  F-DYNAMIC-REGEX, F-BIT-HINT-ELEMENT, F-CONFIDENCE-UNKNOWN,
  F-TRACE-DETAILED-UNKNOWN, F-EVIDENCE-UNKNOWN, F-CONSISTENCY-UNKNOWN,
  F-WHOLE-BUS-RESIDUALS, F-UNKNOWN-CLAIM-NEG (driver+bit+path), N-1..N-20.
  Unit tests shared query_provenance: metadata precedence table §3.3 every row
  (scalar (0,0) parent None, semantic bit, bus/element, width None direct edge,
  unmarked top-level [1:0]=(1,0) parent None known whole bus and
  [3:0]=(3,0) parent None known whole bus, semantic/ref_select (1,0) range
  exact, read semantic-marked array element (mem4[2]) exact, unmarked
  write-only array_element (1,0) and nested 2D/3D array-chain leaves
  (`top.m[0][0]`/`top.m[0][0][0]`) inheriting authoritative array root
  (parent is_array truthy or layout_source semantic, numeric width matching
  through structural wrappers; incl. write-only-only parent is_array without
  layout_source semantic and output unpacked array) exact element bus NOT
  placeholder, complete typed packed_member read/write-only (`top.s.f`/nested
  `top.s.i.f`/unpacked struct `top.s.f`) width/bit_range/pbs/pbe validation
  exact member bus/bit, packed bit `top.s.g` scalar (0,0) exact bit, parented
  slice/bit metadata (`top.w[1:0]` width=(1,0) parent=top.w br=[1:0]
  pbs=0 pbe=1) exact slice bus NOT placeholder, internal packedmd residual
  placeholder `top.arr[1]` (unmarked bit-metadata-less (1,0) parent
  non-array/non-semantic) -> unknown_layout, failed typed array/member/chain
  contexts (non-authoritative/unknown/ambiguous root; broken/non-structural
  chain; width None/mismatch; missing/unknown/legacy parent; incomplete/
  inconsistent member metadata; out-of-bounds span) -> unknown_layout,
  layout_source=="unknown" with leftover width -> unknown_layout, legacy flags),
  resolution/kind naming rule §3.2 (existing-node UNKNOWN identity preserved,
  missing token, --bits kind mapping, claim unknown_kind == query_unknown.kind),
  exact-row coarse_fallback rule §3.4, reason determinism/merge rank all enum
  kinds, conservative deps excluded from exact lists/stats, UNKNOWN absorption
  mixed exact+transitive, outcome API reset/ordering (profile fanout after
  fanin), consistency reciprocity per-node UNKNOWN exclusion, covergroup
  sampling outcome/query_unknown. F-TYPED-EXACT-CONTROLS and F-ARRAY-MISSING
  each assert read and write-only 2-bit unpacked element shapes.

Adapt existing tests only for rows deliberately superseded (enumerate every
changed expected value in implementation record; no skip/xfail):
  NEW LIST FROM P2-6:
    test_p197_16_provenance.py (_confidence expectations)
    test_p197_18_literal_driver.py (detailed literal/concat)
    test_p197_20_out_of_graph.py (out-of-graph bit detailed parity)
    test_p197_22_array_range.py (missing unpacked element unknown/status)
    test_p197_2_verify_parity.py (bit-fallback path parity)
    test_json_contract.py (optional query_unknown field; resolution enum;
      impact requested_range/nullable resolved_signal; paths found null)
    sim/tests/unit/test_capabilities_bit_precision.py (BIT_PRECISION wording/
      bitwise; actual path is unit/, not cli/)
    test_p197_25_capabilities_marker.py (unpacked array/element wording)
    test_p194_5a_compact.py (compact query_unknown preservation)
    test_trace_batch.py / test_trace_filters.py / test_trace_snapshot.py
      (golden equality/no-delta assertions; dynamic marker row unchanged)
    test_p215_3_2e_element_select_layout.py (stale snapshot tests + element/bit
      expectations; live coarse row)
    test_p208_2c_control_provenance.py (dynamic unknown rows/markers)
  PRIOR LIST:
    test_p213_4_endpoint_fallback.py (explicit unknown/no recompile)
    test_p215_4a_query_provenance.py (known residual concat/wire_ext/override/
      struct rows; fixed exact controls)
    test_p215_4b_residuals.py (depth1, p.b[0] virtual, packedmd internal
      placeholder (1,0) unknown_layout/claims, unknown struct members,
      bridge/override residual wording)
    test_trace_precision_markers.py / test_trace_driver_stats.py /
      test_signal_resolution.py / test_agent_reliability.py /
      test_trace_profile.py / test_bit_endpoint_args.py
    sim/tests/regression/test_covergroup_query_api.py (SamplingInfo
      query_unknown/exact-only drivers) / sim/tests/cli/test_verify.py
      (consistency per-node UNKNOWN reciprocity)
    test_expr_bit_mapping.py / test_conditional_bit_mapping.py (legacy
      And/Add/branch fallback -> UNKNOWN; IR-supported rows exact)
    test_p197_9_bit_heuristics.py (metadata-less id not bit; prefix fallback)
    test_p197_24_array_precision.py (array element bus control)
    test_p197_4_shift_semantic.py / test_p197_13/17/19 (accepted IR controls)
    test_p198_5/9/11 (accepted IR/unknown IR controls)
    test_p215_3_2g_legacy_deletion.py / test_p215_3_2f_cutover_deletion.py /
      test_p215_3_3b_explicit_unknown.py / test_p215_3_3c/3_3d query/claim rows
    test_p200_01_claim_authority.py (A01/A02 retained)
    test_p202_3_suggestions.py (resolution statuses)
  Golden/contract expectation explicit:
    golden trace_batch/fanin_2signals.json dynamic row remains byte-identical
    (no query_unknown); trace_filters/snapshot goldens no delta; check_docs
    new-doc INDEX bookkeeping by scheduler (not design worker); no full gate.

Run:
  new P215.4c suite; listed adaptations; P215.4a/b; P215.3.2b/c/d/e/f/g;
  P215.3.3a/b/c/d; P200 claim authority; IR/bit mapping/regressions;
  trace CLI/profile/stats/evidence/paths/dataflow/impact/session/JSON contract;
  static: semantic scanner (register dynamic regex allowance), mypy/ruff touched,
  svq-plan check, svq-ledger check, check_graph_fingerprint --check (unchanged).
  Full canonical/GPGPU deferred P215.6.
```

---

## 10. Closure criteria

```text
C1 All §4.1-§4.5 fallback paths deleted/replaced: no query compile_graph,
   endpoint_fallback, virtual node, legacy expression/string/source-op mapping,
   missing-bit parent/dynamic redirect, coarse-as-exact, suffix/name semantic
   identity (incl. profile _bit_meta), base profile/stats/--bits fallback.
C2 One shared QueryOutcome/QueryUnknown/TargetOutcome authority + metadata
   precedence + deterministic reason/merge consumed by every §3.6 projection.
C3 UNKNOWN contract: exact-only drivers/loads; conservative deps only in
   query_unknown.dependencies; precision unknown; bit_fallback true only
   bit_unknown; coarse_fallback false on UNKNOWN (exact-row coarse_fallback per
   §3.4); deterministic stats/conflict values; query_unknown conditional
   appropriate; resolution/kind naming rule §3.2 and claim unknown_kind enum
   aligned; UNKNOWN absorbs recursion; claims driver/bit/path unknown before
   membership/edge/reachability, never verified/contradicted; exact-empty vs
   unknown distinct.
C4 Exact typed controls (P215.3.2g/4a/4b/3.2d/3.2e/3.3) unchanged; scalar
   parent-None, fills, literals, repeat, conditional, port-proved controls pass;
   unmarked declaration-width [1:0]=(1,0) parent None and [3:0]=(3,0) parent
   None exact whole buses (top.q/top.sel/top.fsm_state/top.w controls); read
   semantic-marked and unmarked write-only 2-bit unpacked array elements under
   authoritative semantic array root plus nested 2D/3D chains exact element
   buses; complete typed packed_member read/write-only packed and unpacked
   struct members exact member buses/bits; parented slice/bit exact bus
   (F-TYPED-EXACT-CONTROLS/F-PACKED-MEMBER/F-ARRAY-MISSING shapes).
C5 Per-flag legacy snapshot predicates/reasons apply to trace/profile/stats/
   evidence/consistency/claims; fresh/unrelated controls exact; A02 retained;
   existing-node UNKNOWN keeps identity resolution + precision/query_unknown.
C6 Missing packed bit vs packed element vs unpacked array element vs unresolved
   layout statuses/reasons distinct; width-None/layout_source=="unknown"/
   extra.placeholder/closed placeholder shapes (failed typed array_element/
   nested array-chain/packed_member context or residual bit-metadata-less
   (1,0) parent non-None internal packedmd placeholder) -> unknown_layout;
   unmarked top-level declaration widths exact buses; complete typed
   packed_member (read/write-only packed+unpacked struct) and parented slice
   exact, never placeholder; packedmd internal residual placeholder +
   output-port fixtures pass; read semantic-marked element mem4[2]/mem[1],
   unmarked write-only parent-inherited element mem4[0]/top.m[0], nested
   2D/3D array-chain leaves exact (no false unknown); profile no fake bit
   metadata.
C7 --bits/paths/dataflow/impact/profile/evidence/consistency/GraphSession
   explicit-unknown shapes implemented per §3.6/§3.7; --bits kind names aligned
   with TargetOutcome tokens; consistency reciprocity per-node UNKNOWN rule;
   covergroup SamplingInfo query_unknown; JSON contract optional field/registry
   deltas; goldens no delta.
C8 §5 reconciliation honored: P215.4d residuals explicitly unowned/pending not
   closed; P215.4 parent not closed; 3.3 residuals dispositions listed.
C9 No cache/graph/snapshot version bump/golden refresh; snapshot 1.0; P215.5
   owns v2/re-save/golden; no P215.5 scope early.
C10 Non-vacuous new/adapted tests pre-fix failures recorded; targeted/affected +
    static gates pass; no full canonical/GPGPU (P215.6).
C11 Independent design re-review (r5 delta review of §3.3 + §7 F-PACKED-
    MEMBER/F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING + P1/P2 dispositions
    suffices), WIP review, frozen-tree closure review no open P0/P1.
C12 No PLAN/CURRENT_TODO/CLAIMS/INDEX edit by design worker; scheduler records
    P215.4d split/bookkeeping.
```

---

## 11. Cache, snapshot, version and build-identity impact

```text
Graph/cache: query-layer only; no graph node/edge/extractor/builder/compiler
  output change. No CACHE_VERSION or GRAPH_SEMANTICS_VERSION bump assumed or
  required. If a graph metadata/producer fact is needed, stop -> P215.4d/P215.5.
Snapshot: SNAPSHOT_VERSION stays 1.0; authority p215.3.2g-v1 unchanged; no
  snapshot v2/re-save/normalization (P215.5). Legacy flags are authoritative
  untrusted predicates per §3.5; extended to trace/profile/stats/evidence/
  consistency/claims; pre-4b IR/same-location residuals P215.5/P215.4d.
Fingerprint/golden: graph fingerprint/stage 21 unchanged; no golden refresh.
  Golden-covered dynamic/function/runtime rows byte-identical; add no-delta
  assertion. P215.5 owns one-time golden refresh/contract sync.
Query JSON/capabilities: clean rename resolution bit_base_fallback ->
  bit_unknown (all enum/registry/consumers/tests); staged bit_fallback key kept
  true only bit_unknown; conditional query_unknown only for new UNKNOWN kinds
  (not marker-only dynamic/function/runtime rows); add optional query_unknown to
  JSON_CONTRACT and update test_json_contract optional-field set equality;
  --bits normalize_endpoint kind aligned to TargetOutcome tokens
  (bit_unknown/packed_element_missing/array_element_missing/unresolved_layout;
  range_unknown/array_element_unknown removed); impact_signal registry delta
  (query_unknown, requested_range, nullable resolved_signal, resolution enum);
  paths_modes.one.found boolean|null; dataflow_result query_unknown; claim
  machine.unknown_kind enum/token rule §3.4/§3.6; covergroup _sampling_dict
  conditional query_unknown; update BIT_PRECISION precise/coarse/marker wording
  (exact-row coarse_fallback rule §3.4) and capability tests
  (bitwise/concatenation/fallback wording) during implementation; P215.5 contract
  sync verifies. No cache/snapshot version follows.
Build identity: no key change; no new env/runtime switch.
```

---

## 12. Residual ownership and proposed split plan

```text
P215.4c: query fallback deletion + explicit-unknown shared authority + metadata
  precedence + legacy predicates/projections + profile/--bits/claims unknown;
  no graph producer/target-fact/snapshot v2/golden refresh.

PROPOSED P215.4d (new leaf under P215.4; scheduler replan required; coordinates
P215.5 cache/golden/snapshot):
  typed concat endpoints/segments/literals exact claims; outer bridge semantic
  metadata; positive/nested/known bit-child packed-member layout/stats/claims;
  target-level whole-target override/whole-bus chain driver facts; typed
  port/connection claim provenance (A02 exact closure); concat-remainder
  bit->range lift; task-formal/no-resolved producer ownership; expression/per-
  ref DriverRef metadata completeness residual (3.3b); 3.3c multi-target concat
  LHS layout; 3.3d port endpoint stats residuals.
P215.5: snapshot v2 payload/version/normalization, pre-5.13 IR snapshot
  invalidation/re-save, one-time golden refresh, contract sync, legacy marker
  migration; P215.4c retains guards/no v2.
P215.6: full canonical, GPGPU pinned smoke, end-to-end acceptance, final
  review; 3.2f R6/cleanup leftovers unless scheduler folds in.
Unmodeled/no-resolved: explicit unknown retained; P215.4d/P215.5 ownership or
  accepted documented limitation; never claimed exact.
```

---

## 13. Blockers, open questions, readiness

```text
Decisions adopted from design review:
  D1 Status/JSON: clean rename bit_base_fallback -> bit_unknown; keep staged
     bit_fallback key (true only bit_unknown); conditional query_unknown only
     for new UNKNOWN kinds; preserve dynamic/function/runtime markers and
     goldens; update JSON_CONTRACT optional field/test; no golden refresh.
  D2 IR op coverage: keep accepted IR ops exact; convert legacy op/string map
     to explicit unknown; no bit_mapping handler expansion.
  D3 --bits + profile included in P215.4c with §3.6/§3.7 shapes; profile
     _bit_meta semantic metadata only; trace_lookup identity-only retained.
  D4 P215.4c/P215.4d split accepted; scheduler to add P215.4d; P215.4 parent
     stays open; P215.4d coordinates P215.5.
  D5 Legacy snapshot guards retained with explicit per-flag predicate/reason
     table §3.5 extended to trace/profile/stats/evidence/consistency/claims.
  D6 Fresh missing-driver/ref audit: typed fill/proven layout exact; truly
     missing claim-relevant provenance unknown; verify_* consult UNKNOWN first.
  D7 Query-input identity taxonomy: bit_unknown vs packed_element_missing vs
     array_element_missing vs unresolved_layout vs not_found/ambiguous; no
     bit fallback for unpacked arrays; all resolve_signal callers disposed.
  D8 One shared QueryOutcome/QueryUnknown/TargetOutcome authority; exact-only
     drivers/loads; conservative deps in query_unknown.dependencies; UNKNOWN
     absorption; deterministic reason rank/merge; numeric stats/conflict
     semantics fixed in §3.4.
  D9 (r3 P1; refined by r4 D15 and r5 D16) (1,0) placeholder-vs-declaration
     rule: UNKNOWN unknown_layout ONLY in CLOSED placeholder shapes — width
     None / extra.placeholder / layout_source=="unknown" / legacy flag, OR
     failed typed array_element/nested array-chain (no authoritative
     is_array/semantic root, broken/non-structural chain, width None/mismatch,
     unknown/legacy root/intermediate), OR failed packed_member typed layout
     (missing/unknown/legacy parent, incomplete/mismatched width/span/
     out-of-bounds), OR residual unmarked bit-metadata-less (1,0) parent
     non-None internal packedmd placeholder shape (`top.arr[1]`, parent
     non-array/non-semantic). Blanket `parent is not None` NEVER enters
     placeholder predicate. NOT placeholder/unknown: unmarked top-level
     declaration widths [1:0]=(1,0) parent None and [3:0]=(3,0) parent None
     exact whole buses; unmarked write-only 1D array_element and nested 2D/3D
     array-chain elements inheriting authoritative array root/declared packed
     width exact element buses; complete typed packed_member (read/write-only
     packed or unpacked struct) exact member bus/bit; parented slice/bit with
     bit_range/pbs/pbe metadata (`top.w[1:0]`) exact slice bus. No
     declaration-provenance graph change in P215.4c (full marker cleanup
     P215.6).
  D10 (r3 P2-1/P2-5) Resolution/kind naming single rule §3.2: existing-node
      UNKNOWN preserves identity resolution + precision unknown + query_unknown;
      missing/unresolved target uses enum token; --bits/impact guard kind uses
      shared tokens (unresolved_layout for existing unknown node); removed
      range_unknown/array_element_unknown.
  D11 (r3 P2-3) Claim machine.unknown_kind closed set = 21 QueryUnknown kinds +
      claim-only {unresolved_endpoint, unverifiable}; when query_unknown exists
      unknown_kind == query_unknown.kind (in NEW_QUERY_UNKNOWN_KINDS); legacy
      tokens only without query_unknown.
  D12 (r3 P2-5) covergroup SamplingInfo gains optional query_unknown list;
      drivers remain exact-only union; emitted only when nonempty.
  D13 (r3 P2-2) Exact-row coarse_fallback precise rule §3.4 (true only exact
      bit/range query whose exact list contains bus/constant-precision graph
      node; false otherwise and all UNKNOWN).
  D14 (r3 P2-4) Consistency reciprocity excludes per-node UNKNOWN from
      violation derivation, counts excluded.unknown/unknown_nodes, status
      violated > unknown > passed.
  D15 (r4 P1; expanded by r5 §3.3/§17) Array_element/nested-chain parent-layout
      inheritance: 1D array_element child lacking per-node semantic marker, and
      nested multi-dimensional unmarked element leaves (`top.m[0][0]`,
      `top.m[0][0][0]`), walk the parent chain through structural array
      wrappers to an authoritative array root (root is_array truthy OR
      layout_source=="semantic"; not unknown/legacy; numeric non-None declared
      packed width). Intermediate chain nodes must be structural (existing, not
      unknown/legacy, no bit-select metadata, array_element/ref_select=="element"
      or unmarked width-None wrapper; numeric width if present matches root)
      and target numeric width matches root declared width -> known element bus
      (width (1,0) or >1; exact whole-target precision bus) or known scalar
      element (width (0,0)); never bit. unknown_layout when no authoritative
      root, unknown/legacy root/intermediate, broken/non-structural chain,
      missing/non-numeric/mismatched width, or child width None. Unmarked
      write-only element is NOT placeholder. Read+write-only 1D and nested
      2D/3D fixture shapes pinned in F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING;
      §2 probe row shape-dependent.
  D16 (r5 P1) Packed-member resolution: node with extra.packed_member truthy
      and parent exists, parent layout_source!="unknown", not legacy, width
      numeric non-None, bit_range non-None, parent_bit_start/end ints non-None,
      width length == abs(pbs-pbe)+1, span within parent offsets when parent
      width numeric; parent width None accepted when typed member metadata is
      complete/consistent (unpacked struct) -> known member bus (width (1,0)
      or >1) or known bit (scalar (0,0) member with consistent bit_range/pbs/
      pbe); otherwise unknown_layout. Read and write-only controlled
      identically (no read-only marker assumption). Packed bit member select/
      offset from semantic metadata only; no invented bit select for bus
      members. Internal packedmd `top.arr[1]` has extra={} so never enters
      packed_member path; remains residual placeholder negative control.
      Unpacked struct `top.s.f` complete typed member under parent width None
      is known sibling-layout bus; shared layout authority removes legacy
      parent width-None claim guard (claim verified consistent with trace exact
      bus). Controls in F-PACKED-MEMBER/F-TYPED-EXACT-CONTROLS/F-PROFILE-
      PARITY/F-NAME-NONBIT/N-5/N-17.

Remaining open questions / scheduler confirmations:
  Q1 Scheduler must actually add P215.4d with precondition/dependency and keep
     P215.4 parent open (blocker for P215.4 closure, not for P215.4c design).
  Q2 `query_unknown` conditional emission + JSON_CONTRACT optional-field update
     is the accepted plan; if implementation/test owner finds another contract
     consumer requiring always-present null, escalate before coding.
  Q3 paths/dataflow/impact unknown shapes (§3.7: found:null/is_reachable:null
     success exit 0) change public schemas; accepted recommendation requires
     owner confirmation on `found:null` JSON type docs (P215.5 contract sync).
  Q4 P215.4d split internal shape (producer metadata vs whole-target facts vs
     port connection) may later warrant sub-slices; scheduler/design review.
  Q5 Capabilities BIT_PRECISION wording update list must be included in
     implementation docs/contract sync; no CLAIMS/PLAN edit now.
  Q6 Dynamic regex `_DYNAMIC_INDEX_RE` allowance registration (iron rule 15)
     and bit-hint hint-only wording confirmation in scanner/docs.
  Q7 No full canonical in P215.4c; targeted/static stage gate only (P215.6).

Blockers/cautions:
  B1 Do not close P215.4 parent/P215.6 while P215.4d residuals unowned.
  B2 Do not collapse UNKNOWN to empty/verified/contradicted; no conservative
     ids in exact drivers/stats; no virtual nodes.
  B3 Do not remove legacy snapshot/A02 guards; no snapshot v2/cache bump.
  B4 No query fallback resurrection under new names/flags.

Readiness: revised r5 design card is ready for independent read-only FINAL
DELTA design re-review of §3.3 + §7 F-PACKED-MEMBER/F-TYPED-EXACT-CONTROLS/
F-ARRAY-MISSING + P1/P2 dispositions (§17); r2 P1-1..P1-5 (except superseded
P1-5 wording) and P2-1..P2-6 remain closed (§14); r3 closes r2 P1-1 and
addresses P2-1..P2-7 (§15, historical); r4 closes r3 P1-1 and P2-1/P2-2
(§16, historical; array_element parent-layout rule expanded by r5 §3.3/§17);
r5 closes r4 P1-1 and P2-1/P2-2 (§17). Implementation remains blocked until
final delta design re-review closes P0/P1 and scheduler records P215.4d/split
decisions.
```

---

## 14. r2 revision disposition summary (P1/P2; historical, r2 P1-5 (1,0) wording superseded by §3.3 r3/r4/r5 and §15/§16/§17)

```text
P1-1 closed by design:
  §3.2 concrete QueryOutcome/QueryUnknown/TargetOutcome + outcome APIs/reset/
  ordering; §3.6 projection table for trace/compact/GraphSession/session/profile/
  driver_stats/consistency/evidence/--bits/claims; §3.7 command shapes; §3.4
  rule that verify_driver/verify_bit/verify_path consult UNKNOWN before
  membership/edge/reachability and return unknown only; §7 F-UNKNOWN-CLAIM-NEG
  now driver+bit+path fixtures, F-MISSING-BIT/EXACT-EMPTY/session/profile
  assertions; §6 proof P3/P4/P5.
P1-2 closed by design:
  §3.2 exact-vs-conservative representation (drivers/loads exact graph facts only;
  conservative coarse deps only in QueryUnknown.dependencies; sorted); UNKNOWN
  absorption across recursion incl. mixed exact-local + unknown-transitive row
  (decision table row 5); §3.4 deterministic driver_count/multi_driver/
  conditional_drivers/driver_conflict/analysis/driver_stats semantics; matrix
  F-LEGACY/F-CONCAT/F-PACKEDMD/F-STATS reconciled; N-8 asserts conservative deps
  never in lists/stats.
P1-3 closed by design:
  §4.2 inventory row trace_profile.py:75-114 _bit_meta, :435 caller, :466-467
  counts; §3.6 profile row shape (semantic bit metadata only; width-None/packed
  element -> bit null/element kind; unknown success row resolution/precision/
  query_unknown/no invented select/offset; ok stays true unless identity error);
  §7 F-PACKEDMD-PRECISION profile assertions (internal+output-port) + F-PROFILE-
  PARITY + N-17.
P1-4 closed by design:
  §3.5 per-flag predicate table (port/element/expression/procedural/
  typed_applicability) with exact closed tokens legacy_snapshot_* and precedence;
  §3.3 enum/rank; §3.6 projection fields for trace/profile/stats/evidence/
  consistency/claims; §7 per-flag F-LEGACY-SNAPSHOT-UNKNOWN; N-7.
P1-5 closed by design:
  §3.3 metadata precedence table for existing nodes missing layout/width None/
  scalar/(1,0)/array/element/legacy; direct edge cannot override unknown layout;
  scalar parent-None exact control; (0,0) canonical scalar; unmarked (1,0) ->
  unknown_layout; query-input status taxonomy distinguishes missing bit/packed
  element/unpacked array/unresolved layout; output-port packedmd fixture in
  F-PACKEDMD-PRECISION/F-PROFILE-PARITY; N-5.
P2-1 closed by design:
  §11 + D1: clean rename resolution bit_base_fallback -> bit_unknown; staged
  bit_fallback key true only bit_unknown; query_unknown conditional only new
  UNKNOWN kinds; preserve dynamic/function/runtime markers and goldens; JSON
  CONTRACT optional query_unknown + test_json_contract optional-field update;
  capability wording/test adaptation list; no golden refresh/delta.
P2-2 closed by design:
  §3.7 explicit normalize_endpoint/paths/dataflow/impact unknown shapes
  (resolved null, precision unknown, coarse false, query_unknown; paths
  found:null; dataflow is_reachable:null/search_status unknown; impact unknown
  row exit 0); §9 F-BITS-ARGS command-level assertions; help/registry text.
P2-3 closed by design:
  §3.3 status/reason taxonomy (bit_unknown/packed_element_missing/
  array_element_missing/unresolved_layout/not_found/ambiguous); §3.5 evidence
  row shape; §4.2/§8 all resolve_signal callers disposed (trace/profile/evidence/
  verify/locate graph/covergroups/constraints/frontier/session); F-ARRAY-MISSING;
  GraphSession drivers/loads parity fields.
P2-4 closed by design:
  §4.5 inventory rows for _DYNAMIC_INDEX_RE/node_is_dynamic/_neighbor_dynamic
  (registered fallback, semantic extra primary, dynamic unknown marker), bit
  hints semantic-bit gating, consistency _is_bit_like/_bit_identity/coverage
  note, _confidence outcome-based rule/chain fields, trace_detailed/SignalChain/
  DriverChain/LoadChain query_unknown; fixtures F-DYNAMIC-REGEX/F-BIT-HINT-
  ELEMENT/F-CONFIDENCE-UNKNOWN/F-TRACE-DETAILED-UNKNOWN/F-CONSISTENCY-UNKNOWN.
P2-5 closed by design:
  §3.4 decision table has Basis column and fixture mapping; closed reason enum
  table with deterministic text and precedence/merge rank; legacy_expression vs
  unsupported expression deterministic distinction; §5 adds 3.3a/b/c/d residual
  dispositions with owners; no placeholder tokens.
P2-6 closed by design:
  §9 expanded adaptation list includes all named tests/goldens/contracts/
  capabilities/compact/snapshot/dynamic plus prior list; golden no-delta
  expectation explicit; pre-fix failures required.
```

---

## 15. r3 revision disposition summary (r2 P1-1 + P2-1..P2-7; historical; r3 array_element placeholder wording superseded by §3.3 r4/r5 / §16/§17)

```text
[r4 note: r3 P1-1 wording below treated unmarked array_element (1,0) as
placeholder -> unknown_layout; §3.3 r4 step 3b/3d supersedes that for
write-only elements inheriting authoritative parent semantic array layout/
declared packed width (known element bus). Kept as historical record.]
P1-1 (r2) fixed by design:
  §3.3 step 3 rewritten: (1,0) UNKNOWN unknown_layout ONLY in closed placeholder
  context (parent is not None OR extra.array_element OR extra.ref_select present
  OR layout_source=="unknown" OR legacy snapshot flag predicate); unmarked
  top-level declaration widths [1:0]=(1,0) parent None and [3:0]=(3,0)
  parent None are known whole buses (exact whole-target); parent/bit_range/
  array_element metadata only classify element/slice/range/member subtype, not
  whole-bus exactness; layout_source=="unknown" explicit authoritative unknown
  handled before semantic marker (never widened even with leftover width);
  semantic/ref_select marker (e.g. top.a[1:0] width=(1,0) ref_select range)
  remains known bus. Internal packedmd arr[1] (width=(1,0), parent=top.arr,
  extra={}) is placeholder context -> unknown_layout (corrected from r2's
  inconsistent internal exact-bus claim); positive element control moved to
  semantic array element mem4[0] (layout_source semantic, array_element true).
  Added §2 r3 probe row, §3.4 rows 7/10/14/16 provenance wording, exact
  declaration-width controls in F-TYPED-EXACT-CONTROLS (logic [1:0] q; output
  logic [1:0] sel; logic [1:0] fsm_state always_ff; logic [3:0] w), §9 unit
  metadata precedence rows, N-5, C4/C6, P-1/I5/F3, §5 3.3b wording.
P2-1 fixed by design:
  §3.2 resolution/kind naming single rule: existing-node UNKNOWN preserves
  identity resolution exact/relative/segment_gap_accepted + precision unknown +
  query_unknown; missing/unresolved target uses enum token; --bits/impact guard
  kind uses shared tokens (unresolved_layout for existing unknown node with
  resolved null); F-PACKEDMD-PRECISION/F-LEGACY-SNAPSHOT-UNKNOWN/F-PROFILE-
  PARITY/F-BITS-ARGS aligned; D10.
P2-2 fixed by design:
  §3.4 exact-row coarse_fallback precise rule: true ONLY for exact bit/range
  query whose exact outcome drivers/loads contain a semantic_node_precision
  bus/constant graph node; false for whole-bus/empty/pure-bit and ALL UNKNOWN
  rows; never marks conservative dependency and never coexists with
  query_unknown; mirrored §3.6/§11/F-CONFIDENCE-UNKNOWN; D13.
P2-3 fixed by design:
  §3.4 numeric block + §3.6 verify row + F-UNKNOWN-CLAIM-NEG/F-PORT-A02-UNKNOWN
  align claim machine.unknown_kind closed set = 21 QueryUnknown kinds +
  claim-only {unresolved_endpoint, unverifiable}; when query_unknown emitted
  unknown_kind == query_unknown.kind (in 18 NEW_QUERY_UNKNOWN_KINDS); legacy
  tokens only without query_unknown; marker-only dynamic/function/runtime rows
  no query_unknown; A02 unknown_kind/query_unknown.kind both
  port_connection_unresolved; D11.
P2-4 fixed by design:
  §3.6 consistency row + §4.5 query/consistency.py:93-147 row + C7 + F-
  CONSISTENCY-UNKNOWN: reciprocity uses outcome APIs depth=1; any visited node
  with UNKNOWN fanin or fanout outcome excluded from violation derivation,
  counted in excluded.unknown, listed in unknown_nodes [{node,kind,reason}];
  violations only from both-exact nodes; status violated > unknown > passed;
  coverage_complete false; no reciprocity violation fabricated from UNKNOWN
  set; D14.
P2-5 fixed by design:
  §4.2 row + §3.6 covergroup row + §8 inventory + §9/F-TRACE-DETAILED-UNKNOWN:
  query/covergroup.py:180 trace_fanin consumer moved to trace_fanin_outcome;
  SamplingInfo.drivers exact-only union + optional query_unknown list
  {signal,kind,reason,dependencies} emitted only when nonempty;
  _sampling_dict includes conditional query_unknown; informational only never
  verified; D12. --bits kind names aligned with TargetOutcome tokens (§3.2/
  §3.7): bit_unknown (missing bit/range), packed_element_missing,
  array_element_missing, unresolved_layout; removed range_unknown/
  array_element_unknown/bit_base_fallback.
P2-6 fixed by design:
  §3.3 step 3a + 3c note names layout_source=="unknown" explicitly as
  authoritative UNKNOWN unknown_layout regardless of leftover non-None width,
  never widened/backfilled; has_authoritative_layout semantic|unknown noted.
P2-7 fixed by design:
  §3.2 QueryUnknown kind comment points to the reason table below (not §3.3);
  §9 test path corrected to sim/tests/unit/test_capabilities_bit_precision.py;
  §3.7 paths unknown values per mode (one: found/hop_count/path null; all:
  count 0/truncated false/all_paths []); §3.7 impact registry delta includes
  query_unknown, requested_range, nullable resolved_signal, resolution enum,
  bit_endpoint kind enum, paths_modes.one.found boolean|null, dataflow
  query_unknown; §8 _registry row updated.
Readiness: r3 resolves the single remaining design P1 and all r2 P2s; delta
design re-review of §3.3 + F-TYPED-EXACT-CONTROLS + P2 dispositions suffices;
implementation still blocked until that delta re-review closes P0/P1.
```

---

## 16. r4 revision disposition summary (r3 P1-1 + P2-1/P2-2 + same-axis sanity check; historical — array_element parent-layout rule expanded and packed-member/parented-slice rules added by r5 §3.3/§17)

```text
P1-1 (r3) fixed by design:
  §3.3 step 3b/3d rewritten for array_element children lacking a per-node
  semantic marker (fresh write-only 2-bit unpacked element, e.g. extra=
  {'array_element': True} only): resolve declared packed width from parent
  node's authoritative semantic array layout. Parent layout is authoritative
  iff parent exists, parent.extra.is_array truthy OR layout_source=="semantic",
  parent.layout_source!="unknown", not legacy snapshot flag UNKNOWN, parent
  width known numeric non-None (parent width (1,0) with is_array is a valid
  2-bit declared width, not placeholder sentinel). When parent authoritative
  and child width known non-None and equals parent declared packed width ->
  KNOWN element bus (width (1,0) or >1, exact whole-target, precision bus;
  width (0,0) known scalar element); unmarked is NOT placeholder; never bit;
  no per-node semantic marker required. unknown_layout ONLY when parent layout
  None/unknown/ambiguous/non-authoritative (e.g. internal packedmd parent
  top.arr extra={}), parent width missing/placeholder/unknown, child width
  None, or child/parent width mismatch. §3.3 step 4 positive-control closure;
  §3.4 rows 6/7/10/14 wording; §3.6 profile row; §3.7 --bits whole-endpoint
  wording; §3.8 I5/I7/F3; §4.4 node_precision; §5 3.3b/4b rows; §6 Step 5
  gate; §7 F-PACKEDMD-PRECISION/F-TYPED-EXACT-CONTROLS/F-PROFILE-PARITY/
  F-NAME-NONBIT/F-ARRAY-MISSING; N-5; §9 unit rows and read+write-only
  assertions; §10 C4/C6/C11; §13 D9 refined + D15; §15 marked historical.
  Added r4 §2 probe row with write-only/read shapes and fresh exact evidence
  (top.m[0] resolution exact precision bus drivers [top.d] dc=1 conflict none
  query_unknown None, claim top.m[0]<-top.d verified).
P2-1 fixed by design:
  §2 probe rows split declaration-width/placeholder shapes from unpacked array
  element shapes; array-element row records shape-dependent marking:
  read/referenced element mem4[2]/mem[1] has extra={layout_source:semantic,
  layout_ref, ref_select:element, array_element:true}; write-only mem4[0]
  has extra={array_element:true} only; write-only-only array parent top.m
  extra={is_array:true} width=(1,0) (no layout_source semantic) and output
  unpacked array top.mo extra={array_count:4, is_array:true}; scalar array
  top.s parent/elements (0,0). §15 wording marked historical/superseded.
P2-2 fixed by design:
  F-ARRAY-MISSING pins both fixture shapes: (A) read/referenced mem[1]
  semantic-marked width=(1,0) parent=top.mem; (B) write-only mem[0] unmarked
  extra={array_element:true} only parent=top.mem authoritative; plus
  write-only-only variant parent extra={is_array:true} no layout_source.
  Positive controls assert ALL existing elements exact bus (resolution exact,
  precision bus, drivers [top.d], dc=1, conflict none, no query_unknown,
  claims verified, profile bit.kind element) so read-shape control cannot
  pass while write-only shape fails; missing top.mem[9] remains
  array_element_missing.
Same-axis sanity check (read-only fresh probes at 6828942e, code unchanged):
  - internal packedmd top.arr[1] (width=(1,0), parent=top.arr, extra={};
    parent top.arr extra={} no is_array/layout_source) -> parent NOT
    authoritative -> unknown_layout preserved.
  - output-port packedmd top.arr[1] width=None parent=top.arr extra={} ->
    unknown_layout preserved.
  - unpacked 2-bit read/write-only elements top.m[1]/top.m[0] and
    write-only-only/write-only output array elements top.m[0]/top.mo[0] ->
    parent is_array+width (1,0) authoritative, child width matches -> known
    2-bit element bus exact (current code exact bus/verified); no contradiction.
  - unpacked 4-bit write-only element (logic [3:0] n [0:3]; n[0]=d) width
    (3,0) extra={array_element:true} parent n width=(3,0) is_array semantic ->
    known numeric element bus (already exact; inheritance consistent).
  - scalar unpacked array logic s [0:3] parent/elements width=(0,0) is_array
    -> known numeric scalar (not (1,0)); not unknown by this axis.
  - packed-multidim unpacked array logic [1:0][3:0] parr [0:3] parent width
    (7,0) is_array, write-only elements width=(7,0) array_element -> known
    numeric >1; not (1,0).
  - semantic/ref_select (1,0) range top.a[1:0] -> known bus (step 3c).
  - fresh top-level declarations top.q/top.sel/top.fsm_state/top.w ->
    known whole buses (unchanged).
  No other (1,0) placeholder classification contradicts fresh exact array
  element or top-level declaration shapes.
Readiness: r4 resolves r3 P1-1 and P2-1/P2-2; final delta design re-review of
§3.3 + F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING + P2 dispositions (§16)
suffices; implementation remains blocked until that delta re-review closes
P0/P1. No source/test/tool/PLAN/CURRENT_TODO/CLAIMS/INDEX edit; no commit.
```

---

## 17. r5 revision disposition summary (r4 P1-1 + P2-1/P2-2 + sanity-check evidence)

```text
P1-1 (r4) fixed by design — packed-member + closed placeholder predicate:
  §3.3 step 3b restructured: 3b.1 semantic-marked array_element; 3b.2 parent-
  chain array element inheritance (1D + nested multi-dim); 3b.3 complete typed
  packed_member resolution with parent layout/width/bit_range/pbs/pbe/span
  validation (scalar (0,0) member bit; read and write-only identical; parent
  width None accepted only when member typed metadata complete/consistent for
  unpacked struct; missing/unknown/legacy parent, width None/mismatch on
  packed parent, missing bit_range/pbs/pbe, length/span mismatch/out-of-bounds
  -> unknown_layout); 3b.4 otherwise unknown. §3.3 3d placeholder predicate is
  now CLOSED (no blanket `parent is not None`): layout_source=="unknown"/
  legacy; unresolved ref_select; extra.placeholder; failed typed array_element/
  nested array-chain; failed packed_member; residual unmarked bit-metadata-
  less (1,0) parent-non-None packedmd placeholder shape (`top.arr[1]` parent
  non-array/non-semantic); 3e direct edge cannot override unknown; step 4
  positive-control closure. Removed blanket parent-non-None placeholder
  predicate from §3.3 3d, N-5, §3.4 row 7 and all restatements; updated §3.2
  reason row, §3.4 rows 6/7/9/10/14 + P-1 preconditions, §3.6 profile row,
  §3.7 --bits kind/whole-endpoint wording, §3.8 I5/I7/F3, §4.4 node_precision,
  §5 3.3b row, §6 Step 5 gate, §9 unit metadata precedence rows, §10 C4/C6/C11,
  §13 D9/D15/D16/readiness.
P2-1 (r4) fixed by design — nested multi-dimensional write-only unpacked array
  elements:
  §3.3 step 3b.2 walks parent chain through structural array wrappers (existing
  nodes, not unknown/legacy, no bit-select metadata, array_element/ref_select
  ==element or unmarked width-None wrapper, numeric intermediate width matches
  root) to authoritative array root (is_array truthy OR layout_source==
  "semantic", not unknown/legacy, numeric non-None declared packed width);
  target numeric width must match root declared width -> known element bus
  (width (1,0) or >1) or scalar element (0,0); invalid/unknown/ambiguous/
  broken chain/width mismatch -> unknown_layout. Pinned shapes: 2D write-only
  `top.m[0]` width=None array_element -> `top.m[0][0]` width=(1,0) unmarked
  leaf; 2D read+write semantic-marked `top.m[0]` -> unmarked `top.m[0][0]` +
  semantic read `top.m[0][1]`; 3D write-only `top.m[0]` None -> `top.m[0][0]`
  None unmarked wrapper -> `top.m[0][0][0]` (1,0) unmarked leaf; nested scalar
  array bit child remains semantic bit metadata based. §2 probe row records
  fresh graph/CLI/claim facts.
P2-2 (r4) fixed by design — pinned controls:
  F-TYPED-EXACT-CONTROLS pins packed-member read+write-only controls, nested
  packed struct, unpacked struct, packed bit member, struct-array member,
  nested 2D/3D write-only+read array elements, parented write-only slice
  `top.w[1:0]`; asserts exact drivers/stats/claims, precision bus/bit,
  resolution exact, no query_unknown, coarse_fallback false (per §3.4 exact-
  row rule fixing legacy nested-array true), and closed placeholder negatives
  remain unknown_layout. F-ARRAY-MISSING pins 1D read+write-only + nested 2D/3D
  write-only+read array-element shapes + parented slice control + internal
  packedmd negative; F-PACKED-MEMBER new row pins packed member read/write-
  only shapes, nested packed `top.s.i.f`, unpacked struct `top.s.f`, packed
  bit `top.s.g`, struct-array `top.s[0].f`, and internal packedmd `top.arr[1]`
  negative. F-PACKEDMD-PRECISION/F-PROFILE-PARITY/F-BITS-ARGS/F-NAME-NONBIT/
  N-5/N-17 aligned.
Sanity-check evidence (fresh read-only probes at 501a335b, code unchanged):
  - packed struct read+write-only `top.s.f`: width=(1,0) parent=top.s br=
    '[2:1]' pbs=2 pbe=1 extra={packed_member:true}; CLI exact bus drivers
    [top.d] dc=1 conflict none query_unknown None; claim verified; packed bit
    `top.s.g` width=(0,0) br='[0]' pbs=pbe=0 exact bit verified.
  - nested packed `top.s.i.f` width=(1,0) parent=top.s.i br='[2:1]' pbs=2 pbe=1
    packed_member -> exact bus drivers [top.d].
  - unpacked struct `top.s` width=None extra={}; `top.s.f` width=(1,0)
    parent=top.s br='[1:0]' pbs=1 pbe=0 packed_member -> trace exact bus dc=1
    drivers [top.d]; current claim unknown due legacy parent width-None guard;
    r5 shared layout authority makes claim verified consistent with trace.
  - struct array `top.s[0]` width=(2,0) array_element; `top.s[0].f`
    width=(1,0) parent=None extra={} ordinary unmarked 2-bit whole bus.
  - nested 2D write-only `top.m` is_array, `top.m[0]` width=None
    array_element, `top.m[0][0]` width=(1,0) parent=top.m[0] extra={}; CLI
    exact bus drivers [top.d] dc=1 conflict none (current coarse_fallback true
    legacy bracket heuristic); claim verified. 2D read+write `top.m[0]`
    semantic element, `top.m[0][0]` unmarked, `top.m[0][1]` semantic
    ref_select element -> exact bus drivers [top.d], claim verified.
  - nested 3D write-only `top.m` is_array, `top.m[0]` width=None
    array_element, `top.m[0][0]` width=None unmarked wrapper, leaf
    `top.m[0][0][0]` width=(1,0) extra={}; CLI exact bus drivers [top.d]
    dc=1 conflict none claim verified (current coarse_fallback true).
  - nested scalar array `top.m[0][0]` width=(0,0) br='[0]' pbs=pbe=0; bit child
    `top.m[0][0][1]` semantic bit br='[1]' pbs=pbe=1.
  - parented slice `top.w` width=(7,0) parent None; `top.w[1:0]` width=(1,0)
    parent=top.w br='[1:0]' pbs=0 pbe=1 extra={}; CLI exact bus coarse_fallback
    false drivers [top.d] (current stats dc=0 quirk) claim verified; NOT
    placeholder despite parent non-None.
  - internal packedmd negative `top.arr[1]` width=(1,0) parent=top.arr
    br/pbs/pbe=None extra={}, parent extra={} no is_array/layout_source ->
    residual closed placeholder shape remains unknown_layout.
Readiness: r5 resolves r4 P1-1 and P2-1/P2-2; final delta design re-review of
§3.3 + §7 F-PACKED-MEMBER/F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING + P1/P2
dispositions (§17) suffices; implementation remains blocked until that delta
re-review closes P0/P1. No source/test/tool/PLAN/CURRENT_TODO/CLAIMS/INDEX
edit; no commit.
```

## 18. P215.4c final closure

```text
status:          CLOSED as a PLAN item
target HEAD:     623320be
base:            0cde27f9
required gate:   /tmp/gate_p215_4c_required3.log sha256 52d87edf…
                 398 passed / 2 deselected (baseline-identical pre-existing
                 test_trace_lookup::test_exact_root_and_bit_parent,
                 test_trace_manifest::test_manifest_bit_parent_and_missing)
                 static no-pytest gate all pass
fingerprint:      graph_sha 02d725af5728; query_sha updated
versions:        cache 5.22 / graph semantics 79 / snapshot 1.0 (unchanged)
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=4 at 623320be
                 docs/validation/reviews/2026-12-18_623320be_closure.md
                 sha256 275f4c00…
tree binding:    0cde27f9..623320be code/test/tool d26441cd…; full 738f0587…
WIP:             round1 NOT READY P1=3 at 275cef10 → fix 8c106862 → round2
                 READY WITH CAVEATS P0=0/P1=0/P2=2; gate fixes a014927d,
                 569d6e06
C-253:           verified
residuals:       P215.4d connected instance-array producer metadata;
                 P215.4d packed-member fanout/Session unknown projection;
                 P215.4d latent _legacy_element_pred refactor note;
                 P215.5 snapshot v2/contract sync/golden; P215.6 full canonical
                 (+GPGPU); P2 doc cleanup done
final addendum:  READY WITH CAVEATS P0=0/P1=0/P2=1 (CURRENT_TODO one-line stale current fixed);
                 docs/validation/reviews/2026-12-18_ed17f9a2_final_addendum.md
next:            PLAN current item P215.4d; P215.4 parent remains <进行中>
```
