# P215 invariant / property verification — audit worker 4

- Target: `sv_query` main commit **5cc12a546ac0642036125f98b111ba2c6b867a18**
- Worktree: `/tmp/svq_audit_w4` (detached); `git status --porcelain` empty before/after.
- Environment: `PYTHONPATH=/tmp/svq_audit_w4/src /Users/fundou/miniconda3/bin/python3` (3.11.4, pyslang v11).
- No source edits, no commit, no full canonical. No network/GPGPU run.
- All fresh fixtures/scripts: `/tmp/svq_w4_tmp/` (listed at the bottom).

## Verdict

**P0 = 0, P1 = 2, P2 = 5, observation = 1** (all issues below have a reproducible command and actual output).

The strongest results are the two P1s:

1. `paths --directed` and `dataflow analyze` **disagree on reachability** for ordinary typed-bit circuits (documented invariant A in `docs/KNOWN_LIMITATIONS.md:128` / `sim/tests/unit/test_path_directed_parity.py:71`). E.g. a simple part-select: `paths` says `found:false`, `dataflow` says `is_reachable:true`. Sweep: **105 / 8356** top-level bus pairs across **21** fixtures.
2. Snapshot/cache graph rehydration changes **edge adjacency order**, and order-dependent queries therefore return different answers. A cache miss vs hit (same source, `GraphSession`) returns two different shortest paths; `dataflow analyze` changes a returned path from `top.p[0]` to `top.p[1]` after `snapshot save` → `--from-snapshot`. Sweep: 120/5492 path pairs and 13/4176 dataflow pairs changed.

## Method

1. Read `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md`, `docs/validation/P215_6_ACCEPTANCE_EVIDENCE.md`,
   P215.4c/4d/4e/4f/5 cards and the 2026-12-24 final acceptance review; read the graph model,
   endpoint/compiler/binder, snapshot schema, `PathResolver`, `DataFlowGraph`, `consistency.py`,
   `structural.py`, and the determinism tests.
2. Built **20 own SV fixtures** at scan time (`/tmp/svq_w4_tmp/corpus`: assigns, part/whole selects, concat,
   repeat, packed/unpacked arrays, packed/unpacked structs, aliases, generate-for, multiple drivers,
   hierarchy, ternary, clock/reset, function call, literal arithmetic, ascending range) and used the
   **55** buildable `sim/tests/fixtures/golden_mini` SV/V files (one later `cond_dedup.sv`
   reproducer was added after the sweep).
3. Swept every built graph for: nx-adjacency vs `_edge_data` agreement, parent existence/cycles/prefix,
   parent-bit metadata, duplicate edge records, typed endpoint existence and endpoint→edge identity.
4. Cross-checked (`live`, JSON/`from_dict` roundtrip, disk cache miss/hit):
   `SignalTracer.trace_fanin/fanout_outcome`, `DataFlowGraph.analyze`, `PathResolver.find_path`,
   snapshot `to_dict` idempotence, cache JSON identity.
5. Probed latency/clock projection, structural symmetry findings/evidence, and the documented
   reciprocity/bit consistency checks.
6. Ran targeted P215 tests: the focused P215.4c/4d/4e/4f/5 suite = **168 passed**;
   `test_path_directed_parity.py` + `test_p200_10_determinism_cache.py` = **25 passed**.
   Those tests pass but do not cover the counterexamples below.

### Positive checks (actual measurements)

- Full graph sweep: **8139 nodes / 12963 edge records** over **74 buildable fixtures**
  (55 golden_mini + 19 valid own; one own union fixture was correctly rejected by pyslang).
  `_edge_data` keys == nx edges, no parent missing/cycle, no exact duplicate edge records,
  no malformed endpoint parsed. (The only endpoint integrity failures are P2-3.)
- Repeated build determinism: same canonical `to_dict()` JSON for 3 `PYTHONHASHSEED`
  values on 8 representative fixtures.
- P215 snapshot/schema: `to_dict()` → JSON → `from_dict()` → `to_dict()` is exactly equal for
  17/19 own fixtures; the 2 exceptions are P2-5's tuple→list type drift (JSON values identical).
- Cache miss vs hit: JSON `to_dict()` after a prompt is identical for the 7 spot-checked fixtures
  (but the in-memory edge order differs and query results differ — P1-2).
- Latency/clock probes (`/tmp/svq_w4_tmp/latency_probe.py`):
  d→q2 through 2 same-clock regs = `latency 2`, REG→REG = `1`, combinational = `0`;
  two clock domains = `is_async True`, `latency None`, note `async crossing (2 clk domains)`.
  These matched the intended projection.
- Structural symmetry (`/tmp/svq_w4_tmp/symmetry_probe.py`): the existing 3-finding BAD fixture
  and a typed-bit missing-port fixture each yielded no duplicate evidence entries and no duplicate
  finding IDs; no evidence dedup defect reproduced. (Golden fixtures have no comparable groups.)
- Directed path parity test's 6 documented fixture pairs pass; the failure is outside that pair set.

## Issues

### P1-1 — `paths --directed` false-negative vs `dataflow analyze` (PathResolver lacks typed-bit endpoint expansion)

**Severity:** P1 — a normal CLI query says “not found” for a data path that the same tool says is reachable.
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/module_instance_graph.py:347-388` (`_neighbors` only follows
direct graph edges), `src/sv_query/trace/core/graph/dataflow.py:645-660` (dataflow expands the bus
start/end into BIT_SELECT/bit candidates); invariant stated in `docs/KNOWN_LIMITATIONS.md:128` and
`sim/tests/unit/test_path_directed_parity.py:71`.

**Repro** (`/tmp/svq_w4_tmp/corpus/part_select.sv`):

```systemverilog
module top(input logic [7:0] a, output logic [3:0] y);
  assign y = a[5:2];
endmodule
```

```bash
PYTHONPATH=/tmp/svq_audit_w4/src python3 run_cli.py \
  paths top.a top.y --file /tmp/svq_w4_tmp/corpus/part_select.sv --directed --json
# actual: ok=true, found=false, path=null

PYTHONPATH=/tmp/svq_audit_w4/src python3 run_cli.py \
  dataflow analyze top.a top.y --file /tmp/svq_w4_tmp/corpus/part_select.sv --json
# actual: result.is_reachable=true, paths_count=1
```

**Actual:** `paths --directed` returns `found:false` / `path:null`; the graph has a real data path
after typed bit expansion (`top.a[?] -> top.y[?]`), which dataflow finds.
**Expected:** invariant A (`test_path_directed_parity.py:71`, `docs/KNOWN_LIMITATIONS.md:128`):
the two commands must agree for the same pair. Expected `found:true`.
**Sweep:** `/tmp/svq_w4_tmp/path_parity_sweep.py` compared every ordered top-level bus pair:
**105 mismatches / 8356 pairs across 21 files** (e.g. part_select, generate, packed_array,
packed_struct, unpacked_struct, golden_dataflow_25/27/29/38, hierarchical instances).
All mismatches were `paths=false` while `dataflow=true`.
**Why:** the dataflow path expands bus endpoints into typed bit/BIT_SELECT candidates
(`dataflow.py:645-660`); `PathResolver` BFS only uses direct data-edge adjacency
(`module_instance_graph.py:347-388`). After P215 typed per-bit edges, many bus→bus shapes have
no whole-node edge. This is a surface-level invariant violation; I did not run a pre-P215 baseline
(checkout scope was restricted), but the pair set in the existing parity test does not cover it.

### P1-2 — snapshot/cache roundtrip changes path choice and dataflow evidence (edge-order dependent)

**Severity:** P1 — same source/same query returns different paths after `snapshot save`/load or a
warm cache; deterministic cache/snapshot contract is silently broken.
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/graph/models.py:863` serializes edges by
`self.edges()` (node-adjacency order), while live build inserts by extraction order;
`from_dict` re-adds in serialized order at `models.py:1009`. Order-dependent consumers:
`PathResolver.find_path` BFS (`module_instance_graph.py:458-469`); `DataFlowGraph` equal-score
first-wins dedup (`dataflow.py:158-175`, called at `dataflow.py:940`).

**Repro A — snapshot changes a dataflow path** (`packed_array.sv`):

```systemverilog
module top(input logic [3:0] d, output logic [1:0] y);
  logic [1:0][3:0] p;
  always_comb begin p[0] = d; p[1] = d; end
  assign y = p[1][1:0];
endmodule
```

```bash
# filelist contains /tmp/svq_w4_tmp/corpus/packed_array.sv
SVQ_SNAPSHOT_DIR=/tmp/svq_w4_tmp/snaps_pa python3 run_cli.py snapshot save x \
  --filelist /tmp/svq_w4_tmp/fl_pa.fl --tag pa --json

SVQ_SNAPSHOT_DIR=/tmp/svq_w4_tmp/snaps_pa python3 run_cli.py dataflow analyze top.d top.p \
  --filelist /tmp/svq_w4_tmp/fl_pa.fl --json
# actual: is_reachable=true, paths_count=1, path segments to top.p[0]

SVQ_SNAPSHOT_DIR=/tmp/svq_w4_tmp/snaps_pa python3 run_cli.py dataflow analyze top.d top.p \
  --from-snapshot pa --json
# actual: is_reachable=true, paths_count=1, path segments to top.p[1]
```

**Repro B — cache miss vs hit changes a shortest path** (`GraphSession`, `calc_chain.sv`, default cache):

```python
from sv_query.graph_session import GraphSession
gs = GraphSession(file="sim/tests/fixtures/golden_mini/calc_chain.sv", use_cache=True)
print(gs.paths("calc_chain.c", "calc_chain.s2")["path"])
```

Two separate processes with the same `SVQ_CACHE_DIR` (first miss, second hit):

```
miss: ['calc_chain.c', 'calc_chain.s4', 'calc_chain.s3', 'calc_chain.s2']
hit : ['calc_chain.c', 'calc_chain.s4', 'calc_chain.clk', 'calc_chain.s2']
```

**Repro C — cache miss vs hit changes `DataFlowGraph` path content** (two processes,
`UnifiedTracer(sources=..., use_cache=True)`; `SVQ_CACHE_DIR`):

```
miss top.d -> top.p: to_signal top.p[0]
hit  top.d -> top.p: to_signal top.p[1]
```

**Evidence scope:** `/tmp/svq_w4_tmp/dataflow_parity.py`: **13 / 4176** sampled top-level pairs
across **4** fixtures changed dataflow output after JSON/`from_dict` (packed_array, unpacked_struct,
golden_dataflow_29, golden_dataflow_38). `/tmp/svq_w4_tmp/path_snapshot_parity.py`:
**120 / 5492** sampled pairs changed the chosen `PathResolver` path after roundtrip (undirected
mode; example above). Raw `SignalTracer` fanin/fanout outcome order changed at 151 node outcomes
over 27/55 golden fixtures (`UnifiedTracer` wrappers sort, so the CLI trace list order is shielded,
but the underlying traversal order is not).
**Actual:** post-roundtrip graph produces different path lists / chosen path.
**Expected:** snapshot reload or warm cache is an optimization; same source + same query must
return the same deterministic evidence.
**Why:** `to_dict()` iterates `self.edges()` (nx node order), not edge insertion order; `from_dict`
therefore changes adjacency insertion order. `PathResolver` BFS and `DataFlowGraph`'s equal-score
path dedup consume that order.

### P2-1 — `verify consistency --checks reciprocity` crashes with TypeError on unknown neighbor outcome

**Severity:** P2 — explicit command failure (`ok:false`, exit 1), not a false `verified`; easy to hit.
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/query/consistency.py:65` (`n not in fanout(d)`) and
`:86` (`n not in fanin(load)`); the own-node guard at `:155` does not protect these nested
lookups. P215.4c rule: any visited node whose fanin/fanout outcome is UNKNOWN must be excluded,
not raise (`docs/dev/P215_4C_TYPED_FIRST_QUERY.md:804`).

**Repro** (`/tmp/svq_w4_tmp/corpus/concat_repeat.sv` — 4-bit input, repeated concat):

```systemverilog
module top(input logic [3:0] a, output logic [7:0] y);
  assign y = {2{a}};
endmodule
```

```bash
PYTHONPATH=/tmp/svq_audit_w4/src python3 run_cli.py verify consistency \
  --file /tmp/svq_w4_tmp/corpus/concat_repeat.sv --checks reciprocity --full --json --log-level ERROR
# actual: exit 1, {"ok":false, "error":"argument of type 'NoneType' is not iterable", ...}
```

**Actual:** `TypeError: argument of type 'NoneType' is not iterable` at consistency.py:65
(via `_reciprocity_check_node` → `_reciprocity_fanin`); the process aborts before returning a
consistency result. **Expected:** a node with UNKNOWN fanout is counted in `unknown_nodes` and
excluded; no exception (per the P215.4c rule).
**Sweep:** `/tmp/svq_w4_tmp/recip_scan.py`: **8 / 74 fixtures crash** (concat_repeat, param_repeat,
repeat_multi, golden_dataflow_13/19/25/27/41); 0 should-fail violation results, 6 unknown statuses.
Five of the 8 crashes are on existing golden fixtures, so this is not limited to synthetic inputs.

### P2-2 — parent/bus path dedup drops a distinct condition-bearing bit path

**Severity:** P2 — path evidence/counterexample completeness lost (silent incomplete `all_conditions`).
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/graph/dataflow.py:158-175` (canonicalise to top parent,
score by count of parented nodes, first equal-score winner kept), called at `:940`;
conditions appended at `:980-985`.

**Repro** (`/tmp/svq_w4_tmp/corpus/cond_dedup.sv`):

```systemverilog
module top(input logic [1:0] a, input logic s, input logic t, output logic [1:0] y);
  assign y[0] = s ? a[0] : 1'b0;
  assign y[1] = t ? a[1] : 1'b1;
endmodule
```

```bash
PYTHONPATH=/tmp/svq_audit_w4/src python3 run_cli.py dataflow analyze top.a top.y \
  --file /tmp/svq_w4_tmp/corpus/cond_dedup.sv --json
# actual: paths_count=1, all_conditions=["s"], the returned segment condition is "s"
```

Counterfactual (same process, dedup disabled):

```python
import sv_query.trace.core.graph.dataflow as D
from sv_query.trace.unified_tracer import UnifiedTracer
D._dedup_parent_bit_paths = lambda g, paths: paths
g = UnifiedTracer(sources={"t.sv": open("cond_dedup.sv").read()},
                  log_level="ERROR").build_graph(use_cache=False)
r = D.DataFlowGraph(g, None).analyze("top.a", "top.y")
print(r.paths_count, r.all_conditions)
# actual counterfactual: 2 ['s', 't']
```

**Actual:** 2 distinct bit lanes with different control `s` vs `t` are collapsed to one path;
`all_conditions` loses `t`. **Expected:** both conditions are represented (2 paths, or at minimum
not one silently dropped); `all_conditions` is documented as “all conditions”.
**Why:** canonical keys both become `(top.a, top.y)` with equal score, so the first path wins.
This is exactly the risk recorded in the F4 WIP review P2-4
(`docs/validation/reviews/2026-12-23_d6c27b87_f4_wip.md:39`); the requested distinct-bit-paths
negative control was not added. (A simple pure bus copy legitimately returns 1 path per existing
tests; the defect here is that genuinely separate condition paths are merged.)

### P2-3 — typed endpoint dst metadata violates edge identity (dangling nodes and wrong destination)

**Severity:** P2 — endpoint integrity/schema-visible metadata is wrong; current query code mostly
does not consume SignalRef endpoints, so I did not observe a wrong query answer, but any typed
consumer cannot trust it.
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/semantic/endpoint_binder.py:108-109` writes
`edge.dst_end = dst_binding.end` from `driver.dst_ref` without checking `driver.dst == edge.dst`
or that the referenced node exists; `validate_graph_payload` (`snapshot_schema.py:84-103`) only
checks endpoint kinds/version, so these values survive load.

Two independent patterns, both in fresh graphs:

**(a) dangling destination from generate index arithmetic** — 14 edges in 2 golden fixtures:

```
# fixture: sim/tests/fixtures/golden_mini/golden_dataflow_27_generate_loop.sv
edge generate_loop.acc[0] -> generate_loop.acc[1]
  precision = coarse
  dst_end   = SignalRef(id='generate_loop.acc[0 + ]')
  ('generate_loop.acc[0 + ]' is not a node in the graph)
```

```python
g = UnifiedTracer(sources={p: open(p).read()}, log_level="ERROR").build_graph(use_cache=False)
for (s, d), es in g._edge_data.items():
    for e in es:
        if e.dst_end is not None and type(e.dst_end).__name__ == "SignalRef":
            print(s, d, e.dst_end.id, e.dst_end.id in g.nodes())
# emits 25 bad SignalRef destinations: 14 False rows (dangling) plus the 11 function
# destinations whose id exists but is not the edge destination;
# e.g. acc[0] -> acc[1] ... acc[0 + ] False
```

All 14 are in `golden_dataflow_27_generate_loop.sv` (8) and
`golden_dataflow_29_generate_for_chain.sv` (6); values are `acc[0 + ]`, `acc[1 + ]`, ...
`buf1[0 + ]`, ...; the parent graph node `acc[i]`/`buf1[i]` itself exists, but the endpoint id
does not.

**(b) function-argument summary edges point dst_end at the outer LHS** — 11 edges in 5 fixtures:

```
# fixture: /tmp/svq_w4_tmp/corpus/func_call.sv
edge top.a -> top.f
  precision = coarse
  src_end = SignalRef('top.a')
  dst_end = SignalRef('top.y')       # edge destination is top.f
  extra.resolved_driver = {'dst': 'top.f', 'dst_ref': {'id': 'top.y', ...}, ...}
```

Related rows: `with_function.a -> with_function.add_sat` dst_end `with_function.y`;
`function_multi.a -> function_multi.sat_add` dst_end `function_multi.overflow`;
`golden_func_bitmix.a -> ...parity_func` dst_end `...parity`; etc.
Files: `golden_dataflow_10_function.sv` (2), `golden_dataflow_19_function_multi.sv` (3),
`golden_dataflow_24_func_recursive_nested.sv` (1), `golden_dataflow_28_func_bitmix.sv` (4),
`corpus/func_call.sv` (1).

**Sweep:** `/tmp/svq_w4_tmp/endpoint_scan.py`: **10172 non-None DRIVER endpoints, 28 mismatches
with edge identity**, of which 14 are dangling and 11 are function destination mismatches (the
remaining 3 are a RepeatRef synthetic source and one symbolic `S[BIT_LEN]` BitRef; treating those
as allowed, the 25 above remain). **Expected:** for a typed endpoint, source endpoint must name
the edge source (or its declared base/bit) and destination endpoint must name the edge destination;
no endpoint may reference a non-existent node. `SignalGraph.from_dict` accepts a graph with these
values unchanged (validate only checks kind/version).

### P2-4 — `add_trace_edge` “fully duplicate” predicate ignores typed endpoints/precision

**Severity:** P2 — latent API data loss; current builders happened not to hit it in my 74-fixture
sweep, but the public graph API silently drops a semantically distinct edge.
**Confidence:** high (API repro), reachability in current producers: not observed.
**Files/lines:** `src/sv_query/trace/core/graph/models.py:665-676` — the duplicate comparison
includes kind, condition, assign_type, expression, expr_id, assignment_id, clock_domain,
bit_slice, source_location, condition_chain, but omits `src_end`, `dst_end`, `precision` (and
source/function flags/confidence).

```python
from sv_query.trace.core.graph.models import SignalGraph, TraceNode, TraceEdge, NodeKind, EdgeKind
from sv_query.trace.core.graph.endpoints import BitRef, Precision
g = SignalGraph()
for n in ("top.a", "top.b"):
    g.add_trace_node(TraceNode(id=n, name=n.split(".")[1], module="top",
                               kind=NodeKind.SIGNAL, width=(1, 0)))
for i in (0, 1):
    g.add_trace_edge(TraceEdge(src="top.a", dst="top.b", kind=EdgeKind.DRIVER,
                               src_end=BitRef("top.a", i), dst_end=BitRef("top.b", i),
                               precision=Precision.BIT))
print(len(g.get_edges("top.a", "top.b")))   # actual: 1
```

**Actual:** 1 edge (only bit 0); **Expected:** 2 edges (bit 0 and bit 1 are different typed
endpoints; the docstring says only fully identical records are duplicates).
**Confidence high; severity P2 (latent).**

### P2-5 — snapshot/cache JSON roundtrip is not value-idempotent (tuple→list in `extra` / `func_info`)

**Severity:** P2 — deterministic type drift; no query mismatch observed from this specific drift.
**Confidence:** high.
**Files/lines:** `src/sv_query/trace/core/semantic/layout_resolver.py:263` writes
`extra["width"] = getattr(node, "width", None)` (a tuple). `models.py:858` serializes `extra`
without normalising tuple to list; `models.py:921` serializes `func_info` values as tuples;
`models.py:1071` copies the JSON-loaded lists back.

```python
import json
from sv_query.trace.unified_tracer import UnifiedTracer
from sv_query.trace.core.graph.models import SignalGraph
p = "/tmp/svq_w4_tmp/corpus/hier.sv"
g = UnifiedTracer(sources={p: open(p).read()}, log_level="ERROR").build_graph(use_cache=False)
d1 = g.to_dict()
d2 = SignalGraph.from_dict(json.loads(json.dumps(d1))).to_dict()
print(d1 == d2)   # actual: False
# node top.u0.a: extra['width'] (0,0) -> [0,0]
# node top.u0.y: extra['width'] (0,0) -> [0,0]

p = "/tmp/svq_w4_tmp/corpus/func_call.sv"
g = ...build_graph(...)
d1 = g.to_dict(); d2 = SignalGraph.from_dict(json.loads(json.dumps(d1))).to_dict()
# actual: False, d1['func_info'] {'f': (3, 0)} -> d2['func_info'] {'f': [3, 0]}
```

The same type drift is visible on a **disk cache hit** (separate process):
`node.extra["width"]` is `(0,0)` on a cache miss and `[0,0]` on a cache hit.
**Expected:** a JSON roundtrip/dict roundtrip should not change Python value types in the graph
carried through cache/snapshot. Counts: 17/19 own fixtures exact dict equality; the 2 failures
are this issue.

## Observation

### O-1 — known `bit_mapping` parent-range residual reproduces

`verify consistency --checks bit` over 74 fixtures gave 58 pass / 14 unknown / **2 fail**:
- `golden_dataflow_39_cordic_pipeline.v` — 20 `parent_range_out_of_bounds` violations
  (`cordic.genblk1[*].U.iteration[1..3]` parent `...iteration` is an edge placeholder width `(0,0)`);
- `golden_dataflow_41_cla_nested_generate.v` — 4 `parent_range_out_of_bounds`
  (`...c[-1]`, `c[1:-1]`, `g[0:-1]`, `p[0:-1]`).

This matches the already-declared residual in
`docs/architecture/json_contract_2026-10-31.md:745` (“remaining parent_range_out_of_bounds ...
parent width metadata”), so I record it as a reproduced known residual, not a new regression.
Also noticed (not promoted to an issue): `parent_bit_start/parent_bit_end` convention differs
between packed members (msb,lsb, e.g. 7,4) and semantic range slices (low,high, e.g. 4,7); all
consumers I checked use min/max or abs, and consistency checks pass, so there is no observed
wrong result.

## Negative / not found

- No P0 (no wrong verified result, no silent data loss of a node/edge in the baseline scans).
- No duplicate node/edge records, adjacency drift, missing parent, parent cycle, or malformed
  endpoint kind in the 74-fixture sweep.
- No structural-symmetry evidence duplication in the targeted BAD/typed fixtures.
- No latency/clock-projection error in the probes (the `_dedup_parent_bit_paths` condition loss
  is P2-2, not a latency error).
- No snapshot/schema version acceptance defect beyond the documented 2.0/1.0 gates.

## Reproduce helper paths

All are in `/tmp/svq_w4_tmp/` (not in the worktree):
`corpus/` (19 valid own fixtures + invalid union test), `invariants.py`, `invariant_summary.py`,
`roundtrip.py`, `roundtrip_locate.py`, `cache_probe.py`, `path_parity_sweep.py`,
`dataflow_parity.py`, `path_snapshot_parity.py`, `path_snapshot_counts.py`,
`recip_scan.py`, `bit_consistency_scan.py`, `endpoint_scan.py`, `endpoint_missing_scan.py`,
`dedup_probe.py`, `path_dedup_probe.py`, `latency_probe.py`, `symmetry_probe.py`,
`symmetry_scan.py`, `query_parity.py`, `golden_parity.py`, `golden_parity2.py`.
Temporary cache/snapshot dirs and copies are also under `/tmp/svq_w4_tmp/`.
