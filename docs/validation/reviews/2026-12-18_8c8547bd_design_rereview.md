# P215.4d Independent Design Re-Review (r2)

- **Reviewer / session / model**: DevEco Code, isolated read-only reviewer session; model `DeepSeek-V4.1-Flash-1017`. Worktree `/private/tmp/svq_p215_4d_review` (clean detached worktree). Reviewer made **no repository edits/commits**; this report is written only to `/tmp/p215_4d_design_rereview.md`.
- **Target HEAD**: `8c8547bd55ccae0d192cfeaa9c269173c28dd6ac` (`docs(p215): revise 4d design and add owner leaves`). Working tree status clean (`git status --porcelain` empty).
- **Design under review**: `docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md`, design r2, 1490 lines / ~128 KB, design-only. Base `a52fa9ed`; code/test/tool tree identical to `f3d3a327`/`569d6e06`.
- **Prior review**: `/tmp/p215_4d_design_review.md` @ `be74b81d` — NOT READY, P0=0 / P1=6 / P2=7.
- **Verdict**: **NOT READY** — P0 = 0, **P1 = 2**, P2 = 7. P1-1, P1-3, P1-4, P1-5 are closed; P1-2 is closed in mechanism with one clarity caveat; **P1-6 is not closed** (non-deterministic matrix cells remain), plus one new normative naming contradiction (M7). Implementation gate stays **blocked**.
- **No full canonical was run.** Targeted pytest + read-only probes only, clean env `PYTHONPATH=$PWD/src /Users/fundou/miniconda3/bin/python3`, `-p no:randomly -p no:cacheprovider`, `PYTHONDONTWRITEBYTECODE=1`.

---

## 1. P1 closure scorecard

| Prior P1 | Status | Basis |
|---|---|---|
| P1-1 phase dependency order / shared prerequisites / no R2↔R5 circle | **CLOSED** | §0.3 `66-100` defines acyclic 0A→0B→1→2/3; R5 removed; every family `Ordering/dependency` updated (`668,713-714,774-775,812-813,837,899-900,942-944,990-992,1021,1041`); no family consumes a later helper. |
| P1-2 snapshot 1.0 old-snapshot fact-family authority / legacy guard | **CLOSED (mechanism), 1 caveat** | §3.3 M7 `431-466`, §3.6 `579-595`, §10 `1361-1365`. Matches the existing 5-family `_PROVENANCE_FAMILIES` + `apply_snapshot_provenance` precedent; new closed kind + loader flags + old-snapshot fixtures. Caveat P2-1 (fresh/intermediate marker activation). |
| P1-3 R3/M2 direct-member edge vs `packed_member_unknown_mapping` | **CLOSED** | M2 `326-341`, T5/T6 `478-479`, R3 `755-767`, F-STRUCT-COPY-DIRECT-MEMBER `1191`. Direct member edges independently confirmed for chain/port/block/single shapes. |
| P1-4 known-red / test adaptation inventory | **CLOSED** | §2 `235`, §9 `1260-1338`. Verified at target tree: `p198_4` 2 failed/13 passed, `p200_03` 9 failed/6 passed; hardcoded parity/census/concat-synthetic/graph-baseline rows enumerated. |
| P1-5 Phase E contract split to P215.4e | **CLOSED** | §0.2 `49,59-64`, §0.3 `93`, C8 `1400-1401`; R5 absent from R1–R4/R6–R11; PLAN has P215.4e `[前置: P215.4d]` (`PLAN.md:1258`). |
| P1-6 deterministic matrix; R6 range-lift removed and fixtures executable | **NOT CLOSED** | `range_lift` removed and `F-COVERING-RANGE-ONLY-NEG` is deterministic, but numerous other changed rows still contain `?`/`or`/`pin`/`maybe` and one direct Q3 ordering contradiction. See P1-A. |

---

## 2. Findings

### P0

None.

---

### P1-A — P1-6 not closed: many changed matrix rows remain non-deterministic/contradictory

**Evidence (design):**

- §7 preamble `:1174` states: “Every changed row has one exact expected outcome; no `if/else/pin later`.” The rows contradict this:
  - `F-CONCAT-STRUCT-MEMBER` `:1184`: “p.b exact `[8'd0]` (whole literal) **or** bits `1'b0`”.
  - `F-PACKED-MEMBER-BITCHILD` `:1189`: “p.a[0] exact drivers `[top.y, top.x[0]]` **or** both direct+base facts (**pin** graph target facts order: direct explicit y then base x[0]**?** **if** deterministic M3 order; assert set {top.y, top.x[0]}, DC/MD/CF consistent **possible if** two assignments)”. This also **contradicts Q3** (`:35`, T8 `:481`) which mandates canonical “base then override” order; for `p={x,8'h00}; p.a[0]=y` the canonical order would be `[top.x[0], top.y]`, not `[top.y, top.x[0]]`.
  - `F-PACKED-MEMBER-NESTED-WHOLE` `:1190`: “direct target facts consistent `[top.d]` (**or** exact facts per M2/M3, precision bus, DC/MD/CF consistent)” — field values not pinned.
  - `F-PROCEDURAL-COND-CONTROLS` `:1197`: “CF possible**?** conditions sel/!sel mutually exclusive -> CF none**?** pin: …” — conflict outcome left open.
  - `F-ARRAY-CONNECTED` `:1201`: “transitive target facts include `32'd1`**?** pin …”.
  - `F-ARRAY-BOUNDS` `:1202`: “deterministic by declaration ELEMENT order**?** pin: …” — an unresolved mapping rule inside the expected cell.
  - `F-NET-INIT-CONST` `:1207`: “exact precision constant/bit**?** (constant node precision bus**?** pin precision constant per 4c**?** whole bus precision bus**?** existing whole d8 `[8'd171]` precision constant**?** …)” — precision field not pinned.
  - `F-TASK-FORMAL-NEG` `:1210`: “note current claim verified because function_summary not marker**?** … **if** marker function_call**?** … pin current exact”.
  - `F-BRIDGE-BUS-LSB` Before `:1186`: “top.a slice carrier**?** mapping raw/wrong”; `F-NET-INIT-UNSUPPORTED` Before `:1209`: “whole w `[top.r]`**?** probe current contractless whole exact **maybe**”; `F-PACKED-MEMBER-CONCAT` fixture `:1188`: “…direct/nested**?**”.
  - `F-BRIDGE-SLICE` fixture `:1185`: sub body written as `assign y[i]=~a[i]`, which is not legal SystemVerilog without a `genvar`/`generate for`; not executable as written.

**Why it matters:** Closure C1 (`1376-1378`) and R3 non-vacuity (`1151-1152`) require each changed row to fail at base and pass with **one** deterministic expected value. Conditional/disjunctive cells can pass either way and hide a missing implementation; the `F-PACKED-MEMBER-BITCHILD` cell additionally contradicts the accepted Q3 ordering. This is the same defect class as prior P1-6, so the r2 claim “P1-6 fixed” (`1446`) is not accurate.

**Required design action:** For every §7 row touched by R1–R4/R6–R11, pin one exact value for each field (ids/order, resolution, precision, coarse flag, DC/MD/conditional/CF, query_unknown, claims, depth1/default, projection parity). Resolve `F-PACKED-MEMBER-BITCHILD` against Q3 base-then-override (pin `[top.x[0], top.y]` or explicitly justify a different rule and update Q3/T8). Replace the `F-BRIDGE-SLICE` snippet with a legal executable fixture. Move genuine alternatives to distinct rows, not “or” cells. Also pin the “Before” failure for each changed row.

**Proof gap:** No execution plan can derive a single expected assertion for those rows; the matrix preamble’s determinism claim is false.

---

### P1-B — `M7` is simultaneously required (snapshot authority) and forbidden (retired range-lift): normative contradiction

**Evidence (design):**

- M7 is now the **snapshot 1.0 additive fact-family marker/legacy-guard mechanism**: `:431` “M7 Snapshot 1.0 …”; T15 `:488` basis `M7`; T16 `:489` `R11/M7`; §6.1 `:1066`; §6.2 `:1090`; §12 `:1434`.
- But Q1 `:33` says “remove **M7**”; R6 `:50` “no **M7**/range_lift”; §1 non-goals `:167` “range_lift/**M7**/new range token”; F3 `:552-553` “add range_lift/**M7**/new range token (Q1 rejected)”; R6 `:823,833`; Phase 2 `:1125`; §12 `:1446` “removed range_lift/**M7**”.
- I1 `:497` and C2 `:1379` require “One authority per axis **M1-M7**”.

**Why it matters:** The Rule Card’s forbidden-pattern list (F3) literally forbids the mechanism (M7) that M7/I1/T15/T16 require. An implementer following F3 would remove the snapshot authority and reopen prior P1-2; an implementer following M7 would violate F3. This is a normative contradiction, not just prose.

**Required design action:** Keep `M7` for exactly one meaning. Recommended: rename the retired range-lift token everywhere (e.g. “retired range-lift/R7-old”) and keep `M7 = snapshot authority`; or renumber snapshot to `M8` and keep `M7 = retired range-lift` only in historical/Q1 text. Then make F3/I1/C2 unambiguous.

**Severity note:** Mechanical rename, not a semantic redesign, but it must be fixed before implementation because it contradicts the gate’s Rule Card.

---

## 3. P2 findings (cleanup before/at implementation)

- **P2-1 — Fresh/intermediate snapshot marker activation under-specified.** M7 `:437` says “Graph fresh defaults carry current schema ids/legacy flags False”, matching the current `SignalGraph.__init__`/`UnifiedTracer` pattern (`models.py:474-486`, `unified_tracer.py:598-607`). But the per-phase plan writes each marker only in its producer phase (`Phase 0B :1109`, `Phase 2 :1126`, `Phase 3 :1137`). If all four markers default fresh in Phase 0A/1, a Phase-1 fresh build/snapshot would claim `concat_layout_authority` fresh while concat facts are still the old coarse ones (whole `h` still `[top.c]` with no `4'd10`), reintroducing the exact false-absence P1-2 targeted. Specify: a family marker flips fresh **only** in the phase that produces that family; earlier intermediate snapshots must be legacy/unsupported for not-yet-produced families; add a phase-boundary test.
- **P2-2 — “closed 21-kind enum unchanged” vs adding a 22nd kind.** Q7 `:39` says “Closed 21-kind enum unchanged”, while §3.6 `:588-591` and B2 `:1462` add `legacy_snapshot_exactness_layout` (total 22). `REASON_TEXT` is in fact the 21-kind query-unknown enum (`query_provenance.py:15-67`), so this is a public contract change. Reword Q7 to “existing 21 kinds’ semantics unchanged; one additive kind” and keep the registry/JSON/capabilities update explicit.
- **P2-3 — Task-formal owner inconsistent with PLAN.** §12 `:1420-1422` says `P215.6/cleanup` owns the task-formal formal-node producer owner, while the scheduler already added **P215.4f** (`PLAN.md:1259`, `[前置: P215.4d]`) and the prompt records it. Reference P215.4f in §0.1 Q4/§12 so the owner is unambiguous and P215.6 does not silently inherit it.
- **P2-4 — P215.4d leaf title/目的 still says “port-connection exactness”.** `PLAN.md:37`/`:1257` still describe 4d as including “port-connection exactness”, but R5/port connection is P215.4e (`§0.2 :49`). Update the leaf text to R1–R4/R6–R11 to prevent scope bleed.
- **P2-5 — `F-BRIDGE-SLICE` fixture is not legal SV as written** (`:1185`, `assign y[i]=~a[i]`). Pin a `genvar`/`generate for` or explicit per-bit assigns so the row is executable.
- **P2-6 — Ascending part-select red ownership vs M4 ascending support.** §9 `:1271-1277` defers `test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` to P215.6, while R2/M4 claims “ascending/nonzero-LSB supported by declared layout” (`:383`) and `F-BRIDGE-BUS-LSB` says “ascending control included in unit mapping” (`:1186`). Clarify that M4 ascending support is **bridge mapping only** and that the general ascending part-select red is out of 4d scope with a recorded owner (or fold it into R2/M4 and add a matrix row).
- **P2-7 — `R5` label collision.** Residual family R5 (port/instance CONNECTION) is retired to P215.4e, but §6.2 rollback obligations re-use “R5 Producer payload change” (`:1155`) as an obligation label. Rename rollback obligation labels (e.g. O1–O7) so “R5” unambiguously means the residual family only.

---

## 4. What is correct (verified)

- **P1-1 ordering:** §0.3 is acyclic and each family’s `Ordering/dependency` matches it. R5 removed from all active families; no R2↔R5 cycle. Shared prerequisites (metadata writer/per-ref metadata/snapshot in 0A; driver-contract + bridge endpoint schema in 0B) land before consumers. `./svq-plan check` → PASS.
- **P1-2 mechanism feasible:** The existing 5-family provenance pattern is `_PROVENANCE_FAMILIES` + `_apply_provenance_family` + `apply_snapshot_provenance` (`models.py:43-67`), and `SNAPSHOT_SURFACE.md` documents additive 1.0 markers. A 4c net-init snapshot payload was probed: `expr_trees` contains `top.w` `{op:"Const"}` with no incoming edge and `unknowns: []`, so a loader-side legacy predicate can detect the old net-init const false-exact case from stored evidence (no source re-derivation). The design’s new kind + flags + fixtures are consistent with this precedent (caveats P1-B/P2-1/P2-2).
- **P1-3 precedence plausible:** Direct member DRIVER edges exist for all sampled p200_03 shapes: chain (`top.p1.data->top.p2.data`, `top.p2.data->top.p3.data`), port (`top.p.data->top.p1.data`, `top.p2.data->top.q.data`), block (`top.a.data->top.b.data`), single (`top.a.data->top.b.data`). M2’s “covered parent edge ⇒ no unknown” rule can close the 9 reds; T6’s partial+unknown rule is distinct.
- **P1-4 inventory accurate:** At target tree `test_p198_4_concat_layout.py` = 2 failed/13 passed; `test_p200_03_struct_layout.py` = 9 failed/6 passed (combined 11 failed/19 passed). Exactly the failures the design names. §9 enumerates the hardcoded parity/census/concat-synthetic/3.3b/3.3c/scope/graph-baseline adaptations.
- **P1-5 split clean:** R5 absent from 4d scope/phases/matrix; P215.4e exists with precondition P215.4d; C8 forbids 4e/A02 claims; bridge endpoint schema is explicitly bridge-local, not a port-connection producer.
- **Q1–Q7 recorded** in §0.1 and embedded; R6 range-lift removed; `F-COVERING-RANGE-ONLY-NEG` is a single deterministic UNKNOWN result; no new resolution token for range lift.
- **Control suites green:** `test_p215_2_6_parity.py`, `test_p215_2_5_unsupported.py`, `test_p215_3_3b_explicit_unknown.py`, `test_p215_4c_typed_first_query.py` = 75 passed.
- **Scope honesty:** 4d does not claim P215.4e/A02 or task-formal-producer closure; snapshot v2/query-golden refresh stay P215.5; full canonical stays P215.6.

---

## 5. Commands / probes (read-only; no full canonical)

All run in `/private/tmp/svq_p215_4d_review` with clean env `PYTHONPATH=$PWD/src`, `PYTHONDONTWRITEBYTECODE=1`, `/Users/fundou/miniconda3/bin/python3`, pytest `-p no:randomly -p no:cacheprovider`.

```text
git rev-parse HEAD
  8c8547bd55ccae0d192cfeaa9c269173c28dd6ac
git status --porcelain
  (empty)
wc -l docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md
  1490

pytest sim/tests/unit/test_p198_4_concat_layout.py \
       sim/tests/unit/test_p200_03_struct_layout.py -q
  11 failed, 19 passed
  (p198_4: 2 failed/13 passed; p200_03: 9 failed/6 passed)

pytest sim/tests/unit/test_p215_2_6_parity.py \
       sim/tests/unit/test_p215_2_5_unsupported.py \
       sim/tests/unit/test_p215_3_3b_explicit_unknown.py \
       sim/tests/unit/test_p215_4c_typed_first_query.py -q
  75 passed

./svq-plan check
  PLAN.md check: PASS

Python probes (temp fixtures, no repo writes):
  - struct copy chain/port/block/single: direct member DRIVER edges present
    (e.g. top.p1.data->top.p2.data, top.p2.data->top.p3.data,
     top.p.data->top.p1.data, top.p2.data->top.q.data,
     top.a.data->top.b.data)
  - 4c net-init snapshot payload for `wire [7:0] w=8'hAA`:
    keys include assignments/expr_trees/expression_store; expr_trees["top.w"]
    = {label:"8",op:"Const"}; predecessors(top.w)=[]; w.extra={}
  - provenance loader pattern confirmed: _PROVENANCE_FAMILIES /
    _apply_provenance_family / apply_snapshot_provenance in graph/models.py
```

No repository files were modified. No full canonical/GPGPU was run.

---

## 6. Implementation gate

- **Status: BLOCKED / NOT READY** — P0 = 0, P1 = 2 (P1-A matrix determinism; P1-B M7 contradiction), P2 = 7.
- **Required before any implementation edit:**
  1. **Close P1-A:** make every changed §7 row a single deterministic expected value (including Before failure), fix `F-PACKED-MEMBER-BITCHILD` vs Q3 base-then-override, and make `F-BRIDGE-SLICE` executable.
  2. **Close P1-B:** resolve the `M7` naming contradiction so the snapshot authority is required and the retired range-lift is the only forbidden “M7”.
  3. Dispose the P2s (at minimum P2-1 marker activation and P2-2 enum wording; P2-3/P2-4 owner/scope bookkeeping).
- **Already acceptable:** P1-1, P1-3, P1-4, P1-5 closed; P1-2 mechanism accepted subject to P1-B/P2-1/P2-2. Q1–Q7 recorded; P215.4e/P215.4f leaves + preconditions present; no scope hole for 4d as scoped.
- **When unblocked:** implement by phase 0A→0B→1→2→3 with targeted tests + affected controls + static gates (no full canonical), independent WIP review, frozen-tree closure review; keep snapshot 1.0, no P215.5/P215.6 claims, no 4e/A02/task-formal-producer closure claims in 4d.
