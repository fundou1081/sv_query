# P215.4d — typed-first query semantic exactness residuals: graph-producer/target-fact gaps

Date: 2026-12-18. Base: `f3d3a327` (`docs(p215): record 4c final addendum`).
Status: **design-only, pending independent read-only design review**. No source,
test, tool, PLAN, CURRENT_TODO, CLAIMS or INDEX edit; no commit/push.
Profile: `arch_update` (multi-producer, multi-consumer semantic exactness
residuals with one shared target-fact/layout authority; every P215 remaining
item uses REPAIR_PLAYBOOK).

Parent/leaf context: P215.4 is the parent item (`进行中`); P215.4a/P215.4b/
P215.4c are closed; P215.4c closed fallback deletion and explicit UNKNOWN at
`623320be` (required gate 398 passed / 2 baseline-identical deselected + static
no-pytest gate; cache 5.22 / graph semantics 79 / snapshot 1.0; graph
fingerprint `02d725af5728`; closure review
`docs/validation/reviews/2026-12-18_623320be_closure.md` READY WITH CAVEATS
P0=0/P1=0/P2=4; C-253 verified). P215.5/P215.6 are not started. Per user
incremental-series guidance, the required targeted tests/static gates are the
stage gate and full canonical is deferred to P215.6.

## 0. Scope decision and split summary

P215.4c §12/§13 split assigns every remaining graph-producer/target-fact
residual to P215.4d; §5/§4.7 of the 4c card plus the 4c closure review P2s add
the connected instance-array, packed-member fanout/Session projection and
latent legacy-predicate items. This card inventories **all** of them and makes
the following scope decisions:

| Family | In P215.4d? | Decision / owner |
|---|---|---|
| R1 typed concat endpoints/segments/literals + exact claims | **YES** | Shared typed concat plan producer + query/claims exactness; also supplies concat-to-struct member source/literal facts. |
| R2 outer bridge semantic width/parent/bit metadata + typed bridge endpoints | **YES** | Producer metadata + typed CONNECTION endpoints (shared with R5). |
| R3 positive/nested/known packed-member layout, member stats/claims | **YES** | Fix metadata-overwrite collision, nested/member stats/claims/depth parity, literal member projection, unknown-mapping stats; fanout/Session parity (R10) folded here as query outcome work. |
| R4 target-level whole-target override / whole-bus chain driver facts | **YES** | One shared target driver-fact resolver (query/stat/conflict/claims); no graph-shape change. |
| R5 typed port/instance CONNECTION provenance (A02 exact claim closure) | **YES (largest phase)** | Connection-core producer + A02 guard narrowing; candidate to split to a new leaf P215.4e if scheduler/reviewer judges Phase E too large. PLAN current-item purpose explicitly names port-connection exactness, so default is 4d with Phase E gate; not silently dropped. |
| R6 concat-remainder empty-fanin bit→range lift | **YES** | Typed concat plan makes representable remainder exact first; shared range-lift projection covers remaining exact covering range carriers; unresolved/ambiguous stay UNKNOWN. |
| R7 task-formal / no-resolved-driver producer ownership | **YES for contract/query ownership; task-formal producer modeling DEFERRED** | Finish producer contracts for synthesized typed edges + net-init supported shapes and map contractless edges to explicit unknown; task-formal/output formal-node modeling stays an explicit documented limitation (no fabricated nodes; `task_formal_unmodeled` reserved/unproduced). Scheduler must either open a dedicated task-producer leaf or keep it as a documented limitation; 4d does not claim task-formal producer closed. |
| R8 expression/per-ref DriverRef metadata completeness (3.3b) | **YES** | Complete per-ref metadata through shared scope/layout resolver + guard incomplete refs as explicit unknown; no call-site guessing. |
| R9 connected instance-array producer metadata (closure P2-1) | **YES** | Bridge/array element producer metadata; restore connected-array exact query with `array_element` contract; missing element stays `array_element_missing`. |
| R10 packed-member fanout/Session UNKNOWN projection (closure P2-3) | **YES** | Fanout outcome propagates target unknown; CLI special-case removed; GraphSession/compact parity. |
| R11 latent `_legacy_element_pred` refactor note (closure P2-4) | **YES** | Restore original per-candidate semantic-skip semantics + unit test. |
| Snapshot v2 / old snapshot re-save / one-time golden refresh / contract sync | **NO** | P215.5. 4c guards remain; no snapshot v2; any request/JSON contract field added by 4d implementation is updated in the same batch and P215.5 verifies docs/sync. |
| Full canonical / GPGPU pinned smoke / 3.2f R6 cleanup leftovers | **NO** | P215.6/cleanup (not claimed closed by 4d). |

Implementation is blocked until an independent read-only design review closes
P0/P1 (see §12 open questions + §13 readiness). A blocker for any claim that
"all task-formal residuals are closed" is the deferred task-producer scope in
R7; this does not block the other families.

## 1. Task card

```text
id / profile:        P215.4d / arch_update
iteration:           design r1 (pre-implementation)
input / requirement: Close P215.4c's remaining graph-producer/target-fact
                     exactness residuals so typed-first query returns exact
                     graph facts or explicit UNKNOWN only, for concat endpoints/
                     segments/literals, bridge bit metadata/endpoints,
                     packed-member positive/nested layout + member stats/claims,
                     whole-target override/whole-bus chain facts, typed
                     port/instance CONNECTION provenance (A02 exact claim
                     closure), concat-remainder bit->range lift, synthesized/
                     net-init driver-contract ownership, expression/per-ref
                     DriverRef metadata, connected instance-array metadata,
                     packed-member fanout/Session UNKNOWN parity, and the
                     latent legacy-element predicate. Every residual is owned,
                     no name/width/(1,0) guess, no silent fallback.
observed / current:  fresh probes at f3d3a327 (read-only, see §2):
                     - concat h={c,4'hA}: no h bit nodes; h[8]/h[11]/h[12]/h[15]
                       all bit_unknown bit_node_missing; claims unknown.
                     - LHS concat remainder: y[1]/y[2] bit_unknown while covering
                       segment carrier top.y[2:1] exists; verify unknown.
                     - concat-to-struct p={x,8'h00}: p.b exact empty (literal
                       8'h00 missing), p.b[0] bit_unknown; explicit p.a[0]=y
                       wipes p.a to layout_source unknown -> unknown_layout.
                     - outer slice bridge top.y[4]/[7] width=None -> unknown_layout;
                       local u_sub bridge exact; pure bus bridge bit unknown.
                     - nested whole packed member top.s.i: depth1 [] vs default
                       [top.d], stats 0, claim top.d contradicted.
                     - unknown packed parent mapping: raw driver_stats count 1/2
                       no unknown; fanout loads exact no query_unknown; GraphSession
                       precision bus no query_unknown.
                     - whole override w=a;w[3]=a[4]: default [top.a, top.a[3]],
                       hides a[4], conflict possible; w<-a[4] transitive contradicted;
                       wire_ext whole b [4'b1010, top.a] conflict possible;
                       slice override whole u hides override.
                     - struct.sv A02 claim top.u.y[3]<-top.u.a[3] unknown
                       port_connection_unresolved even though internal typed direct
                       assign exists; internal edge carries missing_driver contract;
                       constant/empty port ties unmodeled.
                     - synthesized typed bit edges carry resolved_driver
                       unsupported=missing_driver; net-init const wire w=8'hAA has no
                       edge and top.w is exact known empty; net-init expression edge
                       is contractless missing_driver.
                     - hierarchical/interface DriverRefs width/signed None while
                       nodes are known; transitive claims verify through them;
                       class-property node/ref unknown.
                     - connected instance array top.mem[0] width (0,0) vs root
                       (31,0) -> unknown_layout; P197.24 connected fixture de-scoped.
                     - _legacy_element_pred returns True for semantic node + ref.select
                       (latent; production passes ref=None).
expected / target:   One shared mechanism per semantic axis (concat plan,
                     target driver-fact resolver, packed-member/range projection,
                     bridge/connection typed producer, per-ref metadata authority,
                     array-element producer contract, outcome projection). All
                     changed matrix rows exact with exact claims or explicit
                     UNKNOWN; exact controls unchanged; no false verified/
                     contradicted; no fabricated nodes; no duplicate resolver.
scope:               R1-R11 above; internal phases A-E (§6); query JSON/contract
                     deltas only where a new field/token is unavoidable.
non-goals:           snapshot v2/old-snapshot re-save/one-time golden refresh
                     (P215.5); full canonical/GPGPU (P215.6); task-formal/output
                     formal-node modeling (deferred/limitation, see R7);
                     class-property syntax fallback cleanup, extract_port_width,
                     shadow-node cleanup, trailing-parser scanner visibility,
                     (1,0) sentinel provenance cleanup (P215.6/cleanup);
                     adding a fallback or re-enabling legacy producers.
acceptance fixture:  §7 variant matrix rows F-CONCAT-RHS-LITERAL,
                     F-CONCAT-LHS-REMAINDER, F-CONCAT-STRUCT-MEMBER,
                     F-BRIDGE-SLICE, F-BRIDGE-BUS-LSB, F-BRIDGE-NEG,
                     F-PACKED-MEMBER-CONCAT, F-PACKED-MEMBER-BITCHILD,
                     F-PACKED-MEMBER-NESTED-WHOLE, F-PACKED-UNKNOWN-STATS,
                     F-PACKED-FANOUT-PARITY, F-WHOLE-OVERRIDE,
                     F-WHOLE-SLICE-OVERRIDE, F-WHOLE-CHAIN, F-CONFLICT-CONTROL,
                     F-CONCAT-REMAINDER-LIFT, F-RANGE-LIFT-NEG, F-PORT-A02-FRESH,
                     F-PORT-CONN-UNRESOLVED-NEG, F-PORT-CONST-TIE,
                     F-ARRAY-CONNECTED, F-ARRAY-NEG, F-DRIVERREF-META,
                     F-DRIVERREF-INCOMPLETE-NEG, F-DRIVER-CONTRACT-TYPED,
                     F-NET-INIT, F-TASK-FORMAL-NEG, F-LEGACY-PRED,
                     F-4C-CONTROLS.
baseline:            HEAD f3d3a327; 4c required gate 398 passed / 2
                     baseline-identical deselected + static pass; cache 5.22 /
                     graph semantics 79 / snapshot 1.0; graph fingerprint
                     02d725af5728. No full canonical; design-only has no test
                     delta.
variant matrix:      §7.
consumer inventory:  §8.
shared mechanism:    §3 Semantic Rule Card M1-M8; one authority per axis, no
                     call-site patches, no copy of concat layout/member range/
                     whole-target/target-fact logic.
version/snapshot:    §10. Query-only phases do not assume a bump; every actual
                     graph payload change bumps cache/graph semantics together
                     and recaptures graph fingerprint with enumerated delta.
                     SNAPSHOT_VERSION stays 1.0; P215.5 owns v2/golden/contract
                     sync.
closure dependency:  P215.4c closed; P215.5 blocked on P215.4 parent completion
                     (P215.4d must close or explicitly split/reassign R7 task-
                     producer limitation and Phase E if split); P215.6 after
                     P215.5. Design review -> implementation phases -> targeted
                     tests + static gate -> independent WIP -> closure review ->
                     P215.4 parent status decided by scheduler (not by 4d worker).
design-review req:   independent read-only pre-implementation design review
                     (P0/P1 closed before coding), independent WIP review, and
                     frozen-tree closure review; P0/P1 cannot merge/open.
```

## 2. Observed baseline probes (read-only, base `f3d3a327`)

All probes were read-only temp-fixture runs via `UnifiedTracer`/CLI/GraphSession
(no repository writes; temp files only). They establish the current behavior
quoted in §3/§5 and the "Before" column of §7.

| Probe | Observed at `f3d3a327` |
|---|---|
| `concat_rhs`: `logic [3:0] c; logic [15:8] h; assign h = {c, 4'hA};` | graph has one coarse edge `top.c -> top.h` (`expr_id` to IR `Concat(SignalRef(c,wide4), Literal(4'b1010))`), no `top.h[8..15]` nodes; fanin `top.h[8]/[11]/[12]/[15]` all `[]`, resolution `bit_unknown`, precision `unknown`, `query_unknown.kind=bit_node_missing`; whole `top.h` drivers `[top.c]`; direct literal `assign d=8'hAB` control: whole `top.d` `[8'd171]`, bits `[1'b0]/[1'b1]`, exact/verified. |
| `concat_lhs`: `assign {y[3], y[2:0]} = {a[2:0], b};` | intermediate nodes `top.y[3]`, `top.y[2:0]` (parent top.y pbs0 pbe2), `top.y[2:1]` (width (1,0), parent None, no metadata), `top.y[0]`; edges `top.a[2]->top.y[3]`, `top.b->top.y[0]`, `top.a[1:0]->top.y[2:1]`; fanin `top.y[3]=[top.a[2]]`, `top.y[0]=[top.b]` exact; `top.y[1]/[2]` `[]` `bit_unknown`. `test_p198_4_concat_layout.py:154-177` pins `y[1]/y[2]` empty (superseded by 4d). |
| `concat_struct`: `typedef struct packed {logic [7:0] a,b;} t_t; t_t p; assign p={x,8'h00};` | `top.p.a` width (7,0) pbs15 pbe8 `[15:8]` packed_member; `top.p.b` width (7,0) pbs7 pbe0 `[7:0]` packed_member; only edge `top.x -> top.p` (expr `{x,8'h00}`, no literal node); fanin `top.p.a=[top.x]` exact, `top.p.b=[]` exact bus stats count0, claim `p.b<-top.x` contradicted, `top.p.b[0]` `bit_unknown`, whole `top.p` `[top.x]` (no literal 8'h00); Verilator expectation `p.b == 0` is absent. |
| `packed_bit_child`: same + `assign p.a[0]=y;` | `apply_ref_layout` writes `top.p.a.extra.layout_source="unknown"` (width preserved (7,0), packed_member true) -> classify `unknown_layout`; fanin `top.p` depth1 `[top.x]` vs default `[top.x,top.y]` + `unknown_layout`; `top.p.a` `[]` + `unknown_layout`; `top.p.a[0]` `[top.y]` exact (parent base `x` bit missing); `top.p.b` still empty exact. |
| `packed_member_direct/nested`: `always_comb s.i.f=d;` | `top.s.i` `(2,0)` member exact depth1 `[]`, default `[top.d]`; stats count0; claim `s.i<-d` contradicted. `top.s.i.f` exact bus `[top.d]` dc1 claim verified; `top.s.i.g` empty exact. `top.s` default `[top.d]`, depth1 `[]`, stats0. |
| `packed_unknown_mapping`: `assign p=ext(x)` where `ext` function returns `{8'h00,v}` / `{v,8'h00}` | fanin `top.p.a`/`top.p.b` `[]` + `packed_member_unknown_mapping` deps `[top.p]`; raw `driver_stats_outcome(graph,sig)` count1/2, multi true, **no unknown** (outcome path would report unknown); `top.p.a[0]`/`[b0]` `bit_unknown`; fanout `top.p.a`/`top.p.b` loads `[top.ya]/[top.yb]`, **unknown None**; CLI forces `precision=unknown` via `trace.py:547-550` but emits no `query_unknown`; GraphSession loads `precision=bus`, no `query_unknown`. |
| `whole_override`: `w=a; w[3]=a[4];` | `top.w` depth1 `[top.a]`, depth2/default `[top.a, top.a[3]]` conflict `possible`, dc1 multi false; `top.w[3]` `[top.a[3], top.a[4]]` conflict `possible`; claim `top.w<-top.a[4]` transitive **contradicted**; `top.w<-top.a[3]` verified. Slice override `u=a; u[1:0]=a[7:6]`: whole `top.u=[top.a]` hides override; `top.u[0]=[top.a[0],top.a[6]]` conflict possible; `top.u[1:0]=[top.a[7:6]]`. |
| `wire_chain`: `a=4'b1010; b=a;` / `m=4'hA;x=m;y=x;` | whole `top.b` depth1 `[top.a]`, default `[4'b1010, top.a]` conflict `possible`, dc1 multi false; claim `b<-4'b1010` transitive verified; whole `top.y` `[4'b1010,top.m,top.x]` conflict? single assignment chain but multiple nodes; bit `top.y[0]` `[1'b0,top.m[0],top.x[0]]` dc1 conflict none (4b behavior). |
| `port_a02`: `sim/tests/fixtures/json_contract/struct.sv` (`child u(.a(4'd0), .y())`) and `portbus` | struct: `top.u.a`/`top.u.y` ports (3,0); internal typed edge `top.u.a[3]->top.u.y[3]` with `typed_applicability_*`, no `typed_kind`, `resolved_driver.unsupported="missing_driver"`; no edge from `4'd0` or empty `.y()`; fanin `top.u.y[3]=[top.u.a[3]]` exact; claim `top.u.y[3]<-top.u.a[3]` **unknown** `port_connection_unresolved`; portbus `top.u.y[3]->top.y[3]` CONNECTION untyped, bit claim unknown; path `top.a[3]->top.y[3]` verified; `top.y[3]<-top.a[3]` transitive verified. |
| `driver_contract` | synthesized typed bit edges from `endpoint_compiler` (e.g. `top.a[0]->top.z[0]`) carry `resolved_driver.unsupported="missing_driver"` (EndpointBinder `mark_unsupported=True`); `scope_contract.sv` unsupported categories: 58 owned, 19 missing_driver, 9 function_summary, 1 dynamic_source, 1 unresolved_source; `m_const.y[0]` (1'b0 source) and `m_bit.y[0]` claims verify despite missing_driver; runtime `$random` node marker exact/no query_unknown; function return node marker exact but claims unknown function_call. |
| `net_init`: `wire [7:0] w=8'hAA; assign y=w;` vs `wire [7:0] w=a+8'h1;` | const init: no DRIVER edge into `top.w`; fanin `top.w=[]` exact known-empty (false absence), `top.y=[top.w]` exact; expression init: contractless `top.a -> top.w` expr `a + 8'd1` unsupported missing_driver; fanin `top.w=[top.a]` exact, claim `top.w<-top.a` transitive verified; bit query `top.y[0]` `[top.w[0]]` + `legacy_expression_mapping` unknown. |
| `driverref_meta`: hierarchical/interface/class/cast/select | `assign y=u.q`: node `top.u.q` width (7,0), DriverRef ref `top.u.q` width/signed **None**; claim `top.y<-top.u.q` transitive verified. Interface `bus.data` node (7,0), refs/dst_ref width/signed None; claim verified. Class property `top.c.p` width None kind CLASS_INSTANCE_PROPERTY, refs None, query `unknown_layout`. Multi-ref concat `{a,b}`, ternary, range/bit selects have per-ref widths; `$signed(a)` leaf ref width (3,0) signed False (leaf declaration signedness, not cast result). |
| `array_bridge`: `sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; top(output logic [31:0] mem[0:3]); sub u(.o(mem));` | root `top.mem` `(31,0)` `array_count=4,is_array`; `top.mem[0..3]` width `(0,0)`, parent `top.mem`, `pbs=0..3,pbe=0..3,br="[i]"`, extra `array_element`; `top.u.o[0]` `(31,0)` pbs/pbe/br None array_element, `top.u.o[1..3]` `(0,0)` pbs/pbe/br bit-shaped; element CONNECTION edges `top.u.o[i]->top.mem[i]`; fanin `top.mem=[top.u.o]` exact, `top.mem[0]=[]` `unknown_layout`, `top.mem[9]=[]` `array_element_missing`. |
| `legacy_pred`: direct unit call | graph `legacy_element_layout=True`, node `top.m[0]` semantic element, `ref=SimpleNamespace(id='top.m[0]', select=('element',0,None))`: `_legacy_element_node` False but `_legacy_element_pred` True; `evaluate_legacy_unknown` returns `legacy_snapshot_element_layout`. Production callers pass `ref=None` (grep `evaluate_legacy_unknown(`). |

## 3. Semantic Rule Card

### 3.1 Input facts

```text
nodes:   TraceNode id/kind/width(parent,parent_bit_start,parent_bit_end,
         bit_range)/extra(layout_source,layout_ref,ref_select,array_element,
         is_array,array_count,packed_member,placeholder,port_derived,
         procedural_layout,dynamic,function_call,runtime_system_call)
edges:   TraceEdge kind (DRIVER/CONNECTION/BIT_SELECT/...), assign_type,
         src_end/dst_end (SignalRef/BitRef/RangeRef/LiteralRef/RepeatRef),
         source, expression, expr_id + ExpressionStore Expr, extra
         resolved_driver, typed_parent*, typed_applicability*, typed_kind,
         condition/condition_chain, assignment_id, source_location
graph:   node/edge set, expression_store, assignments, legacy snapshot flags
         (5 flags P215.4c §3.5), authority markers (p215.3.2f-v2,
         p215.3.2g-v1, port/procedural markers)
query:   requested id + optional --bits / depth / module scope; CLI/compact/
         GraphSession/profile/evidence/consistency/--bits/paths/dataflow/
         impact/claims (driver/bit/path/connection)
```

### 3.2 State axes

```text
A. producer shape / fact state
   concat RHS literal-concat | concat RHS signal-concat | concat LHS concat |
   concat LHS remainder | concat-to-struct whole | nested concat |
   concat layout complete | refused/unknown width or unsupported subrange
   bridge bus<->bus | bridge bus<->slice | bridge pure-bus-no-bit-nodes |
   bridge slice width/offset known | unknown width/unsupported offset
   packed member direct whole/slice assignment | concat/function parent |
   nested packed member | unpacked struct | packed bit | explicit bit child |
   member layout complete | parent mapping unknown | parent layout overwritten
   whole target direct | whole target with slice/bit override |
   whole target chain | bit target | range/slice target | member target
   port connection: signal | constant/literal | expression | empty/unconnected |
   interface | unknown/unsupported
   connection edge: typed endpoints | coarse no endpoints |
   bridge bit edge | internal instance edge
   driver contract: complete ResolvedDriver+endpoints | typed synthesized
   edge without DriverRef | contractless/missing_driver | unsupported |
   task-formal | net-init const/expression
   DriverRef metadata: per-ref width/signed/select/array_element complete |
   width/signed None on known or unknown node | unresolved symbol
   array element: semantic-marked | unmarked/inherited authoritative root |
   bridge-synthesized wrong width/metadata | missing element | scalar array
   legacy snapshot flag: false | legacy_port/element/expression/procedural/
   typed_applicability true
B. query / projection
   trace fanin/fanout depth1/default; CLI/compact/GraphSession/profile/
   evidence/consistency/--bits/paths/dataflow/impact; claim driver/bit/path/
   connection
C. outcome state
   exact | exact-coarse (range-lift) | explicit UNKNOWN(kind, deps)
D. version/snapshot state
   fresh graph | legacy snapshot | pre-producer snapshot missing new facts
```

### 3.3 Shared authoritative mechanisms

```text
M1 Concat plan authority (R1/R6)
   ONE flatten/pair/layout implementation from `concat_layout` + Expression IR
   `Concat`/`Slice`/`Literal`/`Cast` leaves. Do not add a second concat parser
   or call-site regex. `assign_extractor._handle_concat_assign` and
   `expression_ir._concat_targets` both consume the same plan; typed endpoint
   materialization reuses `endpoint_compiler._compile_literal/_compile_repeat`
   for literal/repeat segments and the single edge-marker factory
   (`_typed_parent_extra` + resolved-driver contract) for typed edges.
   Canonical destination bits use declared parent/base physical indices
   (`parent_bit_start/end`, declared LSB), never synthetic "pair" node ids as
   the only identity. Literal segment nodes use shared literal parser/bit
   mapping (`1'b0`/`1'b1` bit nodes, canonical literal node for whole-segment
   fact) — never a second literal formatter.
M2 Packed-member/range projection authority (R1/R3/R4/R6)
   ONE member/range fact projection over exact graph facts: member [pbs..pbe]
   in parent p maps to parent bit facts (or direct member edges when present);
   literal/typed parent facts yield member/bit facts; member stats/claims and
   whole-target facts read this projection. `apply_ref_layout`/metadata
   precedence must not overwrite an already-authoritative complete
   packed_member/port layout with unknown; shared scope/layout resolver fills
   missing struct/interface/hierarchical metadata.
M3 Target driver-fact resolver (R4)
   ONE `resolve_target_driver_facts(graph, target)` over nearest-hop direct
   DRIVER facts and target structural children (bit/slice/member/array):
   facts keyed by (coverage bit range, source node/ref, assignment identity,
   condition). Whole-edge and its typed bit children dedup as one assignment;
   explicit slice/bit override assignments are separate facts and are composed
   per bit (base fact + override fact both retained). No transitive upstream
   node is a target fact (transitive traversal remains separate provenance for
   default-depth lists/claims). Stats/conflict/claims/whole-target projection
   and GraphSession consume this single resolver; `_without_covered_bits`
   hiding of explicit overrides is removed/replaced.
M4 Bridge/connection typed producer (R2/R5/R9)
   ONE bridge endpoint/node builder over declared layout/port facts:
   - bus<->bus mapping is positional from declared LSB (not raw 0..w-1) and
     requires both declared widths numeric/equal and known bit nodes/typed plan;
   - bus<->slice mapping uses declared slice offset/parent range metadata;
   - bridge bit node metadata width (0,0), parent declared bus, pbs/pbe
     physical index, br="[i]", inherited signedness;
   - CONNECTION edges carry typed endpoint provenance (src_end/dst_end or
     equivalent typed connection record) consistent with port layout;
   - array_count bridge uses the array-element contract (§ below), never the
     packed-bit node helper;
   - unconnected/constant/expression/unsupported port connections emit typed
     connection facts or explicit `port_connection_unresolved`/unsupported,
     never dropped silently.
   Array-element contract: parent=array base; width/signed = declared element
   packed width/signed; bit_range/pbs/pbe=None; extra.array_element=True;
   index identity from structural connection/selection, never pbs/pbe.
M5 Driver contract + per-ref metadata authority (R7/R8)
   ONE edge contract writer: synthesized typed edges get explicit typed
   DriverRef/endpoints/markers so EndpointBinder does not label them
   missing_driver; supported net-init shapes go through the same contract
   builder; per-ref DriverRef metadata for hierarchical/interface/class/expr
   leaves comes from shared scope/layout resolver (no symbol-declaredType-only
   None), with width/signed None meaning explicit unknown and guarded in
   query/claims (no silent node-authority verify through an incomplete ref).
M6 Outcome/UNKNOWN projection authority (R3/R10)
   `query_provenance.QueryOutcome` + `TargetOutcome` remain the sole outcome
   authority. Target-level unknown (including packed_member_unknown_mapping)
   must be carried in both fanin and fanout outcomes and every projection
   (CLI/compact/profile/evidence/consistency/GraphSession/--bits). Remove
   CLI's `packed_member_has_unknown_parent_mapping` precision-only special
   case once the outcome carries the unknown.
M7 Range-lift projection (R6, only after M1/M3)
   For a missing bit query with no exact bit node, find existing covering
   range/slice node(s) under the declared base with semantic range metadata
   (bit_range/pbs/pbe) and exact target facts. Single covering range -> coarse
   range answer (resolution token/contract decision Q1; resolved_signal =
   covering range node; precision bus; coarse_fallback true; exact range
   drivers; no UNKNOWN); overlapping/ambiguous/no covering/unknown-layout
   carrier -> explicit UNKNOWN (existing taxonomy). Bit-level claims never
   verify from range-lift; claim guard returns unknown
   `coarse_non_applicable_edge` for a lifted bit target.
M8 Legacy snapshot/predicate retention (all phases)
   Five 4c legacy snapshot predicates/reasons remain applied to every consumer;
   no snapshot v2; old snapshots lacking new producer facts must be classified
   legacy/explicit unknown, never silently exact from node authority. Fix R11
   predicate semantics (semantic candidate skips ref.select check) without
   changing fresh behavior.
```

### 3.4 Decision table

```text
| # | State | Result | Basis / mechanism | Positive fixture | Negative/control |
|---|---|---|---|---|---|
| T1 | concat plan complete (RHS/LHS/literals/nested/slices, declared widths numeric) | typed bit endpoints/edges + literal CONST facts materialized; bit queries exact; claims exact verified/contradicted; whole target facts include segment sources | M1+M3; `concat_layout` full flatten/pair; shared literal/edge factory | F-CONCAT-RHS-LITERAL (h bits), F-CONCAT-LHS-REMAINDER (y bits), F-CONCAT-STRUCT-MEMBER | direct literal d[11] control unchanged; wrong claim contradicted |
| T2 | concat plan refused/unknown width/subrange or unsupported segment | no fabricated bit nodes; coarse carrier remains only as explicit fact; bit query UNKNOWN existing kind; if covering exact range carrier exists use M7 range-lift | M1 refusal + M7 | F-CONCAT-REMAINDER-LIFT (coarse carrier), F-RANGE-LIFT-NEG | overlap/ambiguous/no carrier -> unknown; no bit claim verified |
| T3 | bridge bit node/edge produced with known declared layout/offset | node width/parent/pbs/pbe/br set; CONNECTION edge typed endpoints; bit query/claim exact if chain has exact sources | M4 | F-BRIDGE-SLICE, F-BRIDGE-BUS-LSB | F-BRIDGE-NEG unknown-width/offset mismatch -> unknown_layout/bit_node_missing, no node fabrication |
| T4 | bridge pure bus with no bit nodes (mode one) / unknown widths | keep no fabricated nodes; bit query explicit bit_unknown/unresolved_layout unless typed connection plan (R5) supplies exact bit facts | M4/M5 | pure-bus unknown control | no parent-bus fallback |
| T5 | packed member complete metadata (direct/nested/unpacked/bit/struct-array) | known member/bit; member/whole target facts via M2/M3; depth1/default parity for direct target facts; stats/claims agree | M2+M3 | F-PACKED-MEMBER-CONCAT, F-PACKED-MEMBER-NESTED-WHOLE, F-PACKED-MEMBER-BITCHILD | internal packedmd `arr[1]` placeholder remains unknown_layout; scalar array `(0,0)` known scalar |
| T6 | explicit bit child on known packed member | parent authoritative layout preserved (never layout_source unknown from missing meta); child has own exact fact + projected parent source; conflicts counted | M2+M5 | F-PACKED-MEMBER-BITCHILD | unknown parent mapping child still explicit unknown claims; no layout overwrite |
| T7 | packed member parent mapping unknown (function/operator/unknown parent) | target-level UNKNOWN `packed_member_unknown_mapping`; drivers/loads [], stats exact-subset unknown (both raw/outcome), conflict unknown, claims unknown; CLI/compact/GraphSession parity incl. query_unknown | M2+M3+M6 | F-PACKED-UNKNOWN-STATS, F-PACKED-FANOUT-PARITY | exact member controls no unknown; no conservative deps in exact lists |
| T8 | whole target with slice/bit override | target facts compose base whole assignment + explicit override assignment; whole driver list exposes override source; conflict possible; claims for base bit source and override source verified; hidden override removed | M3 | F-WHOLE-OVERRIDE, F-WHOLE-SLICE-OVERRIDE | single assignment/none; real conflict control; wrong driver contradicted |
| T9 | whole-bus chain (b=a; a=const) | target facts nearest-hop direct (driver_count=1, conflict none); recursive provenance may still show upstream node at depth>1 but is not a target driver/conflict fact; transitive claim verified | M3 | F-WHOLE-CHAIN | real target conflict stays possible; depth1 exact |
| T10 | port/connection typed facts complete (signal/const/expression/unconnected/interface known) | A02 guard narrowed: internal typed direct edge + resolved connection facts allow exact claims/bit/path; unconnected explicit fact known; port layout/typed endpoints agree | M4+M5 | F-PORT-A02-FRESH, F-PORT-CONST-TIE | stale snapshot legacy_port -> unknown; missing/unknown layout or unsupported connection -> `port_connection_unresolved` |
| T11 | port/connection unresolved/unknown/legacy snapshot | explicit UNKNOWN `port_connection_unresolved` with query_unknown, no verified/contradicted, parity CLI/session/consistency | M4+M8 | F-PORT-CONN-UNRESOLVED-NEG | fresh resolved control exact |
| T12 | connected unpacked array elements produced by bridge/connection | element nodes width/signed=declared element width, parent=array base, bit metadata None, array_element true; exact element bus queries, claims exact; missing element array_element_missing | M4 | F-ARRAY-CONNECTED | F-ARRAY-NEG missing/scalar/packedmd; no fabricated element nodes |
| T13 | synthesized typed edge / supported net-init | explicit typed DriverRef/endpoints contract attached; query/claims exact as graph facts; no `missing_driver` label on typed edges | M5 | F-DRIVER-CONTRACT-TYPED, F-NET-INIT | contractless synthetic edge -> explicit `missing_driver_contract` unknown; unsupported function/dynamic marker rules unchanged |
| T14 | DriverRef metadata complete vs incomplete | complete per-ref metadata exact; incomplete ref (width/signed None on deciding ref) => explicit unknown (`unknown_layout`/`missing_driver_contract`), no transitive verify through it; known node authority controls preserved for complete refs | M5 | F-DRIVERREF-META | F-DRIVERREF-INCOMPLETE-NEG unknown; class property unknown; no width guess |
| T15 | task-formal/output shape | call-site always destination exact graph fact; formal-only names absent -> identity not_found (never verified); `task_formal_unmodeled` reserved, no fabricated formal nodes; documented limitation (producer deferred) | M5/R7 | F-TASK-FORMAL-NEG | no false verified; no formal node fabrication; golden always-destination control unchanged |
| T16 | legacy snapshot flag true | 4c legacy predicate/reason UNKNOWN on affected targets; fresh/unrelated exact; R11 semantic candidate skip | M8 | F-LEGACY-PRED + 4c per-flag controls | fresh control exact; semantic node with ref.select not legacy |
```

### 3.5 Invariants, unknown propagation and negative controls

```text
I1 One authority per axis (M1-M8); no second concat/member/whole/connection
   resolver, no call-site special case (e.g. remove trace.py packed-member
   special-case), no name/width/(1,0)/(0,0) guess or virtual node.
I2 Exact results contain only graph facts: every driver/load id exists in
   graph; conservative/unknown dependencies live only in
   query_unknown.dependencies; exact-only lists/stats never include them.
I3 UNKNOWN absorbs results per 4c: target-level UNKNOWN (packed member mapping,
   port connection unresolved, unknown layout, legacy snapshot) yields empty
   exact lists and precision unknown; claims consult target/outcome UNKNOWN
   before membership/edge/reachability. Recursive/partial unknown may keep
   exact subset nodes as in 4c F-LEGACY controls; target-level unknown does not.
I4 Membership/claim guard: a driver/bit/path claim is verified only from exact
   target facts (or exact explicit range fact for range queries, not lifted
   bit); wrong driver is contradicted only when negatives are exact (not when
   UNKNOWN); declared range-lift bit claims are unknown
   `coarse_non_applicable_edge`, never verified/contradicted.
I5 Layout precedence: explicit typed complete metadata (packed_member, array
   element with authoritative parent, port layout, parented slice) is never
   overwritten by unknown meta from a parent-chain walk; unknown only if no
   authority exists. Existing 4c closed placeholder shapes stay unknown_layout.
I6 Stats/conflict agree with target facts and claims: driver_count/multi/
   conditional/conflict derive from nearest-hop target assignment facts for all
   precisions (not only bit); exact-known-empty differs from target-unknown.
I7 Every producer fact has a producer precondition: missing/unsupported -> 
   explicit unknown reason (closed enum, no silent skip); no contractless edge
   silently verified; no net-init false empty.
I8 Legacy snapshot flags retained and projected everywhere; R11 semantic
   candidate skip does not affect fresh semantics.
I9 No snapshot v2/cache version assumption; any graph payload change bumps
   cache/graph semantics together and recaptures fingerprint with enumerated
   delta; query-only changes leave graph fingerprint/golden unchanged.
I10 Golden-covered dynamic/function/runtime rows remain byte-identical (no
   query_unknown marker addition); exact 4c/4b/4a/3.2d/3.2g controls unchanged
   unless explicitly superseded by §7 rows.
N1 no fabricated bit/element/formal nodes; every returned id in graph.
N2 no name/suffix/regex semantic decisions in new code (scanner clean; any new
   structural syntax allowance registered per iron rule 15).
N3 unknown/open/ambiguous/legacy/unsupported -> explicit UNKNOWN, no base
   parent-bus or width/name fallback.
N4 negative controls: matching negative for each T row (wrong driver
   contradicted only when exact; unresolved/ambiguous/legacy stays unknown;
   non-overlap/participation false blocks parent; scalar array/packedmd
   placeholder not promoted; pure bus bridge no fabricated nodes; complete
   refs exact vs incomplete refs unknown).
N5 real conflicts preserved (x=m;x[0]=m[1] possible; multiple assignment
   conflicts; explicit override overlap possible); no conflict noise on
   single-assignment chains.
N6 snapshot/legacy controls: pre-producer snapshot missing new facts must not
   become exact; fresh unrelated signals exact; no stale legacy flag poisoning.
```

### 3.6 Forbidden patterns

```text
F1 Print/regex/name-suffix parsing of node ids to infer bit/element/member/
   port/connection identity or width.
F2 Second concat layout/parser, second member range projection, second
   whole-target stats/conflict path, second connection/bridge builder.
F3 Call-site patch such as adding a special case in trace.py/profile/
   verification for one fixture shape instead of fixing the producer/outcome.
F4 Re-enable legacy DRIVER producer or add defaults (1,0)/(0,0)/parent-bus
   fallback; fabricate nodes for non-existent bits/elements/formals.
F5 Treat UNKNOWN as empty/verified/contradicted; put conservative deps in
   exact drivers/stats; verify through incomplete DriverRef.
F6 Hide overrides via parent-bus dedup or count transitive chain nodes as
   target drivers; conflict possible on single target assignment.
F7 Rewrite/refresh golden or snapshot v2; add skip/xfail; claim task-formal
   producer closed without formal-node producer.
F8 Alter unrelated legacy guard/reason behavior (4c A02 token, legacy flags,
   marker-only dynamic/function/runtime golden rows).
```

## 4. Task/design review requirement

```text
Independent read-only design review MUST review this task card, Rule Card
(§3), residual inventory (§5), sequencing (§6), matrix (§7), cache/snapshot
plan (§10) and closure criteria (§11) before any implementation. Design
reviewer must be a separate worker/session (CODE_REVIEW_PROTOCOL). P0/P1 must
be closed and re-reviewed before implementation; implementation then requires
independent WIP review and frozen-tree closure review. The design worker does
not self-approve.
```

## 5. Exhaustive residual-family inventory

Ordering legend: Phase A (query/outcome/target-fact/cleanup), Phase B (concat),
Phase C (bridge/array producer), Phase D (driver contract/per-ref metadata),
Phase E (port/connection provenance). Dependencies are listed per family.

### R1 — Typed concat endpoints/segments/literals and exact claims

Files / lines (current at `f3d3a327`):

- `src/sv_query/trace/core/concat_layout.py:27-134` — sole typed IR flatten/
  pair/signal_part machinery today; `_subexpr` returns None for unknown/literal
  subrange (`:73-92`), `pair` returns None for unknown/mismatched widths
  (`:95-122`).
- `src/sv_query/trace/core/extractors/assign_extractor.py:300-395`
  `_handle_concat_assign`: only when both LHS/RHS IR are `Concat`; emits
  pairwise intermediate nodes `width=(width-1,0)`, parent None (`:367-376`) and
  coarse DRIVER edges (`:377-380`); no typed markers, no literal node
  materialization; safe-layout branch returns True (`:383-387`); old leaf zip
  unreachable (`:392+`).
- `assign_extractor.py:539-592` `_handle_normal_assign`: `assign h={c,4'hA}`
  takes normal path; `_resolve_rhs_signals` yields signal `c` only, one edge
  `top.c -> top.h` with expr IR; `_ref_meta_map` (`:593-604`) per-leaf map
  unused for literal segment facts.
- `src/sv_query/trace/core/builder/passes/expression_ir.py:6-24`
  `_concat_targets` (LHS concat only), `:42-67` assignment IR storage,
  `:92-118` per-location attach.
- `src/sv_query/trace/core/builder/passes/endpoint_compiler.py:286-310`
  `_compile_edge`: concat parent edge has `SignalRef(top.c)/SignalRef(top.h)`
  endpoints and COARSE precision (width 4 vs 8) -> returns None; no typed bit
  plan. `:357-389` markers only set `typed_parent` for literal/repeat; `:438-466`
  `apply_endpoint_edge` creates nodes/edges but no ResolvedDriver.
- `src/sv_query/trace/core/query/query_provenance.py:898-928`
  `_missing_target_unknown`/`_resolve_from_base`: missing `h[8]` -> `bit_unknown`
  `bit_node_missing`; never consults expression IR `Concat` or parent segment
  facts.
- `src/sv_query/trace/core/query/expr_bit_mapping.py:400-480` IR bit mapping
  exists (`_map_source_ir`, `_expr_dst_bits_outcome`) but requires the target/
  source bit node to exist and an edge with matching src/dst; unreachable for
  unmaterialized h bits.
- `src/sv_query/trace/core/query/signal_traversal.py:521-571` direct source
  plan uses IR only once a bit target exists.

Current behavior / proof gap:

- `assign h={c,4'hA}`: no `top.h[8..15]` nodes; `top.h[8]/[11]/[12]/[15]`
  all `[]`/`bit_unknown`/`bit_node_missing`; literal `4'hA` and signal segment
  `c` both lost to bit queries and claims (probe §2).
- `assign p={x,8'h00}` (packed struct destination): `top.p.a` gets parent source
  `top.x` (true participation), `top.p.b` is exact empty with stats 0/claim
  `top.x` contradicted, but the literal `8'h00` is not a graph fact; `p.b[0]`
  absent; whole `top.p` misses literal segment; member stats/literal claims
  wrong (false empty, not UNKNOWN).
- `assign {y[3],y[2:0]}={a[2:0],b}`: `top.y[2:1]` intermediate width (1,0)
  parent None; `top.y[1]/[2]` absent -> bit_unknown (see R6).

Target behavior:

- One typed concat plan over `concat_layout` + Expression IR covers concat RHS/
  LHS with complete layout: materialize canonical destination/source bit nodes
  and literal/repeat CONST facts through the existing literal/repeat + typed
  edge factory; attach typed provenance + complete ResolvedDriver contract
  (R7). `h[8..15]` exact: `h[8]=1'b0`, `h[11]=1'b1`, `h[12]=c[0]`,
  `h[15]=c[3]`; exact driver/conflict/stats/claims; whole `top.h` target facts
  include `top.c` and literal `4'hA` segment/source (canonical literal id)
  without duplicate transitive facts.
- LHS concat/remainder: canonical destination bits `y[3], y[2], y[1], y[0]`
  under declared `top.y` (parent/pbs/pbe/br) driven by `a[2],a[1],a[0],b`
  respectively; fanin y[1]/y[2] exact; claims verified/contradicted exactly.
- Concat-to-struct: typed parent bit facts + M2 member range projection gives
  `p.a` exact `x` segment and `p.b` exact literal `8'h00` (bits `1'b0`);
  `p.b[0]` exact `1'b0` (not virtual/absent); member stats count literal
  source; claims `p.b<-top.x` still contradicted (proven nonparticipation),
  `p.b<-8'h00`/bit claims verified; whole `p` includes both segment facts.
- Refused/unknown concat shape: explicit unknown existing kind; no fabricated
  nodes; M7 range-lift may return covering exact range facts only as coarse
  range answer (R6).

Owner boundary: producer (`assign_extractor`/`concat_layout`/
`expression_ir`/`endpoint_compiler`/typed edge factory) owns concat facts;
query (M2/M3/M7) consumes exact facts; no query-side concat parsing.

Negative controls: direct literal whole/bit target `d` unchanged exact;
class-3 repeat/literal controls unchanged; concat width mismatch/dynamic/
unsupported subrange stays unknown, no partial fabricated node; nested concat
with known widths exact; empty literal segment nonexistent; wrong driver
claims contradicted only when exact.

Ordering/dependency: Phase B, depends on R8 metadata authority (M5) for
`_ref_meta_map`/parent layout not overwritten and R7 typed edge contract; M1
plan shared with R6; R5 bridge may consume concat connection expressions later.

### R2 — Outer bridge semantic width/parent/bit metadata and typed bridge endpoints

Files / lines:

- `src/sv_query/trace/core/builder/passes/bit_expansion.py:17-137`
  `expand_bus_conn_bit_bridges`: bus<->bus only when both sides have bit nodes
  (`:53-65`); loops `range(lo,hi+1)` by same index without LSB offset alignment
  (`:55-67`); no edge endpoints/provenance (`:64-69`). Slice branch `:71-137`:
  parses slice endpoint with regex, aligns by declared LSB (`:93-121`), creates
  slice-side bit node with `width=None` and no parent/bit metadata
  (`:119-129`), adds CONNECTION edge with no endpoints (`:131-135`); explicitly
  does not add BIT_SELECT aggregation edge.
- `bit_expansion.py:344-482` `synthesize_missing_bit_bridges`: mode `one`
  partial bit synthesis; `ensure_bit` (`:388-413`) creates width (0,0),
  parent=base, `parent_bit_start=bit`, `parent_bit_end=bit`, `bit_range=[bit]`;
  loops `for i in range(w)` (`:464-470`) using w as width but raw 0..w-1, wrong
  for nonzero-LSB buses; array_count branch (`:455-466`) routes array elements
  through `ensure_bit` (see R9).
- `src/sv_query/trace/core/connection_extractor.py:455-500` coarse CONNECTION
  edges (`assign_type="connection"`) with no endpoint refs/provenance.
- `src/sv_query/trace/core/query/query_provenance.py:639-667` classifies
  width-None bridge node unknown_layout; placeholder range node `top.y[7:4]`
  extra `{placeholder:True, placeholder_reason:'edge endpoint not declared',
  kind_origin:'edge_placeholder'}` (probe §2).

Current behavior:

- Slice bridge `sub u_sub(.y(y[7:4]))`: `top.y[4]/[5]/[6]/[7]` width None,
  parent None, extra {}; edge `top.u_sub.y[0] -> top.y[4]` CONNECTION;
  `top.y[4]/[7]/top.y` fanin `[]` `unknown_layout`; local
  `top.u_sub.y[0]` exact `[top.a[0],top.u_sub.a[0]]` dc1 conflict none.
- Pure bus connection `sub u(.y(y))` mode one: no bit bridge nodes; fanin
  `top.y[3]/top.u.y[3]` `[]` `bit_node_missing`; whole `top.y=[top.u.y]` exact.
- Nonzero-LSB bus bridge would map raw indices/incorrect offset (probe not
  covered by existing tests; structural code).

Target behavior:

- M4 bridge builder sets semantic node metadata for every created bridge bit:
  width `(0,0)`, `parent=declared_base`, `parent_bit_start/end=physical
  index`, `bit_range="[i]"` (or slice range for range nodes), signed inherited;
  no placeholder/unknown layout for known declared bus+slice offset.
- Bus<->bus and bus<->slice mapping uses declared LSB offsets/widths: equal
  width positional mapping `off=0..w-1` from each side's declared LSB
  (`src_lo+off -> dst_lo+off`), matching Verilog connection semantics; slice
  connection uses declared slice parent base/range from semantic endpoint or
  placeholder range metadata (not node-name parsing for declaration layout);
  nonzero-LSB and ascending ranges handled by declared layout.
- CONNECTION bridge edges carry typed endpoint provenance (src_end/dst_end
  BitRef/RangeRef or shared typed connection record) and deterministic mapping
  identity; no invented bit nodes when either declared width/layout unknown or
  width mismatch (explicit unknown).
- Slice bridge top.y[4] exact query/claim chain:
  `top.y[4] -> top.u_sub.y[0] -> top.u_sub.a[0], top.a[0]` (exact drivers
  `[top.u_sub.a[0], top.a[0]]` or per traversal semantics, dc/conflict clean,
  claim `top.y[4]<-top.u_sub.a[0]`/`top.u_sub.y[0]<-top.a[0]` verified); no
  alias duplicate dc=0/false conflict; whole `top.y` target facts via M3.
- Pure bus mode-one no bit nodes remains explicit unknown (no fabricated
  nodes); if R5 typed connection plan materializes exact bit facts for known
  port connection, query becomes exact via that plan (not legacy bridge).
- Nonzero-LSB bus bridge (`logic [7:0] a; logic [15:8] b; ...` or slice
  `u.y(y[15:12])`) maps physical declared indices correctly; unknown/mismatch
  negative stays unknown.

Owner boundary: producer `bit_expansion`/connection typed plan (M4); query
metadata precedence unchanged; legacy snapshot flags retain unknown.

Negative controls: `top.y[7:4]` placeholder range node remains non-exact
placeholder where no semantic node created; unknown-width/width-mismatch bus
or slice -> no fabricated bridge node, explicit unknown; internal local bridge
control exact; no BIT_SELECT aggregation edge pollution for slice bridge bits
(parent-bus query remains exact graph facts, not polluted by bridge bits);
pure-bus no fabricated nodes.

Ordering/dependency: Phase C, depends R5 typed connection provenance for
connection edge contract; R9 shares bridge builder; R8 metadata for declared
bus/port layout; R1/M1 maybe for slice expressions? No.

### R3 — Positive/nested/known packed-member layout, member stats/claims

Files / lines:

- `src/sv_query/trace/core/builder/passes/struct_layout.py:53-285`
  `apply_packed_member_layout`: creates member nodes width/bit_range/parent/pbs/
  pbe/extra `packed_member=True`; `_sync_member_refs` (`:189-225`) updates refs
  when width known; `:361-384` expand_struct_assignments manual ResolvedDriver.
- `src/sv_query/trace/core/semantic/layout_resolver.py:359-420`
  `_write_ref_width/_apply_meta_to_node/apply_ref_layout`: `_apply_meta_to_node`
  unconditionally sets `extra.layout_source = semantic if width is not None
  else unknown` (`:376-388`); `apply_ref_layout` materializes parent metas
  (`:395-402`).
- `src/sv_query/trace/core/semantic/scope_resolver.py:140-146`
  `_layout_named_value` uses symbol `_symbol_layout`; struct member NamedValue
  meta width None -> overwrites parent member layout to unknown in
  `packed_bit_child` probe.
- `assign_extractor.py:620-698` `_apply_source_layout`/`_selected_destination_meta`
  apply selected meta to destination/source parent chain (`:664-698`).
- `src/sv_query/trace/core/query/query_provenance.py:531-562`
  `_classify_packed_member`; `:601-667` typed/unmarked classification.
- `signal_traversal.py:67-119` `_dedup_child_drivers`; `:121-269` recursive
  driver traversal; `:283-303` `_expand_bit_children`; `:353-413` member
  participation/lift; `:573-616` `_trace_parent_bit_drivers`; `:796-899`
  `_find_drivers` (depth1 does not expand member/bit children -> nested whole
  member depth1 [] while default [d]).
- `src/sv_query/cli/core/semantic/trace_common.py:369-383` `_stats_nodes`;
  `:392-414` `_parent_edge_counts` (member participation); `:439-461`
  `_without_covered_bits/_aggregate_covered`; `:489-619` `_driver_sets`/
  `_bit_driver_sets`/`_whole_target_driver_sets`; `:651-683`
  `driver_stats_outcome` raw path does not check target-level packed-member
  unknown.
- `expr_bit_mapping.py:578-631` `packed_member_source_participates`/
  `packed_member_unknown_parent`/`packed_member_has_unknown_parent_mapping`.
- `src/sv_query/trace/core/query/signal.py:158-177` `_resolve_fanout_target`
  merges packed-member unknown into `target.unknown` but `trace_fanout_outcome`
  (`:136-156`) ignores it; `trace_fanin_outcome` (`:271-276`) returns early
  unknown.
- `src/sv_query/cli/core/semantic/trace.py:545-552` CLI special-case sets
  precision unknown for packed-member mapping without query_unknown.
- `src/sv_query/graph_session.py:215-266` projection uses outcome; no fanout
  unknown today.
- `docs/dev/P215_4B_RESIDUALS.md:160-176` residual list; 4c F-PACKED-MEMBER
  controls.

Current behavior (probes §2):

- Direct/nested known member basic controls exact (`top.s.f`/`top.s.g`/
  `top.s.i.f`), but `top.s.i`/`top.s` whole member depth1 `[]` vs default
  `[top.d]`, stats 0, claim `top.d` contradicted (fanin/claim/stats disagree).
- `p={x,8'h00}`: `p.b` exact empty/stats 0 (literal fact absent); `p.b[0]`
  bit_unknown; `p.a` explicit bit child wipe to `layout_source unknown` ->
  entire member and parent become `unknown_layout`; depth1/default diverge.
- Unknown parent mapping: fanin unknown `packed_member_unknown_mapping`, but raw
  `driver_stats_outcome` count 1/2 no unknown; fanout unknown absent; CLI/compact
  no query_unknown; GraphSession loads precision bus no query_unknown.
- Packed member stats `_driver_sets` uses whole-target accounting for multi-bit
  member; `_backfill`/`_without_covered_bits` hides overrides (R4 overlap);
  nested/whole member target facts incomplete.

Target behavior:

- M2/M3 shared member/range projection: member/whole member target facts map
  member range to parent typed bit/segment facts or direct member facts;
  literal member facts from M1; explicit bit child keeps parent layout and adds
  its own fact (base + child sources, conflict possible where overlapping);
  depth1/default direct target facts agree on member/whole nested target
  (nested `top.s.i` direct drivers `[top.d]` dc1 conflict none, stats 1,
  claim `top.s.i<-top.d` verified when fully driven? If partial member `s.g`
  undriven, whole `s` drives only `d` bits; direct driver dependency fact
  `top.d` still exact participation; stats/conflict rule must match M3; pin
  with fixtures).
- `p={x,8'h00}`: `p.a` exact `x` segment/participation; `p.b` exact literal
  `8'h00` (bits `1'b0`), stats counts literal, `p.b[0]=1'b0` exact; p whole
  target facts include both; claims correct.
- Explicit `p.a[0]=y` with known parent: `p.a` stays known member bus; `p.a[0]`
  exact drivers from explicit `y` and parent base `x[0]` (fanin, stats/conflict),
  claims verified/conflict; no `layout_source unknown` overwrite; parent `p`
  whole remains known (not unknown_layout).
- Unknown parent mapping: M6 target-level unknown for fanin and fanout; stats
  from raw or outcome both return exact-subset counts with unknown; conflict
  unknown; CLI/compact/GraphSession/profile parity with query_unknown
  `packed_member_unknown_mapping`; no conservative ids in exact lists; explicit
  bit child under unknown parent remains unknown claims, resolution identity.
- Remove CLI precision-only special-case by consuming outcome unknown; no
  duplicate guard.

Owner boundary: query metadata/stats/claims (M2/M3/M6) + metadata writer fix
(`layout_resolver`/`scope_resolver`) + concat producer literal facts (R1);
graph producer struct layout retains layout ownership; no new query fallback.

Negative controls: internal packedmd `top.arr[1]` stays unknown_layout;
unknown mapping stays unknown; partial member doesn't fabricate absent driver;
known direct member control exact; nonparticipating member `p.b<-x`
contradicted (not unknown); no parent layout wipe; scalar array/unpacked
struct controls exact; golden marker rows unchanged.

Ordering/dependency: Phase A (query/stat/projection/metadata writer), depends
R8 for metadata precedence and R1 for literal facts; R10 merged here; R5
doesn't block.

### R4 — Target-level whole-target override / whole-bus chain driver facts

Files / lines:

- `trace_common.py:369-383` `_stats_nodes` (includes BIT_SELECT children?);
  `:439-461` `_without_covered_bits`/`_aggregate_covered`; `:489-496`
  `_driver_sets`; `:533-619` `_bit_driver_sets`/`_whole_target_driver_sets`;
  `:668-683` `driver_stats_outcome`.
- `src/sv_query/cli/core/semantic/condition_analysis.py:262-320`
  `_nearest_driver_distance`, `_dedup_conflict_items`, `driver_conflict_facts`,
  `driver_conflict_analysis`.
- `trace.py:581-598` conflict items gated by `facts.precision == "bit"` (whole
  bus uses full list).
- `signal_traversal.py:39-119` `_collect_all_drivers`/`_dedup_child_drivers`;
  `:121-269` recursive whole target; `:283-303` child expansion;
  `:370-413` parent bus lift.
- `verification.py:450-490` `verify_driver` depth1/transitive; `_subdriver_claim_unknown`
  `:430-448`.
- `docs/dev/P215_4_QUERY_PROVENANCE.md:140-193` residual wording; 4a/4b
  residual tests `test_p215_4a_query_provenance.py:415-440`,
  `test_p215_4b_residuals.py:229-248`, `test_p215_4a_query_provenance.py:381-400`.

Current behavior (probe §2):

- `w=a; w[3]=a[4]`: whole `top.w` depth1 `[top.a]`, default `[top.a,top.a[3]]`
  conflict possible, hides explicit `a[4]`; `w[3]` `[a[3],a[4]]` conflict
  possible; claim `w<-a[4]` transitive contradicted; `w<-a[3]` verified.
- `u=a; u[1:0]=a[7:6]`: whole `top.u=[top.a]` hides override; bit `u[0]`
  `[a0,a6]` conflict possible; `u[1:0]=[a7:6]`.
- `a=4'b1010; b=a`: whole `top.b` depth1 `[top.a]`, default `[4'b1010,top.a]`
  conflict possible, dc1 multi false; single target assignment falsely
  conflict; chain `m->x->y` whole y `[const,m,x]`; whole stats/conflict
  inconsistent with nearest-hop bit behavior.
- `test_known_residuals_remain_explicit`/4b tests pin old behavior as boundary.

Target behavior:

- M3 shared target driver-fact resolver computes direct target assignment facts
  for whole/bus/slice/bit/member/element targets from graph edges covering
  target bits (target whole edge + typed child bit/slice/member edges), keyed
  by assignment identity/coverage/condition/source ref:
  * whole assignment `w=a` yields base source fact top.a over full range;
    explicit `w[3]=a[4]` yields override source fact top.a[4] at bit3; whole
    target output drivers `[top.a, top.a[4]]` (canonical order base then
    override; base-derived redundant a[3] not emitted as separate target
    driver); whole `u` `[top.a, top.a[7:6]]` (override slice source); bit
    queries keep exact per-bit sources `[a[3],a[4]]`/`[a[0],a[6]]`.
  * conflict/stats from target facts for all precisions: `w`/`u` conflict
    possible (base+override overlap); driver_count/multi per field rule (two
    distinct target assignment facts; pin exact count/multi semantics in
    tests: base+override = 2 / multi_driver true if both unconditional; at
    minimum no hiding; real-conflict control preserved).
  * wire_ext `b=a` whole target fact only direct assignment source top.a
    (dc1 multi false conflict none); recursive provenance may still include
    upstream `4'b1010` at distance>1 but never as target driver/conflict fact;
    claims `b<-top.a` verified and `b<-4'b1010` transitive verified via chain;
    `a` `[4'b1010]`; whole chain `m->x->y` no false conflict from chain.
  * whole target with base assignment + explicit bit override claims: base
    source bit claim and override source claim both verified (target fact
    expansion supports bit source membership within base coverage or M2 member
    projection), wrong driver contradicted only when no fact covers it.
  * `trace.py` conflict gating by `precision=="bit"` removed; `driver_stats`
    / GraphSession/CLI/claims all consume M3; `_without_covered_bits` hiding
    override removed/replaced by target facts; rename `_legacy_driver_sets`
    / retire duplicate accounting (4c §4.7 note).
- Affected existing tests are deliberately superseded (§9 lists).

Owner boundary: query-only shared resolver/stats/conflict/claims/traversal;
no graph node/edge shape change; exact graph facts only.

Negative controls: real target conflict `x=m; x[0]=m[1]` stays possible with
both drivers; single assignment none; same-root overlap dedup controls 4a
remain; scalar extension/fill exact; whole `p` struct/packed member facts
consistent; no transitive chain node counted; claim wrong driver contradicted.

Ordering/dependency: Phase A, independent of producers except R1/R3/R5 facts
feed M3; depends R8/M5? no; must land before R3 claims/stats and R6 range lift.

### R5 — Typed port/instance CONNECTION provenance (A02 exact claim closure)

Files / lines:

- `src/sv_query/trace/core/connection_extractor.py:455-500` `_connect_output`/
  `_connect_input`/`_connect_inout` emit coarse CONNECTION edges
  (`TraceEdge(src=parent, dst=inst_port, kind=CONNECTION)` / internal edge
  `inst_port -> inst_path.port`) with no endpoints/typed provenance; constant/
  expression port connections (`_conn_expr_to_signal` in semantic connections
  or extractor) not turned into edge when RHS literal/unsupported; empty `.y()`
  yields no connection fact; `_build_port_node` `:501-525`; `_extract_port`
  `:526-572`; `_instance_port_metadata` `:574-590` (bitWidth legacy, P2-8
  census P215.3.3d).
- `bit_expansion.py:17-137`/`344-482` create untyped bit CONNECTION bridges
  (R2).
- `src/sv_query/trace/core/query/verification.py:276-334`
  `_typed_applicability_only_edge` treats any DRIVER edge with
  `typed_applicability_parent != None`, `typed_parent == None`, no
  `typed_kind` as applicability-only; `_port_typed_fallback_unknown` (both
  bit-port parents instance-scoped, side edge typed applicability-only),
  `_instance_port_typed_fallback_unknown`, `_port_typed_bit_unknown` (any
  incoming applicability-only edge on port bit). `_claim_unknown_info`
  `:346-361`, `_port_typed_unknown_claim` `:544-548`, `verify_driver`
  `:450-490`, `verify_path` `:592-625`, `verify_bit` `:698-710`.
- `src/sv_query/trace/core/builder/passes/endpoint_compiler.py:357-389`
  `_typed_parent_extra`: `typed_kind` only for LiteralRef/RepeatRef, `typed_parent`
  only class-3; direct-copy typed edge has only `typed_applicability_*`.
- `src/sv_query/trace/core/graph_builder.py:239` `EndpointBinder(mark_unsupported=True)`
  attaches `resolved_driver unsupported=missing_driver` to typed edges lacking
  driver contract.
- `src/sv_query/trace/core/semantic/connections.py` / `connection_extractor`
  connection endpoint facts; `src/sv_query/trace/core/semantic/layout_resolver.py`
  `port_layout` authority (3.3d).
- Tests pinning A02 unknown: `test_p200_01_claim_authority.py:84-180`
  (`test_a02_driver_bit_fallback_is_unknown`, session parity, consistency),
  `test_p215_4c_typed_first_query.py:681-696` F-PORT-A02-UNKNOWN; fixture
  `sim/tests/fixtures/json_contract/struct.sv` (child port `a` tied `4'd0`,
  `y()` empty, child `assign y=a`).

Current behavior (probe §2):

- `struct.sv`: internal typed edge `top.u.a[3] -> top.u.y[3]` with
  `typed_applicability_*`, no `typed_kind`, `resolved_driver.unsupported=
  missing_driver`; external tie `4'd0`/empty `.y()` unmodeled (no edges);
  fanin `top.u.y[3]=[top.u.a[3]]` exact; claim `top.u.y[3]<-top.u.a[3]` unknown
  `port_connection_unresolved`; portbus bit claim `top.u.y[3]->top.y[3]`
  unknown; path `top.a[3]->top.y[3]` verified; top-level known port control
  exact.
- Why A02 guard exists (commit `d3400658` rationale): typed applicability bit
  inside port copied internal port but external tie/CONNECTION still coarse;
  guard keyed on absence of `typed_kind`/`typed_parent`; all direct-copy typed
  edges lack `typed_kind`, so even proven internal direct copy is treated as
  applicability-only.

Target behavior:

- M4 connection producer emits typed CONNECTION provenance for every instance
  port connection:
  * signal/port/bit/range connections carry typed endpoint refs/DriverRef
    consistent with port layout authority, and typed mapping identity (parent
    signal -> instance port -> child internal port/signal) with physical
    offsets; bridge bit edges (R2) carry typed endpoints.
  * constant/literal ties (e.g. `u.a(4'd0)`) produce typed connection driver
    fact from literal bit/whole CONST to input port (or explicit
    supported/unsupported reason); empty/unconnected port connection produces
    explicit unconnected fact marker on port/connection record, not silently
    absent; interface connections use port/interface member layout authority;
    unsupported/unknown connection expressions emit explicit
    `port_connection_unresolved`/unknown provenance (no dropped edge).
  * typed internal edge provenance: `_typed_parent_extra` records
    explicit class/direct-copy contract either via typed edge provenance
    (typed_kind/direct copy flag/DriverRef endpoints attached by M5) so the
    query guard can distinguish complete typed edge from applicability-only
    fallback; no reliance on absence markers.
- Query A02 guard narrowing (M4+M5):
  * `_typed_applicability_only_edge` must mean truly applicability-only
    (edge lacks complete typed endpoint/driver provenance or its producing
    parent edge is only applicability marker without typed semantic fact);
    once M5 attaches contract + typed_kind/provenance to direct-copy typed
    child, the guard recognizes it as complete. External connection
    resolved (typed connection or explicit unconnected) -> port bit/path/
    driver claims exact where graph facts support:
    - `struct.sv` fresh: `top.u.y[3]<-top.u.a[3]` **verified**; fanin
      `top.u.y[3]` includes `top.u.a[3]` (and upstream tie `1'b0` through
      top.u.a[3] if connection fact modeled; direct target fact top.u.a[3]);
      `top.u.a[3]` driven by `1'b0` exact through connection; claim
      `top.u.y[3]<-1'b0` transitive verified; path/bit claims across known
      portbus verified where data edges exist; top-level known port control
      unchanged exact.
  * Retain unknown `port_connection_unresolved` when connection fact
    unresolved/unknown/unsupported/legacy snapshot, or port layout unknown,
    or edge truly applicability-only; both machine.unknown_kind and
    query_unknown.kind aligned; CLI/GraphSession/consistency parity.
  * `verify_connection` (claim type connection) continues MIG structural
    internal_signal check (unchanged) unless typed connection record needed
    for unknown parity; document if extended.
  * Legacy `port_connection_unresolved` tests updated only for resolved fresh
    shapes; add new unresolved negative fixture and stale snapshot control.
- Port endpoint stats `P-ENDPOINT-STATS` (3.3d residual): with typed
  connection endpoints and target driver facts, port target stats use M3
  (no stale parent/source accounting); known port stats unchanged, unknown
  explicit; add regression.

Owner boundary: connection_extractor/bit_expansion bridge/producer (M4) +
endpoint_compiler/M5 contract; query verification guard/target facts/ports
stats; snapshot legacy port guard retained; P215.5 owns snapshot/contract sync.

Negative controls: stale port snapshot/legacy_port_layout -> unknown
`legacy_snapshot_port_layout`; unknown port layout -> unknown_layout/
port_connection_unresolved, no inference; unmodeled/unsupported connection
expression -> unknown port_connection_unresolved, no false verified; missing
port -> unknown; real/whole interface port -> unknown (3.3d controls);
unrelated top-level exact controls unchanged; connection only structural
consistency check behavior unchanged except signal unknown statuses.

Ordering/dependency: Phase E, depends R2 bridge typed endpoints, R8/M5 driver
contract/ref metadata, R4 target facts; schema/version coordination with
P215.5. Blocker if connection constant/expression/interface surface proves
larger than one leaf: scheduler may split P215.4e; design card still specifies
full target/negative matrix.

### R6 — Concat-remainder empty-fanin bit→range lift

Files / lines:

- `query_provenance.py:898-928` `_missing_target_unknown/_resolve_from_base`;
  `:941-969` `resolve_target`; missing suffix returns `bit_unknown` without
  checking covering existing range/slice nodes.
- `expr_bit_mapping.py` `_expr_dst_bits_outcome` / `_expr_source_bits_outcome`
  only operate on source/dest node ids; `signal_traversal.py:521-571`
  `_direct_source_plan/_trace_direct_driver_edge`; `:796-899` `_find_drivers`.
- `assign_extractor.py:311-395` concat coarse carriers (R1); segment node
  `top.y[2:1]` width (1,0) parent None (no semantic parent/range metadata);
  `concat_layout.py:73-92` `_subexpr` returns Slice with bit_range.
- Test pinning empty: `sim/tests/unit/test_p215_3_2g_legacy_deletion.py:502-520`
  P2-7 concat remainder verify unknown; `test_p198_4_concat_layout.py:120-180`
  empty y[1]/y[2]; 3.2g R3 (`docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md:925-934`)
  assigns bit→range lift to P215.4.

Current behavior:

- `assign {y[3], y[2:0]} = {a[2:0], b}`: `top.y[1]`/`top.y[2]` `[]`
  `bit_unknown`/`bit_node_missing` despite `top.y[2:1]` carrier and source
  `top.a[1:0]`; verify claim unknown; 4c deleted legacy bit recovery, so empty
  cannot verify but answer missing.
- `assign y0,y1` wide fixture `top.y0[0]` sometimes returns coarse segment
  carrier via existing node; behavior inconsistent with missing y[1].

Target behavior:

- Primary (M1): typed concat plan materializes canonical bit nodes for
  representable concat/remainder (`y[3..0]`), so bit queries exact and claims
  exact; no range lift needed for these rows.
- M7 range-lift fallback for non-materialized covering range carriers:
  * Preconditions: missing bit query; base target declared bus known; a
    covering existing range/slice node under same declared parent has
    semantic bit_range/parent_bit_start/end covering requested physical bit and
    exact target facts (no unknown/legacy); single unique covering range; no
    overlapping ambiguous covering ranges.
  * Result: coarse range-level answer, not bit-exact: resolution token
    decision Q1 (`range_lift` proposed; alternative keep explicit unknown with
    open question), resolved_signal = covering range node, precision `bus`,
    coarse_fallback true (target/range exact facts may be bus/constant),
    drivers = exact range target facts, no query_unknown; stats exact range
    facts; profile/evidence/--bits/GraphSession share TargetOutcome.
  * Claim guard: bit-level driver/bit/path claims on lifted bit target return
    unknown `coarse_non_applicable_edge` (requested bit != exact range node
    fact; no verified/contradicted); claims explicitly about the range node
    (if resolved) use normal range exact facts; stats/consistency treat
    range-lift precision bus not bit.
  * Unknown/ambiguous/no covering range -> existing `bit_unknown` /
    `unresolved_layout` explicit unknown; no parent-bus fallback; F-MISSING-BIT
    `y[3]` with no covering segment remains bit_unknown.
- Producer side ensures coarse segment carriers carry semantic parent/range
  metadata when created from concat layout (no fabricated parent/range);
  only metadata-valid range nodes eligible; no id-suffix parsing.

Owner boundary: query target resolution/range projection (M7) + concat
producer metadata (M1); no legacy bit recovery resurrection.

Negative controls: F-MISSING-BIT no covering range -> unknown; overlapping
ambiguous segments -> unknown; legacy/layout-unknown range carrier -> unknown;
no bit claim verified/contradicted from range lift; exact bit nodes dominate
range lift; unresolved concat width -> unknown.

Ordering/dependency: Phase B after R1 typed concat plan; uses M3 range facts
(R4) and R8 range metadata; Q1 contract decision needed.

### R7 — Task-formal / no-resolved-driver producer ownership

Files / lines:

- `src/sv_query/trace/core/query/query_provenance.py:16-64` declares
  `missing_driver_contract` (`:31`), `task_formal_unmodeled` (`:32`),
  `no_resolved_driver` (`:33`) in REASON_TEXT/REASON_RANK; grep at base shows
  only definitions in this file (no producer emits them).
- `src/sv_query/trace/core/semantic/layout_resolver.py:582-596`
  `apply_subroutine_layouts`: functions only; task formal-argument/output nodes
  not modeled; task output is always call-site destination path; explicit
  residual.
- `src/sv_query/trace/core/extractors/function_extractor.py` task/function
  invocation handling; `always_extractor.py` task call flattening; probe task
  output `always_comb copy(a,y)` yields `top.a->top.y` edge with
  `resolved_driver.unsupported="function_summary"`, fanin exact, claim
  `top.y<-top.a` verified; `top.i/top.o/top.t` absent (`not_found`);
  `top.y[0]` `bit_unknown`.
- `src/sv_query/trace/core/extractors/net_decl_extractor.py:120-264` net-init
  edges: `_emit_driver_edges` creates TraceEdge with expression/source but no
  `ResolvedDriver` attach (`:220-263`); const initializer with no real signal
  (`8'hAA`) emits no edge; variable initializer `a+1` emits contractless edge
  `top.a->top.w` expr `a + 8'd1`.
- `src/sv_query/trace/core/graph_builder.py:239` `EndpointBinder(
  mark_unsupported=True)` labels all DRIVER edges without ResolvedDriver
  `unsupported="missing_driver"`, including `endpoint_compiler.apply_endpoint_edge`
  typed synthesized bit edges (which never attach ResolvedDriver).
- `src/sv_query/trace/core/query/verification.py:211-248`
  `_driver_edge_target_refs_unknown/_driver_edge_source_refs_unknown` on
  `missing_driver`: only checks source node layout authority unknown; known
  source continues -> exact/verified through missing_driver edge.
- `src/sv_query/trace/core/query/query_provenance.py:16-38` closed 21-kind
  reason table; 4c `F-DYNAMIC-REGEX`/marker-only golden no-delta for
  dynamic/function/runtime; 4c §5 residuals task-formal/no-resolved.

Current behavior (probe §2/§10):

- Task call shape `always_comb copy(a,y)`: exact graph edge a->y with
  unsupported function_summary; fanin exact/claim verified; formal names absent
  not found; `task_formal_unmodeled` never emitted; no false verified on absent
  formal names, but no explicit unknown token for task-formal semantics.
- Synthesized typed bit edges all carry `resolved_driver.unsupported=
  missing_driver` (probe typed bits top.a[0]->top.z[0]); exact queries work via
  known source node; claims verify despite missing contract; contract state
  not owned.
- Net-init const `wire [7:0] w = 8'hAA`: no edge into top.w; `top.w` fanin `[]`
  resolution exact known-empty (false absence; no query_unknown); `top.y[0]`
  no w driver.
- Net-init expression `wire [7:0] w = a+8'h1`: contractless missing_driver
  edge; whole `top.w` fanin `[top.a]` exact/claim top.w<-top.a transitive
  verified; bit `top.y[0]` unknown legacy_expression_mapping; contract missing.
- Scope contract unsupported edges: categories missing_driver 19,
  function_summary 9, dynamic_source 1, unresolved_source 1; claims m_const/
  m_bit verified despite missing_driver; runtime `$random` marker exact/no
  query_unknown preserved.

Target behavior:

- M5 producer contract ownership:
  * `endpoint_compiler.apply_endpoint_edge` attaches explicit typed
    DriverRef/endpoints/provenance (edge factory) to synthesized typed edges,
    so `EndpointBinder` no longer labels them `missing_driver`; exact facts
    remain exact; markers/typed_parent contract preserved.
  * `net_decl_extractor` emits ResolvedDriver + endpoints/DriverRef for
    supported net-init shapes through shared assign/expression contract:
    literal whole init (`wire w=8'hAA`) gets literal driver edge + typed bit
    facts (whole `top.w` driver canonical literal, bits exact `1'b0/1'b1`),
    claims exact; direct copy net-init (`wire w=a`) gets direct driver
    contract/endpoints/typed bits; expression net-init (`wire w=a+1`) gets
    expression IR/DriverRef via shared resolver; if accepted IR supports mapping
    bit facts exact where defined, otherwise explicit unknown
    `legacy_expression_mapping`/`unsupported_expression_mapping`/
    `missing_driver_contract` per shape; never a false contractless verified.
  * Contractless/missing_driver edges remaining (unsupported producers,
    synthetic stale graphs): query/verification map to explicit
    `missing_driver_contract` (target/claim unknown) instead of silently
    verifying through known source; `no_resolved_driver` used where an edge
    legitimately has no resolved driver contract and no more specific
    unsupported/marker reason applies (define deterministic mapping table in
    implementation; keep closed enum no new kinds unless review approves).
    `function_summary`/`dynamic_source`/`unresolved_source` retain existing
    4c marker/unknown behavior (function_call/dynamic_index/UNKNOWN) and
    golden marker-only rows remain byte-identical; runtime `$random` exact
    marker row unchanged.
  * Empty/no-driver existing signal (input port or truly undriven) remains
    explicit known empty control, not `no_resolved_driver`; distinguish
    "no driver edge" vs "driver edge without contract".
- Task-formal scope decision:
  * Accepted limitation: no task formal/output nodes are fabricated; task
    call always-destination path remains exact graph fact when extractor
    produces it; queries of non-existent formal names remain identity
    `not_found` (never verified). `task_formal_unmodeled` remains reserved
    for a future task-producer; 4d does not claim task-formal producer closed.
  * Reassign/blocker: task-formal/output formal-node producer modeling is
    outside 4d (new task-producer leaf or documented limitation/P215.6).
    Add negative regression pinning no fabricated formal nodes and no false
    verified; if scheduler requires 4d close producer, design review must
    expand scope/block first (open question Q4).
- Tests: net-init const/var/supported/unsupported; synthesized typed edge
  contract no missing_driver; contractless synthetic edge unknown; runtime/
  function no-delta controls; task-formal negative; no unsupported edge
  silently verified.

Owner boundary: producer contract (endpoint_compiler/net_decl_extractor/
driver_contract) + query unknown classification; task-producer deferred owner
scheduler/P215.6/new leaf; no task formal node fabrication.

Negative controls: `wire w=8'hAA` not empty; unsupported expression bit query
unknown; function/runtime golden rows unchanged; contractless claim unknown;
task formal absent not found no false verified; truly undriven input known
empty control; stale snapshot legacy guard unchanged.

Ordering/dependency: Phase D (synthesized edge contract + net-init + query
mapping), depends R8 metadata/ref completeness and R5 connection if port ties;
R1 concat may reuse literal/expression edge factory; R7 query mapping should
land before R3/R5 claims rely on complete contracts.

### R8 — Expression/per-ref DriverRef metadata completeness residual (3.3b)

Files / lines:

- `src/sv_query/trace/core/semantic/scope_resolver.py:140-146`
  `_layout_named_value` uses `_symbol_layout(sym)`; `:170-221`
  `_layout_element_select/_layout_range_select`; `:286-298` `layout` for
  `HierarchicalValue/MemberAccess/ScopedName` uses `_symbol_layout(sym)`;
  `:861-893` `_collect_leaf_metas/_resolved_ref_meta` fallback
  `RefMeta(id=ref, base_id=ref)` width/signed None; `:896-910` `resolve_expr`.
- `layout_resolver.py:359-420` `_write_ref_width/_apply_meta_to_node/
  apply_ref_layout` (also R3 collision; width None meta overwrites
  `layout_source` unknown).
- `driver_contract.py:1-145` DriverRef fields/factory/serialization
  (packed_dims roundtrip).
- `assign_extractor.py:593-663` `_ref_meta_map/_ensure_source_node`;
  `always_extractor.py:219-310` apply_ref_layout_result/always driver;
  `function_extractor.py:845-860` manual ResolvedDriver function_summary;
  `struct_layout.py:189-225` ref sync.
- `verification.py:196-261` `_ref_layout_unknown`, `_driver_edge_target_refs_unknown`,
  `_driver_edge_source_refs_unknown`, `_claim_has_unknown_driver_ref`.
- `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:432-460` residual; P215.3.2e card
  per-leaf metadata ownership (closed) / 4d split.

Current behavior (probe §2):

- Multi-ref concat/ternary/select/simple refs have per-ref widths; system/user
  casts leaf ref width present (signed leaf declaration not cast result).
- Hierarchical instance signal/port ref (`u.q`) width/signed None while node
  known (7,0); interface member `bus.data` refs/dst_ref width/signed None while
  node known (7,0); transitive claims verify through them.
- Struct member parent NamedValue `p.a` meta width None overwrites known
  packed_member layout to `layout_source unknown` (R3 probe).
- Class property ref/node None/unknown (query unknown_layout) accepted unknown;
  unknown symbols fallback RefMeta width/signed None.
- 3.3b guard narrowed to declaration-authority endpoints; known-node
  authority lets transitive claim through width-None intermediate DriverRef.

Target behavior:

- M5 shared scope/layout resolver completes per-ref metadata:
  * hierarchical instance signals/ports/members resolve via semantic
    symbol/port layout authority (3.3d layout_resolver port_layout / scope
    map) rather than missing declaredType; interface member keys use shared
    interface/port layout authority (explicit member key; no name guess);
    packed struct/union member paths use struct layout/type authority;
    expression leaves/selects/casts/ternary use semantic leaf/select result
    layout (existing RefMeta) with `packed_dims`/array_element/select correct;
    class property uses semantic class layout authority if available; truly
    unresolved symbol remains width/signed None explicit unknown.
  * `_apply_meta_to_node` preserves existing authoritative typed member/port
    layout when meta width None (never overwrite complete packed_member/port/
    array element with `layout_source unknown`); explicit unknown written only
    when no existing authority and fact unresolved; parent materialization
    must not downgrade known parents. Shared precedence table update + unit
    tests (R3/R8).
  * Query/verification incomplete ref guard: deciding/claim-relevant DriverRef
    width/signed None is incomplete; if node authority known, claim/bit query
    must return explicit unknown (`unknown_layout` or `missing_driver_contract`
    deterministic rule) instead of verifying through it; however known controls
    whose refs resolve complete remain exact (P215.3.2d/SPI/P215.4a/b/3.3b
    controls; no false unknown). Update `_ref_layout_unknown`/
    `_driver_edge_target_refs_unknown` to use shared ref completeness instead
    of node-authority short-circuit; add direct/transitive negative fixtures.
  * No width/signed guessing from node width or names; cast result signedness
    not copied to leaf declaration (document; expression-level cast handled by
    IR mapping).

Owner boundary: shared semantic scope/layout resolver + metadata writer +
verification ref guard; no new nodes; snapshot old refs None remain explicit
unknown/legacy; graph payload changes if ref metadata serialized (cache/graph
bump per §10).

Negative controls: hierarchical/interface/struct/select/cast known refs exact
(claims/controls); unresolved symbol/class property width None -> unknown, no
verified; known-node claim through incomplete synthetic ref -> unknown (update
target test); packed member explicit bit child doesn't wipe layout; port
layout authority unchanged; legacy snapshot guards unchanged.

Ordering/dependency: Phase D, before R3 metadata writer claims and R5
connection/port refs; shares M5 with R7; design must ensure 3.3b/2e/3.3c/3.3d
controls unchanged.

### R9 — Connected instance-array producer metadata (closure P2-1)

Files / lines:

- `bit_expansion.py:455-466` array_count bridge branch; `ensure_bit`
  `:388-413` width (0,0), parent bit index fields; `expand_bus_conn_bit_bridges`
  `:17-137` skips array nodes (`:42-45`) so element connections come from
  `synthesize_missing_bit_bridges` array branch / connection? Probe: element
  edges `top.u.o[i] -> top.mem[i]` created with assign_type continuous.
- `graph_builder.py:41-51` `_array_element_meta/_backfill_array_element_width`
  only backfills width `None`/`(1,0)`, not `(0,0)`; `:551-617`
  `_semantic_array_symbols/_mark_array_base/_mark_unpacked_arrays/
  _fix_array_element_widths` sets parent is_array/array_count and marks child
  `array_element`/dynamic_element; `_backfill_array_element_width` private
  helper.
- `connection_extractor.py:501-525` `_build_port_node`: `array_count` extra
  from port layout (3.3d); array port node width root packed width (31,0),
  `top.u.o[i]` element nodes created by assign/select path widths vary.
- Tests: `sim/tests/unit/test_p197_22_array_range.py:78-92`
  `test_connected_instance_array_keeps_drivers` pins `top.mem[0]` unknown_layout;
  `sim/tests/unit/test_p197_24_array_precision.py` direct-array fixture only
  (closure P2-1 notes).

Current behavior (probe §2):

- `top.mem` `(31,0)` array_count4 is_array; `top.mem[0..3]` width `(0,0)`
  parent top.mem pbs/pbe 0..3 br `[i]` array_element; `top.u.o[0]` `(31,0)`
  array_element pbs None; `top.u.o[1..3]` `(0,0)` pbs/pbe/br bit-shaped;
  element CONNECTION edges `top.u.o[i]->top.mem[i]`.
- fanin `top.mem` `[top.u.o]` exact; `top.mem[0]` `[]` `unknown_layout` (3b.2
  width mismatch child (0,0) vs root (31,0)); `top.mem[9]` `[]`
  `array_element_missing`; old exact driver `top.u.o[0]` chain lost; P197.24
  connected fixture replaced by direct array.

Target behavior:

- M4 array-element contract: bridge/connection producer creates element nodes
  with parent=array base, width/signed=declared element width (root parent
  `width`/signed: logic [31:0] mem [0:3] -> element width (31,0); packed
  multidim element flat width; scalar (0,0)), `bit_range/pbs/pbe=None`,
  `extra.array_element=True` (dynamic index marker if dynamic), array index
  identity from structural connection ordering/selection (never pbs/pbe).
  `ensure_bit` not used for array elements; separate shared helper.
  Normalize existing element node top.u.o[0] to same contract (no pbs/pbe/
  bit metadata for array elements); element edges typed CONNECTION endpoints
  with array index provenance.
- `_fix_array_element_widths` / shared producer helper uses declared root
  element width, repairs bridge-created placeholder `(0,0)` only when no
  semantic authority/declared width conflict, clears bit metadata for array
  elements, preserves semantic element width/signed; no overwrite of known
  semantic width differing from root? If element declared type differs, use
  element declaration authority; mismatch/unknown -> explicit unknown, not
  backfill guess.
- Queries: `top.mem[0]` resolution exact precision bus element; drivers via
  connection element `top.u.o[0]` and sub driver `32'h1` (exact target facts
  per M3); claims`top.mem[0]<-top.u.o[0]`/`<-32'h1` exact; whole `top.mem`
  `[top.u.o]` exact; `top.mem[9]` array_element_missing; original P197.24
  connected-instance-array CLI precision control restored (bus, coarse false,
  no unknown); P197.22 updated to exact connected element.
- Negative controls: missing element remains array_element_missing; scalar
  `logic s[0:3]` root/element `(0,0)` known scalar; packedmd `top.arr[1]`
  placeholder still unknown_layout; output-port width None element still
  unknown_layout/unknown; no fabricated elements; array count mismatch bridge
  no synthesis -> unknown.

Owner boundary: bit_expansion array bridge + graph_builder array metadata
helper/connection producer; query metadata precedence (4c) already supports
authoritative parent root; no new query fallback.

Ordering/dependency: Phase C with R2 bridge builder; changes graph node
width/metadata/edges -> cache/graph bump + fingerprint/golden delta; old
snapshots with (0,0) elements remain unknown_layout (safe explicit unknown),
not false exact.

### R10 — Packed-member fanout/Session UNKNOWN projection (closure P2-3)

Files / lines:

- `signal.py:158-177` `_resolve_fanout_target` constructs merged `target`
  with `packed_member_unknown_mapping` unknown; `:136-156`
  `trace_fanout_outcome` uses `_resolve_fanout_target` but ignores
  `target.unknown` after `early is None`, returns `QueryOutcome(tuple(main),
  _merge_unknowns(unknowns))` only recursive unknowns.
- `graph_session.py:215-266` `_query_projection/_projection_meta` uses
  outcome unknown; since fanout outcome lacks unknown Session reports
  precision from outcome_precision (bus) no query_unknown.
- `trace.py:545-552` CLI special-case sets precision unknown when
  `packed_member_has_unknown_parent_mapping(graph, meta["root"])`; emits no
  query_unknown (single authority violation).
- `compiled/compact` trace rows; `query_provenance.py` outcome/unknown dict;
  4c F-PACKED/F-TRACE-DETAILED controls.

Current behavior (probe §2):

- `p=ext(x)` function/unknown parent mapping: fanin p.a/p.b unknown
  packed_member_unknown_mapping deps [top.p]; fanout loads [top.ya]/[top.yb],
  unknown None; CLI row precision unknown via special-case, no query_unknown;
  GraphSession loads precision bus, no query_unknown; stats raw in R3 bug.

Target behavior:

- M6: `trace_fanout_outcome` propagates target-level unknown
  (`target.unknown`) into QueryOutcome and absorbs parent-derived loads; policy
  decision: for target-level packed-member unknown return exact-only empty
  nodes + unknown (mirroring `trace_fanin_outcome` early unknown at
  `signal.py:271-276`), because parent mapping completeness is unresolved and
  cannot guarantee exact fanout; direct graph edges remain inspectable via
  graph edges. (Alternative "keep direct exact loads with unknown precision"
  is explicitly rejected unless design review selects it, Q2; if selected,
  must still emit query_unknown + Session parity and document exact-only
  direct loads policy.)
- CLI `trace.py` packed-member special-case deleted; precision/unknown from
  outcome; compact includes query_unknown; profile counts/unknown from outcome;
  GraphSession drivers/loads same resolution/precision/query_unknown as CLI;
  evidence/consistency consume outcome.
- Positive exact packed-member fanout control (`top.s.f -> top.o`) stays
  exact/no unknown; unknown parent bit child parity; no false verified/
  contradicted; golden marker rows no-delta.

Owner boundary: query outcome/fanout/Session/CLI projection; no producer;
cache/graph unchanged; query_sha changes.

Ordering/dependency: Phase A, can land with R3 stats/projection; depends R3
outcome target unknown semantics (M6 shared).

### R11 — Latent `_legacy_element_pred` refactor note (closure P2-4)

Files / lines:

- `query_provenance.py:238-253` `_legacy_element_node/_legacy_element_pred`;
  `:315-338` `_LEGACY_CHECKS/evaluate_legacy_unknown`; production callers grep
  `evaluate_legacy_unknown(` pass `ref=None` (all sites in query_provenance.py
  390/399/497/628/988, verification.py 350/355, session_ops via resolver).
  `569d6e06` replaced original per-candidate `continue` on
  `layout_source=="semantic"` with `_legacy_element_node` + unconditional
  `ref.select` check in same loop iteration.

Current behavior: semantic element node + `ref.select` returns True
(probe: `_legacy_element_pred` True and evaluate returns
`legacy_snapshot_element_layout`); pre-refactor helper returned false; no
production caller passes ref today (latent API trap/refactor non-preservation).

Target behavior: restore original per-candidate skip semantics: iterate
candidates `(node_id, ref.id)`; for candidate node with semantic
`layout_source=="semantic"` skip that candidate's ref.select check
(`continue`); evaluate `_legacy_element_node` and ref.select only for
non-semantic/missing candidates; if all candidates semantic -> False. Add unit
tests for semantic node + ref.select -> None/False; non-semantic node/ref
select -> legacy; semantic node + unrelated ref? skip candidate per original
behavior; no fresh behavior change; legacy snapshot flags/reasons unchanged.

Owner boundary: query_provenance cleanup; no graph/cache/snapshot impact.

Ordering/dependency: Phase A (small independent fix), no dependency; can land
first with regression.

## 6. Deletion/change strategy and sequencing

### 6.1 What changes and what remains

```text
Producers to change/add (one authoritative mechanism each):
  M1 concat: concat_layout (shared plan) + assign_extractor concat handling +
      expression_ir targets/attach + endpoint_compiler typed concat
      materialization/edge factory (reuse literal/repeat producer).
      Remove/replace old safe-layout intermediate segment pairing and
      unreachable leaf-zip; no second concat parser.
  M2 metadata precedence/member projection: scope_resolver/layout_resolver
      (complete member/hier/interface metadata; no unknown overwrite of
      authoritative member/port); query member/range projection module/API
      shared by traversal/stats/claims/target facts.
  M3 target driver-fact resolver: new shared query module/API (e.g.
      query_provenance TargetDriverFacts or query/target_facts.py imported by
      query_provenance) consumed by signal_traversal, trace_common driver_stats,
      condition_analysis conflict, verification claims, session/CLI; retire
      `_without_covered_bits` override-hiding and duplicate whole-target
      accounting; rename/document `_legacy_driver_sets` residual per 4c.
  M4 bridge/connection/array producer: bit_expansion bridge builder (slice
      metadata, physical LSB mapping, typed endpoints), array element helper;
      connection_extractor typed connection endpoints/facts (signal/const/
      expression/unconnected/interface); no legacy DRIVER producer; keep
      CONNECTION-only bridge semantics and SVQ_BIT_BRIDGE narrowing.
  M5 driver contract/per-ref metadata: endpoint_compiler/typed edge factory
      attaches DriverRef/endpoints/markers; net_decl_extractor uses shared
      contract; scope_resolver per-ref metadata completeness; query incomplete-
      ref guard; resolved_driver/missing_driver state mapping.
  M6 outcome projection: signal fanout unknown propagation; remove trace.py
      packed-member special-case; GraphSession/compact/profile/evidence/consistency
      consume QueryOutcome.
  M7 range-lift projection in target resolution/target facts (after M1/M3);
      new resolution decision Q1 if approved; no legacy bit recovery.
  M8 predicate fix: _legacy_element_pred per-candidate semantic skip.

Consumers to update:
  query_provenance (TargetOutcome/QueryOutcome/reason mapping/range lift),
  signal_traversal, signal, expr_bit_mapping, bit_drivers, verification,
  session_ops, consistency, load, covergroup, trace_common, trace, trace_profile,
  trace_evidence, _bit_args, paths, dataflow, constraints, covergroups,
  frontier, cli/core/locate/graph, GraphSession, session/_session_ops,
  unified_tracer, _registry/capabilities, snapshot_manager/graph models
  (metadata/markers if additive), cache/build_identity (only on graph payload
  change), tools/graph_fingerprint_baseline (only recapture with delta),
  tests enumerated §9.

What must remain:
  - 4c shared QueryOutcome/QueryUnknown/TargetOutcome authority, closed reason
    rank/merge, exact-only lists, UNKNOWN-first claims, legacy 5-flag guards,
    A02 token `port_connection_unresolved` for unresolved cases, marker-only
    dynamic/function/runtime golden behavior, no snapshot v2.
  - single synthesized DRIVER bit producer (`typed_applicability` over
    endpoint_compiler) from 3.2f/3.2g; no legacy bit_expansion DRIVER
    resurrection; CONNECTION bridges stay CONNECTION.
  - exact controls of 4c/4b/4a/3.2d/3.2e/3.2f/3.2g/3.3a-d (direct copy,
    fills/truncation/nonzero LSB, literal/repeat, conditional branches,
    declarations/placeholders/array elements/packed members/parented slices,
    generate scopes, dynamic/function/runtime marker rows, A02 unresolved stale
    controls, consistency/--bits unknown shapes).
  - P215.5 snapshot v2/contract sync/golden; P215.6 full canonical/GPGPU.
```

### 6.2 Sequencing (executable gates, incremental series)

```text
Step 0 (before code, design gate):
  Freeze f3d3a327; write per-row baseline probes in test plan; independent
  design review of this card (P0/P1 closed) BEFORE implementation.
  Gate: design review READY (P0/P1=0) + scheduler confirms scope/split Q1-Q6.

Phase A (query/outcome/target-fact/cleanup; no graph shape):
  A1 R11 _legacy_element_pred semantic skip + unit regression.
  A2 R4 M3 target driver-fact resolver; wire trace/stats/conflict/claims/
     GraphSession; supersede whole override/whole chain residual rows; keep
     exact conflict/same-root controls.
  A3 R3 M2/M3 member/range projection + metadata writer preservation +
     nested whole member depth/stats/claims; raw driver_stats target unknown;
     remove trace.py packed-member special-case; R10 fanout/Session UNKNOWN
     projection parity (unless M6 split review).
  Gate: new Phase A tests + affected 4c/4b/4a/3.3/2e/3.2*/json tests; no graph
  fingerprint change; query_sha only; static gates. Full canonical not run.

Phase B (typed concat producer + range lift):
  B1 M1 concat plan materialization for RHS/LHS/literals/struct destinations
     through shared literal/edge factory; update assign/expression_ir/
     endpoint_compiler consumers; exact concat claims + struct member literal
     facts; remove old coarse-safe segment path only after typed replacement
     (keep explicit coarse carriers for refused shapes/metadata).
  B2 R6 M7 covering range lift (if Q1 approved) or explicit unknown policy;
     concat-remainder exact/coarse tests.
  Gate: F-CONCAT-* / F-REMAINDER / struct member / controls; graph delta
  enumerated; decide cache/graph bump + fingerprint recapture in same commit
  batch (or keep producer behind no-cross-shape? no runtime switch; actual
  payload change requires bump); static gates.

Phase C (bridge + array producer):
  C1 R2 M4 bridge node metadata + physical LSB/offset mapping + typed
     CONNECTION endpoints for bus/slice bridges; keep pure-bus explicit unknown
     unless R5 typed plan.
  C2 R9 array element producer contract in bridge/array pass; update P197.22/
     P197.24 controls; exact connected array + negative missing/scalar/packedmd.
  Gate: F-BRIDGE-* / F-ARRAY-* + A2/oracle regressions; graph payload change ->
  version/fingerprint delta; static gates.

Phase D (driver contract + per-ref metadata):
  D1 R8 M5 scope/layout per-ref metadata completion (hier/interface/struct/
     class/expression); `_apply_meta_to_node` precedence; query incomplete-ref
     guard; 3.3b/2e controls unchanged except explicit unknown negative.
  D2 R7 M5 synthesized typed edge contract (no missing_driver label);
     net-init supported const/direct/expression contract + query unknown
     mapping for contractless/unsupported; task-formal negative pin; marker
     golden rows no-delta.
  Gate: F-DRIVERREF-* / F-NET-INIT / F-TASK-FORMAL-NEG / contract controls;
  graph payload change (edge extra/DriverRef/net-init edges) -> version/
  fingerprint delta; static gates.

Phase E (port/instance CONNECTION provenance + A02 closure):
  E1 M4 typed connection producer: signal/constant/expression/unconnected/
     interface port connection facts, typed endpoints, connection element
     mapping; port endpoint stats via M3; integrate R2 bridge endpoints.
  E2 A02 guard narrowing + query claims/bit/path exact on resolved fresh
     connections; retain unknown unresolved/stale; update A02 resolved tests,
     add unresolved negative/parity.
  Gate: F-PORT-* / A02 / conn unknown / portbus / GraphSession consistency /
  golden no unauthorized delta; graph payload change -> version/fingerprint
  delta; coordinate P215.5 docs/contract sync; static gates.

Step final (before closure review):
  Re-run affected targeted tests + all static gates; freeze tree; independent
  WIP review -> closure review (P0/P1 closed); scheduler updates PLAN/
  CURRENT_TODO/CLAIMS/INDEX (design/implementation worker does not).
  Full canonical remains P215.6.
```

Rollback/regression controls:

```text
R1 Phase-local batches; each phase independently revertable to previous
   closed tree; no runtime/env switch selects producer/semantics.
R2 Freeze 4c exact controls + 4a/4b/3.2*/3.3* controls as positive baselines;
   each intentionally superseded row enumerated in §7/§9 with before-fail
   proof, never silent golden/skip.
R3 Every changed matrix row must fail at f3d3a327 (non-vacuity) or be a
   positive/negative control; record pre-fix results.
R4 No deletion of coarse carriers until typed replacement exists and explicit
   unknown handles refused shapes; no fallback resurrection.
R5 Producer changes enumerated with per-field graph delta before fingerprint
   recapture; no golden refresh; snapshot 1.0; no v2.
R6 Conservative deps never enter exact drivers/loads/stats; unknown projection
   parity CLI/GraphSession/profile/compact/evidence/consistency/--bits.
R7 Any newly discovered producer/target fact need outside 4d -> explicit
   residual/split, not call-site guess.
```

Root-cause proof obligations:

```text
P1 grep/code inventory: one concat plan/materializer; one member/range
   projection; one target driver-fact resolver; one bridge/connection builder;
   one per-ref metadata authority; no duplicate fallback/name/width guess; no
   query compile_graph/virtual nodes/legacy DRIVER producer.
P2 every returned id exists in graph; no fabricated bit/element/formal nodes;
   no conservative deps in exact lists.
P3 all §7 rows match expected exact/range-lift/UNKNOWN fields across CLI,
   compact, GraphSession, profile, evidence, consistency, --bits/paths/
   dataflow/impact; claims match target/outcome UNKNOWN guard.
P4 exact 4c/4b/4a/3.2*/3.3* positive controls unchanged unless explicitly
   superseded row; no false unknown on known controls.
P5 unknown/legacy/unresolved/ambiguous/overlap negative controls remain
   explicit UNKNOWN with deterministic kind/reason; no false verified or
   contradicted.
P6 cache/graph/snapshot: only actual graph payload changes bump versions;
   fingerprint delta enumerated; snapshot 1.0; old snapshots explicit unknown
   not false exact; golden marker rows byte-identical.
P7 targeted tests + static gates pass; full canonical deferred P215.6.
```

## 7. Variant matrix (executable fixture ideas; Before at `f3d3a327`, After P215.4d)

`Before` is observed from §2/current tests. Each changed row must fail at
`f3d3a327`; controls must remain exact. Exact extra JSON fields follow P215.4c
§3.6/§3.7 unless noted (Q1 range lift token). `DC` = driver_count, `MD` =
multi_driver, `CF` = driver_conflict.

| ID | RTL / setup / query | Before | Expected after | Control / negative assertions |
|---|---|---|---|---|
| F-CONCAT-RHS-LITERAL | `logic [3:0] c; logic [15:8] h; assign h={c,4'hA};` fanin h[8],h[11],h[12],h[15], whole h, claims; direct `logic [11:0] d; assign d=12'hA5B;` d[11] control | h[8]/[11] `[]` bit_unknown; h[12]/[15] `[]` bit_unknown; whole h `[top.c]`; claims unknown; d[11] exact `1'b1` verified | h[8]=`1'b0`, h[11]=`1'b1`, h[12]=`top.c[0]`, h[15]=`top.c[3]` exact bit precision, DC1 CF none, no query_unknown; claims exact verified/contradicted; whole h facts include top.c + literal 4'hA; d[11] unchanged exact/verified | direct literal control unchanged; wrong literal claim contradicted; no fabricated ids outside graph |
| F-CONCAT-LHS-REMAINDER | `assign {y[3],y[2:0]}={a[2:0],b};` fanin y[3],y[2],y[1],y[0], whole y, claims; negative width mismatch/dynamic concat | y[3]=a[2], y[0]=b exact; y[1]/[2] `[]` bit_unknown; no canonical y[1]/[2] nodes; verify unknown | y[3]=a[2], y[2]=a[1], y[1]=a[0], y[0]=b exact bits; whole y target facts; correct claims verified/wrong contradicted; no segment-only parent-None nodes needed | unknown/mismatch concat remains explicit unknown; no fabricated bits; direct explicit bit-select controls unchanged |
| F-CONCAT-STRUCT-MEMBER | `t_t p; assign p={x,8'h00}; assign ya=p.a; yb=p.b;` fanin/claim/stats p, p.a, p.b, p.b[0], p.b[1] | p.a `[top.x]` exact; p.b `[]` exact bus DC0, claim p.b<-x contradicted, p.b[0]/[1] bit_unknown; p whole missing literal | p.a exact x segment; p.b exact literal `8'h00`/bits `1'b0` exact, DC1 CF none stats consistent, p.b[0]=`1'b0` verified; whole p includes top.x + literal; p.b<-top.x still contradicted; p.b<-literal verified | literal member precise; no virtual/absent ids; nonparticipating claim stays contradicted; negative p.b<-wrong driver contradicted |
| F-BRIDGE-SLICE | `sub u_sub(.y(y[7:4]))` with sub bits `assign y[i]=~a[i]`; fanin top.y[4]/[7], whole top.y, claims; local u_sub.y[0] control | top.y[4]/[7]/whole `[]` `unknown_layout`; local u_sub.y[0] exact `[a0,u_sub.a0]` DC1 CF none | top.y[4] exact chain `[u_sub.a[0], top.a[0], top.b?]` (exact graph source set; pin exact ids per fixture), resolution exact precision bit/bit? (bit), no query_unknown; node width (0,0) parent top.y pbs/pbe 4/7 br [4]/[7]; claim top.y[4]<-u_sub.y[0]/u_sub.a[0] verified; local control unchanged | placeholder range `top.y[7:4]` not emitted as exact bit if no metadata; wrong bit claim contradicted; no dc=0/false conflict; no BIT_SELECT pollution for top.y[3] |
| F-BRIDGE-BUS-LSB | nonzero-LSB/ascending bus bridge `logic [7:0] a; logic [15:8] b;` `sub u(.a(a), .y(b))` or `.y(y[15:12])`; fanin b[8]/b[15]/whole b | current mapping raw 0..w-1 / mode one unknown; bit queries bit_unknown/unknown_layout | physical declared indices b[8]<-a[0] etc by declared LSB/positional offset; node metadata parent/pbs/pbe/br exact; claims exact; whole b target facts exact; slice offset mapping uses declared ranges | width mismatch/unknown width -> no bridge node, explicit unknown; ascending range mapping declared layout; control same-LSB bit bridge exact |
| F-BRIDGE-NEG | pure bus `sub u(.a(a), .y(y))` mode one; unknown-width bus; mismatched slice width | top.y[3]/top.u.y[3] bit_unknown; whole exact | keep no fabricated bit nodes; bit queries explicit bit_unknown/unresolved_layout; no parent-bus fallback; if R5 typed connection plan materializes exact known connection, route via typed plan not legacy guess (pin whichever applies; negative unknown remains for unsupported/unknown) | no fabricated nodes; exact whole bus control; legacy snapshot flags unknown |
| F-PACKED-MEMBER-BITCHILD | `p={x,8'h00}; assign p.a[0]=y;` fanin p, p.a, p.a[0], p.b; claims/stats | p.a extra layout_source unknown -> p.a and p unknown_layout; p.a[0] `[top.y]` only; p whole default `[top.x,top.y]`+unknown | p.a remains known member bus; p.a[0] exact drivers top.y + parent base top.x[0] (per overlap/participation), stats/conflict consistent; p whole known drivers include base/literal/override; claims top.y and x[0] verified; no unknown_layout wipe | unknown parent mapping child still unknown claims; p.b literal control; no layout overwrite; wrong driver contradicted |
| F-PACKED-MEMBER-NESTED-WHOLE | nested `s.i.f=d`, fanin s, s.i, s.i.f depth1/default stats/claims | s.i/s depth1 `[]` vs default `[top.d]`; stats 0; claim s.i<-d contradicted; s.i.f exact | depth1/default direct target facts consistent for whole member `s.i`/`s` (`[top.d]` exact direct fact, precision bus, stats count consistent, CF none), claims verified; `s.i.f` exact bus unchanged; no child/claim mismatch | partial member/undriven bit negative (e.g. only s.i.g driven -> s.i/s facts only g source or partial explicit semantics pinned; no fabricated absent driver); internal packedmd arr[1] unknown_layout control |
| F-PACKED-UNKNOWN-STATS | `p=ext(x)` function/unknown parent mapping; queries p.a,p.b, claim; raw `driver_stats_outcome(graph,sig)` and CLI stats | fanin unknown packed_member_unknown_mapping; raw stats count1/2 no unknown; CLI conflict? unknown via outcome maybe; claims unknown | fanin unknown packed_member_unknown_mapping; raw/outcome stats both exact-subset counts with unknown (conflict unknown); precision unknown; no exact deps; claims unknown; CLI/compact/GraphSession/profile parity | exact member controls no unknown; marker-only function golden no query_unknown? (function call marker row unchanged); no conservative ids counted |
| F-PACKED-FANOUT-PARITY | same fixture fanout p.a/p.b, GraphSession loads/drivers, CLI compact/profile | fanin unknown; fanout loads `[ya]/[yb]` unknown absent; CLI precision unknown no query_unknown; GraphSession precision bus no query_unknown | fanout outcome carries target unknown `packed_member_unknown_mapping`; policy Q2 (proposed) exact-only empty loads + precision unknown + query_unknown; CLI/compact/GraphSession/profile agree; fanin/fanout parity; exact member fanout control `s.f->o` exact no unknown | no false verified/contradicted; exact direct graph edge still inspectable; no marker-only query_unknown on golden rows |
| F-WHOLE-OVERRIDE | `w=a; w[3]=a[4];` fanin whole w depth1/default, w[3], stats/conflict, claims w<-a[4], w<-a[3], w<-a[0] | whole depth1 `[top.a]`, default `[top.a,top.a[3]]` CF possible hides a[4]; w[3] `[a3,a4]` CF possible; claim w<-a[4] transitive contradicted | whole w target facts include base `top.a` + explicit override `top.a[4]` (pin canonical order), CF possible, DC/MD consistent (base+override distinct target assignments; no hidden override); depth1/default target fact parity; claim w<-a[4] verified, w<-a[3] verified via base coverage, wrong driver contradicted; w[3] unchanged `[a3,a4]` | single-assignment none; real conflict control; no base-derived a[3] as separate whole driver duplicate; no fabricated nodes |
| F-WHOLE-SLICE-OVERRIDE | `u=a; u[1:0]=a[7:6];` whole u, u[1:0], u[0], claims/stats | whole u `[top.a]` hides override; u[0] `[a0,a6]`; u[1:0] `[a7:6]` | whole u target facts include base top.a + override top.a[7:6] (or exact override source fact), CF possible; claim u<-a[7:6]/u<-a[6] verified; bit u[0] unchanged `[a0,a6]`; slice exact | wrong driver contradicted; single assignment none; overlap condition controls |
| F-WHOLE-CHAIN | `a=4'b1010; b=a;` whole a,b depth1/default stats/conflict/claims; `m=4'hA;x=m;y=x;` | whole b default `[4'b1010,top.a]` CF possible DC1 MD false; depth1 `[top.a]`; claim b<-4'b1010 transitive verified; chain y `[const,m,x]` | whole b target driver fact `top.a` DC1 MD false CF none; recursive provenance may show 4'b1010 at distance>1 but not target driver/conflict; claim b<-top.a verified, b<-4'b1010 transitive verified; chain no false CF; whole a `[4'b1010]` | real chain conflict `x=m;x[0]=m[1]` stays CF possible; depth1 exact; bit `y[0]` 4b control `[1'b0,m0,x0]` dc1 CF none |
| F-CONFLICT-CONTROL | `m=a; x=m; x[0]=m[1];` x[0] fanin/stats/conflict; `y=a; y[12]=c;` etc | real conflict possible preserved | unchanged CF possible, both drivers/claims; no target-fact regression | 4a/4b exact controls unchanged; no hidden conflict |
| F-CONCAT-REMAINDER-LIFT | fixture where typed concat refused but covering range node `top.y[2:1]` exists with exact range fact (e.g. `assign {y[3],y[2:0]}={a[3],a[2:0]}` variant / old P2-7); query y[1], y[2] | `y[1]/[2]` `[]` bit_unknown; verify unknown | if typed concat materializes -> exact bit (F-CONCAT-LHS-REMAINDER); else covering range fact -> coarse range answer per Q1 (`range_lift` token proposed): resolved range node, precision bus, coarse_fallback true, exact range drivers, no query_unknown; claims on bit unknown `coarse_non_applicable_edge`; stats range facts | F-MISSING-BIT `y[3]` no covering range stays bit_unknown; ambiguous overlap -> unknown; legacy/unknown range carrier -> unknown; no bit claim verified from range lift |
| F-RANGE-LIFT-NEG | missing bit with no covering segment; two overlapping range carriers; range carrier unknown layout | currently bit_unknown (no fallback) | all explicit UNKNOWN (`bit_unknown`/`unresolved_layout`), drivers [], no fabricated nodes; no parent-bus fallback | exact bit control unchanged |
| F-PORT-A02-FRESH | `struct.sv` CLI+GraphSession claim top.u.y[3]<-top.u.a[3]; portbus bit/driver/path claims; top-level port control | claim unknown `port_connection_unresolved`; internal edge missing_driver | fresh resolved connection + typed contract: claim verified; fanin y[3] includes exact internal/tie facts (pin exact [top.u.a[3],1'b0 transitive depending depth]); bit/path claims exact where data edges; port endpoint stats via M3; top-level control unchanged; machine no unknown | unresolved fixture below still unknown; wrong port claim contradicted only when exact connection facts prove absence; stale port snapshot unknown |
| F-PORT-CONN-UNRESOLVED-NEG | unknown/unmodeled port connection expression, unknown port layout, stale legacy_port snapshot, truly applicability-only edge | unknown `port_connection_unresolved` | remains explicit UNKNOWN `port_connection_unresolved` with query_unknown, precision unknown, drivers [] exact-only, CLI/session/consistency parity; no false verified; machine.unknown_kind == query_unknown.kind | fresh resolved control exact; unrelated exact control |
| F-PORT-CONST-TIE | `sub u(.a(4'd0), .y())`; fanin top.u.a[3]/top.u.y[3], claims y<-a[3], y<-1'b0, whole port; unconnected y fact | top.u.a[3] `[]` (constant tie unmodeled); y[3] `[u.a3]`; claim y<-a3 unknown | top.u.a[3] driven by `1'b0` exact through typed connection/constant fact; y[3] includes internal a[3] + tie transitive; claims y<-a3 verified, y<-1'b0 transitive verified; unconnected y explicit known fact no fabricated edge; whole port facts exact | missing/unknown tie shape remains unknown; no false path across unconnected; no fabricated node |
| F-ARRAY-CONNECTED | `sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; top(output logic [31:0] mem[0:3]); sub u(.o(mem));` fanin mem, mem[0], mem[9], claims; CLI precision | mem[0] node width (0,0) parent pbs0 br[0] -> `[]` unknown_layout; whole mem `[u.o]`; mem[9] array_element_missing; P197.22 pins unknown; P197.24 direct fixture only | mem[0] element node width (31,0) parent top.mem pbs/pbe/br None extra array_element; u.o[0..3] same contract; mem[0] exact element bus precision bus coarse false drivers connection/32'h1 exact, claim mem[0]<-u.o[0]/<-32'h1 verified; whole mem `[u.o]`; mem[9] array_element_missing; P197.22/24 updated/restored connected CLI control | scalar array root/elements (0,0) exact; packedmd arr[1] placeholder unknown_layout; output-port width None unknown; no fabricated elements; array count mismatch -> explicit unknown |
| F-ARRAY-NEG | missing element `mem[9]`, scalar array, packedmd internal `arr[1]`, output-port packedmd width None, array_count mismatch bridge | existing explicit unknown/missing reasons | unchanged explicit UNKNOWN/missing taxonomy; no parent-bus fallback; no `(0,0)`/pbs-as-bit mismatch promoted; exact scalar array control | exact scalar element control if supported; missing remains array_element_missing |
| F-DRIVERREF-META | hierarchical `assign y=u.q`, interface `bus.data`, struct member/select/cast/ternary refs; claims/queries | hier/interface refs width/signed None while node known; transitive claims verified only via node authority; struct explicit-bit-child wipes parent layout | DriverRef refs/dst_ref complete width/signed/select/packed_dims for hier/interface/struct/select/expr leaves; known controls exact/verified; claims exact; p.a explicit child keeps layout; external port/interface/class unresolved still unknown | unresolved symbol/class property ref None -> claim unknown, never verified; no width guessing from node/name; 3.3b/2e controls unchanged |
| F-DRIVERREF-INCOMPLETE-NEG | synthetic/fresh shape with DriverRef width/signed None deciding ref on known node (or unresolved class property) | claim may verify through width-None intermediate/none; node authority fallback | explicit UNKNOWN (`unknown_layout`/`missing_driver_contract`) for claims/bit queries through incomplete ref; no verified/contradicted; resolution identity preserved; CLI/session parity | complete refs exact control; stale legacy flags unknown; no false unknown for known complete refs |
| F-DRIVER-CONTRACT-TYPED | synthesized typed bit edges from endpoint_compiler/typed_applicability e.g. `assign z=a[3:0]`/port direct; inspect edge contract + claims | typed bit edges `resolved_driver.unsupported=missing_driver`; claims exact via known source; missing_driver label unowned | typed bit edges carry explicit ResolvedDriver/DriverRef/endpoints/provenance; no missing_driver label; claims exact; contract consistent; scope_contract unsupported census re-enumerated with remaining reasons owned | contractless synthetic edge negative -> `missing_driver_contract` unknown; marker-only runtime/function golden rows unchanged |
| F-NET-INIT | const init `wire [7:0] w=8'hAA; assign y=w;` and expr init `wire [7:0] w=a+8'h1;` queries whole/bit/claims; unsupported net-init | const: top.w `[]` exact known-empty false absence; expr: contractless edge top.a->top.w missing_driver, whole `[top.a]` verified, bit unknown legacy_expression_mapping | const: whole top.w canonical literal `8'hAA` driver exact, bits w[i]=1'b0/1'b1 exact, y/bit claims exact; expr: contract/IR/DriverRef via shared resolver; supported bit mapping exact or explicit unknown `legacy_expression_mapping`/`unsupported`/`missing_driver_contract`; no false empty/verified; task call destination child exact | truly undriven input known empty control; runtime/function marker golden no-delta; contractless edge unknown negative |
| F-TASK-FORMAL-NEG | `task automatic copy(input [7:0] i, output logic [7:0] o); o=i; endtask always_comb copy(a,y);`; queries top.i/top.o/top.t/y/y[0]; claims | top.i/o/t not_found; y exact `[top.a]` verified; y[0] bit_unknown; no `task_formal_unmodeled` emitted | documented limitation: no fabricated formal nodes; absent formal queries identity not_found (never verified); call-site destination exact fact preserved (or explicit unknown if producer cannot prove); `task_formal_unmodeled` reserved/unproduced documented; negative tests pin; no false exact | no formal node allocation; claim wrong/absent not verified; golden always-destination control unchanged |
| F-LEGACY-PRED | unit: legacy_element_layout=True; semantic element node + ref.select; non-semantic node/ref.select; evaluation via evaluate_legacy_unknown | semantic node + ref.select returns legacy_snapshot_element_layout (latent bug) | semantic candidate skipped -> None/False; non-semantic legacy element/ref.select -> legacy_snapshot_element_layout; fresh flags false unchanged; production ref=None behavior unchanged | unit regression + no other legacy flag drift; graph/query behavior unchanged |
| F-4C-CONTROLS | 4c exact/unknown control suite (F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN, F-VIRTUAL-NODE, F-PACKEDMD-PRECISION, F-PACKED-MEMBER, F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS, F-LEGACY-SNAPSHOT-UNKNOWN, F-STATS-UNKNOWN, F-EXACT-EMPTY-VS-UNKNOWN, F-PROFILE-PARITY, F-BITS-ARGS, F-NAME-NONBIT, F-ARRAY-MISSING, F-DYNAMIC-REGEX, F-BIT-HINT-ELEMENT, F-CONFIDENCE-UNKNOWN, F-TRACE-DETAILED-UNKNOWN, F-EVIDENCE-UNKNOWN, F-CONSISTENCY-UNKNOWN, F-UNKNOWN-CLAIM-NEG) | all 4c pinned behavior; specific rows explicitly superseded by §7 (F-CONCAT-UNKNOWN, F-VIRTUAL-NODE p.b[0], F-PORT-A02-UNKNOWN, F-WHOLE-BUS-RESIDUALS, P197.22) updated with rationale | all non-superseded controls unchanged; superseded rows updated deliberately with before-fail proof; no golden refresh/skip; dynamic/function/runtime marker golden byte-identical | N1-N6 controls; static inventory |

## 8. Consumer inventory

```text
Producers / graph:
  trace/core/extractors/assign_extractor.py       concat layout handling, LHS/RHS,
                                                  selected destination meta, ref map
  trace/core/extractors/always_extractor.py       always driver contract/apply_ref_layout
  trace/core/extractors/net_decl_extractor.py     net-init edges/contract
  trace/core/extractors/function_extractor.py     task/function driver contract
  trace/core/extractors/_common.py                signal/literal/select helpers
  trace/core/builder/passes/expression_ir.py      assignment IR/targets/attach
  trace/core/builder/passes/endpoint_compiler.py  typed plan/refusals/edge factory
  trace/core/builder/passes/typed_applicability.py sole synthesized DRIVER producer
  trace/core/builder/passes/struct_layout.py      packed member layout/ref sync
  trace/core/builder/passes/bit_expansion.py      bridge/structural/array bridge
  trace/core/concat_layout.py                     shared concat flatten/pair/slice
  trace/core/connection_extractor.py              connection edges/port nodes/array count
  trace/core/semantic/connections.py              connection expression parsing
  trace/core/semantic/scope_resolver.py           per-leaf RefMeta/expr layout
  trace/core/semantic/layout_resolver.py          declaration/port/member layout,
                                                  apply_ref_layout precedence
  trace/core/semantic/driver_contract.py          DriverRef/ResolvedDriver contract
  trace/core/semantic/endpoint_binder.py          endpoint writer/binding stats
  trace/core/semantic/exprs_drivers.py            packed member tree/symbol layouts
  trace/core/graph_builder.py                     pipeline/array element fixing/
                                                  endpoint bind mark_unsupported
  trace/core/graph/models.py, snapshot_manager.py graph/snapshot markers
  trace/core/cache/ast_cache.py, build_identity.py version bump only on payload delta
Query core:
  trace/core/query/query_provenance.py            TargetOutcome/QueryOutcome/
                                                  metadata precedence/target facts/
                                                  range lift/legacy pred
  trace/core/query/signal_traversal.py            traversal/depth1/recursive/member/
                                                  bridge/connection handling
  trace/core/query/signal.py                      outcome APIs/fanout target unknown
  trace/core/query/expr_bit_mapping.py            IR bit mapping/member participation/
                                                  unknown parent mapping
  trace/core/query/bit_drivers.py                 candidate resolution/coverage
  trace/core/query/verification.py                claims/A02/ref guard/connection/path/bit
  trace/core/query/session_ops.py                 session target/consistency/verify
  trace/core/query/consistency.py                 reciprocity/bit mapping/unknown
  trace/core/query/load.py, covergroup.py, frontier.py structural consumers
CLI / projections:
  cli/core/semantic/trace.py                      trace facts/rows/stats/compact/impact
  cli/core/semantic/trace_common.py               precision/stats/conflict/signal resolve
  cli/core/semantic/condition_analysis.py         conflict facts/analysis
  cli/core/semantic/trace_profile.py              profile/bit meta/counts
  cli/core/semantic/trace_evidence.py             evidence unknown rows
  cli/core/semantic/verify.py                     claims/consistency statuses
  cli/core/semantic/_bit_args.py, _bit_hints.py   --bits endpoint/unknown/hints
  cli/core/semantic/paths.py, dataflow.py, impact cli/core/semantic/trace.py
                                                  unknown/range-lift projections
  cli/core/semantic/constraints.py, covergroups.py, frontier.py, locate/graph.py
                                                  resolve_signal/outcome consumers
  cli/_registry.py                                JSON contract/token/field updates
                                                  (if Q1/new fields approved)
Session / API:
  graph_session.py                                drivers/loads/claims/consistency parity
  session.py, _session_ops.py                     facade parity
  trace/unified_tracer.py                         outcome delegation/range lift
Contracts/docs (implementation updates only where behavior changes; no design
edits to PLAN/CURRENT_TODO/CLAIMS/INDEX):
  SEMANTIC_CONTRACTS, GRAPH_ENDPOINT_ARCHITECTURE, JSON contract docs,
  CAPABILITIES_GENERATED, SNAPSHOT_SURFACE, CACHE_CONTRACT,
  P215_4_QUERY_PROVENANCE, P215_4B_RESIDUALS, P215_4C_TYPED_FIRST_QUERY,
  P215_3_2E/F/G, P215_3_3A-D linkage; P215.5 contract sync.
Tests / baselines:
  new test_p215_4d_typed_first_query_exactness.py (+ phase files if split);
  adapted 4a/4b/4c, P197.22/24, P200.01, P198.4/11, P215_3_2*/3_3*/2e tests;
  json contract/compact/golden/fingerprint tests; tools/graph_fingerprint_baseline
  only with enumerated delta; full list §9.
```

## 9. Test plan (required stage gate; full canonical deferred to P215.6)

```text
New tests:
  sim/tests/unit/test_p215_4d_typed_first_query_exactness.py (or phase split
  files if reviewer requests) covering every §7 row and controls:
  - concat RHS/LHS/literal/struct member/nested/unknown refusal
  - bridge slice/bus LSB/slice offset/pure-bus/negative/placeholder
  - packed member direct/nested/whole/bit-child/unknown stats/fanout/Session
  - whole override/slice override/whole chain/real conflict/claims/stats
  - concat remainder range lift/negative/claims guard
  - port A02 fresh/portbus/const tie/unconnected/unresolved/stale snapshot
  - connected array exact/missing/scalar/packedmd/array_count mismatch/P197.24
  - DriverRef metadata hier/interface/struct/class/select/cast/ternary +
    incomplete-ref negative + metadata writer precedence
  - typed edge contract/net-init const/expression/contractless/task-formal neg
  - _legacy_element_pred unit
  - projections CLI/compact/GraphSession/profile/evidence/consistency/--bits/
    paths/dataflow/impact parity; golden marker no-delta assertions.
Adapt existing tests only for rows deliberately superseded (enumerate every
changed expected value in implementation record; no skip/xfail):
  test_p215_4a_query_provenance.py (concat literal/signal, literal claim,
    read-member struct concat, whole-bus override/wire_ext known residuals)
  test_p215_4b_residuals.py (whole override, local/outer bridge, packed member
    unknown mapping, depth boundaries)
  test_p215_4c_typed_first_query.py (F-CONCAT-UNKNOWN, F-VIRTUAL-NODE p.b[0],
    F-PORT-A02-UNKNOWN fresh resolved, F-WHOLE-BUS-RESIDUALS, F-PACKED-MEMBER
    nested/whole/stats, F-STATS-UNKNOWN raw stats, F-PROFILE/BITS if range-lift)
  test_p197_22_array_range.py (connected instance array unknown -> exact)
  test_p197_24_array_precision.py (restore connected instance-array CLI control)
  test_p200_01_claim_authority.py (A02 fresh vs unresolved)
  test_p215_3_2g_legacy_deletion.py P2-7 concat remainder verify unknown ->
    exact/range-lift; legacy census/no unmarked bits controls unchanged
  test_p198_4_concat_layout.py, test_p198_11_concat_ir.py (concat remainder/
    IR exact controls)
  test_p215_3_2f_cutover_deletion.py port driver/A02 typed markers
  test_p215_3_3b_explicit_unknown.py, test_p215_3_2e_element_select_layout.py,
  test_p215_3_2e_function_always_layout.py (task formal negative, DriverRef/
  layout precedence, nested member controls)
  test_p215_3_3d_port_layout.py (port layout/connection parity)
  json contract/compact/capabilities/--bits/paths/dataflow/impact tests if new
  resolution/field approved (Q1) or behavior changes; test_trace_batch/filters/
  snapshot golden no-delta assertions; test_trace_driver_stats.py /
  test_trace_precision_markers.py / test_signal_resolution.py /
  test_agent_reliability.py / test_trace_profile.py / test_bit_endpoint_args.py
  affected rows enumerated; baseline fixtures (golden_mini/scheduler_minimal/
  generate_forms/scope_contract) updated ONLY with enumerated graph delta and
  fingerprint recapture where producer phases change graph payload.
  Known-red baseline policy: existing two baseline-identical reds
  (test_trace_lookup::test_exact_root_and_bit_parent,
  test_trace_manifest::test_manifest_bit_parent_and_missing) remain documented
  as pre-existing unless separately fixed; do not hide new failures.
Non-vacuity:
  Each changed §7 row must fail at f3d3a327 (record pre-fix failures); controls
  pass before/after; no skip/xfail; unit predicate/test maps to Rule Card rows
  T1-T16; negative-space controls included.
Static gates (required stage gate; no full canonical):
  targeted pytest (new + affected + exact controls); tools/check_semantic_regex.py
  (no new unregistered string/regex semantics; new structural allowances
  registered per iron rule 15); tools/check_docs.py --strict; ./svq-plan check;
  ./svq-ledger check --base process-2026-12-15.3; mypy/ruff touched;
  tools/check_graph_fingerprint.py --check (recapture only with delta);
  check_cli_layers/check_command_surface/check_test_hygiene as applicable;
  JSON contract/schema generator check if contract fields changed.
Full canonical / GPGPU: P215.6 only.
```

## 10. Cache, snapshot, version and build-identity impact

Baseline: cache `5.22`, graph semantics `79`, snapshot `1.0`, graph fingerprint
`02d725af5728` (from P215.4c closure). **Do not assume a bump for P215.4d as a
whole**; decide per phase based on actual graph payload change. Snapshot v2 /
old snapshot re-save / pre-5.13 IR invalidation / one-time golden refresh /
contract sync remain **P215.5**.

```text
Phase A (R3 query/target-facts/stats/fanout/claims, R4 whole target, R10,
  R11): query-only, no graph node/edge metadata shape change.
  Cache/graph semantics: no bump required; query_sha changes.
  Snapshot: SNAPSHOT_VERSION 1.0 unchanged; no re-save; legacy flags unchanged.
  Fingerprint/golden: graph fingerprint 02d725af5728 unchanged; golden exact
  rows must remain byte-identical (assert no-delta); superseded query rows
  updated in tests, not golden refresh.
Phase B (M1 concat producer, M7 range metadata if producer changes; R6):
  Graph nodes/edges/CONST/literal metadata change -> graph payload change.
  Cache/graph semantics: implementation freeze MUST bump CACHE_VERSION and
  GRAPH_SEMANTICS_VERSION together (reject warm old cache); no fixed number
  assumed in design; record exact values in implementation record.
  Fingerprint: recapture tools/graph_fingerprint_baseline with per-field delta
  enumeration (counts/nodes/edges/metadata) before commit; graph_sha moves.
  Snapshot: version stays 1.0; old snapshots lacking new concat facts must be
  classified legacy/explicit unknown by existing guards/node checks (no false
  exact); P215.5 owns v2/re-save/golden refresh.
  Golden: no refresh in 4d; if graph baseline fixtures change, recapture
  enumeration only, defer one-time golden refresh to P215.5.
  Contract: if Q1 range_lift resolution token or new optional fields accepted,
  update _registry/JSON contract/tests/capabilities in same implementation
  batch; P215.5 verifies docs/contract sync.
Phase C (M4 bridge metadata/typed endpoints + array element producer R2/R9):
  Graph node width/parent/pbs/pbe/br/extra and CONNECTION edge
  metadata/endpoints change -> payload change; bump cache/graph semantics +
  fingerprint recapture with enumerated delta; snapshot 1.0; old snapshot
  wrong-width/None elements remain explicit unknown, never exact; golden
  refresh P215.5.
Phase D (M5 driver contracts/net-init/per-ref metadata R7/R8):
  Edge extra resolved_driver/endpoints/typed_kind/DriverRef ref width/signed
  changes and net-init edges -> payload change if serialized; bump cache/graph
  semantics + fingerprint recapture with delta; snapshot 1.0; old snapshots
  missing DriverRef metadata/old missing_driver edges must yield explicit
  unknown not false exact; runtime/function/dynamic marker golden rows must
  remain byte-identical; golden refresh P215.5.
Phase E (M4 connection producer/A02 closure R5):
  New/updated CONNECTION edges, endpoint refs, constant/expression/unconnected
  connection facts, port stats metadata -> payload change; bump cache/graph
  semantics + fingerprint recapture with delta; snapshot 1.0; legacy
  snapshot port guards retained (legacy_port_layout/port_connection_unresolved
  unknown, never false exact); P215.5 owns snapshot v2/re-save/contract/golden.
Build identity: no new env/runtime switch selects producer or semantics;
SVQ_BIT_BRIDGE remains CONNECTION-only per 3.2g; BuildIdentity includes any
existing hash input that actually changes (handled by version bump), no
key-name change.
```

## 11. Closure criteria

```text
C1 All §7 matrix rows implemented and passing; each changed row proven to fail
   at f3d3a327 or documented positive/control; no skip/xfail.
C2 One shared authority per axis M1-M8 verified by code inventory/grep; no
   duplicate concat/member/target-fact/connection resolver; no call-site
   patches; no name/width/(1,0)/(0,0) guess; no virtual/fabricated nodes.
C3 Exact 4c/4b/4a/3.2*/3.3* controls unchanged except explicitly superseded
   rows; no false unknown on known controls; no false verified/contradicted
   on unknown/legacy/ambiguous/overlap/incomplete refs.
C4 Claims/stats/conflict/clients parity: CLI/compact/GraphSession/profile/
   evidence/consistency/--bits/paths/dataflow/impact all agree on exact/
   range-lift/UNKNOWN; target unknown carried in fanout/fanin and projections;
   no conservative deps in exact lists.
C5 Producer contract completeness: synthesized typed edges no missing_driver;
   net-init supported shapes contract; contractless remaining edges explicit
   unknown; task-formal documented limitation/negative pinned (not claimed
   producer closed unless scope expanded by scheduler/review).
C6 Cache/snapshot/version: no bump for query-only phases; every actual graph
   payload change bumps cache/graph semantics together with enumerated
   fingerprint delta; SNAPSHOT_VERSION 1.0 unchanged; no snapshot v2/re-save;
   old snapshots explicit unknown; golden marker rows no-delta; P215.5 golden/
   contract sync not claimed done here.
C7 Required targeted tests + static gates pass (no full canonical; full P215.6);
   no P215.5/P215.6 implementation or claims.
C8 Independent design review pre-implementation (P0/P1=0), WIP review (P0/P1=0),
   frozen-tree closure review (P0/P1=0); design/code/tool/review artifacts
   recorded per protocol; PLAN/CLAIMS/CURRENT_TODO/INDEX updates by scheduler
   only at closure (this design worker does not edit them).
C9 Residual ownership explicit: R7 task-producer deferral/limitation and any
   Phase E split decision recorded; no silent drop of any §5 family.
```

## 12. Residual ownership, blockers, open questions

Residual ownership summary:

```text
P215.4d owns/closes: R1 concat, R2 bridge, R3 packed-member stats/claims/
  fanout parity, R4 whole-target target facts, R5 A02 port/connection exact
  closure (default; possible split), R6 range lift, R7 driver contract/query
  unknown mapping (task-producer modeling deferred), R8 DriverRef metadata,
  R9 array connected producer, R10 fanout/Session parity, R11 legacy predicate.
P215.5 owns: snapshot v2 payload/version/normalization, old snapshot re-save/
  pre-5.13 IR invalidation, one-time golden refresh, contract sync, legacy
  marker migration; no v2 in 4d.
P215.6/cleanup owns: full canonical, GPGPU pinned smoke, end-to-end acceptance,
  3.2f R6 leftovers (extract_port_width/shadow nodes/trailing parser/(1,0)
  cleanup/class-property syntax fallback).
Task-producer deferral: task-formal/output formal-node modeling remains
  explicit documented limitation (always-destination interpretation, no
  fabricated formal nodes, task_formal_unmodeled reserved/unproduced); needs
  scheduler decision to open dedicated leaf or keep as limitation. If 4d is
  required to close task-producer, design/scope must expand/block first.
```

Open questions for design review/scheduler:

```text
Q1 Range-lift output contract (R6): propose new resolution token `range_lift`
   (resolved_signal=covering range node, precision bus, coarse_fallback true,
   drivers exact range facts, no query_unknown, bit claims unknown
   coarse_non_applicable_edge) and update registry/JSON contract/tests in the
   implementation batch; alternative is no range-lift token (representable
   concat exact via M1, non-representable stays bit_unknown). Which does
   design review accept? Contract/schema impact must be explicit (P215.5 sync).
Q2 Packed-member fanout policy (R10): proposed target-level unknown returns
   exact-only empty loads + precision unknown + query_unknown
   packed_member_unknown_mapping mirroring fanin; alternative retain exact
   direct outgoing loads with explicit unknown/precision parity. Design review
   confirm; both require CLI/GraphSession/compact parity.
Q3 Whole-target override driver semantics (R4): confirm expected canonical
   whole-target driver list `[base_source, override_source]` (e.g. w
   `[top.a, top.a[4]]`, u `[top.a, top.a[7:6]]`), driver_count/multi_driver
   rules (two distinct target assignment facts, overlap conflict possible),
   and claim membership for base-covered bit sources; does reviewer prefer
   retaining base-derived bit child in list or hiding as redundant?
Q4 Task-formal producer ownership (R7): accept documented limitation + negative
   pin (no fabricated formal nodes; task_formal_unmodeled reserved) with owner
   scheduler/P215.6/new leaf, or require explicit new leaf/split now? This is
   the main scope blocker for claiming all residuals closed.
Q5 A02 Phase E scope: accept constant/expression/unconnected/interface port
   connection producer facts in P215.4d Phase E, or split Phase E to P215.4e
   (scheduler replan) because graph/snapshot/contract surface is large? If
   split, R5 remains open residual and P215.4 parent/4d closure must record it.
Q6 Version strategy: accept "no bump for query-only phases; per-producer
   payload change bumps cache/graph semantics + fingerprint recapture with
   delta; snapshot stays 1.0; P215.5 owns v2/golden/contract sync" without
   preassigning version numbers in this design?
Q7 Net-init/task/unsupported reason mapping: confirm closed-enum mapping for
   contractless/missing_driver edges (`missing_driver_contract`,
   `no_resolved_driver` reserved), preserving dynamic/function/runtime
   marker-only golden rows and exact controls.
```

Blockers:

```text
B1 Pre-implementation independent design review P0/P1 must close before any
   code/test/tool edit (design-only phase boundary).
B2 R7 task-producer limitation/split decision (Q4) must be confirmed before
   claiming task-formal residuals closed/P215.4 parent closure.
B3 Phase E port/connection producer scope (Q5) must be confirmed; if not
   accepted in 4d, scheduler split required and residual remains explicit.
B4 Q1-Q3/Q6/Q7 contract/semantics decisions must be recorded in implementation
   card/design addendum if changed; no hidden schema/token changes.
B5 No snapshot v2, no full canonical in 4d; P215.5/P215.6 dependencies remain.
```

## 13. Design-review readiness

This card is ready for independent read-only pre-implementation design review.
Reviewer should verify: (a) every P215.4c split residual + closure P2 is in §5
with files/lines/current behavior/proof gap/target/owner/negative/order;
(b) Semantic Rule Card state axes/decision table T1-T16, invariants/negative
controls/forbidden patterns cover tri-state/unknown/metadata/legacy axes and
producer preconditions; (c) each shared mechanism M1-M8 is one authority with
no call-site patch/duplicate resolver/guess; (d) §6 sequencing gates,
deletion/retention, rollback/proof obligations are executable; (e) §7 matrix
rows have executable fixtures, before/after, controls; (f) §10 cache/snapshot/
version impact does not assume a bump and preserves snapshot 1.0/P215.5;
(g) §11 closure criteria + §12 ownership/blockers/open questions resolve scope
split decisions explicitly; (h) no source/tests/tools/PLAN/CURRENT_TODO/
CLAIMS/INDEX edit in this design-only deliverable. Implementation remains
blocked until design review closes P0/P1 and scheduler confirms Q1-Q7.
