# P215.3.2f — delete `target_cutover` whitelist after all classes owned

> **Status**: design **r2**, pre-implementation. r1 was reviewed at `e531246e`
> and returned **NOT READY** (P0=0 / P1=5 / P2=5; report
> `/tmp/p215_3_2f_design_review.md`). This revision closes P1-1..P1-5 and
> dispositions P2-1..P2-5. No source/test/tool/PLAN/CLAIMS/INDEX edit exists in
> this card; implementation must not start until an independent design
> re-review closes P0/P1.
> **Baseline**: worktree `854644e3` (clean detached); reviewed card target
> `e531246e`; P215.3.2e closed at `df0ec7c7`/`e9492ecf`; cache `5.19` /
> graph semantics `76` / snapshot `1.0`.
> **Profile**: arch_update.
> **Preconditions**: [P215.3.2e](P215_3_2E_CLASS4_LAYOUT.md) (both milestones),
> [P215.3.3a](P215_3_3A_LAYOUT_RESOLVER.md), [P215.3.3b](P215_3_3B_EXPLICIT_UNKNOWN.md),
> [P215.3.3c](P215_3_3C_CALL_ASSIGN_LAYOUT.md), [P215.3.3d](P215_3_3D_PORT_LAYOUT.md)
> — all closed. P215.3.2b/c/d are closed per [P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md).
> **Non-goals**: delete the remaining `bit_expansion` legacy producer for
> non-applicable classes (P215.3.2g only for taken-over classes; see §3.4);
> remove query fallbacks/provenance redesign (P215.4); snapshot v2 and stale
> re-save (P215.5); re-open port layout, call-assign identity, class-3
> destination policy, or the P215.3.2e task-formal interpretation.
> **Design-review requirement**: independent pre-implementation design re-review
> must close P0/P1 before implementation; WIP review and frozen-tree closure
> review follow [CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md). Required
> targeted tests + static gates are the stage gate; full canonical is deferred
> to the series end / P215.6 per the scheduler instruction.

---

## 0. r1 review closure summary

```text
P1-1  closed by design: element-only (select.element / array_element)
      literal/repeat refusal moves into `_compile_edge` BEFORE literal/repeat
      dispatch (§2.2, §4.1). Direct `compile_edge(...) == []/None` assertions
      and a "plan non-empty but contract-refused" census category are added
      (§4.2, §5). `_destination_layout_ready` is deleted only after the
      compiler owns the refusal.
P1-2  closed by decision: Option A is contract-mandated; Option B is an
      explicit PLAN re-scope, not an alternative. Cache 5.20 / graph 77 is
      mandatory by construction because graph shape changes (§1, §6).
P1-3  closed by design: conditional always/case/if rows and fixtures added;
      condition/condition_chain/branch multiplicity and
      driver_conflict/multi_driver stats are asserted (§2.1, §2.3, §5).
      The typed dedupe must be branch-aware; the current
      `_record_existing_typed` any-typed-edge shortcut would collapse two
      branches to one (§3.1, I8).
P1-4  closed by design: the legacy skip is defined at expansion level
      (`_add_driver` typed-marker dedupe and/or whole-group all-identities-
      typed skip); why a per-driver marker alone is insufficient is stated;
      F-MIXED-GROUP has an executable expected edge count (§2.2, §4.2, §5).
P1-5  closed by design: 3.2g scope is re-scoped to the legacy path/skip for
      taken-over classes only, or an executable zero-emission census for every
      retained non-applicable shape; remaining ownership is assigned (§3.4,
      §8, §9).
P2-1  incorporated: query typed_parent consumers added to inventory and delta
      measurement (§3.1, §6, §7).
P2-2  incorporated: additive 1.0 snapshot marker + consuming policy chosen,
      plus an explicit stale rule; P215.5 still owns v2 (§6, §8).
P2-3  incorporated: stage name is `typed_applicability`; the dead
      `typed_bit_layout` module is not reused (§3.1, §10 Q2).
P2-4  incorporated: targeted GPGPU smoke added (§7).
P2-5  incorporated: producer preconditions, explicit-unknown propagation,
      condition/signedness/query decision rows added (§2.1, §2.5).
```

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
                     `_compile_edge` dispatches LiteralRef/RepeatRef BEFORE the
                     precision/endpoint gate (endpoint_compiler.py:267-277), so
                     an element-only literal/repeat destination currently has a
                     non-empty plan; only `_destination_layout_ready` refuses it.
                     `bit_expansion.expand_slice_bit_nodes` skips a whole driver
                     group when every driver is `is_target_edge`
                     (bit_expansion.py:18, :136-145); otherwise it is the legacy
                     bit producer. A blunt all-edge compiler attempt regressed
                     65 tests before the layout authority existed
                     (docs/validation/reviews/2026-12-14_p215_3_1_initial.md).
                     Independent probe on the three corpora (review report):
                     `compile_edge` non-empty but `is_target_edge` false =
                     150 / 176 / 203 edges (golden_mini / scheduler_minimal /
                     scope_contract), dominated by ports and non-continuous
                     always; golden_mini has 120 conditional plan-non-empty
                     always edges (21 non-port) and 4 element-only literal
                     destinations (`orphan_23.data_out[k]`) planning 8 bits each.
expected / target:   one semantic applicability authority: a DRIVER edge is
                     typed iff `compile_edge` yields a non-empty plan AND the
                     edge is not contract-refused. All contract refusals
                     (whole-multidim, element-only destination, unsupported /
                     missing endpoints) are expressed by the compiler returning
                     an explicit `[]`/`None`; there is no second class-shape
                     predicate in the cutover module. The typed producer
                     materializes every applicable edge exactly once and
                     preserves condition, condition_chain, branch multiplicity,
                     signedness and assignment identity. The legacy producer is
                     deduped at expansion level so applicable bit identities are
                     never re-added. Class 1-4 each have an executable ownership
                     regression. Unknown/non-applicable stays explicit
                     unknown/legacy, never a name/width guess.
acceptance fixture:  F-CENSUS / F-PLAN-REFUSED / F-CLASS1 / F-CLASS2 / F-CLASS3 /
                     F-CLASS4A / F-CLASS4F / F-ALWAYS-COND / F-CASE-MULTIBRANCH /
                     F-PORT-DRV / F-ALWAYS-DRV / F-ASC-DRV / F-CONN-COARSE /
                     F-NONAPP-MULTIDIM / F-NONAPP-DYNAMIC / F-NONAPP-UNSUPPORTED /
                     F-NONAPP-CONCAT / F-NONAPP-NEG / F-NONAPP-CAST /
                     F-NONAPP-PARAMREP / F-NONAPP-ELEMENT / F-NONAPP-TASKFORMAL /
                     F-MIXED-GROUP / F-IDEMPOTENT / F-STAGE-ORDER /
                     F-LEGACY-ZERO / F-QUERY-DELTA / F-GPGPU-SMOKE /
                     N-* negative controls (section 5).
baseline gate:       P215.3.2e closure gate — 290 required tests + static
                     no-pytest gate, fingerprint `3210c995c545`, versions
                     `5.19 / 76 / 1.0` (log `/tmp/gate_p215_3_2e_2_required2.log`
                     sha256 `20edcb1f…`). Full canonical deferred to P215.6.
variant matrix:      section 5.
consumer inventory:  section 3.1-3.4 (graph producers, legacy producer, query
                     typed_parent consumers, snapshot/loader).
shared mechanism:    one applicability predicate over `compile_edge` (with the
                     element-only refusal inside it) + endpoint completeness;
                     one branch-aware typed-consumed record; expansion-level
                     legacy dedupe; one stage named `typed_applicability`.
                     No second whitelist, no per-caller port/always special
                     case, no copy of the whole-multidim guard.
version/snapshot:    Option A is mandatory: graph shape changes by construction,
                     so CACHE_VERSION 5.20 / GRAPH_SEMANTICS_VERSION 77 is
                     mandatory. Measurement is only for enumerating the delta,
                     not for deciding the bump. Snapshot stays 1.0 with an
                     additive `typed_applicability_authority` marker plus a
                     consuming stale rule; P215.5 owns v2.
closure dependency:  P215.3.2g deletes the legacy path/skip only for taken-over
                     classes, or proves zero legacy emissions for every
                     retained non-applicable shape. P215.4 depends on
                     3.2e + 3.2f + 3.2g. 3.2f does not unblock P215.4 by itself.
```

---

## 2. Semantic Rule Card

### 2.1 State axes and decision table

```text
State axes
  edge kind        = DRIVER | CONNECTION
  assign type      = continuous | blocking | nonblocking | other
  condition        = unconditional | conditional (if/case/ternary branch)
  condition chain  = empty | non-empty (nested branch path)
  branch multiplicity = single branch | N branches to same destination
  endpoint precision = BIT | BUS | COARSE | None
  endpoint shape   = SignalRef | BitRef | RangeRef | LiteralRef | RepeatRef | None
  source shape     = direct whole/select copy | literal/repeat | concat/expression |
                     dynamic | unsupported/no resolved driver
  signedness       = signed source fill | unsigned/zero fill | not applicable
  layout state     = known | explicit unknown (None) | semantic scalar (0,0) |
                     whole multidim packed (no flat identity) | element-only
                     destination | task-formal missing
  ownership state  = typed-applicable | contract-refused (plan may be non-empty) |
                     legacy-only (non-applicable) | not-yet-owned
  query state      = pre-change consumers that read typed_parent /
                     has_typed_child_from / driver_conflict / multi_driver
```

```text
Decision table (the only applicability decision)
| # | edge state | compile_edge result | typed producer | legacy producer | graph / query consequence |
|---|---|---|---|---|---|
| 1 | DRIVER, precise BIT/BUS direct copy, unconditional | non-empty | materialize | must skip these bit identities | one producer |
| 2 | DRIVER, precision COARSE (concat/arithmetic/dynamic/unpacked) | None | no plan | legacy may expand | explicit unknown/coarse |
| 3 | DRIVER, whole multidim packed (`packed_dims > 1`, `select is None`) | `[]` (explicit refusal, before dispatch) | none | legacy guard refuses | no fabricated flat bits |
| 4 | DRIVER, no resolved driver / unsupported marker | None / `[]` | none | legacy (missing_driver) | unknown until P215.4/P215.5 |
| 5 | DRIVER, literal/repeat with complete typed plan | non-empty | materialize | skip | one producer |
| 6a | DRIVER, literal/repeat element-only destination (`select.element` / `array_element`) | **`[]` after P1-1 fix, before literal/repeat dispatch** | none | legacy | no fabricated element bits |
| 6b | DRIVER, literal/repeat negative/unary, explicit cast, parameterized repeat, element-only replication | None (no endpoints/unsupported) | none | legacy | class-3 boundary preserved |
| 7 | DRIVER, port endpoint, precise plan | non-empty | materialize (P215.1 §4/§5: no port DRIVER whitelist) | skip | port DRIVER gains bits; CONNECTION stays coarse |
| 8 | DRIVER, ascending range, precise plan | non-empty; LSB-first | materialize | skip | orientation must match Verilator/legacy |
| 9 | CONNECTION bus/port/instance bridge | never (compiler is DRIVER-only) | none | bit bridges remain | P215.1 §5 coarse bridge contract |
| 10 | task-formal / task-output destination not modeled | None | none | legacy/unknown | explicit residual, not a class |
| 11 | conditional always/if/case branch, precise plan | non-empty | materialize per branch, preserving condition and condition_chain | skip only the matching branch identity | branch multiplicity preserved |
| 12 | N branches to the same bit destination | N non-empty per-branch plans | materialize N typed children (one per branch identity) | skip only matched identities | driver_count=N, multi_driver=true, conflict per C-243 |
| 13 | signed source extension | non-empty fill plan | materialize sign-fill bits | skip | signedness follows semantic source, not LHS |
| 14 | query consumer sees typed child | n/a | typed_parent marker | n/a | no false verified / inflated driver_count |
```

### 2.2 Unique fact sources and producer preconditions

```text
Applicability (single source)
  endpoint_compiler.compile_edge / _compile_edge (endpoint_compiler.py:267-285)
  + endpoint completeness already owned by EndpointBinder
    (semantic/endpoint_binder.py:31-56; endpoint_binding.py:38-90)
  + the one whole-multidim refusal (endpoint_compiler.py:258-264)
  + the one element-only-literal/repeat refusal moved into `_compile_edge`
    BEFORE the LiteralRef/RepeatRef dispatch, consuming
    `get_resolved_driver(edge).dst_ref` (`select[0] == "element"` or
    `array_element`). This is the P1-1 fix. `_destination_layout_ready`
    (cutover_contract.py:244-255) is deleted only after the compiler owns it.
  After the refusal is inside the compiler, a non-empty plan is the
  applicability fact; explicit refusals return `[]`/`None`. No class predicate
  may re-test width/fill/literal/extension/port/assign-type outside this source.

Producer preconditions (mandatory)
  P-1  edge.kind == DRIVER (CONNECTION never enters the bit producer).
  P-2  endpoint binding produced a precise BIT/BUS endpoint for both ends
       (COARSE/None is not applicable).
  P-3  no whole-multidim flat identity (explicit `[]`).
  P-4  literal/repeat destination layout is final (not element-only, not
       packed-multidim element, not unpacked-array element) — refused inside
       the compiler, not in cutover_contract.
  P-5  the semantic driver/layout is known; no `(1,0)`/name/width guess.
  P-6  conditional branches keep their own assignment identity; typed dedupe is
       branch-aware (src + dst + assign_type + condition + source_location).

Typed materialization
  endpoint_compiler.apply_endpoint_edge (:384-413); `typed_parent` marker
  (graph/typed_parent.py:15-37) is the durable provenance record on the
  synthesized child edges. `_record_existing_typed` (:373-381) must NOT treat
  any typed edge as a duplicate: it must match the parent assignment/branch
  identity (condition included), otherwise two branches collapse to one.

Legacy skip (P1-4)
  The legacy loop is group-based (`(src,dst)` -> one `driver_edge`), so a
  per-driver coarse marker alone is insufficient. The skip is defined at the
  expansion level:
    (a) `_add_driver` must dedupe against typed-marker edges at
        `(src_bit,dst_bit)` for the same parent/branch identity and RETURN
        instead of adding a plain duplicate; and/or
    (b) skip the whole `(src,dst)` group only when every bit identity the
        legacy producer would add already has a matching typed-marker edge.
  A mixed group must expand only the non-applicable driver identities, never
  re-add the applicable ones. This is the F-MIXED-GROUP invariant.

Layout
  class 1-3 node width/signed: P215.3.3a-d + assign extractor.
  class 4 layout: `apply_ref_layout` (semantic/layout_resolver.py:403) and the
  shared `_symbol_layout`/`_type_layout` helpers (P215.3.2e).
  port layout: `port_layout` (layout_resolver.py:206) — read-only here.
```

### 2.3 Invariants and negative controls

```text
I1  one producer per edge identity: for every DRIVER edge/branch, the typed
    child edges and the legacy bit edges are disjoint and jointly decided by
    one applicability fact.
I2  expansion-level dedupe (P1-4): a mixed (src,dst) group with one applicable
    and one non-applicable driver must not expand the applicable driver twice.
    The current `all(is_target_edge(...))` group skip (bit_expansion.py:144) and
    the `_add_driver` typed-marker filter (bit_expansion.py:109-124) are both
    insufficient; the skip/dedupe is defined in §2.2.
I3  explicit unknown: whole-multidim, element-only destinations, dynamic,
    missing-driver, unsupported and task-formal edges produce no typed bits and
    no guessed width/name.
I4  port/CONNECTION boundary: a CONNECTION bridge stays coarse; a port DRIVER
    is applicable iff `compile_edge` returns a plan (P215.1 §4/§5).
I5  idempotence: a second apply adds zero edges and does not change markers.
I6  determinism: two builds of the same source have identical node/edge sets.
I7  no double accounting: class-3 `typed_parent` markers and legacy driver
    accounting keep the C-243 multiplicity contract.
I8  branch preservation (P1-3): conditional always/if/case branches keep
    `condition`, `condition_chain` and branch multiplicity on typed children;
    two branches with the same (src_bit,dst_bit) but different conditions are
    two typed edges, not one. `driver_count`/`multi_driver`/`driver_conflict`
    must agree with the branch set.
I9  signedness: fills follow the semantic source signedness (class-2 policy),
    never the LHS or a syntax default.
I10 query consumer safety (P2-1): the typed_parent consumers listed in §3.1
    must not report a false `verified`, inflate `driver_count`, or lose a
    branch/override after Option A types more edges.
```

```text
N-1  A port DRIVER must not be typed by a call-site port check; if the design
     keeps ports non-applicable, the refusal must live in the shared
     applicability source, not in `cutover_contract`.
N-2  A whole-multidim edge must not be expanded by the legacy bridge after the
     typed producer refuses it (legacy guard and compiler refusal must agree).
N-3  A non-applicable edge must not be counted as "typed" merely because
     `compile_edge` returned a plan for a different edge in the same group.
N-4  `(1,0)` must not be used as a width guess to make an edge applicable.
N-5  A stale 1.0 snapshot with the pre-3.2f graph must not be presented as a
     fresh typed graph (see §6).
N-6  An element-only literal/repeat destination must have `compile_edge ==
     []/None`; a non-empty plan there is a design/test failure, not a legacy
     fallback (P1-1).
N-7  A conditional typed child must not lose its condition or collapse a
     sibling branch (P1-3).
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
F5  delete `bit_expansion` for non-applicable classes in this item, or delete
    query fallback (P215.4) to hide a coverage gap.
F6  refresh a golden/baseline without a per-field delta enumeration.
F7  mark a class "owned" solely because a test file exists; ownership requires
    an executable census proving exactly one producer.
F8  leave the element-only refusal in `cutover_contract` after deleting the
    whitelist; it must be a compiler refusal (P1-1).
F9  reuse the dead `typed_bit_layout` module name for the new stage (P2-3).
F10 use an any-typed-edge shortcut for dedupe; it collapses conditional
    branches (P1-3).
```

### 2.5 Explicit-unknown propagation

```text
unknown source                  -> edge/claim result
whole multidim packed           -> compiler `[]`; no typed bits; legacy guard
                                   refuses; query explicit coarse/unknown
element-only literal/repeat     -> compiler `[]` before dispatch; no typed bits;
                                   legacy remains; query explicit coarse/unknown
dynamic source/destination      -> precision COARSE; no plan; query unknown/coarse
missing resolved driver         -> no endpoints; `missing_driver`; query unknown
unsupported function summary    -> no endpoints; explicit unsupported; query unknown
task-formal/output not modeled  -> no semantic destination; no plan; explicit
                                   residual; never a guessed node/width
legacy/unmarked 1.0 snapshot    -> typed applicability unknown; §6 consuming rule
```

---

## 3. Exhaustive inventory: whitelist and dual-producer paths

### 3.1 Exact code map (current tree `854644e3`)

| Path | Location | Role today | State after 3.2f |
|---|---|---|---|
| pipeline stage | `graph_builder.py:128-129` | runs `apply_target_edges`, provides `target_cutover` | replaced by `typed_applicability` (distinct from the dead `typed_bit_layout`); no whitelist |
| `is_target_edge` | `cutover_contract.py:287-304` | class-shape gate | deleted |
| `_target_candidate` | `:135-150` | continuous/direct/non-port/BIT-BUS/descending/writable | deleted; applicability moves to compiler |
| `_plan_is_target` | `:85-91` | no literal/repeat/fill and BIT/BUS only | deleted |
| `_zero_extension_parity` | `:118-132` | class-2 zero-fill policy | deleted; compiler plan owns it |
| `_signed_extension_parity` | `:100-115` | class-2 signed-fill policy | deleted |
| `_constant_target_candidate` | `:258-276` | continuous/unconditional/non-port literal/repeat | deleted |
| `_destination_layout_ready` | `:244-255` | class-3 element-only refusal | **deleted only after** the refusal is inside `_compile_edge` before literal/repeat dispatch (P1-1) |
| `_literal_plan_parity` / `_repeat_plan_parity` | `:178-241` | class-3 double-direction parity | deleted |
| `apply_target_edges` | `:386-391` | typed apply over whitelisted edges | replaced by an all-applicable apply |
| `target_diff` / `_edge_diff` / `_legacy_sources` / `_source_kind` | `:307-383` | test-only legacy parity harness | delete or rewrite as `typed_diff`; not production |
| literal/repeat dispatch order | `endpoint_compiler.py:267-277` | LiteralRef/RepeatRef before precision/endpoint gate | element-only refusal added before dispatch; then the rest of the order may stay |
| legacy group skip | `bit_expansion.py:18, :136-145` | skips a group when `all(is_target_edge)` | expansion-level dedupe (§2.2); no class whitelist |
| `_add_driver` typed filter | `bit_expansion.py:105-134` | filters typed-marker edges out of `same_identity`, then may add a plain duplicate | must return on a matching typed marker and be branch-aware (P1-4) |
| legacy slice expansion | `bit_expansion.py:23-270` | produces bit edges for non-typed slices | remains for non-applicable classes until 3.2g (scoped) |
| bus↔bus bit bridges | `bit_expansion.py:313-433` | CONNECTION bit bridges | unchanged (CONNECTION-only) |
| synthetic bit bridges | `bit_expansion.py:638-802` | equal-width DRIVER/CONNECTION bridges | unchanged; must agree with applicability |
| typed apply | `endpoint_compiler.py:384-425` | creates typed bit nodes/edges | becomes the only DRIVER bit producer for applicable edges |
| typed dedupe | `endpoint_compiler.py:361-381` | `_record_existing_typed` returns True for any typed edge | must be branch/assignment-identity aware (I8) |
| whole-multidim refusal | `endpoint_compiler.py:258-264` | explicit `[]` | single refusal source; delete duplicate copies |
| endpoint binding | `endpoint_binding.py:38-90` | precision/coarse decision | unchanged; consumed by applicability |
| binder | `semantic/endpoint_binder.py:31-56` | sole endpoint writer at build end (`graph_builder.py:249`) | unchanged |
| dead typed pass | `builder/passes/typed_bit_layout.py:1-6, 173-174` | not wired into the pipeline | leave explicitly dead; **do not reuse the name** (P2-3) |
| query fallback | `query/endpoint_fallback.py:12, 21-37` | read-only `compile_graph` consumer | P215.4 boundary; measure delta, do not redesign |
| query typed_parent consumers | `query/bit_drivers.py:22,109,229`; `query/signal_traversal.py:18,705`; `query/verification.py:16`; `query/expr_bit_mapping.py:7,18`; `cli/core/semantic/trace_common.py:17-29,502-509`; `cli/core/semantic/trace.py:518` | consume typed markers/children/stats | measure delta; no false verified/inflated driver_count (P2-1) |
| class-1/2/3 tests | `test_p215_3_2b/c/d` | assert per-class boundaries incl. port/always/ascending legacy | adapt only rows deliberately superseded; enumerate |
| P214 harness | `test_p214_0/1/3/4`, `test_p215_3_3_layout_authority.py` | import `is_target_edge` / `apply_target_edges` | rewrite to the new applicability/stage |
| stage-order baseline | `tools/graph_fingerprint_baseline.json:6-28`; `test_p204_7_1_fingerprint.py:15` | 22 stages incl. `target_cutover` | update deliberately (21 if removed, 22 if renamed `typed_applicability`) |

### 3.2 Class ownership map (P215.3.2b/c/d/e)

| Class | Definition | Layout owner | Current bit producer | Dual? | 3.2f disposition |
|---|---|---|---|---|---|
| 1 | continuous, direct, non-port, equal-width BUS (incl. packed struct/union whole copy) | P215.3.2b + P215.3.3a-d | typed `apply_target_edges` only | no (legacy emits 0) | typed; whitelist deleted |
| 2 | whole-BUS truncation / zero extension / signed extension | P215.3.2c | typed only | no | typed; fill parity predicate deleted |
| 3 | continuous non-port literal/replication | P215.3.2d | typed only (class-3 children) | no for the accepted shape; explicit-range always edges are a separate coarse driver (C-243) | typed; literal/repeat parity predicates deleted; element-only refusal moves into the compiler |
| 4a | always direct copy (whole/selected/unconditional) | P215.3.2e | legacy (target_cutover is continuous-only) | no, but untyped | typed takeover (Option A) |
| 4b | conditional always_comb / always_ff / if / case branch | P215.3.2e | legacy | no | typed takeover, branch-aware, condition/chain preserved |
| 4c | function return / call-assignment destination | P215.3.2e | legacy + binder refresh | no | typed where semantic endpoints exist |
| 4d | struct member copy | P215.3.2e + struct_layout | struct pass + class-1 whole copy | separate destinations, not the same edge | typed whole; member pass remains structural |
| 4e | task formal/output | **not modeled** (P215.3.2e residual) | legacy/unknown | N/A | explicit residual; **not claimed owned** |
| non-applicable | CONNECTION bridges, COARSE concat/arithmetic, dynamic, unpacked, no resolved driver, whole-multidim, element-only, negative/unary, explicit cast, parameterized repeat | various | legacy | possible if a plan leaks | explicit refusal; remain legacy until 3.2g (scoped) |

### 3.3 Which paths are active and which are dead today

```text
Active production:
  graph_builder.target_cutover -> apply_target_edges -> apply_endpoint_edge
  bit_expansion.expand_slice_bit_nodes (legacy DRIVER bit producer)
  synthesize_missing_bit_bridges (equal-width DRIVER/CONNECTION bridge)
  struct_layout / always_extractor / function_extractor (coarse + layout)
  endpoint_binder (sole endpoint writer)
  endpoint_fallback (read-only query fallback)
  query/bit_drivers, signal_traversal, verification, expr_bit_mapping,
  cli/core/semantic/trace_common, trace.py (typed_parent/typed-child consumers)

Dead or test-only:
  typed_bit_layout.layout_resolved_edges — not wired (docstring says no stage)
  endpoint_compiler.apply_endpoint_graph — no production caller
  endpoint_compiler.compile_graph — only query fallback + tests
  endpoint_compiler.shadow_diff — tests only
  cutover_contract.target_diff / _edge_diff / _legacy_sources / _source_kind —
    tests only
  extract_port_width / extract_port_signed — no product consumer (P215.3.3d
    registered deletion/deprecation for P215.3.2f; this card keeps it a
    separate sub-item unless the re-review folds it in)
```

### 3.4 Boundary map: 3.2f vs 3.2g vs P215.4/P215.5 (P1-5 corrected)

```text
P215.3.2f (this item)
  delete target_cutover stage / is_target_edge class whitelist
  one applicability source; typed producer materializes every applicable edge
  legacy producer still exists but is deduped at expansion level; prove legacy
  emits 0 for every applicable edge (F-LEGACY-ZERO)
  do NOT claim the legacy body is dead for non-applicable classes
  do NOT remove query fallback
  do NOT bump snapshot to 2.0

P215.3.2g (next, re-scoped)
  Option G1: delete the legacy path/skip for the classes taken over in 3.2f
             (class 1-4 applicable shapes) only.
  Option G2: keep the legacy producer for retained non-applicable shapes, but
             add an executable census proving it emits zero edges for every
             such shape before any deletion claim.
  The card requires one of G1/G2 and an explicit ownership assignment for the
  remaining non-applicable legacy producer (P215.4/P215.5 or a new item).
  bump snapshot/cache per the final producer contract (P215.5 may take v2).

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
  cutover_contract.is_target_edge and every class-shape helper in §3.1
  cutover_contract.apply_target_edges' whitelist comprehension
  bit_expansion's `from .cutover_contract import is_target_edge`
  the `target_cutover` stage name (replace with `typed_applicability`; §10 Q2)
  target_diff as production acceptance (P215.1 §8); keep a renamed read-only
  `typed_diff` only if a regression still needs it
  `_destination_layout_ready` **only after** the element-only refusal is in
  `_compile_edge` and F-PLAN-REFUSED is green

Replace
  the stage body with an all-applicable typed apply whose predicate is
  `compile_edge` non-empty (including the element-only refusal) + endpoint
  completeness (one source)
  the legacy group-level skip with expansion-level dedupe (§2.2): match typed
  markers per (src_bit,dst_bit) and parent/branch identity; skip a group only
  when every legacy bit identity is already typed

Retain
  bit_expansion for non-applicable/COARSE edges until 3.2g (scoped)
  endpoint binder, port layout, class-3 provenance/multiplicity, query fallback
  snapshot 1.0 and all P215.3.2e markers
```

### 4.2 How to prove all classes are owned before removal

```text
P1  Class census (executable, not prose). For scope_contract, golden_mini,
    scheduler_minimal, generate forms and the class fixtures, classify every
    DRIVER edge/branch into exactly one row of the §2.1 decision table,
    including a `plan non-empty but contract-refused` category (expected zero
    after the P1-1 fix; any non-zero row fails). Assert:
      - every edge/branch has exactly one classification;
      - every applicable edge/branch is materialized by the typed producer;
      - no applicable bit identity is expanded by the legacy producer;
      - every non-applicable edge is explicitly listed with a reason.
P2  Class 1-3 non-tautology: build with the typed stage disabled; assert the
    legacy graph is the pre-change baseline; build with the typed stage; assert
    the typed delta is exactly the class matrix rows (existing P214 harness
    pattern, `test_p214_0_target_diff.py:26-30`).
P3  Class 4 layout non-tautology: the P215.3.2e E-*/F-*/A-*/S-*/C-* rows prove
    layout; 3.2f adds the bit-production ownership rows for unconditional and
    conditional always/if/case. Task formal remains explicitly not modeled
    (F-NONAPP-TASKFORMAL).
P4  Element-only proof: for `orphan_23.data_out[k]` and the F-NONAPP-ELEMENT
    fixtures, assert `compile_edge(...) in (None, [])` directly; assert no
    typed child and no fabricated element bit.
P5  Mixed group: same (src,dst) with one applicable and one non-applicable
    driver; assert exactly one producer per bit identity and the expected edge
    count (F-MIXED-GROUP; §5).
P6  Conditional branches: N branches to one destination; assert N typed
    children with distinct conditions/chains, no collapse, and stats
    (driver_count=N, multi_driver=true, conflict per C-243).
P7  Query delta: run the typed_parent consumers in §3.1 over the class +
    conditional fixtures; assert no false `verified` and no inflated
    `driver_count`/`driver_conflict`.
P8  Legacy-zero: on canonical + scope + generate shapes, the legacy producer
    adds zero DRIVER bit edges for every applicable edge. This is the
    precondition for the scoped 3.2g deletion.
P9  Remove the whitelist only after P1-P8 pass on the frozen tree.
```

### 4.3 Rollback, regression controls, no premature deletion

```text
R1  Land the applicability authority + expansion-level dedupe first, with the
    old whitelist still present behind a temporary internal switch only if the
    design re-review requires a bisectable step. The switch is removed before
    closure; no env/snapshot switch survives.
R2  Keep a frozen pre-change graph baseline for class 1-3 so a regression is a
    diff, not a judgement.
R3  Do not delete the legacy producer for non-applicable classes until the
    scoped G1/G2 census is green; otherwise 3.2g is premature.
R4  Any graph delta must be enumerated edge-class by edge-class and reflected
    in the fingerprint/baseline update; do not bless an unexplained diff.
R5  Option B is not a rollback path: it is a PLAN re-scope that fails the item
    (P215.1 §4). If the delta is rejected, stop and re-scope, do not silently
    keep the whitelist.
```

---

## 5. Variant matrix (executable fixture ideas)

| ID | RTL shape | Before 3.2f | Expected after 3.2f | Control |
|---|---|---|---|---|
| F-CENSUS | all corpora | no single classification | every DRIVER edge/branch classified; zero unclassified; zero "plan non-empty but contract-refused" | reviewer probe 150/176/203 mostly ports/always; enumerate |
| F-PLAN-REFUSED | element-only literal/repeat destination | `compile_edge` 8 COARSE mappings; `is_target_edge` false | **`compile_edge == []/None`**; no typed bits; legacy remains | `orphan_23.data_out[k]` fixture; direct assertion (P1-1) |
| F-CLASS1 | `logic [7:0] a,b; assign b=a;` | 8 typed bits, whitelist true | same graph; no whitelist symbol | legacy build emits 0; assert typed set identical |
| F-CLASS2 | `[3:0] a -> [7:0] b` zero/signed, `[7:0]->[3:0]` trunc | typed fill/trunc bits | same graph; fill parity no longer re-tested in cutover | plan from compiler; wrong fill rejected |
| F-CLASS3 | `assign d = 8'hAB; assign r = {2{a}};` | typed literal/repeat bits + markers | same graph/markers | negative/cast/param/element rows stay non-applicable |
| F-CLASS4A | `always_comb b = a;` | 0 bits (non-continuous) | typed 8 bits | legacy disabled build; assert no double |
| F-ALWAYS-COND | `always_comb if (c) q = a; else q = b;` (same width) | 2 conditional coarse edges, 0 bits | 2×N typed children, each with its condition/chain; no collapse | branch count and stats; negative: one branch missing fails |
| F-CASE-MULTIBRANCH | `always_comb case (sel) ... q = a; q = b; q = c; endcase` | N conditional coarse edges, 0 bits | N typed branch groups, multiplicity preserved; `driver_count=N`, `multi_driver=true`, conflict per C-243 | assert no any-typed-edge collapse (I8/F10) |
| F-CLASS4F | function return direct copy | legacy/unknown | typed where endpoints exist; no `(1,0)` guess | function-in-generate + task-formal explicit |
| F-PORT-DRV | `module top(input [7:0] a, output [7:0] y); assign y=a;` | 0 typed bits (port excluded) | typed bits (Option A) | CONNECTION bridge stays coarse |
| F-ASC-DRV | `logic [0:3] a; logic [0:3] y; assign y=a;` | 0 typed bits | typed LSB-first bits, identity matches Verilator/legacy orientation | mismatch is a failure |
| F-CONN-COARSE | port/instance CONNECTION bus | coarse, no bits | unchanged | `compile_edge` returns None (DRIVER-only) |
| F-NONAPP-MULTIDIM | `logic [1:0][7:0] p; assign p=a;` | refused | refused; no bits from either producer | duplicate guard convergence |
| F-NONAPP-DYNAMIC | `q[idx] = a;` | COARSE, no bits | unchanged | precision COARSE and no plan |
| F-NONAPP-UNSUPPORTED | function summary / missing driver | unsupported/unknown | unchanged | no endpoints, no plan |
| F-NONAPP-CONCAT | `assign y[7:4] = {a,b};` | COARSE legacy | no typed plan; legacy unchanged until scoped 3.2g | no invented plan |
| F-NONAPP-NEG/CAST/PARAMREP | `-4'sd1`, `$signed({2{a}})`, `{N{p}}` | non-target | unchanged | no typed bits |
| F-NONAPP-ELEMENT | `assign y = p[0];` / `{2{a[1]}}` | coarse/refused | unchanged; direct `compile_edge` refusal for literal/repeat | no fabricated bit identity |
| F-NONAPP-TASKFORMAL | task formal/output node | not modeled | explicitly unknown; not claimed owned | no node/width guess |
| F-MIXED-GROUP | same (src,dst), one applicable + one non-applicable driver | group `all()` can expand both; `_add_driver` may add a duplicate beside a typed marker | exactly one producer per bit identity; expected legacy edge count = the non-applicable bit identities only; typed edge count = applicable identities | assert counts, not just "no error" (P1-4) |
| F-IDEMPOTENT | apply twice | 0 new second time | 0 new; marker stable | serialized round-trip |
| F-STAGE-ORDER | pipeline | 22 stages with `target_cutover` | 21 (removed) or 22 (renamed `typed_applicability`) | graph_sha/query_sha comparison |
| F-LEGACY-ZERO | canonical/scope/generate | legacy produces for non-target | 0 legacy bits for every applicable edge | instrumented legacy counter |
| F-QUERY-DELTA | class/conditional fixtures through `trace`/`verify` | pre-change stats | no false verified, no inflated driver_count/conflict | P2-1 consumers |
| F-GPGPU-SMOKE | pinned GPGPU corpus | cta/ev smoke | cta/ev unchanged; classify new typed edges | targeted, not full canonical (P2-4) |
| N-1 | port refusal implemented at a call site | — | fails "single applicability source" assertion | code inventory test/grep |
| N-2 | whole-multidim expanded by bridge after compiler refusal | — | fails | graph edge audit |
| N-3 | `(1,0)` used to make an edge applicable | — | fails | explicit-unknown row |
| N-5 | stale 1.0 snapshot presented as fresh | — | claim unknown or loader policy | §6 marker/stale rule |
| N-6 | element-only plan non-empty | — | fails | direct `compile_edge` assertion |

All new tests that claim a changed row must fail on the pre-change tree. Do not
skip/xfail. Adapt existing rows only where this card explicitly supersedes the
P214 staging contract (port/always/ascending/conditional) and list each
adaptation in the implementation record.

---

## 6. Cache, snapshot, build-identity and query impacts

```text
Graph shape (Option A mandatory)
  Port DRIVER, always/function/struct direct copies (unconditional and
  conditional) and ascending direct copies gain typed bit nodes/edges. This is
  a deliberate graph delta by construction. Probe evidence (review report):
  150/176/203 plan-non-empty non-target edges; golden_mini 120 conditional
  always edges (21 non-port) and 4 element-only literal destinations. After the
  P1-1 fix the element-only rows return `[]`; the port/always/conditional rows
  become typed.

Cache
  CACHE_VERSION 5.19 -> 5.20 and GRAPH_SEMANTICS_VERSION 76 -> 77 is
  **mandatory** (`cache/ast_cache.py:64`, `cache/build_identity.py:15`).
  Measurement enumerates the delta; it does not decide whether to bump.

Snapshot (P2-2 decision)
  SNAPSHOT_VERSION stays 1.0 (`snapshot_manager.py:31`). Add an additive 1.0
  payload marker `typed_applicability_authority = "p215.3.2f-v1"` and a
  consuming rule in the claim/load path: missing/unknown/future marker means
  the pre-3.2f applicability is legacy and a typed bit/claim on that snapshot
  is explicit unknown (or the loader refuses/upgrades). Do not embed an inert
  marker. P215.5 still owns snapshot v2, payload normalization and re-save.

Fingerprint / stage
  `tools/graph_fingerprint_baseline.json:6-28` and
  `test_p204_7_1_fingerprint.py:15` carry the stage list (22). Update the stage
  entry deliberately to `typed_applicability` (keep 22) or remove it (21).
  Recapture only the affected graph baselines with a per-field delta; graph_sha
  and query_sha are expected to change under Option A.

Query consumers (P2-1)
  Option A changes the typed-child population seen by `query/bit_drivers.py`,
  `query/signal_traversal.py`, `query/verification.py`,
  `query/expr_bit_mapping.py`, `cli/core/semantic/trace_common.py` and
  `cli/core/semantic/trace.py`. 3.2f must measure `driver_count`,
  `multi_driver`, `driver_conflict`, resolution and claim status on the class +
  conditional fixtures and the three corpora; P215.4 owns any redesign. No
  false `verified` or inflated count is acceptable.
```

---

## 7. Test plan (required stage gate)

```text
New: sim/tests/unit/test_p215_3_2f_cutover_deletion.py
  F-CENSUS / F-PLAN-REFUSED / F-CLASS1 / F-CLASS2 / F-CLASS3 / F-CLASS4A /
  F-CLASS4F / F-ALWAYS-COND / F-CASE-MULTIBRANCH / F-PORT-DRV / F-ALWAYS-DRV /
  F-ASC-DRV / F-CONN-COARSE / F-NONAPP-* / F-MIXED-GROUP / F-IDEMPOTENT /
  F-STAGE-ORDER / F-LEGACY-ZERO / F-QUERY-DELTA / N-1..N-3, N-6.

Adapt:
  test_p214_0/1/3/4 (is_target_edge/apply_target_edges imports)
  test_p215_3_2b (port/always rows only)
  test_p215_3_2c (port/always rows only)
  test_p215_3_2d (port/always/ascending rows only; keep negative/cast/param/
                  element boundaries; element-only now also asserts compile
                  refusal)
  test_p215_2_6_parity (is_target_edge import; port-involved struct rows)
  test_p215_3_3_layout_authority (apply_target_edges monkeypatch)
  test_p204_7_1_fingerprint / graph baseline stage list
  any P204.7.4 bit-expansion test that asserts the legacy skip

Run:
  new 3.2f tests
  P215.3.2b/c/d, P215.3.3a/b/c/d, P215.3.2e, P215.4a/4b, P215.2.6
  P214.0/1/3/4
  query/claim fixtures for the §3.1 consumers
  targeted GPGPU smoke (cta/ev unchanged; classify new typed edges) (P2-4)
  static no-pytest gate, check_docs --strict, svq-plan check, svq-ledger check
  check_graph_fingerprint --check
Full canonical: deferred to P215.6 per the scheduler instruction.
```

---

## 8. Closure criteria

```text
C1  `is_target_edge`, the class-shape helpers in §3.1, the `bit_expansion`
    import, and `_destination_layout_ready` are deleted (grep proves zero source
    references); the element-only refusal lives in `_compile_edge`.
C2  One applicability authority; no call-site port/always/ascending/multidim
    special case; no duplicate whole-multidim guard; no duplicate element-only
    refusal.
C3  F-CENSUS proves every DRIVER edge/branch has exactly one classification and
    one producer, including "plan non-empty but contract-refused" = 0;
    F-MIXED-GROUP proves expansion-level per-identity correctness and expected
    edge count.
C4  Class 1-4 each have an executable ownership regression; conditional
    always/if/case rows prove condition/chain/branch multiplicity; task-formal
    is explicitly registered as a residual, not claimed.
C5  F-LEGACY-ZERO is green for every applicable edge; 3.2g is scoped to G1/G2
    (§3.4) and does not claim the non-applicable legacy body is dead.
C6  Cache 5.20/77 is applied; fingerprint/stage baseline is updated with a
    per-field delta; snapshot 1.0 has the additive marker + consuming stale rule
    (or an explicit loader refusal); no inert marker.
C7  Required targeted tests + static gates + targeted GPGPU smoke pass; full
    canonical deferred to P215.6.
C8  Independent design re-review, WIP review and frozen-tree closure review have
    no open P0/P1.
C9  No PLAN/CURRENT_TODO/CLAIMS/INDEX edit is made by this design card; the
    scheduler performs bookkeeping at closure.
C10 Query delta measured on the §3.1 consumers: no false verified, no inflated
    driver_count/multi_driver/driver_conflict, no lost branch/override.
```

---

## 9. Residual ownership and blockers

```text
Are all classes truly owned under the 4-class + compilable-edge boundary?
  YES for the scoped boundary: class 1-3 are typed-owned, class 4a-4d
  (always/function/struct/class-property layout and applicable direct copies)
  are layout-owned and, under Option A, typed-owned for compilable edges.
  NO for an absolute "every DRIVER edge is typed" claim: the residuals below
  are real and must not be hidden.

Residuals (with ownership)
  R1  task-formal/output nodes not modeled (P215.3.2e residual). Owner: P215.4
      for query/unknown semantics; 3.2g must not delete a producer it still
      needs. Not claimed owned by 3.2f.
  R2  conservative no-resolved_driver policy. Owner: P215.4/P215.5. Edges stay
      missing_driver/legacy; 3.2f does not type them.
  R3  whole-multidim, dynamic, unsupported, element-only, negative/unary,
      explicit cast, parameterized repeat, concat/arithmetic. Owner: P215.3.2g
      (G1/G2 scoped deletion/census) + P215.4 (query unknown).
  R4  CONNECTION bridges stay coarse (P215.1 §5). Owner: P215.4/P215.5 for
      query; never a DRIVER bit producer.
  R5  conditional branch multiplicity and stats: 3.2f owns the graph/typed
      children; P215.4 owns broader stats/query semantics.
  R6  3.3a-d leftovers registered for 3.2f: `extract_port_width` deletion,
      module-definition shadow-node cleanup, `_instance_port_metadata` census,
      `(1,0)` provenance cleanup, trailing-parser scanner visibility,
      `_iter_children` silent-shrink root traversal, C-133 instance-array/
      generate namespace. Owner: split to 3.2g unless the re-review requires
      one for the applicability proof (§10 Q7).
  R7  pre-3.2f 1.0 snapshots: §6 additive marker + consuming stale rule; P215.5
      owns v2/re-save.

Blockers / cautions
  B1  Absolute ownership claim is blocked by R1-R4. 3.2f closes only the
      4-class + compilable-edge boundary and says so.
  B2  Option A is contract-mandated; Option B is a PLAN re-scope (not a valid
      variant). If Option B is chosen, C1/C2 and the item are not met.
  B3  The current `all(is_target_edge(...))` group skip and the any-typed-edge
      `_record_existing_typed` shortcut are unsafe for mixed/conditional
      groups; both must be fixed before the whitelist is deleted.
  B4  The element-only refusal must be inside `_compile_edge` before
      literal/repeat dispatch; otherwise the "plan non-empty" applicability is
      false and fabricates element bits (P1-1).
  B5  3.2g cannot claim the legacy body is dead while R1-R4 remain; use G1/G2
      and assign the remainder.
```

---

## 10. Open questions and readiness

```text
Q1  Scope: **A is decided**. Delete the class-shape whitelist and apply the
    typed producer to every compilable DRIVER edge (port/always/conditional/
    ascending included). Option B is only a PLAN re-scope that fails P215.1 §4
    and C1/C2; it is not an alternative in this card.
Q2  Stage identity: remove the stage (21) or rename to `typed_applicability`
    (22). Do **not** reuse `typed_bit_layout` (dead module). Recommend
    `typed_applicability` (22) and update the fingerprint stage list; 3.2g
    removes the legacy skip.
Q3  Skip record: durable branch-aware marker **plus** expansion-level dedupe
    (`_add_driver` match or whole-group all-identities-typed skip). A
    per-driver marker alone is insufficient because the legacy loop is
    group-based.
Q4  Port DRIVER semantics: confirm P215.1 §5 = port DRIVER typed, port
    CONNECTION coarse (code supports this).
Q5  Ascending orientation: prove the typed LSB-first mapping equals the
    semantic declaration order on `[0:3]` source/destination with a Verilator
    or hand-computed matrix before enabling it.
Q6  Cache/snapshot: 5.20/77 is mandatory under A; snapshot 1.0 with the
    additive marker + consuming stale rule (or explicit loader refusal).
Q7  Fold or split the 3.3a-d leftovers (R6). Recommend split to 3.2g unless the
    re-review requires one for the applicability proof.
```

**Readiness**: r2 is ready for an independent **design re-review**. Implementation
remains blocked until the re-review closes P1-1..P1-5 (and confirms the P2
dispositions). The scoped ownership statement is the 4-class + compilable-edge
boundary, not “every DRIVER edge is typed”; the absolute claim is blocked by the
task-formal, no-resolved-driver and non-applicable residuals and must stay
registered.

## 11. P215.3.2f final closure

```text
status:          CLOSED as a PLAN item
target HEAD:     f4859329
required gate:  /tmp/gate_p215_3_2f_required2.log sha256 706fdad8…
                 337 required tests passed; static no-pytest gate all pass
                 fingerprint 02d725af5728; cache 5.21/graph 78/snapshot 1.0
                 snapshot marker typed_applicability_authority=p215.3.2f-v2
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=2 at f4859329;
                 docs/validation/reviews/2026-12-17_f4859329_closure.md
                 sha256 36a22c68…
tree binding:    4233a5c7..f4859329 code/test/tool 9913b787…, full a0ea1e72…
C-251:           verified
residual:        four graph baseline recaptures include additive typed edges
                 plus enumerated metadata corrections (8 DRIVER condition/
                 assign-type corrections, 40 CONNECTION assign_type
                 normalizations); optional census carried>0 assertion;
                 GPGPU smoke/full canonical deferred P215.6; P215.3.2g legacy
                 bit_expansion producer deletion; P215.4 query provenance;
                 P215.5 snapshot v2
final addendum:  READY WITH CAVEATS P0=0/P1=0/P2=2 (docs wording); docs-only;
                 docs/validation/reviews/2026-12-17_d0a53437_final_addendum.md
next:            PLAN current item P215.3.2g; P215.4/P215.5/P215.6 follow
```
