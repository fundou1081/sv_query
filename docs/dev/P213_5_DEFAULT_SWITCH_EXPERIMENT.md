# P213.5 — default-switch experiment record

Date: 2026-12-12
Status: producer-readiness evidence; default switch not started
Parent: [GRAPH_ENDPOINT_ARCHITECTURE.md](GRAPH_ENDPOINT_ARCHITECTURE.md)

## 1. Attempt A — enable the P213.2 producer only

Command:

```bash
SVQ_TYPED_DRIVER=1 python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
```

Result (first run):

```text
75 failed / 3840 pass / 4 xfail / 126 deselected
```

Failure clusters: type extraction (43), struct layout (12+11+2), semantics
(3), fingerprint (1), plus a few isolated tests. The common root cause was not
endpoint semantics: graph build aborted when `resolve_expr` met a
`TypeAliasType` / packed struct / union. `_type_layout` assumed
`getBitVectorRange()` existed whenever `hasFixedRange` was true. `TypeAliasType`
exposes the real range through `canonicalType`/`targetType.type`, while packed
struct/union expose `bitWidth` only, so the first fix flattened aliases; the
final code follows the alias target first. Any exception aborted the whole build, so the
test helpers returned `None` / empty graphs.

## 2. Fix — type layout fallback

`src/sv_query/trace/core/semantic/scope_resolver.py`:

```text
TypeAliasType -> recurse canonicalType / targetType.type (real declared range)
packed struct/union -> bitWidth -> (0,0) for width 1, else (width-1, 0)
zero/negative width -> explicit unknown (None)
```

This fixes the build abort without silently flattening noncanonical aliases
(`[15:8]`, `[0:7]`). `exprs_drivers.extract_data_width` now calls the same
`type_layout` helper (the duplicate alias `bitWidth` fallback is removed).
Regression tests: `test_flag_on_builds_type_alias_fixture` (no abort) plus
alias `[15:8]` / `[0:7]` / nested-alias / zero-width layout table tests.

## 3. Attempt B — producer flag-on full suite

```text
3919 pass / 1 failed / 4 xfail / 126 deselected / 35 subtests
```

The only failure is `test_real_baseline_is_current` (`query_sha`): enabling the
producer adds endpoint fields to serialized graphs, so the fingerprint baseline
must be migrated intentionally. There are no semantic/query behavior failures.

Interpretation:

```text
P213.2 producer is functionally safe to enable
but default enablement is a payload/fingerprint/snapshot migration,
and the graph still uses the legacy bit expansion until P213.5.2/3
```

## 4. Remaining P213.5 work

```text
P213.5.2  make the producer default; migrate graph fingerprint /
          snapshot surface / capability docs once
P213.5.3  switch graph bit expansion to the endpoint compiler, delete
          bit_expansion string inference, one-time golden refresh
P213.5.4  independent review + full gate
```

Do not update the fingerprint baseline before the default producer decision:
a flag-on baseline would make the default gate depend on an env var.


## 5. P213.5.2 — default-on producer

The producer gate was removed; `SVQ_TYPED_DRIVER` is a legacy no-op. Before the baseline migration the default suite was 3919 pass / 1
expected fingerprint failure / 4 xfail; after the one-time migration it is
3920 pass / 0 fail / 4 xfail. The graph
fingerprint baseline was migrated once: `graph_sha` changed, `query_sha` and
`stage_order` did not. `CACHE_VERSION` was bumped 3.5 -> 3.6 so warm caches
without typed endpoints are not reused. Graph bit expansion and query default
behavior are still legacy.

## 6. P213.5.3 attempt — wire typed layout after legacy (rejected)

Experiment: register `typed_bit_layout.layout_resolved_edges` as a graph-builder
stage after `bit_bridge_synth`, leaving legacy expansion in place.

Result:

```text
19 failed / 3901 pass / 4 xfail / 126 deselected
```

Notable failures:

```text
signedness: bit y[2] got both 1'b0 and 1'b1 (typed extension added beside legacy)
bit_select_truth: unexpected per-bit nodes
struct layout idempotency: 42 -> 58 edges after rebuild
mutation faults / suggestions / advanced grammar / boundary / graph diff
5 graph_baseline goldens; stage_order/line_budget/fingerprint bookkeeping
```

Conclusion: the typed layout pass is not a drop-in replacement yet. Adding it
after legacy duplicates/conflicts with existing expansion; a real switch must
replace the legacy slice stage, and must first reach bit-exact parity for
signed/zero extension, constants, struct members and always-block edges. The stage was reverted; P213.5.3 is abandoned in favour of
[P214_VERTICAL_CUTOVER.md](P214_VERTICAL_CUTOVER.md).

Prerequisites before the next attempt:

```text
1. compile from endpoints (not ResolvedDriver-only) and replace slice expansion
2. parity for sign/zero extension + constants + struct/always edges
3. stage_order / line budget / graph goldens migrated once
4. full gate green, independent review
```
