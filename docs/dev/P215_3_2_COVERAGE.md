# P215.3.2 — bit producer coverage inventory

Date: 2026-12-14. The inventory started read-only; P215.3.2b took over class 1
(direct non-port equal-width BUS), P215.3.2c took over class 2 (whole-BUS
truncation/fill), and P215.3.2d takes over class 3 (continuous non-port
literal/replication). No legacy producer was deleted yet.

## Why a blunt takeover failed

Replacing the `target_cutover` stage with `EndpointCompiler` over every
compilable edge produced **65 regressions** (majority of the suite). The reverted
experiment added bit edges for classes the compiler does not yet reproduce
exactly (whole-bus copies, extension/fill, dynamic/always/function shapes).
The typed compiler currently has a narrow, correct slice; it is not a
drop-in replacement for `bit_expansion`.

A second experiment that simply removed `target_cutover` and let
`bit_expansion` own every edge was also reverted: it made the typed producer
dead and made the P214 typed/legacy tests tautological.

## Current ownership

| Graph | DRIVER edges | `is_target_edge` (typed) | producer |
|---|---:|---:|---|
| `golden_mini` | 43 | 0 | `bit_expansion` |
| `scope_contract` | 77 | 2 predicate hits (0 class-3 bit edges) | legacy output |
| `scheduler_minimal` | 86 | 2 at cutover (2 BUS class 1) | both |
| GPGPU corpus | 6870 | 20 at cutover (3 BUS + 17 BIT); final graph 86, 0 class 3 | both |

`target_cutover` owns a small slice on the canonical graph baselines; after
class 1 it was load-bearing on `scheduler_minimal` and the GPGPU corpus. Class 3
hits two predicates on `scope_contract` (`scope_contract` generated scalar
literal assignments) but adds **0** typed bit edges and **0** markers: the
one-bit mapping coincides with the existing coarse scalar literal driver, so
`apply_endpoint_edge` returns 0 and the graph delta is zero. Those two hits are
therefore predicate evidence, not a load-bearing typed producer; class 3 is not
load-bearing on the canonical baselines. On `golden_mini` the direct BUS copies
are all port endpoints, so the targeted count stays 0 (port/coarse remains
legacy by contract). The GPGPU corpus has no accepted class-3 edge and its
node/DRIVER counts are unchanged by P215.3.2d.

### golden_mini classes

```text
16  compiled COARSE port
12  compiled BUS port
10  ref-no-plan (1 ref)
 3  compiled COARSE non-port
 2  compiled BUS non-port
```

### scope_contract classes

```text
28  ref-no-plan
13  compiled BUS port
 9  function_summary (unsupported)
 8  missing_driver (legacy bit edges)
 5  compiled-fill BUS port
 5  compiled COARSE port
 4  compiled BIT port
 2  unresolved_source (unsupported)
 2  compiled-fill COARSE
 1  dynamic_source (unsupported)
```

`is_target_edge` excludes ports, ascending ranges, coarse precision,
dynamic/unsupported forms, always/function/struct producers, and whole
multidimensional packed values. Class 3 accepts only continuous, non-port
literal/replication endpoints whose destination is descending and whose bits
are fully covered by the typed plan; those are not a general constant
takeover. That is why the typed slice is empty on `golden_mini`.

`target_diff`/`is_target_edge` are final-graph predicates. On graphs where the
legacy bridge subsequently expands connected buses, their count is an
upper-bound, not a takeover record: GPGPU reports 86 final predicates but the
`target_cutover` stage itself accepted only 20 edges (17 BIT + 3 BUS). Exit
evidence for a class must come from the cutover stage, not `target_diff`.

## Why per-class staging is required

The compiler's bit mapping is only proven for direct, non-port, equal-width
BUS/BIT/Range copies. Other classes have different legacy semantics:

1. **whole-bus internal copy** — legacy emits no bit edges unless a slice is
   explicit; compiler would add them (graph/query delta).
2. **extension/fill** — legacy zero/sign extension is not identical to the
   compiler's fill policy; first takeover changed signed-extension bits.
3. **ports/coarse CONNECTION** — contract keeps coarse bus edges; compiler
   must not expand them.
4. **constants/replication** — different endpoint representation; the legacy
   producer owned the whole class until P215.3.2d. P215.3.2d now takes over
   continuous non-port literal/repeat endpoints; ports, always/function,
   ascending destinations and whole multidimensional packed bases remain
   legacy/refused below.
5. **always/function/struct members** — created or expanded at different
   pipeline stages; final binder binds endpoints but does not own bit layout.

## Staged plan (P215.3.2)

```text
P215.3.2a  inventory + class matrix (this document)              done
P215.3.2b  class 1: direct, non-port, equal-width BUS copies
           dual-produce parity on scope/golden/selected corpus,
           explicit graph/query delta, independent review          done
P215.3.2c  class 2: BIT/Range direct copies already owned by target_cutover
           append fills/extension one policy at a time            done
P215.3.2d  class 3: constants/replication endpoints               done (eighth READY WITH CAVEATS; C-243 verified)
P215.3.2e  class 4: always/function/struct bit layout handoff
P215.3.2f  delete target_cutover whitelist when every class is owned
P215.3.2g  delete bit_expansion legacy producer; bump snapshot/cache
```

Entry/exit criteria for every class:

- dual-producer comparison (`target_diff` or explicit mapping) is empty;
- scope 19/19, golden/query fingerprint deliberately updated;
- GPGPU smoke cta/ev unchanged;
- independent read-only review before the next class.

No class is allowed to silently widen `is_target_edge`; each addition gets
its own fixture and parity assertion.

## Resolved blocker for P215.3.2b (BUS takeover probe)

A narrow probe allowing only direct, non-port equal-width `BUS` copies
(`is_target_edge` precision `{BIT, BUS}`) produced just 3 suite failures, but
revealed a hard prerequisite: at the `target_cutover` stage the destination
node width is still stale.

```systemverilog
module top();
  logic [7:0] a, b;
  assign b = a;
endmodule
```

At the cutover stage `top.b.width == (1, 0)`; only after later width
normalization does it become `(7, 0)`. The compiler therefore emits a 2-bit
plan, not 8, and the graph ends with only `a[0..1] -> b[0..1]`. The final
binder/query then sees a truncated typed layout.

Root cause: node width normalization runs in `BitSelectHandler` at the end
of the pipeline (ordinary variables; `packed_member_layout` only covers
struct/union members), after `bit_nodes`/`target_cutover`.

Resolved by P215.3.3: a scope-aware semantic declaration map now covers
module body, nets and generate blocks; short-name keys are limited to
module-body declarations so a generate-local shadow cannot override a
module binding. Assign extraction uses it when creating nodes, so at
`target_cutover` the example node is `(7, 0)` and a generated scalar net is
`(0, 0)`. A BUS takeover can now be re-probed on
authoritative widths; it is still gated by dual-producer parity.

Prerequisite:

```text
P215.3.3  authoritative width/signed at extraction (incl. generate) done
```

The same truncated-width condition explains why the blunt all-edge takeover
regressed 65 tests: the compiler was planning against placeholder widths.
The width prerequisite is now a production change (P215.3.3); the bit
producer ownership itself is unchanged and remains gated by the staged plan.

P215.3.3 scope is assign node creation in the module body and generate
blocks (including generate for/if/case). Pre-existing gaps outside that
scope (hierarchical-name folding, interface member refs from a parent
module, call-assign destinations) remain tracked in P215.3.3a/b/c.

The former generate-`case` whole-bus coverage gap is closed by P215.3.2b's
`test_p215_3_2b_bus_takeover.py::test_generate_case_whole_bus_is_typed`
(active branch `c2`, five typed bit edges; inactive branches absent).

P215.3.3a subsequently closed the layout/hierarchy/interface-member portion:
shared layout resolver for assign/wire_init/net, canonical hierarchical node
ids, interface-port member layouts, and flattened multidimensional packed
whole widths; explicit unknown (P215.3.3b) and call-assign destinations
(P215.3.3c) remain tracked. See
[P215_3_3A_LAYOUT_RESOLVER.md](P215_3_3A_LAYOUT_RESOLVER.md).

## P215.3.2b class 1 implementation

`is_target_edge` now accepts `Precision.BUS` in addition to `BIT`, while still
requiring:

```text
continuous assign
direct_copy resolved driver
non-port endpoints (port/whole-bus CONNECTION stays coarse)
descending ranges
non-empty compiled plan
BUS: equal-width, or whole-signal truncation, or whole-signal zero/sign
     extension under the P215.3.2c policies below
BIT/Range: existing P214 fill parity
no whole multidimensional packed variable (explicit compiler refusal)
```

`apply_endpoint_edge` creates the bit nodes/edges for the accepted BUS edge and
`bit_expansion` skips that driver group, so one class has exactly one producer.
The compiler also refuses to expand a whole variable whose shared resolver
metadata says `packed_dims > 1`; that is a semantic refusal, not a name or width
heuristic. This is still a staged predicate; P215.3.2f deletes it only after
every class is owned.

### P1 root fix: multidimensional packed arrays

The first class-1 revision treated every BUS copy as if the variable had a flat
bit identity. For a multidimensional packed variable that identity does not
exist: `p[0]` selects an 8-bit element, not flattened bit 0. The compiler was
planning only the outer `[1:0]` dimension, so this input produced an exact but
wrong 1-bit driver:

```systemverilog
module top();
  logic [15:0] a;
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign p = a;
  assign y = p[0];
endmodule
```

```text
input       trace fanin top.p[0]
wrong out   top.a[0] (1-bit exact driver, distance 1)
shared      RefMeta/DriverRef did not carry packed dimensions; the shared
mechanism   scope/type resolver collapsed every packed array to its outer
            dimension, so BUS copies looked flat
fix         shared resolver exposes packed_dims; DriverRef carries it;
            whole multidim refs are refused by endpoint_compiler; an element
            select on a multidim base is an explicit coarse endpoint
why gone    the wrong path had no semantic bit identity to plan, so it is
            rejected before any typed bit node exists; the query falls back to
            the parent BUS (top.a, 16-bit, coarse) exactly like HEAD
```

Regression tests (`test_p215_3_2b_bus_takeover.py`):

```text
test_multidim_whole_copy_is_explicitly_not_expanded   plan empty, no bit edges
test_multidim_element_select_stays_coarse             p[0] coarse; fanin has top.a, not top.a[0]
test_multidim_cross_shape_copy_is_not_expanded        [3:0][3:0] -> [1:0][7:0]
test_packed_struct_whole_copy_is_class_one            identity bits + member offsets
```

Known residuals, explicitly not hidden:

```text
node width of a multidim variable still used the outer range (p == (1,0)),
  not the flattened 16 bits; P215.3.3a closed the whole-node flat width
element-aware identity (p[0] as an 8-bit element with member offset) belongs
  to P215.3.2e; until then it stays coarse, never a fabricated bit
second-level element select is still a pre-existing class-2 bug (HEAD and
  fixed output identical): q [1:0][1:0][7:0], assign b=q[0][0] reports a
  width-2 bit driver instead of the 8-bit element; owner P215.3.2e
unpacked array element select is the same pre-existing shape: m [2] of
  logic [1:0][7:0], assign b=m[0][1] reports a width-2 bit driver; owner
  P215.3.2e
manual DriverRef construction paths (always_extractor, function_extractor,
  struct_layout) do not copy packed_dims; currently unreachable for class 1,
  but must move to DriverRef.from_meta when class 4 is taken over; owner
  P215.3.2e
expression/per-ref DriverRef metadata (multi-ref concat, system casts, selects,
  ternary arms) can be width/signed None while the declaration node is known;
  whole-driver claims use node authority for known non-port/known-width nodes,
  while bit/precision queries need the P215.3.2e per-ref producer
class-property width in BitSelectHandler._extract_all_widths still uses the
  syntax/default fallback and can overwrite existing widths; owner P215.3.2e
trailing generate-parent names (e.g. G[0]) share the trailing-select parser
  boundary; graph parents stay structural unknown and generated declaration
  paths resolve normally; parser replacement remains P215.3.2e/P215.3.2f
function definitions inside generate blocks remain unexpanded in invocation
  expansion, and call arguments/function-return sources can retain folded
  identity; owner P215.3.2e (P215.3.3c destination-only scope)
```

Evidence:

```text
test_p215_3_2b_bus_takeover.py  13 tests
  internal BUS copy             typed 8 bit edges; legacy build emits 0
  port BUS copy                 not target, no bits
  always_comb whole copy        not target, no bits
  generate case whole bus       active branch typed (5 bits)
  multidim whole / cross-shape  plan empty, no bit edges (P1 regression)
  multidim reverse/same-shape   plan empty, no bit edges
  3D whole copy                 plan empty, no bit edges
  multidim element select       coarse; fanin top.a, not top.a[0]
  packed struct whole copy      identity bits + member offset edges
  packed union whole copy       identity bits (16)
  determinism                   two builds identical
scheduler_minimal baseline      +64 SIGNAL bit nodes, +32 CONNECTION, +24 DRIVER
                                2 typed BUS edges; later bridge synthesis expands
                                connected buses (intended downstream effect)
GPGPU corpus (pinned)           HEAD-equivalent 10165 nodes / 6865 DRIVER;
                                new 10175 / 6870 (+10 / +5);
                                target_cutover: 20 edges (17 BIT + 3 BUS);
                                final has 86 predicate hits (69 BUS + 17 BIT)
                                but that is post-bridge overcount, not takeover
golden_mini fingerprint         unchanged 77e74ff548ed (no non-port BUS target)
cache schema                    5.9 (graph semantics 66; 5.8/65 was the
                                P215.3.2b class-1 shape, invalidated when
                                whole-BUS fill policies added typed bits)
query delta                     whole-bus query unchanged; LSB-aligned
                                bit-select becomes exact; nonzero-LSB
                                equal-width copy currently returns a
                                coarse-BUS + correct-bit composite
                                (top.b[0] -> top.a bus + top.a[8] bit) and is
                                registered for P215.4 provenance work
```

Evidence caveat: the pinned GPGPU corpus is external and not present on the
independent reviewer machine; the reviewer verified the frozen gate log and
reproduced `scheduler_minimal` (HEAD 89/234 -> 153/290, +64/+56, cutover 2 BUS)
but did not independently recompute the GPGPU 10165/6865 -> 10175/6870 delta.

## P215.3.2c class 2 implementation — whole-BUS truncation + fill policies

P215.3.2b stopped at equal-width BUS copies because unequal widths change the
legacy graph. P215.3.2c takes over the three whole-signal policies one at a
time, while keeping explicit-range fill behavior from P214.3 unchanged:

```text
truncation          source 8-bit -> destination 4-bit, no fills
zero extension      unsigned source 4-bit -> destination 8-bit, fills 1'b0
signed extension    signed source 4-bit -> destination 8-bit, fills sign bit
```

The gate still requires continuous assign, a direct non-port copy, descending
ranges and a non-empty compiled plan. A BUS edge must have whole `SignalRef`
endpoints. Fills never pass by accident: no-fill plans cover equal-width and
truncation; the only fill plans accepted are zero extension of an unsigned
whole source and signed extension of a signed whole source, both with
`select is None`. The explicit-range policies are the same functions as P214.3,
now also accepting a whole destination.

The result is one producer per accepted driver group: the typed producer adds
the bit nodes/edges and `bit_expansion` skips that group. The legacy producer
emitted no bit edges at all for these whole-signal cases, so the typed graph
delta is intentional and query-visible.

### Query delta (baseline `c0ff3ae8` -> P215.3.2c)

The table below is scoped to **LSB-0 whole-signal vector** copies. Scalar and
nonzero-LSB cases have correct graph mappings but still expose parent-BUS
provenance debt in query metadata (see the P2-1/P2-2 residual below).

```text
input                                 before                      after
logic [7:0] a8; logic [3:0] b4;        top.a8 (bus, coarse)        top.a8[0] exact
  assign b4 = a8; trace fanin b4[0]
logic [3:0] z4; logic [7:0] z8;        top.z4 (bus, coarse)        top.z4[0] exact
  assign z8 = z4; trace fanin z8[0]
same, trace fanin z8[4]                1'b0 (fallback)             1'b0 exact
logic signed [3:0] s4; logic [7:0] s8; top.s4 (bus, coarse)        top.s4[3] exact
  assign s8 = s4; trace fanin s8[6]
whole BUS query b4                     top.a8 (bus)                top.a8 (bus) unchanged
```

Query provenance residuals (independent review P2-1/P2-2, owner P215.4) —
**fixed by P215.4a**; the snapshot below records the `39d6fbf6` state:

```text
input                                  issue in query layer (graph is correct)
logic a; logic [7:0] b; assign b = a;  b[4] is exact 1'b0, but parent BUS top.a
                                       is also mapped as driver -> pseudo
                                       multi_driver / driver_conflict=possible
logic [3:0] c; logic [15:8] d;         d[8] gets exact top.c[0] plus a pseudo
  assign d = c;                        1'b0; d[12] has only 1'b0 but
                                       driver_count=2, multi_driver=true
whole BUS / scalar destinations        scalar whole query gains a bit driver
                                       alongside the BUS driver
```

Root cause is unchanged query code: `signal_traversal` maps whole-BUS parents
by absolute bit index and `trace_common` `driver_stats` merges the parent BUS
into the bit driver set. P215.4 must use relative bit offsets and count only
semantic drivers. C-241 therefore claims exact bit fanin only for LSB-0 vector
whole-signal copies; scalar/nonzero-LSB/generate-parent metadata stays P215.4.

Evidence:

```text
test_p215_3_2c_bus_fill_policy.py  11 tests
  whole-BUS truncation              typed; 4 identity bits; whole query unchanged
  whole-BUS zero extension          typed; 4 identity + 4 zero fills
  whole-BUS signed extension        typed; fills use source sign bit
  legacy non-tautology              truncation/zero/signed emit no bits
  port / always_comb                not target, no bits
  mixed signedness                  fill follows source signedness, not LHS
  scalar extension                  a -> b[0] + 7 fills (graph exact)
  nonzero-LSB extension             c[0..3] -> d[8..11] + fills (graph exact)
  explicit-range zero extension     P214.3 plan unchanged
  explicit slice source             not class 2; legacy bits remain
  zero no-fill plan                 rejected by fill policy (hardening)
GPGPU corpus (pinned)               target_cutover still 20 (17 BIT + 3 BUS);
                                    no new class-2 candidates; not independently
                                    recomputed by the reviewer
golden_mini fingerprint             unchanged 77e74ff548ed
scheduler_minimal baseline          unchanged; reviewer independently recomputed
                                    HEAD/FIXED (153 nodes, 2 BUS targets)
cache schema                        5.9 (graph semantics 66)
full gate                           3998 (historical; 0 failed / 126 deselected /
                                    35 subtests); current baseline in INDEX
independent review                  READY WITH CAVEATS; P0/P1=0; 43 fixtures +
                                    Verilator 5.048 ground truth; P2 batch fixed
                                    or registered (artifact below)
```

Policies deliberately not taken over here: explicit slice/concat sources with
a wider destination (legacy bits remain), literal/replication sources
(P215.3.2d), and always/function/struct producers (P215.3.2e).

Residual by design: typed BUS bit edges are marked `missing_driver` by the
endpoint binder, exactly like legacy slice bits. P215.4 typed-first query must
not read those as semantic driver provenance; use the parent BUS edge until the
typed provenance phase. P215.4 must carry provenance (source driver, plan,
element state) on synthesized bit edges instead of re-deriving it from ids,
and must fix scalar / nonzero-LSB parent mapping and zero-fill `driver_count` /
`multi_driver` metadata.

### P215.3.2c independent review disposition

Artifact: [2026-12-14_c0ff3ae.md](../validation/reviews/2026-12-14_c0ff3ae.md)
(sha256 `5491e217860cac2118f61aba38a7eb46f43868fc54b0dca254b9e01bbfbb8c0c`,
saved verbatim). Verdict: **READY WITH CAVEATS**, P0=0 / P1=0; independent
43-fixture invariant matrix plus Verilator 5.048 ground truth agree with the
graph/fill policies; P215.3.2b multidim P1 remains closed.

```text
P2-1 scalar + nonzero-LSB query pseudo drivers   registered P215.4 (query layer)
P2-2 zero-fill driver_count=2 / multi_driver     registered P215.4
P2-3 test gaps / empty assertion                 fixed: 11 tests (legacy for
                                                 truncation, whole queries,
                                                 mixed/scalar/nonzero-LSB)
P2-4 zero parity accepted no-fill plans          fixed: returns False; test added
P2-5 doc counts / evidence scope                 fixed: P214 7 tests, TESTING/
                                                 INDEX describe 2c, GPGPU caveat,
                                                 scheduler reviewer recompute
P2-6 C-241 query assertion too broad             fixed: claim scoped to LSB-0
                                                 vector; residuals registered
```

P215.3.2c is merged only after the P2 fixes above; no P0/P1 re-audit required.

### P215.4a follow-up (query provenance root fix)

P215.4a addresses the query-layer residuals P2-1/P2-2 above without changing
the graph producer or cache/golden. Scalar and nonzero-LSB whole-signal
copies, zero-fill `driver_count`/`multi_driver`, scalar-target whole queries,
multi-instance generate parents (including signed fill and no sibling leak),
nonzero-LSB constant/literal targets, whole-bus same-root overrides and
duplicate slice aggregates now report semantic drivers; bit-query conflicts
remain reported, including same-root overlap (`w=a[3:0]; w[0]=a[1]`).
Independent re-review of P215.4a: READY WITH CAVEATS, P0/P1=0, P2=6; delta
addendum: READY, new P0/P1/P2=0; P2-2 (whole-bus override dedup) was fixed
and delta-verified, the remaining P2 residuals
(literal-target claim/resolution, bit-chain conflict noise, read-member struct
concat false parent-lift, bridge chain metadata, residual tests) are narrowed
and registered in [P215_4_QUERY_PROVENANCE.md](P215_4_QUERY_PROVENANCE.md),
C-242 and P215.4b/P215.3.2d/e/P215.4. Whole-BUS wire/constant-chain provenance,
legacy explicit-slice fill, missing-source-bit-node coarse fallback and 4 `"["`
checks in fanout mapping remain outside this step.




## P215.3.2d class 3 implementation — continuous literals and replication

P215.3.2d accepts `LiteralRef` and `RepeatRef` only when the existing
continuous-assign, non-port, descending-destination gate holds and the
destination bit specifications are writable and fully covered by the compiled
plan:

```text
literal      parsed token width/value/signedness must match the exact
             destination bit sequence; bits beyond the literal width are
             zero fill (unsigned) or sign fill (signed)
replication  repeated base bit identities must match the plan; bits beyond
             the repeated width are explicit 1'b0 fill
destination  SignalRef, RangeRef or BitRef must be descending, its bit specs
             must be created from an existing parent, and the resolved
             destination layout must be final: no element-only packed
             multidimensional or unpacked-array destination
             (`array_element`, `packed_dims > 1`). Explicit element
             range/bit destinations remain accepted. Element-only layout
             authority is P215.3.2e.
```

The policy validates both directions (bit identities and fill) in small
helpers (`_literal_plan_parity`, `_repeat_plan_parity`); it does not trust a
non-literal/non-replication mapping. A whole multidimensional packed repeat
base is refused in `assign_extractor._replication_ref` because the outer
dimension is not a flat bit identity; the compiler's whole-multidim guard is
hoisted before the literal/repeat branches, so a whole packed literal cannot
bypass it. Explicit range selects on a multidimensional element
(`{2{a[1][3:0]}}`) retain their typed identity; element-only replication
(`{2{a[1]}}`, also excluded by P214.4.2) remains untyped. Implicit width
conversions around replication are unwrapped before endpoint binding (fixing
widening/truncating replication), while an explicit signed cast
(`$signed({2{a}})`) remains untyped and legacy.

Implicit conversion handling changes the graph delta in both directions:
`assign widen = {2{a}}` and `assign trunc = {2{b}}` now have typed bit
identity, whereas a whole multidimensional base or an explicit cast still has
no typed plan. `is_target_edge` remains a staged whitelist; no class is
silently widened.

### Provenance marker and query delta

Every class-3 synthesized bit edge carries:

```text
extra.typed_parent                    = coarse parent edge src expression
extra.typed_parent_dst                = coarse parent edge dst
extra.typed_kind                      = "literal" | "replication"
extra.typed_parent_assign_type        = coarse parent assign_type
extra.typed_parent_condition          = coarse parent condition
extra.typed_parent_source_location    = {file, line_start, line_end, column}
                                        or None (exact parent location)
extra.typed_parent_extra              = list of additional parent identities
                                        (same identity fields) only when another
                                        class-3 assignment mapping coalesced into
                                        this child; one entry per distinct parent,
                                        idempotent on re-application
```

The parent identity is source + destination + assign_type + condition +
source_location. Destination and location are required: assignment/expression
IDs are populated after `target_cutover`, so they cannot identify the frozen
parent at marker-creation time. Matching by source expression, assign_type or
condition alone is insufficient: a whole literal and a same-source slice
literal would share identity and hide an override
(`assign w = 8'hAB; assign w[7:4] = 8'hAB` must count two drivers at
`w[5]`/`w[6]`/`w[7]`, with drivers resolving to one `1'b1`/`1'b0` id).
`test_noncontinuous_same_source_is_not_suppressed` separately pins the
same-source always-block guard.

Query driver stats count driver identities, not literal source strings.
A typed child and its exact coarse parent share one parent identity; when
another class-3 assignment mapping coalesces into that typed child, the
parent identity is appended to `typed_parent_extra` and contributes one more
identity. `has_typed_child_from` matches the primary identity and all recorded
coalesced identities. Non-class-3 drivers keep source-id accounting and are
counted separately. Thus a simple target is `driver_count=1`;
`assign w = 8'hAB; assign w[7:4] = 8'hAB` is `driver_count=2`,
`multi_driver=true` at `w[4..7]` (two assignment identities, even when the
driver list resolves to one `1'b0`/`1'b1`), untouched low bits stay `1`; and
two whole literal assignments count as two assignments, whether their RHS
source constants are the same or different (never three). This is the
multiplicity contract for class-3 assignments; it overlaps the documented
P2-3 chain-conflict residual, and the exact driver list, not conflict metadata,
is the fix here.

Legacy slice expansion deduplicates only against legacy-produced drivers, not
against synthesized class-3 typed children. Consequently an explicit-range
always_comb/always_ff assignment that shares a source-bit id with a class-3
child still contributes its own physical DRIVER edge and its own counted
driver identity; a whole non-continuous assignment remains a separate coarse
driver. This was the R-8 producer-side root fix; stats identity accounting is
the matching query-side fix.

This is temporary query provenance, not a new endpoint field; it survives
cache/snapshot serialization. The marker is transitional: P215.4 typed-first
must consume typed provenance rather than re-derive it, and P215.3.2f/g delete
the staged whitelist/legacy producer.

Before class 3, a direct literal target such as `logic [15:8] d; assign d =
8'hAB;` had the correct value but `resolution=bit_base_fallback` and
`verify claim` returned `unknown`; replication targets exposed the coarse
`{2{{a}}}` expression. After class 3:

```text
query                         before                after
top.d[11]                     1'b1, fallback/unknown 1'b1, exact/verified, dc=1
top.e[4] (4'hF widened)       1'b0, fallback/unknown 1'b0, exact/verified
top.r[0] ({2{a}})             {2{{a}}}, fallback      top.a[0], exact, dc=1
top.r[4] ({2{a}})             {2{{a}}}, fallback      top.a[0], exact, dc=1
top.one[0] ({2{b}})           {2{{b}}}, fallback      top.b[0], exact, dc=1
top.d[3] with override        value/fallback          1'b1 + top.b[1],
                                                    conflict=possible
```

Whole-bus queries remain coarse (`top.d` still yields the literal/expression
parent), and the known bit-chain conflict metadata (P2-3) and concatenation
literal claim residual (P2-1) are unchanged; direct literal targets are the
part of P2-1 closed here. Boundaries deliberately left legacy: ports, always
blocks, negative/unary literals, explicit casts, ascending destinations,
whole multidimensional packed literals/repeats (and element-only
replication), element-only packed-multidimensional or unpacked-array
destinations (layout authority P215.3.2e), parameterized repeat counts, and
scalar whole-query metadata outside the typed bit path.

Evidence:

```text
test_p215_3_2d_constant_repeat.py  35 tests
  literal whole target             8 exact bit edges; legacy build emits none
  literal range/bit destination    type identity and writability checked
  literal widening/truncation      zero/sign fill; destination coverage exact
  literal override                 untouched bits single; override keeps conflict
  repeat whole target             repeated identity; legacy build emits none
  repeat widening/truncation       zero fill beyond repeated width
  repeat ascending source          LSB-relative order preserved
  repeat range/bit destination     explicit destination slice ok; override conflict
  class-3 query                    exact resolution, dc=1, verified claim
  boundaries                       port/always/negative/cast/ascending/
                                   parameterized-repeat-count untyped
  multidim whole literal/repeat    refused, no fabricated bits
  multidim element select          explicit `{2{a[1][3:0]}}` exact; element-only
                                   replication stays untyped
  element-only destinations        packed multidim literal/repeat and unpacked
                                   array element refused (P215.3.2e)
  explicit element range dst       element range destinations exact
  same-source slice override       w=AB; w[7:4]=AB -> dc=2, multi=true at
                                   w[4..7]; no hidden override
  same-source noncontinuous guard  always_comb RHS is not suppressed by class 3
  explicit-range noncontinuous     whole+always_comb/always_ff range and bit
                                   overrides keep dc=2/multi=true/exact per bit;
                                   same and differing literal RHS both covered
  duplicate whole assignments      same and differing literal RHS count each
                                   assignment once (dc=2; no cc=3 overcount)
  apply target idempotence         second apply adds 0 edges; no marker or
                                   driver-stats mutation
  expression-RHS overrides         unary literal/signal, concat, binary,
                                   signal/constant/mixed/nested/bit-target
                                   ternary, always_comb/always_ff; literal
                                   and {N{a}} whole targets; override driver
                                   retained, dc=2, conflict=possible, claim
                                   verified; ternary branches stay conditional
                                   with combined condition attribution
  R-13 constant ternary branches    constant/mixed/nested/bit-target/
                                   always_comb/always_ff arms are conditional
                                   drivers; fifth-review mixed suppression fix is
                                   branch-aware; sixth re-audit closed R-13;
                                   false branch claim contradicted; `$unsigned`
                                   and `$signed` slices keep operand dependency
  R-15 direct candidate parity      all direct DRIVER edges per (src,dst)
                                   enumerated; only coarse literal/repeat
                                   edges with typed children suppressed;
                                   depth-1 and default see the same drivers
  R-16 element range metadata       pre-existing single-bit element nodes are
                                   filled through one shared idempotent helper
                                   (creation sites set metadata at construction);
                                   unknown coverage returns false; no sibling
                                   leakage and false claims contradicted
  R-17 depth/claim consistency      distinct assignments sharing a source
                                   root survive scalar projection; depth-1
                                   and default claims agree; sixth re-audit
                                   closed R-17 as filed
  R-18 residual boundaries          direct enumeration and the pre-existing
                                   single-bit metadata fill are shared; scope
                                   propagation and same-location elaborated-
                                   loop identity remain registered for
                                   P215.3.2e/P215.4
  R-19 always arm attribution       signed operands, `$signed`/`$unsigned`,
                                   element/bit selects and nested arms retain
                                   conditions and chain in always_comb/always_ff;
                                   pure cast arms report conditional=true and
                                   multi_driver=false; continuous and always
                                   share one semantic ternary-arm traversal;
                                   closed by seventh review for listed shapes
  R-20 cast-wrapped conditionals    `$signed`/`$unsigned` around a whole
                                   conditional and around a nested arm are
                                   transparent in detection and traversal for
                                   continuous and always; no condition signal
                                   becomes a driver, constant arms survive,
                                   true driver claims verify and condition
                                   claims are contradicted; default/depth-1
                                   parity and graph conditions/chains pinned;
                                   closed by eighth review
  overlapping class-3 counts       whole+bit and slice/slice: dc=2,
                                   multi=true, conflict=none on trace,
                                   drivers and driver_stats
  policy hardening                 nonliteral mapping/nonzero fill rejected at
                                   is_target_edge; non-COARSE precision rejected
scope_contract                     2 predicate hits, 0 typed bit edges/markers
                                   (`m_tern_nested.g1.c`, `m_tern_shadow.g.c`)
                                   no graph delta / not load-bearing
golden_mini                        0 targets; fingerprint unchanged 77e74ff548ed
scheduler_minimal                  unchanged 153 nodes, 2 BUS targets
GPGPU corpus (pinned)              10175 nodes / 6870 DRIVER unchanged;
                                   target_cutover 20 unchanged; 0 class-3 targets
query/cache                         cache schema 5.12 (graph semantics 69;
                                   5.11/68 prior class-3 shape and 5.10/67
                                   rejected initial-tree shape invalidated;
                                   5.9/66 class-2 superseded)
full gate                           4058 cases / 0 failed / 126 deselected /
                                   35 subtests; exit 0
independent review                  initial FAIL archived
                                   (2026-12-15_p215_3_2d_review.md:
                                   R-1 P0, R-2 P1, R-3..R-7 P2); second
                                   re-audit FAIL archived
                                   (2026-12-15_p215_3_2d_rereview.md:
                                   R-8 P0, R-9 P1, R-10..R-12 P2; R-1/R-2
                                   closed, R-3..R-7 closed/addressed); third
                                   FAIL archived (2026-12-15_p215_3_2d_rereview3.md:
                                   R-13 P0, R-14 P2); fourth FAIL archived
                                   (2026-12-15_p215_3_2d_rereview4.md:
                                   R-13/R-15/R-16 P0, R-17/R-18 P2; R-1..R-12
                                   and R-14 closed); fifth FAIL archived
                                   (2026-12-15_p215_3_2d_rereview5.md:
                                   R-13 P0 mixed-arm regression, R-17/R-18 P2;
                                   R-15/R-16 closed); sixth READY WITH CAVEATS
                                   archived (2026-12-15_p215_3_2d_rereview6.md:
                                   P0=0, P1=0, P2 R-19 always-arm attribution;
                                   R-13/R-15/R-16/R-17/R-18 closed); R-19 fix
                                   applied; seventh FAIL archived
                                   (2026-12-15_p215_3_2d_rereview7.md: P0=0,
                                   P1 R-20 cast-wrapped conditionals; R-19
                                   closed for listed shapes, R-1..R-18 remain
                                   closed); R-20 fix applied; eighth READY WITH
                                   CAVEATS archived (2026-12-15_p215_3_2d_rereview8.md:
                                   P0=0/P1=0/P2=0 open; R-20 closed; C-243
                                   may leave scoped; C-243 verified)
```

The GPGPU corpus is external and pinned at `ca3817b4`; smoke checks
(`stats_ok`, `cta_bus_control`, `ev_unknown_data`) pass with 34 modules and
10175 nodes. The reviewer may not have this corpus on their machine; the
numbers above are implementer evidence, not reviewer-recomputed evidence.

## Round-2 independent review disposition

Artifact: [2026-12-14_p215_3_2b_final.md](../validation/reviews/2026-12-14_p215_3_2b_final.md)
(sha256 `6ec63729fbd62383dc21f99306b5ba7fbc7f30b1674d69e73a7ae628cfe7cc52`,
saved verbatim). Verdict: **READY WITH CAVEATS**, P0=0 / P1=0; the Round-1
multidimensional P1 is closed by query-level and graph-level reproduction on
both HEAD and the fixed tree.

Review P2 disposition before merge:

```text
P2-1 truncation test copy-paste   fixed: trunc_src is now [7:0] -> [3:0];
                                  _bit_edges checks both src and dst
P2-4 intermediate 5.7 cache key   fixed: CACHE_VERSION 5.8 / graph semantics 65;
                                  the 5.7/64 intermediate graph shape cannot be
                                  hydrated after the P1 correction
P2-7 element-identity phase       fixed: comment now points to P215.3.2e
P2-8 C-238 historical row         fixed: restored 5.6/63/gate 3974; version
                                  migration documented under C-240
P2-2 second-level element select  registered: P215.3.2e (HEAD/fixed identical)
P2-3 manual DriverRef paths       registered: P215.3.2e (from_meta migration)
P2-5 remaining test gaps          covered: reverse/same-shape/3D/union added;
                                  nested second-level pinned by P215.3.2e
P2-6 nonzero-LSB query delta      registered: P215.4 provenance
```

Additional tests after review are P2 coverage additions, not a semantic change;
they were re-run with the full gate after the cache bump. The review artifact
remains the verbatim record of the frozen tree it reviewed.


## P215.3.2d review disposition

Initial independent review artifact:
[2026-12-15_p215_3_2d_review.md](../validation/reviews/2026-12-15_p215_3_2d_review.md)
(sha256 `95ddfa80cef41166b31c5601dee3592ef4750155d415f3145a75404569ea27bf`,
saved verbatim). Verdict: **FAIL**; P0=1 (R-1 exact-parent marker / slice
override multiplicity), P1=1 (R-2 element-only destinations accepted before
layout authority), P2=5 (R-3 scope_contract wording, R-4 stale gate count,
R-5 policy tests bypass full target gate, R-6 gate log predates final docs,
R-7 parameterized repeat boundary unregistered). The report is not edited.

Fix disposition before re-audit:

```text
R-1 P0   fixed: marker identity now includes parent dst + source_location;
               coalesced class-3 mappings mark typed_coalesced; stats retain
               the original coarse parent, restoring dc=2/multi=true for
               w=AB; w[7:4]=AB at w[4..7] while simple targets stay dc=1.
               Regression test added.
R-2 P1   fixed: class-3 destination policy requires resolved layout final
               (not array_element, packed_dims <= 1); element-only packed
               multidim and unpacked array element literal/repeat refused;
               explicit element range destinations stay exact. Tests added.
R-3 P2   fixed: scope_contract wording now says 2 predicate hits, 0 typed bit
               edges/markers, no graph delta / not load-bearing.
R-4 P2   fixed: stale 4038 historical gate reference updated.
R-5 P2   fixed: nonliteral/nonzero-fill tests now assert is_target_edge false
               through the full policy; precision gate split into its own
               full-gate test.
R-6 P2   addressed: final code/test/doc tree re-gated; gate log supplied to
               re-audit after the fixes (see archived re-audit artifact when
               available). Post-gate review-artifact/status bookkeeping is
               disclosed separately.
R-7 P2   fixed: parameterized repeat count documented as legacy boundary and
               pinned in the boundary test.
```

This first correction was subsequently superseded: the second re-audit found
R-8/R-9, and the coalescence counter was replaced by the `typed_parent_extra`
identity list plus identity-based driver accounting documented above.
Re-audit is required before C-243 can leave `scoped`; no P0/P1 is claimed
closed by this implementer note alone.

## P215.3.2d second re-audit disposition

Second independent re-audit artifact:
[2026-12-15_p215_3_2d_rereview.md](../validation/reviews/2026-12-15_p215_3_2d_rereview.md)
(sha256 `30bd05174c45e310f4a8cdacdd19ec2fd5d1ecd25cc25c7385e735634ff64bb0`,
saved verbatim). Verdict: **FAIL**; P0=1 (R-8 explicit-range non-continuous
override hidden by class-3 continuous whole), P1=1 (R-9 coalesced duplicate
whole overcount), P2=3 (R-10 apply idempotence, R-11 cache/graph version,
R-12 missing regressions). The report is not edited. R-1/R-2 were closed and
R-3..R-7 were closed/addressed by that review.

Fix disposition before a third re-audit:

```text
R-8 P0   fixed: legacy `_add_driver` deduplicates only against non-typed
               legacy drivers; synthesized class-3 typed children no longer
               mask an explicit-range always/always_ff edge. Query stats use
               shared parent identities plus separate legacy driver keys, so
               the class-3 assignment and the non-continuous assignment both
               count once (`dc=2`, `multi=true`, exact resolution, expected
               driver set). Tests cover every bit of same-valued comb/seq and
               differing-RHS range overrides, plus an explicit bit override.
R-9 P1   fixed: coalesced class-3 parents are recorded as distinct parent
               identities in `typed_parent_extra`; stats count each parent
               identity once and deduplicate it with its typed child/coarse
               parent. Two whole assignments count two (same or differing
               equal-valued RHS; no three), while whole+slice stays two.
               Multiplicity contract documented and regression-tested.
R-10 P2  fixed: coalescence bookkeeping is idempotent; a second
               `apply_target_edges` adds zero edges and mutates neither marker
               metadata nor driver stats. Class-3 re-apply test added.
R-11 P2  fixed: CACHE_VERSION 5.11 / GRAPH_SEMANTICS_VERSION 68; the rejected
               initial 5.10/67 graph shape cannot hydrate. Version/hydration
               tests, CACHE_CONTRACT, C-243 and P215.4 historical note updated.
R-12 P2  fixed: class-3 suite now 23 tests including R-8/R-9/R-10 regressions;
               targeted class-3 + P215.4a = 48; full gate 4046/0.
```

A third independent re-audit is required before C-243 leaves `scoped`.

## P215.3.2d third re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview3.md](../validation/reviews/2026-12-15_p215_3_2d_rereview3.md)
(sha256 `3620c15fac7c452299e6f1079bbaa55c8fe6afce2797c164234898f2bc12fb07`),
archived verbatim. Verdict: **FAIL**, P0=1 / P1=0 / P2=1. R-1 through R-12
were closed as filed; R-13 (P0) found expression-RHS explicit-range overrides
still hidden by class-3 typed bits; R-14 (P2) flagged missing count/multi
coverage for overlapping slice/slice and whole+bit shapes.

Fix disposition before a fourth re-audit:

```text
R-13 P0  partially fixed: one shared per-bit driver resolver
               (trace/core/query/bit_drivers.py) enumerates direct bit
               drivers, parent-bus drivers and overlapping sibling-slice
               drivers, and skips only assignments already materialized at
               bit level (class-3 typed child or legacy bit expansion).
               Traversal (recursive and depth-1 verification), driver_stats
               and claim verification consume that resolver. Expression-RHS
               slice overrides are retained as coarse legacy drivers, grouped
               by assignment identity; class-3 typed children still
               suppress only their own parent identities. Query results now
               include the override driver, report conflict=possible, and
               true-driver claims verify; the bit endpoint stays exact
               because the class-3 typed bit node resolves, while the
               driver union/conflict exposes the coarse overlap. The fourth
               review found this closure partial: constant/mixed/nested/
               always/bit-target ternary branches and `$unsigned` slices were
               still hidden; see the fourth disposition below.
R-14 P2  fixed: class-3 suite was 25 tests at the third review; R-13 regressions cover continuous
               unary literal/signal, concat, binary, ternary,
               always_comb/always_ff, and literal plus repetition whole
               targets; R-14 asserts dc=2/multi=true on trace, drivers and
               driver_stats for whole+bit and slice/slice overlaps.
```

Targeted class-3 + P215.4a + build identity = 25 + 25 + 6 = 56 tests.
C-243 remains `scoped`; a fourth independent re-audit is required before it
leaves `scoped` or the row is staged for commit.


## P215.3.2d fourth re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview4.md](../validation/reviews/2026-12-15_p215_3_2d_rereview4.md)
(sha256 `a17236dabba79829c74ce291dcc4f88d33d6d1dfcbbdf838a8b08c0bc03db49f`),
archived verbatim. Verdict: **FAIL**, P0=3 / P1=0 / P2=2. R-1 through
R-12 and R-14 were closed as filed; R-13 remained open (constant/mixed/nested/
always/bit-target ternary branches and `$unsigned` slice dependencies hidden);
R-15 (P0) reported default recursive fanin empty for a coincident 1-bit
literal target; R-16 (P0) reported range-less sibling bit nodes leaking
spurious drivers and a false verified claim; R-17/R-18 were P2 test/docs and
shared-resolver completeness findings.

Fourth-review fix disposition (historical; the fifth re-audit found the
R-13 mixed-arm regression below):

```text
R-13 P0  attempted: constant, mixed, nested, bit-target and always_comb/always_ff
               ternary arms on bit/slice destinations are explicit conditional
               driver candidates. Extraction emits constant arm literals with
               their semantic widths and condition paths; all bit/slice branch
               edges carry `conditional_branch`; assignment identity groups
               branch alternatives for stats; always-block branch edges use the
               combined condition; `$signed`/`$unsigned` are recognized as
               value conversions so slice operand dependencies survive. Both
               true and false branch claims verify, and a wrong constant arm is
               contradicted. Regression suite covers all forms.
R-15 P0  fixed: one direct candidate enumeration now owns every DRIVER edge
               for a (src,dst) pair in both recursive and depth-1 traversal;
               typed-child suppression is per coarse literal/repeat edge, not
               per source. Default and depth-1 see the same drivers for
               coincident 1-bit literal, class-3 slice and repeat targets.
R-16 P0  fixed: the bit-expansion and endpoint-compiler paths fill parent/range
               metadata on pre-existing single-bit element nodes; `_covers_bit`
               returns false when coverage cannot be established. Sibling
               expression bit targets (`~1'b0`, binary, concat, casts) no
               longer leak drivers; false claims are contradicted.
R-17 P2  addressed at fourth review: tests covered constant/mixed/nested/
               always/bit-target ternary, `$unsigned`, non-class-3 sibling
               expressions and false claims; fifth review later found the
               mixed expectation and closure prose still overstated.
R-18 P2  addressed: direct enumeration/suppression is shared by depth-1,
               recursive traversal, stats and verification; depth parity is
               tested; scalar projection is assignment-identity aware. Scope
               propagation and same-location elaborated-loop identity remain
               documented residual risks (P215.3.2e/P215.4).
```

The class-3 suite is now 35 tests; targeted class-3 + P215.4a + build
identity = 66 tests. `CACHE_VERSION` is 5.12 and `GRAPH_SEMANTICS_VERSION` is
69; the 5.11/68 class-3 shape cannot hydrate. Golden fingerprint remains
`77e74ff548ed`; cache 5.12's conditional-branch metadata is only emitted for
bit/slice destinations, so the golden whole-signal ternary graph shape is
unchanged. The eighth independent read-only re-audit returned READY WITH
CAVEATS (P0=0/P1=0/P2=0 open) and explicitly allowed C-243 to leave `scoped`;
C-243 is promoted to `verified`.

Whole-signal ternary targets keep the pre-existing extraction shape: constant
arm edges and combined always-block condition attribution are materialized only
when the destination is a bit/slice. This preserves the legacy whole-target
graph and edge-condition contract (including asynchronous-reset truth tests)
while selected destinations gain explicit branch candidates. The R-16 range
metadata contract applies uniformly to every pre-existing single-bit packed
element, so two graph baselines were intentionally recaptured per the
`test_graph_baseline.py` rule:

```text
generate_forms   8 nodes: bit_range None -> "[0]".."[3]" (top.din, top.dout);
                 node/edge counts unchanged (34 nodes / 42 edges)
scheduler_minimal 1 node: Scheduler_minimal.s0_reg[0] bit_range None -> "[0]";
                 node/edge counts unchanged (153 nodes / 290 edges)
```

No nodes or edges were added or removed by this recapture; the diff is solely
the R-16 parent/range metadata now required for fail-closed bit coverage. The
canonical graph fingerprint test remains PASS `77e74ff548ed`; the separate
graph-baseline snapshots were updated deliberately rather than bypassed.


## P215.3.2d fifth re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview5.md](../validation/reviews/2026-12-15_p215_3_2d_rereview5.md)
(sha256 `a47fcfad84637c74888740624f0445e382d8ac071a0c3dd98847c75b3e8391a6`),
archived verbatim. Verdict: **NOT READY (FAIL)**, P0=1 / P1=0 / P2=2.
R-15 and R-16 were closed as filed. R-13 remained open: the new mixed-arm
materialization check suppressed a signal arm whenever a sibling conditional
arm at the same assignment location had been materialized, so
`sel ? b : 4'hF` returned only the constants and reported `exact`; the class-3
test expectation for `top.mixed[4]` encoded that incomplete set. R-17/R-18
remained open for overstatement and the three independent metadata writers.

Fix disposition before a sixth re-audit:

```text
R-13 P0  fix applied: materialization suppression is now branch-aware
               (`_branch_identity`: condition + condition chain). A coarse
               slice edge is suppressed only by a direct edge of the same
               assignment and same conditional arm; a materialized constant
               arm can no longer suppress the sibling signal arm. Mixed
               continuous/reversed/always_comb/always_ff/nested slice
               ternaries retain both the signal and constant candidates; the
               mixed expectation is corrected and true signal-driver claims
               verify. Whole-target ternaries remain materialized only for
               bit/slice destinations, and a regression pins their legacy
               graph shape/condition attribution.
R-17 P2  addressed: mixed-arm expected drivers corrected; true signal-arm
               tests added for continuous, reversed, always_comb, always_ff,
               nested, `$signed` and depth parity; whole-signal legacy shape
               is pinned; coverage/C-243 prose is scoped to fifth-review
               fixes and a pending sixth review.
R-18 P2  addressed: the per-bit resolver's assignment-identity suppression is
               branch-aware; pre-existing single-bit element metadata now has
               one idempotent fill helper (`graph/bit_metadata.py`) called by
               the bit expansion, legacy BIT_SELECT repair and endpoint
               compiler paths (creation sites set metadata at construction);
               the shared direct enumeration remains. Scope
               propagation and same-location elaborated-loop identity remain
               documented residual risks (P215.3.2e/P215.4).
```

The class-3 suite was 31 tests at this disposition. The sixth independent
read-only re-audit followed (below); this section records implemented fixes,
not an accepted closure.


## P215.3.2d sixth re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview6.md](../validation/reviews/2026-12-15_p215_3_2d_rereview6.md)
(sha256 `1ed90c518da155924cadbb0ca4e10b06f26dd4e737765c6cfa945b8378040924`),
archived verbatim. Verdict: **READY WITH CAVEATS**, P0=0 / P1=0 / P2=1.
R-13, R-15, R-16, R-17 and R-18 were closed as filed; R-1..R-12 and R-14
remained closed. The single new finding, R-19, was always-block ternary
condition attribution losing branch conditions for signed operands,
`$signed`/`$unsigned`, element/bit selects, pure-cast arms and bit targets.
Driver sets, `exact` resolution and claims remained correct, but
`multi_driver`/`conditional_drivers` and branch conditions were wrong, and the
general "combined-condition attribution" prose overstated the implementation.

Fix disposition before a seventh re-audit:

```text
R-19 P2  fix applied: the continuous and always extractors now consume one
               shared semantic ternary-arm traversal (`ternary_arm_conditions`)
               that unwraps conversions, traverses casts and element/bit
               selects, collects every leaf signal of each arm, and composes
               nested condition paths. Signed, cast, select, bit-target,
               nested and pure-cast always_comb/always_ff forms now attach the
               same condition/chain as their continuous controls; their
               conditional_driver/multi_driver flags and claims agree. New
               regressions cover every listed shape at default and depth-1 and
               assert graph conditions, chains, markers and claims. The shared
               traversal also removes 18 legacy string checks, so C-104 and the
               scanner fingerprint move from 2769 to 2751 findings (10 allowed,
               2741 known, 0 new). Metadata wording is narrowed to a shared
               fill helper for pre-existing nodes; creation sites still set
               metadata at construction. Stale staged-plan status is corrected.
```

The class-3 suite was 33 tests at this disposition. The seventh independent
read-only re-audit followed (below); this section records implemented fixes,
not an accepted closure.


## P215.3.2d seventh re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview7.md](../validation/reviews/2026-12-15_p215_3_2d_rereview7.md)
(sha256 `5e7f5fd6f4c2d09bb022bb3dcf5420eba1860ffef181831ac0c1204df04b58a1`),
archived verbatim. Verdict: **FAIL**, P0=0 / P1=1 (R-20) / P2=0.

R-19 was closed for all arm shapes it enumerated (signed scalar,
`$signed`/`$unsigned`, part/bit select, unpacked element, pure-cast, bit target,
plain nesting, `always_comb`/`always_ff`, default/depth-1), and R-1..R-18
remained closed. R-20 was a new P1: system-cast-wrapped conditionals were
still not traversed. `always_comb q[7:4] = $signed(sel ? a : b)` hid the
conditional from always detection, reported `sel` as a driver, and made a
`sel` driver claim verified; with constant arms the branch constants were
lost. `sel ? $signed(sel2 ? a : b) : 4'hF` hid the inner `sel2` condition in
both continuous and always, reported `sel2` as a driver, and made a
condition-driver claim verified. The helper traversed casts only when they
were leaves, not when they wrapped a conditional.

Fix disposition before an eighth re-audit:

```text
R-20 P1  fix applied: one shared conditional normalization
               (`conditional_core`) descends parentheses, implicit/type
               conversions and recognized `$signed`/`$unsigned` Calls to find
               the semantic ConditionalOp for both extractors' detection and
               for nested arm recursion. A shared branch-leaf traversal
               (`ternary_branch_signals`) recursively enters cast-wrapped
               conditionals and excludes their condition signals, so condition
               signals cannot become data drivers. Constant-arm traversal uses
               the same normalization. Continuous and always now report
               identical driver sets, no condition-signal driver, correct
               conditional/multi flags, exact resolution, verified true-driver
               claims, contradicted condition-driver claims, and matching graph
               conditions for whole-cast and nested-arm cases, at default and
               depth-1. New regressions cover both cases and constant arms.
               The shared traversal removes 9 further legacy string checks:
               scanner 2742 findings (10 allowed, 2732 known, 0 new), C-104/
               C-135/C-225 and tests updated. The metadata docstring is
               narrowed to "shared fill helper".
```

The class-3 suite was 35 tests at this disposition. The eighth independent
read-only re-audit followed (below); this section records implemented fixes,
not an accepted closure.


## P215.3.2d eighth re-audit disposition

Artifact:
[2026-12-15_p215_3_2d_rereview8.md](../validation/reviews/2026-12-15_p215_3_2d_rereview8.md)
(sha256 `f7f7914bcb9459c1573fc674c9097f078e8985c2d90cdee21aeff2f3f942a225`),
archived verbatim. Verdict: **READY WITH CAVEATS**, P0=0 / P1=0 / P2=0 open.
R-20 was closed; R-19 remained closed for its enumerated arm shapes; R-1..R-18
remained closed as filed. The reviewer verified the frozen `v9` patch (38
files, live diff hash `1af38bc0…`) and the existing full-gate log
(`/tmp/gate_p215_3_2d_v11.log`, 4058 cases / 0 failed / 35 subtests / exit 0;
scanner 2742, 10 allowed, 2732 known, 0 new; golden `77e74ff548ed`) without
rerunning canonical, per the intermediate-delta review rule. An independent
21-target cast/nested-arm matrix across continuous and always_comb/always_ff
confirmed exact driver sets, no condition-signal drivers, correct flags,
graph conditions/chains/markers, verified true-driver claims and contradicted
condition-driver claims. The class-3 suite is 35 tests; targeted checks passed
(95 tests in the reviewer's set); static gates passed 26/26. The two R-20
tests fail on the reconstructed pre-fix tree (non-vacuous). The reviewer
reported safe-to-commit **Yes** and C-243 may leave `scoped` **Yes**;
non-blocking observations were recorded (R-20 tests do not pin `$unsigned` /
always_ff, one pre-existing same-source-in-both-arms condition edge, nested
chain granularity, historical metadata wording, and intentional cast-only
wrapper transparency). No open P0/P1/P2 remains for this item.


### Eighth addendum

The final docs/process addendum ([artifact](../validation/reviews/2026-12-15_p215_3_2d_rereview8_addendum.md),
sha256 `1ecdac00066e8e398a83d626bd4e47dc0678cb7f892b5e88d88635f17bb86cf2`)
confirmed C-243 `verified` and the v9→v10 code/test delta with the final gate
log. It raised two P2 documentation/process caveats: F1 stale current evidence
wording ("eighth pending") and F2 inconsistency with RELEASE_DISCIPLINE on
post-gate docs-only bookkeeping. Both were corrected: the evidence block now
records the eighth closure, and the gate-tiering rules distinguish final
code/test/tool freezes (full gate, re-freeze on change) from docs/claims/review
artifact bookkeeping (no full rerun, docs/static plus final addendum review).
No source/test/tool code changed after the v9 eighth review.


A second final docs check found F1 still present because the first correction did
not match the exact Evidence-block wording; it was archived as
`2026-12-15_p215_3_2d_rereview8_final.md` (NOT CONFIRMED, F2 resolved, F1 open).
After the exact Evidence block was corrected, the final confirmation
`2026-12-15_p215_3_2d_rereview8_final2.md` returned **PASS** (P0=0/P1=0/P2=0
open; F1 closed, F2 resolved; safe-to-commit Yes) on the frozen 44-file tree
(`v12` patch, final gate `v13`: 4058 cases). C-243 remains `verified`.
