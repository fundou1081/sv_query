# Independent adversarial semantic verification report — audit 2

Date: 2026-12-24 (Asia/Shanghai)
Worktree: `/tmp/svq_audit_w2` (detached), HEAD `5cc12a546ac0642036125f98b111ba2c6b867a18`.
Code/test/tool tree: `git diff 3cf3972e..HEAD -- src sim tools` is empty (same as the P215.6 code freeze).
Scope: read-only audit; no tracked file modified; no commit; no full canonical. All fixtures/evidence are in `/tmp/svq_audit2/`.

Verdict for this slice: **1 P0, 1 P1, 5 P2** (plus observations below). The P0 is a wrong bit-driver mapping for a normal SystemVerilog construct (ascending destination with a width mismatch). The P1 is a false `verified` claim on a dynamic index.

## Method

- Read `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md`, `docs/validation/P215_6_ACCEPTANCE_EVIDENCE.md`, `docs/BETA_CONTRACT.md`, P215.4c/P215.4d and the P215.6 final review.
- Built small, hand-checkable fixtures under `/tmp/svq_audit2/`; used the clean invocation below for every CLI reproduction:
  `env -i HOME=/Users/fundou USER=fundou PATH=/Users/fundou/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 PYTHONPATH=/tmp/svq_audit_w2/src /Users/fundou/miniconda3/bin/python3 run_cli.py ...`
  from `cd /tmp/svq_audit_w2`.
- Queried `trace fanin` / `trace fanout`, `verify claim`, `verify consistency`, plus Python `UnifiedTracer` for differential bit-layout fuzzing (copy, part-select, literals, shifts).
- Differential oracle: SystemVerilog numeric assignment (LSB-aligned extension/truncation; declaration direction only changes which declared index is a weight bit). Confirmed the main P0 with Verilator 5.048 simulation.
- Did not run the canonical suite or modify any source/tests/tools/docs.

## Findings (severity order)

### F1 — P0 — Width-mismatched ascending destination maps bits in reverse

**Confidence: high (reproduced, hand-checked, simulator-confirmed).**

Fixture `/tmp/svq_audit2/asc.sv`:

```sv
module top(input logic [3:0] a, input logic [0:3] b,
           output logic [0:7] y, output logic [0:3] z);
  assign y = a;
  assign z = b;
endmodule
```

Repro (clean invocation omitted for brevity; shown above):

```bash
python3 run_cli.py trace fanin 'top.y[3]' --file /tmp/svq_audit2/asc.sv --no-cache --json
python3 run_cli.py trace fanin 'top.y[4]' --file /tmp/svq_audit2/asc.sv --no-cache --json
python3 run_cli.py verify claim --file /tmp/svq_audit2/asc.sv \
  --claim '{"type":"driver","signal":"top.y[3]","driver":"top.a[3]"}' --json
python3 run_cli.py verify claim --file /tmp/svq_audit2/asc.sv \
  --claim '{"type":"driver","signal":"top.y[4]","driver":"top.a[3]"}' --json
```

Actual:

- `top.y[0]` -> `top.a[0]`; `top.y[3]` -> `top.a[3]`; `top.y[4..7]` -> `1'b0` (all exact, precision `bit`, no `query_unknown`).
- Claim `top.y[3] <- top.a[3]` => **verified**.
- Claim `top.y[4] <- top.a[3]` => **contradicted**.
- `verify claim --type bit --source top.a[3] --target top.y[3]` => verified.

Expected (SV numeric assignment, `y` is `[0:7]`: `y[0]` is MSB, `y[7]` is LSB):
4-bit `a` zero-extends to 8 bits:

- `y[0..3]` = `1'b0` (high half),
- `y[4]` = `a[3]`, `y[5]` = `a[2]`, `y[6]` = `a[1]`, `y[7]` = `a[0]`.

So `top.y[3]` should be constant 0 and `top.y[4]` should be `top.a[3]`; the two claims above should have the opposite verdicts. A Verilator 5.048 simulation of the same fixture with `a=4'b1000` prints `y=00001000` (`y[4]=1`), confirming `y[4] <- a[3]`.

Root cause (`src/sv_query/trace/core/builder/passes/endpoint_compiler.py:233-236`, `_compile_pair`):

```python
if _is_ascending(graph, edge.dst_end) and len(dst_specs) != len(src_specs):
    # Width-mismatched ascending destinations pair in numeric/declaration
    # order; equal-width ascending vectors stay same-index.
    dst_specs = list(reversed(dst_specs))
```

`endpoint_bit_specs()` already returns LSB-first specs; reversing them makes the destination pair MSB-first for exactly the width-mismatch case. Equal-width ascending destinations are fine (not reversed), which is why the equal-width P198.10 control passes. Literal/repeat destinations use separate code and are also unaffected.

Scope of the defect: any width-mismatched assignment whose destination is an ascending declared signal/range (copy, part-select, signed extension, zero extension, narrowing). It also appears in `fanout`: `trace fanout top.a[3]` on this fixture reports `top.y[3]` (expected `top.y[4]`).

Differential sweep: 90 copy/part-select fixtures, 416 queried bits; 126 mismatches, **all** of the form ascending destination + width mismatch (`fuzz_layouts.py`). Literal sweep (72 fixtures / 360 bits, including ascending and non-zero-LSB ranges) had 0 mismatches. `verify consistency --checks reciprocity,bit --file asc.sv` still reports `verified=true`, `coverage_complete=true`, `total_violations=0`, i.e. this is not caught by the objective consistency check.

Contract basis: P215.6 acceptance §7 C requires signed/zero extension and truncation to be exact bit results; P215.4c row 2 requires accepted typed-IR exact mapping. Width mismatch is a normal SV operation, so this is a wrong answer reachable normally (P0 per `CODE_REVIEW_PROTOCOL.md:131`).

---

### F2 — P1 — `verify claim` reports `verified` for dynamic-indexed drivers/paths

**Confidence: high (direct CLI reproduction against P215.4c row 19 / verify contract).**

Fixture `/tmp/svq_audit2/dyn.sv`:

```sv
module top(input logic [7:0] mem [0:3], input logic [1:0] idx,
           output logic [7:0] y, output logic [7:0] z);
  assign y = mem[idx];
  assign z = mem[1];
endmodule
```

Repro:

```bash
python3 run_cli.py trace fanin top.y --file /tmp/svq_audit2/dyn.sv --no-cache --json
python3 run_cli.py verify claim --file /tmp/svq_audit2/dyn.sv \
  --claim '{"type":"driver","signal":"top.y","driver":"top.mem[idx]"}' --json
python3 run_cli.py verify claim --file /tmp/svq_audit2/dyn.sv \
  --claim '{"type":"path","from":"top.mem[idx]","to":"top.y"}' --json
```

Actual:

- Trace is honest: `top.y` -> `['top.mem[idx]']`, `precision="unknown"`, `dynamic_index=true`, `query_unknown=null`.
- Driver claim -> `status="verified"`, `machine=null`.
- Path claim (with or without explicit nodes) -> `status="verified"`, `machine=null`.

Expected per `docs/dev/P215_4C_TYPED_FIRST_QUERY.md:676` (row 19) and `:805`: a dynamic marker row has `precision=unknown`; claim should return unknown with `unknown_kind` in `{dynamic_index, ...}` (marker-only rows emit no `query_unknown`), never verified/contradicted for the deciding dynamic fact.

Root cause: `src/sv_query/trace/core/query/verification.py:314-345` (`_claim_unknown_info`) checks legacy/layout/connection/missing-contract/packed/runtime/function markers but **not** `extra.dynamic`/`dynamic_index`. `verify_driver` then reaches membership (`verification.py:470-485`) and returns verified; `verify_path` only checks layout/connection (`verification.py:626-655`). `_bit_node_unknown` (`verification.py:711-725`) has a dynamic guard, but only for the `bit` claim path; whole-bus driver/path claims do not use it.

This is a silent false `verified` for the most common dynamic-read shape. Required contract behavior is unknown, not verified.

---

### F3 — P2 — Accepted-IR bitwise/ternary exactness depends on unrelated assignments that happen to materialize source-bit nodes

**Confidence: medium-high (behavior reproduced; existing tests pin both sides).**

Fixture `/tmp/svq_audit2/and_only.sv`:

```sv
module top(input logic [7:0] a, b, output logic [7:0] yand);
  assign yand = a & b;
endmodule
```

- `trace fanin 'top.yand[3]'` -> `drivers=[]`, `precision="unknown"`, `query_unknown.kind="legacy_expression_mapping"`, `resolution="exact"`.
- Add two unrelated outputs/assignments (`assign ta = a[3]; assign tb = b[3];`, fixture `/tmp/svq_audit2/and_control2b.sv`) and the _same_ query becomes exact: `drivers=['top.a[3]','top.b[3]']`, `precision="bit"`, `driver_count=2`, no unknown.
- Same for a ternary: `assign ytern = en[0] ? a : b;` gives `top.ytern[3]` unknown legacy when `a[3]/b[3]` are not otherwise in the graph; adding unrelated `a[3]`/`b[3]` uses makes it exact.

Expected per P215.4c row 2 (`:659`) and the P215.6 F1 re-pin `test_expr_bit_mapping::test_bitwise_same_index` ("Signal-only bitwise ops are exact same-index"): an accepted IR mapping on an existing semantic bit node should be exact. The added `ta/tb` are semantically unrelated; exactness should not depend on them.

Mechanism: `src/sv_query/trace/core/builder/passes/endpoint_compiler.py:733-760` — `_materialize_dst_and_consts` only creates destination/constant nodes. Its caller's docstring says "destination/constant/source bit nodes", but no source-bit nodes are created by `materialize_expression_facts`. `expr_bit_mapping.py:444-465` names `top.a[3]`/`top.b[3]`; `signal_traversal.py:617-625` turns a mapped id that is absent from the graph into `legacy_expression_mapping`. This makes exactness non-compositional and produces a false unknown for supported `& | ^ ~` / ternary bit queries.

Caveat for the lead: the behavior without source bits is pinned by `sim/tests/unit/test_p215_4c_typed_first_query.py:870-894` (`test_f_confidence_and_detailed_unknown`, expects `legacy_expression_mapping`), while `sim/tests/regression/test_expr_bit_mapping.py:46-56` re-pins exact same-index using a fixture that manually adds `t=a[3]; u=b[3];`. So the repo currently pins two contradictory outcomes depending on whether the source bit nodes already exist. This is a contract/test inconsistency as well as a query completeness gap.

---

### F4 — P2 — Exact no-dependency shift bit reports `drivers=[]` but `driver_count=1`

**Confidence: high (direct contradiction in one JSON row).**

Fixture `/tmp/svq_audit2/shift_only.sv`:

```sv
module top(input logic [7:0] a, output logic [7:0] y);
  assign y[7] = a << 2;
endmodule
```

Repro:

```bash
python3 run_cli.py trace fanin 'top.y[7]' --file /tmp/svq_audit2/shift_only.sv --no-cache --json
```

Actual: `drivers=[]`, `count=0`, `precision="bit"`, `resolution="exact"`, `query_unknown=null`, `driver_conflict="none"`, but **`driver_count=1`**.

Semantics: `a << 2` has bit 0 = 0, so the 1-bit LHS `y[7]` is constant 0. The no-dependency accepted-IR outcome is allowed by P215.4c row 2 (EXACT/NO_DEPENDENCY, no fabricated ids) — that part is defensible. But P215.4c §3.2 `:744-746` defines `driver_count` as the distinct exact driver identities in the exact subset; with `drivers=[]` it must be 0 (or the query should emit `1'b0` as the constant driver). The current row is internally contradictory and reports a non-zero driver count for an empty driver list.

Mechanism: the trace row's stats path (`trace_common.py:510-517`, `_bit_driver_sets` → `_parent_edge_counts` at `:397-419`) conservatively counts the parent expression edge (`parent_edge_counts=1`) while traversal maps the bit to the empty source set (`signal_traversal.py:641-649` plan none). `trace.py:574-595` then combines `facts.items` (empty) with `stats.count` (1).

---

### F5 — P2 — A dynamic _read_ taints unrelated static reads of sibling array elements (false unknown)

**Confidence: medium (conservative over-taint; no doc/test explicitly blesses dynamic-read taint of static siblings).**

Fixture `/tmp/svq_audit2/dyn.sv` (same as F2):

```sv
module top(input logic [7:0] mem [0:3], input logic [1:0] idx,
           output logic [7:0] y, output logic [7:0] z);
  assign y = mem[idx];
  assign z = mem[1];
endmodule
```

- `trace fanin top.z` -> drivers `['top.mem[1]']`, `precision="unknown"`, `dynamic_index=true`, `query_unknown=null`, `resolution="exact"`.
- `trace fanin 'top.z[0]'` -> drivers `['top.mem[1][0]']`, `precision="unknown"`, `dynamic_index=true`.
- Control `/tmp/svq_audit2/dyn_static_ctrl.sv` (identical but without `y = mem[idx]`): `top.z` -> `precision="bus"`, `dynamic_index=false`; `top.z[0]` -> `precision="bit"`, `dynamic_index=false`.

`mem[1]` is a statically indexed read from a read-only input array; the dynamic read of `mem[idx]` elsewhere does not determine its value. This is a false `unknown` caused by taint inheritance.

Mechanism: `marking.py:624-633` marks data flow including the array base/seed; for a dynamic **read**, `mark_dynamic_provenance` marks `top.mem` `extra.dynamic=true` (C-190 actually says "dynamic element edge taints element/base/dst"). Then `trace_common.py:245-255` `node_or_parent_dynamic()` climbs from the static element `top.mem[1]` to the dynamic parent `top.mem`; `trace.py:483-484` sets `dynamic_index` and `trace.py:543-544` forces `precision="unknown"`.

Do not confuse this with the intended dynamic-**write** rule: `sim/tests/cli/test_trace_dynamic_index.py:135-139` explicitly says a dynamic write (`always_comb mem[i]=d`) may taint a static read. This fixture has **no write** to `mem`, only an input read; the static sibling should remain exact. Also `sim/tests/cli/test_trace_dynamic_index.py` only tests a fully static array (no dynamic access), so this case is unpinned.

---

### F6 — P2 — Packed-struct 1-bit member is reported unknown despite an exact direct constant driver (whole-struct concat)

**Confidence: high that it reproduces; medium that the contract requires exact (row 9 says complete packed-member bit exact or unknown by edge mapping).**

Fixture `/tmp/svq_audit2/struct3.sv`:

```sv
typedef struct packed { logic [3:0] f; logic g; } s_t;
module top(input logic [3:0] a, output logic [3:0] y,
           output logic [4:0] w, output logic g);
  s_t s;
  assign s = {a, 1'b1};
  assign y = s.f;
  assign w = s;
  assign g = s.g;
endmodule
```

- `trace fanin top.s.g` -> drivers `["1'd1"]`, `precision="unknown"`, `query_unknown.kind="unsupported_expression_mapping"`, `dependencies=["1'd1"]`.
- The bit child `trace fanin 'top.s.g[0]'` -> `["1'b1"]`, `precision="bit"`, no unknown.
- The graph does contain an exact direct typed edge `1'd1 -> top.s.g` (LiteralRef src_end), plus the parent bus edge from the concat.

Expected per P215.4c row 9 (`:666`): a complete packed-member bit (`top.s.g`, pbs=pbe=0) is a semantic bit exact (or explicit unknown only by edge mapping rows 3-6). Its direct typed constant edge is exact, so the parent concat's mapping should not inject `unsupported_expression_mapping`.

Mechanism: `signal_traversal.py:669-712` `_trace_parent_bit_drivers` sees the parent concat candidates; candidate `1'd1 -> top.s` has a parent literal edge whose `_expr_source_bits_outcome` returns `(None, "unsupported_expression_mapping")` (because the parent edge's literal src is parsed differently from the direct constant), and the unknown absorbs the row even though the direct typed edge is exact. Reproduced identically with continuous and `always_comb` whole-struct concat; a plain `always_comb s.g=1'b1` control is exact.

---

### F7 — P2 — Packed-multidimensional element source loses per-bit mapping (`y = p[0]`)

**Confidence: medium (reproduced; this is the multidim-packed element area the audit was asked to cover).**

Fixture `/tmp/svq_audit2/mdim2.sv`:

```sv
module top(input logic [3:0] a, b, output logic [3:0] y, output logic [3:0] z);
  logic [3:0][3:0] p;
  assign p[0] = a;
  assign p[3] = b;
  assign y = p[0];
  assign z = p[3];
endmodule
```

- `trace fanin 'top.p[0][3]'` -> `['top.a[3]']` exact bit (positive control).
- `trace fanin 'top.y[3]'` -> `[]`, `precision="unknown"`, `query_unknown.kind="unsupported_expression_mapping"`, `resolution="exact"`.
- `trace fanin 'top.y[0]'` -> `['top.a', 'top.p[0]']`, `precision="bus"`, `coarse_fallback=true` (not a bit mapping; the whole element + its bus source).
- `trace fanin top.y` -> `['top.a', 'top.p[0]']`, precision bus.

Expected: `y = p[0]` should map `y[3]` to `top.p[0][3]` (then transitively `top.a[3]`), or at minimum be consistently explicit unknown for all bits; currently bit 0 returns coarse bus drivers while bits 1..3 return unknown. `top.p[0]` has `extra={layout_source:semantic, ref_select:element, layout_ref:top.p[0]}` but no `array_element` flag; `expr_bit_mapping._bit_base` (`:225-233`) returns its parent `top.p` as the base for mapped ids, and `_source_is_bus` (`:513-516`) treats it as a non-bus source. In this fixture the IR source bounds also see `bit_start=0,bit_end=0` for the element, so bits 1..3 fail `_ir_matches_edge_source` (`:401-413`) → unsupported unknown; bit 0 maps to the whole element `top.p[0]` instead of a bit.

This is either a false unknown / lost precision for packed-multidim element sources, or a documented scope boundary that the contracts should state. It is not a new false `verified` (the coarse result is explicitly marked `coarse_fallback=true`).

---

## Positive checks (what held)

- Reproduction of the P215.6 §7 C probes: signed extension `xtop.iy[7] -> xtop.ia[2]`, zero extension `ztop.iy[7] -> 1'b0`, truncation `ttop.iy[2] -> ttop.ia[2]`, literal `ltop.y[1] -> 1'b1` / `y[2] -> 1'b0`, repeat `ltop.r[3] -> ltop.b[1]` / `r[0] -> ltop.b[0]`. All 7 exact in `/tmp/svq_audit2/accept.sv`.
- Literal layout sweep: 72 fixtures / 360 bits over descending, ascending, non-zero-LSB ranges, signed/unsigned literals (4'sb1000, 4'sd8, 8'hA5, 8'd171, 2'sb10): 0 mismatches vs hand-computed SV values; signed literal extension correct (e.g. 4'sb1111 -> all 1s, 4'sd8 -> 8'hF8 pattern).
- Copy/part-select sweep: all non-ascending-width-mismatch cases correct (equal-width ascending, ascending source to descending destination, non-zero-LSB [7:4]/[4:7] ranges, slices).
- Structural positives: wrapper `top.y[0]` -> `['top.a[0]', 'top.u.a[0]']`, generate `top.y[3]` -> `['top.a[3]']`, packed struct docs-style `top.s.f[1]` -> `d[1]`, `top.s.g` from `always_comb s.g=1'b1` -> `1'b1` exact.
- Multiple drivers: `assign w=a; assign w[3]=b[4]` -> whole `[top.a, top.b[4]]`, `w[3]` -> `[top.a[3], top.b[4]]`, `w[2]` -> `[top.a[2]]`; `assign t=a; assign t[1:0]=b[1:0]` -> `t[1]` `[a[1],b[1]]`, `t[2]` `[a[2]]`; conditional whole `m` conflict `proven_exclusive_2state`, conditional_drivers true; procedural `if/else` bit `y[1]` preserves `sel`/`!sel` conditions and `proven_exclusive_2state`. No false exact found in these.
- `trace` itself honestly marks the dynamic read (`precision=unknown`, `dynamic_index=true`); the failure is only the claim projection (F2).
- P215.6 final review's P0=0/P1=0 verdict is for the frozen tree; all findings above are in that frozen code (HEAD code/test/tool equals `3cf3972e`).

## Observations

- `verify consistency --checks reciprocity,bit --file /tmp/svq_audit2/asc.sv` returns `verified=true`, `coverage_complete=true`, `total_violations=0`. It validates node metadata/reciprocity, not the endpoint-compiler source mapping, so even the P0 wrong mapping passes.
- Continuous ternary bit queries (`top.m[1]` for `assign m = sel ? a : b`) return correct bit sources but lose `condition` metadata and report `driver_conflict="possible"` rather than proven exclusivity; existing test `test_p215_3_2d_constant_repeat.py:700+` pins bit-level ternary conflict as `possible`, so I did not treat it as a new bug. Procedural if/else bit queries do retain conditions.
- All saved JSON evidence: `/tmp/svq_audit2/evidence/` (`asc_y3.json`, `dyn_claim_verified.json`, `dyn_static_z.json`, `shift_y7.json`). Probe scripts and fixtures are under `/tmp/svq_audit2/`.
- No source change, no tracked file touched: `git status --porcelain` in `/tmp/svq_audit_w2` was empty after all probes.

## Suggested priority for the lead

1. F1 (P0) — width-mismatched ascending destination reversal in `endpoint_compiler._compile_pair`; fix and re-audit; the same path produces false `verified` claims.
2. F2 (P1) — dynamic-index marker missing from `verify_driver`/`verify_path` unknown guard; should return unknown (marker-only, no `query_unknown`).
3. F3/F4/F5/F6/F7 (P2) — accepted-IR source-bit materialization, stats consistency, dynamic-read over-taint, packed-member concat false unknown, packed-multidim element mapping.
