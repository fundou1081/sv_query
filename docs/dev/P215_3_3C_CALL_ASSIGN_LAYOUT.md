# P215.3.3c — call-assign destination layout authority

> **Status**: closed. Final frozen full gate 4158/0 (126 deselected, 35
> subtests); C-247 verified; independent closure review READY WITH CAVEATS
> P0=0/P1=0/P2=1 (planned docs-only closure) at target `8b4a1056`. Design
> revision r2 was implemented by a DevEco worker in isolated branch commits
> `452f6f96` (implementation), `fd904820` (WIP P2 fixes) and `c948d3d3` (card
> claim-contract wording), now merged to main at `c948d3d3`; final closure
> bookkeeping is committed at the docs-only closure revision. The independent
> pre-implementation design review is archived at
> `docs/validation/reviews/2026-12-16_4015c4e1_design.md` (scheduler copy; the
> original worker report is `/tmp/p215_3_3c_design_review.md`).
> **Design review verdict**: READY WITH CAVEATS, P0=0 / P1=0 / P2=9 at target
> HEAD `4015c4e1`. The implementation gate is open after the nine P2
> clarifications below are incorporated; this card revision does not close the
> item and does not replace WIP or frozen-tree review.
> **Profile**: arch_update.
> **Precondition**: P215.3.3a and P215.3.3b completed.
> **Baseline**: cache 5.15 / graph semantics 72; canonical gate 4135/0 / 126 deselected / 35 subtests (P215.3.3b final frozen gate).
> **Scope**: the destination node (and its declaration layout) of a continuous
> `assign` whose RHS is a user function/task call, including a call nested in a
> binary RHS expression. One shared destination identity/layout authority built
> on the existing layout resolver, with canonical module-relative LHS identity
> and explicit unknown.
> **Non-goals**: port declaration layout and port node/edge agreement
> (P215.3.3d); always/function/struct element-aware layout, function return
> type, task output-argument layout, selected/element identity, invocation-side
> generate-scope naming and function-definition-inside-generate expansion
> (P215.3.2e); multi-target concat LHS layout (registered residual); query
> fallback removal (P215.4); snapshot v2 (P215.5); deleting legacy producers
> (P215.3.2f/g).

## Implementation and WIP review outcome

```text
implementation commit: 452f6f96 (worker branch worker/p215-3-3c-impl)
WIP P2 fix:            fd904820; card wording c948d3d3
WIP review:            READY WITH CAVEATS P0=0/P1=0/P2=3 at 452f6f96
                       artifact docs/validation/reviews/2026-12-16_452f6f96_wip.md
WIP delta re-review:   READY WITH CAVEATS P0=0/P1=0/P2=1 at fd904820; the
                       remaining card claim-contract wording was fixed by
                       c948d3d3; artifact
                       docs/validation/reviews/2026-12-16_fd904820_wip_rereview.md
cache/graph:           cache 5.16 / graph semantics 73; snapshot 1.0 unchanged
graph fingerprint:     PASS (2ed313513764) — call-assign shapes not in
                       golden_mini; no baseline refresh justified
tests:                 22 new P215.3.3c tests; existing P215.3.3b file has 25
                       tests (adapted call-placeholder + undeclared-LHS control)
final gate:            PASS (4158/0, 126 deselected, 35 subtests; log sha256
                       31a41268…); C-247 verified
```

## Final closure outcome

```text
final frozen full gate:  4158 passed / 0 failed / 126 deselected / 35 subtests
                         /tmp/gate_p215_3_3c_final1.log sha256 31a41268…
final-tree diff:         c06f79ae..8b4a1056 sha256 1ab6f22a…
code/test/tool diff:     1fda363e… (unchanged by docs-only closure)
closure review:          READY WITH CAVEATS P0=0/P1=0/P2=1 (planned docs-only)
                         artifact docs/validation/reviews/2026-12-16_8b4a1056_closure.md
                         sha256 5e54168f…; target 8b4a1056
claim:                   C-247 verified
post-closure:            C-247 promoted, plan revision 12/current P215.3.3d,
                         index/testing/current-todo/card closure bookkeeping;
                         final docs-only addendum review READY WITH CAVEATS
                         P0=0/P1=0/P2=1 at 5d8d03a0 (artifact
                         docs/validation/reviews/2026-12-16_5d8d03a0_final_addendum.md),
                         stale CURRENT_TODO cache baseline label fixed docs-only
```

## Design review outcome

```text
review artifact:  docs/validation/reviews/2026-12-16_4015c4e1_design.md
                  (worker original: /tmp/p215_3_3c_design_review.md)
target HEAD:      4015c4e1
verdict:          READY WITH CAVEATS, P0=0 / P1=0 / P2=9
design gate:      OPEN for implementation after this P2 revision; no replan or
                  item split. WIP review and final frozen-tree review remain
                  mandatory.
incorporated:     P2-1 identity path + module-relative normalization;
                  P2-2 claimed/not-claimed helper contract + per-handler
                  placeholders; P2-3 multi-ref synthetic node preservation;
                  P2-4 structural parent-path ownership; P2-5 invocation-side
                  folded-identity residual; P2-6 additional whole-destination
                  rows + concrete C-MISSING; P2-7 extraction/final selected
                  semantics; P2-8 stale snapshot/cache invalidation detail;
                  P2-9 function-in-generate residual registration.
```

## Task card

```text
id / profile:        P215.3.3c / arch_update
iteration:           design revision r2; implementation rounds: initial + WIP P2 fix (DevEco workers)
input / requirement: for `assign dst = user_call(...)` and a call nested in a
                     binary RHS, the destination node must use the same
                     canonical LHS identity path and semantic declaration layout
                     source as normal assign; an unresolved whole declaration
                     must be explicit unknown, never (1,0), syntax width, or a
                     name-derived value.
observed / current:  _handle_call_assign resolves the LHS with
                     h.get_signal(raw_lhs) without genvar context and creates a
                     width-None placeholder instead of consulting the shared
                     resolver. _handle_binary_invocation_assign creates no
                     destination at all. function_extractor / subroutine_expander
                     create missing call-site destination/intermediate nodes with
                     width (1,0). For a generate-local call-assign the node id
                     can fold to top.y while the attached DriverRef dst_ref is
                     already top.g[0].y (7,0). BitSelectHandler repairs some
                     module-body nodes later, but it is not extraction-time
                     authority and does not repair folded names.
expected / target:   one canonical destination identity path (same as normal
                     assign: parse_assign / get_signal(genvar_ctx), producing a
                     module-relative name) and one whole-declaration helper used
                     by 5b/5c (with 5d unchanged as the parity reference). The
                     helper returns claimed/not_claimed: a claimed whole
                     non-port declaration resolves canonical id AND layout
                     (width/signed), creates a missing node, and repairs an
                     existing None or legacy (1,0) node without overwriting
                     known data. Whole unknown -> None/None. Non-claimed
                     selected/element/port/multi-ref shapes preserve their
                     current per-handler placeholders; function-side creators
                     must not upgrade them.
acceptance fixture:  C-WHOLE / C-SIGNED / C-NET / C-IFACE / C-HIER /
                     C-GENERATE-MODFUNC / C-GENERATE-GENFUNC / C-SIGNED-GEN /
                     C-STRUCT-MULTIDIM / C-BININV / C-UNKNOWN / C-MISSING /
                     C-SELECTED / C-ELEMENT / C-PORT / C-CONCAT /
                     C-ALWAYS-TASK / C-FUNC-RETURN / C-DRIVERREF /
                     C-CACHE / K-KNOWN rows below.
baseline gate:       P215.3.3b frozen full gate 4135/0/126 deselected/35
                     subtests (process-2026-12-15.9); no full gate is run for
                     this design-only phase.
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    normal-assign identity path (`parse_assign` /
                     `get_signal(genvar_ctx)` -> module-relative name) +
                     `layout_resolver.signal_layout` (backed by
                     `get_signal_symbols` and `_symbol_layout`) + P215.3.3b
                     `repair_known_layout`. One whole-declaration helper for
                     5b/5c; 5d remains the parity reference. No second
                     declaration map, no name/width heuristic.
review artifact:     READY WITH CAVEATS P0=0/P1=0/P2=9 at 4015c4e1
                     (docs/validation/reviews/2026-12-16_4015c4e1_design.md).
```

## Canonical destination identity and normalization (P2-1/P2-4)

```text
One identity path:
  5b and 5c must use the same LHS identity path as normal assign 5d:
  `parse_assign(assign, genvar_ctx)` -> `get_signal(lhs, genvar_ctx)`.
  `ScopeContext` / `resolve_expr` remains the DriverRef and `_single_lhs_ref`
  path used by `_attach_driver_contract`; it is not a third destination
  identity producer. The destination helper consumes the module-relative name
  produced by `parse_assign` / `get_signal(genvar_ctx)`.

Name form:
  The identity path returns a **module-relative canonical id**: `y`,
  `g[0].y`, `u_if.q`, `u.b`, `y[3:0]`. It never includes the module name.
  Do not pass a full `top.*` id into node creation or expression-tree storage.

Prefix applied exactly once:
  - node id: `f"{module_name}.{lhs_relative}"` (one prefix)
  - `handle_invocation`: receives `lhs_relative`; `_create_invocation_edges`
    normalizes with `scope.relative_name` and prefixes once when creating
    function-side nodes
  - `store_expr_tree`: receives `lhs_relative`; `expr_tree_builder` applies
    `f"{module_name}.{lhs_name}"` once for the `expr_trees` key
  - function-side create-if-absent id builders prefix once
  Assertions must include a generate-local call-assign with `expr_trees` key
  `top.g[0].y` and node id `top.g[0].y`, and must reject `top.top.*`.

Module prefix and ScopeContext parity:
  If an implementation chooses `ScopeContext`/`RefMeta` identity instead of
  the 5d `parse_assign` path, it must first prove parity for module-body,
  generate-local, interface-member and hierarchical/nested-instance names, and
  must still return a module-relative id. This card chooses `parse_assign` /
  `get_signal(genvar_ctx)` as the default and requires no third identity path.

Structural parents:
  For a single-ref dotted destination, the identity helper creates missing
  structural parent paths exactly like normal assign
  (`assign_extractor.py:590-605`): `g[0].y` creates `top.g[0]`; `u_if.q`
  creates/uses `top.u_if`; `u.b` creates `top.u`. Parents are structural
  `PORT_IN` nodes with width None and are not declaration-layout claims.
  Tests assert the parent exists and edges target the leaf, not only that the
  leaf exists.
```

## Semantic Rule Card

```text
State axes:
  assign shape       = direct user CallExpression (dispatch 5b) |
                       binary containing InvocationExpression (5c) |
                       call nested under another operator (5d, usually
                       unexpanded) | system cast (not a user call) |
                       multi-target concat LHS
  destination shape  = whole variable | whole net | whole interface member |
                       whole packed struct/multidim | range/bit select |
                       unpacked/packed element | multi-ref concat | port |
                       structural/implicit | absent/cross-instance declaration
  lexical scope      = module body | generate block/array | interface member |
                       nested module instance
  identity state     = canonical module-relative ref id | folded basename |
                       missing/ambiguous symbol
  declaration state  = known width/signed | explicit unknown (None) |
                       legacy (1,0) placeholder | absent symbol |
                       existing known width already populated
  existing node      = absent | None placeholder | (1,0) placeholder |
                       known non-port | is_port node
  producer           = continuous-assign destination owner | generic
                       function/invocation node creator | post-hoc
                       BitSelectHandler repair | graph element repair
  destination role   = final assign LHS | function-return intermediate |
                       argument-summary intermediate | task output argument |
                       class receiver member
  handler placeholder= 5b/5c call placeholder (None for non-claimed
                       selected/element) | 5d legacy selected placeholder (1,0) |
                       multi-ref synthetic node (None; preserved)

Unique declaration fact source:
  width/signed/packed dimensions come only from the cached
  `semantic/exprs_drivers.get_signal_symbols` map through
  `semantic/layout_resolver.signal_layout` (`_symbol_type` + `_type_layout`
  in `semantic/scope_resolver.py`). `get_signal_symbols` exposes short names
  only for module-body declarations; generate locals are reachable only by
  full/module-relative hierarchical path (`g[0].y`). A folded `y` cannot
  resolve a generate-local declaration; that is a missing fact, not a reason
  to invent (1,0).

Claim contract of the whole-declaration helper:
  claimed=True:
    exactly one LHS ref, no select/element, not a port, not multi-ref, and the
    canonical module-relative name is used for `signal_layout`. A missing
    symbol or unresolved type still returns claimed=True with width/signed
    None (explicit unknown), because the destination shape is a whole
    declaration and the fact is "unknown", not "not a declaration".
  claimed=False:
    selected/range/bit, unpacked/packed element, dynamic select, port,
    multi-ref/concat, or a destination whose identity cannot be represented as
    one declaration. The helper writes no declaration layout and returns a
    bare claimed/not-claimed boolean; the caller preserves its own current
    placeholder policy below (the implementation deliberately does not thread
    a reason enum).

Per-handler placeholder policy (do not unify sentinels):
  5b/5c selected/element: the call handler ensures/retains a width/signed None
      placeholder before invocation expansion. If legacy function-side code
      would otherwise create (1,0), it must not upgrade the existing call
      placeholder. Target extraction-time call placeholder is None.
  5d selected/element: 5d keeps its existing `_declared_layout` legacy (1,0)
      placeholder. 3.3c does not change or unify 5d.
  multi-ref/concat: 5b preserves the current synthetic node name
      (`top.{y0, y1}`) with width None and its current edges until P215.3.2e.
      The helper does not claim it; function-side creators must not replace
      the synthetic node or change its width to (1,0).
  port: existing port node is preserved; helper never creates/repairs is_port.
  cross-instance/absent: leaf may be created/retained as None by the current
      path; no declaration layout claim; final instance/connection repair is a
      different owner (P215.3.2e/P215.3.3a boundary).

Decision table:
  single whole non-port declaration, canonical symbol found, type resolves:
      claimed=True; node id = module-relative canonical name; width = resolver
      width; signed = resolver signed -> create if absent, else repair known
  single whole non-port declaration, symbol absent or type unresolved
  (real/string/unsupported):
      claimed=True; width = None, signed = None -> create width/signed None if
      absent; do not substitute (1,0), syntax width, or generated width
  whole net destination:
      same table as whole variable; net path already supplies a known node in
      the baseline; helper must be idempotent and preserve it
  whole interface-port member:
      same table using the interface-member key (`u_if.q`) from the shared
      map; parent `top.u_if` is structural; no port-node repair
  whole packed struct/multidim:
      resolver flattened width (e.g. 11/15 bits) is authoritative; baseline
      var/net creation may already supply it; helper preserves it
  generate-local whole:
      canonical id `g[0].y` before lookup; parent `top.g[0]` created; missing
      symbol -> explicit None; never folded top.y
  signed generate-local:
      parity control; resolver signedness True must survive; no new claim if
      the baseline already produced it
  hierarchical/nested-instance whole (`u.b`):
      parent map for the current module may not contain `u.b`; extraction-time
      result is None/None, not (1,0). Final instance/connection repair is not
      a 3.3c claim (registered boundary).
  binary RHS containing a call:
      same destination table; 5c ensures the destination (claimed whole or
      non-claimed None placeholder) before invocation expansion
  function definition not found / not expandable:
      destination layout authority is still the declaration; missing
      expansion edges are a P215.3.2e residual
  function-return node and argument-summary nodes:
      sources/intermediates, not the call-assign destination; their (1,0)
      placeholders remain P215.3.2e and must not be changed by 3.3c
  task output argument / always/function call destination:
      P215.3.2e owns that layout producer; 3.3c does not change it
  existing known node + resolver returns unknown:
      preserve known width/signed (unknown never overwrites known)
  existing None or legacy (1,0) non-port node + resolver returns known:
      repair to the known width/signed (P215.3.3b precedence)
  existing (0,0) non-port node:
      canonical scalar known, not a placeholder -> preserve
  existing is_port node:
      generic repair refuses it (P215.3.3d)

Existing-node precedence (reuse `repair_known_layout`, no new copy):
  resolved known width + absent node          -> create known
  resolved known width + existing None/(1,0)  -> write known
  resolved known width + existing known       -> preserve existing known
  resolved unknown + any existing             -> do not write width/signed
  signed known + existing signed None         -> fill signed
  signed unknown + existing known             -> preserve existing signed
  is_port=True                                -> refuse generic repair

Unknown propagation:
  None is the P215.1/P215.3.3b explicit unknown sentinel, not a 1-bit value.
  Whole declaration unresolved -> destination node and its DriverRef remain
  width/signed None; query driver/bit claims already return explicit unknown
  under the P215.3.3b guard. No new fallback, no (1,0), no name-derived value.
  Non-claimed shapes keep their handler-specific placeholders (5b/5c None for
  selected/element, 5d (1,0), concat synthetic None); they are not silently
  upgraded to verified layout. Invocation-side argument/function-return folded
  identities are a separate P215.3.2e residual and are not evidence against the
  destination identity/layout claim.

Negative-space controls:
  known module-body whole destination remains value-for-value unchanged;
  port destination remains a port node and is not repaired;
  real/string/unknown whole destination remains None/None;
  selected/element call destination is not claimed as a whole declaration;
  concat/multi-target call destination is not claimed and its synthetic node
  width/edges are preserved;
  always/task/function-return intermediates keep their existing owner;
  a known node is not overwritten by an unknown resolver result;
  a generate-local call destination must not appear as a folded top.<name>
  node when the semantic path is g[0].<name>;
  a hierarchical destination must not gain a top.top prefix or a duplicate
  expression-tree key.

Forbidden:
  no `h.get_signal(raw_lhs)` without genvar/scope context for the 5b/5c
  destination; no `width or (1,0)`; no syntax/default width; no basename
  prefix/suffix repair; no second layout map or third identity path; no
  per-caller layout special-case; no golden refresh/skip to hide a changed
  node id or width; no port or selected/element takeover; no query fallback
  deletion; no upgrade of the 5b/5c None placeholder by function-side
  creators.
```

## Variant matrix

`Current at baseline` distinguishes extraction-time state (where destination
authority matters) from final-graph state (after `BitSelectHandler` / instance
repair). Baseline probes used the worktree source
(`PYTHONPATH=/tmp/svq_p215_3_3c_design/src`) with `DriverExtractor.extract()`
and `UnifiedTracer`.

| # | Input / probe | Current at baseline | Target |
|---|---|---|---|
| C-WHOLE | `logic [7:0] y; assign y = f(a);` module body | var pass pre-creates `top.y` `(7,0)`; call handler does not own the authority | call handler uses the shared helper idempotently; same `(7,0)`, signed correct; no double creation |
| C-SIGNED | `logic signed [7:0] y; assign y = f(a);` | same as C-WHOLE; call handler has no signed authority of its own | `(7,0)`, signed `True` from resolver |
| C-NET | `wire [7:0] y; assign y = f(a);` | net path pre-creates `top.y` `(7,0)`, signed False | unchanged known value; helper idempotent; no syntax width |
| C-IFACE | `interface ifc; logic [7:0] p,q; ... assign u_if.q = f(a);` | extraction `top.u_if.q` `None`; parent `top.u_if` port node exists; DriverRef `dst_ref` None | claimed whole interface member `u_if.q` `(7,0)`, signed False; parent/edge assertions; no port-node repair |
| C-HIER | nested instance `assign u.b = f(a);` where `u.b` is not in the parent module map | extraction authority `signal_layout(u.b)` `None/None`; the node `top.u.b` may already exist and a later per-instance declaration/var pass repairs it to `(7,0)`; DriverRef `None` | 3.3c authority creates/retains canonical `top.u.b` with `None/None`; parent `top.u` structural; any later per-instance repair is **not** a 3.3c claim and may make the final node known |
| C-GENERATE-MODFUNC | generate-local `logic [7:0] y; assign y = f(a);` with module-level `f` | unsigned fixture: node `top.y` `None`; DriverRef `dst_ref` `top.g[0].y` `(7,0)`; edges target `top.y` | destination `top.g[0].y` `(7,0)`; parent `top.g[0]`; no folded `top.y`; DriverRef/node agree; invocation-side folded argument identities are a P215.3.2e residual |
| C-GENERATE-GENFUNC | same, but `f` declared inside the generate block | node `top.y` `None`; no invocation edges because function lookup is module-only | destination `top.g[0].y` `(7,0)`; absent invocation edge is a P215.3.2e residual (not desired behavior) |
| C-SIGNED-GEN | generate-local `logic signed [7:0] y; assign y=f(a);` | probe produced canonical `top.g[0].y` `(7,0)` signed True | parity control: preserve canonical id and signed True; no regression to folded/None |
| C-STRUCT-MULTIDIM | whole packed struct (`pkt_t y`) or `logic [1:0][7:0] y` call destination | var/net creation already resolves `(11,0)` / `(15,0)` | unchanged known flattened width; helper preserves; no element claim |
| C-BININV | generate-local `assign y = a & f(a);` | 5c creates no destination; function-side creators yield folded `(1,0)`/None | same shared destination helper as 5b; canonical `top.g[0].y` known layout; parent/edge assertions |
| C-UNKNOWN | `real y; assign y = f(a);` | `top.y` `None/None` | unchanged `None/None`; never `(1,0)` |
| C-MISSING | cross-instance **port** member `sub(output logic [7:0] b); ... assign u.b = f(a);` (`u.b` is a port, excluded from the shared declaration map) | extraction `top.u.b` `None/None`; final graph repaired by instance/connection pass | 3.3c authority remains `None/None`; no `(1,0)`; port layout/node/edge agreement is P215.3.3d and the later repair is not a 3.3c claim |
| C-SELECTED | `logic [7:0] y; assign y[3:0] = f(a);` | call handler does not own a whole layout; extraction selected node may be `(1,0)` via function-side fallback or `None` if pre-created; final graph `top.y[3:0]` `(3,0)` via post-hoc repair | 5b/5c extraction-time selected placeholder is `None`; 5d remains `(1,0)`; final graph is a negative control unchanged by 3.3c, not a new claim |
| C-ELEMENT | unpacked/packed element or dynamic select destination | existing P215.3.2e placeholder/coarse behavior | not resolved here; 5b/5c None, 5d legacy; no new declaration-width claim |
| C-PORT | `output logic [7:0] out; assign out = f(a);` | port node `top.out` `(7,0)`, `is_port=True` pre-created | port node preserved; generic repair refuses `is_port`; P215.3.3d owns agreement |
| C-CONCAT | `assign {y0, y1} = f(a);` | synthetic `top.{y0, y1}` node `None`; current edges target it | preserve synthetic name, width None and edges unchanged until P215.3.2e; no declaration claim |
| C-ALWAYS-TASK | `always_comb t(a,y);` / task output argument | function_extractor creates output destination with `(1,0)`; P215.3.2e owns this path | unchanged by 3.3c; 5b/5c precreation must not leak into always/task behavior |
| C-FUNC-RETURN | `top.f` function-return intermediate node | `(1,0)` placeholder | not the assign destination; remains P215.3.2e function layout |
| C-DRIVERREF | resolved edge on a call-assign | `DriverRef.dst_ref` already uses canonical `ScopeContext` and known layout while the node id/width can differ | node id, node layout and `DriverRef.dst_ref` agree for whole declarations |
| C-CACHE | stale 5.15 cache/build identity; two builds; fingerprint | old graph shape can hydrate under 5.15 | stale 5.15 cache rejected by the 5.16/graph-73 build identity; two builds identical; fingerprint measured |
| K-KNOWN | existing known vector/scalar/signed/generate/interface/packed-struct/array tests | known values | value-for-value unchanged (negative controls) |

Executable fixture requirements:

- C-WHOLE/C-SIGNED/C-NET: assert extraction-time `DriverExtractor.extract()`
  widths, not only the final graph after `BitSelectHandler`.
- C-IFACE: assert the member node and parent `top.u_if`; assert no port-node
  repair.
- C-HIER/C-MISSING: split the two facts. Assert the 3.3c **authority**
  (`signal_layout` -> `None/None`; predicate claims the whole shape) and the
  canonical `top.u.b` node creation plus parent `top.u`. Treat any later
  per-instance declaration/var repair (e.g. `top.u.b` -> `(7,0)`) as a
  downstream owner, never as a 3.3c claim. C-MISSING is the cross-instance
  **port-member** boundary (`sub(output logic [7:0] b)`): the member is
  excluded from the shared map, so the authority stays `None/None`; port
  layout/agreement is P215.3.3d. There is no separate "absent data member"
  fixture: an internal data member resolves to `None/None` at authority time
  and is then repaired by the same per-instance pass, so it is not a
  distinct 3.3c outcome.
- C-GENERATE-MODFUNC: assert `top.g[0].y` exists, `top.g[0]` parent exists,
  edges target the canonical leaf, `top.y` does not exist, and `expr_trees`
  has key `top.g[0].y` (no `top.top.*`). This row fails on the current tree.
- C-GENERATE-GENFUNC: assert destination identity/layout only; separately
  record the absent invocation edge as a P215.3.2e residual.
- C-SIGNED-GEN: assert signed True and canonical id.
- C-STRUCT-MULTIDIM/C-NET: negative controls for already-known whole layouts.
- C-BININV: use a generate-local or otherwise not-precreated destination so
  5c is load-bearing.
- C-UNKNOWN/C-MISSING: assert `width is None` and `signed is None`; no `(1,0)`.
- C-SELECTED/C-ELEMENT/C-CONCAT/C-PORT: extraction-time boundary assertions
  for the per-handler placeholder policy; final graph negative controls.
- C-ALWAYS-TASK/C-FUNC-RETURN: assert unchanged ownership/placeholder.
- K-KNOWN: reuse P215.3.3a/P215.3.3b known-layout tests as negative controls.

## Consumer inventory

```text
authoritative layout:      semantic/layout_resolver.py
                           signal_layout -> cached get_signal_symbols ->
                           scope_resolver._symbol_layout/_symbol_type
                           (width None => signed None); repair_known_layout
                           precedence; no second declaration map
declaration key source:    semantic/exprs_drivers.py
                           get_signal_symbols / _signal_lookup_keys: short
                           names only for module-body declarations; generate
                           locals require full/module-relative hierarchical key
canonical identity:        same path as 5d: parse_assign(assign, genvar_ctx)
                           -> get_signal(lhs, genvar_ctx); yields a
                           module-relative id; ScopeContext remains the
                           DriverRef/_single_lhs_ref path, not a third
                           destination identity producer
assign dispatcher:         extractors/assign_extractor.py:create_assign_edges
                           5a concat -> 5b call -> 5c binary invocation -> 5d
                           normal (short-circuit order; must not change)
call destination:          extractors/assign_extractor.py:_handle_call_assign
                           currently `h.get_signal(raw_lhs)` without genvar
                           context and a width-None placeholder; target is the
                           same identity path as 5d plus the whole-declaration
                           helper; non-claimed selected/element keeps None
binary destination:        extractors/assign_extractor.py:
                           _handle_binary_invocation_assign currently creates
                           no destination; target is the same identity path +
                           claimed/None placeholder before invocation expansion
normal destination:        extractors/assign_extractor.py:
                           _prepare_lhs_and_dst + _declared_layout; parity
                           reference and unchanged owner of 5d legacy selected
                           (1,0); structural parent creation at 590-605
invocation expander:       extractors/function_extractor.py
                           _create_invocation_edges: function-return node,
                           _ensure_summary_node, argument mapping, output
                           parameter and class receiver nodes currently create
                           missing nodes with width (1,0); for call-assign they
                           must not upgrade the 5b/5c placeholder; they remain
                           the P215.3.2e owners for always/task/function paths
subroutine expansion:      builder/subroutine_expander.py:140-153,
                           213-226 creates function-return intermediate nodes
                           with width (1,0); not the assign destination
driver contract:           extractors/assign_extractor.py:
                           _attach_driver_contract + _single_lhs_ref +
                           DriverRef.from_meta; already canonical for the
                           probes (top.g[0].y), exposing node/DriverRef
                           divergence; not used as the destination identity
                           path
post-hoc node repair:      bit_select_handler.py:80-98 repairs existing
                           module-body declaration nodes via signal_layout +
                           repair_known_layout; it cannot repair a folded
                           generate call node and is not extraction-time
                           authority; final selected call node can become (3,0)
element repair:            graph_builder.py:_fix_array_element_widths remains
                           P215.3.2e; no element claim here
ports:                     P215.3.3d owns port declaration layout,
                           connection/port agreement and port bit-select
                           backfill; 3.3c must not repair is_port nodes
query/verification:        query/verification.py P215.3.3b width-None guard;
                           known call destinations remain claimable, unknown
                           ones remain unknown; no query fallback deletion
cache/snapshot/build:      cache/ast_cache.py CACHE_VERSION;
                           cache/build_identity.py GRAPH_SEMANTICS_VERSION;
                           snapshot_manager.py SNAPSHOT_VERSION; build
                           identity tests and graph fingerprint measurement
tests:                     sim/tests/unit/test_p215_3_3b_explicit_unknown.py
                           (call placeholder test must be adapted), new
                           test_p215_3_3c_call_assign_layout.py, existing
                           test_function_expression.py / function_task_truth /
                           P215.2 driver-contract and P215.3.3a/b controls
contracts:                 CACHE_CONTRACT, PLAN, CURRENT_TODO, CLAIMS,
                           P215_3_3A_LAYOUT_RESOLVER, P215_3_3B_EXPLICIT_UNKNOWN,
                           P215_3_2_COVERAGE, P215_4_QUERY_PROVENANCE
```

## Root-cause findings (read-only analysis)

1. **The call path bypasses the canonical LHS path used by normal assign.**
   `_handle_call_assign` (`extractors/assign_extractor.py:459-486`) calls
   `h.get_signal(raw_lhs)` without `genvar_ctx`; normal assign reaches the LHS
   through `parse_assign(assign, genvar_ctx)` in `_prepare_lhs_and_dst`
   (`assign_extractor.py:574-630`). In a generate block this can fold
   `g[0].y` to `y`.
2. **The call path does not consult the shared declaration layout source.**
   It creates a width-None placeholder (`assign_extractor.py:465-480`) and never
   calls `signal_layout`/`repair_known_layout`. Module-body whole variables are
   often pre-created by `create_var_nodes`, masking the missing call-path
   authority; generate-local or otherwise un-precreated destinations retain
   the placeholder.
3. **The binary-invocation path creates no destination at all.**
   `_handle_binary_invocation_assign` (`assign_extractor.py:490-514`) passes
   `lhs_name` to function expansion; the destination node is then created, if
   absent, by generic function-side code with `(1,0)`.
4. **Function-side node creation is generic, not declaration-aware.**
   `_ensure_summary_node` (`function_extractor.py:761-773`), function-return and
   destination creation (`function_extractor.py:951-970`), argument mapping
   (`:999-1020`), output-parameter mapping (`:1148-1172`), class receiver
   members (`:1209-1216`, `:1261-1268`), and `subroutine_expander.py:140-153,
   213-226` all create missing nodes as `(1,0)`. They must not upgrade a
   call-assign placeholder that 5b/5c already created.
5. **Post-hoc repair is not authority.** `BitSelectHandler._extract_all_widths`
   (`bit_select_handler.py:80-98`) repairs existing module-body declarations at
   the end of the pipeline, after `target_cutover`; it does not repair a folded
   `top.y` that has no declaration key. A selected call destination can look
   known in the final graph only because of this later pass.
6. **The graph already contains a better fact than the node.**
   `_attach_driver_contract`/`_single_lhs_ref` resolve the LHS through
   `ScopeContext`; the probe shows `dst_ref = top.g[0].y (7,0)` while the linked
   node is `top.y None`. The divergence is reproducible and is the core defect
   this slice must remove.
7. **Invocation-side generate scope remains folded.** `_handle_call_assign`
   passes `{}` as ctx to `handle_invocation`, and invocation argument extraction
   calls `h.get_signal` without scope context; argument/function-side source
   names can remain folded. That is a P215.3.2e residual, not a destination
   claim.

## Shared mechanism decision

- **Identity first, layout second, one each.**
  - Identity: 5b/5c use the normal-assign path
    `parse_assign(assign, genvar_ctx)` / `get_signal(lhs, genvar_ctx)` and
    keep the returned name module-relative. No third `RefMeta` identity path.
  - Layout: a single whole-declaration helper (in
    `extractors/assign_extractor.py`, naming fixed during implementation)
    calls `layout_resolver.signal_layout` on the module-relative canonical
    name and reuses `repair_known_layout`.
- **Claim contract.** The helper returns `claimed=True` only for a single
  whole non-port declaration (including a whole net/interface member/struct/
  multidim/generate-local). It returns `claimed=False` for selected/range/bit,
  element/dynamic, port, multi-ref/concat or otherwise non-single-declaration
  shapes. A claimed whole declaration with a missing symbol/type returns
  `claimed=True, width=None, signed=None`.
- **Per-handler placeholders are not unified.**
  - 5b/5c selected/element: ensure/retain `None` before invocation expansion;
    function-side create-if-absent must not replace it with `(1,0)`.
  - 5d selected/element: keep the existing `_declared_layout` `(1,0)`.
  - 5b multi-ref/concat: keep the current synthetic node name, width `None`
    and edges; do not route it through the declaration helper.
- **Prefix once.** The helper returns a module-relative id. Node id creation,
  `handle_invocation`, `store_expr_tree`/`build_expr_tree`, and function-side
  create-if-absent id builders each apply `module_name` exactly once. No full
  id is passed into node creation/expression storage.
- **Structural parents.** For a single-ref dotted destination, create missing
  parents exactly like normal assign (`g[0].y` -> `top.g[0]`, `u_if.q` ->
  `top.u_if`, `u.b` -> `top.u`). Parents are structural `PORT_IN` width None;
  they are not declaration-layout claims.
- **No function_extractor layout takeover.** Its generic `(1,0)` creators stay
  for always/task/function paths; call-assign destinations already have a
  placeholder or authoritative node. The helper does not move declaration
  layout into the invocation expander.
- **No hidden widening/reclassification.** Dispatch order concat -> call ->
  binary invocation -> normal is preserved. System casts, concat/multi-ref and
  selected/element remain explicit boundaries.
- The P215.3.3b `repair_known_layout` precedence is reused unchanged; no new
  unknown marker or sentinel.

## Version, snapshot, build identity and test plan

- Proposed implementation bump: `CACHE_VERSION` 5.15 -> **5.16** and
  `GRAPH_SEMANTICS_VERSION` 72 -> **73**. The change alters node ids and/or
  widths for call-assign destinations, so the old graph shape must not hydrate.
  Update `CACHE_CONTRACT` and build-identity tests in the implementation phase.
- `SNAPSHOT_VERSION` remains **1.0**. Stale 1.0 snapshots remain **loadable**
  by the snapshot version check; they are not P215.3.3c evidence and can carry
  folded call-assign node ids or placeholder widths. The invalidator for the
  graph shape is the cache/build-identity rejection (5.16 / graph 73), not the
  snapshot version. Re-saving stale snapshots remains **P215.5**.
- Cache/build-identity test detail: build a fixture under the baseline schema,
  assert the old 5.15 cache is rejected; assert `GRAPH_SEMANTICS_VERSION` is 73;
  build twice and assert deterministic node ids/widths; measure
  `check_graph_fingerprint` on the implementation tree. No unchanged-fingerprint
  claim is made in this design.
- Add `sim/tests/unit/test_p215_3_3c_call_assign_layout.py` with the matrix rows
  above, including extraction-time assertions for 5b and 5c, parent/edge
  assertions for canonical hierarchical destinations, `expr_trees` key checks,
  and per-handler placeholder controls. Reuse
  `test_p215_3_3b_explicit_unknown.py` for the explicit-unknown/no-(1,0)
  controls; adapt its mock `_handle_call_assign` test only if the helper now
  needs an adapter, and keep an undeclared-LHS case asserting None.
- Run targeted tests + affected regression + static gates in the intermediate
  implementation round; run one final frozen full gate before closure. No
  skip/xfail and no golden refresh without a mechanism explanation.
- New regressions must fail on the pre-change tree where they claim a fix
  (especially C-GENERATE-MODFUNC, C-GENERATE-GENFUNC destination, C-BININV,
  and the selected 5b/5c None policy).
- P2-9 external bookkeeping: the scheduler will register the
  function-definition-inside-generate invocation-expansion residual in
  `PLAN.md` / `P215_3_2_COVERAGE.md` under P215.3.2e before closure. This card
  records the owner but does not edit those files.

## Closure dependency

- Prerequisite: P215.3.3a shared resolver and P215.3.3b explicit unknown /
  repair precedence (both complete).
- This slice can close: whole non-port call-assign destination id + layout,
  canonical generate-local destination identity for the call path, binary
  invocation destination creation, whole net/interface-member/struct/multidim
  destination parity, explicit unknown propagation, and node/DriverRef
  agreement for those shapes.
- This slice cannot close: selected/element call destination layout, function
  return type/layout, always/function/task output layouts, invocation-side
  generate-scope folded argument/source identities, function definitions inside
  generate (invocation expansion), multi-target concat identity, port node/edge
  agreement, query fallback removal, snapshot v2.
- Downstream owners: P215.3.3d (port), P215.3.2e (selected/element, function
  return, always/task/function layout, invocation-side folded identity,
  function-in-generate expansion, concat/multi-ref identity),
  P215.3.2f/g (legacy producer deletion), P215.4 (query fallback),
  P215.5 (snapshot re-save).
- The P215.3.2e function-in-generate residual must be registered in
  PLAN/P215_3_2_COVERAGE by the scheduler (P2-9); it is not owned by this card.

## Design review requirement

This is a multi-consumer change with a new semantic axis (call-assign
destination identity + declaration layout) and new negative-space controls. The
pre-implementation design review has been completed (READY WITH CAVEATS
P0=0/P1=0/P2=9 at `4015c4e1`) and this r2 card incorporates the P2
clarifications. Implementation may start; no further design re-review is
required by the review verdict unless implementation discovers a new semantic
axis. A design review is not a WIP or closure review; WIP acceptance cannot
close this item, and final closure still requires an independent review of the
frozen code/test tree and the full canonical gate.

## Open questions / external follow-ups

1. **P2-9 registration.** The scheduler must add the function-definition-inside-
   generate invocation-expansion residual to PLAN/P215_3_2_COVERAGE under
   P215.3.2e before closure. No other design question blocks implementation.
2. **Selected 5b/5c placeholder policy is a deliberate change.** The card
   freezes extraction-time 5b/5c selected/element to `None`, while 5d keeps
   `(1,0)`. If the implementation finds a fixture where the legacy function-side
   creator has already materialized `(1,0)`, it must be adjusted to preserve the
   call placeholder, not unified with 5d. This is an implementation review
   point, not an open design blocker.
3. **Concat/multi-ref preservation is intentional.** The synthetic
   `top.{a, b}` node and edges stay as-is until P215.3.2e; 3.3c must not
   "clean it up" opportunistically.

## Explicitly registered residuals (not closed here)

- Selected/element/dynamic C-ELEMENT and C-SELECTED destination layout:
  P215.3.2e (5b/5c None; 5d legacy (1,0)).
- Function return node layout and function definitions inside generate:
  P215.3.2e (function-aware expansion/layout; scheduler registers in
  PLAN/P215_3_2_COVERAGE).
- Invocation-side generate-scope folded argument/source identity:
  P215.3.2e.
- Always/function/task output-argument destinations and class receiver members:
  P215.3.2e.
- Multi-target concat call destination and synthetic `{...}` node:
  P215.3.2e/concat owner; width None and current edges preserved.
- Cross-instance/nested-instance destination layout repair after extraction:
  instance/connection owner, not 3.3c.
- Port declaration/node/edge agreement: P215.3.3d.
- Query fallback removal and broader query semantics: P215.4.
- Stale 1.0 snapshot re-save and snapshot v2: P215.5.
- Legacy producer deletion: P215.3.2f/g.
