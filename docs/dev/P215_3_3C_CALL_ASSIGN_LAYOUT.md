# P215.3.3c — call-assign destination layout authority

> **Status**: design only; **no implementation, no tests, no plan/source edits**.
> This card is the pre-implementation design artifact for independent design
> review. It makes no closure or `verified` claim.
> **Profile**: arch_update.
> **Precondition**: P215.3.3a and P215.3.3b completed.
> **Baseline**: cache 5.15 / graph semantics 72; canonical gate 4135 passed /
> 0 failed / 126 deselected / 35 subtests (P215.3.3b final frozen gate).
> **Scope**: the destination node (and its declaration layout) of a continuous
> `assign` whose RHS is a user function/task call, including a call nested in a
> binary RHS expression. One shared destination authority built on the existing
> layout resolver, with canonical semantic LHS identity and explicit unknown.
> **Non-goals**: port declaration layout and port node/edge agreement
> (P215.3.3d); always/function/struct element-aware layout, function return
> type, task output-argument layout, selected/element identity (P215.3.2e);
> multi-target concat LHS layout (registered residual); query fallback removal
> (P215.4); snapshot v2 (P215.5); deleting legacy producers (P215.3.2f/g).

## Task card

```text
id / profile:        P215.3.3c / arch_update
iteration:           design (0 implementation attempts for this item)
input / requirement: for `assign dst = user_call(...)` and a call nested in a
                     binary RHS, the destination node must use the same
                     semantic declaration layout source as normal assign; its
                     node id must be the canonical semantic LHS, not a folded
                     basename; an unresolved whole declaration must be explicit
                     unknown, never (1,0), syntax width, or a name-derived value.
observed / current:  _handle_call_assign resolves the LHS with
                     h.get_signal(raw_lhs) without genvar context and creates a
                     width-None placeholder instead of consulting the shared
                     resolver. _handle_binary_invocation_assign creates no
                     destination at all. function_extractor / subroutine_expander
                     create missing call-site destination/intermediate nodes with
                     width (1,0). For a generate-local call-assign the node id
                     folds to top.y while the attached DriverRef dst_ref is
                     already top.g[0].y (7,0). BitSelectHandler repairs some
                     module-body nodes later, but folded/selected call nodes
                     escape that pass.
expected / target:   one shared assign-destination helper used by the call,
                     binary-invocation and normal assign handlers. For a single
                     whole non-port declaration LHS it resolves canonical id AND
                     layout (width/signed) from the shared resolver, creates a
                     missing node with that layout, and repairs an existing None
                     or legacy (1,0) node without overwriting known data. Whole
                     unknown -> None/None. Selected/element, multi-target concat,
                     class/always/task/function-return nodes keep their current
                     owners and placeholders; they are not claimed here.
acceptance fixture:  C-WHOLE / C-SIGNED / C-GENERATE-MODFUNC /
                     C-GENERATE-GENFUNC / C-BININV / C-UNKNOWN / C-MISSING /
                     C-SELECTED / C-ELEMENT / C-PORT / C-CONCAT /
                     C-ALWAYS-TASK / C-FUNC-RETURN / C-DRIVERREF /
                     C-CACHE / K-KNOWN rows below.
baseline gate:       P215.3.3b frozen full gate 4135/0/126 deselected/35
                     subtests (process-2026-12-15.9); no full gate is run for
                     this design-only phase.
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    canonical LHS identity via the same ScopeContext path as
                     normal assign + `layout_resolver.signal_layout` (backed by
                     `get_signal_symbols` and `_symbol_layout`); one assign
                     destination helper plus the P215.3.3b `repair_known_layout`
                     precedence. No second declaration map, no name heuristic.
review artifact:     pending independent pre-implementation design review.
```

## Semantic Rule Card

```text
State axes:
  assign shape       = direct user CallExpression (dispatch 5b) |
                       binary containing InvocationExpression (5c) |
                       call nested under another operator (5d, usually
                       unexpanded) | system cast (not a user call) |
                       multi-target concat LHS
  destination shape  = whole declaration | range/bit select | unpacked/packed
                       element | multi-ref concat | port | structural/implicit |
                       absent declaration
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

Unique declaration fact source:
  width/signed/packed dimensions come only from the cached
  `semantic/exprs_drivers.get_signal_symbols` map through
  `semantic/layout_resolver.signal_layout` (`_symbol_type` + `_type_layout`
  in `semantic/scope_resolver.py`). `get_signal_symbols` exposes short names
  only for module-body declarations; generate locals are reachable only by
  full/module-relative hierarchical path (`g[0].y`). Therefore a folded
  `y` cannot resolve a generate-local declaration; that is a missing fact,
  not a reason to invent (1,0).
  Canonical destination identity comes from the same semantic ref path used by
  normal assign / `_attach_driver_contract`: ScopeContext resolution of the LHS
  AST with genvar context, not `h.get_signal(raw_lhs)` without that context.

Decision table:
  single whole non-port LHS, canonical symbol found, type layout resolves:
      destination node id = canonical ref id; width = resolver width;
      signed = resolver signed -> create if absent, else repair known
  single whole non-port LHS, symbol absent or type layout unresolved
  (real/string/unsupported):
      width = None, signed = None -> create width/signed None if absent; do not
      substitute (1,0), syntax width, or generated-declaration width
  single whole port LHS:
      existing port node/layout is preserved; the assign-destination helper
      does not write it (P215.3.3d owns port node/edge agreement)
  range/bit-selected LHS:
      not a whole-declaration key; this slice claims no declaration layout.
      The call path keeps its P215.3.3b explicit-unknown placeholder until the
      P215.3.2e element-aware producer; it must not fabricate a whole width
  unpacked/packed element or dynamic select:
      no whole-declaration fact; explicit unknown / current P215.3.2e boundary;
      no new node-layout claim in this slice
  multi-ref or concat LHS:
      not one declaration destination; this slice does not create/repair a
      declaration node for it. The existing fake `top.{a, b}` call-assign node
      is a registered pre-existing identity defect, not a 3.3c closure claim
  generate-local whole LHS:
      destination identity must be the canonical hierarchical id (e.g.
      top.g[0].y) before lookup; if resolution is unavailable the result is
      explicit unknown, never a folded top.y with a fabricated width
  binary RHS containing a call:
      same destination table applies; 5c must create the destination with the
      same helper before invoking function expansion
  function definition not found / not expandable:
      destination layout authority is still the declaration; the missing
      function-expansion edges are a separate P215.3.2e producer residual
  function-return node and argument-summary nodes:
      these are sources/intermediates, not the call-assign destination; their
      (1,0) placeholders remain P215.3.2e, not repaired here
  task output argument / always/function call destination:
      P215.3.2e owns that layout producer; this slice does not change it
  existing known node + resolver returns unknown:
      preserve known width/signed (unknown never overwrites known)
  existing None or legacy (1,0) non-port node + resolver returns known:
      repair to the known width/signed (P215.3.3b precedence)
  existing (0,0) non-port node:
      canonical scalar known, not a placeholder -> preserve
  existing is_port node:
      generic repair refuses it (P215.3.3d)
  DriverRef dst_ref:
      must be the same canonical id and layout as the assignment destination;
      it already resolves canonically in the current code, so the graph node
      must stop diverging from it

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
  Selected/element/multi-ref destinations are outside this slice's declaration
  claim; their placeholders are not silently upgraded to verified layout.

Negative-space controls:
  known module-body whole destination remains value-for-value unchanged;
  port destination remains a port node and is not repaired;
  real/string/unknown whole destination remains None/None;
  selected/element call destination is not claimed as a whole declaration;
  concat/multi-target call destination is not claimed;
  always/task/function-return intermediates keep their existing owner;
  a known node is not overwritten by an unknown resolver result;
  a generate-local call destination must not appear as a folded top.<name>
  node when the semantic path is g[0].<name>.

Forbidden:
  no `h.get_signal(raw_lhs)` without genvar/scope context for the call
  destination; no `width or (1,0)`; no syntax/default width; no basename
  prefix/suffix repair; no second layout map in the call path; no per-caller
  layout or identity special-case; no golden refresh/skip to hide a changed
  node id or width; no port or selected/element takeover; no query fallback
  deletion.
```

## Variant matrix

`Current at baseline` distinguishes extraction-time state (where the destination
authority matters) from final-graph state (after `BitSelectHandler` repair).
The read-only baseline probes used the worktree source
(`PYTHONPATH=/tmp/svq_p215_3_3c_design/src`) and `DriverExtractor.extract()` /
`UnifiedTracer`.

| # | Input / probe | Current at baseline | Target |
|---|---|---|---|
| C-WHOLE | `logic [7:0] y; assign y = f(a);` module body | var pass pre-creates `top.y` known `(7,0)`; call handler creates only if absent, so it does not own the authority | call handler uses the shared helper idempotently; same known `(7,0)`, signed correct; no double creation |
| C-SIGNED | `logic signed [7:0] y; assign y = f(a);` | same as C-WHOLE; call handler has no signed authority of its own | known width `(7,0)`, signed `True` from resolver |
| C-GENERATE-MODFUNC | generate-local `logic [7:0] y; assign y = f(a);` with `f` at module body | node `top.y`, width `None`; DriverRef `dst_ref` is `top.g[0].y` `(7,0)`; edges target `top.y` | node `top.g[0].y` `(7,0)`; no folded `top.y`; DriverRef and node agree |
| C-GENERATE-GENFUNC | same, but `f` declared inside the generate block | node `top.y` `None`; no invocation edges because function lookup is module-only | destination node `top.g[0].y` `(7,0)`; missing function expansion remains a P215.3.2e residual (no false edge claim) |
| C-BININV | generate-local `assign y = a & f(a);` | 5c creates no destination; function-side creators fall back to `(1,0)`/folded names | same shared destination helper as 5b; canonical `top.g[0].y` known layout |
| C-UNKNOWN | `real y; assign y = f(a);` | `top.y` `None/None` | unchanged `None/None`; never `(1,0)` |
| C-MISSING | LHS symbol absent from the shared map | width `None` (P215.3.3b call placeholder) | unchanged explicit unknown; no name-guess repair |
| C-SELECTED | `logic [7:0] y; assign y[3:0] = f(a);` | call path creates `top.y[3:0]` `None` at extraction; normal assign path uses the P215.3.2e legacy select placeholder | no whole-declaration claim; keep the call path's explicit-unknown placeholder; P215.3.2e owns element/select identity |
| C-ELEMENT | unpacked/packed element or dynamic select destination | existing P215.3.2e placeholder/coarse behavior | not resolved here; no new declaration-width claim |
| C-PORT | `output logic [7:0] out; assign out = f(a);` | port node/layout is already a port fact; call path may see the existing node | port node preserved; generic repair refuses `is_port`; P215.3.3d owns agreement |
| C-CONCAT | `assign {y0, y1} = f(a);` | synthetic `top.{y0, y1}` node `None`; edges target it | not a single declaration destination; no 3.3c claim; fake-node identity defect registered to P215.3.2e/concat owner |
| C-ALWAYS-TASK | `always_comb t(a,y);` / task output argument | function_extractor creates output destination with `(1,0)`; P215.3.2e owns this path | unchanged by 3.3c; precreation for 5b/5c must not leak into always/task behavior |
| C-FUNC-RETURN | `top.f` function-return intermediate node | `(1,0)` placeholder | not the assign destination; remains P215.3.2e function layout |
| C-DRIVERREF | resolved edge on a call-assign | `DriverRef.dst_ref` already uses canonical `ScopeContext` and known layout while the node id/width can differ | node id, node layout and `DriverRef.dst_ref` agree for whole declarations |
| C-CACHE | two builds + cache hydrate + build identity | node id/width changes are not yet produced | same deterministic graph; cache/graph-semantics bump invalidates old graph shape |
| K-KNOWN | existing known vector/scalar/signed/generate/interface/packed-struct/array tests | known values | value-for-value unchanged (negative controls) |

Fixture ideas are executable and must be non-vacuous:

- C-WHOLE/C-SIGNED: assert extraction-time `DriverExtractor.extract()` node
  width/signed, not only the final graph after `BitSelectHandler`.
- C-GENERATE-MODFUNC: assert `top.g[0].y` exists with `(7,0)` and that
  `top.y` does not; this row fails on the current tree.
- C-GENERATE-GENFUNC: assert the canonical destination node/layout; separately
  register the absent invocation edge as a P215.3.2e residual so the test does
  not claim function expansion.
- C-BININV: use a generate-local or otherwise not-precreated destination so the
  5c helper is load-bearing; module-body var precreation alone is not evidence.
- C-UNKNOWN/C-MISSING: assert `width is None` and `signed is None`; assert no
  `(1,0)` and no syntax-width repair.
- C-SELECTED/C-ELEMENT/C-CONCAT/C-PORT: explicit boundary assertions that the
  3.3c whole-declaration helper did not create/repair a declaration node.
- C-ALWAYS-TASK/C-FUNC-RETURN: negative controls that existing behavior and
  ownership did not leak into the call-assign destination helper.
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
canonical identity:        semantic/scope_resolver.py ScopeContext +
                           resolve_expr; normal assign reaches it through
                           `parse_assign(assign, genvar_ctx)` and
                           `_single_lhs_ref`; `_attach_driver_contract` already
                           produces canonical `DriverRef.dst_ref`
assign dispatcher:         extractors/assign_extractor.py:create_assign_edges
                           5a concat -> 5b call -> 5c binary invocation -> 5d
                           normal (short-circuit order; must not change)
call destination:          extractors/assign_extractor.py:_handle_call_assign
                           currently `h.get_signal(raw_lhs)` without genvar
                           context and a width-None placeholder; target is the
                           shared canonical + layout destination helper
binary destination:        extractors/assign_extractor.py:
                           _handle_binary_invocation_assign currently creates
                           no destination; function-side creators decide the
                           node; target is the same shared helper before
                           invocation expansion
normal destination:        extractors/assign_extractor.py:
                           _prepare_lhs_and_dst + _declared_layout; already uses
                           parse_assign(genvar_ctx), signal_layout and
                           repair_known_layout; refactor candidate so 5b/5c/5d
                           share one destination authority without changing 5d
invocation expander:       extractors/function_extractor.py
                           _create_invocation_edges: function-return node,
                           _ensure_summary_node, argument mapping, output
                           parameter and class receiver nodes currently create
                           missing nodes with width (1,0); call-assign
                           precreation makes those create-if-absent branches
                           no-ops for the destination, but they remain the
                           P215.3.2e owners for always/task/function paths
subroutine expansion:      builder/subroutine_expander.py:140-153,
                           213-226 creates function-return intermediate nodes
                           with width (1,0); not the assign destination
driver contract:           extractors/assign_extractor.py:
                           _attach_driver_contract + _single_lhs_ref +
                           DriverRef.from_meta; already canonical for the
                           probes (top.g[0].y), exposing node/DriverRef
                           divergence
post-hoc node repair:      bit_select_handler.py:80-98 repairs existing
                           module-body declaration nodes via signal_layout +
                           repair_known_layout; it cannot repair a folded
                           generate call node or an absent selected call node;
                           not a substitute for extraction-time authority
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

1. **The call path bypasses the canonical LHS resolution used by normal
   assign.** `_handle_call_assign` (`extractors/assign_extractor.py:459-486`)
   calls `h.get_signal(raw_lhs)` without `genvar_ctx`; normal assign reaches the
   LHS through `parse_assign(assign, genvar_ctx)` in
   `_prepare_lhs_and_dst` (`assign_extractor.py:574-630`). In a generate block
   this folds `g[0].y` to `y`.
2. **The call path does not consult the shared declaration layout source.**
   It creates a width-None placeholder (`assign_extractor.py:465-480`) and never
   calls `signal_layout`/`repair_known_layout`. For module-body whole variables
   the earlier `create_var_nodes` pass happens to pre-create a known node, which
   masks the missing call-path authority; for generate-local or otherwise
   un-precreated destinations the placeholder survives.
3. **The binary-invocation path creates no destination at all.**
   `_handle_binary_invocation_assign` (`assign_extractor.py:490-514`) passes
   `lhs_name` to function expansion; the destination node is then created, if
   absent, by generic function-side code with `(1,0)`.
4. **Function-side node creation is generic, not declaration-aware.**
   `_ensure_summary_node` (`function_extractor.py:761-773`), function-return and
   destination creation (`function_extractor.py:951-970`), argument mapping
   (`:999-1020`), output-parameter mapping (`:1148-1172`), class receiver
   members (`:1209-1216`, `:1261-1268`), and `subroutine_expander.py:140-153,
   213-226` all create missing nodes as `(1,0)`. These are legitimate owners for
   always/task/function paths, but they also become the call-assign destination
   producer when 5b/5c did not pre-create the node.
5. **Post-hoc repair is not authority.** `BitSelectHandler._extract_all_widths`
   (`bit_select_handler.py:80-98`) repairs existing module-body declarations at
   the end of the pipeline, after `target_cutover`; it does not repair a folded
   `top.y` that has no declaration key, and it does not make the destination
   authoritative at extraction time.
6. **The graph already contains a better fact than the node.**
   `_attach_driver_contract`/`_single_lhs_ref` resolve the LHS through
   `ScopeContext`; the probe shows `dst_ref = top.g[0].y (7,0)` while the linked
   node is `top.y None`. The divergence is reproducible and is the core defect
   this slice must remove.

## Shared mechanism decision

- Add one shared **assign destination authority** helper in
  `extractors/assign_extractor.py` (naming to be fixed in implementation) and
  use it from 5b, 5c and 5d. It accepts an already-resolved single LHS ref
  (canonical id + select/element state) and:
  - refuses whole-declaration authority for port, multi-ref, selected/element,
    dynamic or array-element destinations;
  - for a single whole non-port declaration, calls
    `layout_resolver.signal_layout` on the module-relative canonical name;
  - creates a missing `SIGNAL` node with the resolver layout or explicit
    `None/None`;
  - repairs an existing node only through `repair_known_layout`.
- Resolve the call LHS with the same `ScopeContext` path as normal assign
  (`parse_assign(assign, genvar_ctx)` or equivalent), not
  `h.get_signal(raw_lhs)` without context. Pass the canonical name into
  `handle_invocation` and `store_expr_tree`.
- Do not move declaration layout logic into `function_extractor.py`. Its
  generic `(1,0)` creators remain for non-continuous-assign consumers and are
  skipped for call-assign once the destination already exists with authoritative
  layout.
- Do not add a second symbol map, a basename repair, a caller-specific prefix,
  or a special-case width for calls. The only declaration fact source remains
  `get_signal_symbols` through `layout_resolver`.
- Preserve the dispatch order concat -> call -> binary invocation -> normal.
  C-CONCAT and system-cast shapes are boundaries, not silent reclassification.
- The P215.3.3b `repair_known_layout` precedence is reused unchanged; no new
  unknown marker is introduced.

## Version, snapshot, build identity and test plan

- Proposed implementation bump: `CACHE_VERSION` 5.15 -> **5.16** and
  `GRAPH_SEMANTICS_VERSION` 72 -> **73**. The change alters node ids and/or
  widths for call-assign destinations, so the old graph shape must not hydrate.
  Update `CACHE_CONTRACT` and the build-identity tests in the implementation
  phase.
- `SNAPSHOT_VERSION` remains **1.0**. Pre-3.3c snapshots can contain folded
  call-assign node ids or placeholder widths; they must be invalidated or
  re-saved under P215.5, not claimed as valid 3.3c evidence.
- `check_graph_fingerprint` must be measured on the implementation tree; no
  unchanged-fingerprint claim is made in this design. Any baseline change must
  be explained by a call-assign fixture, not a golden refresh.
- Add `sim/tests/unit/test_p215_3_3c_call_assign_layout.py` with the matrix rows
  above, including at least one extraction-time assertion for 5b and one for
  5c. Reuse `test_p215_3_3b_explicit_unknown.py` for the explicit-unknown and
  no-(1,0) controls; adapt its mock `_handle_call_assign` test only if the
  helper now needs an adapter, and keep an undeclared-LHS case asserting None.
- Run targeted tests + affected regression + static gates in the intermediate
  implementation round; run one final frozen full gate before closure. No
  skip/xfail and no golden refresh without a mechanism explanation.
- New regressions must fail on the pre-change tree where they claim a fix
  (especially C-GENERATE-MODFUNC, C-GENERATE-GENFUNC destination and C-BININV).

## Closure dependency

- Prerequisite: P215.3.3a shared resolver and P215.3.3b explicit unknown /
  repair precedence (both complete).
- This slice can close: whole non-port call-assign destination id + layout,
  canonical generate-local destination identity for the call path, binary
  invocation destination creation, unknown propagation, and node/DriverRef
  agreement for those shapes.
- This slice cannot close: selected/element call destination layout, function
  return type/layout, always/function/task output layouts, function definitions
  inside generate (invocation expansion), multi-target concat identity, port
  node/edge agreement, query fallback removal, snapshot v2.
- Downstream owners: P215.3.3d (port), P215.3.2e (selected/element, function
  return, always/task/function layout, concat/multi-ref identity),
  P215.3.2f/g (legacy producer deletion), P215.4 (query fallback),
  P215.5 (snapshot re-save).
- A design-review conclusion that canonical LHS identity is out of scope would
  make the generate-call layout exit criterion unclosable; in that case the
  item must be split/replanned before implementation, not patched with a
  basename lookup.

## Design review requirement

This is a multi-consumer change with a new semantic axis (call-assign
destination identity + declaration layout) and new negative-space controls. An
independent read-only worker must review this card before implementation
(REPAIR_PLAYBOOK §4.1, CODE_REVIEW_PROTOCOL §3.2). The design review must check
the state rows, unknown propagation, producer ownership, the canonical-name
dependency, and the C-CONCAT/C-SELECTED/C-PORT boundaries. A design review is
not a WIP or closure review; WIP acceptance cannot close this item. If the
review finds a new semantic axis, return to the table and revise the card rather
than adding a call-site condition.

## Open questions for the scheduler / design reviewer

1. **Canonical identity ownership.** P215.3.3c is titled “layout authority”, but
   a generate-local call destination cannot resolve layout without canonical
   LHS identity. This card proposes including the call-path canonical LHS
   resolution (reusing the normal assign `ScopeContext` path) as part of the
   root fix. If review classifies identity as a separate item, P215.3.3c must be
   replanned/split because the generate-call exit criterion cannot otherwise
   close.
2. **Selected/element call destination.** This card proposes preserving the
   current call-path explicit-unknown placeholder (`None`) rather than the
   normal-assign legacy `(1,0)` select placeholder, because P215.3.2e owns
   selected/element identity and 3.3b’s U-ELEMENT boundary is not a
   whole-declaration claim. Confirm that this asymmetry is acceptable until
   P215.3.2e.
3. **Concat/multi-target LHS.** The current call path creates a synthetic
   `top.{a, b}` node. This card treats it as an out-of-scope pre-existing defect
   owned by P215.3.2e/concat work and does not claim or silently fix it. Confirm
   that leaving this residual is acceptable, or split it out explicitly.
4. **Function definition inside a generate block.** The destination can become
   canonical/known, but invocation expansion currently searches module-level
   functions only. This card registers the missing expansion edges to
   P215.3.2e and does not claim them. Confirm the residual owner.
5. **Cache bump.** Because node ids change for generate call-assigns, this card
   assumes 5.16 / graph 73 and snapshot 1.0 with P215.5 re-save. Confirm that no
   additional snapshot-version work belongs in 3.3c.
6. **Port call-assign LHS.** The helper must never repair an `is_port` node;
   port declaration/node/edge agreement stays P215.3.3d. Confirm that a
   call-assign writing a port is not required to produce a new 3.3c layout fact.

## Explicitly registered residuals (not closed here)

- Selected/element/dynamic C-ELEMENT and C-SELECTED destination layout:
  P215.3.2e.
- Function return node layout and function definitions inside generate:
  P215.3.2e (function-aware expansion/layout).
- Always/function/task output-argument destinations and class receiver members:
  P215.3.2e.
- Multi-target concat call destination and the synthetic `{...}` node:
  P215.3.2e/concat owner.
- Port declaration/node/edge agreement: P215.3.3d.
- Query fallback removal and broader query semantics: P215.4.
- Snapshot v2 and pre-3.3c snapshot re-save: P215.5.
- Legacy producer deletion: P215.3.2f/g.
