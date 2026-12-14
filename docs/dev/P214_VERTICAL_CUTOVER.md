# P214 — vertical-slice legacy cutover

Date: 2026-12-12
Status: **superseded 2026-12-13 by P215 root typed replacement**; this document records the proof phase only
Parent decision: [GRAPH_ENDPOINT_ARCHITECTURE.md](GRAPH_ENDPOINT_ARCHITECTURE.md) §6

## 1. Why P213.5.3 was stopped

P213.1–P213.5.2 delivered a typed endpoint model, a shadow compiler, query
fallback and a default-on producer. Wiring `typed_bit_layout` **after** the
legacy expansion then produced:

```text
19 failed / 3901 pass / 4 xfail
```

with duplicate signed/zero extension bits, extra bit nodes, non-idempotent
struct layout, graph-baseline diffs and bookkeeping failures. The lesson is not
“the compiler is almost right”; it is that **two producers must not write the
same bit graph**. P213.5.3 is abandoned; P214 cuts over one vertical slice at a
time.

## 2. P214.0 target-path contract (first phase)

First slice:

```text
continuous assign
  + direct single **bit/range** reference (whole-bus copy deferred)
  + packed (no dynamic index, unpacked element, struct member, port)
  + equal width, truncation, unsigned zero-extension, or signed extension
```

Out of scope until later P214 phases:

```text
whole-bus copies, literals/constants, replication, always blocks,
ports/instance bridges, struct members, unpacked arrays, dynamic selects,
width extension
```

Harness (tests/tools only, no runtime switch):

```text
legacy graph  = current build (bit_expansion)
typed graph   = endpoints + EndpointCompiler plan, built independently
target diff   = bit-edge set for the target path must be equal
non-target    = graph diff must be zero (nodes+edges outside target path)
```

The legacy graph is an **oracle**, not a runtime data source. No golden is
refreshed in P214.0.

## 3. Phases

```text
P214.0  target-path contract + legacy/typed diff harness (no behavior)
P214.1  EndpointCompiler apply: BitMapping -> bit nodes/edges (single producer)
P214.2  continuous-assign direct-copy cutover: typed only; legacy slice
        expansion disabled for the target path
P214.3  range/bit LHS, ascending ranges, signed/zero extension parity
P214.4  literal/constant/replication producer + compiler parity
P214.5  struct/always/port/array paths parity
P214.6  delete bit_expansion string inference + snapshot v2 + one-time
        golden refresh
P214.7  independent review + full gate
```

Each phase must keep:

```text
target-path diff == 0
non-target graph diff == 0
full canonical gate green
no skip/xfail added to mask legacy behavior
```

## 4. Scope issue is separate

The four existing xfails are scope/name-resolution gaps:

```text
dynamic array element / user-call argument / always_comb generate scope /
always_ff generate scope
```

P214 does not claim to fix them. P211.4e/P211.5–P211.7 remain the scope track.
The issue closure criterion must therefore name both:

```text
bit-layout issue  -> P214
scope issue       -> P211
```

## 5. Non-goals

```text
no full-graph big-bang switch
no typed layout added after legacy expansion
no policy table or shadow-diff policy rows
no golden refresh before a path is the sole producer
```


## 6. P214.0 evidence

```text
module: builder/passes/cutover_contract.py
  is_target_edge: continuous / direct / packed / descending / equal-width
  target_diff: missing_plan / missing_legacy / mismatched / extra_legacy
tests:  sim/tests/unit/test_p214_0_target_diff.py (6)
default graph: no pipeline wiring, no graph mutation
```

The target selector rejects extension fills, literals, replication and
ascending ranges; the diff compares plan mappings only with legacy bits under
the target edge. `target_diff.ok` is the first acceptance gate.


## 7. P214.1 evidence

```text
endpoint_compiler.apply_endpoint_edge(graph, edge)
endpoint_compiler.apply_endpoint_graph(graph, predicate)
cutover_contract.apply_target_edges(graph)
tests: sim/tests/unit/test_p214_1_apply.py (5)
```

Apply creates typed bit nodes (parent/bit_range from BitSpec, no id parsing),
copies condition/condition_chain/assign_type/source_location, skips existing
DRIVER edges, and is idempotent. It is **not** wired into the pipeline.


## 8. P214.2 evidence — target cutover

Graph pipeline:

```text
bit_nodes -> target_cutover (typed apply) -> slice_bits (skips target edges)
```

- `target_cutover` applies `apply_target_edges`; legacy `expand_slice_bit_nodes`
  skips a driver group only when every driver is a target edge.
- Tests build the legacy baseline by monkeypatching `graph_builder.apply_target_edges`
  to return 0 and `bit_expansion.is_target_edge` to return False; P215.3.1
  removed the `SVQ_P214_LEGACY_ORACLE` env switch entirely.
- Target is explicit BIT/range equal-width only; whole-bus/port copies stay
  legacy for P214.3/P214.5.
- `golden_mini` fingerprint: `graph_sha` unchanged, `query_sha` unchanged,
  `stage_order` gained `target_cutover` (22 stages).
- `CACHE_VERSION` is 3.7 (the stage/graph change invalidates 3.6 caches).
- Full gate: 3931 pass / 4 xfail / 126 deselected (P214.2 baseline).


## 9. P214.3.1 evidence — truncation + unsigned zero-extension

- Target now accepts explicit BIT/range assignments when the source is wider
  (truncation), or when an unsigned whole-bus source is narrower and the
  destination is an explicit range (zero fill `1'b0`).
- `target_diff` now compares fill mappings too; zero fills match the legacy
  `1'b0` driver.
- Signed extension is handled in P214.3.2 as an intentional behavior change.
- Tests: `sim/tests/unit/test_p214_3_extension.py` (5 after signed multi-fill);
  full gate 3937 pass / 4 xfail; `graph_sha` unchanged.


## 10. P214.3.2 evidence — signed extension (intentional diff)

- Target accepts a whole-bus **signed** `SignalRef` narrower than an explicit
  LHS `RangeRef`; every fill must be exactly the source sign bit.
- `target_diff.signed_extension` records the missing legacy bits; those entries
  are expected and must all point at the sign bit. Legacy bits remain a subset.
- Typed cutover adds `sign_bit -> dst_high_bit`; it does not add `1'b0`.
- `test_p214_3_extension.py` covers signed source and multi-fill signed
  extension (5 tests total).
- `graph_sha` of `golden_mini` unchanged (no signed extension in that fixture).
- `CACHE_VERSION` is 3.8; a warm 3.7 cache is rejected.


## 11. P214.4.1 evidence — literal + whole-signal replication producers

- Assign extractor writes `LiteralRef` for constant RHS edges
  (`assign l = 8'hA5` -> `LiteralRef("8'd165")`).
- Whole-signal replication writes `RepeatRef`:
  (`assign r = {2{a}}` -> `RepeatRef("top.a", 3, 0, 2)`).
- Ranged replication (`{2{a[3:0]}}`) stays untyped; base-id/select resolution is
  P214.4.2.
- `EndpointCompiler` plans are asserted bit-exactly: literal `8'd165` -> 8 bits,
  replication -> `a[0..3]` twice.
- Literal/replication remain non-target, so graph expansion/cutover is
  unchanged; graph_sha unchanged.
- `CACHE_VERSION` is 4.0 (ranged replication endpoints invalidate 3.9 caches).
- Snapshot forward compatibility: writer stays `SNAPSHOT_VERSION=1.0`; a P213.1+
  endpoint-aware reader rejects the new `literal`/`repeat` kinds. Snapshot v2 is
  P214.6; pre-endpoint readers ignore the fields.
- Tests: `sim/tests/unit/test_p214_4_literals.py` (3); gate 3940.


## 12. P214.4.2 evidence — ranged replication

- `_replication_ref` unwraps the single concat operand and resolves the
  RangeSelect ref, so `{2{a[3:0]}}` -> `RepeatRef("top.a", 3, 0, 2)`.
- Compiler plan is `a[0..3]` twice; target remains non-target (COARSE), so graph
  expansion is unchanged.
- Multi-operand concat (`{2{a,b}}`), concat literal and element replication
  (`{2{a[0]}}`) remain untyped.
- `CACHE_VERSION` 4.0; tests: `test_p214_4_literals.py` (4), gate 3941.


## 13. Superseded by P215

P214 proved the typed model can produce parity on the target path, but the
integration remained a whitelist/dual producer (`is_target_edge` + legacy skip).
It is not the final architecture. P214.5–P214.7 are abandoned; the root
replacement is [P215_ROOT_TYPED_REPLACEMENT.md](P215_ROOT_TYPED_REPLACEMENT.md).

## 14. P215.3.2b addendum (current status)

The P214 “whole-bus copy deferred” statement is historical. P215.3.2b now
accepts class 1 direct non-port equal-width `BUS` copies in the same
`is_target_edge` vertical slice; port/coarse copies remain legacy by contract.
Evidence lives in [P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md) and
`test_p215_3_2b_bus_takeover.py` (10 tests). This addendum does not rewrite the
P214 phase records above.

Class 1 is equal-width only: a truncated/unequal BUS copy stays with the legacy
producer. Whole multidimensional packed variables are refused by the endpoint
compiler until element-aware identity exists; their refs carry `packed_dims`
from the shared semantic resolver, and an element select on such a base is
explicitly coarse. This closes the P1 review finding where
`logic [1:0][7:0] p; assign p=a;` produced a fabricated `top.a[0] -> top.p[0]`
exact driver instead of the coarse parent BUS.

## 15. P215.3.2c addendum (whole-BUS truncation/fill)

Class 1's equal-width limitation is historical. P215.3.2c extends the same
vertical slice to whole-`SignalRef` BUS truncation and to unsigned zero /
signed sign extension, with fills admitted only when the resolved driver is a
single whole signed/unsigned source (`select is None`). The P214.3
explicit-range fill parity is unchanged; it now shares the destination check
with whole-signal fills. The legacy producer emitted no bit edges for these
whole-signal cases, so the typed graph/query delta is intentional. Evidence:
[P215_3_2_COVERAGE.md](P215_3_2_COVERAGE.md), `test_p215_3_2c_bus_fill_policy.py`
(11 tests), cache schema 5.9 / graph semantics 66. This does not rewrite the P214
records above.
