# P215.3.3a — shared layout resolver

> **Status**: implementation frozen; final canonical full gate PASS
> (4111/0, 126 deselected, 35 subtests; log `/tmp/gate_p215_3_3a_final1.log`,
> sha256 `2d408cd4…`); final closure review READY WITH CAVEATS P0=0/P1=0/P2=5
> (artifact [2026-12-16_f98df3f3_closure.md](../validation/reviews/2026-12-16_f98df3f3_closure.md),
> sha256 `c1a59ff1…`). Initial independent WIP
> review at bf45ab9b was NOT READY with P1-1 (net-initializer whole-multidim
> flat-bit fabrication); WIP re-audit at 1415e286 is READY WITH CAVEATS
> P0/P1=0 (P1-1 closed). Retrospective design review of the Rule Card is
> READY WITH CAVEATS P0/P1=0/P2=6. Remaining P2 items below are registered,
> not silently waived.
> **Profile**: arch_update.
> **Precondition**: `[前置: 无]`; pre-change gate 4102 / cache 5.13 / graph
> semantics 70. This slice moves to cache 5.14 / graph semantics 71.
> **Scope**: one shared declared-layout resolver for assign / wire_init / net node
> creation, including hierarchical generate names and interface-port members.
> **Non-goals**: P215.3.3b explicit unknown semantics, P215.3.3c call-assign dst
> layout, P215.3.2e always/function/struct/element-aware layout handoff,
> P215.3.2f/g fallback deletion, P215.4 query fallback removal.

## Task card

```text
id / profile:        P215.3.3a / arch_update
input / requirement: assign, wire_init and net declaration paths must resolve
                     declared width/signedness from one semantic layout source;
                     canonical hierarchical identity and interface-port members
                     must be represented, and multidimensional packed widths
                     must be flattened.
observed / current:  assign had its own _declared_layout cache/fallback chain
                     (get_signal_symbols -> get_variable_symbols);
                     wire_init used get_variable_symbols directly; net paths
                     used extract_data_width separately;
                     generate hierarchy names folded to basenames
                     (`g[0].b` -> `b`; `g0[0].a` -> `a`);
                     interface-port member layout was absent from the scope map;
                     multidim packed whole nodes kept the outer range (e.g.
                     (1,0) instead of (15,0)).
expected / target:   one shared layout resolver used by assign/wire_init/net;
                     semantic hierarchical paths retained as node ids;
                     interface-port member widths/signedness resolved;
                     packed multidimensional whole-signal width is flattened;
                     no silent width/signedness regression and no flat-bit
                     fabrication for whole multidim packed nodes until
                     element-aware identity (P215.3.2e).
acceptance fixture:  H-LHS / H-RHS / I-PORT / M-WHOLE / W-VAR / N-NET / N-INIT /
                     U-GEN / S-SIGNED / D-DUP rows below; targeted regression +
                     independent review.
baseline gate:       pre-change canonical gate (counts in docs/INDEX) / 0 failed
                     (process-2026-12-15.9).
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver` helper over the cached scope-aware
                     declaration map; canonical module-relative hierarchical name
                     from semantic symbol path; flattened packed width helper;
                     packed-dimension query for the legacy bridge guard.
review artifact:     initial WIP bf45ab9b NOT READY P1=1; WIP re-audit
                     1415e286 READY WITH CAVEATS P0/P1=0/P2=5; design retrospective
                     READY WITH CAVEATS P0/P1=0/P2=6; final closure f98df3f3
                     READY WITH CAVEATS P0/P1=0/P2=5.
```

## Semantic Rule Card

```text
State axes:
  scope          = module body | generate block/array | interface instance |
                   interface port member
  declaration    = variable | net | interface member
  packed shape   = scalar/vector | whole multidim packed | element/select
  producer       = resolved DriverRef | contractless net-initializer DRIVER

Unique declaration facts:
  declaration width/signed/packed_dims come from the scope-aware
  `semantic/exprs_drivers.get_signal_symbols` map through
  `semantic/layout_resolver` (one cached map per adapter/module).

Node identity:
  `get_signal` keeps the semantic symbol `hierarchicalPath` relative to the
  current module; it does not derive identity from a basename. Interface-port
  member keys come from the interface connection instance body.

State rows covered:
  module-body variable/net; active generate block/array; uninstantiated
  generate (explicitly skipped); interface instance (separate module); direct
  interface-port member (scope map); packed multidim whole signal (flat width);
  selected/element identity (legacy coarse until P215.3.2e).
State rows not claimed:
  ports (existing port nodes keep their port layout; port declaration layout
  owner is P215.3.3d, added 2026-12-16); unpacked-array elements,
  interface-port arrays/generate/nested members, and always/function/struct
  element layout remain P215.3.2e/P215.3.3b.

Unknown/missing propagation:
  `signal_layout` returns `(None, None)` when the declaration is unknown; assign
  still uses its historical `(1,0)` fallback and wire_init/net still use the
  explicit syntax-declaration fallback until P215.3.3b. The whole-multidim
  bridge guard is fail-open only for endpoints the shared map cannot resolve
  (registered residual, element/array state); it must not be treated as proof
  for unresolved declarations.

Shape rules:
  whole declared signal -> declared layout; multidim packed -> flattened width
  and packed_dims > 1; module-relative semantic hierarchy -> node id without
  losing generate indices; interface-port member -> `<port>.<member>` key from
  the interface connection instance body; element/select identity and
  always/function/struct layout remain P215.3.2e.

Forbidden:
  no prefix/suffix repair on folded basenames; no `get_variable_symbols`
  fallback copy in assign; no duplicate resolver per extractor; no first-`[`
  bit-slice extraction from canonical hierarchy text (only trailing selects);
  no expanding a whole multidim packed node into bit ids before P215.3.2e.
```

## Variant matrix

| # | Input / probe | Current at 4102 | Target |
|---|---|---|---|
| H-LHS | generate-for `g[0].b`, module-body `assign g[0].b = din;` | folded to `top.b`, width (1,0), signed None | node `top.g[0].b`, declared width/signed |
| H-RHS | `assign b = g0[0].a;` where `g0[0].a` is a generate local | RHS folded to `top.a`; false basename source | source `top.g0[0].a` with declared layout |
| I-PORT | `interface ifc; logic signed [7:0] p, q; ... module top(ifc u_if); assign u_if.q = u_if.p;` | names `top.u_if.*` correct, width (1,0), signed None | width (7,0), signed True for both members |
| M-WHOLE | `logic [1:0][7:0] p, q; assign q = p;` | whole node width (1,0) | flattened width (15,0) for p and q |
| W-VAR | `logic [1:0][7:0] p;` variable declaration path | wire_init resolves via separate variable-symbol path | wire_init uses the shared resolver |
| N-NET | `wire [1:0][7:0] p;` net declaration path | net path resolves separately | net path uses the shared resolver |
| N-INIT | `wire [1:0][7:0] w = p;` contractless net-init driver | guard missed missing-driver edges; flat bits fabricated | no flat-bit fabrication; shared layout fallback |
| U-GEN | uninstantiated generate declarations | map may include uninstantiated names | skip uninstantiated generate children |
| S-SIGNED | signed generate-local and interface-port members | signedness lost in affected hierarchy paths | declared signedness preserved |
| D-DUP | `_declared_layout` fallback to get_variable_symbols | duplicate lookup path remains | one shared lookup path; fallback deleted |

Boundaries: top-level already-known layouts must remain unchanged (negative
controls); always/procedural/function/struct element layout remains
P215.3.2e; unresolved declarations remain for P215.3.3b, not silently invented.

## Consumer inventory

```text
semantic declarations:    semantic/exprs_drivers.py (get_signal_symbols,
                         _collect_signal_symbols, interface-port members)
                         semantic/scope_resolver.py (_type_layout/_symbol_layout)
shared resolver:          semantic/layout_resolver.py (signal_symbols,
                         signal_symbol, signal_layout, signal_packed_dims)
extractor node creation:  extractors/assign_extractor.py (_declared_layout,
                         RHS/LHS nodes)
                         extractors/wire_init_extractor.py (create_var_nodes)
                         extractors/net_decl_extractor.py (top/generate nets
                         and initializer edges)
name resolution:          extractors/_common.py (HierarchicalValue path)
bit-slice formatting:     extractors/_common.py trailing_bit_slice; assign,
                         driver, and always bit-slice/source consumers
legacy bridge guard:      builder/passes/bit_expansion.py (resolved-driver and
                         shared-layout fallback for contractless net-init)
                         graph_builder.py supplies instance_paths to the guard
other h.get_signal users: always/function/net get canonical hierarchical names;
                         their layout ownership remains P215.3.2e
query consumer:           query/signal.py confidence still uses `[` text
                         checks; visible as P2-3, owned by P215.4/P215.3.2e
tests:                    test_p215_3_3_layout_authority.py,
                         test_p215_3_3a_layout_resolver.py, test_p215_3_2b,
                         cache/build identity and scanner claims
contracts:                CACHE_CONTRACT, PLAN, CURRENT_TODO, CLAIMS,
                         P215_3_2_COVERAGE, review artifacts
```

## Root-cause findings

1. Node creation did not share one semantic layout source; assign had a
   cache/fallback chain and wire_init used a separate variable-symbol map.
2. `get_signal` dropped the semantic hierarchical path for `HierarchicalValue`
   nodes, so generate names became basenames before node identity was built.
3. `get_signal_symbols` only covered module-body variables/nets and generate
   blocks; interface-port members needed explicit scope entries.
4. `_type_layout` returned the outer packed range for multidimensional packed
   declarations instead of the flattened bit width.

## Shared mechanism decision

- One module-level `layout_resolver` helper with a per-module cached
  `get_signal_symbols` view; assign/wire_init/net use it.
- Resolve `HierarchicalValue` ids by stripping the current module's
  hierarchical prefix from the semantic symbol path; do not rewrite interface
  port member names through the interface definition path.
- Extend the scope-aware declaration map with interface-port members from the
  port's interface instance body.
- Use the flattened bit-width layout for multidimensional packed types.
- Keep element/bit identity coarse until P215.3.2e; the legacy whole-multidim
  bridge guard uses resolved-driver metadata first and the shared layout map
  for contractless net-init edges.
- Preserve explicit fallback behavior until P215.3.3b; do not absorb 3.3b/c.

## Closure dependency

- P215.3.3b: explicit unknown when declaration layout cannot be resolved.
- P215.3.3c: call-assign destination layout authority.
- P215.3.2e: always/function/struct and element-aware identity; must take over
  the legacy whole-multidim guard and the net-initializer driver contract.
- P215.3.2f/g: delete fallback/legacy producers; bump snapshot/cache again.
- P215.4/P215.5: query fallback removal and snapshot v2; P2 residuals below.

## Registered residuals (not silently fixed here)

- R-P2-1 (WIP re-audit): unpacked-array-element net-init fallback still
  fabricates flat bit nodes in default mode (`wire [15:0] w = arr[0]` for
  `arr[0]` an unpacked-array element) because the endpoint is outside the whole
  declared-signal map and the guard fails open. Element/select identity is
  explicitly P215.3.2e; registered, not treated as proof.
- R-P2-2 (WIP re-audit): resolved-driver guard branch/full-mode coverage and
  duplicated whole-multidim predicate across drivers/endpoint compiler/cutover
  remain for P215.3.2e.
- The design review's retrospective state/producer gaps are recorded by the
  Rule Card and consumer inventory above; the design review was not
  pre-implementation and cannot be retroactively counted as such.

- Query confidence still treats any `[` in a node id as a bit select, so a
  canonical generate node such as `top.g[0].b` can report low confidence for a
  whole-bus driver. This is newly exposed by the naming fix; P215.4 typed-first
  query/P215.3.2e element identity owns it.
- Interface-port map covers direct `connection[0]` Variable/Net members;
  interface-port arrays, interface generate members, and nested interface
  members remain for P215.3.2e/P215.3.3b.
- `trailing_bit_slice` is a name-format parser for already-resolved canonical
  names (not RTL semantic inference). The scanner's current semantic-method
  rules do not flag this character-level parser; this is registered for the
  later typed select-provenance work (P215.3.2e/P215.3.2f).
- Fallback/error policy still differs by consumer (assign direct lookup,
  wire_init/net syntax fallback, legacy guard fallback); P215.3.3b/c own the
  explicit-unknown contract.
- Snapshot payload/node-id consumers are not re-versioned here; P215.5 owns
  snapshot v2 and the pre-5.13 expression-IR invalidation/re-save.
- Net-initializer driver contracts are still absent on edges; the P1 guard uses
  the shared layout map. P215.3.2e/P215.3.3c own the typed contract handoff.
