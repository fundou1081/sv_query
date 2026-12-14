# P215.3.2 — bit producer coverage inventory

Date: 2026-12-14. The inventory started read-only; P215.3.2b now takes over
class 1 (direct non-port equal-width BUS). No legacy producer was deleted yet.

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
| `scope_contract` | 77 | 0 | `bit_expansion` |
| `scheduler_minimal` | 86 | 2 | both (class 1 + bridge synthesis) |
| GPGPU corpus | 6870 | 20 at cutover (3 BUS + 17 BIT); final graph 86 | both |

`target_cutover` owns a small slice on the canonical graph baselines; after
class 1 it is load-bearing on `scheduler_minimal` and the GPGPU corpus. On
`golden_mini`/`scope_contract` the direct BUS copies are all port endpoints, so
the targeted BUS count stays 0 (port/coarse remains legacy by contract).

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

`is_target_edge` excludes ports, ascending ranges, coarse precision, fills,
constants, replication, dynamic/unsupported forms and whole multidimensional
packed values. That is why the typed slice is empty on the fixtures.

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
4. **constants/replication** — different endpoint representation; legacy
   producer still owns.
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
P215.3.2d  class 3: constants/replication endpoints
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
node width of a multidim variable still uses the outer range (p == (1,0)),
  not the flattened 16 bits; flat layout belongs to P215.3.3a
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
