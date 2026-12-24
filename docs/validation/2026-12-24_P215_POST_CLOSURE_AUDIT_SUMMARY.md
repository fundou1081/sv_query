# P215 post-closure independent audit summary (2026-12-24)

Four independent read-only verifier workers were run at main `5cc12a54` in separate detached worktrees. Findings are below the P215.6 closure and were not part of the closed acceptance evidence.

## Totals reported

- **P0: 1** (independently reproduced by lead)
- **P1: 6** (1 query claim, 1 snapshot provenance, 2 session/CLI contract, 2 structural/path-dataflow)
- **P2: 24**; observations: 7
- Raw reports: `2026-12-24_P215_POST_CLOSURE_AUDIT_{SNAPSHOT,QUERY,CLI,INVARIANTS}.md`.

## Highest-severity findings

1. **P0 — width-mismatched ascending destination maps bits reversed.**
   `logic [3:0] a; logic [0:7] y; assign y = a;` yields `y[3] <- a[3]`,
   `y[4] <- 1'b0` (both exact; claim verified) instead of `y[3] == 0`,
   `y[4] <- a[3]`. Verilator and differential sweep confirm; root is
   `endpoint_compiler._compile_pair` reversing already-LSB-first dst specs.
   Repro fixture: `/tmp/svq_audit2/asc.sv`.
2. **P1 — `verify claim` reports `verified` for dynamic-indexed driver/path.**
   `trace` honestly reports `precision=unknown` / `dynamic_index=true`, but the
   driver and path claims are accepted as verified (no dynamic guard in
   `_claim_unknown_info`).
3. **P1 — snapshot graph-payload roundtrip loses legacy provenance.**
   `SignalGraph.load_snapshot(...)` marks legacy IR; `from_json(g.to_json())`
   loses the marks and re-labels all markers fresh, so legacy facts can become
   exact without a loader.
4. **P1 — session `verify_consistency` with `checks: []` silently runs `connection`**
   and returns verified, unlike the direct API (checks=[]) and CLI (`--checks ''`
   errors). False verified.
5. **P1 — session drivers/loads unknown target returns ok:true, count 0, unknown**
   while CLI returns E_SIGNAL_NOT_FOUND; parity/contract break.
6. **P1 — `paths --directed` vs `dataflow analyze` reachability disagreement**
   on ordinary typed-bit circuits (105/8356 top-level pairs swept); the
   documented parity invariant is violated.
7. **P1 — snapshot/cache roundtrip changes path/dataflow results through edge-order
   drift** (120/5492 paths changed, 13/4176 dataflow pairs); cache hit vs miss
   path order differs.

## Notable P2 groups

- `verify consistency --checks reciprocity` TypeError on `assign y = {2{a}}`.
- Dataflow dedup drops a distinct condition path; `driver_count` mismatch on
  exact no-dependency shift; dynamic read over-taints static siblings.
- Dangling `dst_end` refs on 14 edges; duplicate predicate ignores endpoint fields;
  JSON roundtrip tuple→list value drift.
- Session `request.op` stale descriptor; advertised `--no-cache` does not exist;
  missing-MIG snapshot paths leak `E_INTERNAL`/`E_HANDLER_FAILED`; two runbook
  error codes never emitted; USER_GUIDE session description stale.
- Snapshot edge cases: v1 with current-IR marker accepted, `graph_version: null`
  coerced by save(), non-hashable versions raise TypeError, malformed graph
  payloads accepted/crash.
- Query P2s: accepted-IR bitwise/ternary exactness depends on unrelated source
  materialisation; packed-struct one-bit member and packed-multidim element
  mapping still lose exactness.

## Next action

Open a follow-up fix leaf for the P0 first, then P1s; P215.6's prior P0=0/P1=0
verdict predates these new counterexamples and must not be quoted as evidence
that all of these paths are clean. No source changes were made by this audit.
