# P215.3.3b — explicit unknown for unresolved declaration layout

> **Status**: design card only — code not started; independent pre-implementation
> design review pending.
> **Profile**: arch_update.
> **Precondition**: P215.3.3a (completed); current cache 5.14 / graph semantics 71.
> **Scope**: remove silent declaration-layout fallbacks from the shared
> `layout_resolver` and its assign / wire_init / net node-creation consumers.
> Unknown layout becomes width/signedness `None`; node/edge creation must never
> invent `(1,0)`/syntax/default widths for an unresolved declaration.
> **Non-goals**: query fallback removal (P215.4), actual call-assign destination
> resolution (P215.3.3c), always/function/struct/element-aware layout and the
> legacy whole-multidim guard (P215.3.2e), ports, snapshot v2 (P215.5), cache
> fallback removal (P215.3.2f/g).

## Task card

```text
id / profile:        P215.3.3b / arch_update
input / requirement: when a declaration's semantic width/signed layout cannot
                     be resolved, node/edge layout must be explicit unknown
                     instead of a fabricated (1,0), syntax fallback, or default.
observed / current:  layout_resolver returns (None,None) for a missing symbol,
                     but signal_layout calls extract_data_width (whose
                     unresolved default is (0,0)); assign callers use
                     `width or (1,0)`; wire_init/net fall back to syntax or
                     generated-declaration widths; the generic signal-node
                     helper creates (1,0) unless the name contains '?'.
expected / target:   strict semantic type layout from the one shared resolver;
                     missing/unresolved layout -> width=None, signed=None;
                     assign / wire_init / net use that result verbatim; no
                     syntax/default fallback in those consumers; edge driver
                     refs carry width=None (explicit unknown) and no fabricated
                     node width remains.
acceptance fixture:  U-TYPE / U-IFACE-ARRAY / U-ASSIGN / U-WIREINIT / U-NET /
                     U-GENNET / U-HELPER / U-CALL / U-EDGE rows below, plus
                     known-layout negative controls.
baseline gate:       pre-change canonical gate (counts in docs/INDEX) / 0 failed
                     (process-2026-12-15.9).
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver.signal_layout` from strict semantic
                     `type_layout`/`_symbol_layout`; width None is the explicit
                     unknown sentinel (P215.1); consumer node creation uses the
                     resolver result directly.
review artifact:     design review pending (required before implementation).
```

## Semantic Rule Card

```text
State axes:
  scope          = module body | generate block/array | interface instance |
                   interface port member
  declaration    = variable | net | interface member
  type layout    = packed/known layout | non-packed/unknown layout | missing symbol
  producer       = resolved DriverRef | contractless net-initializer DRIVER
  node creation  = declaration node | reference node | structural path node

Decision table:
  symbol found, type layout resolves:
      width = type_layout.width; signed = type_layout.signed; packed_dims known
      -> node uses that width/signed; edge ref width/signed known
  symbol found, type layout unresolved (e.g. real/string):
      width = None; signed = None; packed_dims may be non-packed but width is
      unknown -> node width/signed None; edge ref width/signed None
  symbol absent:
      width = None; signed = None -> node width/signed None; edge ref width None
  known declaration, but selected/element reference:
      this slice does not resolve select layout; P215.3.2e owns element identity
  structural hierarchy path node (no declaration):
      no layout is claimed -> width/signed None (never (1,0))
  contractless net-initializer edge:
      node layout follows the same resolver result; edge remains contractless
      and is marked missing_driver by the binder (P215.3.2e/3.3c own contract)

Unknown propagation:
  width=None is the explicit unknown sentinel from P215.1, not COARSE and not a
  1-bit value. The shared resolver must not default to (0,0)/(1,0), and the
  assign/wire_init/net consumers must not substitute a syntax width. DriverRef
  width/signed already carry None when semantic resolution cannot establish
  them; tests assert node and edge agree. Query-claim handling for width-None
  nodes remains P215.4 (registered residual below), not silently claimed here.

Unique fact source:
  declaration width/signed/packed dimensions come only from the scope-aware
  `get_signal_symbols` map through `layout_resolver`; node identity remains the
  `get_signal` semantic hierarchical path.

Forbidden:
  no `width or (1,0)`, no `extract_data_width` default masking, no wire_init/net
  syntax-declaration fallback, no generated-declaration width fallback, no
  `get_variable_symbols` duplicate, no caller-specific guessing, no query
  fallback deletion in this slice.
```

## Variant matrix

| # | Input / probe | Current at baseline | Target |
|---|---|---|---|
| U-TYPE | `real r;` / `string s;` declarations | resolver via `extract_data_width` returns `(0,0)/False` (fabricated 1-bit) | node width `None`, signed `None`; no default |
| U-MISSING | resolver key absent, e.g. interface-port array member | caller materializes `(1,0)/None` | node width `None`, signed `None` |
| U-IFACE-ARRAY | `ifc u_if[2]; assign u_if[0].q = u_if[0].p;` | member nodes `(1,0)`, index/name folding residual | width/signed `None`; name identity still P215.3.2e |
| U-ASSIGN | assign LHS/RHS node with unresolved resolver result | `_declared_layout` result then `width or (1,0)` | use resolver result verbatim; `None` stays `None` |
| U-PARENT | assign hierarchy path parent `top.g[0]` (no declaration) | structural `(1,0)` placeholder | structural unknown width `None` |
| U-CALL | call-assign LHS not pre-created | `(1,0)` placeholder | placeholder `None`; actual layout authority P215.3.3c |
| U-WIREINIT | variable declaration whose shared lookup misses | falls back to `extract_data_width(var_decl)` | no syntax fallback; width/signed `None` |
| U-NET | top net declaration whose shared lookup misses | falls back to `extract_data_width(net_decl)` | no syntax fallback; width/signed `None` |
| U-GENNET | generate net whose shared lookup misses | falls back to `g_decl.width/signed` | no generated-declaration fallback; `None` |
| U-HELPER | generic new signal node from assign/net/alias path with unknown layout | `(1,0)` unless `'?'` in name | width/signed `None`; declaration authority may repair known layouts |
| U-EDGE | real source `top.r -> top.y` / interface array member edge | node `(0,0)`/`(1,0)`, DriverRef width `None`, edge precision BUS/COARSE | node and DriverRef both explicit unknown; query claim residual P215.4 |
| U-BRIDGE | whole-multidim guard on unknown packed dimensions | guard can fail open | remains P215.3.2e residual (R-P2-1); not claimed here |
| K-KNOWN | vector, scalar, signed, multidim packed, generate hierarchy, interface scalar, known net/variable widths | known widths | unchanged value-for-value (negative controls) |

Structural parent nodes and call-assign placeholders carry no declaration fact;
their target is `None`, not a fabricated width. They do not acquire layout
authority in this slice.

## Consumer inventory

```text
shared resolver:          semantic/layout_resolver.py
                          signal_layout -> strict semantic type layout
                          signal_packed_dims -> strict unknown when type missing
semantic traversal:       semantic/exprs_drivers.py (get_signal_symbols)
assign:                   extractors/assign_extractor.py
                          _declared_layout call sites; LHS/RHS node creation;
                          ternary RHS; call-assign placeholder; parent path nodes
wire_init:                extractors/wire_init_extractor.py create_var_nodes
                          remove syntax declaration fallback; use shared layout
net:                      extractors/net_decl_extractor.py create_net_decl_edges
                          top nets, generate nets, initializer source nodes;
                          remove extract_data_width/g_decl fallbacks;
                          _ensure_net_node repairs a missing/placeholder width
generic helper:           driver_extractor._ensure_signal_node / alias/net paths
                          unknown placeholder -> width None
edge contract:            ResolvedDriver / DriverRef width=None assertions;
                          no new endpoint writer; no precision rewrite here
query boundary:           query/verification.py claim handling for width-None
                          nodes remains P215.4 (registered residual)
other layout owners:      always/function/struct/element select = P215.3.2e;
                          ports remain on the existing port extraction contract;
                          call-assign resolution = P215.3.3c
tests:                    new P215.3.3b regression file; P215.3.3a/P215.3.3
                          authority tests as negative controls; cache/build
                          identity; graph/fingerprint and claim/doc tests
contracts:                CACHE_CONTRACT, PLAN, CURRENT_TODO, CLAIMS,
                          P215_3_3A_LAYOUT_RESOLVER, P215_3_2_COVERAGE
```

## Unknown propagation and query boundary

The graph contract exposes unknown width as `None` (already serialized and
consumed by consistency checks). A DriverRef already has width/signed `None`
when the semantic resolver cannot establish them. This slice makes node
creation agree with that fact and removes declaration fallback chains.

The claim surface still does not inspect general width-None nodes: for example
a `real` source can currently verify a driver claim while its layout is
unknown. That is a P215.4 query-contract residual, registered rather than
silently called solved. This slice does not remove query fallback paths or
change verified/unknown claim semantics.

## Out of scope / registered residuals

- Query claim/consumer semantics for width-None nodes: P215.4.
- Port declaration layout fallback (`extract_port_width` default contract):
  existing port contract, owner P215.3.2e/P215.4.
- always/function/struct and element-aware layout: P215.3.2e.
- Call-assign actual destination layout authority: P215.3.3c.
- Whole-multidim legacy guard fail-open / unpacked-array element: P215.3.2e
  (R-P2-1).
- `get_signal_symbols` traversal exceptions through `_iter_children`: still
  silently shrink the map, now producing explicit unknown; root traversal
  cleanup remains tracked (P215.3.2e / P215.3.2f).
- Net-initializer `ResolvedDriver` contract absence: P215.3.2e/P215.3.3c.
- Snapshot payload/version consumer boundary: P215.5.

## Closure dependency

- P215.3.3c: call-assign destination layout authority.
- P215.3.2e: always/function/struct/element-aware layout, net-init contract,
  legacy whole-multidim guard.
- P215.3.2f/g: delete fallback/legacy producers; snapshot/cache bumps.
- P215.4: query fallback removal and width-None claim semantics.
- P215.5: snapshot v2 and expression-IR invalidation/re-save.

## Design review requirement

This is a multi-consumer/new-semantic-axis slice. An independent read-only worker
must review this task card, Semantic Rule Card, unknown propagation and closure
dependency **before implementation**. The design review must not be replaced by
a post-hoc WIP review.
