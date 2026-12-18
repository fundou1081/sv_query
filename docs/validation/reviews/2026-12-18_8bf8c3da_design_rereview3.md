# P215.4e Independent Design Delta Re-Review — Round 3 (r3)

- **Reviewer / session / model**: DevEco Code independent read-only design-review worker (no repo writes); session id not exposed in worker context; model `deveco/DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `8bf8c3da06b495de7aba64a5f859a24531aa4448` (`docs(p215): revise 4e design to r3`). Code/tests/tools are identical to base `972f02d7`; the delta from r2 is docs/PLAN/INDEX/CURRENT_TODO plus the recorded r2 review (verified: no non-doc files changed).
- **Review class**: independent pre-implementation **design delta re-review** of r3 (read-only; no source/PLAN/tests edits; no commit/push). Report written only to `/tmp/p215_4e_design_rereview3.md`.
- **Artifact reviewed**: `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md` r3 — 1933 lines, 194001 bytes, sha256 `a504ac5c8403e4691a1570d356b9bb6530cc44f8126d045251fa0ec141d62aac`. Full r2→r3 delta read plus the changed sections in context.
- **Rule Card reviewed**: **YES** — §0.1 accepted D1–D8, §3.1–§3.10 (A–J, M1–M6, T1–T18, I1–I17, N1–N12, F1–F9, claim/verify, stats, depth, projection, precedence/legacy), §5–§11 (phases/rollback, matrix, inventory, tests, versions, closure, decisions).
- **Verdict**: **NOT READY** — **P0 = 0, P1 = 1, P2 = 7**. r3 closes the r2 P1-1 matrix-row gap and disposes nearly all r2 P2s, but the newly added **authoritative** §3.7 per-fixture stats table contains wrong `profile load_count` values that directly contradict the §6 matrix and the current traversal behavior. That is a wrong pinned expected answer (P1) in the very artifact r3 added to close P2-7.

---

## 1. Findings

### P0

None.

### P1

#### P1-1 — §3.7 “authoritative” stats table pins wrong `prof_lc` values for at least four fixtures (contradicts §6 and base traversal)

- **Where**:
  - New table is declared authoritative: `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md:1144-1173` (preamble: `prof_dc`/`prof_lc` = “profile `driver_count`/`load_count` for the same target (fanin/fanout depth1 exact list lengths)”).
  - Wrong rows: `F-PORT-CONST u.a` `:1160` (`prof_lc 0`), `F-PORT-CONCAT u.a` `:1161` (`prof_lc 0`), `F-PORT-UNCONNECTED u.a` `:1165` (`prof_lc 0`), `F-UNPACKED-ARRAY-PORT u.y` `:1169` (`prof_lc 0`).
  - Same card contradicts these values: `F-PORT-UNCONNECTED` expected cell says “fanout `u.a` `[u.y]` internal exact” `:1524`; §2 P-UNCONNECTED probe says `fanout u.a=['top.u.y']` `:322`; §2 P-UNPACKED probe says `u.y[0]->oy[0]` `:321`; `F-PORT-A02-EXACT u.a` table row is `prof_lc 1` `:1158` even though it is the same constant-tie + internal `assign y=a` shape as F-PORT-CONST.
- **Reproduced at HEAD (clean env)**: fanout depth1 for the design fixtures is non-empty:
  - `F-PORT-UNCONNECTED` `top.u.a` -> `['top.u.y']` (load_count 1, table says 0).
  - `F-PORT-CONST` `top.u.a` -> `['top.u.y']` (load_count 1, table says 0).
  - `F-PORT-CONCAT` `top.u.a` -> `['top.u.y']` (load_count 1, table says 0).
  - unpacked-array port `top.u.y` -> `['top.oy']` (load_count 1, table says 0; the §2 probe confirms `u.y[0]->oy[0]`).
- **Why P1**: T13 `:860` and F-PORT-STATS `:1531` consume this table as the pinned stats parity source; an implementer/tester following it will encode `profile load_count=0` while `trace_fanout_outcome(depth=1)` returns 1, producing a silent wrong answer and a failing/incorrect C4 parity test. This is a wrong pinned expected value, not a latent edge case.
- **Required action**:
  1. Correct the table to match fanout depth1 exact list lengths (at minimum: CONST `u.a` = 1, CONCAT `u.a` = 1, UNCONNECTED `u.a` = 1, UNPACKED `u.y` = 1; add the whole-vs-element list convention if the outcome is element-wise).
  2. Re-derive every row with a probe (unfiltered build) and add a note that `prof_lc` is the exact `trace_fanout_outcome(depth=1)` node count, not “external loads only”; make F-PORT-CONST/CONCAT/UNCONNECTED explicitly list the `u.a -> u.y` internal load.
  3. Keep the table consistent with F-PORT-A02-EXACT `u.a` (already 1), which is the same shape.

### P2

#### P2-1 — `F-PORT-DUP-RECORD` pins a dependency order that contradicts `make_unknown` sorting

- **Where**: `:1536` says deps “sorted `[<port_node_id>, <record_id_1>, <record_id_2>]` (record ids sorted)”. M1 `record_id` is `"conn:"+sha256...` `:470-472`; `make_unknown` sorts all dependency strings (`src/sv_query/trace/core/query/query_provenance.py:109-116`). `"conn:…"` sorts before `"top.u.a"`, so the actual pinned order is `[record_id_1, record_id_2, port_node_id]`.
- **Required action**: pin the literal sorted order produced by `make_unknown` (record ids first) or remove the explicit order and say “sorted unique”; add the exact expected `query_unknown.dependencies` in the fixture.

#### P2-2 — `F-PORT-DIRECTION` still claims top-level ports have a matching `record.direction`

- **Where**: `:1526` says “top-level and instance port nodes carry `node.extra["direction"]` … plus matching `record.direction`”. M3 `:658-667` (missing-record scope) and T12 `:853` say top-level boundary ports have no instance connection record and are not A02-guarded.
- **Required action**: restrict “matching `record.direction`” to instance/port-derived nodes; top-level ports pin only `node.extra["direction"]` (and existing exact/empty semantics).

#### P2-3 — Target-filtered retained-record state (`parent_endpoint_pruned`) is not a Rule-Card state/T row and its exact lists are not pinned

- **Where**: new field `:493-494`, M2 rule `:591-607`, F-PORT-PASSTHROUGH control `:1515`. The control says in-target `top.u.a`/`top.u.y` stay “exact with `parent_endpoint_pruned` … port NOT false-UNKNOWN” but does not pin fanin/fanout lists, stats, or claims for the input port whose parent was pruned (e.g. `top.u.a` fanin `[]` exact vs unknown).
- **Why P2**: this is a new exactness state (“exact empty because the real parent is out of target”) not represented in state axis D or T1–T18; it could read as false exact empty, the class of error r1/r2 were closing.
- **Required action**: add a T-row/state entry for target-filter retention (`parent_endpoint_pruned`) and pin the exact fanin/fanout/stats/claim results for the F-PORT-PASSTHROUGH `--module top.u` control; state explicitly that target-mode exact-empty is the intended in-target contract (or mark it unknown if not).

#### P2-4 — `F-IFACE-ARRAY-NEG` does not pin the whole interface-port-array record and conflates query vs claim

- **Where**: `:1528` says “NO member nodes/materialized records for this fixture” but does not say whether the whole array port has a whole interface-link record (`direction=interface`, unresolved layout). It also says a member query resolves as `not_found` “(claim-only `unresolved_endpoint`, no query_unknown kind)”; `unresolved_endpoint` is a claim-only kind, while a fanin/fanout query on a missing node is `not_found` resolution.
- **Required action**: pin the whole-array record presence/status and the exact query vs claim outcomes separately (query resolution token vs `unresolved_endpoint`).

#### P2-5 — M4 “thin delegate/re-export” is ambiguous against the “exactly one definition” grep control

- **Where**: M4 `:698-708` says the CLI helper “is reduced to a thin delegate/re-export of the core function (or deleted)” and “No-duplicate grep control: exactly one definition of `driver_stats_outcome`”. A `def driver_stats_outcome(...)` delegate is a second definition.
- **Required action**: pin “re-export (`from ... import driver_stats_outcome`) or delete; no wrapper `def`”, and name the exact core module/function (and the `trace.py`/`graph_session.py`/`trace_profile.py` imports) so the grep control is satisfiable.

#### P2-6 — `F-IFACE-MODPORT` over-specifies claims for every member and uses an incompletely defined `top.u_s` fixture

- **Where**: `:1527` pins `top.u_prod.m.data`, `top.u_w.b.addr`, `top.u_s.b.addr`, `top.u_s.b.data` and says “member driver/bit/path claims verified for every pinned exact member record”; the row’s RTL setup names only `iface.sv` + H2 writer/slave `bus_if bf()`, not the `u_s` instance/modports.
- **Required action**: add the full H2 fixture (instances/modports/connections) and pin which claim type is verified for each member; do not require driver/bit/path claims for a member unless its own record/layout proves them.

#### P2-7 — PLAN revision reference is stale at the reviewed HEAD

- **Where**: header `:3` says “PLAN revision 72”; actual `PLAN.md` at HEAD `8bf8c3da` is **73** (at the r3 base `02bb7a6c` it was 72). The card correctly says “r3 written on `02bb7a6c`”, but the reviewed tree’s revision is 73.
- **Required action**: update the header to the HEAD revision (or label it “base rev”, not the reviewed HEAD rev) when the scheduler records the r3 review.

---

## 2. What is correct (verified)

- **r2 P1-1 is now closed at the artifact level**: `F-PORT-DYNAMIC-SELECT` and `F-PORT-DUP-RECORD` are present in §6 (`:1535-1536`), mapped to T17/T18 (`:859-860`), wired into §8.1 (`:1609-1613`), §8.4 (`:1767`) and C1 (`:1810-1812`). The dynamic row pins Before (fabricated `top.arr[?]`, false exact `unknown=None`), After (ONE `unresolved_select` record, deps `['top.arr','top.idx','top.u.a']`, no node/bit/edge, both-depth UNKNOWN, stats `(0,false,false,unknown)`, parent base/index fanout unknown, `.a(arr[0])` exact control, non-port dynamic unchanged). The duplicate row pins both records, conflict UNKNOWN, no first/last, roundtrip, malformed-table `ValueError`.
- **Rank precedence verified in source**: `port_connection_unresolved` = rank 12, `dynamic_index` = 19, `make_unknown` sorts/dedups deps (`src/sv_query/trace/core/query/query_provenance.py:44-68,109-116`), so T17’s precedence claim is correct.
- **r2 P2s substantively disposed**:
  - Stale §11.2 D1 removed: B2 now points to accepted §0.1 and restates graph-level `connection_records`/`record_id`, no edge-extra full record (`:1876-1910`).
  - Matrix disjunctions fixed: `F-PORT-DIRECTION` pins `node.extra["direction"]` and missing-module `unknown_layout` precedence (`:1526`); `F-IFACE-MODPORT` pins one whole record + per-member records and exact modport values (`:1527`); `F-IFACE-ARRAY-NEG` pins `unknown_layout`/no fabricated members (`:1528`); `F-INST-ARRAY` pins drivers/loads (`:1529`).
  - Phase marker timing fixed: Phase 1 adds marker writer + loader-flag scaffolding, Phase 3 wires the structural guard (`:1440-1467`, `:1782`).
  - Warm-cache A02 supersession named with before-fail and unresolved control (`:1681-1691`); direction-consumer tests enumerated (`:1692-1701`).
  - Interface member schema pinned: one whole record + one per `<port>.<member>` record, no `members` list (`:535-550`); `port_member_layout` gains `modport_direction` (`:764-770`).
  - Target-filter pruning pinned (keep record when `port_node_id` retained, `parent_endpoint_pruned`, no cross-endpoint carrier) (`:591-607`).
  - M4 authority pinned to the core module with a single-definition grep (`:698-708`).
  - Missing-record scope pinned to instance/port-derived nodes, excluding top-level/module-definition (`:658-667`).
  - Direction write point pinned (`not_declared` writes `unknown`; single writer) (`:749-770`).
  - Stale T1-T16 refs updated to T1-T18 (`:234`, `:1763`, `:1933`); header pointer fixed to §0.1 (`:5`).
- **Determinism/scope**: record_id content hash + sorted table, `make_unknown` sorted deps, stage order + fingerprint delta, no preassigned version numbers, snapshot 1.0 additive marker, P215.4f/P215.5/P215.6 unclaimed, no full canonical. Code/tests identical to base; only docs/PLAN/INDEX/TODO changed.
- **Baseline reproduced at HEAD**: `test_p202_connection_scope.py` + `test_connection_extractor.py` + `test_p215_3_3d_port_layout.py` = 2 failed / 47 passed (the two known p202 R5 failures); warm-cache A02 selected test = 1 passed expecting unknown. Dynamic `[?]` false-exact probe reproduced.

---

## 3. Commands / probes run (read-only; clean env, `PYTHONPATH=$PWD/src`, `/Users/fundou/miniconda3/bin/python3`)

```text
git rev-parse HEAD                      8bf8c3da06b495de7aba64a5f859a24531aa4448
git diff --stat 972f02d7 8bf8c3da      only docs/PLAN/INDEX/CURRENT_TODO + design card
git diff 7b98593e 8bf8c3da -- card      full r2->r3 delta read
wc -l / wc -c / sha256                 1933 lines / 194001 bytes / a504ac5c8403e469...
git show 02bb7a6c:PLAN.md              plan revision 72
git show 8bf8c3da:PLAN.md              plan revision 73
grep/read source                       query_provenance.py (RANK/make_unknown),
                                       endpoints.py, layout_resolver.py, ports_ifaces.py,
                                       models.py/_PROVENANCE_FAMILIES, snapshot_manager.py,
                                       signal_traversal.py, trace_profile.py
custom /tmp probe 1                    UNCONNECTED: u.a FAN ['top.u.y']; u.y FIN ['top.u.a']
                                       CONST: u.a FAN ['top.u.y']
                                       CONCAT: u.a FAN ['top.u.y']
custom /tmp probe 2                    unpacked array: top.u.y FAN ['top.oy'] (prof_lc 1)
targeted pytest                        p202 + connection_extractor + 3.3d: 2 failed, 47 passed
targeted pytest                        test_p215_3_2f_cutover_deletion -k warm_cache_a02:
                                       1 passed (expects unknown at base)
```

No repository files were modified; no full canonical run (P215.6 deferral).

---

## 4. Implementation gate

**BLOCKED / NOT READY.** Before implementation authorization:

1. Correct the §3.7 per-fixture stats table `prof_lc` (and any other wrong values) to match `trace_fanout_outcome(depth=1)`; at minimum CONST/CONCAT/UNCONNECTED `u.a` = 1 and UNPACKED `u.y` = 1, with a probe-backed note (P1-1).
2. Dispose or explicitly record P2-1…P2-7; at minimum before code: pin the `F-PORT-DUP-RECORD` sorted dependency order (P2-1), restrict `record.direction` to instance ports (P2-2), add the target-filter state/T-row (P2-3), pin the interface-array whole-record/query-vs-claim (P2-4), and pin the M4 re-export vs wrapper (P2-5).
3. An independent read-only re-review of the corrected r3 must return **P0=0 / P1=0**.
4. Then implement per §5.3 phases with independent WIP review and frozen-tree closure review; no full canonical until P215.6; no P215.4f/P215.5/P215.6 claims.

D1–D8, the T17/T18 rule rows, the record schema, the direction authority, the target-filter retention rule and the M4 authority are now internally coherent. The remaining blocker is the wrong authoritative stats values plus residual P2 pinning, not a new semantic axis.
