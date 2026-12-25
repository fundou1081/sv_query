# sv_query independent read-only audit — worker 1 (common-use workflows)

- **Repo / commit**: `/private/tmp/svq_audit3_w1` @ `adf49e31` (after P218–P221)
- **Auditor**: independent read-only worker 1 (no repo edits; fixtures only under `/tmp/svq_audit3_shared/w1/`)
- **Date**: 2026-12-25
- **Method**: real CLI (`PYTHONPATH=src python3 run_cli.py …`) + `GraphSession`; hand-derived
  exhaustive truth tables for bit mappings; Verilator 5.048 `--lint-only` validates the
  fixtures (full `--binary` could not run on this host: missing C++ `cstdint` headers —
  toolchain issue, not an sv_query result). No snapshot/cache written into the repo
  (`SVQ_CACHE_DIR` redirected to `/tmp`).

## Counts

| severity | count |
|---|---|
| P0 | 0 |
| P1 | 2 |
| P2 | 2 |

## Findings

### F1 — P1: `controlflow` reports false "矛盾条件检测" / wrong "[Mutex]" on ordinary if/else

**Input** (minimal, `/tmp/svq_audit3_shared/w1/acomb2.sv`):
```systemverilog
always_comb begin
  if (en) y = a + b;
  else    y = a - b;
end
```
**Command**:
```
python3 run_cli.py controlflow analyze acomb2.y -f acomb2.sv --json -q
```
**Actual** (`result.warnings`, `condition_status=complete`):
```
['矛盾条件检测: en vs !en',     # ← legitimate if/else mutex, should be [Mutex] "合法设计"
 '矛盾条件检测: en vs !en',
 '矛盾条件检测: !en vs en',
 '矛盾条件检测: !en vs !en',    # ← identical expressions, NOT a negation at all
 '矛盾条件检测: en vs !en']
```
**Expected**: `en` vs `!en` is a legal if/else mutex pair (the existing
`test_controlflow_mutex.py` asserts exactly this for the 2-condition case), and
`!en vs !en` is not a contradiction. A normal if/else must not emit contradiction warnings.

Also reproduces with a real always_ff in the multi-module fixture:
`controlflow analyze top.dout` on `/tmp/svq_audit3_shared/w1/design.f` emits
`矛盾条件检测: !(!rst_n) && we vs !(!rst_n) && we` (identical), and a nested ternary
`assign z = sel==0?a:sel==1?b:…` emits the same bogus warning.

**Root cause**: `src/sv_query/trace/core/graph/analyzer/controlflow_analyzer.py`
- `_check_warnings` (line 341): the `len(conds)==2` branch applies the
  `_is_simple_identifier_pair` mutex exemption; the **pair loop for >2 conditions
  (lines ~353–356) does not**. Any branch whose RHS references ≥2 signals yields >2
  conditions, so legal mutex pairs are always reported as contradictions.
- `_is_negation` (line 384): for two **identical** expressions that begin with `!`
  (`"!en"` vs `"!en"`; `"!(!rst_n) && we"` vs same) `normalize()` strips every `!`, the
  two strings compare equal, and `expr1.startswith("!")` makes it return `True`.
  `X` vs `X` must never be a negation.

**Why it matters**: `controlflow` is the documented "why is X conditional" path; it now
tells a user a perfectly ordinary `if/else` is a contradiction, and even invents
`!en vs !en`. Status stays `complete`, so the truth of the driver set is fine — only the
warning/verdict text is wrong — hence P1 (not P0), but it is systematic, not edge-case.

---

### F2 — P1: `loads <bus>` returns a confident empty when the bus is consumed only by static part-selects

**Input** (`/tmp/svq_audit3_shared/w1/staticsel.sv`):
```systemverilog
input logic [15:0] a;
output logic [7:0] y;  output logic [3:0] z;
assign y = a[15:8];
assign z = a[3:0];
```
**Command**:
```
python3 run_cli.py loads staticsel.a -f staticsel.sv --depth 1 --json -q
```
**Actual**:
```json
"loads": [], "count": 0, "precision": "bus",
"query_unknown": null        // no unknown / partial flag
```
**Expected**: `a` is used by `y` and `z` (both statically slice `a`). The fanin direction
is correct and precise — `drivers staticsel.y` → `staticsel.a[15:8]`, and the graph even
has per-bit edges `a[8]→y[0] … a[15]→y[7]`, `a[0]→z[0] … a[3]→z[3]`; `loads staticsel.a[8]`
→ `y[0]` works. But the **bus-level** reverse query returns a confident empty answer with
no uncertainty marker.

For comparison, a whole-bus copy `assign y = a;` → `loads whole.a` = `[whole.y]` (works).
So the failure is specific to part-select consumers, which is extremely common.

**Root cause**: `src/sv_query/trace/core/query/signal_traversal.py::_find_loads` (line 1235)
walks only direct graph successors of the bus plus `_dynamic_element_children()` (line 1206,
dynamic-index children only). Static part-select child nodes (`a[15:8]`, `a[8]`, …) are
reachable via incoming `BIT_SELECT` edges but are never traversed/aggregated for a
bus-level `loads`, unlike the fanin direction which does aggregate parent-bus/bit drivers
(`finalize_fanin_result`, `test_bus_bit_aggregation.py`). Result: confident empty (no
`unknown`), the worst kind of miss — an engineer asking "who reads `a`?" is told "nobody".

---

### F3 — P2: dynamic-index child nodes classified `unknown_layout`; poisons parent-bus fanout and `verify consistency`

**Input** (canonical fixture `sim/tests/fixtures/minimal_arbiter/filelist.f`; `req_i[ptr]`
with variable bit index):
```
python3 run_cli.py loads 'sm2cluster_arb.arb_inst.req_i' --filelist …/filelist.f --depth 1 --json -q
python3 run_cli.py verify consistency --checks reciprocity,bit,connection --full --filelist …/filelist.f --json -q
```
**Actual**:
- `loads …req_i` → `loads: []`, but `precision:"unknown"`,
  `query_unknown:{kind:"unknown_layout"}` (even though the port itself classifies as
  `bus`, width `[3:0]`).
- `verify consistency --full` → `verified:false, coverage_complete:false,
  unknown_checks:["reciprocity"]`, with
  `unknown_nodes:[{node:"sm2cluster_arb.arb_inst.req_i", kind:"unknown_layout"}]`.

**Expected**: A plain 4-bit input port with a known layout should be `bus`; the variable
bit-index read `req_i[ptr]` is a documented "dynamic index" unknown, which the code's own
`_load_unknown_blocks` / `_fanout_target_unknown` explicitly treat as **non-blocking**.
The parent bus's fanout should not be downgraded to `unknown_layout` just because it has
dynamic-index children. On the project's own canonical arbiter fixture, consistency should
not be `unknown` for this reason.

**Root cause**: dynamic-index child nodes are created with an empty `extra` in some paths
(`{…arb_inst.req_i[ptr]}` has `extra {}`), so `classify_node` falls into
`_classify_array_chain` → `_walk_array_root` fails → `unknown_layout`
(`src/sv_query/trace/core/query/query_provenance.py`, `_array_chain_candidate` ~636,
`_classify_array_chain` ~691). `_find_loads` then recurses into these children
(`_dynamic_element_children`), and `_load_unknown_blocks` blocks because the kind is
`unknown_layout` instead of `dynamic_index`. (A top-port dynamic read `sel.a[idx]` has
`extra {"dynamic": true}` yet still classifies `unknown_layout`, so the marker alone does
not prevent the array-chain fallback either.) Safe-by-contract (it says `unknown`, not a
false fact), but over-conservative and it makes a canonical fixture's consistency
incomplete.

---

### F4 — P2: `params <top-level-module>` fails; `scope <top>.parameters` silently empty

**Input** `/tmp/svq_audit3_shared/w1/design.f` (`module top #(parameter N=4, W=8)`), and
the literal documented example `sv_query params top --filelist rtl.f --json`
(`docs/USER_GUIDE.md:69`).

**Commands / actual**:
```
python3 run_cli.py params top --filelist design.f --json -q
  -> {"ok": false, "error": "instance not found", "path": "top", ...}
python3 run_cli.py scope top --filelist design.f --json -q
  -> "parameters": []          // top really has N=4, W=8
python3 run_cli.py ports top …   -> works (resolves `top`)
python3 run_cli.py scope top …   -> works (kind:"instance")
```
**Expected**: `params top` should return `N=4, W=8` (as the guide's generic example
implies), and `scope top.parameters` should list them; `ports`/`scope` already accept the
top module, so `params` rejecting it is inconsistent. A top-level module's parameters are
currently unreachable by **any** command.

**Root cause**: `src/sv_query/cli/core/semantic/params.py:34` (and `scope._params_for`)
match only `tracer._get_adapter().get_module_instances()` by `hierarchicalPath`; the native
instance walker intentionally does not emit the top-level instance
(`src/sv_query/trace/core/native_adapter.py::_walk_instance`: "top-level target 本身不被
emit"). The literal `top` is a real elaborated instance for `scope`/`ports` but absent from
the params source list.

---

## What passed (positive coverage)

- **stats / graph.nodes**: correct node/edge/module counts; `elaboration_errors` surfaced
  explicitly for a missing submodule (`E_ELABORATION_FAILED` + pyslang message).
- **instances / hierarchy / ports / connections / scope**: generate-for expansion
  (`top.gen_alu[0..3].u_alu`) works; per-instance ports/widths correct;
  `params` on sub-instances correct (`W=8, is_overridden=true`).
- **drivers (bit-level)**: verified against hand-derived exhaustive truth tables:
  - `y[3:1]=a[2:0]` → `y[1]←a[0]`, `y[2]←a[1]`; `y[0]=a[0]^b[1]` → `{a[0],b[1]}`
  - `{a,b}` concat, `{a[1:0],b[1:0],a[3:2],b[3:2]}` interleave, `{4{s}}` replication —
    all bit mappings exact.
  - `a<<1`, `a>>2`, `a<<3` constant-shift bit maps exact (`y[1]←a[0]`, `z[5]←a[7]`, …).
  - arithmetic bus (`e=a+b` 9-bit): bit nodes report `unknown` (`bit_node_missing`), not a
    false contradicted — matches documented limitation.
- **loads** on whole-bus copies and single dynamic bit (`a[idx]`) return correct targets.
- **paths / dataflow**: `--directed/--canonical/--all`; bit-level path
  `concat.a[0]→concat.z[6]` verified; `clk→dout` correctly `found:false` / dataflow not
  reachable (CLOCK excluded from data edges).
- **verify claim**: driver depth-1 vs `transitive:true` semantics correct
  (`dout←din` contradicted at depth 1, verified with transitive); reversed path/driver
  claims `contradicted`; clock as data path `contradicted`; bit claims exact.
- **verify consistency**: `reciprocity,bit,connection --full` pass on the multi-module
  generate design (0 violations); connection check passes on the 3-module fixture.
- **controlflow** for `case(op)` on a signal: conditions `op==3'b0/1/10/11/default`
  correct, no warnings; `condition_status=complete`.
- **trace evidence**: points at the right `<=` line and enclosing `always_ff`/`if`.
- **snapshots**: `snapshot save` + `drivers/instances/verify claim/dataflow --from-snapshot`
  all return identical results to live mode; `snapshot list` top-level JSON array correct.
- **GraphSession**: `drivers/loads/paths/dataflow/verify_claim/verify_consistency/
  instances/scope/graph_nodes/graph_edges` all work in one build; `handlers()` exposes 10 ops.
- **single-file mode** (`-f`): self-contained multi-module file (`alu+top`) builds and
  queries identically to the filelist.
- **search**: plain keyword search works; `-f` filelist misuse (`--filelist foo.sv`) gives a
  clear `E_FILELIST_INCOMPLETE`.
- **arbiter runtime**: stats/instances/consistency run cleanly (43 nodes/63 edges); the only
  blemish is F3.

## Notes / not reported

- Nested-ternary partial branch attribution (only outer `BRANCH_TRUE`, no `BRANCH_FALSE`)
  is **documented** (`docs/CONTROL_FLOW.md` "问题 1: 嵌套三元运算符条件"), so not filed.
- Bus-granular arithmetic / dynamic `bus[base +: 8]` placeholder `a[?:?]` not expanded is
  **documented** (`KNOWN_LIMITATIONS.md:271`, `P198.10`); F2 is different (static
  part-select, confident empty).
- `signals` is not a command; `graph nodes` is the surface.
