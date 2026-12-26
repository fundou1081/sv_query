# P215.4e Independent WIP Delta Re-Review — Round 2 (fix commit b17f4a2f)

- **Reviewer / session / model**: DevEco Code independent read-only WIP-review worker (no repo writes); session id not exposed in worker context; model `deveco/DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `b17f4a2f79b8de3e9638fcc483f6d9e26eb413a9` (`fix(query): close P215.4e WIP review findings`, cherry-picked from worker `18d912f6`; prior WIP HEAD `0517991a`).
- **WIP class**: independent read-only **WIP delta re-review** against design r5, not a design review and not a frozen-tree closure review.
- **Rule Card reviewed**: **YES** — design r5 §3.3 M1–M6, T1–T18, I/N/F controls, §6 matrix, §3.6 claims, §3.7 stats, §9 versions/snapshot, §10 closure, §11 residuals.
- **Verdict**: **READY WITH CAVEATS** — **P0 = 0, P1 = 0, P2 = 6**. The six WIP round-1 P1s are closed and verified; the committed test/ruff gate is green; the remaining items are tracked P2s (mostly the scheduler-accepted deferred M4 relocation, retained structural fallbacks/depth forcing, and a few residual edge/test-coverage clarifications). The WIP is **merge-ready with caveats**; it is not a closure claim and still needs the independent frozen-tree closure review.

---

## 1. Findings

### P0

None.

### P1

None. Each round-1 P1 is closed; verification below.

1. **M5 direction projections (round-1 P1-1) — fixed.**
   - `ports.py` now reads `extra["direction"]`/record/declared and returns the closed enum (`src/sv_query/cli/core/semantic/ports.py:20-23,77-97`); `module_instance_graph.py` uses `port_direction` (`:229`); `session_ops._scope_signals` reads the node direction fact (`:242-247`); `port_direction` accepts the structural enum string.
   - Reproduced: `run_cli.py ports sub --file <ref fixture>` → `rr` `"ref"` (not input); `ports producer --file iface.sv` → `top.u_prod.m` `"interface"`; `test_direction_closed_enum_consumers` also checks MIG `ref/input/output/inout` and passes.

2. **Width-mismatch policy (round-1 P1-2) — fixed for the reported input/concat/packed paths.**
   - `_plan_part_select` input mismatch now emits a coarse carrier only with `whole_status=exact`, `bit_map_status=unknown_width_mismatch` (`connection_extractor.py:598-620`); `_plan_concat` mismatch returns `unresolved/unsupported` (`:647-652`); packed element to a wider port returns `exact/unknown_width_mismatch` (`:625-645`).
   - Reproduced: input `.a(ia[3:0])` → `u.a[3]`/`[4]`/`[7]` all UNKNOWN `port_connection_unresolved`; concat `{p[3:0]}` → whole and bits UNKNOWN; no fabricated `[?]`.
   - Residual output/inout partial-slice width mismatch is noted as P2-1 (the code intentionally keeps the declared low-aligned mapping for output/inout; see below).

3. **Width-mismatch stats/profile parity (round-1 P1-3) — fixed.**
   - `_record_facts` now accepts `unknown_width_mismatch` as a whole fact (`query/connection_provenance.py:340-348`); `trace_profile._profile_signal` uses `driver_stats_outcome` for `driver_count` (`trace_profile.py:453-459,503-504`).
   - Reproduced 4-bit `ia` → 8-bit port: fanin `["top.ia"]`, `driver_stats_outcome.count=1`, profile `driver_count=1`; `test_width_mismatch_whole_stats_match_fanin` and `test_profile_driver_count_matches_stats` pass.

4. **Missing-record descendants (round-1 P1-4) — fixed.**
   - `_port_ancestor`/`_missing_record_scope`/`_descendant_of_instance_port` extend the missing-record predicate to port-derived/descendant nodes (`query/connection_provenance.py:65-115,167`).
   - Reproduced with an emptied record table: `top.u.a`, `top.u.a[3]`, `top.u.y[3]`, `top.u.a.x` all UNKNOWN `port_connection_unresolved`; `top.ia`/`top.ia[3]` remain exact.

5. **Interface member provenance (round-1 P1-5) — fixed.**
   - `materialize_interface_provenance` now builds typed segments/coarse+bit CONNECTION edges (`interface.py:271-430`); `_ensure_member_node` passes `None` for shared parent members; `connection_claim_unknown` decides direct claims by the edge-carried record (`connection_provenance.py:201-247`), so a shared parent’s unrelated link no longer contaminates a valid claim; the old `bridge_interface_member_signals` call is removed from `graph_builder.py:531-542`.
   - Reproduced: `iface.sv` member edges are `precision=coarse/bit` with `src_end`/`dst_end`; H2 `top.bf.addr <- top.u_w.b.addr` → verified; `top.bf.addr[0] <- top.u_w.a[0]` → contradicted; `test_iface_member_edges_are_typed_and_h2_claims_exact` passes.

6. **Gate reds (round-1 P1-6) — fixed.**
   - `test_p215_4c_typed_first_query.py:696-704` now uses `.get("machine", {})`; `graph_builder.py` duplicate imports removed.
   - Reproduced: new 4e file 23 passed; new + adapted 4c 66 passed; ruff on the changed files “All checks passed”; semantic regex gate “no new unregistered hits”.

### P2

#### P2-1 — Output/inout partial-slice width mismatch remains low-aligned exact; clarify against D4/T5 or record the P215.4d R2 exception

- **Where**: `connection_extractor.py:598-620` — the width-mismatch branch is guarded by `if not out and port_width is not None and width != port_width`; for output/inout or equal width, `mapped = min(width, port_width)` and the record returns `("exact","exact")` (the comment cites the P215.4d R2 slice offset contract).
- **Reproduced**: `.y(oy[7:4])` into an 8-bit output port → record `exact/exact`, 4 segments; `top.oy[7:4]`/`top.oy[4]` exact. A declared partial output slice is treated as exact for the mapped bits; the unconnected high port bits are not marked unknown.
- **Why P2**: the input/concat/packed paths now follow T5; the output/inout path is the remaining asymmetry. It may be the intended P215.4d R2 low-aligned contract, but the design F-PORT-PARTSELECT negative (“unknown/mismatched slice range -> T5 unknown”) should be reconciled/recorded, and a control added.
- **Required action**: either apply the width-mismatch `unknown_width_mismatch` policy to output/inout partial slices as well, or register the low-aligned output-slice exception in the design/CLAIMS (with a negative control); the current behavior should not remain an unstated asymmetry.

#### P2-2 — M4 physical relocation to core is deferred; profile `load_count` is still a local fanout count

- **Where**: `src/sv_query/cli/core/semantic/trace_common.py:685` (`class DriverStatsResult`), `:739` (`def driver_stats_outcome`); `trace_profile.py:459` computes `load_count = 0 if fin_unknown else len(fan.nodes)`.
- **Why P2**: design M4 requires the stats function/type in `trace/core/query/connection_provenance.py` (or a core-neutral module) with CLI at most a pure re-export; the implementation uses the CLI as the single physical authority and the profile `load_count` remains a local list length. Driver_count/profile parity now works, and there is no import cycle, but the design’s placement/gate is deferred (scheduler-accepted caveat).
- **Required action**: keep this recorded as the deferred M4 relocation; do not claim the design’s core-authority/import-cycle gate closed until it is moved (P215.5/cleanup or a dedicated follow-up).

#### P2-3 — Structural node-id prefix fallbacks retained (flagged, not newly hidden)

- **Where**: `query/connection_provenance.py:88-115` (`_descendant_of_instance_port` `port_id + "."`/`"["` prefix), `:180-190` (`_descendant_record_fallback` prefix), `builder/passes/connection_mapping.py:102-160` (`signal_id[-len(suffix):]` / `base_id + "[i]"`), `builder/passes/interface.py:261-269` (`definition.port.` prefix scan).
- **Why P2**: these are structural fallbacks, not semantic AST facts; they are retained and flagged per the scheduler disposition. The semantic-regex scanner reports no new unregistered hits, but these non-regex heuristics are not scanned by it.
- **Required action**: keep them registered/flagged; remove or replace with semantic metadata where feasible; do not treat the scanner’s clean result as approval of these heuristics.

#### P2-4 — Top-boundary connection targets are still forced to depth=1

- **Where**: `query/signal.py:149` and `query/signal_targets.py:50` (`if depth is None and is_top_boundary_connection_target: depth = 1`).
- **Why P2**: retained per the pinned `test_p202`/depth behavior; it is an exception to the design’s default-depth parity and should stay recorded rather than silently claimed as generic parity.
- **Required action**: record the exception in the implementation notes/CLAIMS and keep the top-boundary depth test; revisit if the design changes.

#### P2-5 — `_merge_record_unknowns` “any exact record wins” on shared parents hides other per-link unresolved records for that shared node

- **Where**: `query/connection_provenance.py:203-216` (`_merge_record_unknowns` returns `None` on the first exact record; shared interface parents can have an exact writer record plus an unsupported slave record).
- **Why P2**: the H2 writer claim is now correctly verified (edge-record decision) and per-link targets remain correct (`top.u_s.b.addr` is unknown), but a query on the shared parent itself returns exact because the exact writer record wins. The design says shared interface-instance members are context-ambiguous and per-link directions live in records; the shared-parent query semantics are not pinned.
- **Required action**: document the shared-parent target semantics (exact if any exact link, or unknown/ambiguous if any link unresolved) and add a control; keep per-link claims edge-record-based.

#### P2-6 — Residual test-coverage gaps

- **Where**: the new file now covers the round-1 P1s, but still lacks: output/inout partial-slice width mismatch (P2-1), a warm-cache **unresolved** control (the warm-cache A02 test is verified-only), per-shape old 4c/4d snapshot fixtures (only the simple legacy fixture is exercised), F-PORT-INOUT-REF claims (the new direction test checks node/MIG values, not the design’s inout/ref claim pins), F-PORT-CONSISTENCY full parity, and the full F-PORT-STATS matrix.
- **Why P2**: these are closure-coverage debt, not current false-exact regressions; they should be enumerated in the implementation record and added before the frozen-tree closure review.
- **Required action**: add the enumerated controls/tests; do not let the 286-pass count stand in for the full §6 matrix.

---

## 2. What is correct (verified)

- **Record schema/table**: `connection_record.py` single `p215.4e-connection-v1` schema, content-hash `record_id`, strict parse (missing field/record-id mismatch), sorted table, by_id/by_port/by_node/by_edge indexes, conflict retention, no per-edge segment duplication; `from_dict` now also rejects duplicate identical `record_id` entries (P2 fixed).
- **Dynamic-select**: no `top.arr[?]` node/bit/edge; unresolved_select record with sorted deps; both-depth UNKNOWN; `.a(arr[0])` exact control; new test passes.
- **A02 exact closure**: `struct.sv` driver/bit/path claims verified; `u.y[3]<-1'b0` transitive verified; stats `u.a`/`u.a[3]` = 1; adapted test now passes (KeyError fixed).
- **Passthrough/constant/concat/equal-width part-select/unconnected**: typed bit edges, canonical literal nodes, declared-order concat, equal-width `(15,8)` slice metadata, explicit unconnected records; probes/tests pass.
- **Instance array**: the two p202 failures close; drivers/loads counts and typed bit endpoints match.
- **Direction**: node extras and `ports`/MIG/scope now expose `ref`/`interface`/closed enum; `ports` emits unknown rather than dropping; `test_direction_closed_enum_consumers` passes.
- **Interface**: typed member coarse/bit edges with endpoints/precision/record; H2 writer claim verified and bit claim contradicted; shared parent modport_dir `None`; old member-bridge heuristic call removed.
- **Versions/baseline/snapshot**: cache `5.27` / graph `84`; `SNAPSHOT_VERSION 1.0`; additive connection marker/legacy flag; graph fingerprint PASS `3864e016aeb8`; graph baseline 10 passed.
- **Gates**: new 4e file 23 passed; new + adapted 4c 66 passed; control/affected set 200 passed; version pins 28 passed; ruff on changed files passes; semantic regex no new unregistered hits. Base reds remain the known 2 trace + p198_4 ascending; the 3.3a multidim net-init red was reproduced at HEAD and is reported base-identical by the worker.

---

## 3. Commands / results (read-only; clean env, `PYTHONPATH=$PWD/src`, `/Users/fundou/miniconda3/bin/python3`)

```text
git rev-parse HEAD                     b17f4a2f79b8de3e9638fcc483f6d9e26eb413a9
git diff --stat 0517991a b17f4a2f      16 source/test files + review docs; no unrelated files
pytest new 4e file                     23 passed
pytest new + adapted 4c                66 passed
pytest control/affected set            200 passed
      (p200_01, test_verify, p215_3_2f, connection_extractor, p202,
       3.3d, 3.3b, 4d phases 0a/0b/1/2/3, p204_7_4, p215_2_6,
       p197_12, snapshot surface, p194_5g)
pytest version pins (p194_2a, 3.3c)    28 passed
pytest graph baseline                  10 passed
tools/check_graph_fingerprint.py       PASS (3864e016aeb8)
ruff changed files                     All checks passed
tools/check_semantic_regex.py          no new unregistered hits
known base reds                        test_trace_lookup, test_trace_manifest,
                                       p198_4 ascending; 3.3a multidim net init
                                       (1 failed/8 passed, reported base-identical)
custom probes:
  ports sub rr / producer.m            ref / interface (fixed)
  input part-select/concat mismatch    bits/whole UNKNOWN (fixed)
  whole width-mismatch stats/profile   1 / 1 (fixed)
  missing-record bit/descendant        UNKNOWN (fixed)
  iface typed member edges/H2 claims   coarse+bit endpoints; verified/contradicted (fixed)
  from_dict duplicate record_id        ValueError (fixed)
  output/inout partial-slice mismatch  still low-aligned exact (P2-1)
```

No repository files were modified; no full canonical run.

---

## 4. Merge recommendation

**WIP-ready — merge with caveats.** All six WIP round-1 P1s are closed and the targeted/static gates are green. The WIP may be merged for continued work, but:

- do **not** claim P215.4e closure or the design’s core-M4/import-cycle gate (deferred P2-2);
- record P2-1 (output/inout partial-slice width mismatch interpretation), P2-3 (retained structural prefix fallbacks), P2-4 (top-boundary depth exception), P2-5 (shared-parent query semantics) in the implementation record/CLAIMS;
- add the residual tests (P2-6) before the independent frozen-tree closure review;
- keep the known base reds (2 trace + p198_4 ascending + 3.3a multidim) explicit and base-identical; no full canonical before P215.6.

Final closure still requires the independent frozen-tree review (P0/P1=0) and the scheduler’s PLAN/CLAIMS/CURRENT_TODO updates.
