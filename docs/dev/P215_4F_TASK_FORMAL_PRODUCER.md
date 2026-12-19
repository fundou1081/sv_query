# P215.4f — task-formal/output formal-node producer ownership: typed function/task formal nodes

Status: **DESIGN ONLY — pre-implementation card.** Written on branch
`worker/p215-4f-design` at base `966bfd38` (clean worktree). No source, tests,
tools, `PLAN.md`, `CURRENT_TODO.md`, `CLAIMS.md`, `INDEX.md` or review artifact
is edited by this worker; no commit/push. This card makes task-formal/output
formal-node producer ownership concrete and executable; it does not claim
P215.4f closed and does not design P215.4e port/connection, P215.5 snapshot v2,
or P215.6 full canonical.

> Precondition satisfied: P215.4d closed (Q4 records P215.4f as owner of
> task-formal producer; Q6 version strategy; §12 residual ownership). P215.4e
> closed as the sibling R5 leaf. P215.4 parent remains `<进行中>` until
> 4d+4e(+4f) close. Current PLAN rev83 leaf is P215.4f.

## 0. Scope decisions and grounding

### 0.1 Ownership boundary (what P215.4f owns)

| Family | In P215.4f? | Decision / owner |
|---|---|---|
| Function formal arguments (input/output/inout/ref) as typed graph nodes | **YES** | Shared formal-frame producer; semantic `FormalArgument.declaredType` through the existing `type_layout` authority. |
| Task formal arguments and task output formals, including output→call-site destination provenance | **YES** | Same producer + shared call-site destination contract. This is the named task-formal/output ownership. |
| Subroutine-local variables for modeled function/task bodies | **YES (bounded)** | Subroutine-scoped local nodes from semantic local declarations; no module-scope leakage. |
| Suppression of accidentally fabricated bare formal/local nodes (`top.i`, `top.x`, `top.i[k]`) | **YES** | Ownership guard: structural/legacy passes must not synthesize formal/local parents; only the formal-frame producer owns them. |
| Exact call-site destination, unknown/absence behavior, claims/verify semantics | **YES** | Shared call-site destination contract; explicit unknown instead of false exact-empty. |
| `task_formal_unmodeled` reason token production/discipline | **YES** | Token becomes produced only for genuinely unmodeled task formal/output shapes; never a silent fallback. |
| Typed port/instance CONNECTION provenance / A02 / port endpoint stats | **NO** | P215.4e (closed) owns; this card does not re-open it. |
| Snapshot v2, old-snapshot re-save, one-time query-golden refresh, contract/docs sync | **NO** | P215.5. This card adds only 1.0 payload + additive metrics/guards as required by the payload change. |
| Full canonical / GPGPU / end-to-end acceptance | **NO** | P215.6. Required targeted tests + static gates are the stage gate (user incremental-series guidance). |
| Whole-target driver-list ordering and expression IR | **NO** | P215.4d M3/M5 own; reused, not re-owned. |
| always-extractor refactor | **NO** | Only the invocation boundary is touched; no always body rewrite. |

### 0.2 Accepted decisions D1–D9 (recorded)

| D | Decision | Consequence in this card |
|---|---|---|
| D1 | **Formal nodes are subroutine-scoped declarations, not module signals.** Identity is `<subroutine_hierarchicalPath>.<formal_name>` (e.g. `top.g.x`, `top.t.o`). | Bare `<module>.<formal>` (`top.x`, `top.i`, `top.o`) is forbidden as a formal owner identity. Removes the same-name collision and the accidental structural owner. |
| D2 | **The function return node keeps its existing identity** `<subroutine_hierarchicalPath>` (`top.f`, `top.g.f`). Formals are separate nodes under it; a return node is never the structural parent of a formal. | No change to return-node contract; formal frame hangs beside, not inside, the return value. |
| D3 | **Formal/local nodes carry ownership metadata, not structural parent aggregation**: `extra.formal_of=<sub path>`, `extra.scope_kind` ∈ {`formal_arg`,`local`}, `extra.direction` ∈ {`In`,`Out`,`InOut`,`Ref`,`unknown`}, `extra.is_automatic`. | A formal is never a BIT_SELECT child of a module bus or of the return node; no accidental `top.<formal>[k]` aggregation into module scope. |
| D4 | **Call-site destination remains the authoritative actual-signal fact.** Formal-internal edges are a separate subroutine-scope subgraph and are not counted as module-level drivers of the actual. | Actual-level fanin/fanout/stats/claims keep 4d exactness; formal frames answer formal queries only; no double counting. |
| D5 | **Exact or explicit unknown, never false exact-empty.** A task output shape that cannot be mapped (constant, local, module-global, ref/inout self, sliced/struct actual, unresolved callee) must resolve to an exact fact through the shared literal/dependency authority **or** an explicit `task_formal_unmodeled`/`unresolved_endpoint` unknown. | Closes the probe false-empty defects P2–P7 in §2; `task_formal_unmodeled` becomes produced. |
| D6 | **Structural/legacy suppression.** `iter_bit_selects`/bit-expansion and any legacy producer must skip formal/local symbols owned by a modeled subroutine, or emit them only under the authoritative subroutine-scoped frame. | Kills `top.i[k]`, `top.o[k]`, `top.x[0]` accidental fabrication (P8/P9) without deleting legitimate module bit selects. |
| D7 | **One call-site contract for functions and tasks.** Same completeness classes (complete binding / unsupported body / unresolved callee) map to the same contract and verification disposition; `function_summary` vs `function_call` divergence is not allowed for the same class. | Fixes claim parity P11 (task claim verified, function claim unknown) under one contract. |
| D8 | **Missing/unknown is explicit and non-fabricating.** Unresolved formal type → `width=None`, `is_signed=None`, `layout_source="unknown"`, never `(1,0)`/`(0,0)`. Unresolved callee → no formal frame; call-site destination explicit unknown. | No name/path guessing, no syntax fallback, no placeholder widths. |
| D9 | **Version discipline.** Any actual graph payload change (new node identities/edges/records) bumps `CACHE_VERSION` + `GRAPH_SEMANTICS_VERSION` together and recaptures graph baselines with an enumerated delta. `SNAPSHOT_VERSION` stays `1.0`; P215.5 owns v2/golden. | No preassigned bump numbers; numbers fixed at implementation freeze against the actual delta. |

### 0.3 Why the scope may need an internal split (evidence-based)

The probes in §2 show **two separable bodies of work**:

1. **Correctness/suppression + explicit unknown (small, high value, no new
   node family):** stop false exact-empty for task outputs; stop bare formal
   fabrication/collision; produce `task_formal_unmodeled`; unify claim
   disposition. This changes graph payload (removes fabricated nodes/edges,
   adds explicit unknowns/records) but does not add the full formal frame.
2. **Authoritative typed formal frame (larger payload):** create
   `<sub>.<formal>`/`<sub>.<local>` nodes with typed layout, direction,
   static/automatic metadata, and subroutine-scope internal edges.

Recommendation: keep P215.4f as one leaf but execute **Phase F1 (F1-a
suppression, F1-b call-site destination/unknown/claims)** then **Phase F2
(authoritative formal frame)**. If independent design review judges F2 too
large for the leaf budget, split into `P215.4f` (F1) + `P215.4g`
(authoritative frame) with P215.4f as the completion blocker of the task-formal
producer claim. Do not silently shrink the claim without a recorded split.

## 1. Task card

```text
id / profile:        P215.4f / arch_update
iteration:           design r1 (pre-implementation; scheduler-added leaf)
input / requirement: task-formal/output formal-node producer ownership —
                     typed function/task formal nodes; no fabricated formal
                     nodes; exact call-site destination; explicit unknown.
precondition:        P215.4d (closed); P215.4e (closed, sibling); P215.4 parent
                     open; P215.5/P215.6 not started.
in scope:            function/task formal input/output/inout/ref typed nodes;
                     subroutine locals (bounded); call-site destination
                     provenance; unknown/absence; claims/verify; token
                     discipline; suppression of fabricated formal nodes;
                     consumer parity; version/snapshot strategy (1.0 only).
out of scope:        P215.4e port/connection; P215.5 snapshot v2/golden;
                     P215.6 full canonical; always body refactor; whole-target
                     driver ordering; expression IR changes.
target:              (1) formal frames exist with deterministic scope-qualified
                     identity and semantic typed layout; (2) no bare
                     module-scoped formal/local nodes are fabricated by any
                     structural pass; (3) task output call-site destination is
                     exact or explicit unknown, never false exact-empty;
                     (4) claims/verify, fanin/fanout, stats/profile/evidence/
                     consistency and session/CLI/compact agree; (5)
                     task_formal_unmodeled is produced only for genuinely
                     unmodeled shapes.
negative controls:   no (1,0)/(1,0,0)/(0,0) formal defaults; no name/path
                     guess; no silent fallback/empty; no task_formal_unmodeled
                     on ordinary missing signals (not_found); ordinary
                     driver/bit/path/port controls byte-identical value-for-
                     value; snapshot 1.0 stays 1.0.
ordering:            F1-a suppression → F1-b call-site destination/unknown/
                     claims → F2 formal frame; each phase revertable.
closure deps:        independent design review before implementation; WIP and
                     frozen-tree closure review; scheduler PLAN/CLAIMS/
                     CURRENT_TODO/INDEX updates only at closure.
```

## 2. Observed baseline probes at `966bfd38` (read-only, Before)

All probes use the in-repo public API (`UnifiedTracer(...).build_graph(use_cache=False)`,
`SignalTracer`, `query_provenance.resolve_target`, `session_ops.verify_claim`)
with synthetic sources. No repository file was modified; probe scripts lived
under `/tmp/deveco`. Verify state: clean worktree, `git rev-parse HEAD` =
`966bfd38b3dc1c3c8fac3e8d6eff27df58c2f38a`.

Legend: DRV = DRIVER edge shape (`unsupported`, bound = `src_end`+`dst_end`
present), Q = `resolve_target` resolution / fanin nodes, CL = claim status.

| Probe | Fixture (condensed) | Before observation | Gap |
|---|---|---|---|
| P1 TASK-IO | `task automatic copy(input [7:0] i, output logic [7:0] o); o=i; endtask always_comb copy(a,y);` | nodes `{top.a,top.y}`; DRV `top.a→top.y` `unsupported=function_summary` bound=False; Q `top.y` exact `[top.a]`; `top.i/top.o/top.t` **not_found**; `top.y[0]` bit_unknown; CL y←a **verified**; CL o←a/i←a **unresolved_endpoint**. | No formal nodes; call edge unsupported/unbound; claim asymmetry. |
| P2 TASK-CONST | `task t(output logic [7:0] o); o=8'hAA; endtask always_comb t(y);` | no DRIVER edge; Q `top.y` **exact `[]`** (false known-empty); `top.y[0]/top.y[7]` bit_unknown. | **False exact-empty**: constant task output not modeled. |
| P3 TASK-LOCAL | body `logic [7:0] tmp; tmp=i; o=tmp;` | Q `top.y` **exact `[]`**; `top.tmp` not_found. | **False exact-empty** via local indirection. |
| P4 TASK-INOUT | `task automatic inc(inout logic [7:0] x); x=x+1; endtask always_comb inc(y);` | Q `top.y` **exact `[]`**; `top.x` not_found. | **False exact-empty** for inout self-update. |
| P5 TASK-REF | `task automatic t(ref logic [7:0] r); r=r+1; endtask` | Q `top.y` **exact `[]`**; `top.r` not_found. | **False exact-empty** for `ref`. |
| P6 TASK-GLOBAL | `task automatic t(output logic [7:0] o); o=g; endtask` with `logic [7:0] g;` | Q `top.y` **exact `[]`**; `top.g` exact `[]`. | Task write from a module signal is dropped. |
| P7 TASK-SLICE | `t(a[3:0], y[7:4]);` | nodes include `top.a[3:0]`, `top.y[7:4]`; no DRIVER edge; Q `top.y[7:4]` **exact `[]`**; `top.y[5]` bit_unknown. | **False exact-empty** for sliced actuals. |
| P8 FORMAL-COLLISION | `f(input [7:0] x)` + `g(input [3:0] x)` both called; conditional bodies | nodes contain a **single `top.x`** with width **(3,0)** (g's width wins), `top.x[0]` `(0,0)`; **no** `top.f.x`/`top.g.x`. | Shared bare formal identity; wrong width for `f`. |
| P9 FORMAL-CONTROL-DEPENDENT | `f(input [7:0] x)`; one version `f=x+1`, one `if(x[0]) f=x+1 else ...` | simple body → `top.x` **absent**; conditional body → `top.x` present `(7,0)` `procedural_layout=formal_arg`, `top.x[0]` `(0,0)`. | Formal-node existence depends on body control flow (structural pass side effect), not on declaration ownership. |
| P10 TASK-CHAIN | `begin f1(a,t1); f2(t1,t2); end` | DRV `top.a→top.t1`, `top.t1→top.t2`, both `function_summary` unbound; Q t2 exact `[top.t1, top.a]`. | Actual-level chain works only when RHS maps to a formal. |
| P11 CLAIM-PARITY | function `assign y=f(a)` vs task `always_comb t(a,y)` | function CL y←a **unknown `function_call`**; task CL y←a **verified** (`function_summary` ignored). | Same completeness class, different claim disposition. |
| P12 STRUCT-OUT | `task t(input pair_t i, output pair_t o); o=i;` | nodes `top.y, top.y.p, top.y.q`; DRIVER y←a `function_summary`; Q `top.y` exact `[top.a]`; `top.y.p` exact `[]`. | No typed formal; member fanin lost. |
| P13 GEN-FUNC | generate-local `g.f(input x)` conditional | return `top.g.f` exact; formal node is bare **`top.x`** (not `top.g.f.x`). | Formal not scope-qualified under the subroutine. |

Root-cause mechanisms observed:

- Task output binding lives in `function_extractor._create_invocation_edges`
  output loop and only maps RHS bases found in `param_map`; `analyze_task_internal_drivers`
  drops literal-only RHS (`_extract_assignment_drivers` requires non-empty RHS
  signals), so constants/locals/globals/ref-self produce no edge.
- `get_task_params` returns `{"name","direction","width":(0,0)}` (width TODO);
  function params return `(direction,name)` tuples. Direction strings differ
  (`Out`/`InOut`/`Ref` vs `out`/`inout`/`ref`), and `"out" in direction.lower()`
  treats `inout` as output but not `ref`.
- Accidentally fabricated bare formal nodes come from the structural
  bit-select pass (`builder/passes/bit_expansion.py`
  `create_hierarchical_bit_nodes` → `iter_bit_selects` over subroutine bodies),
  not from a formal producer. This pass synthesizes `top.i`/`top.i[0]`/`top.i[k]`
  with `width=None` and a `BIT_SELECT` edge, and can collide across subroutines.
- `semantic/layout_resolver.py::apply_subroutine_layouts` is function-only and
  looks up `base.<formal>` where `base` is the containing instance path, so it
  can only enrich whatever bare node the structural pass happened to create; it
  does not own formal identity.
- `query_provenance.task_formal_unmodeled` and `no_resolved_driver` are declared
  but unproduced; no test references `task_formal_unmodeled`.

## 3. Semantic Rule Card

### 3.1 Input facts (semantic authority only)

- Subroutine symbol: `SubroutineSymbol` with `subroutineKind` ∈ {Function, Task},
  canonical `hierarchicalPath` (module/generate/interface/class qualified).
- Formal argument: `FormalArgument` with `name`, `direction`, `declaredType`
  (through the shared `type_layout`), and (for the containing subroutine)
  `subroutineKind`.
- Local declaration inside the subroutine body: semantic `DataDeclaration`/
  `Variable` symbol with `declaredType`; only for subroutines whose body is
  modeled.
- Invocation: `CallExpression` with resolved callee symbol; positional/named
  actuals from the semantic AST (existing extraction path).
- No source-text name/path heuristics for formal direction/type/scope.

### 3.2 State axes

1. Symbol class: function formal | task formal | subroutine local.
2. Direction: `In` | `Out` | `InOut` | `Ref` | unresolved.
3. Type: known packed/scalar/struct/union/array | unresolved.
4. Timing: static | automatic | unresolved.
5. Body modelability: simple/controlled modelable | unsupported (dynamic,
   class-dispatch, recursion cycle, unresolved callee).
6. Call-site actual shape: whole net | packed slice/bit | struct member |
   constant/literal | local/global expression | missing.
7. Call context: continuous assign | always_comb/always_ff | initial | nested
   subroutine call.
8. Snapshot provenance: fresh typed payload | legacy/unknown fact family.

### 3.3 Shared authoritative mechanisms (one implementation each)

**M-FORMAL — formal-frame producer.**
One subroutine-scope walk over semantic subroutine declarations creates and
owns:
- Formal node id `<sub_hier>.<formal>`; `NodeKind.SIGNAL`; width/signed from
  `type_layout(declaredType)`; `layout_source` = `semantic` when known else
  `unknown`; `extra = {formal_of:<sub_hier>, scope_kind:"formal_arg",
  direction:<In|Out|InOut|Ref>, is_automatic:<bool>}`; `parent=None`.
- Local node id `<sub_hier>.<local>`; same typing rules; `extra.scope_kind="local"`,
  `local_of:<sub_hier>`; created only for modeled bodies.
- Subroutine-scope internal DRIVER edges from the existing invocation/internal
  analysis, rewritten so that formal/local endpoints use the authoritative ids.
This replaces/absorbs the function-only `apply_subroutine_layouts`; it is the
sole owner of formal/local identity. Function return stays `<sub_hier>`.

**M-CALLDEST — call-site destination contract.**
One resolver at the invocation boundary maps actual↔formal for all directions
and produces the actual-level fact:
- Input: edge actual→formal (call-site binding) in subroutine scope.
- Output: edge formal→actual (call-site write) in subroutine scope.
- InOut/Ref: explicit two-direction mapping (or explicit unknown), never a
  silent self-loop drop.
- Actual-level summary fact: when the mapped RHS is an actual input, keep the
  existing actual→actual summary edge for parity; otherwise route through the
  shared literal/dependency authority (4d M1/M5) to attach a real driver fact,
  or return explicit `task_formal_unmodeled`/`unresolved_endpoint`.
It also emits a call-site record (`call_site`, `callee`, `param_map`,
`completeness`) consumed by claims/stats/evidence. No per-call-kind
(`function_summary` vs `function_call`) divergence for the same completeness.

**M-SUPPRESS — ownership guard.**
`iter_bit_selects`/`create_hierarchical_bit_nodes` (and any legacy producer)
must not synthesize a parent/child whose base symbol is a formal/local of a
modeled subroutine. If a select occurs inside a subroutine body, it is resolved
under the authoritative `<sub>.<formal>` id. Bare `<module>.<formal>` must
never be created by a structural pass.

**M-UNKNOWN — explicit-unknown authority.**
Reuse the existing 22-kind `QueryUnknown` enum and `driver_contract_unknown`
ranking. Produce `task_formal_unmodeled` only for genuinely unmodeled
task/formal/output shapes. `no_resolved_driver` stays reserved/unproduced.
Ordinary missing user signals stay `not_found`, never `task_formal_unmodeled`.
A modeled-but-unbound edge is `missing_driver_contract`, not a fabricated exact.

### 3.4 Decision table (deterministic)

| # | State | Formal/local node(s) | Call-site fact | Query/claim disposition |
|---|---|---|---|---|
| T1 | task input+output copy, whole actuals | `top.t.i` (7,0,In), `top.t.o` (7,0,Out) | actual→formal and formal→actual + actual-level summary | formal queries exact; actual query exact; CL actual verified; no bare `top.i/o`. |
| T2 | task output constant | `top.t.o` typed | literal driver fact on formal/actual via M1 authority | exact literal (whole/bit) or explicit `task_formal_unmodeled`; never exact-empty. |
| T3 | task output from local | `top.t.tmp`, `top.t.o` typed | local chain inside subroutine; actual-level dependency via M-CALLDEST | exact through local or explicit unknown; never exact-empty. |
| T4 | task output from module global `g` | `top.t.o` typed | actual-level dependency on real `top.g` | exact `[top.g]` or explicit unknown; never exact-empty. |
| T5 | inout `x=x+1` | `top.t.x` typed InOut | explicit two-direction mapping | exact self/dependency fact or explicit unknown; never exact-empty. |
| T6 | ref `r=r+1` | `top.t.r` typed Ref | explicit two-direction mapping | same as T5; `ref` not silently ignored. |
| T7 | sliced actual `a[3:0]→y[7:4]` | formals typed | slice actual mapped to formal (slice-aware) | exact slice fact or explicit unknown; `y[7:4]` never false-empty. |
| T8 | struct formal/actual | formal typed + member projection | member-level mapping via existing projection | formal/member queries exact or explicit unknown; no member fabrication. |
| T9 | parameterized width `#(W)` | elaborated width (e.g. `(7,0)`) | unchanged | exact; no raw syntax width. |
| T10 | static task | typed formals, `is_automatic=false` | one storage per instance | exact; multi-call concurrency residual documented. |
| T11 | automatic task | typed formals, `is_automatic=true` | per-call storage not distinguished in static graph | exact for single/observable calls; concurrent-call ambiguity explicit residual (no fabricated per-call nodes). |
| T12 | two subroutines same formal name | `top.f.x` (7,0), `top.g.x` (3,0) | independent | no shared `top.x`; no wrong width. |
| T13 | generate-local function/task | `top.g.f.x`, `top.g.t.o` | canonical sub path | exact; no bare `top.x`. |
| T14 | unresolved formal type | node with `width=None`, `layout_source="unknown"` | explicit unknown | `unknown_layout`/`unresolved_layout`; no `(1,0)`/`(0,0)`. |
| T15 | unresolved callee / dynamic body | no formal frame | explicit unknown | `task_formal_unmodeled`/`function_call`; no fabricated nodes; no build-time false exact. |
| T16 | recursion cycle (automatic task) | no infinite expansion | guard on sub path set | explicit `task_formal_unmodeled` (or existing unresolved reason); deterministic, no hang. |
| T17 | call in assign vs always | same formal frame | same contract; assign_type/clock differ only | same exact/unknown classification (fixes P11). |
| T18 | ordinary module signal / port / 4d-4e control | untouched | untouched | byte-identical value-for-value controls. |

### 3.5 Invariants, negative controls, forbidden patterns

Invariants:
- I1 A formal/local node is created only from a semantic declaration of a
  modeled subroutine; never from a select, a call actual, or a name guess.
- I2 Formal/local identity is scope-qualified by the subroutine's canonical
  path; one subroutine → at most one node per formal/local name.
- I3 No formal/local node has a structural `parent` pointing at a module bus or
  the function return node.
- I4 `width=None` is the only unknown sentinel; `(0,0)` only when the semantic
  type is a scalar; never `(1,0)`/`(1,0,0)` placeholders for formals.
- I5 Actual-level fanin/stats/claims are computed from actual-signal facts;
  formal-internal edges never inflate actual driver counts.
- I6 Every task/output shape is either exact (real fact) or explicit unknown;
  exact-empty is reserved for genuinely undriven/no-driver-edge signals.
- I7 `task_formal_unmodeled` requires a task/formal/output shape that could not
  be modeled; it is never emitted for `not_found`, ordinary undriven signals,
  or unsupported expression/port reasons that already have a kind.
- I8 Claims: a known formal endpoint with a complete contract verifies; an
  absent formal endpoint is `unresolved_endpoint`/`not_found` and is never
  verified; an unmodeled task shape is explicit unknown, never verified.
- I9 Snapshot 1.0 remains 1.0; old snapshots without the formal fact family are
  explicit unknown for formal queries, never silently exact.
- I10 One shared producer per fact; no caller-specific prefix/suffix, no copied
  scope logic, no per-extractor formal mapping.

Negative controls:
- N1 `top.i`/`top.o`/`top.t`/`top.x` must not exist unless a user actually
  declared a module signal with that name; a bare formal owner is a failure.
- N2 Constant/local/global/ref/slice task outputs must not stay exact-empty.
- N3 Colliding same-name formals must not share a node or leak one width to the
  other.
- N4 Ordinary module bit selects, ports, 4d concat/member/whole-target, 4e A02
  controls remain unchanged.
- N5 No `function_call`/`task_formal_unmodeled` marker on a fully modeled
  exact call row.

Forbidden patterns:
- F1 Fabricate a formal/local node from a name, path, select, or call actual.
- F2 Use `(1,0)`/`(1,0,0)`/`(0,0)` as a formal default or "safe" width.
- F3 Keep/emit bare `<module>.<formal>` alongside `<sub>.<formal>`.
- F4 Silently drop an inout/ref self-loop or an unmapped output actual.
- F5 Emit `task_formal_unmodeled` as a generic catch-all for missing signals.
- F6 Re-open P215.4e port/connection, P215.5 snapshot v2, or P215.6 canonical.
- F7 Special-case a single call site/extractor instead of the shared mechanism.
- F8 Double-count formal-internal edges as module-level drivers.

### 3.6 Reason-token discipline (existing 22-kind enum, additive-free)

- `task_formal_unmodeled` (reserved since 4c/4d): now **produced** only at T2/T3/
  T4/T5/T6/T7/T15/T16 when the task formal/output shape is genuinely
  unmodeled. Reason text unchanged.
- `no_resolved_driver`: stays **reserved/unproduced**.
- `unknown_layout`/`unresolved_layout`: T14 unresolved formal type.
- `unresolved_endpoint`: absent formal/actual endpoint in claims.
- `function_call`: only if the callee's value/layout is genuinely unresolved
  (T15), not for a complete modeled call.
- No new enum kind is introduced by this card. If implementation needs one, it
  is an explicit design-review decision and must follow the 4d Q7 additive-kind
  process (contract/registry/JSON/capabilities/snapshot tests + P215.5 sync).

## 4. Formal node identity and ownership specification

### 4.1 Identity table

| Construct | Identity | Kind | Parent | Ownership metadata |
|---|---|---|---|---|
| Function return value | `<sub_hier>` (unchanged, e.g. `top.f`, `top.g.f`) | SIGNAL | none | existing `procedural_layout=function_return` |
| Function/task input formal | `<sub_hier>.<name>` (`top.f.x`, `top.t.i`) | SIGNAL | **none** | `formal_of`, `scope_kind=formal_arg`, `direction=In`, `is_automatic` |
| Function/task output formal | `<sub_hier>.<name>` (`top.t.o`) | SIGNAL | **none** | `direction=Out` |
| inout formal | `<sub_hier>.<name>` | SIGNAL | **none** | `direction=InOut` |
| ref formal | `<sub_hier>.<name>` | SIGNAL | **none** | `direction=Ref` |
| Subroutine local | `<sub_hier>.<name>` (`top.t.tmp`) | SIGNAL | **none** | `local_of`, `scope_kind=local` |
| Call-site actual | existing actual node id | unchanged | unchanged | existing |
| Call-site record | edge metadata / record (`call_site`, `callee`, `param_map`, `completeness`) | n/a | n/a | consumed by stats/claims/evidence |

Rationale: the subroutine's canonical `hierarchicalPath` already namespaces
generate/interface/class scopes (`top.g.f`), so `<sub>.<formal>` is collision
free, canonical, and matches the existing return-node convention. It requires
zero new naming scheme beyond the existing one.

### 4.2 Direction / layout / width / signedness

- Direction comes from the semantic `FormalArgument.direction`, normalized to
  `In|Out|InOut|Ref`; unknown direction → `unknown`, never defaulted to input.
- Width/signed from `type_layout(declaredType)` (the 3.2e authority). Scalar →
  `(0,0)` only when the semantic type is scalar; unresolved → `None`.
- Struct/union/array formals keep packed dims and participate in the existing
  member/array projection; no duplicate syntax width writer.
- Parameterized widths use the elaborated `declaredType`, not raw `#(W)` text.
- `ref` and `inout` are not collapsed into `output`; edit semantics are
  explicit (two-direction mapping) even though the static graph does not
  distinguish concurrent call instances.

### 4.3 Static vs automatic; nested/hierarchical scope

- `is_automatic` recorded on the node; static and automatic share the identity
  scheme. Concurrency (automatic multiple simultaneous calls) is an explicit
  documented residual, not modeled by fabricated per-call nodes.
- Nested/generate/interface/class subroutine paths are canonical; formals of a
  generate-local function are `top.g.f.x`, never `top.x`.
- A subroutine declared in a package/interface uses its canonical
  `hierarchicalPath`; if the containing instance path cannot be resolved, the
  formal frame is withheld and the call-site destination is explicit unknown
  (no bare fallback).

### 4.4 Missing / unknown / recursion

- Unresolved callee → no formal frame; call-site destination explicit unknown
  (`task_formal_unmodeled` or the existing unresolved reason for that class).
- Unresolved formal type → node with `width=None`; query/claims explicit.
- Recursion/cycle (automatic task) → detect by subroutine-path visit set; stop
  expansion deterministically and emit explicit `task_formal_unmodeled`; never
  loop or fabricate.
- Missing actual (e.g. optional/empty argument) → explicit unknown for that
  mapping; no placeholder node/edge.

## 5. Call-site destination provenance

- The actual signal node remains the queried object. M-CALLDEST guarantees:
  - complete mapping → exact actual-level fact (summary edge and/or shared
    literal/dependency fact), claims verify;
  - incomplete/unmodeled → explicit unknown (`task_formal_unmodeled`,
    `unresolved_endpoint`, `unknown_layout`), never false exact-empty;
  - absent actual → `not_found`/`unresolved_endpoint`, never verified.
- Uniform across `assign`, `always_comb`, `always_ff`, `initial`, nested calls:
  only `assign_type`/clock/condition differ.
- Input/output/inout/ref all flow through one map; the output loop's
  `"out" in direction.lower()` special-case is replaced by normalized direction
  handling (fixes `ref` being ignored and `inout` being treated as pure output).
- Actual-level fanin order and whole-target semantics are owned by 4d M3; this
  card does not re-order them.

## 6. Consumer inventory (P215.4f scope)

| Consumer | File / entry | Required behavior |
|---|---|---|
| Fanin/fanout | `query/signal_traversal.py`, `SignalTracer.trace_fanin_outcome/trace_fanout_outcome` | Formal nodes resolvable when queried; actual results correct (P2–P7 fixed); formal internal edges excluded from actual counts; `SignalTracer.trace()` parity. |
| Stats | `cli/core/semantic/trace_common.py::driver_stats_outcome` | Actual driver counts unchanged except corrected false-empty; no double count of formal edges. |
| Profile | `cli/core/semantic/trace_profile.py` | Reason token/unknown parity with fanin; no profile-only special case. |
| Evidence | trace evidence rows | Carry `task_formal_unmodeled`/`unknown_layout` and call-site provenance; no fabricated node rows. |
| Consistency | `query/consistency.py` via `session_ops.verify_consistency` | Reciprocity/bit-mapping over actual signals unchanged; formal subgraph excluded unless explicitly queried. |
| Claims/verify | `query/verification.py`, `session_ops.verify_claim`, `graph_session.verify_claim` | Formal endpoint exact/unknown; absent never verified; uniform function/task disposition (P11 fixed). |
| Session/CLI/compact | `graph_session.py`, CLI trace/compact | Same outcome objects; no CLI-only special case; JSON schema additive fields only if design-review approves. |
| Snapshot/legacy guard | `snapshot_manager.py`, loader guards, `query_provenance` legacy kinds | New payload round-trips at 1.0; old snapshot lacks formal fact family → explicit unknown for formal queries, never silent exact; marker added only if the payload needs it. |
| Scope contract / census | scope tests, `test_p215_2_6_parity.py`, `test_function_task_truth.py` | Subroutine-scope census for formal/local edges; bare formal/local nodes = 0; DRIVER census counts updated with enumerated delta (formal-internal edges classified, not hidden). |
| Graph baseline / fingerprint | `sim/tests/regression/test_graph_baseline.py`, `sim/tests/golden/graph_baseline/*` | Recapture with enumerated node/edge delta every payload phase; fingerprint delta recorded. |
| Capabilities/docs | `capabilities --json`, docs | No new command; docs/INDEX only at scheduler closure. |

## 7. Variant matrix (executable Before/After; deterministic)

Every row is a fixture that can be encoded in
`sim/tests/unit/test_p215_4f_task_formal_producer.py`. “Before” is grounded in
§2 at `966bfd38`; “After” is the required post-implementation value.

| ID | Fixture | Before (966bfd38) | After | Control |
|---|---|---|---|---|
| F-TASK-IO | P1 | `top.i/o/t` absent; y `[top.a]`; edge `function_summary` unbound; CL o←a unresolved | `top.t.i(7,0,In)`,`top.t.o(7,0,Out)` exact; y exact; CL y←a verified; no bare `top.i/o/t` | no formal fabrication leak |
| F-TASK-CONST | P2 | y **exact `[]`** | literal whole/bit driver exact via M1 (e.g. `8'd170`, bits `1'b0/1'b1`) **or** explicit `task_formal_unmodeled`; never exact-empty | undriven control stays exact-empty |
| F-TASK-LOCAL | P3 | y exact `[]`; `top.tmp` absent | `top.t.tmp` typed; y exact through local or explicit unknown | no false empty |
| F-TASK-GLOBAL | P6 | y exact `[]` | y exact `[top.g]` or explicit unknown | no false empty |
| F-TASK-INOUT | P4 | y exact `[]` | `top.t.x` InOut; explicit self/dependency fact or explicit unknown | self-loop not dropped |
| F-TASK-REF | P5 | y exact `[]` | `top.t.r` Ref; explicit fact/unknown | `ref` not silently input |
| F-TASK-SLICE | P7 | `y[7:4]` exact `[]` | exact slice fact or explicit unknown; `y[5]` bit semantics consistent | bit unknown control |
| F-FORMAL-COLLISION | P8 | single `top.x(3,0)` | `top.f.x(7,0)`, `top.g.x(3,0)`, no `top.x` | no width leak |
| F-FORMAL-CONTROL | P9 | formal node exists only when body has a select | formal node exists for every declared formal regardless of body | no control-flow-dependent ownership |
| F-FORMAL-GEN | P13 | bare `top.x` | `top.g.f.x` | canonical scope |
| F-FORMAL-STRUCT | P12 | no typed formal; `y.p` empty | typed formal + member projection exact/unknown | member control unchanged |
| F-FORMAL-STATIC/AUTO | static vs automatic tasks | no distinction | `is_automatic` metadata; identity stable | no per-call fabrication |
| F-FORMAL-PARAM | width `#(W)` | return width exact; formal absent | formal elaborated width exact | no raw syntax width |
| F-FORMAL-UNKNOWN-TYPE | unresolved type | absent | `width=None`,`layout_source=unknown`; explicit unknown | no `(1,0)`/`(0,0)` |
| F-FORMAL-RECURSE | automatic task self-call | unmodeled/hang risk | deterministic guard + `task_formal_unmodeled` | no hang |
| F-CALL-PARITY | P11 | function CL unknown, task CL verified | same disposition for same completeness | marker-only rows unchanged |
| F-CALL-ASSIGN/ALWAYS | same callee in assign vs always_comb/ff | assign bound, always unbound | same contract; only assign_type/clock differ | clock/reset controls unchanged |
| F-NEG-NO-BARE | grep/census across fixtures | bare `top.i/o/x` possible | zero bare formal/local nodes | census assertion |
| F-NEG-CONTROLS | ordinary drivers/ports/4d concat-member-whole/4e A02/3.3d 28 tests | pass | byte-identical value-for-value | no skip/xfail/golden hide |

Deterministic disposition rule for “exact vs unknown” in F-TASK-CONST/LOCAL/
GLOBAL/INOUT/REF/SLICE: implementation must pick **one** per fixture, recorded
at WIP freeze. The card's invariant is only “never false exact-empty”; the
prefix “exact via M1/M5 where the shape is supported, else explicit unknown” is
the deterministic policy. It must not flip per run or per consumer.

## 8. Test plan and required gates (stage gate; full canonical deferred P215.6)

New tests (`sim/tests/unit/test_p215_4f_task_formal_producer.py`):
- Formal identity: F-TASK-IO, F-FORMAL-COLLISION, F-FORMAL-GEN, F-FORMAL-CONTROL.
- Formal typing: parameterized, scalar `(0,0)`, unresolved `None`, signed,
  struct/array members.
- Direction: In/Out/InOut/Ref, including explicit two-direction mapping.
- Call-site destination: const/local/global/slice/inout/ref; exact or explicit
  unknown, never false empty.
- Claims/verify parity: function vs task same completeness; absent formal
  `unresolved_endpoint`/`not_found` never verified.
- Token discipline: `task_formal_unmodeled` produced only for unmodeled shapes;
  absent ordinary signal stays `not_found`; `no_resolved_driver` unproduced.
- Suppression/census: zero bare formal/local nodes across all fixtures.
- Recursion/static/automatic metadata.
- Snapshot 1.0 round-trip; old-snapshot/legacy formal query explicit unknown.

Adapted tests (enumerated):
- `sim/tests/unit/test_p215_3_2e_function_always_layout.py`:
  F-ARGS/F-GEN-FUNC formals `top.x` → `top.f.x`/`top.g.f.x`; F-TASK-OUT must
  assert authoritative `top.t.i`/`top.t.o` and zero bare formals instead of
  “not modeled”.
- `sim/tests/test_function_task_truth.py`: task_call node-set/edge expectations
  re-pinned (formal subgraph plus actual fact), no bare `top.i`.
- `sim/tests/unit/test_p215_2_6_parity.py`: hardcoded driver counts/census
  updated with enumerated formal-internal edge classification (not hidden).
- `sim/tests/unit/test_p215_3_2g_legacy_deletion.py`: F-G-NONAPP-TASKFORMAL
  re-pinned to authoritative frame or explicit unknown.
- `sim/tests/regression/test_graph_baseline.py` + `golden/graph_baseline/*`:
  recapture with enumerated node/edge delta per payload phase.
- Snapshot/legacy tests: add formal fact-family guard; no silent exact.

Required gate (this leaf, not full canonical):
```text
python3 -m pytest \
  sim/tests/unit/test_p215_4f_task_formal_producer.py \
  sim/tests/unit/test_p215_3_2e_function_always_layout.py \
  sim/tests/unit/test_p215_3_2e_element_select_layout.py \
  sim/tests/test_function_task_truth.py \
  sim/tests/unit/test_p215_2_6_parity.py \
  sim/tests/unit/test_p215_3_2g_legacy_deletion.py \
  sim/tests/regression/test_graph_baseline.py \
  -q -p no:randomly
```
plus static gates on the touched surface: scanner, CRAP, docs, plan,
fingerprint, and `mypy`/`ruff` per the touched Python modules. Baseline gate is
the P215.4d/4e closure tree; known baseline-identical reds (ascending
part-select) must not be hidden. Full canonical remains P215.6.

## 9. Cache, snapshot, version and build-identity impact

Baseline at `966bfd38`: `CACHE_VERSION=5.27`, `GRAPH_SEMANTICS_VERSION=84`,
`SNAPSHOT_VERSION=1.0` (`cache/ast_cache.py`, `cache/build_identity.py`,
`snapshot_manager.py`).

- Phase F1-a suppression (removes fabricated nodes/BIT_SELECT edges): graph
  payload change → bump cache+graph together; recapture graph baselines with an
  enumerated removal list; snapshot stays 1.0.
- Phase F1-b call-site destination/unknown/claims: if it adds only edge
  contracts/metadata and explicit unknowns without new node identities, it may
  be query-only or a graph bump depending on the actual delta; decide at freeze.
- Phase F2 authoritative formal frame (new nodes/edges/records): graph payload
  change → bump cache+graph together; recapture with enumerated additions;
  fingerprint delta recorded.
- No preassigned bump numbers. At implementation freeze, record the actual
  `CACHE_VERSION`/`GRAPH_SEMANTICS_VERSION`/`graph_sha`/`query_sha` and the
  enumerated node/edge/field delta.
- `SNAPSHOT_VERSION` stays `1.0`; P215.5 owns v2, old-snapshot re-save,
  one-time query-golden refresh and contract sync. Old 1.0 snapshots without
  the formal fact family must return explicit unknown for formal queries
  (reuse the existing legacy/unknown mechanism; do not add a new kind without
  the Q7 additive process).

## 10. Closure criteria (P215.4f scope only)

- C1 Formal frames exist with deterministic `<sub>.<formal>`/`<sub>.<local>`
  identity; no bare `<module>.<formal>` owner; collision fixture P8 fixed.
- C2 Typed layout/direction: packed/scalar/signed/struct/array/parameterized;
  unresolved → `None`, never placeholder widths.
- C3 No fabricated formal/local nodes from structural/legacy passes; census
  proves zero bare formals across fixtures.
- C4 Task output call-site destination is exact or explicit unknown for
  const/local/global/inout/ref/slice; false exact-empty eliminated (P2–P7).
- C5 `task_formal_unmodeled` produced only for genuinely unmodeled shapes;
  `no_resolved_driver` still reserved; ordinary missing stays `not_found`.
- C6 Claims/verify: formal endpoints exact/unknown; absent never verified;
  function/task parity for the same completeness class (P11 fixed).
- C7 Consumer parity: fanin/fanout, stats, profile, evidence, consistency,
  session/CLI/compact agree on the outcome (no per-consumer special case).
- C8 Census/parity tests updated with enumerated driver/edge delta; no hidden
  count changes.
- C9 Snapshot 1.0 round-trip; old-snapshot formal queries explicit unknown;
  no silent exact; P215.5 v2 not started.
- C10 Required targeted tests + static gates pass; full canonical deferred to
  P215.6 per user incremental-series guidance.
- C11 Independent design review before implementation, WIP review, and
  frozen-tree closure review all P0/P1=0; scheduler performs PLAN/CLAIMS/
  CURRENT_TODO/INDEX updates only at closure.
- C12 No claim of P215.4e/4f-adjacent port/connection, P215.5 snapshot v2, or
  P215.6 canonical; P215.4 parent stays `<进行中>` until all children close.

## 11. Dependencies, residual ownership, blockers

```text
P215.4f owns: function/task formal frame; subroutine locals (bounded);
  call-site destination exact/unknown; formal/local suppression; token
  discipline; consumer parity; formal fact-family 1.0 guard.
P215.5 owns: snapshot v2, old re-save, one-time query-golden refresh,
  contract/docs sync.
P215.6 owns: full canonical, GPGPU, end-to-end acceptance, ascending
  part-select baseline red if not separately fixed.
P215.4e owns (closed): port/instance CONNECTION, A02, port endpoint stats.
P215.4d owns (closed): typed-edge contracts, whole-target, member/concat,
  Q7 reason mapping; reused by this card.
Residuals:
  - automatic task concurrent-call storage is not distinguished in a static
    graph (explicit metadata + documented residual, no fabricated per-call
    nodes).
  - class virtual/dynamic dispatch callees remain unresolved → explicit
    unknown (existing `function_call`/`task_formal_unmodeled`), not expanded.
  - formal-internal driver ordering/whole-target interactions inherit 4d M3
    ordering; not re-owned here.
```

Blockers/open items for design review:
- B1 Independent read-only design review of this r1 card must close P0/P1
  before implementation; all D1–D9 and T1–T18 dispositions are reviewable.
- B2 Scope size: if review judges F2 too large, record the F1/F2 split
  (`P215.4f` + `P215.4g`) with the §0.3 evidence; do not shrink the claim
  silently.
- B3 Test adaptation inventory (§8) must be accepted before implementation;
  `test_p215_3_2e_function_always_layout.py` currently asserts the old
  “no task formal nodes” behavior and must be rewritten, not skipped.
- B4 Formal fact-family snapshot guard: choose existing legacy mechanism vs a
  narrowly scoped 1.0 marker at implementation; if a new query kind is needed,
  follow the 4d Q7 additive process (not assumed here).
- B5 Version/fingerprint numbers are fixed only at implementation freeze;
  this card intentionally preassigns none.
- B6 Function/task claim parity (D7) may expose marker-only golden rows; the
  disposition must preserve 4c/4d marker-only rows (dynamic/function/runtime)
  unless explicitly enumerated.

## 12. Design-review readiness

This r1 card is ready for independent read-only **pre-implementation** design
review. It:

- grounds every Before claim in read-only probes at `966bfd38` (§2), including
  the previously undocumented false exact-empty task-output shapes (P2–P7),
  the bare-formal collision/wrong-width (P8), control-flow-dependent formal
  existence (P9), and function/task claim parity split (P11);
- defines exact formal/local identities, scope, parent ownership and metadata
  (D1–D3, §4), with a single shared formal-frame producer (M-FORMAL) and a
  single call-site destination contract (M-CALLDEST);
- defines suppression (M-SUPPRESS) so no structural/legacy pass may fabricate
  bare formal/local nodes, and explicit-unknown discipline (M-UNKNOWN, §3.6);
- provides a deterministic state-axis decision table (T1–T18), invariants,
  negative controls and forbidden patterns (§3.4–§3.5);
- inventories every consumer (fanin/fanout, stats, profile, evidence,
  consistency, claims, session/CLI/compact, snapshot/legacy, census, baseline)
  and the exact adaptations (§6, §8);
- states the version/snapshot strategy (D9, §9): payload-phase cache+graph bump,
  snapshot 1.0, P215.5 owns v2, no preassigned numbers, no full canonical;
- states closure criteria, residuals and the evidence-based optional F1/F2
  split (§0.3, §10–§11).

It does **not** claim P215.4f closed, does not design P215.4e/P215.5/P215.6,
and makes no port/connection, snapshot-v2, or canonical claim. Implementation
remains blocked until independent design review closes P0/P1 and the scheduler
records the decisions. No source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX/
review artifact is edited by this design worker; no commit/push.
