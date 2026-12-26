# P215.4e Independent Pre-Implementation Design Re-Review (r2)

- **Reviewer / session / model**: DevEco Code independent read-only design-review worker (no repo writes); session id not exposed in worker context; model `deveco/DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `7b98593e04dd30a1825ff7da670274d60f0909fb` (`docs(p215): revise 4e design to r2`). Code/tests/tools are identical to base `972f02d7` (verified: only `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md` differs from base; PLAN/CURRENT_TODO/INDEX are docs-only).
- **Review class**: independent pre-implementation **design re-review** of r2 (read-only; no source/PLAN/tests edits; no commit/push). Report written only to `/tmp/p215_4e_design_rereview.md`.
- **Artifact reviewed**: `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md` r2 — 1799 lines, 180485 bytes, sha256 `6d06ae1389c2cf1307f260d80736548dc61827073b44264f94e05fb27e2109c3`. Read in full §0–§11.
- **Rule Card reviewed**: **YES** — §0.1 accepted D1–D8, §3.1–§3.10 (state axes A–J, M1–M6, T1–T18, I1–I17, N1–N12, F1–F9, claim/verify rules, stats semantics, depth parity, projection, precedence/legacy tables), §5–§11 (deletions/phases/rollback, matrix, consumer inventory, tests, versions, closure, decisions).
- **Verdict**: **NOT READY** — **P0 = 0, P1 = 1, P2 = 12**. The four r1 P1s are substantively closed at the rule/authority level, but the required §6 executable matrix row for the new dynamic-select axis (P1-1) is missing, so the P1-1 closure artifact is incomplete; several r1 P2s are only partially disposed. Implementation remains blocked until the P1 row is added and the P2s below are fixed or explicitly recorded.

---

## 1. Findings

### P0

None.

### P1

#### P1-1 — Required §6 matrix row `F-PORT-DYNAMIC-SELECT` (and P2-6's `F-PORT-DUP-RECORD`) is absent; the P1-1 closure artifact is not executable

- **Where**:
  - Task-card acceptance-fixture list names both rows: `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md:213-219` (line 215 `F-PORT-DYNAMIC-SELECT`, line 218 `F-PORT-DUP-RECORD`).
  - T17/T18 reference the fixtures: `:806` (`Positive fixture | F-PORT-DYNAMIC-SELECT`), `:807` (`F-PORT-DUP-RECORD`).
  - §6 variant matrix contains **no** `F-PORT-DYNAMIC-SELECT` / `F-PORT-DUP-RECORD` row: table spans `:1412-1434` (rows PASSTHROUGH … NEG-CONTROLS only); §6 intro claims “Every changed row has one exact expected outcome” `:1410`.
  - §8.1 only requires “all §6 rows F-PORT-*” `:1504-1506`; §8.4 requires mapping to T1–T16 `:1639`; C1 only accepts §6 rows `:1681-1683`.
  - The dynamic Before value exists only in the §2 probe `:321`; the After value only in T17 `:806`.
- **Why P1**: r1 P1-1 required exactly: “Add matrix row F-PORT-DYNAMIC-SELECT (before: false-exact `top.arr[?]`; after: explicit UNKNOWN, no `[?]` node/edge) and negative controls.” T17 is a Rule-Card decision row, not the §6 variant matrix. Without the §6 row the named acceptance fixture, §8.1 test plan, §8.4 traceability and C1 closure cannot be executed/checked as written; the single most important r1 finding is therefore only half-closed. The same structural omission for `F-PORT-DUP-RECORD` (r1 P2-6) is split out as P2-2.
- **Required action**:
  1. Add §6 row `F-PORT-DYNAMIC-SELECT` with deterministic Before/After and controls: Before `top.arr[?]` placeholder + 8 fabricated bits + coarse/bit edges, `u.a`/`u.a[0]` depth1 `['top.arr[?]']` `unknown=None`; After one unresolved_select record (deps sorted `[top.arr, top.idx, top.u.a]`), no `top.arr[?]` node/bit/edge, `u.a` and `u.a[0]` depth1/default UNKNOWN `port_connection_unresolved`, exact lists `[]`, precision unknown, stats `(0,false,false,unknown)`, conflict unknown, parent base/index fanout/claims unknown, `top.arr[idx]` non-port dynamic control unchanged; `.a(arr[0])` exact control.
  2. Wire both new fixtures into §8.1 and §8.4/C1 traceability.
  3. Keep the verified precedence (see §2 below): `port_connection_unresolved` rank 12 beats `dynamic_index` rank 19.

### P2

#### P2-1 — §11.2 B2 still states the rejected r1 D1 storage (edge `extra` record) and open alternatives, contradicting accepted §0.1/M1; header points at a nonexistent §0.3

- **Where**: `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md:5` (“D1–D8 (§0.3/§11.2)” — no §0.3 exists), `:1744-1778` (B2 D1 `:1750-1752` says “edge.extra JSON-safe record”; D3 `:1758-1763` keeps a DRIVER-only alternative; D5 `:1767-1769` “unless review approves a new kind”), versus accepted `:37-97` (D1 graph-level table, edges reference `record_id` only) and M1 `:451-541`.
- **Why P2**: this is exactly the P1-3 storage decision; stale text could re-introduce per-edge full-record payload/O(W²). The primary sections are unambiguous, so it does not reopen P1-3, but it must be removed before implementation.
- **Required action**: replace §11.2 B2 with the accepted D1–D8 text (or delete B2 and point to §0.1); fix the §0.3 pointer.

#### P2-2 — §6 is missing `F-PORT-DUP-RECORD` (T18 fixture)

- **Where**: task card `:218`; T18 `:807`; §6 `:1412-1434` has no row.
- **Required action**: add a deterministic §6 row (two differing records same `(instance_path,port_name)` with fresh marker -> UNKNOWN `port_connection_unresolved`, deps include port id + both record ids; roundtrip preserves both; identical extraction merges; malformed schema/type/recomputed-id/duplicate identical id -> `from_dict` ValueError; single exact record control).

#### P2-3 — Matrix cells still contain disjunctions/conditionals (N10), especially direction/interface/array-precedence

- **Where**:
  - `F-PORT-DIRECTION` `:1425` — `(e.g. extra["direction"] or record)` and “unknown/missing direction … `port_connection_unresolved`” without applying the §3.10 layout precedence (a missing module definition also yields `unknown_layout`/`unresolved_layout`, which outrank rank 12).
  - `F-IFACE-MODPORT` `:1426` — “module/instance/interface member nodes”, “`top.u_w.b.addr` input/output per modport”, “member claims exact where record/layout exact”.
  - `F-IFACE-ARRAY-NEG` `:1427` — “`port_connection_unresolved/unknown_layout` by precedence”.
- **Why P2**: N10 `:929-930` forbids disjunctive expected cells; M5 `:697-746` already gives the deterministic contract (`extra["direction"]` write point; `top.u_w.b.addr=output`, `top.u_s.b.addr=input`; shared interface-instance member `modport_dir=None`), so these are text/precedence fixes, not new semantics.
- **Required action**: pin exact field (`node.extra["direction"]` and `record.direction`), exact per-node modport values, and the exact unknown kind per subcase from §3.10; remove “e.g.”/“or”/“where”/“/”.

#### P2-4 — Phase-1 snapshot marker/legacy-guard timing is still contradictory (r1 P2-2 only partially disposed)

- **Where**: Phase 1 gate `:1347` requires “snapshot 1.0 marker fresh”; §9 Phase-1 table `:1656` adds “additive connection marker fresh; old snapshots guard”; but Phase 3 `:1359-1369` says it adds the “additive snapshot marker/loader legacy flag + old snapshot fixtures.” M6 `:750-782` also couples marker + loader flag.
- **Why P2**: a Phase-1 snapshot cannot be both freshly marked and served by a Phase-3 loader guard; r1 P2-2 required one unambiguous per-phase payload/gate.
- **Required action**: move the marker writer + loader legacy flag scaffolding to Phase 0/1 (schema/snapshot metadata only) or remove “marker fresh / old snapshots guard” from Phase 1 and state Phase-1 snapshots remain unmarked legacy until Phase 3.

#### P2-5 — Warm-cache A02 supersession is not named in §8.3

- **Where**: D2 `:51-56` and §0.2 gap 14 `:142` say the warm-cache A02 test is superseded; §8.3 `:1552-1624` mentions `test_p215_3_2f_cutover_deletion.py` only in a generic grouping and never names `test_p2_3_warm_cache_a02_stays_unknown` (`sim/tests/unit/test_p215_3_2f_cutover_deletion.py:504-528`, verified passing at base expecting unknown).
- **Why P2**: r1 P2-3 required this test in the superseded list with before-fail proof and a warm-cache unresolved control; an implementer following §8.3 will leave it asserting the old unknown result.
- **Required action**: add the named test to §8.3 with before-fail proof; update fresh+cache-hit to verified under F-PORT-A02-EXACT; add an unresolved warm-cache control that stays unknown.

#### P2-6 — Direction-consumer regression tests are absent from §8.3

- **Where**: M5 `:697-736` changes `ports` CLI / scope / MIG / `module_extractor` direction to a closed `input|output|inout|ref|interface|unknown` enum (unknown emitted, not dropped; `_DIRECTIONS` removed), but §8.3 `:1552-1624` does not list `test_p194_5_12_ports_reg.py`, `test_p199_5_ports_scope.py`, `test_cli_semantic_queries.py`, `test_non_ansi_port.py`, `test_comment_handling.py`.
- **Why P2**: r1 P1-2 required these consumers/tests in the inventory; their exact expectations will change.
- **Required action**: add each test (and the 3.3d P-IFACE rows) to §8.3 with the exact changed direction values; no skip/xfail.

#### P2-7 — T13’s “pinned per-fixture counts §3.7” reference is false; F-PORT-STATS remains qualitative

- **Where**: T13 `:802` control says “pinned per-fixture counts §3.7”; §3.7 `:1050-1087` contains only the rule, no count table. F-PORT-STATS `:1430` pins `u.a=1`, `u.y=1`, `top.oy=1`, `top.ia=0` but leaves “multi_driver/conditional/conflict deterministic by exact facts” without values.
- **Why P2**: r1 P1-4 item 3 required exact counts/multi/conditional/conflict/profile values for F-PORT-STATS; the fact-identity rule is deterministic, but the evidence table is not actually present.
- **Required action**: add a small per-fixture count table (PASSTHROUGH/A02/CONST/CONCAT/PARTSELECT/UNCONNECTED/INST-ARRAY/UNPACKED/top output; driver_count/load_count/multi/conditional/conflict/profile) and point T13/F-PORT-STATS at it.

#### P2-8 — Interface member-direction representation is inconsistent between M1 prose and the frozen schema

- **Where**: M1 `:534-536` says interface links are recorded “with explicit member list/directions”; the frozen `p215.4e-connection-v1` fields `:466-497` have one `direction` per record, `segments`, and no member list. M5 `:737-746` says per-link member directions live in records.
- **Why P2**: the schema can support per-member records (`port_name="<port>.<member>"`, `direction=<member dir>`, `role=interface_link`), but the card does not say so; an implementer may add an unlisted schema field or lose member directions.
- **Required action**: pin “one record per whole interface link (`direction=interface`, unknown layout) plus one record per resolved `<port>.<member>` with member direction/role/endpoints”; or add a versioned `members` field to the schema.

#### P2-9 — Target-filter pruning of connection records/edges is ambiguous and can make in-target ports false-UNKNOWN

- **Where**: M2 `:577-584` says “filtered/out-of-target connection records/edges are pruned deterministically when endpoints are not retained” and “MUST NOT … add an edge whose endpoint is absent”; the existing `filter_target` (`src/sv_query/trace/core/graph_builder.py:442-507`) drops out-of-target parents (e.g. `--module top.u` drops `top.ia`), while the in-target port `top.u.a` remains.
- **Why P2**: if “any endpoint not retained” is implemented literally, every instance-port record in submodule-target builds is pruned, turning an exact in-target port into missing-record UNKNOWN. No §6 row/control covers target-filtered builds.
- **Required action**: pin the rule (e.g. keep the record while the port node is retained; drop only pruned endpoints and materialize no carrier edge across a pruned endpoint; record `parent_endpoint_pruned` and keep the port’s whole/bit exactness where the remaining endpoint is exact) and add a target-module control.

#### P2-10 — M4 stats authority placement vs the existing CLI `driver_stats_outcome` risks a second stats implementation

- **Where**: M4 `:667-696` requires one shared stats path; M1/M3 create `query/connection_provenance.py` for “M4 stats helper” `:1301`; the existing implementation is `src/sv_query/cli/core/semantic/trace_common.py:732` and is imported by `cli/core/semantic/trace.py:65,531`; `graph_session.py` has its own counts.
- **Why P2**: leaving `driver_stats_outcome` in CLI while adding a query M4 helper would create two stats authorities, violating I1/C2.
- **Required action**: specify the core location and the delegation/removal of the CLI helper (and the GraphSession/profile callers), with a no-duplicate grep control.

#### P2-11 — “Fresh missing record -> UNKNOWN” scope is not restricted to instance ports

- **Where**: M3 `:626-644` says a fresh missing record affecting the target returns `port_connection_unresolved`; M4 `:670-675` says “port node”; T12 `:801` says top-level boundary is not A02-guarded; module-definition port nodes (`sub.a`) have no instance connection record.
- **Why P2**: an over-broad `node.is_port` test would make module-definition/top-level port nodes unknown and regress 3.3d exact controls. The intent is clear but not pinned.
- **Required action**: state that missing-record UNKNOWN applies only to instance-port/port-derived-descendant nodes; top-level boundary and module-definition port nodes are excluded (unless a legacy predicate applies).

#### P2-12 — Direction write point and interface member direction helper are under-specified for two existing branches

- **Where**: `apply_port_layout` (`src/sv_query/trace/core/semantic/layout_resolver.py:265-309`) returns early for `STATUS_NOT_DECLARED` (`:298-299`) without writing direction; `port_member_layout` (`:241-256`) currently constructs `PortLayout` without a direction and has no modport argument, while M5 `:712-714` says it “carries member direction.”
- **Why P2**: M5 says every port node gets `extra["direction"]`; a `not_declared` port node would keep no direction, and the member helper needs a modport source. This is implementable but must be pinned to avoid a second direction path.
- **Required action**: specify the `not_declared` behavior (write `unknown` for port nodes or explicitly exempt) and how `port_member_layout` receives the modport (parameter vs interface-link record) while keeping `apply_port_layout` the single node-direction writer.

#### P2-13 — Stale revision/table references

- **Where**: `PLAN revision 68` at `:3`, `:103`, `:220` (HEAD PLAN is revision **71**); “T1-T16” at `:233`, `:1639`, `:1799` (rule table is now T1–T18); header `:5` cites §0.3 (decisions are §0.1).
- **Required action**: update to the actual revision and T1–T18 anchors.

---

## 2. What is correct (verified independently)

- **P1-1 (dynamic/unresolved select) rule is otherwise closed**: explicit closed-set C `:381-397` has no escape hatch; T17 `:806` pins `unresolved_select`, dependencies `[base array, index signal ids, port id]`, no `base[?]`, both-depth UNKNOWN, `(0,false,false,unknown)`, parent-dependency unknown; M1 structured API `:513-527` forbids synthetic `[?]` and the wrapper omits unresolved descriptors. **Rank precedence verified in source**: `port_connection_unresolved` is REASON_RANK 12 and `dynamic_index` 19 (`src/sv_query/trace/core/query/query_provenance.py:44-68`), so T17’s precedence statement is correct.
- **P1-2 (single direction authority) is closed at design level**: M5 `:697-749` defines one closed enum helper, `PortLayout.direction` sourced only from it, `get_port_name_and_direction` delegates, `apply_port_layout` is the single node write point, NodeKind is compatibility only, and consumers `ports`/scope/MIG/`module_extractor`/connection/driver/assign extractors are listed; deletion list `:1303-1322` removes `_port_extra`, `_symbol_port_direction`, NodeKind-first `ports` mapping. Source confirms the gaps the design removes (`ports_ifaces.py:152-182` default input / `"out" in` substring; `layout_resolver.py:195-203`; `apply_port_layout` currently writes no direction).
- **P1-3 (record store/schema/no O(W²)) is closed**: graph-level `connection_records` in `to_dict`/`from_dict` with content-hash `record_id`, edges/nodes reference id only, segments stored once, JSON-native endpoints via `edge_end_to_dict`/`edge_end_from_dict` (verified present in `src/sv_query/trace/core/graph/endpoints.py:130,172`), indexes by id/port/node/edge rebuilt on load, strict validation, duplicate/conflict T18. `to_dict`/`from_dict` are additive-key tolerant (`models.py:766-1051`), and the existing 9 provenance families / snapshot marker flow (`models.py:44-113`, `snapshot_manager.py:160-210,270-330`) supports adding a 10th family without changing `SNAPSHOT_VERSION`. No full record per edge -> no O(W²).
- **P1-4 (multi-source/bit-only mapping + whole-target stats/traversal) is closed at rule level**: M2 `:588-613` emits coarse carriers + typed bit/range edges sharing one `record_id` (whole signal, constant literal+bits, concat per-source carriers, part-select range, unpacked/array-of-instance elements; no synthetic concat/DRIVER); M3 `:645-659` adds CONST/literal append at depth1+default, whole-target record/bit-child projection, parent-dependency unknown; M4 `:667-696` pins fact identity = distinct exact source node ids after whole/bit dedup, multi/conditional/conflict rules, profile parity. F-CONCAT (count2, p/q disjoint, conflict none), F-INST-ARRAY (drivers2/loads2), T11 unpacked (count4/multi true/conflict none) are pinned. Source confirms the current profile/traversal gaps the design fixes (`trace_profile.py:499-500` uses `len(fin.nodes)`; `_handle_connection_source` has no CONST branch; depth1 `_find_drivers` appends any source).
- **P2-1 legacy predicate is now deterministic** (`:758-772`, conditions (a)-(f), reason text unchanged, per-shape fixtures) and **P2-6 duplicate/expression** is addressed (D4/I17; T18; no typed-IR escape hatch).
- **P2-7 pipeline is mostly addressed**: single cached extractor result, explicit stage order `connection_provenance` after `extract_edges`, `connection_mapping` after `filter_target`, `EndpointBinder` DRIVER-only, placeholder boundary, fingerprint delta (`:542-587`).
- **Determinism/version/scope**: `record_id` canonical-JSON content hash + sorted table; `make_unknown` sorts/dedups deps (`query_provenance.py:109-116`); no preassigned cache/graph numbers; payload change bumps cache+graph together with enumerated delta; snapshot 1.0 additive marker only; P215.4f/P215.5/P215.6 explicitly unclaimed; no full canonical.
- **Baseline grounding reproduced**: dynamic `.a(arr[idx])` still fabricates `top.arr[?]` and returns it as exact driver with `unknown=None` (custom probe); `test_p202_connection_scope.py` + `test_connection_extractor.py` + `test_p215_3_3d_port_layout.py` = 2 failed / 47 passed; warm-cache A02 selected test 1 passed expecting unknown. Code/tests are byte-identical to `972f02d7`; only the design card plus docs/PLAN/INDEX/CURRENT_TODO changed.

---

## 3. Commands / probes run (read-only; clean env, `PYTHONPATH=$PWD/src`, `/Users/fundou/miniconda3/bin/python3`)

```text
git rev-parse HEAD                      7b98593e04dd30a1825ff7da670274d60f0909fb
git diff --stat 972f02d7 7b98593e      only docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md (+docs/PLAN/INDEX/TODO)
wc -l / wc -c / sha256                 1799 lines / 180485 bytes / 6d06ae1389c2cf...
grep/read source                       query_provenance.py (REASON_TEXT/RANK/make_unknown),
                                       endpoints.py (edge_end_to_dict/from_dict),
                                       layout_resolver.py (PortLayout/port_member_layout/apply_port_layout),
                                       ports_ifaces.py (get_port_name_and_direction),
                                       models.py (_PROVENANCE_FAMILIES/to_dict/from_dict/_filter_json_safe),
                                       snapshot_manager.py (save/load markers),
                                       signal_traversal.py (_handle_connection_source/_find_drivers),
                                       trace_profile.py (driver_count=len(fin.nodes)),
                                       trace_common.py (driver_stats_outcome location),
                                       graph_builder.py (pipeline/stage order/_filter_by_target),
                                       bit_expansion.py, connections.py ([?] fabrication)
custom /tmp probe                      dynamic `.a(arr[idx])`: `top.arr[?]` exists;
                                       `trace_fanin_outcome('top.u.a',depth=1)` returns
                                       the placeholder with `unknown=None` (false exact)
targeted pytest                        test_p202_connection_scope + test_connection_extractor
                                       + test_p215_3_3d_port_layout: 2 failed, 47 passed
targeted pytest                        test_p215_3_2f_cutover_deletion -k warm_cache_a02: 1 passed
```

No repository files were modified; no full canonical run (P215.6 deferral).

---

## 4. Implementation gate

**BLOCKED / NOT READY.** Before implementation authorization:

1. Add the §6 `F-PORT-DYNAMIC-SELECT` row with deterministic Before/After/controls and wire it into §8.1/§8.4/C1 (P1-1). Add the `F-PORT-DUP-RECORD` §6 row (P2-2).
2. Dispose or explicitly record P2-1…P2-13; at minimum before code: replace stale §11.2 B2 D1–D8 (esp. D1 edge-extra storage) with the accepted §0.1 decisions (P2-1), resolve the Phase-1/Phase-3 snapshot marker contradiction (P2-4), add the warm-cache A02 supersession + direction-consumer tests (P2-5/P2-6), pin interface per-member record representation (P2-8), and pin target-filter record retention (P2-9).
3. An independent read-only re-review of the updated r2 must return **P0=0 / P1=0**.
4. Then implement per §5.3 phases with independent WIP review and frozen-tree closure review; no full canonical until P215.6; no P215.4f/P215.5/P215.6 claims.

D1–D8 as recorded in §0.1 are accepted and internally sound; the blocker is the missing executable matrix artifact for the new dynamic-select axis plus the residual P2 contradictions, not a new semantic axis.
