# P215.3.2e — class 4: element/function/struct/always-aware layout handoff

> **Status**: design draft only (pre-implementation). No source, test, PLAN,
> CLAIMS, INDEX, cache-version, tool, or user-RTL change is included in this
> card. This document proposes a shared mechanism, a variant matrix and a
> bounded decomposition; implementation must wait for an independent,
> read-only design review (and, if split, a review of the first slice).
>
> **Profile**: arch_update.
> **Baseline**: worktree `69aba6d9`; cache `5.17` / graph semantics `74`
> (`cache/ast_cache.py:64`, `cache/build_identity.py:15`); snapshot `1.0`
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
> **Recommendation**: the item is too broad for one implementation round. Split
> into **3.2e-1 element/select layout + per-leaf metadata plumbing** (bounded
> first slice) and **3.2e-2 function/always/struct/class-property layout
> handoff**. P215.3.2e stays open until both slices close; P215.3.2f/g and
> P215.4 stay blocked on the parent item, not on the first slice. See
> [Recommended decomposition](#9-recommended-decomposition-and-bounded-first-slice).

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
                     Unknown remains explicit `None`; no (1,0), syntax default,
                     neighbour width or name heuristic. Port layout remains
                     P215.3.3d. Class-3 element/repeat/destination policy is not
                     widened by this item.
acceptance fixture:  E-PACKED2 / E-PACKED3 / E-PACKED3-BIT / E-RANGE3 /
                     E-UNPACKED-ELEM / E-UNPACKED-SUBELEM / E-ARRAY-SCALAR /
                     E-DYNAMIC / E-UNKNOWN / E-PORT / E-GEN / E-PARENT /
                     E-CONCAT / E-CAST / E-TERNARY / E-DRIVERREF /
                     F-RETURN / F-ARGS / F-GEN-FUNC / F-TASK-OUT /
                     A-WHOLE / A-SELECTED / S-MEMBER / C-PROP /
                     N-* negative controls / K-KNOWN rows (below).
baseline gate:       P215.3.3d required gate (105 tests + static no-pytest);
                     full canonical deferred to series end/P215.6.
variant matrix:      section 4.
consumer inventory:  section 5.
shared mechanism:    one select-aware RefMeta/layout resolver
                     (`scope_resolver` + `layout_resolver`) with per-leaf
                     metadata maps; one `DriverRef` factory family; one
                     class-property/function/member layout lookup over semantic
                     symbols. No second declaration map, no name/width guess,
                     no per-caller layout special case.
version/snapshot:    see section 8 (recommended 5.18/75 for slice 1;
                     5.19/76 for slice 2; snapshot 1.0 + additive markers, no v2).
closure dependency:  slice 1 depends only on 3.3a-d; slice 2 depends on
                     slice 1. P215.3.2f/g and P215.4 depend on the whole
                     P215.3.2e item, not on slice 1 alone.
design-review:       independent read-only design review required before code;
                     split/slice-1 approval is the first review question.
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
4. **Element width has several independent writers.** `bit_select_handler`
   writes parent/child widths from `signal_widths` and syntax defaults
   (`bit_select_handler.py:427-536`), `bit_expansion` overwrites only 1-bit
   element children (`:589-610`) and widens parents from select hints
   (`:558-570`), and `graph_builder._fix_array_element_widths` backfills
   unpacked array elements (`graph_builder.py:610-628`). None owns the
   element/select fact.
5. **`_declared_layout` uses a trailing-name parser as layout authority.**
   It returns `(1,0)` whenever the shared resolver misses and
   `trailing_bit_slice(name)` is non-empty (`assign_extractor.py:574-584`).
   `trailing_bit_slice` is a character parser (`extractors/_common.py:23-50`)
   and is also used by whole-declaration/call-destination admission
   (`assign_extractor.py:465-485`). A bare generate parent `G[0]` therefore
   looks like a select; a nested element `q[0][0]` gets the wrong placeholder.
6. **Class-property width has two disagreeing producers.**
   `class_graph_builder._property_width` uses semantic `bitWidth` (and returns
   `(0,bw-1)`, losing direction/signed) with a syntax fallback
   (`class_graph_builder.py:1694-1729`). `BitSelectHandler._extract_all_widths`
   independently scans syntax dimensions, defaults to `(0,0)`, and overwrites
   the existing node width (`bit_select_handler.py:108-169`).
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
  producer           = scope_resolver RefMeta | assign/source-node creator |
                       bit_select_handler | bit_expansion | graph_builder
                       array pass | always/function/struct creator |
                       class builder | DriverRef factory
  consumer           = node width/signed/parent/bit_range/extra |
                       DriverRef | endpoint binding/precision | endpoint
                       compiler | query bit/claim metadata | snapshot/cache
  state              = known | explicit unknown (None) | legacy (1,0)/(0,0)
                       placeholder | structural parent unknown | stale snapshot

Unique fact sources:
  whole declaration width/signed/packed_dims:
    semantic/exprs_drivers.get_signal_symbols -> layout_resolver.signal_layout
    -> scope_resolver._symbol_type/_type_layout (P215.3.3a/b).
  select layout:
    one select-aware resolver over the semantic expression node's own result
    type (not `value.symbol`). It returns the selected element/bit/range
    result layout, the immediate parent identity (`value` path), the select
    kind, the remaining packed dimensions and the unpacked-array fact.
  per-leaf expression metadata:
    one recursive walk of the semantic expression using the same select-aware
    resolver; each leaf ref gets its own width/signed/select/dynamic/packed
    dims. The expression-level result layout is not copied onto every leaf.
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
| 9 | dynamic select | dynamic=True; width/signed None unless the semantic result type is independently known; select kind preserved | explicit unknown/COARSE; no width guess |
| 10 | select result type unresolved | width/signed None; select kind from structure (element stays element, bit stays bit) | explicit unknown; no (1,0), no 1-bit fallback |
| 11 | missing symbol / map incomplete | width/signed None | explicit unknown; no map-miss invented width |
| 12 | multi-ref concat / cast / ternary | each leaf ref gets its own layout; conditions/arms keep their existing metadata | per-ref width/signed present; direct_copy/typed expansion unchanged |
| 13 | struct/union member | member layout from the packed-member pass / semantic member type | member node/edge unchanged; DriverRef packed dims preserved |
| 14 | class property | semantic property type width/signed; descending vector form | class node width/signed corrected once; duplicate syntax writer removed |
| 15 | function return | semantic returnType layout; scalar -> (0,0), packed -> (msb,lsb), unknown -> None | return node width/signed; no (1,0) |
| 16 | function/task formal argument | semantic formal type layout; unknown -> None | argument summary/mapping nodes; no (1,0) |
| 17 | always whole destination | shared declaration layout for a whole non-port destination | node width/signed; typed producer policy unchanged |
| 18 | always selected/element destination | select-aware layout (rows 2-8); port destination excluded | node width/select metadata; no port repair |
| 19 | generate-local destination | module-relative canonical identity; declaration lookup on the canonical path | no folded top.<name>; parent structural |
| 20 | bare generate parent `G[0]` | structural parent, no declaration/select fact | width/signed None; not a select, not (1,0) |
| 21 | existing node already known | preserve when the new fact is unknown; known repairs None/(1,0) for non-port data nodes | unknown never overwrites known |
| 22 | existing port node | port authority owns it; select/member layout must not repair it | 3.3d boundary preserved |
| 23 | stale/legacy snapshot for element/expression facts | legacy marker -> conservative unknown for element/expression layout claims | no false verified; section 8 |

Unknown / missing propagation:
  `None` is the P215.1/P215.3.3b explicit-unknown sentinel. It is not a 1-bit
  value and not COARSE. An unresolved select/function/class/member layout must
  not become (1,0), (0,0), a syntax width, a connected-signal width, a select
  index width, or a name-derived value. A known existing width is preserved
  when a later producer returns unknown. Structural parents and unresolved
  generate paths remain width/signed None.

Existing-node precedence (non-port data nodes):
  new node + known fact              -> create with the fact
  existing None/(1,0) + known fact   -> write known width/signed
  existing known + known fact        -> preserve existing known (idempotent)
  existing known + unknown fact      -> preserve existing known
  existing (0,0)                     -> canonical known scalar, not a placeholder
  is_port=True                       -> refuse generic/select repair (3.3d)
  element node already correct       -> no-op (idempotence test builds twice)

Negative-space controls:
  - p[0]/q[0][0]/m[0][1] must not be 1-bit/(1,0)/BitRef; they are element
    endpoints with the semantic result width.
  - q[0][0][3] must be a bit of the 8-bit element, not an 8-bit element.
  - a packed element must not be widened to the whole multidimensional packed
    value; a whole multidim copy still has no flat bit identity.
  - an unpacked scalar element must not adopt a vector width; an unpacked
    vector element must not adopt the array count.
  - a dynamic select must not acquire a guessed width or bit identity.
  - a port element/select must not be repaired by the element resolver.
  - a class-3 element-only destination/repeat must stay refused; this item does
    not widen `cutover_contract`/`is_target_edge`.
  - a bare generate parent must not be parsed into a select.
  - whole known declarations, struct whole copies, known ports and existing
    class-3 literal/repeat results stay value-for-value unchanged.

Forbidden:
  no `value.symbol`-only select layout; no `width or (1,0)`; no syntax/default
  width; no name-prefix/suffix repair; no second declaration map; no select
  re-parse from node-id strings when semantic select metadata exists; no
  per-caller width special case; no element bit expansion disguised as a width
  fix; no port repair; no query fallback deletion; no golden refresh/skip to
  hide a changed width/precision; no snapshot v2 in this item.
```

## 4. Variant matrix

Rows are split by the recommended slices. `Current` is the observed baseline at
`69aba6d9`; `Target` is the contract. Rows marked *(fails)* must fail on the
pre-change tree when they claim a fix.

### 4.1 Slice 1 — element/select layout + per-leaf metadata

| # | Input / probe | Current | Target / fixture idea | Negative control |
|---|---|---|---|---|
| E-PACKED2 | `logic [1:0][7:0] p; logic [7:0] y; assign y=p[0];` | node `top.p[0]` (1,0); DriverRef width (7,0); coarse edge | node `(7,0)`; DriverRef width/signed agree; element select; coarse edge; no `top.p[0][i]` fabricated | `_bit_edges` unchanged; fanin still `top.p`, not a fabricated bit |
| E-PACKED3 | `logic [1:0][1:0][7:0] q; assign y=q[1][1];` | node (1,0), BIT `BitRef(top.q[1],1)` *(fails)* | node `(7,0)`, select element, precision COARSE, parent `top.q[1]` | no `top.q[1][1][i]`; no parent widening |
| E-PACKED3-BIT | `assign y = q[1][1][3];` | either missing or wrong base | `BitRef(top.q[1][1],3)`, node parent `top.q[1][1]`, width (0,0) | not an 8-bit element |
| E-RANGE3 | `logic [7:0] r; assign r={2{a[1][3:0]}};` | existing exact RepeatRef(range) | unchanged exact plan/fanin (K-KNOWN) | must not regress to coarse |
| E-UNPACKED-ELEM | `logic [1:0][7:0] m[2]; assign w=m[0];` | node (15,0), array_element | unchanged `(15,0)`, array_element, coarse | do not adopt array count `(1,0)` |
| E-UNPACKED-SUBELEM | `assign z=m[0][1];` | node (1,0), BIT `BitRef(top.m[0],1)` *(fails)* | node `(7,0)`, select element, COARSE, parent `top.m[0]` | not BitRef; no array count |
| E-ARRAY-SCALAR | `logic s[2]; assign y=s[0];` | scalar unpacked element | width (0,0), array_element, coarse | must not become 8-bit/element-vector |
| E-DYNAMIC | `assign y=q[i][0];` | dynamic | width/signed None where unresolved; dynamic True; no fabricated bit | no const-index width guess |
| E-UNKNOWN | `real rr[2]; assign y=rr[0];` | unsupported | width/signed None; explicit unknown | no (1,0)/(0,0) |
| E-PORT | `input logic [1:0][7:0] p; assign y=p[0];` | port authority | port node unchanged; element child is not a port repair | P-PORT-CENSUS-style no port shadow |
| E-GEN | generate-local `g[0].q[1][1]` | folded/wrong name possible | canonical `top.g[0].q[1][1]`; parent canonical; no `top.q...` twin | no folded top name |
| E-PARENT | bare `G[0]` structural parent | trailing parser may return `(1,0)` | structural parent None; not a select | `_declared_layout` must not parse it |
| E-CONCAT | `assign y={a[0], b[1]};` | per-ref width/signed None | each leaf ref has its own width/signed; concat identity unchanged | no expression-level width copied to both |
| E-CAST | `assign y=$signed(a);` | cast leaf metadata None | leaf `a` keeps declared width/signed; cast remains expression-level | no fabricated typed plan; direct_copy unchanged |
| E-TERNARY | `assign y=sel ? q[0][0] : r[1];` | arm metadata None | both leaves element/bit layout; conditions/arms unchanged | drivers/conditions unchanged |
| E-DRIVERREF | always/function/struct source built manually | `packed_dims` dropped | single `DriverRef` factory preserves select/packed_dims/array_element | known class-1/3 edges unchanged |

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

### 4.2 Slice 2 — function / always / struct / class-property layout

| # | Input / probe | Current | Target / fixture idea | Negative control |
|---|---|---|---|---|
| F-RETURN | `function [7:0] f(...); assign y=f(a);` | return node `top.f` (1,0) | semantic return layout `(7,0)`/signed; node/DriverRef agree | call-assign destination identity unchanged |
| F-RETURN-SCALAR | scalar function | `(1,0)` placeholder | `(0,0)` scalar | no 2-bit placeholder |
| F-RETURN-UNKNOWN | function returning unresolved type | (1,0) | width/signed None; explicit unknown | no syntax fallback |
| F-ARGS | function argument summary/mapping nodes | (1,0) | formal argument layout; unknown -> None | summary edges unchanged |
| F-GEN-FUNC | function declared inside a generate block and invoked there | not expanded; destination may be known but invocation edges absent | semantic callee resolution expands the active generate function; canonical identity; missing expansion is explicit unknown/residual | no name scan across unrelated scopes |
| F-TASK-OUT | `always_comb t(a,y);` task output | (1,0) | formal output layout; unknown -> None | task output is not the call-assign destination path |
| A-WHOLE | `always_comb b=a;` whole vectors | destination pre-created; always whole copy stays legacy | destination width `(7,0)`; typed-producer ownership unchanged (still not `is_target_edge`) | legacy bit shape unchanged |
| A-SELECTED | `always_comb b[3:0]=q[0][0][3:0];` | selected node width may be (1,0) | select/range layout from slice 1; parent element width 8 | no bit expansion takeover |
| S-MEMBER | struct/union member whole copy | member widths known; manual DriverRef drops dims | member layout preserved; DriverRef factory preserves packed dims/select | whole packed struct copy remains class 1 |
| C-PROP | `class c; logic [7:0] p; endclass` | class node width `(0,7)` from `_property_width` and/or `(0,0)` from syntax writer | one semantic property layout `(7,0)`/signed; idempotent | no syntax/default `(0,0)`; no overwrite by a second writer |
| C-PROP-UNKNOWN | unsupported/real property | `(0,0)` | width/signed None | no silent 1-bit |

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
                                   repair_known_layout.

assign / source-node layout:
  extractors/assign_extractor.py   _declared_layout (trailing parser + (1,0));
                                   _is_whole_declaration_destination;
                                   _prepare_lhs_and_dst; _build_simple_edge_signals
                                   and _build_ternary_edge_signals (source node
                                   width from name); _attach_driver_contract /
                                   _driver_for_edge (per-ref map); _replication_ref.

element / bit select producers:
  extractors/_common.py            trailing_bit_slice (name parser);
                                   iter_bit_selects BitSelectHit.element_width.
  bit_select_handler.py            _extract_all_widths (port + class syntax;
                                   class property fallback); signal_widths;
                                   _propagate_instance_widths;
                                   _create_hierarchical_bit_nodes (parent/child
                                   width, BIT_SELECT edges).
  builder/passes/bit_expansion.py  expand_slice_bit_nodes; create_hierarchical
                                   _bit_nodes (element_width==1 only; parent
                                   widening); whole-multidim guards;
                                   synthesize_missing_bit_bridges.
  graph_builder.py                 _mark_array_base / _mark_unpacked_arrays /
                                   _fix_instance_array_metadata /
                                   _fix_array_element_widths (element width backfill).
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
                                   (semantic + syntax fallback).
  class_hierarchy.py               inherited property copies.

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

query / stats / snapshot consumers:
  query/bit_drivers.py             per-bit direct/parent/slice candidates;
                                   array_element exclusion.
  query/expr_bit_mapping.py        array_element and expression bit mapping.
  query/signal_traversal.py        array-element traversal.
  query/signal.py                  confidence uses "[" text (bracket heuristic).
  query/verification.py            width-None/declaration-authority guard;
                                   per-ref metadata is a claim input.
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
array element identity                         P215.3.2e slice 1
N-MISSING-PARENT behavioural test              P215.3.2e slice 1 (element/
                                               non-port parent path)
old-snapshot port_derived tagging              remains P215.5 (snapshot re-save)
                                               + P215.3.2f/g cleanup; not 3.2e
P-ENDPOINT-STATS ownership intent              endpoint binder/stats are
                                               consumers, not layout producers;
                                               3.2e only asserts known stats
                                               unchanged and unknown not
                                               fabricated; stats redesign is
                                               P215.4
function definition inside generate            P215.3.2e slice 2
call-argument/function-return folded identity  P215.3.2e slice 2
class-property width syntax fallback           P215.3.2e slice 2
generate-parent trailing parser                P215.3.2e slice 1 (layout
                                               authority boundary); display-only
                                               parser cleanup may follow
manual DriverRef field loss                    P215.3.2e slice 1 (factory),
                                               no function/always layout takeover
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
     `array_element` explicitly and never defaults them.
   Replace manual `DriverRef(...)` sites in always/function/struct with these
   factories; do not add a second contract type.
4. Make assign source/destination node creation use the per-leaf `RefMeta` map
   (by canonical ref id) instead of `_declared_layout(name)` /
   `trailing_bit_slice(name)` for selected refs. `_declared_layout` may remain
   only for a whole declaration path with a semantic whole-declaration key.
5. Make `bit_select_handler`, `bit_expansion` element child handling and
   `graph_builder` array backfill consume the same element fact. They may keep
   their structural duties (BIT_SELECT edges, `is_array`, parent links) but may
   not invent width from signal_widths/syntax/select hints.
6. Class property, function return/formal and struct member layouts use the
   same `_symbol_layout/_type_layout` helpers (no new width parser). Function
   declaration lookup becomes scope-aware; if it cannot be resolved, the
   expansion is explicit unknown/diagnostic, not a silent empty result.
7. Use semantic select metadata instead of a trailing-name parser wherever a
   select fact is needed for layout. The name parser may remain a display
   fallback only.

One shared authority, no duplicated layout logic; no per-caller patches.

## 8. Version, snapshot, build identity and test plan

### 8.1 Recommended versions

```text
slice 1: CACHE_VERSION 5.17 -> 5.18; GRAPH_SEMANTICS_VERSION 74 -> 75.
         Reason: element nodes move from (1,0)/BIT to semantic element
         width/COARSE, and per-leaf DriverRef metadata changes.
slice 2: CACHE_VERSION 5.18 -> 5.19; GRAPH_SEMANTICS_VERSION 75 -> 76.
         Reason: function/always/struct/class-property node widths/signedness
         and return/argument nodes change.
SNAPSHOT_VERSION: stays 1.0.
```

If a snapshot marker is used, use additive payload metadata, not a
`SignalGraph.to_dict` schema field (P215.3.3d precedent,
`graph/models.py:29,32-45,448-449,1001-1024`):

```text
recommended:
  element_layout_authority    = "p215.3.2e-element-v1"   (slice 1)
  expression_layout_authority = "p215.3.2e-expr-v1"      (slice 2)
fresh graph/snapshot -> exact marker; missing/unknown/future -> legacy for that
fact family. Cache hydrate uses the already-required manifest.graph_semantics.
graph cache identity rejects 5.17/74 after slice 1 and 5.18/75 after slice 2.
```

If the design reviewer rejects two markers, the contained alternatives are:
(a) one `class4_layout_authority = "p215.3.2e-v1"` for both slices with a
documented per-fact caveat, or (b) no marker and register stale snapshots as a
P215.5 residual, with query facts conservatively unknown only where the query
guard can distinguish the fact. Do not silently claim stale snapshots are
fresh.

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
  E-GEN / E-PARENT / E-CONCAT / E-CAST / E-TERNARY / E-DRIVERREF
  plus N-* negative controls and K-KNOWN reuse.

sim/tests/unit/test_p215_3_2e_function_always_layout.py
  F-RETURN / F-RETURN-SCALAR / F-RETURN-UNKNOWN / F-ARGS / F-GEN-FUNC /
  F-TASK-OUT / A-WHOLE / A-SELECTED / S-MEMBER / C-PROP / C-PROP-UNKNOWN
  plus existing function/class/always truth controls.
```

Adapt only tests whose asserted behavior this item deliberately changes; list
each adaptation in the implementation record. Do not skip/xfail. For every
row that claims a fix, the new test must fail on the pre-change tree
(non-vacuity). Add a behavioural N-MISSING-PARENT test for the element/non-port
parent path; declared-port parent behavior stays P215.3.3d.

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

Recommendation:

```text
3.2e-1  A + B + generate-parent layout boundary + DriverRef factory plumbing.
        Bounded: one select resolver, one per-leaf walk, one factory family;
        no function/always/class-property layout takeover; no bit producer
        change; no query redesign.
3.2e-2  C + D, consuming the 3.2e-1 resolver.
P215.3.2e closes only when both slices are closed and reviewed.
P215.3.2f/g/P215.4 remain blocked on the parent item.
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

If the scheduler rejects the split, implement in the same order as one item but
keep the same gates and stop after slice 1 for an independent WIP review before
starting C/D. Do not attempt all four axes in one unreviewed round.

## 10. Closure criteria

- All acceptance rows above pass on the fixed tree; rows claiming a fix fail on
  the unfixed tree.
- One shared select/per-leaf layout authority; no duplicate width producer;
  no name/width guess; explicit unknown preserved.
- Port authority, call-assign destination authority, class-3 producer policy,
  query fallback removal and snapshot v2 remain untouched (negative controls).
- `DriverRef` factory preserves select/packed_dims/array_element; manual sites
  migrated; known class-1/3/port/element-repeat results unchanged.
- Element/function/class/always regressions and affected P215.3.2/3.3/4 tests
  pass; static gates pass; required stage gate green.
- Cache/graph versions and any additive snapshot markers are documented and
  tested; fingerprint/baselines measured and enumerated.
- Independent design review, WIP review and final frozen-tree/closure review
  have no open P0/P1. If split, slice 1 closure does not close P215.3.2e and
  does not unblock P215.3.2f/g/P215.4 by itself.
- No PLAN/CLAIMS/INDEX/current-todo edit is made by this design card; scheduler
  bookkeeping happens at the normal closure step.

## 11. Open questions / risks / readiness

1. **Split approval.** Approve 3.2e-1 / 3.2e-2, including the rule that only
   the parent item unblocks P215.3.2f/g/P215.4. This is the main review
   decision.
2. **Element endpoint policy.** The first slice makes elements correct
   *layout/identity* but keeps element selects COARSE (matching P215.3.2b's
   no-fabricated-bit contract) and does not expand element bits. Confirm that
   "8-bit element" means node/DriverRef/select layout, not a new bit producer.
   Bit expansion of element selects, if ever wanted, belongs to P215.3.2f/g or a
   later explicit item.
3. **`packed_dims` semantics.** Recommend "remaining packed dimensions of the
   selected result" (q[0] -> 2, q[0][0] -> 1, q[0][0][3] -> 0) and
   `array_element=True` only for a select directly on an unpacked array. This
   must be accepted because class-3 destination/repeat policies consume these
   fields.
4. **Class-3 boundary.** Element-only destinations/replication must stay
   refused in 3.2e even after element layout is known. If the reviewer wants to
   accept them, that is a P215.3.2d/f producer expansion, not this item.
5. **Snapshot markers.** Approve two additive fact-family markers (element,
   expression) or choose the documented fallback. Do not accept "stale
   snapshots are not evidence" without a mechanical rule.
6. **Function-in-generate lookup.** A semantic callee symbol / scope-aware
   declaration lookup is preferred. If pyslang does not expose a usable callee
   symbol for every invocation, the slice must report explicit unknown and
   register the residual, not fall back to a broader name scan.
7. **Class-property producer.** Confirm `_property_width` and the
   `bit_select_handler` class branch are both replaced by one semantic helper;
   `(0,bw-1)` must not survive as a second vector convention.
8. **P-ENDPOINT-STATS.** Ownership intent is: endpoint binder/stats consume
   layout; 3.2e adds controls but no stats redesign; P215.4 owns broader
   stats/query semantics.
9. **Residual from 3.3d.** Old-snapshot `port_derived` tagging is not a 3.2e
   fact; it remains P215.5/P215.3.2f unless the reviewer explicitly re-homes it.

**Readiness**: this card is ready for independent design review as a
pre-implementation design. It is not ready for implementation until the split
and the element endpoint/`packed_dims` decisions are accepted; no code/test/
PLAN/CLAIMS/INDEX change has been made.
