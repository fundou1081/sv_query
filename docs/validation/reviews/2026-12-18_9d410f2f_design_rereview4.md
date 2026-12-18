# P215.4d Independent Design Delta Re-Review (r4)

- **Reviewer / session / model**: DevEco Code, isolated read-only reviewer session; model `DeepSeek-V4.1-Flash-1017`. Worktree `/private/tmp/svq_p215_4d_review` (clean). No repository edits/commits; this report is written only to `/tmp/p215_4d_design_rereview4.md`.
- **Target HEAD**: `9d410f2f8e30f8a50b887b0f5256a4aa6bc68dfe` (`docs(p215): revise 4d design to r4`). Working tree clean.
- **Design under review**: `docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md`, design r4, 1585 lines, design-only. Code/test/tool tree at HEAD is identical to `569d6e06`/`f3d3a327` (`git diff 569d6e06..HEAD -- src sim/tests tools` empty).
- **Prior re-review**: `/tmp/p215_4d_design_rereview3.md` @ `77961ddb` — NOT READY, P0=0 / P1=1 / P2=4 (P1-A residual: two matrix cells; P2-1..P2-4).
- **Verdict**: **READY WITH CAVEATS** — P0 = 0, **P1 = 0**, P2 = 2 (minor, non-blocking). P1-A is closed; P1-B remains closed; r3 P2-1..P2-4 are disposed. The implementation gate **opens**; the two P2 notes are test-pinning clarifications to settle at implementation, not design blockers.
- **No full canonical was run.** Targeted control pytest + read-only probes only, clean env `PYTHONPATH=$PWD/src /Users/fundou/miniconda3/bin/python3`, `PYTHONDONTWRITEBYTECODE=1`.

---

## 1. Delta scorecard

| Prior finding | Status | Basis |
|---|---|---|
| r3 P1-A — `F-PACKED-MEMBER-NESTED-WHOLE` fixture/expected mismatch | **CLOSED** | `:1243`: both-driven fixture pins `[top.d, top.d[0]]` DC2/MD true/count2, with a separate f-undriven g-only control (`[top.d[0]]`/count1). Matches M3 (two distinct assignment facts) and the probed direct edges (`d->s.i.f`, `d[0]->s.i.g`). |
| r3 P1-A — `F-STRUCT-COPY-DIRECT-MEMBER` port depth1 pin | **CLOSED** | `:1244`: p200_03 port fixture stated; `q.data` depth1 `[top.p2.data]`, default `[top.p2.data, top.p1.data, top.p.data]`; block/named and generate depth1/default pinned. Matches M3 nearest-hop and the probed edge chain (`p.data->p1.data->p2.data->q.data`). |
| r3 P2-1 — control-cell conditionals | **DISPOSED** | `F-BRIDGE-SLICE :1238` “placeholder metadata-less … yields no exact bit”; `F-ARRAY-NEG :1256` “scalar element exact control required”; `F-SNAPSHOT :1264` deterministic outside-family rule. Full matrix (lines 1224–1268) scans clean for `?`/`maybe`/`pin`/`or`/`if`. |
| r3 P2-2 — stale PLAN note | **DISPOSED** | `§0.2 :83` now “the scheduler has already trimmed the `PLAN.md` P215.4d leaf title/目的 to R1–R4/R6–R11”. |
| r3 P2-3 — block/generate lists | **DISPOSED** | `:1244` block/named `b.data` depth1 `[top.a.data]`, default `[top.a.data, top.din]`; generate `a.data` depth1 `[top.b.data]`, default `[top.b.data, top.din]`. |
| r3 P2-4 — provenance header | **DISPOSED** | `:4` “r3 card committed at `77961ddb`; r4 written at `8be90617`”. |
| P1-B — M7 naming | **STILL CLOSED** (unchanged) | `§0.0 :33-38`; M7 only snapshot authority; `R7-old` only retired range-lift; no “remove M7” left. |

---

## 2. Findings

### P0

None.

---

### P1

None.

---

### P2 (minor; non-blocking, settle at implementation)

- **P2-1 — Partial g-only control pins a non-enum claim status.** `F-PACKED-MEMBER-NESTED-WHOLE :1243` says “claim s.i<-top.d **not verified (partial)**”. The claim authority’s status vocabulary is `verified` / `unknown` / `contradicted` (`verification.py:35-40,476-531`). Pin the exact status for the f-undriven g-only fixture (likely `unknown` for partial coverage, or `contradicted` if the negative is exact); “not verified” is prose, not an assertion.
- **P2-2 — Representative generate/instance fixtures vs exact p200_03 tests.** `F-STRUCT-COPY-DIRECT-MEMBER :1244` uses a simplified generate variant (`b.data=din; a=b;`) that does not include the generate-local `gt_t a` shadow that is the point of `test_a03_unused_generate_local_does_not_hijack_module_struct`; and it pins the p200_03 net/port shape but not the instance-sub `u.o.data` shape of `test_a03_instance_struct_ports_expand`. §9 names both exact tests and requires them, and the probed graph has the needed direct member edges (`b.data<-u.o.data<-u.i.data<-a.data<-din`), so the mechanism covers them. Either add those shapes to the row or state explicitly that §9’s exact tests are authoritative for the shadow/instance variants.

---

## 3. What is correct (verified)

- **P1-A closed with correct values:**
  - `F-PACKED-MEMBER-NESTED-WHOLE :1243` — probe confirms direct edges `top.d -> top.s.i.f` and `top.d[0] -> top.s.i.g`; the both-driven expectation `[top.d, top.d[0]]`, count2, MD true, CF none is consistent with M3 (`driver_count` = distinct target assignment facts) and the separate g-only control (`[top.d[0]]`/count1).
  - `F-STRUCT-COPY-DIRECT-MEMBER :1244` — probe confirms `top.p.data -> top.p1.data -> top.p2.data -> top.q.data`; the pinned depth1 `[top.p2.data]` and default `[top.p2.data, top.p1.data, top.p.data]` are nearest-hop correct. Block/named (`b.data<-a.data<-din`) and generate (`a.data<-b.data<-din`) pins also match the probed graphs.
- **Matrix is deterministic and de-conditioned:** the full matrix region (1224–1268) contains no `?`, `maybe`, `pin`, `or`, or `if` tokens; changed rows pin resolution/precision/coarse/DC/MD/conditional/CF/query_unknown/claims/depth1/default.
- **P2-1..P2-4 fixes are real:** control cells de-conditioned (`:1238, :1256, :1264`), PLAN note past tense (`:83`), block/generate lists pinned (`:1244`), provenance header corrected (`:4`).
- **Governance/plan consistency:** `./svq-plan check` → PASS; PLAN P215.4d title/目的 trimmed to R1–R4/R6–R11 (`PLAN.md:37,1291`); P215.4e and P215.4f both `[前置: P215.4d]` (`PLAN.md:1292-1293`); current item P215.4d.
- **Code tree unchanged** from the 4c gate tree, so prior baseline evidence holds (`p198_4` 2F/13P, `p200_03` 9F/6P). Control suites re-run green: `test_p215_4c_typed_first_query.py`, `test_p215_3_3b_explicit_unknown.py`, `test_p215_2_6_parity.py` = **71 passed**.
- **Scope boundaries intact:** R5/P215.4e and task-formal/P215.4f excluded; snapshot 1.0 + phase-gated markers; M7/R7-old naming; ascending part-select red owned by P215.6; no P215.5/P215.6 claims in 4d.

---

## 4. Commands / probes (read-only; no full canonical)

All run in `/private/tmp/svq_p215_4d_review` with clean env `PYTHONPATH=$PWD/src`, `PYTHONDONTWRITEBYTECODE=1`, `/Users/fundou/miniconda3/bin/python3`.

```text
git rev-parse HEAD
  9d410f2f8e30f8a50b887b0f5256a4aa6bc68dfe
git status --porcelain
  (empty)
git diff --stat 77961ddb..HEAD
  (r4 design + r3 review artifact + PLAN/CURRENT_TODO/INDEX/ledger)
git diff 569d6e06..HEAD --stat -- src sim/tests tools
  (empty; code/test/tool tree identical to the 4c gate tree)
./svq-plan check
  PLAN.md check: PASS

pytest sim/tests/unit/test_p215_4c_typed_first_query.py \
       sim/tests/unit/test_p215_3_3b_explicit_unknown.py \
       sim/tests/unit/test_p215_2_6_parity.py -q -p no:randomly -p no:cacheprovider
  71 passed

Python probes (temp fixtures, no repo writes):
  - nested s.i.f=d, s.i.g=d[0]: direct edges top.d->top.s.i.f, top.d[0]->top.s.i.g;
    post-fix target list [top.d, top.d[0]] / count2 (pre-fix current default [top.d])
  - p200_03 port p->p1->p2->q: edges p.data->p1.data->p2.data->q.data (depth1 p2.data)
  - instance struct port sub u(.i(a),.o(b)): b.data<-u.o.data<-u.i.data<-a.data<-din
  - generate b.data=din; a=b: a.data<-b.data<-din
  - array-bounds fixture sub o[0:3] / top mem[1:4]: stats ok, no elaboration_errors
  - matrix scan 1224-1268: no ?, maybe, pin, or, if tokens
```

No repository files were modified. No full canonical/GPGPU was run.

---

## 5. Implementation gate

- **Status: OPEN** — P0 = 0, P1 = 0, P2 = 2 (minor, non-blocking). The r3 P1-A residual is closed and the r3 P2-1..P2-4 are disposed; P1-B remains closed.
- **Proceed** by phase 0A→0B→1→2→3 with targeted tests + affected controls + static gates (no full canonical), independent WIP review, frozen-tree closure review.
- **Keep the two P2s as implementation-record clarifications:** pin the partial-coverage claim status (verified/unknown/contradicted) in `F-PACKED-MEMBER-NESTED-WHOLE`, and include or explicitly defer the generate-local-shadow and instance-sub port shapes to §9’s exact `test_p200_03` tests.
- **Boundaries unchanged:** snapshot 1.0 only; no P215.5/P215.6, 4e/A02, or task-formal-producer closure claims in 4d.
