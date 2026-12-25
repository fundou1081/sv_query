# P222 design delta re-review — round 3 (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only design reviewer
- **Session**: p222-design-rereview3 (this session)
- **Model**: DeepSeek-V4.1-Flash-1017
- **Target**: `docs/dev/P222_PRACTICAL_AUDIT_FIXES.md` r3
- **Repo / HEAD**: `/tmp/svq_p222_review` @ `1d8d2f85`
- **Prior review**: r2 at `afd7de6b` — NOT READY P0=0/P1=1/P2=3
  (`docs/validation/reviews/2026-12-25_afd7de6b_p222_design_rereview.md`)
- **Delta**: `afd7de6b..1d8d2f85` — design card +164/−54 (r3 §16 dispositions);
  PLAN/INDEX/ledger/review-artifact also changed. `1d8d2f85` is docs-only.
- **Mode**: design-only re-review. No repo edits. No full canonical. Probes under
  `/tmp/p222rev/` with `SVQ_CACHE_DIR=/tmp`.

## Verdict

**READY WITH CAVEATS** — P0=0, **P1=0**, P2=2.

The r2 P1 (A03 contained-slice omission) is closed: r3 recurses **all** direct static
slices and uses maximality only for ordering/dedupe. The r2 P2-1 (symbolic-range
retarget) and P2-2 (`dst_end` type) are closed, and P2-3 is now an explicit residual
(R7). No new P0/P1 found. Two implementation-level P2 ambiguities remain and should be
pinned in code/review; both are covered by the proposed red tests, so the design gate can
pass with these caveats.

---

## P1 closure

| Item | Status | Evidence |
|---|---|---|
| P1-A03n (r2) — maximal-only drops contained slice | **Closed** | r3 recurses all direct static slices; V11/V12 added. Probes: `mixedbit` direct children `a[15:8]` + `a[8]`; `loads a[8]=[m.y[0],m.z]`; `overlap` `a[15:8]`+`a[11:4]` → `m.y`/`o.z`. Projection/dedupe yields `{y,z}` for both. |
| P1-2 (r1) — A07 duplicate retarget | **Closed (r2, unchanged)** | `p1litR` shares `assignment_identity` and `has_typed_child_from(y[2])=True`; guard skips. |
| P1-3 (r1) — A07 IR shortcut | **Closed (r2, unchanged)** | p1 IR root `Slice`; bypass → `input_output_bits=None` → unknown. |
| P2-1 (r2) — A07 V8 symbolic range retarget | **Closed** | r3 requires concrete numeric `select` (int msb/lsb) **and** `dst_ref.id in graph.nodes()`. Probe `prange`: edge already `a[5:4]→y[3:2]`; `dst_ref.id='top.y[P + :2]'` (`select=('range',None,2)`), not a node → no retarget; drivers/loads exact at slice granularity, bit claim unknown. |
| P2-2 (r2) — `dst_end` type | **Closed** | r3 removes `SignalRef(...)`; `dst_end` is the typed `BitRef`/`RangeRef` from EndpointBinder. Probe `p1c`: `dst_end=BitRef(top.y,2)`. |
| P2-3 (r2) — source-side fanin residual | **Closed as stated residual R7** | Removed from closure claim; recorded in §2.1/§12/§13. Not claimed as fanout coverage. |

---

## P2 findings (caveats, not blockers)

### P2-A — A07 node-existence check must run after the resolved node is materialized

Design: line 524 ("`dst_ref.id in graph.nodes()` — the resolved id must already be a
concrete node").

- For the audited case `#(P=2,Q=4) y[P]=a[Q]` (`p1`), `dst_ref.id='top.y[2]'` exists in
  the final graph, but the node is created by the selected-destination/EndpointBinder
  step (`_maybe_apply_selected_destination` → `apply_ref_layout(ensure_node=...)`), which
  runs inside `_prepare_lhs_and_dst`. If the retarget guard evaluates
  `dst_ref.id in graph.nodes()` **before** that step (against the partial `result`), it
  will see no `top.y[2]`, skip the retarget, and leave the audited defect unfixed.
- Internal-signal variant probed (`pint.sv`, `w[P]=a[Q]; y=w`): `top.w[2]` exists in the
  final graph and `dst_ref.id='top.w[2]'` — same dependency on pass order.
- Fix: state the ordering explicitly — obtain the resolved id, let the same authority
  materialize the resolved child, then check existence/retarget; or make the guard
  "concrete numeric select" sufficient and create `dst_ref.id` via the typed binder.
  Add an assertion that the `p1` edge destination becomes `top.y[2]` (not just that
  `drivers y[2]` is unknown).

### P2-B — define "real bus parent" for A03 projection

Design: lines 271–274 ("project `n` up to its ancestor bus *only when that ancestor is a
real bus node and not the queried bus*").

- This is the only unformalized predicate in the A03 fix. It must exclude
  `packed_member` / `array_element` / dynamic-index / struct-member ancestors, otherwise a
  member load (e.g. `p.z` or `arr[0]`) could be promoted to a whole-bus row that the user
  did not ask for. The codebase already has a bus-promotion helper
  (`_promote_concat_bus_loads`) and `classify_node(...).precision == "bus"`; reuse them
  rather than a new `parent is not None` rule.
- Add a variant (packed member / struct member / array element consumed via a static
  slice) asserting the row stays at the member granularity or matches the documented
  bus convention; do not silently widen to the parent bus.

---

## What is correct / verified in r3

- **A03 all-slices rule**: recursing all direct `BIT_SELECT` children is exactly the right
  correction; maximality is now only ordering/dedupe. Probes:
  - `staticsel` direct children are the two range slices (per-bit leaves are *not* direct
    children), so V1 remains `{y,z}` with no bit-grain rows.
  - `mixedbit` (V11): direct children `a[15:8]` (8..15) and `a[8]` (8..8); `a[15:8]→y`,
    `a[8]→y[0],z`; project `y[0]→y`, keep `z` ⇒ `{y,z}`.
  - `overlap` (V12): `a[15:8]→y`, `a[11:4]→z` ⇒ `{y,z}`.
  - standalone single-bit (`singlebit.sv`): `a[8]→a`, `a[9]→a` are direct children.
  - whole-bus copy (`whole.sv`) has no `BIT_SELECT` children, so V2 is unchanged.
- **A03 depth contract**: consistent with `depth==1 → _find_loads` vs
  `_collect_all_loads` dispatch; the `BIT_SELECT` hop is correctly treated as
  non-data, and `max_depth-1` keeps `--depth` from leaking through slices.
- **A07 retarget guards**: concrete numeric select + node existence + same-assignment
  materialization + `dst_ref.id != raw_dst` together skip `p1litR` (typed child),
  `prange` (symbolic range), `povr` (override, typed child) and literal `p1c`; retarget
  `p1` only. `EndpointBinder`-produced `dst_end` preserves the P215 invariant.
- **A06b guards, A02 unordered dedup, A04 depth-note/naming, A05 null + red-first,
  version-pin list** remain as accepted in r2; no regression introduced by r3.
- **R7** is honestly recorded and removed from closure claims.

## Commands run (read-only; no full canonical)

```bash
git rev-parse HEAD; git diff --stat afd7de6b..HEAD
git diff afd7de6b..HEAD -- docs/dev/P222_PRACTICAL_AUDIT_FIXES.md
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads m.a -f mixedbit.sv --depth 1 --json -q        # current []
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'm.a[8]' -f mixedbit.sv --depth 1 --json -q   # ['m.y[0]','m.z']
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'm.a[15:8]' -f mixedbit.sv --depth 1 --json -q # ['m.y']
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads o.a -f overlap.sv --depth 1 --json -q         # current []
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'o.a[11:4]' -f overlap.sv --depth 1 --json -q # ['o.z']
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py drivers 'top.y[3:2]' -f prange.sv --depth 1 --json -q # exact a[5:4]
SVQ_CACHE_DIR=/tmp/p222rev/cache PYTHONPATH=src \
  python3 run_cli.py loads 'top.a[5:4]' -f prange.sv --depth 1 --json -q   # exact y[3:2]
# in-memory: assignment_identity, has_typed_child_from, resolved_driver.dst_ref,
#   dst_end=BitRef, node existence for p1/pint, direct BIT_SELECT children
```

## Unverified limits / confidence

- A03 V5 (`a[i+:8]` dynamic) and V6 (packed multidim) were not re-probed in r3; they are
  declared "unchanged" and rely on the dynamic/packed predicates. Low risk, but the
  implementation review should keep those rows.
- P2-A ordering depends on where the retarget guard is placed inside
  `_prepare_lhs_and_dst`; the proposed `p1` red test will catch a wrong placement, but the
  design should state the order to avoid a fix-verify loop.
- P2-B "real bus" promotion was not probed on a struct/array member fixture; the
  recommendation is to reuse `_promote_concat_bus_loads`/`classify_node` rather than a new
  predicate.
- No implementation and no full canonical; gate/fingerprint/version-pin behaviour is
  inferred from the pin tests, not executed.

## Decisions

- **Design gate: PASS WITH CAVEATS.** P0=0/P1=0. r3 is ready to hand to implementation
  under the two P2 caveats (A07 guard ordering; A03 bus-parent predicate), both of which
  are covered by the proposed red tests and must be confirmed in WIP review.
- Prior P1-2/P1-3 and P2-1/P2-2/P2-3 are accepted closed; R7 is an explicit residual.
- **Out of scope** (unchanged): P223 B01–B19, P221 P2 residuals, P216.
- No implementation, no full canonical, no repo edits performed.
