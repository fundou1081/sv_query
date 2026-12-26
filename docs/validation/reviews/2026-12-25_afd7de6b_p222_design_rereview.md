# P222 design delta re-review — r2 (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only design reviewer
- **Session**: p222-design-rereview (this session)
- **Model**: DeepSeek-V4.1-Flash-1017
- **Target**: `docs/dev/P222_PRACTICAL_AUDIT_FIXES.md` r2 (892 lines)
- **Repo / HEAD**: `/tmp/svq_p222_review` @ `afd7de6b`
- **Prior review**: r1 at `674abb02` — NOT READY P0=0/P1=3/P2=12
  (`docs/validation/reviews/2026-12-25_674abb02_p222_design.md`)
- **Delta**: `674abb02..afd7de6b` — design card +320/−126 (698→892 lines);
  PLAN/INDEX/ledger/review-artifact also changed. `afd7de6b` is docs-only.
- **Mode**: design-only re-review. No repo edits. No full canonical. Probes under
  `/tmp/p222rev/` with `SVQ_CACHE_DIR=/tmp`.

## Verdict

**NOT READY** — P0=0, **P1=1 (new)**, P2=3.

Prior P1-2 (A07 duplicate retarget) and P1-3 (A07 IR-vs-bit-shortcut) are **closed**
with probe evidence. Prior P1-1 (A03 aggregation) is **partially closed**: r2 correctly
rejects `descendant_bit_nodes`, but its new "maximal static slices only" rule introduces
a new silent miss for a contained slice that has its own distinct consumer
(`y=a[15:8]; z=a[8];` → `{y}`, drops `z`). That is the same class as the audited defect
(a confident/partial omission of a static part-select load), so the design gate fails.

---

## P1 finding (new; blocks implementation)

### P1-A03n — "maximal slices only" drops a contained slice's distinct loads

Design: lines 247–260 ("keep only nodes that are *maximal* (not contained in another
selected slice of the same bus)"; "Do not union the per-bit leaves directly — they are
covered transitively by their maximal slice"), acceptance V1–V10 lines 274–285.

- The rule assumes a contained slice contributes nothing beyond its maximal slice. False:
  a contained single-bit slice can drive its **own** consumer.
- Probe `/tmp/p222rev/mixedbit.sv`:
  ```systemverilog
  module m(input logic [15:0] a, output logic [7:0] y, output logic z);
    assign y = a[15:8];
    assign z = a[8];
  endmodule
  ```
  - Direct `BIT_SELECT` children of `m.a`: `a[15:8]` (8..15) and `a[8]` (8..8) — `a[8]`
    is contained in `a[15:8]`, so the maximal filter drops it.
  - `loads m.a[15:8]` → `['m.y']`.
  - `loads m.a[8]` → `['m.y[0]', 'm.z']`.
  - Current `loads m.a` → `[] count=0 unknown=null` (the audited bug).
- With maximal-only + projection the result is `{y}` (from `a[15:8]`), and `z` is
  silently lost. Expected `{y,z}`. This is a false negative, not a duplicate-granularity
  issue; the claimed "covered transitively" premise is wrong.
- The r2 variant matrix has no such case: V1/V3 are disjoint ranges, V7/V8 are standalone
  single-bit slices (no overlap), so the defect is not caught by the proposed red tests.
- Fix direction: recurse **all** direct static slices (maximal *and* contained), project
  loads to the bus parent, dedupe by projected id. Maximality may be used to order/dedupe,
  never to exclude a slice from traversal. Add a variant
  `y=a[15:8]; z=a[8];` → `{y,z}`, and an overlap variant
  `y=a[15:8]; z=a[11:4];` → `{y,z}` (both consumers retained, no duplicate bus rows).

---

## P2 findings

### P2-1 (A07 V8) — the parameterised **range** retarget description is wrong; the edge is already resolved

Design: lines 499–520 (retarget to `dst_ref.id` when `select` is `('bit',i,i)` / range and
`dst_ref.id != raw_dst`), V8 line 572 ("unknown (range unresolved at edge) … retarget
range").

- Probe `/tmp/p222rev/prange.sv` (`#(P=2) y[P+1:P]=a[5:4]`):
  - DRIVER edge is **already** `top.a[5:4] -> top.y[3:2]` (resolved slice node).
  - `resolved_driver.dst_ref.id = 'top.y[P + :2]'`, `select=['range', None, 2]`,
    `unsupported='binding_unavailable'` — the *typed ref* is symbolic while the edge is
    resolved. `top.y[P + :2]` is **not** a graph node.
  - `drivers top.y[3:2]` → `top.a[5:4]` (bus, exact); `loads top.a[5:4]` → `top.y[3:2]`
    (bus, exact); `verify bit a[4]→y[2]` → unknown.
- So V8's "drivers/loads unknown" is false (they are already exact at slice granularity),
  and "retarget range" read literally would move the edge from the correct `top.y[3:2]`
  to the non-existent symbolic `top.y[P + :2]` — graph corruption. V8 must say **no
  retarget** for an unresolved range (`select.msb is None` / id not in graph), leaving the
  already-correct edge and surfacing unknown only at the bit-verification layer.
- The guard should require a **concrete** destination: `select` numeric on both ends and
  `dst_ref.id in graph.nodes()`. A symbolic range id is not a retarget target.

### P2-2 (A07) — `dst_end = SignalRef(dst_ref.id)` contradicts the existing typed-endpoint convention

Design: line 520 ("after retarget, `edge.dst == dst_ref.id` and
`dst_end = SignalRef(dst_ref.id)`").

- Probe literal control `y[2]=a[4]` (`/tmp/p222rev/p1c.sv`): the DRIVER edge uses
  `dst_end = BitRef(signal_id='top.y', index=2)` (and `src_end = BitRef(...)`), not
  `SignalRef('top.y[2]')`.
- `_edge_selected_range` / coverage helpers in `bit_drivers.py` recognise `BitRef`/
  `RangeRef`; a `SignalRef` with a bracketed id is not the same typed endpoint and can
  change slice-coverage/round-trip behaviour. Reuse the endpoint the existing selected-
  destination/endpoint binder produces (BitRef/RangeRef), not a hand-built `SignalRef`.

### P2-3 (A01/A08 residual) — source-side "authority" is fanin, but a path's source side is a forward projection

Design: lines 77–84 (A01 both endpoints), A08 line 655 ("each endpoint"); §2.1 helper is
`trace_fanin_outcome`.

- Making A01 consult both endpoints fixes the **parity** wording, but both consumers still
  use the *fanin* authority for the source endpoint. A path's source-side exactness is a
  fanout/load-projection fact, not a fanin fact. For the in-scope fixtures the unknown is
  target-side (`q[7]`, `y[1]`, `y[2]`), so this is not a false fact today; it is a residual
  conservatism/coverage risk for source-side-only unsupported projections. State it as a
  residual or add a source-side fanout check, not a fanin-only "authority".

---

## Prior P1 closure verification

| Prior P1 | Status | Evidence |
|---|---|---|
| P1-1 A03 over-collection | **Partial — new P1** | r2 rejects `descendant_bit_nodes` (correct) but maximal-only drops contained distinct consumers (P1-A03n). |
| P1-2 A07 duplicate retarget | **Closed** | `p1litR` (`#(P=2) y[P]=a[4]`) has one `a[4]→y[2]` edge; `has_typed_child_from(y[2])=True` and the two edges share `assignment_identity` (`('location',(file,2,2,10),'continuous')`). Guard skips retarget; multiplicity stays 1. Override case `povr` resolves `dst_ref.id='top.u.y[3]'` and guard skips. |
| P1-3 A07 IR bypass | **Closed** | p1 edge IR root `Slice`, `src_end=None`. Current retargeted shortcut returns `(['top.y[2]'],None)` (the false exact); with IR bypass `input_output_bits(...) = None` → `unsupported_expression_mapping`. r2 rule produces unknown. |

All 12 r1 P2s are addressed in text; the version-pin list is now accurate:
`test_p217_q01_cache_version.py:11,16,19`, `test_p194_2a_build_identity.py:55,88,109`,
`test_p215_3_2f_cutover_deletion.py:335,494`,
`test_p215_3_3c_call_assign_layout.py:409,413`, `test_p215_5_snapshot_v2.py:92`;
`test_p215_2_6_parity.py:66` is a bind count (excluded correctly).

---

## What is correct / verified in r2

- **A02**: unordered/canonical dedup + condition-list dedupe — fixes acomb2's
  `en vs !en`/`!en vs en` double-count; V1 "exactly one" is attainable.
- **A04**: `state.note` only on the depth term; naming scheme `chainN = N+2 edges`,
  `chain48=50` (pass) / `chain49=51` (fail); contract-vocabulary reconciliation is
  explicit; V7 short-in-deep added.
- **A05**: `checks:null = verify nothing` documented; new pre-fix-red set-equality test
  (old `"connection" in checks` correctly called non-red-first); shared constant in
  `session_ops`, consumed by CLI/GraphSession/serve.
- **A06b**: probe reuses `bit_driver_candidates` suppression
  (`has_typed_child_from`, `direct_edge_superseded`), operates on `bit_filter`, adds
  chain_mdim depth-2 and materialized-child rows.
- **A07 bit-select retarget**: same-assignment guard is implementable and effective
  (probed); class narrowed to "RHS also unresolved"; V6/V7 added; instance override
  resolves correctly.
- **A03 diagnosis / rejection of `descendant_bit_nodes`**: correct; static slices are
  the right entry points; single-bit standalone slices are direct `BIT_SELECT` children
  (probed `singlebit.sv`), and the depth rule is consistent with the `depth==1 →
  _find_loads` dispatch (BIT_SELECT hop free, one data hop).
- **A06a/A01/A08 root causes** remain accurate; no regression in those specs.

## Commands run (read-only; no full canonical)

```bash
git rev-parse HEAD; git diff --stat 674abb02..HEAD
git diff 674abb02..HEAD -- docs/dev/P222_PRACTICAL_AUDIT_FIXES.md
# version-pin scan: test_p217_q01_cache_version, test_p194_2a_build_identity,
#   test_p215_3_2f_cutover_deletion, test_p215_3_3c_call_assign_layout,
#   test_p215_5_snapshot_v2, test_p215_2_6_parity
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads m.a -f mixedbit.sv --depth 1 --json -q
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'm.a[15:8]' -f mixedbit.sv --depth 1 --json -q   # ['m.y']
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'm.a[8]' -f mixedbit.sv --depth 1 --json -q      # ['m.y[0]','m.z']
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 's.a[8]' -f singlebit.sv --depth 1 --json -q
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py drivers 'top.y[3:2]' -f prange.sv --depth 1 --json -q   # exact bus
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'top.a[5:4]' -f prange.sv --depth 1 --json -q     # exact bus
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py verify claim --claim '{"type":"bit","source":"top.a[4]","target":"top.y[2]"}' -f prange.sv --json -q
# in-memory: assignment_identity, has_typed_child_from, _edge_ir_disposition,
#   _expr_dst_bits_outcome, input_output_bits, dst_end conventions
```

## Unverified limits / confidence

- The A03 mixed-consumer defect is probe-confirmed on one shape; I did not exhaustively
  probe every overlapping/contained-slice combination (e.g., multi-level packed arrays).
- The range-retarget (P2-1) severity depends on the eventual implementation: if the guard
  requires a numeric msb/lsb and node existence it is P2; read literally it is P1-level
  graph corruption. I classify it P2 because V8's stated expected outcome ("unknown") is
  compatible with "no retarget", but r2 must disambiguate before coding.
- No implementation and no full canonical; gate behaviour (fingerprint/version pins) is
  inferred from the pin tests, not executed.
- A07 `dst_end = SignalRef(...)` (P2-2) is a design-text issue; the implementer can avoid
  it by reusing the existing BitRef/RangeRef endpoint, so it may not reach code.

## Decisions

- **Verdict: not ready.** r2 must fix P1-A03n (recurse all direct static slices; maximal
  only for ordering/dedupe, never exclusion) and add the contained/overlap variants.
  Address P2-1 (range no-retarget, concrete-id guard) and P2-2 (typed endpoint) before
  implementation; P2-3 is a residual to state or fix.
- P1-2 and P1-3 are accepted as closed; no rework needed on the A07 bit-select core.
- **Out of scope** (unchanged): P223 B01–B19, P221 P2 residuals, P216.
- No implementation, no full canonical, no repo edits performed.
