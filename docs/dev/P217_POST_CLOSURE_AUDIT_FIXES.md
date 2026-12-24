# P217 — post-P215.6 independent audit P0/P1 fix design card

Date: 2026-12-24
Revision: **r2** (responds to independent design review r1 at `e74e54fb`, verdict NOT READY
P0=0/P1=5/P2=4; see `/tmp/p217_design_review.md`). r2 closes P1-A..P1-E and P2-F..P2-I.
Status: **CLOSED at 50090985** (code freeze 782da7ab); see §16 final closure. (The containing commit `e74e54fb` bumped PLAN r167→r168 and edited
`docs/INDEX.md`; that is scheduler bookkeeping by another worker, not this design worker —
see P2-I resolution in §15.)
Branch: `worker/p217-design` @ base `894ef65e` (PLAN rev167).
Profile: [`issue_fix`] (P0 first) + bounded `arch_update` semantics for the two structural P1s;
upstream [P215.6 acceptance](P215_6_END_TO_END_ACCEPTANCE.md) §7,
[issue register](P215_POST_CLOSURE_AUDIT_ISSUES.md), and the four raw audit reports under
`docs/validation/2026-12-24_P215_POST_CLOSURE_AUDIT_*.md`.

> This card records **what is wrong, how it was independently re-verified in this tree, the
> exact minimal fix, the variant matrix, the oracle, and the gates**. It does **not** claim the
> P0/P1 fixed, does **not** weaken any test, and does **not** edit
> source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX. P2 findings stay in the P218 register.
>
> r2 highlights (details inline): Q01 also rewrites **graph bit edges** and requires a
> `GRAPH_SEMANTICS_VERSION` bump + justified baseline/fingerprint recapture (P1-A/P1-B/P1-C);
> Q02 must emit a **marker-only** unknown shape (no `query_unknown`, P1-D); I01 must publish an
> exact path/hop contract where every reported hop is a real data edge (P1-E).

---

## 0. Task card

```text
goal:              close exactly the 7 audit P0/P1 findings (P0=1, P1=6) with contract-consistent
                   root-cause fixes and independent semantic evidence; leave P2 to P218.
inputs:            base 894ef65e; PLAN rev167 P217/P218; issue register; 4 audit reports;
                   P215.6 acceptance §7; P215.4c decision rows; P215.5 snapshot contract.
scope (exactly):   AUDIT-Q01 (P0), Q02, S01, C01, C02, I01, I02 (P1).
out of scope:      all 24 P2s (P218 register); new features; full Verilator parameterization
                   (P218 hardening); registry/INDEX bookkeeping (scheduler).
deliverables:      this card only (design + fixtures + oracle plan + gate/review plan).
forbidden:         --no-strict; skip/xfail masking; blind golden/baseline re-pin; string/regex
                   heuristics for semantics; a second authority beside the named single fix site;
                   changing a contract to match a bug; calling a fixture "wrong" without an
                   independent oracle record.
```

Severity rule reference: `CODE_REVIEW_PROTOCOL.md:131` (wrong answer reachable by a normal
construct = P0; false `verified` = P1).

---

## 1. Method — independent read-only re-verification in this tree

The audit reports were treated as leads, not proof. Each cause below was re-run against
**this** worktree (`PYTHONPATH=src python3 run_cli.py ...`, `UnifiedTracer`), and the P0 was
additionally checked against a **Verilator 5.048** simulation used only as an oracle (read-only).

Probe environment:

```text
python 3.11.4, pyslang 11.0.0, verilator 5.048
probe fixtures under /tmp/p217probe/ (not tracked)
```

Representative commands (all read-only; `--no-cache`):

```bash
PYTHONPATH=src python3 run_cli.py drivers 'top.y[3]' --file /tmp/p217probe/asc.sv --json --no-cache
PYTHONPATH=src python3 run_cli.py drivers 'top.y[4]' --file /tmp/p217probe/asc.sv --json --no-cache
PYTHONPATH=src python3 run_cli.py loads   'top.a[3]'  --file /tmp/p217probe/asc.sv --json --no-cache
PYTHONPATH=src python3 run_cli.py verify claim --file /tmp/p217probe/asc.sv \
  --claim '{"type":"driver","signal":"top.y[4]","driver":"top.a[3]"}' --json
PYTHONPATH=src python3 run_cli.py verify claim --file /tmp/p217probe/dyn.sv \
  --claim '{"type":"driver","signal":"top.y","driver":"top.mem[idx]"}' --json
printf '%s\n' '{"op":"verify_consistency","checks":[]}' \
  | PYTHONPATH=src python3 run_cli.py session --serve \
      --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
PYTHONPATH=src python3 run_cli.py paths top.a top.y --file /tmp/p217probe/part_select.sv --directed --json
PYTHONPATH=src python3 run_cli.py dataflow analyze top.a top.y --file /tmp/p217probe/part_select.sv --json
```

Probe outcomes are recorded in each dossier (§2). The P0 oracle (Verilator) output:

```text
asc.sv  (logic [3:0] a; logic [0:7] y; assign y=a)
  a=4'b1000  ->  y=8'b00001000  => y[3]=0, y[4]=1
  a=4'b0001  ->  y=8'b00000001  => y[7]=1
sext.sv (logic signed [3:0] a; logic [0:7] y; assign y=a)
  a=4'sb1000 -> y=8'b11111000  => y[0]=1, y[3]=1, y[4]=1
p2.sv   (logic [0:7] a; logic [0:1] y0; assign y0=a[2:5])
  a[4]=1 -> y0[0]=1 ; a[5]=1 -> y0[1]=1
```

---

## 2. Verified root-cause dossiers

Each dossier: severity · authority site · minimal input · actual · expected · why · introduced.

### 2.1 AUDIT-Q01 (P0) — width-mismatched ascending destination mapped LSB↔MSB reversed

- **Site (single authority):** `src/sv_query/trace/core/builder/passes/endpoint_compiler.py:233-236`
  in `_compile_pair`:
  ```python
  if _is_ascending(graph, edge.dst_end) and len(dst_specs) != len(src_specs):
      dst_specs = list(reversed(dst_specs))
  ```
- **Minimal input:** `logic [3:0] a; logic [0:7] y; assign y = a;`
- **Actual (verified):** `top.y[3] <- top.a[3]`, `top.y[4] <- 1'b0`; fanout `top.a[3] -> top.y[3]`;
  claim `y[3]<-a[3]` = **verified**, `y[4]<-a[3]` = **contradicted**.
- **Expected (Verilator + SV numeric assignment):** `y[3] = 0`, `y[4] <- a[3]`;
  fanout `a[3] -> y[4]`; claims swap.
- **Why:** `endpoint_bit_specs()` already returns **LSB-first** specs for both ascending and
  descending declarations (`_bit_id`, `endpoint_compiler.py:76-123`; ascending `index=lsb-k`).
  Numeric assignment is LSB-aligned, so a plain `zip(src_specs, dst_specs)` plus a high-side
  fill is correct. Reversing the already-LSB-first destination makes a width-mismatched
  ascending destination pair MSB-first. Equal-width ascending is unaffected only because the
  `len(...) != len(...)` guard excludes it — **the guard is the special case, not the fix**.
- **Introduced by:** `70028612` ("F8 ascending destination pairing") added the unconditional
  reversal; `576c67da` narrowed it to the width-mismatch case and re-pinned
  `test_p198_10` (`top.b[1]` → `top.b[0]`) but **left the reversed source mapping `top.a[5]`**.
  So the P0 is the surviving half of the F8 "fix" plus the canonical-triage re-pin that froze it.
- **Not query-time-only (r2 / P1-A):** the compiled `BitMapping`s are materialized into the
  graph as **bit nodes and edges** by `apply_endpoint_edge` (`endpoint_compiler.py:592-610`;
  callers in the builder passes). Probe on `asc.sv` shows the committed graph edge set contains
  `top.a[3] -> top.y[3]` and `1'b0 -> top.y[4..7]` today; after removing the reversal the same
  edge set contains `top.a[0] -> top.y[7] … top.a[3] -> top.y[4]` with zeros on `y[0..3]`.
  Therefore Q01 changes **graph content**, not just a query projection, and:
  - the r1 claim "baseline content-neutral / must not change" is **withdrawn**;
  - a `GRAPH_SEMANTICS_VERSION` bump is required or a warm cache keeps serving the wrong edges
    (`build_identity.py:15`; manifest gate `unified_tracer.py:568-569`; hydrate forces fresh
    provenance `:588-627`);
  - graph baselines and the graph-fingerprint baseline must be handled explicitly (§7.1, §11).
- **Variant scope (all wrong today, all fixed by removing the reversal):** zero-extension,
  truncation, signed-extension fill, part-select source, non-zero-LSB ranges, fanin, fanout,
  driver/path/bit claims, and the graph bit-edge set. Controlled correct variants: equal-width
  ascending, descending destination, literal/repeat destinations, and expression/bitwise
  destinations (which use `expr_bit_mapping._dst_ir_bit`, not `_compile_pair`; Q01-11 in §5.1).

### 2.2 AUDIT-Q02 (P1) — dynamic-index driver/path claim falsely `verified`

- **Site:** `src/sv_query/trace/core/query/verification.py:314-345` `_claim_unknown_info`
  (no dynamic guard). `verify_driver` reaches membership (`:433-487`); `verify_path` uses
  `_direct_path_unknown`/`_reachable_path` (`:546-575`, `:618-624`) with layout/connection only.
  `_bit_node_unknown` (`:711-725`) has a guard, but only the `bit` claim path uses it.
- **Minimal input:** `logic [7:0] mem [0:3]; logic [1:0] idx; assign y = mem[idx];`
- **Actual (verified):** trace `top.y` → `['top.mem[idx]']`, `precision=unknown`,
  `dynamic_index=true`; but driver claim `y<-top.mem[idx]` = **verified**, path claim
  `top.mem[idx] -> top.y` = **verified**, `machine=null`.
- **Expected (P215.4c row 19, `P215_4C_TYPED_FIRST_QUERY.md:666`/`:805`):** marker-only dynamic
  row returns **unknown** with `unknown_kind="dynamic_index"` and **no `query_unknown`**;
  never verified/contradicted for the deciding dynamic fact.
  `MARKER_ONLY_KINDS = {dynamic_index, function_call, runtime_system_call}`
  (`query_provenance.py:73`); `unknown_dict(..., emit_marker_only=False)` (`:145-149`) already
  suppresses these, and `_bit_node_unknown` (`verification.py:722-724`) emits `unknown_kind`
  with **no** `query_unknown`. r2 must match that exact shape (P1-D).
- **Why:** the claim-projection guard set omits the semantic dynamic marker. Semantic evidence
  exists without a name heuristic: `top.mem[idx]` carries `extra={array_element, dynamic_element,
  dynamic}`, `top.y` carries `extra.dynamic=True`.
- **Introduced by:** P215.4c claim refactor; guard list was never extended with `dynamic`.

### 2.3 AUDIT-S01 (P1) — `from_json`/`from_dict` roundtrip launders legacy provenance to fresh

- **Site:** `src/sv_query/trace/core/graph/models.py:937-1123` `from_dict` builds `cls()`
  (fresh defaults, `:519-553`) and never applies provenance; only `load_snapshot`
  (`:1165-1174`) calls `apply_snapshot_provenance` (`:109-119`). `to_json`/`from_json`
  (`:1126-1139`) route through `from_dict`. `_save_authority_markers` (`:95-107`) correctly
  **omits** markers for a legacy graph.
- **Minimal input:** load a marker-less snapshot → `to_json()` → `from_json()`.
- **Actual (verified):**
  `g1.legacy_expression_ir=True` after load → `g2=SignalGraph.from_json(g1.to_json())` →
  `legacy_expression_ir=False`, `expression_ir_authority='p215.5-ir-v1'`.
- **Expected (P215.5 D11/I7, `P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md:37,243`; D3):** absence of a
  current marker means legacy on **every** deserialization path; a marker-less payload must
  stay legacy, and IR-sensitive results stay `legacy_expression_mapping`.
- **Why:** absence is serialized correctly (markers omitted) but re-interpreted by `from_dict`
  as "default fresh". The no-launder invariant was enforced only in `load_snapshot`.
- **Cache-hit scope (r2 / P2-F):** the warm-cache path is deliberately **fresh by cache
  identity**, not a generic `from_dict` consumer: `unified_tracer.py:588` calls `from_dict`,
  then `:590-627` explicitly re-stamps every authority marker fresh and comments "hydrate does
  not inspect markers". So the S01 fix is shadowed safely there and must **not** be described as
  "from_dict is the only load-side authority". The cache path stays fresh-by-identity; the
  `from_dict` fix is the launder fix for the public `to_json`/`from_dict` roundtrip and for
  `load_snapshot`'s delegated decision. `snapshot_manager.compare`'s `from_dict` (`:359-360`) is
  provenance-irrelevant (diff ignores flags). A cache-hit matrix row is required (§5.3 S01-8).
- **Note:** AUDIT-S02 (v1 envelope carrying a current IR marker) remains **P2/P218**; it needs
  envelope-version awareness that `from_dict` does not have. S01 fix must not attempt S02.

### 2.4 AUDIT-C01 (P1) — session `verify_consistency` with explicit `checks: []` silently runs `connection`

- **Site:** `src/sv_query/graph_session.py:422`
  `checks=request.get("checks") or ("connection",)`.
- **Minimal input:** `{"op":"verify_consistency","checks":[]}` over `session --serve`.
- **Actual (verified):** `ok:true`, `verified:true`, `coverage_complete:true`,
  `checks=[connection pass]`. Direct `GraphSession(checks=[])` (same tree) → `checks==[]`,
  `verified=False`, `coverage_complete=False`; CLI `--checks ''` → usage error.
- **Expected:** an explicitly selected empty set verifies nothing; only an **absent** key
  defaults to `connection`. Contract: `P199.4` `test_empty_check_set_is_not_verified`.
- **Why:** truthiness coercion conflates "absent" with "empty".

### 2.5 AUDIT-C02 (P1) — session `drivers`/`loads` unknown target returns `ok:true,count:0`

- **Site:** `_query_projection` (`graph_session.py:215-270`) returns `rows=[]` with
  `resolution='not_found'`; `drivers`/`loads` (`:272-311`) wrap it as success.
- **Minimal input:** `{"op":"drivers","signal":"Scheduler_minimal.zzz_no_such"}`.
- **Actual (verified):** `ok:true`, `drivers:[]`, `count:0`, `resolution:not_found`,
  `precision:unknown`; `loads` identical. CLI for same input → `ok:false`,
  `errors[].error_code=E_SIGNAL_NOT_FOUND` (hybrid failure).
- **Expected (`BETA_CONTRACT.md:90-96`, `QUERY_PROTOCOL_EN.md:18-19`):** unknown target is a
  failure; `ok` (the first field consumers read) must be `false` with
  `E_SIGNAL_NOT_FOUND` (ambiguous → `E_SIGNAL_AMBIGUOUS`); **resolvable** unknown-layout
  targets keep `ok:true` + `query_unknown`.
- **Why:** session projects `resolution` instead of raising; `paths` already raises
  `SignalNotFoundError` (`:317-320`), so the op set is internally inconsistent.

### 2.6 AUDIT-I01 (P1) — `paths --directed` false-negative vs `dataflow analyze`

- **Site:** `src/sv_query/trace/core/module_instance_graph.py:347-398` `PathResolver._neighbors`
  walks direct graph adjacency only; `find_path` BFS `:458-469`.
  `src/sv_query/trace/core/graph/dataflow.py:478-522` expands bus endpoints into BIT_SELECT
  child/member candidates (`_get_bit_select_children`/`_get_bit_select_members`, the second a
  duplicate of the first).
- **Minimal input:** `logic [7:0] a; logic [3:0] y; assign y = a[5:2];`
- **Actual (verified):** `paths --directed top.a top.y` → `found:false`, `path:null`;
  `dataflow analyze top.a top.y` → `is_reachable:true`, `paths_count:1`.
- **Expected (invariant A, `test_path_directed_parity.py:71`, `KNOWN_LIMITATIONS.md:128`):**
  both surfaces agree for the same pair. Sweep at base: 105/8356 top-level pairs, all
  `paths=false` while `dataflow=true`.
- **Why:** after P215 per-bit edges many bus→bus shapes have no whole-node DRIVER edge; dataflow
  normalizes endpoints into bit candidates, PathResolver does not. The two bit-select helpers
  are duplicated inside dataflow — a single shared expansion is needed before PathResolver can
  reuse it.
- **Output contract is part of the fix (r2 / P1-E):** reachability parity alone is insufficient.
  For `a→y` on the part-select fixture the only real data hop is `a[5] -> y[0]`; "fold both
  endpoint hops" would report `[a, y]`, whose single segment `a→y` is **not** a
  DRIVER/CONNECTION edge and whose `hop_count=1` would misrepresent normalization as a data hop.
  r2 therefore fixes the exact `paths` path/hop contract in §7.7, not just the boolean.

### 2.7 AUDIT-I02 (P1) — snapshot/cache roundtrip changes path/dataflow evidence (edge-order drift)

- **Site:** `src/sv_query/trace/core/graph/models.py:862-864` `to_dict` iterates
  `for src, dst in self.edges()` (NetworkX node-adjacency order) instead of true edge-insertion
  order; `from_dict` re-adds in that order (`:1009`). Consumers that depend on insertion order:
  `PathResolver.find_path` BFS (`module_instance_graph.py:458-469`) and `DataFlowGraph`
  equal-score first-wins dedup (`dataflow.py:158-175`, `:940`) plus predecessor-based member
  expansion (`dataflow.py:517-522`).
- **Minimal input:** `logic [3:0] d; logic [1:0][3:0] p; always_comb {p[0]=d; p[1]=d}`;
  `dataflow analyze top.d top.p` live vs `--from-snapshot`.
- **Actual (verified):**
  - live: path segment `to_signal=top.p[0]`; snapshot: `to_signal=top.p[1]`.
  - in-process: `list(g.predecessors('top.p')) == ['top.p[0]','top.p[1]']` (live) but
    `['top.p[1]','top.p[0]']` after `from_dict(json.loads(json.dumps(g.to_dict())))`.
- **Expected:** snapshot reload / warm cache is an optimization; same source + query must return
  the same deterministic evidence. Base sweep: 120/5492 path pairs, 13/4176 dataflow pairs.
- **Why:** `nx.edges()` groups by node order, not by the order edges were actually added, so the
  serialized order loses true insertion order; reload then yields a different in-edge order for
  a shared destination, and first-wins consumers pick a different path. This is an
  edge-**ordering** defect, not a semantic-mapping defect.

---

## 3. Semantic Rule Card

Inherited from P215 root §2/§7 and P215.4c; binding for P217:

```text
S1  EndpointCompiler is the only DRIVER bit-edge producer for pair/literal/repeat mappings.
S2  Bit identity is LSB-first and declaration-direction only changes which declared index is
    the weight bit; numeric assignment is always LSB-aligned. No producer may re-order an
    already-LSB-first spec list.
S3  Unknown is explicit; marker-only dynamic rows are unknown for claims, never verified, and
    emit unknown_kind WITHOUT query_unknown (MARKER_ONLY_KINDS shape, P215.4c row 19).
S4  Deserialization is provenance-preserving on the public roundtrip: absence of a current
    authority marker means legacy on from_dict / from_json / load_snapshot / SnapshotManager.
    The warm-cache hydrate path is a separate, intentional "fresh by cache identity" path
    (manifest graph_semantics matched) and is excluded from this rule; a semantics change must
    bump that identity so stale caches miss.
S5  One surface contract for query failure: unknown target => failure (ok:false,
    E_SIGNAL_NOT_FOUND / E_SIGNAL_AMBIGUOUS); explicitly empty selection => nothing verified.
S6  paths --directed and dataflow analyze must agree on reachability for the same pair, and the
    reported path must not fabricate a non-data hop.
S7  Snapshot reload / cache hit is an optimization: byte/logic content may be stored once, but
    the same source + query returns identical evidence regardless of representation.
S8  Semantic decisions use pyslang semantic markers/metadata, never id/name regex heuristics
    (AGENTS rule 11/15). This card does not use a name heuristic for any fix.
S9  A change to serialized graph *content* must bump GRAPH_SEMANTICS_VERSION so pre-change
    caches miss; a change to serialized *order only* must not silently invalidate an
    order-insensitive gate (fingerprint is canonicalized) but must be covered by a determinism
    test.
S10 Pre-fix snapshots are point-in-time artifacts: they remain wrong by design and are not
    silently corrected or re-stamped.
```

---

## 4. State axes

| Axis | Values exercised in P217 | Where it matters |
|---|---|---|
| Declaration direction | ascending `[0:N]`, descending `[N:0]`, non-zero LSB `[7:4]`/`[4:7]` | Q01 |
| Width relation | dst=src, dst>src (extend), dst<src (truncate) | Q01 |
| Signedness | unsigned zero-extend, signed sign-extend, literal fill, repeat | Q01 |
| Surface | `drivers`, `loads`, `verify claim` (driver/bit/path), fanin/fanout | Q01, Q02, C02 |
| Precision/provenance | exact, unknown-layout, legacy-IR, dynamic marker (marker-only) | Q02, S01 |
| Deserialization entry | `from_dict`, `from_json`, `load_snapshot`, `SnapshotManager.save→load`, cache hit (fresh-by-identity, explicit) | S01 |
| Selection presence | key absent, `[]`, `None`, unknown check name | C01 |
| Target resolution | exact, not_found, ambiguous, bit_unknown, unknown_layout | C02 |
| Path representation | live, JSON roundtrip, cache hit, `--from-snapshot` | I01, I02 |
| Path endpoint | bus endpoints needing no normalization vs bus endpoints requiring bit normalization | I01 |
| Graph serialization | edge content (Q01) vs edge order only (I02) vs cache identity (`GRAPH_SEMANTICS_VERSION`) | Q01, I02 |
| Endpoint shape | whole bus, part-select, bit, packed array element, struct member | I01 |

---

## 5. Deterministic variant matrix

Legend: **B** = must fail before fix, **A** = required after fix, **C** = control unchanged.

### 5.1 AUDIT-Q01 matrix

| # | Fixture | Kind | Before (actual) | After (required) | Oracle |
|---|---|---|---|---|---|
| Q01-1 | `[3:0] a → [0:7] y` zero-extend | B | `y[3]<-a[3]`, `y[4]<-0` | `y[3]<-0`, `y[4]<-a[3]` | Verilator |
| Q01-2 | `[7:0] a → [0:3] y` truncate | B | `y[0]<-a[0]` | `y[0]<-a[3]`, `y[3]<-a[0]` | LSB-align |
| Q01-3 | `signed [3:0] a → [0:7] y` sign-extend | B | `y[0]<-a[0]` | `y[0..3]<-a[3]`, `y[4]<-a[3]` | Verilator |
| Q01-4 | `[0:7] a; [0:1] y0; assign y0=a[2:5]` | B | `y0[0]<-a[5]`,`y0[1]<-a[4]` | `y0[0]<-a[4]`,`y0[1]<-a[5]` | Verilator |
| Q01-5 | `[0:7] a; [0:1] y0; assign y0=a[4:7]` non-zero-LSB | B | reversed | LSB-aligned | Verilator |
| Q01-6 | fanout of Q01-1 `a[3]` | B | `-> y[3]` | `-> y[4]` | same |
| Q01-7 | driver/path/bit claim Q01-1 | B | `y[3]<-a[3]` verified | `y[4]<-a[3]` verified, `y[3]<-a[3]` contradicted | same |
| Q01-8 | equal-width `[0:3] a → [0:3] y` | C | same-index | same-index | P214.0 test |
| Q01-9 | descending `[3:0] a → [7:0] y` | C | LSB-aligned | unchanged | Verilator |
| Q01-10 | literal/repeat into ascending dst | C | fill high declared bits | unchanged | existing |
| Q01-11 | expression/bitwise `[7:0] a,b & → [0:7] y` with materialized src bits | C | `y[4]<-a[3],b[3]`, `y[7]<-a[0],b[0]`; high half 0/unknown | unchanged (uses `expr_bit_mapping._dst_ir_bit`, not `_compile_pair`) | probe + LSB-align |
| Q01-12 | committed graph bit-edge set for Q01-1 | B | `a[3]->y[3]`, `0->y[4..7]` | `a[0]->y[7] … a[3]->y[4]`, `0->y[0..3]` | `apply_endpoint_edge` + Verilator |
| Q01-13 | warm cache built before fix | B | hit serves wrong edges | must miss after `GRAPH_SEMANTICS_VERSION` bump | cache identity key/manifest |

### 5.2 AUDIT-Q02 matrix

| # | Claim | Before | After |
|---|---|---|---|
| Q02-1 | driver `y <- mem[idx]` | verified | unknown, `unknown_kind=dynamic_index`, **no `query_unknown`** |
| Q02-2 | path `mem[idx] -> y` | verified | unknown, marker-only shape |
| Q02-3 | path with explicit nodes incl. dynamic endpoint | verified | unknown, marker-only shape |
| Q02-4 | bit claim dynamic (control) | unknown (marker-only) | unchanged marker-only shape |
| Q02-5 | driver `z <- mem[1]` where trace says precision unknown (F5 P2) | verified/contradicted | unknown (parity with trace; F5 remains P2) |
| Q02-6 | static exact driver on non-dynamic signal (control) | verified | verified |

### 5.3 AUDIT-S01 matrix

| # | Path | Before | After |
|---|---|---|---|
| S01-1 | `load_snapshot → to_json → from_json` | fresh | legacy |
| S01-2 | `from_dict(marker-less payload)` | fresh | legacy |
| S01-3 | `fresh.to_dict → from_json` (markers present) | fresh | fresh |
| S01-4 | legacy `→ to_json → from_json → SnapshotManager.save → load` | fresh | legacy |
| S01-5 | unknown/future marker value | fresh? | legacy (value != current) |
| S01-6 | `SnapshotManager.save(g.to_dict())` legacy (no roundtrip) control | legacy | legacy |
| S01-7 | v1 envelope + current marker (S02) | fresh | **unchanged — P2/P218** |
| S01-8 | warm cache hit (fresh-by-identity) | fresh (hydrate re-stamps) | fresh, unchanged; `from_dict` fix shadowed by explicit hydrate re-stamp (not a launder path) |

### 5.4 AUDIT-C01 matrix

| # | Request | Before | After |
|---|---|---|---|
| C01-1 | `checks:[]` | verified:true | verified:false, coverage:false, checks:[] |
| C01-2 | `checks` absent | connection | connection (unchanged) |
| C01-3 | `checks:["reciprocity","bit","connection"]` | runs 3 | unchanged |
| C01-4 | CLI `--checks ''` control | usage error | unchanged |
| C01-5 | direct API `checks=[]` control | not verified | unchanged |

### 5.5 AUDIT-C02 matrix

| # | Request | Before | After |
|---|---|---|---|
| C02-1 | drivers unknown | ok:true count:0 | ok:false E_SIGNAL_NOT_FOUND |
| C02-2 | loads unknown | ok:true count:0 | ok:false E_SIGNAL_NOT_FOUND |
| C02-3 | ambiguous target | ok:true count:0 | ok:false E_SIGNAL_AMBIGUOUS |
| C02-4 | resolvable unknown-layout target | ok:true + query_unknown | unchanged |
| C02-5 | CLI unknown-target control | ok:false E_SIGNAL_NOT_FOUND | unchanged |
| C02-6 | session `paths` unknown control | E_SIGNAL_NOT_FOUND | unchanged |
| C02-7 | session failure **envelope shape** | n/a (success) | `{ok:false, error_code, error{type,message}}`; **no per-signal `resolution` rows** (unlike CLI hybrid `rc:0, ok:false, errors[]`); consumers must not expect hybrid rows from a session failure |

### 5.6 AUDIT-I01 matrix

| # | Pair | Before | After |
|---|---|---|---|
| I01-1 | `paths top.a top.y --directed` on part-select | found:false | found:true (== dataflow) |
| I01-2 | 105 base mismatch pairs | disagree | agree |
| I01-3 | reverse/clock pairs (invariant B) | unreachable directed | unchanged |
| I01-4 | undirected structural path | reachable | unchanged |
| I01-5 | path/hop contract | under-specified | every reported `path[i]->path[i+1]` is a DATA_EDGE_KIND; `path` endpoints are resolved nodes; requested `src`/`dst` reported separately; `endpoint_normalized` flag; `hop_count == len(path)-1` data hops |
| I01-6 | dataflow unchanged | reachable | identical result |
| I01-7 | path needing no normalization (control) | path[0]=src, path[-1]=dst | unchanged |

### 5.7 AUDIT-I02 matrix

| # | Representation | Before | After |
|---|---|---|---|
| I02-1 | packed_array live vs snapshot `dataflow` | p[0] vs p[1] | identical |
| I02-2 | cache miss vs hit `paths` calc_chain | different | identical |
| I02-3 | JSON roundtrip `to_dict → from_dict → to_dict` | edge order drift | identical order + value |
| I02-4 | 120/5492 path pairs, 13/4176 dataflow pairs | drift | 0 drift |
| I02-5 | node/edge set content | same | same |

---

## 6. Shared mechanisms, dependencies, sequencing

```text
Order (P0 first, then P1; independent P1s may batch after P0):
  Q01 (+ graph baseline recapture + GRAPH_SEMANTICS_VERSION bump + fingerprint decision)
  → Q02 → S01 → C01 → C02 → I02 → I01
```

- **Q01** is the only P0; it must land first and be independently reviewed before the P1 batch
  starts. It is isolated to `_compile_pair`, but its effects are not query-only: the compiled
  plan is materialized into graph edges (`apply_endpoint_edge`), so Q01 also carries the
  `GRAPH_SEMANTICS_VERSION` bump, the graph-baseline recapture, and the fingerprint decision
  (§7.1). Sequence these **with** Q01, before I02.
- **Q02** shares the claim-provenance guard across driver + path (one helper), not a per-claim
  patch. It interacts with the P2 F5 over-taint: P217 must not widen taint, only mirror the
  existing trace `dynamic_index` decision.
- **S01** is isolated to graph deserialization; it must **preserve** the existing "legacy
  omits markers" serialization and add the missing load-side decision. It must not try to fix
  S02 (needs envelope version), and it must not touch the intentional cache-hit fresh-by-
  identity hydrate path.
- **C01/C02** are both session-surface parity fixes; they share a new
  `session_ops`/`graph_session` failure contract but must keep `ok:true` for resolvable-unknown.
- **I02 before I01.** I01's parity must be proven on a deterministic path order; otherwise the
  parity sweep is flaky and could mask/confuse the fix. I02 is the edge-insertion-order
  canonicalization; I01 is the typed-bit endpoint expansion that then reuses a single shared
  bit-select helper.

Dependency notes:

- I01 and I02 both touch path traversal but at different layers (I02 = graph serialization /
  insertion order; I01 = endpoint normalization). They must not be merged into one change.
- I02 changes serialized **order only**, so it must not change the (order-insensitive)
  fingerprint; Q01 changes **content**, so it must change the fingerprint if any fingerprint
  fixture is affected (scan says none today — §7.1).
- S01 must not change `to_dict` marker emission; otherwise it interacts with I02's
  serialization change.
- Q02 must use semantic markers (`extra.dynamic`/`dynamic_element`, parent chain), never the
  `is_dynamic_index` id regex, to respect AGENTS rule 11. (The existing regex path is a P2/
  rule-15 residual, out of P217 scope; do not make it a new authority.)

---

## 7. Fix design (minimal, single authority)

### 7.1 Q01 — delete the ascending reversal (content change + version + baselines)

- **Core change:** remove `endpoint_compiler.py:233-236` (the `if _is_ascending(...) ...
  reversed(...)` block). Keep `_is_ascending` only for the `comparable` legacy-shadow
  exclusion at `:238-239`.
- **Why minimal:** `endpoint_bit_specs` is already LSB-first; `zip` + `dst_specs[len(src):]`
  fill already implement numeric assignment for both directions. Removing the block supersedes
  both the F8 unconditional reversal and the F8b width-mismatch narrowing (the "special case").
- **Graph content (P1-A):** the compiled plan is materialized into graph bit nodes/edges by
  `apply_endpoint_edge` (`endpoint_compiler.py:592-610`), so this is a **graph content** change.
  The r1 "baseline must not change" claim is withdrawn. Verified scan in this tree (orig vs a
  runtime-patched no-reversal `_compile_pair`, edge-content set compare):
  - `golden_mini` filelist: 185 edges before/after, **0 removed / 0 added**;
  - baseline cases `minimal_3module`, `minimal_arbiter`, `wrapper_chain`, `generate_forms`,
    `scheduler_minimal`, `inst_demo`: **0 removed / 0 added**.
  So no current baseline fixture is affected, but the design must still: (i) add a dedicated
  P217 graph-baseline case containing `asc_zero_ext`/`asc_trunc`/`asc_partsel` and recapture it
  from empty with Verilator justification (durability — the existing corpus does not cover the
  P0); (ii) re-run the edge-content scan over every baseline case and record `0/0`; (iii) if a
  future fixture changes, recapture only with old→new edge evidence, never blind refresh.
- **Cache identity (P1-B):** bump `GRAPH_SEMANTICS_VERSION` (`build_identity.py:15`) `85→86`
  in the same change. This changes both the cache key (`BuildIdentity.canonical()`) and the
  manifest gate (`unified_tracer.py:568-569`), so every pre-fix cache entry misses and cannot
  re-hydrate the wrong bit edges. Pre-fix **snapshots** stay wrong by design (point-in-time);
  do not re-stamp or silently correct them. `CACHE_VERSION` need not change because
  `graph_semantics` is already in the key/manifest.
- **Graph fingerprint (P1-C):** `tools/check_graph_fingerprint.py` `_graph_payload` uses
  `graph.to_dict()` and does not sort the `edges` list, so it is order- **and** content-sensitive.
  Decision: make the fingerprint **edge-order-insensitive** by sorting the `edges` list in
  `_graph_payload` with a stable `json.dumps(edge, sort_keys=True)` key (content preserved; no
  edge dropped/merged). Justification: the fingerprint tracks graph **semantics/content**, not
  serialization order; this also makes I02 (order-only) invisible to it. After sorting:
  - Q01 content change still changes `graph_sha` iff a fingerprint fixture is affected (scan:
    none today) — if it ever does, regenerate `tools/graph_fingerprint_baseline.json` with
    recorded old/new sha + Verilator reason;
  - I02 order change does not change `graph_sha`; determinism is covered by the I02 test.
  Add a unit test that `_graph_payload` is invariant under edge-list permutation.
- **Not allowed:** a new direction-aware sorting helper in the caller, a per-fixture special
  case, reversing src instead, leaving a warm cache capable of serving the old edges, or a
  silent fingerprint `--check` failure.
- **Re-pins required (independent reason):** see §9.3.

### 7.2 Q02 — one semantic dynamic claim guard (marker-only shape)

- **Change:** add a single helper (in `verification.py`) e.g.
  `_claim_dynamic_unknown(graph, node_ids, drivers)` that detects the semantic dynamic marker on
  the deciding node or its parent chain (`extra.dynamic` / `extra.dynamic_element`) and returns
  a **marker-only** unknown result, matching `_bit_node_unknown`:
  `claim_result(..., unknown_kind="dynamic_index")` with **`query_unknown=None`**. Call it from:
  - `_claim_unknown_info` — return `(reason, "dynamic_index", None)` so callers that do
    `query_unknown=unknown` receive `None` (this is the exact P1-D fix), and
  - `verify_path` before `_reachable_path`/`_explicit_path` (covers path claims, including
    explicit node lists), emitting `unknown_kind` only.
  Keep `_bit_node_unknown` for bit claims; optionally route it through the same helper (no
  behavior change required).
- **Shape assertion (P1-D):** tests must assert `status=="unknown"`,
  `unknown_kind=="dynamic_index"`, and **`query_unknown` absent/None** for driver, path, and
  explicit-node path claims. Do not emit a `QueryUnknown` object (`make_unknown`) through
  `query_unknown=`; `unknown_dict` would suppress it, but passing the object directly would not.
- **Why minimal:** the guard is provenance metadata already present; no new marker is created.
- **Not allowed:** a name/regex check, a per-claim-type copy, emitting `query_unknown` for a
  marker-only kind, or marking dynamic on the fly.

### 7.3 S01 — apply provenance during `from_dict` (public roundtrip; cache excluded)

- **Change:** at the end of `SignalGraph.from_dict` (`models.py:937-1123`) call
  `apply_snapshot_provenance(graph, data)` before returning. Make `load_snapshot`
  (`:1165-1174`) rely on that decision (remove the now-duplicate external call, or keep it as an
  idempotent no-op — with a comment that `from_dict` is the single **public-roundtrip**
  load-side authority). Update the `apply_snapshot_provenance` docstring that currently says
  "from_dict never decides provenance".
- **Cache boundary (P2-F):** do **not** describe `from_dict` as the only load-side authority.
  The warm-cache hydrate path (`unified_tracer.py:588-627`) explicitly re-stamps all markers
  fresh after `from_dict` ("hydrate does not inspect markers") and is intentionally
  fresh-by-cache-identity; the `from_dict` fix is shadowed there. Keep that behavior, add a test
  row (S01-8) proving cache-hit provenance is unchanged, and note `snapshot_manager.compare`'s
  `from_dict` (`:359-360`) is provenance-irrelevant (diff ignores flags).
- **Why minimal:** `apply_snapshot_provenance` already encodes "exact current marker = fresh,
  anything else = legacy"; absence is exactly what `to_dict` writes for legacy.
- **Not allowed:** a `from_json`-only patch that leaves `from_dict` lossy; writing a `legacy`
  sentinel key (changes schema); touching envelope-version logic (S02); changing the cache
  hydrate path or claiming it is covered by this fix.
- **Contract note:** this deliberately changes a documented internal rule (P2-22 "from_dict
  never decides"); the replacement is contract-consistent with D11/I7 no-launder and is the
  independent reason for any test update.

### 7.4 C01 — preserve explicit selection

- **Change:** in `graph_session.py:420-426`:
  ```python
  raw_checks = request["checks"] if "checks" in request else ("connection",)
  checks = () if raw_checks is None else raw_checks
  ```
  and pass `checks`.
- **Why minimal:** key presence distinguishes "absent default" from "explicit empty"; `None`
  is normalized to the explicit-empty result (not verified), matching CLI rejection semantics
  without inventing a new error.
- **Not allowed:** truthiness `or`, or silently mapping `[]` to a usage error in the session
  (the direct API contract is `checks==[] / verified:false`).

### 7.5 C02 — session unknown-target failure contract (envelope shape stated)

- **Change:** in `drivers`/`loads` (`graph_session.py:272-311`), after `_query_projection`,
  raise for unresolved identity:
  - `resolution == "not_found"` → `SignalNotFoundError` (`E_SIGNAL_NOT_FOUND`),
  - `resolution == "ambiguous"` → a structured `SignalAmbiguousError`
    (`E_SIGNAL_AMBIGUOUS`) modeled on `SignalNotFoundError`,
  while **keeping success** for `bit_unknown`, `packed_element_missing`,
  `array_element_missing`, `unresolved_layout` (resolvable node with explicit unknown).
- **Envelope shape (P2-H):** the session failure is
  `{ok:false, [op], [request_id], error_code, error:{type,message}}` (the session failure
  contract), **not** the CLI hybrid
  `{rc:0, ok:false, errors:[{error_code, resolution, ...}]}`. Parity is at the level of
  `ok`/`error_code`, not per-signal rows; document this so a consumer does not expect
  `drivers:[]`/`resolution` from a session failure. Resolvable-unknown still returns
  `ok:true` + rows + `query_unknown` (unchanged).
- **Why minimal:** paths already raises `SignalNotFoundError`; this makes the op set uniform.
- **Not allowed:** turning resolvable-unknown into a failure; changing CLI hybrid semantics;
  a blanket `not target.ok` check that would also fail explicit-unknown rows; emitting CLI-style
  per-signal error rows from the session.

### 7.6 I02 — canonical edge-insertion order across serialization

- **Change:** maintain a true insertion-ordered edge record list in `SignalGraph` (e.g.
  `self._edge_sequence: list[TraceEdge]` appended exactly where `_edge_data.append` happens,
  `models.py:679`; the only `super().add_edge` site is `:682`). `to_dict` iterates
  `_edge_sequence` (in place of `for src, dst in self.edges()` at `:863`). `from_dict` already
  re-adds via `add_trace_edge`, so reload reproduces the same in-edge order. Keep node order as
  `self.nodes()` (already insertion order).
- **Why minimal:** restores the exact live order on reload; no consumer tie-break change, no
  golden-path re-pin, no serialization-schema change.
- **Alternative considered and rejected for P217:** sorting consumers by node id. It changes the
  live tie-break and requires auditing every order-dependent consumer; higher blast radius.
- **Not allowed:** sorting edges alphabetically in `to_dict` while leaving adjacency consumers
  order-dependent; a cache-only workaround.
- **Baseline note:** `tools/graph_snapshot.py` sorts nodes/edges and `diff_snapshots` compares
  sets (`test_graph_baseline.py`), so this change is baseline-content **and order** neutral for
  that tool; assert the edge set is unchanged and only `to_dict` order changed. It **is**
  order-sensitive for `tools/check_graph_fingerprint.py` unless that tool is canonicalized
  (P1-C, §7.1) — with the chosen fix, I02 does not change `graph_sha`. Determinism is asserted
  by the I02 test (live == roundtrip == cache), not by the fingerprint.

### 7.7 I01 — shared typed-bit endpoint normalization in directed PathResolver (exact path/hop contract)

- **Change (single authority):** extract the duplicated `_get_bit_select_children` /
  `_get_bit_select_members` (`dataflow.py:486-522`) into one shared helper
  (e.g. `graph/bit_endpoints.py: bit_select_expand(graph, signal) -> list[str]`) that walks
  **actual BIT_SELECT edges** (direction child→parent, predecessors of the parent). Use it in:
  - `DataFlowGraph` endpoint candidate construction (replacing both copies), and
  - `PathResolver.find_path(directed=True)`: compute source candidate set
    `S = {src} ∪ bit_select_expand(src)` and destination set `D = {dst} ∪ bit_select_expand(dst)`;
    BFS over the **data-edge** graph (`_allowed_edge_kinds(directed=True)`) from `S` to `D`.
- **Exact path/hop contract (P1-E, resolves r1 §14 choice):** `found`/`is_reachable` parity is
  defined on the expanded `S`/`D`. The reported `path` is the **actual data-edge node list**
  from the chosen source candidate to the chosen destination candidate, so **every adjacent
  pair `path[i] -> path[i+1]` is a DATA_EDGE_KIND** (test asserts membership in
  `contracts.DATA_EDGE_KINDS`). The requested endpoints are reported separately and unchanged:
  `src`/`dst` (requested) and a new `path_src`/`path_dst` (the actual endpoints of `path`),
  plus `endpoint_normalized: bool = (path_src != src or path_dst != dst)`. `hop_count` is the
  number of **data** hops (`len(path)-1`) and never counts endpoint normalization. When no
  normalization is needed (the common case), `path_src == src`, `path_dst == dst`,
  `endpoint_normalized == false`, and the old invariant "path[0]==src, path[-1]==dst" holds.
  When normalization is needed, the path is reported at bit level (e.g. `[top.a[5], top.y[0]]`)
  and consumers must use `src`/`dst`/`endpoint_normalized`; we do **not** fabricate a
  `[a, y]` hop that is not a data edge. Update `test_path_directed_parity.py` invariant C text
  and the §5.6 I01-5 row accordingly.
- **Why minimal:** one shared expansion helper; dataflow behavior unchanged; PathResolver gains
  endpoint normalization only in directed mode (the mode the parity contract governs). Every
  reported hop remains objective data evidence.
- **Not allowed:** treating BIT_SELECT as a path segment (violates P158.1); fabricating a
  whole-bus hop that is not a data edge; reporting `hop_count` that includes normalization;
  letting `path` silently end at a bit node without exposing `path_dst`/`endpoint_normalized`;
  a second ad-hoc expansion in the CLI.

---

## 8. Executable Before/After fixtures and independent oracle/evidence

All fixtures are checked in under `sim/tests/fixtures/p217/` (implementation phase) as
`.sv` + a small `.json` expected table; probes are reproducible without network.

| Issue | Fixture(s) | Before assertion (fails at base) | After assertion | Independent oracle |
|---|---|---|---|---|
| Q01 | `asc_zero_ext.sv`, `asc_trunc.sv`, `asc_signed.sv`, `asc_partsel.sv`, `asc_nonzero_lsb.sv` | current reversed ids | LSB-aligned ids from table | Verilator 5.048 capture (`p217_bit_oracle.json`) + SV numeric rule |
| Q01 graph | new P217 graph-baseline case (`asc_*`) + existing 6 baseline cases | `a[3]->y[3]`, `0->y[4..7]` | `a[0]->y[7] … a[3]->y[4]`, `0->y[0..3]`; existing cases 0/0 | `apply_endpoint_edge` plan + Verilator; recapture with old→new evidence |
| Q01 cache | pre-fix warm cache entry | hit serves wrong edges | miss after `GRAPH_SEMANTICS_VERSION 85→86` | cache key + manifest gate |
| Q02 | `dyn_claim.sv` | claims verified | claims unknown `dynamic_index`, no `query_unknown` | P215.4c row 19 contract + trace `dynamic_index` |
| S01 | `shift_v1_no_markers.json` | roundtrip fresh | roundtrip legacy | P215.5 D11/I7 + `legacy_expression_ir` |
| S01 cache | warm cache hit | fresh | fresh (shadowed; not a launder path) | cache manifest identity |
| C01 | session request `checks:[]` | verified true | verified false | P199.4 direct-API contract |
| C02 | session `drivers`/`loads` unknown | ok true | ok false + E_SIGNAL_NOT_FOUND; session failure envelope shape | BETA_CONTRACT §7, CLI parity (ok/error_code only) |
| I01 | `part_select.sv` + 105-pair sweep list | paths false / dataflow true | equal reachability; every hop a DATA_EDGE_KIND; bit-level path + `endpoint_normalized` | dataflow as the paired surface + invariant A |
| I01 ctrl | non-normalized pair | path[0]=src, path[-1]=dst | unchanged | existing parity tests |
| I02 | `packed_array.sv`, `calc_chain.sv` + sweep | live≠roundtrip | equal | determinism contract + cache/snapshot equality |
| I02 fingerprint | `golden_mini` permutation of edges | `_graph_payload` order-sensitive | sha invariant under permutation | fingerprint neutrality unit test |

Oracle policy:

- **Q01** is the only "hard" numeric oracle. A checked-in expected table captured from
  Verilator 5.048 (recorded version + fixture hash) is the authority; the test compares
  `sv_query` to the table. A separate opt-in script regenerates the table with Verilator
  (not required in the default gate; absence of Verilator must be an explicit env error, never
  a silent skip). Extending `tools/verilator_oracle.py` into the full parameterized sweep is
  **P218**, not P217.
- **Q02/S01/C01/C02** use **contract citations** (P215.4c row 19; P215.5 D11/I7; P199.4;
  BETA_CONTRACT §7) as the oracle, plus before/after CLI/session/direct parity captures.
- **I01** uses `dataflow analyze` as the paired surface (invariant A) and the reverse/clock
  negative controls from `test_path_directed_parity.py` (invariant B).
- **I02** uses representation equality (live == JSON roundtrip == cache hit == snapshot load),
  not a frozen specific path. The fixed representation must also be a valid shortest data path
  (invariant of `test_path_resolver_semantics.py`), so determinism cannot be bought by
  fabricating a path.
- **Q01 graph/fingerprint** evidence is an old→new edge-set diff with Verilator justification
  for the added `asc_*` baseline case; the existing-case scan result (`0/0`) is recorded. The
  fingerprint neutrality test is a permutation assertion, not a re-pin.

---

## 9. Regression tests and gate additions

### 9.1 New tests (implementation phase)

```text
sim/tests/regression/test_p217_q01_ascending_width.py
  - parametrized Q01-1..Q01-7 (zero/truncate/sign/part-select/nonzero-LSB/fanout/claims)
  - Q01-8..Q01-11 controls (incl. expression/bitwise ascending)
  - Q01-12 graph bit-edge content
  - compares sv_query bit ids to p217_bit_oracle.json (Verilator-captured)
sim/tests/unit/test_p217_q01_cache_version.py
  - pre-fix warm cache entry misses after GRAPH_SEMANTICS_VERSION 85→86
  - pre-fix snapshot remains wrong by design (no silent correction)
sim/tests/unit/test_p217_q02_dynamic_claim_unknown.py
  - driver/path/bit dynamic claims == unknown, unknown_kind=dynamic_index, NO query_unknown
  - static exact control verified; resolvable-unknown control unchanged
sim/tests/unit/test_p217_s01_roundtrip_provenance.py
  - S01-1..S01-6; S01-7 pinned as current-P2 (documented, not a pass claim)
  - S01-8 warm cache hit stays fresh (hydrate re-stamp shadow; not a launder path)
sim/tests/unit/test_p217_session_checks_empty.py
  - session checks=[] == direct API == CLI rejection (parity C01-1..5)
sim/tests/unit/test_p217_session_unknown_target.py
  - C02-1..7 CLI/session/direct parity incl. envelope shape (no hybrid rows)
sim/tests/unit/test_p217_i02_order_determinism.py
  - live == from_json == cache hit; edge order/content identical; sweep counts == 0 drift
sim/tests/unit/test_p217_i01_path_dataflow_parity.py
  - part_select + the 105 mismatch pairs + controls
  - every adjacent path pair in DATA_EDGE_KINDS; bit-level path + endpoint_normalized;
    non-normalized control still path[0]==src, path[-1]==dst
```

### 9.2 Gate additions

- **Recurrence gate (broadened per P2-G):** a differential bit-edge test that covers **both**
  producers — `_compile_pair` (no `reversed(` on destination specs) and the expression
  destination-index path `expr_bit_mapping._dst_ir_bit` (`(width)-1-want_bit` ascending branch)
  — so "no ascending special-case recurrence" is substantiated by behavior, not a single grep.
  Also assert only one bit-select-expansion helper exists.
- Extend `test_graph_baseline.py`'s determinism check to serialize-edge-order equality
  (content + order) across a JSON roundtrip, so I02 cannot regress silently; keep the existing
  sorted snapshot diff.
- **Fingerprint neutrality test:** `_graph_payload` sha is invariant under edge-list permutation
  (P1-C), and a content change still changes it.
- Cross-surface parity: one parametrized matrix test over
  `CLI × GraphSession × direct API × snapshot-loaded` for Q02/C01/C02/I01.

### 9.3 Existing tests requiring contract-consistent updates (independent reason)

Each is a **wrong current pin caused by the P0 reversal**, not a convenience re-pin:

| Test | Current pin | Correct pin | Independent reason |
|---|---|---|---|
| `test_p198_10_depth_authority.py:28` `test_depth1_bit_fanin_has_no_duplicate_aggregate` | `{top.a[5]}` | `{top.a[4]}` | Verilator: `a[4]=1 -> y0[0]=1` |
| `test_p198_10_depth_authority.py:56` `test_mixed_part_select_and_bus_driver_keeps_bus` | `{top.a[5], top.b[0]}` | `{top.a[4], top.b[0]}` | same Verilator capture; `b[0]` already correct |
| `test_p198_4_concat_layout.py:192-193` `test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` | `y0[0]=a[5], y0[1]=a[4]` | `y0[0]=a[4], y0[1]=a[5]` | same Verilator capture (swap) |

No other current test pins an ascending width-mismatched mapping (checked
`test_p200_02_a10`, `test_p213_3`, `test_p197_13/19`, `test_p215_4a`: descending / bit /
expression paths, unaffected; Q01-11 confirms the expression path is a control).

Graph baselines (P1-A correction): `tools/graph_snapshot.py` is sorted/set-based, so it is
content- and order-insensitive; the design no longer claims Q01 is baseline-neutral in
principle. The verified scan shows **no current baseline case changes content**, but the
implementation must (i) add the dedicated `asc_*` P217 baseline case and capture it from
empty with Verilator justification, (ii) record the 0/0 scan for the existing 6 cases, and
(iii) re-derive (never blind-refresh) any later affected case.

Fingerprint baseline (P1-C): canonicalizing `_graph_payload` edge order changes the ordered
payload **once**, so regenerate `tools/graph_fingerprint_baseline.json` in the same change with
(a) old/new `graph_sha`, (b) proof the node/edge set is identical (order only), (c) recorded
run time. After that, run `check_graph_fingerprint.py --check`: I02 order-only is invisible and
Q01 content is neutral on `golden_mini` today (verified scan). If Q01 ever changes a fingerprint
fixture, regenerate with old/new sha + Verilator reason.

Re-pin discipline (P215.6 R2): every changed row above must record old→new and cite the
Verilator capture hash; no blind refresh.

---

## 10. Cross-surface parity and negative controls

| Surface | Q01 | Q02 | C01 | C02 | I01 | I02 |
|---|---|---|---|---|---|---|
| CLI | drivers/loads/claim | claim | `--checks ''` rejects | ok:false | paths==dataflow | live==snapshot |
| GraphSession | same | same | checks=[] no verify | raises E_SIGNAL_NOT_FOUND | same | same |
| Direct API | EndpointCompiler plan | verification | verify_consistency([]) | n/a | PathResolver/DataFlowGraph | graph roundtrip |
| Snapshot load | same ids | same unknown | n/a | n/a | same path | same path/dataflow |
| Cache hit | same ids (after version bump misses pre-fix) | same | n/a | n/a | same | same |

Negative controls that must **not** change:

- Q01: equal-width ascending, descending destination, literal/repeat destinations.
- Q02: static exact driver claim; resolvable unknown-layout success row.
- S01: fresh build/roundtrip stays fresh; unknown/future marker stays legacy.
- C01: omitted `checks` still defaults to `connection`; known check list still runs.
- C02: resolvable-unknown target still `ok:true`; CLI hybrid semantics unchanged.
- I01: reverse/clock pairs remain unreachable directed; undirected structural reachability
  unchanged; dataflow result unchanged; non-normalized pairs keep path[0]==src/path[-1]==dst.
- I02: node/edge **set** unchanged; only order is canonicalized; after the one-time fingerprint canonicalization regen, I02 causes no further sha change.
- Q01: pre-fix snapshots stay wrong by design (point-in-time), not silently corrected.

---

## 11. Required gate and closure criteria

Per `TESTING.md` "门禁分层":

- **Each fix round (middle):** target test + affected regressions + static gates
  (`check_semantic_regex.py`, `check_crap.py`, `check_docs.py --strict`, `./svq-plan check`,
  `./svq-ledger check --base process-2026-12-15.3`, `check_graph_fingerprint.py --check`,
  plus mypy/ruff for touched modules). No full canonical per round.
- **Final closure:** one full `bash tools/run_gates.sh` on the **frozen final tree**; no
  code/test/tool change after it. Full canonical is the closure claim, not test-count.
- **P0 isolation:** Q01 fix + its new regression + re-pins must pass and be independently
  reviewed before the P1 batch is merged.

Closure criteria (all mandatory):

1. Q01 fixed by removing the reversal; oracle table agrees for every variant; fanout, all
   claim types, and the **graph bit-edge set** corrected; `GRAPH_SEMANTICS_VERSION` bumped
   (85→86) so pre-fix caches miss; the dedicated `asc_*` graph baseline added and captured with
   old→new evidence; the three wrong pins updated with Verilator citations.
2. Q02 driver/path (and explicit-node path) dynamic claims return unknown with
   `unknown_kind=dynamic_index` and **no `query_unknown`**; bit control keeps marker-only shape;
   static controls unchanged.
3. S01 `load_snapshot → to_json → from_json → save → load` stays legacy; fresh stays fresh;
   S02 explicitly left P2.
4. C01 session `checks:[]` == direct API (not verified); omitted key unchanged.
5. C02 session unknown/ambiguous target fails with the documented codes and the session failure
   envelope shape; resolvable-unknown success unchanged; CLI parity at `ok`/`error_code` level.
6. I02 live == JSON roundtrip == cache hit == snapshot for the drift fixtures and the sweep
   (0 drift); edge content unchanged; after the one-time fingerprint canonicalization regen, I02 causes no further sha change.
7. I01 `paths --directed` == `dataflow analyze` on the part-select fixture and the 105-pair
   sweep; every reported path hop is a DATA_EDGE_KIND; bit-level normalized paths expose
   `path_src`/`path_dst`/`endpoint_normalized`; invariants B/C hold for non-normalized pairs;
   dataflow unchanged.
8. `check_graph_fingerprint.py --check` passes after the one-time edge-order canonicalization
   re-pin (old/new sha + set-identical proof + run time recorded); graph baselines pass with the
   new `asc_*` case.
9. Independent read-only WIP review finds **P0=0 / P1=0** for the frozen tree; P0/P1 findings
   must be re-fixed and re-reviewed by a fresh independent worker (implementer self-review is
   invalid per AGENTS rule 14).
10. No P2 fix bundled; P2 list unchanged except explicit "P2 still open" references.

---

## 12. Review protocol

- One independent read-only worker per review target (P0 first, then the P1 batch), per
  [`CODE_REVIEW_PROTOCOL.md`](CODE_REVIEW_PROTOCOL.md).
- Reviewer must: reproduce the original failure from the fixture at the frozen base, verify the
  new behavior, re-run the oracle/contract citations, check the negative controls, and confirm
  no string heuristic was introduced.
- Review artifacts stored under `docs/validation/reviews/` verbatim; implementer summary is not
  evidence.
- P0/P1 found by review ⇒ re-fix + fresh independent re-review; do not merge until closed.

---

## 13. Risks / residuals

| Risk | Mitigation |
|---|---|
| Q01 re-pins could be mistaken for "make tests green" | three pins only, each with Verilator capture hash + numeric rule |
| Q01 changes cached graph content but a stale cache serves the old edges | `GRAPH_SEMANTICS_VERSION 85→86` (key + manifest gate); cache-miss test; pre-fix snapshots explicitly point-in-time |
| Q01 changes graph/fingerprint baselines | edge-content scan (0/0 today) + dedicated `asc_*` baseline with old→new evidence; fingerprint canonicalized for order |
| Fingerprint silently fails after I02 order change / after canonicalization itself | canonicalize `_graph_payload` edge order and regenerate the baseline once with set-identical proof; permutation-invariance test; run `--check` at closure |
| I02 change alters snapshot byte order | baseline tool sorts content; assert edge set unchanged; document order canonicalization; fingerprint order-insensitive |
| I01 endpoint-normalization changes `paths` output shape | exact data-hop contract + `path_src`/`path_dst`/`endpoint_normalized`; every-hop DATA_EDGE_KIND assertion; invariants B/C tests; keep undirected unchanged |
| Q02 guard over-marks static siblings (F5 P2) | use the same semantic parent-chain predicate as trace `dynamic_index` for parity; F5 stays P2/P218 |
| S01 from_dict authority change surprises library callers | contract update + explicit tests; S02 envelope logic untouched |
| C02 ambiguous code not currently emitted anywhere in session | add `SignalAmbiguousError` parity; negative control for resolvable-unknown |
| Verilator unavailable in CI | checked-in oracle table from recorded version; explicit env error if regeneration attempted |
| `_slice_is_ascending` in `expr_bit_mapping.py` is a separate direction path | Q01 matrix includes an expression/bitwise variant; if affected, fix by the same LSB-first invariant (verify, do not assume) |

Known residuals deliberately **not** fixed in P217:

- AUDIT-S02 (v1 + current marker) — needs envelope version; P218.
- AUDIT-Q03..Q07, S03..S06, C03..C11, I03..I07 — P218 issue register.
- The `is_dynamic_index` id-regex provenance path (AGENTS rule 11/15) — scanned/reported, not
  made authoritative by this card.

---

## 14. Design-review readiness

Ready for **re-review** as r2. Decisions recorded (no open choices blocking review):

1. **Q01:** delete the reversal; treat it as a **graph-content** change; add the dedicated
   `asc_*` baseline, bump `GRAPH_SEMANTICS_VERSION`, canonicalize the fingerprint edge order,
   and correct the three wrong pins with Verilator evidence.
2. **Q02:** marker-only unknown shape (`unknown_kind`, no `query_unknown`).
3. **S01:** `from_dict` is the public-roundtrip provenance authority; cache-hit is an explicit
   fresh-by-identity path (shadowed safely, S01-8).
4. **C02:** include `E_SIGNAL_AMBIGUOUS`; state the session failure envelope shape.
5. **I02:** restore true edge-insertion order (not consumer sorting); fingerprint made
   order-insensitive.
6. **I01:** report the actual data-edge node path; requested endpoints and `path_src`/`path_dst`
   separately; `endpoint_normalized` flag; `hop_count` = data hops; every hop a DATA_EDGE_KIND.

**Not claimed:** P217 is not closed; this r2 is a design revision responding to review r1;
no source/test/tool/PLAN/CLAIMS change was made by the design worker; P215.6 closure does not
cover these counterexamples.

---

## 15. r2 response to review r1

| Review finding | r2 resolution |
|---|---|
| P1-A Q01 rewrites graph bit edges; baseline claim false | §2.1 + §7.1: withdrawn "must not change"; added `apply_endpoint_edge` graph-content analysis, verified 0/0 scan for current baselines, dedicated `asc_*` baseline recapture with evidence |
| P1-B no `GRAPH_SEMANTICS_VERSION` bump → warm cache wrong | §7.1 + §9.1/§11: bump 85→86, cache-miss test, pre-fix snapshots point-in-time |
| P1-C fingerprint order/content-sensitive | §7.1 + §9.2/§9.3/§11: canonicalize `_graph_payload` edge order, permutation test, closure `--check`, conditional content regeneration with reason |
| P1-D Q02 emits `query_unknown` | §2.2 + §7.2 + §5.2: marker-only shape, `unknown_kind` only, explicit shape assertions |
| P1-E I01 folded hop contract | §7.7 + §5.6: actual data-edge path; `path_src`/`path_dst`/`endpoint_normalized`; `hop_count` data hops; every-hop DATA_EDGE_KIND; bit-level normalized path (no fabricated `a→y`) |
| P2-F S01 cache-hit row | §2.3 + §7.3 + §5.3 S01-8 |
| P2-G Q01-11 expression control + broaden gate | §5.1 Q01-11 + §9.2 recurrence gate |
| P2-H C02 envelope shape / ambiguous | §7.5 + §5.5 C02-7 |
| P2-I header false self-claim | header reworded: worker made no PLAN edit; commit bookkeeping noted |


## 16. Final closure

```text
status:           CLOSED as a PLAN item
code freeze:      782da7ab
closure HEAD:     50090985
full canonical:   gate_p217_full2.log sha256 04fbf22d…
                  4508 passed / 0 failed / 126 deselected; static all pass
required gate:    gate_p217_main6.log sha256 d4f18e4c…; 387 passed + static
closure review:   docs/validation/reviews/2026-12-24_50090985_p217_closure.md
                  af234e1d…; READY P0=0/P1=0/P2=3
C-259:            verified
versions:         cache 5.29 / graph semantics 86 / snapshot 2.0 / IR 3
next:             P218 audit hardening + P2 triage
```
