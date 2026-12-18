# P215.4e — typed port/instance CONNECTION provenance: R5 connection producer, A02 closure, port endpoint stats

Date: 2026-12-18. Base: `972f02d7` (`docs: add quantified agent workflow baseline`; branch `opencode/p215-4e-design`). PLAN revision 68, current leaf P215.4e (`[前置: P215.4d]`).
Status: **DESIGN ONLY — pre-implementation design card r1; NOT closed, NOT implementation-authorized.**
No source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX edits were made by this design worker; no commit/push.

Profile: `arch_update` (multi-producer connection schema/authority, multi-consumer query/claim/stats/projection contract, graph payload impact; REPAIR_PLAYBOOK matrix-first + Semantic Rule Card).

Parent/leaf context:
- P215.4 is the parent (`进行中`). P215.4a/b/c are closed. P215.4c (`623320be`) removed query fallback and established explicit UNKNOWN; P215.4d (`ec53331e`) closed R1–R4/R6–R11 and exactness residual C-254.
- P215.4e is the current leaf owning **R5**: typed port/instance CONNECTION provenance, A02 exact closure, port endpoint stats (4d Q5 split, §0.2/§12). P215.4f is the sibling leaf owning task-formal formal-node producer modeling; P215.5/P215.6 are not started.
- Per user incremental-series guidance, targeted tests + static gates are the stage gate; **no full canonical** (P215.6).

---

## 0. Scope decisions and grounding

### 0.0 Scope table (proposed; design review must accept or narrow)

| Family | In P215.4e? | Scope / owner decision |
|---|---|---|
| R5a typed connection producer + schema | **YES** | One connection provenance schema and one producer for instance-port connections: whole signal, part-select/range, constant/literal (supported forms), concat/repeat (complete forms via shared literal/concat authority), unconnected port, positional/named mapping, top-level vs instance port direction; unsupported expression/width mismatch explicit UNKNOWN. |
| R5b connection bit/range mapping + resulting CONNECTION edges | **YES** | One mapping/materialization pass consuming R5a records; replaces the two divergent bit-bridge producers and ad-hoc interface bridge edges; typed `src_end`/`dst_end`/`precision` + record reference; no endpoint-less `assign_type="continuous"` connection bit edges, no edge-placeholder endpoint for connection targets. |
| R5c A02 exact claim closure | **YES** | Replace applicability-only blanket A02 guard with shared connection-provenance predicate: exact port connections allow exact driver/bit/path/connection claims; missing/unresolved/unsupported/legacy connection provenance returns deterministic UNKNOWN `port_connection_unresolved` (or legacy kind) before membership/edge/reachability. CLI/session/GraphSession parity. |
| R5d port endpoint stats | **YES** | `driver_stats`/fanin row stats/conflict/profile/session parity on port endpoints: exact CONNECTION facts counted for port endpoints with whole/bit record dedup; unresolved connection → target-level UNKNOWN with zero exact counts and conflict unknown; never count unknown/conservative as known. |
| R5e constants / port direction / connection edges | **YES** | Constant/literal and concat port ties are never silently dropped; semantic direction (`input`/`output`/`inout`/`ref`/`interface`) from port declaration authority, including top-level port nodes; no default `input` or `PORT_IN` direction fallback as semantic fact. |
| R5f interface-modport / array-of-instance / unpacked-array ports | **YES** | Interface link/member connection records with modport direction; whole interface port keeps explicit layout-unknown boundary; array-of-instance port mapping from semantic elaborated connection/bounds (fixes reversed/placeholder mapping and bracket-shaped skip); unpacked array element records; interface-port array explicit boundary. |
| R5g traversal / projection parity | **YES** | fanin/fanout depth1/default parity, CLI/compact/GraphSession/profile/evidence/consistency/--bits/paths/dataflow/impact all consume the same connection predicate/outcome; no projection-specific guards. |
| R5h snapshot 1.0 marker / legacy guard | **YES (additive 1.0 only)** | `connection_provenance_authority` additive snapshot metadata + loader legacy flag + existing legacy reason guard; SNAPSHOT_VERSION stays 1.0; P215.5 owns v2/re-save/one-time query golden/contract sync. |
| P215.4f task-formal producer | **NO** | Sibling leaf; no fabricated formal nodes; no 4f closure claim. |
| P215.5 snapshot v2 / old re-save / query golden refresh / contract sync | **NO** | P215.5 owns; 4e only additive 1.0 marker/guard. |
| P215.6 full canonical / GPGPU / ascending part-select baseline-red cleanup / 3.2f R6 leftovers | **NO** | P215.6/cleanup; no full canonical here. |
| P215.3.3d port declaration layout authority | **NO (consume only)** | Reuse `layout_resolver.port_layout` / `apply_port_layout`; do not add a second declaration map or alter port layout precedence except where 4e uses its `direction`/array facts. |
| P215.4d driver contract / bridge endpoint schema / concat/array authority | **NO (consume only)** | Reuse `driver_contract`, `bridge_endpoints` schema, M1 literals/concat, M4 array bounds; do not duplicate or alter 4d semantics. |

### 0.1 Grounding read list and boundary (observed, not inferred)

Required sources read at `972f02d7`:

- `PLAN.md` current block rev68 (`:31–62`): current leaf P215.4e; "本步只做 先建 P215.4e task card / consumer inventory / 变体矩阵; 读 P215.4d §0.2 R5 handoff / §12、P215.4、P215.3.2g"; do not do P215.4f task-formal or P215.5 snapshot v2; no full canonical.
- `AGENTS.md` iron rules 1–16 (especially 11 semantic AST, 14 independent review, 15 string-heuristic scan, 16 root-cause/shared resolver, no string/name semantic guesses).
- `docs/dev/CODE_REVIEW_PROTOCOL.md` (§3.2 Semantic Rule Card design review, §3.1 anti-patch gate, §4 P0/P1/P2, §5 artifact format).
- `docs/dev/REPAIR_PLAYBOOK.md` (§1 state-and-matrix first, §1.1 Rule Card, §1.2 closure dependency, §2 shared mechanism/consumer inventory, §4 design review before implementation, §8 templates).
- `docs/dev/dev_loop.md` + `docs/dev/loop_profiles/arch_update.md` (ADR/migration/rollback/human approval; no double-track implementation).
- `docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md` §0.2 (`:49–72`) R5 handoff boundary: "P215.4e owns typed port/instance CONNECTION provenance (connection record schema/traversal/A02 predicate/port endpoint stats); 4d bridge CONNECTION edges carry bridge-local endpoint provenance only (R2); 4e extends connection producer without changing 4d bridge contract." §12 (`:1464–1479`) ownership: P215.4e owns R5/A02/port endpoint stats; P215.4f task-formal; P215.5 snapshot v2; P215.6 full canonical. Q5 (`:45`) moved R5/Phase E to P215.4e; Q6 (`:46`) version strategy: query-only phases do not bump; every actual graph payload change bumps `CACHE_VERSION`+`GRAPH_SEMANTICS_VERSION` together with enumerated delta; `SNAPSHOT_VERSION` stays 1.0; P215.5 owns v2/golden. §14 (`:1583–1610`) closure: cache 5.26 / graph 83 / snapshot 1.0; graph_sha `ff2e82f9…`; required gate 378 passed / 1 deselected; P2 residuals. `docs/validation/reviews/2026-12-18_ec53331e_4d_closure.md` confirms 4d frozen tree, no 4e/A02 claim, and the base-identical ascending red.
- `docs/dev/P215_4C_TYPED_FIRST_QUERY.md`: `port_connection_unresolved` closed kind (`:409`), rank 11 (`:375`), decision row 17 (`:674`), projection contract (`:805`), retain A02 guard (`:1088`), F-PORT-A02-UNKNOWN (`:1274`), residual "3.3d port endpoint stats / `P-ENDPOINT-STATS` / port connection claims residual" (`:1142`), §3.2 unknown/outcome authority (`:240–460`).
- `docs/dev/P215_3_3D_PORT_LAYOUT.md`: scope/unique authority (`:20–25`, `:161–185`), `P-ENDPOINT-STATS` (`:94`, `:678`), rows 24/25/30/31 (`:220–226`), residual `P-ENDPOINT-STATS remains owned by P215.3.2e/P215.4` (`:499–501`, `:526`, `:550`); `docs/dev/P215_3_2E_CLASS4_LAYOUT.md` `P-ENDPOINT-STATS` ownership intent (`:677–679`, `:1019–1020`: stats redesign is P215.4).
- `docs/dev/P215_2_UNIFIED_PRODUCER.md` §14 P215.2.6 parity (`:219–233`): every DRIVER edge bound or explicitly marked; binder/schema test `test_p215_2_6_parity.py`; scope fixture 77 DRIVER = 57 bound + 20 unsupported; 4d updated to bound 79 tags `{"":79,"function_summary":9,"unresolved_source":1,"dynamic_source":1}` and struct 22 bound. **CONNECTION edges are not DRIVER edges and are outside the driver disposition census** (schema boundary).
- `docs/dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md` R4/CONNECTION (`:277–285`, `:518`, `:541`): CONNECTION bit bridges remain `EdgeKind.CONNECTION`; never a DRIVER producer; `SVQ_BIT_BRIDGE` narrows to CONNECTION synthesis only. `P215_3_3A_LAYOUT_RESOLVER.md` shared scope/member identity; `P215_3_3B_EXPLICIT_UNKNOWN.md` non-port layout/unknown; `P215_3_3C_CALL_ASSIGN_LAYOUT.md` port destination boundary; `P215_4_QUERY_PROVENANCE.md` query provenance.
- P215.4d closure P2 residuals (order nearest-hop-first, old-snapshot concat-struct/hier-interface E2E, CC growth in existing functions) are recorded by C-254; not R5 closure blockers, but 4e touches `bit_expansion.py`/`connection_extractor.py` and must not hide new CC growth.

Boundary statement: R5 is **not** a second port-layout resolver and **not** a driver producer. Port declaration layout stays P215.3.3d; driver contracts/typed DRIVER edges stay P215.4d/P215.3.2g; bridge-local CONNECTION endpoint schema stays P215.4d; 4e adds the **instance-port connection relation** (parent endpoint ↔ instance port/port bits) and its provenance/consumers.

### 0.2 Known current gaps (all observed at `972f02d7`; details/line refs in §2/§4)

1. **Coarse CONNECTION edges carry no provenance.** `connection_extractor.py:455–499` emits `TraceEdge(kind=CONNECTION, assign_type="connection")` with `src_end=None`, `dst_end=None`, `precision=None`, `extra={}`; port direction only in instance node `extra["direction"]` from a weak map (`:534`, `_port_extra:439–453`); top-level port nodes have `extra={}`.
2. **Constants, concatenations, expressions and empty connections are silently dropped.** `semantic/connections.py:150–256` returns only `(port_name, signal_name)` pairs; `_conn_expr_to_signal:71–146` returns `None` for literals/concat/operators; `convert` wrapper path (`:215–224`) only unwraps to another supported signal/select; `Concatenation` (`:231–251`) emits each operand as if it were the whole connection and skips literals; empty `conn.expression is None` returns no entry. Result probes: `.a(8'hA5)`, `.a({p[3:0],q[3:0]})`, `.a(p & q)` all produce **no edge**; `trace fanin` reports `count=0, precision=bus, resolution=exact, query_unknown=None, driver_count=0` (false exact emptiness).
3. **Bit-level CONNECTION bridges have two divergent producers with different provenance and correctness.**
   - `bit_expansion.py:19–151 expand_bus_conn_bit_bridges`: only when both sides already have bit nodes; writes `BridgeEndpointPair(BitRef)` endpoints and copies `assign_type` (`connection`); `range(lo,hi+1)` raw numeric indices including ascending bus caveat; slice branch uses regex `^(.*)\[(\d+):(\d+)\]$`/`\[(\d+)\]` (`:81–102`) and raw `blo+off` mapping.
   - `bit_expansion.py:358–516 synthesize_missing_bit_bridges`: creates missing bit nodes via `ensure_bit` (`width=(0,0)`, parent/pbs/pbe/br) with `range(w)`/declared array indices; `add_edge` (`:442–449`) writes `TraceEdge(kind=CONNECTION, assign_type="continuous")` **without endpoints/precision**; `_is_bit_like` (`:453–462`) treats any id containing `"["` as bit-like unless `array_element`, so array-of-instance paths containing `"[k]"` are skipped; mode `one`/`full`.
   - Result: same simple fixture yields endpoint-less continuous bit edges in probe A/D/J/interface and typed BitRef `connection` edges in probe C/E/H depending on whether bits existed at the bridge stage. Neither path writes a connection record, port direction role, range/part-select truth, or unknown status.
4. **A02 guard is an applicability-only heuristic disconnected from connection facts.** `verification.py:291–352` classifies A02 unknown when both bit endpoints have port parents and an edge is a `DRIVER` with `typed_applicability_parent`/`typed_parent` (`_typed_applicability_only_edge`); `_claim_unknown_info:377–379` returns `port_connection_unresolved`. It does not inspect any connection record. Consequences observed:
   - `struct.sv` (child `W=4`, `u(.a(4'd0), .y())`): no connection edges exist at all (both dropped), yet claim `top.u.y[3] <- top.u.a[3]` is `unknown` `port_connection_unresolved`, while:
     - `trace fanin top.u.y[3]` is `count=1, precision=bit, resolution=exact, query_unknown=None, driver_count=1, drivers=[top.u.a[3]]`;
     - `trace profile` is `resolution=exact, precision=bit, driver_count=1`, **no `query_unknown`**;
     - `GraphSession.drivers("top.u.y[3]")` returns `top.u.a[3]`, `precision=bit`, no `query_unknown`;
     - `driver_stats_outcome` returns `(1,false,false,unknown=None)` for `top.u.y[3]` / `top.u.y`, `(0,false,false,unknown=None)` for `top.u.a[3]` / `top.u.a`.
   - Conversely, `bit` claim `top.ia[3] -> top.u.a[3]` verified via coarse/bit CONNECTION edge, and unpacked-array element claim `top.u.y[0] <- top.u.a[0]` verified because array-element DRIVER edges are not `typed_applicability_only` — so A02 guard fires inconsistently across port forms.
   - Same guard is duplicated at call sites: `cli/core/semantic/verify.py:157–161`, `query/session_ops.py:137–139`, `verification.py:612–622,660–693,766–775`. Root cause is missing connection provenance, not a missing branch in each caller.
5. **Part-select connection target is an edge-placeholder unknown.** Probe C `.y(oy[15:8])`: node `top.oy[15:8]` is auto-created by `SignalGraph.add_trace_edge` as `width=(15,8)`, `extra={placeholder:True, placeholder_reason:"edge endpoint not declared", kind_origin:"edge_placeholder"}`, classifies `unknown_layout`; fanout `top.u.y` depth default is `[top.oy[15:8], top.u.y]` + `unknown_layout`; fanin `top.oy[15:8]` is `[]` + `unknown_layout`; `top.oy[8]` fanin `[top.u.y[0]]` and driver claim `top.oy[8] <- top.u.y[0]` verified, while bit claim `top.u.y[0] -> top.oy[8]` is unknown `port_connection_unresolved`.
6. **Width-mismatch connection has depth-dependent parent-bus leakage.** Probe D (`sub` input `[7:0]`, top `ia[3:0]`, `.a(ia)`): only coarse edge `top.ia -> top.u.a`; no bit edges; `top.u.a[0]` fanin depth1 `[]`/unknown None, depth default `[top.ia]`/unknown None; bit claim `top.ia[0] -> top.u.a[0]` unknown `bit_node_missing`.
7. **Port direction is partially heuristic/wrong.** `get_port_name_and_direction` (`semantic/ports_ifaces.py:152–182`) defaults to `"input"` and maps `ref` to `"input"` (probe: `PORTDECL sub rr ArgumentDirection.Ref` → `('rr','input')`; graph `top.u.rr` is `PORT_IN`, extra `direction:'input'`). `_port_extra` (`connection_extractor.py:439–453`) logs and writes `{"direction":"missing","fallback":"PORT_IN"}` / `{"direction":"unknown","fallback":"PORT_IN"}`; `_symbol_port_direction` (`:562–571`) uses substring `"in"`/`"out"`; interface port declaration `direction` is `None` → adapter returns `"input"` (probe `my_if.slave ifp` → `('ifp','input')`). Top-level ports `top.ia`/`top.oy` have `extra={}` (no direction fact).
8. **Interface/modport connection is ad hoc and incomplete.** Probe `iface.sv`: `top.u_prod.m` is `PORT_IN`, `width=None`, `extra={'direction':'input','width':None}`; whole interface-port connection has **no CONNECTION edge**; member edges are created by `builder/passes/interface.py:38–107` from an "instance member driven?" heuristic (coarse `CONNECTION` + synth endpoint-less bit edges); `set_interface_modport_dirs` (`:109–214`) only matches module-definition nodes (e.g. `producer.m.data` gets `modport_dir=output`) and misses instance/interface-instance members (custom H2 `top.bf.addr`/`top.u_w.b.addr` `modport_dir=None`). `interface_links` stored in `graph._interface_links` (`graph_builder.py:669–673`) is not typed/serialized provenance.
9. **Array-of-instance ports produce reversed placeholder targets and false empty drivers.** Probe `sub arr[2] (.a(a), .y(y))`: pyslang `portConnections` elaborates `arr[0].y` to `y[1]` / `arr[1].y` to `y[0]`; graph has `top.arr[0].y -> top.y[1]` and `top.arr[1].y -> top.y[0]`; `top.y[0]`/`top.y[1]` are placeholder nodes (`width=(0,0)`, extra placeholder/edge_placeholder); CLI `drivers top.y` = `count=0, precision=unknown, resolution=exact, query_unknown=unknown_layout, driver_count=0`; `loads top.a --depth 1` = `count=2, precision=bit, resolution=exact, loads=[top.arr[0].a,top.arr[1].a]`; two existing tests FAIL at `972f02d7` (§8).
10. **Unconnected ports have no explicit record.** Probe `.a(), .y()`: both port nodes exist (width `(7,0)`), no connection edges, inner `top.u.a -> top.u.y` DRIVER exists; `fanin/fanout` of both ports are exact empty with `query_unknown=None` — indistinguishable from a dropped connection (gap 2).
11. **Port endpoint stats mismatch traversal/claims.** `driver_stats_outcome` (`trace_common.py:715–751`) and `_driver_edge_state` (`:478–490`) count only `DRIVER` edges and never consult A02/connection provenance. Probe A: `top.u.a` fanin `[top.ia]` but stats `(0,false,false,None)`; `top.u.y` stats `(1,false,false,None)`; `top.oy` fanin `[top.u.y]` but stats `(0,false,false,None)`. Struct A02: claim unknown while stats count 1 / profile driver_count 1 / session drivers 1 / CLI fanin driver_count 1, no `query_unknown` anywhere but claim.
12. **No connection provenance marker/guard.** `graph/models.py:29–68` has nine authority families (`port`, `element`, `expression`, `procedural`, `typed_applicability`, 4d `concat`, `bridge`, `array`, `driver_contract`) and no connection family; `to_dict` serializes `src_end`/`dst_end`/`precision`/`extra` (`:766–879`), `from_dict` restores them (`:884–1020`); snapshots are version 1.0. Old snapshots with coarse CONNECTION edges would otherwise become "fresh" exact after 4e if no guard/migration decision exists.

---

## 1. Task card

```text
id / profile:        P215.4e / arch_update
title:               typed port/instance CONNECTION provenance: R5 connection producer,
                     A02 exact closure, port endpoint stats
iteration:           design r1 (pre-implementation; independent design review required)
input / requirement: Close R5 handoff from P215.4d §0.2/§12: typed port/instance
                     CONNECTION provenance (connection record schema/traversal/A02
                     predicate/port endpoint stats), including constants/port direction/
                     connection edges, interface-modport ports, array-of-instance ports,
                     unpacked-array ports, related port endpoint claims, and projection
                     parity. One shared connection authority; no call-site patches; no
                     new driver producer; no port-layout re-owning; no P215.4f/4f task-formal;
                     no P215.5 snapshot v2; no full canonical.
observed / current:  probes at base 972f02d7 (§2):
                     - CONNECTION coarse edges have no src_end/dst_end/precision/record;
                       port direction partial/heuristic (ref→input, interface→input,
                       missing/unknown→PORT_IN fallback, top-level extra={}).
                     - constants `.a(8'hA5)`, concat `.a({p[3:0],q[3:0]})`, expressions
                       `.a(p & q)` are dropped by semantic/connections.py; CLI fanin
                       returns count=0 precision=bus resolution=exact query_unknown=None
                       driver_count=0 (false exact empty), parent fanout count=0.
                     - bit CONNECTION bridges come from two producers with divergent
                       provenance (typed BitRef connection edges vs endpoint-less
                       assign_type=continuous edges); array-of-instance paths skipped by
                       `"[" in id` heuristic.
                     - A02: struct.sv claim u.y[3]<-u.a[3] unknown port_connection_unresolved
                       while fanin/profile/GraphSession/stats report exact driver_count 1
                       with no query_unknown; stats input port 0 vs fanin 1; top output
                       port stats 0 vs fanin 1.
                     - part-select `.y(oy[15:8])` creates edge-placeholder slice target
                       unknown_layout; width mismatch bit fanin depth1 [] vs default [ia];
                       unconnected ports exact-empty indistinguishable from dropped;
                       interface whole-port edge absent, instance modport_dir missing,
                       member edges heuristic; array-of-instance top.y placeholder
                       unknown_layout and drivers 0 (2 test_p202 failures at base).
expected / target:   ONE shared connection provenance authority (M1-M6) produces typed
                     port/instance connection records + typed CONNECTION bit/range edges
                     consumed by traversal, A02/claims, stats, consistency, profile,
                     CLI/compact/GraphSession/session. Every matrix row has one
                     deterministic exact or explicit UNKNOWN result; missing provenance is
                     never false exact empty; exact controls unchanged; port endpoint stats
                     agree with claims/traversal; old snapshots explicit unknown; no
                     fabricated nodes; snapshot stays 1.0; no 4f/5/6 claims.
scope:               R5a-R5h; decisions D1-D8 proposed in §11.2; P215.4e only.
non-goals:           P215.4f task-formal producer; P215.5 snapshot v2/re-save/one-time
                     query golden refresh/contract sync; P215.6 full canonical/GPGPU/
                     ascending part-select baseline red/3.2f R6 leftovers; second port
                     declaration map or port layout redesign; second literal/concat/
                     array/packed-member resolver; new DRIVER producer or legacy bridge
                     re-enable; range_lift/R7-old; string/name/suffix/width guesses;
                     `(1,0)`/`(0,0)` defaults; fabricated nodes/port placeholders.
acceptance fixture:  §6 rows F-PORT-PASSTHROUGH, F-PORT-A02-EXACT, F-PORT-A02-UNRESOLVED-NEG,
                     F-PORT-CONST, F-PORT-CONST-NEG, F-PORT-CONCAT, F-PORT-EXPR-NEG,
                     F-PORT-PARTSELECT, F-PORT-WIDTH-MISMATCH, F-PORT-UNCONNECTED,
                     F-PORT-INOUT-REF, F-PORT-DIRECTION, F-IFACE-MODPORT, F-IFACE-ARRAY-NEG,
                     F-INST-ARRAY, F-UNPACKED-ARRAY-PORT, F-PORT-STATS, F-PORT-DEPTH-PARITY,
                     F-PORT-CONSISTENCY, F-PORT-SNAPSHOT-LEGACY, F-PORT-NEG-CONTROLS.
baseline:            base 972f02d7 (PLAN rev68; P215.4d closed ec53331e); cache 5.26 /
                     graph 83 / snapshot 1.0; graph_sha ff2e82f9…; query_sha 7222f1f5…;
                     4d required gate 378 passed / 1 deselected (base-identical P215.6
                     ascending red); known-red inventory at 972f02d7: 2 test_p202_connection_scope
                     failures (R5 targets), 2 trace baseline reds from 4c closure
                     (test_trace_lookup::test_exact_root_and_bit_parent,
                     test_trace_manifest::test_manifest_bit_parent_and_missing), 1
                     deselected p198_4 ascending red; no full canonical.
closure deps:        P215.4d closed; P215.4c closed; P215.3.3d/3.3a-c/3.2e/f/g closed;
                     P215.2.6 parity closed; P215.4e closes R5 only; P215.4 parent open;
                     P215.4f sibling (no 4f closure claim); P215.5 after P215.4 parent;
                     P215.6 last. Missing producer facts (unsupported expression/dynamic
                     connection/unknown direction) stay explicit UNKNOWN, never guessed.
semantic rule card:  §3 (state axes, M1-M6, T1-T16, invariants/negative/forbidden,
                     claim/verify rules, stats semantics, depth/neighbor parity,
                     projection contract, precedence/legacy tables).
variant matrix:      §6 (deterministic Before/After, negative controls included).
consumer inventory:  §7.
shared mechanism:    §3.3 M1-M6 + §5 deletion/change strategy; one authority per axis.
version/snapshot:    §9. No preassigned numbers; actual serialized graph payload change
                     bumps CACHE_VERSION+GRAPH_SEMANTICS_VERSION together with enumerated
                     delta + graph_baseline/fingerprint recapture; query-only phase no
                     graph bump/graph_sha unchanged/query_sha update allowed; snapshot
                     1.0 additive connection marker + loader guard; P215.5 owns v2/golden.
design-review req:   independent read-only pre-implementation design review must close
                     P0/P1 before implementation; then independent WIP review and
                     frozen-tree closure review; no self-approval.
residual risks:      width-mismatch/expression mapping policy; port stats counting
                     connection facts; claim semantics for inout/ref/interface;
                     marker/legacy kind choice; JSON contract additive fields; CC growth.
```

### ADR (arch_update Stage 0 summary)

```text
Current architecture:
  Instance port connections are split across ConnectionExtractor (coarse edge
  parent↔instance port, direction/drop heuristics), semantic/connections.py
  (name-only connection pairs), bit_expansion bit-bridge passes (2 competing
  producers), interface pass (heuristic member edges), and verification A02
  applicability-only guard (duplicated in CLI/session). No typed connection
  record exists; queries/claims/stats each run different guards.

Target architecture:
  ONE connection provenance authority (M1 schema/producer in semantic/
  connection_provenance + graph/connection_record; M2 one typed mapping
  materialization pass; M3 shared query/claim predicate; M4 port endpoint stats;
  M5 direction/modport/array authority; M6 additive snapshot marker/guard).
  Instance ports get exactly one typed record per connection relation; every
  graph CONNECTION edge (coarse carrier + typed bit/range mapping) refers to
  or carries the record and typed endpoints/precision; queries/claims/stats/
  projections consume M3/M4 only.

Why old structure cannot carry R5:
  Name-only connection pairs cannot represent constants, concat, part-select
  ranges, unconnected vs dropped, direction/role, interface members or
  array-of-instance element mapping; two bridge producers disagree on
  provenance; applicability-only A02 cannot distinguish exact connection
  facts from missing ones; stats ignoring connection edges contradicts fanin
  and claims; each call site would need its own guess, violating rule 16.

Condition/contract changes:
  Additive connection provenance schema in graph node/edge payload (and
  additive snapshot marker 1.0); query/claim/stats/consistency behavior for
  port/connection targets changes from implicit/partial to exact-or-UNKNOWN;
  superseded A02 exact expectations in tests enumerated §8; no rename of
  existing public command/claim types; JSON contract docs/capabilities sync
  in same batch (P215.5 owns broader contract sync).

Impact / migration / rollback:
  Graph payload change requires cache+graph bump together + graph_baseline/
  fingerprint recapture with enumerated delta; old snapshots lack connection
  marker -> legacy_snapshot_exactness_layout unknown for affected port/
  connection facts; no v2. Phases are independently revertable to previous
  closed tree; old producer edges not deleted until replacement exact; no
  consumer guard wired before producer exists.

Acceptance matrix:
  §6 deterministic rows + §8 required targeted tests/static gates; independent
  design/WIP/closure reviews; no full canonical until P215.6.
```

---

## 2. Observed baseline probes at `972f02d7` (read-only)

All probes used `UnifiedTracer(sources=...)`/`build_graph(use_cache=False)`, `run_cli.py`, `GraphSession`, and `driver_stats_outcome`/`verify_claim` on temporary fixtures; no repository writes. Probe names map to §6 fixtures.

| Probe | Fixture / query | Observed at `972f02d7` |
|---|---|---|
| P-SIMPLE (A) | `sub(input [7:0] a, output [7:0] y); assign y=a; endmodule top(input [7:0] ia, output [7:0] oy); sub u(.a(ia),.y(oy));` | Nodes: `top.u.a PORT_IN (7,0)` extra `{direction:input,width:(7,0)}`; `top.u.y PORT_OUT (7,0)`; `top.ia`/`top.oy` `extra={}`; bit nodes `(0,0)` parent port. Edges: coarse `top.ia->top.u.a` and `top.u.y->top.oy` `CONNECTION assign_type=connection src_end=None dst_end=None prec=None`; bit edges `top.ia[i]->top.u.a[i]`, `top.u.y[i]->top.oy[i]` `CONNECTION assign_type=continuous` endpoints None. Queries: `u.a` fanin1 `[top.ia]`, fanout1 `[top.u.y]`, fanoutD `[top.oy,top.u.y]`; `u.y` fanin1 `[top.u.a]`, faninD `[top.ia,top.u.a]`, fanout1 `[top.oy]`; `u.a[3]` fanin1 `[top.ia[3]]`; `u.y[3]` fanin1 `[top.u.a[3]]`; `oy[3]` fanin1 `[top.u.y[3]]`; stats `u.a (0,false,false,None)`, `u.y (1,false,false,None)`, `u.a[3] (0,...)`, `u.y[3] (1,...)`, `oy[3] (0,...)`. Claims: `u.y[3]<-u.a[3]` unknown `port_connection_unresolved`; whole `u.y<-u.a` verified; `u.y[3]<-top.ia[3]` contradicted (non-transitive); `oy[3]<-top.ia[3]` contradicted; bit `ia[3]->u.a[3]` verified; bit `ia[3]->oy[3]` contradicted; path `ia->oy` verified. |
| P-A02 (struct.sv) | `child #(W=4) u(.a(4'd0),.y())`; claim `top.u.y[3] <- top.u.a[3]`; fanin/profile/session/stats | No CONNECTION edges at all (constant and empty output dropped); port nodes `top.u.a (3,0)` `top.u.y (3,0)` with `extra={}`; internal typed DRIVER `u.a[3]->u.y[3]` with `resolved_driver` + `typed_applicability_parent`. Claim = unknown `machine.unknown_kind=port_connection_unresolved`, `query_unknown.kind=port_connection_unresolved`, deps `[]` (CLI + GraphSession). Fanin `u.y[3]` = count1, precision bit, resolution exact, `query_unknown=None`, `driver_count=1`, drivers `[top.u.a[3]]`; profile = resolution exact, precision bit, driver_count1, no `query_unknown` key; GraphSession drivers same no `query_unknown`; stats `u.y[3]=(1,false,false,None)`, `u.a[3]=(0,false,false,None)`, `u.y=(1,...)`, `u.a=(0,...)`. |
| P-CONST/CONCAT/EXPR | `u1(.a({p[3:0],q[3:0]}),.y(r)); u2(.a(8'hA5),.y()); u3(.a(p&q),.y())` | `adapter.get_instance_connection`: `u1=[('y','r')]` (concat dropped), `u2=[]` (constant + empty dropped); `u3` expression dropped (`Conversion`/`BinaryOp` no mapping). No connection edges into `u1.a/u2.a/u3.a`; CLI `trace fanin top.u1.a` = `{count:0, precision:'bus', resolution:'exact', query_unknown:None, driver_count:0}`; `top.u2.a` same; `trace fanout top.p` = `{count:0, precision:'bus', resolution:'exact', query_unknown:None}`; compact `top.u2.a` same exact empty. |
| P-PARTSEL (C) | `sub u(.a(ia), .y(oy[15:8]))` with `oy[15:0]` | `top.oy[15:8]` node `SIGNAL width=(15,8) parent=top.oy extra={placeholder:True, placeholder_reason:'edge endpoint not declared', kind_origin:'edge_placeholder'}`; coarse `top.u.y->top.oy[15:8]`; bit edges `top.u.y[k]->top.oy[8+k]` `CONNECTION assign_type=connection` with `src_end=BitRef(u.y[k],k)`, `dst_end=BitRef(oy[8+k],8+k)`. Queries: `u.a` fanoutD `[top.oy[15:8], top.u.y]` + `unknown_layout`; `u.y` fanoutD `[top.oy[15:8]]` + `unknown_layout`; `oy[15:8]` fanin/fanout `[]` + `unknown_layout`, stats unknown `unknown_layout`; `oy[8]` fanin1 `[top.u.y[0]]`, stats `(0,...)`; claims: driver `oy[8]<-u.y[0]` verified; bit `u.y[0]->oy[8]` unknown `port_connection_unresolved`; driver `u.y[0]<-u.a[0]` unknown `port_connection_unresolved`. |
| P-WIDTH-MISMATCH (D) | `sub` input `[7:0]`, top `ia[3:0]`, `.a(ia)` | `top.ia (3,0)`, `top.u.a (7,0)`; only coarse edge `top.ia->top.u.a`; no bit connection edges. `top.u.a[0]` fanin1 `[]`/unknown None, faninD `[top.ia]`/unknown None; `top.u.a` fanout1 `[top.u.y]`, fanoutD `[top.oy, top.u.y]`; bit claim `top.ia[0]->top.u.a[0]` unknown `bit_node_missing`; driver claim `u.y[0]<-u.a[0]` unknown `port_connection_unresolved`. |
| P-INOUT/REF (E) | `sub(inout wire [7:0] io, ref logic [7:0] rr); assign io=rr;` top `sub u(.io(io),.rr(rr)); assign rr=8'h0;` | `top.u.io PORT_INOUT (7,0)` extra `{direction:inout}`; `top.u.rr PORT_IN (7,0)` extra `{direction:input}` despite `PORTDECL sub rr ArgumentDirection.Ref` (adapter returns `('rr','input')`). Edges: `top.u.io->top.io CONNECTION connection` (inout), `top.rr->top.u.rr CONNECTION connection`, `top.rr[0]->top.u.rr[0]` `CONNECTION connection` with BitRef endpoints; coarse `top.u.rr->top.u.io DRIVER` + typed bits. Claims: driver `u.io<-u.rr` verified; `u.rr<-8'd0` contradicted (non-transitive); `u.io[0]<-u.rr[0]` unknown `port_connection_unresolved`. `test_connection_extractor.py::test_tri_state_inout_no_connection` passes only because it asserts absence of reverse `('top.bidir','top.u_buf.bidir')`, while actual edge is `top.u_buf.bidir -> top.bidir` (probe of that fixture confirmed). |
| P-IFACE | `sim/tests/fixtures/json_contract/iface.sv`; custom H2 `writer/slave` + `bus_if bf()` | `iface.sv`: `top.u_prod.m` `PORT_IN width=None extra={direction:'input', width:None}`; no whole-port CONNECTION edge; member `top.u_prod.m.data->top.u_if.data CONNECTION connection` coarse + `...data[0]->...data[0] CONNECTION continuous` no endpoints; `producer.m.{clk,data,valid}` have `modport_dir=input/output/output` + `port_derived=True`, instance/interface nodes do not. H2: `top.bf.addr`/`top.u_w.b.addr` `modport_dir=None`; edges `top.bf.addr->top.u_s.b.addr`, `top.u_w.b.addr->top.bf.addr` coarse connection + synth endpoint-less bit edges; `top.u_w.b` `PORT_IN width=None extra={direction:'input'}` fanin/fanout unknown `unknown_layout`; claim `top.bf.addr<-top.u_w.b.addr` verified; `top.u_w.b.addr<-top.u_w.a` verified; bit `top.u_w.a[0]->top.bf.addr[0]` contradicted. |
| P-INST-ARRAY (I) | `sub arr[2] (.a(a), .y(y)); top y[1:0]` / `sub G[2]` in generate | pyslang portConnections for `arr[0]`: `('a','a'),('y','y[1]')`. Graph edges `top.a->top.arr[0].a`, `top.a->top.arr[1].a`, `top.arr[0].y->top.y[1]`, `top.arr[1].y->top.y[0]`; `top.y[0]`/`top.y[1]` `width=(0,0) extra={placeholder:True, placeholder_reason:'edge endpoint not declared', kind_origin:'edge_placeholder'}`; no bit connection edges for instance-array paths. CLI `drivers top.y` = `{count:0, precision:'unknown', resolution:'exact', query_unknown:{kind:'unknown_layout'}, driver_count:0}`; `loads top.a --depth 1` = `{count:2, precision:'bit', resolution:'exact', query_unknown:None, loads:[top.arr[0].a, top.arr[1].a]}`. Exact base failures: `test_p202_connection_scope.py::test_instance_array_instantiation_site_uses_parent_net` (`drivers top.y count 0 == 2` failed) and `::test_instance_array_named_like_generate_block` (`drivers top.y [] != ['top.G.G[0].y','top.G.G[1].y']`). |
| P-UNPACKED-ARRAY (J) | `sub(input [7:0] a[0:3], output [7:0] y[0:3]); ...` top arrays | Base nodes `top.ia/top.oy/top.u.a/top.u.y` `width=(7,0)` extra `{array_count:4,is_array:True,array_bounds:{lower:0,upper:3,count:4,direction:'ascending'}}` (instance extra also `direction`); elements `array_element` (`top.u.a[0..3]` also `layout_source=semantic/ref_select=element`). Edges coarse `top.ia->top.u.a` + element `top.ia[i]->top.u.a[i]` `CONNECTION continuous` endpoints None; `u.y[0]->oy[0]` same. Queries: `u.y[0]` fanin1 `[u.a[0]]`, faninD `[ia[0],u.a[0]]`, stats `u.y` `(4,true,false,None)`; claim `u.y[0]<-u.a[0]` verified (A02 guard not triggered), bit `ia[0]->u.a[0]` verified, `u.y[0]<-u.a[0][0]` unknown `array_element_missing`. |
| P-UNCONNECTED | `sub(input [7:0] a, output [7:0] y); assign y=a;` `sub u(.a(),.y())` | `top.u.a`/`top.u.y` nodes exist width `(7,0)` extra `{}`; no connection edges; internal `u.a->u.y` DRIVER; fanin/fanout of `u.a`/`u.y`/bits exact empty, `query_unknown=None` — same as dropped connection. |
| P-STATS-PORT | probes A + struct + unpacked | `driver_stats_outcome`: input port `u.a` `(0,false,false,None)` though fanin `[top.ia]`; output port `u.y`/`u.y[3]` `(1,false,false,None)` even when A02 claim unknown; top output `oy` `(0,...)` though fanin `[u.y]`; unknown port `top.u_w.b` width None stats `unknown_layout`; `u.y` array port `(4,true,false,None)` (counts four internal element DRIVERs). |
| P-BRIDGES | compare A/D/J/iface vs C/E/H | `expand_bus_conn_bit_bridges` produces `CONNECTION` edges with `BridgeEndpointPair(BitRef)` in C/E/H; `synthesize_missing_bit_bridges` produces `CONNECTION assign_type=continuous` with `src_end=None/dst_end=None/precision=None` in A/D/J/iface; interface coarse member edges from `bridge_interface_member_signals`; no record on any. |
| P-EDGE-PLACEHOLDER | C/I/array | `SignalGraph.add_trace_edge` auto-creates `width=(0,0)` or `(15,8)` placeholder nodes with `extra.placeholder=True/kind_origin=edge_placeholder`; `classify_node` -> `unknown_layout`; no semantic metadata. |
| P-ENV | `test_connection_extractor.py` (11 passed), `test_p215_3_3d_port_layout.py` (28 passed), `test_p200_01_claim_authority.py + test_p197_12_port_node_missing.py + test_p204_7_4_interface.py + test_p202_connection_scope.py + test_p194_5g_instance_ports.py` (24 passed / 2 failed in p202); `git rev-parse HEAD` = `972f02d77b3822484b9c5b6e207f27909ab6d69f` | Only the 2 p202 failures occurred at base in this targeted probe; 4d closure knows the 2 trace baseline reds and 1 deselected p198_4 ascending red. No repository files modified. |

---

## 3. Semantic Rule Card

### 3.1 Input facts

```text
nodes:   port node (is_port=True; module-definition/top or instance namespace),
         port-derived member node (extra.port_derived/interface member),
         bit/range/slice/element/member nodes, literal nodes (width-literal
         canonical W'dVALUE / 1'b0/1'b1), CONST/OP nodes, structural INSTANCE
         / GENERATE_BLOCK nodes.
edges:   TraceEdge kind (DRIVER/CONNECTION/BIT_SELECT/CLOCK/RESET), assign_type,
         src/dst, source, expression, expr_id/assignment_id, condition/chain,
         source_location, src_end/dst_end (EdgeEnd), precision (BIT/BUS/COARSE),
         extra (typed_parent*/typed_applicability*, resolved_driver, bridge
         endpoint pair, connection_provenance record).
metadata: TraceNode.width/is_signed/is_port/modport_dir/parent/pbs/pbe/bit_range/
          array_element/is_array/array_count/array_bounds/packed_member/
          layout_source/layout_ref/ref_select/placeholder; PortLayout width/
          signed/status/direction/array_count; DriverRef/driver contract.
graph:   node/edge set, expression_store/assignments/expr_trees, unknowns,
         authority markers (9 existing families + new connection family).
query:   target id (+ relative/aliases), --bits/depth/module, direction
         (fanin/fanout), claim types driver/bit/path/connection, stats,
         projections CLI/compact/GraphSession/profile/evidence/consistency/
         --bits/paths/dataflow/impact.
```

### 3.2 State axes

```text
A port direction / role:
  input | output | inout | ref | interface (whole/modport member) | unknown |
  missing module definition/declaration | map_incomplete | top-level boundary
  (external) | port-to-port | positional mapping.

B port form / layout (consumed from P215.3.3d, not re-owned):
  scalar (0,0) | packed vector descending/ascending/nonzero-LSB | packed
  multidim | packed struct/union | unpacked array element/base | generate/nested
  instance | parameterized per-instance | whole interface/modport | interface
  member | interface-port array | real/shortreal/string unsupported | declared
  missing/map incomplete.

C connection expression shape (semantic AST -> M1):
  whole declared signal (NamedValue) | part-select/range select | constant
  literal (supported integral b/o/d/h, optional s) | concatenation/repeat
  (complete/incomplete/unsupported subrange) | conversion wrapper around
  supported form | unary/binary/member/call/other expression (unsupported unless
  existing accepted typed IR maps exactly) | empty/unconnected (.port()) |
  interface expression | array-of-instance elaborated connection (declared
  bounds/index) | positional connection | parenthesized/cast forms.

D connection mapping / provenance state:
  exact whole+bit map (typed range/bit endpoints, record exact) | exact
  whole-only + bit mapping unknown (width mismatch/unknown range) | unresolved
  expression/dependency mapping | unconnected explicit exact | unsupported
  declared port layout/type | unknown direction | missing record (synthetic/
  stale graph) | legacy snapshot marker absent/unknown/future | duplicate
  conflicting records.

E instance/port topology:
  normal named/positional instance | generate/nested instance | array-of-
  instance element (declared array bounds/index) | unpacked array port
  element | interface instance/member/array | top-level port boundary |
  port-to-port copy | inout/ref.

F edge state:
  coarse CONNECTION carrier | typed bit/range CONNECTION edge with record |
  endpoint-less continuous CONNECTION edge (forbidden output) | endpoint
  placeholder node (forbidden for connection targets) | parallel/duplicate
  edges | DRIVER edge internal to instance (P215.4d contract) | BIT_SELECT
  structural edge.

G query / claim / projection:
  fanin/fanout depth1 | fanin/fanout default/deep | multi-hop/transitive;
  driver/bit/path/connection claims; driver_stats_outcome/conflict; CLI/compact/
  GraphSession/profile/evidence/consistency/--bits/paths/dataflow/impact.

H snapshot state:
  fresh 4e connection marker | old 4d/4c 1.0 snapshot missing connection marker
  (port layout fresh or legacy) | unknown/future marker.

I outcome:
  exact | explicit UNKNOWN(kind, reason, dependencies) | exact-subset + unknown
  only where independently proven local exact facts under 4c T6 rules (not used
  to hide unresolved connection target facts).
```

### 3.3 Shared authoritative mechanisms (one authority per axis)

```text
M1 Connection provenance schema + single extraction/producer authority
   New single authority module (name provisional; one implementation):
     trace/core/graph/connection_record.py (frozen schema types/serialization)
     trace/core/semantic/connection_provenance.py (producer/record builder/
     lookup/predicate helpers; or one module if review keeps one file).
   Record (schema id `p215.4e-connection-v1`) per instance port connection
   relation, keyed by (instance_path, port_name), and referenced by every
   connection edge:
     schema, record_id, instance_path, port_name, port_node_id,
     direction (input|output|inout|ref|interface|unknown from semantic port
       declaration/modport; never defaulted),
     role (parent_to_port|port_to_parent|bidirectional|unconnected|
       interface_link),
     port_layout {status,width,signed,array_count,array_bounds} (copied/read
       from P215.3.3d authority, not re-derived),
     parent_endpoint (SignalRef|BitRef|RangeRef|LiteralRef|RepeatRef|None),
     port_endpoint (SignalRef|BitRef|RangeRef|None),
     segments: ordered list of mapping steps {src_end,dst_end,precision,
       literal_bits} built by shared literal/concat/array authorities,
     whole_status: exact|unresolved|unsupported|unknown_direction|legacy,
     bit_map_status: exact|unknown_width_mismatch|unknown_range|unsupported|
       unknown_direction|legacy,
     reason_kind (closed existing kind: port_connection_unresolved /
       unknown_layout / legacy_snapshot_exactness_layout / ... or None),
     dependencies (parent signal/port ids for unknown propagation),
     source_expr_kind (signal|part_select|slice|constant|concat|repeat|
       expression|unconnected|interface|array_instance|...),
     source_location/file/line when available,
     array_index/array_bounds for array-of-instance/unpacked elements.
   Extraction: extend `semantic/connections.py` with ONE structured
   `get_instance_port_connections(inst)` returning every port (including
   unconnected and dropped/unsupported expressions) with semantic expression
   object; keep existing `get_instance_connection()` as a thin wrapper over
   that single implementation for compatibility (no duplicate parser).
   `ConnectionExtractor` consumes it: creates/validates declared port nodes
   via P215.3.3d port authority + semantic direction (M5); creates one record
   per port; emits coarse carrier edge (when exact/supported whole endpoint)
   referencing record; never drops a port connection silently; never emits
   semantic fallback direction. For interface links, record interface link
   with explicit member list/directions from semantic modport (M5).
   Storage: edge.extra["connection_provenance"] JSON-safe record reference/
   payload + existing TraceEdge.src_end/dst_end/precision for typed mapping;
   no second hidden table required for query (graph is source of truth), but
   graph-level record index helper may index records by port/target.
   Reuse TraceEdge/endpoints/BridgeEndpointPair schemas; no duplicate literal
   parser or concat plan: literal normalization/bit mapping calls P215.4d M1
   authority (`endpoint_compiler._parse_literal`/shared literal helper);
   concat uses `concat_layout`/Expression IR plan; array bounds use P215.4d
   M4/shared layout resolver.
M2 One connection mapping materialization pass (typed CONNECTION edges)
   New/refactored single builder pass (replacing connection branches of
   `bit_expansion.expand_bus_conn_bit_bridges` and
   `expand_bus_conn_bit_bridges`/`synthesize_missing_bit_bridges` CONNECTION
   mapping; keep structural bit-node/BIT_SELECT pass):
   - consumes M1 records, not raw graph/id strings; for each exact mapping
     writes typed CONNECTION edge(s) with `src_end/dst_end` (BitRef/RangeRef/
     SignalRef/LiteralRef/RepeatRef), `precision`, and record pointer; one
     assignment/connection record identity shared by coarse carrier and bit
     children (dedup in stats/claims).
   - materializes missing endpoint bit/range nodes through the shared
     metadata writer (P215.3.3d/P215.4d M2) with semantic width/parent/pbs/
     pbe/br; never uses `SignalGraph.add_trace_edge` placeholder as a
     connection endpoint; unknown/mismatch creates no fabricated nodes.
   - single array/instance mapping over declared bounds/index sequence
     (`array_bounds`, semantic instance array declaration), never bracket-in-id
     heuristic; no `range(lo,hi+1)` raw index assumption.
   - interface member links consume M1 interface records/modport directions;
     replace `bridge_interface_member_signals` heuristic with record-driven
     edges (still `EdgeKind.CONNECTION`, never DRIVER); whole interface port
     keeps explicit layout-unknown boundary.
   - preserves `SVQ_BIT_BRIDGE` narrowed CONNECTION-only semantics (no DRIVER
     producer); bridge endpoint schema remains compatible for P215.4d R2
     bridge edges (4e must not change 4d bridge contract).
   - no second producer of CONNECTION bit edges for ports/references; old
     connection bridge code deleted/reduced to calls into M2.
M3 Shared query/claim connection predicate + outcome authority
   ONE shared query helper in query/connection_provenance.py (or extension
   of query_provenance imported once; no duplicate conditions in CLI/session/
   verification):
     connection_record(graph, port_or_edge) -> record | None
     connection_unknown(graph, target_or_edge, *, context) -> QueryUnknown|None
     connection_claim_unknown(graph, claim_endpoints, path_edges) ->
       QueryUnknown|None
     connection_stats_unknown(graph, target, outcome) -> QueryUnknown|None
   Decision rules:
   - fresh graph marker exact + exact record + layout known -> None (exact);
   - fresh missing/unresolved/width-mismatch/unknown-direction/unsupported
     record affecting target or traversed connection boundary ->
     `make_unknown("port_connection_unresolved", deps)` (existing closed kind;
     deps sorted graph ids; no new enum kind);
   - old snapshot missing connection marker -> `legacy_snapshot_exactness_layout`
     (existing 4d additive kind) unless an existing higher-rank legacy flag
     (e.g. legacy_port_layout -> legacy_snapshot_port_layout) wins by 4c
     precedence; loader flag `legacy_connection_provenance`;
   - node layout unknown (width None/layout_source unknown/placeholder) keeps
     its existing deterministic kind (`unknown_layout`/etc) by 4c precedence;
     never widen/backfill;
   - connection unknown absorbed by outcome API (fanin/fanout/profile/session/
     CLI/evidence/consistency/--bits/paths/dataflow/impact) before membership/
     edge/reachability; exact-only lists never include conservative deps.
   Consumers: SignalTraversal/SignalTracer outcome, query_provenance target/
   classification integration, verification A02 helpers replaced (delete
   `_port_typed_fallback_unknown`, `_port_typed_bit_unknown`,
   `_port_typed_unknown_claim`, `_path_has_port_typed_fallback`, duplicate
   `cli/core/semantic/verify.py:157-161` and `query/session_ops.py:137-139`),
   driver_stats_outcome, profile, trace evidence, consistency, GraphSession/
   session, CLI trace/verify/--bits/paths/dataflow/impact.
M4 Port endpoint stats authority
   Extend shared `driver_stats_outcome`/target facts (same authority as 4d M3
   + 4c QueryOutcome): consult M3 connection unknown BEFORE counting; if
   UNKNOWN -> DriverStatsResult(0, false, false, unknown) with conflict
   unknown, zero exact lists; if exact and target is a port/port-derived
   endpoint (or connection record attaches at target), exact CONNECTION
   record facts are target driver facts alongside exact internal DRIVER facts
   (direction/role aware; whole+bit same record identity dedup; conditional
   false for connection; multi_driver iff >=2 unconditional distinct target
   facts; conflict possible iff exact facts overlap without mutual exclusion);
   non-port signals keep existing DRIVER-only stats semantics (no regression).
   CLI fanin driver_count/multi_driver/conditional_drivers/conflict_analysis,
   profile driver_count/load_count, GraphSession count/query_unknown, stats
   API all consume same result; no conservative/unknown counted as known.
M5 Port direction / modport / array authority
   ONE semantic direction/modport/array fact path:
   - use semantic port declaration `port.direction` (`In`/`Out`/`InOut`/`Ref`/
     interface/modport) normalized in one helper; extend/consume P215.3.3d
     `PortLayout.direction` (currently already carries direction in
     layout_resolver.py:42-47/206-238) and write direction for both
     top-level and instance port nodes (e.g. extra["direction"]); keep
     NodeKind/PORT_* compatibility but never treat NodeKind PORT_IN as proof
     of input direction when `direction` is missing/unknown;
   - delete `_port_extra` silent fallback to PORT_IN as semantic direction
     (retain explicit `direction:"unknown"/"missing"` markers), delete
     `_symbol_port_direction` substring heuristic, replace
     `get_port_name_and_direction` default input/ref→input use in connection
     path (adapter compatibility wrapper may normalize for old tests but
     connection authority uses semantic helper);
   - interface modport: derive interface link/member direction from semantic
     port/modport declaration and materialize `modport_dir` for module,
     instance and interface member nodes/member records (no node-id split
     matching that misses instances); whole interface port layout None stays
     explicit unsupported; interface-port array whole None/members keyed-only;
   - array-of-instance: resolve declared instance array bounds/index order
     from semantic declaration/elaboration (shared array bounds authority/
     P215.4d R9) and use semantic portConnections directly, not id bracket
     slicing; unpacked array port elements use declared element bounds; never
     guess/order-reverse by name.
M6 Snapshot 1.0 additive connection marker + legacy guard
   Add additive 1.0 marker family to models._PROVENANCE_FAMILIES (snapshot
   payload/object metadata, never a `SignalGraph.to_dict` schema field):
     connection_provenance_authority = "p215.4e-connection-v1"
     legacy flag: legacy_connection_provenance
   Fresh build/cache hydrate sets fresh marker/legacy=False (same three
   producers as 3.3d P1-3); snapshot save emits marker; loader
   `apply_snapshot_provenance` sets legacy true when missing/unknown/future.
   Shared `evaluate_legacy_unknown`/M3 guard returns existing
   `legacy_snapshot_exactness_layout` (or higher-rank existing 4c port legacy
   kind if legacy_port_layout true) for affected port/connection shapes;
   unrelated old targets unaffected. SNAPSHOT_VERSION stays 1.0; no v2 /
   re-save / query golden / contract sync (P215.5).
```

### 3.4 Decision table (deterministic; maps §6 matrix rows)

```text
| # | State | Result | Basis | Positive fixture | Negative/control |
|---|---|---|---|---|---|
| T1 | known port layout + exact whole-signal connection, same width | one record exact whole+bit map; typed CONNECTION carrier + bit edges with endpoints/precision; fanin/fanout depth1/default exact; port stats count exact connection fact(s); whole/bit driver/bit/path claims exact verified, wrong exact contradicted | M1+M2+M3+M4+M5 | F-PORT-PASSTHROUGH | wrong driver/bit contradicted; non-port stats control unchanged; F-PORT-NEG-CONTROLS |
| T2 | known layout + exact part-select/range connection, declared range resolves | record exact whole+bit range mapping; typed RangeRef/BitRef endpoints; slice target node semantic metadata through shared writer (no placeholder); no unknown_layout; fanin/fanout/stats/claims exact | M1+M2+M4 | F-PORT-PARTSELECT | unknown/mismatched range explicit unknown; no fabricated slice node; no parent bus fallback |
| T3 | known layout + supported constant literal tie | record exact using shared literal authority; canonical whole literal node `W'dVALUE` + bit literals `1'b0/1'b1`; exact whole/bit fanin/stats/claims; no dropped edge | M1+M2+M4 | F-PORT-CONST | unsupported x/z/unsized/real literal -> T5 unknown; truly undriven exact-empty control |
| T4 | known layout + concat/repeat connection with complete shared plan | record exact ordered segments/bits via concat/literal authority; typed endpoints; exact whole/bit fanin/stats/claims; no bogus per-operand whole edges | M1+M2+M4 | F-PORT-CONCAT | incomplete/unsupported subrange -> T5 unknown; direct single-signal control T1 |
| T5 | connection mapping unresolved: unsupported expression/operator, width mismatch, unknown range, unknown direction, missing record on fresh graph | record unresolved; whole (if endpoints known coarse) retains whole-fact exact only where defined; bit/cross-boundary queries/claims/stats -> target-level UNKNOWN `port_connection_unresolved` both depth1/default, exact lists [], precision unknown, drivers/loads [] stats 0/false/false unknown conflict unknown claims unknown; parent dependency signals fanout/claims unknown with deps; never false exact empty/parent-bus fallback | M1+M3+M4 | F-PORT-EXPR-NEG, F-PORT-WIDTH-MISMATCH, F-PORT-A02-UNRESOLVED-NEG | equal-width exact control T1; unrelated signal exact; no fabricated edge/node; whole-port explicit boundary pinned in matrix |
| T6 | explicit unconnected port `.p()` | exact_unconnected record; port node/materialized per port authority; no connection edges; fanin/fanout exact empty where no other fact, no query_unknown; internal claim allowed exact (record exact); parent-side absent endpoint unresolved_endpoint only if queried | M1+M3+M5 | F-PORT-UNCONNECTED | synthetic missing-record fixture -> T5 unknown (missing unknown != explicit unconnected exact); wrong-path contradicted only exact |
| T7 | direction missing/unknown/declared_missing/map_incomplete | record direction unknown/unresolved; no default `input`/PORT_IN semantic; explicit unknown `port_connection_unresolved` (layout diagnostics preserved); queries/claims unknown; node remains structural | M1+M3+M5 | F-PORT-DIRECTION (synthetic unknown direction) | known input/output/inout/ref controls exact; 3.3d declared_missing/map_incomplete controls preserved |
| T8 | inout / ref / port-to-port | semantic direction/role retained (`inout` bidirectional record with existing graph edge direction; `ref` separate from input); exact mapping/claims for known layouts; inout connection claim/path direction semantics explicit; no reverse fabricated edge; no default ref→input mislabel | M1+M2+M3+M5 | F-PORT-INOUT-REF | wrong direction claim contradicted only exact; missing direction T7 unknown; existing inout control adapted |
| T9 | interface/modport ports | whole interface port layout None stays explicit layout-unknown boundary (no promotion, no whole-port verified); interface link record with modport directions for members; member records/edges typed and exact where key/member layout+direction resolve; instance/module/interface member `modport_dir` materialized; unresolved member/dir -> T5 unknown | M1+M2+M3+M5 | F-IFACE-MODPORT | whole interface port claim unknown/not verified; interface-port array whole None/members boundary F-IFACE-ARRAY-NEG; hidden/unknown member explicit unknown |
| T10 | array-of-instance port | declared instance array bounds/index + semantic elaborated portConnections drive records/typed edges; per-element target nodes semantic (no edge placeholder); mapping exact (e.g. arr[0].y->y[1], arr[1].y->y[0] as elaborated, pinned by fixture); drivers/fanin/fanout/stats/claims exact; closes 2 p202 tests | M1+M2+M3+M4+M5 | F-INST-ARRAY | unknown/mismatched array bounds/index -> T5 unknown no fabricated mapping; same-name generate block control; no bracket `"["` skip |
| T11 | unpacked array port connection | element records/typed endpoints using declared element bounds/order; element driver/bit claims exact; coarse/whole array relation exact; missing element `array_element_missing`; count/bounds mismatch T5 unknown | M1+M2+M3+M5 | F-UNPACKED-ARRAY-PORT | scalar/array/packedmd negatives unchanged; no fabricated elements; 4d R9 controls unchanged |
| T12 | A02 claim closure (driver/bit/path/connection) | classification by shared M3 predicate: exact connection record(s) for endpoint/path -> evaluate exact graph facts (internal DRIVER + connection records) and return verified/contradicted with exact evidence; any deciding port connection unresolved/missing/legacy -> UNKNOWN `port_connection_unresolved` (fresh) or legacy kind before membership/edge/reachability; top-level port boundary not A02-guarded | M1+M2+M3 | F-PORT-A02-EXACT (struct.sv claim verified) | F-PORT-A02-UNRESOLVED-NEG retains unknown; wrong driver/bit/path exact contradicted; session/CLI/GraphSession parity; no blanket applicability-only unknown |
| T13 | port endpoint stats/conflict | exact port endpoint stats count exact CONNECTION facts (role/direction aware) + exact internal DRIVER facts, dedup same record whole+bit, deterministic multi/conditional/conflict; unresolved port -> stats 0/false/false + unknown attached, conflict unknown, parity with fanin/claims/profile/session; non-port stats unchanged | M3+M4 | F-PORT-STATS | A02 unresolved stats unknown; exact empty vs unknown distinct; no conservative deps counted; non-port control unchanged |
| T14 | depth / neighbor parity | unresolved connection target: depth1 and default same UNKNOWN, empty exact lists, no depth-dependent parent-bus answer; exact connection: depth1 immediate neighbor(s), default exact expansion; same query_unknown/precision; no conservative deps in exact lists | M3+M4 | F-PORT-DEPTH-PARITY | width-mismatch bit fixture D both depths unknown; exact passthrough depth parity control; parent-side dependency unknown parity |
| T15 | old 1.0 snapshot missing connection marker | loader sets legacy_connection_provenance true; affected port/connection shapes -> `legacy_snapshot_exactness_layout` unknown (4c legacy flags precedence retained); exact lists [], stats 0/false/false/conflict unknown, claims unknown; fresh 4e snapshot exact; unrelated old targets exact | M6+M3 | F-PORT-SNAPSHOT-LEGACY | fresh marker exact controls; 4c/4d flags unchanged; no snapshot v2/golden refresh; unknown/future marker legacy |
| T16 | negative controls / projection parity | missing provenance/fresh unsupported -> explicit unknown (port_connection_unresolved); ordinary exact/unconnected/truly undriven/non-port controls stay exact; all projections report same precision/query_unknown/stats/claim outcome; marker-only dynamic/function/runtime golden rows byte-identical | M3+M4+M6 | F-PORT-NEG-CONTROLS, F-PORT-CONSISTENCY | CLI/compact/GraphSession/profile/evidence/consistency/--bits/paths/dataflow/impact parity; no false verified/contradicted |
```

### 3.5 Invariants, negative controls, forbidden patterns

```text
I1 One authority per axis M1-M6: one connection record builder/schema, one
   connection mapping/bit-edge producer, one query/claim predicate, one port
   endpoint stats path, one direction/modport/array authority, one snapshot
   marker/guard. No second connection extraction/parser, no duplicate
   verification/CLI/session guard, no call-site special case for one fixture.
I2 Connection facts are structural graph facts: coarse carrier + typed bit/
   range edges share one record identity; exact lists contain only true graph
   ids/literal canonical nodes; record mappings use EdgeEnd BitRef/RangeRef/
   SignalRef/LiteralRef/RepeatRef, never node-id string parsing.
I3 Missing/dropped/unsupported/unknown connection provenance is never exact
   empty or parent-bus fallback: fresh -> UNKNOWN `port_connection_unresolved`
   (deterministic reason from existing REASON_TEXT), old snapshot -> existing
   legacy kind; queries/claims/stats/projections all check M3 before membership/
   edge/reachability/counting. Exact explicit `unconnected` is distinct.
I4 No fabricated nodes/placeholders for connection endpoints: semantic bit/
   range/slice/element nodes materialized through shared metadata writer;
   no `edge_placeholder` width (0,0)/(15,8) target; no virtual nodes; no
   `(1,0)/(0,0)` defaults; no port-node fabrication outside port authority.
I5 Port layout stays P215.3.3d (width/signed/status/direction/array facts from
   `port_layout`/`apply_port_layout`); port direction is semantic declaration/
   modport fact, never default input/PORT_IN/name substring; top-level and
   instance ports both carry direction fact.
I6 Constants/concats/repeats consume P215.4d shared literal/concat authorities;
   no second literal parser/formatter; unsupported literal/subrange explicit
   unknown; existing canonical ids `W'dVALUE`/`1'b0/1'b1` preserved.
I7 Interface/modport: whole interface port explicit unsupported/layout unknown
   boundary; member mapping keyed explicitly; modport direction materialized
   for module/instance/interface members; no member→whole promotion; interface-
   port array whole None/members keyed-only boundary preserved.
I8 Array-of-instance/unpacked-array mapping uses declared array bounds/index
   and semantic elaborated connection expressions; no bracket-in-id heuristics;
   no order reversal/name guess; mismatch explicit unknown.
I9 A02 exact closure: exact claimed relation allowed only when every deciding
   connection record is exact (or explicit unconnected where relation does not
   require parent binding); unresolved/missing/legacy -> unknown before
   membership/edge/reachability; no blanket applicability-only unknown and no
   false verified/contradicted; CLI/session/GraphSession/profile/evidence/
   consistency parity.
I10 Port endpoint stats agree with fanin/claims: exact target facts include
   exact connection facts for port endpoints with whole+bit record dedup;
   unresolved -> zero exact counts + unknown + conflict unknown; non-port
   driver/conflict/conditional controls unchanged.
I11 Snapshot 1.0: additive connection marker + loader flag/guard; old 1.0
   snapshots missing marker explicit unknown for affected shapes; fresh
   snapshots exact; 4c five flags + 4d four markers precedence retained;
   SNAPSHOT_VERSION stays 1.0; P215.5 owns v2/re-save/golden/contract sync.
I12 Version/baseline: query-only phase no cache/graph bump, graph_sha unchanged,
   query_sha update allowed enumerated; any actual serialized graph payload
   change bumps CACHE_VERSION+GRAPH_SEMANTICS_VERSION together with enumerated
   delta + graph_baseline/fingerprint recapture; no preassigned numbers; no
   P215.5 golden refresh; no full canonical (P215.6).
I13 Exact controls (4c/4d/3.3d/3.3b/3.2*/P197.12/P215.2.6/SPI) unchanged
   except enumerated superseded A02/inout/interface/array rows with before-fail
   proof; no skip/xfail/golden hiding.
I14 Consumer inventory §7 complete; touched functions must not add new CC debt
   (P215.4d closure P2-3); if over-threshold functions change, keep delta
   explained/reviewed, no hidden ratchet bypass.

N1 no fabricated ids; every returned id exists in graph or is canonical
   literal node; no placeholder connection target returned as exact.
N2 no new string/regex semantic decisions in new code (semantic regex scanner
   clean; allowed dynamic query regex registry unchanged).
N3 missing/unsupported/width-mismatch/unknown-direction/missing-record ->
   explicit UNKNOWN, never false exact empty/parent-bus/width/name/array-index
   guess; parent-side dependency queries also unknown.
N4 exact unconnected/truly-undriven/top-level known port controls stay exact
   empty/verified; missing record synthetic negative explicitly unknown.
N5 non-connection driver/bit/path controls unchanged; real conflict controls
   preserved; single assignment chain CF none; conditional/multi controls pinned.
N6 interface/modport negative: whole interface port claim not verified; missing
   member/modport direction unknown; interface-port array no promotion.
N7 array negatives: array-of-instance unknown bounds/mismatch unknown; same-name
   generate block control; unpacked missing element/mismatch unchanged.
N8 snapshot old/new per shape: old 4d/4c missing marker unknown; fresh marker
   exact; unknown/future marker legacy; unrelated old signal exact.
N9 projection parity negative: CLI/compact/GraphSession/profile/evidence/
   consistency/--bits/paths/dataflow/impact all report same unknown kind/reason/
   precision/stats/claim; no surface-specific fallback; marker-only golden rows
   byte-identical.
N10 no conditionals/disjunction in matrix expected cells; exact ids/order/
   fields pinned.

F1 Name/suffix/bracket/regex/width heuristics; default input/PORT_IN direction;
   `(1,0)`/`(0,0)` defaults; fabricated/virtual nodes; placeholder endpoints.
F2 Second connection parser/record builder/bridge producer/predicate/resolver;
   call-site special case in verification/CLI/session/profile/stats for one
   fixture; patching A02 helpers without M1.
F3 Re-enable legacy DRIVER bridge/producer; add range_lift/R7-old; change 3.3d
   port layout authority or 4d driver/bridge/array contracts; task-formal
   producer in 4e.
F4 Treat UNKNOWN as exact empty/verified/contradicted; conservative deps in
   exact lists; count unknown/connection placeholder as known; hide dropped
   connections as unconnected.
F5 Promote interface member width to whole interface port; fabricate interface
   array members; array order reversal/name guess; map mismatch by parent bus.
F6 Snapshot v2/SNAPSHOT_VERSION bump; old snapshots silently exact; refresh
   query golden/skip/xfail; omit graph_baseline deltas; preassign version numbers.
F7 Claim 4f/4e closure before review; claim P215.4 parent closed; claim P215.5/
   P215.6 work done here.
F8 Add new closed unknown enum/kind without contract/registry/P215.5 decision;
   alter 4c/4d legacy flag semantics/reasons; delete 4c legacy guards.
```

### 3.6 Exact claim / verify rules

```text
Shared entry: validate_claim (unchanged closed types driver/path/connection/
bit, strict bools). All claim handlers resolve targets through existing
resolve_target/TargetOutcome; M3 predicate runs before membership/edge/
reachability and before contradicting.

Claim precondition order (deterministic; lowest-rank UNKNOWN wins by
merge_unknown):
  1. target/source resolution errors (not_found/ambiguous -> claim-only
     unresolved_endpoint without query_unknown; existing behavior).
  2. existing legacy snapshot guards (4c five flags + 4d exactness kind);
     old connection marker missing -> legacy_snapshot_exactness_layout for
     affected port/connection shapes.
  3. M3 connection provenance unknown for any deciding endpoint/path:
     any claim endpoint is an instance port/port-derived node/descendant
     whose connection record status is not exact/unconnected-as-allowed, OR
     any decisive CONNECTION edge/record on the claimed relation/path has
     unresolved bit_map_status/unsupported/unknown_direction/missing record
     -> UNKNOWN port_connection_unresolved (fresh) with query_unknown kind/
     reason/deps; never verified/contradicted.
  4. existing node layout/driver-contract/expression/member guards (4c/4d).
  5. exact membership/edge/reachability using exact graph facts:
     - driver claim: non-transitive checks direct exact data facts (DRIVER or
       exact connection fact) at depth1; transitive checks reachable exact
       graph facts/paths; cross-boundary transitive requires every traversed
       connection record exact; exact absence may contradict (proven negative).
     - bit claim: direct exact data edge/fact between exact bit endpoints;
       exact connection bit mapping required for cross-boundary bits; exact
       absence contradicted only when all deciding connections exact.
     - path claim: explicit nodes/endpoints all exact; each data edge on path
       exact; each connection edge on path has exact matching record; missing
       data edge contradicted only exact; unresolved any segment -> UNKNOWN.
     - connection claim (instance+port+internal): structural identity/
       internal_signal contract preserved (test_p215_3_3b
       test_connection_claim_is_not_width_gated; test_verify verified/
       contradicted controls); exact small provenance (direction/endpoints/
       schema) exposed in evidence when record exists; unresolved record on
       adjacent parent binding does not make structural internal identity
       claim unknown unless claim asks parent binding (parent-binding is
       covered by driver/bit/path claims via exact connection facts).
Evidence: existing evidence kinds retained; exact claims may include
connection record id/schema/direction/endpoints in evidence dict (additive
JSON fields; contract docs updated same batch, P215.5 sync). Unknown claims
emit machine.unknown_kind == query_unknown.kind in
NEW_QUERY_UNKNOWN_KINDS (existing closed 22-kind set; no new kind assumed);
reason exact from REASON_TEXT; dependencies sorted.
```

A02-specific predicate replacement (single M3 helper; remove duplicates):

```text
Fresh graph exact connection closure:
  claim u.y[3] <- u.a[3] in struct.sv: u.a has exact constant record
  (4'd0, port W=4) and u.y has explicit unconnected record; internal
  u.a[3]->u.y[3] typed DRIVER complete (4d M5); both endpoint connections
  exact -> claim verified; fanin/fanout/stats/profile/session exact with no
  query_unknown.
Fresh unresolved:
  missing record / unsupported expression / width mismatch / unknown
  direction / legacy snapshot -> claim unknown port_connection_unresolved
  (or legacy kind) before membership, regardless of internal DRIVER presence.
Top-level port boundary:
  top.ia / top.oy are not instance ports; no A02 connection record needed;
  existing exact empty/verified controls remain.
```

### 3.7 Stats semantics (port endpoint stats)

```text
One shared function: driver_stats_outcome(graph, target, outcome=None) (plus
driver_stats wrapper). Precedence:
1. target resolution/identity errors -> existing behavior (0/false/false none
   for not_found/ambiguous; unknown for unresolved targets).
2. M3 connection unknown for target (unresolved/missing/width-mismatch/
   unknown-direction/legacy) -> DriverStatsResult(0, false, false, unknown)
   with unknown kind port_connection_unresolved or legacy kind; exact lists
   in any projection empty; conflict status unknown/analysis query_unknown;
   count must not count internal DRIVER facts while claim is unknown.
3. exact node layout/connection:
   - non-port/non-connection targets: existing 4d M3 DRIVER target-fact
     semantics unchanged (count distinct target assignment facts; multi iff
     >=2 unconditional; conditional per existing grouping; conflict per M3).
   - port/port-derived targets: exact target facts include exact internal
     DRIVER facts and exact CONNECTION record facts whose direction/role
     enters the target as a data fact (input/inout/interface link/top output
     port incoming connection; output instance port internal drivers; inout
     per current graph edge direction), with whole+bit children of one
     connection record deduped to one connection fact. Connection facts are
     unconditional unless record says conditional (currently none).
     driver_count = distinct target facts; multi_driver iff >=2 unconditional
     distinct target facts; conditional_drivers any conditional exact fact;
     conflict possible iff exact target facts overlap without mutual exclusion.
   - exact unconnected port: no connection fact; stats reflect internal
     DRIVER facts only; exact empty for unconnected input; no unknown.
4. Unknown/stats parity: CLI fanin row count (exact outcome list length),
   driver_count/multi_driver/conditional_drivers/driver_conflict/
   driver_conflict_analysis, profile driver_count/load_count/precision/
   query_unknown, GraphSession count/precision/query_unknown, driver_stats
   API all derive from M3/M4; profile/compact/evidence/consistency never
   invent fields or omit query_unknown.
5. No conservative/unknown dependency ever enters exact counts; A02 guard and
   stats share M3; no stale count from raw DRIVER edges when connection
   unresolved.
```

### 3.8 Depth and neighbor parity

```text
D1 Unresolved connection target (fresh/legacy): fanin/fanout depth=1 and
   depth=None return identical target-level UNKNOWN, same query_unknown kind/
   reason/deps, exact nodes (), precision unknown, coarse_fallback false;
   no parent-bus substitution at default depth (fixes width-mismatch D).
D2 Exact connection: depth=1 returns immediate exact neighbor(s) from
   carrier/bit edges (input parent signal/bit or internal driver; output
   internal driver or parent load); depth=None expands exact graph facts
   further, always including the depth=1 neighbors; both report
   query_unknown=None (unless downstream exact expansion hits a separate
   existing UNKNOWN rule, which absorbs deterministically per 4c);
   precision/coarse_fallback computed from shared outcome_precision; no
   depth-dependent parent-bus fallback or placeholder.
D3 Parent-side dependency: query on a parent signal whose connection record
   is unresolved (e.g. expression `.a(p & q)` affecting p/q fanout/claims)
   returns UNKNOWN port_connection_unresolved with dependencies including
   the port id/parent ids; depth does not change this; unrelated signals
   remain exact.
D4 Claims: non-transitive direct claim vs transitive claim follow §3.6;
   unresolved connection on required endpoint/path -> UNKNOWN for both;
   exact connection can yield contradicted for proven negative edge absence
   (non-transitive) consistent with existing claim policy.
D5 Neighbor list parity across surfaces: CLI trace fanin/fanout rows,
   compact rows, GraphSession drivers/loads, profile driver_count/load_count,
   evidence, consistency reciprocity/connection, --bits/paths/dataflow/impact
   all consume shared outcome lists/unknown; exact list order canonical
   deterministic (sorted/existing stabilized order; pin in fixtures; no
   display-only order changes for untouched controls).
```

### 3.9 Projection contract (port/connection rows)

```text
| Surface | Fields / behavior for R5 |
|---|---|
| CLI trace fanin/fanout | resolution identity exact/relative for existing node (or missing/unresolved token); precision bit/bus/unknown; coarse_fallback; drivers/loads exact-only; count exact row count; driver_count/multi_driver/conditional_drivers/driver_conflict/analysis; conditional query_unknown; connection evidence/record detail additive if exposed. Unresolved connection -> precision unknown, query_unknown kind, drivers/loads [], stats zeros, conflict unknown, exit 0. |
| CLI compact | _COMPACT_ROW already includes query_unknown/precision/coarse_fallback/driver_*; preserve query_unknown on unknown rows; exact rows no query_unknown (golden marker rows no-delta). |
| GraphSession.drivers/loads | same resolution/precision/bit_fallback/coarse_fallback/query_unknown/count/rows; exact connection neighbors; unresolved -> empty rows + query_unknown parity; exact stats not exposed but counts parity. verify_claim/verify_consistency parity via M3. |
| trace profile | precision unknown + query_unknown + resolution + bit null for unresolved connection; driver_count/load_count exact outcome counts; known exact port counts agree with fanin; no invented bit metadata; role.direction/modport facts additive from M5 if exposed. |
| trace evidence | exact connection facts produce evidence; unresolved connection row success with empty evidence and explicit query_unknown/precision; no base fallback. |
| consistency / verify consistency | resolved signal uses M3 connection unknown (remove call-site port_typed check); connection check keeps internal_signal/port_node_missing structural checks + adds unresolved connection audit (additive result fields/unknown status per review decision; no pass when checked signal/connection unresolved); reciprocity treats UNKNOWN as excluded unknown_nodes as 4c; coverage_complete=false; no violation from UNKNOWN. |
| verify claim driver/bit/path/connection | §3.6; machine unknown_kind/query_unknown parity; connection claim structural controls preserved; evidence includes exact connection record details. |
| --bits / paths / dataflow / impact / covergroups | consume shared resolve_target/outcome/M3; port/connection target unknown emits existing structured unknown shapes (resolved null/precision unknown/query_unknown), no parent-bus path/search; exact connection bits resolved exact; covergroup sampling query_unknown parity. |
| JSON contract / registry / capabilities | additive connection query_unknown/record/evidence fields or consistency unknown fields registered in same batch; no renamed existing fields; P215.5 owns broader contract sync; existing closed enum 22 kinds retained unless review approves a new kind (recommended: reuse existing). |
| snapshot/load | old snapshot legacy guard -> projections above unknown for affected shapes; fresh snapshot exact; snapshot 1.0. |
```

### 3.10 Precedence tables (deterministic)

```text
Connection/layout unknown precedence (lowest REASON_RANK wins; 4c table):
  existing 4c legacy flags (port>element>expression>procedural>
  typed_applicability) > 4d/existing legacy_snapshot_exactness_layout >
  bit_node_missing/packed_element_missing/array_element_missing/
  unresolved_layout > unknown_layout > port_connection_unresolved >
  packed_member_unknown_mapping > legacy/unsupported_expression_mapping >
  missing_driver_contract ... (existing order unchanged).
  If node layout is explicit unknown (width None, placeholder, layout_source
  unknown) -> its layout kind remains authoritative; connection record may
  still be unresolved, merged by rank; never backfill/override layout.

Connection whole vs bit mapping:
  whole_status exact + bit_map_status exact -> exact whole/bit.
  whole_status exact + bit_map_status unknown_width_mismatch/unknown_range/
    unsupported/unknown_direction -> whole target may be exact coarse bus
    fact (fanin/fanout/stats whole), bit target explicit UNKNOWN; no bit
    parent-bus fallback; claims bit-level UNKNOWN; whole claims explicit per
    §3.6.
  whole_status unresolved/unsupported/missing -> whole and bit target
    UNKNOWN; no dropped edge; parent dependencies unknown.
  unconnected exact -> no parent endpoint; exact empty/absent; no unknown.

Legacy snapshot markers:
  fresh graph Set{port,element,expression,procedural,typed_applicability,
  concat,bridge,array,driver_contract,connection} all fresh -> exact.
  old 4d snapshot lacks connection marker -> legacy_connection_provenance
  true; affected port/connection shapes -> legacy_snapshot_exactness_layout
  (existing kind) unless legacy_port_layout/other 4c flag rank wins.
  old 4c/3.3d snapshot lacks port/4d markers -> existing legacy kinds/reasons
  precedence unchanged; connection missing does not override higher flags.
```

---

## 4. Residual-family inventory (R5 scope: files, gaps, targets)

### R5a/R5e — Connection record schema + producer (whole signal/direction/constants/port edges)

Files/lines:
- `src/sv_query/trace/core/connection_extractor.py:33–658`: `_collect_one_module:218–230`; `_extract_port:526–560`; `_build_port_node:501–524`; `_port_extra:439–453`; `_port_kind:431–436`; `_connect_input/_connect_output/_connect_inout:455–499`; `_symbol_port_direction:562–571`; `_instance_port_metadata:574–589`; `_extract_connections:615–644`; `extract:646–658`.
- `src/sv_query/trace/core/semantic/connections.py:71–256`: `_conn_expr_to_signal`; `get_instance_connection`; Conversion/Concatenation/empty handling.
- `src/sv_query/trace/core/semantic/ports_ifaces.py:152–182` `get_port_name_and_direction` default/ref handling.
- `src/sv_query/trace/core/semantic/layout_resolver.py:31–47` `PortLayout` (direction/array_count); `:103–131` declared_ports_state; `:206–238` port_layout; `:265–309` apply_port_layout.
- `src/sv_query/trace/core/graph/models.py:321–383` TraceNode/TraceEdge fields; `:560–650` add_trace_edge placeholder behavior; `:766–879` to_dict; `:884–1020` from_dict; `:29–68` marker families.
- `src/sv_query/trace/core/graph/endpoints.py` EdgeEnd types; `src/sv_query/trace/core/graph/bridge_endpoints.py` 4d schema (reuse, no change to bridge semantics).
- `src/sv_query/trace/core/builder/passes/endpoint_compiler.py` literal/repeat authority (reuse via M1).
- Tests: `test_connection_extractor.py` (11 pass), `test_p215_3_3d_port_layout.py` (28 pass), `test_p202_connection_scope.py` (2 base failures), `test_p194_5g_instance_ports.py`.

Current/proof gap: coarse edges have no endpoints/precision/record; constants/concat/expressions dropped; direction default/ref/interface wrong; missing/unknown fallback to PORT_IN; unconnected absent indistinguishable; top-level direction absent.

Target: M1 schema/records + single producer; M2 typed carrier/bit/range edges; M5 semantic direction; exact constants/concat via shared authorities; explicit unknown/whole+bit status split; no placeholder targets; no dropped port.

Controls: exact whole-signal/input/output/positional/generate/parameterized controls; unsupported literal/expression/mismatch unknown; unconnected exact distinct from missing; top-level port direction; no `(1,0)/(0,0)` placeholder; 3.3d port layout unchanged.

### R5b — Unified connection bit/range mapping + bridges

Files/lines:
- `src/sv_query/trace/core/builder/passes/bit_expansion.py:19–151` `expand_bus_conn_bit_bridges` (two branches, regex slice, raw `range(lo,hi+1)`, typed BridgeEndpointPair); `:358–516` `synthesize_missing_bit_bridges` (`ensure_bit` width(0,0), `add_edge` continuous/no endpoints, `_declared_array_indices:432–440`, `_is_bit_like:453–462`, array branch `:479–491`, mode one/full); `:154–357` `create_hierarchical_bit_nodes` (structural, keep).
- `src/sv_query/trace/core/builder/passes/interface.py:18–107` `_interface_instance_member_layout`, `bridge_interface_member_signals` (heuristic driven/read direction, coarse edges); `:109–214` `set_interface_modport_dirs` (module-definition only).
- `src/sv_query/trace/core/graph_builder.py:93–240` pipeline stages (`bus_bit_bridges` before `bit_bridge_synth`; `phenotype`); `:669–684` interface links/pass wiring.
- `src/sv_query/trace/core/graph/models.py:560–650` auto edge-placeholder.
- Tests: `test_p204_7_4_interface.py` (modport any node; idempotent), `test_p215_4d_phase0b.py` bridge endpoint schema, `test_p215_4d_phase3.py` array contract, `test_p215_3_2g_legacy_deletion.py` CONNECTION-only bridge controls, `test_bit_bridge_cache.py` if present.

Current/proof gap: two producers with different provenance; synth endpoint-less continuous edges; bracket heuristic skips array-of-instance; slice/part-select placeholder target; interface member heuristic; no record/precision.

Target: M2 single mapping pass consuming M1; typed edges consistent schema; semantic node materialization via shared writer; no placeholder; declared array/index mapping; interface records; CONNECTION-only invariant; delete/reduce old connection bridge branches.

Controls: no DRIVER edge from any bridge; pure-bus mode-one no fabricated nodes/unknown boundary preserved; 4d R2 bridge endpoints contract unchanged; local/outer bridge exact controls; array bridge/unpacked controls unchanged; no duplicate edges on rebuild/idempotence.

### R5c — A02 exact claim closure + shared predicate

Files/lines:
- `src/sv_query/trace/core/query/verification.py:291–352` applicability-only A02 helpers; `:365–392` `_claim_unknown_info`; `:472–533` `verify_driver`/`_claim_projection`; `:557–598` `_explicit_path`; `:612–693` path A02; `:696–716` `verify_connection`; `:719–777` bit/A02; `:781–788` verify_claim; `:790–820` connection_check.
- `src/sv_query/trace/core/query/session_ops.py:122–141` signal target/port_typed duplicate; `:143–171` verify_consistency; `:69–83` verify_claim/connection check.
- `src/sv_query/cli/core/semantic/verify.py:98–100` check connections; `:145–162` duplicate port typed unknown; `:164–196` consistency dispatch.
- `src/sv_query/trace/core/query/query_provenance.py:16–180` reason enum/rank/unknown/outcome; `:231–530` legacy predicates/evaluate; `:859–889` classify_node; `:1161–1230` resolve_target.
- `src/sv_query/trace/core/module_instance_graph.py:35–57` PortInfo/internal_signal; `:200–283` port metadata MIG (direction/width from pyslang).
- Tests: `test_p200_01_claim_authority.py:84–174`; `test_p215_4c_typed_first_query.py:690–705`; `sim/tests/cli/test_verify.py:80–90`; `test_p215_3_3b_explicit_unknown.py:454–474` connection claim structural; `test_p197_12_port_node_missing.py`.

Current/proof gap: A02 heuristic unknown vs exact projections; duplicates in CLI/session; bit/driver/path/connection inconsistencies across port forms; struct.sv claim unknown though exact typed internal edge; wrong boundary for unpacked/interface/array.

Target: M3 single predicate/outcome integration; delete A02 heuristic helpers/call-site duplicates; exact claims on exact records; UNKNOWN on unresolved/missing/legacy; connection claim structural contract preserved; consistency parity.

Controls: F-PORT-A02-EXACT supersedes current struct.sv unknown expectation with exact verification; F-PORT-A02-UNRESOLVED-NEG retains unknown; wrong claims contradicted only exact; top-level known port exact controls; session/CLI/GraphSession parity; existing connection claim tests unchanged.

### R5d — Port endpoint stats

Files/lines:
- `src/sv_query/cli/core/semantic/trace_common.py:344–413` `_stats_nodes`; `:478–512` `_driver_edge_state`/`_driver_sets`; `:550–678` bit/whole driver sets; `:698–751` `_exact_subset_stats`/`_stats_target_or_early`/`driver_stats_outcome`/`driver_stats`.
- `src/sv_query/cli/core/semantic/trace.py:481–620` `_trace_signal_facts`/`_success_row` (driver stats/conflict/query_unknown).
- `src/sv_query/cli/core/semantic/trace_profile.py:323–506` profile row driver_count/load_count/precision/query_unknown.
- `src/sv_query/graph_session.py:205–311` drivers/loads projection; `:362–386` verify.
- Tests: `test_p215_4d_phase1.py` stats/outcome; `test_p215_4c_typed_first_query.py` F-STATS-UNKNOWN/F-PACKED; `test_p215_3_2d_constant_repeat.py` stats controls; `test_p215_3_2f_cutover_deletion.py` stats controls; `test_p215_3_3d_port_layout.py` P-ENDPOINT-STATS control.

Current/proof gap: stats ignores connection edges, orphan input/top output count 0 while fanin non-empty; A02 port stats exact 1 while claim unknown; stats/traversal/claims disagree; unknown not propagated.

Target: M4 shared stats authority with M3; exact connection facts for port endpoints; unresolved target-level unknown; parity CLI/profile/session/claim; non-port controls unchanged.

Controls: F-PORT-STATS; exact input/output/top port counts; dedup whole+bit same connection; multi/conditional/conflict; unresolved stats zero + unknown; non-port stats controls unchanged; no conservative/unknown counted.

### R5f — Interface-modport / array-of-instance / unpacked-array ports

Files/lines:
- interface above; `semantic/connections.py` structured expression/interface link extraction; `graph_builder.py:660–684`; `semantic/layout_resolver.py:206–238` array_count/direction; `graph/models.py:321–343` modport_dir; `builder/passes/bit_expansion.py:432–491` array index/bracket path; `graph_builder.py:554–650` `_semantic_array_symbols/_mark_unpacked_arrays/_fix_array_element_widths` (P215.4d R9).
- Tests: `test_p215_3_3d_port_layout.py` interface/array rows (`:169–225`, `:568–588`), `test_p204_7_4_interface.py`, `test_p202_connection_scope.py` (2 failing), `test_p215_4d_phase3.py`, `test_p197_22_array_range.py`, `test_p197_24_array_precision.py`, `test_p215_3_3b_explicit_unknown.py:85` interface-port array unknown.

Current/proof gap: whole interface link absent/unsupported direction input default; instance modport_dir missing; array-of-instance reversed elaboration mapping to placeholders; bracket heuristic skips; unpacked element edges endpoint-less; interface-port array whole None boundary to preserve.

Target: M1/M2/M5 records for interface/member/array/unpacked; semantic modport direction; semantic array bounds/elaborated connections; no placeholder; explicit unknown for unsupported/missing.

Controls: interface whole-port unknown boundary; member exact/unknown; interface array no promotion; array-of-instance counts/drivers exact (fixes two p202 tests); same-name generate block; unpacked missing element/mismatch controls; 4d R9 array contract unchanged.

### R5h — Snapshot 1.0 marker / legacy guard / contracts

Files/lines: `graph/models.py:29–94` `_PROVENANCE_FAMILIES`/`apply_snapshot_provenance`; `snapshot_manager.py:31–40` version 1.0, `:161–208` save markers, `:240–320` load; `query_provenance.py:503–522` evaluate_legacy_unknown; `test_p158_9_2_snapshot_surface.py`; 4d phase0a snapshot tests; `tools/graph_fingerprint_baseline.json`; `sim/tests/golden/graph_baseline/*.json`.

Current/proof gap: no connection marker; old 4d/4c snapshot lacks connection provenance; coarse connection edges would become exact if query guard removed.

Target: M6 additive marker/fresh/legacy flag + existing legacy kind guard; old snapshot fixtures per shape; no v2/golden refresh; no new enum recommended.

Controls: fresh snapshot exact; old snapshot affected unknown; unrelated old exact; 4c/4d flag precedence; snapshot version 1.0.

---

## 5. Shared mechanism, deletions, phases and rollback (arch_update ADR execution)

### 5.1 Root-cause statement (input → error → common mechanism → consumers)

```text
Input: instance port connection (`.a(8'hA5)`, `.a(p&q)`, `.y(oy[15:8])`,
`.a()`, interface port, array-of-instance port, struct.sv port).
Wrong output today: dropped connection -> false exact empty; coarse edges with
no endpoints/record; edge-placeholder slice/bit targets unknown_layout;
direction mislabel/fallback; A02 claim unknown while fanin/profile/session/
stats report exact; port stats zero/mismatch; array drivers empty/false.
Common mechanism: there is no typed connection relation/record between parent
endpoint and instance port; each producer/consumer re-guesses from names,
coarse edges, applicability markers, or node ids.
Consumers sharing the wrong boundary: ConnectionExtractor/semantic connections,
bit_expansion bridge passes, interface pass, verification A02, CLI/session
guards, stats/profile/evidence/consistency/GraphSession, snapshot.
Why one call-site patch is insufficient: fixing only `verification.py` leaves
producer drops/placeholders and stats/profile/session exact mismatch; fixing
only `ConnectionExtractor` leaves two bridge producers and A02 heuristic; all
consumers must read one record/predicate.
```

### 5.2 Single authority / deletion list

```text
Create/own:
  graph/connection_record.py (or one module approved by review): frozen
    connection record schema + JSON-safe to/from dict + edge attachment helper;
    reuse graph/endpoints.py EdgeEnd types; no duplicate edge endpoint types.
  semantic/connection_provenance.py: single producer/resolver over semantic
    AST (structured `get_instance_port_connections` supported by
    semantic/connections.py extension; literal/concat/array authorities
    consumed, not copied); record builder; direction/modport/array facts.
  builder/passes/connection_mapping.py (or single pass in graph pipeline):
    M2 typed connection edge/node materialization; no DRIVER edges.
  query/connection_provenance.py: M3 shared query/claim predicate + M4 stats
    helper (or query_provenance extension imported once; one location only).
Delete/replace old behavior:
  ConnectionExtractor coarse edge/direction/width merge logic -> calls M1;
  delete `_port_extra` fallback-as-input semantic, `_symbol_port_direction`
    substring heuristic, `_instance_port_metadata` bitWidth width authority
    path (keep only if adapted to semantic direction; no second width map);
  semantic/connections.py duplicate `_conn_expr_to_signal` per-branch drops ->
    one structured extractor + compatibility wrapper;
  bit_expansion.expand_bus_conn_bit_bridges and synthesize_missing_bit_bridges
    connection mapping/bridge producers -> deleted/replaced by M2 pass;
    keep structural bit-select/bit node creation (no DRIVER producer);
  interface.py `bridge_interface_member_signals` heuristic -> record-driven
    M2/M1 interface mapping; `set_interface_modport_dirs` node-id split ->
    M5 semantic modport fact writer;
  verification A02 helpers (`_port_typed_fallback_unknown:335–345`,
    `_port_typed_bit_unknown:348–352`, `_port_typed_unknown_claim:612–616`,
    `_path_has_port_typed_fallback:619–622`, direct A02 checks in
    verify_path:688/verify_bit:770–773/_claim_unknown_info:377) replaced by M3;
  duplicate CLI/session checks (`cli/core/semantic/verify.py:157–161`,
    session_ops.py:137–139) replaced by M3 helper;
  no legacy producer re-enable; no snapshot v2.
```

### 5.3 Phases/gates (acyclic; no phase consumes later helper)

```text
Step 0 design gate: independent read-only design review of this card closes
  P0/P1 and accepts/records Q decisions in §11. No implementation before.

Phase 0 — shared schema/authority scaffolding (no graph payload change):
  add connection record schema/types/validators + literal/concat/array
  consumption helpers + M3/M4 function stubs/tables; unit roundtrip/invariant
  tests only; no consumer wiring/producer migration yet.
  Gate: schema/endpoint serialization unit tests; no graph shape change; static.

Phase 1 — connection producer core (graph payload change):
  M1 structured extraction + ConnectionExtractor direction/port records;
  whole-signal/constant/part-select/unconnected/positional/direct port-to-port/
  ref/inout; M2 unified connection mapping pass replaces connection bit
  bridges for these shapes (core); delete old bridge connection branches;
  M5 direction/record materialization; no interface/array-of-instance yet
  (their old behavior remains until Phase 2, marked NOT claimed).
  Gate: F-PORT-PASSTHROUGH/A02-EXACT/CONST/CONCAT/EXPR-NEG/PARTSELECT/
  WIDTH-MISMATCH/UNCONNECTED/INOUT-REF/DIRECTION-STATS/DEPTH; affected 3.3d/
  3.3b/4d controls; graph_baseline/fingerprint enumerated delta; cache+graph
  bump together + snapshot 1.0 marker fresh; no P215.5 golden refresh; static.

Phase 2 — interface-modport + array-of-instance/unpacked-array producer
  (graph payload change if separate freeze; same record schema/authority):
  structured interface link/member records + modport dirs; array-of-instance
  declared bounds/elaborated mapping; unpacked array element records;
  interface array boundary; fix remaining bridge/interface heuristic paths.
  Gate: F-IFACE-MODPORT/F-IFACE-ARRAY-NEG/F-INST-ARRAY/F-UNPACKED-ARRAY-PORT;
  p202 two failures closed; p204/iface/3.3d/4d R9 controls; graph_baseline/
  fingerprint delta + cache+graph bump if payload changed (record actual
  delta; no preassigned numbers); static.

Phase 3 — query/A02/claim/stats/projections + snapshot legacy guard
  (query-only; no graph payload change):
  M3 wiring into traversal/outcomes/verification/session/CLI/profile/evidence/
  consistency/--bits/paths/dataflow/impact; M4 port stats; delete A02
  duplicates; additive snapshot marker/loader legacy flag + old snapshot
  fixtures; adaptation of enumerated superseded tests. If marker serialization
  is payload-only metadata and does not change graph payload, graph_sha
  unchanged; query_sha baseline update allowed/enumerated; snapshot 1.0.
  Gate: full §6 matrix + affected controls + p202 + old/new snapshot fixtures
  + JSON contract/registry/capabilities if additive fields + static gates;
  no full canonical.

Final: freeze; independent WIP review; frozen-tree closure review; scheduler
bookkeeping only. Rollback per phase revertable to previous closed tree; old
connection branches not deleted until M2 replacement exists; no phase consumes
later helper.
```

Rollback/proof obligations:

```text
O1 Phase-local revert to previous closed tree; no phase depends on later
   helper; schema additive JSON-safe; snapshot 1.0 old snapshots legacy unknown.
O2 Freeze exact controls 4c/4d/3.3d/3.3b/3.2*/P197.12/P215.2.6/SPI; superseded
   rows only enumerated with before-fail proof; no skip/xfail/golden hiding.
O3 Every changed §6 row fails at 972f02d7 (non-vacuity) and has one
   deterministic expected value; controls pass before/after.
O4 Producer payload change: per-field graph delta before baseline recapture/
   bump; query-only phase leaves graph_sha unchanged and may update query_sha;
   snapshot SNAPSHOT_VERSION 1.0; old snapshot guard tests.
O5 Conservative/unknown deps never in exact drivers/loads/stats; A02 unknown
   first; port stats parity; no false verified/contradicted.
O6 New producer/target need outside 4e -> explicit residual/P215.4f/P215.5/
   P215.6, no call-site guess.
P1 inventory grep: one M1-M6 authority each; no duplicate A02 guard/connection
   extractor/bridge producer.
P2 every id in graph/canonical literal; no fabricated nodes; deps only
   query_unknown.dependencies.
P3 all §6 rows exact/unknown projections parity CLI/compact/GraphSession/
   profile/evidence/consistency/--bits/paths/dataflow/impact/claims.
P4 exact controls unchanged unless enumerated superseded; no false unknown/
   verified/contradicted.
P5 old snapshot 4e marker/guard; fresh exact; 4c/4d flags precedence.
P6 versions/baselines/snapshot as §9; marker-only golden rows byte-identical.
P7 targeted tests + static gates pass; no full canonical.
```

---

## 6. Variant matrix and executable fixtures (deterministic Before/After at `972f02d7`)

Every changed row has one exact expected outcome; no disjunction, no deferred expectation. Literal ids canonical decimal `W'dVALUE` whole / `1'b0`,`1'b1` bits. Fields where relevant: resolution/precision/coarse/drivers order/DC/MD/conditional/CF/query_unknown/claims/depth1/default/projection parity.

| ID | RTL / setup / query | Before at 972f02d7 | Expected after (deterministic) | Controls / assertions |
|---|---|---|---|---|
| F-PORT-PASSTHROUGH | `sub(input [7:0] a, output [7:0] y); assign y=a; endmodule top(input [7:0] ia, output [7:0] oy); sub u(.a(ia),.y(oy));` queries `u.a/u.y/u.a[3]/u.y[3]/oy[3]`, whole bit claims, path `ia->oy`, stats | coarse CONNECTION edges no endpoints/record; bit edges endpoint-less continuous; `u.a` stats `(0,false,false,None)` while fanin `[ia]`; `u.y` stats `(1,...)`; `u.y[3]<-u.a[3]` unknown port_connection_unresolved; bit `ia[3]->u.a[3]` verified; path `ia->oy` verified | records exact input/output; typed bit edges `src_end=BitRef(ia[i],i)`, `dst_end=BitRef(u.a[i],i)` etc precision BIT + record; `u.a` fanin1 `[top.ia]`/faninD `[top.ia]` stats `(1,false,false,None)` (connection fact); `u.y` fanin1 `[top.u.a]` faninD `[top.ia,top.u.a]` stats `(1,false,false,None)`; `u.a[3]` fanin1 `[top.ia[3]]` stats `(1,false,false,None)`; `u.y[3]` fanin1 `[top.u.a[3]]` stats `(1,false,false,None)`; `oy[3]` fanin1 `[top.u.y[3]]` stats `(1,false,false,None)`; no query_unknown anywhere; driver `u.y[3]<-u.a[3]` verified; whole `u.y<-u.a` verified; driver `u.y[3]<-ia[3]` non-transitive contradicted, transitive `u.y[3]<-ia[3]` verified; driver `oy[3]<-ia[3]` non-transitive contradicted, transitive verified; bit claim `ia[3]->u.a[3]` verified (direct exact edge); bit claim `ia[3]->oy[3]` contradicted (verify_bit is direct-edge; all deciding connections exact); path `ia->oy` verified; wrong driver/bit claims contradicted; CLI/compact/GraphSession/profile parity exact | negative non-port `assign y=a` driver/bit controls unchanged; wrong driver/bit contradicted; no placeholder/endpoints None; stats dedup whole+bit connection record |
| F-PORT-A02-EXACT | `sim/tests/fixtures/json_contract/struct.sv` (`child #(W=4) u(.a(4'd0),.y())`); claim driver `top.u.y[3]<-top.u.a[3]`; fanin/profile/session/stats; whole `u.y<-u.a`; constant tie query | no connection edges; claim unknown `port_connection_unresolved`; fanin/profile/session exact driver_count1 no query_unknown; stats `u.y[3]=(1,false,false,None)`, `u.a[3]=(0,...)` | exact records: `u.a` constant tie 4-bit literal `4'd0` (bits `1'b0`), `u.y` explicit unconnected exact; internal typed DRIVER complete; claim `u.y[3]<-u.a[3]` **verified** (no unknown/query_unknown); `u.y[3]` fanin1 `[u.a[3]]`, faninD includes constant bits exact; profile resolution exact precision bit driver_count1 no query_unknown; session drivers exact no query_unknown; stats `u.y[3]=(1,false,false,None)` (and whole u.y/drivers); `u.a` connection fact stats `(1,false,false,None)`; `u.y<-u.a` verified; `u.y[3]<-1'b0` transitive verified; wrong driver contradicted; CLI/session parity | supersedes F-PORT-A02-UNKNOWN/F-PORT-A02-UNKNOWN tests with before-fail proof; F-PORT-A02-UNRESOLVED-NEG retains unknown; no false verified on unresolved fixture |
| F-PORT-A02-UNRESOLVED-NEG | same instance with unsupported connection `.a(p & q)` (or width mismatch/unknown direction/missing record synthetic); claims driver/bit/path, fanin/fanout/profile/session/stats | A02 guard unknown on claim but dead projections may exact/empty; expression currently dropped false exact empty | fresh record unresolved -> claim `u.y[3]<-u.a[3]` unknown `port_connection_unresolved` (machine.unknown_kind == query_unknown.kind; deps include port/parent ids), never verified/contradicted; fanin/fanout `u.a/u.y` and bits unknown `port_connection_unresolved`, exact lists `[]`, precision unknown, no query_unknown drift; profile precision unknown + query_unknown, driver_count 0; session drivers empty + query_unknown; stats `(0,false,false,unknown=port_connection_unresolved)`; parent p/q fanout/claims unknown with deps; no internal exact count leak | negative equal-width exact F-PORT-PASSTHROUGH; no fabricated edge/node; no false contradicted; CLI/compact/GraphSession/profile parity |
| F-PORT-CONST | `sub(input [7:0] a, output [7:0] y); assign y=a; endmodule top(); sub u(.a(8'hA5),.y());` query whole/bit `u.a`, claims whole/bit; control direct literal `top` assign; negative x/z/unsized/real constant | adapter returns []; no edge into u.a; CLI fanin u.a count0 precision bus resolution exact query_unknown None driver_count0; no literal driver | exact record; canonical whole literal `8'd165` driver for `u.a` (and canonical literal nodes/bits via shared authority, no second parser); `u.a[0]=1'b1`, `u.a[1]=1'b0`, `u.a[2]=1'b1`, `u.a[3]=1'b0`, `u.a[4]=1'b0`, `u.a[5]=1'b1`, `u.a[6]=1'b0`, `u.a[7]=1'b1` exact bit precision; fanin/stats/claims exact (`u.a<-8'd165` verified, bit claims verified, wrong literal/bit contradicted); whole u.a stats connection fact count1; no dropped edge | F-PORT-CONST-NEG: `8'hxz`/`8'b1x`/unsized/real connection -> explicit UNKNOWN port_connection_unresolved, exact lists [], no fabricated literal; truly undriven control exact empty; unconnected control T6 |
| F-PORT-CONST-NEG | `.a(8'hxz)` / `.a(8'b1x0)` / `.a(1'bx)` / `.a(realvar)` (or unsupported literal) | dropped no edge false exact empty | record unresolved; port whole/bit query/claim/stats unknown `port_connection_unresolved`; parent dependencies if any unknown; no literal node fabricated; no false exact | positive supported literal control F-PORT-CONST; deterministic reason text unchanged |
| F-PORT-CONCAT | `sub(input [7:0] a, output [7:0] y); assign y=a; endmodule top(input [7:0] p,q, output [7:0] r); sub u(.a({p[3:0],q[3:0]}),.y(r));` queries whole/bit `u.a`, claims; literal subrange control `{p[3:0],4'hA}` | adapter drops concat (u1 conns only y); no edge into u.a; CLI fanin u.a count0 precision bus exact query_unknown None driver_count0 | exact concat mapping via shared concat/literal authority: bit `u.a[0]=q[0]`, `u.a[1]=q[1]`, `u.a[2]=q[2]`, `u.a[3]=q[3]`, `u.a[4]=p[0]`, `u.a[5]=p[1]`, `u.a[6]=p[2]`, `u.a[7]=p[3]` exact precision bit; whole u.a fanin target facts `[top.p, top.q]` (declared high-to-low segment order, exact no unknown); fanin/stats/claims exact verified, wrong bit contradicted; no bogus per-operand whole `u.a` edges | negative incomplete/unsupported subrange -> T5 unknown; direct signal control T1; no duplicate literal parser; literal subrange canonical `4'd10`/bits |
| F-PORT-EXPR-NEG | `top(input [7:0] a,b, output [7:0] y); sub u(.a(a & b),.y(y));` query `u.a/u.a[0]`, `fanout a/b`, claims | adapter drops; no edge into u.a; CLI fanin u.a count0 bus exact None; fanout a count0 exact None (false absence) | record unresolved unsupported expression with deps `(top.a, top.b, top.u.a)` deterministic sorted graph ids; `u.a`/`u.a[0]` fanin/fanout depth1/default UNKNOWN `port_connection_unresolved` exact lists [], precision unknown; `fanout top.a`/`top.b` UNKNOWN with deps including connection/port; claims on u.a/driver from a/b unknown; stats 0/false/false unknown; no fabricated expression node; no dropped edge | negative: direct connection `sub u(.a(a),...)` exact T1; unrelated signal `assign y=a` exact legacy expression controls unchanged; projection parity |
| F-PORT-PARTSELECT | `sub u(.a(ia),.y(oy[15:8]))` with `top output [15:0] oy`; queries `u.y`, `oy[15:8]`, `oy[8]`, fanin/fanout depth1/default, bit/driver claims; negative unknown/ascending mismatch | `top.oy[15:8]` placeholder width(15,8) unknown_layout; fanout u.y default includes unknown_layout; `oy[8]` fanin `[u.y[0]]`; driver `oy[8]<-u.y[0]` verified; bit `u.y[0]->oy[8]` unknown port_connection_unresolved | exact record mapping `u.y[k] -> oy[8+k]` with `RangeRef/BitRef` endpoints precision BIT; slice node `top.oy[15:8]` materialized by shared writer with `width=(15,8)`, `parent=top.oy`, `parent_bit_start=8`, `parent_bit_end=15`, `bit_range='[15:8]'`, no `placeholder` extra; `u.y` fanout1 `[top.oy[15:8]]`, fanoutD `[top.oy[15:8]]` exact no unknown; `oy[15:8]` fanin1 `[top.u.y]`, faninD exact `[top.ia, top.u.a, top.u.y]` (sorted outcome order) no unknown; `oy[8]` fanin1 `[top.u.y[0]]`, faninD exact `[top.ia[0], top.u.a[0], top.u.y[0]]`; whole stats: `top.oy[15:8]` connection fact `(1,false,false,None)`, `top.u.y` internal driver `(1,false,false,None)`; exact no query_unknown; driver `oy[8]<-u.y[0]` verified; bit `u.y[0]->oy[8]` verified/exact (record exact), wrong bit contradicted; depth1/default parity; no `unknown_layout`/`port_connection_unresolved` | negative unknown/mismatched slice range -> T5 unknown no fabricated node; local bridge/P215.4d R2 bridge controls unchanged; nonzero-LSB declared range okay; general ascending part-select baseline red remains P215.6; no BIT_SELECT pollution |
| F-PORT-WIDTH-MISMATCH | `sub(input [7:0] a, output [7:0] y); top(input [3:0] ia, output [7:0] oy); sub u(.a(ia),.y(oy));` queries `u.a`, `u.a[0]`, `u.a[4]`, claims; negative equal-width control | coarse edge only; `u.a[0]` fanin1 `[]` vs faninD `[top.ia]`; bit claim `ia[0]->u.a[0]` unknown bit_node_missing; `u.a` fanoutD `[oy,u.y]` | record `whole_status=exact` (coarse parent relation `top.ia` to 8-bit port whole bus), `bit_map_status=unknown_width_mismatch`; `u.a` fanin1 `[top.ia]`/faninD `[top.ia]` precision bus exact stats connection fact count1; `u.a[0]`/`u.a[4]` fanin1 & default both UNKNOWN `port_connection_unresolved`, drivers `[]`, precision unknown, stats `(0,false,false,unknown)`, bit claim unknown; no `bit_node_missing` mismatch taxonomy drift; whole driver claim `u.a<-top.ia` non-transitive verified as exact whole connection fact; wrong/bit claims on `u.a[k]` unknown `port_connection_unresolved` (bit mapping unresolved); no parent-bus leakage depth | equal-width F-PORT-PASSTHROUGH exact; no fabricated bit nodes/zero/sign extension; compile-time width mismatch legal boundary |
| F-PORT-UNCONNECTED | `sub(input [7:0] a, output [7:0] y); assign y=a; endmodule top(); sub u(.a(),.y());` queries `u.a/u.y/bits`, internal claim `u.y<-u.a`, synthetic missing record fixture | no connection edges; fanin/fanout exact empty no query_unknown; indistinguishable from dropped connection; synthetic graph missing record would also look empty | explicit exact_unconnected records both ports; fanin `u.a` exact empty, fanout `u.a` `[u.y]` internal exact; `u.y` fanin `[u.a]` exact, fanout exact empty; no query_unknown; stats internal drivers only; internal claim `u.y<-u.a` verified exact; port claim to nonexistent parent unresolved_endpoint not verified; synthetic missing-record graph (record absent with `legacy_connection_provenance` false / fresh marker mismatch) -> UNKNOWN port_connection_unresolved not exact empty | negative missing-record controls; truly undriven signal exact empty control; no fabricated edge/node |
| F-PORT-INOUT-REF | `sub(inout wire [7:0] io, ref logic [7:0] rr); assign io=rr; endmodule top(); wire [7:0] io; logic [7:0] rr; sub u(.io(io),.rr(rr)); assign rr=8'h0;` queries/claims | `u.io PORT_INOUT` extra direction inout, `u.rr PORT_IN` extra direction input (ref mislabel); edge `u.io->top.io` CONNECTION; `u.rr` connection input; claims `u.io<-u.rr` verified, `u.rr<-8'd0` contradicted (non-transitive), `u.io[0]<-u.rr[0]` unknown port_connection_unresolved | single semantic direction authority records `direction:"inout"` (bidirectional role) and `direction:"ref"` (not input); existing graph edge direction `u.io->top.io` preserved (no reverse fabricated edge); exact typed bit endpoints/mapping for io/rr; claims: driver `u.io<-u.rr` verified, `u.rr<-8'd0` non-transitive contradicted / transitive verified, `u.io[0]<-u.rr[0]` verified (direct exact internal DRIVER with both port records exact), wrong claims contradicted; stats parity; inout claim semantics explicit; port kind/extra direction agreement; no PORT_IN default for ref | missing direction synthetic -> T7 unknown port_connection_unresolved no PORT_IN semantic; existing inout golden test adapted to assert explicit record/direction rather than weak reverse assertion; wrong driver/bit contradicted exact |
| F-PORT-DIRECTION | top-level and instance ports `input/output/inout/ref/interface`; synthetic adapter port with unknown/missing direction; missing module definition | top-level ports extra `{}`; ref/interface mislabel input; missing/unknown extra `{"fallback":"PORT_IN"}` kind PORT_IN | top-level + instance port nodes have semantic direction fact (e.g. extra["direction"] or record) matching declaration; unknown/missing direction explicit unknown (record unresolved `port_connection_unresolved` + structured diagnostic), no default input/fallback semantic; `_symbol_port_direction` substring/`_port_extra` fallback removed; all known 3.3d port kinds/layout unchanged | positive input/output/inout/ref/interface direction controls; 3.3d P-SCALAR/P-INOUT/P-REF/P-IFACE-WHOLE/ARRAY layout unchanged; no name heuristic matches |
| F-IFACE-MODPORT | `iface.sv` + H2 writer/slave `bus_if bf()`; query member/whole port, claims, modport_dir, fanout/fanin; negative missing member/dir | whole-port CONNECTION absent, instance member modport_dir None, heuristic member coarse/endpoint-less edges; `top.u_prod.m` PORT_IN width None direction input; member claims some verified | interface link record (whole interface port explicit layout-unknown boundary preserved `width=None`, no promotion); member records typed with modport direction from semantic declaration (`modport_dir` materialized for module/instance/interface member nodes; e.g. `top.u_prod.m.data` output, `top.u_w.b.addr` input/output per modport); member CONNECTION edges typed endpoints/precision/exact; member driver/bit/path claims exact where record/layout exact; whole interface port queries/claims remain unknown_layout boundary; stats member parity; no heuristic "instance driven" direction | negative missing/unknown modport member/direction -> T5/T9 unknown port_connection_unresolved; whole-port claim never verified/no promotion; interface-port array F-IFACE-ARRAY-NEG; existing iface modport test `any node.modport_dir` still passes plus stronger instance assertions |
| F-IFACE-ARRAY-NEG | `my_if ifa[2]` whole interface-port array; member query; `sub u(.ifp(ifa))` | whole `top.ifa` port width None; members absent/None; no accidental rewrite | whole node stays `width=None`/port layout unsupported, no promotion; members only materialized when explicit `<port>.<member>` key resolves; unresolved member/connection -> explicit unknown port_connection_unresolved/unknown_layout by precedence; no fabricated members/edges; no whole-port verified | existing 3.3d P-IFACE-ARRAY control unchanged; keyed member control exact if supported |
| F-INST-ARRAY | `sub(input logic a, output logic y); assign y=a; endmodule top(input logic a, output logic [1:0] y); sub arr[2] (.a(a),.y(y));` and `sub G[2]` inside generate `G`; queries `drivers top.y`, `loads top.a --depth 1`, fanin/fanout/stats/claims; negative unknown bounds/mismatch | reversed edges `arr[0].y->y[1]`, `arr[1].y->y[0]`; `y[0]/y[1]` placeholder (0,0) unknown_layout; `drivers top.y count0 precision unknown resolution exact query_unknown unknown_layout`; base test_p202 2 failures | declared instance array bounds/elaborated portConnections recorded (pyslang mapping `arr[0].y->y[1]`, `arr[1].y->y[0]` pinned; generate `G.G[0].y/G.G[1].y` canonical paths); target `top.y[1]/top.y[0]` semantic bit nodes width(0,0) parent top.y pbs/pbe/br no placeholder; typed CONNECTION edges with BitRef endpoints/precision/record; `drivers top.y` count2 drivers sorted `[top.arr[0].y, top.arr[1].y]`; `loads top.a --depth 1` count2 sorted `[top.arr[0].a, top.arr[1].a]`; fanin/fanout/stats/claims exact no query_unknown; `top.y` whole bus precision bus/bit facts consistent; closes both p202 tests; no folded `G.G[0].G[0]` twins | negative same-name generate block/additional instance-array controls; unknown/mismatched array bounds explicit unknown no fabricated mapping; no `_is_bit_like` bracket skip; equal direct single-instance control |
| F-UNPACKED-ARRAY-PORT | `sub(input logic [7:0] a[0:3], output logic [7:0] y[0:3]); ...` top arrays; claims/fanin/fanout/stats; negative missing `mem[9]`/count mismatch | base arrays `(7,0)` extra array_count4 is_array array_bounds; element edges `CONNECTION continuous` endpoints None; claim `u.y[0]<-u.a[0]` verified by accident; no typed record | element connection records typed with declared element bounds/order; element CONNECTION edges typed endpoints/precision/record (no endpoint-less); element claims exact verified, wrong element contradicted; whole-array relation exact; missing element `array_element_missing`; count/bounds mismatch explicit unknown `port_connection_unresolved` no fabricated elements; fanin/fanout/stats parity | 4d R9 array connected/bounds/neg controls unchanged; scalar array control; P197.22/24 controls unchanged; no fabricated elements |
| F-PORT-STATS | port stats/conflict/profile/session/claim parity: simple, struct A02 exact/unresolved, const, part-select, unconnected, interface, array, top-level output; non-port stats controls | input/top output stats 0 while fanin non-empty; A02 claim unknown vs stats/profile/session exact count1; no query_unknown | exact port endpoints count exact connection facts + internal drivers with record dedup; `u.a` connection fact count1, `u.y` internal driver count1, `top.oy` connection fact count1, `top.ia` external boundary count0; multi_driver/conditional/conflict deterministic by exact facts; unresolved port stats `(0,false,false,unknown)` conflict unknown parity; profile/session/CLI/compact agree on counts/precision/query_unknown; non-port driver stats controls byte-identical | A02 unresolved negative stats; exact empty vs unknown distinct; no conservative deps; real conflict/single-assignment controls unchanged |
| F-PORT-DEPTH-PARITY | depth1 vs default for exact/unresolved port/neighbor targets; width mismatch D; part-select C; expression negative; all projections | D `u.a[0]` depth1 [] vs default [ia]; C `oy[15:8]` fanout default unknown_layout; profile/session/CLI mismatch on A02 | unresolved connection target: depth1/default same UNKNOWN/empty exact lists/precision unknown/query_unknown; exact connection: depth1 immediate neighbor exact, default exact expansion includes depth1 neighbors, same query_unknown/precision semantics; no depth-dependent parent-bus/placeholder; CLI/compact/GraphSession/profile/evidence/consistency/--bits/paths/dataflow/impact parity | exact passthrough depth controls; non-connection depth parity controls (4c F-DEPTH-PARITY) unchanged; no conservative deps in exact lists |
| F-PORT-CONSISTENCY | `verify consistency --checks reciprocity,connection,bit --signal <port>` on exact/unresolved/interface/array; `connection` claim structural; `--bits/paths/dataflow/impact` unknown shapes | A02 consistency unknown only via duplicated `_port_typed_bit_unknown`; connection check only internal_signal/port_node_missing; exact port connections not audited/provenance | consistency signal target uses M3 (no duplicate guard); connection check structural checks + connection provenance audit (unresolved connection yields unknown/non-pass with honest coverage; exact ports pass incl. struct.sv constant/unconnected exact); reciprocity unknown nodes excluded per 4c; `--bits` etc emit structured unknown for unresolved, exact bit mapping for exact; connection claim verified/contradicted unchanged with additive provenance evidence | existing test_consistency_clean_design on struct.sv passes after exact records; test_p197_12 port_node_missing preserved; test_p215_3_3b connection claim structural preserved; no false pass/verified |
| F-PORT-SNAPSHOT-LEGACY | old 1.0 snapshots (4c/4d payloads) lacking connection marker for simple/const/part-select/interface/array; fresh 4e snapshot controls; unrelated old target | no connection marker exists; old snapshots have coarse/absent edges; removing A02 guard without marker would make some old shapes exact/false absence | loader sets `legacy_connection_provenance=True` for marker missing/unknown/future; affected port/connection shapes: identity resolution preserved, precision unknown, query_unknown `legacy_snapshot_exactness_layout` (existing 4d kind; 4c higher-rank legacy flags e.g. legacy_port_layout retain `legacy_snapshot_port_layout`), drivers/loads [], stats 0/false/false/conflict unknown, claims unknown; fresh 4e snapshot with marker exact controls; unrelated old signals exact; snapshot 1.0; 4c/4d markers unchanged | per-shape old-snapshot fixtures; fresh marker exact; no snapshot v2/re-save/query golden refresh; no new enum unless review approves; ensure loader flag/guard test |
| F-PORT-NEG-CONTROLS | non-connection exact controls: top-level known ports, truly undriven signal, ordinary driver/bit/path controls, 4c F-TYPED-EXACT-CONTROLS/F-LEGACY-SNAPSHOT-UNKNOWN/F-STATS-UNKNOWN, 4d controls, 3.3d 28 tests, P215.2.6 parity, marker-only dynamic/function/runtime golden rows | all pinned controls currently pass (except known reds) | controls unchanged byte-for-byte/value-for-value; marker-only dynamic/function/runtime rows byte-identical; no new query_unknown on exact rows; superseded rows only enumerated §8; no skip/xfail | error if any exact control changes without enumeration; static inventory/grep; no golden hiding |

---

## 7. Consumer inventory (P215.4e scope)

```text
Producers/graph:
  semantic/connections.py (structured port connection extraction wrapper),
  semantic/ports_ifaces.py (semantic port direction helper; no default input),
  semantic/layout_resolver.py (read authority: PortLayout direction/array_count/
    layout/apply), semantic/scope_resolver.py (layout facts consumed),
  connection_extractor.py (port nodes/records/coarse carriers; direction),
  graph/connection_record.py (new schema/types), semantic/connection_provenance.py
    (new single producer/record/resolver), builder/passes/connection_mapping.py
    (new M2 unified mapping), builder/passes/bit_expansion.py (remove connection
    bridge producers; keep structural bit/BIT_SELECT), builder/passes/interface.py
    (record-driven interface mappings/modport materialization), graph_builder.py
    (pipeline stages order), graph/models.py (marker family/loader provenance/
    serialization placeholder boundary), snapshot_manager.py (marker save/load),
    graph/endpoints.py + graph/bridge_endpoints.py (reuse types; no change to
    4d bridge contract), builder/passes/endpoint_compiler.py (consume literal/
    repeat authority only; no DRIVER change), concat_layout.py/struct_layout.py/
    expression_ir.py (consume shared concat/layout metadata writer), graph/cache/
    ast_cache.py, cache/build_identity.py (version/baseline only when payload
    changes).
Query core:
  query/connection_provenance.py (new M3/M4 predicate/stats helper; or single
    extension of query_provenance), query/query_provenance.py (reason/rank/
    unknown/outcome/classify/legacy predicate integration), query/signal.py
    (outcome/trace parity), query/signal_traversal.py (neighbor/depth/unknown),
    query/whole_target.py, query/expr_bit_mapping.py, query/bit_drivers.py,
    query/verification.py (remove A02 heuristic; shared predicate; claim
    handlers/consistency), query/session_ops.py (remove duplicate guard;
    consistency/claim parity), query/consistency.py, query/load.py, query/
    covergroup.py, query/structural.py (reference/structural checks as needed),
    query/session_ops.py instances/scope port metadata if direction exposed.
CLI/projections:
  cli/core/semantic/trace.py, trace_common.py (stats/outcome/compact),
  trace_profile.py, trace_evidence.py, verify.py (remove duplicate guard),
  _bit_args.py, _bit_hints.py, paths.py, dataflow.py, constraints.py,
  covergroups.py, frontier.py, locate/graph.py, _registry.py (JSON contract/
  capabilities if additive fields), errors.py/messages if new validation.
Session/API:
  graph_session.py (drivers/loads/verify_claim/verify_consistency/dataflow/
    scope/instances parity), session.py, _session_ops.py, unified_tracer.py,
    SignalTracer.trace() parity.
  module_instance_graph.py (PortInfo/internal_signal/direction alignment/audit;
    keep MIG structural contract).
Contracts/docs (behavior changes only; design worker no PLAN/CURRENT_TODO/
  CLAIMS/INDEX edits):
  SEMANTIC_CONTRACTS, GRAPH_ENDPOINT_ARCHITECTURE, CACHE_CONTRACT,
  ENVELOPE_JSON_SCHEMA/SCHEMA/STATS_COMPLETENESS as needed, CAPABILITIES_
  GENERATED, SNAPSHOT_SURFACE, WIDTH_CONVENTION/CLI_SURFACE if touched,
  P215_4_QUERY_PROVENANCE, P215_4B_RESIDUALS, P215_4C_TYPED_FIRST_QUERY,
  P215_4D_TYPED_FIRST_QUERY_EXACTNESS, P215_3_2E/F/G, P215_3_3A–D linkage;
  P215.5 contract sync.
Tests/baselines:
  new sim/tests/unit/test_p215_4e_port_connection_provenance.py (+ phase files
  if useful); affected/adapted tests §8; graph_baseline JSON + test_graph_
  baseline.py; tools/graph_fingerprint_baseline.json only with enumerated
  graph_sha/query_sha; snapshot suite.
```

---

## 8. Test plan (required stage gate; full canonical deferred to P215.6)

### 8.1 New tests

`sim/tests/unit/test_p215_4e_port_connection_provenance.py` (or phase files) covering:
- all §6 rows F-PORT-* with positive/negative/complement/edge-kind controls;
- connection record schema roundtrip/JSON-safe/endpoint types; edge provenance
  invariants (no endpoint-less connection bit edges, no placeholder connection
  targets, no fabricated nodes, no duplicate edges on rebuild);
- M5 direction/modport/array facts; interface/shape negatives; array-of-
  instance mapping and p202 fixtures;
- M3 A02 claim matrix (driver/bit/path/connection; depth1/default; CLI/
  GraphSession/session/profile/evidence/consistency/--bits/paths/dataflow/
  impact parity);
- M4 stats table (whole/bit/element/unpacked/interface/inout/ref/unconnected/
  unresolved; dedup/multi/conditional/conflict; non-port controls);
- old/new snapshot fixtures per shape; loader flag/guard; 4c/4d precedence;
- projection parity and compact query_unknown preservation; negative controls
  missing unknown vs ordinary exact/unconnected/truly undriven.

### 8.2 Known-red / baseline inventory at `972f02d7` (verified/recorded)

```text
Baseline gate (P215.4d closure): required gate 378 passed / 1 deselected
(base-identical P215.6 ascending red) + static pass; full canonical deferred.

Known baseline reds verified in this design probe at 972f02d7:
  test_p202_connection_scope.py: 2 failed / 8 passed:
    - test_instance_array_instantiation_site_uses_parent_net
      (:168-182): drivers top.y count 0 != 2 (array-of-instance placeholder
      targets/reversed mapping) — R5 target F-INST-ARRAY.
    - test_instance_array_named_like_generate_block
      (:234-253): drivers top.y [] != ['top.G.G[0].y','top.G.G[1].y'] —
      R5 target F-INST-ARRAY.
  test_connection_extractor.py: 11 passed at base; note weak assertion
    ::test_tri_state_inout_no_connection (:239-255) only checks absence of
    reverse ('top.bidir','top.u_buf.bidir') while actual edge is
    top.u_buf.bidir -> top.bidir; adapt to explicit record/direction rather
    than treating it as proof of no inout connection.
  test_p215_3_3d_port_layout.py: 28 passed at base.
  p200_01/p197_12/p204_7_4/p194_5g combined: 24 passed + the 2 p202 failures.
Pre-existing baseline-identical reds from P215.4d/4c closure (do not hide):
  test_p198_4_concat_layout.py::test_ascending_part_select_bit_fanin_drops_duplicate_aggregate
    (deselected base-identical P215.6 ascending part-select red; not 4e scope)
  test_trace_lookup.py::test_exact_root_and_bit_parent (4c closure baseline)
  test_trace_manifest.py::test_manifest_bit_parent_and_missing (4c closure baseline)
  (p200_03 9 failures closed by 4d; p198_4 concat row superseded by 4d)
```

### 8.3 Affected / adapted tests (enumerate every changed expectation in implementation record; no skip/xfail)

```text
  sim/tests/unit/test_p200_01_claim_authority.py:
    test_a02_driver_bit_fallback_is_unknown (:84-93),
    test_a02_session_fallback_matches_cli (:108-116),
    test_a02_driver_fallback_unknown_and_strict_bool (:118-137),
    test_a02_session_consistency_bit_fallback_is_unknown (:140-148),
    test_a02_session_default_unresolved_signal_is_not_verified (:151-163),
    test_a02_cli_connection_only_bit_fallback_not_verified (:166-174):
    struct.sv now exact (constant/unconnected records); update exact closure
    expectations with before-fail proof; add F-PORT-A02-UNRESOLVED-NEG fixture
    for unknown parity and keep strict-bool/session parity controls.
  sim/tests/unit/test_p215_4c_typed_first_query.py:
    test_f_port_a02_unknown_cli_and_session (:690-705): superseded by A02
    exact closure; retain unknown coverage via unresolved fixture; update
    F-PORT-A02-UNKNOWN row to exact/negative split; keep F-4C-CONTROLS others
    unchanged; legacy snapshot/query_unknown tests unchanged.
  sim/tests/cli/test_verify.py:
    test_bit_claim_unknown_when_only_parent_bus (:80-90): struct.sv now exact;
    update/point unresolved fixture for unknown; keep test_connection_claim_
    verified_and_contradicted and consistency controls.
  sim/tests/unit/test_p202_connection_scope.py: two base failures expected to
    pass via F-INST-ARRAY; verify other 8 pass unchanged.
  sim/tests/unit/test_connection_extractor.py: named/output/positional/
    generate/parameterized/interface/missing-module controls should stay;
    adapt test_tri_state_inout_no_connection to explicit inout record/direction
    assertion; add connection record assertions where helpful.
  sim/tests/unit/test_p215_3_3d_port_layout.py: layout/P-ENDPOINT-STATS/
    snapshot/interface/array controls should stay; if any exact node extra
    equality changes due to direction fact, enumerate; P-IFACE-ARRAY/whole
    boundary stays; P2-2 legacy test stays.
  sim/tests/unit/test_p204_7_4_interface.py: bridge/modport idempotence/
    modport_dir test stays; add instance member modport_dir assertions; if
    edge counts/placeholder nodes change (record-driven M2), enumerate exact
    changes.
  sim/tests/unit/test_p215_4d_phase0a.py/phase0b.py/phase1.py/phase2.py/
    phase3.py: 4d marker/schema/bridge endpoint/array/query exactness controls
    must stay; bridge endpoint schema roundtrip unchanged (4e reuses schema);
    array connected/bounds controls unchanged (R9 consumed); adapt only if
    connection edge extra fields are asserted exactly.
  sim/tests/unit/test_p215_2_6_parity.py: DRIVER disposition census unchanged
    (CONNECTION edges ignored by _driver_edges; bound79/tags unchanged);
    add connection-edge provenance invariant test; verify no new DRIVER from
    bridge/connection paths.
  sim/tests/unit/test_p215_3_3b_explicit_unknown.py / test_p215_3_3c_call_assign
    _layout.py / test_p215_3_2e_*/test_p215_3_2f_cutover_deletion.py:
    port layout/unknown/connection claim structural controls unchanged; if
    version pins updated (see §9), update enumerated pins like 4d did.
  sim/tests/unit/test_p197_12_port_node_missing.py / test_p197_2_verify_parity.py
    / test_p194_2f_session_queries.py / test_p199_4_session_contract.py:
    connection check structural/parity controls preserved; additive provenance
    audit fields updated in contract tests if added.
  sim/tests/unit/test_p194_2a_build_identity.py and version pin tests:
    update only if actual cache/graph bump occurs (enumerated).
  sim/tests/unit/test_p158_data_edge_contract.py / test_p199_8_edge_policy.py
    / test_p194_5_13_module_output_evidence.py / test_p199_11_snapshot_alias.py:
    data-edge policy unchanged (CONNECTION still data edge); snapshot evidence
    connection fallback/assign_type changes for typed bit connection edges may
    need adaptation; enumerate.
  sim/tests/regression/test_graph_baseline.py + sim/tests/golden/
    graph_baseline/*.json (inst_demo, minimal_3module, minimal_arbiter,
    wrapper_chain, generate_forms, scheduler_minimal): producer phases recapture
    with enumerated node/edge/field delta.
  sim/tests/unit/test_p158_9_2_snapshot_surface.py + snapshot tests: add
    connection marker/old-new fixtures; SNAPSHOT_VERSION 1.0 stays; 4c/4d
    marker tests unchanged.
  tools/check_graph_fingerprint.py / tools/graph_fingerprint_baseline.json:
    query-only phase graph_sha unchanged/query_sha update allowed enumerated;
    producer phases update graph_sha+query_sha with delta; no P215.5 query
    golden refresh.
  test_json_contract.py/_registry/capabilities tests if additive connection
    evidence/consistency/JSON fields registered; test_trace_driver_stats.py/
    test_trace_precision_markers.py/test_trace_profile.py/test_signal_
    resolution.py/test_agent_reliability.py/test_bit_endpoint_args.py affected
    rows.
```

### 8.4 Static gates (required stage gate; no full canonical)

```text
Targeted pytest (new + affected + exact controls + p202 + graph_baseline
where changed + snapshot), tools/check_semantic_regex.py (no new unregistered
regex allowances; remove old string heuristics if safe and update scanner
baseline explicitly), check_docs --strict, ./svq-plan check, ./svq-ledger
check --base process-2026-12-15.3, mypy/ruff touched, graph fingerprint check,
CLI layers/command surface/test hygiene, schema/contract generator if JSON
changed, complexity/CRAP gate (no hidden over-threshold growth; explain any
touched-function CC delta), docs/INDEX registration (scheduler/closure).
Non-vacuity: each changed §6 row fails at 972f02d7 (record pre-fix failures);
controls pass before/after; unit tables map to T1-T16; negative-space controls
included.
```

---

## 9. Cache, snapshot, version and build-identity impact

Baseline at `972f02d7` / P215.4d closure: cache `5.26` / graph semantics `83` /
snapshot `1.0`; graph_sha `ff2e82f9b2fc…`; query_sha `7222f1f5…`; graph
baselines six JSON; `tools/graph_fingerprint_baseline.json` version 1.
**Do not preassign bump numbers.** Snapshot v2 / old re-save / one-time query
golden refresh / contract sync are P215.5, not 4e. No full canonical (P215.6).

| Phase | Payload / version impact |
|---|---|
| Phase 0 schema/authority scaffolding | New module/types/validators; no serialized graph payload change and no consumer wiring; no cache/graph bump; snapshot version 1.0 unchanged; graph_sha/query_sha unchanged. If any helper accidentally changes to_dict output, stop/fix (must be metadata-only). |
| Phase 1 connection producer core | New/changed port node direction facts, connection record edge extra/src_end/dst_end/precision, typed connection bit/range edges replacing endpoint-less/placeholder connection outputs → **actual serialized graph payload change** → bump `CACHE_VERSION` + `GRAPH_SEMANTICS_VERSION` **together** with enumerated per-file node/edge/field delta + recapture `sim/tests/golden/graph_baseline/*.json` + `tools/graph_fingerprint_baseline.json` graph_sha/query_sha + version pins; snapshot 1.0 + additive connection marker fresh; old snapshots guard; no P215.5 query-golden refresh; marker golden rows byte-identical. |
| Phase 2 interface-modport + array-of-instance/unpacked-array producer | If frozen as a separate commit/phase, its actual serialized graph additions (interface member records/edges/directions, array element/instance target nodes/edges, modport_dir) are another payload delta → bump cache+graph together again with enumerated delta and baseline recapture; if implemented before Phase 1 freeze as one producer freeze, one combined bump pair with full enumerated delta. Design does not preassign numbers. Snapshot 1.0 additive markers unchanged. |
| Phase 3 query/A02/claims/stats/projections + legacy guard | Query-only: no graph shape/metadata payload change; no CACHE/GRAPH_SEMANTICS bump; graph_sha unchanged; `query_sha` baseline update allowed/enumerated (as 4c/4d query-only phases); snapshot marker is additive snapshot/object metadata (like 3.3d P1-3, not a `to_dict` field) so graph baseline/fingerprint unaffected; snapshot 1.0; old snapshot guard tests; no P215.5 query-golden refresh; marker-only golden rows byte-identical. If marker/record schema forces a serialized graph field change, treat as producer payload change and bump cache+graph together with delta. |

Snapshot decision (proposed): additive 1.0 marker
`connection_provenance_authority = "p215.4e-connection-v1"` in
`models._PROVENANCE_FAMILIES` / snapshot payload, loader flag
`legacy_connection_provenance`; `SignalGraph.to_dict` schema unchanged for
marker; `SNAPSHOT_VERSION` stays 1.0; old 1.0 snapshots without marker get
`legacy_snapshot_exactness_layout` (reuse existing closed kind; no new enum)
unless a higher-rank existing 4c legacy flag applies; fresh marker exact;
4c 5 flags + 4d 4 markers precedence retained; P215.5 owns v2/re-save/query
golden/contract sync. If design review prefers no new marker/kind or a new
closed legacy kind, update §3.10/tests before implementation.

Build identity: no new env/runtime switch; `SVQ_BIT_BRIDGE` remains
CONNECTION-only (3.2g); only actual BuildIdentity inputs changed by payload get
normal version bump; record exact final cache/graph values and bump history in
implementation record; design does not preassign numbers.

---

## 10. Closure criteria (P215.4e scope only)

```text
C1 All §6 matrix rows (F-PORT-*) implemented/passing; each changed row fails
   at 972f02d7 or is documented control; no disjunctive expectations; no skip/
   xfail; before-fail evidence recorded.
C2 One shared authority per M1-M6 verified by inventory/grep: one connection
   schema/producer, one connection mapping/bit-edge producer, one query/claim
   predicate (no duplicate A02 guards in verification/CLI/session), one port
   endpoint stats path, one direction/modport/array authority, one snapshot
   marker/guard; no duplicate literal/concat/array/port-layout resolver; no
   call-site patch; no fabricated nodes/placeholders for connection targets.
C3 §6 negative controls and §3.5 invariants honored: missing/unsupported/
   width-mismatch/unknown-direction/missing-record -> explicit UNKNOWN; exact
   unconnected/truly undriven/top-level known/exact controls remain exact;
   no false verified/contradicted; real conflicts/controls preserved.
C4 Projections/claims/stats parity: CLI/compact/GraphSession/profile/
   evidence/consistency/--bits/paths/dataflow/impact/claims/driver_stats all
   consume M3/M4; depth1/default parity; exact lists exact-only; A02 exact
   closure F-PORT-A02-EXACT with unresolved negative; connection claim
   structural contract preserved.
C5 Interface-modport/array-of-instance/unpacked-array R5f targets closed or
   explicit owned boundary: interface whole-port unknown boundary, member
   records/modport direction, interface-port array no promotion, array-of-
   instance mapping fixes both p202 failures, unpacked element records,
   negative unknown bounds/mismatch; no bracket/name heuristics.
C6 Constants/port direction/connection edges: supported constants/concats
   exact via shared authorities; unsupported explicit unknown; semantic
   direction for top/instance/ref/inout/interface; no default input/PORT_IN.
C7 Snapshot 1.0: additive connection marker/fresh/loader legacy flag/old
   snapshot per-shape fixtures; old snapshot affected shapes explicit unknown
   (existing legacy kind; 4c/4d precedence); fresh snapshot exact; unrelated
   old exact; SNAPSHOT_VERSION 1.0; no v2/re-save/query-golden refresh.
C8 Versions/baselines: query-only phase no cache/graph bump, graph_sha
   unchanged, query_sha update allowed enumerated; producer phases bump
   cache+graph together with enumerated graph_baseline/fingerprint delta;
   marker rows byte-identical; no preassigned numbers; no P215.5 contract sync
   claimed done here.
C9 Required targeted tests + static gates pass; known-red inventory accurate
   (two p202 failures closed/accounted; two trace/p198_4 baseline reds
   documented/not hidden); graph_baseline where changed included; no full
   canonical (P215.6).
C10 Independent design review P0/P1=0 before code; independent WIP review
    P0/P1=0; frozen-tree closure review P0/P1=0; scheduler PLAN/CLAIMS/
    CURRENT_TODO/INDEX updates only at closure (design worker no edits).
C11 Scope integrity: P215.4f/P215.5/P215.6 unclaimed; P215.4 parent stays
    <进行中> until 4d+4e(+4f) close; no task-formal/snapshot-v2/full-gate
    claim; all non-goals untouched.
```

---

## 11. Dependencies, blockers, scope-split recommendation, design-review readiness

### 11.1 Dependencies (satisfied)

```text
P215.4d closed ec53331e (R5 handoff §0.2/§12; 4d P2 residuals owned C-254/
  P215.6); P215.4c closed 623320be (A02/unknown guards/tests); P215.3.3d
  closed (port layout authority/P-ENDPOINT-STATS residual); P215.3.3a/b/c
  closed; P215.3.2e/f/g closed (class-4 layout, producer deletion, CONNECTION-
  only bridges); P215.2.6 parity closed (driver-only disposition); P215.4a/b
  closed; P215.4 parent <进行中>; P215.4f sibling leaf (no 4f claim); P215.5
  after parent; P215.6 last.
```

### 11.2 Blockers / open decisions for independent design review

```text
B1 Independent read-only design review of this card must close P0/P1 before
   code; design-only status is not closed/verified.
B2 Decisions to accept/record (recommended values in this card):
  D1 Connection record schema/storage: record module + edge.extra JSON-safe
     record + existing src_end/dst_end/precision; reuse EdgeEnd/BridgeEndpointPair
     types; literal/concat/array authorities consumed (no duplicate parser).
  D2 A02 exact closure semantics: exact connection record(s) permit exact
     driver/bit/path claims (struct.sv `u.y[3]<-u.a[3]` becomes verified);
     unresolved/missing/legacy returns UNKNOWN port_connection_unresolved/
     legacy before membership; connection claim keeps structural identity
     contract; confirm superseded A02 test expectations.
  D3 Port endpoint stats: count exact CONNECTION record facts for port/port-
     derived endpoints in addition to internal DRIVER facts (changes input/
     top-output port driver_count 0→1 and resolves fanin/stats mismatch);
     unresolved -> 0/false/false+unknown. Alternative: keep stats DRIVER-only
     but unknown on unresolved (would leave count0 vs fanin count1); recommend
     counting exact connection facts for port endpoints.
  D4 Width-mismatch/unsupported expression policy: whole_status exact coarse
     fact where endpoints known + bit_map_status unknown -> bit/cross-boundary
     UNKNOWN; unsupported expression whole+bit UNKNOWN; no fabricated mapping.
  D5 Legacy marker: additive 1.0 `connection_provenance_authority` +
     `legacy_connection_provenance`; reuse existing legacy_snapshot_exactness_
     layout (no new closed enum/kind) unless review approves a new kind;
     P215.5 owns v2/re-save/contract sync.
  D6 Interface whole-port boundary precedence: keep layout unknown_layout for
     whole interface port (width None), member records exact/unknown; interface
     port array boundary; modport_dir additive fact exposure.
  D7 `get_instance_connection` compatibility wrapper over structured API; no
     duplicate parser; exact public API/JSON additive fields + contract tests.
  D8 Connection consistency extension (additive unresolved audit/status) and
     JSON contract/capabilities update in same batch; confirm no breaking
     existing connection_check fields.
B3 P215.4d P2 residuals (nearest-hop driver order contract, old-snapshot
   concat-struct/hier-interface E2E, CC growth) remain owned by C-254/P215.6;
   4e must not silently change/claim them closed; touched over-threshold
   functions need explained CC delta (no hidden ratchet bypass).
B4 P215.4f task-formal producer remains sibling; no 4e dependency/block.
B5 No full canonical; required targeted tests/static gate only; full gate
   P215.6.
```

### 11.3 Scope-split recommendation

Recommended: **keep one P215.4e PLAN leaf** with the internal revertable phases in §5.3. Reason: the R5 schema/producer (M1/M2), A02 predicate (M3), stats (M4), direction/modport/array (M5) and snapshot guard (M6) are one authority; splitting R5 across leaves risks duplicate schemas/resolvers or call-site A02 patches (rule 16).

If independent design review judges the review/implementation surface too large, the only recommended split is along the **producer boundary**, keeping the same schema/authority:
- optional `P215.4e-1` core connection schema/producer + direction/constants/part-select/unconnected/A02/claims/stats/projections (M1-M4 core; normal instances/unpacked arrays; no interface-modport or array-of-instance claim);
- optional `P215.4e-2` interface-modport + array-of-instance ports under the same M1-M5 schema (depends `P215.4e-1`; M5 interface/array/direction extensions; fixes p202 tests; no duplicate resolver; P215.4e-1 must explicitly not claim interface/array closure).
Do not split query/claim from producer (would leave false/partial provenance), and do not split P215.4e across P215.5/P215.6. Scheduler must update PLAN without design-worker edits if split accepted.

### 11.4 Design-review readiness

This card is ready for independent read-only pre-implementation **design review** (CODE_REVIEW_PROTOCOL §3.2 / REPAIR_PLAYBOOK §4.1). It states scope/inputs, grounds R5 boundary in P215.4d §0.2/§12, P215.4c A02/unknown guards/tests, P215.3.3d port layout/P-ENDPOINT-STATS, P215.2.6 parity, P215.3.2g/2e/3.3 evidence and 4d closure; provides concrete files/functions/line refs and read-only probe results at `972f02d7`; defines task card, ADR, Semantic Rule Card (state/unknown axes, T1-T16, invariants/negative/forbidden), exact claim/verify rules, stats semantics, depth/neighbor parity, CLI/session/profile/compact projections, single shared authority M1-M6, executable fixtures with Before/After and negative controls, consumer inventory, test/static gates, known-red/adaptation inventory, version/snapshot strategy without preassigned numbers, closure criteria, dependencies, blockers and optional split. Implementation remains blocked until independent design review closes P0/P1 and scheduler records Q/scope decisions. This design worker does not claim P215.4e closed.
