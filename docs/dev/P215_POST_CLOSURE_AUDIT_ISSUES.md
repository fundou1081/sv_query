# P215 post-closure independent audit issue register

Status: **OPEN** — triaged 2026-12-24 from four independent read-only workers at
`5cc12a54`. The audit was performed after P215.6 closure; its counterexamples are
outside the closed P215.6 acceptance suite. No source change has been made yet.

Counts: **P0=1, P1=6, P2=24** (plus per-report observations). Raw reports and
reproductions:

- [snapshot audit](../validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SNAPSHOT.md)
- [query audit](../validation/2026-12-24_P215_POST_CLOSURE_AUDIT_QUERY.md)
- [CLI/session audit](../validation/2026-12-24_P215_POST_CLOSURE_AUDIT_CLI.md)
- [invariants audit](../validation/2026-12-24_P215_POST_CLOSURE_AUDIT_INVARIANTS.md)
- [summary](../validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SUMMARY.md)

## Query / bit semantics (`AUDIT-Q`)

| ID | Sev | Issue | Root cause / next check |
|---|---|---|---|
| AUDIT-Q01 | P0 | Width-mismatched ascending destination maps bits reversed (`logic [3:0] a; logic [0:7] y; assign y=a` gives `y[3]<-a[3]`, `y[4]<-0`; expected `y[3]=0`, `y[4]<-a[3]`); false verified. | `endpoint_compiler._compile_pair` reverses already-LSB-first dst specs when `_is_ascending(dst_end)` and width differs. Reproduced independently; Verilator + 416-bit sweep. |
| AUDIT-Q02 | P1 | `verify claim` returns verified for dynamic-index driver/path while trace says precision unknown/dynamic_index true. | `verification._claim_unknown_info` has no dynamic-index guard; driver/path membership path returns verified. |
| AUDIT-Q03 | P2 | Accepted-IR bitwise/ternary exactness depends on unrelated source-bit materialization; source-only circuit is unknown. | `materialize_expression_facts` only creates dst/const bits; source bits require another assignment. |
| AUDIT-Q04 | P2 | Exact no-dependency shift bit: `drivers=[]`, `driver_count=1`, no unknown. | driver_count not derived from exact subset. |
| AUDIT-Q05 | P2 | Dynamic read taints unrelated static sibling reads (`z=mem[1]` unknown when `y=mem[idx]`). | Parent mark leaks to siblings; need read-only taint boundary. |
| AUDIT-Q06 | P2 | Packed-struct 1-bit member unknown despite exact direct constant driver. | Parent concat edge injects unknown over direct typed child. |
| AUDIT-Q07 | P2 | Packed-multidim element source loses per-bit mapping (`y=p[0]`). | `_bit_base`/`_source_is_bus` misclassify packed element as non-bus. |

## Snapshot / IR / cache (`AUDIT-S`)

| ID | Sev | Issue | Root cause / next check |
|---|---|---|---|
| AUDIT-S01 | P1 | Graph-payload roundtrip `from_json(g.to_json())` silently promotes legacy provenance to fresh; subsequent save/load returns exact/unknown-free. | Fresh defaults in `models.py`; provenance marking only in `load_snapshot`, not `from_json`/`from_dict`. |
| AUDIT-S02 | P2 | v1 envelope with current IR marker accepted as fresh; contract says all v1/absent marker legacy. | `from_dict`/version validation does not gate IR marker against envelope version. |
| AUDIT-S03 | P2 | `SnapshotManager.save` coerces explicit `graph_version: null` to 1.0 while direct load rejects it. | `snapshot_manager.py` defaulting before validation. |
| AUDIT-S04 | P2 | Non-hashable graph_version/endpoint kind raises raw `TypeError` not `ValueError`. | `snapshot_schema.py` membership lookup unguarded. |
| AUDIT-S05 | P2 | Malformed nodes/edges containers not type-validated; empty containers silently yield empty graph; null/int crash. | Snapshot payload parser lacks shape validation. |
| AUDIT-S06 | P2 | "Old reader rejects v2 by version" false for old public `SignalGraph.load_snapshot`. | Old API accepted v2/unknown/v1+literal; contract applies only SnapshotManager/UnifiedTracer readers or needs correction. |

## CLI / session (`AUDIT-C`)

| ID | Sev | Issue | Root cause / next check |
|---|---|---|---|
| AUDIT-C01 | P1 | Session `verify_consistency` with `checks: []` silently defaults to `connection` and returns verified; direct API and CLI reject empty selection. | `graph_session.py:422 request.get("checks") or ("connection",)`. |
| AUDIT-C02 | P1 | Session `drivers`/`loads` unknown target returns `ok:true,count:0,precision:unknown`; CLI returns E_SIGNAL_NOT_FOUND. | session success path diverges from CLI contract. |
| AUDIT-C03 | P2 | `capabilities.json_contract.session.request.op` is stale 7-op string vs `ops` 10 + `builtin_ops=[version]`. | `session.py:65/66/69` literal descriptor. |
| AUDIT-C04 | P2 | Session entrypoint advertises `--no-cache`, but `session --serve` has no such option (rc2). | descriptor/capability mismatch. |
| AUDIT-C05 | P2 | Session dataflow unresolved endpoint returns E_HANDLER_FAILED instead of E_SIGNAL_NOT_FOUND. | graph_session ValueError mapping. |
| AUDIT-C06 | P2 | Documented `E_FILELIST_NOT_FOUND` never emitted; missing filelist path returns E_FILE_NOT_FOUND. | errors.py mapping / docs mismatch. |
| AUDIT-C07 | P2 | Documented `E_TARGET_NOT_FOUND` never emitted; missing scope/instances targets return E_INVALID_REQUEST. | docs vs errors mapping. |
| AUDIT-C08 | P2 | Old snapshot missing MIG: instances gives E_SNAPSHOT_NO_MIG, drivers gives E_INTERNAL (CLI) / E_HANDLER_FAILED (session). | inconsistent missing-MIG error mapping. |
| AUDIT-C09 | P2 | USER_GUIDE_EN says session verify_consistency only implements connection; actual implements reciprocity/bit/connection. | doc stale. |
| AUDIT-C10 | P2 | LOCAL_GRAPH_SESSION status says verify/scope/instances unsupported, contradicting own §4/runtime. | doc stale. |
| AUDIT-C11 | P2 | Session `version` accepts non-mapping arguments as ok; other ops reject. | `session.py:134-135` skips argument validation. |

## Structural / path / dataflow invariants (`AUDIT-I`)

| ID | Sev | Issue | Root cause / next check |
|---|---|---|---|
| AUDIT-I01 | P1 | `paths --directed` says not found while `dataflow analyze` says reachable on ordinary typed-bit circuits (105/8356 pairs swept). | `PathResolver._neighbors` lacks typed-bit expansion; dataflow has it. |
| AUDIT-I02 | P1 | Snapshot/cache roundtrip changes path/dataflow choices due to edge-order drift (120/5492 paths, 13/4176 dataflow pairs). | `to_dict` writes adjacency order vs live insertion order; BFS/equal-score tie-breaking order-dependent. |
| AUDIT-I03 | P2 | `verify consistency --checks reciprocity` TypeError on unknown-neighbor outcome (`assign y={2{a}}`). | nested fanout/fanin None not guarded at consistency.py:65,86. |
| AUDIT-I04 | P2 | Parent/bus path dedup drops a distinct condition-bearing bit path (`paths_count=1`, only condition `s`; bypass returns 2 with `s,t`). | dataflow dedup key omits condition; known F4 WIP P2-4. |
| AUDIT-I05 | P2 | Typed endpoint dst metadata inconsistent: 14 dangling SignalRef destinations; 11 function-summary edges point `dst_end` at wrong LHS. | `endpoint_binder.py:108-109` does not check `driver.dst == edge.dst` or node existence. |
| AUDIT-I06 | P2 | `add_trace_edge` duplicate predicate ignores src_end/dst_end/precision; distinct typed edges collapse. | `models.py:665-676`. API-level; not observed from current builders. |
| AUDIT-I07 | P2 | JSON/cache roundtrip is not value-idempotent: tuple `(0,0)` becomes list `[0,0]`; `func_info` tuple->list. | serialization tuple/list normalization; cache hit vs miss diff. |

## Triage

- **AUDIT-Q01 (P0)** blocks: create fix leaf **P217** first; add regression and prove
  both fanin/fanout plus claim results are reversed correctly.
- **P1**: Q02, S01, C01, C02, I01, I02 should be closed in P217 (or a bounded
  follow-up) before another acceptance claim. They are independent mechanisms.
- **P2**: registered here for owner assignment; do not lose them. Some are
  pre-existing (snapshot malformed input, old-reader claim) and may get explicit
  scoped triage rather than immediate repair.
- P215.6 closure remains historical, but its "P0=0/P1=0" statement predates these
  new counterexamples. Do not quote it as evidence that these paths are clean.

## P218 B1 WIP-discovered P0 (2026-12-25)

This is a new counterexample found by the B1 WIP review, after P217 closed. It is
not part of the original audit count (P0=1/P1=6/P2=24).

| ID | Sev | Issue | Status / root cause |
|---|---|---|---|
| P218-B1-P0 | P0 | `assign y = {a[1], b[0]} & 2'b11;` reports both `top.a[1]` and `top.b[0]` as drivers of BOTH `y[0]` and `y[1]`, precision=bit, no unknown. Expected by Verilator: `y[1] <- a[1]` only, `y[0] <- b[0]` only. | FIXED in P218 B0–B1: `d1d29587`; independent delta review P0=0/P1=0; original P0 repro/root analysis: docs/validation/reviews/2026-12-25_dd0f05bd_p218_b1_wip.md and 2026-12-25_2668fbed_p218_p0fix_review.md |

Review impact: B1 WIP verdict NOT READY P0=1/P1=0/P2=10; split trigger S4
true. Design §1.1 requires B2–B4 split into separate PLAN leaves.


## P219 B2 closure (2026-12-25)

S02, S03, S04, S05 fixed; S06 docs-qualified; OBS-S1/S2 folded (S05/S04;
CLI taxonomy forwarded to C08/P221). final review READY P0=0/P1=0/P2=0 at
5432ea55; evidence docs/validation/reviews/2026-12-25_5432ea55_p219_b2_final_review.md.


## P220 B3 closure (2026-12-25)

I03–I07 fixed; --all/--canonical endpoint fields closed; graph semantics 88;
final delta review READY P0=0/P1=0/P2=0 at 762a63cf; 505 passed/3 known skips + static.


## P221 B4 closure (2026-12-25)

C03–C11 and observations closed; 46-failure full-canonical triage followed by
full canonical 4703 passed / 0 failed / 126 deselected + static; closure review
READY WITH CAVEATS P0=0/P1=0/P2=5 (residual P2s recorded in review).
P218–P221 audit-hardening closed; P216 remains external-blocked.
