# P215.3.3a — shared layout resolver

> **Status**: WIP — task card / variant matrix / consumer inventory created;
> implementation not yet frozen or independently reviewed.
> **Profile**: arch_update.
> **Precondition**: `[前置: 无]`; base gate 4102 / cache 5.13 / graph semantics 70.
> **Scope**: one shared declared-layout resolver for assign / wire_init / net node
> creation, including hierarchical generate names and interface-port members.
> **Non-goals**: P215.3.3b explicit unknown semantics, P215.3.3c call-assign dst
> layout, P215.3.2e always/function/struct layout handoff, P215.3.2f/g fallback
> deletion, P215.4 query fallback removal.

## Task card

```text
id / profile:        P215.3.3a / arch_update
input / requirement: assign, wire_init and net declaration paths must resolve
                     declared width/signedness from one semantic layout source;
                     canonical hierarchical identity and interface-port members
                     must be represented, and multidimensional packed widths
                     must be flattened.
observed / current:  assign has its own _declared_layout cache/fallback chain
                     (get_signal_symbols -> get_variable_symbols);
                     wire_init uses get_variable_symbols directly; net paths
                     use extract_data_width separately;
                     generate hierarchy names fold to basenames
                     (`g[0].b` -> `b`; `g0[0].a` -> `a`);
                     interface-port member layout is absent from the scope map;
                     multidim packed whole nodes keep the outer range (e.g.
                     (1,0) instead of (15,0)).
expected / target:   one shared layout resolver used by assign/wire_init/net;
                     semantic hierarchical paths retained as node ids;
                     interface-port member widths/signedness resolved;
                     packed multidimensional whole-signal width is flattened;
                     no silent width/signedness regression.
acceptance fixture:  H-LHS / H-RHS / I-PORT / M-WHOLE / W-VAR / N-NET / U-GEN /
                     S-SIGNED rows below; targeted regression + independent review.
baseline gate:       4102 passed / 0 failed (process-2026-12-15.9).
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver` helper over the cached scope-aware
                     declaration map; canonical module-relative hierarchical name
                     from semantic symbol path; flattened packed width helper.
review artifact:     pending.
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
new shared resolver:      semantic/layout_resolver.py (planned)
extractor node creation:  extractors/assign_extractor.py (_declared_layout and
                         RHS/LHS node creation)
                         extractors/wire_init_extractor.py (create_var_nodes)
                         extractors/net_decl_extractor.py (net nodes)
name resolution:          extractors/_common.py (HierarchicalValue path)
bit-slice parsing:        extractors/assign_extractor.py trailing select parsing
tests:                    test_p215_3_3_layout_authority.py,
                         new P215.3.3a regression file, graph/query baselines
contracts:                P215_3_2_COVERAGE.md, CACHE_CONTRACT, PLAN,
                         CURRENT_TODO, CLAIMS, reviews
```

## Root-cause hypotheses (to confirm before coding)

1. Node creation does not share one semantic layout source; assign has a
   cache/fallback chain and wire_init uses a separate variable-symbol map.
2. `get_signal` drops the semantic hierarchical path for `HierarchicalValue`
   nodes, so generate names become basenames before node identity is built.
3. `get_signal_symbols` only covers module-body variables/nets and generate
   blocks; interface-port members need explicit scope entries.
4. `_type_layout` returns the outer packed range for multidimensional packed
   declarations instead of the flattened bit width.

## Shared mechanism decision

- Add one module-level `layout_resolver` helper with a per-module cached
  `get_signal_symbols` view; assign/wire_init/net use it.
- Resolve `HierarchicalValue` ids by stripping the current module's
  hierarchical prefix from the semantic symbol path; do not rewrite interface
  port member names through the interface definition path.
- Extend the scope-aware declaration map with interface-port members from the
  port's interface instance body.
- Use the flattened bit-width layout for multidimensional packed types.
- Preserve explicit fallback behavior until P215.3.3b; do not absorb 3.3b/c.

## First slice decision

The first observable slice is **map + naming + width** for H-LHS/H-RHS/I-PORT/
M-WHOLE with negative controls for ordinary module-body copies and signedness.
P215.3.3b will then make unresolved layout explicit unknown; P215.3.3c handles
call-assign destinations. No bit producer deletion or query fallback removal.
