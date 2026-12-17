# P215.3.2f — delete `target_cutover` whitelist after all classes owned

> **Status**: design r1, pre-implementation. No source/test/tool/PLAN edit exists
> in this card. Baseline worktree `854644e3` (clean detached); P215.3.2e closed
> at `df0ec7c7`/`e9492ecf`, cache `5.19` / graph semantics `76` / snapshot `1.0`.
> **Profile**: arch_update.
> **Preconditions**: [P215.3.2e](P215_3_2E_CLASS4_LAYOUT.md) (both milestones),
> [P215.3.3a](P215_3_3A_LAYOUT_RESOLVER.md), [P215.3.3b](P215_3_3B_EXPLICIT_UNKNOWN.md),
> [P215.3.3c](P215_3_3C_CALL_ASSIGN_LAYOUT.md), [P215.3.3d](P215_3_3D_PORT_LAYOUT.md)
> — all closed. P215.3.2b/c/d are closed per [P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md).
> **Non-goals**: delete the remaining `bit_expansion` legacy producer body
> (P215.3.2g); remove query fallbacks/provenance redesign (P215.4); snapshot v2
> and stale re-save (P215.5); re-open port layout, call-assign identity, class-3
> destination policy, or the P215.3.2e task-formal interpretation.
> **Design-review requirement**: independent pre-implementation design review
> must close P0/P1 before implementation; WIP review and frozen-tree closure
> review follow the normal [CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md) rules.
> Full canonical remains deferred to the series end / P215.6 per the scheduler
> instruction.

---

## 1. Task card

```text
id / profile:        P215.3.2f / arch_update
input / requirement: after class 1 (direct non-port BUS), class 2 (truncation /
                     fill), class 3 (literal/repeat) and class 4
                     (always/function/struct/class-property layout) are owned,
                     delete the `target_cutover` / `is_target_edge` class-shape
                     whitelist and its dual-producer split so a single semantic
                     applicability decision — not a class whitelist — decides
                     which DRIVER edges the typed producer materializes.
observed / current:  `target_cutover` is a pipeline stage that calls
                     `apply_target_edges` (graph_builder.py:128-129).
                     `is_target_edge` (cutover_contract.py:287-304) re-encodes
                     four class policies on top of `compile_edge`:
                     `_target_candidate` (:135-150), `_plan_is_target` (:85-91),
                     `_zero_extension_parity` (:118-132),
                     `_signed_extension_parity` (:100-115),
                     `_constant_target_candidate` (:258-276),
                     `_literal_plan_parity` / `_repeat_plan_parity`
                     (:178-241), `_destination_layout_ready` (:244-255).
                     `bit_expansion.expand_slice_bit_nodes` skips a whole driver
                     group when every driver is `is_target_edge`
                     (bit_expansion.py:18, :136-145); otherwise it is the legacy
                     bit producer. A blunt all-edge compiler attempt regressed
                     65 tests before the layout authority existed
                     (docs/validation/reviews/2026-12-14_p215_3_1_initial.md).
expected / target:   one semantic applicability authority: a DRIVER edge is
                     typed iff `compile_edge` yields a non-empty plan under the
                     endpoint contract (DRIVER, precise BIT/BUS, whole-multidim
                     explicitly refused, endpoints present). There is no second
                     class-shape predicate and no port/continuous/ascending
                     whitelist in the cutover module. The typed producer
                     materializes every applicable edge exactly once; the
                     legacy producer skips an edge exactly when it is typed
                     (per edge, not per group). Class 1-4 each have an
                     executable ownership regression. Unknown/non-applicable
                     stays explicit unknown/legacy, never a name/width guess.
acceptance fixture:  F-CENSUS / F-CLASS1 / F-CLASS2 / F-CLASS3 / F-CLASS4A-F /
                     F-PORT-DRV / F-ALWAYS-DRV / F-ASC-DRV / F-CONN-COARSE /
                     F-NONAPP-MULTIDIM / F-NONAPP-DYNAMIC / F-NONAPP-UNSUPPORTED /
                     F-NONAPP-CONCAT / F-NONAPP-NEG / F-NONAPP-CAST /
                     F-NONAPP-PARAMREP / F-NONAPP-ELEMENT / F-NONAPP-TASKFORMAL /
                     F-MIXED-GROUP / F-IDEMPOTENT / F-STAGE-ORDER /
                     F-LEGACY-ZERO / N-* negative controls (section 5).
baseline gate:       P215.3.2e closure gate — 290 required tests + static
                     no-pytest gate, fingerprint `3210c995c545`, versions
                     `5.19 / 76 / 1.0` (log `/tmp/gate_p215_3_2e_2_required2.log`
                     sha256 `20edcb1f…`). Full canonical deferred to P215.6.
variant matrix:      section 5.
consumer inventory:  section 3.1-3.4.
shared mechanism:    one applicability predicate over `compile_edge` + endpoint
                     completeness `(typed_bit_layout / cutover_contract
                     replacement)`; one per-edge "typed consumed" record used
                     by the legacy skip; one stage. No second whitelist, no
                     per-caller port/always special case, no copy of the
                     whole-multidim guard.
version/snapshot:    measure, do not assume. If the deliberate takeover of
                     port/always/ascending compilable copies lands, graph shape
                     changes and cache 5.20 / graph 77 is required; snapshot
                     stays 1.0 (P215.5 owns v2). If the design chooses the
                     behaviour-preserving variant, no bump is needed and that
                     must be proved by an unchanged graph fingerprint.
closure dependency:  P215.3.2g (delete the now-dead legacy producer body and
                     bump snapshot/cache) depends on 3.2f; P215.4 depends on
                     3.2e + 3.2f + 3.2g. 3.2f does not unblock P215.4 by itself.
```

---

## 2. Semantic Rule Card

### 2.1 State axes and decision table

```text
State axes
  edge kind        = DRIVER | CONNECTION
  assign type      = continuous | blocking | nonblocking | other
  endpoint precision = BIT | BUS | COARSE | None
  endpoint shape   = SignalRef | BitRef | RangeRef | LiteralRef | RepeatRef | None
  source shape     = direct whole/select copy | literal/repeat | concat/expression |
                     dynamic | unsupported/no resolved driver
  layout state     = known | explicit unknown (None) | semantic scalar (0,0) |
                     whole multidim packed (no flat identity) | task-formal missing
  ownership state  = typed-applicable | non-applicable (explicit reason) |
                     dead/legacy-only | not-yet-owned
```

```text
Decision table (the only applicability decision)
| # | edge state | typed producer | legacy producer | graph consequence |
|---|---|---|---|---|
| 1 | DRIVER, compile_edge returns non-empty plan | materialize plan | must skip this edge | one producer |
| 2 | DRIVER, precision COARSE (concat/arithmetic/dynamic/unpacked) | no plan | legacy may expand | explicit unknown/coarse |
| 3 | DRIVER, whole multidim packed (`packed_dims > 1`, `select is None`) | explicit refusal `[]` | legacy guard refuses | no fabricated flat bits |
| 4 | DRIVER, no resolved driver / unsupported marker | no endpoints | legacy (missing_driver) | unknown until P215.4/P215.5 |
| 5 | DRIVER, literal/repeat with complete typed plan | materialize | skip | one producer |
| 6 | DRIVER, literal/repeat with element-only destination, negative/unary, explicit cast, parameterized repeat | no plan / explicit refusal | legacy | class-3 boundary preserved |
| 7 | DRIVER, port endpoint, precise plan | materialize (P215.1 §4/§5: no port DRIVER whitelist) | skip | port DRIVER gains bits; CONNECTION stays coarse |
| 8 | DRIVER, ascending range, precise plan | materialize LSB-first | skip | orientation must match legacy/Verilator |
| 9 | CONNECTION bus/port/instance bridge | never (compiler is DRIVER-only, endpoint_compiler.py:267-268) | bit bridges remain | P215.1 §5 coarse bridge contract |
| 10 | task-formal / task-output destination not modeled | no semantic destination | legacy/unknown | explicit residual, not a class |
```

### 2.2 Unique fact sources

```text
Applicability (single source)
  endpoint_compiler.compile_edge / _compile_edge (endpoint_compiler.py:267-285)
  + endpoint completeness already owned by EndpointBinder
    (semantic/endpoint_binder.py:31-56; endpoint_binding.py:38-90)
  + the one whole-multidim refusal (endpoint_compiler.py:258-264).
  A plan is non-empty iff the edge is typed-applicable. No class predicate may
  re-test width/fill/literal/extension/port/assign-type outside this source.

Typed materialization
  endpoint_compiler.apply_endpoint_edge (:384-413); `typed_parent` marker
  (graph/typed_parent.py:15-37) is the durable provenance record on the
  synthesized child edges.

Legacy skip
  must be per driver edge and must consume the same applicability fact (or the
  typed-consumed marker written by apply_endpoint_edge). It must never be a
  class-shape whitelist and never a group-level `all(...)`.

Layout
  class 1-3 node width/signed: P215.3.3a-d + assign extractor.
  class 4 layout: `apply_ref_layout` (semantic/layout_resolver.py:403) and the
  shared `_symbol_layout`/`_type_layout` helpers (P215.3.2e).
  port layout: `port_layout` (layout_resolver.py:206) — read-only here.
```

### 2.3 Invariants and negative controls

```text
I1  one producer per edge: for every DRIVER edge, the set of typed child edges
    produced by apply_endpoint_edge and the set of legacy bit edges produced by
    bit_expansion are disjoint and jointly decided by one applicability fact.
I2  per-edge, not per-group: a mixed (src,dst) group with one applicable and
    one non-applicable driver must not expand the applicable driver twice. The
    current `all(is_target_edge(...))` group skip (bit_expansion.py:144) is
    insufficient and is a P0 risk for this item.
I3  explicit unknown: whole-multidim, dynamic, missing-driver, unsupported,
    element-only and task-formal edges produce no typed bits and no guessed
    width/name.
I4  port/CONNECTION boundary: a CONNECTION bridge stays coarse; a port DRIVER
    is applicable iff `compile_edge` returns a plan (P215.1 §4/§5). The card
    must not silently treat both as the same thing.
I5  idempotence: a second apply adds zero edges and does not change markers.
I6  determinism: two builds of the same source have identical node/edge sets.
I7  no double accounting: class-3 `typed_parent` markers and legacy driver
    accounting keep the C-243 multiplicity contract.
```

```text
N-1  A port DRIVER must not be typed by a call-site port check; if the design
     keeps ports non-applicable, the refusal must live in the shared
     applicability source, not in `cutover_contract`.
N-2  A whole-multidim edge must not be expanded by the legacy bridge after the
     typed producer refuses it (the legacy guard and compiler refusal must
     agree).
N-3  A non-applicable edge must not be counted as "typed" merely because
     `compile_edge` returned a plan for a different edge in the same group.
N-4  `(1,0)` must not be used as a width guess to make an edge applicable.
N-5  A stale 1.0 snapshot with the pre-3.2f graph must not be presented as a
     fresh typed graph (see section 6).
```

### 2.4 Forbidden patterns

```text
F1  keep `is_target_edge` under a new name and re-add class predicates.
F2  call-site prefix/suffix/width/name special cases for ports, generate names,
    always, task or class properties.
F3  copy the whole-multidim guard into a fourth consumer; converge it instead
    (P215.3.3a R-P2-2 already records the duplication).
F4  make class 4 bit production depend on a name/width heuristic instead of the
    P215.3.2e semantic layout.
F5  delete `bit_expansion` in this item (P215.3.2g) or delete query fallback
    (P215.4) to hide a coverage gap.
F6  refresh a golden/baseline without a per-field delta enumeration.
F7  mark a class "owned" solely because a test file exists; ownership requires
    an executable census proving exactly one producer.
```

---

## 3. Exhaustive inventory: whitelist and dual-producer paths

### 3.1 Exact code map (current tree `854644e3`)

| Path | Location | Role today | State after 3.2f |
|---|---|---|---|
| pipeline stage | `graph_builder.py:128-129` | runs `apply_target_edges`, provides `target_cutover` | removed or renamed to the typed stage; no whitelist |
| `is_target_edge` | `cutover_contract.py:287-304` | class-shape gate | deleted |
| `_target_candidate` | `:135-150` | continuous/direct/non-port/BIT-BUS/descending/writable | deleted; applicability moves to compiler |
| `_plan_is_target` | `:85-91` | no literal/repeat/fill and BIT/BUS only | deleted |
| `_zero_extension_parity` | `:118-132` | class-2 zero-fill policy | deleted; compiler/plan owns it |
| `_signed_extension_parity` | `:100-115` | class-2 signed-fill policy | deleted |
| `_constant_target_candidate` | `:258-276` | continuous/unconditional/non-port literal/repeat | deleted |
| `_destination_layout_ready` | `:244-255` | class-3 element-only refusal | deleted; the refusal must remain in the compiler/endpoint contract |
| `_literal_plan_parity` / `_repeat_plan_parity` | `:178-241` | class-3 double-direction parity | deleted |
| `apply_target_edges` | `:386-391` | typed apply over whitelisted edges | replaced by an all-applicable apply |
| `target_diff` / `_edge_diff` / `_legacy_sources` / `_source_kind` | `:307-383` | test-only legacy parity harness | delete or rewrite as `typed_diff`; not production |
| legacy group skip | `bit_expansion.py:18, :136-145` | skips a group when `all(is_target_edge)` | per-edge skip via applicability/consumed marker |
| legacy slice expansion | `bit_expansion.py:23-270` | produces bit edges for non-typed slices | remains until 3.2g; must not double-produce |
| bus↔bus bit bridges | `bit_expansion.py:313-433` | CONNECTION bit bridges | unchanged (CONNECTION-only) |
| synthetic bit bridges | `bit_expansion.py:638-802` | equal-width DRIVER/CONNECTION bridges | unchanged; must stay consistent with typed applicability |
| typed apply | `endpoint_compiler.py:384-425` | creates typed bit nodes/edges | becomes the only DRIVER bit producer |
| whole-multidim refusal | `endpoint_compiler.py:258-264` | explicit `[]` | single refusal source; delete duplicate copies |
| endpoint binding | `endpoint_binding.py:38-90` | precision/coarse decision | unchanged; consumed by applicability |
| binder | `semantic/endpoint_binder.py:31-56` | sole endpoint writer at build end (`graph_builder.py:249`) | unchanged |
| dead typed pass | `builder/passes/typed_bit_layout.py:1-6, 173-174` | not wired into the pipeline | delete or leave explicitly dead; not a second producer |
| query fallback | `query/endpoint_fallback.py:12, 21-37` | read-only `compile_graph` consumer | P215.4 boundary; measure delta, do not redesign |
| class-1/2/3 tests | `test_p215_3_2b/c/d` | assert per-class boundaries incl. port/always/ascending legacy | adapt only rows deliberately superseded; enumerate |
| P214 harness | `test_p214_0/1/3/4`, `test_p215_3_3_layout_authority.py` | import `is_target_edge` / `apply_target_edges` | rewrite to the new applicability/stage |
| stage-order baseline | `tools/graph_fingerprint_baseline.json:6-28`; `test_p204_7_1_fingerprint.py:15` | 22 stages incl. `target_cutover` | update deliberately (21 stages if removed, 22 if renamed) |

### 3.2 Class ownership map (P215.3.2b/c/d/e)

| Class | Definition | Layout owner | Current bit producer | Dual? | 3.2f disposition |
|---|---|---|---|---|---|
| 1 | continuous, direct, non-port, equal-width BUS (incl. packed struct/union whole copy) | P215.3.2b + P215.3.3a-d | typed `apply_target_edges` only | no (legacy emits 0) | typed; whitelist deleted |
| 2 | whole-BUS truncation / zero extension / signed extension | P215.3.2c | typed only | no | typed; fill parity predicate deleted |
| 3 | continuous non-port literal/replication | P215.3.2d | typed only (class-3 children) | no for the accepted shape; explicit-range always edges are a separate coarse driver (C-243) | typed; literal/repeat parity predicates deleted |
| 4a | always direct copy (whole/selected) | P215.3.2e | legacy (target_cutover is continuous-only) | no, but untyped | **decision point**: typed takeover if `compile_edge` succeeds |
| 4b | function return / call-assignment destination | P215.3.2e | legacy + binder refresh | no | typed where semantic endpoints exist |
| 4c | struct member copy | P215.3.2e + struct_layout | struct pass + class-1 whole copy | separate destinations, not the same edge | typed whole; member pass remains structural |
| 4d | task formal/output | **not modeled** (P215.3.2e residual) | legacy/unknown | N/A | explicit residual; must not be claimed owned |
| non-applicable | CONNECTION bridges, COARSE concat/arithmetic, dynamic, unpacked, no resolved driver, whole-multidim, element-only, negative/unary, explicit cast, parameterized repeat | various | legacy | possible if a plan leaks | explicit refusal; remain legacy until 3.2g/P215.4 |

### 3.3 Which paths are active and which are dead today

```text
Active production:
  graph_builder.target_cutover -> apply_target_edges -> apply_endpoint_edge
  bit_expansion.expand_slice_bit_nodes (legacy DRIVER bit producer)
  synthesize_missing_bit_bridges (equal-width DRIVER/CONNECTION bridge)
  struct_layout / always_extractor / function_extractor (coarse + layout)
  endpoint_binder (sole endpoint writer)
  endpoint_fallback (read-only query fallback)

Dead or test-only:
  typed_bit_layout.layout_resolved_edges — not wired (docstring says no stage)
  endpoint_compiler.apply_endpoint_graph — no production caller
  endpoint_compiler.compile_graph — only query fallback + tests
  endpoint_compiler.shadow_diff — tests only
  cutover_contract.target_diff / _edge_diff / _legacy_sources / _source_kind —
    tests only
  extract_port_width / extract_port_signed — no product consumer (P215.3.3d
    registered deletion/deprecation for P215.3.2f, but this card treats it as a
    separate sub-item unless the design review folds it in)
```

### 3.4 Boundary map: 3.2f vs 3.2g vs P215.4/P215.5

```text
P215.3.2f (this item)
  delete target_cutover stage / is_target_edge class whitelist
  one applicability source; typed producer materializes every applicable edge
  legacy producer still exists but skips per edge; prove legacy emits 0 for
  every applicable edge (F-LEGACY-ZERO)
  do NOT delete the legacy producer body or its non-applicable expansion
  do NOT remove query fallback
  do NOT bump snapshot to 2.0

P215.3.2g (next)
  delete the now-dead bit_expansion DRIVER producer body
  remove the legacy skip and any remaining class-4 coarse-only path
  bump snapshot/cache per the final producer contract (P215.5 may take v2)

P215.4
  query fallback removal, typed-first provenance/stats, explicit unknown only
  consumes 3.2f graph; does not own graph deletion

P215.5
  snapshot v2 payload/version + stale re-save + one-time golden refresh
```

---

## 4. Deletion strategy and sequencing

### 4.1 What is deleted, replaced, retained

```text
Delete (3.2f)
  cutover_contract.is_target_edge and every class-shape helper listed in 3.1
  cutover_contract.apply_target_edges' whitelist comprehension
  bit_expansion's `from .cutover_contract import is_target_edge`
  the `target_cutover` stage name (or rename; section 10 Q2)
  target_diff as production acceptance (P215.1 §8); keep a renamed read-only
  `typed_diff` only if a regression still needs it

Replace
  the stage body with an all-applicable typed apply whose predicate is
  `compile_edge` non-empty + endpoint completeness (one source)
  the legacy group-level skip with a per-edge skip keyed on the same
  applicability fact or the durable typed marker

Retain
  bit_expansion for non-applicable/COARSE edges until 3.2g
  endpoint binder, port layout, class-3 provenance/multiplicity, query fallback
  snapshot 1.0 and all P215.3.2e markers
```

### 4.2 How to prove all classes are owned before removal

```text
P1  Class census (executable, not prose). For scope_contract, golden_mini,
    scheduler_minimal, generate forms and the class fixtures, classify every
    DRIVER edge into exactly one row of the 3.2 decision table. Assert:
      - every edge has exactly one classification;
      - every typed-applicable edge is materialized by the typed producer;
      - no typed-applicable edge is expanded by the legacy producer;
      - every non-applicable edge is explicitly listed with a reason.
P2  Class 1-3 non-tautology: build with the typed stage disabled; assert the
    legacy graph is the pre-change baseline; build with the typed stage; assert
    the typed delta is exactly the class matrix rows (existing P214 harness
    pattern, `test_p214_0_target_diff.py:26-30`).
P3  Class 4 layout non-tautology: the P215.3.2e E-*/F-*/A-*/S-*/C-* rows already
    prove the layout; 3.2f adds only the bit-production ownership row. Task
    formal remains explicitly not modeled (F-NONAPP-TASKFORMAL).
P4  Mixed group: same (src,dst) with one applicable and one non-applicable
    driver; assert no double edge and no legacy expansion of the typed driver.
P5  Legacy-zero: on canonical + scope + generate shapes, the legacy producer
    adds zero DRIVER bit edges for every typed-applicable edge. This is the
    precondition for 3.2g.
P6  Remove the whitelist only after P1-P5 pass on the frozen tree.
```

### 4.3 Rollback, regression controls, no premature deletion

```text
R1  Land the applicability authority + per-edge skip first, with the old
    whitelist still present but unused behind a temporary internal switch only
    if the design review requires a bisectable step. The switch is removed
    before closure; no env/snapshot switch survives.
R2  Keep a frozen pre-change graph baseline for class 1-3 so a regression is a
    diff, not a judgement.
R3  Do not delete the legacy producer body until F-LEGACY-ZERO is green on the
    frozen tree; otherwise 3.2g is premature.
R4  Any graph delta must be enumerated edge-class by edge-class and reflected
    in the fingerprint/baseline update; do not bless an unexplained diff.
R5  If the design review rejects the port/always/ascending takeover, fall back
    to the behaviour-preserving variant (section 10 Q1) and do not delete those
    rows from the applicability contract.
```

---

## 5. Variant matrix (executable fixture ideas)

| ID | RTL shape | Before 3.2f | Expected after 3.2f | Control |
|---|---|---|---|---|
| F-CLASS1 | `logic [7:0] a,b; assign b=a;` | 8 typed bits, whitelist true | same graph; no whitelist symbol | legacy build emits 0; assert typed set identical |
| F-CLASS2 | `[3:0] a -> [7:0] b` zero/signed, and `[7:0]->[3:0]` trunc | typed fill/trunc bits | same graph; fill parity no longer re-tested in cutover | plan comes from compiler; negative: wrong fill rejected by compiler/plan |
| F-CLASS3 | `assign d = 8'hAB; assign r = {2{a}};` | typed literal/repeat bits + markers | same graph/markers | element-only/negative/cast/param-repeat stay non-applicable |
| F-CLASS4A | `always_comb b = a;` | 0 bits (non-continuous) | **decision row**: typed 8 bits if Option A; 0 if Option B | legacy disabled build; assert no double |
| F-CLASS4F | function return direct copy | legacy/unknown | typed where endpoints exist; no `(1,0)` guess | function-in-generate + task-formal explicit |
| F-PORT-DRV | `module top(input [7:0] a, output [7:0] y); assign y=a;` | 0 typed bits (port excluded) | **decision row**: typed bits if Option A; 0 if Option B | CONNECTION bridge stays coarse in both |
| F-ASC-DRV | `logic [0:3] a; logic [0:3] y; assign y=a;` | 0 typed bits | typed LSB-first bits, identity matches Verilator/legacy orientation | mismatch with declaration order is a failure |
| F-CONN-COARSE | port/instance CONNECTION bus | coarse, no bits | unchanged | assert compiler returns None (DRIVER-only) |
| F-NONAPP-MULTIDIM | `logic [1:0][7:0] p; assign p=a;` | refused | refused; no bits from either producer | duplicate guard convergence |
| F-NONAPP-DYNAMIC | `q[idx] = a;` | COARSE, no bits | unchanged | assert precision COARSE and no plan |
| F-NONAPP-UNSUPPORTED | function summary / missing driver | unsupported/unknown | unchanged | assert no endpoints, no plan |
| F-NONAPP-CONCAT | `assign y[7:4] = {a,b};` | COARSE legacy | no typed plan; legacy behavior unchanged until 3.2g | no invented plan |
| F-NONAPP-NEG/CAST/PARAMREP | `-4'sd1`, `$signed({2{a}})`, `{N{p}}` | non-target | unchanged | no typed bits |
| F-NONAPP-ELEMENT | `assign y = p[0];` / `{2{a[1]}}` | coarse/refused | unchanged | no fabricated bit identity |
| F-NONAPP-TASKFORMAL | task formal/output node | not modeled | explicitly unknown; not claimed owned | assert no node/width guess |
| F-MIXED-GROUP | same (src,dst) with one applicable + one non-applicable driver | group `all()` may expand both | exactly one typed producer; legacy skips only the applicable driver | count edges and assert no duplicate |
| F-IDEMPOTENT | apply twice | 0 new second time | 0 new; marker stable | serialized round-trip |
| F-STAGE-ORDER | pipeline | 22 stages with `target_cutover` | 21 (removed) or 22 (renamed); update baseline/test | graph_sha/query_sha comparison |
| F-LEGACY-ZERO | canonical/scope/generate | legacy produces for non-target | 0 legacy bits for every applicable edge | instrumented legacy counter |
| N-1 | port refusal implemented at a call site | — | fails the "single applicability source" assertion | code inventory test/grep |
| N-2 | whole-multidim expanded by bridge after compiler refusal | — | fails | graph edge audit |
| N-3 | `(1,0)` used to make an edge applicable | — | fails | explicit-unknown row |
| N-5 | stale 1.0 snapshot presented as fresh | — | claim unknown or loader policy | P215.5 boundary, not silently accepted |

All new tests that claim a changed row must fail on the pre-change tree. Do not
skip/xfail. Adapt existing rows only where this card explicitly supersedes the
P214 staging contract (port/always/ascending), and list each adaptation in the
implementation record.

---

## 6. Cache, snapshot and build-identity impacts

```text
Graph shape
  Option A (recommended by P215.1 §4/§5): port DRIVER, always/function/struct
  direct copies and ascending direct copies gain typed bit nodes/edges.
  This is a deliberate graph delta; measure it on the canonical, scope,
  scheduler and generate fixtures.

  Option B (behaviour-preserving fallback): keep continuous/non-port/descending
  applicability; class 4 layout stays owned but its bit production is deferred.
  The graph fingerprint must be unchanged.

Cache
  If Option A: CACHE_VERSION 5.19 -> 5.20 and GRAPH_SEMANTICS_VERSION 76 -> 77
  (`cache/ast_cache.py:64`, `cache/build_identity.py:15`). A 5.19/76 graph
  produced by the pre-3.2f producer must not hydrate into the new shape.
  If Option B and the fingerprint is unchanged: no bump; prove it with
  `tools/check_graph_fingerprint.py --check`.

Snapshot
  SNAPSHOT_VERSION stays 1.0 (`snapshot_manager.py:31`). Do not ship v2 here.
  If a typed-producer provenance marker is added, it is additive 1.0 payload
  metadata with a consuming policy; otherwise register stale-snapshot
  interpretation to P215.5. Do not make an inert marker.

Fingerprint
  `tools/graph_fingerprint_baseline.json:6-28` and
  `test_p204_7_1_fingerprint.py:15` carry the stage list (22). Update the stage
  entry deliberately; if Option A changes graph_sha/query_sha, enumerate the
  delta and recapture only the affected baselines.
```

---

## 7. Test plan (required stage gate)

```text
New: sim/tests/unit/test_p215_3_2f_cutover_deletion.py
  F-CENSUS / F-CLASS1 / F-CLASS2 / F-CLASS3 / F-CLASS4A / F-CLASS4F /
  F-PORT-DRV / F-ALWAYS-DRV / F-ASC-DRV / F-CONN-COARSE /
  F-NONAPP-* / F-MIXED-GROUP / F-IDEMPOTENT / F-STAGE-ORDER / F-LEGACY-ZERO
  + N-1..N-3 code-inventory/behaviour controls.

Adapt:
  test_p214_0/1/3/4 (is_target_edge/apply_target_edges imports)
  test_p215_3_2b (port/always rows only)
  test_p215_3_2c (port/always rows only)
  test_p215_3_2d (port/always/ascending rows only; keep negative/cast/param/
                  element boundaries)
  test_p215_2_6_parity (is_target_edge import; port-involved struct rows)
  test_p215_3_3_layout_authority (apply_target_edges monkeypatch)
  test_p204_7_1_fingerprint / graph baseline stage list
  any P204.7.4 bit-expansion test that asserts the legacy skip

Run:
  new 3.2f tests
  P215.3.2b/c/d, P215.3.3a/b/c/d, P215.3.2e, P215.4a/4b, P215.2.6
  P214.0/1/3/4
  static no-pytest gate, check_docs --strict, svq-plan check, svq-ledger check
  check_graph_fingerprint --check
Full canonical: deferred to P215.6 per the scheduler instruction.
```

---

## 8. Closure criteria

```text
C1  `is_target_edge`, the class-shape helpers in 3.1, and the `bit_expansion`
    import are deleted (grep proves zero source references).
C2  One applicability authority; no call-site port/always/ascending/multidim
    special case; no duplicate whole-multidim guard.
C3  F-CENSUS proves every DRIVER edge has exactly one classification and one
    producer; F-MIXED-GROUP proves per-edge, not per-group, correctness.
C4  Class 1-4 each have an executable ownership regression; task-formal is
    explicitly registered as a residual, not claimed.
C5  F-LEGACY-ZERO is green on the frozen tree; 3.2g can delete the legacy body.
C6  Fingerprint/stage baseline is updated deliberately; cache bump rule is
    followed (or the no-bump proof is recorded); snapshot stays 1.0.
C7  Required targeted tests + static gates pass; full canonical deferred to
    P215.6.
C8  Independent design review, WIP review and frozen-tree closure review have
    no open P0/P1.
C9  No PLAN/CURRENT_TODO/CLAIMS/INDEX edit is made by this design card; the
    scheduler performs bookkeeping at closure.
```

---

## 9. Residual ownership and blockers

```text
Residuals that do NOT block deleting the continuous class whitelist, but DO
block any absolute claim that "every DRIVER edge is typed":
  R1  task-formal/output nodes are not modeled (P215.3.2e final residual); class
      4 ownership is call-site/always/function/struct layout, not formal nodes.
  R2  conservative no-resolved_driver policy: edges without a semantic driver
      stay missing_driver/legacy until P215.4/P215.5.
  R3  whole-multidim, dynamic, unsupported, element-only, negative/unary,
      explicit cast, parameterized repeat, concat/arithmetic remain explicit
      non-applicable by contract.
  R4  CONNECTION bridges stay coarse (P215.1 §5); they are not DRIVER bit
      producers and must not be folded into the typed stage.

Owned elsewhere:
  P215.3.2g  delete the bit_expansion legacy producer body; bump snapshot/cache.
  P215.4    query fallback/provenance/stats; consume the 3.2f graph.
  P215.5    snapshot v2, stale re-save, one-time golden refresh.
  P215.3.2f registered-but-not-required leftovers from 3.3a-d:
    extract_port_width deletion, module-definition shadow-node cleanup,
    `_instance_port_metadata` census, `(1,0)` provenance cleanup,
    trailing-parser scanner visibility, `_iter_children` silent-shrink root
    traversal, C-133 instance-array/generate namespace. This card rejects
    silently dropping them; section 10 asks whether to fold or split.

Hard blockers / cautions:
  B1  If "all classes owned" is read as "every DRIVER edge is now typed", this
      item is NOT ready; R1-R3 make that false. The card scopes the claim to
      the class matrix in section 3.2 and the compilable-edge contract.
  B2  If class 4 bit production is taken over (Option A), the task-formal
      residual means some task destinations remain legacy; 3.2g must not delete
      the legacy producer for those without an explicit unknown/remainder plan.
  B3  The current group-level `all(is_target_edge(...))` skip is unsafe for
      mixed groups; fix it with a per-edge record before deleting the gate.
  B4  Option A intentionally changes port/always/ascending graphs. If the
      design review does not accept that delta, use Option B and defer the
      takeover; do not claim the P215.1 "no whitelist" contract is met.
```

---

## 10. Open questions and readiness

```text
Q1  Scope choice. Option A: typed producer applies every compilable DRIVER edge
    (port/always/ascending direct copies included), aligned with P215.1 §4/§5;
    graph delta + cache 5.20/77. Option B: delete the class-shape predicates but
    keep the P214 continuous/non-port/descending applicability, preserving the
    graph and avoiding a bump, with class-4 bit takeover deferred. Recommend A
    for contract fidelity, B only if the review rejects the blast radius.
Q2  Stage identity. Remove the stage (21 stages) or rename it to
    `typed_bit_layout` (22 stages)? Recommend rename to keep the pipeline
    explicit and make the fingerprint delta a name-only change; 3.2g then
    removes the legacy skip.
Q3  Skip record. Per-edge `compile_edge` re-check vs a durable
    `typed_consumed` marker on the coarse edge. Recommend the marker for
    per-edge correctness and idempotence; it is additive metadata and requires
    the Option-A cache bump anyway.
Q4  Port DRIVER semantics. Confirm P215.1 §5 means a port *DRIVER* is typed
    while a port *CONNECTION* stays coarse. If not, ports must be an explicit
    non-applicable row in the single authority.
Q5  Ascending orientation. Prove the typed LSB-first mapping equals the
    semantic declaration order on `[0:3]` source/destination with a Verilator
    or hand-computed matrix before enabling it.
Q6  Cache/snapshot. Measure the fingerprint; do not assume a bump. If Option B
    is chosen and graph_sha/query_sha are unchanged, no bump; otherwise 5.20/77
    and snapshot 1.0.
Q7  Fold or split the 3.3a-d registered leftovers (R section 9). Recommend
    split to 3.2g unless the design review requires one of them for the
    applicability proof.
```

**Readiness**: the design is ready for an independent **design review**. It is
**not** authorized for implementation until the reviewer accepts Q1 (scope),
Q2 (stage identity), Q3 (skip record) and B3 (mixed-group fix), and confirms
that the scoped class matrix — not an absolute "every DRIVER edge" claim — is
the closure basis. If the reviewer requires the absolute claim, the item is
blocked on the task-formal residual and the conservative no-resolved_driver
policy, and must be re-scoped before any deletion.
