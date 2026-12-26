# P215.3.3b design addendum re-review — narrowed DriverRef guard

| Field | Value |
|---|---|
| Reviewer | worker `p21533b-wip-reviewer`, session `b70b953e-dcf1-4478-849b-addd7d32ae08`, provider `deepseek-official`, model `deepseek-flash` (independent read-only) |
| HEAD | `50a72f1f737ff160771b3c3c959a2d8e8a54c644` |
| Parent design-approved tree | `3c3a0d8c` (design re-review `dc8a69a0`; WIP round 1 `94e364d4`; design addendum `46b0d9f8`) |
| Review class | **design addendum re-review** — not the final closure review and not a full P1 code re-audit |
| Semantic Rule Card / decision table reviewed | **Yes** — query width-None rule, declaration-authority predicate, existing-node precedence, unique fact source, consumer inventory, residuals, C-246, PLAN revision 7, P215.4a/P215.4B reversion notes, iteration records |
| Verdict | **ready with caveats** |
| Findings | **P0 = 0, P1 = 0, P2 = 5** |

The design addendum P1-1/P1-2 query-guard findings are resolved by the narrowed declaration-authority guard. The post-approval boundaries are design-approved with P2 caveats. The tree is **not yet ready for the final frozen full gate/closure review**: two P2 finalization/static-gate issues remain (complexity gate at HEAD; unfrozen/dirty worktree and count-drift docs check), and the final full gate itself is still pending.

## Findings

### P2-1 — `check_crap` fails at HEAD: new `_claim_has_unknown_driver_ref` is over the complexity threshold

**Files/lines:** `src/sv_query/trace/core/query/verification.py:119-144`; new function `_claim_has_unknown_driver_ref`, CC=11.

**Command/result:**

```text
python3 tools/check_crap.py --base 3c3a0d8c
  -> exit 2
  ⛔ 违规 1 处:
     src/sv_query/trace/core/query/verification.py
     sv_query.trace.core.query.verification._claim_has_unknown_driver_ref CC=11
       新增函数 CC=11 > 阈值 10
```

This is a final-gate blocker, not a design objection to the narrowed policy. Refactor/split the incoming and outgoing ref loops (or an edge-ref helper) to bring the new function to CC<=10; do not waive it without explicit project approval. Re-run CRAP and the final frozen full gate afterward.

---

### P2-2 — The worktree is dirty/unfrozen and `check_docs --strict` fails on the current worktree due to an untracked iteration record

**Files/state at review time:**

```text
git rev-parse HEAD -> 50a72f1f737ff160771b3c3c959a2d8e8a54c644
git status --porcelain:
 M docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md   (iteration 3/8 -> 4/8)
 M sim/iter_track/p215_3_3b/summary.md       (current 2/8 -> 4/8)
?? sim/iter_track/p215_3_3b/iter03_record.md
?? sim/iter_track/p215_3_3b/iter04_record.md
?? sim/iter_track/p215_3_3b/run_iter03.sh
?? sim/iter_track/p215_3_3b/run_iter04.sh
```

`python3 tools/check_docs.py --strict` in the current worktree returns **exit 1**:

```text
[4] 计数漂移警告: 1
    sim/iter_track/p215_3_3b/iter03_record.md: 4123 passed
结果: ❌ 有问题
```

The same checker on a clean snapshot of HEAD (`git archive HEAD` into `/tmp`) returns **PASS** (0 count drift). The failure comes from the untracked iteration record, which contains the intermediate failed-run count `4123 passed` while `docs/INDEX.md` still records the last frozen `4122 passed`. If iteration 03/04 are committed as-is, the final gate's docs check will fail.

The uncommitted edit also changes the design-card iteration count from 3/8 to 4/8; HEAD itself still says 3/8. Freeze a single target tree, resolve the count-drift handling for the historical failed iteration, and run the final gate on that frozen tree.

Additionally, the live baseline rows `CURRENT_TODO.md:6,42`, `TESTING.md:12`, and `docs/INDEX.md:15` still say `11 new tests` / `canonical 4122/0`. The design card at HEAD now qualifies `4122` as “last frozen” and says the current WIP file has 22 tests, so the card is honest; the live baseline docs are not yet synchronized. Update them at closure or explicitly mark them last-frozen (P2-2 remains partially open).

---

### P2-3 — A real/string port claim still verifies through a contractless net-initializer edge (registered missing_driver residual)

**Files/lines:** `src/sv_query/trace/core/query/verification.py:119-144` (the guard only inspects resolved `DriverRef` metadata); residual registered in `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md` (“Net-initializer ResolvedDriver contract absence: P215.3.2e/P215.3.3c”).

**Reproduction:**

```systemverilog
module top(input real r, output logic [7:0] y);
  wire [7:0] w = r;
  assign y = w;
endmodule
```

Edge `top.r -> top.w` has a `ResolvedDriver` with `unsupported='missing_driver'`, `refs=()`, `dst_ref=None`. The source node `top.r` is the legacy real port placeholder `(0,0)`, but the guard has no `DriverRef` width/signed to inspect and skips missing-driver contractless edges. Observed:

```text
verify top.w <- top.r            -> verified
verify top.y <- top.r (transitive) -> verified
```

This is a pre-existing contractless-edge residual, not a regression introduced by the narrowing, and the design card explicitly registers the net-initializer contract absence under P215.3.2e/P215.3.3c. However, it means WIP P1-1 (“real/string port false-verified”) is closed for **resolved-DriverRef** direct/transitive claims, not universally. If the intended contract is that no real/string port claim may verify, this remains an open false-verified residual and should be closed or explicitly accepted. Otherwise qualify the P1-1 closure statement and add a test asserting the current behavior. The narrowed guard does not claim to fix missing_driver contractless edges.

---

### P2-4 — Target-incoming refs are inspected for all incoming drivers, so an unrelated legacy-port target driver can turn a known claim unknown

**Files/lines:** `src/sv_query/trace/core/query/verification.py:124-132` (all predecessors of target); Rule Card `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:111-120` (target incoming refs inspected).

**Reproduction:**

```systemverilog
module top(input real r, input logic [7:0] a, output logic [7:0] y);
  assign y = a;
  assign y = r;
endmodule
```

`top.y` and `top.a` are known declarations; the claimed edge `top.a -> top.y` has known refs. The target also has an unrelated incoming edge from the legacy real port `top.r`, whose ref has width/signed `None` and whose node is `is_port` with width `(0,0)`. `verify_claim({"type":"driver","signal":"top.y","driver":"top.a"})` returns `unknown` because the target-incoming loop checks the unrelated `top.r -> top.y` edge. This is a new conservative false-unknown relative to WIP round 1. The rule card currently says all target incoming refs are inspected, so the behavior is consistent with that wording, but it is not covered by a test and may be broader than the intended “claim-relevant” set (the claimed edge/path). Either narrow the target-incoming inspection to claim-relevant edges or document/test this conservative behavior and state that an unrelated legacy-port driver makes the claim unknown.

---

### P2-5 — Generate-parent residual/test wording remains inconsistent

**Files/lines:** card residual `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:423-430` (“Add a focused generate-parent test”); test `sim/tests/unit/test_p215_3_3b_explicit_unknown.py:487-517`.

The new `test_bracketed_generate_path_keeps_structural_parent_unknown` verifies the graph parent `top.G[0]` stays structural unknown and the generated leaf/`G[0].w` resolves normally. It does **not** assert `_declared_layout(h, module, "G[0]")` (the bare bracket-only parent parser classification). The residual text still asks to “Add a focused generate-parent test.” Either add the direct `_declared_layout("G[0]")` assertion (if that path is the concern) or remove the ask and state that the graph-parent/leaf boundary is the covered behavior. This is documentation/test cleanup, not a design blocker.

## What is correct

- **P1-1/P1-2 (design addendum) are resolved.** The guard now uses declaration authority: width `None`, or legacy `is_port` placeholders `(0,0)`/`(1,0)`. Known non-port/known-width nodes keep node authority; expression/per-ref metadata remains P215.3.2e. The claimed driver's unrelated outgoing destinations no longer affect the claim.
- **Real/string port false-verified (resolved-DriverRef direct and transitive) remains closed.** The original probe now returns `unknown`; the direct/transitive test passes. The only remaining real-port example found is the registered contractless `missing_driver` edge (P2-3).
- **Prior known-node claims are restored:** P215.3.2d and SPI synthetic claims pass; P215.4a/P215.4b test expectations are reverted to their historical statuses and their added contract notes are removed. Targeted suite: 113 passed; SPI: 11 passed, 2 external-fixture skips.
- **The unrelated-outgoing false-unknown is fixed:** `top.a -> top.y` with `top.a` also driving real `top.r` now verifies. The new test covers it.
- **The transitive-intermediate case is now explicitly registered.** A known-node width-None intermediate `DriverRef` can still verify transitively; the card records this under P215.3.2e/P215.4 rather than claiming it is declaration-authority unknown. That is a defensible narrowed-policy residual.
- **P2-1 (C-246/PLAN) resolved:** C-246 exists with status `scoped`; PLAN revision 7 adds P215.3.3b as prerequisite of P215.3.3c, broadens P215.3.2e residual scope, and links the WIP/design-addendum artifacts. The claim text is honest that the final gate/closure is pending.
- **P2-4 ((1,0) precedence) resolved:** the card now states the placeholder-width repair branch takes precedence over both-known-signed preservation, and the test covers `(1,0), signed=True -> (1,0), False`.
- **Class-property ownership and residual scope are registered:** P215.3.2e purpose/deferred inputs and `P215_3_2_COVERAGE` now include expression/per-ref metadata, class-property width fallback, and generate-parent trailing parser. C-246 lists the residuals.
- **Static gates other than CRAP/docs-worktree:** scanner 2717/10/0, graph fingerprint PASS `2ed313513764`, PLAN check 1009 items, `svq-plan` revision 7/current P215.3.3b, ledger 18 events/0 errors, line budget 2694 lines, test hygiene PASS.
- **No tests were silently refreshed:** P215.4a/P215.4b expectations were reverted along with their notes; the new tests are additive (22 total in the P215.3.3b file). The design card, C-246 and PLAN all state that final closure remains pending.

## Commands used and results

All commands in `/Users/fundou/my_dv_proj/sv_query` unless noted; no repository files were modified by this reviewer.

```text
git rev-parse HEAD
  -> 50a72f1f737ff160771b3c3c959a2d8e8a54c644
git status --porcelain
  -> M docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md
     M sim/iter_track/p215_3_3b/summary.md
     ?? sim/iter_track/p215_3_3b/iter03_record.md
     ?? sim/iter_track/p215_3_3b/iter04_record.md
     ?? sim/iter_track/p215_3_3b/run_iter03.sh
     ?? sim/iter_track/p215_3_3b/run_iter04.sh

python3 -m pytest sim/tests/unit/test_p215_3_3b_explicit_unknown.py \
  sim/tests/unit/test_p215_4a_query_provenance.py \
  sim/tests/unit/test_p215_4b_residuals.py \
  sim/tests/unit/test_p215_3_2d_constant_repeat.py \
  sim/tests/unit/test_p194_2a_build_identity.py \
  sim/tests/unit/test_p200_13_claims_docs.py -q -p no:randomly
  -> 113 passed in 102.76s

python3 -m pytest sim/tests/regression/test_spi_corpus_runner.py -q -p no:randomly
  -> 11 passed, 2 skipped (external SPI fixture unavailable)

python3 tools/check_semantic_regex.py
  -> 2717 findings / 10 allowed / 0 new
python3 tools/check_graph_fingerprint.py --check
  -> PASS (2ed313513764)
python3 tools/check_plan.py
  -> PASS (1009 plan items)
./svq-plan check
  -> PASS
./svq-plan status --json
  -> revision 7, current P215.3.3b, active 11, ok true
./svq-ledger check --base process-2026-12-15.3
  -> 18 events, 0 errors
python3 tools/check_line_budget.py --check
  -> PASS (2694 lines)
python3 tools/check_test_hygiene.py
  -> PASS {'sys_path': 316, 'edge_data': 65}

python3 tools/check_crap.py --base 3c3a0d8c
  -> exit 2; new _claim_has_unknown_driver_ref CC=11 > 10

python3 tools/check_docs.py --strict   # current dirty worktree
  -> exit 1; count drift: sim/iter_track/p215_3_3b/iter03_record.md: 4123 passed

# clean HEAD snapshot in /tmp (git archive HEAD)
python3 tools/check_docs.py --strict
  -> PASS (0 dead links / 0 archive-boundary / 0 unregistered / 0 count drift)
```

Read-only probes (scripts under `/tmp`):

```text
Narrowed real-port claim:
  top.y <- top.r (real port) -> unknown (WIP P1-1 resolved for resolved refs)

Unrelated outgoing real target:
  top.a drives top.y and top.r; top.y <- top.a -> verified (fixed)

Transitive intermediate:
  assign a=x; assign p={a,8'h00}; assign y=p;
  top.a -> top.p DriverRef width=None; top.y <- top.x transitive -> verified
  (explicitly registered P215.3.2e/P215.4 residual)

Target-incoming unrelated legacy port:
  top.a and top.r both drive top.y; top.y <- top.a -> unknown
  because the unrelated top.r (is_port (0,0)) incoming ref is inspected

Contractless net-init:
  real port r; wire w = r; top.w <- top.r -> verified;
  top.y <- top.r transitive -> verified
  (registered missing_driver net-initializer contract residual)
```

The final full canonical suite at HEAD was not rerun by this design re-review; the lead-provided targeted run was 113 passed, and SPI was independently run here. The final frozen full gate is still pending and cannot be considered green while the CRAP gate fails and the worktree is dirty.

## Explicit design-approval statement

**Design-approved by this design-addendum re-review:** the narrowed DriverRef policy (declaration-authority endpoints and claim-relevant refs), the selected/element legacy boundary, the `is_port` repair refusal/legacy port branch, the restored signed-fill precedence, the shared `_symbol_type` source, the P215.3.3d/P215.3.2e residual ownership, the C-246/PLAN revision 7 registration, the `(1,0)` precedence clarification, and the expression/per-ref and class-property residual scope. P1-1 and P1-2 design-addendum findings are resolved; no P0/P1 design blocker remains.

**Still requiring closure work, not design rejection:** fix the CRAP threshold violation (P2-1), freeze a clean worktree and resolve the untracked iteration-record count drift plus stale live baseline rows (P2-2), decide/qualify the contractless net-initializer real-port behavior and target-incoming unrelated-port behavior (P2-3/P2-4), and clean up the generate-parent residual/test wording (P2-5). Then run the final frozen full gate and the independent closure/P1 re-audit. The current tree is not closure-ready and this review does not authorize closure.

READY WITH CAVEATS as a design addendum; the final frozen full gate and closure review remain pending.
