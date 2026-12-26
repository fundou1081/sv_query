# P215.4f — task-formal/output formal-node producer ownership: typed function/task formal nodes

Status: **CLOSED as a PLAN item at 41ea472c** (implementation 8fda2699→87ff560c→d13d340c→a8ea185c→19983d06→41ea472c). See §13 for closure evidence; design review history remains in §11–§12.

> Preconditions satisfied: P215.4d/e and all sibling leaves closed; P215.4 parent and P215.4f closed at 41ea472c. PLAN current is P215.5.

## 0. Scope decisions and grounding

### 0.1 Ownership boundary (what P215.4f owns)

| Family | In P215.4f? | Decision / owner |
|---|---|---|
| Function formal arguments (input/output/inout/ref) as typed graph nodes | **YES** | Shared formal-frame producer; **`symbol_layout(formal)`** (preferred) or **`type_layout(formal.type)`** — never `type_layout(formal.declaredType)` (a `DeclaredType` wrapper yields `(None,None)`; r2 P1-1). |
| Task formal arguments and task output formals, including output→call-site destination provenance | **YES** | Same producer + shared call-site destination contract. This is the named task-formal/output ownership. |
| Subroutine-local variables for modeled function/task bodies | **YES (bounded)** | Subroutine-scoped local nodes; **adopt** existing scope-correct structural ids (`top.f.tmp`, r2 P1-2/P2-5), never duplicate. |
| Suppression of accidentally fabricated bare formal/local nodes (`top.i`, `top.x`, `top.i[k]`) | **YES (F2 only)** | Symbol-scope ownership guard; no text-prefix suppression. Structural pass must know the base symbol's canonical subroutine scope (r2 P1-2). |
| Exact call-site destination, unknown/absence behavior, claims/verify semantics | **YES** | Shared call-site destination contract + **`CallCompleteness` authority** (D7, r2 P1-3); explicit unknown instead of false exact-empty. |
| `task_formal_unmodeled` reason token production/discipline | **YES** | Produced **only** on the M1/M5-unsupported branch of a task formal/output shape; never alongside an exact fact, never a silent fallback. |
| Typed port/instance CONNECTION provenance / A02 / port endpoint stats | **NO** | P215.4e (closed) owns; this card does not re-open it. |
| Snapshot v2, old-snapshot re-save, one-time query-golden refresh, contract/docs sync | **NO** | P215.5. This card adds only 1.0 payload + an additive family-level provenance flag/guard. |
| Full canonical / GPGPU / end-to-end acceptance | **NO** | P215.6. Required targeted tests + static gates are the stage gate (user incremental-series guidance). |
| Whole-target driver-list ordering and expression IR | **NO** | P215.4d M3/M5 own; reused, not re-owned. |
| always-extractor refactor | **NO** | Only the invocation boundary is touched; no always body rewrite. |

### 0.2 Accepted decisions D1–D12 (recorded)

| D | Decision | Consequence in this card |
|---|---|---|
| D1 | **Formal nodes are subroutine-scoped declarations, not module signals.** Identity is `<subroutine_hierarchicalPath>.<formal_name>` (e.g. `top.g.x`, `top.t.o`). | Bare `<module>.<formal>` (`top.x`, `top.i`, `top.o`) is forbidden as a formal owner identity. Removes same-name collision and the accidental structural owner. |
| D2 | **The function return node keeps its existing identity** `<subroutine_hierarchicalPath>` (`top.f`, `top.g.f`). Formals are separate nodes beside it; a return node is never the structural parent of a formal. | No change to return-node contract. |
| D3 | **Formal/local nodes carry ownership metadata, not structural parent aggregation**: `extra.formal_of=<sub path>`, `extra.scope_kind` ∈ {`formal_arg`,`local`}, `extra.direction` ∈ {`In`,`Out`,`InOut`,`Ref`,`unknown`}, `extra.is_automatic`. | A formal is never a BIT_SELECT child of a module bus or of the return node. |
| D4 | **Call-site destination remains the authoritative actual-signal fact.** Formal-internal edges are a separate subroutine-scope subgraph and are not counted as module-level drivers of the actual. | Actual-level fanin/fanout/stats/claims keep 4d exactness; no double counting. |
| D5 | **Exact or explicit unknown, never false exact-empty.** An unmapped task output shape resolves to an exact fact through the shared literal/dependency authority (4d M1/M5) **or** an explicit `task_formal_unmodeled`/`unresolved_endpoint`/`unknown_layout`. | Closes probe false-empty defects P2–P7; token produced only on the unsupported branch. |
| D6 | **Symbol-scope suppression, not text-prefix suppression.** `BitSelectHit` carries the canonical base symbol scope/kind; the structural pass hands formal/local-base selects to M-FORMAL or resolves them under `<sub>.<formal>`; it never blanks a formal to a bare module name. | Closes r2 P1-2: a real module signal and a same-name formal never merge; no legitimate module select is suppressed by a text rule. |
| D7 | **One `CallCompleteness` authority decides function/task call disposition** (COMPLETE / PARTIAL / UNRESOLVED_CALLEE / NO_BINDING). `function_call` is emitted only for genuinely unresolved/partial calls, never blanket-marked. | Closes r2 P1-3; makes parity deterministic without false-verified. |
| D8 | **Missing/unknown is explicit and non-fabricating.** Unresolved formal type → `width=None`, `is_signed=None`, `layout_source="unknown"`, never `(1,0)`/`(0,0)`. Unresolved callee → no formal frame; call-site destination explicit unknown. | No name/path guessing, no syntax fallback, no placeholder widths. |
| D9 | **Version discipline.** Any actual graph payload change bumps `CACHE_VERSION` + `GRAPH_SEMANTICS_VERSION` together and recaptures graph baselines with an enumerated delta. `SNAPSHOT_VERSION` stays `1.0`; P215.5 owns v2/golden. | No preassigned bump numbers; numbers fixed at implementation freeze. |
| D10 | **Formal layout authority is `symbol_layout(formal)`** (or `type_layout(formal.type)`), returning `(width, signed, is_array, packed_dims)` from the unwrapped semantic type. `type_layout(formal.declaredType)` is forbidden. | Closes r2 P1-1: every formal gets real typed layout, not universal `None`. |
| D11 | **`is_automatic` comes from the semantic lifetime**: `symbol.defaultLifetime == VariableLifetime.Automatic`; plain `task` is Static. `isAutomatic` is not a reliable source. | Closes r2 P2-4 with tested static/automatic fixtures. |
| D12 | **Old-snapshot formal absence is a family-level unknown, not `not_found`.** Add an additive 1.0 graph provenance flag; loader sets a legacy-formal-family flag when absent; consumers map known-subroutine targets explicitly. No new enum kind. | Closes r2 P2-3; distinguishes "old snapshot lacks formal family" from "no such signal". |

### 0.3 Internal phase order (scheduler-accepted split)

The scheduler accepts the reviewer's split **as internal phases of the single
PLAN leaf P215.4f**; keep one leaf unless implementation evidence requires a
recorded split.

- **F1 — correctness / contract only (no structural formal-node removal):**
  false-exact-empty fix (T2–T7 via M1/M5), call-site destination contract +
  explicit unknown, token discipline, and D7 `CallCompleteness` parity.
  Suppression is **not** in F1.
- **F2 — authoritative typed frame + suppression:** M-FORMAL + M-SUPPRESS
  **with** the D6 symbol-scope resolver, module-signal collision variant, and
  adoption of existing scope-correct local/select ids.

Rationale (r2 P2-5): suppressing bare formals before the scoped frame exists
creates a regression window (formal queries become `not_found`, structural
local/BIT_SELECT nodes vanish before replacement) and invites text-id
shortcuts. Suppression is inseparable from frame creation, so it belongs to
F2. F1 is a small, revertable graph delta; F2 owns the typed-frame payload.

If F2 is judged over-budget, record `P215.4f` (F1) + `P215.4g` (F2) with F1 as
the false-exact-empty claim blocker and F2 as the typed-frame claim blocker; do
not silently shrink the claim.

## 1. Task card

```text
id / profile:        P215.4f / arch_update
iteration:           design r2 (pre-implementation; r1 NOT READY P0=0/P1=3/P2=8
                     fixed here)
input / requirement: task-formal/output formal-node producer ownership —
                     typed function/task formal nodes; no fabricated formal
                     nodes; exact call-site destination; explicit unknown.
precondition:        P215.4d (closed); P215.4e (closed, sibling); P215.4 parent
                     open; P215.5/P215.6 not started.
in scope:            function/task formal input/output/inout/ref typed nodes;
                     subroutine locals (bounded, adopted); call-site
                     destination provenance; CallCompleteness; unknown/absence;
                     claims/verify; token discipline; symbol-scope suppression
                     (F2); consumer parity; version/snapshot-1.0 strategy.
out of scope:        P215.4e port/connection; P215.5 snapshot v2/golden;
                     P215.6 full canonical; always body refactor; whole-target
                     driver ordering; expression IR changes.
phases:              F1 correctness/contract (false-exact-empty + call-site +
                     tokens + D7) → F2 frame/suppression (M-FORMAL +
                     M-SUPPRESS + symbol-scope + collision/local adoption).
target:              (1) formal frames exist with deterministic scope-qualified
                     identity and symbol_layout-typed layout; (2) no bare
                     module-scoped formal/local node is fabricated, and a real
                     module signal sharing a formal name keeps its own identity
                     and drivers; (3) task output call-site destination is exact
                     or explicit unknown, never false exact-empty; (4) one
                     CallCompleteness authority gives deterministic claims/
                     verify parity; (5) task_formal_unmodeled produced only on
                     the unsupported branch; (6) fansin/fanout/stats/profile/
                     evidence/consistency/session/CLI/compact agree.
negative controls:   no (1,0)/(1,0,0)/(0,0) formal defaults; no
                     type_layout(declaredType); no text-prefix suppression; no
                     name/path guess; no silent fallback/empty; no blanket
                     function_call; no false-verified; ordinary driver/bit/path/
                     port controls byte-identical value-for-value; snapshot 1.0
                     stays 1.0.
closure deps:        independent design review before implementation; WIP and
                     frozen-tree closure review; scheduler PLAN/CLAIMS/
                     CURRENT_TODO/INDEX updates only at closure.
```

## 2. Observed baseline probes at `966bfd38` (read-only, Before)

All probes use the in-repo public API (`UnifiedTracer(...).build_graph(use_cache=False)`,
`SignalTracer`, `query_provenance.resolve_target`, `session_ops.verify_claim`,
`scope_resolver.symbol_layout/type_layout`) with synthetic sources. No repository
file was modified; probe scripts lived under `/tmp/deveco`. Verify state: clean
worktree, `git rev-parse HEAD` = `966bfd38b3dc1c3c8fac3e8d6eff27df58c2f38a`.
The r1 reviewer independently reproduced P1/P2/P8/P9/P11 at `4c763773`.

Legend: DRV = DRIVER edge (`unsupported`, bound = `src_end`+`dst_end` present),
Q = `resolve_target` resolution / fanin nodes, CL = claim status.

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
| P9 FORMAL-CONTROL-DEPENDENT | `f(input [7:0] x)`; simple `f=x+1` vs `if(x[0]) f=x+1 else ...` | simple body → `top.x` **absent**; conditional body → `top.x` present `(7,0)` `procedural_layout=formal_arg`, `top.x[0]` `(0,0)`. | Formal-node existence depends on body control flow, not declaration ownership. |
| P10 TASK-CHAIN | `begin f1(a,t1); f2(t1,t2); end` | DRV `top.a→top.t1`, `top.t1→top.t2`, both `function_summary` unbound; Q t2 exact `[top.t1, top.a]`. | Actual-level chain works only when RHS maps to a formal. |
| P11 CLAIM-PARITY | function `assign y=f(a)` vs task `always_comb t(a,y)` | function CL y←a **unknown `function_call`** (blanket marker); task CL y←a **verified**. | Same completeness class, different disposition; naive parity removal → false-verified. |
| P12 STRUCT-OUT | `task t(input pair_t i, output pair_t o); o=i;` | nodes `top.y, top.y.p, top.y.q`; DRIVER y←a `function_summary`; Q `top.y` exact `[top.a]`; `top.y.p` exact `[]`. | No typed formal; member fanin lost. |
| P13 GEN-FUNC | generate-local `g.f(input x)` conditional | return `top.g.f` exact; formal node is bare **`top.x`** (not `top.g.f.x`). | Formal not scope-qualified under the subroutine. |
| **P14 FORMAL-MODULE-COLLISION** | `logic [3:0] x;` + `function f(input logic [7:0] x); if(x[0]) f=x+1; ... assign x=a[3:0]; assign y=f(a);` | module signal `top.x` becomes **width (7,0)** with `procedural_layout=formal_arg`; DRV `top.a[3:0]→top.x`, `top.a[0]→top.x[0]` corrupt the 4-bit module signal with the 8-bit formal. | **P0-severity silent data corruption** of a real module signal; missing from r1 probes/matrix. |
| **P15 TYPE-AUTHORITY** | formal `input logic [7:0] i`, `input logic signed [3:0] o` | `type_layout(arg.type)` = `(7,0),False` / `(3,0),True`; `type_layout(arg.declaredType)` = `(None,None)`; `symbol_layout(arg)` = `(7,0),False,False,1` / `(3,0),True,False,1`. | r1 card named `declaredType`, which would type **every** formal as `None`. |
| **P16 LOCAL-ADOPT** | function local `logic [7:0] tmp; ... f=tmp[0]` with a select | structural pass already emits **scope-correct** `top.f.tmp` and `top.f.tmp[0]` (width `None`). | M-FORMAL must **adopt/enrich**, not recreate, or it duplicates/conflicts. |

Root-cause mechanisms observed:

- Task output binding lives in `function_extractor._create_invocation_edges`
  output loop and only maps RHS bases found in `param_map`;
  `analyze_task_internal_drivers` drops literal-only RHS
  (`_extract_assignment_drivers` requires non-empty RHS signals), so
  constants/locals/globals/ref-self produce no edge. `get_task_params` width is
  a `(0,0)` TODO; direction strings differ (`Out`/`InOut`/`Ref` vs
  `out`/`inout`/`ref`) and `"out" in direction.lower()` treats `inout` as
  output but not `ref`.
- Bare formal fabrication comes from `builder/passes/bit_expansion.py`
  `create_hierarchical_bit_nodes` → `iter_bit_selects` over the whole module
  AST. `_common.py:_base_symbol_path` **returns `""` for `formalargument`**
  (`:603`), then `_prefixed_chain` prefixes the module instance path → bare
  `top.x`. `BitSelectHit` (`_common.py:534`) carries `full_id`/`base_chain` but
  **not** the base symbol's canonical subroutine scope, so a text id cannot
  distinguish a module signal from a same-name formal (P14).
- `semantic/layout_resolver.py::apply_subroutine_layouts` is function-only and
  looks up `base.<formal>`; it enriches whatever bare node the structural pass
  created but does not own identity. The correct type source is
  `type_layout(arg.type)` (`:638`) / `scope_resolver.symbol_layout` (`:742`).
- `query_provenance.task_formal_unmodeled` and `no_resolved_driver` are
  declared but unproduced; no test references `task_formal_unmodeled`.
- `marking.py:640/808` blanket-marks every Function result
  `extra["function_call"]=True`; `verification.py:273-308` turns any marked
  node into `unknown function_call`; there is no completeness predicate.
- `defaultLifetime` is the real automatic/static source
  (`VariableLifetime.Automatic` vs `.Static`); `isAutomatic` is absent/unreliable.

## 3. Semantic Rule Card

### 3.1 Input facts (semantic authority only)

- Subroutine symbol: `SubroutineSymbol` with `subroutineKind` ∈ {Function, Task},
  canonical `hierarchicalPath`, and `defaultLifetime` (D11).
- Formal argument: `FormalArgument` with `name`, `direction`, and unwrapped
  semantic `type`; layout via **`symbol_layout(formal)`** (preferred) or
  **`type_layout(formal.type)`**. `declaredType` is a wrapper and is **not** a
  layout input (P15/D10).
- Local declaration inside the subroutine body: semantic `DataDeclaration`/
  `Variable` symbol with unwrapped type; only for modeled bodies; adopt existing
  scope-correct structural ids where present (P16).
- Invocation: `CallExpression` with resolved callee symbol; positional/named
  actuals from the semantic AST (existing extraction path).
- No source-text name/path heuristics for formal direction/type/scope.

### 3.2 State axes

1. Symbol class: function formal | task formal | subroutine local.
2. Direction: `In` | `Out` | `InOut` | `Ref` | unresolved.
3. Type: known packed/scalar/struct/union/array | unresolved.
4. Timing: Static | Automatic (from `defaultLifetime`) | unresolved.
5. Call completeness: COMPLETE | PARTIAL | UNRESOLVED_CALLEE | NO_BINDING (§5.1).
6. Call-site actual shape: whole net | packed slice/bit | struct member |
   constant/literal | local/global expression | missing.
7. Call context: continuous assign | always_comb | always_ff | initial |
   nested subroutine call.
8. Snapshot provenance: fresh typed payload | legacy/unknown formal family.

### 3.3 Shared authoritative mechanisms (one implementation each)

**M-FORMAL — formal-frame producer.**
One subroutine-scope walk over semantic subroutine declarations creates and
owns:
- Formal node id `<sub_hier>.<formal>`; `NodeKind.SIGNAL`; width/signed from
  `symbol_layout(formal)` (or `type_layout(formal.type)`); `layout_source` =
  `semantic` when known else `unknown`; `extra = {formal_of:<sub_hier>,
  scope_kind:"formal_arg", direction:<In|Out|InOut|Ref>, is_automatic:
  <symbol.defaultLifetime == VariableLifetime.Automatic>}`; `parent=None`.
- Local node id `<sub_hier>.<local>`; same typing; `extra.scope_kind="local"`,
  `local_of:<sub_hier>`. **Adopt** an existing scope-correct
  `<sub>.<local>`/`<sub>.<local>[k]` node if the structural pass already created
  it (enrich layout/metadata; do not recreate). P16.
- Subroutine-scope internal DRIVER edges rewritten so formal/local endpoints use
  the authoritative ids. Replaces/absorbs the function-only
  `apply_subroutine_layouts`; sole owner of formal/local identity. Function
  return stays `<sub_hier>`.

**M-SUPPRESS — symbol-scope ownership guard (F2).**
- Extend `BitSelectHit` (`_common.py:534`) with `base_symbol_scope` (canonical
  symbol scope path, e.g. `top.f`; `""` for module) and `base_symbol_kind`.
  Stop `_base_symbol_path` from blanking `formalargument`; return the symbol's
  canonical path plus kind.
- `_prefixed_chain` uses the symbol path/kind: a formal/local-base select is
  resolved under `<sub>.<formal>`/`<sub>.<local>`; a module-signal-base select
  is prefixed exactly as today.
- The structural pass consults `formal_owner(scope, name)` (M-FORMAL's table):
  owner exists → emit only under the authoritative id (or defer to M-FORMAL in
  F2); no owner → module signal unchanged. No text-prefix matching anywhere
  (AGENTS rule 16).
- Never suppress a legitimate module select merely because its leaf name equals
  a formal name (P14 positive/negative both required).

**M-CALLDEST — call-site destination + completeness contract.**
One resolver at the invocation boundary maps actual↔formal for all directions
and emits a `CallSiteRecord` carrying `CallCompleteness` (§5.1), `callee`,
`param_map`, and completeness reason:
- Input: edge actual→formal (call-site binding) in subroutine scope.
- Output: edge formal→actual (call-site write) in subroutine scope.
- InOut/Ref: explicit two-direction mapping (or explicit unknown); never a
  silent self-loop drop.
- Actual-level summary fact: when the mapped RHS is an actual input, keep the
  existing actual→actual summary edge for parity; otherwise route through the
  shared literal/dependency authority (4d M1/M5) to attach a real driver fact,
  or return explicit `task_formal_unmodeled`/`unresolved_endpoint`.
- `CallCompleteness` is the **single** authority consumed by marking,
  verification, stats, profile and evidence; no per-call-kind
  (`function_summary` vs `function_call`) divergence.

**M-UNKNOWN — explicit-unknown authority.**
Reuse the existing 22-kind `QueryUnknown` enum and `driver_contract_unknown`
ranking. Produce `task_formal_unmodeled` only on the M1/M5-unsupported branch of
a task formal/output shape. `no_resolved_driver` stays reserved/unproduced.
Ordinary missing user signals stay `not_found` (new snapshot) or family-level
unknown (old snapshot, D12). A modeled-but-unbound edge is
`missing_driver_contract`, not fabricated exact.

### 3.4 Decision table (deterministic)

| # | State | Formal/local node(s) | Call-site fact | Query/claim disposition |
|---|---|---|---|---|
| T1 | task input+output copy, whole actuals | `top.t.i` (7,0,In), `top.t.o` (7,0,Out) | actual→formal and formal→actual + actual-level summary | formal queries exact; actual query exact; CL actual verified; no bare `top.i/o`. |
| T2 | task output constant | `top.t.o` typed | literal driver fact via M1 authority | exact literal (whole/bit) **or** explicit `task_formal_unmodeled` on unsupported branch; never exact-empty. |
| T3 | task output from local | `top.t.tmp`, `top.t.o` typed | local chain; actual-level dependency via M-CALLDEST | exact through local or explicit unknown; never exact-empty. |
| T4 | task output from module global `g` | `top.t.o` typed | dependency on real `top.g` | exact `[top.g]` or explicit unknown; never exact-empty. |
| T5 | inout `x=x+1` | `top.t.x` typed InOut | explicit two-direction mapping | exact self/dependency fact or explicit unknown; never exact-empty. |
| T6 | ref `r=r+1` | `top.t.r` typed Ref | explicit two-direction mapping | same as T5; `ref` not silently ignored. |
| T7 | sliced actual `a[3:0]→y[7:4]` | formals typed | slice-aware actual mapping | exact slice fact or explicit unknown; `y[7:4]` never false-empty. |
| T8 | struct formal/actual | formal typed + member projection | member-level mapping | formal/member queries exact or explicit unknown; no fabrication. |
| T9 | parameterized width `#(W)` | elaborated `symbol_layout` width | unchanged | exact; no raw syntax width. |
| T10 | static task | typed formals, `is_automatic=false` (defaultLifetime Static) | one storage per instance | exact; multi-call concurrency residual documented. |
| T11 | automatic task | typed formals, `is_automatic=true` (defaultLifetime Automatic) | per-call storage not distinguished | exact for observable calls; concurrency residual explicit; no fabricated per-call nodes. |
| T12 | two subroutines same formal name | `top.f.x` (7,0), `top.g.x` (3,0) | independent | no shared `top.x`; no width leak. |
| T13 | generate-local function/task | `top.g.f.x`, `top.g.t.o` | canonical sub path | exact; no bare `top.x`. |
| T14 | unresolved formal type | node `width=None`, `layout_source="unknown"` | explicit unknown | `unknown_layout`/`unresolved_layout`; no `(1,0)`/`(0,0)`. |
| T15 | unresolved callee / dynamic body | no formal frame; `CallCompleteness` ≠ COMPLETE | explicit unknown | `function_call`/`task_formal_unmodeled`; never fabricated, never verified. |
| T16 | recursion cycle (automatic task) | no infinite expansion | path-set guard | explicit `task_formal_unmodeled`; deterministic, no hang. |
| T17 | call in assign vs always | same formal frame | same `CallCompleteness`; assign_type/clock differ only | same exact/unknown classification (fixes P11); complete calls verify, partial stay unknown. |
| T18 | ordinary module signal / port / 4d-4e control | untouched | untouched | byte-identical value-for-value controls. |
| **T19** | **module signal and formal share a leaf name** | `top.x` (module, own width/drivers) + `top.f.x` (formal) | independent | module `top.x` keeps its width/drivers; formal only at `top.f.x`; no merge/width leak (P14). |
| **T20** | **existing scope-correct local/select id** | adopt `top.f.tmp`/`top.f.tmp[0]` | unchanged | enrich layout/metadata in place; no duplicate node; no recreate-and-conflict (P16). |
| **T21** | **nested subroutine call** (`f1(a,t1); f2(t1,t2)`) | `top.f1.*`, `top.f2.*` frames | formal→formal actual mapping | exact chain or explicit unknown; no bare formals; no double count (P10 promoted). |
| **T22** | **`initial` call context** | same formal frame | same contract; context only | same exact/unknown as assign/always (P2-2). |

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
- I6 Every task/output shape is exact (real fact) or explicit unknown;
  exact-empty is reserved for genuinely undriven/no-driver-edge signals.
- I7 `task_formal_unmodeled` requires a task/formal/output shape that could not
  be modeled on the M1/M5-unsupported branch; never emitted alongside an exact
  fact, for `not_found`, or for an unsupported reason that already has a kind.
- I8 Claims: a COMPLETE call verifies via membership; a PARTIAL/
  UNRESOLVED_CALLEE/NO_BINDING call is explicit unknown and is never verified;
  an absent formal endpoint is `unresolved_endpoint`/`not_found` and never
  verified.
- I9 Snapshot 1.0 remains 1.0; old snapshots without the formal family flag
  return a family-level explicit unknown for known-subroutine formal targets,
  never silently exact and never plain `not_found` (D12).
- I10 One shared producer per fact; no caller-specific prefix/suffix, no copied
  scope logic, no per-extractor formal mapping.
- **I11 A declared module signal keeps its own identity, layout and drivers even
  when a formal/local shares its leaf name; module and formal facts never merge
  (P14).**
- **I12 `CallCompleteness` is the only disposition authority; `function_call`
  is never blanket-applied to a COMPLETE call; no false-verified (P11).**

Negative controls:
- N1 `top.i`/`top.o`/`top.t`/`top.x` must not exist as formal owners unless a
  user actually declared a module signal with that name.
- N2 Constant/local/global/ref/slice task outputs must not stay exact-empty.
- N3 Colliding same-name formals must not share a node or leak one width to the
  other.
- N4 Ordinary module bit selects, ports, 4d concat/member/whole-target, 4e A02
  controls remain unchanged.
- N5 No `function_call`/`task_formal_unmodeled` marker on a COMPLETE exact call.
- **N6 Module-signal/formal collision: the module signal keeps its declared
  width and own drivers; the formal keeps its own width under `<sub>.<formal>`;
  neither leaks into the other (both directions).**
- **N7 A COMPLETE function call verifies like a COMPLETE task call; a PARTIAL
  call stays explicit unknown (no false-verified).**

Forbidden patterns:
- F1 Fabricate a formal/local node from a name, path, select, or call actual.
- F2 Use `(1,0)`/`(1,0,0)`/`(0,0)` as a formal default or "safe" width.
- F3 Keep/emit bare `<module>.<formal>` alongside `<sub>.<formal>`.
- F4 Silently drop an inout/ref self-loop or an unmapped output actual.
- F5 Emit `task_formal_unmodeled` as a generic catch-all for missing signals.
- F6 Re-open P215.4e port/connection, P215.5 snapshot v2, or P215.6 canonical.
- F7 Special-case a single call site/extractor instead of the shared mechanism.
- F8 Double-count formal-internal edges as module-level drivers.
- **F9 Suppress a module signal because its leaf name matches a formal (text-id
  shortcut).**
- **F10 Remove the `function_call` marker wholesale to force parity without the
  `CallCompleteness` authority (false-verified).**

### 3.6 Reason-token discipline (existing 22-kind enum, additive-free)

- `task_formal_unmodeled` (reserved since 4c/4d): **produced only on the
  M1/M5-unsupported branch** of T2–T7/T15/T16 when the task formal/output shape
  is genuinely unmodeled. It is **never** emitted alongside an exact fact.
  Reason text unchanged (P2-6).
- `no_resolved_driver`: stays **reserved/unproduced**.
- `unknown_layout`/`unresolved_layout`: T14 unresolved formal type.
- `unresolved_endpoint`: absent formal/actual endpoint in claims.
- `function_call`: emitted only for a non-COMPLETE call (T15); never for a
  COMPLETE call.
- Old-snapshot formal family: existing `task_formal_unmodeled` (when the target
  is a known formal slot) or `legacy_snapshot_exactness_layout` (family-level
  ambiguity), per D12; **no new enum kind**.
- If implementation needs a new kind, it is an explicit design-review decision
  following the 4d Q7 additive-kind process.

## 4. Formal node identity and ownership specification

### 4.1 Identity table

| Construct | Identity | Kind | Parent | Ownership metadata |
|---|---|---|---|---|
| Function return value | `<sub_hier>` (unchanged, e.g. `top.f`, `top.g.f`) | SIGNAL | none | existing `procedural_layout=function_return` |
| Function/task input formal | `<sub_hier>.<name>` (`top.f.x`, `top.t.i`) | SIGNAL | **none** | `formal_of`, `scope_kind=formal_arg`, `direction=In`, `is_automatic` |
| Function/task output formal | `<sub_hier>.<name>` (`top.t.o`) | SIGNAL | **none** | `direction=Out` |
| inout formal | `<sub_hier>.<name>` | SIGNAL | **none** | `direction=InOut` |
| ref formal | `<sub_hier>.<name>` | SIGNAL | **none** | `direction=Ref` |
| Subroutine local | `<sub_hier>.<name>` (`top.f.tmp`) | SIGNAL | **none** | `local_of`, `scope_kind=local`; adopted if already present |
| Call-site actual | existing actual node id | unchanged | unchanged | existing |
| Call-site record | `CallSiteRecord` (`call_site`, `callee`, `param_map`, `CallCompleteness`, reason) | n/a | n/a | consumed by marking/stats/claims/evidence |

Rationale: the subroutine's canonical `hierarchicalPath` already namespaces
generate/interface/class scopes (`top.g.f`), so `<sub>.<formal>` is collision
free, canonical, and matches the existing return-node convention. A **module
signal** keeps its own `<module>.<name>` identity even when a formal shares the
leaf name (T19/I11).

### 4.2 Direction / layout / width / signedness

- Direction from semantic `FormalArgument.direction`, normalized to
  `In|Out|InOut|Ref`; unknown → `unknown`, never defaulted to input.
- Width/signed from **`symbol_layout(formal)`** (`scope_resolver.py:742`,
  returns `(width, signed, is_array, packed_dims)`) or **`type_layout(formal.type)`**
  (`layout_resolver.py:638`). Never `type_layout(formal.declaredType)` (P15).
  Scalar → `(0,0)` only when the semantic type is scalar; unresolved → `None`.
- Struct/union/array formals keep packed dims and participate in the existing
  member/array projection; no duplicate syntax width writer.
- Parameterized widths use the elaborated semantic type, not raw `#(W)` text.
- `ref` and `inout` are not collapsed into `output`; edit semantics are explicit
  (two-direction mapping) even though the static graph does not distinguish
  concurrent call instances.

### 4.3 Static vs automatic; nested/hierarchical scope

- `is_automatic = (subroutine.defaultLifetime == VariableLifetime.Automatic)`;
  plain `task`/`function` is Static. Record on the node; test both (P2-4).
- Nested/generate/interface/class subroutine paths are canonical; formals of a
  generate-local function are `top.g.f.x`, never `top.x`.
- A package/interface subroutine uses its canonical `hierarchicalPath`; if the
  containing instance path cannot be resolved, the formal frame is withheld and
  the call-site destination is explicit unknown (no bare fallback).
- Nested calls (T21) and `initial` context (T22) use the same frame/contract.

### 4.4 Missing / unknown / recursion

- Unresolved callee → no formal frame; call-site destination explicit unknown
  (`CallCompleteness=UNRESOLVED_CALLEE` → `function_call`/`task_formal_unmodeled`).
- Unresolved formal type → node `width=None`; query/claims explicit.
- Recursion/cycle (automatic task) → detect by subroutine-path visit set; stop
  deterministically and emit explicit `task_formal_unmodeled`; never loop or
  fabricate.
- Missing actual (empty/optional argument) → `NO_BINDING` explicit unknown; no
  placeholder node/edge.

## 5. Call-site destination provenance and CallCompleteness

### 5.1 `CallCompleteness` — one authority (D7 / r2 P1-3)

Deterministic classification, evaluated in order, emitted once by M-CALLDEST
into the `CallSiteRecord` (and a node/edge marker for consumers):

1. **callee symbol resolved?** no → `UNRESOLVED_CALLEE` (reason `function_call`
   for a function, `task_formal_unmodeled` for a task).
2. **every supplied actual maps to a formal, and every formal has a resolved
   direction/type?** no → `NO_BINDING` (reason `unresolved_endpoint`) or
   `PARTIAL` (reason `unknown_layout`).
3. **body modelable for all output/return writes** (no dynamic index, runtime
   system call, unsupported expression IR, class virtual dispatch)? no →
   `PARTIAL` with the existing specific reason (`dynamic_index`,
   `runtime_system_call`, `unsupported_expression_mapping`, `function_call`).
4. **actual-level fact produced** through the shared M1/M5 authority or a
   complete direct mapping? no → `PARTIAL` (`task_formal_unmodeled`).
5. otherwise → `COMPLETE`.

Consumption:
- `mark_function_calls` seeds `function_call` **only** for
  `PARTIAL`/`UNRESOLVED_CALLEE` call results; never for `COMPLETE` (fixes the
  blanket marker).
- `verification.py` consults `CallCompleteness` first: `COMPLETE` → membership
  (verified/contradicted); otherwise explicit unknown with the recorded reason.
  Never verify a non-`COMPLETE` call.
- `stats/profile/evidence/session/CLI/compact` project the same record; no
  consumer re-derives completeness.

Existing 4c/4d marker-only golden rows:
- `dynamic_source`, `dynamic_index`, `runtime_system_call`,
  `unsupported_expression_mapping`, unresolved-callee `function_call` rows stay
  **byte-identical** (they are `PARTIAL`/`UNRESOLVED_CALLEE`).
- Only rows where a **simple function call is `COMPLETE` and currently
  blanket-marked** change from `unknown function_call` to exact/verified. These
  must be enumerated at WIP freeze rather than discovered by a golden refresh.

### 5.2 Destination provenance rules

- The actual signal node remains the queried object. M-CALLDEST guarantees:
  - `COMPLETE` → exact actual-level fact (summary edge and/or shared
    literal/dependency fact); claims verify;
  - `PARTIAL`/`UNRESOLVED_CALLEE`/`NO_BINDING` → explicit unknown, never false
    exact-empty;
  - absent actual → `not_found`/`unresolved_endpoint`, never verified.
- Uniform across `assign`, `always_comb`, `always_ff`, `initial`, nested calls:
  only `assign_type`/clock/condition differ (T17/T21/T22).
- Input/output/inout/ref all flow through one map; the output loop's
  `"out" in direction.lower()` special-case is replaced by normalized direction
  handling (fixes `ref` ignored and `inout` treated as pure output).
- Actual-level fanin order and whole-target semantics are owned by 4d M3; this
  card does not re-order them.

## 6. Consumer inventory (P215.4f scope)

| Consumer | File / entry | Required behavior |
|---|---|---|
| Fanin/fanout | `query/signal_traversal.py`, `SignalTracer.trace_fanin_outcome/trace_fanout_outcome` | Formal nodes resolvable when queried; actual results correct (P2–P7); formal internal edges excluded from actual counts; `SignalTracer.trace()` parity. |
| Target resolution | **`query/query_provenance.py::resolve_target` / `classify_node`** | Scope-qualified formal targets resolve exact/unknown; old-snapshot family flag yields explicit unknown, not `not_found` (D12); module/formal collision resolves independently (T19). |
| Expression/bit mapping | **`query/expr_bit_mapping.py`** | Struct-member/bit unknown propagation agrees with formal `width=None`; no per-consumer re-derivation. |
| Stats | `cli/core/semantic/trace_common.py::driver_stats_outcome` | Actual driver counts unchanged except corrected false-empty; no double count of formal edges. |
| Profile | `cli/core/semantic/trace_profile.py` | Reason/token parity with fanin; no profile-only special case. |
| Evidence | trace evidence rows | Carry `CallCompleteness`, `task_formal_unmodeled`/`unknown_layout`; no fabricated node rows. |
| Consistency | `query/consistency.py` via `session_ops.verify_consistency` | Reciprocity/bit-mapping over actual signals unchanged; formal subgraph excluded unless explicitly queried. |
| Claims/verify | `query/verification.py`, `session_ops.verify_claim`, `graph_session.verify_claim` | `CallCompleteness`-driven exact/unknown; absent never verified; function/task parity (P11 fixed). |
| Session/CLI/compact | `graph_session.py`, CLI trace/compact | Same outcome objects; no CLI-only special case; JSON schema additive only if design-review approves. |
| Snapshot/legacy guard | `snapshot_manager.py`, loader guards, `query_provenance` legacy kinds | 1.0 round-trip; additive family-level provenance flag (D12); old snapshot formal target → family-level unknown, never `not_found`/silent exact. |
| Scope contract / census | scope tests, `test_p215_2_6_parity.py`, `test_function_task_truth.py` | Subroutine-scope census; bare formal/local owners = 0; module/formal collision separated; driver census delta enumerated. |
| Graph baseline / fingerprint | `sim/tests/regression/test_graph_baseline.py`, `sim/tests/golden/graph_baseline/*` | Recapture with enumerated node/edge delta every payload phase; fingerprint delta recorded. |
| Capabilities/docs | `capabilities --json`, docs | No new command; docs/INDEX only at scheduler closure. |

## 7. Variant matrix (executable Before/After; deterministic)

Every row is a fixture encodable in
`sim/tests/unit/test_p215_4f_task_formal_producer.py`. “Before” is grounded in
§2 at `966bfd38`; “After” is the required post-implementation value. **24 rows**
(§7.1).

| ID | Fixture | Before (966bfd38) | After | Control |
|---|---|---|---|---|
| F-TASK-IO | P1 | `top.i/o/t` absent; y `[top.a]`; edge `function_summary` unbound; CL o←a unresolved | `top.t.i(7,0,In)`,`top.t.o(7,0,Out)` exact; y exact; CL y←a verified (`COMPLETE`); no bare `top.i/o/t` | no formal fabrication leak |
| F-TASK-CONST | P2 | y **exact `[]`** | literal exact via M1 (e.g. `8'd170`, bits) **or** explicit `task_formal_unmodeled`; never exact-empty | undriven control stays exact-empty |
| F-TASK-LOCAL | P3 | y exact `[]`; `top.tmp` absent | `top.t.tmp` typed; y exact through local or explicit unknown | no false empty |
| F-TASK-GLOBAL | P6 | y exact `[]` | y exact `[top.g]` or explicit unknown | no false empty |
| F-TASK-INOUT | P4 | y exact `[]` | `top.t.x` InOut; explicit self/dependency fact or explicit unknown | self-loop not dropped |
| F-TASK-REF | P5 | y exact `[]` | `top.t.r` Ref; explicit fact/unknown | `ref` not silently input |
| F-TASK-SLICE | P7 | `y[7:4]` exact `[]` | exact slice fact or explicit unknown; `y[5]` bit semantics consistent | bit unknown control |
| **F-TASK-CHAIN** | P10 nested `f1(a,t1); f2(t1,t2)` | summary edges only; no formal frames | `top.f1.*`/`top.f2.*` frames; formal→formal mapping exact or explicit unknown | no bare formals; no double count |
| **F-TASK-INITIAL** | task call in `initial` | context-dependent binding as today | same contract as always/assign | no context-only special case |
| F-FORMAL-COLLISION | P8 | single `top.x(3,0)` | `top.f.x(7,0)`, `top.g.x(3,0)`, no `top.x` | no width leak |
| **F-FORMAL-MODULE-COLLISION** | P14 real `logic [3:0] x` + formal `x` | module `top.x` corrupted to `(7,0)`; drivers `a[i]→x[i]` | module `top.x` keeps `(3,0)` and its own drivers; formal `top.f.x(7,0)`; no merge | **both directions**: no formal leak into module, no module leak into formal |
| F-FORMAL-CONTROL | P9 | formal node only when body has a select | formal exists for every declared formal regardless of body | no control-flow-dependent ownership |
| F-FORMAL-GEN | P13 | bare `top.x` | `top.g.f.x` | canonical scope |
| **F-FORMAL-LOCAL-ADOPT** | P16 | `top.f.tmp`/`top.f.tmp[0]` exist with `width=None` | adopted/enriched, typed; **no duplicate**; no recreate conflict | id census unchanged except enrichment |
| F-FORMAL-STRUCT | P12 | no typed formal; `y.p` empty | typed formal + member projection exact/unknown | member control unchanged |
| F-FORMAL-STATIC/AUTO | static vs automatic tasks | no distinction | `is_automatic` from `defaultLifetime`; identity stable | no per-call fabrication |
| F-FORMAL-PARAM | width `#(W)` | return exact; formal absent | formal elaborated width exact | no raw syntax width |
| F-FORMAL-UNKNOWN-TYPE | unresolved type | absent | `width=None`,`layout_source=unknown`; explicit unknown | no `(1,0)`/`(0,0)` |
| F-FORMAL-RECURSE | automatic task self-call | unmodeled/hang risk | deterministic guard + `task_formal_unmodeled` | no hang |
| F-CALL-PARITY | P11 | function CL unknown, task CL verified | same `CallCompleteness` disposition for same class | marker-only rows unchanged |
| **F-CALL-COMPLETENESS** | simple `COMPLETE` function vs `PARTIAL` dynamic/runtime function | all functions blanket `function_call` | `COMPLETE` → exact/verified; `PARTIAL`/`UNRESOLVED_CALLEE` → `function_call` unknown | no false-verified; no false unknown on complete |
| F-CALL-ASSIGN/ALWAYS | same callee in assign vs always_comb/ff | assign bound, always unbound | same contract; only assign_type/clock differ | clock/reset controls unchanged |
| F-NEG-NO-BARE | grep/census across fixtures | bare `top.i/o/x` possible | zero bare formal/local owners; module signals preserved | census assertion |
| F-NEG-CONTROLS | ordinary drivers/ports/4d concat-member-whole/4e A02/3.3d 28 tests | pass | byte-identical value-for-value | no skip/xfail/golden hide |

### 7.1 Determinism and freeze items

- §7 has exactly **24 rows**; F-TASK-CONST/LOCAL/GLOBAL/INOUT/REF/SLICE each
  require **one** deterministic outcome (exact via M1/M5 where supported, else
  explicit unknown) picked at WIP freeze and asserted by the test; no
  per-consumer or per-run flip (P2-7).
- The `COMPLETE` rows that change from `unknown function_call` to exact are
  enumerated at WIP freeze (P1-3/B6), not discovered by a golden refresh.
- No row may be satisfied by suppressing the query, skipping, or xfail.

## 8. Test plan and required gates (stage gate; full canonical deferred P215.6)

New tests (`sim/tests/unit/test_p215_4f_task_formal_producer.py`):
- Formal identity: F-TASK-IO, F-FORMAL-COLLISION, F-FORMAL-MODULE-COLLISION,
  F-FORMAL-CONTROL, F-FORMAL-GEN, F-FORMAL-LOCAL-ADOPT, F-TASK-CHAIN.
- Formal typing: `symbol_layout(formal)` packed/scalar/signed/unresolved;
  explicit assertion that `type_layout(declaredType)` is **not** used (P1-1):
  packed `(7,0)`, `logic signed [3:0]` `(3,0),signed`.
- Direction In/Out/InOut/Ref, including explicit two-direction mapping.
- Call-site destination: const/local/global/slice/inout/ref; exact or explicit
  unknown, never false empty; `initial` context (F-TASK-INITIAL).
- `CallCompleteness`: COMPLETE verifies, PARTIAL/UNRESOLVED_CALLEE/NO_BINDING
  unknown; marker-only rows unchanged (F-CALL-COMPLETENESS/F-CALL-PARITY).
- Token discipline: `task_formal_unmodeled` only on the unsupported branch;
  absent ordinary signal stays `not_found`; `no_resolved_driver` unproduced.
- Suppression/census: zero bare formal/local owners; module-signal collision
  preserved both directions; local adoption no duplicate.
- Static/automatic from `defaultLifetime`; recursion guard; nested calls.
- Snapshot 1.0 round-trip; old-snapshot family-level unknown (not `not_found`).

Adapted tests (exact re-pins; no skip/xfail/golden hide, rule 16):
- `sim/tests/unit/test_p215_3_2e_function_always_layout.py`:
  F-ARGS/F-GEN-FUNC formals `top.x` → `top.f.x`/`top.g.f.x`; F-TASK-OUT must
  assert authoritative `top.t.i`/`top.t.o` and zero bare formals instead of
  “not modeled”.
- `sim/tests/test_function_task_truth.py` (**P2-1 exact inventory**):
  `TestFunctionMultiTruth.test_node_set_exact` (`:54-60`) exact set contains
  bare `function_multi.x`/`function_multi.x[7]`; re-pin to the scope-qualified
  ids (the internal `x` select of `abs_val` becomes
  `function_multi.<callee>.x`/`...x[7]`) with the enumerated delta.
  `test_function_call_edges` (`:62-78`) BIT_SELECT edge
  `(function_multi.x[7] → function_multi.x)` re-pinned to the qualified pair.
  `TestTaskCallTruth.test_node_set_exact` (`:100-103`) and
  `test_no_placeholder_edges` (`:110-113`, `==1`) re-pinned for the formal
  frame + actual fact (expected new node/edge count enumerated).
- `sim/tests/unit/test_p215_2_6_parity.py`: hardcoded driver counts/census
  updated with enumerated formal-internal edge classification.
- `sim/tests/unit/test_p215_3_2g_legacy_deletion.py`: F-G-NONAPP-TASKFORMAL
  re-pinned to authoritative frame or explicit unknown.
- `sim/tests/regression/test_graph_baseline.py` + `golden/graph_baseline/*`:
  recapture with enumerated node/edge delta per payload phase (F1, F2).
- Snapshot/legacy tests: additive family-level provenance flag; old snapshot
  formal target explicit unknown, never `not_found`.

Required gate (this leaf, not full canonical):
```text
PYTHONPATH=$PWD/src python3 -m pytest \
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

- **F1** (correctness/contract, no structural removal): call-site destination
  contracts/unknowns + `CallCompleteness`; if it adds node identities it is a
  graph payload change (cache+graph bump), otherwise query-only; decide at
  freeze against the actual delta.
- **F2** (formal frame + symbol-scope suppression + local adoption): new nodes/
  edges/records and removal of fabricated bare nodes → graph payload change →
  cache+graph bump together; recapture graph baselines with enumerated
  removals/additions; fingerprint delta recorded.
- No preassigned bump numbers. At implementation freeze record the actual
  `CACHE_VERSION`/`GRAPH_SEMANTICS_VERSION`/`graph_sha`/`query_sha` and the
  enumerated node/edge/field delta.
- `SNAPSHOT_VERSION` stays `1.0`. Add an **additive family-level provenance
  flag** (D12) so a 1.0 snapshot without the formal fact family is
  distinguishable from “no such signal”; old-snapshot formal targets return
  explicit unknown (`task_formal_unmodeled` for a known formal slot,
  `legacy_snapshot_exactness_layout` for family-level ambiguity), never
  `not_found`. P215.5 owns v2/old re-save/one-time query-golden/contract sync.

## 10. Closure criteria (P215.4f scope only)

- C1 Formal frames exist with deterministic `<sub>.<formal>`/`<sub>.<local>`
  identity; no bare `<module>.<formal>` owner; collision P8 and **module
  collision P14** fixed (module signal keeps own width/drivers).
- C2 Typed layout/direction via `symbol_layout(formal)`/`type_layout(formal.type)`;
  packed/scalar/signed/struct/array/parameterized; unresolved → `None`, never
  placeholder widths and never `declaredType` (P1-1).
- C3 No fabricated formal/local nodes from structural/legacy passes; census
  proves zero bare formal/local owners; local/select ids adopted, not duplicated
  (P16).
- C4 Task output call-site destination is exact or explicit unknown for
  const/local/global/inout/ref/slice; false exact-empty eliminated (P2–P7).
- C5 `task_formal_unmodeled` produced only on the M1/M5-unsupported branch;
  `no_resolved_driver` still reserved; ordinary missing stays `not_found`.
- C6 `CallCompleteness` authority: COMPLETE verifies, non-COMPLETE explicit
  unknown; function/task parity; no blanket `function_call` (P1-3/P11).
- C7 Consumer parity: fanin/fanout, resolve_target/classify_node,
  expr_bit_mapping, stats, profile, evidence, consistency, session/CLI/compact
  agree (no per-consumer special case).
- C8 Census/parity tests updated with enumerated driver/edge delta; exact
  adapted-test re-pins; no hidden count changes.
- C9 Snapshot 1.0 round-trip; additive family-level flag; old-snapshot formal
  targets explicit unknown (not `not_found`); no silent exact; P215.5 v2 not
  started.
- C10 Required targeted tests + static gates pass; full canonical deferred to
  P215.6.
- C11 Independent design review before implementation, WIP review, and
  frozen-tree closure review all P0/P1=0; scheduler performs PLAN/CLAIMS/
  CURRENT_TODO/INDEX updates only at closure.
- C12 No claim of P215.4e/4f-adjacent port/connection, P215.5 snapshot v2, or
  P215.6 canonical; P215.4 parent stays `<进行中>` until all children close.

## 11. Dependencies, residual ownership, blockers

```text
P215.4f owns: function/task formal frame; subroutine locals (bounded, adopted);
  call-site destination exact/unknown; CallCompleteness; symbol-scope
  suppression (F2); token discipline; consumer parity; formal fact-family 1.0
  guard.
P215.5 owns: snapshot v2, old re-save, one-time query-golden refresh,
  contract/docs sync.
P215.6 owns: full canonical, GPGPU, end-to-end acceptance, ascending
  part-select baseline red if not separately fixed.
P215.4e owns (closed): port/instance CONNECTION, A02, port endpoint stats.
P215.4d owns (closed): typed-edge contracts, whole-target, member/concat,
  Q7 reason mapping; reused by this card.
Residuals:
  - automatic task concurrent-call storage is not distinguished in a static
    graph (explicit metadata + documented residual).
  - class virtual/dynamic dispatch callees remain UNRESOLVED_CALLEE → explicit
    unknown, not expanded.
  - formal-internal driver ordering/whole-target interactions inherit 4d M3
    ordering; not re-owned here.
```

Blockers/open items for design re-review:
- **B1 (r1 P1 closure)** r2 closes P1-1 (symbol_layout), P1-2 (symbol-scope
  resolver + module-collision variant + local adoption), P1-3
  (`CallCompleteness` authority, no false-verified); independent re-review must
  confirm.
- **B2 (r1 P2-1)** Adapted-test inventory is exact and enumerated (§8); accept
  before implementation.
- **B3 (r1 P2-3)** Additive 1.0 family-level provenance flag design must be
  accepted; if a new enum kind is needed, follow the 4d Q7 process (not assumed).
- **B4 (r1 P2-5)** F1/F2 ordering: suppression is F2 only; F1 does not remove
  structural nodes. If F2 is over-budget, record the `P215.4f`+`P215.4g` split.
- **B5 (r1 P2-6/P2-7)** Token trigger and matrix freeze items are pinned (§3.6,
  §7.1); one deterministic outcome per exact-or-unknown fixture at WIP freeze.
- **B6 (r1 P1-3/B6)** Enumerate the `COMPLETE` marker-only rows that change vs
  stay at WIP freeze; preserve `dynamic_source`/`dynamic_index`/
  `runtime_system_call`/`unsupported_expression_mapping` rows byte-identical.
- **B7** Version/fingerprint numbers are fixed only at implementation freeze.

## 12. Design-review readiness (r2)

This r2 card is ready for independent read-only **pre-implementation** design
re-review. It closes the three r1 P1s and disposes the P2s:

- **P1-1 closed:** §0.1/§3.1/§4.2 now name `symbol_layout(formal)` (preferred)
  or `type_layout(formal.type)`; `type_layout(formal.declaredType)` is
  explicitly forbidden; P15 and F-FORMAL-PARAM/typing tests assert real
  `(7,0)`/`(3,0),signed`.
- **P1-2 closed:** D6 + M-SUPPRESS extend `BitSelectHit` with canonical base
  symbol scope/kind, stop blanking `formalargument`, and resolve formal/local
  selects under `<sub>.<formal>`; F-FORMAL-MODULE-COLLISION and T19/I11/N6 pin
  both directions; P16/F-FORMAL-LOCAL-ADOPT pins adoption of existing
  scope-correct local ids.
- **P1-3 closed:** §5.1 defines the single `CallCompleteness` authority
  (COMPLETE/PARTIAL/UNRESOLVED_CALLEE/NO_BINDING) consumed by marking,
  verification and stats; `function_call` only for non-COMPLETE; complete calls
  verify, partial calls stay unknown; no false-verified; marker-only rows
  enumerated.
- **P2 dispositions:** P2-1 exact adapted-test re-pins (§8); P2-2 T21/T22 +
  F-TASK-CHAIN/F-TASK-INITIAL; P2-3 D12 additive 1.0 family-level flag; P2-4
  `defaultLifetime`; P2-5 F1/F2 ordering (no suppression before frame; adopt
  not recreate); P2-6 token only on unsupported branch; P2-7 24-row matrix +
  freeze items; P2-8 consumer inventory adds `resolve_target`/`classify_node`
  and `expr_bit_mapping`.

It states the version/snapshot strategy (D9, §9), closure criteria (§10),
dependencies/residuals/blockers (§11), and does **not** claim P215.4f closed or
design P215.4e/P215.5/P215.6. Implementation remains blocked until independent
design re-review closes P0/P1 and the scheduler records the decisions. No
source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX/review artifact is edited by
this design worker; no commit/push.

## 13. P215.4f final closure

```text
status:          CLOSED as a PLAN item; P215.4 parent CLOSED
target HEAD:     41ea472c
base:            966bfd38
required gate:   /tmp/gate_p215_4f_required5.log sha256 8287cf42…
                 478 passed / 1 deselected (P215.6 ascending baseline red) + static pass
versions:        cache 5.28 / graph 85 / snapshot 1.0; graph_sha 3864e016aeb8
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=9 at 41ea472c
                 docs/validation/reviews/2026-12-20_41ea472c_4f_closure3.md sha256 b6cfb1e8…
tree binding:    966bfd38..41ea472c code/test/tool 3df45f6c…; full d465bfb0..41ea472c 01879ae0…
WIP:             r1 P1=2 → r2 P1=1 (Flow v2 cap) → user-approved bounded r3 + two closure P1 fixes;
                 final P0=0/P1=0
C-256:           verified
residuals:       dynamic-task D7 parity, input-formal binding edge, legacy_expression_mapping,
                 procedural_layout metadata, mixed X+signal, complexity, fingerprint corpus,
                 partial coverage, recursion T16
final addendum:  READY P0=0/P1=0/P2=0 (docs-only boundary)
                 docs/validation/reviews/2026-12-20_95a25087_final_addendum.md
next:            PLAN current P215.5; P215.4 parent <已完成>
```
