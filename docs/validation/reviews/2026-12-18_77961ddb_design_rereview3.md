# P215.4d Independent Design Delta Re-Review (r3)

- **Reviewer / session / model**: DevEco Code, isolated read-only reviewer session; model `DeepSeek-V4.1-Flash-1017`. Worktree `/private/tmp/svq_p215_4d_review` (clean). No repository edits/commits; this report is written only to `/tmp/p215_4d_design_rereview3.md`.
- **Target HEAD**: `77961ddbacf6076030588ca8bdd68186f4342e6e` (`docs(p215): revise 4d design to r3`). Working tree clean.
- **Design under review**: `docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md`, design r3, 1566 lines, design-only. Code/test/tool tree at HEAD is identical to `569d6e06`/`f3d3a327` (`git diff 569d6e06..HEAD -- src sim/tests tools` empty).
- **Prior re-review**: `/tmp/p215_4d_design_rereview.md` @ `8c8547bd` — NOT READY, P0=0 / P1=2 / P2=7 (P1-A matrix determinism; P1-B M7 naming).
- **Verdict**: **NOT READY** — P0 = 0, **P1 = 1**, P2 = 4. P1-B is closed; P2-1..P2-7 dispositions are present; **P1-A is only partially closed**: two changed matrix rows now pin deterministic values that are internally inconsistent with M3/Q3 and with the row's own fixture, so the matrix is no longer non-deterministic but is not yet a correct executable acceptance set.
- **No full canonical was run.** Read-only probes only, clean env `PYTHONPATH=$PWD/src /Users/fundou/miniconda3/bin/python3`, `PYTHONDONTWRITEBYTECODE=1`.

---

## 1. Delta scorecard

| Prior finding | Status | Basis |
|---|---|---|
| P1-A matrix determinism / non-deterministic cells | **PARTIAL — 2 cells still incorrect** | `?`/`maybe`/`pin` removed from expected cells; but `F-PACKED-MEMBER-NESTED-WHOLE` `:1243` and `F-STRUCT-COPY-DIRECT-MEMBER` `:1244` pin values that contradict M3 nearest-hop / Q3 assignment counting and their own fixture. See P1-A. |
| P1-B M7 naming collision | **CLOSED** | §0.0 `:33-38`; M7 now only snapshot authority (`:458-459,528-529,1112,1136,1139`); retired range-lift is `R7-old` only (`:44,61,191,592,868,878,1177,1206`); no “remove M7” left. |
| r2 P2-1 phase-gated marker activation | **DISPOSED** | M7 `:462-476`, Phase 0A `:1139-1141`, Phase 0B `:1165`, Phase 2/3, §10 `:1416-1421` (0A none, 0B driver, 2 concat, 3 bridge+array). |
| r2 P2-2 “21-kind unchanged” vs additive kind | **DISPOSED** | Q7 `:45` now “existing 21 semantics unchanged + one additive kind (total 22)”; §3.6 `:628-631` reworded. |
| r2 P2-3 task-formal owner | **DISPOSED** | Q4 `:48`, T14 `:522`, C7 `:1467`, §12 `:1475-1481` all name P215.4f; PLAN has P215.4f `[前置: P215.4d]` (`PLAN.md:1277`). |
| r2 P2-4 PLAN leaf title | **DISPOSED (note stale)** | PLAN 4d title/目的 trimmed (`PLAN.md:37,1275`). Design §0.2 note `:83` still says the PLAN “still carries” the phrase — stale wording; see P2-2. |
| r2 P2-5 legal bridge fixture | **DISPOSED** | F-BRIDGE-SLICE `:1238` uses four legal per-bit `assign y[k]=~a[k]` lines. |
| r2 P2-6 ascending scope boundary | **DISPOSED** | M4 `:407-412`, R2 `:735-745`, §9 `:1350-1357` state M4 “ascending” is bridge mapping only; general ascending part-select red stays P215.6. |
| r2 P2-7 R5 rollback-label collision | **DISPOSED** | Rollback obligations renamed O1–O7 (`:1199-1212`). |

---

## 2. Findings

### P0

None.

---

### P1-A (residual) — two changed matrix rows pin values inconsistent with M3/Q3 and with their own fixture

The r3 matrix is now free of `?`/`maybe`/`pin then` in the **Expected** cells, and the prior `F-PACKED-MEMBER-BITCHILD` Q3 contradiction is fixed (`:1242`: `[top.x[0], top.y]`, base-then-override). However, two changed rows still pin a single value that is wrong/inconsistent:

1. **`F-PACKED-MEMBER-NESTED-WHOLE` `:1243`** — fixture is `s.i.f=d; s.i.g=d[0];` (both assignments), yet the row pins:
   - `s.i/s depth1 and default `[top.d]``
   - `s.i stats count1 … s stats count1`
   - and separately `s.i.g `[top.d[0]]` exact bit` and “partial g-only … whole s.i partial coverage (bit0 only) collects `[top.d[0]]`”.

   Independently verified graph facts: direct edges are `top.d -> top.s.i.f` and `top.d[0] -> top.s.i.g` (probe below). Under M3 (`:355-375`: facts keyed by coverage/source; `driver_count` = distinct target assignment facts) the both-driven fixture must report the whole `s.i`/`s` facts from both assignments, i.e. include `top.d[0]` and `driver_count = 2`, not `[top.d]`/count1. The row’s own “partial g-only collects `[top.d[0]]`” rule confirms `d[0]` is a real fact, not redundant. Either the fixture is one-assignment (`s.i.f=d` only) and the `s.i.g [top.d[0]]`/partial text belongs in a separate control row, or the fixture is both-driven and the whole list/count must be `[top.d, top.d[0]]`/count2. As written the row cannot pass both its own cells.

2. **`F-STRUCT-COPY-DIRECT-MEMBER` `:1244`** — pins `port struct q.data depth1/default `[top.p.data]``. The graph for the p200_03 net/port shape is three hops: `top.p.data -> top.p1.data -> top.p2.data -> top.q.data` (probe below). Under M3 nearest-hop and the row’s own chain convention (`chain p3.data depth1 [top.p2.data], default [top.p2.data, top.p1.other]`), `q.data` depth1 must be `top.p2.data` (default includes p2/p1/p), not `top.p.data`. If the row instead intends a one-hop `assign q=p` port variant, that fixture must be stated explicitly; as written the pinned depth1 contradicts the fixture the row claims to close (`test_a03_net_and_port_structs`).

**Why it matters:** C1 `:1444-1446` and O3 `:1203-1205` require each changed row to be one correct deterministic assertion; a pinned value that contradicts the mechanism will either fail after a correct implementation or force an incorrect implementation/test. This is the same defect class as prior P1-A, narrowed to two cells.

**Required design action:** Fix the two rows:
- `F-PACKED-MEMBER-NESTED-WHOLE`: split into an explicit f-only fixture (`s.i/s [top.d]`, count1) and an explicit g-only control (`whole s.i [top.d[0]]`, count1), or state the both-driven fixture and pin `[top.d, top.d[0]]` with count2 for `s.i`/`s`.
- `F-STRUCT-COPY-DIRECT-MEMBER`: state the exact port fixture; for the p200_03 `p->p1->p2->q` shape pin `q.data` depth1 `[top.p2.data]` and default `[top.p2.data, top.p1.data, top.p.data]` (or explicitly use a one-hop `assign q=p` variant and say so). Pin the block/generate default list fully as well (see P2-3).

---

### P1-B — CLOSED

`M7` is used only for the snapshot authority; the rejected range-lift token is `R7-old` in every occurrence (`§0.0 :33-38`; Q1 `:44`; non-goals `:191`; F3 `:592`; R6 `:868,878`; Phase 2 `:1177`; O4 `:1206`). “remove M7” no longer appears. F3/I1/C2 are now internally consistent. No further action.

---

## 3. P2 findings

- **P2-1 — Residual control-cell conditionals in changed matrix rows.** The matrix preamble (`:1225-1226`) says “no conditional branch, no disjunction, no deferred expectation”, but the Controls/assertion cells still defer:
  - `F-BRIDGE-SLICE` `:1238`: “placeholder top.y[7:4] no exact bit **if** no semantic metadata”;
  - `F-ARRAY-NEG` `:1256`: “exact scalar element control **if** supported” (a deferred test obligation);
  - `F-SNAPSHOT-4D-LEGACY` `:1264`: “unrelated old exact **if** provably outside 4d fact families”.
  Pin each (state the placeholder is metadata-less; decide whether the scalar exact control is required; state the old-snapshot outside-family rule). Not a mechanism blocker, but it is exactly the “deferred expectation” the preamble forbids.
- **P2-2 — Stale PLAN-note wording.** Design §0.2 `:83` says the PLAN 4d leaf “still carries the phrase ‘port-connection exactness’ … The scheduler trims the leaf text.” At HEAD the PLAN title is already trimmed (`PLAN.md:37,1275`). Reword to past tense / record the trim as done.
- **P2-3 — Block/generate default list not fully pinned.** `F-STRUCT-COPY-DIRECT-MEMBER` `:1244` pins “block/generate b.data `[din]`”; the default fanin convention (cf. `F-WHOLE-CHAIN` default includes intermediate `top.m/top.x`) suggests the full list also contains `top.a.data` (or a block-local intermediate). Pin the full depth1/default list, or state `[din]` is “leaf only” and add the intermediate control.
- **P2-4 — Design provenance header.** `:3-4` says “r3 writing tree `c644bb66`”, while the r3 card is committed at `77961ddb` (parent `c644bb66`). If “writing tree” means the worker’s input tree this is acceptable, but state it explicitly to avoid a provenance mismatch in the artifact trail.

---

## 4. What is correct (verified)

- **P1-B naming:** M7/R7-old fully separated; grep shows M7 only in snapshot/M1-M7 contexts and R7-old only as the retired token.
- **P2-1..P2-7 dispositions present:** phase-gated marker activation (0A none / 0B driver / 2 concat / 3 bridge+array) in M7, §6.2 and §10 with a phase-boundary snapshot test; Q7 additive-kind wording; P215.4f owner in Q4/T14/C7/§12; legal per-bit bridge fixture; M4 ascending = bridge-only + ascending part-select red owned by P215.6; rollback O1–O7; PLAN 4d title trimmed.
- **Plan/leaf consistency:** P215.4e and P215.4f both `[前置: P215.4d]` (`PLAN.md:1276-1277`); current item is P215.4d; `./svq-plan check` → PASS.
- **Most matrix determinism fixes are correct:** `F-PACKED-MEMBER-BITCHILD` base-then-override `[top.x[0], top.y]`; `F-DRIVERREF-INCOMPLETE-NEG` pinned to `unknown_layout`; `F-ARRAY-BOUNDS` lower1/descending/count-mismatch pinned; `F-NET-INIT-CONST` precision `constant` pinned; `F-NET-INIT-UNSUPPORTED` Before verified by probe.
- **Probe checks:**
  - `F-NET-INIT-UNSUPPORTED` Before for `real r; wire [7:0] w=r;`: whole `w` = resolution `exact`, precision `unknown`, drivers `[]`, query_unknown `unknown_layout` deps `[top.r]` — matches the r3 Before cell.
  - Port struct graph: `top.p.data -> top.p1.data -> top.p2.data -> top.q.data` (nearest hop `p2.data`, confirming P1-A item 2).
  - Nested packed member graph: `top.d -> top.s.i.f`, `top.d[0] -> top.s.i.g` (confirming P1-A item 1).
  - Array-bounds fixture `sub(output [31:0] o[0:3])` / `top mem[1:4]` builds with `stats` ok (no elaboration errors), so the fixture is executable in this tool.
- **Code tree unchanged:** `git diff 569d6e06..HEAD -- src sim/tests tools` is empty, so the prior review’s baseline evidence still holds (`p198_4` 2 failed/13 passed; `p200_03` 9 failed/6 passed; 75-pass control suite). No need to rerun; no full canonical.

---

## 5. Commands / probes (read-only; no full canonical)

All run in `/private/tmp/svq_p215_4d_review` with clean env `PYTHONPATH=$PWD/src`, `PYTHONDONTWRITEBYTECODE=1`, `/Users/fundou/miniconda3/bin/python3`.

```text
git rev-parse HEAD
  77961ddbacf6076030588ca8bdd68186f4342e6e
git status --porcelain
  (empty)
git diff --stat 569d6e06..HEAD -- src sim/tests tools
  (empty; code/test/tool tree identical to the 4c gate tree)
git diff 8c8547bd..HEAD -- docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md
  (r3 delta: M7/R7-old rename, matrix pins, P2 dispositions)
./svq-plan check
  PLAN.md check: PASS

Python probes (temp fixtures, no repo writes):
  - real r; wire [7:0] w = r;  -> top.w resolution=exact precision=unknown
    drivers=[] query_unknown=unknown_layout deps=[top.r]
  - struct port p->p1->p2->q: direct edges p.data->p1.data, p1.data->p2.data,
    p2.data->q.data (nearest hop for q.data is p2.data, not p.data)
  - nested packed member s.i.f=d, s.i.g=d[0]:
    direct edges top.d->top.s.i.f, top.d[0]->top.s.i.g
    current whole s.i default [top.d] (drops d[0]) — exactly the residual row
  - array-bounds fixture sub o[0:3] / top mem[1:4]: stats ok, no elaboration_errors
```

No repository files were modified. No full canonical/GPGPU was run.

---

## 6. Implementation gate

- **Status: BLOCKED / NOT READY** — P0 = 0, P1 = 1 (P1-A residual: two pinned matrix cells inconsistent with M3/Q3 and their own fixture), P2 = 4.
- **Required before implementation:**
  1. Fix `F-PACKED-MEMBER-NESTED-WHOLE` (`:1243`): align fixture ↔ expected list/count (split f-only/g-only or pin both-driven `[top.d, top.d[0]]`/count2).
  2. Fix `F-STRUCT-COPY-DIRECT-MEMBER` (`:1244`): pin the exact port fixture and its nearest-hop depth1 (`top.p2.data` for `p->p1->p2->q`) and full default; pin the block/generate default list.
  3. Dispose P2-1..P2-4 (control-cell conditionals, stale PLAN note, block/generate list, provenance header).
- **Already acceptable:** P1-B closed; r2 P2-1..P2-7 dispositions present; plan/leaf preconditions consistent; phase-gated marker policy; M7/R7-old naming; legal bridge fixture; ascending boundary; O1–O7.
- **When unblocked:** implement by phase 0A→0B→1→2→3 with targeted tests + affected controls + static gates (no full canonical), independent WIP review, frozen-tree closure review; snapshot 1.0 only; no P215.5/P215.6, 4e/A02, or task-formal-producer closure claims in 4d.
