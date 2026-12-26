# P215.3.2g — delete the `bit_expansion` legacy DRIVER producer; bump snapshot/cache

> **Status**: **CLOSED** as a PLAN item at `ec8dd4c5` (implementation
> `819dd979`→`a4e3f07d`, baseline recapture `729203cd`, doc sanitize
> `ec8dd4c5`). Design r1 NOT READY → design re-review r2 READY WITH CAVEATS
> P0=0/P1=0; WIP round1/round2; final closure READY WITH CAVEATS P0=0/P1=0/P2=4.
> See §13 for closure evidence.
> **Baseline**: isolated worktree `e06cc9d6` (clean detached); r1 review
> target `5d541fd9`. P215.3.2f closed
> at `f4859329` (final addendum `d0a53437`); cache `5.21` / graph semantics `78`
> / snapshot `1.0`; typed applicability authority `p215.3.2f-v2`; fingerprint
> `02d725af5728` (golden_mini).
> **Profile**: arch_update.
> **Preconditions**: [P215.3.2f](P215_3_2F_CUTOVER_DELETION.md) closed;
> [P215.3.2e](P215_3_2E_CLASS4_LAYOUT.md) both milestones closed;
> [P215.3.3a](P215_3_3A_LAYOUT_RESOLVER.md),
> [P215.3.3b](P215_3_3B_EXPLICIT_UNKNOWN.md),
> [P215.3.3c](P215_3_3C_CALL_ASSIGN_LAYOUT.md),
> [P215.3.3d](P215_3_3D_PORT_LAYOUT.md) closed; P215.3.2b/c/d closed per
> [P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md).
> **Non-goals**: remove query fallbacks or redesign query provenance/stats
> (P215.4); snapshot v2 payload/normalization/re-save (P215.5); full canonical
> (P215.6); re-open class-4 layout, port layout, call-assign identity, or the
> task-formal interpretation; add any new RTL semantic capability.
> **Design-review requirement**: independent pre-implementation design review
> (read-only) must close P0/P1 before implementation; WIP and frozen-tree
> closure reviews follow [CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md).
> Targeted tests + static gates are the stage gate; full canonical is deferred
> to P215.6 per the incremental-series instruction.

---

## r1 review disposition (`5d541fd9`)

```text
Verdict at r1: NOT READY, P0=0 / P1=1 / P2=4
  (/tmp/p215_3_2g_design_review.md). This revision is design-only.

P1-1  closed by design: §2.0 defines explicit RTL bit DRIVER edges vs
      synthesized DRIVER bit edges vs carrier edges; §2.1 adds origin states
      and explicit-RTL/synthesized-legacy rows; I1/I2/I3, Z1/Z2/Z3/Z4,
      F-G-ZERO-UNMARKED, F-G-APPLICABLE-*, C2/C3 are restated to count only
      synthesized edges; fixtures F-G-EXPLICIT-BIT (`y[3]=a[3]`) and
      F-G-EXPLICIT-SLICE (`y[2:0]=a[2:0]`) added; Z1 now compares the
      final-graph identity set to the plan, not "edges added".
P2-1  closed by design: Step 1/C1/§3.1 include deleting the `slice_bits`
      token from `packed_member_layout.requires` (graph_builder.py:217),
      because `GraphPipeline._resolve_order` rejects an orphan requires token.
P2-2  closed by design: §7 commits to the exact stale predicate — on
      `legacy_typed_applicability`, any bit-level DRIVER claim is explicit
      unknown regardless of marker — and §8 adds the unmarked-legacy-bit
      f-v2 snapshot regression.
P2-3  closed by design: §3.5 B3 enumerates all `SVQ_TYPED_DRIVER` test sites
      (p212_2, p212_4, p213_2, p213_3; p212_3 is the companion dead-producer
      test), the full unused-import deletion list, and the regression-test
      paths.
P2-4  closed by design: §7/C6 state that bumping the authority to
      `p215.3.2g-v1` flips *all* f-v2 snapshots to legacy and require the
      f-v2-fresh tests to be updated.
Census: Step 0 MUST run before deletion in a pyslang environment and be
      green (Z1-Z4) on the named corpora + synthetic shapes (§5, §11 B6).
```

---

## 0. Executive decision

```text
G1 / G2 resolution: G1-DELETE + G2-ZERO (one decision, not two alternatives).

  Delete the entire legacy DRIVER bit-producer path:
    - `expand_slice_bit_nodes` LHS/RHS slice + constant expansion
      (bit_expansion.py:22-283)
    - the DRIVER branch of `synthesize_missing_bit_bridges`
      (bit_expansion.py:772-806)
    - the dead parallel producer `typed_bit_layout.layout_resolved_edges`
      and `expand_slice_and_typed` (typed_bit_layout.py:13, 164-174)
    - the stage `slice_bits` (graph_builder.py:129-134) and the obsolete
      `_add_driver` typed-marker dedupe/skip scaffolding
      (bit_expansion.py:104-150).

  Retain:
    - `typed_applicability` as the only **synthesized** DRIVER bit producer
      (typed_applicability.py:28-42; endpoint_compiler.py:438-466).
      Explicit RTL select edges created by the extractor are not synthesized
      and are not covered by this "only" (see §2.0).
    - `create_hierarchical_bit_nodes` (structural BIT_SELECT/node creation;
      it emits no DRIVER edge)
    - `expand_bus_conn_bit_bridges` (CONNECTION edge kind only)
    - typed provenance markers (`typed_parent` / `typed_applicability_*`)
    - the coarse DRIVER edge for every non-applicable shape as the explicit
      unknown carrier. No replacement "unknown producer" is added: absence of
      a bit producer + a coarse edge IS the explicit unknown.

  Why not retain the legacy producer for non-applicable shapes (pure G2):
    the retained body is exactly the name/id/width-guessing path that
    AGENTS.md rule 11 forbids (it reads node ids, `_bus_bit` index defaults,
    `_unary_slice_expr` strings, and fabricates bits for missing
    drivers). Keeping it means a second semantic authority and makes
    "zero legacy emissions for retained non-applicable shapes" unprovable,
    because those shapes are the ones it emits for.

  Safe? Conditional YES: deletion is safe after the executable census in §4
  proves every taken-over edge's typed plan already covers the legacy bit
  identity set, and every non-applicable shape is explicitly classified.
  Without that census, deletion is NOT safe (see §11 B1). No code is changed
  by this card.

Cache / snapshot decision:
  CACHE_VERSION 5.21 -> 5.22 and GRAPH_SEMANTICS_VERSION 78 -> 79 are
  MANDATORY under G1-DELETE: the legacy producer is still the only producer
  for real non-applicable shapes (executed census: scheduler_minimal's 8
  `data_in[k] -> buf_q[0][k]` unpacked-element copies; scope_contract in this
  tree contributed **0** legacy bits, 88->88 DRIVER), so deletion removes
  graph edges by construction. Snapshot stays 1.0 with a new exact authority id
  `p215.3.2g-v1`; pre-g authority/absent marker is stale and bit claims on
  it are explicit unknown (or the loader refuses). P215.5 still owns v2.
```

---

## 1. Task card

```text
id / profile:        P215.3.2g / arch_update
title:               delete bit_expansion legacy producer; bump snapshot/cache
input / requirement: after P215.3.2f the typed producer is the sole authority
                     for every compilable DRIVER edge, but bit_expansion still
                     contains a second DRIVER bit producer for explicit
                     slices/constants/unknown shapes and a DRIVER bus-bridge
                     synthesis path. Delete the dual producer so a DRIVER bit
                     exists iff the semantic compiler planned it; retain the
                     coarse edge as explicit unknown for non-applicable shapes;
                     bump cache/snapshot authority because graph shape changes.
observed / current:  `typed_applicability` (typed_applicability.py:28-42) runs
                     before `slice_bits` (graph_builder.py:127-134). The typed
                     producer materializes every `compile_edge` non-empty
                     DRIVER edge (endpoint_compiler.py:286-306, 438-466).
                     `expand_slice_bit_nodes` still runs and contains:
                       - LHS slice expansion (bit_expansion.py:213-265)
                       - RHS slice expansion (bit_expansion.py:267-281)
                       - unsigned constant expansion (:225-241)
                       - `_add_driver` typed-marker dedupe and conditional
                         same-identity skip (:104-150)
                     `synthesize_missing_bit_bridges` still contains a DRIVER
                     equal-width bridge (:772-806) with `SVQ_BIT_BRIDGE`
                     `one|full` modes (:670-673).
                     `typed_bit_layout.py` is not pipeline-wired but is a
                     parallel producer imported by P212 tests
                     (typed_bit_layout.py:13, 164-174).
                     The typed marker is `p215.3.2f-v2`; the dedupe in
                     `_add_driver` reads both `typed_parent*` and
                     `typed_applicability_*` (bit_expansion.py:115-125).
expected / target:   exactly one synthesized DRIVER bit producer
                     (`typed_applicability`). For every DRIVER edge/branch:
                       - `compile_edge` non-empty -> the final identity set
                         equals the plan; typed children carry a marker; an
                         explicit RTL select edge may already be the carrier
                         and is legitimate (no unmarked duplicate);
                       - `compile_edge` is `[]` or `None` -> no synthesized
                         DRIVER bit edge; the coarse DRIVER edge (or an
                         explicit RTL select carrier) remains and query/claim
                         reports explicit unknown for the bit.
                     CONNECTION bit bridges and structural BIT_SELECT nodes
                     are unchanged. No retained producer uses a node-id/width/
                     name guess; no environment switch selects a DRIVER
                     producer.
acceptance fixture:  F-G-APPLICABLE-SLICE / F-G-APPLICABLE-WHOLE /
                     F-G-APPLICABLE-LITERAL / F-G-APPLICABLE-REPEAT /
                     F-G-CLASS4-ALWAYS / F-G-CLASS4-COND / F-G-CENSUS /
                     F-G-ZERO-UNMARKED / F-G-NONAPP-MULTIDIM /
                     F-G-NONAPP-ELEMENT / F-G-NONAPP-DYNAMIC /
                     F-G-NONAPP-CONCAT / F-G-NONAPP-CAST /
                     F-G-NONAPP-UNARY / F-G-NONAPP-PARAMREP /
                     F-G-NONAPP-UNKNOWN-WIDTH / F-G-NONAPP-MISSING-DRIVER /
                     F-G-NONAPP-TASKFORMAL / F-G-CONNECTION /
                     F-G-BRIDGE-FULL / F-G-STAGE / F-G-IDEMPOTENT /
                     F-G-SNAPSHOT / F-G-QUERY-DELTA / N-G1..N-G8.
baseline gate:       P215.3.2f closure gate — 337 required tests + static
                     no-pytest gate; fingerprint `02d725af5728`; versions
                     `5.21 / 78 / 1.0`; typed authority `p215.3.2f-v2`
                     (P215_3_2F_CUTOVER_DELETION.md:776-800). Full canonical
                     deferred to P215.6.
variant matrix:      §6.
consumer inventory:  §3.1-§3.6.
shared mechanism:    one producer: `typed_applicability` over
                     `endpoint_compiler.compile_edge`; one refusal source:
                     `_compile_edge` (whole-multidim, element-only
                     literal/repeat, unsupported/missing endpoints); one
                     provenance marker family; one cache/snapshot authority.
                     No second class predicate, no per-callsite skip.
version/snapshot:    CACHE 5.22 / GRAPH 79 mandatory under deletion;
                     SNAPSHOT_VERSION 1.0 + exact authority `p215.3.2g-v1`;
                     pre-g marker -> explicit legacy (bit claims unknown) or
                     loader refusal; P215.5 owns v2 (§7).
closure dependency:  P215.4 depends on 3.2g. 3.2g does NOT unblock a claim
                     that every DRIVER edge is typed: task-formal,
                     no-resolved-driver and other non-applicable shapes remain
                     explicit unknown and are owned by P215.4/P215.5 (§10).
design review:       independent read-only design review; P0/P1 closure
                     required before implementation (§11).
```

---

## 2. Semantic Rule Card

### 2.0 Edge taxonomy (P1-1)

The single-producer proof must not treat every unmarked DRIVER edge as a
legacy defect. Ordinary RTL bit-select assignments create unmarked DRIVER
edges in the **extractor**, before any expansion stage:

```text
explicit RTL bit DRIVER edge
  Both endpoints are extractor-created select nodes from the RTL itself
  (e.g. `assign y[3] = a[3]` -> top.a[3] -> top.y[3]; `assign y[2:0] =
  a[2:0]` -> the 3-bit slice-node edge top.a[2:0] -> top.y[2:0] plus its
  marked per-bit children). They exist without `apply_typed_applicability`,
  may have `compile_edge` non-empty, and legitimately add 0 typed edges.
  Detection: both `src`/`dst` nodes are width-1 (or a pre-existing explicit
  range node) with `parent`/`parent_bit_start` from the RTL select, not a
  bracket-in-id string test. They are neither legacy nor defects.

synthesized DRIVER bit edge
  A bit edge created by an expansion/bridge producer over one (coarse)
  parent DRIVER edge whose two bit endpoints did not both pre-exist as RTL
  select nodes: `apply_typed_applicability`/`apply_endpoint_edge`,
  `expand_slice_bit_nodes`, `synthesize_missing_bit_bridges` DRIVER branch,
  or the dead `typed_bit_layout` producer. Only this class is subject to the
  single-producer census.

carrier edge
  The pre-existing extractor edge for the same parent assignment may be the
  carrier of an applicable bit identity (`_same_parent_assignment` /
  `_record_existing_typed` skip). Z1 therefore compares the final-graph
  identity set for the parent with the plan, not the number of edges the
  typed stage "added".
```

### 2.1 State axes and decision table

```text
State axes
  edge kind            = DRIVER | CONNECTION
  edge origin          = explicit RTL select (extractor, unmarked, legitimate) |
                         synthesized typed (marked) |
                         synthesized legacy (unmarked, must be zero) |
                         coarse parent edge
  compiler result      = non-empty plan | explicit `[]` refusal |
                         `None` no-plan | not bound (no endpoints)
  legacy path          = LHS slice | RHS slice | bus DRIVER bridge |
                         none
  source shape         = whole signal | bit/range select | literal |
                         replication | concat segment | concat/expression |
                         cast/unary | dynamic | unsupported/missing driver |
                         task-formal
  destination shape    = whole | explicit range/bit | element-only |
                         whole multidim packed | unpacked array element |
                         dynamic | unknown width
  condition            = unconditional | conditional branch
  ownership state      = class 1 | class 2 | class 3 | class 4 applicable |
                         non-applicable (explicit unknown) | not yet owned
  graph fact           = explicit RTL bit edge (unmarked, legitimate) |
                         synthesized typed bit edge (marked) |
                         synthesized legacy bit edge (unmarked, forbidden) |
                         coarse edge only | CONNECTION bit edge |
                         structural BIT_SELECT
  snapshot state       = fresh g authority | pre-g authority/absent |
                         unknown/future
```

```text
Decision table (after P215.3.2g)
| # | edge state | compiler result | typed producer | legacy producer | graph/query consequence |
|---|---|---|---|---|---|
| 1 | DRIVER, class 1-4 applicable (whole/slice/bit/literal/repeat/port/always/conditional/ascending) | non-empty | materialize exactly the plan, marked | **deleted** | one producer; query unchanged for these rows |
| 2 | DRIVER, whole multidim packed | `[]` (endpoint_compiler.py:289-292) | none | **deleted** | coarse edge only; explicit unknown; no fabricated flat bit |
| 3 | DRIVER, element-only literal/repeat destination | `[]` (endpoint_compiler.py:293-298) | none | **deleted** | coarse edge only; explicit unknown |
| 4 | DRIVER, dynamic source/destination (COARSE) | `None` (endpoint_binder.py:64-77) | none | **deleted** | coarse edge only; explicit unknown |
| 5 | DRIVER, concat/arithmetic expression (non-direct) | `None` (precision COARSE) | none | **deleted** | coarse edge only; explicit unknown |
| 6 | DRIVER, explicit cast / unary `~` slice / parameterized repeat / unknown width/sign / multiple refs with unknown fill | `None` | none | **deleted** | coarse edge only; explicit unknown; no `(1,0)`/name guess |
| 7 | DRIVER, no resolved driver / unsupported marker | `None` | none | **deleted** | coarse edge only; `missing_driver`/unsupported; explicit unknown |
| 8 | DRIVER, task-formal/output not modeled | `None` | none | **deleted** | coarse edge only; residual P215.4; not claimed owned |
| 9 | CONNECTION bus/port/instance bridge | never (compiler is DRIVER-only) | none | n/a | CONNECTION bit bridges remain; never a DRIVER producer |
| 10 | explicit RTL bit/range DRIVER edge (`assign y[3]=a[3]`, `assign y[2:0]=a[2:0]`) | non-empty; typed stage may add 0 because the extractor edge is the carrier | none needed; edge is unmarked and legitimate | n/a (never emitted by the legacy producer) | retained as-is; **not** counted as legacy/defect; its slice-node edge is a coarse carrier |
| 11 | synthesized legacy DRIVER bit edge (L1-L5/S1) | any | none | **deleted** | forbidden after 3.2g; if present, census fails |
| 12 | structural BIT_SELECT / node creation | n/a | none | n/a | BIT_SELECT/node synthesis remains; emits no DRIVER |
| 13 | stale pre-g snapshot | n/a | n/a | n/a | bit claims explicit unknown or loader refusal (§7) |
```

### 2.2 Invariants and negative controls

```text
I1  Single synthesized producer: every synthesized DRIVER bit edge in a fresh
    graph is produced by `apply_typed_applicability` and carries
    `typed_parent` or `typed_applicability_parent`. An unmarked *synthesized*
    DRIVER bit edge is a defect. An unmarked *explicit RTL select* DRIVER
    edge (taxonomy §2.0) is legitimate and is not a defect.
I2  Plan completeness: for every edge with a non-empty `compile_edge` plan,
    the final-graph `(src_bit,dst_bit)` identity set for that parent equals
    the plan's identity set. The carrier may be a pre-existing extractor edge
    (`_same_parent_assignment` / `_record_existing_typed`); the comparison is
    set equality, not "edges added by the typed stage == plan size". A
    legacy-only identity beside a typed edge is a coverage gap, not a licence
    to keep the legacy producer.
I3  Explicit unknown: every non-applicable shape in §2.1 keeps its coarse
    DRIVER edge and has no *synthesized* DRIVER bit edge; no width/name/
    `(1,0)` guess. A pre-existing explicit RTL bit edge for an overlapping
    non-applicable shape is structural, not a synthesized legacy bit.
I4  Edge kind: CONNECTION bit bridges remain `EdgeKind.CONNECTION`; the
    deletion must not turn them into DRIVER edges or remove them.
I5  Structural separation: `create_hierarchical_bit_nodes` may create bit
    nodes and BIT_SELECT edges but never a DRIVER edge.
I6  Idempotence/determinism: a second `apply_typed_applicability` adds zero
    edges; two builds of the same source are identical.
I7  Query safety: applicable bit claims keep their current exact/verified
    result; non-applicable bit claims never become `verified` (explicit
    unknown/coarse); no inflated `driver_count`/`multi_driver`/conflict.
I8  Branch preservation: conditional typed children keep condition and
    condition_chain; deletion must not collapse branches.
I9  Snapshot authority: only `p215.3.2g-v1` is fresh; pre-g snapshots cannot
    present a legacy bit as a typed exact fact.
I10 No hidden switch: `SVQ_BIT_BRIDGE` selects CONNECTION bridge synthesis
    only; it never re-enables a DRIVER producer.
```

```text
N-G1  Keep `_add_driver` and emit a synthesized bit beside a typed edge ->
      FAIL (unmarked duplicate / two producers).
N-G2  Re-add a class/width/name predicate in bit_expansion to decide whether
      legacy may emit -> FAIL (second semantic authority; 3.2f F1/F3).
N-G3  Mark a non-applicable shape's coarse edge as bit-exact verified ->
      FAIL (I3/I7).
N-G4  Accept a `p215.3.2f-v2` or unmarked snapshot as fresh -> FAIL (I9).
N-G5  Refresh a graph baseline without per-field delta enumeration -> FAIL.
N-G6  Delete query fallback/provenance to hide the delta (P215.4 scope) ->
      FAIL.
N-G7  Delete `typed_applicability` too and leave no DRIVER bit producer ->
      FAIL (I1/I2).
N-G8  Keep `typed_bit_layout.layout_resolved_edges` as a test-only parallel
      producer -> FAIL (I1; dead second producer).
N-G9  Treat `assign y[3]=a[3]` or `assign y[2:0]=a[2:0]`'s extractor-created
      unmarked edge as legacy/a defect -> FAIL (taxonomy §2.0).
```

### 2.3 Forbidden patterns

```text
F1  Retain the legacy body "for safety" while claiming one producer.
F2  Replace the legacy producer with a new node-id/width/name heuristic.
F3  Copy the whole-multidim / element-only refusal into bit_expansion.
F4  Gate legacy emission per call site or per class.
F5  Keep `typed_bit_layout.py` / `apply_endpoint_graph` as a competing
    producer after deletion; consolidate or delete explicitly.
F6  Use `(1,0)`/`(0,0)`/name to make a non-applicable edge applicable.
F7  Add an env/config switch that chooses a DRIVER producer.
F8  Claim "all DRIVER edges are typed"; task-formal and no-resolved-driver
    remain explicit residuals.
F9  Refresh goldens or add skip/xfail instead of enumerating the delta.
```

---

## 3. Exhaustive inventory after P215.3.2f

### 3.1 Exact code map

| Path | Location | Role today | 3.2g disposition |
|---|---|---|---|
| typed producer stage | `typed_applicability.py:28-42`; `graph_builder.py:127` | only DRIVER bit producer for compilable edges | **retain; sole authority** |
| typed apply | `endpoint_compiler.py:438-466` | creates marked bit nodes/edges | retain |
| compiler refusals | `endpoint_compiler.py:259-306` | whole-multidim `[]`; element-only literal/repeat `[]`; precision/endpoint `None` | retain; only refusal source |
| `slice_bits` stage | `graph_builder.py:129-134`; token also in `packed_member_layout.requires` at `:217` | runs legacy slice producer | **delete stage and the `:217` requires token** |
| `expand_slice_bit_nodes` | `bit_expansion.py:22-283` | legacy DRIVER bit producer (LHS/RHS slice, unsigned const, fills) | **delete body** |
| `_add_driver` dedupe/skip | `bit_expansion.py:104-150` | suppresses legacy bit when typed marker present; branch identity shortcut | **delete** (no legacy producer left) |
| `_ensure_bit` / `_bus_bit` / `_slice_bit` | `bit_expansion.py:56-102` | node/bit identity helpers used by legacy producer | **delete with body** |
| direct/unary expression gate | `bit_expansion.py:164-180` | string tests deciding legacy eligibility | **delete** (forbidden heuristic) |
| `expand_bus_conn_bit_bridges` | `bit_expansion.py:326-447` | CONNECTION bit bridges | **retain; CONNECTION only** |
| `create_hierarchical_bit_nodes` | `bit_expansion.py:449-647` | structural bit nodes + BIT_SELECT | **retain; no DRIVER** |
| `synthesize_missing_bit_bridges` | `bit_expansion.py:651-815` | CONNECTION and DRIVER equal-width bridges; `SVQ_BIT_BRIDGE` | **delete DRIVER branch (:772-806); retain CONNECTION branch** |
| whole-multidim guards | `bit_expansion.py:307-324` | guard the DRIVER bridge | delete if only used by deleted DRIVER branch; otherwise retain for CONNECTION |
| dead parallel producer | `typed_bit_layout.py:1-6, 13, 164-174` | not pipeline-wired; `expand_slice_and_typed` imports the legacy producer | **delete module or fully consolidate its tests; never leave a second producer** |
| query fallback | `query/endpoint_fallback.py:12, 21-37` | read-only `compile_graph` consumer | out of scope (P215.4); measure delta |
| typed markers | `endpoint_compiler.py:357-389`; `graph/typed_parent.py` | provenance + verification | retain until P215.4/P215.5 |
| typed claim rule | `query/verification.py:159-193, 327-371` | consumes typed markers | retain; extend stale-snapshot rule (§7) |
| cache/version | `cache/ast_cache.py:64`; `cache/build_identity.py:15` | 5.21 / 78 | bump 5.22 / 79 |
| snapshot marker | `graph/models.py:38, 50, 484`; `snapshot_manager.py:31-32, 166, 199` | `p215.3.2f-v2` exact-match | bump to `p215.3.2g-v1` |
| stage baseline | `tools/graph_fingerprint_baseline.json:6-28` | 22 stages incl. `slice_bits` | 21 stages; deliberate update |

### 3.2 What the legacy producer still emits today (branch inventory)

`expand_slice_bit_nodes` only enters a `(src,dst)` group when a node exists
for both ends and at least one DRIVER edge passes `_direct_expr` (empty
expression, or expression equals the source id/short name) or
`_unary_slice_expr` (`~` on a slice). It then emits in these branches:

```text
L1  LHS numeric slice, RHS numeric slice, equal width
    (bit_expansion.py:217-224): emits k bit edges. For a bound direct copy
    this is taken over by the typed plan; the typed marker suppresses it.
    For an unbound/unsupported/missing-driver edge it is legacy-only and is
    a guessed identity from node ids.

L2  LHS numeric slice, RHS unsigned constant
    (bit_expansion.py:225-241): emits constant bits; signed constants are
    explicitly refused (`continue`). The typed literal plan owns signed and
    unsigned literals when endpoints exist; this branch is legacy-only when
    the driver is unbound, the literal form is unsupported by the binder, or
    the destination is contract-refused (whole-multidim/element-only).

L3  LHS numeric slice, RHS ternary/case node
    (bit_expansion.py:242-243): emits nothing.

L4  LHS numeric slice, RHS other (placeholder / unknown width / other node)
    (bit_expansion.py:244-264): placeholder -> nothing; unknown width ->
    `limit = slice width` and `_bus_bit` falls back to `k`, i.e. a
    **fabricated/unknown bit identity** (some deleted values were value-correct;
    see §3.2a — classify as exact→coarse, owner P215.4); unsigned wide
    destination -> `1'b0` fills.
    Typed producer returns `None` when width/sign/endpoints are unknown.
    This is the main non-applicable legacy-only emission.

L5  RHS numeric slice, whole non-bracket destination
    (bit_expansion.py:267-281): emits `min(slice width, known dst width)`
    bits, or the slice width when the destination width is unknown
    (`dst_w is None`). Typed producer returns `None` when the destination
    endpoint/width is missing.

S1  `synthesize_missing_bit_bridges` DRIVER branch
    (bit_expansion.py:772-806): equal-width direct whole-bus copy, adds
    same-index DRIVER bits when one side already has bit nodes (mode `one`)
    or always (mode `full`), after whole-multidim guards. Typed applicable
    copies have already created bit nodes, so the `dst`-has-bits guard usually
    skips them; the branch remains a legacy-only producer for unknown-width
    / missing-endpoint direct copies and for `SVQ_BIT_BRIDGE=full`.
```

Empirical quantification is a **pre-implementation census gate**, not assumed
here. Executed Step-0 census (P215.3.2g): `scope_contract` contributed **0**
legacy bits (88->88 DRIVER; its 2 unmarked per-bit edges are plan-covered
explicit carriers); `scheduler_minimal` contributed the 8
`data_in[k] -> buf_q[0][k]` unpacked-element copies; golden_mini contributed 0
(element-only literal destinations and conditional always edges were already
taken over, P215_3_2F_CUTOVER_DELETION.md:100-106). The earlier
"scope_contract has 8 missing_driver legacy bits" premise (from
P215_3_2_COVERAGE.md:52-65) is **superseded by the executed census**.

### 3.2a Executed Step-0 enumeration of deleted identities (P2-2/P2-3)

Every deleted non-applicable legacy identity, its post-change state, and the
owning residual. None of these were "fabricated guesses" in the sense of a
wrong value; some were value-correct but non-applicable, so the change is an
**exact→coarse/unknown behavior change owned by P215.4**, not a correctness
regression:

```text
shape                         deleted legacy identity        post-g state        owner
scheduler unpacked element    data_in[k] -> buf_q[0][k] (8)  coarse element copy P215.4 (R3)
                             (same-index values were correct)  buf_q[0] edge only
constant ternary arm          *[4] fanin 1'b1 -> 4'd15        coarse literal node P215.4 (R3)
  (`sel ? b : 4'hF`)          (fanin exact literal replaced)
constant ternary pair         qc[4]/cqc[4] 1'b0,1'b1 -> 4'd10,4'd11 coarse literal P215.4
unary ~slice                  a[k] -> y[4+k] (4)              coarse only         P215.4 (R3)
concat per-bit                a[k] -> y[k] / segments         coarse segment      P215.4 (R3)
  (descending packed concat)  (per-bit fanin removed)         carrier only
concat remainder bit fanin    y[1]/y[2] -> empty fanin         empty/coarse        P215.4 (P2-7)
```

The constant-ternary arm is emitted by the *extractor* as a peeled literal edge;
the deleted L2 branch then expanded it per bit (contradicting the old L3
"ternary → emits nothing" note), so this enumeration is the authoritative
record. All these shapes fail safe: no synthesized DRIVER bit remains and no
bit claim becomes `verified`.

### 3.3 Class ownership map

| Class | Definition | Layout owner | Bit producer after 3.2f | 3.2g disposition |
|---|---|---|---|---|
| 1 | continuous direct non-port equal-width BUS/slice | P215.3.2b + 3.3a-d | typed | retain typed; legacy branch reached but deduped -> delete legacy |
| 2 | whole-BUS truncation / zero / signed extension | P215.3.2c | typed | retain typed; delete legacy |
| 3 | continuous non-port literal/replication (non-element destination) | P215.3.2d | typed (`typed_parent` marker) | retain typed; delete legacy slice/constant branches |
| 4a | unconditional always direct copy | P215.3.2e | typed | retain typed; delete legacy |
| 4b | conditional always/if/case branch | P215.3.2e | typed branch-aware | retain; delete legacy |
| 4c | function return / call-assignment destination with semantic endpoints | P215.3.2e + 3.3c | typed | retain; delete legacy |
| 4d | struct member copy | P215.3.2e + struct pass | struct member edges are coarse; typed where bound | retain struct layout; delete legacy bit producer |
| 4e | task formal/output not modeled | **not modeled** | none | explicit residual; never claimed owned |
| non-applicable | whole multidim, element-only, dynamic/COARSE, concat/arithmetic, cast/unary, parameterized repeat, unknown width/sign, no resolved driver, unsupported | various | legacy for some | **delete producer; coarse explicit unknown** |

### 3.4 Non-applicable shape inventory and required graph state

```text
NA1  whole multidimensional packed (`assign p=a`, `p[1:0][7:0]`)
     => typed `[]` (endpoint_compiler.py:289-292); after 3.2g: coarse DRIVER
        edge only, no **synthesized** bit edge; no flat identity. If the RTL
        itself has an explicit bit select, that extractor edge is structural
        (§2.0) and is not a legacy emission.
NA2  element-only literal/repeat destination (`assign p[0]=8'h5A`,
     `{2{arr[0]}}`, element+range destination refused by packed_dims)
     => typed `[]` (endpoint_compiler.py:293-298); after 3.2g: coarse only.
NA3  dynamic source/destination (`assign q[idx]=a`, `assign y=a[idx]`)
     => binder skips (endpoint_binder.py:64-77); precision COARSE; after
        3.2g: coarse only.
NA4  concat/arithmetic expression (`assign y[7:4]={a,b}`, `s=a+b`)
     => no non-empty pair plan; after 3.2g: coarse only (concat segment
        edges produced by assign_extractor remain their own coarse edges).
NA5  explicit cast / unary `~` slice / parameterized repeat
     => no plan; after 3.2g: coarse only; no string-based `~` bit copy.
NA6  unknown width/signed source or destination
     => no plan; after 3.2g: coarse only; no `_bus_bit` index fallback.
NA7  no resolved driver / unsupported function summary
     => binder `missing_driver`/unsupported; after 3.2g: coarse only.
NA8  task-formal/output not modeled
     => no endpoint/plan; after 3.2g: coarse only; residual P215.4.
NA9  unpacked array element / array-count bridge shape
     => typed not applicable except element-aware cases owned by 3.2e;
        after 3.2g the DRIVER bridge is deleted; CONNECTION bridges remain.
NA10 CONNECTION bridge (bus/port/instance)
     => never a DRIVER producer; CONNECTION bit bridges remain.
```

### 3.5 Other still-live bypass / skip / legacy paths that must be checked

```text
B1  `typed_bit_layout.layout_resolved_edges` + `expand_slice_and_typed`
    (typed_bit_layout.py:13, 164-174): dead in production but used by
    test_p212_3/test_p212_4 as a parallel producer. It imports the deleted
    function. 3.2g must delete it or rewrite the tests onto
    binder+`apply_typed_applicability`; leaving it is a second producer.
B2  `endpoint_compiler.apply_endpoint_graph` (:469-478): no production
    caller. Delete or register as test-only; do not let it become an
    alternate pipeline.
B3  `SVQ_TYPED_DRIVER`: no `src/` reader (verified). It is set in four test
    files: `sim/tests/unit/test_p212_2_driver_contract.py:57`,
    `test_p212_4_bit_parity.py:10`,
    `test_p213_2_assign_endpoints.py:56,229`,
    `test_p213_3_endpoint_compiler.py:32`; the companion dead-producer test
    `test_p212_3_bit_layout.py` imports `layout_resolved_edges` without the
    env. Remove all stale scaffolding with the dead producer (P2-3).
B4  `SVQ_BIT_BRIDGE=full`: after deleting the DRIVER branch, this switch
    affects CONNECTION synthesis only. Document the narrowed meaning; keep
    it in `BuildIdentity` because CONNECTION bridge shape still depends on it.
B5  `bit_expansion._whole_multidim_packed_driver/endpoint` (:307-324): used
    only by the deleted DRIVER bridge; delete if no CONNECTION consumer
    remains, otherwise retain with an explicit CONNECTION-only comment.
B6  struct/always/function/assign extractors create coarse DRIVER edges and
    manual `ResolvedDriver`s; they are not bit producers. No deletion here,
    but the census must include their task-formal/unknown shapes.
B7  query fallback (`endpoint_fallback.py:12,21-37`) and typed_parent
    consumers (`query/bit_drivers.py`, `signal_traversal.py`,
    `verification.py`, `expr_bit_mapping.py`, `trace_common.py`, `trace.py`)
    read the graph; 3.2g measures the delta and leaves redesign to P215.4.
B8  3.2f R6 leftovers (`extract_port_width`, module-definition shadow-node
    cleanup, `_instance_port_metadata` census, `(1,0)` provenance cleanup,
    trailing-parser scanner visibility, `_iter_children` silent shrink,
    C-133 instance-array/generate namespace) are not part of the producer
    deletion unless the census shows they create a DRIVER bit edge. Register
    them to P215.4/P215.6 or a cleanup item; do not grow 3.2g.
```

### 3.6 Delete vs preserve (explicit)

```text
DELETE
  expand_slice_bit_nodes (all DRIVER expansion branches L1-L5)
  _add_driver / _ensure_bit / _bus_bit / _slice_bit helpers used only by it
  the `slice_bits` stage, its `requires={"bit_nodes","typed_applicability"}`
  declaration, and **its token in `packed_member_layout.requires`
  (`graph_builder.py:217`)**; otherwise `GraphPipeline._resolve_order`
  raises `依赖未声明产出的 token: ['slice_bits']`
  DRIVER branch of synthesize_missing_bit_bridges + its multidim helpers if
    unused by CONNECTION
  dead `typed_bit_layout` parallel producer and `expand_slice_and_typed`
  now-unused imports in `bit_expansion.py`: `re`, `is_conditional_branch`,
  `get_resolved_driver`, `signal_packed_dims`, `has_typed_parent_marker`
  (keep only what the CONNECTION bridge / structural pass still uses)
  tests that assert the deleted legacy body (adapt to typed/coarse rows)

PRESERVE
  typed_applicability + endpoint_compiler (sole producer/refusal)
  endpoint_binder (sole endpoint writer)
  create_hierarchical_bit_nodes (structural)
  expand_bus_conn_bit_bridges (CONNECTION)
  struct_layout / always / function coarse producers
  typed_parent / typed_applicability provenance
  query fallback and consumers (read-only; P215.4 decides)
  snapshot 1.0 payload family (authority string changes; version does not)
```

---

## 4. G1/G2 closure resolution and proof obligations

```text
Decision: G1-DELETE + G2-ZERO.

G1 (delete the legacy path for taken-over classes) is implemented as deleting
the whole legacy DRIVER producer, not by adding a per-class gate. Reason:
the remaining legacy body is one code path shared by applicable and
non-applicable shapes; deleting it only for applicable edges would require a
second applicability predicate inside bit_expansion, which violates the
one-authority rule and 3.2f F1/F3. Deleting the body removes the duplication
at its root.

G2 (zero-emission for retained non-applicable shapes) is interpreted as:
  "retain the shape, not a producer." The coarse DRIVER edge is retained and
  carries the explicit unknown. The executable census must prove:
    Z1  for every applicable edge/branch: the **final-graph identity set**
        for that parent (all carriers: pre-existing extractor edges plus
        typed children) == the `compile_edge` plan identity set. Do not
        compare "edges added by apply_typed_applicability" to plan size: an
        explicit RTL select (`assign y[3]=a[3]`) or a carrier edge can make
        the typed stage add 0 while the identity is present. Separately, the
        pre-change legacy producer must add no identity outside that set
        (run it read-only on a frozen copy for comparison);
    Z2  for every non-applicable shape in §3.4: no **synthesized** unmarked
        DRIVER bit edge exists and no typed bit exists; only the coarse edge
        remains (a pre-existing explicit RTL select edge is allowed);
    Z3  final graph: every **synthesized** DRIVER bit edge carries a typed
        marker; explicit RTL select edges are classified separately by
        §2.0 and are not defects;
    Z4  no other pass (struct/always/function/interface/concat) emits a
        synthesized unmarked DRIVER bit edge for these shapes.

If Z1 fails for any edge, deletion is premature: the typed plan is incomplete
for an applicable shape. Fix the compiler/plan (or reclassify the shape as
non-applicable) and re-run the census; do not keep the legacy producer as a
silent gap filler.

Ownership after deletion:
  applicable class 1-4 graph:   3.2g (retained typed producer)
  non-applicable graph shape:   3.2g (coarse edge, no producer)
  non-applicable query meaning: P215.4 (explicit unknown/provenance/stats)
  snapshot v2 / re-save:        P215.5
  full canonical:               P215.6
  task-formal / no-resolved:    P215.4 (registered residual, not owned here)
```

---

## 5. Deletion strategy and sequencing

```text
Step 0  MUST run BEFORE any deletion. Freeze `e06cc9d6`; in a pyslang
        environment (`pyslang 11.0.0`, the implementation/review env) run the
        read-only census on golden_mini, scheduler_minimal, scope_contract,
        generate_forms and every §6 synthetic shape. Record per edge:
        origin/class (§2.0), compiler result, final-graph identity set,
        plan identity set, legacy emission set, non-applicable reason, and
        for each deleted non-applicable legacy identity its classification
        "fabricated/unknown" (declaration-width or Verilator cross-check where
        cheap). No code change in this step. Gate: every DRIVER edge has
        exactly one classification; Z1 (applicable plan completeness) green on
        the frozen tree; every non-applicable legacy emission is recorded as
        the deletion target (fabricated/unknown), not a retained fact. Z2/Z3/Z4
        are proven green by the post-deletion census. If Z1 is red, stop and
        fix/re-scope; deletion is not attempted.

Step 1  Remove the `slice_bits` stage and `expand_slice_bit_nodes` body.
        Keep `create_hierarchical_bit_nodes` and CONNECTION bridges.
        Remove `_add_driver`/`_ensure_bit`/`_bus_bit`/`_slice_bit`, and also
        remove the `slice_bits` token from `packed_member_layout.requires`
        (`graph_builder.py:217`) or pipeline construction raises
        `依赖未声明产出的 token: ['slice_bits']`.
        Remove now-unused imports (`re`, `is_conditional_branch`,
        `has_typed_parent_marker`, and `get_resolved_driver`/
        `signal_packed_dims` if the multidim helpers go).

Step 2  Remove the DRIVER branch of `synthesize_missing_bit_bridges`
        (`bit_expansion.py:772-806`) and its now-unused multidim helpers.
        Keep `mode one|full` for CONNECTION only and document the narrowed
        meaning. Do not add a replacement DRIVER bridge.

Step 3  Delete the dead `typed_bit_layout` producer (or rewrite its two test
        files onto `endpoint_binder` + `apply_typed_applicability`).
        Delete `apply_endpoint_graph` if it remains unused.

Step 4  Add the single-producer census regression (§8). It must fail on the
        pre-change tree for at least one non-applicable shape (e.g. the
        unary-slice legacy bits) and pass after deletion.

Step 5  Adapt tests/docs that deliberately asserted the legacy body:
        `sim/tests/unit/test_p204_7_4_bit_expansion.py`,
        `sim/tests/unit/test_p215_3_2e_element_select_layout.py`
        (pass-boundary instrumentation), `test_p212_2/3/4`,
        `sim/tests/regression/test_bit_bridge_f4.py` and
        `test_bit_bridge_cache.py` (DRIVER rows; CONNECTION rows stay), any
        P198/P204/CLI query row whose bit came from legacy for a
        non-applicable shape. Enumerate every changed expected value; no
        blanket golden refresh.

Step 6  Re-capture graph baselines with per-field delta; remove `slice_bits`
        from stage order (22 -> 21); bump CACHE 5.22 / GRAPH 79; bump
        snapshot authority to `p215.3.2g-v1` with the stale rule (§7).

Step 7  Run required targeted tests + static gates (full canonical deferred).
```

```text
Rollback / controls
  R1  The deletion is one commit-sized semantic change after the Step-0
      census; a bisect returns to the last tree where the legacy producer
      still exists. No runtime switch is introduced.
  R2  Keep the pre-change graph as the frozen comparison baseline; every
      delta must be enumerated (edge class, count, shape) before update.
  R3  Do not delete the legacy producer until Z1/Z2 pass; if the census is
      red, stop at Step 0 and fix the typed plan or re-scope.
  R4  No golden/baseline refresh, skip, or xfail may hide a delta.
  R5  If a query consumer depends on a legacy bit for a semantic (not just
      test) contract, stop and narrow the deletion to that shape; do not
      patch the consumer locally.
```

---

## 6. Variant matrix (executable fixture ideas)

| ID | RTL / setup | Before 3.2g | Expected after 3.2g | Control |
|---|---|---|---|---|
| F-G-APPLICABLE-SLICE | `assign y[7:4]=a[3:0];` | typed 4 bits; legacy deduped to 0 | same 4 typed bits; one marker each; final identity set == plan | legacy read-only build still emits 4; typed carrier may be extractor edge |
| F-G-APPLICABLE-WHOLE | `assign b=a;` | typed 8; legacy 0 | same | synthesized unmarked count 0 |
| F-G-APPLICABLE-LITERAL | `assign d=8'hAB;` | typed 8; legacy 0 | same; `typed_kind=literal` | no slice/constant legacy duplicate |
| F-G-APPLICABLE-REPEAT | `assign r={2{a}};` | typed 8; legacy 0 | same; `typed_kind=replication` | no `_const_bit` duplicate |
| F-G-EXPLICIT-BIT | `assign y[3]=a[3];` | 1 unmarked width-1 extractor edge; plan=1; typed adds 0 | edge retained unmarked; final identity set `{(a[3],y[3])}` == plan; not legacy/defect | census must not count it as legacy |
| F-G-EXPLICIT-SLICE | `assign y[2:0]=a[2:0];` | 3 marked per-bit + 1 unmarked 3-bit slice-node carrier | carrier + 3 marked bits retained; identity set == plan; carrier not a defect | no bracket-in-id heuristic |
| F-G-CLASS4-ALWAYS | `always_comb b=a;` | typed 8 | same | stage order: typed before array/struct |
| F-G-CLASS4-COND | `always_comb if(c) q=a; else q=b;` | 2×8 typed, conditions kept | same; `driver_count=2` | branch collapse fails |
| F-G-CENSUS | corpora + all shapes | no single classification | every DRIVER edge classified by origin; zero unclassified; zero plan/refusal contradiction | reviewer probe; print table |
| F-G-ZERO-UNMARKED | canonical/scope/generate | synthesized legacy bits exist for `missing_driver` | **synthesized** unmarked DRIVER bit edges == 0; explicit RTL select edges allowed | the census must fail pre-change |
| F-G-NONAPP-MULTIDIM | `logic [15:0] a; logic [1:0][7:0] p; assign p=a;` | coarse; no flat bits | coarse only; no synthesized bit DRIVER (explicit carrier allowed) | no `p[0]`/`p[1]` fabricated |
| F-G-NONAPP-ELEMENT | `assign p[0]=8'h5A;` / `assign p[0][7:4]=a;` | typed `[]`; legacy slice may emit for element+range | coarse only; zero **synthesized** DRIVER bit (an explicit RTL carrier is allowed) | direct `compile_edge == []` assertion |
| F-G-NONAPP-DYNAMIC | `q[idx]=a;` / `y=a[idx];` | COARSE; no plan | coarse only | no `[?]`/`_bus_bit` guess |
| F-G-NONAPP-CONCAT | `assign y[7:4]={a,b};` | no pair plan; legacy string gate may refuse | coarse only | no leaf zip / no fabricated bits |
| F-G-NONAPP-CAST | `assign y[7:4]=$signed(a[3:0]);` | no plan | coarse only | no cast-stripping guess |
| F-G-NONAPP-UNARY | `assign y[7:4]=~a[3:0];` | legacy `_unary_slice_expr` emits 4 bits | coarse only; zero **synthesized** DRIVER bit (explicit carrier allowed) | pre-change build must show 4 legacy bits |
| F-G-NONAPP-PARAMREP | `{N{a[1]}}` / parameterized repeat count | no plan or legacy guess | coarse only | no name/count guess |
| F-G-NONAPP-UNKNOWN-WIDTH | slice destination with unresolved source width | legacy `_bus_bit` index fallback | coarse only | no `(1,0)`/index fallback |
| F-G-NONAPP-MISSING-DRIVER | scope_contract `missing_driver` shapes | 0 legacy bit edges (88->88 DRIVER) | coarse only; no bit DRIVER | `missing_driver` stays explicit |
| F-G-NONAPP-TASKFORMAL | task formal/output destination | not modeled; legacy may emit via slice | coarse only; residual P215.4 | never claimed owned |
| F-G-CONNECTION | `sub u(.a(a),.y(y));` bus bridge | CONNECTION bits | unchanged, kind CONNECTION | not counted as DRIVER |
| F-G-BRIDGE-FULL | `SVQ_BIT_BRIDGE=full` | DRIVER + CONNECTION synth | CONNECTION only; DRIVER branch gone | mode key still changes CONNECTION shape |
| F-G-STAGE | pipeline order | 22 stages incl. `slice_bits` | 21 stages; no `slice_bits` | fingerprint stage list |
| F-G-IDEMPOTENT | apply twice | 0 new second time | 0 new; markers stable | serialized round-trip |
| F-G-SNAPSHOT | save with g authority; load f-v2 snapshot containing an **unmarked legacy bit** | f authority fresh; legacy bit can claim | g fresh; f `legacy_typed_applicability=True`; **any bit-level DRIVER claim on f is explicit unknown, including the unmarked legacy bit** | no false verified |
| F-G-QUERY-DELTA | applicable + non-applicable fixtures | exact for typed; legacy bits for some | typed unchanged; non-applicable explicit unknown/coarse | no inflated stats |
| N-G1 | keep `_add_driver` beside typed | — | fails synthesized-unmarked-duplicate check | code/graph audit |
| N-G9 | count `assign y[3]=a[3]` unmarked edge as legacy | — | fails origin classification | §2.0 taxonomy test |
| N-G2 | per-class gate in bit_expansion | — | fails single-authority grep | code inventory |
| N-G3 | non-applicable bit marked verified | — | fails claim row | claim test |
| N-G4 | f-v2 snapshot accepted fresh | — | fails snapshot test | marker equality |
| N-G5 | baseline refresh without delta | — | fails review/gate | delta table |
| N-G6 | query fallback removed in 3.2g | — | out of scope; fails scope check | PLAN/non-goal |
| N-G7 | typed stage deleted too | — | fails "one producer" | graph has 0 typed bits |
| N-G8 | dead `typed_bit_layout` retained | — | fails dead-producer grep | import/grep |

All new tests that claim a changed row must fail on the pre-change tree. Do
not skip/xfail. Adapt existing rows only where this card explicitly supersedes
the legacy producer and list each adaptation in the implementation record.

---

## 7. Cache, snapshot, build identity

```text
Graph delta
  The legacy producer is still the only producer for some non-applicable
  shapes (executed census: scheduler_minimal's 8 unpacked-element copies;
  the L4/L5/S1 branches; scope_contract contributed 0, 88->88 DRIVER).
  Deleting it removes those bit nodes/edges. Therefore the graph shape
  changes by construction on at least one canonical corpus; a cache bump is
  mandatory, not a judgement.

Cache
  CACHE_VERSION 5.21 -> 5.22 and GRAPH_SEMANTICS_VERSION 78 -> 79.
  The build identity already includes `bit_bridge` mode, cache schema and
  graph semantics; no new key field is added. Old 5.21/78 caches must not
  hydrate the post-deletion graph.

Fingerprint / stage order
  `tools/graph_fingerprint_baseline.json:6-28` and the stage-order test
  currently carry 22 stages including `slice_bits`; remove it (21) and
  recapture `graph_sha`/`query_sha` with a per-field delta. The stage list is
  the durable proof that no legacy stage survives.

Snapshot (decision, not assumption)
  SNAPSHOT_VERSION stays "1.0" (`snapshot_manager.py:31-32`). Change the
  exact authority id to `p215.3.2g-v1` (graph/models.py:38). The fresh
  producer already stamps the constant (`unified_tracer.py:596,606`) and the
  snapshot CLI reads `graph.typed_applicability_authority`
  (`cli/core/state/snapshot.py:154-161`), so no separate call-site list is
  required. Because `_apply_provenance_family` compares exact equality
  (graph/models.py:50-51, 60-67), **every** existing `p215.3.2f-v2` snapshot
  flips to `legacy_typed_applicability=True`; state/assert this explicitly,
  and update any test that currently expects f-v2 to be fresh.

  Exact stale predicate (P2-2): when `graph.legacy_typed_applicability` is
  True, a bit-level DRIVER claim is explicit unknown **regardless of whether
  the bit carries `typed_parent`/`typed_applicability_parent`**. The current
  `_legacy_typed_applicability_claim_unknown` (query/verification.py:175-193)
  only flags `_is_typed_applicability_bit` and therefore misses an unmarked
  legacy-produced bit; extend it (or reject pre-g snapshots in the loader
  with an explicit error). Do not choose "leave as-is". Regression:
  construct/load a `p215.3.2f-v2` payload containing an unmarked legacy bit
  edge; assert `legacy_typed_applicability is True` and a claim on that bit
  returns unknown, never verified. No inert marker, no silent acceptance.
  P215.5 owns snapshot v2 payload/re-save and one-time golden refresh.

Query
  `endpoint_fallback.compile_graph` remains read-only. After deletion it
  returns no plan for non-applicable shapes, so `typed_bit_drivers/loads`
  return None and `ambiguous_bit` is the explicit unknown result. Measure
  `driver_count`, `multi_driver`, `driver_conflict`, resolution and claim
  status on the §6 fixtures; P215.4 owns redesign, 3.2g must not introduce a
  false verified or inflated count.
```

---

## 8. Test plan (required stage gate)

```text
New: sim/tests/unit/test_p215_3_2g_legacy_deletion.py
  F-G-APPLICABLE-SLICE / -WHOLE / -LITERAL / -REPEAT / -EXPLICIT-BIT /
  -EXPLICIT-SLICE / -CLASS4-ALWAYS / -CLASS4-COND / F-G-CENSUS /
  F-G-ZERO-UNMARKED / F-G-NONAPP-* / F-G-CONNECTION / F-G-BRIDGE-FULL /
  F-G-STAGE / F-G-IDEMPOTENT / F-G-SNAPSHOT / F-G-QUERY-DELTA /
  N-G1..N-G9.

Census implementation (read-only, executable, in a pyslang env; MUST run
before deletion):
  P2-A scope: plan/identity/`[]`/`None` checks are evaluated only on
  **parent/coarse** DRIVER edges (edges not produced by expansion).  Marked
  per-bit children are the materialization; they may have `compile_edge ==
  false` and must not be treated as refusals themselves.
  Classify every DRIVER edge by origin (§2.0). For each corpus/fixture:
    - explicit RTL select edges (both endpoints extractor-created width-1/
      range nodes) are allowed unmarked; assert they are retained;
    - every synthesized DRIVER bit edge has `typed_parent` or
      `typed_applicability_parent`;
    - for every parent DRIVER edge with non-empty `compile_edge`, the
      final-graph identity set for that parent == the plan identity set (set
      equality; the extractor carrier may satisfy the identity, so "typed
      added == plan size" is NOT the assertion);
    - every parent DRIVER edge with `[]`/`None` has no synthesized DRIVER bit
      child (coarse/explicit carrier only).
  For the pre-change comparison, invoke the legacy producer on a frozen copy
  (test-only helper) and record its bit set; the test fails on the pre-change
  tree for at least one non-applicable fixture (e.g. `~` slice).

Adapt:
  sim/tests/unit/test_p204_7_4_bit_expansion.py (remove deleted pass)
  sim/tests/unit/test_p215_3_2e_element_select_layout.py
    `_instrument_pass_widths` (drop the `slice_expansion` boundary)
  sim/tests/unit/test_p212_2_driver_contract.py,
  test_p212_3_bit_layout.py, test_p212_4_bit_parity.py (dead parallel
  producer; rewrite onto binder+typed_applicability or delete with module;
  remove stale `SVQ_TYPED_DRIVER` setup)
  sim/tests/unit/test_p213_2_assign_endpoints.py,
  test_p213_3_endpoint_compiler.py (remove stale `SVQ_TYPED_DRIVER` setup)
  sim/tests/regression/test_bit_bridge_f4.py,
  test_bit_bridge_cache.py (DRIVER rows; CONNECTION rows stay)
  test_p215_3_2f stage-order assertion (`typed_applicability` before
    `slice_bits` -> `slice_bits` absent)
  any P198/P204/CLI query row whose bit came from the legacy producer for a
    non-applicable shape; enumerate each changed expectation.
  snapshot tests that expect `p215.3.2f-v2` to be fresh -> g authority;
    add the unmarked-legacy-bit stale regression (§7).

Run:
  new 3.2g tests
  P215.3.2b/c/d/e, P215.3.3a/b/c/d, P215.3.2f, P215.4a/4b, P215.2.6
  P214.0/1/3/4 where they touch the producer
  query/claim fixtures for the §3.5 consumers
  static no-pytest gate, check_docs --strict, svq-plan check,
  svq-ledger check, check_graph_fingerprint --check
Full canonical: deferred to P215.6 per the scheduler instruction.
```

---

## 9. Closure criteria

```text
C1  `expand_slice_bit_nodes`, `_add_driver`/`_ensure_bit`/`_bus_bit`/
    `_slice_bit`, the `slice_bits` stage **and its token in
    `packed_member_layout.requires` (graph_builder.py:217)**, the DRIVER
    bridge branch and the dead `typed_bit_layout` producer are deleted
    (grep proves zero source references); `create_hierarchical_bit_nodes`
    and CONNECTION bridges remain.
C2  `typed_applicability` is the only synthesized DRIVER bit producer;
    every synthesized DRIVER bit edge carries a typed marker; explicit RTL
    select edges are recognized by §2.0 and are not defects; no
    call-site/class/width gate in bit_expansion.
C3  Census Z1/Z2/Z3/Z4 green: every applicable final identity set == plan;
    every non-applicable shape has a coarse/explicit carrier and no
    synthesized DRIVER bit; zero synthesized unmarked DRIVER bit edges.
C4  Class 1-4 applicable rows keep their typed behavior; conditional
    branches/conditions unchanged; task-formal remains an explicit residual.
C5  CONNECTION bit bridges are unchanged and still `EdgeKind.CONNECTION`;
    `SVQ_BIT_BRIDGE` affects CONNECTION only.
C6  Cache 5.22 / graph 79 applied; stage order 21; fingerprints recaptured
    with a per-field delta; snapshot authority `p215.3.2g-v1`; **all
    `p215.3.2f-v2` snapshots flip to legacy and any bit-level claim on them
    is explicit unknown (including unmarked legacy bits)**, or the loader
    refuses pre-g snapshots; no inert marker.
C7  Query delta measured: applicable claims exact/verified unchanged;
    non-applicable claims explicit unknown/coarse; no false verified or
    inflated driver count.
C8  Required targeted tests + static gates pass; full canonical deferred.
C9  Independent design review, WIP review and frozen-tree closure review have
    no open P0/P1.
C10 No PLAN/CURRENT_TODO/CLAIMS/INDEX edit is made by this design card; the
    scheduler performs bookkeeping at closure.
```

---

## 10. Residual ownership

```text
R1  task-formal/output not modeled: P215.4 (query/unknown semantics); 3.2g
    deletes the legacy producer but does not claim the shape owned.
R2  conservative no-resolved-driver policy: P215.4/P215.5; edges stay
    coarse/missing_driver.
R3  non-applicable bit recovery (concat/cast/unary/unknown-width/element/
    multidim): P215.4 decides whether a typed plan is ever added; 3.2g
    provides only the coarse explicit unknown.  Includes the exact→coarse
    behavior changes enumerated in §3.2a (constant-ternary literal arms,
    unpacked-element copies, concat per-bit) and the **concat-remainder
    empty-fanin** query gap: `top.y[1]` may return no fanin even though a
    coarse segment carrier exists; 3.2g guarantees only that the empty result
    cannot verify, P215.4 owns the bit→range lift.
R4  CONNECTION coarse bridge contract: P215.4/P215.5 for query; never a
    DRIVER producer.  `SVQ_BIT_BRIDGE=one|full` is CONNECTION-only after 3.2g.
R5  snapshot v2 payload/normalization/re-save: P215.5.
R6  dead parallel producer cleanup and test migration:
    `typed_bit_layout.py`, `apply_endpoint_graph`, stale `SVQ_TYPED_DRIVER`
    scaffolding — delete in 3.2g if they block the single-producer proof;
    otherwise register as a cleanup residual.
R7  3.2f R6 leftovers (`extract_port_width`, module-definition shadow-node
    cleanup, `_instance_port_metadata` census, `(1,0)` provenance cleanup,
    trailing-parser scanner visibility, `_iter_children` silent shrink,
    C-133 instance-array/generate namespace): P215.4/P215.6 or a separate
    cleanup item; not part of the producer deletion unless the census shows
    a DRIVER bit edge.
R8  full canonical / GPGPU smoke: P215.6.
```

---

## 11. Blockers, open questions, readiness

```text
B1  Census completeness is the hard blocker. If any applicable edge/branch
    has a legacy-only **synthesized** bit identity, the typed plan is
    incomplete and deletion would drop a real bit. Stop, fix the
    compiler/plan or reclassify the shape, then re-run Z1. Explicit RTL
    select edges (unmarked extractor carriers) are classified separately and
    are not failures. Do not keep the legacy producer as a gap filler.
B2  "All classes owned" is still false at the absolute level: task-formal
    (4e) and no-resolved-driver remain explicit residuals. 3.2g closes the
    producer split for the 4-class + compilable-edge boundary only and must
    say so.
B3  Some existing tests assert legacy bits for non-applicable shapes
    (notably `test_p204_7_4_bit_expansion.py`, `test_p212_2/3/4`,
    P198 concat/fanin rows, `test_bit_bridge_f4.py`,
    `test_bit_bridge_cache.py`). `SVQ_TYPED_DRIVER` appears in
    test_p212_2:57, test_p212_4:10, test_p213_2:56/229, test_p213_3:32.
    If a failing row is a semantic contract rather than a test expectation,
    narrow the deletion to the shapes whose typed plan is complete and
    register the rest; do not patch the test or the consumer locally.
B4  Removing the DRIVER branch narrows `SVQ_BIT_BRIDGE=full` to CONNECTION
    only. This is user-visible; confirm it is acceptable and document it in
    the cache/CLI help.
B5  The 3.2f stale-snapshot rule only flags typed-applicability bits
    (query/verification.py:175-193). Exact 3.2g predicate: on
    `legacy_typed_applicability`, **any bit-level DRIVER claim is explicit
    unknown regardless of marker**; an unmarked legacy bit must never verify.
    Implement that extension or refuse pre-g snapshots in the loader; do not
    leave the current predicate. Regression is required (§7/§8).
B6  The design worktree has no `pyslang`, but the review/implementation
    environment has pyslang 11.0.0. The Step-0 census MUST run there before
    deletion and be green on the named corpora + §6 synthetic shapes; this
    card is only the static branch inventory. If the implementation
    environment lacks pyslang, census execution is blocked and deletion must
    not start.
B7  The cache/snapshot bump is MANDATORY (§0/§7), not a judgement call: the
    executed Step-0 census must be used only to *enumerate* the graph delta
    (which shapes lose which non-applicable legacy identities, enumerated in
    §3.2a as exact→coarse behavior changes owned by P215.4), never to decide
    whether to bump. The expected case is non-zero (scheduler_minimal's
    element-only legacy bits; the deleted L4/L5/S1 branches); if a corpus
    showed no delta the version still moves because the producer set and
    stage order changed.
```

**Readiness**: ready for an independent **design re-review**. P1-1 is closed
by the edge taxonomy (§2.0), the corrected I1/I2/Z1/Z3/census wording, and
the two explicit-select fixtures. Implementation remains blocked until the
re-review closes P0/P1 and the Step-0 census (pyslang environment) is green.

---

## 12. Implementation record — `scheduler_minimal` graph baseline recapture

```text
Context: P215.3.2g implementation merged at a4e3f07d (plus docs); worktree
base 123ca670. The required gate
(/tmp/gate_p215_3_2g_required1.log) had exactly one failure:
  sim/tests/regression/test_graph_baseline.py::test_graph_matches_baseline[scheduler_minimal]
All other graph baselines matched; graph fingerprint baseline was already
updated (02d725af5728); the graph snapshot baseline JSON was not recaptured.

File changed:
  sim/tests/golden/graph_baseline/scheduler_minimal.json

Recapture flow (repo tool, no blind bless):
  PYTHONPATH=$PWD/src python3 tools/graph_snapshot.py capture \
      --name scheduler_minimal \
      --filelist sim/tests/fixtures/scheduler_minimal/filelist.f \
      --out sim/tests/golden/graph_baseline/scheduler_minimal.json
  (then `graph_snapshot.py verify` against the same filelist -> exit 0,
   zero node/edge/attribute diff)

Per-field delta (old -> new), complete:
  summary.nodes            326 -> 318  (-8)
  summary.edges            536 -> 528  (-8)
  summary.node_kinds       SIGNAL 258 -> 250  (-8); every other kind unchanged
  summary.edge_kinds       DRIVER 264 -> 256  (-8); every other kind unchanged
  nodes added              0
  nodes removed            8: Scheduler_minimal.Listbuffer_dut.buf_q[0][k]
                              for k = 0..7 (all kind SIGNAL)
  nodes changed            0
  edges added              0
  edges removed            8 DRIVER edges, all:
                              src  Scheduler_minimal.Listbuffer_dut.data_in[k]
                              dst  Scheduler_minimal.Listbuffer_dut.buf_q[0][k]
                              kind DRIVER, assign_type continuous,
                              condition "", expression ""
                              for k = 0..7
  edges changed            0

Legitimacy (matches the design census, not an unexplained delta):
  - §0/§3.2 executed census and §3.2a table row "scheduler unpacked element":
      "data_in[k] -> buf_q[0][k] (8), coarse element copy buf_q[0] edge only".
    Fixture: sim/tests/fixtures/scheduler_minimal/Scheduler_minimal.sv:151-152
      `reg [7:0] buf_q [0:3]; always @(posedge clk) buf_q[0] <= data_in;`
    i.e. the unpacked-array element destination shape NA9 / non-applicable;
    these 8 per-bit DRIVER copies were the last legacy producer-only edges.
  - The coarse DRIVER edge data_in -> buf_q[0] is retained in the recaptured
    baseline (assign_type nonblocking, expression "data_in"), and the
    buf_q / buf_q[0] nodes remain; only the 8 synthesized per-element bit
    copies/nodes are gone. This is the exact->coarse/unknown behavior change
    owned by P215.4 R3, not a correctness regression.
  - No added edges/nodes, no property changes, no structural/CONNECTION/
    BIT_SELECT/CLOCK/RESET/BRANCH deltas.
  - Raw JSON diff is 4 insertions / 252 deletions: the 4 summary counters and
    the 8 removed node blocks + 8 removed edge blocks only; formatter output
    is byte-identical (sort_keys, indent=2), so no formatting churn.

Verification (clean env, PYTHONPATH pinned to this worktree):
  PYTHONPATH=$PWD/src "$HOME/miniconda3/bin/python3" -m pytest \
      sim/tests/regression/test_graph_baseline.py \
      sim/tests/unit/test_p215_3_2g_legacy_deletion.py -q -p no:randomly
  -> 35 passed (10 graph_baseline incl. 6 baselines + 4 self-checks,
                25 P215.3.2g legacy-deletion suite)
```

## 13. P215.3.2g final closure

```text
status:          CLOSED as a PLAN item
target HEAD:     ec8dd4c5
required gate:  /tmp/gate_p215_3_2g_required3.log sha256 a1f27add…
                 439 passed / 6 deselected (4 baseline-identical pre-existing
                 failures + 2 passing params excluded with -k); static gate all pass
                 fingerprint 02d725af5728; cache 5.22/graph 79/snapshot 1.0
                 snapshot authority p215.3.2g-v1; stage 21
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=4 at ec8dd4c5;
                 docs/validation/reviews/2026-12-17_ec8dd4c5_closure.md
                 sha256 8b3c218c…
tree binding:    d298fa65..ec8dd4c5 code/test/tool 4e867719…, full 1b489274…
C-252:           verified
residual:        optional P2-3 direct refusal assertions; comment/spec wording
                 P2-2/P2-4; P215.4 query unknown recovery, P215.5 snapshot v2,
                 P215.6 full canonical + GPGPU pinned smoke
final addendum:  READY WITH CAVEATS P0=0/P1=0/P2=3 (docs wording);
                 docs/validation/reviews/2026-12-17_49e1ba75_final_addendum.md
next:            PLAN current item P215.4c (leaf); P215.4 parent in progress; P215.5/P215.6 follow
```
