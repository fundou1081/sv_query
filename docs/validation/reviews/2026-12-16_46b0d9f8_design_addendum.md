# P215.3.3b post-approval design addendum review — explicit unknown declaration layout

| Field | Value |
|---|---|
| Reviewer | worker `p21533b-wip-reviewer`, session `b70b953e-dcf1-4478-849b-addd7d32ae08`, provider `deepseek-official`, model `deepseek-flash` (independent read-only) |
| HEAD | `46b0d9f875c764391614cb703e325b2f6f8d3fb9` |
| Design-approved parent | `3c3a0d8c` (design re-review `dc8a69a0`; WIP round 1 `94e364d4`) |
| Review class | **design addendum (post-approval boundary clarification)** — not final closure review and not a P1 code re-audit |
| Semantic Rule Card / decision table reviewed | **Yes** — rule card, query width-None rule, existing-node precedence, unique fact source, U-* matrix, consumer inventory, implementation clarifications, registered residuals, P215.4a/P215.4B subsequent-contract notes |
| Verdict | **not ready** |
| Findings | **P0 = 0, P1 = 2, P2 = 4** |

This is a design review, not the final frozen-tree closure review. It does not replace the final full gate or authorize closure. The repository was not modified.

## Findings

### P1-1 — The ref-wide DriverRef query guard is an unapproved new query axis and leaves the current tree full-suite-red

**Files/lines:** `src/sv_query/trace/core/query/verification.py:100-129` (`_driver_ref_layout_unknown`, `_claim_has_unknown_driver_ref`, `_claim_has_unknown_layout`); card Rule Card `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:104-110`, consumer inventory `:222-226`, implementation clarification `:341-347`.

The guard checks width/signed `None` on every resolved `DriverRef` of every incoming edge to the target and every outgoing edge of the claimed driver. That is broader than declaration layout authority: for known non-port declarations whose expression-level per-ref metadata is missing (multi-ref ternary/concat, system casts, selects), the node width is authoritative but the `DriverRef` width/signed is `None`. The guard converts those known-declaration claims to `unknown`.

**Concrete full-suite evidence (lead-provided log `/tmp/p215_3_3b_pytest3.log`, inspected; targeted failures independently reproduced):**

```text
7 failed, 4123 passed, 126 deselected, 14 warnings, 35 subtests passed in 707.88s
FAILED sim/tests/regression/test_spi_corpus_runner.py::test_runner_passes_on_synthetic_corpus
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_expression_rhs_overrides_keep_drivers                 (line 562)
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_mixed_ternary_signal_arms_survive_materialization    (line 780)
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_always_ternary_arm_conditions_cover_signed_cast_and_select (line 865)
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_system_cast_around_ternary_is_semantically_transparent (line 957)
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_system_cast_around_nested_ternary_arm_is_transparent  (line 990)
FAILED sim/tests/unit/test_p215_3_2d_constant_repeat.py::test_constant_ternary_false_claim_and_unsigned_slice       (line 1046)
```

`python3 -m pytest <the six P215.3.2d tests plus SPI and related files>` independently reproduced the six P215.3.2d failures. The design card currently mentions only P215.4a/P215.4b test changes and does not account for the P215.3.2d or SPI synthetic changes.

**Simple reproduction (SPI synthetic fixture):** `top.z` is a known scalar output and `top.q`/`top.w` are known declarations. `assign z = y ? q : w` creates edges from `top.q` and `top.w` to `top.z` whose `DriverRef` width/signed are `None` because the ternary expression has multiple references. The claim `{"type":"driver","signal":"top.z","driver":"top.q"}` now returns `unknown` instead of `verified`. Node widths are known; only the expression-level per-ref metadata is missing.

**Second reproduction (P215.3.2d system cast):** `assign cast[7:4] = $unsigned(a)` creates an edge `top.a -> top.cast[7:4]` whose `top.a` `DriverRef` has `width=None, signed=None` while both nodes are known. The P215.3.2d claim `top.cast[4] <- top.a` now returns `unknown`; it previously returned `verified`.

**Why this is a design decision, not merely test churn:** the slice's approved scope is *declaration-layout* unknown and “known claims still verified.” The failing cases are known declarations whose expression/per-ref metadata is incomplete. Converting them to unknown extends the query contract from declaration layout to expression/per-ref layout, owned by P215.3.2e, and changes seven historical contracts. The current card is internally inconsistent: `:108-109` says “known claims keep their prior result when the deciding refs are known,” while the consumer inventory `:222-226` still says direct/transitive driver nodes and `DriverRef` width/signed count, and the implementation checks refs on unrelated outgoing and incoming edges (see P1-2).

**Recommended design action:** **narrow the DriverRef guard** to the declaration-authority cases:
- inspect endpoint `DriverRef` width/signed `None` only when the corresponding endpoint node itself has declaration-layout unknown (`width is None`) or is a legacy port/placeholder node whose node width is not authoritative (e.g., `is_port`);
- for known non-port nodes, trust the node/fanin authority for driver claims and leave expression/per-ref metadata to P215.3.2e for bit/precision queries;
- inspect only the claim-relevant edge(s), not every outgoing edge of the claimed driver and every incoming edge of the target.

Under that contract the seven failing tests (P215.3.2d + SPI) should pass unchanged, the P215.4a/P215.4b struct claims revert to their historical node/fanin statuses, and the real-port false-verified P1 case remains closed because the port node is not declaration-authoritative. If the design owner instead wants all seven claims to become unknown, that is a separate new query axis and must be explicitly design-approved, with all seven tests, the P215.4a/P215.4b expectations, residual owner text, and the final full gate updated. It cannot be treated as a silent consequence of this addendum.

**Current full-suite-red state:** yes, implementation rework is required before closure under the recommended narrowing. If the broad behavior is accepted instead, it still requires the historical tests/claims to be updated and the design explicitly amended; the tree is not closure-ready either way.

**Test gap:** the 19 P215.3.3b tests do not cover known-node/unknown-DriverRef driver claims (the seven failures) and no test asserts that a known-declaration claim remains verified when an unrelated expression ref has unknown metadata. The full suite found this only after the guard change.

---

### P1-2 — Even under the ref-wide policy, the inspected set is both under- and over-inclusive: a transitive false-verified remains and unrelated outgoing edges create false unknowns

**Files/lines:** `src/sv_query/trace/core/query/verification.py:114-120` (all predecessors of target, all successors of claimed driver); `:100-111` (includes both `driver.refs` and `driver.dst_ref`).

**False-verified reproduction (intermediate width-None DriverRef not inspected):**

```systemverilog
typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [7:0] y);
  logic [7:0] a;
  t_t p;
  assign a = x;
  assign p = {a, 8'h00};
  assign y = p;
endmodule
```

`top.x -> top.y` with `transitive: true` returns `verified`, while the intermediate edge `top.a -> top.p` (`assign p = {a, 8'h00}`) carries `DriverRef(id='top.a', width=None, signed=None)` and both endpoint nodes are known. The guard checks the claimed driver's outgoing edge (`top.x -> top.a`, known) and the target's incoming edge (`top.p -> top.y`, known), but not the intermediate `top.a -> top.p` ref. This is a false verified of exactly the kind the ref guard claims to eliminate. If the minimal policy is intentional, it must be explicitly registered as a residual (P215.3.2e/P215.4): “transitive driver claims may verify through width/signed-None intermediate DriverRefs; only claimed-driver outgoing and target incoming refs are checked.” The card currently says “other fanin drivers keep the node-width policy” but does not state that this can still produce verified claims.

**False-unknown reproduction (unrelated outgoing edge):**

```systemverilog
module top();
  logic [7:0] a;
  logic [7:0] y;
  real r;
  assign y = a;
  assign r = a;
endmodule
```

The claimed edge `top.a -> top.y` and its refs are known, but `top.a -> top.r` has a `DriverRef` whose `dst_ref` is width/signed `None`. The claim `top.y <- top.a` now returns `unknown` because the guard scans all outgoing edges of `top.a`, including the unrelated real target. This contradicts the card's “known claims keep their prior result when the deciding refs are known”; the edge to `r` is not a deciding ref for the claim to `y`. It is conservative (false unknown, not false verified), but it is a new query-scope effect and should not be left implicit.

**Recommended design action:** narrowing per P1-1 to the claim-relevant edge(s) and declaration-authority endpoints resolves both cases. If the broad policy is retained, add the transitive-intermediate residual and explicitly approve/register the unrelated-outgoing false-unknown behavior; add tests. Do not claim the guard fully checks “direct/transitive driver nodes” as the consumer inventory still says.

**Test gap:** no test covers a transitive claim through an unknown intermediate ref, or a known claim whose source also drives an unrelated unknown target.

---

### P2-1 — Required PLAN/CLAIMS registration is absent; the addendum cites a nonexistent C-246

**Files/lines:** card `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:346-347` (“recorded in PLAN/claims”); `docs/dev/P215_4B_RESIDUALS.md:288-290` (“C-246 records the current explicit-unknown contract”); `docs/dev/CLAIMS.md` (no C-246 row); `PLAN.md` (no round-1/design-addendum note; still revision 6, current P215.3.3b).

`rg -n "C-246|C246"` finds only the single reference in `P215_4B_RESIDUALS.md`; no claim row and no PLAN note exist. This is a false audit-trail statement. Before closure, add the current-contract claim/PLAN registration (or remove the C-246 reference and record the decision correctly). If the guard is narrowed, also correct the P215.4a/P215.4b notes that currently claim those tests’ expectations were changed.

The P215.4a/P215.4B subsequent-contract notes themselves are transparent and comment the changed expectations, but they rely on the missing C-246 registration.

---

### P2-2 — Live baseline docs still report the pre-fix 11-test/4122/0 state, while current HEAD is 19 tests and 4123/7

**Files/lines:** `CURRENT_TODO.md:6` (“11 new tests; canonical 4122/0”), `:12` (review pending), `:42` (`canonical: 4122 passed / 0 failed`); `TESTING.md:12` (11 new tests; 4122); `docs/INDEX.md:15` (11 new tests; 4122); card `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:260` (“canonical suite is 4122 passed / 0 failed”) and `:9` (19 tests).

At HEAD the P215.3.3b test file has 19 tests. The lead-provided full run is `4123 passed / 7 failed`. The docs checks pass because they do not compare these claims. Update the live counts/status or mark the 4122 line as historical; do not present a red tree as green. This is bookkeeping, but it is directly relevant to the full-suite-red design question.

---

### P2-3 — Residual owner/scope gaps remain

**Files/lines:** card residuals `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:366-375`; card WIP-resolution claim `:324-325`; `PLAN.md:847` (P215.3.2e registered purpose).

1. **Multi-reference per-ref residual is too narrow.** `:366-368` names only “Multi-reference concat/select DriverRef per-ref layout”. The new failures include expression-level per-ref metadata for system casts, selects, and ternary arms (P215.3.2d) and the SPI ternary fixture, not only multi-reference concat/select. If the broad guard is retained, broaden this residual to expression/per-ref metadata generally and name the P215.3.2d/SPI consequences. If the guard is narrowed, keep the residual for bit/precision queries but state that whole-driver claims use node authority.
2. **Class-property fallback owner is not actually registered in PLAN.** `:371-373` assigns it to P215.3.2e, but the P215.3.2e PLAN purpose is “always/function/struct/element-aware bit layout handoff”; it does not mention class properties, and the fix commit did not change PLAN/CLAIMS. Either extend P215.3.2e’s registered scope or name another owner before closure.
3. **Generate-parent boundary is claimed registered but not listed.** `:324-325` says “parser/scanner-invisibility and generate-parent boundary remain registered”; the residual list `:374-375` mentions only parser/scanner invisibility, and no test covers a bracketed generate parent (`g[0]`) reaching `_declared_layout`. Add the explicit residual and a positive/negative test.

The `(1,0)` ambiguity and trailing-parser scanner invisibility residuals are otherwise honestly named and their owners (P215.3.2e/P215.3.2f) are plausible.

---

### P2-4 — The `(1,0)` placeholder signed-precedence table is still ambiguous

**Files/lines:** card precedence rows `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:118-120`; helper `src/sv_query/trace/core/semantic/layout_resolver.py:80-84`; test `sim/tests/unit/test_p215_3_3b_explicit_unknown.py:167-195`.

The card says “both known signed values differ -> preserve existing known” and “existing (1,0) is the legacy placeholder -> known resolver may repair it.” The helper enters the placeholder branch and overwrites a known `is_signed` value whenever `existing.width == (1,0)`; the test includes `(1,0), signed=False -> resolved (7,0), signed=True` and expects overwrite to `True`. This is arguably covered by the registered `(1,0)` ambiguity residual, but the precedence table should explicitly say that the placeholder-width repair branch takes precedence over the both-known-signed preservation row. Clarify the table and test the intended both-known-sign case.

## Answers to the specific design questions

1. **Selected/element boundary:** **Acceptable as a documented scope boundary, not a new axis.** Whole-declaration references use explicit unknown; trailing select/element references preserve the already-registered P215.3.2e legacy placeholder. `trailing_bit_slice` is already a registered P215.3.2e/P215.3.2f parser residual, and the new direct tests (`test_selected_reference_keeps_legacy_placeholder`) document `a[0]`, `a[3:0]`, and known 2-bit cases. The `(1,0)` placeholder issue remains P215.3.2e/P215.3.2f. One caveat: the WIP-resolution claim that the generate-parent sub-case is registered is not reflected in the residual list/test (P2-3).
2. **`is_port` repair refusal:** **Acceptable under P215.3.3d.** `repair_known_layout` refuses `is_port` nodes (`layout_resolver.py:75-78`), while the bit-select legacy port branch remains (`bit_select_handler.py:83-89`, `:369-384`). The new real-port test shows the legacy port node width `(0,0)` versus `DriverRef` width/signed `None` and the guard turning that claim unknown. The card correctly does not claim port node/edge agreement; it stays P215.3.3d.
3. **P1-2 signed-fill restoration:** **Resolved at design/code level.** `repair_known_layout` now fills known signedness into an existing signed-None non-port node (`layout_resolver.py:80-84`), the Rule Card states “fill signed” (`:116`), and the test covers known-width/signed-None and placeholder cases. The prior post-approval narrowing is gone. The only remaining signed nuance is the `(1,0)` placeholder precedence in P2-4.
4. **P2-1 helper source:** **Confirmed.** `_symbol_layout` uses `_symbol_type` (`scope_resolver.py:697-704`) and `signal_packed_dims` uses `_symbol_type` (`layout_resolver.py:54-62`); the card’s “same `_symbol_type` accessor” statement matches the code. The former declaredType-only/type-accessor split is resolved.
5. **DriverRef query guard and P215.4a/P215.4b multi-ref claims:** The multi-reference claim consequence is internally consistent with an explicit-unknown DriverRef policy and is honestly documented for P215.4a/P215.4b. **However, the current ref-wide guard is not acceptable as the slice contract** because it also makes seven known-declaration P215.3.2d/SPI claims unknown and the current tree is full-suite-red. The guard is also under-inclusive for transitive intermediate refs and over-inclusive for unrelated outgoing edges. I recommend narrowing the guard to declaration-authority endpoints/claim-relevant edges; the P215.4a/P215.4b claim changes would then revert, while P215.3.2e remains the owner of per-ref layout for bit/precision queries. If the broad policy is chosen instead, it is a new query axis requiring explicit design approval, seven more test/claim updates, and an expanded residual.
6. **Registered residuals:** `(1,0)` ambiguity is honest and owner-plausible (P215.3.2e/P215.3.2f); trailing-parser scanner invisibility is honest and owner-plausible; per-ref layout is correctly directed to P215.3.2e in principle. However, the `(1,0)` signed-precedence wording is still ambiguous; the multi-ref residual is too narrow for the broad guard; the class-property fallback owner is not in PLAN’s P215.3.2e purpose; and the generate-parent boundary is claimed registered but is not in the residual list/test. See P2-3/P2-4.
7. **Test coverage:** The 19 P215.3.3b tests pass with the updated P215.4a/P215.4b tests (`64 passed` for the three files). The new direct/transitive port, generic-helper, structural-parent, call-placeholder, submodule, selected-boundary, and path/connection controls cover the listed boundaries. **Blocking gap:** no test covers the seven known-node/unknown-DriverRef failures or the guard's unrelated-outgoing/transitive-intermediate behavior; the full suite found them. If the guard is narrowed, add a regression that a known declaration claim remains verified when expression refs are missing and a test for the unrelated outgoing edge. If the broad policy is accepted, update all seven tests plus P215.4a/P215.4b and rerun the full gate. There is also no focused test for the `_symbol_type` declaredType/type fallback; non-blocking.

## What is correct

- The selected/element legacy boundary and `is_port` repair refusal are consistent with the approved P215.3.2e/P215.3.3d non-goals. No new semantic axis is needed for either.
- The signed-fill design-gate violation from WIP round 1 is resolved: code and Rule Card now match, and the test covers known-width signed-None repair.
- `_symbol_layout` and `signal_packed_dims` now share `_symbol_type`; the card matches the code and P2-1 is resolved.
- The P1-1 real-port false-verified case is fixed by the ref check: the real port node remains legacy `(0,0)` while its `DriverRef` is `None`, and the claim is now unknown.
- The P215.4a/P215.4b multi-ref claim changes are documented with comments and contract notes rather than silently refreshed; their targeted tests pass. (Their desirability depends on the guard decision in P1-1.)
- The new 19-test file passes; the direct/transitive DriverRef, port, structural-parent, call-placeholder, generic-helper, submodule, selected and path/connection controls are present.
- Cache 5.15 / graph semantics 72 / SNAPSHOT_VERSION 1.0 are unchanged; graph fingerprint is still `PASS (2ed313513764)`, scanner remains 2717/10/0, line budget PASS (2694), docs/plan/ledger checks pass.
- The full-suite failures are limited to the seven reported tests (six P215.3.2d + one SPI synthetic); there are no additional failures in the lead-provided full log.
- The card status correctly says implementation WIP after WIP round 1 and final frozen full gate pending; it does not claim closure. The stale 4122/11-test baseline rows are nevertheless misleading (P2-2).

## Commands used and results

All commands in `/Users/fundou/my_dv_proj/sv_query`; no repository files were modified.

```text
git rev-parse HEAD
  -> 46b0d9f875c764391614cb703e325b2f6f8d3fb9
git status --porcelain
  -> (empty; worktree clean)

python3 -m pytest sim/tests/unit/test_p215_3_3b_explicit_unknown.py \
  sim/tests/unit/test_p215_4a_query_provenance.py \
  sim/tests/unit/test_p215_4b_residuals.py -q -p no:randomly
  -> 64 passed

python3 -m pytest sim/tests/unit/test_p194_2a_build_identity.py \
  sim/tests/unit/test_p200_13_claims_docs.py \
  sim/tests/unit/test_p215_3_3a_layout_resolver.py \
  sim/tests/unit/test_p215_3_3_layout_authority.py \
  sim/tests/unit/test_p215_3_2d_constant_repeat.py \
  sim/tests/regression/test_graph_baseline.py -q -p no:randomly
  -> 6 failed, 66 passed
     (all six failures are P215.3.2d claims expecting verified, got unknown)

Inspected lead-provided full log /tmp/p215_3_3b_pytest3.log:
  -> 7 failed, 4123 passed, 126 deselected, 14 warnings,
     35 subtests passed in 707.88s
     (six P215.3.2d failures + test_runner_passes_on_synthetic_corpus)

python3 tools/check_semantic_regex.py
  -> 2717 findings (allowed 10, known debt 2707, new 0)
python3 tools/check_graph_fingerprint.py --check
  -> graph fingerprint: PASS (2ed313513764)
python3 tools/check_docs.py --strict
  -> PASS (0 dead links / 0 archive-boundary / 0 unregistered / 0 count drift)
python3 tools/check_plan.py
  -> PASS (1009 plan items)
./svq-plan check
  -> PASS; status revision 6, current P215.3.3b, active 11, ok true
./svq-ledger check --base process-2026-12-15.3
  -> 17 events, 0 errors
python3 tools/check_line_budget.py --check
  -> PASS (2694 lines)
```

Read-only probes (scripts under `/tmp`):

```text
SPI synthetic claim:
  top.q -> top.z DriverRef width=None, signed=None (ternary expression);
  top.z and top.q nodes are known.
  verify_claim({"type":"driver","signal":"top.z","driver":"top.q"}) -> unknown

P215.3.2d system-cast claim:
  edge top.a -> top.cast[7:4] DriverRef top.a width=None, signed=None;
  top.cast[4] <- top.a -> unknown (was verified)

Transitive intermediate case:
  assign a=x; assign p={a,8'h00}; assign y=p;
  edge top.a -> top.p DriverRef top.a width=None, signed=None;
  verify_claim({"type":"driver","signal":"top.y","driver":"top.x",
                "transitive":true}) -> verified (false verified under the
  ref-wide policy)

Unrelated outgoing case:
  logic [7:0] a,y; real r; assign y=a; assign r=a;
  edge top.a -> top.r DriverRef dst_ref width=None;
  top.y <- top.a -> unknown although the claimed edge is known
```

The full-suite run itself was not completed by this reviewer; the result above is from the lead-provided log and was independently checked by reproducing the six P215.3.2d failures with the targeted command. The six P215.3.2d failures are enough to confirm the full-suite-red state and the design question.

## Explicit design-approval statement

**Design-approved by this addendum review:** the selected/element legacy boundary, the `is_port` generic-repair refusal and legacy port branch, the restored signed-fill precedence, the shared `_symbol_type` helper, and the principle that P215.3.3d owns port layout and P215.3.2e owns per-ref/element metadata as residual work. The WIP round-1 P1-1 real-port false verified is fixed. The P1-2 signed-fill design-gate violation is resolved. The P2-1 helper-source issue is resolved.

**Not design-approved / still requiring decision:** the ref-wide DriverRef query guard. At current HEAD it is a new query axis that makes seven known-declaration claims unknown (`4123 passed / 7 failed`) and still permits a transitive false-verified through an intermediate width-None ref while creating an unrelated-outgoing false-unknown. I recommend narrowing it to declaration-authority endpoints and claim-relevant edges; under that direction the current full-suite-red state requires implementation rework before closure. If the design owner instead accepts the broad behavior, it must be explicitly approved as a new query axis, the seven historical tests plus P215.4a/P215.4b expectations must be updated, C-246/PLAN/CLAIMS registration must be added, and the frozen full gate must be rerun green. Current HEAD is not closure-ready.

**Required before closure:** resolve the query-guard decision; add/repair C-246 and PLAN/CLAIMS registration; sync the stale 11-test/4122/0 baseline rows and card counts; correct residual owner/scope text (multi-ref vs single-ref cast/select/ternary, class-property owner, generate-parent boundary, `(1,0)` signed precedence); then run the final frozen full gate. This review is advisory and does not authorize closure or replace the final full gate or the later P1 code re-audit.
