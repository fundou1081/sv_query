# P204.7 — graph_builder / signal.py decomposition plan

Status: plan only. No semantic change is authorized by this document.

## Verified facts

```text
graph_builder.py            2712 lines / 91 defs
GraphPipeline stages        17 (docstring still says 12)
post-pipeline passes        4 (~422 lines), imperative after pipeline.run()
query/signal.py             2204 lines / 80 defs
docs                        no docs/archive/ directory
docs/validation             656 files total; 6.1MB evidence/reviews (keep)
docs/images                 6.7MB (slimmable)
sys.path.insert in tests    319
_edge_data references       81
```

Correction to the review: “docs/archive 600 files” does not exist. The large
directory is `docs/validation`, which is the evidence chain for public claims
and must not be migrated away. Only `docs/images` and old POC assets are
candidates for slimming.

## Route

Use **Route B**: pass objects/functions with an explicit `GraphBuildContext`.
Do not use Mixin-only splitting (shared state stays implicit) and do not rewrite
the builder.

## Phases

### P204.7.1 — fingerprint + order safety net

- `tools/check_graph_fingerprint.py`: sorted hash of `(node_id, kind,
  key attrs)` and `(src, dst, kind, bit_slice)` for `golden_mini` plus optional
  external filelists.
- CI mandatory: golden_mini fingerprint.
- Local/optional: CVA6 MMU subset and darkriscv; both are useful, but do not
  require an unavailable corpus in CI.
- Log the resolved Stage order and assert the four tail passes follow the same
  order as before.

### P204.7.2 — absorb four tail passes

Register `_apply_packed_member_layout`, `_mark_dynamic_provenance`,
`_mark_function_calls`, `_mark_runtime_system_calls` as Stages with explicit
`provides/requires`; fix the docstring from 12 to the actual count.

### P204.7.3 — extract domains, one commit each

Order: marking → port_ternary → interface → expression_ir → struct_layout →
bit_expansion → instances. Each move is mechanical; GraphBuilder keeps thin
delegates during the transition; fingerprint must be byte-identical.

### P204.7.4 — remove compatibility re-exports + line ratchet

Delete `DriverExtractor`/`ConnectionExtractor` re-exports, fix imports, add a
single-file line ratchet (existing offenders allowlisted, only shrink).

### P204.7.5 — split query/signal.py

Pure bit algebra first, then expression IR mapping, leaving the traversal body
and `SignalTracer` facade. Run only after P204.7.2–.4 are accepted.

## State ownership

`GraphBuildContext` should record one writer per field. A gate scans write
sites; multiple writers are a defect clue, not something to encode in the
context.

## Acceptance

```bash
python3 tools/check_graph_fingerprint.py --check
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
bash tools/run_gates.sh
python3 tools/check_plan.py
python3 tools/check_docs.py --strict
```

Every phase: fingerprint identical, canonical gate green, independent
read-only review for the semantic builder changes.
