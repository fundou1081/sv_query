# P215.3.2e — class 4: element/function/struct/always-aware layout handoff

> **Status**: design revision r2; independent design re-review at `1cb6d426`
> returned **READY WITH CAVEATS** (P0=0 / P1=0 / P2=6). Implementation gate is
> open for the 3.2e-1 slice after the P2-A/B/C clarifications in the first
> batch; P2-E belongs to 3.2e-2, P2-F to P215.4. No source/test/cache-version
> change exists yet. The split is represented as single leaf P215.3.2e with
> 3.2e-1/3.2e-2 milestones; P215.3.2f/g and P215.4 remain blocked on the
> parent item.
>
> **P2 dispositions for 3.2e-1** (closed in the first implementation batch, see
> §12): **P2-A** intermediate element parents are recursively materialized by
> `apply_ref_layout` from `RefMeta.parents` (width from each level's own
> semantic result type), so E-PACKED3-BIT's `q[1]`/`q[1][1]` widths are reachable
> without a later writer. **P2-B** `parent` has one owner: `apply_ref_layout`
> writes it; later passes only fill-if-absent. **P2-C** the
> "absent provenance `(0,0)` may become None" rule is scoped to
> element/select/class facts; `apply_ref_layout` never writes `None` over an
> existing `(0,0)`, so a known whole scalar is preserved on a map-incomplete
> build. **P2-F** the 3.2e-1 marker guard is scoped to the claim path
> (`query/verification.py`); projection/stats ownership stays P215.4. **P2-D**
> is scheduler bookkeeping (this card does not edit PLAN). **P2-E** stays
> 3.2e-2.
>
> **Profile**: arch_update.
> **Baseline**: worktree design baseline `69aba6d9`; review target `04934c21`;
> cache `5.17` / graph semantics `74` (`cache/ast_cache.py:64`,
> `cache/build_identity.py:15`); snapshot `1.0`
> (`snapshot_manager.py:31-32`). P215.3.3a/b/c/d are closed. Required stage
> gate baseline is the P215.3.3d closure gate (105 focused/array tests plus the
> static no-pytest gate); full canonical is deferred to the series
> end/P215.6 per the user's incremental-series instruction.
>
> **Preconditions**: [P215.3.3a](P215_3_3A_LAYOUT_RESOLVER.md),
> [P215.3.3b](P215_3_3B_EXPLICIT_UNKNOWN.md),
> [P215.3.3c](P215_3_3C_CALL_ASSIGN_LAYOUT.md),
> [P215.3.3d](P215_3_3D_PORT_LAYOUT.md) — all complete.
>
> **Non-goals**: delete `target_cutover` / `is_target_edge` / `bit_expansion`
> (P215.3.2f/g); remove query fallbacks or redesign query provenance (P215.4);
> snapshot v2 / stale-snapshot re-save (P215.5); change port declaration layout
> or port node/edge agreement (P215.3.3d); re-open call-assign destination
> identity (P215.3.3c).
>
> **Split representation (r2, explicit)**: the scheduler keeps **one leaf
> `P215.3.2e`** with explicit milestones **3.2e-1 element/select + per-leaf
> metadata** and **3.2e-2 function/always/struct/class-property**, not child
> plan leaves. `P215.3.2e` is `进行中` until both milestones close; a WIP review
> gates the transition after 3.2e-1. `P215.3.2f/g` and `P215.4` remain blocked
> on the **parent** `P215.3.2e`, never on the first milestone alone. This card
> records that representation so the re-review sees it; the scheduler owns the
> actual PLAN edit and `./svq-plan` re-stamp. See
> [Recommended decomposition](#9-recommended-decomposition-and-bounded-first-slice)
> and [Review disposition](#12-review-disposition-r2).

## 1. Task card

```text
id / profile:        P215.3.2e / arch_update (class 4)
input / requirement: element, function, struct and always producers must take
                     width/signed/select/parent/array/expression metadata from
                     one semantic layout authority. Element selects must be
                     element-aware (q[0][0] and m[0][1] are 8-bit elements, not
                     width-2 / 1-bit placeholders); per-ref expression metadata
                     must survive multi-ref concat/cast/select/ternary shapes;
                     class-property width must not come from a syntax fallback;
                     function/always/struct destination/return nodes must not
                     invent (1,0); generate-parent names must not be mistaken
                     for selects by a trailing-name parser.
observed / current:  nested ElementSelect has no `.symbol`; the shared resolver
                     derives layout from `value.symbol`, so q[0][0] and m[0][1]
                     collapse to a 1-bit RefMeta/endpoint and a (1,0) node.
                     Per-ref layout is produced only when an expression has one
                     ref. Manual DriverRef constructions (always/function/struct)
                     drop packed_dims. Class-property width has two disagreeing
                     producers (semantic type vs syntax/default). Function return
                     and argument-summary nodes are (1,0); function lookup scans
                     module-body names only. Always/function destinations and
                     bit_select/bit_expansion/graph_builder element widths are
                     separate writers. `_declared_layout` uses a trailing-name
                     parser to choose a (1,0) placeholder.
expected / target:   one select-aware semantic layout source (RefMeta /
                     DriverRef) used by node creation, endpoint binding, bit
                     select/expansion, class-property layout, function/always/
                     struct layout and per-ref expression metadata. Element
                     selects are element endpoints with the semantic result
                     width (flattened for subarrays), never fabricated bits.
                     A single `apply_ref_layout` writer/materialization point
                     owns element width/signed/parent/select facts; later
                     bit-select/bit-expansion/graph-array passes are
                     read-only/no-op on width. Unknown remains explicit `None`;
                     no (1,0), syntax default, neighbour width or name
                     heuristic. `(0,0)` carries provenance: semantic scalar is
                     distinct from the syntax/default placeholder. Port layout
                     remains P215.3.3d. Class-3 element/repeat/destination
                     policy is not widened by this item.
acceptance fixture:  E-PACKED2 / E-PACKED3 / E-PACKED3-BIT / E-RANGE3 /
                     E-UNPACKED-ELEM / E-UNPACKED-SUBELEM / E-ARRAY-SCALAR /
                     E-DYNAMIC / E-UNKNOWN / E-PORT / E-GEN / E-PARENT /
                     E-CONCAT / E-CAST / E-TERNARY / E-DRIVERREF /
                     IDEMPOTENCE-WIDTH / PACKED-DIMS-ROUNDTRIP /
                     E-INTERFACE-ELEM / E-STRUCT-ELEM / E-UNPACKED3 /
                     CLASS3-PARITY / STALE-SNAPSHOT / LIVE-COARSE /
                     F-RETURN / F-RETURN-SIGNED / F-ARGS / F-GEN-FUNC /
                     F-TASK-OUT / A-WHOLE / A-SELECTED / S-MEMBER /
                     C-PROP / C-PROP-REAL / C-PROP-UNKNOWN /
                     N-* negative controls / K-KNOWN rows (below).
baseline gate:       P215.3.3d required gate (105 tests + static no-pytest);
                     full canonical deferred to series end/P215.6.
variant matrix:      section 4.
consumer inventory:  section 5.
shared mechanism:    one select-aware RefMeta/layout resolver
                     (`scope_resolver` + `layout_resolver`) with per-leaf
                     metadata maps; one `apply_ref_layout` writer; one
                     `DriverRef` factory family; one class-property/function/
                     member layout lookup over semantic symbols. No second
                     declaration map, no name/width guess, no per-caller layout
                     special case.
version/snapshot:    see section 8 (recommended 5.18/75 for milestone 3.2e-1;
                     5.19/76 for milestone 3.2e-2; snapshot 1.0 + named
                     fact-family markers with consuming query rules, no v2).
closure dependency:  3.2e-1 depends only on 3.3a-d; 3.2e-2 depends on 3.2e-1.
                     P215.3.2f/g and P215.4 depend on the whole P215.3.2e item,
                     not on milestone 3.2e-1 alone.
representation:      one leaf `P215.3.2e` with explicit 3.2e-1/3.2e-2
                     milestones (no child plan leaves); parent remains open
                     until both milestones close; scheduler owns the PLAN edit.
design-review:       independent read-only design re-review required for the
                     r2 deltas before code; milestone 3.2e-1 approval is the
                     first implementation gate.
```

## 2. Observed evidence and root causes

All probes below were read-only, using the worktree source and pyslang 11.0.0
(`PYTHONPATH=src`). No repository file was modified.

```text
input: logic [1:0][1:0][7:0] q; logic [7:0] y; assign y = q[0][0];
  top.q        (31,0)
  top.q[0]     None
  top.q[0][0]  (1,0), parent top.q[0]
  edge         top.q[0][0] -> top.y, precision BIT,
               src_end=BitRef(signal_id='top.q[0]', index=0)

input: logic [1:0][7:0] m [2]; logic [7:0] z; assign z = m[0][1];
  top.m        (15,0), extra {is_array: True}
  top.m[0]     (15,0), extra {array_element: True}
  top.m[0][1]  (1,0), parent top.m[0]
  edge         top.m[0][1] -> top.z, precision BIT,
               src_end=BitRef(signal_id='top.m[0]', index=1)

input: logic [1:0][7:0] p; logic [7:0] y; assign y = p[0];
  top.p[0]     (1,0) placeholder (DriverRef already carries width (7,0))
  edge         coarse SignalRef(top.p[0]) -> top.y
```

The semantic AST already carries the correct result type per select:

```text
q[1][1] ElementSelect type.bitWidth=8  packed=True
  q[1]  ElementSelect type.bitWidth=16 packed=True
    q   NamedValue     type.bitWidth=32 packed=True
m[0][1] ElementSelect type.bitWidth=8  packed=True
  m[0]  ElementSelect type.bitWidth=16 packed=True
    m   NamedValue     type.bitWidth=0, isUnpackedArray=True
```

The defect is not missing semantic information; it is that layout producers do
not consume the select's own result type and do not share one per-leaf map.

### Root causes (read-only findings)

1. **Nested selects lose their layout because `ElementSelect.symbol` is
   `None`.** `_layout_element_select`
   (`semantic/scope_resolver.py:145-167`) reads
   `getattr(base_expr, "symbol", None)` instead of the select expression's
   semantic result type. For a nested select the base is another
   `ElementSelect` with no `.symbol`, so `_symbol_layout(None)` yields
   `(None, None)` and the fallback fabricates a 1-bit select. The same pattern
   exists in `_layout_range_select` (`:170-184`), although constant range bounds
   mask it there.
2. **Per-ref layout is produced only for single-ref expressions.**
   `resolve_expr` computes `layout` only when `len(refs) == 1`
   (`scope_resolver.py:834`), then `_resolved_ref_meta` applies that one layout
   to every ref (`:808-823`). Multi-ref concat/cast/select/ternary expressions
   therefore carry `width/signed=None` per ref even when each leaf is known.
3. **Manual `DriverRef` constructions drop fields.** `always_extractor`
   constructs refs field-by-field (`:212-214`, `:227-239`), `function_extractor`
   does the same for summaries (`:798-808`), and `struct_layout` constructs
   both source and destination refs (`:311-326`). None of these copies
   `packed_dims`; future fields will be dropped the same way.
4. **Element width has several independent writers, and the design must
   remove them, not merely constrain them.** `bit_select_handler` writes
   parent/child widths from `signal_widths.get(parent_id, (1,0))` and syntax
   defaults (`bit_select_handler.py:471-516`), `bit_expansion` overwrites
   1-bit element children (`:589-610`) and widens parents from select hints
   (`:558-570`), and `graph_builder._fix_array_element_widths` backfills
   unpacked array elements (`graph_builder.py:610-628`). The r2 decision is:
   the **only** element/select width writer is `apply_ref_layout` over the
   canonical `RefMeta` fact at the node-creation/reference authority; the three
   later passes become read-only/no-op on width (they may keep structural
   duties: parents, `is_array`, `array_element`, BIT_SELECT edges). A row that
   asserts later-pass no-op is mandatory; wording alone is not proof
   (iron rule 16).
5. **`_declared_layout` uses a trailing-name parser as layout authority.**
   It returns `(1,0)` whenever the shared resolver misses and
   `trailing_bit_slice(name)` is non-empty (`assign_extractor.py:574-584`).
   `trailing_bit_slice` is a character parser (`extractors/_common.py:23-50`)
   and is also used by whole-declaration/call-destination admission
   (`assign_extractor.py:465-485`). A bare generate parent `G[0]` therefore
   looks like a select; a nested element `q[0][0]` gets the wrong placeholder.
6. **Class-property width has two disagreeing producers, and `(0,0)` is
   ambiguous.** `class_graph_builder._property_width` uses semantic `bitWidth`
   (and returns `(0,bw-1)`, losing direction/signed) with a syntax fallback
   (`class_graph_builder.py:1694-1729`). `BitSelectHandler._extract_all_widths`
   independently scans syntax dimensions, defaults to `(0,0)`, and overwrites
   the existing node width (`bit_select_handler.py:108-169`). A real/unknown
   property can therefore remain `(0,0)`, and the generic precedence
   "existing `(0,0)` is a canonical scalar / existing known survives an
   unknown" makes the target `width=None` unreachable. r2 splits the two
   meanings with provenance and **deletes** the duplicate syntax writer rather
   than merging it.
7. **Function/always layout is placeholder-based and name-scoped.**
   Function return/argument/receiver nodes are created `(1,0)`
   (`function_extractor.py:951-970`, `:999-1020`, `:1209-1268`;
   `subroutine_expander.py:140-153`, `:213-226`). Function lookup scans
   module-body declarations by name (`function_extractor.py:469-508`;
   `get_function_declarations` only walks `module.body`,
   `semantic/exprs_drivers.py:463-486`), so a function declared inside a
   generate block is not expanded. `get_function_width` already exists for
   semantic `returnType` (`exprs_drivers.py:673-696`) but is not the layout
   authority for the return node.
8. **Element/whole-multidim guards are duplicated.** The whole-multidim
   refusal exists in `endpoint_compiler` (`:258-264`), `bit_expansion`
   (`:290-307`, `:754-761`), `cutover_contract` destination policy
   (`:244-250`) and `assign_extractor._replication_ref` (`:128-133`). Element
   layout must not become a fourth copy.

## 3. Semantic Rule Card

```text
Input facts:
  nodes:     whole signals, packed bit/range/element nodes, unpacked array
             elements, struct/union members, class properties, function return
             and argument-summary nodes, always/task destinations.
  refs:      semantic NamedValue / ElementSelect / RangeSelect / MemberAccess /
             ScopedName / concat / replication / cast / ternary / call.
  metadata:  semantic symbol type (packed/unpacked/struct/union/class/function
             return/formal argument), select result type, select index/range,
             condition/arm path, node parent/width/signed/extra, DriverRef.

State axes:
  reference form     = whole | packed element (remaining dims 0/1/>1) |
                       packed bit | packed range | unpacked element |
                       unpacked-element-of-packed (m[0][1]) |
                       dynamic select | multi-ref expression | struct member |
                       class property | function return/argument | always dst
  declaration state  = known integral type | intentionally unsupported
                       (real/string/whole interface) | missing symbol |
                       map incomplete | non-integral/unknown
  select depth       = 0 | 1 | >=2 nested selects
  result shape       = scalar 1 bit | packed vector | packed subarray |
                       unpacked scalar element | unpacked vector element
  producer           = scope_resolver RefMeta | apply_ref_layout (sole writer) |
                       assign/source-node creator | bit_select_handler
                       (read-only/no-op on width) | bit_expansion
                       (read-only/no-op on width) | graph_builder array pass
                       (read-only/no-op on width) | always/function/struct
                       creator | class builder | DriverRef factory
  consumer           = node width/signed/parent/bit_range/extra |
                       DriverRef | endpoint binding/precision | endpoint
                       compiler | query bit/claim metadata | snapshot/cache
  state              = known | explicit unknown (None) | legacy (1,0)
                       placeholder | semantic scalar (0,0) |
                       syntax/default scalar placeholder (0,0) |
                       structural parent unknown | stale snapshot

Unique fact sources:
  whole declaration width/signed/packed_dims:
    semantic/exprs_drivers.get_signal_symbols -> layout_resolver.signal_layout
    -> scope_resolver._symbol_type/_type_layout (P215.3.3a/b).
  select layout:
    one select-aware resolver over the semantic expression node's own result
    type (not `value.symbol`). It returns the selected element/bit/range
    result layout, the immediate parent identity (`value` path), the select
    kind, the remaining packed dimensions and the unpacked-array fact.
    `packed_dims` means the **remaining packed dimensions of the selected
    result** (q[0]=2, q[0][0]=1, q[0][0][3]=0); it is serialized whenever it
    differs from 1 so 0 survives cache/snapshot round-trip.
  per-leaf expression metadata:
    one recursive walk of the semantic expression using the same select-aware
    resolver; each leaf ref gets its own width/signed/select/dynamic/packed
    dims. The expression-level result layout is not copied onto every leaf.
  element/select materialization (single writer):
    `semantic/layout_resolver.apply_ref_layout(node, refmeta)` is the only
    writer of element/select width, signed, parent, select/packed-dims/array
    metadata. It is called once at the authoritative node creation point from
    the canonical `RefMeta` produced by `resolve_expr` (assign/always paths) or
    from the node-only fact produced at the same creation point (function/
    struct/class paths). **P2-A**: it recursively materializes every level in
    `RefMeta.parents` (immediate parent first) through the node factory, each
    level taking its own semantic result width (`q[1]` 16b, `q[1][1]` 8b); the
    intermediate parent widths are therefore produced by the single writer, not
    by `bit_select_handler`/`bit_expansion`. **P2-B**: it is the only owner of
    `parent`; later passes fill `parent` only when absent. The transport is the
    node itself (`width/signed` plus
    `extra["layout_source"] = "semantic" | "legacy_placeholder" | "unknown"`
    and `extra["layout_ref"]` when available); there is no second global map.
    `bit_select_handler`, `bit_expansion` element child handling and
    `graph_builder._fix_array_element_widths` may set only structural facts
    (fill-if-absent parent, BIT_SELECT edge, `is_array`, `array_element`) and
    must not write width/signed for an element/select node already tagged
    `layout_source="semantic"`.
  port layout:
    layout_resolver.port_layout / apply_port_layout (P215.3.3d) — unchanged;
    select/element layout must not repair port nodes.
  class property layout:
    semantic class-property symbol type through the same _symbol_layout /
    _type_layout helper; no syntax fallback and no second (0,0) default.
  function/return/formal layout:
    semantic subroutine symbol: returnType through _type_layout; formal
    arguments through the shared argument/type helper. No (1,0).
  struct member layout:
    existing packed-member layout pass and the semantic member type; manual
    DriverRef construction must preserve the member's packed dims.

Decision table:
| # | reference / state | layout and identity | endpoint / graph consequence |
|---|---|---|---|
| 1 | whole known declaration | declared width/signed/flat dims | unchanged (K-KNOWN) |
| 2 | packed 1-D ElementSelect, selected result scalar | select=bit, msb=lsb=index, base_id=value path, width (0,0) | BitRef(base,index), precision BIT |
| 3 | packed multi-dim ElementSelect, result still packed | select=element, width=semantic result flat width, base_id=value path, remaining dims = result packed dims | coarse SignalRef(element id); never a fabricated bit; node width = element width |
| 4 | unpacked-array ElementSelect, result scalar | select=element, array_element=True, width (0,0) | coarse SignalRef; element node stays 1 bit |
| 5 | unpacked-array ElementSelect, result packed vector/subarray (m[0]) | select=element, array_element=True, width=result flat width | coarse SignalRef; element width, not array count |
| 6 | packed subelement of an unpacked element (m[0][1]) | select=element, array_element=False (selected value is packed), width=result flat width, parent=m[0] | coarse SignalRef; never BitRef |
| 7 | nested bit select (q[0][0][3]) | select=bit, base_id=immediate element q[0][0], index=3 | BitRef(q[0][0],3) |
| 8 | nested range select (a[1][3:0]) | select=range, base_id=a[1], width=abs(msb-lsb)+1, direction preserved | RangeRef; existing class-3 repeat parity unchanged |
| 9 | dynamic select (`q[i][0]`) with known static result type | dynamic=True; width/signed from the static semantic result type (e.g. `(7,0)` for an 8-bit element); `None` only when the static result type is unresolved | dynamic=True, coarse endpoint; never a fabricated bit or an inflated unknown |
| 10 | select result type unresolved | width/signed None; select kind from structure (element stays element, bit stays bit) | explicit unknown; no (1,0), no 1-bit fallback |
| 11 | missing symbol / map incomplete | width/signed None | explicit unknown; no map-miss invented width |
| 12 | multi-ref concat / cast / ternary | each leaf ref gets its own layout; conditions/arms keep their existing metadata | per-ref width/signed present; direct_copy/typed expansion unchanged |
| 13 | struct/union member | member layout from the packed-member pass / semantic member type | member node/edge unchanged; DriverRef packed dims preserved |
| 14 | class property | semantic property type width/signed; descending vector form; `(0,0)` is written only as a semantic scalar with `layout_source="semantic"` | class node width/signed corrected once; duplicate syntax writer deleted; real/unknown -> `None` after two builds |
| 15 | function return | semantic returnType layout; scalar -> (0,0), packed -> (msb,lsb), unknown -> None | return node width/signed; no (1,0) |
| 16 | function/task formal argument | semantic formal type layout; unknown -> None | argument summary/mapping nodes; no (1,0) |
| 17 | always whole destination | shared declaration layout for a whole non-port destination | node width/signed; typed producer policy unchanged |
| 18 | always selected/element destination | select-aware layout (rows 2-8); port destination excluded | node width/select metadata; no port repair |
| 19 | generate-local destination | module-relative canonical identity; declaration lookup on the canonical path | no folded top.<name>; parent structural |
| 20 | bare generate parent `G[0]` | structural parent, no declaration/select fact | width/signed None; not a select, not (1,0) |
| 21 | existing node already known | preserve when the new fact is unknown; known repairs None/(1,0) for non-port data nodes; a semantic scalar `(0,0)` is known, a syntax/default placeholder `(0,0)` is not | unknown never overwrites known; provenance decides `(0,0)` |
| 22 | existing port node | port authority owns it; select/member layout must not repair it | 3.3d boundary preserved |
| 23 | stale/legacy snapshot for element/expression (and 3.2e-2 procedural/class) facts | marker absent/unknown -> query/verification forces the fact family to explicit unknown (or the loader refuses/upgrades the snapshot) | no false verified; section 8 |
| 24 | later element/array pass runs after the writer | `bit_select_handler`/`bit_expansion`/`graph_builder` are read-only/no-op on width; structural metadata may be added | idempotence test captures width before/after each pass |
| 25 | class property two builds | semantic helper is the sole creator; syntax duplicate deleted | C-PROP-REAL/C-PROP-UNKNOWN reach `None` and stay `None` |

Unknown / missing propagation:
  `None` is the P215.1/P215.3.3b explicit-unknown sentinel. It is not a 1-bit
  value and not COARSE. An unresolved select/function/class/member layout must
  not become (1,0), (0,0), a syntax width, a connected-signal width, a select
  index width, or a name-derived value. A known existing width is preserved
  when a later producer returns unknown. Structural parents and unresolved
  generate paths remain width/signed None.

Existing-node precedence (non-port data nodes):
  new node + known fact              -> create with the fact and
                                        extra["layout_source"]="semantic"
  existing None/(1,0) + known fact   -> write known width/signed/source
  existing known + known fact        -> preserve existing known (idempotent)
  existing known + unknown fact      -> preserve existing known
  existing (0,0) + source semantic   -> canonical known scalar, not a placeholder
  existing (0,0) + source syntax/    -> placeholder: a semantic fact may replace
       default/absent                     it; an unresolved semantic fact writes
                                        None/None, not a preserved scalar
  is_port=True                       -> refuse generic/select repair (3.3d)
  element node already correct       -> no-op (idempotence test builds twice)
  `(0,0)` without provenance         -> legacy placeholder, not proof of a
                                        known scalar; class-property semantic
                                        helper must delete the syntax writer so
                                        a real property reaches None
  (P2-C scope)                        -> the "absent provenance may become
                                        None" branch is scoped to element/select/
                                        class facts. A whole-declaration scalar
                                        created as `(0,0)` is a known value;
                                        `apply_ref_layout` writes `None` only as
                                        a no-op (it never overwrites), so a
                                        map-incomplete build cannot inflate a
                                        known whole scalar to unknown.

Negative-space controls:
  - p[0]/q[0][0]/m[0][1] must not be 1-bit/(1,0)/BitRef; they are element
    endpoints with the semantic result width.
  - q[0][0][3] must be a bit of the 8-bit element, not an 8-bit element.
  - a packed element must not be widened to the whole multidimensional packed
    value; a whole multidim copy still has no flat bit identity.
  - an unpacked scalar element must not adopt a vector width; an unpacked
    vector element must not adopt the array count.
  - a dynamic select with a known static result type must keep that width
    (e.g. 8-bit element), not be inflated to unknown; an unresolved static
    type is unknown.
  - a coarse element with known width must not produce a bit-exact *verified*
    claim; a stale element snapshot without the fact-family marker must not
    verify a `(1,0)` element.
  - a later pass must not change a writer-set element width (no-op proof).
  - a port element/select must not be repaired by the element resolver.
  - a class-3 element-only destination/repeat must stay refused; this item does
    not widen `cutover_contract`/`is_target_edge` or `_destination_layout_ready`.
  - a bare generate parent must not be parsed into a select.
  - whole known declarations, struct whole copies, known ports and existing
    class-3 literal/repeat results stay value-for-value unchanged.
  - a class-property `(0,0)` from the syntax/default writer must not be treated
    as a semantic scalar after that writer is deleted.
  - a known whole scalar `(0,0)` (declaration authority) must not be rewritten
    to `None` by a map-incomplete resolver (P2-C control).

Forbidden:
  no `value.symbol`-only select layout; no `width or (1,0)`; no syntax/default
  width; no name-prefix/suffix repair; no second declaration map; no select
  re-parse from node-id strings when semantic select metadata exists; no
  per-caller width special case; no later pass writing element width; no
  element bit expansion disguised as a width fix; no port repair; no query
  fallback deletion; no inert snapshot marker without a consuming rule; no
  golden refresh/skip to hide a changed width/precision; no snapshot v2 in
  this item.
```

## 4. Variant matrix

Rows are split by the recommended slices. `Current` is the observed baseline at
`69aba6d9`; `Target` is the contract. Rows marked *(fails)* must fail on the
pre-change tree when they claim a fix.

### 4.1 Milestone 3.2e-1 — element/select layout + per-leaf metadata

| # | Input / probe | Current | Target / fixture idea | Negative control |
|---|---|---|---|---|
| E-PACKED2 | `logic [1:0][7:0] p; logic [7:0] y; assign y=p[0];` | node `top.p[0]` (1,0); DriverRef width (7,0); coarse edge | node `(7,0)`; DriverRef width/signed agree; element select; coarse edge; no `top.p[0][i]` fabricated | `_bit_edges` unchanged; fanin still `top.p`, not a fabricated bit |
| E-PACKED3 | `logic [1:0][1:0][7:0] q; assign y=q[1][1];` | node (1,0), BIT `BitRef(top.q[1],1)` *(fails)* | node `(7,0)`, select element, precision COARSE, parent `top.q[1]` | no `top.q[1][1][i]`; no parent widening |
| E-PACKED3-BIT | `assign y = q[1][1][3];` | already `BitRef(top.q[1][1],3)` (verified), but parent chain `q[1]`/`q[1][1]` widths are `None` and the element chain is not authoritative *(fails on parent chain)* | bit node `(0,0)`, parent `top.q[1][1]`; parent element `(7,0)`, grandparent `(15,0)` via recursive `apply_ref_layout` materialization (P2-A); identity unchanged | not an 8-bit element; no fabricated parent width |
| E-RANGE3 | `logic [7:0] r; assign r={2{a[1][3:0]}};` | existing exact RepeatRef(range) | unchanged exact plan/fanin (K-KNOWN) | must not regress to coarse |
| E-UNPACKED-ELEM | `logic [1:0][7:0] m[2]; assign w=m[0];` | node (15,0), array_element | unchanged `(15,0)`, array_element, coarse | do not adopt array count `(1,0)` |
| E-UNPACKED-SUBELEM | `assign z=m[0][1];` | node (1,0), BIT `BitRef(top.m[0],1)` *(fails)* | node `(7,0)`, select element, COARSE, parent `top.m[0]` | not BitRef; no array count |
| E-ARRAY-SCALAR | `logic s[2]; assign y=s[0];` | scalar unpacked element | width (0,0), array_element, coarse | must not become 8-bit/element-vector |
| E-DYNAMIC | `assign y=q[i][0]` (`q` is `[1:0][1:0][7:0]`) | dynamic; static result type is 8 bits | width `(7,0)`, signed False, `dynamic=True`, coarse; `None` only if the static result type is unresolved | no guessed width; do not inflate a known static type to unknown |
| E-UNKNOWN | `real rr[2]; assign y=rr[0];` | unsupported | width/signed None; explicit unknown | no (1,0)/(0,0) |
| E-PORT | `input logic [1:0][7:0] p; assign y=p[0];` | port authority | port node unchanged; element child is not a port repair | P-PORT-CENSUS-style no port shadow |
| E-GEN | generate-local `g[0].q[1][1]` | folded/wrong name possible | canonical `top.g[0].q[1][1]`; parent canonical; no `top.q...` twin | no folded top name |
| E-PARENT | bare `G[0]` structural parent | trailing parser may return `(1,0)` | structural parent None; not a select | `_declared_layout` must not parse it |
| E-CONCAT | `assign y={a[0], b[1]};` | per-ref width/signed None | each leaf ref has its own width/signed; concat identity unchanged | no expression-level width copied to both |
| E-CAST | `assign y=$signed(a);` | cast leaf metadata None | leaf `a` keeps declared width/signed; cast remains expression-level | no fabricated typed plan; direct_copy unchanged |
| E-TERNARY | `assign y=sel ? q[0][0] : r[1];` | arm metadata None | both leaves element/bit layout; conditions/arms unchanged | drivers/conditions unchanged |
| E-DRIVERREF | `DriverRef.from_meta` factory unit round-trip + continuous select consumer (`assign y=q[0][0]`) | manual always/function/struct producers drop `packed_dims`; 3.2e-1 factory is the only new coverage | factory preserves select/packed_dims/array_element; `0` round-trips; continuous consumer metadata agrees | always/function/struct producers are explicitly deferred to 3.2e-2; class-3 `_destination_layout_ready` output unchanged |
| IDEMPOTENCE-WIDTH | build twice; capture `top.q[1][1]`/`top.m[0][1]` width after extraction, bit_select, bit_expansion, graph array pass | later passes can overwrite | width identical before/after every pass; second build identical | a synthetic later-pass call with the old assignment path must not change width; no-op assertions are mandatory |
| PACKED-DIMS-ROUNDTRIP | `DriverRef` for `q[0][0][3]` | `packed_dims=0` omitted by `to_dict` (`>1` only) and defaults to 1 on read | serialize whenever `packed_dims != 1`; cache/snapshot round-trip keeps 0 | 2/1/0 all round-trip; class-3 parity unchanged |
| E-INTERFACE-ELEM | interface member `ifp.p[0]` | interface member layout partial | member select uses the shared resolver only if the member key is explicit; otherwise explicit unknown; never port repair | no folded member name; port owner 3.3d |
| E-STRUCT-ELEM | packed struct member array/element select | member layout from struct pass | member element select inherits the struct member layout; no duplicate width writer | whole struct copy remains class 1 |
| E-UNPACKED3 | `logic [7:0] m3 [2][3]; assign y=m3[0][1];` | 3-D unpacked element shape unproven | element address is canonical; width is element type or explicit unknown; no array-count width | no flattened array index guess |
| CLASS3-PARITY | whole multidim refused; element-only destination/repeat refused; explicit element range accepted | policies consume `packed_dims`/array_element | same three outcomes under the "remaining dims" definition; `_destination_layout_ready` unchanged | *none*; this is a contract parity row |
| STALE-SNAPSHOT | synthetic/loaded 1.0 payload with element width `(1,0)`, no element/expression marker | marker currently inert; `(1,0)` is not None so a claim can verify | claim is `unknown` (or loader refuses/upgrades); a fresh marked graph uses width `None` only | never verified; no inert marker |
| LIVE-COARSE | coarse element `(7,0)` in a fresh graph, bit claim on a bit of it | known width could imply a bit-exact claim | coarse element does not yield a bit-exact verified claim unless a typed bit path exists | no fabricated bit; explicit unknown/residual |

Executable ideas:

- Build `UnifiedTracer(...).build_graph(use_cache=False)` and assert
  extraction-time `DriverExtractor.extract()` node widths for E-PACKED3 and
  E-UNPACKED-SUBELEM, not only the final graph.
- Assert `graph.get_node("top.q[1][1]").width == (7,0)` and the incoming edge
  precision is `COARSE` with `src_end == SignalRef("top.q[1][1]")`.
- Assert the absent fabricated IDs: `top.q[1][1][0]` / `top.m[0][1][0]` do not
  exist for whole-element assignments.
- Use `resolve_expr` on a parsed expression (or a small semantic-adapter
  helper) to assert per-leaf `RefMeta.width/signed/select/packed_dims` for
  E-CONCAT/E-CAST/E-TERNARY.
- Re-run the P215.3.2b `test_multidim_element_select_stays_coarse` and
  P215.3.2d `test_multidim_element_repeat_is_bound_and_exact` as controls.

### 4.2 Milestone 3.2e-2 — function / always / struct / class-property layout

| # | Input / probe | Current | Target / fixture idea | Negative control |
|---|---|---|---|---|
| F-RETURN | `function [7:0] f(...); assign y=f(a);` | return node `top.f` (1,0) | semantic return layout `(7,0)`/signed; node/DriverRef agree | call-assign destination identity unchanged |
| F-RETURN-SIGNED | `function signed [7:0] f(...)` | `(1,0)` placeholder | signed True survives return/argument nodes | no signedness loss |
| F-RETURN-SCALAR | scalar function | `(1,0)` placeholder | `(0,0)` scalar with `layout_source="semantic"` | no 2-bit placeholder |
| F-RETURN-UNKNOWN | function returning unresolved type | (1,0) | width/signed None; explicit unknown | no syntax fallback |
| F-ARGS | function argument summary/mapping nodes | (1,0) | formal argument layout; unknown -> None | summary edges unchanged |
| F-GEN-FUNC | function declared inside a generate block and invoked there | not expanded; destination may be known but invocation edges absent | semantic callee resolution expands the active generate function; canonical identity; missing expansion is explicit unknown/residual | no name scan across unrelated scopes |
| F-TASK-OUT | `always_comb t(a,y);` task output | (1,0) | formal output layout; unknown -> None | task output is not the call-assign destination path |
| A-WHOLE | `always_comb b=a;` whole vectors | destination pre-created; always whole copy stays legacy | destination width `(7,0)`; typed-producer ownership unchanged (still not `is_target_edge`) | legacy bit shape unchanged |
| A-SELECTED | `always_comb b[3:0]=q[0][0][3:0];` | selected node width may be (1,0) | select/range layout from 3.2e-1; parent element width 8 | no bit expansion takeover |
| S-MEMBER | struct/union member whole copy | member widths known; manual DriverRef drops dims | member layout preserved; DriverRef factory preserves packed dims/select | whole packed struct copy remains class 1 |
| C-PROP | `class c; logic [7:0] p; endclass` | class node width `(0,7)` from `_property_width` and/or `(0,0)` from syntax writer | one semantic property layout `(7,0)`/signed; idempotent; syntax writer deleted | no `(0,7)`; no second writer |
| C-PROP-REAL | `class c; real r; endclass` | `(0,0)` from syntax/default fallback | `(None,None)` after both builds; `layout_source` not semantic scalar | *fails*; no preserved scalar |
| C-PROP-UNKNOWN | unsupported/unknown property | `(0,0)` | `(None,None)` after both builds | *fails*; no silent 1-bit |
| C-PROP-TWO-BUILD | any class fixture, build twice | first `(0,0)` may be preserved | semantic helper is the sole creator; second build identical; real/unknown remains None | idempotence proof |

Executable ideas:

- `test_p215_3_2e_function_always_layout.py` builds a fixture with a packed
  function return and a scalar function; assert return/argument node widths and
  `driver_stats` unchanged.
- A generate-local function fixture asserts the invocation edge pair exists and
  the destination/driver IDs are canonical; if the semantic callee cannot be
  resolved, the fixture asserts an explicit unknown/diagnostic rather than a
  silent empty expansion.
- A class fixture asserts `packet.data.width == (7,0)`,
  `is_signed` from the declared type, and no `(0,7)`/`(0,0)` fallback after two
  builds.
- Reuse existing class/OOP and function-expression truth tests as known
  controls.

## 5. Consumer inventory

```text
semantic declaration facts:
  semantic/exprs_drivers.py        get_signal_symbols / state;
                                   get_function_declarations (module body only,
                                   generate-local gap); get_function_width
                                   (semantic returnType); class members.
  semantic/scope_resolver.py       _symbol_type/_symbol_layout/_type_layout;
                                   _layout_named_value; _layout_element_select
                                   (root cause: value.symbol); _layout_range_select;
                                   _resolved_ref_meta; resolve_expr (single-ref
                                   layout gate); _packed_dimensions.
  semantic/layout_resolver.py      signal_layout / signal_packed_dims /
                                   port_layout / apply_port_layout /
                                   repair_known_layout; **new**
                                   apply_ref_layout (sole element/select
                                   width/signed/parent/select/packed_dims/
                                   array writer; idempotent).

assign / source-node layout:
  extractors/assign_extractor.py   _declared_layout (trailing parser + (1,0));
                                   _is_whole_declaration_destination;
                                   _prepare_lhs_and_dst; _build_simple_edge_signals
                                   and _build_ternary_edge_signals (source node
                                   width from name); _attach_driver_contract /
                                   _driver_for_edge (per-ref map); _replication_ref.
                                   Trailing parser consumers: `_declared_layout`
                                   (layout; 3.2e-1 changes), whole-declaration/
                                   call-destination admission `_is_whole_declaration
                                   _destination` (3.3c admission; unchanged and
                                   3.3c-owned), and RHS/LHS `bit_slice`
                                   display in simple/ternary/always paths
                                   (display rendering only; unchanged).

element / bit select producers:
  extractors/_common.py            trailing_bit_slice (name parser);
                                   iter_bit_selects BitSelectHit.element_width
                                   (read-only cross-check, not a width writer).
  bit_select_handler.py            _extract_all_widths (port authority + class
                                   syntax fallback to be **deleted**);
                                   signal_widths; _propagate_instance_widths;
                                   _create_hierarchical_bit_nodes (structural
                                   parents/BIT_SELECT; read-only/no-op on width
                                   for element/select nodes in 3.2e-1).
  builder/passes/bit_expansion.py  expand_slice_bit_nodes; create_hierarchical
                                   _bit_nodes (structural parents/BIT_SELECT;
                                   read-only/no-op on element width; parent
                                   widening removed for element/select nodes);
                                   whole-multidim guards;
                                   synthesize_missing_bit_bridges.
  graph_builder.py                 _mark_array_base / _mark_unpacked_arrays /
                                   _fix_instance_array_metadata (is_array/
                                   array_element only; read-only/no-op on width);
                                   _fix_array_element_widths (width backfill
                                   removed for element/select nodes).
  graph/bit_metadata.py            apply_element_bit_metadata (single-bit only).
  graph/typed_parent.py            typed-parent markers (class 3).

always / function / struct / class:
  extractors/always_extractor.py   _always_dst_ref; _driver_inputs fallback;
                                   _always_driver manual DriverRef;
                                   always destination (1,0) creation; ternary
                                   leaf nodes.
  extractors/function_extractor.py _find_task_definition (name scan);
                                   _attach_function_drivers manual DriverRef;
                                   function return/argument/receiver (1,0);
                                   _ensure_summary_node.
  builder/subroutine_expander.py   function return/intermediate (1,0).
  builder/passes/struct_layout.py  apply_packed_member_layout;
                                   expand_struct_assignments manual DriverRef.
  class_graph_builder.py           _build_class_property; _property_width
                                   (semantic helper; `(0,0)` only as semantic
                                   scalar with `layout_source`).
  bit_select_handler.py:108-169    duplicate class-property syntax/default
                                   writer — **deleted** in 3.2e-2, not merged.
  class_hierarchy.py               inherited property copies (consume the same
                                   semantic helper; no second width).

endpoint / typed producer:
  endpoint_binding.py              binding_for_ref (element/packed_dims coarse;
                                   bit/range typed); edge_precision.
  semantic/endpoint_binder.py      sole endpoint writer; constant/signal/segment
                                   bind (consumes DriverRef).
  endpoint_compiler.py             whole-multidim refusal; signal bit specs;
                                   literal/repeat plans; _ensure_bit_node metadata.
  cutover_contract.py              is_target_edge; class-3 destination layout
                                   readiness; fill policies.
  builder/passes/typed_bit_layout.py  _ref_bits width from ref; destination bits.
  graph/endpoints.py               SignalRef/BitRef/RangeRef/LiteralRef/
                                   RepeatRef contract.

semantic driver contract:
  semantic/driver_contract.py      DriverRef/ResolvedDriver;
                                   from_meta/to_dict/from_dict;
                                   attach_resolved_driver/get_resolved_driver.
                                   packed_dims serialization must preserve 0
                                   (emit when != 1; from_dict default 1 only for
                                   an absent field).

query / stats / snapshot consumers:
  query/bit_drivers.py             per-bit direct/parent/slice candidates;
                                   array_element exclusion.
  query/expr_bit_mapping.py        array_element and expression bit mapping.
  query/signal_traversal.py        array-element traversal.
  query/signal.py                  confidence uses "[" text (bracket heuristic).
  query/verification.py            width-None/declaration-authority guard;
                                   per-ref metadata is a claim input; must
                                   consume element/expression fact-family
                                   provenance (missing/future => explicit
                                   unknown or loader refusal; marker alone is
                                   inert).
  cli/core/semantic/trace_common.py  driver_stats/width arithmetic;
                                   array_element handling.
  graph/models.py                  TraceNode width/signed/extra; provenance
                                   marker; snapshot serialization.
  snapshot_manager.py              SNAPSHOT_VERSION 1.0; payload markers.
  cache/ast_cache.py               CACHE_VERSION 5.17.
  cache/build_identity.py          GRAPH_SEMANTICS_VERSION 74.
  tools/check_graph_fingerprint.py / graph_snapshot.py  baseline/fingerprint.

tests / contracts:
  test_p215_3_2b_bus_takeover.py   p[0] coarse control; multidim whole refusal.
  test_p215_3_2c_bus_fill_policy.py  whole-bus classes unchanged.
  test_p215_3_2d_constant_repeat.py  element-only destination refusal;
                                   element range repeat; multidim literal/repeat.
  test_p215_3_3a/b/c/d_*.py        layout/unknown/call/port controls.
  test_p215_4a/4b_*.py             query provenance controls.
  test_class_oop_truth.py / test_function_expression.py  class/function truth.
  docs/dev/SEMANTIC_CONTRACTS.md, WIDTH_CONVENTION.md, CACHE_CONTRACT.md,
  SNAPSHOT_SURFACE.md, P215_3_2_COVERAGE.md, PLAN/CURRENT_TODO/CLAIMS/INDEX
  (closure bookkeeping only; not edited by this card).
```

## 6. Explicit ownership boundaries / non-goals

- **P215.3.2f/g** own deletion of `target_cutover`, the `is_target_edge`
  whitelist, legacy `bit_expansion` production, and the dual producer. P215.3.2e
  only makes layout facts correct; it must not widen or delete those policies.
- **P215.4** owns removal of query fallbacks, provenance redesign, path/claim
  semantics and broader stats. P215.3.2e only supplies correct per-ref/element
  metadata and a minimal provenance guard for the facts it changes.
- **P215.5** owns snapshot v2, payload normalization and stale-snapshot re-save.
  P215.3.2e keeps `SNAPSHOT_VERSION = 1.0`; any additive marker is metadata,
  not v2.
- **P215.3.3d** owns port declaration layout, port node/edge agreement,
  `extra["width"]` mirroring and port census. P215.3.2e must not repair
  `is_port` nodes; element selects on ports keep the port authority layout.
- **P215.3.3c** owns call-assign destination identity. P215.3.2e may correct
  function return/task-argument/always **layout**, but must not re-open the
  call-assign destination claim or 5b/5c placeholders.
- **P215.3.2d class 3** owns literal/replication endpoints. P215.3.2e must not
  silently widen `_destination_layout_ready`; element-only destinations and
  element-only replication remain refused until P215.3.2f/g.
- **Not owned**: lint/simulation/physical design, interactive UI, typo ranking.

Residual ownership (from P215.3.3d and this design):

```text
array element identity                         P215.3.2e milestone 3.2e-1
N-MISSING-PARENT declared-port parent control  stays P215.3.3d/P215.5 (do not
                                               re-home); 3.2e adds a separate
                                               non-port element parent control
                                               and asserts no port shadow
old-snapshot port_derived tagging              remains P215.5 (snapshot re-save)
                                               + P215.3.2f/g cleanup; not 3.2e
P-ENDPOINT-STATS ownership intent              endpoint binder/stats are
                                               consumers, not layout producers;
                                               3.2e only asserts known stats
                                               unchanged and unknown not
                                               fabricated; stats redesign is
                                               P215.4
function definition inside generate            P215.3.2e milestone 3.2e-2,
                                               conditional on the Stage-3
                                               feasibility probe below
call-argument/function-return folded identity  P215.3.2e milestone 3.2e-2
class-property width syntax fallback           P215.3.2e milestone 3.2e-2;
                                               duplicate writer is deleted
generate-parent trailing parser                P215.3.2e milestone 3.2e-1
                                               (layout authority boundary only;
                                               `_is_whole_declaration_destination`
                                               and `_replication_ref` unchanged);
                                               display rendering may follow
manual DriverRef field loss                    P215.3.2e milestone 3.2e-1
                                               (factory); manually constructed
                                               always/function/struct producers
                                               are tested in 3.2e-2
interface-member element select                control in 3.2e-1; nested/array
                                               member keys remain explicit
                                               unknown + registered residual
packed struct member element select             control in 3.2e-1; struct member
                                               width stays the struct pass owner
3-D unpacked element                            control in 3.2e-1; canonical
                                               address or explicit unknown
signed function return                         control in 3.2e-2
live coarse element claim                      3.2e-1 regression; coarse is not
                                               bit-exact verified
P2-8 feasibility                               Stage-3 probe before 3.2e-2:
                                               if a generate-local callee symbol
                                               is unavailable, emit explicit
                                               unknown and register the residual;
                                               do not claim the residual closed
```

## 7. Shared mechanism decision

Use **one select-aware semantic layout path** and **one per-leaf metadata walk**:

1. Replace the `value.symbol`-only select layout with a select resolver that
   consumes the semantic expression node's own result type:
   - `result_ty = expr.type`;
   - `width, signed = _type_layout(result_ty)`;
   - `remaining_dims = _packed_dimensions(result_ty)`;
   - `value_ty = value.type`;
   - classify: unpacked value -> element/array element; packed value with one
     packed dim and scalar result -> bit; packed value with remaining dims ->
     element; unresolved -> explicit unknown and structural select kind.
   - `base_id` is the immediate `value` path, so nested identities stack
     (`q[0][0]`, parent `q[0]`; `q[0][0][3]`, base `q[0][0]`).
2. Build `RefMeta` for every leaf of an expression (concat/cast/ternary/call),
   not only when `len(refs) == 1`. Keep expression-level result width separate
   from per-leaf declared/selected width. This becomes the single input for
   source-node layout and `DriverRef`.
3. Add one `DriverRef` factory family:
   - `DriverRef.from_meta(meta)` (preferred);
   - a factory for node-only facts that requires `packed_dims`, `select`,
     `array_element` explicitly and never defaults them;
   - `packed_dims` serializes when `!= 1` (preserve 0).
   In 3.2e-1, use the factory for the continuous-select consumer and factory
   unit round-trip; migrate the always/function/struct manual producers in
   3.2e-2 (their placeholder nodes have no slice-1 layout fact). Do not add a
   second contract type.
4. **Single writer and transport (P1-1 / P2-A / P2-B).** `apply_ref_layout` is
   the only writer of element/select width/signed/parent/select/packed_dims/
   array facts. It is called at the authoritative node creation point from the
   `RefMeta` produced by `resolve_expr` (assign/always) or from the node-only
   fact created at that same point (function/struct/class). **P2-A** it walks
   `RefMeta.parents` and materializes every intermediate element level from its
   own semantic result width. **P2-B** it owns `parent`; later passes only fill
   it when absent. The fact is stored on the node (`width/signed`,
   `extra["layout_source"]`, `extra["layout_ref"]`); no second global canonical-
   id map. The writer is idempotent: a second known call is a no-op, an unknown
   call never overwrites known, and the later passes below cannot change the
   value. **P2-C** it never writes `None` over an existing `(0,0)`, so a known
   whole scalar is not inflated to unknown.
5. **Later passes are read-only/no-op on element width (P1-1).**
   `bit_select_handler`, `bit_expansion` element child handling and
   `graph_builder._fix_array_element_widths` may keep structural duties
   (fill-if-absent parent, BIT_SELECT, `is_array`, `array_element`) but must not
   write element/select width or signed on a `layout_source="semantic"` node.
   Their old width assignments are guarded/deleted, not reordered.
   `iter_bit_selects.element_width` is a read-only cross-check, not a second
   writer.
6. Make assign source/destination node creation use the per-leaf `RefMeta` map
   (by canonical ref id) instead of `_declared_layout(name)` /
   `trailing_bit_slice(name)` for selected refs. `_declared_layout` may remain
   only for a whole declaration path with a semantic whole-declaration key.
   `_is_whole_declaration_destination` (3.3c admission) and `_replication_ref`
   are not changed by this replacement and remain 3.3c-owned; the parser is
   display-rendering-only for the RHS/LHS `bit_slice` paths.
7. Class property, function return/formal and struct member layouts use the
   same `_symbol_layout/_type_layout` helpers (no new width parser). **Delete**
   the `bit_select_handler` class-property syntax/default writer; do not merge
   it. Function declaration lookup becomes scope-aware; if it cannot be
   resolved, the expansion is explicit unknown/diagnostic, not a silent empty
   result. A Stage-3 feasibility probe precedes 3.2e-2 for generate-local
   functions.

One shared authority, one writer, no duplicated layout logic; no per-caller
patches.

## 8. Version, snapshot, build identity and test plan

### 8.1 Recommended versions

```text
milestone 3.2e-1: CACHE_VERSION 5.17 -> 5.18; GRAPH_SEMANTICS_VERSION 74 -> 75.
         Reason: element nodes move from (1,0)/BIT to semantic element
         width/COARSE, and per-leaf DriverRef metadata changes.
milestone 3.2e-2: CACHE_VERSION 5.18 -> 5.19; GRAPH_SEMANTICS_VERSION 75 -> 76.
         Reason: function/always/struct/class-property node widths/signedness
         and return/argument nodes change.
SNAPSHOT_VERSION: stays 1.0.
```

Use additive payload metadata, not a `SignalGraph.to_dict` schema field
(P215.3.3d precedent, `graph/models.py:29,32-45,448-449,1001-1024`):

```text
milestone 3.2e-1 owns BOTH fact families:
  element_layout_authority    = "p215.3.2e-element-v1"
  expression_layout_authority = "p215.3.2e-expr-v1"
milestone 3.2e-2 owns procedural/class-property layout:
  procedural_layout_authority = "p215.3.2e-proc-v1"
fresh graph/snapshot -> exact marker; missing/unknown/future -> legacy for that
fact family. Cache hydrate uses the already-required manifest.graph_semantics.
graph cache identity rejects 5.17/74 after 3.2e-1 and 5.18/75 after 3.2e-2.
```

**Consuming rule (P1-2, mandatory).** A marker is not evidence by itself.
`query/verification.py` must read the graph's fact-family provenance and, when
the relevant marker is absent/unknown/future, force element/expression (and
procedural/class for 3.2e-2) layout facts to explicit unknown in the claim
path. The contained alternative is to reject the snapshot at load time (or
upgrade it by re-elaboration); an inert payload marker that the claim path
never reads is not acceptable, because the existing
`port_layout_authority` precedent is not consumed there and node widths such
as `(1,0)` are not `None` (`query/verification.py:96-134` currently decides
unknown from `width is None`). A stale 1.0 snapshot with an element node
`(1,0)` and no marker must not verify a 1-bit element claim. This minimal
guard is not P215.4 fallback removal; P215.4 still owns the broader redesign.
**P2-F (scoped)**: the 3.2e-1 guard (`_legacy_element_claim_unknown` /
`_legacy_expression_claim_unknown`) is deliberately consumed only by the claim
path in `query/verification.py`. Projection/stats (`driver_stats` in
`cli/core/semantic/trace_common.py`) keep reading the loaded width and are
registered to P215.4; 3.2e-1 does not add a second stats-side classifier.

If the re-review rejects the three markers, the contained alternative is one
`class4_layout_authority = "p215.3.2e-v1"` plus the same per-fact consuming
rule, or a P215.5 snapshot-version expansion. Do not silently claim stale
snapshots are fresh.

### 8.2 Baseline / fingerprint / snapshots

- Do not assume the fingerprint is unchanged. Measure
  `python3 tools/check_graph_fingerprint.py --check` and
  `check_graph_fingerprint` on the implementation tree; enumerate any
  width/precision/extra diff.
- Re-capture `sim/tests/golden/graph_baseline/*.json` only with a per-field
  diff that matches the matrix. If a baseline contains a multidim element,
  function/always node or class property, enumerate its width/signed/extra
  change explicitly. Do not bless an unrelated diff.
- Snapshot 1.0 remains loadable. Legacy snapshots must not produce false
  verified element/expression claims; enforcement is loader/query policy, not
  prose.

### 8.3 Test plan (required stage gate)

Add:

```text
sim/tests/unit/test_p215_3_2e_element_select_layout.py
  E-PACKED2 / E-PACKED3 / E-PACKED3-BIT / E-RANGE3 / E-UNPACKED-ELEM /
  E-UNPACKED-SUBELEM / E-ARRAY-SCALAR / E-DYNAMIC / E-UNKNOWN / E-PORT /
  E-GEN / E-PARENT / E-CONCAT / E-CAST / E-TERNARY / E-DRIVERREF /
  IDEMPOTENCE-WIDTH / PACKED-DIMS-ROUNDTRIP / E-INTERFACE-ELEM /
  E-STRUCT-ELEM / E-UNPACKED3 / CLASS3-PARITY / STALE-SNAPSHOT /
  LIVE-COARSE; plus N-* negative controls and K-KNOWN reuse.

sim/tests/unit/test_p215_3_2e_function_always_layout.py
  F-RETURN / F-RETURN-SIGNED / F-RETURN-SCALAR / F-RETURN-UNKNOWN / F-ARGS /
  F-GEN-FUNC / F-TASK-OUT / A-WHOLE / A-SELECTED / S-MEMBER / C-PROP /
  C-PROP-REAL / C-PROP-UNKNOWN / C-PROP-TWO-BUILD; plus existing
  function/class/always truth controls.
```

Mandatory non-vacuity and proof tests:

- **IDEMPOTENCE-WIDTH**: capture an element node width immediately after the
  authoritative writer, then after `bit_select_handler`, after
  `bit_expansion`, and after `graph_builder` array processing; all four values
  must be identical. Build twice and compare. A test that only checks the final
  graph is insufficient.
- **STALE-SNAPSHOT**: load/synthesize a 1.0 payload with element width `(1,0)`
  and no element/expression marker; assert the claim is `unknown` (or the
  loader refuses/upgrades), never `verified`. A marked fresh snapshot with the
  same fixture uses width `None` only.
- **LIVE-COARSE**: a fresh coarse element with known `(7,0)` must not yield a
  bit-exact verified claim without a typed bit path.
- **C-PROP-REAL/C-PROP-UNKNOWN**: two builds must end at `(None,None)`, not
  preserve a syntax/default `(0,0)`.
- **PACKED-DIMS-ROUNDTRIP**: `packed_dims` 2/1/0 round-trips through
  `DriverRef.to_dict/from_dict`, cache and snapshot.
- **CLASS3-PARITY**: whole-multidim refused, element-only destination/repeat
  refused, explicit element range accepted; `_destination_layout_ready` output
  unchanged.
- **E-DRIVERREF**: factory unit round-trip plus a continuous select consumer;
  always/function/struct manual producers are deferred to 3.2e-2.
- N-MISSING-PARENT: add a separate non-port element parent behavioural test;
  the declared-port parent control remains P215.3.3d/P215.5 and is not replaced.

Adapt only tests whose asserted behavior this item deliberately changes; list
each adaptation in the implementation record. Do not skip/xfail. For every
row that claims a fix, the new test must fail on the pre-change tree.

Run:

```text
targeted new tests + affected P215.3.2b/c/d, P215.3.3a/b/c/d, P215.4a/4b,
class/function truth regressions;
static gates: mypy, mypy-coverage, semantic-regex scanner, stats completeness,
graph fingerprint, docs/plan/ledger, line budget, CRAP, lint;
required static no-pytest gate.
```

Full canonical is deferred to the series end/P215.6 per user instruction; it
is not the stage gate for this item.

## 9. Recommended decomposition and bounded first slice

The class contains at least four independent semantic axes:

```text
A. select/element identity and layout (q[0][0], m[0][1], p[0], nested ranges)
B. per-leaf expression/DriverRef metadata (concat/cast/ternary/manual paths)
C. function/task/always/struct layout and function-in-generate scope
D. class-property layout (semantic vs syntax producer)
```

Recommendation and plan representation (explicit):

```text
The scheduler keeps ONE leaf P215.3.2e (no child plan leaves). The card records
two milestones inside that leaf:
  3.2e-1  A + B + generate-parent layout boundary + DriverRef factory plumbing
          + element/expression fact-family markers and consuming rule.
          Bounded: one select resolver, one per-leaf walk, one writer
          (apply_ref_layout), one factory family; later element/array passes
          are read-only/no-op on width; no function/always/class-property
          layout takeover; no bit producer change; no query redesign.
  3.2e-2  C + D, consuming the 3.2e-1 resolver; procedural/class-property
          marker; manual always/function/struct DriverRef migration; Stage-3
          function-in-generate feasibility probe before claiming expansion.
P215.3.2e remains `进行中` and closes only when both milestones are closed and
reviewed. A WIP review gates the transition after 3.2e-1. P215.3.2f/g and
P215.4 remain blocked on the parent P215.3.2e, never on 3.2e-1 alone. The
scheduler owns the PLAN edit/re-stamp; this design card does not edit PLAN.
```

Why the first slice is the right boundary:

- It closes the concrete, observable class-4 gap (q[0][0]/m[0][1]/p[0]) with a
  single shared mechanism and executable regressions.
- It removes the name-parser layout authority for selects and the (1,0)
  placeholder before function/always/class layout is touched, so later slices
  do not have to patch around wrong select facts.
- It is prerequisite work for C/D (function returns and always destinations can
  be elements), so it does not become a parallel layout implementation.
- It does not swallow 3.2f/g (no whitelist/legacy deletion), P215.4 (no query
  fallback removal), or P215.5 (no snapshot v2).

If the scheduler rejects the milestone representation, implement in the same
order as one leaf but keep the same gates and stop after 3.2e-1 for an
independent WIP review before starting C/D. Do not attempt all four axes in one
unreviewed round. For function-in-generate (P2-8), run the Stage-3 feasibility
probe first; if a generate-local callee symbol is not available, keep the
destination/return facts explicit unknown and register the residual rather than
claiming the milestone closed.

## 10. Closure criteria

- All acceptance rows above pass on the fixed tree; rows claiming a fix fail on
  the unfixed tree.
- One shared select/per-leaf layout authority and one `apply_ref_layout`
  writer; later element/array passes prove width no-op; no duplicate width
  producer; no name/width guess; explicit unknown preserved.
- `(0,0)` provenance distinguishes a semantic scalar from a syntax/default
  placeholder; the duplicate class-property writer is deleted; C-PROP-REAL/
  C-PROP-UNKNOWN reach `None` after two builds.
- Element/expression (3.2e-1) and procedural/class-property (3.2e-2) markers
  have a consuming query/verification rule; stale-snapshot and live-coarse
  claims are `unknown`, not verified.
- Port authority, call-assign destination authority, class-3 producer policy,
  query fallback removal and snapshot v2 remain untouched (negative controls).
- `DriverRef` factory preserves select/packed_dims/array_element and
  `packed_dims=0`; manual sites migrate in 3.2e-2; known class-1/3/port/
  element-repeat results unchanged.
- Element/function/class/always regressions and affected P215.3.2/3.3/4 tests
  pass; static gates pass; required stage gate green.
- Cache/graph versions and additive snapshot markers are documented and tested;
  fingerprint/baselines measured and enumerated.
- Independent design re-review of the r2 deltas, WIP review and final
  frozen-tree/closure review have no open P0/P1. Milestone 3.2e-1 closure does
  not close P215.3.2e and does not unblock P215.3.2f/g/P215.4.
- No PLAN/CLAIMS/INDEX/current-todo edit is made by this design card; scheduler
  bookkeeping happens at the normal closure step.

## 11. Open questions / risks / readiness

1. **Split representation.** Approve one leaf `P215.3.2e` with milestones
   3.2e-1/3.2e-2 and a WIP review between them; only the parent unblocks
   P215.3.2f/g/P215.4. The scheduler owns the PLAN edit/re-stamp.
2. **Element endpoint policy.** Confirm element selects stay COARSE
   layout/identity facts (8-bit node/DriverRef), not a new bit producer; bit
   expansion remains P215.3.2f/g or later. This preserves the P215.3.2b
   no-fabricated-bit contract.
3. **`packed_dims` semantics.** Confirm "remaining packed dimensions of the
   selected result" (q[0] -> 2, q[0][0] -> 1, q[0][0][3] -> 0), array_element
   only for a select directly on an unpacked array, and serialization whenever
   `packed_dims != 1` (preserve 0). Class-3 parity rows are mandatory.
4. **Class-3 boundary.** Confirm element-only destinations/replication stay
   refused; `_destination_layout_ready` output is unchanged; no accidental
   producer expansion.
5. **Snapshot markers and consuming rule.** Confirm element + expression are
   both 3.2e-1 marker families and procedural/class-property is 3.2e-2; the
   claim path must consume them (explicit unknown or loader refusal) and the
   stale-snapshot/live-coarse regressions are required. Marker-only embedding
   is rejected.
6. **Function-in-generate feasibility.** Run the Stage-3 probe before 3.2e-2.
   If the callee symbol is unavailable, explicit unknown + registered residual;
   do not claim the PLAN residual closed by a vacuous "no edge" pass.
7. **Class-property `(0,0)` provenance.** Confirm the syntax/default writer is
   deleted (not merged), semantic scalar `(0,0)` is provenance-tagged, and
   C-PROP-REAL/C-PROP-UNKNOWN reach `None` after two builds.
8. **Trailing parser scope.** Confirm 3.2e-1 changes `_declared_layout` only;
   `_is_whole_declaration_destination` (3.3c admission) and `_replication_ref`
   remain unchanged and 3.3c-owned; the parser is display-rendering-only
   elsewhere.
9. **P-ENDPOINT-STATS.** Consumer-only ownership: binder/stats read layout;
   3.2e asserts known stats unchanged/unknown not fabricated; P215.4 owns
   broader stats/query semantics.
10. **Residual from 3.3d.** The declared-port N-MISSING-PARENT control stays
    P215.3.3d/P215.5; 3.2e adds a separate non-port element parent control.
    Old-snapshot `port_derived` tagging stays P215.5/P215.3.2f.

**Readiness**: r2 addresses P1-1/P1-2/P1-3 and incorporates/registers all P2
items; it is ready for a bounded independent design **re-review** of the
deltas. Implementation is not authorized before that re-review closes P0/P1;
no code/test/PLAN/CLAIMS/INDEX change has been made.

## 12. Review disposition (r2)

```text
review target: 04934c21 (NOT READY; P0=0 / P1=3 / P2=10)
report:        /tmp/p215_3_2e_design_review.md

P1-1  resolved: §3 "single writer" block and §7.4-7.5 designate
      apply_ref_layout as the sole writer/transport; bit_select_handler,
      bit_expansion and graph_builder are read-only/no-op on width; matrix
      IDEMPOTENCE-WIDTH + §8.3 require before/after pass and two-build tests.
P1-2  resolved: §8.1 assigns element + expression markers to 3.2e-1 and
      procedural/class-property to 3.2e-2; adds a mandatory consuming
      query/verification rule (explicit unknown or loader refusal) and
      STALE-SNAPSHOT/LIVE-COARSE regressions.
P1-3  resolved: §3 precedence splits semantic scalar (0,0) from syntax/default
      (0,0) via extra["layout_source"]; §5/§7 delete the duplicate class
      property writer; C-PROP-REAL/C-PROP-UNKNOWN/TWO-BUILD assert None.
P2-1  incorporated: E-DYNAMIC expects (7,0), dynamic=True, coarse.
P2-2  incorporated: packed_dims serialized when != 1; PACKED-DIMS-ROUNDTRIP.
P2-3  incorporated: E-DRIVERREF narrowed to factory unit + continuous select;
      always/function/struct manual migration deferred to 3.2e-2; class-3
      readiness parity asserted.
P2-4  incorporated: CLASS3-PARITY row; remaining-dims definition and
      _destination_layout_ready/`_replication_ref` unchanged.
P2-5  incorporated: E-PACKED3-BIT current wording corrected; gap is the parent
      chain width None, not the bit identity.
P2-6  incorporated: trailing parser consumers enumerated in §5; only
      _declared_layout changes; 3.3c admission and _replication_ref unchanged.
P2-7  incorporated: declared-port N-MISSING-PARENT control stays 3.3d/P215.5;
      3.2e adds a separate non-port element parent control.
P2-8  registered/conditional: Stage-3 feasibility probe before 3.2e-2; explicit
      unknown + residual if unavailable; no vacuous closure claim.
P2-9  incorporated: E-INTERFACE-ELEM / E-STRUCT-ELEM / E-UNPACKED3 /
      F-RETURN-SIGNED rows, with residuals for unsupported nested/array keys.
P2-10 incorporated: LIVE-COARSE regression; coarse known width is not a
      bit-exact verified claim.
```

## 13. Implementation-batch P2 closure (3.2e-1)

```text
review target: 1cb6d426 (READY WITH CAVEATS; P0=0 / P1=0 / P2=6)
report:        docs/validation/reviews/2026-12-17_1cb6d426_design_rereview.md

P2-A  closed by mechanism: apply_ref_layout recursively materializes every
      RefMeta.parents level from its own semantic result width (q[1]=16b,
      q[1][1]=8b); E-PACKED3-BIT asserts the parent/grandparent widths and
      IDEMPOTENCE-WIDTH covers the writer. No residual needed.
P2-B  closed: parent is owned by apply_ref_layout; bit_select_handler /
      bit_expansion only fill parent when absent. N-ELEMENT-PARENT control plus
      IDEMPOTENCE-WIDTH.
P2-C  closed: the "(0,0) may become None" rule is scoped to element/select/
      class facts; apply_ref_layout never writes None over an existing (0,0);
      a known whole scalar is preserved on a map-incomplete build. K-KNOWN
      whole-scalar control.
P2-D  scheduler bookkeeping only; this card does not edit PLAN/TODO/INDEX.
P2-E  stays 3.2e-2 (STALE-SNAPSHOT-PROC to be added there).
P2-F  scoped: the element/expression marker guard is consumed by the claim path
      only; stats/projection redesign stays P215.4.
```

## 14. WIP-review closure (3.2e-1)

```text
WIP target: 0df17625 (READY WITH CAVEATS; P0=0 / P1=0 / W-P2=10)
report:     /tmp/p215_3_2e_wip_review.md (not edited here)

W-P2-1 closed (adaptations recorded, not hidden):
      (a) struct-member whole copies `din->p1.data` and `p2.data->dout` move
          binding_unavailable -> bound because per-leaf DriverRef metadata now
          carries the whole member source width/base id.  Proof: both edges are
          port-involved BUS/COARSE, `is_target_edge == False`, no typed BIT
          edge, missing_driver count unchanged (16).  No class-3/cutover
          widening (test_p215_2_6_parity).
      (b) 5d selected LHS `z[3:0]` moves (1,0) -> (3,0) semantic range layout;
          5b/5c non-claimed destinations remain explicit None
          (test_p215_3_3c_call_assign_layout).
W-P2-2 closed: IDEMPOTENCE-WIDTH now captures the element width at the real
      pass boundaries (extraction -> bit_expansion -> slice_expansion ->
      graph array -> bit_select_handler), not only final builds/re-calls.
W-P2-3 closed: STALE single-level `p[0]` with its parent is unknown, and the
      older payload shape with no `resolved_driver` is also forced unknown when
      `legacy_expression_layout` is set (no false-verified path remains).
      **Conservative scope (P2-B round 3)**: on a marker-less legacy snapshot,
      every claim-relevant DRIVER edge without `resolved_driver` forces unknown
      for **all** such claims, including whole-signal copies.  This is accepted
      per design §8.1; fresh marked graphs are unchanged (control test).
W-P2-4 closed: `bit_select_handler`/`bit_expansion`/`graph_builder.
      _fix_array_element_widths` all use `has_authoritative_layout` so
      `semantic` and explicit `unknown` are read-only on width (structural
      parent/array_element still applied).  The array pass also restored the
      placeholder condition (`node.width in (None,(1,0))`), so an untagged
      known-width child is never overwritten by the parent.  Tests cover a
      known-width parent + unknown child, an untagged known-width child, a
      plain placeholder backfill, and the all-passes unknown case.
W-P2-5 closed: LIVE-COARSE now also asserts the bit claim verdict is not
      `verified` (and the whole-element driver claim is verified).
W-P2-6 closed: E-INTERFACE-ELEM pins the positive explicit-member shape
      (`p[0]=(7,0)`, parent `u_if.p` 16b, unsupported whole port None).
W-P2-7 closed: CLASS3-PARITY adds the explicit element-range leg
      (`select=="range"` -> ready True) beside whole/element/multidim.
W-P2-8 closed by doc: `DriverRef.from_node_fact` is marked reserved for 3.2e-2,
      not a live producer yet.
W-P2-9 closed: adapted test names now match their assertions.
W-P2-10 closed: trailing-parser wording is "admission use unchanged and
      3.3c-owned", not "display-only" for `_is_whole_declaration_destination` /
      `_replication_ref`.
```

## 15. Milestone 3.2e-1 closure

```text
status:          CLOSED milestone 3.2e-1; parent P215.3.2e remains IN PROGRESS for 3.2e-2
target HEAD:     374f23ef
required gate:   /tmp/gate_p215_3_2e_1_required2.log sha256 bf9c788d…
                 243 required tests passed; static no-pytest gate all pass
                 fingerprint 3210c995c545; cache 5.18/graph 75/snapshot 1.0
code/test/tool:  1dbea5b9..374f23ef b733285e…
full diff:       534e84db…
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=3 at 374f23ef;
                 docs/validation/reviews/2026-12-17_374f23ef_closure.md
                 sha256 bbc81d27…; safe to close milestone 3.2e-1
C-249:           verified
final addendum:  READY P0=0/P1=0/P2=1 (stale PLAN closure note); docs-only
                 fix; code/test/tool unchanged;
                 docs/validation/reviews/2026-12-17_594ebb6b_final_addendum.md
next:            3.2e-2 (function/always/struct/class-property layout) in same
                 P215.3.2e leaf; P215.3.2f/g/P215.4 remain blocked on parent
```

## 16. P215.3.2e final closure

```text
status:          CLOSED as a PLAN item (both milestones closed)
target HEAD:     df0ec7c7
required gate:  /tmp/gate_p215_3_2e_2_required2.log sha256 20edcb1f…
                 290 required tests passed; static no-pytest gate all pass
                 fingerprint 3210c995c545; cache 5.19/graph 76/snapshot 1.0
final closure:  READY WITH CAVEATS P0=0/P1=0 at df0ec7c7; artifact
                 docs/validation/reviews/2026-12-17_df0ec7c7_closure.md
                 sha256 aa0e1600…
tree binding:    3.2e-2 e85b568b..df0ec7c7 code/test/tool 073984aa…
                 overall P215.3.2e 1dbea5b9..df0ec7c7 code/test/tool eb359cd3…
C-250:           verified (C-249 remains milestone 3.2e-1)
residual:        task formal/output nodes not modeled (always-destination
                 interpretation registered); conservative legacy no-resolved_driver
                 unknown policy; full canonical deferred to P215.6
final addendum:  READY P0=0/P1=0/P2=1 (informational P2 count annotation);
                 docs-only; code/test/tool unchanged;
                 docs/validation/reviews/2026-12-17_e9492ecf_final_addendum.md
next:            PLAN current item P215.3.2f; P215.3.2g and P215.4 stay blocked
```
