# Audit Worker 3 — Long-chain / scale / long-running report

- Repo: `/private/tmp/svq_audit3_w3` @ `adf49e31` (read-only; no repo edits/commits)
- Fixtures + repro: `/tmp/svq_audit3_shared/w3/` (generator: `gen.py`; 37 `.sv` + `.sv.f`)
- Verilator 5.048 used to lint every fixture: all `LINT_OK` (fixtures are legal RTL).
- Timebox: ~30–35 min.

## Summary

| # | Severity | Area | Status |
|---|---|---|---|
| F1 | **High (P1)** | `dataflow analyze` silent false "unreachable" for paths >50 edges | confirmed |
| F2 | Low | `paths --all/--canonical` default depth too small for 50-stage chain | confirmed (visible truncation) |
| F3 | Low (P2) | `trace fanin` RecursionError on ~500-stage chain (`E_INTERNAL`) | confirmed |
| F4 | Low (P3) | `controlflow analyze` rejects relative signal names other commands resolve | confirmed |

Everything else in the long-chain / scale matrix passed (see §Passed).

---

## F1 — HIGH: `dataflow analyze` reports reachable long chains as unreachable, "complete", not truncated

**Exact command**
```
python3 run_cli.py dataflow analyze a y \
  --filelist /tmp/svq_audit3_shared/w3/chain49.sv.f --json
```
`chain49.sv` = `a -> c0 -> c1 -> … -> c49 -> y` (52 nodes / 51 DRIVER edges).

**Expected** `is_reachable=true`, 1 path, or at minimum `truncated=true` with a reason
(search is budget-bounded by contract; `max_depth_reached` is a declared reason).

**Actual**
```
is_reachable = false
search_status = "complete"
truncated = false
truncation_reason = ""
paths_count = 0
expansions = 51
```

**Cross-command contradiction (same file)**
```
paths a y --directed   -> found=true, hop_count=51
verify claim '{"type":"path","from":"a","to":"y"}' -> status = verified
```
So the graph clearly contains the path while `dataflow` says it does not exist,
and labels the answer *complete* / *not truncated*.

**Boundary isolation**
- `chain48` (50 edges): `is_reachable=true`, 1 path.
- `chain49` (51 edges): `is_reachable=false`, complete, not truncated.
- Default cutoff is 50 edges and is **not exposed on the CLI** (`--max-depth` is rejected
  by `dataflow analyze`; only `--max-paths/--max-expansions/--timeout` exist), so a user
  cannot work around it.
- Reproduced identically via snapshot: `snapshot save … chain49 --tag audit3_chain49`,
  then `dataflow analyze a y --from-snapshot audit3_chain49` → same false result.

**Root cause**
- `src/sv_query/trace/core/graph/dataflow.py:906` — `analyze(..., max_depth: int = 50)`.
- `src/sv_query/trace/core/graph/dataflow.py:478` — `_expandable()` simply returns
  `False` when `len(current)-1 < cutoff` fails; the caller (`dataflow.py:459` /
  `_bounded_simple_paths`) **never calls `state.note("max_depth_reached")`**.
- Consequently `SearchBudget.reason` stays `""`, so `truncated=false` and
  `search_status` is emitted as `complete`; the no-path branch
  (`dataflow.py:976-983`) then returns `is_reachable=False`.
- `SearchBudget` already supports the reason (`search_budget.py:30` lists
  `max_depth_reached` in `_SOFT`) but no dataflow code path ever sets it; tests only
  cover `max_expansions`/`deadline` (`sim/tests/unit/test_p158_11_dataflow_budget.py`).

**Impact** A "does signal X reach Y?" question about any path longer than 50 edges gets a
confident wrong `false`, directly contradicting `paths`/`verify claim` on the same graph.
Minimal fix: note `max_depth_reached` when pruning on cutoff (make `truncated=true` and
return `is_reachable=null` for the no-path case), and/or expose `--max-depth` on the CLI.

**Repro fixtures**: `chain49.sv.f` (fail), `chain48.sv.f` (pass).

---

## F2 — LOW: `paths --all` / `--canonical` default depth too small for a 50-stage chain

**Exact command**
```
python3 run_cli.py paths a y --directed --all \
  --filelist /tmp/svq_audit3_shared/w3/chain48.sv.f --json
python3 run_cli.py paths a y --canonical \
  --filelist /tmp/svq_audit3_shared/w3/chain50.sv.f --json
```

**Expected** the one simple path (chain48 = 51 nodes, chain50 = 53 nodes).

**Actual** `count=0`/`found=false`, `truncated=true`, `truncation_reason="max_depth_reached"`.
`--max-depth 300` returns `count=1` / full path (verified for chain50/100/200).

**Assessment** Unlike F1 this is *labelled* (`truncated/reason` visible) and `--max-depth`
exists, so it is a default-sizing usability issue, not a silent lie. Note the documented
default is "max **node** count = 50" (`paths.py:41`), so 49 edges (50 nodes) passes and
50 edges (51 nodes) fails — chain48 boundary. Also `dataflow` uses **edges** (50) while
`paths` uses **nodes** (50), so the two disagree exactly at the 50/51 boundary
(`chain48`: dataflow OK, paths --all fails).

**Root cause** `src/sv_query/cli/core/semantic/paths.py:41` default `max_depth=50` (nodes),
consumed at `paths.py:187/213`.

---

## F3 — LOW (P2): `trace fanin` raises `E_INTERNAL` RecursionError on a ~500-stage chain

**Exact command**
```
python3 run_cli.py trace fanin y --filelist /tmp/svq_audit3_shared/w3/chain500.sv.f --json
```
**Actual** `result.signals[0].error = "maximum recursion depth exceeded while calling a
Python object"`, `error_code=E_INTERNAL`, `drivers=0`, `truncated=false`.
**Boundary**: chain475 (477 drivers) OK; chain500 fails. Runtime ~2.0–3.5 s.
**Assessment** Explicit error is surfaced (not silent), but it is a hard failure on a deep
(not otherwise pathological) combinational chain and returns `drivers=[]` alongside the
error, which an automated caller that ignores `error` would misread as "no drivers".
Likely recursive upstream walk; convert to iterative or raise recursion limit.
**Repro**: `chain475.sv.f` (ok) / `chain500.sv.f` (fails).

---

## F4 — LOW (P3): `controlflow analyze` rejects relative signal names

**Exact command**
```
python3 run_cli.py controlflow analyze y --filelist /tmp/svq_audit3_shared/w3/chain20.sv.f --json
-> ok=false, "signal not found: 'y'"
python3 run_cli.py controlflow analyze chain20_top.y ...   # works
```
`trace fanin y`, `paths a y`, `drivers y` all resolve the same relative name. The
controlflow resolver requires a full hierarchical path while sibling commands accept
relative/unique names — inconsistent query surface (not scale-specific).
**Root cause area**: `src/sv_query/cli/core/semantic/` controlflow path resolver vs the
shared relative-name resolver used by trace/paths.

---

## Passed (verified correct / no defect)

Long chains (fanin, drivers/loads, paths, verify claim):
- `chain20/50/100/200`: `trace fanin y` returns exactly N+2 unique drivers, `maxdistance=N+2`, no truncation (0.24/0.55/0.70/1.09 s). `drivers y` `total_count=202` for chain200; `loads c100` = 101 (downstream c101..c200 + y). Correct.
- `paths a y` (single mode) returns full path `hop_count=N+2` even at 203 nodes, no truncation.
- `verify claim` driver (transitive) and path both `verified` for chain20/50/100/200.

Many-path enumeration (model-scale):
- stock `diamond` fixture: `paths --directed --all --max …` = **exactly 256** paths
  (matches fixture's 2^7·2 claim), `truncated=false`.
- generated `diamond10` = **1024** and `diamond12` = **4096** directed paths, all unique,
  `truncated=false`, ~0.37 s; two runs produce identical SHA-256 of `all_paths`
  (deterministic).
- `dataflow` on diamond12: `paths_count=100`, `truncated=true`, reason
  `max_paths_reached` — truncation correctly visible.

Deep / wide hierarchy & generate loops:
- `genloop64/128`: fanin y = 66/130 unique drivers (from generate-for chain), correct, <1 s.
- `deephier30/60`: stats 159/309 nodes, 1150/4090 edges, no elaboration errors; full-path
  `paths deephierN_top.a deephierN_top.y --directed` found, 5 hops (port-collapse), ~0.4–0.55 s.
  Short-name `deephier…y` correctly reports `E_SIGNAL_AMBIGUOUS` (not silent).
- `widehier` (generate 200 `pass` instances, 1804 nodes / 2801 edges): stats 2.65 s;
  `trace fanin 'widehier200_top.y[0]'` resolves `a[0], g[0].u.a[0], g[0].u.y`; ~3 s.
- `faninB` broad fanin (300 OR-ed terms): `trace fanin y` = 300 drivers, no truncation,
  ~3.1 s; `verify claim driver a[5]->y` verified, `a[999]` → `unknown` (no false verify).

Wide buses / bit endpoints:
- `wide32/128/256` XOR chains: fanin 21 drivers, no truncation; `wideconcat` 256-bit concat
  fanin = 257 drivers (all bits + bus), `pre_filter=257`.
- `fanoutS` (100 explicit `y[i]=a`): `trace fanout a` = **100** loads.
- Bit queries: `paths --bits 255,255` on wide256 correctly returns explicit
  `bit_node_missing`/`unknown` (no parent-bus fallback fabrication).
- Replication `{4{a}}`: bus-level `fanout a` returns 0 + `has_bit_select_loads=true` hint;
  `fanout a[0]` returns the 4 real loads, `fanin y` = `a[0]` — this is the documented
  bit-hint behaviour (`_bit_hints.py:53-73`), not a defect.

Consistency / snapshots / cache:
- `verify consistency --full` on `deephier60`: `verified=true`, `coverage_complete=true`,
  0 violations. (chain200 default samples 200/203 → `unknown` + `truncated`, expected;
  `--full` clears reciprocity but bit_mapping/connection stay `unknown` as not-applicable —
  same on chain20, not a scaling regression.)
- `snapshot save/load`: chain100 live vs `--from-snapshot` fanin (102 drivers, maxdist 102)
  and paths (hop 102) identical. Snapshot self-compare works; chain100 vs chain101 diff
  reports added nodes/`coupling_warning`.
- Cache: `graph nodes` on chain200 shows `status=miss` then `hit` on repeat (same key
  `613e9851843e7318`); no semantic drift between cache hit/miss.
- `dataflow` from snapshot reproduces live results exactly (including F1 drift), so
  snapshot/cache do not introduce additional divergence.

No timeouts, no crashes, no non-determinism beyond F3 (explicit error) were observed up to
the tested scale (chain ≤ 1000 parse, ≤ 475 fanin; diamond ≤ 4096 paths; 1804-node widehier).
