# P215.3.3d — port declaration layout authority incl. explicit unknown

> **Status**: closed. Design r3 was approved READY WITH CAVEATS
> (P0=0/P1=0/P2=4 at `6cfb98ea`); implementation worker commits `d67b2df3` and
> `e4493068` were merged, plus post-WIP static/array fixes in `1637f5bd`.
> WIP round 1 READY WITH CAVEATS P0=0/P1=0/P2=12 at `d67b2df3`; WIP delta
> re-review READY WITH CAVEATS P0=0/P1=0/P2=3 at `e4493068`; final closure
> READY WITH CAVEATS P0=0/P1=0/P2=3 at `2504a638`. Required gate 105 tests
> passed and static gate passed; C-248 verified. P2 test-coverage/legacy
> residuals are registered in the card; array-bridge regression fixed at
> `1637f5bd` (element identity remains P215.3.2e).
> Per user instruction (2026-12-16), the full canonical suite may remain red
> until this incremental series completes; the required item test subset and
> static gates are the stage gate, and the series-end full gate remains P215.6.
> **Profile**: arch_update.
> **Precondition**: P215.3.3b completed (P215.3.3a shared resolver available;
> P215.3.3c call-assign closed).
> **Baseline**: HEAD `d6003b5a`; cache 5.16 / graph semantics 73; final frozen
> full gate 4158/0 (126 deselected, 35 subtests); C-247 verified.
> **Scope**: one declaration-layout authority for port nodes and port-derived
> connection/bit-select/DriverRef facts, built on the existing
> `semantic/layout_resolver` and the scope-aware `get_signal_symbols` map;
> explicit unknown (`width=None`, `signed=None`) for unresolved port
> declarations; agreement between port node layout, `extra["width"]`,
> connection endpoints, bit-select parents, and `DriverRef`.
> **Non-goals**: P215.3.2e selected/element identity and always/function/struct
> layout; P215.3.3c call-assign destinations; P215.4 query fallback removal;
> P215.5 snapshot v2; P215.3.2f/g legacy producer deletion. Port nodes are never
> repaired by the generic declaration helper or the 3.3c destination helper.

## Task card

```text
id / profile:        P215.3.3d / arch_update
iteration:           design r3; implementation + WIP P2 fix (DevEco workers)
input / requirement: a port node (module definition/top level and every instance
                     port), its connection endpoints, its bit-select children and
                     its DriverRef must take width/signed from the port's own
                     semantic declaration. An unresolved port declaration must be
                     explicit unknown only when the declaration is intentionally
                     non-integral/unsupported; a declared port missing from a
                     complete map, or any map-incomplete result, must preserve
                     known layout and emit a structured diagnostic. Never
                     (1,0,0), (1,0), a neighbour-signal width, an elaborated
                     bitWidth guess, or a select-derived width.
observed / current:  port layout has at least eight independent producers:
                     semantic adapter extract_port_width (with (1,0,0) and
                     3-tuple fallbacks), extract_data_width on the port's data
                     declaration, elaborated port-type bitWidth, connection
                     src-width backfill, connection parent-signal (0,0) repair,
                     select-driven parent widening, array-element metadata, and
                     the interface-member placeholder (0,0). They disagree:
                     multidim packed [1:0][7:0] is (15,0) on the module-def node
                     but (1,0) on the instance port; ascending [0:7] is (0,7) on
                     the module-def node but (7,0) on the instance port; real is
                     (0,0) or (63,0) depending on the producer; whole interface
                     port leaks (1,0,0); unpacked [7:0] a[0:3] is (3,0) at
                     connection extraction; instance port signedness is None;
                     extra["width"] can disagree with node.width; a scalar port
                     connected to [7:0] becomes (7,0); a stale 3.3b/3.3c
                     snapshot can carry a real/string/interface port as a
                     known-looking (0,0)/(63,0)/(1,0,0) node; an instance scalar
                     port selected as p[3:0] is widened to (3,0).
expected / target:   one port layout authority (a thin helper over
                     layout_resolver.signal_layout on the elaborated owning
                     scope) with an explicit result status (known /
                     declared_unsupported / declared_missing / map_incomplete),
                     used by every port layout producer (P-PORT-CENSUS proves
                     no hidden port-shaped producer remains); known shapes
                     resolve to declared (width, signed) with flattened multidim packed,
                     preserved ascending direction, element width for unpacked
                     arrays, and interface-member keys; whole interface/
                     interface-array ports resolve to None; real/shortreal/
                     string resolve to None only as declared_unsupported; a
                     declared port missing from a complete map or a map-
                     incomplete result preserves known layout and emits a
                     structured diagnostic; a `port_layout_authority` payload
                     marker makes snapshots mechanically legacy when unmarked,
                     while the graph cache uses its already-required
                     `manifest.graph_semantics` identity; port nodes, extra
                     width, DriverRefs,
                     bit-select parents, endpoint binder and connection
                     endpoints agree; no other producer may invent or overwrite
                     port layout.
acceptance fixture:  P-SCALAR / P-VEC / P-SIGNED / P-ASC / P-ASC-CLI /
                     P-MULTIDIM / P-STRUCT / P-UNPACKED / P-ASC-UNPACKED /
                     P-IFACE-WHOLE / P-IFACE-MEMBER / P-IFACE-ARRAY / P-REAL /
                     P-STRING / P-MISSING / P-MISSING-COMPLETE /
                     P-MAP-INCOMPLETE / P-SCALAR-PARENT / P-PART-CONN /
                     P-GEN-INSTANCE / P-PARAM / P-PARAM-RANGE / P-INOUT /
                     P-REF / P-BITSEL-PARENT / P-COARSE / P-CLAIM-KNOWN /
                     P-CLAIM-UNKNOWN / P-SNAPSHOT-STALE / P-CACHE-SNAPSHOT /
                     P-PORT-CENSUS / P-BACKFILL-META / P-EXTRA / P-EXTRA-NONE /
                     P-DRIVERREF / P-ENDPOINT-STATS / N-PORT-UNCLAIMED /
                     N-IFACE-MEMBER-PROMOTION / N-UNKNOWN-NO-BITS / N-REG-PORT /
                     N-MISSING-PARENT / K-KNOWN rows below.
baseline gate:       P215.3.3c frozen full gate 4158/0 / 126 deselected /
                     35 subtests; no full gate is run for this design-only phase.
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver.port_layout` over
                     `semantic/exprs_drivers.get_signal_symbols` keyed by the
                     elaborated scope that owns the port (top instance body,
                     submodule instance body, module definition symbol), with a
                     map-completeness + declared-port status, plus one
                     `apply_port_layout` setter that writes width/signed (and
                     mirrors extra width) for port nodes and explicitly-keyed
                     port-derived member nodes. No second declaration map; no
                     extract_port_width/bitWidth authority; no neighbour-width
                     or select-width guess; no map-miss clear.
review artifact:     design r1/r2 NOT READY, r3 READY WITH CAVEATS P0=0/P1=0/P2=4
                     at 6cfb98ea; WIP r1/r2 READY WITH CAVEATS P0=0/P1=0/P2=12/3;
                     final closure READY WITH CAVEATS P0=0/P1=0/P2=3 at 2504a638;
                     docs-only final addendum READY WITH CAVEATS P2=1 wording fix.
```

## Semantic Rule Card

```text
Input facts:
  nodes:     port node (is_port=True) in module-definition/top namespace or in an
             instance namespace (including generate/nested instances);
             interface-port member nodes; bit-select child/parent nodes.
  edges:     CONNECTION (parent signal <-> instance port, instance port <->
             internal signal), DRIVER/ResolvedDriver refs, BIT_SELECT
             (child -> parent), CLOCK/RESET (never port-layout facts).
  metadata:  TraceNode.width / is_signed / is_port / extra["width"] / parent;
             DriverRef.width / signed; semantic port declaration symbol and its
             declared type; interface connection instance body.

State axes:
  port form           = scalar | packed vector (descending) | packed vector
                        (ascending) | packed multidim | packed struct/union |
                        unpacked array | ascending unpacked element | whole
                        interface/modport port | interface-port array | member |
                        inout | ref | real/shortreal/string |
                        absent/unsupported type
  owning scope        = top-level instance body | submodule instance body
                        (incl. generate/nested instance) | module-definition
                        symbol | interface instance body
  layout state        = known width+signed | explicit unknown (None,None) |
                        legacy placeholder (1,0) / (1,0,0) | absent symbol |
                        declared port missing from a complete map | map build
                        incomplete
  producer            = declaration port-node creator | connection port-node
                        creator | bit-select backfill/repair | missing-parent
                        creator | array metadata pass | interface member
                        placeholder | DriverRef/endpoint-binder producer
  consumer            = node.width | node.extra.width | node.is_signed |
                        DriverRef ref/dst_ref | bit-select parent/child |
                        typed coarse-copy predicate | endpoint binder |
                        driver_stats | query/CLI/profile width arithmetic |
                        snapshot/cache/graph baseline
  connection shape    = same width | narrower | wider | port-to-port |
                        unconnected/empty | interface | part-select connection
  declaration key     = module-relative name | folded basename | explicit
                        member key <port>.<member> | absent
  snapshot provenance = fresh 3.3d graph (authority-v1) | legacy/unmarked
                        1.0 snapshot | marker mismatch/future id

Unique port layout fact source:
  `layout_resolver.port_layout(adapter, owning_scope, port_name)` over the
  cached `get_signal_symbols(owning_scope)` map, which already exposes ports as
  Variable/Net children (and interface-port members under `<port>.<member>`).
  `scope_resolver._symbol_layout` applies one `_symbol_type` + `_type_layout`
  and normalizes `width is None -> signed is None`. Port direction/kind remains
  a semantic port-declaration fact; it is not a layout fact.
  `extract_port_width` (ports_ifaces.py:186-231) and elaborated
  `type.bitWidth` are NOT port layout authority.

  `port_layout` returns `(width, signed, status)` with status:
    known               -> symbol found; integral width/signed resolved
    declared_unsupported-> declared port is intentionally non-integral:
                           InterfacePort/modport kind, whole interface-port
                           array, or a found type that is real/shortreal/
                           string/non-fixed-range
    declared_missing    -> the port is in `get_port_declarations(owner_scope)`
                           but absent from a successfully built complete map
    map_incomplete      -> the owning-scope symbol map build reported a
                           traversal failure / incompleteness
    not_declared        -> the caller supplied a key that is not a declared port
                           of the owner scope (caller bug; assert/fail)
  Declaration membership comes from `get_port_declarations(owner_scope)`, not
  from the symbol map. Interface-member keys are recognized from the explicit
  interface connection body/member list, not by node-id parsing. This is what
  distinguishes an intentional unsupported type from an infrastructure miss.
  Implementation shape: the cached symbol entry records `(symbols, complete)`;
  `signal_symbols_state(adapter, scope)` (or equivalent) returns both while
  `get_signal_symbols` keeps its dict contract for existing callers. The
  producer is `_iter_children_checked`: both existing exception paths in
  `_iter_children` set `complete=False`, and `_collect_signal_symbols` threads
  it upward. It does not shrink silently at the port authority boundary.

Decision table:
| # | port form / state | port node width/signed | evidence |
|---|---|---|---|
| 1 | scalar (`logic a`) | `(0,0)` / resolver signed | P-SCALAR |
| 2 | packed vector descending (`[7:0]`) | `(7,0)` / resolver signed | P-VEC |
| 3 | packed vector ascending (`[0:7]`) | `(0,7)` preserved, not normalized | P-ASC |
| 4 | packed multidim (`[1:0][7:0]`) | flattened `(15,0)` | P-MULTIDIM |
| 5 | packed struct/union typedef | flattened `(bitWidth-1,0)` | P-STRUCT |
| 6 | unpacked array port (`[7:0] a[0:3]`) | element layout `(7,0)`; `is_array` kept; never aggregate count | P-UNPACKED |
| 7 | whole interface/modport port | `None` / `None` | P-IFACE-WHOLE |
| 8 | interface-port member (`ifp.p`) | resolver member key `(7,0)`/signed; never (0,0) default | P-IFACE-MEMBER |
| 9 | real/shortreal/string/unsupported | `None` / `None` | P-REAL / P-STRING |
| 10 | module definition absent (no declared-port set) | `None` / `None` (keep existing missing-module warning); this is not the `declared_missing` row 26 case | P-MISSING |
| 11 | port connected to wider/narrower signal | unchanged declaration layout; never copy neighbour width, including the `(0,0)` parent heuristic | P-SCALAR-PARENT |
| 12 | port connected through a part-select | port keeps declaration layout; select child keeps select semantics (P215.3.2e), never widens port | P-PART-CONN |
| 13 | explicit select of a port | child width from select semantics; parent port width only from authority; select msb must not widen a port | P-BITSEL-PARENT |
| 14 | generate/nested instance port (`top.g[0].u.a`) | resolver on that instance body; no folded basename | P-GEN-INSTANCE |
| 15 | parameterized instance port | resolver on the elaborated instance body (per-instance value) | P-PARAM |
| 16 | port-to-port coarse copy | ports stay coarse; equal-width predicate requires both widths known and equal | P-COARSE |
| 17 | output reg port (`output reg`) | authority layout; `is_port` preserved when kind upgrades to REG | N-REG-PORT |
| 18 | already-known port node | idempotent set to authority value | all positive rows |
| 19 | legacy `(1,0)` / `(1,0,0)` port node + authority known | overwrite with authority value | P-MULTIDIM / P-IFACE-WHOLE |
| 20 | legacy fabricated port width + authority unknown | overwrite with `None`/`None` (port-specific precedence; see below) | P-REAL / P-STRING |
| 21 | existing port node with `extra["width"]` | mirror node width; `None` for unknown | P-EXTRA |
| 22 | DriverRef on a port endpoint | width/signed equal to node authority (or both None) | P-DRIVERREF |
| 23 | port destination of a call-assign | not claimed by P215.3.3c; port node still authority-owned here | N-PORT-UNCLAIMED |
| 24 | unknown port in typed bit layout | no bit expansion; do not treat None==None as an equal-width port copy | N-UNKNOWN-NO-BITS |
| 25 | scalar port claim / unknown port claim | known `(0,0)` claim stays verified; a concat-wrapped scalar port claim is unknown today; `None` port claim unknown | P-CLAIM-KNOWN / P-CLAIM-UNKNOWN |
| 26 | declared port missing from a **complete** map | preserve existing known width/signed; if no known exists, create/keep `None` and emit structured `port_layout_missing` diagnostic; never clear known | P-MISSING-COMPLETE |
| 27 | owning-scope map build incomplete (`_iter_children_checked` complete=False) | same as row 26: preserve known; `None` + structured `port_layout_map_incomplete` only when no known exists | P-MAP-INCOMPLETE |
| 28 | port symbol found but declared non-integral (real/shortreal/string/whole interface) | clear to `None`/`None` (intended unsupported) | P-REAL / P-STRING / P-IFACE-WHOLE |
| 29 | interface-port array `ifc u_if[2]` | whole array port `None`; members stay legacy `None` unless a member key resolves; no accidental rewrite | P-IFACE-ARRAY |
| 30 | `ref` port | declaration layout if the port symbol resolves; connection/ref semantics unchanged; unresolved -> explicit unknown, never direction/name guess | P-REF |
| 31 | `inout` port | same authority rules as input/output; direction is not a layout fact | P-INOUT |
| 32 | parameter-expression port range (`[N-1:0]`) | resolver value on the elaborated scope; no syntax-range fallback | P-PARAM-RANGE |
| 33 | ascending width presentation (CLI/profile) | node layout stays `(0,7)`; presentation width uses `abs(msb-lsb)+1`; no normalization to `(7,0)` | P-ASC-CLI |
| 34 | stale 3.3b/3.3c snapshot with real/string/interface port at `(0,0)`/`(63,0)`/`(1,0,0)` | `port_layout_authority` absent/unknown -> any port endpoint/DriverRef claim is unknown (port-layout claims refused), regardless of the stale width; never verified | P-SNAPSHOT-STALE |
| 35 | port-node census (declared port vs graph nodes) | every declared port in each owner scope has exactly one `is_port=True` node with authority layout; port-shaped nodes without `is_port` are a test failure | P-PORT-CENSUS |

Port-specific existing-node precedence (do NOT reuse `repair_known_layout`):
  - The generic `repair_known_layout` (layout_resolver.py:72-88) refuses
    `is_port` nodes and is correct for data declarations. It stays unchanged;
    3.3b is NOT weakened for non-port nodes.
  - Port nodes use a separate status-driven setter:
      known                -> write width/signed (and mirror extra); a known
                              value is idempotently rewritten to the same value
      declared_unsupported -> clear to None/None (intended non-integral port)
      declared_missing     -> do not clear. Preserve existing known; if no
                              known exists, keep/create None and emit structured
                              `port_layout_missing` diagnostic.
      map_incomplete       -> do not clear. Preserve existing known; if no
                              known exists, keep/create None and emit structured
                              `port_layout_map_incomplete` diagnostic.
      not_declared         -> assert/fail in tests; production callers must not
                              pass a non-port key to the port setter.
  - The only clearing case is `declared_unsupported`. A map miss or an
    incomplete map is never evidence that a declared known port became unknown.
  - The `get_signal_symbols` completeness flag is part of the authority result;
    a silent traversal shrink is surfaced as `map_incomplete`, not as a
    fabricated unknown for a known port.
  - A port node that is already known and matches the authority is a no-op; the
    idempotence test builds twice.
  - Setter scope: `apply_port_layout` writes port nodes and explicitly-keyed
    port-derived member nodes. Callers pass the semantic key
    (`member_key=f"{port_name}.{member}"`) from `get_port_declarations` /
    `interface_links`; the setter never splits a node id or derives a folded
    basename. Module-definition member placeholders (`sub.ifp.p`) are written
    only when the interface pass has a modport member key available.

Unknown/missing propagation:
  `width=None` is the P215.1/P215.3.3b explicit-unknown sentinel. For a whole
  port it means "the declaration is intentionally non-integral/unsupported", not
  a 1-bit value, not "not a port", and not a map miss. A declared port missing
  from a complete map or a map-incomplete result preserves existing known data
  and emits a structured diagnostic; it never clears known. Port direction/kind
  and `is_port=True` remain known facts. The unknown port node stays a
  structural endpoint; its `DriverRef` width/signed remain `None`; no bit
  children are synthesized from an unknown whole width; query/CLI surface
  `width: null`. Connection edges keep their structural identity; a legal width
  mismatch across a connection is not an error and does not propagate widths in
  either direction.
  Snapshot provenance: graphs loaded from a snapshot without a 3.3d
  `port_layout_authority` marker are legacy for port claims: any driver/bit claim
  whose endpoint or DriverRef is a port is unknown (port-layout claims are
  refused), regardless of the stale width `(0,0)`/`(63,0)`/`(1,0,0)`. Fresh
  3.3d graphs use the authority rule (width None only).

Producer preconditions:
  - Declaration authority exists only for a declared port of the owning scope
    (`get_port_declarations(owner_scope)`) and requires a successfully built map
    completeness flag. A declared port absent from a complete map is a
    structured `port_layout_missing`, not an intentional unknown.
  - Per-instance authority uses the elaborated instance body, so parameter
    overrides are visible. Module-definition map metadata may only be used for
    module-definition-namespace nodes.
  - Interface-port members use explicit `<port>.<member>` keys already produced
    by `_add_interface_port_symbols`; a whole interface port itself has no key
    and is `declared_unsupported` (None). Interface-port arrays follow row 29.
  - `extra["width"]` is a mirror, not a second source. It is serialized and
    JSON-visible but has no direct product reader found; mirroring is a schema
    consistency requirement, not a load-bearing layout source.

Negative-space controls:
  - known scalar/vector/signed/struct/multidim/generate/interface-member pins
    stay value-for-value unchanged (K-KNOWN);
  - module instance nodes (`top.u`, INSTANTIATED_MODULE) and interface instance
    nodes (`top.ifc`) are not ports and are not rewritten;
  - a whole interface port must not adopt a member width (no 8-bit ifp);
  - an interface-port array whole node must not adopt a member/array count;
  - an unknown port must not acquire a width from its connected signal, a
    select, or bit expansion;
  - a scalar port must not adopt a wider parent signal width;
  - an ascending port must not be normalized to descending;
  - an unpacked-array port must not adopt the array count as width;
  - a declared known port missing from a complete map must not regress to None;
  - an incomplete map must not clear known port layout;
  - a stale/unmarked snapshot must not make a real/string/interface port claim
    verified;
  - `(1,0,0)` must not remain in any node/extra/JSON/snapshot width;
  - a call-assign/port destination must not be repaired by the 3.3c helper or by
    the generic data-declaration repair;
  - a known port must not regress to unknown because a secondary producer runs
    later;
  - no port-shaped node without `is_port=True` may exist for a declared port.

Forbidden:
  no `extract_port_width` result as graph layout authority; no
  `width or (1,0)`; no `(1,0,0)`; no elaborated bitWidth for unpacked/ascending
  ports; no neighbour (`_port_width` parent map) width copy; no port
  `_backfill_connection_widths`; no select-driven port widening; no interface
  placeholder `(0,0)`; no port repair by `repair_known_layout` or
  `_is_whole_declaration_destination`; no duplicate port declaration map; no
  name/width heuristic; no map-miss clear; no unmarked-snapshot trust; no
  golden refresh/skip to hide a wrong port width.
```

## Design-review P1 resolution (r3)

### P1-1 (accepted in concept) — stale snapshot false verified

```text
Problem: removing the legacy port query guard while SNAPSHOT_VERSION stays
1.0 lets a 3.3b/3.3c snapshot hydrate a real/string/interface port as a
known-looking node (including instance `(63,0)` and interface `(1,0,0)`, which
the old `(0,0)/(1,0)` branch does not catch); a port claim can become verified
falsely.

Mechanical solution: provenance marker + conservative legacy policy.
  - Query provenance is checked before the known-width/signed shortcut, in
    `_node_layout_unknown` (claim endpoints) and
    `_node_layout_authority_unknown`/`_ref_layout_unknown` (DriverRefs):
      fresh/current -> width None only
      legacy/unmarked -> any port endpoint/DriverRef claim is unknown
                         (port-layout claims refused), regardless of width or
                         signed. A known scalar port in an old snapshot is
                         conservative-unknown by design.
  - A stale snapshot cannot produce a verified claim through a
    real/string/interface port. "Not 3.3d evidence" is enforced by the
    loader/query, not prose.
  - SNAPSHOT_VERSION stays 1.0; P215.5 still owns v2/re-save. If re-review
    rejects the additive marker, the contained alternative is a 3.3d snapshot
    version bump, explicitly registered as a P215.5 scope expansion.
```

### P1-3 — one marker home for fresh build, graph cache and snapshot

```text
Chosen representation:
  - Marker is payload/object metadata, NOT a SignalGraph.to_dict/from_dict
    field. `SignalGraph.to_dict()` stays byte-compatible: no marker key, so
    the six graph baselines and `check_graph_fingerprint` graph_sha do NOT
    change because of the marker (they still change only for the enumerated
    port width/signed/extra corrections).
  - The marker value is a port-layout schema id, not the graph version:
      PORT_LAYOUT_AUTHORITY = "p215.3.3d-v1"
    This decouples port-claim semantics from future GRAPH_SEMANTICS_VERSION
    changes (P2-14). Unknown/future ids are treated as legacy, conservatively.
  - SignalGraph gains two non-serialized attributes:
      graph.port_layout_authority: str | None
      graph.legacy_port_layout: bool
    Default for a freshly constructed in-memory graph is the current id /
    legacy=False. from_dict does not decide provenance by itself.

Three producers, explicitly:
  1. Fresh build (GraphBuilder/UnifiedTracer): sets
     port_layout_authority="p215.3.3d-v1", legacy_port_layout=False.
  2. Graph cache hydrate (`_try_hydrate_cache`): the cache entry is already
     accepted only when `manifest.graph_semantics ==
     GRAPH_SEMANTICS_VERSION` (unified_tracer.py:562-569). On that accepted
     hit, set the same fresh marker on the hydrated graph before
     `_init_tracers`. A 5.16/73 cache is rejected by the existing build
     identity; a 5.17/74 cache is fresh.
  3. Snapshot load (`SnapshotManager.load` / `UnifiedTracer.load_snapshot`):
     read payload `port_layout_authority`; exact current id -> fresh;
     missing/unknown/other -> `legacy_port_layout=True`. The loader owns this
     decision, not `SignalGraph.from_dict`.
  - No producer infers provenance from node widths; no to_dict change; no
    baseline/fingerprint marker diff.
  - Test P-CACHE-SNAPSHOT: build known scalar + real port with
    `use_cache=True`; hydrate a second session from graph cache; scalar
    claim verified, real claim unknown. Then load an unmarked 1.0 snapshot
    with a scalar port; scalar claim is conservative-unknown. A marked
    snapshot with a scalar port is verified and a real port stays unknown.
  - Cache manifest already carries graph_semantics and is not duplicated.
```

### P1-2R — mechanical `map_incomplete` producer

```text
Problem: `get_signal_symbols` currently has no completeness signal because
`_iter_children` (source_core.py:116-166) catches iteration/attribute errors
and returns a partial/empty list; `_collect_signal_symbols`
(exprs_drivers.py:33-46) never sees an exception, so the status model cannot
distinguish a genuine map miss from a complete map.

Mechanical solution: completeness at the traversal boundary, threaded into the
cached symbol state:
  - Add `_iter_children_checked(node) -> (children, complete)`. The existing
    `_iter_children` stays a list-returning wrapper for other callers.
  - Both `except TypeError` and the `except (RuntimeError, Exception)`
    attribute path set `complete=False`; the existing debug logging stays.
    No silent swallow is removed for unrelated consumers.
  - `_collect_signal_symbols` returns completeness; recursive GenerateBlock
    calls AND the child result; `_add_interface_port_symbols` returns
    completeness for the interface member body.
  - The cached entry becomes `(symbols, complete)`; new
    `get_signal_symbols_state(module)` returns both. `get_signal_symbols`
    keeps its dict contract for existing callers.
  - `port_layout` reads the completeness flag; it never infers completeness
    from a missing symbol.
  - Status/setter rules are unchanged from r2:
      known                -> write authority width/signed
      declared_unsupported -> clear to None (intended)
      declared_missing     -> preserve known; None + `port_layout_missing` only
                              if no known
      map_incomplete       -> preserve known; None + `port_layout_map_incomplete`
                              only if no known
      not_declared         -> caller bug; assert/fail in tests
  - Diagnostics use the existing structured `Unknown` channel
    (`graph.add_unknown` / extractor `result.unknowns`), not a bare log line.
  - Non-port 3.3b precedence is unchanged.
  - Test P-MAP-INCOMPLETE forces an actual traversal failure (a fake child
    whose `__iter__`/attribute access raises, or a monkeypatched
    `_iter_children_checked` returning complete=False) for a scope containing a
    known port; assert known preserved + structured diagnostic. It must not
    pass by simply removing a symbol from the map.
  - Contract language: at closure the scheduler registers the status model and
    the port-specific precedence in SEMANTIC_CONTRACTS/CLAIMS. This card does
    not edit those files.
```

## Design-review P2 disposition (r3)

| P2 | Disposition in this revision |
|---|---|
| P2-1 hidden producers | Inventory includes `bit_select_handler.py:461-472`, assign/always missing-node creators, P-PORT-CENSUS and N-MISSING-PARENT. Declared-port membership is checked before creating a non-port placeholder; the census is a required proof. |
| P2-2 setter scope | Setter writes port nodes and explicitly-keyed port-derived member nodes; callers pass `f"{port}.{member}"`; no node-id parsing/folded basename. |
| P2-3 iface-member fixture | P-IFACE-MEMBER requires `modport slave` and asserts the placeholder creator. |
| P2-4 bitsel-parent fixture | P-BITSEL-PARENT is an instance scalar port (`top.u.p` -> `(3,0)` pre-change); top-level fixture is vacuous. |
| P2-5 ascending arithmetic | Node stays `(0,7)`; presentation consumers use `abs(msb-lsb)+1`; P-ASC-CLI and WIDTH_CONVENTION update. |
| P2-6 interface-port arrays | P-IFACE-ARRAY/decision row 29: whole array None; members legacy/None unless keyed. |
| P2-7 collect_one_module | **Decision:** delete the `all_widths` map for both layout and membership. `_resolve_signal_scope` keeps `_module_declares_signal`, whose `_module_local_names` already includes `get_port_declarations` + data/net + parameters (`connection_extractor.py:379-401`), making the `:418-425` width-map fallback redundant. No replacement map is added; a scope-resolution regression test covers ports/nets/generate. |
| P2-8 bitWidth census | Explicit implementation gate, not a design claim: run canonical + SERV + GPGPU port census before deleting `_instance_port_metadata` bitWidth; any resolver miss becomes explicit unknown + registered residual, never a fallback. |
| P2-9 matrix completeness | Expected claim/resolution and boundary columns; inout/ref/param-range/interface-array/ascending-unpacked rows added. |
| P2-10 claim accuracy | P-CLAIM-KNOWN distinguishes plain scalar verified from concat-wrapped unknown. |
| P2-11 endpoint binder/stats | `semantic/endpoint_binder.py`, `driver_stats`/`_stats_nodes`, P-ENDPOINT-STATS added. |
| P2-12 backfill metadata | `_backfill_connection_widths` deleted; if retained, mutate in place and preserve extra/is_signed/file/line; P-BACKFILL-META. |
| P2-13 extra width | No direct product reader found; mirror is schema consistency; P-EXTRA/P-EXTRA-NONE. |
| P2-14 marker value | Marker is `p215.3.3d-v1` port-layout schema id, not graph version. Exact match = fresh; missing/unknown/future = legacy (conservative). Graph version remains `manifest.graph_semantics` for cache identity. |
| P2-15 P-ASC-UNPACKED | Fixture corrected to `input logic [0:7] a [0:3]`; element `a[1]` must be `(0,7)` and base keeps element layout, not the array count. |
| P2-16 P-PORT-CENSUS scope | Census table added below with expected node forms and exclusions for ref/interface/interface-array/module-definition/structural nodes. |
| P2-17 collect_one_module exact | Resolved by the P2-7 decision: delete the width map; rely on `_module_declares_signal`/`_module_local_names`; add scope-resolution regression. No "must move or prove" remains. |
| P2-18 bitWidth census provability | Kept as an explicit implementation gate + residual; the design does not claim the external corpus result. |
| P2-19 marker baseline impact | Marker is payload/object metadata only; `SignalGraph.to_dict()` unchanged, so six baselines and `graph_sha` are not changed by the marker. Baselines change only for enumerated port width/signed/extra corrections; fingerprint measured. |

## Implementation evidence (P215.3.3d worktree)

```text
cache/graph:      CACHE_VERSION 5.17 / GRAPH_SEMANTICS_VERSION 74
                  (SNAPSHOT_VERSION stays 1.0; marker is additive payload metadata)
port marker:      p215.3.3d-v1 (SignalGraph object attr + snapshot payload; NOT to_dict)
baseline diff:    all six graph_baseline files changed only instance-port/element
                  is_signed None -> False; 0 node/edge add/remove, 0 width/extra diff.
per-file signed:  inst_demo 6, minimal_3module 11, minimal_arbiter 5,
                  wrapper_chain 6, generate_forms 8, scheduler_minimal 65
fingerprint:      check_graph_fingerprint PASS (2ed313513764), unchanged
tests:            test_p215_3_3d_port_layout.py (28 tests) plus adapted
                  build-identity/3.3b/3.3c/3.3a control expectations;
                  98 focused tests passed; array regression files (p197_22/
                  p197_24) 7 passed after 1637f5bd; static gate passes
```

## Final closure outcome

```text
required gate:      /tmp/gate_p215_3_3d_required_final.log
                    sha256 9d06973a8607da9c75eea545ee5fef2b5ed3219a4ec00ccae1d9899943591f68
                    105 passed (98 focused + 7 array) + static no-pytest gate all pass
code/test/tool:     db51a8ca..2504a638 sha256 f417447f… (P215.3.3d implementation)
versions:           cache 5.17 / graph semantics 74 / snapshot 1.0
baseline/fingerprint: six baselines signed-only None->False; 2ed313513764 unchanged
closure review:     READY WITH CAVEATS P0=0/P1=0/P2=3 at 2504a638; artifact
                    docs/validation/reviews/2026-12-16_2504a638_closure.md
                    sha256 3f34dbd4…; C-248 verified
full canonical:     deferred to P215.6 per user instruction (incremental series)
residuals:          N-MISSING-PARENT behavioural test, conditional
                    N-UNKNOWN-NO-BITS assertion, old-snapshot port_derived
                    tagging residual; P-ENDPOINT-STATS owned by P215.3.2e/P215.4
final addendum:     READY WITH CAVEATS P0=0/P1=0/P2=1 at b64ef9c2 (stale task-card
                    review-artifact line); fixed docs-only; code/test/tool
                    unchanged; artifact
                    docs/validation/reviews/2026-12-16_b64ef9c2_final_addendum.md
```

## WIP review P2 dispositions (d67b2df3)

```text
P2-1  P-UNPACKED strengthened: instance top.u.up node+extra == (7,0), is_array
      retained (pre-change extra was the (3,0) array count).
P2-2  apply_port_layout tags non-port port-derived member nodes with
      extra["port_derived"]=True; the legacy query policy refuses tagged
      member placeholders (stale sub.ifp.p control added). Old snapshots without
      the tag remain a registered legacy residual.
P2-3  bridge_interface_member_signals resolves the interface instance member
      via signal_layout (never neighbour copy / (0,0)); bridge test added.
      Bridge-only unresolved members stay explicit unknown.
P2-4  shared declared_port_ids() guard in bit_expansion (same as bit_select);
      N-MISSING-PARENT/declared-id control added.
P2-5  PortLayout carries direction; assign/always missing-port placeholders
      derive PORT_IN/PORT_OUT/PORT_INOUT (always_ff REG upgrade preserved).
P2-6  Added P-GEN-INSTANCE, P-PART-CONN, P-COARSE, N-REG-PORT,
      N-UNKNOWN-NO-BITS, N-IFACE-MEMBER-PROMOTION, P-BACKFILL-META,
      N-MISSING-PARENT controls. P-ENDPOINT-STATS remains registered to
      P215.3.2e/P215.4 (endpoint binder/stats unchanged; no port layout fact).
P2-7  CLI snapshot-save round-trip test added; census asserts no same-scope
      non-port twin; P2-23 interface variant asserts exact map_incomplete.
P2-8  CACHE_CONTRACT + SNAPSHOT_SURFACE document the additive marker.
P2-9  Fanin-driver narrowing is documented; claimed-unknown-driver control
      added (known co-driver claim verified, unknown claimed driver unknown).
P2-10 declared_ports_state reports declaration-read failure; port_layout maps
      it to map_incomplete; fake-adapter test added.
P2-11 Deliberate: any non-None existing width, including (1,0), is preserved
      under map miss/incomplete; control test added.
P2-12 SnapshotManager.save no longer stamps by default; fresh callers pass the
      marker explicitly (CLI does). Manager-default legacy test added.
```

## WIP re-review residuals (e4493068; registered)

```text
P2-6a  missing behavioural N-MISSING-PARENT test (only declared_port_ids membership
       is asserted); test-coverage residual for bit_expansion/bit_select negative path.
P2-6b  N-UNKNOWN-NO-BITS assertion is conditional (if sel is not None), thus vacuous
       when no child is created; test-coverage residual.
P2-2r  old snapshots predating extra["port_derived"] tagging cannot distinguish
       non-is_port member placeholders from ordinary known members; legacy residual.
P-ENDPOINT-STATS remains owned by P215.3.2e/P215.4 (no port layout fact in 3.3d).
```

The WIP reviewer accepted merge for the incremental series with these residuals
recorded; they must be closed or explicitly carried before final series closure.


## Post-WIP regression fix (unpacked-array bridge)

```text
test_p197_22_array_range::test_driven_array_missing_element_is_not_parent_bus_bit
passed at db51a8ca and failed after 3.3d.  Root cause: the old instance-port
width for an unpacked array was the array count (e.g. (3,0)); 3.3d correctly
sets element width (31,0).  `_synthesize_missing_bit_bridges` used node width as
the unpacked-array element count, so it synthesized mem[0..31] instead of
mem[0..3] and attached the sub driver to the out-of-range mem[9].
Fix: PortLayout now carries the declaration's unpacked `array_count`; driver/
connection port nodes store it in `extra["array_count"]`; array-base bit
bridges use that count (and equal-width bus bridges skip array metadata).
Element identity remains P215.3.2e.  test_p197_22 + p197_24 + P215.3.3d suites
pass; baselines/fingerprint unchanged.
```

## Design re-review P2 dispositions (round 3; P2-20..P2-23)

| P2 | Explicit disposition |
|---|---|
| P2-20 snapshot writer ownership / legacy re-save | The writer is `SnapshotManager.save`; it writes the marker only when the caller supplies `port_layout_authority` explicitly (default `None` never promotes; WIP P2-12). The CLI `snapshot save` passes `None` when the source graph has `legacy_port_layout=True`, otherwise `graph.port_layout_authority`. `SignalGraph.save_snapshot` stamps only its own `port_layout_authority` (never promotes a legacy graph). Legacy re-save therefore stays legacy; fresh save round-trips the marker. Tested by a CLI-level `snapshot save` round-trip and a manager-default legacy test. |
| P2-21 port census universe | The census universe is **live instance bodies** (the `(instance_path, InstanceSymbol)` pairs configured for `DriverExtractor`, i.e. the top/ target instance tree). Each declared port of those scopes must have exactly one `is_port=True` node at `<instance_path>.<port>`, with no port-shaped `is_port=False` twin. Uninstantiated module-definition declarations (`sub.a` with no elaborated body) and module-definition member placeholders are excluded; interface members are not ports and are excluded from the port census. |
| P2-22 `SignalGraph.load_snapshot` bypass | `SignalGraph.load_snapshot(path)` now reads the payload marker and calls `apply_snapshot_provenance` (exact current id = fresh; missing/unknown/future = legacy) before returning. `from_dict` still does not decide provenance. `UnifiedTracer.load_snapshot` uses the same helper. A test loads an unmarked snapshot through the classmethod and asserts `legacy_port_layout=True`. |
| P2-23 interface-member completeness | `_interface_port_member_symbols` switches to `adapter._iter_children_checked`, returns `(members, complete)`, and `_add_interface_port_symbols` / `_collect_signal_symbols` AND that completeness into the scope state. P-MAP-INCOMPLETE includes an interface-member scope variant that forces the body traversal to report incomplete. |

## Baseline probe evidence (read-only, HEAD `d6003b5a`)

Probes used the worktree source (`PYTHONPATH=/tmp/svq_p215_3_3d_design/src`)
with pyslang 11.0.0 through `DriverExtractor`, `ConnectionExtractor`,
`UnifiedTracer`, and `signal_layout`. No repository file was modified.

```text
shared resolver on the owning symbol (already correct today):
  scalar logic          -> (0,0), False
  [7:0]                 -> (7,0), False
  signed [5:0]          -> (5,0), True
  [0:7]                 -> (0,7), False          (direction preserved)
  [1:0][7:0]            -> (15,0), False         (flattened)
  packed struct (11 b)  -> (10,0), False
  logic [7:0] a [0:3]   -> (7,0), False          (element width)
  whole interface port  -> (None,None)           (no key)
  ifp.p member          -> (7,0), False
  real / shortreal / string -> (None,None)
  parameter-resolved instance symbol -> per-instance known value

competing producers and observed disagreement (final graph unless noted):
  DriverExtractor._create_port_nodes + extract_port_width:
    [1:0][7:0] -> (1,0); [0:7] -> (7,0); unpacked -> (3,0);
    real -> (63,0); whole interface -> (1,0,0); string -> (1,0,0)
  BitSelectHandler port data-decl branch (extract_data_width):
    module-def/top multidim -> (15,0); ascending -> (0,7); real -> (0,0);
    string -> (0,0)
  ConnectionExtractor._instance_port_metadata (type.bitWidth):
    multidim -> (15,0); ascending -> (7,0); unpacked -> (3,0); real -> (63,0)
  BitSelectHandler._propagate_instance_widths branch 2 (extract_port_width):
    overwrites instance multidim (15,0) -> (1,0); ascending -> (7,0);
    real -> (63,0)
  GraphBuilder._fix_instance_array_metadata/_mark_array_base:
    unpacked instance port (3,0) -> (7,0), signed False
  ConnectionExtractor._port_width parent-signal heuristic:
    scalar port connected to [7:0] -> (7,0) instead of (0,0)
  interface placeholder pass:
    module-definition `sub.ifp.p` -> (0,0)
  instance port nodes: is_signed=None while module-def port is False/True
  instance `extra["width"]` differs from node.width:
    multidim extra (15,0) vs node (1,0); unpacked extra (3,0) vs node (7,0)
  instance scalar port selected as p[3:0]: top.u.p -> (3,0) (P-BITSEL-PARENT)
  interface-port array: whole top.u_if -> (1,0,0); members None
  plain scalar port driver claim verifies; concat-wrapped scalar port claim
    is unknown (P-CLAIM-KNOWN control)
  no map-completeness signal exists today: get_signal_symbols returns only a
    dict; traversal exceptions can shrink it silently (3.3b residual)
  snapshot has no `port_layout_authority` marker today; SNAPSHOT_VERSION is 1.0
```

## Variant matrix

`Current at baseline` is the observed state at `d6003b5a`; `Target` is the
P215.3.3d contract. Rows marked *(fails)* must fail on the pre-change tree.
For every row, the 3.3d driver sets/conditions/stats must be unchanged for
known ports; an unknown port must not gain fabricated drivers (P-ENDPOINT-STATS
is the shared control). `Expected claim / resolution` and `Boundary / test`
columns cover the playbook's remaining per-row obligations.

| # | Input / probe | Current at baseline | Target / fixture idea | Expected claim / resolution | Boundary / test |
|---|---|---|---|---|---|
| P-SCALAR | `module top(input logic a, output logic y); assign y=a;` plus one instance | node `(0,0)`; instance port signed `None` | `(0,0)`, signed False on both; DriverRef agrees | plain scalar driver claim verified; bit claim pinned as control | positive; non-vacuous known claim |
| P-VEC | `[7:0]` / `[3:0]` port on top and instance | widths correct; instance signed `None` | widths unchanged, signed False; idempotent | known claims unchanged | positive |
| P-SIGNED | `output signed [5:0] sg` top + instance | top True, instance `None` | both `(5,0)`/True | known claim unchanged | positive |
| P-ASC | `input [0:7] asc` top + instance | top `(0,7)`; instance `(7,0)` | both `(0,7)`; direction preserved | resolution/claim unchanged; no normalize | positive; *fails* |
| P-ASC-CLI | ascending port `drivers`/profile width | `msb-lsb+1` yields 0/1 for `(0,7)` | `abs(msb-lsb)+1` = 8 in CLI/profile; node stays `(0,7)` | presentation only; claim unchanged | consumer alignment; document `WIDTH_CONVENTION` |
| P-MULTIDIM | `inout [1:0][7:0] md` top + instance | top `(15,0)`; instance `(1,0)`; extra `(15,0)` | both `(15,0)`; node==extra | known claim unchanged | positive; *fails* |
| P-STRUCT | packed struct typedef port top + instance | known width via data-decl/bitWidth paths | flattened `(10,0)` both; signed preserved | known | positive |
| P-UNPACKED | `input logic [7:0] up [0:3]` top + instance; `up[1]` element | extraction `(3,0)`; final base `(7,0)`; extra `(3,0)` | extraction/final `(7,0)`, extra `(7,0)`, `is_array` retained; element `(7,0)` | known element width; no array-count claim | positive; *fails at extraction* |
| P-ASC-UNPACKED | ascending packed element in an unpacked array (`logic [0:7] a [0:3]`, element `a[1]`) | element width from selection/array pass | element `(0,7)` preserved; base keeps element layout; never the array count `(3,0)` | known ascending element; no whole-array claim | boundary with P215.3.2e element identity |
| P-IFACE-WHOLE | `my_if.slave ifp` port; `top.u.ifp` | `(1,0,0)` 3-tuple | `None`/`None`; 2-tuple schema; no member promotion | not a declaration-layout claim; never verified as known | positive/unknown; *fails* |
| P-IFACE-MEMBER | interface with `modport slave(input p, output q)`; member `ifp.p` and module-def `sub.ifp.p` | instance member `(7,0)`; module-def placeholder `(0,0)` | member `(7,0)`/False; placeholder from explicit member key; whole port untouched | known member claim; placeholder has authority source | fixture must declare modport; assert creator path |
| P-IFACE-ARRAY | `ifc u_if[2]` whole array port | whole `top.u_if` `(1,0,0)`; members `None` | whole `None`; members stay legacy `None` unless member key resolves; no accidental rewrite | whole array not verified; members only if keyed | boundary; residual for array-member naming |
| P-REAL | `input real r` / `output real rr` top + instance | top `(0,0)`; instance `(63,0)`; DriverRef None | both `None`/`None`; DriverRef None | unknown, never verified | unknown; *fails* |
| P-STRING | `input string s` / `shortreal sr` | top string `(0,0)`; instance `(1,0,0)`/`(31,0)` | both `None`/`None` | unknown, never verified | unknown; *fails* |
| P-MISSING | module definition absent / no declared-port set (unit-level; no compilable RTL shape) | `_port_width` falls back `(1,0)` | explicit unknown + existing missing-module warning; not the `declared_missing` row | no layout claim; no silent default | unit-level authority test |
| P-MISSING-COMPLETE | declared known port removed from a **complete** map | no distinction today | preserve known; structured `port_layout_missing` if no known; never clear known | known claim preserved; diagnostic emitted | P1-2R positive; map injection |
| P-MAP-INCOMPLETE | map traversal reports incomplete for owner scope | `_iter_children` swallows the failure; no flag | `_iter_children_checked` sets complete=False; preserve known; `port_layout_map_incomplete`; None only if no known | known preserved; diagnostic | P1-2R; force an actual traversal exception (not symbol removal) |
| P-SCALAR-PARENT | `sub(input logic s)` connected to `[7:0] w` | `top.u.s == (7,0)` | `(0,0)`; endpoints keep own layouts | known scalar claim unchanged | positive; *fails* |
| P-PART-CONN | port connected as `u.a(w[6:1])` / `.b(y[0])` | port width may be correct; select child `(5,0)` | port declaration layout; select child unchanged by 3.3d | no claim change | boundary with P215.3.2e |
| P-GEN-INSTANCE | `generate sub u(...)` → `top.g[0].u.a` | known width; signed None | resolver per instance body; canonical path; signed known | known claim; canonical id | positive |
| P-PARAM | parameterized submodule instantiated twice with different widths | bitWidth path may flatten/lose direction | per-instance resolver values; instances may differ | known per instance | positive; census before removing bitWidth |
| P-PARAM-RANGE | port `[N-1:0]` with parameter `N` | extract_port_width/bitWidth may resolve | resolver value from elaborated scope; no syntax fallback | known claim | positive |
| P-INOUT | `inout [7:0] io` port | direction/width producers disagree | authority width/signed; direction only kind/metadata | known claim; inout not special | positive |
| P-REF | `ref logic [7:0] r` port | current extraction behavior varies | authority layout if symbol resolves; connection/ref semantics untouched; unresolved -> None | known or explicit unknown; no ref rewrite | boundary/residual if extractor lacks ref support |
| P-BITSEL-PARENT | **instance scalar** port `top.u.p` selected as `p[3:0]` | instance port widened to `(3,0)` by `bit_expansion` | parent stays authority `(0,0)`; select child keeps select width | port claim unchanged; no parent widening | instance fixture required; top-level fixture is vacuous |
| P-COARSE | equal-width and unknown-width port-to-port copies | ports excluded from typed layout | known equal stays coarse; None != None is not an equal-width claim; no bits | coarse resolution unchanged | boundary |
| P-CLAIM-KNOWN | plain scalar/vector port driver/bit claim | plain scalar driver verifies; concat-wrapped scalar port claim is unknown | plain known claim unchanged; concat control documents the existing boundary | known verified; concat unknown | non-vacuous: assert both |
| P-CLAIM-UNKNOWN | real port claim; whole-interface-port claim | real port unknown via legacy guard; interface has no declaration claim | real unknown via `None`; interface never verified | unknown/not verified | negative |
| P-SNAPSHOT-STALE | synthetic 3.3b/3.3c 1.0 snapshot with real/string/interface port at `(0,0)`/`(63,0)`/`(1,0,0)` | guard removal would verify falsely | `port_layout_authority` absent/unknown -> any port claim unknown, including `(63,0)` and `(1,0,0)` | unknown | P1-1/P1-3 mechanical test |
| P-CACHE-SNAPSHOT | known scalar + real port built with `use_cache=True`, then hydrated in a second session; then unmarked snapshot | graph cache hydrate has no marker decision today | cache manifest 74 accepted -> fresh: scalar verified, real unknown; unmarked snapshot -> scalar conservative-unknown, real unknown | fresh cache known verified; legacy snapshot conservative-unknown | P1-3; cache-hit + snapshot controls |
| P-PORT-CENSUS | every fixture: declared port vs graph nodes | missing-parent/assign/always can create port-shaped nodes without `is_port` | every declared port has one `is_port=True` authority node; no port-shaped non-port node | census passes | P2-1 proof; catches missing creators |
| P-BACKFILL-META | non-port node touched by `_backfill_one_edge` | reconstruction drops `extra`/`is_signed`/file/line | backfill deleted (port-only); if retained, mutate in place and preserve metadata | no metadata loss | P2-12 control |
| P-EXTRA | connection port nodes | extra width stale for multidim/unpacked | `extra["width"] == node.width` | serialization/JSON consistency; no claim | inspect actual consumers (none direct) |
| P-EXTRA-NONE | unknown port with `extra["width"]` | stale numeric extra possible | `extra["width"] is None` | unknown preserved in JSON | P2-13 |
| P-DRIVERREF | `assign y = port;` / `assign port = x;` | node/ref disagree for multidim/real | node, source ref, dst_ref agree; both None for unknown | claim input consistent | positive/unknown |
| P-ENDPOINT-STATS | endpoint binder + `driver_stats` on a port | binder binds known refs; stats reads widths | binder uses same refs; stats unchanged for known; unknown not counted as known | known stats unchanged; unknown explicit | P2-11 inventory |
| N-PORT-UNCLAIMED | `assign out = f(a);` where `out` is a port | 3.3c helper refuses; generic repair refuses is_port | unchanged: port node authority-owned here, never 3.3c-repaired | no claim change | 3.3c boundary |
| N-IFACE-MEMBER-PROMOTION | whole interface port + members | whole port 3-tuple | whole port stays None even though members known | no whole-port claim | negative |
| N-UNKNOWN-NO-BITS | select under an unknown port (`r[0]`) | select child may exist | no synthesized child from unknown whole width; explicit select semantics P215.3.2e | no declaration claim | negative |
| N-REG-PORT | `output reg` port upgraded to REG | `is_port` preserved; signed None | `is_port` True; authority width/signed | known claim | positive |
| N-MISSING-PARENT | bit-select parent node absent (`bit_select_handler:461-472`) | created from `signal_widths` with `is_port=False` | declared port parent must already exist from authority; otherwise fail census; no synthesized port parent | no hidden port producer | P2-1 negative/proof |
| K-KNOWN | P215.3.3a/b known scalar/vector/signed/multidim/generate/interface-member/struct/array controls | known | value-for-value unchanged | claims unchanged | negative controls |

Executable fixture requirements:

- Assert extraction-time state, not only the final graph: run
  `DriverExtractor` with `set_instance_paths` and `ConnectionExtractor`
  separately for P-MULTIDIM, P-ASC, P-UNPACKED, P-REAL, P-IFACE-WHOLE.
- Assert final-graph node width/signed/extra and `DriverRef` for the same
  fixtures; P-EXTRA must compare `node.extra["width"]` with `node.width`.
- Assert generated/nested instance paths (`top.g[0].u.*`) are canonical and do
  not include a folded `top.*` twin.
- Assert no node/edge in any fixture has a width tuple of length other than 2
  or None (schema guard over the whole graph).
- P-PORT-CENSUS: enumerate `get_port_declarations(owner_scope)` for every
  fixture; assert exactly one `is_port=True` node per declared port with the
  authority layout, and no port-shaped node without `is_port`. This is the
  proof that missing-parent/assign/always creators do not hide a port producer.
- P-SNAPSHOT-STALE: serialize/deserialize a 1.0 snapshot with
  `port_layout_authority` absent/unknown; assert `legacy_port_layout` is set and
  real/string/interface port claims stay unknown, including instance `(63,0)`
  and interface `(1,0,0)`; with `"74"` assert fresh
  authority behavior; marker round-trips byte-for-byte through the snapshot
  surface.
- P-SCALAR-PARENT, P-UNPACKED, P-ASC and P-MULTIDIM must fail before the change.
- P-CLAIM-* use `GraphSession.verify_claim` (driver and bit) with the same
  fixture; known claims must stay verified, real-port claims must stay unknown,
  and a whole-interface-port claim must never become verified.
- K-KNOWN reuses existing `test_p215_3_3a_layout_resolver.py`,
  `test_p215_3_3b_explicit_unknown.py`, `test_p215_3_3c_call_assign_layout.py`,
  `test_p195_3_scalar_width.py`, `test_p208_1_scalar_bit_width.py`,
  `test_non_ansi_port.py`, `test_width_extraction.py`,
  `test_p194_5g_instance_ports.py` controls.

### P-PORT-CENSUS expected node forms (P2-16)

| Declared form | Census expectation | Exclusions / notes |
|---|---|---|
| input/output/inout/ref port | exactly one node, `is_port=True`, kind `PORT_IN`/`PORT_OUT`/`PORT_INOUT`, authority width/signed | REG-upgraded output reg keeps `is_port=True` with kind `REG`; ref connection semantics are P215.3.2e |
| whole interface/modport port | exactly one node, `is_port=True`, width/signed/extra `None`, no member promotion | members are separate non-port nodes |
| interface-port array (`ifc u_if[2]`) | one whole-array node, `is_port=True`, width/signed `None` | array members are not ports; member keys legacy/None; P215.3.2e residual |
| interface member (`ifp.p`, `top.u.ifp.p`) | not a port; member node layout from explicit member key | excluded from port census; module-def shadow cleanup is P215.3.2f/g |
| module-definition placeholder (`sub.ifp.p`) | not a port | excluded; only its member layout follows the authority when keyed |
| structural instance/interface node (`top.u`, `top.ifc`) | not a port | excluded |
| missing module definition | no declared-port set; explicit unknown + warning | excluded from census; not a `declared_missing` complete-map case |
| any declared port with zero or >1 `is_port=True` node, or a port-shaped `is_port=False` node | census failure | prevents hidden producers (P2-1) |

## Consumer inventory

```text
authoritative layout:      semantic/layout_resolver.py:34-60 signal_layout
                           (signal_symbols -> cached get_signal_symbols;
                           scope_resolver._symbol_layout/_type_layout)
declaration key source:    semantic/exprs_drivers.py:35-45,84-104 port symbols
                           are Variable/Net children; :56-81 interface-port
                           members under <port>.<member>
traversal completeness:    semantic/source_core.py:116-166 _iter_children
                           catches TypeError/attribute errors; P1-2R adds
                           _iter_children_checked -> (children, complete) and
                           threads it through _collect_signal_symbols into
                           get_signal_symbols_state. No inference from a
                           missing symbol.
port node creation:        driver_extractor.py:435-459 _create_port_nodes
                           (extract_port_width + extract_port_signed -> target
                           port authority; signed from authority)
                           driver_extractor.py:471-483 converter to be retired
                           with the caller
connection metadata:       connection_extractor.py:229-242 _collect_one_module
                           (extract_port_width per module -> width map
                           deleted. The :418-425 membership fallback is also
                           deleted; `_module_declares_signal` at :389-407
                           already checks `_module_local_names`, which includes
                           get_port_declarations + data/net + parameters
                           (:379-401), so the width-map branch is redundant.
                           Add a scope-resolution regression for ports/nets/
                           generate.)
                           connection_extractor.py:587-608
                           _instance_port_metadata (type.bitWidth ->
                           target authority on the elaborated instance; removal
                           requires a canonical/SERV/GPGPU census)
connection node creation:  connection_extractor.py:534-568 _extract_port
                           (node width + extra["width"] -> target authority,
                           mirrored extra)
connection width repair:   connection_extractor.py:473-486 _port_width
                           ((1,0) fallback + (0,0) parent-map heuristic ->
                           delete; unknown stays None)
                           connection_extractor.py:666-687
                           _backfill_one_edge/_backfill_connection_widths
                           (port-only src-width heuristic; delete the call.
                           Its TraceNode reconstruction also drops
                           extra/is_signed/file/line, so if any non-port use
                           survives it must mutate in place and preserve
                           metadata. P2-12 control.)
bit-select backfill:       bit_select_handler.py:61-99 _extract_all_widths
                           (port branch extract_port_width at :75; port
                           data-decl branch extract_data_width/direct
                           node.width at :78-90 -> target authority; select
                           child semantics unchanged/P215.3.2e)
missing bit-select parent: bit_select_handler.py:461-472 creates an absent
                           parent from signal_widths with is_port=False and
                           width (1,0) fallback. Target: if the parent id is a
                           declared port of the owning scope, do not create a
                           non-port parent from signal_widths; the connection/
                           authority port node must already exist (census
                           failure if absent). Only non-port structural
                           parents keep this branch (P215.3.2e).
missing port-shaped nodes: assign_extractor.py:574-630 creates dotted parent
                           PORT_IN nodes width None; always_extractor.py:
                           382-388 creates a destination with (1,0) when
                           absent. Target: before creating, check whether the
                           id is a declared port of the owning instance
                           scope; if so, do not create/overwrite a non-port
                           placeholder. Use the authority-owned port node, or
                           create an is_port node through the same setter when
                           creation order requires a placeholder. P-PORT-CENSUS
                           proves no declared port is left without is_port.
per-instance repair:       bit_select_handler.py:321-408
                           _propagate_instance_widths three branches
                           (instance data decl, port declarations, module map
                           fallback -> target per-instance authority; no
                           extract_port_width/extract_data_width for ports)
array metadata:            graph_builder.py:580-585 _mark_array_base and
                           :594-628 _fix_instance_array_metadata/
                           _fix_array_element_widths (port base width/signed
                           from element type -> keep is_array; width must
                           equal port authority; no (1,0)/(count) guess)
interface member nodes:    builder/passes/interface.py:13-78 bridge
                           (parent member width from instance member) and
                           :160-178 placeholder width (0,0) -> target resolver
                           member key or None. The setter receives an
                           explicit f"{port}.{member}" key from the
                           interface pass/interface_links; it must not split
                           `sub.ifp.p`/`top.u.ifp.p` node ids. P-IFACE-MEMBER
                           fixture must declare a modport for the placeholder
                           to exist.
select parent widening:    builder/passes/bit_expansion.py:536-556
                           (select msb can widen a parent node -> skip
                           is_port parents; declaration authority only)
typed bit layout:          builder/passes/typed_bit_layout.py:143-150
                           _coarse_port_copy (port equality predicate must
                           require known equal widths; None==None is not an
                           equal-width claim)
typed exclusion:           builder/passes/cutover_contract.py:62-75,267
                           _is_port_endpoint/_target_endpoints (ports remain
                           excluded from typed bit layout; unchanged)
port Node schema:          graph/models.py:257-275 TraceNode.width is
                           tuple[int,int]|None; :702 serialization; :800-820
                           restore (3-tuple must disappear)
generic declaration repair:semantic/layout_resolver.py:72-88
                           repair_known_layout refuses is_port (unchanged)
call-assign boundary:      extractors/assign_extractor.py:459-486 and
                           :457-478 _is_whole_declaration_destination
                           (port destinations are not claimed; 3.3c helper
                           must not repair ports)
query/verification:        query/verification.py:80-103 _node_layout_unknown
                           and :104-110 _node_layout_authority_unknown.
                           Target depends on snapshot provenance:
                           fresh 3.3d graph -> width-None only; legacy/
                           unmarked snapshot -> any port claim unknown
                           (regardless of width), checked before the
                           known-width/signed shortcut. This is the P1-1 rule.
endpoint binder:           semantic/endpoint_binder.py binds every DRIVER
                           edge with a destination ref; it consumes the same
                           DriverRef width/signed, so no second port layout.
driver stats:              cli/core/semantic/trace_common.py:636-646
                           driver_stats and _stats_nodes/driver_sets read
                           node/edge widths; known port stats unchanged,
                           unknown ports contribute no fabricated known width.
width arithmetic:          cli/core/semantic/trace_common.py:294-300,
                           :1126-1132 and graph/analyzer/pipeline_viz.py:104
                           use msb-lsb+1 (or treat msb<lsb as 1). For the
                           canonical ascending `(0,7)` node they report 0/1.
                           Target: presentation width = abs(msb-lsb)+1,
                           node layout stays `(left,right)`; update
                           WIDTH_CONVENTION at implementation.
snapshot provenance:       snapshot_manager.py:31-40 SNAPSHOT_VERSION 1.0;
                           snapshot payload must gain an additive
                           `port_layout_authority` payload marker (target
                           "p215.3.3d-v1"); loader sets legacy when absent/
                           unknown; cache hydrate sets fresh from the
                           already-required manifest.graph_semantics. No
                           to_dict field; no version bump here;
                           P215.5 still owns v2/re-save.
extra width consumers:     direct product readers of extra["width"] were not
                           found; extra is serialized/JSON-visible (models.py
                           :702,:815; cli ports.py:94-104 uses node.width).
                           Mirroring is schema consistency, not a load-bearing
                           layout source. P2-13.
CLI/profile:               cli/core/semantic/ports.py:94-104 surfaces node
                           width (null for unknown); trace_profile.py:448
                           surfaces is_port (unchanged)
graph consumers:           graph/diff.py:86 width equality; snapshot/cache;
                           golden graph baselines; check_graph_fingerprint
                           graph_sha includes width/is_signed/extra
tests:                     new test_p215_3_3d_port_layout.py plus the K-KNOWN
                           files above; graph baseline recapture only with an
                           explained per-field diff
contracts:                 WIDTH_CONVENTION, CACHE_CONTRACT, SNAPSHOT_SURFACE,
                           SEMANTIC_CONTRACTS, CLAIMS (status/precedence
                           registration at closure), P215_3_3A_LAYOUT_RESOLVER,
                           P215_3_3B_EXPLICIT_UNKNOWN,
                           P215_3_3C_CALL_ASSIGN_LAYOUT, P215_3_2_COVERAGE,
                           PLAN/CURRENT_TODO/INDEX (closure bookkeeping only,
                           not edited by this card)
```

## Root-cause findings (read-only analysis)

1. **The port fact already exists; port consumers do not use it.**
   `get_signal_symbols` exposes ports and interface members, and
   `signal_layout` resolves every known shape correctly (probe table). The
   defect is that each port producer re-derives layout with a different rule.
2. **`extract_port_width` is a syntactic extractor with unsafe fallbacks.**
   `ports_ifaces.py:186-231` returns `(msb,lsb)` normally, a 3-tuple
   `(1,0,0)` at :231, a 3-tuple `(v,0,v-1)` at :226, and ignores the
   `isUnpackedArray` dimension (returns the array range `(3,0)` for
   `[7:0] a[0:3]`). It is the wrong authority for graph layout.
3. **The elaborated `type.bitWidth` path is also not authority.**
   `connection_extractor.py:587-608` flattens multidim (accidentally right),
   loses ascending direction, returns the unpacked count `(3,0)`, and returns
   `(63,0)` for `real`. It is only a fallback for weak module metadata.
4. **Later passes overwrite earlier values with a different rule.**
   `_propagate_instance_widths` branch 2 rewrites the multidim instance port
   from `(15,0)` back to `(1,0)`; `_mark_array_base` later rewrites the
   unpacked port to the element width. The second value happens to be right
   for the unpacked case, but it is still a second writer: there is no single
   authority and no precedence.
5. **Connection-derived width guessing is real.**
   `_port_width` copies the parent signal width into a `(0,0)` port
   (scalar port connected to `[7:0]` becomes 8 bits), and
   `_backfill_connection_widths` copies a source width into a `(1,0)` port.
   Both are name/neighbour heuristics, not declaration facts.
6. **Select hints can rewrite a port.**
   `bit_expansion.py:536-556` widens a parent node when a select's msb exceeds
   the current width; when the parent is a port this competes with the
   declaration authority.
7. **The 3-tuple is a schema leak, not just a value bug.**
   `TraceNode.width` is documented as `tuple[int,int]`; `(1,0,0)` reaches JSON
   and snapshots and has already forced a defensive workaround in
   `signal_classifier.py:319-330`.
8. **`extra["width"]` is a stale second copy.**
   `_extract_port` writes extra width at creation; later repairs update only
   `node.width`, so multidim/unpacked ports can report different widths in
   `extra` and the node.
9. **Instance port signedness is unset.**
   Connection-created port nodes omit `is_signed`, while the module-def/top
   node and the `DriverRef` carry the declaration signedness; agreement fails
   for signed and unsigned ports alike.
10. **Query's legacy port guard cannot simply be deleted while old snapshots
    exist.** `_node_layout_authority_unknown` treats any `is_port` node with
    `(0,0)` or `(1,0)` as unknown. That rule is wrong for fresh 3.3d graphs
    (a known scalar is `(0,0)`), but it is still protective for 3.3b/3.3c
    snapshots that hydrate a real/string/interface port at `(0,0)`/`(63,0)`/
    `(1,0,0)`. Removing it unconditionally produces false `verified` claims on
    stale snapshots. The guard must be provenance-driven, not deleted globally.
11. **The symbol map has no completeness distinction.**
    `get_signal_symbols` returns only a dict; traversal exceptions can shrink
    it silently (3.3b residual). A declared known port missing from that map is
    indistinguishable from a genuinely unsupported port, so an unconditional
    "unknown clears known" port setter can regress a known port to None for
    infrastructure reasons.
12. **`extra["width"]` is a stale second copy, not a proven consumer.**
    `_extract_port` writes extra width at creation; later repairs update only
    `node.width`, so multidim/unpacked ports can report different widths in
    `extra` and the node. No direct product reader of extra width was found;
    it is serialized/JSON-visible, so mirroring is schema consistency rather
    than a load-bearing source.
13. **Hidden port-shaped producers exist outside the main inventory.**
    `bit_select_handler.py:461-472` can create a missing parent from
    `signal_widths` with `is_port=False`; assign/always paths can create
    missing dotted/always destinations without `is_port`. Unless a census
    proves they never hit a declared port, "every producer uses the authority"
    is not established.
14. **Ascending width arithmetic is not universally `abs(msb-lsb)+1`.**
    `trace_common.py:294-300,:1126-1132` and `pipeline_viz.py:104` compute
    `msb-lsb+1` or treat `msb<lsb` as 1; a canonical ascending `(0,7)` port
    therefore reports width 0/1 in CLI/profile. Keeping ascending canonical
    requires fixing the presentation consumers, not normalizing the layout.

## Shared mechanism decision

- **One authority, one status, one setter.**
  - `layout_resolver.port_layout(adapter, owning_scope, port_name)` returns
    `(width, signed, status)` via `signal_layout` plus the map-completeness and
    declared-port facts. Statuses: `known`, `declared_unsupported`,
    `declared_missing`, `map_incomplete`, `not_declared`.
  - `apply_port_layout(node, result, *, member_key=None)` is the only port
    layout writer: it sets `node.width`, `node.is_signed`, and mirrors
    `node.extra["width"]`. It does not use `repair_known_layout`.
  - **Map-miss containment:** only `declared_unsupported` clears an existing
    port width. `declared_missing` and `map_incomplete` preserve an existing
    known width/signed; if no known exists, the node stays/keeps None and a
    structured `port_layout_missing` / `port_layout_map_incomplete` diagnostic
    is recorded. `not_declared` is a caller bug and fails tests.
  - **Setter scope:** port nodes and explicitly-keyed port-derived member
    nodes. The caller supplies `member_key=f"{port_name}.{member}"` from
    `get_port_declarations`/`interface_links`; the setter never parses
    `sub.ifp.p` or `top.u.ifp.p`.
- **Owning-scope rule.**
  - Top-level port nodes use the top instance body symbol.
  - Instance port nodes use the elaborated instance body symbol (so parameters
    are resolved); never the parent module or the connected signal.
  - Module-definition-namespace nodes use the module definition symbol.
  - A declared port missing from a complete map, or any map-incomplete result,
    preserves known layout and emits a structured diagnostic; it is not a
    silent unknown.
- **Producer precedence.**
  - Declaration port-node creation and connection port-node creation both use
    the authority; the later per-instance pass re-applies the same result
    idempotently instead of deriving a new one.
  - The bit-select backfill and array metadata pass may maintain `is_array`,
    `parent`, and element metadata, but port width/signed come from the
    authority. `_mark_array_base` must not invent a port base width when the
    authority is unknown.
  - `bit_expansion` never widens an `is_port` parent from a select.
  - `_backfill_connection_widths` is deleted: it is a port-only source-width
    heuristic, and its node reconstruction drops `extra`/`is_signed`/file/line.
    If any non-port use is discovered, it must mutate in place and preserve
    metadata (P2-12).
  - `bit_select_handler` must not create a declared port parent from
    `signal_widths` with `is_port=False`; if the parent is a declared port and
    the node is absent, that is a census failure, not a new layout producer.
  - Assign/always missing-node creators must check declared-port membership of
    the owning instance scope before creating a placeholder; a declared port
    is authority-owned, never a non-port `(1,0)`/None shadow. P-PORT-CENSUS is
    the proof.
- **No second identity or map.** Port names come from the semantic port
  declaration; the authority keys the existing scope map. No prefix/suffix
  repair, no folded-basename lookup, no new declaration cache.
- **Schema normalization.** Port width is either a 2-tuple `(msb,lsb)` or
  `None`; `(1,0,0)` and `(v,0,v-1)` never reach a node. Scalar stays `(0,0)`
  per `WIDTH_CONVENTION`; ascending stays `(left,right)`.
- **Ascending presentation.** Keep node layout `(left,right)`; change
  `trace_common`/`pipeline_viz` presentation width to `abs(msb-lsb)+1` and
  record the `WIDTH_CONVENTION` clarification. No layout normalization.
- **Snapshot provenance is mechanical.** Freshly constructed in-memory graphs
  default to `port_layout_authority="p215.3.3d-v1"`; snapshots serialize the
  payload marker and the loader sets `legacy_port_layout=True` when it is
  missing/unknown. Graph-cache hydrate sets fresh only after the existing
  `manifest.graph_semantics == GRAPH_SEMANTICS_VERSION` check. Missing/unknown
  marker -> any port claim unknown (regardless of stale width). `SNAPSHOT_VERSION` stays 1.0; P215.5 still
  owns snapshot v2/re-save. This is an additive marker, not a silent v2.
- **3.3c boundary stays closed.** `_is_whole_declaration_destination` still
  rejects ports, `repair_known_layout` still refuses `is_port`, and the 3.3c
  helper still returns `claimed=False` for a port. P215.3.3d owns the port node
  and its layout; 3.3c does not gain a port path.
- **3.3c boundary stays closed.** `_is_whole_declaration_destination` still
  rejects ports, `repair_known_layout` still refuses `is_port`, and the 3.3c
  helper still returns `claimed=False` for a port. P215.3.3d owns the port node
  and its layout; 3.3c does not gain a port path.

## Ownership boundaries / non-goals

- **P215.3.2e (not this slice):** selected/element identity, child bit widths
  beyond "do not widen the parent", packed-member layout, always/function/task
  output layout, class-property width fallback, function return layout,
  invocation-side folded identity, generate-parent trailing parser, and the
  legacy whole-multidim guard. `bit_expansion`'s non-port widening and
  `GraphBuilder._fix_array_element_widths` element semantics remain there.
- **P215.3.3c (closed):** call-assign destination identity/layout. Port
  destinations remain unclaimed by 3.3c; this card does not add a call-assign
  port path and does not change `_is_whole_declaration_destination`.
- **P215.4 (blocked):** query fallback removal and broader query semantics.
  3.3d makes the port guard provenance-driven: fresh 3.3d graphs use width-None
  only; legacy/unmarked snapshots treat any port claim as unknown. It does not
  remove query fallbacks or change path/connection claim semantics.
- **P215.5:** snapshot v2 and pre-3.3d snapshot re-save. 3.3d keeps
  `SNAPSHOT_VERSION = 1.0` and adds only an additive `port_layout_authority`
  payload marker to the 1.0 payload. Unmarked/unknown snapshots remain loadable but mechanically
  use the legacy port claim policy; this is enforced by the loader/query, not
  by prose. P215.5 still owns the actual v2 payload/version and re-save.
  If the reviewer rejects an additive marker, the contained alternative is to
  bump `SNAPSHOT_VERSION` for 3.3d; that would be a stated P215.5 scope
  expansion, not a silent one.
- **P215.3.2f/g:** do not delete `extract_port_width`, `bit_expansion`,
  `target_cutover`, the module-definition shadow-node cleanup, or the
  `signal_classifier` 3-tuple tolerance. 3.3d only removes their port-layout
  authority.
- **Not port layout:** `INSTANTIATED_MODULE` nodes (`top.u`), interface
  instance nodes (`top.ifc`), generate structural parents, and module
  definition shadow nodes that are not port/member placeholders. Only their
  port/member layout is corrected; their existence/identity is other owners.
- **Ascending presentation is display-only:** keeping `(0,7)` and fixing
  `trace_common`/`pipeline_viz` to `abs(msb-lsb)+1` changes CLI/profile width
  arithmetic for ascending values (ports and non-ports), not layout or bit
  identity. It is a contained consumer correction, not a P215.3.2e element
  change.
- **`_collect_one_module` width map:** deleted for layout and membership.
  `_resolve_signal_scope` keeps `_module_declares_signal` /
  `_module_local_names` (ports + data/net + parameters), which makes the
  `:418-425` width-map fallback redundant. A scope-resolution regression is
  the proof; no second layout source or declared-name map is added.
- **`_instance_port_metadata` bitWidth:** removal is gated on the P2-8 census;
  until then this card does not claim bitWidth is already dead.
- **Public API:** `extract_port_width`/`extract_port_signed` remain in the
  semantic adapter surface (API-surface tests pin them). They become raw/
  legacy accessors with no product consumer; deletion/deprecation is
  registered for P215.3.2f, not silently changed here.

## Version, snapshot, build identity and test plan

- Proposed implementation bump: `CACHE_VERSION` 5.16 -> **5.17** and
  `GRAPH_SEMANTICS_VERSION` 73 -> **74** (`cache/ast_cache.py:64`,
  `cache/build_identity.py:15`). Port node widths/signedness/extra change and
  the old 5.16 graph shape must not hydrate. Update `CACHE_CONTRACT` and
  build-identity tests in the implementation phase.
- `SNAPSHOT_VERSION` remains **1.0** (`snapshot_manager.py:31-40`). P1-3/P1-1
  are resolved by one payload marker; it is NOT a `SignalGraph.to_dict` field:
  - Snapshot payload gains `port_layout_authority` (target
    `"p215.3.3d-v1"`). The loader sets `graph.legacy_port_layout=True` when it
    is missing/unknown; an exact current id sets fresh.
  - Freshly constructed in-memory graphs default to the current marker
    (`p215.3.3d-v1`); `from_dict` does not decide provenance.
  - Fresh 3.3d build -> current id -> query port guard is width-None only.
  - Graph-cache hydrate -> fresh only after the existing
    `manifest.graph_semantics == GRAPH_SEMANTICS_VERSION` check succeeds; a
    5.16/73 cache is rejected by build identity.
  - Unmarked/unknown snapshot marker -> `legacy_port_layout=True` -> any port
    claim unknown, regardless of stale width.
  - `SignalGraph.to_dict()` is unchanged; the marker causes no baseline or
    graph_sha diff.
  - A marker newer/unknown is treated as legacy, not guessed.
  - `SNAPSHOT_VERSION` stays 1.0; this is additive metadata, not snapshot v2.
    P215.5 still owns the v2 payload/version and re-save. If re-review rejects
    additive metadata, the contained alternative is a 3.3d snapshot version
    bump, explicitly registered as a P215.5 scope expansion (not silent).
  - P-CACHE-SNAPSHOT test: build known scalar + real port with
    `use_cache=True`; hydrate a second session from graph cache and assert
    scalar verified / real unknown. Then load an unmarked 1.0 snapshot and
    assert scalar conservative-unknown; a marked snapshot scalar is verified
    and its real port stays unknown.
  - Test: serialize a synthetic 3.3b/3.3c 1.0 snapshot with a `real`/`string`/
    whole-interface port at `(0,0)`/`(63,0)`/`(1,0,0)`, `is_port=True`,
    including a signed-known `(63,0)` variant, no/unknown marker; load; assert the
    port driver/bit claim is `unknown`, never `verified`. A fresh-build control asserts the same
    fixture is unknown via width None; a fresh known scalar port stays
    verified. A legacy-snapshot known scalar port control is explicitly
    conservative-unknown (port-layout claims refused for legacy graphs), so a
    reviewer can distinguish intended legacy policy from a fresh-graph
    regression.
- Graph baselines: `sim/tests/golden/graph_baseline/*.json` contain instance
  ports with `is_signed: null` (e.g. `generate_forms`, `inst_demo`,
  `minimal_3module`, `minimal_arbiter`, `scheduler_minimal`,
  `wrapper_chain`). Moving to authority signed `False`/`True` will change
  those files. If a baseline also contains a multidim, ascending, unpacked or
  unknown port, its width/extra diff must be enumerated too. Re-capture only
  with a per-field diff that matches this matrix; do not bless a diff that
  includes a width change not listed here. `check_graph_fingerprint` must be
  measured (its `graph_sha` includes width/is_signed/extra); golden_mini uses
  packed scalars/vectors only, so an unchanged fingerprint is plausible but
  must be demonstrated, not assumed.
- Add `sim/tests/unit/test_p215_3_3d_port_layout.py` with the matrix rows:
  extraction-time assertions for `DriverExtractor` and `ConnectionExtractor`,
  final-graph node/extra/DriverRef assertions, generate/parameterized instance
  cases, interface whole/member cases, query claim controls, and the N-*
  negative-space controls. Adapt only existing tests whose asserted behavior
  this slice deliberately changes (e.g. any test that pins an instance port
  signed `None` or `(1,0,0)`); list every adaptation in the implementation
  record.
- Run targeted tests + affected regression + static gates in the intermediate
  implementation round; run one final frozen full gate before closure. No
  skip/xfail and no golden refresh without a mechanism explanation.
- New regressions must fail on the pre-change tree where they claim a fix:
  P-MULTIDIM, P-ASC, P-UNPACKED extraction-time, P-REAL, P-IFACE-WHOLE,
  P-SCALAR-PARENT, P-EXTRA, P-BITSEL-PARENT (instance `top.u.p` -> `(3,0)`),
  P-MISSING-COMPLETE/P-MAP-INCOMPLETE (map-miss containment), P-SNAPSHOT-STALE
  (legacy snapshot false-verified), P-PORT-CENSUS (hidden producers).
- P1-2R tests: inject a complete owner-scope map missing a declared known
  port; assert known preserved + `port_layout_missing`. Separately force an
  **actual traversal failure** (fake child `__iter__`/attribute raising, or
  monkeypatched `_iter_children_checked` returning complete=False) for a scope
  with a known port; assert known preserved + `port_layout_map_incomplete`.
  Assert `declared_unsupported` clears real/string/whole interface; assert
  non-port 3.3b precedence is unchanged. A bare "missing symbol -> unknown"
  test does not close P1-2R.
- P2 tests: P-IFACE-MEMBER must declare `modport slave` and assert the
  module-def placeholder creator; P-IFACE-ARRAY asserts whole None/member
  legacy; P-PARAM-RANGE and P-INOUT/P-REF assert authority/no ref rewrite;
  P-ASC-CLI asserts CLI/profile width 8 and a non-port ascending control
  (display-only change, node stays `(0,7)`); P-BACKFILL-META asserts no
  metadata loss if the backfill survives (prefer deletion); P-ENDPOINT-STATS
  asserts known stats unchanged and unknown not fabricated; P-EXTRA-NONE
  asserts `extra["width"] is None`.
- P2-8 census gate: before deleting `_instance_port_metadata` bitWidth, run a
  canonical + SERV + GPGPU port census showing the resolver covers all declared
  ports; any miss is explicit unknown + registered residual, never a silent
  bitWidth fallback.
- C-49 (`CLAIMS.md:72`) currently allows `(1,0)` for explicitly unknown
  connection widths; its scoped wording must be reconciled by the scheduler at
  closure after the implementation proves `None`. This card does not edit it.

## Closure dependency

- **Required producers/facts:** P215.3.3a shared resolver and P215.3.3b
  explicit-unknown precedence (both complete); semantic port symbols and
  interface-member keys in `get_signal_symbols` (present); elaborated instance
  bodies for per-instance parameter resolution (present); `_iter_children_checked`
  map-completeness state and the `port_layout_authority` payload marker with
  cache-hydrate/loader ownership (new in this slice).
- **Can close here:** whole-port declaration layout for scalar, descending/
  ascending vector, multidim packed, packed struct/union, unpacked array
  (element width), top-level and instance ports (including generate/nested),
  per-instance parameterized ports; interface-port member layout; explicit
  unknown for whole interface/real/shortreal/string/absent ports; node /
  extra / connection / bit-select-parent / DriverRef agreement; removal of the
  port (1,0,0)/(1,0) fallbacks and neighbour/select guesses; provenance-driven
  query port-guard policy (fresh width-None only; legacy snapshots keep the
  port claims); map-completeness distinction for declared ports; ascending
  presentation width; port-node census.
- **Cannot close here:** selected/element child identity and always/function/
  struct layout (P215.3.2e); call-assign destinations (P215.3.3c, already
  closed with ports excluded); query fallback removal (P215.4); snapshot v2
  and stale re-save (P215.5); legacy producer deletion and shadow-node cleanup
  (P215.3.2f/g); instance-array named like its generate block (C-133
  residual).
- **Downstream owners:** P215.3.2e (element/select/function/always/struct,
  legacy whole-multidim guard, non-port parent widening), P215.4 (query
  fallback), P215.5 (snapshot), P215.3.2f/g (deletion).

## Design review requirement

This slice changes a multi-consumer semantic axis (port declaration layout),
new explicit-unknown states, node/extra/DriverRef agreement, provenance-driven
query behaviour, and graph baselines. Round-1 review was NOT READY at
`c665a0ae` (P0=0/P1=2/P2=13); round-2 re-review was NOT READY at `851ce138`
(P0=0/P1=2/P2=6). This r3 revision resolves P1-3 (cache/snapshot marker home),
P1-2R (mechanical map-completeness producer) and dispositions P2-14..P2-19.
An independent, read-only design **re-review** is required before any code or
test is written (`CODE_REVIEW_PROTOCOL` §3.2, `REPAIR_PLAYBOOK` §4.1). The
review must check the three-producer provenance table, the
`_iter_children_checked` completeness producer, the cache-hit claim control,
the port census exclusions, the 3.3c boundary and baseline impact. Design review is not a WIP or closure review; WIP review and the
final frozen-tree closure review with the full canonical gate remain mandatory
after implementation.

## Open questions for scheduler / independent reviewer

1. **Provenance home/value.** Accept the payload `port_layout_authority`
   marker (`p215.3.3d-v1`) for snapshots and the existing
   `manifest.graph_semantics` check for cache hydrate, with no
   `SignalGraph.to_dict` field? If not, approve either putting the marker in
   `to_dict` with an enumerated baseline/fingerprint recapture, or bumping
   `SNAPSHOT_VERSION` and registering a P215.5 expansion. Do not accept
   "stale snapshots are not evidence" without a mechanical rule.
2. **Port clearing scope.** Accept that only `declared_unsupported` clears a
   port, while `declared_missing` / `map_incomplete` preserve known and emit a
   structured diagnostic? This is the P1-2 containment; it deliberately narrows
   the r1 "unknown clears fabricated known" rule.
3. **Map completeness producer.** Approve `_iter_children_checked` (or an
   equivalent per-build callback/return contract) setting `complete=False`
   inside the existing exception paths, threaded into
   `get_signal_symbols_state`; no inference from a missing symbol. The flag is
   infrastructure, not a second layout map.
4. **`extract_port_width` disposition.** Keep the public API for compatibility
   and remove every layout consumer, deferring deletion to P215.3.2f. The
   `_collect_one_module` width map is deleted; `_resolve_signal_scope` keeps
   `_module_declares_signal`/`_module_local_names`, with a scope-resolution
   regression as proof.
5. **Baseline recapture scope.** Accept the six baseline signed-fill changes
   and any enumerated width/extra changes, regenerated via
   `tools/graph_snapshot.py`, plus a measured fingerprint.
6. **Module-definition interface placeholders.** In scope only when a modport
   produces the member key/placeholder; otherwise register shadow-node cleanup
   with P215.3.2f/g.
7. **`_instance_port_metadata` removal.** Approve the required census
   (canonical + SERV + GPGPU) before deletion; any resolver miss becomes
   explicit unknown/residual, not a bitWidth fallback.
8. **Ascending presentation.** Approve keeping `(0,7)` canonical and fixing
   `trace_common`/`pipeline_viz` to `abs(msb-lsb)+1`; this affects ascending
   non-port presentation too (correctness fix, not a port-only special case).
9. **Query guard ownership.** Keep the provenance-driven port guard policy in
   3.3d (only the port branch) and leave general query fallback removal to
   P215.4.
10. **`extra["width"]` mirror.** Keep it in sync for JSON/snapshot consistency,
    but do not describe it as a load-bearing consumer; no direct reader was
    found. Approve P-EXTRA/P-EXTRA-NONE as the contract test.
11. **Ref/interface-array boundaries.** Confirm `ref` ports and interface-port
    arrays are layout-authority rows with member/ref semantics left to
    P215.3.2e/P215.3.2f, or require a separate residual registration.

## Registered residuals (not closed here)

- Selected/element child layout and select-derived parent widths for non-port
  parents: P215.3.2e.
- Always/function/task output ports, function return, invocation-side folded
  identity: P215.3.2e.
- Module-definition shadow nodes that are not port/member placeholders and the
  instance-array/generate namespace residual: P215.3.2e/P215.3.2f (C-133
  remains scoped).
- `textual` query confidence for bracketed canonical names: P215.4/P215.3.2e.
- Snapshot v2, stale 1.0 snapshot re-save and payload normalization: P215.5;
  the 3.3d additive provenance marker is not v2 and does not replace re-save.
- Interface-port arrays/generate members, `ref` port connection semantics and
  nested interface member keys: P215.3.2e; 3.3d only asserts the whole-port
  unknown and the explicit member-key layout.
- Ascending unpacked-array element identity/selection: P215.3.2e; 3.3d only
  keeps the element-width convention and prevents array-count adoption.
- Deletion of `extract_port_width`/`extract_port_signed` and the
  `signal_classifier` 3-tuple tolerance: P215.3.2f/g.
- `_instance_port_metadata` bitWidth removal: explicit implementation gate
  requiring canonical + SERV + GPGPU census; any resolver miss is an explicit
  unknown residual, not a fallback (P2-18).
- C-49 scoped wording reconciliation: scheduler at closure.
