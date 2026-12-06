# P204.7 — graph_builder / query.signal staged decomposition

Status: completed 2026-12-06 (P204.7.1–P204.7.6). No semantic change was authorized by this document.

## Verified facts

```text
graph_builder.py            2712 lines / 91 defs
GraphPipeline stages        17 (docstring still says 12)
post-pipeline passes        4 (~422 lines), imperative after pipeline.run()
query/signal.py             2204 lines / 80 defs
docs                        no docs/archive/ directory
docs/validation             656 files total; ~6.1MB evidence/reviews (keep)
docs/images                 removed by P204.8 (60 unreferenced files, ~6.7MB)
sys.path.insert in tests    319
_edge_data references       81
```

Correction to the earlier review: there is no `docs/archive/` with 600 files.
The large directory is `docs/validation`, the public-claim evidence chain; it
is retained. P204.8 removed the unreferenced `docs/images` set; the small POC
scripts/tests remain because they back the pyslang native-API evidence.

## Route

Use **Route B**: pass objects/functions with an explicit `GraphBuildContext`.
Do not use Mixin-only splitting (shared state stays implicit) and do not rewrite
the builder. Keep the `SignalTracer` facade while extracting pure code.

## Why this is staged, not a blanket 6–9 day rewrite

- 91 builder methods share `self.graph`, extractor state, extractor callbacks
  and intermediate caches; moving them is not a mechanical `git mv`.
- The four tail passes must keep their old order; `requires/provides` alone does
  not encode “after every previous stage”.
- A fingerprint of only `(id, kind, src, dst, bit_slice)` can miss conditions,
  source locations, widths, flags, expression IR and evidence payloads.
- 3–6 weeks including reviews and real-project regression is more realistic
  than 6–9 person-days.

## Phases

### P204.7.1 — full-field fingerprint + order baseline

Mandatory in CI:

- canonical snapshot/graph serialization: nodes (id, kind, width, flags, extra),
  edges (src, dst, kind, assign_type, bit_slice, condition, condition_chain,
  source_location), struct/bit/IR tables, graph metadata;
- a second hash over representative `drivers`, `loads`, `trace evidence` and
  `verify claim` JSON results;
- fresh-cache and `--no-cache` runs.

Optional local corpus: CVA6 MMU subset and darkriscv; never required in CI.
Log the resolved Stage order and assert the four tail passes follow the old
imperative order.

Stop if the fingerprint cannot represent an observable surface.

### P204.7.2 — absorb four tail passes

Register `_apply_packed_member_layout`, `_mark_dynamic_provenance`,
`_mark_function_calls`, `_mark_runtime_system_calls` as Stages with an explicit
barrier/token that places them after all existing stages; assert the resolved
order equals the old order. Fix the docstring count.

Stop if any stage order differs or the fingerprint changes.

### P204.7.3 — marking-domain pilot

Move only the marking cluster first. Introduce `GraphBuildContext` with explicit
fields and accessors; mark `graph/nodes/edges` as shared mutable and enforce
single-writer only for derived caches. Add characterization tests for the
domain. Measure cost.

Stop if the pilot requires semantic edits, or if the migration cost is clearly
larger than the remaining maintenance benefit.

### P204.7.4 — remaining domains

After a successful pilot, move one domain at a time:

```text
port_ternary -> interface -> expression_ir -> struct_layout ->
bit_expansion -> instances
```

Each domain: mechanical relocation, thin delegates during transition,
fingerprint identical, canonical gate green, independent review.

### P204.7.5 — compatibility and size ratchet

Delete internal re-exports, fix imports, add a single-file line ratchet with a
shrink-only allowlist. Do not bundle test de-privatization (`_edge_data`) into
the semantic moves; track it under P204.4.

### P204.7.6 — query/signal.py

Run only after builder acceptance:

```text
bit_algebra (pure) -> expr_bit_mapping (IR) -> traversal facade
```

`SignalTracer` signature and 26 call sites remain unchanged.

## Acceptance

```bash
python3 tools/check_graph_fingerprint.py --check   # P204.7.1+
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
bash tools/run_gates.sh
python3 tools/check_plan.py
python3 tools/check_docs.py --strict
```

Every phase: fingerprint identical, canonical gate green, independent
read-only review for semantic builder changes.

## Stop conditions

```text
fingerprint or order differs              -> stop, no next domain
independent review finds P1/P0            -> stop, fix and re-review
pilot migration is not mechanical         -> stop, re-scope
CI needs unavailable external corpus      -> move corpus to optional local gate
```

## Product priority

P204.7.1/.2 are low-risk and independently useful. P204.7.3+ should start only
when maintenance velocity is the bottleneck; external trial users (P193.10) and
the blocked benchmark (P194.5d) remain the product-level gaps.
