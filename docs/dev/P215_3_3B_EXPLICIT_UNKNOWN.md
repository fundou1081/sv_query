# P215.3.3b — explicit unknown for unresolved declaration layout

> **Status**: closed; final frozen full gate passed; final closure review
> READY WITH CAVEATS P0=0/P1=0/P2=1 at `12f369ec`; final docs-only addendum
> READY P0=0/P1=0/P2=0 at `47ac1ff5`. Design re-review READY WITH CAVEATS P0=0/P1=0/P2=4 at `dc8a69a0`;
> initial design review NOT READY P1=4; WIP review round 1 NOT READY
> P0=0/P1=2/P2=5 at `94e364d4`; design addendum NOT READY P0=0/P1=2/P2=4 at
> `46b0d9f8`; design-addendum re-review READY WITH CAVEATS P0=0/P1=0/P2=5 at
> `50a72f1f`; final closure review READY WITH CAVEATS P0=0/P1=0/P2=1 at
> `12f369ec` (artifact
> `docs/validation/reviews/2026-12-16_12f369ec_closure.md`, sha256 159e04e9…);
> final addendum READY P0=0/P1=0/P2=0 at `47ac1ff5` (artifact
> `docs/validation/reviews/2026-12-16_47ac1ff5_final_addendum.md`, sha256
> 5b89a458…).
> Current test file has 24 regression tests; final frozen full gate 4135/0
> (126 deselected, 35 subtests; log sha256 7a03baa6…).
> **Profile**: arch_update.
> **Precondition**: P215.3.3a (completed); baseline cache 5.14 / graph semantics
> 71. Implemented cache 5.15 / graph semantics 72.
> **Scope**: strict whole-declaration layout from the shared resolver; explicit
> unknown (width/signed None) and repaired precedence in assign / wire_init /
> net node creation; non-port internal-declaration width backfill; minimal
> width-None claim guard for driver/bit claims. Selected/element references keep
> their P215.3.2e legacy placeholder; port node layout remains P215.3.3d.
> **Non-goals**: port declaration layout (new concrete owner P215.3.3d), query
> fallback removal (P215.4), actual call-assign destination resolution
> (P215.3.3c), always/function/struct/element-aware layout and the legacy
> whole-multidim guard (P215.3.2e), snapshot v2 (P215.5), legacy producer
> deletion (P215.3.2f/g).

## Task card

```text
id / profile:        P215.3.3b / arch_update
iteration:           4/8 implementation attempts (baseline iter00 = P215.3.3a gate)
input / requirement: when a declaration's semantic width/signed layout cannot
                     be resolved, node/edge layout must be explicit unknown,
                     never a fabricated (1,0), syntax fallback, or default.
observed / current:  signal_layout calls extract_data_width (which defaults
                     unresolved symbols to (0,0)); assign callers use
                     `width or (1,0)`; wire_init/net use syntax/generated-
                     declaration fallbacks; the generic signal-node helper
                     uses (1,0); bit-select backfill overwrites internal
                     declaration widths with extract_data_width defaults;
                     driver/bit claims can verify width-None sources.
expected / target:   one strict semantic symbol-type source (width, signed,
                     packed dims) shared by resolver, RefMeta and DriverRef;
                     unresolved/non-integral whole-declaration layout ->
                     width=None, signed=None; known layout repairs None/(1,0)
                     placeholders; unknown never overwrites a known width;
                     resolved DriverRefs carry the same None sentinel without a
                     new unsupported marker; contractless net-init edges stay
                     missing_driver; driver/bit claims return unknown when the
                     deciding node/ref layout is None. Selected/element refs
                     retain their P215.3.2e legacy placeholder; port nodes are
                     not repaired by the generic declaration helper.
acceptance fixture:  U-TYPE / U-IFACE-ARRAY / U-ASSIGN / U-PARENT / U-CALL /
                     U-WIREINIT / U-NET / U-GENNET / U-HELPER / U-REPAIR /
                     U-ALIAS / U-NETINIT / U-SUBMODULE / U-BIT-BACKFILL /
                     U-CLAIM / U-EDGE / U-ELEMENT / U-PORT-BOUNDARY rows.
baseline gate:       pre-change canonical gate (counts in docs/INDEX) / 0 failed
                     (process-2026-12-15.9).
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver` strict `_symbol_layout`/`_type_layout`
                     with one symbol-type helper; width/signed None sentinel
                     (P215.1); shared repair helper for known declarations;
                     minimal query claim guard.
review artifact:     initial design NOT READY P0=0/P1=4/P2=5; design re-review
                     READY WITH CAVEATS P0=0/P1=0/P2=4 at dc8a69a0; WIP round 1
                     NOT READY P0=0/P1=2/P2=5 at 94e364d4; design addendum
                     NOT READY P0=0/P1=2/P2=4 at 46b0d9f8; design-addendum
                     re-review READY P0=0/P1=0/P2=5 at 50a72f1f; final closure
                     READY WITH CAVEATS P0=0/P1=0/P2=1 at 12f369ec; final docs
                     addendum READY P0=0/P1=0/P2=0 at 47ac1ff5.
```

## Semantic Rule Card

```text
State axes:
  scope          = module body | generate block/array | interface instance |
                   interface port member | submodule/nested instance
  declaration    = variable | net | interface member
  type layout    = known packed/vector/scalar layout | unresolved/non-integral
                   layout (real/string/unsupported) | missing symbol
  declaration state = new node | existing placeholder (None) | existing
                   placeholder ((1,0)) | existing known width
  producer       = resolved DriverRef | contractless net-initializer DRIVER
  node creation  = declaration authority | reference node | structural path

Decision table:
  symbol found, type layout resolves:
      width = type_layout.width; signed = type_layout.signed; packed_dims known
      -> new node uses that width/signed; RefMeta/DriverRef use same
  symbol found, type layout unresolved (e.g. real/string):
      width = None; signed = None; packed_dims still reported separately if
      known -> new node/RefMeta/DriverRef use width None and signed None
  symbol absent:
      width = None; signed = None -> new node width/signed None; DriverRef None
  select/element reference (trailing bit/range or element index):
      not a whole-declaration key; this slice preserves the legacy select
      placeholder for P215.3.2e (currently callers retain (1,0)); no new
      declaration-width fact is claimed for it
  structural hierarchy path node (no declaration):
      no layout is claimed -> width/signed None
  contractless net-initializer edge:
      declaration layout follows the same resolver; edge has no DriverRef and
      remains missing_driver (P215.3.2e/P215.3.3c own the contract)
  unresolved/unknown declaration:
      never substitutes (1,0), syntax width, generated-declaration width or
      query fallback; known existing width is preserved (unknown never
      overwrites known)
  query width-None:
      driver/bit claim whose deciding node or parent chain has width None
      returns explicit unknown. A DriverRef width/signed None contributes only
      when its endpoint node lacks declaration authority: node width is None,
      or the node is an is_port legacy placeholder ((0,0)/(1,0)). Known
      non-port/known-width nodes keep node authority; per-ref expression
      metadata remains P215.3.2e. For the claimed driver only its own source
      refs on outgoing edges are inspected; target incoming refs are inspected.
      Unrelated outgoing targets do not affect the claim. Path/connection
      claims remain structural.

Existing-node precedence (one shared repair helper):
  resolved known width + existing None/(1,0) -> write known width and signed
  resolved known width + existing known      -> preserve existing known width
  resolved None width + any existing         -> do not write width
  resolved signed known + existing signed None -> fill signed
  resolved signed None + existing known      -> preserve existing signed
  both known signed values differ            -> preserve existing known
  existing (0,0) is canonical scalar known, not a placeholder -> preserve
  existing (1,0) is the legacy placeholder -> known resolver may repair it;
      this placeholder branch takes precedence over the both-known-signed
      preservation row when width is (1,0)
  both known signed values differ            -> preserve existing known,
      except the (1,0) placeholder branch above
  node with is_port=True                    -> generic repair refuses it;
      port node/edge agreement is P215.3.3d
  node with width None: its signedness is None for this contract
  shared helper location: `layout_resolver.repair_known_layout`; the generic
  `_ensure_signal_node` keeps its early-return (no repair authority) and
  declaration/reference owners perform the repair

Unknown propagation:
  width=None is the explicit unknown sentinel from P215.1, not COARSE and not
  a 1-bit value. The strict resolver must not default to (0,0)/(1,0); assign,
  wire_init, net and internal-declaration backfill consumers must not replace
  it with a syntax/default width. Resolved DriverRef width/signed use the same
  sentinel; no new endpoint/precision rewrite is added. Query driver/bit claims
  reject width-None deciding nodes and width/signed-None claimed-driver or
  target DriverRefs; path/connection claims remain structural reachability
  claims and are not changed by this slice.

Unique fact source:
  declaration width/signed/packed dimensions come only from the scope-aware
  `get_signal_symbols` map through one `_symbol_type` helper and
  `layout_resolver`; node identity remains the `get_signal` semantic hierarchy
  path. `_symbol_layout` uses `_symbol_type + _type_layout` and normalizes
  width None to signed None; named RefMeta/DriverRef paths use that normalized
  source, not raw `extract_data_signed` or a raw type helper. Port declaration
  layout and node/edge agreement remain P215.3.3d. `get_generate_net_declarations`
  stops producing a duplicate width/signed source; remaining
  `extract_data_width` consumers are either migrated here (non-port internal
  declarations) or explicitly owned by P215.3.3d/P215.3.2e.

Forbidden:
  no `width or (1,0)`, no default `extract_data_width` masking in the named
  consumers, no wire_init/net syntax or generated-declaration fallback, no
  duplicate symbol-type helper, no unknown overwriting a known node width, no
  caller-specific guessing, no query fallback deletion or path/connection
  rewrite in this slice. Do not rewrite legacy selected/element placeholders
  (P215.3.2e) or port nodes (P215.3.3d) from this declaration slice.
```

## Variant matrix

| # | Input / probe | Current at baseline | Target |
|---|---|---|---|
| U-TYPE | `real r;` / `string s;` declarations | resolver via `extract_data_width` returns `(0,0)/False`; node fabricated 1-bit | width/signed `None`; one normalized symbol-type source |
| U-MISSING | resolver key absent | caller materializes `(1,0)/None` | width `None`, signed `None` |
| U-IFACE-ARRAY | `ifc u_if[2]; assign u_if[0].q = u_if[0].p;` | member nodes `(1,0)`, name index folding residual | width/signed `None`; name identity still P215.3.2e |
| U-ASSIGN | assign LHS/RHS node with unresolved whole-declaration resolver result | `_declared_layout` result then `width or (1,0)` | whole declaration: resolver result verbatim, `None` stays `None`; trailing select refs keep the P215.3.2e legacy placeholder |
| U-PARENT | hierarchy path parent `top.g[0]` (no declaration) | structural `(1,0)` placeholder | structural unknown `None` |
| U-CALL | call-assign LHS not pre-created | `(1,0)` placeholder | placeholder `None`; actual resolution P215.3.3c |
| U-WIREINIT | variable declaration whose shared lookup misses | falls back to `extract_data_width(var_decl)` | no syntax fallback; width/signed `None` |
| U-NET | top net declaration whose shared lookup misses | falls back to `extract_data_width(net_decl)` | no syntax fallback; width/signed `None` |
| U-GENNET | generate net whose shared lookup misses | falls back to `g_decl.width/signed` | no generated-declaration fallback; `None`; remove duplicate producer fields |
| U-HELPER | generic signal node from assign/net/alias path with unknown layout | `(1,0)` unless `'?'` in name | width/signed `None` |
| U-REPAIR | existing node None/(1,0), then known declaration; existing known then unknown | known cannot repair None; precedence undefined | known repairs None/(1,0); unknown never overwrites known |
| U-ALIAS | alias node created before net declaration | generic `(1,0)` then possible repair only from `(1,0)` | generic `None`, known net declaration repairs to known |
| U-NETINIT | contractless `wire w = expr;` edge | node fallback/edge missing_driver | node follows same resolver; edge remains contractless/missing_driver; claims with a declaration-authority-unknown source and no DriverRef are explicit unknown |
| U-SUBMODULE | per-instance module nodes + shared cache | cache keyed by module id; no cross-instance leak | same known/unknown result per instance; tests cover nested instance |
| U-BIT-BACKFILL | BitSelectHandler internal-declaration width backfill | `extract_data_width` can overwrite to `(0,0)` | strict layout; known repairs, unknown does not overwrite |
| U-CLAIM | `top.r -> top.y` driver claim / bit claim under width-None node | `verified` even with width None | explicit `unknown` with reason; known claims unchanged |
| U-EDGE | resolved DriverRef with unknown layout | DriverRef width None, signed may be False | width/signed None both for node and DriverRef; no new unsupported marker |
| U-ELEMENT | packed element/select or unpacked array element | existing legacy width patterns | not resolved here; legacy placeholder preserved; P215.3.2e owns element identity; no new declaration-width claim |
| U-PORT-BOUNDARY | port node/connection/extract_port_width | `(1,0,0)` default for unresolved ports | explicitly owned by P215.3.3d; generic repair refuses `is_port` nodes; legacy bit-select port backfill preserved; not claimed as non-port agreement |
| K-KNOWN | vectors, scalars, signed, multidim packed, generate hierarchy, interface scalar, known net/variable, packed struct, unpacked array | known widths | unchanged value-for-value (negative controls) |

Structural parent nodes and call-assign placeholders carry no declaration fact;
their target is `None`, not a fabricated width. They do not acquire layout
authority in this slice. Existing-node repair follows the precedence table
above; tests cover declaration-before-reference and reference-before-declaration
order (including alias and net-init paths).

## Consumer inventory

```text
shared resolver:          semantic/layout_resolver.py
                          signal_layout -> strict semantic symbol layout
                          signal_packed_dims -> same symbol-type helper
                          one pack/width/signed helper; signed None when width None
semantic layout source:   semantic/scope_resolver.py
                          _symbol_layout uses _symbol_type + _type_layout and
                          normalizes width/signed; RefMeta consumes it
semantic declarations:    semantic/exprs_drivers.py
                          get_signal_symbols; get_generate_net_declarations
                          stops emitting duplicate width/signed fields
assign:                   extractors/assign_extractor.py
                          LHS/RHS/ternary creation, parent path nodes, call-assign
                          placeholder; known-layout repair of existing nodes
wire_init:                extractors/wire_init_extractor.py create_var_nodes
                          remove syntax declaration fallback; shared repair
net:                      extractors/net_decl_extractor.py create_net_decl_edges
                          top/generate nets, initializer source nodes; remove
                          extract_data_width/g_decl fallbacks; _ensure_net_node
                          repair; contractless edge stays missing_driver
generic helper:           driver_extractor._ensure_signal_node
                          new unknown node width/signed None; no early-return
                          known repair; declaration owners repair later
bit-select backfill:      bit_select_handler._extract_all_widths and
                          _propagate_instance_widths for internal declarations
                          strict layout / known repair; port branch deferred to
                          P215.3.3d; element/select parent fallback remains
                          P215.3.2e
edge contract:            ResolvedDriver/DriverRef width/signed None assertions;
                          no new unsupported marker; no endpoint/precision rewrite
query claims:             query/verification.py driver/bit width-None guard;
                          driver checks target/source/fanin nodes and bit
                          checks endpoints plus parent chains; DriverRef
                          width/signed counts only for declaration-authority
                          endpoints (node width None or legacy is_port
                          (0,0)/(1,0)); claimed-driver outgoing source refs and
                          claim-relevant target incoming refs are inspected;
                          missing_driver edges with a declaration-authority-
                          unknown source are unknown; unrelated target drivers
                          are ignored; path/connection claims unchanged
alias consumer:           extractors/alias_extractor.py creates via the generic
                          helper before net-declaration authority; known net
                          width repairs None in a later declaration pass
submodule consumer:       instance-qualified module maps and shared per-module
                          cache; tests cover nested instance paths
graph repair site:        GraphBuilder._fix_array_element_widths remains
                          element-aware P215.3.2e; no declaration claim here
port owner:               P215.3.3d (extract_port_width, port nodes,
                          connection_extractor port widths, bit-select port
                          branch; existing `(1,0,0)` default and node/DriverRef
                          disagreement move there)
other layout owners:      always/function/struct/element select = P215.3.2e;
                          call-assign resolution = P215.3.3c
tests:                    new P215.3.3b width-None, repair, query, cache and
                          negative-control tests; existing P215.3.3a/P215.3.3/
                          P215.3.2b/P215.3.2c/P215.3.2d controls; build identity;
                          docs/claims/plan; graph fingerprint only if measured
contracts:                CACHE_CONTRACT (target 5.15/72), SNAPSHOT_SURFACE,
                          PLAN, CURRENT_TODO, CLAIMS, P215_3_3A/P215_3_3B,
                          P215_3_2_COVERAGE, P215_4_QUERY_PROVENANCE
```

## Version, snapshot and test plan

- Bump `CACHE_VERSION` 5.14 -> **5.15** and `GRAPH_SEMANTICS_VERSION` 71 -> **72**
  (graph node/DriverRef widths change for unresolved layouts); update
  `CACHE_CONTRACT` and build-identity tests. `SNAPSHOT_VERSION` remains 1.0;
  pre-3.3b snapshots retain fabricated widths and must be invalidated/re-saved
  in P215.5. `check_graph_fingerprint` is measured at **2ed313513764**.
  Graph baselines `generate_forms` and `scheduler_minimal` were recaptured:
  the two generate-block structural parents became actual width `None` (the v1
  snapshot serializer renders that as `[0,0]`), and 15 known register
  placeholders gained `is_signed=False` when their `(1,0)` width was repaired.
  The final frozen full gate is **4135 passed / 0 failed / 126 deselected /
  35 subtests** (log `/tmp/gate_p215_3_3b_final1.log`) with 24 P215.3.3b tests.
  Semantic scanner is **2717 findings / 10 allowed / 0 new** (two legacy `"?"`
  base-chain checks removed from `_ensure_signal_node`).
- Add tests for: real/string variables and DriverRefs (width/signed None);
  known vector/scalar/signed/multidim/generate/interface/packed-struct/array
  controls; interface-array members; alias and net-init creation order;
  declaration-known/unknown precedence both orders; existing (0,0) scalar
  preservation and legacy (1,0) repair; bit-select internal backfill not
  fabricating; driver/bit claim unknown for width-None and unchanged verified
  for known; contractless net-init; nested submodule instance; port boundary
  not claimed. Run targeted tests, static gates, independent review, and the
  final frozen full gate; no skip/xfail and no golden refresh without an
  explanation.

## P1/P2 findings from the initial design review and resolution

```text
P1-1 width-None claims verified
  -> added minimal driver/bit claim guard in scope; known claims unchanged;
     regression to fail before and pass after.
P1-2 signedness of unresolved types
  -> normalized `_symbol_layout` source using `_symbol_type`; width None =>
     signed None in node layout and RefMeta/DriverRef; raw `_type_layout` keeps
     its historical contract; known signedness is filled into existing
     signed-None non-port nodes per the approved precedence.
P1-3 existing-node repair precedence
  -> explicit precedence table + shared repair helper; known repairs None/(1,0),
     unknown never overwrites known; port nodes excluded for P215.3.3d;
     repair sites inventoried and tested.
P1-4 port layout had no owner
  -> new concrete plan item P215.3.3d owns port node/connection/bit-select
     layout and explicit unknown; P215.3.3b bounded to non-port declarations,
     with P215.3.2e now depending on P215.3.3d.
P2-1 cache/snapshot/test plan -> specified above (5.15/72, snapshot 1.0,
     P215.5 re-save, full-gate sequence, explicit test list).
P2-2 matrix/inventory omissions -> added alias/net-init/repair/submodule/bit-
     backfill/claim/element/port/known-struct-array rows and consumers.
P2-3 contractless edge/unsupported marker -> resolved DriverRefs use width/
     signed None without new marker; contractless net-init stays missing_driver.
P2-4 duplicate fact source -> one symbol-type helper; remove generate-net
     width/signed fields; remaining extract_data_width consumers named with
     owners.
P2-5 plan/card bookkeeping -> PLAN links this card, P215.3.3d added; INDEX/card
     status updated after re-review.
```

## Final closure evidence (code/test/tool frozen at 12f369ec)

- Final frozen full gate: 4135 passed / 0 failed / 126 deselected / 35 subtests;
  log `/tmp/gate_p215_3_3b_final1.log`, sha256
  `7a03baa6f6b0512cafd3bfa2a7f7ea86bea6cc859580ce434c8e5637a9763b40`.
- Final-tree diff `3c3a0d8c..12f369ec` sha256 `2ea35714…`; code/test/tool diff
  sha256 `4dbaae78…`.
- Final closure review READY WITH CAVEATS P0=0/P1=0/P2=1 at `12f369ec`; all
  WIP/design P1s closed. Final docs-only addendum READY P0=0/P1=0/P2=0 at
  `47ac1ff5`; no code/test/tool drift; the prior P2-1 docs-only closure is
  closed.

## Design addendum findings and current resolution

- The design addendum accepted the selected/element boundary, the `is_port`
  generic-repair refusal, the approved signed-fill precedence and the shared
  `_symbol_type` helper.
- P1-1 (ref-wide DriverRef guard): replaced by the narrowed declaration-authority
  guard. Known P215.3.2d/SPI and P215.4a/P215.4b node-authority claims keep
  their prior results; the real-port false-verified remains closed via the
  legacy port endpoint check.
- P1-2 (guard scope): narrowed to claim-relevant refs; unrelated outgoing
  targets and the known-node intermediate per-ref metadata no longer affect
  the claim. The residual is registered for P215.3.2e.
- P2-1 (C-246/PLAN): C-246 was registered as `scoped` at that review (now
  promoted to `verified` at closure); PLAN revision 7 recorded the narrowed
  policy, P215.3.2e residual scope and P215.3.3c prerequisite.
- P2-2 (live counts): updated after the final frozen gate; current worktree is
  not claimed green before that gate.
- P2-3 (residual scope): P215.3.2e now owns expression/per-ref metadata,
  class-property width fallback and the generate-parent trailing parser;
  bracketed generate-parent tests were added.
- P2-4 (`(1,0)` precedence): the card states that the placeholder-width branch
  takes precedence over the both-known-signed preservation row; a test covers
  it.

## Design-addendum re-review findings and current resolution

- Re-review verdict READY WITH CAVEATS P0=0/P1=0/P2=5 at 50a72f1f: narrowed
  DriverRef guard design-approved; no P0/P1 design blocker.
- P2-1 complexity: split target-incoming and claimed-driver-source ref helpers;
  `_claim_has_unknown_driver_ref` and helpers are under the CC threshold.
- P2-2 freezes/counts: resolve untracked iteration-count drift, commit a clean
  frozen tree, then update live baseline rows with the final frozen gate.
- P2-3 contractless net-initializer real-port claim: query guard now treats a
  declaration-authority-unknown missing_driver source as unknown; tests cover
  direct/transitive.
- P2-4 unrelated target legacy-port driver: target-incoming refs are filtered
  to sources reachable from the claimed driver; test covers known claim.
- P2-5 generate-parent wording: graph-parent/leaf test is registered; residual
  updated to describe the bare bracket-only parser boundary.

## WIP review round 1 findings and current resolution

- P1-1 (DriverRef guard missing): fixed by a narrowed declaration-authority
  guard: claimed-driver outgoing source refs and target incoming refs are
  checked only when the endpoint node has width None or is an is_port legacy
  placeholder; known-node/expression per-ref metadata stays P215.3.2e.
  Direct/transitive real-port and known controls added. The first ref-wide
  version was rejected by the design addendum because it turned seven known
  P215.3.2d/SPI claims unknown and was both over/under-inclusive.
- P1-2 (approved signed-fill precedence narrowed after design approval):
  reverted to the approved rule; `repair_known_layout` fills known signedness
  into existing signed-None non-port nodes. The design card no longer narrows
  the approved precedence.
- P2-1 (one symbol-type source): `_symbol_layout` now uses the same
  `_symbol_type` accessor as `signal_packed_dims`; the card matches the code.
- P2-2 (coverage gaps): added generic-helper, parent, call-placeholder,
  submodule, selected-boundary, direct/transitive DriverRef, path and
  connection controls, known-expression-ref controls, and bracketed generate
  parent tests, contractless-net-init and unrelated-target-port controls; the
  test file now has 24 tests.
- P2-3 (`(1,0)` ambiguity): registered as P215.3.2e/P215.3.2f residual;
  known 2-bit preservation is tested.
- P2-4 (class-property fallback/stale comments): class-property fallback
  registered as a P215.3.2e residual; stale comments corrected.
- P2-5 (trailing parser semantic use): direct selected-boundary tests added;
  parser/scanner-invisibility and generate-parent boundary remain registered.

## Implementation clarifications (design addendum pending)

- A trailing select/element reference is not a whole-declaration lookup key.
  Marking those nodes unknown changed existing ascending part-select mapping
  and the P215.4b element claim contract; this slice therefore preserves the
  legacy select placeholder and leaves element identity to P215.3.2e. This is a
  boundary clarification of U-ELEMENT/U-ASSIGN, not a new producer.
- Generic declaration repair excludes `is_port` nodes. Repairing an ascending
  output port from `is_port` extraction changed existing port width mapping;
  port node/edge agreement is owned by P215.3.3d.
- `_type_layout` remains a raw type helper; width-None signed normalization is
  applied in `_symbol_layout` and shared node/DriverRef consumers. Both
  `_symbol_layout` and `signal_packed_dims` use the same `_symbol_type`
  accessor. Port layout remains P215.3.3d.
- The DriverRef query guard is narrowed to declaration-authority endpoints:
  the claimed driver's own source refs on outgoing edges and target incoming
  refs, and only for nodes with width None or legacy is_port (0,0)/(1,0)
  placeholders. Known non-port/known-width nodes retain node authority, so
  P215.3.2d/SPI and P215.4a/P215.4b claims keep their prior results. Per-ref
  expression metadata (multi-ref concat, casts, selects, ternary arms) remains
  P215.3.2e for bit/precision queries. A transitive claim through a known-node
  width-None intermediate DriverRef can still verify; this is a registered
  residual, not a declaration-layout claim.

## Out of scope / registered residuals

- Port declaration layout and port node/connection/bit-select propagation:
  new plan item P215.3.3d, prerequisite of P215.3.2e. The current card does not
  claim port node/edge agreement.
- always/function/struct/element-aware layout and GraphBuilder array-element
  repair: P215.3.2e.
- Call-assign actual destination layout authority: P215.3.3c.
- Whole-multidim legacy guard fail-open / unpacked-array element: P215.3.2e
  (R-P2-1).
- Query fallback removal and broader query semantics beyond the minimal
  driver/bit width-None guard: P215.4.
- Snapshot payload/version and pre-3.3b snapshot re-save: P215.5.
- `get_signal_symbols` traversal exceptions through `_iter_children`: still
  silently shrink the map, now producing explicit unknown; root traversal
  cleanup remains tracked (P215.3.2e/P215.3.2f).
- Net-initializer `ResolvedDriver` contract absence remains P215.3.2e/P215.3.3c;
  the query guard treats a contractless missing_driver edge as unknown when its
  source has declaration-authority unknown, while the edge stays
  missing_driver.
- Expression/per-ref DriverRef metadata (multi-ref concat, system casts,
  selects, ternary arms) can be width/signed None while the node is known.
  Bit/precision queries and P215.3.2e own that metadata; whole-driver claims use
  node authority for known non-port/known-width nodes. A transitive claim may
  verify through such an intermediate DriverRef; this is registered for
  P215.3.2e/P215.4, not claimed as width-None declaration authority.
- `(1,0)` remains both a legitimate known 2-bit layout and the legacy
  placeholder sentinel; provenance-marker cleanup is P215.3.2e/P215.3.2f.
- Class-property width in `BitSelectHandler._extract_all_widths` still uses
  syntax/default fallback and can overwrite existing widths; assigned to
  P215.3.2e (outside the declaration-layout slice).
- `trailing_bit_slice` is now load-bearing for the selected/element boundary;
  the parser/scanner-invisibility residual remains P215.3.2e/P215.3.2f. A bare
  generate parent name ending in `[N]` would also classify as a select if it
  reached `_declared_layout`; generated paths whose trailing part is a
  declaration name resolve normally, and the bracket-only parent stays
  structural unknown in graph nodes; the graph-parent/leaf boundary is covered
  by `test_bracketed_generate_path_keeps_structural_parent_unknown`. The bare
  bracket-only parent parser classification remains P215.3.2e/P215.3.2f.

## Closure dependency

- P215.3.3c: call-assign destination layout authority.
- P215.3.3d: port declaration layout authority incl. explicit unknown.
- P215.3.2e: always/function/struct/element-aware layout, array-element repair,
  net-init contract, legacy whole-multidim guard.
- P215.3.2f/g: delete fallback/legacy producers; snapshot/cache bumps.
- P215.4: query fallback removal and broader query semantics.
- P215.5: snapshot v2 and expression-IR invalidation/re-save.

## Design review requirement

This is a multi-consumer/new-semantic-axis slice. The initial independent
pre-implementation design review is archived at
`docs/validation/reviews/2026-12-16_e507720f_design.md` (NOT READY; P0=0/P1=4/P2=5).
Implementation must wait for a read-only design **re-review** of this revised
card/plan; it must not be replaced by a post-hoc WIP review.
