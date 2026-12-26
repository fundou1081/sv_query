# P215.4d — typed-first query semantic exactness residuals: graph-producer/target-fact gaps

Date: 2026-12-18. Base: `a52fa9ed` (`docs(p215): record 4d design review and add 4e leaf`);
r3 card committed at `77961ddb`; r4 written at `8be90617` (the r3 review-record tree).
Code/test/tool tree at this base is identical to `f3d3a327`/`569d6e06`; P215.4e/P215.4f
are added PLAN leaves only. Status: **CLOSED as a PLAN item at ec53331e** (implementation 11bca747, gate repairs 02dae045/e5b5a46a). See §14 for closure evidence.
Profile: `arch_update` (multi-producer, multi-consumer semantic exactness
residuals with shared metadata/target-fact authorities; REPAIR_PLAYBOOK).

Parent/leaf context: P215.4 is the parent (`进行中`); P215.4a/b/c are closed;
P215.4c closed fallback deletion and explicit UNKNOWN at `623320be` (required
gate 398 passed / 2 baseline-identical deselected + static pass; cache 5.22 /
graph semantics 79 / snapshot 1.0; graph fingerprint `02d725af5728`).
P215.4e is now a sibling leaf for R5 typed port/instance CONNECTION provenance
(precondition P215.4d); P215.4f is the sibling leaf that owns task-formal
formal-node producer modeling (precondition P215.4d). P215.5/P215.6 not started. Per user incremental-series
guidance, targeted tests/static gates are the stage gate; full canonical is
deferred to P215.6.

## 0. Scope decisions, accepted Q1–Q7 decisions and phase order

r1 design review at `be74b81d` returned **NOT READY P0=0 / P1=6 / P2=7**. r2
re-review at `8c8547bd` closed to P1=2; r3 (`77961ddb`) closed M7 naming and
most matrix cells but left two pinned cells; this r4 closes r3 P1-A and disposes
r3 P2-1..P2-4. **P215.4d owns R1–R4 and R6–R11 only. R5/Phase E
(typed port/instance CONNECTION provenance, A02 exact closure, port endpoint
stats) is moved to P215.4e**; task-formal formal-node producer modeling is owned
by P215.4f. Neither is in 4d scope, phases, matrix or dependencies.

### 0.0 Naming: M7 = snapshot authority; retired range-lift token = R7-old

`M7` designates **only** the snapshot 1.0 additive fact-family marker/legacy
guard mechanism (§3.3). The rejected range-lift resolution token is named
**`R7-old`** (retired range-lift token, Q1) and is never called M7. F3/I1/C2
therefore require M7 and forbid `range_lift`/`R7-old` without contradiction.

### 0.1 Accepted decisions Q1–Q7 (recorded)

| Q | Decision recorded in P215.4d | Consequence in this card |
|---|---|---|
| Q1 | **Reject `range_lift` / no new resolution token / remove the retired `R7-old` token.** R6 closes via M1 typed concat materialization. Remaining covering-range-only cases remain explicit `bit_unknown`/`unresolved_layout`; no coarse-for-bit answer. | `range_lift`/`R7-old` removed; M7 (snapshot authority) is unrelated and retained; T2 deterministic; F-CONCAT-REMAINDER rows replaced by exact M1 rows + deterministic covering-range-only UNKNOWN negative; no JSON contract token change for range lift. |
| Q2 | Packed-member target-level unknown returns **empty exact-only loads + precision unknown + query_unknown** (mirror fanin/I3 absorption); no conservative/direct ids in exact lists; CLI `trace.py` special-case removed; CLI/compact/GraphSession/profile/evidence/consistency/`SignalTracer.trace()` parity. | T7/M6/F-PACKED-FANOUT-PARITY; P2-7 `trace()` parity added. |
| Q3 | Canonical whole-target driver list `[base_source, override_source]` (base then override; e.g. `w -> [top.a, top.a[4]]`, `u -> [top.a, top.a[7:6]]`); whole edge + typed bit children = one assignment; explicit slice/bit overrides separate facts; `driver_count` = distinct target assignment facts (base+override = 2); `multi_driver` true iff ≥2 unconditional target facts; conflict possible only when target facts overlap without mutual exclusion; base bit-source claims verified via base coverage; override-source claims verified; no redundant base-derived `a[3]` as separate whole driver. | M3/T8/T9; F-WHOLE-* deterministic; P2-3 procedural/conditional/same-location controls added. |
| Q4 | Task-formal/output formal-node producer modeling stays **documented limitation** in 4d: no fabricated formal nodes; `task_formal_unmodeled` reserved/unproduced; always call-site destination exact where extractor produces it; absent formal names `not_found` (never verified); 4d does **not** claim task-formal producer closed; owner is the scheduler-added sibling leaf **P215.4f** `[前置: P215.4d]`. | R7 scope; F-TASK-FORMAL-NEG; C9/§12 blocker note. |
| Q5 | **Split R5/Phase E to new leaf P215.4e** (precondition P215.4d): typed port/instance CONNECTION provenance, A02 exact closure, port endpoint stats. P215.4d owns R1–R4,R6–R11 only. | R5 removed from §0/§1/§2/§3/§5/§6/§7/§8/§10/§11; only out-of-scope handoff note in §0.2/§12. 4d readiness is for 4d scope only, no 4e/task-formal closure claim. |
| Q6 | Version strategy: no preassigned bump numbers for whole 4d; **query-only phases do not bump**; every actual graph payload change bumps `CACHE_VERSION`+`GRAPH_SEMANTICS_VERSION` together and recaptures `graph_sha` with enumerated node/edge/field delta; `SNAPSHOT_VERSION` stays 1.0; P215.5 owns snapshot v2/old snapshot re-save/one-time query golden refresh/contract sync. Phase 1 query-only may update `query_sha` baseline only (as 4c did); `sim/tests/golden/graph_baseline/*.json` recapture is per-producer-phase with enumerated delta (distinct from P215.5 query-golden refresh). | §10 per-phase table + P2-5; test_graph_baseline.py in required/affected list. |
| Q7 | Existing 21-kind driver-contract enum **semantics unchanged**; one **additive** query-unknown kind `legacy_snapshot_exactness_layout` is added for old-snapshot fact-family guards (total 22). Every contractless/`missing_driver` DRIVER edge maps deterministically to **`missing_driver_contract`** (target/claim explicit unknown, no verify through known source); **`no_resolved_driver` reserved/unproduced** like `task_formal_unmodeled`; unsupported-specific reasons/markers (`function_summary`, `dynamic_source`, `unresolved_source`, `dynamic_index`, `function_call`, `runtime_system_call`) retain existing behavior/marker-only golden rows; synthesized typed edges and supported net-init get complete contracts so no longer `missing_driver`; truly undriven/no-driver-edge signal stays exact known-empty. | M5/T11/T12; R7 reason table; hardcoded disposition tests enumerated §9. |

### 0.2 Scope table and R5 handoff

| Family | In P215.4d? | Decision / owner |
|---|---|---|
| R1 typed concat endpoints/segments/literals + exact claims | **YES** | M1 shared typed concat plan + literal authority; includes concat LHS with non-concat RHS and struct literal member facts. |
| R2 outer bridge semantic width/parent/bit metadata + typed bridge endpoints | **YES** | M4 bridge producer metadata + bridge CONNECTION edge endpoints/record; standalone, no port-connection producer. |
| R3 positive/nested/known packed-member layout, member stats/claims | **YES** | M2/M3 projection + direct-member-edge precedence over parent unknown; literal member projection via M1; unknown stats; R10 parity. |
| R4 target-level whole-target override / whole-bus chain driver facts | **YES** | M3 shared target driver-fact resolver; Q3 canonical rules; P2-3 procedural/conditional controls. |
| R5 typed port/instance CONNECTION provenance (A02 exact closure, port endpoint stats) | **NO — P215.4e** | Moved to new leaf P215.4e `[前置: P215.4d]`; not owned or claimed by 4d. 4d keeps 4c A02 guard/token unchanged (F-PORT-A02-UNKNOWN remains unchanged control). |
| R6 concat-remainder empty-fanin | **YES** | Closed by M1 typed concat materialization only (Q1); no range_lift/R7-old; remaining covering-range-only stays explicit bit_unknown/unresolved_layout. |
| R7 task-formal / no-resolved-driver producer ownership | **YES for contract/query ownership; task-formal producer DEFERRED** | Finish typed-edge contract ownership, supported net-init contracts, Q7 reason mapping; task-formal formal-node modeling documented limitation owned by P215.4f; no claim closed. |
| R8 expression/per-ref DriverRef metadata completeness (3.3b) | **YES** | M5 per-ref metadata authority + both-direction metadata-writer precedence + incomplete-ref query guard. |
| R9 connected instance-array producer metadata (closure P2-1) | **YES** | M4 array-element contract with declared bounds/lower-bound/index authority (P2-1); connected array exact; missing remains array_element_missing. |
| R10 packed-member fanout/Session UNKNOWN projection (closure P2-3) | **YES** | M6 Q2 empty loads+unknown parity incl. SignalTracer.trace(). |
| R11 latent `_legacy_element_pred` refactor note (closure P2-4) | **YES** | Restore semantic-candidate skip + unit test. |
| Snapshot v2 / old snapshot re-save / one-time query golden refresh / contract sync | **NO** | P215.5. 4d adds additive 1.0 fact-family markers + loader guards + one new closed legacy reason kind; SNAPSHOT_VERSION stays 1.0; P215.5 owns v2/re-save/contract sync. |
| Full canonical / GPGPU / 3.2f R6 cleanup leftovers | **NO** | P215.6/cleanup. |

R5 handoff boundary: P215.4e owns typed port/instance CONNECTION provenance
(connection record schema/traversal/A02 predicate/port endpoint stats); this
card does not define or claim those facts. 4d bridge CONNECTION edges carry
bridge-local endpoint provenance only (R2); 4e extends connection producer
without changing 4d bridge contract. P215.4 parent remains open until 4d+4e(+4f)
close; P215.4d readiness means complete for R1–R4/R6–R11 only.

Task-formal handoff: P215.4f (`[前置: P215.4d]`) owns task-formal formal-node
producer modeling; 4d only finishes typed-edge contract/query mapping and keeps
the documented limitation (Q4). The scheduler-added P215.4e/P215.4f leaves share
precondition P215.4d and are not consumed by any 4d phase.

Scope bookkeeping note (P2-4): the scheduler has already trimmed the `PLAN.md`
P215.4d leaf title/目的 to R1–R4/R6–R11; "port-connection exactness" now belongs
only to P215.4e. This card's scope table is authoritative for 4d implementation.


### 0.3 Acyclic phase order (P1-1)

```text
Phase 0A (shared metadata/snapshot/legacy prerequisites; no later helper):
  metadata-writer precedence both directions + per-ref DriverRef metadata
  completion (R8 producer) + R11 _legacy_element_pred + additive 4d snapshot
  fact-family markers/loader flags/new legacy reason kind + old-snapshot guards.
Phase 0B (shared driver-contract + bridge endpoint prerequisites):
  synthesized typed edge contract writer + supported net-init contracts (R7
  producer) + Q7 query reason mapping contract + standalone bridge CONNECTION
  edge endpoint schema/helper (M4 schema only; no bridge/port producer yet).
  Depends 0A (metadata/ref authority + snapshot marker types).
Phase 1 (query core; query-only):
  R4 M3 target driver facts; R3 M2 member/range projection + direct-member
  precedence + stats/claims/depth; R10 M6 fanout/Session/trace parity; R8 M5
  incomplete-ref query guard; R7 contractless/missing_driver query mapping.
  Depends 0A+0B. No new graph shape; graph_sha unchanged; query_sha baseline
  update allowed/enumerated.
Phase 2 (concat producer; payload change):
  R1 M1 concat plan materialization + literal authority + struct literal
  member facts; R6 via M1 only. Depends 0A+0B metadata/edge contract + Phase 1
  member/target projection. Cache/graph bump + graph_baseline/fingerprint
  recapture + concat snapshot marker.
Phase 3 (bridge/array producer; payload change):
  R2 M4 bridge metadata/typed bridge endpoints; R9 M4 array-element contract
  incl. declared bounds. Depends 0A+0B bridge endpoint schema/metadata + Phase 1
  target facts. Cache/graph bump + recapture + bridge/array snapshot markers.
P215.4e (separate leaf, precondition P215.4d): R5 connection producer/A02.
P215.4f (separate leaf, precondition P215.4d): task-formal formal-node producer
  modeling + closure claim; 4d does not claim it.
```

Phase 2 and Phase 3 are independent of each other after Phase 0/1; execute
sequentially 2 then 3 for freeze discipline (or parallel branches only if both
rebased on Phase 1 and reviewed independently). No phase consumes a helper
introduced by a later phase; each phase/commit set is revertable to the
previous closed tree.

Implementation remains blocked until independent design re-review closes P0/P1
and scheduler records the Q/scope decisions (this card records them).

## 1. Task card

```text
id / profile:        P215.4d / arch_update
iteration:           design r4 (pre-implementation; r3 re-review NOT READY P1=1/P2=4 fixed here)
input / requirement: Close P215.4c remaining graph-producer/target-fact
                     exactness residuals for P215.4d scope R1-R4, R6-R11:
                     concat endpoints/segments/literals + exact claims,
                     bridge bit metadata/typed bridge endpoints, packed-member
                     positive/nested layout + member stats/claims + direct
                     member precedence, whole-target override/whole-bus chain
                     driver facts, concat remainder exactness via materialization,
                     synthesized/net-init driver-contract ownership + Q7 mapping,
                     expression/per-ref DriverRef metadata, connected
                     instance-array metadata, packed-member fanout/Session
                     UNKNOWN parity, and latent legacy predicate. R5/port
                     connection is P215.4e (not 4d).
observed / current:  fresh probes at base a52fa9ed (code tree = f3d3a327; see §2):
                     - concat h={c,4'hA}: h[8..15] bit_unknown/bit_node_missing;
                       direct literal control exact; concat LHS remainder y[1]/
                       y[2] bit_unknown; concat-to-struct p.b exact empty/
                       p.b[0] bit_unknown; explicit p.a[0]=y wipes p.a layout
                       unknown; struct whole copy p2=p1 query p2.data returns []
                       + packed_member_unknown_mapping though direct member edge
                       top.p1.other->top.p2.data exists (9 p200_03 failures).
                     - outer slice bridge top.y[4]/[7] width=None -> unknown_layout;
                       local bridge exact; pure bus bridge bit unknown.
                     - nested whole packed member top.s.i depth1 [] vs default
                       [top.d], stats 0, claim contradicted; raw unknown mapping
                       stats count 1/2 no unknown; fanout loads exact no
                       query_unknown; GraphSession precision bus no query_unknown.
                     - whole override hides a[4]; wire_ext whole b conflict
                       possible; chain/procedural/conditional controls observed.
                     - synthesized typed edges missing_driver; net-init const
                       top.w exact empty; net-init expression contractless
                       missing_driver; scope_contract census {owned 58,
                       missing_driver 19, function_summary 9, dyn 1, unresolved 1}.
                     - hier/interface DriverRefs None while nodes known; class
                       property unknown; multi-ref concat/select widths present.
                     - connected array top.mem[0] (0,0) vs root (31,0) ->
                       unknown_layout; P197.24 connected fixture de-scoped.
                     - _legacy_element_pred semantic+ref.select latent bug.
                     - old 4c snapshot lacks any 4d markers; net-init const
                       snapshot top.w exact empty with no unknown.
expected / target:   One shared mechanism per axis (M1-M7): concat plan/literal
                     authority; member/range projection + metadata writer
                     precedence; target driver-fact resolver; bridge/array
                     producer; driver contract/per-ref metadata; outcome/
                     UNKNOWN projection; additive 4d snapshot markers/guards.
                     All changed matrix rows have one deterministic exact or
                     explicit UNKNOWN result with exact claims; controls stable;
                     no fabricated nodes; no snapshot v2; no port/connection exact
                     claims in 4d.
scope:               R1-R4, R6-R11; phases 0A,0B,1,2,3; Q1-Q7 decisions
                     recorded; P215.4e excluded.
non-goals:           R5/P215.4e port/connection producer/A02 closure/port
                     endpoint stats; snapshot v2/re-save/one-time query golden
                     refresh/contract sync (P215.5); full canonical/GPGPU
                     (P215.6); task-formal formal-node producer modeling
                     (limitation; owner P215.4f); class-property
                     syntax fallback cleanup, extract_port_width, shadow nodes,
                     trailing parser, (1,0) cleanup (P215.6/cleanup); adding
                     fallback/legacy producer; range_lift/R7-old/new range token.
acceptance fixture:  §7 rows F-CONCAT-RHS-LITERAL, F-CONCAT-LHS-REMAINDER,
                     F-CONCAT-LHS-NONCONCAT, F-CONCAT-STRUCT-MEMBER,
                     F-BRIDGE-SLICE, F-BRIDGE-BUS-LSB, F-BRIDGE-NEG,
                     F-PACKED-MEMBER-CONCAT, F-PACKED-MEMBER-BITCHILD,
                     F-PACKED-MEMBER-NESTED-WHOLE, F-STRUCT-COPY-DIRECT-MEMBER,
                     F-PACKED-UNKNOWN-STATS, F-PACKED-FANOUT-PARITY,
                     F-WHOLE-OVERRIDE, F-WHOLE-SLICE-OVERRIDE, F-WHOLE-CHAIN,
                     F-PROCEDURAL-COND-CONTROLS, F-CONFLICT-CONTROL,
                     F-CONCAT-REMAINDER-EXACT, F-COVERING-RANGE-ONLY-NEG,
                     F-ARRAY-CONNECTED, F-ARRAY-BOUNDS, F-ARRAY-NEG,
                     F-DRIVERREF-META, F-DRIVERREF-INCOMPLETE-NEG,
                     F-DRIVER-CONTRACT-TYPED, F-NET-INIT-CONST,
                     F-NET-INIT-EXPR, F-NET-INIT-UNSUPPORTED,
                     F-TASK-FORMAL-NEG, F-SNAPSHOT-4D-LEGACY, F-LEGACY-PRED,
                     F-4C-CONTROLS.
baseline:            base a52fa9ed (code/test/tool = 4c gate tree); 4c required
                     gate 398 passed / 2 baseline-identical deselected + static
                     pass; cache 5.22 / graph 79 / snapshot 1.0; graph_sha
                     02d725af5728; query_sha 7222f1f5...; known baseline-red
                     inventory: 2 trace known reds (test_trace_lookup::
                     test_exact_root_and_bit_parent, test_trace_manifest::
                     test_manifest_bit_parent_and_missing), 2 failures in
                     test_p198_4_concat_layout (one concat row superseded by 4d,
                     one ascending part-select pre-existing red), 9 failures in
                     test_p200_03_struct_layout (closed by R3/M2 precedence);
                     see §9. No full canonical; design-only no test delta.
variant matrix:      §7 (every changed row deterministic; no disjunctive cells).
consumer inventory:  §8.
shared mechanism:    §3 M1-M7 + metadata precedence table + snapshot marker/
                     reason mapping; one authority per axis.
version/snapshot:    §10. Query-only Phase 1 no bump (query_sha may update);
                     actual graph payload changes (Phase 0A/0B/2/3 as applicable)
                     bump cache+graph together with enumerated delta; snapshot
                     1.0 + additive 4d markers; P215.5 v2/golden/contract sync.
closure dependency:  P215.4c closed; P215.4d closes R1-R4,R6-R11 only; P215.4e
                     and P215.4f are blocked on P215.4d; P215.4 parent open until
                     4d+4e(+4f) close; P215.5 after parent; P215.6 last.
design-review req:   independent read-only pre-implementation delta design
                     re-review (r4) must close P0/P1 before code; then
                     independent WIP review and frozen-tree closure review.
```

## 2. Observed baseline probes (read-only, base `a52fa9ed`, code = `f3d3a327`)

All probes are read-only temp-fixture runs via UnifiedTracer/CLI/GraphSession;
no repository writes. Reviewer r1 also independently confirmed these at
`be74b81d` (see `/tmp/p215_4d_design_review.md` §4).

| Probe | Observed |
|---|---|
| `concat_rhs`: `logic [3:0] c; logic [15:8] h; assign h={c,4'hA};` | one coarse edge `top.c->top.h` with Concat IR (`SignalRef(c,4)+Literal(4'b1010)`); no h bit nodes; fanin h[8]/[11]/[12]/[15] `[]` `bit_unknown` `bit_node_missing`; whole h `[top.c]`; direct `assign d=8'hAB` whole `[8'd171]`, d[11] `1'b1` exact; `12'hA5B` whole `[12'd2651]`, d[11] `1'b1`. |
| `concat_lhs`: `assign {y[3],y[2:0]}={a[2:0],b};` | nodes y[3] (0,0) pbs3 br[3], y[2:0] (2,0) parent top.y pbs0 pbe2 br[2:0], intermediate y[2:1] width(1,0) parent None no metadata, y[0]; edges a[2]->y[3], b->y[0], a[1:0]->y[2:1]; fanin y[3]=a[2], y[0]=b exact; y[1]/[2] `[]` bit_unknown. |
| `concat_lhs_nonconcat`: `input [3:0] c; output [1:0] a,b; assign {a,b}=c;` | edge `top.c -> top.{a, b}` DRIVER synthetic node; top.a/top.b no drivers; synthetic `unknown_layout`; `test_p215_2_5_unsupported.py::test_concat_lhs_is_explicitly_unsupported` pins lhs_not_single_ref synthetic node. |
| `concat_struct`: `t_t p; assign p={x,8'h00};` | p.a (7,0) pbs15 pbe8 [15:8] packed_member; p.b (7,0) pbs7 pbe0 [7:0] packed_member; only x->p coarse concat edge; p.a `[top.x]` exact; p.b `[]` exact bus stats0 claim p.b<-x contradicted; p.b[0] bit_unknown; whole p `[top.x]` missing literal. |
| `packed_bit_child`: same + `assign p.a[0]=y;` | `apply_ref_layout` writes p.a `layout_source="unknown"` (width preserved) -> p.a unknown_layout; p whole depth1 `[top.x]` vs default `[top.x,top.y]`+unknown_layout; p.a[0] `[top.y]` only; p.b still empty exact. |
| `struct_copy`: `a_t p1; b_t p2; assign p2=p1;` | graph has direct exact member edge `top.p1.other -> top.p2.data`, yet `trace_fanin_outcome("top.p2.data")` returns `[]` + `packed_member_unknown_mapping` because parent coarse edge `top.p1->top.p2` participation scan `None`; 9 tests in `test_p200_03_struct_layout.py` fail (6 pass). |
| `packed_member_nested`: `outer_t s; always_comb s.i.f=d;` | s.i (2,0) member; depth1 `[]`, default `[top.d]`, stats 0, claim s.i<-d contradicted; s.i.f exact bus `[top.d]` dc1 claim verified; s.i.g empty exact; s whole default `[top.d]`, depth1 `[]`, stats0. |
| `packed_unknown_mapping`: `p=ext(x)` function/unknown parent | fanin p.a/p.b `[]` + `packed_member_unknown_mapping` deps `[top.p]`; raw driver_stats count1/2 multi true no unknown; fanout loads `[top.ya]/[top.yb]` unknown None; CLI precision unknown via special-case no query_unknown; GraphSession precision bus no query_unknown; p.a[0]/p.b[0] bit_unknown. |
| `whole_override`: `w=a; w[3]=a[4];` | top.w depth1 `[top.a]`, default `[top.a,top.a[3]]` CF possible dc1 multi false; w[3] `[top.a[3],top.a[4]]` CF possible; claim w<-a[4] transitive contradicted; w<-a[3] verified; `u=a;u[1:0]=a[7:6]` whole `[top.a]` hides override; u[1:0]=`[top.a[7:6]]`; u[0]=`[top.a[0],top.a[6]]`. |
| `whole_chain`: `a=4'b1010;b=a;` / `m=4'hA;x=m;y=x;` | top.b depth1 `[top.a]`, default `[4'b1010,top.a]` CF possible dc1 multi false; claim b<-4'b1010 verified; top.y default `[4'b1010,top.m,top.x]`; top.y[0] `[1'b0,top.m[0],top.x[0]]` dc1 CF none. |
| `procedural/conditional` controls | `always_comb q=1'b0;q=1'b1;` q `[1'b0,1'b1]` stats(2,multi=true,cond=false); `q=a+b;q=c;` q `[a,b,c]` (3,true,false); `if(sel) q=a+b; else q=c;` q `[a,b,c]` (3,false,true); `assign y=a; always_comb if(sel) y=b;` y/y[0] `[a,b]`/`[a0,b0]` (2,false,true); `assign y=a; assign y=b;` y (2,true,false). |
| `driver_contract` / `scope_contract` | synthesized typed bit edges (endpoint_compiler) carry resolved_driver unsupported missing_driver; scope_contract tags `{"":58,"function_summary":9,"missing_driver":19,"unresolved_source":1,"dynamic_source":1}`; stats bound58; `test_p215_2_6_parity` pins; m_const.y[0]/m_bit.y[0] claims verify despite missing_driver; runtime `$random` marker exact. |
| `net_init` | `wire [7:0] w=8'hAA; assign y=w;`: no edge into top.w; fanin top.w `[]` exact known-empty; `wire [7:0] v=a+8'h1;`: contractless top.a->top.v expr `a+8'd1` unsupported missing_driver; whole v `[top.a]` exact; top.y[0] unknown legacy_expression_mapping; `wire [7:0] w=r` real source contractless missing_driver (test_p215_3_3b control). |
| `driverref_meta` | hier `assign y=u.q`: node top.u.q (7,0) known, DriverRef ref width/signed None, claim top.y<-top.u.q transitive verified; interface `bus.data` node (7,0), refs/dst_ref None, claim verified; class property top.c.p width None kind CLASS_INSTANCE_PROPERTY refs None query unknown_layout; multi-ref concat/ternary/select per-ref widths present; `$signed(a)` leaf width present signed False (leaf declaration). |
| `array_bridge` | root top.mem (31,0) array_count4 is_array; elements top.mem[0..3] width(0,0) parent top.mem pbs/pbe 0..3 br `[i]` array_element; top.u.o[0] (31,0) pbs None array_element, top.u.o[1..3] (0,0) pbs i; element CONNECTION edges u.o[i]->mem[i]; fanin top.mem `[top.u.o]`, top.mem[0] `[]` unknown_layout, top.mem[9] array_element_missing; P197.22 pins unknown. |
| `legacy_pred` | semantic node top.m[0] (`layout_source=semantic`) + ref.select: `_legacy_element_node` False but `_legacy_element_pred` True; evaluate_legacy_unknown returns `legacy_snapshot_element_layout`; production callers pass ref=None. |
| `snapshot_1.0` | 4c snapshot for `wire w=8'hAA` carries five 4c markers, no 4d marker, edges into top.w `[]`, unknowns `[]`; under current loader top.w stays exact empty (false absence). 4c snapshot concat h has coarse edge and no 4d marker; whole h exact `[top.c]`. |
| Known baseline reds | `test_p198_4_concat_layout.py`: 2 failed/13 passed at baseline: `test_descending_wide_rhs_keeps_coarse_segment_fanin` (`top.y0[0]` set() vs old expected top.a[1:0]) and `test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` (top.y0[0] top.a[4] vs expected top.a[5], pre-existing non-concat). `test_p200_03_struct_layout.py`: 9 failed/6 passed (P1-3). `test_trace_lookup::test_exact_root_and_bit_parent`, `test_trace_manifest::test_manifest_bit_parent_and_missing`: baseline reds (4c closure). |
| R5 handing off | A02/port/const-tie probes are out of P215.4d scope; moved to P215.4e. 4d retains 4c A02 explicit-unknown guard/tests unchanged. |

## 3. Semantic Rule Card

### 3.1 Input facts

```text
nodes:   TraceNode id/kind/width(parent,parent_bit_start,parent_bit_end,
         bit_range)/extra(layout_source,layout_ref,ref_select,array_element,
         is_array,array_count,array_bounds,packed_member,placeholder,
         port_derived,procedural_layout,dynamic,function_call,
         runtime_system_call)
edges:   TraceEdge kind (DRIVER/CONNECTION/BIT_SELECT/...), assign_type,
         src_end/dst_end (SignalRef/BitRef/RangeRef/LiteralRef/RepeatRef),
         source, expression, expr_id + ExpressionStore Expr, extra
         resolved_driver/typed_parent*/typed_applicability*/typed_kind,
         condition/condition_chain, assignment_id, source_location
graph:   node/edge set, expression_store, assignments, expr_trees, legacy 5
         flags (4c), new 4d legacy fact-family flags, authority markers
query:   requested id + optional --bits/depth/module; CLI/compact/GraphSession/
         profile/evidence/consistency/--bits/paths/dataflow/impact/claims
```

### 3.2 State axes

```text
A producer/fact state:
  concat RHS literal-concat | RHS signal-concat | LHS concat + concat RHS |
  LHS concat + non-concat RHS (compatible width) | LHS concat mismatch |
  concat-to-struct whole | nested concat | concat layout complete | refused/
  unknown width/dynamic/unsupported subrange
  bridge bus<->bus | bus<->slice | pure-bus-no-bit-nodes | slice offset known |
  unknown width/offset mismatch
  packed member direct whole/slice | nested | bit child | concat/function parent |
  direct member edge from parent expansion | parent mapping undecidable |
  explicit partial child plus unknown parent | complete layout | layout
  overwritten attempt
  whole target direct | whole + slice/bit override | whole chain | bit/range/
  member/array-element target | procedural/conditional assignment arm |
  same-location duplicate assignment
  driver contract: complete ResolvedDriver+endpoints | synthesized typed edge
  without DriverRef | contractless/missing_driver | unsupported specific |
  task-formal | net-init const | net-init direct copy | net-init expression |
  net-init unsupported/real/unknown | truly undriven no-edge
  DriverRef metadata: complete | width/signed None deciding ref | unresolved
  array element: semantic-marked | unmarked under authoritative parent |
  bridge-produced wrong width/bit-metadata | declared bounds non-zero-lower/
  descending/mismatch | missing element | scalar array
  snapshot state: fresh 4d | old 4c missing 4d markers | unknown/future marker |
  4c legacy flag true/false
B query/projection: trace depth1/default; CLI/compact/GraphSession/profile/
  evidence/consistency/--bits/paths/dataflow/impact; claims driver/bit/path
C outcome: exact | explicit UNKNOWN(kind,deps) | exact-subset + unknown (only
  for independently proven direct graph facts under an additional unknown, per
  T6/precedence)
```

### 3.3 Shared authoritative mechanisms

```text
M1 Concat plan + literal authority (R1/R6; P2-4)
   ONE flatten/pair/layout implementation from `concat_layout` + Expression IR
   `Concat`/`Slice`/`Literal`/`Cast` leaves. `assign_extractor` concat handling
   and `expression_ir._concat_targets`/attach consume the SAME plan. Destination
   bits use canonical declared parent/physical indices (parent_bit_start/end,
   declared LSB/ascending orientation); no synthetic pair-only node as sole
   identity. Source/target segments reuse the single literal/repeat producer
   (`endpoint_compiler._compile_literal/_compile_repeat`) and one literal
   helper.
   Literal authority: `endpoint_compiler._parse_literal` is the sole literal
   parser for accepted SV literals (b/o/d/h, optional s, bounded width); whole
   literal node id uses canonical normalized decimal `W'dVALUE` as already
   produced by extractor/adapter (`4'd10`, `8'd0`, `8'd170`, `12'd2651`);
   bit literal nodes are only `1'b0`/`1'b1`; `bit_algebra.const_bit_id` and
   `_literal_mappings` share one bit value/id helper; `query/bit_algebra.
   parse_const_token` remains query-side node-id parser for precision. No
   second parser/formatter; unsupported unsized/x/z -> no plan explicit
   unknown.
   Scope boundary: call-assign multi-target concat LHS whose RHS is a function
   return (`assign {y0,y1}=f(...)`) has no concat IR layout and stays P215.3.3c
   synthetic placeholder boundary (test_p215_3_3c control unchanged). Regular
   concat LHS with compatible single RHS (`assign {a,b}=c`) is in M1 and
   materializes canonical bits; width mismatch/dynamic/unsupported explicit
   unknown with no synthetic exact node.
M2 Packed-member/range projection + direct-member precedence + metadata writer
   precedence (R1/R3; P1-3/P2-6)
   ONE member/range projection over exact graph facts: member span [pbs..pbe]
   in parent maps to direct exact member/bit edges first, then parent typed bit/
   literal facts, then legacy participation; outputs/claims/stats use same
   result.
   Direct-member precedence (P1-3): an exact direct member/structural-child
   DRIVER edge/typed expansion targeting member M (e.g. `top.p1.other ->
   top.p2.data` from `assign p2=p1`, struct chains, struct ports, block/named/
   generate structs) is an exact target fact for M. A parent coarse assignment
   exactly represented for M by such direct member edges is NOT an undecidable
   parent mapping; it is redundant/covered (no unknown). If a different whole-
   parent assignment remains truly undecidable for M/bit:
     - if M has no independently proven exact fact -> UNKNOWN
       packed_member_unknown_mapping, empty exact lists;
     - if M has independently proven direct complete-contract facts -> outcome
       keeps those exact source nodes in exact-only list (never conservative
       parent-derived ids) AND unknown packed_member_unknown_mapping with
       dependencies [parent]; precision unknown; claims unknown; fanout still
       returns empty exact-only loads + unknown per Q2.
   If parent assignment is exactly represented by direct member edges -> exact,
   no unknown (closes 9 test_p200_03 cases).
   Metadata writer precedence both directions (P2-6, `apply_ref_layout`/
   `_apply_meta_to_node`):
     existing explicit authoritative unknown (`layout_source=="unknown"`) +
     later known meta -> keep explicit unknown (4c D9 never widened/backfilled);
     existing complete typed member/port/array layout + width-None meta ->
     preserve existing layout (do not write layout_source unknown);
     existing placeholder None/(1,0) + known semantic meta -> fill known;
     existing known layout + conflicting different-width meta -> keep existing
     known (no silent overwrite; diagnostic if needed);
     parent materialization with width-None meta -> never downgrade an existing
     authoritative parent node; only create/keep explicit unknown if parent
     node absent and no authority; complete struct/interface/hier parent
     metadata resolved through shared scope/layout resolver before writer.
M3 Target driver-fact resolver (R4/Q3/P2-3)
   ONE `resolve_target_driver_facts(graph,target)` over nearest-hop direct
   DRIVER facts plus structural bit/slice/member/array children:
   facts keyed by (coverage bit range, source node/ref, assignment identity,
   condition, condition_chain). Whole-edge + typed bit children carrying the
   same assignment dedup as one assignment; explicit slice/bit override
   assignments are separate facts composed per bit.
   Q3 rules: whole output list base then override (w `[top.a, top.a[4]]`,
   u `[top.a, top.a[7:6]]`); base-derived a[3] not separate whole driver;
   driver_count = distinct target assignment facts; multi_driver true iff >=2
   unconditional target facts; conflict possible iff distinct target facts
   overlap without mutual exclusion; base bit-source claims verified via base
   coverage, override claims verified; transitive recursive nodes are not target
   facts/conflict counts.
   Assignment identity (P2-3): continuous/always assignment key uses
   edge.assignment_id where present; same-location duplicate assignments with
   distinct source nodes/edges remain distinct facts (edge identity/provenance
   key = assignment_id + source node/expression + condition/chain + assign_type
   + source_location; must not merge same-location procedural assignments);
   conditional branch arms grouped per existing C-243/conditional_branch
   grouping/condition_chain; unconditional vs conditional counts preserved.
   Stats/conflict/claims/whole-target list/GraphSession consume M3; remove
   `_without_covered_bits` override hiding and `precision=="bit"` conflict gate;
   keep 4a/4b real-conflict/same-root controls.
M4 Bridge/array producer (R2/R9; P2-1)
   ONE bridge builder over declared layout/array authority:
   - bus<->bus mapping positional from declared LSB: src_lo+off -> dst_lo+off
     for equal numeric widths; bus<->slice uses semantic slice parent/range
     metadata; ascending/nonzero-LSB supported by declared layout for **bridge
     mapping only** (general ascending part-select source offset is out of 4d
     scope, P215.6/separate fix, §9); no raw
     0..w-1 or name parsing for declaration layout;
   - bridge bit node metadata width (0,0), parent declared bus, pbs/pbe
     physical index, br="[i]"/range, inherited signedness; no fabricated nodes
     when width/offset unknown/mismatch;
   - bridge CONNECTION edges carry standalone typed bridge endpoint provenance
     (`src_end`/`dst_end` BitRef/RangeRef or shared bridge record schema); this
     schema is a 4d-local prerequisite helper, NOT a port-connection producer;
     P215.4e extends connection provenance separately; 4c A02 guard unchanged;
   - pure bus no-bit-node mode-one stays no fabricated nodes/explicit unknown;
   - array-element contract: parent=array base; width/signed from declared
     element packed width/signed; `bit_range/parent_bit_start/parent_bit_end =
     None`; `extra.array_element=True` (dynamic marker if dynamic); array index
     identity/bounds from declared unpacked array range authority (lower/upper
     bounds, descending/ascending, count) via shared semantic declaration/
     port layout resolver, exposed as additive `array_bounds` metadata; never
     pbs/pbe; unknown/missing bounds or count mismatch -> explicit unknown no
     fabricated elements.
M5 Driver contract + per-ref metadata authority (R7/R8/Q7)
   ONE edge contract writer: synthesized typed DRIVER edges get explicit
   DriverRef/endpoints/provenance/typed_kind so EndpointBinder does not label
   them missing_driver; supported net-init shapes use same writer/edge factory;
   per-ref DriverRef metadata for hierarchical/interface/struct/expression/
   class leaves comes from shared scope/layout resolver (complete width/signed/
   select/array_element/packed_dims); truly unresolved symbols stay width/signed
   None explicit unknown; query/claims treat incomplete deciding refs as
   explicit unknown (no node-authority verify through incomplete ref).
   Q7 reason mapping table (deterministic; existing 21 driver-contract kinds
   unchanged; one additive legacy-snapshot kind §3.6):
     - contractless DRIVER edge / resolved_driver unsupported=="missing_driver"
       -> target/claim UNKNOWN `missing_driver_contract` (drivers/loads empty,
         precision unknown; no verify through known source);
     - `no_resolved_driver` -> reserved/unproduced (like task_formal_unmodeled);
     - unsupported-specific reasons (function_summary/dynamic_source/
       unresolved_source -> existing function_call/dynamic_index/runtime_system_
       call marker/unknown; binding_unavailable/lhs_not_single_ref preserved
       as existing contract reasons; marker-only golden rows byte-identical);
     - no incoming DRIVER edge and no contractless edge (truly undriven/input)
       -> exact known empty control, never missing_driver_contract;
     - supported synthesized typed edges and supported net-init contracts no
       longer carry `missing_driver`; unsupported net-init (real/unknown type,
       unsupported expression/arrays unresolved) keeps graph contractless
       missing_driver + query missing_driver_contract explicit unknown.
M6 Outcome/UNKNOWN projection authority (R3/R10/Q2/P2-7)
   QueryOutcome/TargetOutcome remain sole outcome authority. Target-level
   packed_member_unknown_mapping returns exact-only empty loads + precision
   unknown + query_unknown in fanout (mirror fanin absorption); remove CLI
   trace.py special-case; all projections including `SignalTracer.trace()`
   report the outcome unknown/precision/query_unknown consistently.
M7 Snapshot 1.0 additive fact-family markers + legacy guards (P1-2)
   (M7 is snapshot authority only; the retired range-lift token is R7-old, §0.0.)
   Additive 1.0 markers (not SNAPSHOT_VERSION bump): 
     concat_layout_authority        = "p215.4d-concat-v1"
     bridge_layout_authority        = "p215.4d-bridge-v1"
     array_element_authority        = "p215.4d-array-v1"
     driver_contract_authority      = "p215.4d-driver-v1"
   Phase-gated activation (P2-1): a family authority marker is emitted fresh
   ONLY by the phase that materializes that family's facts. The marker-writing
   machinery lands in Phase 0A, but Phase 0A emits no family authority marker;
   driver_contract_authority is fresh from Phase 0B, concat_layout_authority
   from Phase 2, bridge_layout_authority + array_element_authority from Phase 3.
   Snapshots written before a family's producer phase OMIT that family's marker
   (loader then sets its legacy flag true), even though the in-memory graph is
   fresh. An intermediate Phase 0A/1 snapshot therefore can never claim a
   not-yet-produced family exact (no reintroduced false exact); one
   phase-boundary snapshot test asserts fresh markers only for produced
   families and legacy-unknown for not-yet-produced ones.
   Graph fresh defaults carry current schema ids/legacy flags False for
   families already produced in the emitting phase; loader
   `apply_snapshot_provenance` sets legacy flags true when marker missing/
   unknown/future: legacy_concat_layout, legacy_bridge_layout,
   legacy_array_element_layout, legacy_driver_contract_layout. Shared
   `evaluate_legacy_unknown` predicates (used by trace/profile/stats/evidence/
   consistency/claims/--bits/GraphSession) detect affected target shapes from
   graph/expression_store/assignments/expr_trees evidence (no source re-
   derivation):
     concat: target/parent/member depends on concat IR/LHS-concat/struct literal
       shape;
     bridge: target/edge is bridge placeholder/node/edge produced by bridge
       family (width None/placeholder CONNECTION bridge shape);
     array: target is array root/element/array_count shape;
     driver: deciding DRIVER edge is contractless/missing_driver, synthesized
       typed edge lacking contract, incomplete DriverRef width/signed None, or
       initializer target evidenced in expr_trees/assignments with missing
       typed facts (catches old net-init const no-edge).
   Missing marker + affected shape => identity resolution preserved where node
   exists, precision unknown, query_unknown {kind:"legacy_snapshot_exactness_
   layout", reason:"legacy snapshot lacks P215.4d fact-family authority;
   explicit unknown"}, drivers/loads [], stats 0/false/conflict unknown,
   profile bit null, claims unknown; no false exact. If marker missing and
   shape cannot be proven outside a 4d fact family, loader/guard is conservative
   explicit unknown (never silently exact). Reason-kind mapping: one new closed
   kind `legacy_snapshot_exactness_layout` (existing 5 legacy kinds rank before
   it; existing 21-kind driver-contract mapping unchanged); update REASON_TEXT/
   RANK, NEW_QUERY_UNKNOWN_KINDS, claim unknown_kind closed set, JSON contract/
   registry/capabilities, snapshot surface docs/tests in Phase 0A same batch;
   P215.5 contract sync/v2/re-save. `SNAPSHOT_VERSION` stays 1.0; old 4c
   snapshots must re-save in P215.5; fresh 4d snapshots with markers exact.
```

### 3.4 Decision table (deterministic; maps §7 rows)

```text
| # | State | Result | Basis | Positive fixture | Negative/control |
|---|---|---|---|---|---|
| T1 | concat plan complete (RHS/LHS/literals/nested/slices/struct, compatible non-concat RHS) | typed bit endpoints/edges + canonical literal facts; exact bit/whole/member/stats/claims | M1+M3 | F-CONCAT-RHS-LITERAL, F-CONCAT-LHS-REMAINDER, F-CONCAT-LHS-NONCONCAT, F-CONCAT-STRUCT-MEMBER | direct literal control; wrong claim contradicted |
| T2 | concat refused/unknown width/dynamic/unsupported/mismatch | no fabricated bits; existing explicit UNKNOWN (`bit_node_missing`/`unresolved_layout`); no range lift/coarse-for-bit | M1 refusal + Q1 | F-COVERING-RANGE-ONLY-NEG | F-MISSING-BIT control; bit claim unknown |
| T3 | bridge known declared layout/offset | bridge node width/parent/pbs/pbe/br set; CONNECTION edge typed bridge endpoints; bit query exact via direct chain; claims exact | M4 | F-BRIDGE-SLICE, F-BRIDGE-BUS-LSB | F-BRIDGE-NEG unknown width/mismatch no fabricated nodes; no BIT_SELECT pollution |
| T4 | pure bus no-bit bridge / unknown widths | no fabricated nodes; explicit bit_unknown/unresolved_layout | M4 | F-BRIDGE-NEG | no parent-bus fallback |
| T5 | packed member complete layout or direct member edge expansion (struct copy/chain/ports/block/generate) | exact member/bit facts from direct member edges/typed parent facts; stats/claims/depth agree; parent coarse edge exactly represented no unknown | M2+M3 | F-PACKED-MEMBER-CONCAT, F-PACKED-MEMBER-NESTED-WHOLE, F-STRUCT-COPY-DIRECT-MEMBER | internal packedmd arr[1] unknown_layout; unequal/widen negative no fabricated member exact; scalar array scalar |
| T6 | explicit bit child / partial member plus undecidable different parent assignment | direct exact node facts retained (complete contract) with unknown packed_member_unknown_mapping + parent deps; precision unknown; claims unknown; fanout empty+unknown; if no direct fact empty+unknown | M2+M6 | F-PACKED-MEMBER-BITCHILD | parent layout never wiped; 4b unknown-parent negative preserved |
| T7 | packed-member target parent mapping unknown, no direct exact fact (or fanout) | fanin/fanout empty exact lists + precision unknown + query_unknown packed_member_unknown_mapping; stats raw/outcome 0/false unknown conflict unknown; all projections parity incl trace() | M2+M3+M6/Q2 | F-PACKED-UNKNOWN-STATS, F-PACKED-FANOUT-PARITY | exact member controls no unknown |
| T8 | whole target base + slice/bit override | whole list [base_source, override_source]; driver_count=distinct target assignment facts; multi true iff >=2 unconditional; conflict possible overlap; claims base/override verified | M3/Q3 | F-WHOLE-OVERRIDE, F-WHOLE-SLICE-OVERRIDE | single assignment none; real conflict control; wrong driver contradicted |
| T9 | whole-bus chain/procedural/conditional/same-location | nearest-hop target facts for stats/conflict/whole projection; chain single assignment CF none; conditional arms grouped; same-location distinct sources preserved; pin counts §7 | M3/Q3/P2-3 | F-WHOLE-CHAIN, F-PROCEDURAL-COND-CONTROLS | real conflict possible; depth1 exact |
| T10 | connected array element with declared bounds/authoritative parent | element width/signed=declared element width; parent=base; pbs/pbe/br None; array_element true; bounds metadata; exact element query/claims; missing array_element_missing | M4 | F-ARRAY-CONNECTED, F-ARRAY-BOUNDS | F-ARRAY-NEG scalar/packedmd/mismatch/no fabricated |
| T11 | synthesized typed edge / supported net-init | complete contract attached; exact graph facts; no missing_driver; net-init const whole canonical literal + bits exact; expression whole dependency exact + bit legacy_expression_mapping unknown | M5/Q7 | F-DRIVER-CONTRACT-TYPED, F-NET-INIT-CONST, F-NET-INIT-EXPR | contractless negative T12; marker golden rows unchanged |
| T12 | contractless/missing_driver DRIVER edge | explicit UNKNOWN `missing_driver_contract`; empty exact lists; precision unknown; no verify through known source; `no_resolved_driver` unproduced | M5/Q7 | F-NET-INIT-UNSUPPORTED | truly undriven empty exact control; unsupported-specific reasons preserved |
| T13 | DriverRef metadata complete vs incomplete | complete per-ref metadata exact; incomplete deciding ref -> explicit unknown (`missing_driver_contract`/`unknown_layout` deterministic), no node-authority verify through it | M5 | F-DRIVERREF-META | F-DRIVERREF-INCOMPLETE-NEG unknown; class property unknown |
| T14 | task-formal/output shape | call-site destination exact where produced; absent formals `not_found` never verified; no formal nodes; token reserved; limitation owner P215.4f | R7/Q4 | F-TASK-FORMAL-NEG | no fabricated formal nodes; golden control unchanged |
| T15 | old snapshot missing 4d fact-family marker + affected shape | identity resolution preserved if node exists; precision unknown; query_unknown legacy_snapshot_exactness_layout; drivers/loads [], stats 0/conflict unknown, claims unknown; no false exact | M7 | F-SNAPSHOT-4D-LEGACY | fresh 4d marker snapshot exact; 4c legacy flags unchanged/precedence |
| T16 | legacy 4d predicate semantic candidate + ref.select | semantic candidate skipped -> not legacy; non-semantic/ref.select -> legacy token; production ref=None unchanged | R11/M7 | F-LEGACY-PRED | no other legacy flag drift |
| T17 | metadata writer both directions | explicit unknown stays unknown; known complete member/port preserved vs None meta; placeholder filled by known; parent authoritative never downgraded | M2/P2-6 | unit table in §3.6 | 3.3b/2e/3.3c/3.3d controls unchanged |
| T18 | DriverRef incomplete-ref query guard | deciding ref width/signed None -> explicit unknown; complete known controls exact; no false unknown | M5 | F-DRIVERREF-INCOMPLETE-NEG | known controls exact |
```

### 3.5 Invariants, negative controls, forbidden patterns

```text
I1 One authority per axis M1-M7; no duplicate concat/member/target-fact/
   bridge/array resolver; no call-site special case (remove trace.py packed-
   member case); no name/width/(1,0)/(0,0)/suffix guess; no virtual/fabricated
   bit/element/formal nodes.
I2 Exact lists contain only graph ids/facts; conservative/unknown deps only in
   query_unknown.dependencies; exact-only stats never count conservative.
I3 Target-level UNKNOWN (packed mapping, missing_driver_contract, unknown
   layout, legacy snapshot, etc.) yields empty exact lists + precision unknown +
   query_unknown; claims unknown before membership/edge/reachability. Exception
   only T6: independently proven exact direct member/bit facts may remain exact-
   only nodes under an additional parent unknown (never conservative parent ids);
   fanout still empty+unknown per Q2.
I4 Claims verified only from exact target facts; contradicted only when
   negatives are exact (not UNKNOWN); no verify through incomplete DriverRef or
   contractless edge; wrong driver exact controls.
I5 Layout/metadata precedence both directions per §3.6; complete typed member/
   port/array layout not overwritten; explicit unknown never widened; closed
   placeholder shapes stay unknown_layout.
I6 Stats/conflict/claims agree with M3 target facts and M2 projection; driver_count
   distinct target assignment facts; multi/unconditional/conditional deterministic;
   nearest-hop conflict for all precisions; exact-empty vs unknown distinct.
I7 Every producer fact has producer precondition; missing/unsupported -> closed
   enum explicit UNKNOWN (Q7 mapping); contractless edge never silently verified;
   supported net-init never false empty; task-formal producer limitation explicit.
I8 Snapshot 1.0: additive 4d markers + loader flags/guards; old snapshots
   missing markers explicit unknown for affected projections (no false exact);
   fresh snapshots exact; 4c legacy flags retained; SNAPSHOT_VERSION stays 1.0.
I9 Version/golden: query-only Phase 1 no cache/graph bump, graph_sha unchanged,
   query_sha update allowed; actual graph payload change (Phase 0A/0B/2/3 as
   applicable) bumps cache+graph together with enumerated delta; graph_baseline
   JSON recapture in producer phase with delta; no P215.5 query-golden refresh;
   dynamic/function/runtime marker golden rows byte-identical.
I10 R5/port connection A02 unchanged in 4d; P215.4e owns; no 4e/task-formal
   closure claims.
I11 Exact 4c/4b/4a/3.2*/3.3* positive controls unchanged unless explicitly
   superseded in §7/§9 with before-fail proof; no skip/xfail/golden hiding.
I12 Required targeted tests + static gates only; full canonical P215.6.
N1 no fabricated ids; every returned id in graph.
N2 no string/regex semantic decision in new code (scanner clean; iron rule 15).
N3 unknown/legacy/ambiguous/overlap/incomplete/contractless -> explicit UNKNOWN,
   never parent-bus/width/name fallback.
N4 per-row negative controls: non-overlap/participation false blocks parent;
   wrong driver contradicted only when exact; unresolved stays unknown; packedmd
   placeholder/scalar array not promoted; pure-bus bridge no fabricated nodes;
   array bounds mismatch unknown; snapshot old guard unknown.
N5 real conflicts preserved (4a/4b/2e controls); single-assignment chain CF none;
   same-location/conditional controls pinned.
N6 snapshot/legacy controls per marker family; fresh 4d snapshot exact; old 4c
   snapshot affected legacy unknown; 4c five flags precedence retained.
N7 no conditionals/disjunction in matrix expected cells; exact ids/order/fields.
N8 operation gate: Phase 0A/0B before Phase 1 before Phase 2/3; no phase depends
   on later helper; each phase revertable.
F1 Name/suffix/regex/width guesses; virtual nodes; defaults (1,0)/(0,0).
F2 Second concat/literal/member/target/bridge/array implementation; call-site
   patch in trace/profile/verification for one fixture.
F3 Re-enable legacy DRIVER producer; add range_lift/R7-old/new range token (Q1
   rejected); port-connection producer in 4d (P215.4e).
F4 Treat UNKNOWN as empty/verified/contradicted; conservative deps in exact
   list; verify through incomplete/contractless edge.
F5 Hide overrides via parent dedup; count chain nodes as target facts;
   conflict possible on single target assignment.
F6 Fabricate task-formal nodes; claim task-formal closed; claim 4e/A02 closed.
F7 Snapshot v2/SNAPSHOT_VERSION bump; old snapshots silently exact; refresh
   query golden/skip/xfail; omit graph_baseline deltas from producer phases.
F8 Alter 4c legacy flags/reasons/A02 guard/enum mapping without contract tests.
```

### 3.6 Metadata-writer precedence and snapshot marker tables

Metadata-writer precedence (`apply_ref_layout`/`_apply_meta_to_node`; both
directions, P2-6):

| Existing node state | Incoming meta | Action | Reason |
|---|---|---|---|
| explicit authoritative unknown (`layout_source=="unknown"`, no member/port authority) | known width/signed | **keep unknown** (no backfill) | 4c D9 explicit unknown authoritative |
| complete typed packed_member / port / array-element semantic layout | width-None meta from parent chain | **preserve existing layout/extra**; do not write `layout_source` unknown | R3 P1-3 / 3.3d port authority |
| placeholder `None` or `(1,0)` non-authoritative | known semantic width/signed | write known + `layout_source="semantic"` | sole writer fills placeholder |
| known semantic/known declaration | conflicting different known width | keep existing known; emit diagnostic if needed | 3.3b known preserves |
| parent node absent | width-None meta | create explicit unknown node (`width=None`, `layout_source="unknown"`) only if no authority; never fabricate default width | explicit unknown |
| parent node existing authoritative | width-None meta | preserve parent, no sibling downgrade | parent materialization rule |
| complete packed_member parent | later complete struct layout | preserve/refresh only if matching semantic layout (struct pass authority) | p.a/p.b positive controls |

Snapshot marker/fact-family mapping (P1-2; additive 1.0, SNAPSHOT_VERSION 1.0):

| Snapshot marker | Fresh value | Legacy flag | Affected predicate (shared) | Fresh reason | Old-marker-missing reason |
|---|---|---|---|---|---|
| `concat_layout_authority` | `p215.4d-concat-v1` | `legacy_concat_layout` | target/parent/member depends on concat IR/LHS concat/struct literal shape | none (exact/unknown per graph) | `legacy_snapshot_exactness_layout` |
| `bridge_layout_authority` | `p215.4d-bridge-v1` | `legacy_bridge_layout` | target/edge is bridge node/placeholder/CONNECTION bridge shape | none | `legacy_snapshot_exactness_layout` |
| `array_element_authority` | `p215.4d-array-v1` | `legacy_array_element_layout` | target is array root/element/array_count shape | none | `legacy_snapshot_exactness_layout` |
| `driver_contract_authority` | `p215.4d-driver-v1` | `legacy_driver_contract_layout` | deciding edge contractless/missing_driver/synthesized-no-contract/incomplete ref, or initializer target evidenced in expr_trees/assignments with missing typed facts | `missing_driver_contract` (fresh contractless) / unknown_layout (incomplete ref) | `legacy_snapshot_exactness_layout` |

New closed reason kind: `legacy_snapshot_exactness_layout` (one new kind, total
22; existing 21 kinds — including the 5 legacy kinds — semantics unchanged; response enum/rank/
`NEW_QUERY_UNKNOWN_KINDS`/claim unknown_kind/JSON contract/registry/capabilities/
snapshot surface tests updated in Phase 0A same batch; P215.5 docs sync).
Precedence: existing 5 4c legacy kinds higher priority than new kind; legacy
marker kinds before bit_node_missing/unknown_layout/missing_driver_contract.
Old 4c snapshot fixtures per family prove explicit UNKNOWN; fresh 4d snapshots
with current markers prove exact controls.

## 4. Task/design review requirement

Independent read-only **delta design re-review** must review this r4 card before
any implementation; P0/P1 must be closed and re-reviewed (r3 P1-A residual +
r3 P2-1..P2-4 disposition). Implementation then requires independent WIP review and
frozen-tree closure review per CODE_REVIEW_PROTOCOL; design worker does not
self-approve. No code/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX edits in this
design-only phase.

## 5. Exhaustive residual-family inventory (P215.4d scope)

R5 is intentionally absent (P215.4e handoff, §0.2). Ordering links to §6.2.

### R1 — Typed concat endpoints/segments/literals and exact claims

Files/lines:

- `src/sv_query/trace/core/concat_layout.py:27-134` — sole IR flatten/pair/
  signal_part; `_subexpr` (`:73-92`) returns None for literal/unknown subrange;
  `pair` None for width mismatch/unknown (`:95-122`).
- `assign_extractor.py:300-395` `_handle_concat_assign`: only both sides IR
  `Concat`; intermediate nodes `width=(width-1,0)`, parent None (`:367-376`);
  coarse DRIVER edges (`:377-380`); no typed markers/literals; old leaf zip
  unreachable (`:392+`).
- `assign_extractor.py:539-592` `_handle_normal_assign`: `assign h={c,4'hA}`
  normal path yields single coarse `top.c->top.h` edge with Concat IR; non-
  concat RHS concat LHS (`assign {a,b}=c`) goes through normal/concat handlers
  creating synthetic `top.{a,b}` node + `lhs_not_single_ref` unsupported
  contract (probe §2; test_p215_2_5_unsupported.py:10-22; test_p215_3_3c:347-359
  call-assign separate boundary).
- `assign_extractor.py:593-663` `_ref_meta_map/_ensure_source_node`; `:664-698`
  selected destination meta.
- `builder/passes/expression_ir.py:6-24` `_concat_targets` (LHS concat only),
  `:42-67` assignment IR storage, `:92-118` per-location attach.
- `builder/passes/endpoint_compiler.py:120-230` `_parse_literal/_literal_
  mappings/_compile_literal/_compile_repeat`; `:286-310` `_compile_edge` sees
  coarse endpoints (SignalRef(c)/SignalRef(h) width mismatch) -> None;
  `:357-389` markers; `:438-466` apply_endpoint_edge no ResolvedDriver.
- `query/query_provenance.py:898-928` missing target -> `bit_unknown`
  `bit_node_missing`; never consults concat IR/segments.
- `expr_bit_mapping.py:400-480` IR mapping only when target/source nodes exist.
- `query/bit_algebra.py:44-88` `parse_const_token/const_bit_id` (query-side
  parser/helper; see M1 literal authority).
- Tests: `test_p215_4a_query_provenance.py:354-475` concat/literal/struct
  residuals; `test_p215_4c_typed_first_query.py:280-315` F-CONCAT-UNKNOWN;
  `test_p198_4_concat_layout.py:120-180` (2 baseline reds noted §9);
  `test_p198_11_concat_ir.py`; `test_p215_3_3c_call_assign_layout.py:347-359`.

Current/proof gap (probe §2): h bit queries all bit_unknown; direct literal
control exact; LHS remainder y[1]/y[2] bit_unknown with intermediate y[2:1]
parent-None/no metadata; p={x,8'h00} p.b exact empty (literal missing), p.b[0]
bit_unknown; concat LHS non-concat synthetic `top.{a,b}` unsupported; literal
canonicalization split across adapter/get_signal, endpoint_compiler parser and
bit_algebra helper (P2-4).

Target: M1 shared concat plan covers complete layouts (RHS/LHS/literals/nested/
slices; compatible non-concat RHS) using canonical declared destination bits
and shared literal authority (whole literal `W'dVALUE` e.g. `4'd10`, `8'd0`,
`8'd170`, `12'd2651`; bits `1'b0/1'b1`; unsupported x/z/unsized no plan).
h[8]=`1'b0`, h[11]=`1'b1`, h[12]=`top.c[0]`, h[15]=`top.c[3]` exact; whole h
facts include `top.c` + literal `4'd10` segment; LHS remainder y[3]=a[2],
y[2]=a[1], y[1]=a[0], y[0]=b exact; concat-to-struct p.a exact x segment,
p.b exact literal `8'd0`/bits `1'b0`; `assign {a,b}=c` (4-bit c -> 2+2) exact
b=c[1:0], a=c[3:2]; width-mismatch/dynamic/unsupported explicit unknown no
synthetic exact node. P215.3.3c call-assign concat synthetic placeholder stays
unchanged control (no concat IR layout).

Owner: producer M1; query consumes exact facts. Negative controls: direct
literal controls unchanged; repeat/cast controls; mismatch/dynamic unknown; no
fabricated bits; wrong claims contradicted only exact. Ordering/dependency:
**Phase 2**, depends Phase 0A metadata/literal authority + 0B edge contract +
Phase 1 M2/M3 projection; shares M1 with R6.

### R2 — Outer bridge semantic width/parent/bit metadata and typed bridge endpoints

Files/lines:

- `bit_expansion.py:17-137` `expand_bus_conn_bit_bridges`: bus<->bus only both
  have bit nodes (`:53-65`), same-index loop (no LSB offset alignment), no edge
  endpoints; slice branch `:71-137` regex parse, LSB align, creates slice bit
  node `width=None` no parent/pbs/pbe/br (`:119-129`), CONNECTION edge no
  endpoints (`:131-135`), no BIT_SELECT aggregation.
- `bit_expansion.py:344-482` `synthesize_missing_bit_bridges`: mode `one`;
  `ensure_bit` (`:388-413`) width(0,0), parent/pbs/pbe/br; loops `range(w)`
  raw 0..w-1 (`:464-470`, wrong nonzero-LSB); array_count branch `:455-466`
  (R9).
- `connection_extractor.py:455-500` coarse CONNECTION edges no endpoints.
- `query_provenance.py:639-667` width-None bridge -> unknown_layout; placeholder
  range `top.y[7:4]` extra placeholder edge_placeholder.
- Tests: `test_p215_4b_residuals.py:208-227` local/outer bridge;
  `test_accuracy_a1_a2.py` (slice/bus bridge controls, including old pure-bus
  expectation note §9); `test_p198_4_concat_layout.py` not bridge.

Current/proof gap: slice bridge top.y[4]/[7]/whole unknown_layout empty; local
u_sub.y[0] exact `[top.a[0],top.u_sub.a[0]]` depth default/depth1
`[top.u_sub.a[0]]`; pure bus mode-one no bit nodes bit_unknown; nonzero-LSB
mapping wrong raw indices.

Target: M4 bridge builder sets semantic node metadata `(0,0)`/parent declared
bus/pbs/pbe physical index/br/signedness; positional LSB mapping `src_lo+off ->
dst_lo+off` (bus<->bus) and declared slice parent/range offset (bus<->slice);
ascending/nonzero-LSB **bridge mapping** by declared layout (this is the only
sense in which 4d "supports ascending": mapping a declared ascending bridge
range; the general ascending part-select source-offset red
`test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` is NOT in 4d
scope and stays owned by P215.6/separate fix, §9); standalone typed bridge
CONNECTION
endpoints (`src_end`/`dst_end` BitRef/RangeRef or bridge record helper) authored
in Phase 0B; no fabricated nodes when width/offset unknown/mismatch. For slice
fixture: top.y[4] node parent top.y pbs/pbe4 br[4]; depth1 fanin `[top.u_sub.
y[0]]`, default `[top.u_sub.a[0], top.a[0]]`, resolution exact precision bit,
no query_unknown; claim top.y[4]<-top.u_sub.y[0] verified depth1, transitive
top.y[4]<-top.a[0] verified default; local bridge unchanged. Nonzero-LSB
fixture `logic [15:8] y` slice `.y(y[15:12])`: top.y[12] pbs/pbe12 etc driven
by u.y[0] mapped from top.a[0]. Pure bus mode-one no fabricated nodes remains
explicit bit_unknown/unresolved_layout; P215.4e later may add port connection
facts but 4d does not.

Owner: M4 producer; query consumes metadata/bridge edges. Negative controls:
pure bus/unknown width/mismatch no nodes/unknown; placeholder range no exact;
no BIT_SELECT pollution; local bridge exact; 4c A02 guard unchanged (out of
scope). Ordering/dependency: **Phase 3**, depends Phase 0A metadata + Phase 0B
bridge endpoint schema + Phase 1 target facts; shares M4 with R9.

### R3 — Positive/nested/known packed-member layout, member stats/claims, direct-member precedence

Files/lines:

- `builder/passes/struct_layout.py:53-285` member layout creation;
  `:189-225` `_sync_member_refs`; `:361-384` expand_struct_assignments manual
  ResolvedDriver.
- `semantic/layout_resolver.py:359-420` `_write_ref_width/_apply_meta_to_node/
  apply_ref_layout` (`:376-388` unconditional layout_source semantic/unknown);
  `:395-402` parent materialization.
- `semantic/scope_resolver.py:140-146` `_layout_named_value` symbol-based
  member meta width None -> p.a wipe.
- `assign_extractor.py:620-698` source/destination apply_ref_layout.
- `query_provenance.py:531-562` `_classify_packed_member`; `:601-667` typed/
  unmarked/closed placeholder.
- `signal_traversal.py:67-119` dedup; `:121-269` recursive; `:283-303` child
  expansion; `:353-413` member participation/lift; `:573-616` parent bit
  drivers; `:796-899` depth1 `_find_drivers`.
- `expr_bit_mapping.py:578-631` `packed_member_source_participates`,
  `_packed_member_parent_mapping_unknown`, `packed_member_unknown_parent`.
- `trace_common.py:369-414` `_stats_nodes/_parent_edge_counts`; `:439-461`
  `_without_covered_bits/_aggregate_covered`; `:489-619` driver sets;
  `:651-683` `driver_stats_outcome` raw path no target unknown check.
- `signal.py:158-177` fanout target unknown ignored; `:271-276` fanin early
  unknown; `:83-107` `trace()` precision uses classify_node even when unknown
  (P2-7); `graph_session.py:215-266`; `trace.py:545-552` CLI special-case.
- Tests: `test_p215_4b_residuals.py:117-235,320-480`;
  `test_p215_4c_typed_first_query.py:367-420` packed controls;
  `test_p200_03_struct_layout.py` (9 baseline failures P1-3: lines 37,63,89,
  107,119,170,185,201,273).

Current/proof gap (probe §2): direct/nested known member controls exact, but
nested whole s.i/s depth1 [] vs default [d], stats0, claim contradicted; p={x,
8'h00} p.b false exact empty/p.b[0] bit_unknown; explicit p.a[0]=y wipes p.a
layout_source unknown; struct copy p2=p1 direct member edge p1.other->p2.data
but query p2.data []+unknown (9 p200_03 failures); unknown mapping raw stats
1/2 no unknown; fanout/Session parity missing; metadata writer overwrites/
backfills directions undefined.

Target: M2 direct-member precedence (T5/T6 details): exact direct member/bit
facts and exact parent-expansion member edges dominate redundant whole-parent
coarse edge (no unknown; fixes 9 p200_03 cases: p2.data exact `[top.p1.other]`,
p2<-p1.data contradicted, chain p3.data includes p2.data/p1.data/din, port
structs, block/named/generate, single member, nested recursion; unequal
partition/widening negatives stay empty/unknown not verified). If distinct
undecidable parent assignment remains: no direct fact -> empty+unknown; direct
complete fact present -> direct exact nodes retained + unknown+parent deps,
precision unknown, claims unknown; fanout empty+unknown per Q2. M2 projection
+ M3 stats/claims/depth parity for nested/whole members; literal member facts
via R1; metadata writer both-direction precedence §3.6; raw driver_stats
target unknown check; remove trace.py special-case; SignalTracer.trace()
outcome precision parity.

Owner: M2/M3/M6 + metadata writer; graph struct layout owner retains layout.
Negative controls: internal packedmd arr[1] unknown_layout; unknown parent
mapping stays unknown/empty; explicit partial under unknown retains direct
facts but unknown claims; nonparticipating p.b<-x contradicted; parent layout
not wiped; scalar/unpacked struct/array controls exact; marker golden rows
unchanged. Ordering/dependency: **Phase 1** (query/projection) + writer part
**Phase 0A**; literal facts Phase 2; p200_03 controls pass after Phase 1.

### R4 — Target-level whole-target override / whole-bus chain driver facts

Files/lines:

- `trace_common.py:369-461,489-683` stats/driver sets/without_covered_bits/
  driver_stats_outcome; `condition_analysis.py:262-320` conflict facts/analysis;
  `trace.py:581-598` conflict gated by precision bit.
- `signal_traversal.py:39-119,121-269,283-303,370-413` recursive/dedup/child.
- `verification.py:450-490` verify_driver; `_subdriver_claim_unknown`.
- `test_p215_4a_query_provenance.py:381-440`; `test_p215_4b_residuals.py:
  208-248,452-480`; `scope_contract` modules m_same_const/m_same_cond/
  m_multi_branch/m_always_comb/m_always_ff (probe §2 values); `test_p215_2_drivers.
  py` driver contract controls.

Current/proof gap (probe §2): whole w depth1 `[top.a]`/default `[top.a,top.a[3]]`
hides explicit a[4], w<-a[4] transitive contradicted; slice override whole u
hides override; wire_ext b conflict possible chain noise; procedural/conditional
counts currently as probed.

Target: M3 target-fact resolver + Q3 canonical rules: whole w `[top.a,
top.a[4]]`, whole u `[top.a,top.a[7:6]]`; depth1/default both include explicit
target override facts; driver_count=distinct target assignment facts (base+
override = 2; conditional branch groups as one assignment where existing C-243
grouping applies; unconditional counts as existing semantics); multi true iff
>=2 unconditional; conflict possible overlap; claims base/override verified;
wire_ext whole b target fact top.a dc1 multi false CF none (recursive upstream
node at distance>1 allowed but not counted/conflict; claim b<-top.a verified,
b<-4'b1010 transitive verified); chain m/x/y no false CF. Pin Q3/procedural
controls in F-PROCEDURAL-COND-CONTROLS: same_const [1'b0,1'b1] (2,true,false);
same_cond [a,b,c] (3,true,false); multi_branch [a,b,c] (3,false,true);
conditional override y/y[0] [a,b]/[a0,b0] (2,false,true); continuous double
assign y/y[0] [a,b]/[a0,b0] (2,true,false). Remove `_without_covered_bits`
override hiding/`precision=="bit"` gate; rename/document `_legacy_driver_sets`.
Owner query-only. Negative controls: real conflict x=m;x[0]=m[1] possible;
single assignment none; same-root overlap dedup; scalar fills; no fabricated
nodes. Ordering/dependency: **Phase 1**, M3 prerequisite for R3 stats/claims
and R1/R2/R9 target-fact tests.

### R6 — Concat-remainder empty-fanin (closed via M1 materialization ONLY; Q1)

Files/lines: `query_provenance.py:898-928` missing bit; `concat_layout.py:
73-92`; `assign_extractor.py:311-395`; tests `test_p215_3_2g_legacy_deletion.
py:502-520`; `test_p198_4_concat_layout.py:120-180`.

Current/proof gap: y[1]/[2] bit_unknown while covering segment y[2:1] (width
(1,0), parent None) or P2-7 y[2:0] exact carrier exists; verify unknown; 3.2g
R3 assigned bit→range lift to P215.4; Q1 **rejects** range_lift/R7-old.

Target: M1 materializes exact canonical bits for representable concat/remainder
(P2-7 `assign {y[3],y[2:0]}={a[3],a[2:0]}` -> y[0]=a[0], y[1]=a[1], y[2]=a[2],
y[3]=a[3] exact; wide RHS `assign {y1,y0}={a[3:0]}` -> y0[0]=a[0], y0[1]=a[1],
y1[0]=a[2], y1[1]=a[3] exact); unrepresentable/refused concat (width mismatch,
dynamic, unsupported subrange) creates no fabricated bits and queries remain
explicit `bit_unknown` (`bit_node_missing`) or `unresolved_layout`; even if a
metadata-valid covering range node exists, no range-lift/coarse-for-bit answer
(unit synthetic F-COVERING-RANGE-ONLY-NEG stays bit_unknown drivers[] claims
unknown). No range_lift/R7-old, no new resolution token, no JSON contract range token.

Owner M1 producer/query; negative: F-MISSING-BIT y[3] remains bit_unknown;
covering-range-only synthetic stays bit_unknown; refused concat unknown.
Ordering/dependency: **Phase 2** with R1 (same M1); no range-lift phase.

### R7 — Task-formal / no-resolved-driver producer ownership (Q4/Q7)

Files/lines:

- `query_provenance.py:16-64` declares missing_driver_contract (`:31`),
  task_formal_unmodeled (`:32`), no_resolved_driver (`:33`); no producer today.
- `layout_resolver.py:582-596` task formals not modeled; always destination.
- `function_extractor.py` task/function invocation; always_extractor task
  flattening; probe task call edge top.a->top.y unsupported function_summary
  exact/claim verified; top.i/o/t not_found; top.y[0] bit_unknown.
- `net_decl_extractor.py:120-264` net-init edges no ResolvedDriver attach;
  const init `8'hAA` emits no edge; var init `a+1` contractless missing_driver;
  real/unknown `wire w=r` contractless missing_driver.
- `graph_builder.py:239` EndpointBinder(mark_unsupported=True) labels all
  driverless edges missing_driver incl endpoint_compiler typed bit edges
  (`endpoint_compiler.py:438-466` no ResolvedDriver attach).
- `verification.py:211-248` missing_driver guard only source node layout;
  known source continues -> m_const/m_bit claims verify despite missing_driver.
- Tests: `test_p215_2_6_parity.py:64-81` hardcoded counts; `test_p215_2_5_
  unsupported.py:10-22`; `test_p215_3_3b_explicit_unknown.py:108-123`;
  `test_p215_3_2e_function_always_layout.py:165-200,295-303`; `test_p215_3_2g_
  legacy_deletion.py:547-560`.

Current/proof gap (probe §2): synthesized typed edges carry missing_driver;
net-init const false known-empty; expression contractless missing_driver exact
whole; real/unknown net-init contractless; task formals absent not_found/token
unproduced; Q7 mapping not implemented; hardcoded census counts.

Target:
- M5 synthesized typed edges attach complete DriverRef/endpoints/markers ->
  no missing_driver label; exact graph facts/claims remain exact.
- Supported net-init shapes through shared contract writer: const whole/bit
  (`wire [7:0] w=8'hAA` -> canonical literal driver `8'd170`, bits exact
  `1'b0/1'b1`, whole/bit claims exact); direct copy (`wire w=a` -> direct
  contract/endpoints/typed bits exact); accepted expression IR where mapping
  supported exact bits; unsupported/real/unknown/array-unresolved net-init
  (e.g. `wire w=r` real, `wire [15:0] w=arr[0]` unpacked element unresolved)
  stay contractless graph `missing_driver` (preserve test_p215_3_3b control) and
  query/claims map explicit UNKNOWN `missing_driver_contract`; expression
  `wire v=a+8'h1` (Add not accepted IR) contract attaches complete whole
  dependency/endpoints but bit query explicit UNKNOWN `legacy_expression_mapping`
  deps `[top.a]`; whole v `[top.a]` exact dependency verified (no missing_driver
  label).
- Q7 deterministic mapping (existing 21 driver-contract kinds unchanged; one
  additive legacy-snapshot kind §3.6): contractless/missing_driver
  DRIVER edge -> `missing_driver_contract` target/claim unknown, empty exact
  lists, precision unknown; `no_resolved_driver` reserved/unproduced; unsupported
  specific reasons/markers unchanged (function_summary/dynamic_source/
  unresolved_source/runtime/function/dynamic marker rows byte-identical);
  truly undriven no-edge signal exact known-empty control.
- Task-formal Q4: documented limitation; no fabricated formal nodes; call-site
  destination exact where extractor produces; absent formal queries not_found
  never verified; `task_formal_unmodeled` reserved/unproduced; negative tests;
  owner is P215.4f (precondition P215.4d); 4d does not claim closed.
- Adapt hardcoded tests §9 (test_p215_2_6_parity counts/predicates, scope
  census, test_p215_2_5_unsupported concat synth, test_p215_3_3b real net-init
  control, function always if needed).

Owner producer M5 + query Q7; task-formal owner P215.4f. Negative
controls: contractless synthetic edge unknown missing_driver_contract; truly
undriven empty exact; unsupported marker rows unchanged; task-formal negative;
old snapshot driver marker legacy kind. Ordering/dependency: contracts **Phase
0B** (producer) + Q7 query mapping **Phase 1**; P1-2 marker **Phase 0A**.

### R8 — Expression/per-ref DriverRef metadata completeness (3.3b)

Files/lines:

- `scope_resolver.py:140-146` `_layout_named_value` symbol declaredType; `:286-
  298` hierarchical/interface/MemberAccess layout symbol-based; `:861-910`
  `_collect_leaf_metas/_resolved_ref_meta/resolve_expr` fallback width/signed
  None.
- `layout_resolver.py:359-420` writer precedence (R3/P2-6).
- `driver_contract.py:1-145` DriverRef fields/factory.
- `assign_extractor.py:593-663`; `always_extractor.py:219-310`;
  `struct_layout.py:189-225`; `function_extractor.py:845-860`.
- `verification.py:196-261` ref layout/unknown-driver-ref guard.
- `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:432-460`; `P215_3_2E_CLASS4_LAYOUT.md`
  per-leaf metadata (closed) residual moved 4d.

Current/proof gap (probe §2): hierarchical/interface refs/dst_refs width+/
signed None while nodes known (transitive claims verified through them);
class property unknown; multi-ref concat/ternary/select widths present; cast
leaf signed declaration; p.a writer wipe (R3); missing_driver real net-init
control; no complete both-direction writer table.

Target: M5 shared scope/layout resolver completes per-ref metadata for
hierarchical instance signals/ports/members via port/declaration authority,
interface member keys via interface/port layout authority, struct/union/packed
members via struct layout, expression leaves/selects/casts/ternary via semantic
leaf/select result layout (packed_dims/select/array_element); class property via
semantic class authority when available; unresolved symbols remain width/signed
None explicit unknown. Writer precedence both directions per §3.6 (existing
unknown never widened; known complete member/port preserved against None meta;
placeholder filled by known; parent never downgraded). Query incomplete-ref
guard: deciding ref width/signed None => explicit UNKNOWN
`missing_driver_contract` (contractless) or `unknown_layout` (layout unknown)
deterministic rule; no node-authority verify through incomplete ref; complete
known controls remain exact (P215.3.2d/SPI/4a/4b/3.3b/2e/3.3c/3.3d unchanged).
No width/name guessing; cast leaf signed declaration documented; expression
cast result handled by IR mapping.

Owner shared resolver/writer/query guard. Negative controls: F-DRIVERREF-META
known exact; F-DRIVERREF-INCOMPLETE-NEG unknown never verified; class property
unknown; legacy snapshot driver marker; 3.3b/2e controls unchanged. Ordering/
dependency: resolver/writer **Phase 0A**; query guard **Phase 1**; snapshot
driver marker Phase 0A/0B.

### R9 — Connected instance-array producer metadata (closure P2-1; P2-1 array bounds)

Files/lines:

- `bit_expansion.py:455-466` array_count bridge; `ensure_bit` `:388-413`
  width(0,0)/parent/pbs/pbe/br raw i; `:464-470` loop raw 0..w-1.
- `graph_builder.py:41-51` `_array_element_meta/_backfill_array_element_width`
  only repairs None/(1,0), not (0,0); `:551-617` `_semantic_array_symbols/
  _mark_array_base/_mark_unpacked_arrays/_fix_array_element_widths`.
- `connection_extractor.py:501-525` `_build_port_node` array_count extra only;
  no array bounds metadata; `layout_resolver.py` port/array layout authority
  currently exposes array_count, not lower/upper bounds.
- Tests: `test_p197_22_array_range.py:78-92` pins connected array unknown;
  `test_p197_24_array_precision.py` direct-array only; closure P2-1.

Current/proof gap (probe §2): top.mem[0..3] width(0,0) parent top.mem pbs/pbe
0..3 br[i] array_element; top.u.o[0] (31,0)/[1..3](0,0) pbs i; query
top.mem[0] unknown_layout; P197.24 connected fixture de-scoped; array index/
bounds authority absent (P2-1 nonzero-lower/descending/mismatch not handled).

Target: M4 array-element contract: declared unpacked array bounds/lower bound/
direction/count resolved from shared declaration/port layout authority
(additive `array_bounds` metadata; e.g. `[0:3]` count4 lower0, `[1:4]` lower1,
`[3:0]` descending); array element node parent=array base, width/signed=declared
element width, `bit_range/parent_bit_start/parent_bit_end=None`,
`extra.array_element=True` (dynamic marker if dynamic), index identity from
structural connection/selection and declared bounds mapping (never pbs/pbe);
bridge/connection array mapping uses declared index sequence (e.g. connection
order maps to declared elements; lower-bound/descending mapping by declared
indices; no raw 0..w-1). Existing element top.u.o[0] normalized to same
contract. `_fix_array_element_widths`/shared helper repairs bridge placeholder
(0,0) only with declared element width, clears bit metadata for array elements,
preserves semantic element width; bounds/width/count mismatch -> explicit
unknown no fabricated elements. Queries: top.mem[0] exact element bus precision
bus coarse false, drivers connection/target facts (`top.u.o[0]`, `32'd1` or
canonical literal `32'd1`? fixture `32'h1` normalizes `32'd1`; pin exact literal
in matrix), claim mem[0]<-u.o[0] verified; whole mem `[top.u.o]`; mem[9]
array_element_missing; P197.22 updated exact, P197.24 connected CLI precision
control restored. Array bounds tests: `logic [31:0] mem [1:4]` lower1 element
mapping; `logic [31:0] mem [3:0]` descending; count mismatch bridge -> unknown.
Owner M4 producer/graph builder/connection metadata; query precedence unchanged.
Negative controls: missing element array_element_missing; scalar `(0,0)` array
known scalar; packedmd arr[1] placeholder unknown_layout; output-port width
None unknown; bounds unavailable/count mismatch explicit unknown no fabricated.
Ordering/dependency: **Phase 3** with R2; depends Phase 0A metadata/array
authority + Phase 0B bridge endpoint schema + Phase 1 target facts; graph
payload change bump/recapture; old snapshot array marker guard.

### R10 — Packed-member fanout/Session UNKNOWN projection (closure P2-3; Q2; P2-7)

Files/lines:

- `signal.py:158-177` `_resolve_fanout_target` merges packed-member unknown
  into target.unknown; `trace_fanout_outcome` `:119-156` ignores it; `:83-107`
  `trace()` computes precision from classify_node even when unknown; `:271-276`
  fanin early unknown.
- `graph_session.py:215-266` uses outcome unknown (fanout outcome lacks it);
  `trace.py:545-552` CLI special-case precision only; compact trace row.
- Tests: `test_p215_4c_typed_first_query.py` F-PACKED/F-TRACE-DETAILED/
  F-PROFILE; `test_p215_4b_residuals.py:320-480`.

Current/proof gap (probe §2): fanin p.a/p.b unknown packed_member_unknown_
mapping; fanout loads `[top.ya]/[top.yb]` unknown None; CLI precision unknown
special-case no query_unknown; GraphSession precision bus no query_unknown;
`trace()` precision classify layout even when unknown.

Target: M6 Q2: `trace_fanout_outcome` propagates target unknown
`packed_member_unknown_mapping` absorbing parent-derived loads and returns
exact-only empty nodes + unknown (mirror fanin); exact direct graph edges remain
inspectable via graph API; remove trace.py special-case; compact/profile/
evidence/consistency/GraphSession/CLI/SignalTracer.trace() all report precision
unknown + query_unknown parity; `trace()` precision uses outcome unknown (if
unknown -> precision unknown) and preserves exact controls. Positive exact
packed-member fanout (`top.s.f -> top.o`) exact no unknown; unknown parent child
p.a[0] parity; no verified/contradicted; golden marker rows no-delta.
Owner M6 query projection; no graph producer; Phase 1 query_sha update; no
cache/graph bump. Negative controls: exact member fanout exact; no marker-only
query_unknown on golden rows; GraphSession vs CLI parity.

### R11 — Latent `_legacy_element_pred` refactor note (closure P2-4)

Files/lines: `query_provenance.py:238-253` `_legacy_element_node/_legacy_
element_pred`; `:315-338` evaluate_legacy_unknown; production callers grep pass
ref=None (query_provenance 390/399/497/628/988, verification 350/355,
session_ops via resolver); `569d6e06` refactor note.

Current/proof gap (probe §2): semantic element node + ref.select returns True
and legacy_snapshot_element_layout; pre-refactor returned false; latent only.

Target: restore per-candidate skip semantics: iterate candidates `(node_id,
ref.id)`; if candidate node has semantic `layout_source=="semantic"` skip that
candidate's ref.select check (`continue`); check `_legacy_element_node`/ref.
select only non-semantic/missing candidates; all semantic -> False; add unit
tests semantic+ref.select None/False, non-semantic/ref.select legacy, fresh
flags false unchanged; production ref=None unchanged. Owner query_provenance;
Phase 0A independent; no version impact.

## 6. Deletion/change strategy and sequencing

### 6.1 What changes/remains (scope R1–R4/R6–R11)

```text
Producers/authorities changed:
  M1 concat_layout + assign_extractor/expression_ir/endpoint_compiler literal/
     repeat/edge factory (one plan/literal authority; remove synthetic concat
     exact identity; call-assign 3.3c synthetic boundary retained).
  M2 scope_resolver/layout_resolver metadata writer precedence + per-ref
     metadata; query member/range projection; no unknown overwrite.
  M3 new shared target driver-fact resolver in query (query_provenance or
     query/target_facts.py imported by query_provenance) consumed by traversal/
     stats/conflict/claims/session; retire _without_covered_bits override
     hiding/precision-bit conflict gate; document _legacy_driver_sets.
  M4 bit_expansion bridge node/metadata/typed bridge endpoints + array element
     contract/array bounds authority; graph_builder array metadata helper;
     connection_extractor array_count/bounds only (no port connection producer).
  M5 endpoint_compiler typed edge contract writer + net_decl_extractor net-init
     contracts + scope_resolver per-ref metadata + verification/query incomplete-
     ref/contractless reason mapping (Q7).
  M6 signal fanout unknown propagation/trace() parity; remove trace.py special-
     case; projections consume QueryOutcome.
  M7 graph/models.py + snapshot_manager.py additive 4d markers/legacy flags +
     query_provenance evaluate_legacy_unknown predicates/new reason kind +
     registry/JSON contract tests.
  R11 _legacy_element_pred skip fix.
Consumers: query_provenance/signal_traversal/signal/expr_bit_mapping/bit_drivers/
  verification/session_ops/consistency/load/covergroup; trace_common/trace/
  trace_profile/trace_evidence/_bit_args/paths/dataflow/constraints/covergroups/
  frontier/locate_graph; graph_session/session/_session_ops/unified_tracer;
  _registry/capabilities; tests/baselines.
Must remain: 4c QueryOutcome/QueryUnknown/TargetOutcome authority, exact-only
  lists, UNKNOWN-first claims, 5 legacy flags, A02 token/guards unchanged (R5
  P215.4e), marker-only dynamic/function/runtime golden behavior, no snapshot
  v2, single synthesized DRIVER producer/ CONNECTION-only bridges from 3.2f/g,
  all exact 4c/4b/4a/3.2*/3.3* controls except enumerated superseded rows.
```

### 6.2 Phases/gates (P1-1 fixed; acyclic)

```text
Step 0 design gate: independent delta design re-review of r4 closes P0/P1; scheduler
confirms Q1-Q7/scope split (recorded in PLAN). No implementation before.

Phase 0A — Shared metadata/snapshot/legacy prerequisites:
  M2/M5 metadata-writer precedence §3.6 both directions + per-ref DriverRef
  metadata completion (R8 producer) + R11 legacy predicate + M7 additive 4d
  snapshot marker machinery/loader flags/new legacy reason kind/old-snapshot
  predicates (+ JSON contract/registry/capability tests for new kind if approved).
  M7 activation is phase-gated: Phase 0A emits NO family authority marker, so
  its snapshots are legacy-unknown for all four families (never false exact for
  not-yet-produced families).
  Gate: writer precedence unit table, per-ref hier/interface/struct/class/
  select controls, legacy pred unit, old 4c snapshot fixtures per fact family
  -> legacy_snapshot_exactness_layout unknown; phase-boundary snapshot test
  (0A: no family fresh; not-yet-produced families legacy-unknown); fresh marker
  controls exact where produced; 3.3b/2e/3.3c/3.3d controls; static gates.
  Version: if serialized metadata/
  snapshot payload changes are graph payload changes, record actual diff and
  bump cache/graph together only if graph payload changes; additive snapshot
  keys alone keep SNAPSHOT_VERSION 1.0.

Phase 0B — Driver-contract + bridge-endpoint prerequisites:
  M5 synthesized typed edge contract writer + supported net-init const/direct/
  accepted-expression contracts + Q7 reason mapping implementation; M4
  standalone bridge CONNECTION endpoint schema/helper (no bridge/port producer);
  driver_contract_authority marker emitted fresh from this phase.
  Gate: synthesized typed edges no missing_driver; net-init const/expr/
  unsupported controls; contractless synthetic edge -> missing_driver_contract;
  disposition count tests updated/enumerated; bridge endpoint schema unit
  roundtrip; marker golden rows unchanged; static. Version: actual graph edge
  extra/net-init payload change -> bump cache/graph + fingerprint delta.

Phase 1 — Query core (depends 0A+0B; query-only):
  R4 M3 target facts/Q3/P2-3 controls; R3 M2 projection/direct-member
  precedence/nested stats/claims/depth (p200_03 9 controls); R10 M6 Q2
  fanout/Session/trace parity; R8 incomplete-ref query guard; R7 contractless
  query mapping.
  Gate: F-WHOLE-*, F-PROCEDURAL-COND-CONTROLS, F-PACKED-*, F-STRUCT-COPY-*,
  F-ARRAY? (pre-producer controls), F-DRIVERREF-INCOMPLETE-NEG, F-NET-INIT-
  UNSUPPORTED query; p200_03 all pass; 4a/4b/4c/2e/3.2/3.3 affected; static.
  Version: query-only, no cache/graph bump, graph_sha unchanged; query_sha
  baseline update allowed/enumerated (P2-5); no P215.5 golden refresh.

Phase 2 — Concat producer (depends 0A+0B+Phase 1; payload change):
  R1 M1 concat plan materialization/literal authority/struct literal member
  facts/concat LHS non-concat compatible/mismatch unknown; R6 exact via M1
  only (no range_lift/R7-old); adapt p198_4 concat row, p215_2_5 concat synthetic, p215_3_3c
  boundary control documented; old snapshot concat marker guards.
  Gate: F-CONCAT-*, F-NET-INIT-CONST/EXPR (literal facts), F-STRUCT-COPY?; direct
  literal controls; P2-7 exact; F-COVERING-RANGE-ONLY-NEG; graph_baseline
  recapture enumerated delta; cache+graph bump together; fingerprint graph_sha+
  query_sha; static.

Phase 3 — Bridge/array producer (depends 0A+0B+Phase 1; payload change):
  R2 M4 bridge metadata/endpoints/LSB mapping; R9 array-element contract/
  bounds/index authority; P197.22/24 updates.
  Gate: F-BRIDGE-*, F-ARRAY-*; local bridge controls; pure-bus negative;
  array bounds lower/descending/mismatch; graph_baseline enumerated delta;
  cache+graph bump; fingerprint graph_sha+query_sha; static.

Final: freeze; independent WIP review; frozen-tree closure review; scheduler
bookkeeping only. P215.4e starts after 4d closure (separate design review/gate).
No full canonical (P215.6).
```

Rollback/proof obligations:

```text
O1 Phase/commit-local revert to previous closed tree (no phase consumes later
   helper; 0A->0B->1->2->3; 2/3 independent after 1).
O2 Freeze r1-corrected exact controls + 4a/4b/4c/3.2*/3.3* controls; enumerated
   superseded rows only with before-fail proof; no skip/xfail/golden hiding.
O3 Every changed matrix row fails at a52fa9ed/f3d3a327 (non-vacuity) and has one
   deterministic expected value; controls pass before/after.
O4 No deletion of coarse carriers until M1 replacement exists; refused concat
   explicit unknown; no range_lift/R7-old; no legacy producer resurrection.
O5 Producer payload change: per-field graph delta before baseline recapture/
   bump; query-only Phase 1 leaves graph_sha unchanged, may update query_sha;
   snapshot SNAPSHOT_VERSION 1.0; old snapshot guard tests.
O6 Conservative deps never in exact drivers/loads/stats; T6 direct exact facts
   only when complete contract; unknown parity all projections.
O7 New producer/target need outside 4d -> explicit residual/P215.4e/P215.4f/
   P215.5/P215.6, no call-site guess.
P1 inventory grep: one M1-M7 authority each, no duplicate fallback/resolver.
P2 every id in graph; no fabricated nodes; deps only query_unknown.dependencies.
P3 all §7 rows exact/unknown projections parity CLI/compact/GraphSession/
   profile/evidence/consistency/--bits/paths/dataflow/impact/claims.
P4 exact controls unchanged unless superseded; no false unknown/verified.
P5 old snapshot 4d markers/guards per family; fresh exact.
P6 versions/baselines/snapshot as §10; marker rows byte-identical.
P7 targeted tests + static gates pass; no full canonical.
```

## 7. Variant matrix (deterministic; Before at base a52fa9ed = f3d3a327)

Every changed row has one exact expected outcome; no conditional branch,
no disjunction, no deferred expectation.
Literal ids canonical decimal `W'dVALUE` whole, `1'b0/1'b1` bit. Fields:
resolution/precision/coarse/drivers order/DC/MD/conditional/CF/query_unknown/
claims/depth1/default/projection parity.

| ID | RTL / setup / query | Before | Expected after (deterministic) | Controls/assertions |
|---|---|---|---|---|
| F-CONCAT-RHS-LITERAL | `logic [3:0] c; logic [15:8] h; assign h={c,4'hA};` fanin h[8],h[11],h[12],h[15], whole h; direct `logic [11:0] d; assign d=12'hA5B;` d[11] control; `logic [7:0] d8; assign d8=8'hAB;` whole d8 control | h all `[]` bit_unknown bit_node_missing; whole h `[top.c]`; claims unknown; d[11]=`1'b1` exact/verified; d8 `[8'd171]` | h[8]=`1'b0`, h[11]=`1'b1`, h[12]=`top.c[0]`, h[15]=`top.c[3]` exact bit precision coarse false no query_unknown DC1 MD false CF none; claims exact driver verified/wrong contradicted; whole h exact target facts `[top.c, 4'd10]` (canonical order source refs then literal segment) precision bus; d[11]/d8 controls exact unchanged | direct literal controls unchanged; no fabricated ids; literal `4'd10`; wrong claim contradicted |
| F-CONCAT-LHS-REMAINDER | `assign {y[3],y[2:0]}={a[2:0],b};` fanin y[3],y[2],y[1],y[0], claims; wide `assign {y1,y0}={a[3:0]};` | y[3]=a[2], y[0]=b exact; y[1]/[2] `[]` bit_unknown; intermediate y[2:1] parent None; wide test expects old coarse `a[1:0]` | y[3]=`top.a[2]`, y[2]=`top.a[1]`, y[1]=`top.a[0]`, y[0]=`top.b` exact bits parent y pbs/br canonical, DC1 CF none; claims exact; wide y0[0]=`top.a[0]`, y0[1]=`top.a[1]`, y1[0]=`top.a[2]`, y1[1]=`top.a[3]` exact | mismatch/dynamic concat explicit unknown; no fabricated bits; test_p198_4 wide row superseded |
| F-CONCAT-LHS-NONCONCAT | `input logic [3:0] c; output logic [1:0] a,b; assign {a,b}=c;` fanin a,b,a[0],b[0]; width mismatch `output [1:0] a,b; input [1:0] c; assign {a,b}=c;` negative | synthetic edge top.c->top.{a,b}; a/b `[]`; synthetic unknown_layout | compatible: `top.b[0]=c[0]`, `top.b[1]=c[1]`, `top.a[0]=c[2]`, `top.a[1]=c[3]`; whole a/b target facts exact slices; claims exact; no synthetic `top.{a, b}` exact node; mismatch: resolution/query UNKNOWN `unresolved_layout`, drivers `[]`, no synthetic node exact, claim unknown | test_p215_2_5_unsupported adapted with mismatch explicit unknown; test_p215_3_3c call-assign synthetic control unchanged (different RHS function boundary); no fabricated segment nodes |
| F-CONCAT-STRUCT-MEMBER | `t_t p; assign p={x,8'h00}; ya=p.a; yb=p.b;` fanin/stats/claims p,p.a,p.b,p.b[0]; control p.a<-top.x | p.a `[top.x]` exact; p.b `[]` exact bus stats0 claim p.b<-x contradicted; p.b[0] bit_unknown; p whole `[top.x]` | p.a exact `[top.x]` precision bus DC1 MD false CF none; p.b exact whole-literal driver `[8'd0]` precision constant coarse false DC1 MD false CF none stats1; p.b[0..7] exact `1'b0` bit precision; claim p.b<-8'd0 verified, p.b[0]<-1'b0 verified; p.b<-top.x still contradicted; whole p exact target facts `[top.x, 8'd0]` precision bus | literal canonical 8'd0/1'b0; no virtual ids; nonparticipation contradiction preserved; stats consistent |
| F-BRIDGE-SLICE | `sub u_sub(.a(a),.y(y[7:4]))`, sub body `assign y[0]=~a[0]; assign y[1]=~a[1]; assign y[2]=~a[2]; assign y[3]=~a[3];` (legal per-bit SV; no generate required); query top.y[4] depth1/default, metadata, claims; local u_sub.y[0] control | top.y[4] widthNone parentNone -> `[]` unknown_layout; local depth1 `[top.u_sub.a[0]]`, default `[top.a[0],top.u_sub.a[0]]` | top.y[4] node width(0,0) parent top.y pbs=pbe=4 br`[4]`; depth1 drivers `[top.u_sub.y[0]]`, default `[top.u_sub.a[0],top.a[0]]`; resolution exact precision bit coarse false no query_unknown; claim top.y[4]<-top.u_sub.y[0] depth1 verified; transitive top.y[4]<-top.a[0] verified default; local control unchanged | placeholder metadata-less top.y[7:4] yields no exact bit; wrong bit claim contradicted; top.y[3] no pollution |
| F-BRIDGE-BUS-LSB | `input [7:0] a; output [15:8] y; sub u(.a(a[3:0]),.y(y[15:12]))` with sub `assign y=a`; query top.y[12] metadata/depth1/default/claim; negative width mismatch/unknown slice | top.y[12] widthNone -> `[]` unknown_layout; bridge raw 0..w-1 index mapping wrong -> top.a[0] slice carrier has no exact bit node (bit_unknown) | top.y[12] node width(0,0) parent top.y pbs=pbe=12 br`[12]`; mapping y[12]<->u.y[0], ..., y[15]<->u.y[3]; depth1 `[top.u.y[0]]`; default `[top.u.a[0],top.a[0]]`; exact bit precision; claim y[12]<-u.y[0] depth1 verified, y[12]<-top.a[0] transitive verified; width mismatch/unknown -> no bridge node, explicit bit_unknown/unresolved_layout | positional declared LSB/offset; ascending bridge mapping covered in unit mapping (general ascending part-select red out of 4d scope, §9); no fabricated nodes on mismatch |
| F-BRIDGE-NEG | pure bus `sub u(.a(a),.y(y))` mode one; unknown-width bus; mismatched slice width | pure bus bit y[3]/u.y[3] bit_unknown; whole y `[top.u.y]` | pure-bus mode-one bit y[3]/u.y[3] `[]` bit_unknown; unknown-width bus bit `[]` unresolved_layout; mismatched slice width `[]` unresolved_layout; drivers[] claims unknown in all three; whole y exact `[top.u.y]` unchanged; no parent-bus fallback | no node synthesis; legacy snapshot bridge marker guard test separate |
| F-PACKED-MEMBER-CONCAT | packed member concat `p={x,8'h00}` (same facts as F-CONCAT-STRUCT-MEMBER) plus direct `s.f=d; s.g=d[0];` | direct s.f/s.g exact; p.b empty | direct s.f bus/s.g bit exact unchanged; concat p member exact literal `[8'd0]`/bit `1'b0` as F-CONCAT-STRUCT-MEMBER; stats/claims exact | no regression direct/nested unpacked/struct-array controls |
| F-PACKED-MEMBER-BITCHILD | `p={x,8'h00}; assign p.a[0]=y;` fanin p,p.a,p.a[0],p.b, stats/claims; unknown parent `p=ext(x); assign p.a[0]=y;` | p.a wiped layout_source unknown -> p.a/p unknown_layout; p.a[0] `[top.y]` only; unknown parent p.a[0] precision unknown claim unknown | known parent: p.a stays known member bus (complete layout_source preserved, no wipe); p.a[0] exact drivers `[top.x[0], top.y]` (base then override per Q3), DC2 MD true CF possible; p.a whole `[top.x, top.y]` (base then override); p whole `[top.x, 8'd0, top.y]` (base concat facts then override); claims p.a[0]<-top.x[0] verified (base coverage), p.a[0]<-top.y verified (override); p.b `[8'd0]` unchanged; unknown parent: p.a[0] drivers exact direct `[top.y]` + query_unknown packed_member_unknown_mapping deps `[top.p]` precision unknown claims unknown; fanout empty+unknown; no wipe | known parent layout preserved; unknown parent direct exact fact retained under T6; p.b literal control; no false verified/contradicted |
| F-PACKED-MEMBER-NESTED-WHOLE | both-driven nested fixture `s.i.f=d; s.i.g=d[0];` fanin s,s.i,s.i.f depth1/default stats/claims; separate partial g-only control `s.i.g=d[0]` (f undriven) | s.i/s depth1 [] vs default [d]; stats0; claim contradicted; s.i.f exact | both-driven: s.i/s depth1 and default `[top.d, top.d[0]]` (two distinct target assignment facts, f driven by whole d and g by d[0]) precision bus DC2 MD true cond false CF none; s.i stats count2 multi true cond false conflict none, s count2; claims s.i<-top.d verified, s.i<-top.d[0] verified; s.i.f `[top.d]` exact bus; s.i.g `[top.d[0]]` exact bit; partial g-only control (separate fixture, f undriven): s.i.g `[top.d[0]]` exact, whole s.i/s `[top.d[0]]` count1, no fabricated f-bit driver, claim s.i<-top.d not verified (partial) | internal packedmd arr[1] unknown_layout; no depth/claim/stats mismatch; exact controls |
| F-STRUCT-COPY-DIRECT-MEMBER | `a_t p1; b_t p2; assign p1.data=din; p1.other=8'hAA; assign p2=p1; dout=p2.data;` fanin p2.data depth1/default claims/stats; chain p3=p2; p200_03 port `input t_t p; wire t_t p1,p2; assign p1=p; assign p2=p1; assign q=p2;`; block/named local `t_t a,b; a.data=din; b=a;`; generate `b.data=din; a=b;`; unequal partition/widen negatives | p2.data `[]` + packed_member_unknown_mapping (9 p200_03 failures) | p2.data depth1/default `[top.p1.other]` exact (direct member edge), excludes `top.p1.data`; claim p2.data<-p1.data contradicted, p2.data<-p1.other verified; chain p3.data depth1 `[top.p2.data]`, default `[top.p2.data, top.p1.other]`; port q.data depth1 `[top.p2.data]`, default `[top.p2.data, top.p1.data, top.p.data]`; block/named b.data depth1 `[top.a.data]`, default `[top.a.data, top.din]`; generate a.data depth1 `[top.b.data]`, default `[top.b.data, top.din]`; unequal/widen d.a/b.data empty + claim not verified (unchanged negative) | closes 9 p200_03 tests; direct member edge survives parent unknown per M2; no fabricated exact on unequal/widen; stats/claims consistent |
| F-PACKED-UNKNOWN-STATS | `p=ext(x)` unknown parent mapping; fanin p.a/p.b, raw driver_stats_outcome(graph,sig), CLI/stats/claims | fanin unknown packed_member_unknown_mapping; raw stats count1/2 multi true no unknown | fanin unknown packed_member_unknown_mapping deps [top.p], drivers[] exact-only, precision unknown; raw/outcome stats count0 multi false conditional false unknown same kind; CF unknown; claims unknown; profile counts0/unknown | exact member controls no unknown; no conservative ids counted; marker function golden row unchanged |
| F-PACKED-FANOUT-PARITY | same fixture fanout p.a/p.b, CLI/compact/profile/GraphSession loads/drivers, SignalTracer.trace() | fanout loads [ya]/[yb] unknown None; CLI precision unknown no query_unknown; GraphSession precision bus; trace precision layout | fanout outcome empty loads `[]` + precision unknown + query_unknown packed_member_unknown_mapping deps [top.p]; CLI/compact/profile/GraphSession/SignalTracer.trace() parity; exact member fanout `s.f->o` exact loads [o] no unknown | direct graph edge p.a->ya still via graph API; no false verified/contradicted; exact parity |
| F-WHOLE-OVERRIDE | `w=a; w[3]=a[4];` whole w depth1/default, w[3], stats/conflict, claims w<-a[4],w<-a[3],w<-a[0],w<-wrong | whole depth1 [top.a], default [top.a,top.a[3]] CF possible hides a[4]; w[3] [a3,a4] CF possible; w<-a[4] contradicted | whole w depth1/default `[top.a, top.a[4]]` (base then override), DC2, MD true (both unconditional), CF possible; claim w<-a[4] verified, w<-a[3] verified (base coverage), w<-a[0] verified, w<-wrong contradicted; w[3] `[top.a[3],top.a[4]]` CF possible unchanged | canonical base/override order; no redundant a[3] whole driver; single assignment none control; real conflict control |
| F-WHOLE-SLICE-OVERRIDE | `u=a; u[1:0]=a[7:6];` whole u depth1/default, u[1:0], u[0], claims/stats | whole u `[top.a]` hides override; u[0] `[a0,a6]`; u[1:0] `[a7:6]` | whole u `[top.a, top.a[7:6]]` (base then override), DC2 MD true CF possible; claim u<-a[7:6] verified, u<-a[6] verified via override coverage, u<-a[0] verified via base, wrong contradicted; u[0] `[a0,a6]` unchanged; u[1:0] `[a7:6]` exact | fixed base/override order; overlap conflict; single assignment none |
| F-WHOLE-CHAIN | `a=4'b1010; b=a;` whole a,b depth1/default stats/conflict/claims; `m=4'hA;x=m;y=x;` | whole b default [4'b1010,top.a] CF possible DC1 MD false; depth1 [top.a]; claim b<-4'b1010 verified; chain y [const,m,x] | whole b depth1 `[top.a]`, default `[4'b1010, top.a]` with 4'b1010 distance2 provenance; DC1 MD false CF none; claim b<-top.a verified, b<-4'b1010 transitive verified; whole a `[4'b1010]` DC1 CF none; chain y DC1 MD false CF none; bit y[0] `[1'b0,top.m[0],top.x[0]]` DC1 CF none unchanged | real conflict x=m;x[0]=m[1] CF possible; depth1/default provenance pinned; chain nodes not counted target facts |
| F-PROCEDURAL-COND-CONTROLS | scope shapes same_const, same_cond, multi_branch, conditional override, continuous double assign (probe §2) | current counts/lists as probe | same_const q `[1'b0,1'b1]` count2 multi true cond false CF possible; same_cond q `[top.a,top.b,top.c]` count3 multi true cond false CF possible; multi_branch q `[top.a,top.b,top.c]` count3 multi false cond true CF none (sel/!sel arms mutually exclusive); conditional override y `[top.a,top.b]` count2 multi false cond true CF possible (conditional b overlaps base a when sel); continuous double assign y `[top.a,top.b]` count2 multi true cond false CF possible; bit y[0] same counts/lists | deterministic M3 grouping; no merged same-location assignments; conditional arms group; real conflict controls |
| F-CONFLICT-CONTROL | `m=a; x=m; x[0]=m[1];` x[0]; real overlap `w=a;w[0]=a[1]` etc | real conflict possible preserved | unchanged CF possible drivers/claims; target facts distinct assignments counted; single assignment chain none | 4a/4b conflict controls unchanged; no hidden conflict |
| F-CONCAT-REMAINDER-EXACT | P2-7 `assign {y[3],y[2:0]}={a[3],a[2:0]};` fanin y[0..3], whole y, claims; old wide `assign {y1,y0}={a[3:0]}` | y[0..2]/y[1]/[2] `[]` bit_unknown; verify unknown; old wide expects coarse a[1:0] | y[0]=`top.a[0]`, y[1]=`top.a[1]`, y[2]=`top.a[2]`, y[3]=`top.a[3]` exact bits DC1 CF none; claims exact; wide y0/y1 bits exact as F-CONCAT-LHS-REMAINDER; no range_lift | direct missing-bit control F-MISSING-BIT unchanged; no legacy coarse answer |
| F-COVERING-RANGE-ONLY-NEG | unit synthetic graph: parent top.y br[2:0] pbs0 pbe2 exact range node with edge top.a[2:0]->top.y[2:0] but no y[1] bit node; resolve/query y[1]; plus refused width-mismatch/dynamic concat y[1] | y[1] `[]` bit_unknown | synthetic covering-range fixture: y[1] resolution bit_unknown precision unknown drivers[] query_unknown bit_node_missing; refused width-mismatch/dynamic concat fixture: y[1] resolution bit_unknown precision unknown drivers[] query_unknown unresolved_layout; no range lift/drivers; claims unknown; no new resolution token/JSON field | deterministic Q1 negative; exact bit y[0] control |
| F-ARRAY-CONNECTED | sub `output logic [31:0] o[0:3]; assign o[0]=32'h1;` top `output logic [31:0] mem[0:3]; sub u(.o(mem));` fanin mem, mem[0], mem[9], claims, CLI precision | mem[0] width(0,0) pbs0 br[0] -> `[]` unknown_layout; whole mem `[top.u.o]`; P197.22 pins unknown; P197.24 direct fixture only | mem[0] element node width(31,0) parent top.mem pbs/pbe/br None extra array_element + array_bounds count4 lower0; u.o[0..3] same contract; mem[0] resolution exact precision bus coarse false query_unknown none drivers depth1 `[top.u.o[0]]`, default `[top.u.o[0], 32'd1]`; claim mem[0]<-u.o[0] verified, transitive mem[0]<-32'd1 verified; whole mem `[top.u.o]`; mem[9] array_element_missing; P197.22/24 updated | scalar/packedmd/output-port widthNone controls; no fabricated elements; exact literal normalization 32'd1 |
| F-ARRAY-BOUNDS | `logic [31:0] mem [1:4]` lower1; `logic [31:0] mem [3:0]` descending; `sub(output [31:0] o[0:3]); top mem[1:4]` count mismatch/connection order; nonexistent bounds metadata | current array_count only, raw raw i loops, width(0,0) | lower1 `[1:4]`: array_bounds lower1 upper4 count4 ascending; connection order maps o[0]->mem[1], o[1]->mem[2], o[2]->mem[3], o[3]->mem[4]; descending `[3:0]`: array_bounds upper3 lower0 descending, declared element order mem[3],mem[2],mem[1],mem[0], o[0]->mem[3], o[1]->mem[2], o[2]->mem[1], o[3]->mem[0]; tests assert declared bounds metadata and mapped element index; no raw pbs/pbe; count mismatch/no bounds -> explicit unknown no fabricated element | lower/descending/mismatch negatives; scalar array control; P2-1 |
| F-ARRAY-NEG | missing mem[9], scalar array `logic s[0:3]`, packedmd internal arr[1], output-port packedmd width None, array_count mismatch | explicit unknown/missing taxonomy | missing mem[9] -> array_element_missing; scalar array -> known scalar `(0,0)`; packedmd arr[1] -> unknown_layout; output-port packedmd width None -> unknown_layout; array_count mismatch -> unknown_layout; all unknown cases drivers[]; no parent-bus fallback; no fabricated from mismatch | missing/scalar/packedmd controls; scalar element exact control required (scalar `(0,0)` known scalar) |
| F-DRIVERREF-META | hierarchical `assign y=u.q`, interface `bus.data`, struct member/select/cast/ternary; claims/queries | hier/interface refs width/signed None while nodes known; transitive claims verified via node authority; struct bit child wipes p.a layout | DriverRef refs/dst_ref complete width/signed/select/array_element/packed_dims for hier/interface/struct/select/expr leaves; known claims exact verified; p.a layout preserved; external unresolved class property unknown_layout | no width guess; 3.3b/2e controls unchanged; complete refs exact |
| F-DRIVERREF-INCOMPLETE-NEG | synthetic/fresh shape with deciding DriverRef width/signed None on known node: unresolved class property / unknown symbol ref; claim driver/bit/path | claim may verify through incomplete ref/node authority | explicit UNKNOWN `unknown_layout`; resolution identity preserved, drivers/loads [], precision unknown, claims unknown never verified/contradicted; CLI/session parity (the contractless-edge kind `missing_driver_contract` is covered separately by F-NET-INIT-UNSUPPORTED) | complete refs exact control; stale driver marker legacy test; no false unknown for complete controls |
| F-DRIVER-CONTRACT-TYPED | synthesized typed bit edges `assign z=a[3:0]`/port direct; inspect edge resolved_driver/refs/endpoints; claims | typed bit edges resolved_driver.unsupported=missing_driver; claims exact via known source | every synthesized typed edge has complete ResolvedDriver/DriverRef/endpoints/typed_kind; unsupported None; claims exact; scope_contract disposition counts updated/enumerated; test_p215_2_6_parity updated | contractless synthetic negative -> missing_driver_contract; marker golden rows unchanged |
| F-NET-INIT-CONST | `wire [7:0] w=8'hAA; assign y=w;` fanin whole w, w[0..7] (w[0]=1'b0,w[1]=1'b1,w[2]=1'b0,w[3]=1'b1,w[4]=1'b0,w[5]=1'b1,w[6]=1'b0,w[7]=1'b1), y claims | top.w `[]` exact known-empty false absence; y[0] no w driver | whole w driver canonical literal `8'd170` exact precision constant coarse false DC1 MD false CF none; claim w<-8'd170 verified; w[0..7] exact `1'b0/1'b1` bits DC1 CF none claims verified; y whole `[top.w]` precision bus; y[0] depth1 `[top.w[0]]`, default `[top.w[0], 1'b0]`; no false empty | truly undriven input empty exact control; contractless real negative below; no fabricated nodes |
| F-NET-INIT-EXPR | `wire [7:0] v=a+8'h1; assign y=v;` whole v depth1/default, v[0], claims v<-top.a verified/bit | contractless edge top.a->top.v unsupported missing_driver; whole v `[top.a]` exact; y[0] unknown legacy_expression_mapping | producer attaches complete DriverRef/endpoints/provenance for expression relation -> graph no longer missing_driver; whole v exact dependency `[top.a]` precision bus DC1 MD false CF none (expression source dependency), claim v<-top.a verified; bit v[0]/y[0] explicit UNKNOWN legacy_expression_mapping deps `[top.a]` drivers[] precision unknown claims unknown; no missing_driver contract on whole | Add not accepted IR preserved legacy_expression_mapping; whole exact dependency vs bit unknown deterministic; no false verified for bit |
| F-NET-INIT-UNSUPPORTED | `real r; wire [7:0] w=r;` graph edge + query whole/bit/claim; unpacked element `wire [15:0] w=arr[0]` unknown element/bounds | edge contractless missing_driver driver.dst_ref None refs(); whole w `[]` precision unknown query_unknown `unknown_layout` deps `[top.r]`; bit w[0] bit_unknown; test_p215_3_3b pins graph missing_driver | graph edge stays `missing_driver` (test_p215_3_3b control unchanged); real `w=r` query whole/bit target resolution identity preserved precision unknown drivers[] query_unknown `missing_driver_contract` deps `[top.r]`, claims unknown `missing_driver_contract`; unpacked element `w=arr[0]` query explicit UNKNOWN `legacy_expression_mapping` drivers[]; no verified; no fabricated bits | truly undriven no-edge exact empty control; unsupported-specific markers unchanged; no_resolved_driver unproduced |
| F-TASK-FORMAL-NEG | task `copy(input [7:0] i, output logic [7:0] o); o=i; endtask always_comb copy(a,y);` queries top.i/top.o/top.t/y/y[0]/claims | top.i/o/t not_found; y `[top.a]` exact verified; y[0] bit_unknown; task token unproduced | no fabricated formal nodes (top.i/o/t absent not_found, never verified); call-site destination y exact `[top.a]` claim y<-top.a verified (current function_summary contract behavior preserved; y carries no function_call marker, so this is not a marker-only row); y[0] bit_unknown; task_formal_unmodeled reserved/unproduced; documented limitation owned by P215.4f; no 4d closure claim | no formal node allocation; absent claim unresolved_endpoint/not_found never verified; golden always-destination control unchanged |
| F-SNAPSHOT-4D-LEGACY | old 4c 1.0 snapshot payloads (no 4d markers) for: net-init const top.w, concat h whole, concat struct p.b, bridge top.y[4], array top.mem[0], hier/interface DriverRef refs None; query/claims; fresh 4d snapshot controls | old snapshot top.w exact empty; h whole `[top.c]` exact; bridge top.y[4] unknown_layout; array mem[0] unknown_layout; claims may verify via incomplete refs; no 4d markers | loader flags legacy_concat/bridge/array/driver true; affected targets with existing node preserve identity (resolution exact) plus precision unknown + query_unknown {kind:"legacy_snapshot_exactness_layout"} drivers/loads[] stats 0/false/conflict unknown claims unknown; missing bit target -> bit_unknown + legacy_snapshot_exactness_layout; no false exact; fresh 4d snapshot with markers exact controls (concat h bits, p.b literal, bridge top.y[4], array mem[0], DriverRef claims) | per-family old-snapshot fixtures; 4c five legacy flags precedence retained; unrelated old targets outside the four 4d fact families stay exact (no legacy kind); snapshot surface/JSON contract updated for new kind |
| F-LEGACY-PRED | unit semantic node + ref.select, non-semantic/ref.select, flags false | semantic+ref.select returns legacy_snapshot_element_layout (latent) | semantic candidate skipped -> None/False; non-semantic legacy element/ref.select -> legacy_snapshot_element_layout; fresh flags false unchanged; production ref=None behavior unchanged | unit regression; no other legacy flag drift |
| F-4C-CONTROLS | 4c exact/unknown controls (F-MISSING-BIT, F-DEPTH-PARITY, F-LEGACY-EXPR-UNKNOWN, F-VIRTUAL-NODE, F-PACKEDMD-PRECISION, F-PACKED-MEMBER, F-ENDPOINT-FALLBACK-GONE, F-TYPED-EXACT-CONTROLS, F-LEGACY-SNAPSHOT-UNKNOWN, F-PORT-A02-UNKNOWN, F-STATS-UNKNOWN, F-EXACT-EMPTY-VS-UNKNOWN, F-PROFILE-PARITY, F-BITS-ARGS, F-NAME-NONBIT, F-ARRAY-MISSING, F-DYNAMIC-REGEX, F-BIT-HINT-ELEMENT, F-CONFIDENCE-UNKNOWN, F-TRACE-DETAILED-UNKNOWN, F-EVIDENCE-UNKNOWN, F-CONSISTENCY-UNKNOWN, F-UNKNOWN-CLAIM-NEG) | all 4c pinned behavior; enumerated superseded rows: F-CONCAT-UNKNOWN, F-VIRTUAL-NODE p.b[0], F-WHOLE-BUS-RESIDUALS (R4 rows), F-PACKED-MEMBER nested/stats, P197.22/24; A02 remains unchanged unknown | all non-superseded controls unchanged; superseded rows updated with before-fail proof; A02 untouched (P215.4e); dynamic/function/runtime marker golden rows byte-identical | N controls; static inventory; no golden hiding |

## 8. Consumer inventory (P215.4d scope)

```text
Producers/graph:
  concat_layout.py, extractors/assign_extractor.py (concat/normal/selected/
  ref map), extractors/_common.py (literal/select helpers), extractors/
  always_extractor.py (driver contract/apply_ref_layout), extractors/
  net_decl_extractor.py (net-init contract), extractors/function_extractor.py
  (task/function contract), builder/passes/expression_ir.py, passes/
  endpoint_compiler.py, passes/typed_applicability.py, passes/struct_layout.py,
  passes/bit_expansion.py, semantic/scope_resolver.py, semantic/layout_resolver.py,
  semantic/driver_contract.py, semantic/endpoint_binder.py, semantic/
  exprs_drivers.py, connection_extractor.py (array_count/bounds metadata only),
  graph_builder.py (array metadata/endpoint bind), graph/models.py,
  snapshot_manager.py, cache/ast_cache.py, cache/build_identity.py.
Query core:
  query_provenance.py (TargetOutcome/QueryOutcome/metadata precedence/target
  facts/new legacy predicate/reason), signal_traversal.py, signal.py,
  expr_bit_mapping.py, bit_drivers.py, verification.py (ref/contract/A02
  unchanged), session_ops.py, consistency.py, load.py, covergroup.py, frontier.py.
CLI/projections:
  trace.py, trace_common.py, condition_analysis.py, trace_profile.py,
  trace_evidence.py, verify.py, _bit_args.py, _bit_hints.py, paths.py,
  dataflow.py, constraints.py, covergroups.py, frontier.py, locate/graph.py,
  _registry.py (new legacy kind/JSON contract/capabilities if approved).
Session/API: graph_session.py, session.py, _session_ops.py, unified_tracer.py,
  SignalTracer.trace() parity.
Contracts/docs (behavior changes only; no design edits PLAN/CURRENT_TODO/
  CLAIMS/INDEX): SEMANTIC_CONTRACTS, GRAPH_ENDPOINT_ARCHITECTURE, JSON contract
  docs, CAPABILITIES_GENERATED, SNAPSHOT_SURFACE, CACHE_CONTRACT,
  P215_4_QUERY_PROVENANCE, P215_4B_RESIDUALS, P215_4C_TYPED_FIRST_QUERY,
  P215_3_2E/F/G, P215_3_3A-D linkage; P215.5 contract sync.
Tests/baselines: new test_p215_4d_typed_first_query_exactness.py (+ phase files
  if useful); adapted tests §9; graph_baseline JSON + test_graph_baseline.py;
  tools/graph_fingerprint_baseline.json only with enumerated graph_sha/query_sha.
```

## 9. Test plan (required stage gate; full canonical deferred P215.6)

New tests: `sim/tests/unit/test_p215_4d_typed_first_query_exactness.py` (or
phase files) covering §7 rows, metadata writer precedence table, snapshot marker
old/new fixtures, Q7 mapping, p200_03 direct-member precedence, procedural/
conditional controls, p2-7 exact, covering-range-only unknown, array bounds,
SignalTracer.trace() parity, negative controls.

Baseline-red / known-red inventory (verified at target tree; exact failures):

```text
Pre-existing baseline-identical reds (4c required gate deselected):
  test_trace_lookup::test_exact_root_and_bit_parent (resolution exact vs bit_parent)
  test_trace_manifest::test_manifest_bit_parent_and_missing (same)
Pre-existing baseline reds found at target code tree (review r1 + baseline):
  test_p198_4_concat_layout.py: 2 failed / 13 passed:
    - test_descending_wide_rhs_keeps_coarse_segment_fanin (:165-180): old
      3.2g coarse expectation top.a[1:0] -> actual set(); SUPERSEDED by R1/M1
      exact concat bits; update expected to exact bit drivers.
    - test_ascending_part_select_bit_fanin_drops_duplicate_aggregate (:183-192):
      pre-existing non-concat red; current top.y0[0]=top.a[4] vs expected
      top.a[5]. Root cause in declared ascending range source offset mapping
      (expr_bit_mapping._node_source_offset/source_physical_bit/bit_algebra);
      NOT in 4d matrix/concat scope. This is distinct from M4 "ascending"
      bridge mapping (§3.3/R2): M4 only maps a declared ascending/bridge range;
      the general ascending part-select source-offset red remains out of 4d
      scope. Documented baseline-identical red; owner
      P215.6 cleanup/acceptance (or separate fix) unless design review expands
      4d scope; 4d does not claim it closed or hide it.
  test_p200_03_struct_layout.py: 9 failed / 6 passed (P1-3 direct-member
    precedence; closed by R3/M2/Phase 1):
    test_a03_packed_member_offsets, test_a03_chained_struct_assignments,
    test_a03_net_and_port_structs, test_a03_block_local_struct,
    test_a03_single_member_struct, test_a03_named_block_struct,
    test_a03_nested_struct_recursive_expansion, test_a03_instance_struct_ports_
    expand, test_a03_unused_generate_local_does_not_hijack_module_struct.
    Target: all pass (or if any row deliberately superseded, enumerate exact
    changed expectation in implementation record; no silent drop); unequal/
    widen negatives remain pass.
```

Affected/adapted tests (enumerate every changed expected value in implementation
record; no skip/xfail):

```text
  test_p215_4a_query_provenance.py (concat/literal/known residual rows)
  test_p215_4b_residuals.py (whole override/bridge/packed member/unknown)
  test_p215_4c_typed_first_query.py (F-CONCAT-UNKNOWN, F-VIRTUAL-NODE p.b[0],
    F-WHOLE-BUS-RESIDUALS, F-PACKED-MEMBER nested/stats, stats/fanout; A02
    unchanged control)
  test_p197_22_array_range.py (connected array unknown -> exact)
  test_p197_24_array_precision.py (restore connected array CLI precision control)
  test_p200_03_struct_layout.py (9 direct-member/predecessor controls; all in
    required affected run)
  test_p198_4_concat_layout.py (descending-wide-rhs concat row updated; keep
    ascending part-select baseline-red documented)
  test_p198_11_concat_ir.py (concat materialization controls)
  test_p215_2_5_unsupported.py (concat LHS synthetic node -> compatible exact/
    mismatch unknown; struct member direct edge control unchanged)
  test_p215_2_6_parity.py (hardcoded disposition counts 58/9/19/1/1 and
    struct 6/16 -> update enumerated after contracts; _assert_dispositioned
    invariant stays)
  test_p215_2_drivers.py / test_p211_scope_contract.py (affected driver/
    scope expectations if disposition/unknown changes; enumerate)
  test_p215_3_3b_explicit_unknown.py (real net-init missing_driver control
    kept; new contract/incomplete-ref/query cases; net-init supported controls)
  test_p215_3_3c_call_assign_layout.py (call-assign concat synthetic control
    kept as 3.3c boundary; verify no change)
  test_p215_3_2g_legacy_deletion.py (P2-7 exact via M1; scope census
    _unmarked_synthesized_bits remains; disposition adapter enumerated)
  test_p215_3_2e_element_select_layout.py / test_p215_3_2e_function_always_
    layout.py (metadata precedence, task formal negative, function/struct)
  test_p215_3_3d_port_layout.py (port layout controls; no connection changes)
  test_p215_2_3_binder.py (bind stats remain 3/0/missing 0; typed contracts)
  test_json_contract.py/_registry/capabilities tests if new legacy kind/
    contract enum updated; test_trace_batch/filters/snapshot query golden
    no-delta; test_trace_driver_stats.py/test_trace_precision_markers.py/
    test_signal_resolution.py/test_agent_reliability.py/test_trace_profile.py/
    test_bit_endpoint_args.py affected rows.
  Graph baselines: sim/tests/regression/test_graph_baseline.py and six
    sim/tests/golden/graph_baseline/*.json (inst_demo, minimal_3module,
    minimal_arbiter, wrapper_chain, generate_forms, scheduler_minimal) MUST be
    in required/affected tests; producer phases recapture with enumerated
    node/edge/field delta; query-only Phase 1 does not change them.
  Snapshot tests: test_p158_9_2_snapshot_surface.py + new 4d marker/old-snapshot
    fixtures (per family); SNAPSHOT_VERSION 1.0 stays.
  tools/check_graph_fingerprint.py: Phase 1 graph_sha unchanged/query_sha update
    allowed enumerated; producer phases update graph_sha+query_sha with delta;
    no P215.5 query-golden refresh.
```

Non-vacuity: each changed §7 row fails at base (record pre-fix failures);
controls pass before/after; unit tables map to T1-T18; negative-space controls
included. Static gates (required stage gate; no full canonical):
targeted pytest (new + affected + exact controls + p200_03 + test_graph_baseline
where changed), tools/check_semantic_regex.py (no new unregistered regex
allowances), check_docs --strict, svq-plan check, svq-ledger check --base
process-2026-12-15.3, mypy/ruff touched, graph fingerprint check, CLI layers/
command surface/test hygiene, schema/contract generator if JSON changed.

## 10. Cache, snapshot, version and build-identity impact (Q6/P1-2/P2-5)

Baseline: cache 5.22 / graph 79 / snapshot 1.0; graph_sha `02d725af5728`;
query_sha `7222f1f5...`. No bump assumed for whole 4d; decide per actual phase
payload. **No snapshot v2 / SNAPSHOT_VERSION change**; P215.5 owns snapshot v2,
old snapshot re-save, one-time **query** golden refresh, contract/docs sync.
`sim/tests/golden/graph_baseline/*.json` are graph baselines, separate from
query goldens: producer phases recapture them with enumerated delta; P215.5
query-golden refresh is distinct.

| Phase | Graph payload / snapshot / version impact |
|---|---|
| Phase 0A metadata/snapshot/legacy | Marker machinery only; emits no family authority marker (phase-gated: 0A none, 0B driver, 2 concat, 3 bridge+array) so 0A/1 snapshots stay legacy-unknown for not-yet-produced families. If metadata/ref completion or additive snapshot marker serialization changes graph payload -> bump cache+graph together + enumerated graph_sha delta at implementation freeze; additive snapshot keys keep version 1.0; new legacy reason kind updates JSON contract/registry/tests in same batch (P215.5 sync). If only query/resolver internals and snapshot-only keys change without graph payload, record no graph bump; no preassigned numbers. |
| Phase 0B driver contract/bridge schema | Synthesized typed edge contracts / net-init edges change edge extra/edges -> graph payload change -> bump cache+graph together + graph_baseline/fingerprint recapture with delta; snapshot 1.0; driver_contract marker written; old 4c snapshots missing marker -> legacy_snapshot_exactness_layout explicit unknown; golden marker rows byte-identical. |
| Phase 1 query core | Query-only: no graph shape/metadata payload change; no CACHE/GRAPH_SEMANTICS bump; graph_sha unchanged; query_sha may update baseline `tools/graph_fingerprint_baseline.json` enumerated (P2-5, as 4c 275cef10 did); snapshot 1.0; no query-golden refresh; exact marker rows byte-identical. |
| Phase 2 concat producer | New concat bit nodes/CONST/literal metadata/edges/struct member literal facts -> graph payload change -> bump cache+graph together + graph_baseline recapture with enumerated delta + graph_sha/query_sha update; concat_layout marker written; snapshot 1.0; old snapshots missing marker -> legacy kind unknown; no P215.5 query-golden refresh. |
| Phase 3 bridge/array producer | Bridge node metadata/edges/typed endpoints + array element width/signed/bounds metadata/edges -> graph payload change -> bump cache+graph together + baseline recapture enumerated delta + graph_sha/query_sha update; bridge_layout + array_element markers written; snapshot 1.0; old snapshots missing markers -> legacy kind unknown. |
| P215.4e (not in 4d) | Own design/version impact after 4d. |

Build identity: no new env/runtime switch; SVQ_BIT_BRIDGE remains CONNECTION-
only per 3.2g; only actual BuildIdentity inputs changed by payload get normal
version bump; record exact final cache/graph version values and bump history in
implementation record (design does not preassign numbers).

## 11. Closure criteria (P215.4d scope only)

```text
C1 All §7 matrix rows implemented/passing; each changed row fails at base
   a52fa9ed/f3d3a327 or is documented control; no disjunctive expectations;
   no skip/xfail.
C2 One shared authority per M1-M7 verified by inventory/grep; no duplicate
   concat/literal/member/target/bridge/array resolver; no call-site patch/name/
   width/(1,0) guess/virtual/fabricated nodes; R2/R5 split boundary respected.
C3 Exact controls unchanged except enumerated superseded rows; no false unknown/
   verified/contradicted; p200_03 9 baseline failures closed (or enumerated
   superseded); p198_4 concat row updated; ascending part-select pre-existing
   red documented/owned (no hiding); two trace baseline reds documented.
C4 Projections/claims parity: CLI/compact/GraphSession/profile/evidence/
   consistency/--bits/paths/dataflow/impact/SignalTracer.trace() agree exact/
   UNKNOWN; Q2 empty loads+unknown; T6 direct exact facts+unknown rule;
   Q7 deterministic reason mapping; no conservative deps in exact lists.
C5 Snapshot 1.0: additive 4d markers + loader flags/guards; new legacy reason
   kind contract/registry/JSON updated in Phase 0A same batch; old 4c snapshot
   fixtures explicit unknown per family; fresh 4d snapshot exact; 4c 5 flags
   retained; SNAPSHOT_VERSION 1.0; no v2/re-save/query-golden refresh.
C6 Versions/baselines: query-only Phase 1 no cache/graph bump, graph_sha
   unchanged, query_sha update allowed; producer phases bump cache+graph
   together with enumerated graph_baseline/fingerprint delta; marker rows
   byte-identical; P215.5 contract sync not claimed done here.
C7 R7 task-formal documented limitation/negative pinned; 4d does not claim
   task-formal producer closed; owner is P215.4f (precondition P215.4d).
C8 R5/P215.4e explicit handoff: 4d makes no port/connection/A02 closure claim;
   P215.4e precondition P215.4d; A02 4c guard/tests unchanged in 4d.
C9 Required targeted tests + static gates pass; p200_03 + graph_baseline
   (where changed) included; no full canonical (P215.6).
C10 Independent delta design re-review r4 P0/P1=0 before code; WIP review P0/P1=0;
    frozen-tree closure review P0/P1=0; scheduler PLAN/CLAIMS/CURRENT_TODO/
    INDEX updates only at closure (design worker no edits).
C11 Every §5 family R1-R4/R6-R11 closed or explicit owned limitation/split;
   no silent drop; readiness complete for 4d scope without claiming 4e/task-
   formal.
```

## 12. Residual ownership, resolved decisions, blockers

```text
P215.4d owns/closes: R1,R2,R3,R4,R6,R7(contract/query only),R8,R9,R10,R11.
P215.4e (new leaf, precondition P215.4d) owns: R5 typed port/instance
  CONNECTION provenance, A02 exact claim closure, port endpoint stats.
P215.4f (new leaf, precondition P215.4d) owns: task-formal formal-node producer
  modeling + task-formal producer closure claim.
P215.5 owns: snapshot v2/old re-save/pre-5.13 IR invalidation/one-time query
  golden refresh/contract/docs sync.
P215.6/cleanup owns: full canonical/GPGPU/end-to-end acceptance; 3.2f R6
  leftovers; ascending part-select baseline red if not folded into a separate fix.
Task-formal limitation (Q4): no fabricated formal nodes; call-site destination
  exact where produced; absent formal names not_found never verified; token
  reserved/unproduced; no closure claim in 4d; owner is P215.4f.
```

Resolved decisions: Q1–Q7 recorded §0.1 and embedded throughout; r1 P1-1..P1-6,
r2 P1-A/P1-B/P2, and r3 P1-A/P2 dispositions:
- P1-1 fixed: acyclic Phase 0A→0B→1→2/3; shared metadata-writer/typed edge/
  bridge endpoint prerequisites before consumers; all family ordering/§6.2/§10
  updated; no R2↔R5 cycle (R5 moved 4e).
- P1-2 fixed: M7 additive 4d snapshot markers + loader legacy flags + shared
  predicates + one new closed legacy reason kind + old-snapshot fixtures +
  contract update in Phase 0A/P215.5 sync; no silent exact.
- P1-3 fixed: M2/T5/T6 direct-member-edge precedence over redundant parent
  unknown; 9 p200_03 controls target exact; matrix F-STRUCT-COPY-DIRECT-MEMBER;
  partial direct+unknown rule explicit.
- P1-4 fixed: exact baseline-red inventory (2 trace reds, 2 p198_4 failures with
  ownership, 9 p200_03) + adapted tests enumerated (p215_2_5/2_6/3_3b/3_3c/
  scope census/graph_baseline/test_graph_baseline.py); graph baseline vs query
  golden boundary explicit.
- P1-5 fixed by Q5 split R5/Phase E to P215.4e; 4d bridge endpoint schema only;
  remaining contract dependencies consistent; no port/connection contract in 4d.
- P1-6 fixed (r2 P1-A): every changed §7 row now has one deterministic expected
  value (all alternatives resolved); F-PACKED-MEMBER-BITCHILD
  pinned base-then-override `[top.x[0], top.y]` per Q3; F-BRIDGE-SLICE fixture
  rewritten as legal per-bit SystemVerilog; F-DRIVERREF-INCOMPLETE-NEG/
  F-ARRAY-BOUNDS/F-NET-INIT-CONST/F-TASK-FORMAL-NEG/F-BRIDGE-* pinned.
- P1-B fixed (r2 M7 naming): `M7` is reserved for the snapshot authority;
  the retired range-lift token is renamed `R7-old` everywhere (Q1, non-goals,
  F3, R6, Phase 2, §12); F3/I1/C2 are now unambiguous.
- r1 P2-1..P2-7 were closed in r2 (array bounds; Q7 form table; procedural
  pinned; literal authority; query_sha boundary; writer precedence; trace
  parity). r2 P2 dispositions:
- P2-1 (r2) fixed: M7 marker activation is phase-gated (0A none/omitted; 0B
  driver; 2 concat; 3 bridge+array) + phase-boundary snapshot test, so
  intermediate 0A/1 snapshots never reintroduce false exact.
- P2-2 (r2) fixed: Q7 reworded to "existing 21-kind semantics unchanged + one
  additive kind `legacy_snapshot_exactness_layout` (total 22)".
- P2-3 (r2) fixed: task-formal producer owner is P215.4f in Q4/§0.2/§12;
  P215.6 no longer inherits it.
- P2-4 (r2) fixed: §0.2 bookkeeping note now records that the scheduler has
  trimmed the PLAN 4d leaf title to R1–R4/R6–R11 (R5 = P215.4e).
- P2-5 (r2) fixed: F-BRIDGE-SLICE uses legal per-bit `assign y[k]=~a[k]` lines.
- P2-6 (r2) fixed: M4 "ascending" is bridge mapping only; the general ascending
  part-select source-offset red is out of 4d scope / P215.6 (§3.3/R2/§9).
- P2-7 (r2) fixed: rollback obligations renamed O1–O7; `R5` now unambiguously
  means only the residual family (P215.4e).
- r3 P1-A residual fixed: F-PACKED-MEMBER-NESTED-WHOLE now pins the both-driven
  fixture `[top.d, top.d[0]]`/count2 (DC2 MD true CF none) and moves the
  f-undriven g-only case to an explicit separate control (`[top.d[0]]`/count1,
  no fabricated f driver); F-STRUCT-COPY-DIRECT-MEMBER now states the exact
  p200_03 port fixture and pins q.data depth1 `[top.p2.data]`, default
  `[top.p2.data, top.p1.data, top.p.data]`, plus fully pinned block/named
  (`b.data` depth1 `[top.a.data]`, default `[top.a.data, top.din]`) and
  generate (`a.data` depth1 `[top.b.data]`, default `[top.b.data, top.din]`).
- r3 P2-1 fixed: removed residual conditional/deferred wording from matrix
  controls (metadata-less placeholder; required scalar exact control;
  deterministic old-snapshot outside-family rule).
- r3 P2-2 fixed: §0.2 PLAN-leaf note reworded to past tense (trim already done).
- r3 P2-3 fixed: block/generate depth1/default lists fully pinned (above).
- r3 P2-4 fixed: provenance header states r3 card at `77961ddb`, r4 written at
  `8be90617`.

Remaining blockers/open items for design re-review:
B1 Independent delta design re-review of r4 must close r3 P1-A and the r3
   P2-1..P2-4 dispositions; implementation must not start before.
B2 New closed kind `legacy_snapshot_exactness_layout` (total 22) requires
   contract/registry/JSON/capabilities/snapshot-surface tests in Phase 0A same
   batch + P215.5 sync; if design re-review rejects a new kind, the explicit
   alternative is narrow unsupported policy: pre-4d 1.0 snapshots unsupported
   for all 4d fact families until P215.5 re-save (rewrite M7/I8/N6/C5 accordingly).
B3 Task-formal producer owner is P215.4f (precondition P215.4d); 4d does not
   claim closed and does not block on it for 4d-scope readiness.
B4 P215.4e and P215.4f leaf scope/precondition (P215.4d) already in PLAN; each
   must have its own design review/gate; 4d makes no 4e/A02 claim.
B5 Ascending part-select baseline red ownership: document as P215.6/cleanup
   (default) or open separate fix; must not be hidden.
```

## 13. Design-review readiness

This r4 card is ready for independent read-only pre-implementation **delta**
design re-review. It closes the r3 residual P1-A (F-PACKED-MEMBER-NESTED-WHOLE
now both-driven `[top.d, top.d[0]]`/count2 with a separate g-only control;
F-STRUCT-COPY-DIRECT-MEMBER now nearest-hop q.data depth1 `[top.p2.data]` with
full default and pinned block/generate lists) and disposes r3 P2-1..P2-4
(control cells de-conditioned; PLAN-leaf note past tense; block/generate lists
pinned; provenance header states r3 `77961ddb` / r4 `8be90617`). It retains
the r2/r3 closures: M7 = snapshot authority and `R7-old` = retired range-lift;
Q3 base-then-override BITCHILD; legal F-BRIDGE-SLICE SV; phase-gated snapshot
marker activation; 21+1 enum wording; P215.4f task-formal owner; M4 ascending
bridge-only boundary; O1–O7 rollback labels; deterministic phase dependencies
(Phase 0A/0B prerequisites → Phase 1 query core → Phase 2 concat / Phase 3
bridge+array); snapshot 1.0 additive 4d markers/loader guards/new legacy kind/
contract sync; direct-member-edge precedence closing p200_03; corrected
known-red/test-adaptation/graph-baseline inventory; R5/Phase E removed to
P215.4e and task-formal producer to P215.4f; Q1-Q7 decisions recorded;
deterministic matrix rows (no range_lift/R7-old/disjunction) with canonical
literal ids; and explicit scope readiness for R1–R4/R6–R11 only without claiming
4e or task-formal closure.
Implementation remains blocked until delta design re-review closes P0/P1 and the
scheduler records the Q/scope/owner decisions (Q4 task-formal owner P215.4f, Q5
4e leaf, Q6 versions at implementation freeze, new legacy kind contract if
accepted). No
source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX/process/review artifacts edited
by this design worker; no commit/push.

## 14. P215.4d final closure

```text
status:          CLOSED as a PLAN item
target HEAD:     ec53331e
base:            62aa76a1
required gate:   /tmp/gate_p215_4d_required3.log sha256 214bb957…
                 378 passed / 1 deselected (base-identical P215.6 ascending red)
                 static no-pytest gate all pass
versions:        cache 5.26 / graph 83 / snapshot 1.0; graph_sha ff2e82f9…
                 query_sha updated; graph baselines recaptured
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=2 at ec53331e
                 docs/validation/reviews/2026-12-18_ec53331e_4d_closure.md
                 sha256 abc9442d…
tree binding:    62aa76a1..ec53331e code/test/tool 03ff1fcf…; full f59981f6…
C-254:           verified
WIP:             round1 NOT READY P0=1/P1=3/P2=7 at b0c941ce → fix 11bca747
                 → round2 READY WITH CAVEATS P0=0/P1=0/P2=2; gate repairs
                 02dae045/e5b5a46a
residuals:       bit/member/chain driver order nearest-hop-first vs pinned
                 base-then-override; two old-snapshot E2E gaps; CC growth in
                 existing over-threshold functions; P215.4e=port/instance
                 CONNECTION, P215.4f=task-formal producer; P215.5 snapshot v2;
                 P215.6 full canonical + GPGPU
final addendum:  READY P0=0/P1=0/P2=0 (docs-only)
                 docs/validation/reviews/2026-12-18_42104ed3_final_addendum.md
next:            PLAN current P215.4e; P215.4 parent remains <进行中>
```
