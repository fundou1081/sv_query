# P215.2 — unified expression-to-endpoint producer (ADR)

Date: 2026-12-13
Status: ADR accepted; implementation starts P215.2.2
Profile: [arch_update](loop_profiles/arch_update.md)
Parent: [P215_ROOT_TYPED_REPLACEMENT.md](P215_ROOT_TYPED_REPLACEMENT.md)

## 1. Decision

Replace the assign-only endpoint helper and all shape-specific attach paths
with **one endpoint producer**:

```text
semantic expression -> ResolvedDriver -> EndpointBinder -> edge endpoints
```

No extractor writes `src_end`/`dst_end`/`precision` directly. No special
literal/replication attach. No edge-shape whitelist.

## 2. Current producers (baseline)

```text
assign_extractor._attach_driver_contract
  - ResolvedDriver on assign edges
  - signal endpoints
  - _attach_special_endpoint for LiteralRef/RepeatRef
  - dynamic element edge source rewrite
always_extractor
  - builds canonical LHS/RHS edges but no ResolvedDriver/endpoints
function_extractor
  - argument/return summary edges with no endpoints
struct_layout / ports / concat
  - graph edges without a shared endpoint path
```

Consequences:

```text
one semantic (scope/type/layout) is split across multiple producers
none endpoint -> legacy fallback in query
P214 target predicate exists because only assign edges are typed
```

## 3. Target contract

### 3.1 ResolvedDriver on every DRIVER edge

Every data DRIVER edge must carry `ResolvedDriver` with:

```text
dst
refs (0..n DriverRef)
constants (0..n normalized literal texts)
condition/source_text
direct_copy
segments (if any)
```

If an extractor cannot construct a driver, it must attach an explicit
unsupported/unknown driver marker; it must not leave the edge silently
untyped.

### 3.2 EndpointBinder is the only writer

```python
class EndpointBinder:
    def bind(self, edge, driver) -> bool:
        ...
```

Rules:

```text
- bind dst from the driver dst ref (single-ref rule)
- bind src from the single source ref
- literal/replication endpoints come from driver.constants/segments,
  not from edge.src text mutation
- None only when the semantic type is explicitly unknown
- COARSE for literal/repeat/unpacked/dynamic/bridge
- never parse node ids
```

### 3.3 One graph-finalization pass

```text
extractors: attach ResolvedDriver
builder:    EndpointBinder.bind_graph(graph)
```

Pass ordering:

```text
after all DRIVER edges exist (including always/function/struct)
before endpoint compiler / bit expansion
```

The pass is idempotent and reports counts:

```text
bound / explicit_unknown / missing_driver
```

`missing_driver` is a hard build error in tests (not silent).

## 4. Migration steps

```text
P215.2.1  ADR + acceptance matrix (this document)                     done
P215.2.2  always/function extraction attaches ResolvedDriver             done (reviewed)
P215.2.3  add EndpointBinder.bind_graph; assign stops writing endpoints       done (reviewed)
P215.2.4  remove dead endpoint writers; assign keeps ResolvedDriver only
          (edge-source rewrite deferred as P2)
P215.2.5  struct/port/concat drivers get ResolvedDriver or explicit
          unsupported marker
P215.2.6  parity tests: every DRIVER edge bound; no None except documented
          unknown; scope 19/19 + GPGPU smoke + full gate
```

P215.3 then deletes `target_cutover`/`is_target_edge`/legacy producer; the
binder is already the only endpoint writer.

## 5. Feasibility evidence required before P215.2.3

```text
A. assign-only graphs: binder output equals current endpoints
B. always-comb/ff direct copy: binder produces BUS/BIT endpoints
C. generate always: binder uses scoped ids, no m.loc
D. function summary/return: binder marks COARSE or explicit unsupported
E. dynamic unpacked element: binder uses mem[i], not mem
F. struct/port: either bound or explicit unsupported, no silent None
```

## 6. Acceptance

```text
[ ] no extractor writes edge.src_end/dst_end/precision
[ ] EndpointBinder is the sole writer; one implementation
[ ] every DRIVER edge has endpoints or explicit unknown
[ ] no _attach_special_endpoint
[ ] no id parsing in binder
[ ] scope 19/19, GPGPU smoke PASS, full gate green
[ ] P215.3 can delete the target predicate without re-typing edges
```

## 7. Risks

```text
- always ternary produces multiple driver edges per assignment; binder must
  map each edge to the correct branch ref, not just LHS
- function summary edges are coarse; marking them COARSE must not make them
  look bit-precise
- struct/packed member edges may need member-aware endpoints; if unsupported,
  explicit unknown is required
- port/CONNECTION bridges stay coarse by contract; EndpointBinder only binds
  DRIVER edges
- dynamic element edge source rewrite must move into the resolver/binder
  (P215.2.4), not remain in assign_extractor
```

## 8. Non-goals

```text
- no new target/shape whitelist
- no second scope/type resolver
- no golden refresh to hide missing endpoints
- no query fallback removal in this phase (P215.4)
```


## 9. P215.2.2 evidence

```text
always_extractor._attach_always_drivers
function_extractor._attach_function_drivers
test_p215_2_drivers.py: all DRIVER edges in always/function fixtures have driver
graph_sha migrated; query_sha unchanged; cache 4.7
```

## 10. P215.2.2 closure

Review chain: initial NOT READY (multi-branch P1) -> re-audit NOT READY
(same-condition P1) -> READY WITH CAVEATS (shared-source P1 closed) ->
READY WITH CAVEATS (constant P2 closed). No P0/P1.

Remaining P2s are binder inputs, not blockers:

```text
explicit unknown instead of synthetic driver
function COARSE marker/literal constants
ternary/leaf, CLOCK/RESET exclusion, refs/width/select, no-endpoint assertions
```

## 11. P215.2.3 closure

Review chain: initial NOT READY (cache 5.1, dynamic-destination bypass) ->
READY WITH CAVEATS (both P1s closed). No P0/P1.

Binder runs once at the end of edge extraction, before target/bit expansion.
Cache 5.2 invalidates pre-binder graphs. Remaining P2s are P215.2.4 cleanup:
dead assign endpoint writers, stats/unknown policy, function COARSE.

## 12. P215.2.4 closure

Dead assign endpoint writers were deleted; the assign extractor now only
attaches `ResolvedDriver`. `_edge_resolved_ref` (edge-source canonicalization)
is not an endpoint writer and remains tracked for P215.2.5/P215.2.6.

Review: READY WITH CAVEATS, no P0/P1.

## 13. P215.2.5 closure

A final `EndpointBinder(mark_unsupported=True)` runs after all graph stages.
Struct member edges created during `struct_assigns` are therefore bound.
Concat/function/unbindable/dynamic sources carry an explicit marker instead
of silent None. Review: initial NOT READY (silent struct edges) -> READY WITH
CAVEATS (fixed). No P0/P1. Missing driver edges (8 on the scope fixture) are
reserved for P215.2.6 parity.

## 14. P215.2.6 parity closure

Final binder runs after all pipeline stages. Every DRIVER edge has a
disposition: endpoints, explicit unsupported marker, or synthetic
`missing_driver` marker for legacy bit-producer edges. Scope fixture:
77 DRIVER = 57 bound + 20 unsupported (function_summary 9, missing_driver 8,
unresolved_source 2, dynamic_source 1); final stats missing=0, skipped=0.
Struct: 4 bound + 2 binding_unavailable. Dynamic source/destination explicit.
Review: READY WITH CAVEATS, no P0/P1.

## 15. P215.3.1 oracle removal

`SVQ_P214_LEGACY_ORACLE` is gone from production. P214 parity tests now build
an independent legacy baseline by monkeypatching `graph_builder.apply_target_edges`
to 0 and `bit_expansion.is_target_edge` to False. Default graph/query
fingerprint is unchanged (46017e4a). Review: initial NOT READY (tautological
parity) -> READY WITH CAVEATS after true legacy/typed independence. No P0/P1.

P215.3.2 (all-edge EndpointCompiler, delete `target_cutover`/`bit_expansion`)
is staged. A blunt all-edge replacement produced 65 regressions and was
reverted; a class-by-class inventory and plan is in
[P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md).
