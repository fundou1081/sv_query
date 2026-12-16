# P215.3.3d — port declaration layout authority incl. explicit unknown

> **Status**: design only (revision r1). No implementation, test, cache, or
> contract change exists yet. This card is the pre-implementation artifact for
> the current PLAN item P215.3.3d; it waits for an independent read-only design
> review before any code is written.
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
iteration:           design revision r1 (no implementation attempt yet)
input / requirement: a port node (module definition/top level and every instance
                     port), its connection endpoints, its bit-select children and
                     its DriverRef must take width/signed from the port's own
                     semantic declaration. An unresolved port declaration must be
                     explicit unknown, never (1,0,0), (1,0), a neighbour-signal
                     width, an elaborated bitWidth guess, or a select-derived
                     width.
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
                     connected to [7:0] becomes (7,0).
expected / target:   one port layout authority (a thin helper over
                     layout_resolver.signal_layout on the elaborated owning
                     scope) used by every port producer; known shapes resolve to
                     declared (width, signed) with flattened multidim packed,
                     preserved ascending direction, element width for unpacked
                     arrays, and interface-member keys; unresolved whole ports
                     (real/shortreal/string/interface/missing symbol) resolve to
                     None/None; port nodes, extra width, DriverRefs, bit-select
                     parents and connection endpoints agree; no other producer
                     may invent or overwrite port layout.
acceptance fixture:  P-SCALAR / P-VEC / P-SIGNED / P-ASC / P-MULTIDIM /
                     P-STRUCT / P-UNPACKED / P-IFACE-WHOLE / P-IFACE-MEMBER /
                     P-REAL / P-STRING / P-MISSING / P-SCALAR-PARENT /
                     P-PART-CONN / P-GEN-INSTANCE / P-PARAM / P-BITSEL-PARENT /
                     P-COARSE /
                     P-CLAIM-KNOWN / P-CLAIM-UNKNOWN / P-EXTRA / P-DRIVERREF /
                     N-PORT-UNCLAIMED / N-IFACE-MEMBER-PROMOTION /
                     N-UNKNOWN-NO-BITS / N-REG-PORT / K-KNOWN rows below.
baseline gate:       P215.3.3c frozen full gate 4158/0 / 126 deselected /
                     35 subtests; no full gate is run for this design-only phase.
variant matrix:      below.
consumer inventory:  below.
shared mechanism:    `layout_resolver.signal_layout` over the cached
                     `semantic/exprs_drivers.get_signal_symbols` map, keyed by
                     the elaborated scope that owns the port (top instance body,
                     submodule instance body, or module definition symbol), plus
                     one `apply_port_layout`-style setter that writes
                     width/signed (and mirrors extra width) for port nodes. No
                     second declaration map; no extract_port_width/bitWidth
                     authority; no neighbour-width or select-width guess.
review artifact:     pending independent design review of this card.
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
                        unpacked array | whole interface/modport port |
                        interface-port member | real/shortreal/string |
                        absent/unsupported type
  owning scope        = top-level instance body | submodule instance body
                        (incl. generate/nested instance) | module-definition
                        symbol | interface instance body
  layout state        = known width+signed | explicit unknown (None,None) |
                        legacy placeholder (1,0) / (1,0,0) | absent symbol
  producer            = declaration port-node creator | connection port-node
                        creator | bit-select backfill/repair | array metadata
                        pass | interface member placeholder | DriverRef producer
  consumer            = node.width | node.extra.width | node.is_signed |
                        DriverRef ref/dst_ref | bit-select parent/child |
                        typed coarse-copy predicate | query/CLI/profile |
                        snapshot/cache/graph baseline
  connection shape    = same width | narrower | wider | port-to-port |
                        unconnected/empty | interface | part-select connection
  declaration key     = module-relative name | folded basename | member key
                        <port>.<member> | absent

Unique port layout fact source:
  `layout_resolver.signal_layout(adapter, owning_scope, port_name)` over the
  cached `get_signal_symbols(owning_scope)` map, which already exposes ports as
  Variable/Net children (and interface-port members under `<port>.<member>`).
  `scope_resolver._symbol_layout` applies one `_symbol_type` + `_type_layout`
  and normalizes `width is None -> signed is None`. Port direction/kind remains
  a semantic port-declaration fact; it is not a layout fact.
  `extract_port_width` (ports_ifaces.py:186-231) and elaborated
  `type.bitWidth` are NOT port layout authority.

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
| 10 | absent symbol / missing module definition | `None` / `None` (keep existing missing-module warning) | P-MISSING |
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
| 25 | scalar port claim / unknown port claim | known `(0,0)` claim stays verified; `None` port claim unknown | P-CLAIM-KNOWN / P-CLAIM-UNKNOWN |

Port-specific existing-node precedence (do NOT reuse `repair_known_layout`):
  - The generic `repair_known_layout` (layout_resolver.py:72-88) refuses
    `is_port` nodes and is correct for data declarations. It stays unchanged.
  - Port nodes use a separate small setter: `node.width = authority_width;
    node.is_signed = authority_signed; extra["width"] = authority_width`.
    Known authority overwrites legacy placeholders and idempotently rewrites the
    same value.
  - **Documented exception to 3.3b "unknown never overwrites known":** when the
    authority returns `None` and an existing port node carries a fabricated
    width (`(0,0)`, `(63,0)`, `(1,0,0)`, `(3,0)` for an unpacked port, ...),
    the port setter clears it to `None`. The existing number is not a semantic
    declaration claim; preserving it would keep a fabricated width that no
    producer can distinguish from a real scalar. Data/declaration nodes keep the
    3.3b precedence unchanged.
  - A port node that is already known and matches the authority is a no-op; the
    idempotence test builds twice.

Unknown/missing propagation:
  `width=None` is the P215.1/P215.3.3b explicit-unknown sentinel. For a whole
  port it means "the declaration has no resolvable integral layout", not a
  1-bit value and not "not a port". Port direction/kind and `is_port=True` remain
  known facts. The unknown port node stays a structural endpoint; its
  `DriverRef` width/signed remain `None`; no bit children are synthesized from
  an unknown whole width; query/CLI surface `width: null`. Connection edges keep
  their structural identity; a legal width mismatch across a connection is not
  an error and does not propagate widths in either direction.

Producer preconditions:
  - Declaration authority exists only for a port symbol that is reachable from
    the owning scope's `get_signal_symbols` map. Missing map entry -> unknown;
    do not fall back to bitWidth, syntax range, neighbour signal, or port name.
  - Per-instance authority uses the elaborated instance body, so parameter
    overrides are visible. Module-definition map metadata may only be used for
    module-definition-namespace nodes.
  - Interface-port members use `<port>.<member>` keys already produced by
    `_add_interface_port_symbols`; a whole interface port itself has no key and
    is therefore unknown.
  - `extra["width"]` is a mirror, not a second source. Any code that consumes
    extra width must see the same value as node width.

Negative-space controls:
  - known scalar/vector/signed/struct/multidim/generate/interface-member pins
    stay value-for-value unchanged (K-KNOWN);
  - module instance nodes (`top.u`, INSTANTIATED_MODULE) and interface instance
    nodes (`top.ifc`) are not ports and are not rewritten;
  - a whole interface port must not adopt a member width (no 8-bit ifp);
  - an unknown port must not acquire a width from its connected signal, a
    select, or bit expansion;
  - a scalar port must not adopt a wider parent signal width;
  - an ascending port must not be normalized to descending;
  - an unpacked-array port must not adopt the array count as width;
  - `(1,0,0)` must not remain in any node/extra/JSON/snapshot width;
  - a call-assign/port destination must not be repaired by the 3.3c helper or by
    the generic data-declaration repair;
  - a known port must not regress to unknown because a secondary producer runs
    later.

Forbidden:
  no `extract_port_width` result as graph layout authority; no
  `width or (1,0)`; no `(1,0,0)`; no elaborated bitWidth for unpacked/ascending
  ports; no neighbour (`_port_width` parent map) width copy; no port
  `_backfill_connection_widths`; no select-driven port widening; no interface
  placeholder `(0,0)`; no port repair by `repair_known_layout` or
  `_is_whole_declaration_destination`; no duplicate port declaration map; no
  name/width heuristic; no golden refresh/skip to hide a wrong port width.
```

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
```

## Variant matrix

`Current at baseline` is the observed state at `d6003b5a`; `Target` is the
P215.3.3d contract. Rows marked *(fails)* must fail on the pre-change tree.

| # | Input / probe | Current at baseline | Target / fixture idea |
|---|---|---|---|
| P-SCALAR | `module top(input logic a, output logic y); assign y=a;` plus one instance | node `(0,0)`; instance port signed `None` | `(0,0)`, signed False on both; assert DriverRef agreement |
| P-VEC | `input [7:0]`, `output [3:0]` on top and instance | widths correct; instance signed `None` | widths unchanged, signed False; idempotent |
| P-SIGNED | `output signed [5:0] sg` top + instance | top True, instance `None` | both `(5,0)`/True |
| P-ASC | `input [0:7] asc` top + instance | top `(0,7)`; instance `(7,0)` *(fails)* | both `(0,7)`; assert value at `[0]`/`[7]` direction |
| P-MULTIDIM | `inout [1:0][7:0] md` top + instance | top `(15,0)`; instance `(1,0)` *(fails)*; extra (15,0) | both `(15,0)`; node==extra; no re-flatten drift |
| P-STRUCT | packed struct typedef port (top + instance) | known width via data-decl/bitWidth paths | flattened `(10,0)` both; signed preserved |
| P-UNPACKED | `input logic [7:0] up [0:3]` top + instance; also `up[1]` element | final base `(7,0)` but connection extraction `(3,0)` *(fails at extraction)*; extra (3,0) | extraction and final `(7,0)` element width; `is_array` True; element node `(7,0)`; no array-count width |
| P-IFACE-WHOLE | `my_if.slave ifp` port; instance `top.u.ifp` | `(1,0,0)` 3-tuple *(fails)* | `None`/`None`; 2-tuple schema respected; no member promotion |
| P-IFACE-MEMBER | same design; `ifp.p`, module-def `sub.ifp.p` | instance member `(7,0)`; module-def placeholder `(0,0)` *(fails)* | member `(7,0)`/False; placeholder from resolver; whole port untouched |
| P-REAL | `input real r` / `output real rr` top + instance | top `(0,0)`; instance `(63,0)` *(fails)*; DriverRef None | both `None`/`None`; DriverRef None; no (0,0) |
| P-STRING | `input string s` / `shortreal` | top string `(0,0)`; instance `(1,0,0)`/`(31,0)` *(fails)* | `None`/`None` on both; no fake scalar |
| P-MISSING | unit-level authority call with absent symbol/map entry (no compilable RTL shape) | `_port_width` falls back `(1,0)` *(fails)* | authority returns `None`; missing-module warning preserved |
| P-SCALAR-PARENT | `sub(input logic s)` connected to `[7:0] w` | `top.u.s == (7,0)` *(fails)* | `(0,0)`; connection endpoints keep own widths |
| P-PART-CONN | port connected as `u.a(w[6:1])` or port `.b(y[0])` | port own width may be correct; select child `(5,0)` | port unchanged; select child unchanged by 3.3d; no parent widening |
| P-GEN-INSTANCE | `generate ... sub u(.a(w))` instance `top.g[0].u.a` | width known in simple cases; signed None | resolver per instance body; canonical path; signed authority |
| P-PARAM | parameterized submodule instantiated twice with different widths | bitWidth path may flatten/lose direction per instance | per-instance resolver values; two instances may differ correctly |
| P-BITSEL-PARENT | port `[7:0] p` with an explicit select whose msb exceeds 7 (legal select of a wider dynamic type or a synthetic probe) | `bit_expansion` may widen parent to `(msb,0)` *(fails)* | port parent stays authority width; select child keeps its own width |
| P-COARSE | equal-width port-to-port copy; unknown-width port-to-port copy | typed layout excludes ports; coarse copy path | known equal stays coarse; unknown ports are not "equal"; no bit expansion |
| P-CLAIM-KNOWN | driver/bit claim through scalar/vector port | driver claim verified today; bit-claim control to be pinned | verified unchanged; no unknown inflation |
| P-CLAIM-UNKNOWN | claim through a real port; whole-interface-port claim | real port unknown today via the legacy port guard; whole interface port has no declaration claim | real port unknown via `width=None`; interface port is never verified as a declaration-layout claim |
| P-EXTRA | connection port nodes | extra width stale for multidim/unpacked *(fails)* | `extra["width"] == node.width`; `None` for unknown |
| P-DRIVERREF | `assign y = port;` / `assign port = x;` | node/ref widths disagree for multidim/real | node, source ref, dst_ref agree; both None for unknown |
| N-PORT-UNCLAIMED | `assign out = f(a);` where `out` is a port | 3.3c helper refuses port, generic repair refuses is_port | unchanged: port node still authority-owned here, never repaired by 3.3c |
| N-IFACE-MEMBER-PROMOTION | whole interface port plus members | whole port 3-tuple | whole port stays None even though members are known |
| N-UNKNOWN-NO-BITS | select under an unknown port (`r[0]`) | select child may exist | no synthesized bit child from the unknown whole width; explicit select semantics stay P215.3.2e |
| N-REG-PORT | `output reg` port upgraded to REG | `is_port` preserved; signed None | `is_port` still True; authority width/signed applied |
| K-KNOWN | P215.3.3a/b known scalar/vector/signed/multidim/generate/interface-member/struct/array controls | known | value-for-value unchanged (negative control) |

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
- P-SCALAR-PARENT, P-UNPACKED, P-ASC and P-MULTIDIM must fail before the change.
- P-CLAIM-* use `GraphSession.verify_claim` (driver and bit) with the same
  fixture; known claims must stay verified, real-port claims must stay unknown,
  and a whole-interface-port claim must never become verified.
- K-KNOWN reuses existing `test_p215_3_3a_layout_resolver.py`,
  `test_p215_3_3b_explicit_unknown.py`, `test_p215_3_3c_call_assign_layout.py`,
  `test_p195_3_scalar_width.py`, `test_p208_1_scalar_bit_width.py`,
  `test_non_ansi_port.py`, `test_width_extraction.py`,
  `test_p194_5g_instance_ports.py` controls.

## Consumer inventory

```text
authoritative layout:      semantic/layout_resolver.py:34-60 signal_layout
                           (signal_symbols -> cached get_signal_symbols;
                           scope_resolver._symbol_layout/_type_layout)
declaration key source:    semantic/exprs_drivers.py:35-45,84-104 port symbols
                           are Variable/Net children; :56-81 interface-port
                           members under <port>.<member>
port node creation:        driver_extractor.py:435-459 _create_port_nodes
                           (extract_port_width + extract_port_signed -> target
                           port authority; signed from authority)
                           driver_extractor.py:471-483 converter to be retired
                           with the caller
connection metadata:       connection_extractor.py:229-242 _collect_one_module
                           (extract_port_width per module -> target authority
                           per owning scope)
                           connection_extractor.py:587-608
                           _instance_port_metadata (type.bitWidth ->
                           target authority on the elaborated instance)
connection node creation:  connection_extractor.py:534-568 _extract_port
                           (node width + extra["width"] -> target authority,
                           mirrored extra)
connection width repair:   connection_extractor.py:473-486 _port_width
                           ((1,0) fallback + (0,0) parent-map heuristic ->
                           remove; unknown stays None)
                           connection_extractor.py:666-687
                           _backfill_one_edge/_backfill_connection_widths
                           (src-width copy into (1,0) port -> remove or make
                           a no-op for ports)
bit-select backfill:       bit_select_handler.py:61-99 _extract_all_widths
                           (port branch extract_port_width at :75; port
                           data-decl branch extract_data_width/direct
                           node.width at :78-90 -> target authority; select
                           child semantics unchanged/P215.3.2e)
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
                           member key or None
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
                           and :104-110 _node_layout_authority_unknown
                           (legacy is_port (0,0)/(1,0) exception becomes
                           redundant once unknown ports are None; target:
                           width-None only, known scalar stays verified)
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
                           P215_3_3A_LAYOUT_RESOLVER,
                           P215_3_3B_EXPLICIT_UNKNOWN,
                           P215_3_3C_CALL_ASSIGN_LAYOUT, P215_3_2_COVERAGE,
                           PLAN/CURRENT_TODO/CLAIMS (closure bookkeeping only,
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
10. **Query's legacy port guard would outlive its cause.**
    `_node_layout_authority_unknown` treats any `is_port` node with `(0,0)` or
    `(1,0)` as unknown. After the producer fix, `(0,0)` is a known scalar and
    unresolved ports are `None`; keeping the port branch would keep a
    legitimate scalar path uncertain (or force a second sentinel). Remove it
    in the same slice, after the producer change.

## Shared mechanism decision

- **One authority, one setter.**
  - `layout_resolver.port_layout(adapter, owning_scope, port_name)` returns
    strict `(width, signed)` via `signal_layout`. Interface-port members use
    the `<port>.<member>` key; whole interface ports have no key and return
    `(None,None)`.
  - `apply_port_layout(node, width, signed)` (naming finalized in
    implementation) is the only port layout writer: it sets `node.width`,
    `node.is_signed`, and mirrors `node.extra["width"]`. It does not use
    `repair_known_layout`.
  - Every producer in the inventory calls these two helpers. No producer keeps
    a private port fallback.
- **Owning-scope rule.**
  - Top-level port nodes use the top instance body symbol.
  - Instance port nodes use the elaborated instance body symbol (so parameters
    are resolved); never the parent module or the connected signal.
  - Module-definition-namespace nodes use the module definition symbol.
  - A missing symbol is unknown, with the existing missing-module warning.
- **Producer precedence.**
  - Declaration port-node creation and connection port-node creation both use
    the authority; the later per-instance pass re-applies the same value
    idempotently instead of deriving a new one.
  - The bit-select backfill and array metadata pass may maintain `is_array`,
    `parent`, and element metadata, but port width/signed come from the
    authority. `_mark_array_base` must not invent a port base width when the
    authority is unknown.
  - `bit_expansion` never widens an `is_port` parent from a select.
  - `_backfill_connection_widths` never writes a port; a legal width mismatch
    across a connection is represented by each endpoint's own layout.
- **No second identity or map.** Port names come from the semantic port
  declaration; the authority keys the existing scope map. No prefix/suffix
  repair, no folded-basename lookup, no new declaration cache.
- **Schema normalization.** Port width is either a 2-tuple `(msb,lsb)` or
  `None`; `(1,0,0)` and `(v,0,v-1)` never reach a node. Scalar stays `(0,0)`
  per `WIDTH_CONVENTION`; ascending stays `(left,right)`.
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
  3.3d only removes the now-redundant legacy `is_port (0,0)/(1,0)` exception so
  known scalar ports remain verified and unknown ports stay unknown; it does
  not remove query fallbacks or change path/connection claim semantics.
- **P215.5:** snapshot v2 and pre-3.3d snapshot re-save. 3.3d keeps
  `SNAPSHOT_VERSION = 1.0`; stale 1.0 snapshots remain loadable but are not
  3.3d evidence.
- **P215.3.2f/g:** do not delete `extract_port_width`, `bit_expansion`,
  `target_cutover`, the module-definition shadow-node cleanup, or the
  `signal_classifier` 3-tuple tolerance. 3.3d only removes their port-layout
  authority.
- **Not port layout:** `INSTANTIATED_MODULE` nodes (`top.u`), interface
  instance nodes (`top.ifc`), generate structural parents, and module
  definition shadow nodes that are not port/member placeholders. Only their
  port/member layout is corrected; their existence/identity is other owners.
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
- `SNAPSHOT_VERSION` remains **1.0** (`snapshot_manager.py:31-40`). Stale 1.0
  snapshots are loadable by the version check and can carry 3-tuples or
  fabricated port widths; the invalidator for a fresh build is the cache/build
  identity bump, not the snapshot version. Re-saving stale snapshots remains
  P215.5.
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
  P-SCALAR-PARENT, P-EXTRA, P-BITSEL-PARENT.
- C-49 (`CLAIMS.md:72`) currently allows `(1,0)` for explicitly unknown
  connection widths; its scoped wording must be reconciled by the scheduler at
  closure after the implementation proves `None`. This card does not edit it.

## Closure dependency

- **Required producers/facts:** P215.3.3a shared resolver and P215.3.3b
  explicit-unknown precedence (both complete); semantic port symbols and
  interface-member keys in `get_signal_symbols` (present); elaborated instance
  bodies for per-instance parameter resolution (present).
- **Can close here:** whole-port declaration layout for scalar, descending/
  ascending vector, multidim packed, packed struct/union, unpacked array
  (element width), top-level and instance ports (including generate/nested),
  per-instance parameterized ports; interface-port member layout; explicit
  unknown for whole interface/real/shortreal/string/absent ports; node /
  extra / connection / bit-select-parent / DriverRef agreement; removal of the
  port (1,0,0)/(1,0) fallbacks and neighbour/select guesses; the minimal query
  port guard narrowing.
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
new explicit-unknown states, node/extra/DriverRef agreement, query behaviour
for port claims, and graph baselines. An independent, read-only
pre-implementation design review of this card is **required** before any code
or test is written (`CODE_REVIEW_PROTOCOL` §3.2, `REPAIR_PLAYBOOK` §4.1). The
review must check state rows, producer inventory, the port-specific
unknown-clears-fabricated-known precedence, the 3.3c boundary, baseline impact,
and negative-space controls. Design review is not a WIP or closure review;
WIP review and the final frozen-tree closure review with the full canonical
gate remain mandatory after implementation.

## Open questions for scheduler / independent reviewer

1. **Port-specific unknown precedence.** Accept the documented exception that
   `None` clears a fabricated port width, although 3.3b preserves known
   declaration widths against unknown? The alternative (keep `(0,0)` for
   `real`/interface) would preserve the defect.
2. **`extract_port_width` disposition.** The card keeps the public API for
   compatibility and removes all product consumers, deferring deletion to
   P215.3.2f. Reviewer to confirm this does not violate the "one semantic
   implementation" rule, or require its contract to be tightened now.
3. **Baseline recapture scope.** Instance-port signedness changes from `None`
   to the declaration value across multiple golden files. Scheduler must
   accept the explained recapture and the fingerprint measurement in the
   implementation gate.
4. **Module-definition interface member placeholders.** The card treats
   `sub.ifp.p` `(0,0)` placeholders as in-scope member layout. If the reviewer
   considers module-definition shadow-node cleanup a separate owner, this row
   becomes a registered residual instead.
5. **`_instance_port_metadata` removal.** Replacing elaborated `type.bitWidth`
   entirely with the per-instance resolver means a map traversal miss yields
   unknown, not a bitWidth fallback. Reviewer to weigh this against real-project
   baselines (SERV/GPGPU) that may rely on the bitWidth path.
6. **Query guard narrowing.** Confirm that removing the legacy
   `is_port (0,0)/(1,0)` branch belongs to 3.3d (minimal agreement fix) rather
   than P215.4.
7. **`extra["width"]` mirror.** Confirm extra width must be kept in sync (it is
   serialized and consumed) rather than deprecated in this slice.

## Registered residuals (not closed here)

- Selected/element child layout and select-derived parent widths for non-port
  parents: P215.3.2e.
- Always/function/task output ports, function return, invocation-side folded
  identity: P215.3.2e.
- Module-definition shadow nodes that are not port/member placeholders and the
  instance-array/generate namespace residual: P215.3.2e/P215.3.2f (C-133
  remains scoped).
- `textual` query confidence for bracketed canonical names: P215.4/P215.3.2e.
- Snapshot v2, stale 1.0 snapshot re-save and payload normalization: P215.5.
- Deletion of `extract_port_width`/`extract_port_signed` and the
  `signal_classifier` 3-tuple tolerance: P215.3.2f/g.
- C-49 scoped wording reconciliation: scheduler at closure.
