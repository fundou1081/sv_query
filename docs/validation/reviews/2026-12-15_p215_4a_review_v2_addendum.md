# Independent Delta Addendum — P215.4a P2-2 Fix and P2 Narrowing

- **Reviewer**: reviewer-4a-b (independent, read-only)
- **Date**: 2026-12-15 (Asia/Shanghai)
- **Base/HEAD**: `39d6fbf6939726db118e02c7d7de54cb55bd353a` (P215.3.2c) + frozen P215.4a delta
- **Verdict**: **READY**
- **Counts relative to v2**: **new P0=0, P1=0, P2=0**; **P2-2 closed/verified**; **open tracked P2=5** (P2-1, P2-3, P2-4, P2-5, P2-6 remain narrowed/registered under P215.4b / P215.3.2d/e / P215.4). No new P0/P1; archive addendum, finish doc-only fills, close P215.4a, commit.

---

## 1. Frozen delta target, scope, and gate evidence

| Artifact | SHA-256 / result |
|---|---|
| `/tmp/p215_4a_frozen_delta/tracked.diff` | `6a53e593b0cc8ca45323aaab51ea69e038f336dc937bbe0698b92404fbf44977` — matches live `git diff HEAD` |
| `/tmp/p215_4a_frozen_delta/tracked_delta_v1_to_v2.patch` (308 lines) | `61106e644d7aa41e6234fe14f85bc3dda09f3754ba3ae8bd21b2fe02cb7c5b25` |
| `docs/dev/P215_4_QUERY_PROVENANCE.md` | `cd257ea7728907a94ad0e6c6c299512dddea26fbc5fb0c51be7211eb978c0157` |
| `sim/tests/unit/test_p215_4a_query_provenance.py` | `d129208c02ad8d29db06ff821b5865aa43449eee32d2f87090bfd9051410bab3` |
| `/tmp/gate_p215_4a_v4.log` | `0bc492cdf30dc0ba2b274e33c95e3e4f659251277a3bf017f91302376fc6173f` |
| Archived v2 report (`docs/validation/reviews/2026-12-14_p215_4a_review_v2.md`) | `06cbe49d6838158609a4918ff51245929e8a85964571bf8ca8064c4ba33a31f1`; `cmp` with `/tmp/p215_4a_review_v2.md` rc 0 |

- `sha256sum -c /tmp/p215_4a_frozen_delta/SHA256SUMS` → all 5 entries **OK** (tracked diff, doc, test, gate log, v2 report).
- `git status --short`: 10 modified + 3 untracked (new archived v2 report); unchanged by reviewer except expected archived report. Reviewer made **no repo writes** (all fixtures/probes/reports under `/tmp`).
- Diffstat: 10 files, **+506/−113**. Only source delta from v2 is `signal_traversal.py` **+8 lines** (`_dedup_child_drivers` target scoping; 103→111); `trace_common.py` (+107) and `expr_bit_mapping.py` (+312) are unchanged from v2. Test file is **+79 lines / +4 tests only** (no edits to the existing 21); P215.4 doc grew 172→217 lines (review dispositions, narrowed residuals, evidence).
- **Delta patch review (unintended changes)**: the only source hunk in the 308-line patch is `_dedup_child_drivers` signature/call/width guard (patch lines 234–273). No other code, scanner-relevant string heuristics, graph/cache, or golden changes. Tracked doc changes are limited to CURRENT_TODO, PLAN, TESTING, INDEX, CLAIMS, P215_3_2_COVERAGE; all align with the requested dispositions and counts. No hidden/unrelated source changes found.
- **Full gate v4**: `4023 passed, 126 deselected, 14 warnings, 35 subtests passed in 616.46s`; `GATE_EXIT=0`; scanner `2769` (10 allowed / 2759 known / 0 new); fingerprint `77e74ff548ed`; line budget 2691; mypy/schema/docs/plan PASS; CC gate PASS with the same two reported pre-existing hot-function +1 notices (`_find_drivers` 44→45, `_trace_parent_bit_drivers` 15→16); no new >10 CC. Gate log hash verified. **Full gate was not rerun by this reviewer**; artifact/hash/timing verified and targeted runs done.

### Timing / doc-only post-gate caveat

- Code/tests and tracked code docs were frozen before gate: `signal_traversal.py` 21:46:10, test 21:46:44, TESTING/COVERAGE 21:48:22, CURRENT_TODO 21:48:28, PLAN 21:48:40, CLAIMS 21:48:44. Gate log mtime 21:59:33 minus 616.46s ⇒ start ≈21:49:17. All pre-gate.
- Post-gate files are doc-only: untracked P215.4 doc 01:19:47, archived v2 01:19:49, and **tracked `docs/INDEX.md` 01:19:53** (v2 archive registration row). So the lead's “exact code/tests/tracked docs” statement has one nuance: `docs/INDEX.md` is a tracked doc changed **after** the gate; `git diff HEAD -- docs/INDEX.md` shows only the 4023 row, P215.4 doc row, and v2 archive entry. No code/test/tracked code-doc edits after gate.
- Post-gate checks rerun by reviewer: `check_docs.py --strict` → dead links 0, archive refs 0, unregistered 0, count-drift 0, rc 0; `check_plan.py` → 1008 items, rc 0; `test_p200_13_claims_docs.py` → 5 passed; scanner → 2769; new tests 25 passed; struct+A2 54 passed. Thus the post-gate INDEX registration is docs-consistent; no full-gate rerun needed under the existing doc-only pattern, provided checks are rerun again after the final addendum fill (as planned).

---

## 2. P2-2 fix verification — PASS, no regression

### Implementation

`signal_traversal.py:33,35-53`: `_dedup_child_drivers(drivers, target_id=signal_id)`; if the target graph node has `node_width > 1`, it returns drivers **un-deduped**; otherwise performs the previous root-based child drop. There is only one call site; target missing/width-0 falls back to old dedup, so no new crash/unknown path. The guard is target-scoped, not source/name-based.

### Behavior (frozen delta)

| Probe | Result |
|---|---|
| `whole_conflict top.w` (`w=a; w[3]=a[4]`) | `[top.a, top.a[3]]`, dc=1, pre=2, multi=false, **conflict=possible**, bus/exact |
| `whole_conflict top.w[3]` | `[top.a[3], top.a[4]]`, dc=1, **possible**, bit/exact |
| claim `top.w ← top.a[3]` transitive | **verified** (`top.a[4]` transitive → contradicted; non-transitive `a[3]` → contradicted, depth 1, as at HEAD) |
| claim `top.w[3] ← top.a[3]` / `← top.a[4]` | **verified** / **verified** |
| `scalar_target_trunc top.b` (1-bit target, 8-bit source) | `[top.a]`, dc=1, pre=1, **none**; `drivers top.b` also `[top.a]` — scalar-target dedup preserved |
| `scalar_unsigned top.b` / existing test cases | `[top.a]`; bit `b[4]` `["1'b0"]`; signed `b[4]` `[a[3]]` — unchanged |
| `drivers top.w` | `[top.a, top.a[3]]`, **possible** — `drivers` mirrors `fanin` |

### Matrix comparison (v2 → delta, 580 rows)

All rows from the three saved matrices (`matrix2` 162, `rev4a` 290, `extra` 128) were rerun; **only 3 rows changed**, all intended:

| Row | v2 | delta | HEAD |
|---|---|---|---|
| `conflicts.sv :: top.y` | `[top.a, top.c]` possible | `[top.a, top.a[4], top.c]` possible | `["1'b0", top.a, top.a[4], top.c]` possible |
| `slice_overlap.sv :: top.w` | `[top.a]` none | `[top.a, top.a[3]]` **possible** | `[top.a, top.a[3]]` possible |
| `whole_conflict :: top.w` | `[top.a]` none | `[top.a, top.a[3]]` **possible** | `[top.a, top.a[3]]` possible |

- The other **577 rows are byte-identical to v2**: scalar fills/targets, same-root bit dedup/conflict, aggregate dedup, generate multi-instance/sibling, nonzero-LSB constants, packed struct, bridge bit indices all unchanged.
- `conflicts.sv top.y` adds the missing override child `a[4]`, restoring HEAD except HEAD's spurious `1'b0` (which v1's zero-fill fix intentionally removed); conflict was already `possible` in v2 and HEAD.
- The two `top.w` rows now match **HEAD exactly** (restoring the v2 regression). No new wrong IDs appeared; the only new `conflict=possible` rows are the two intended whole-bus override rows (`slice_overlap top.w`, `whole_conflict top.w`), both matching HEAD.
- `top.u` slice override (`u=a; u[1:0]=a[7:6]`) remains whole `[a]`/none while `u[0]` is `[a0,a6]`/possible — identical in HEAD/v2/delta; P2-2 fixed **bit overrides** only (as documented in root cause #7). See boundary notes.

### Non-tautology of the new whole-bus guard

- Pre-P2-2 reconstruction (delta reversed in `/tmp/p215review4ab/v1tree`): 25-test file gives **24 passed, 1 failed** — only `test_whole_bus_same_root_override_keeps_conflict` fails (`assert {'top.a'} == {'top.a', 'top.a[3]'}`). Frozen delta: 25 passed. HEAD: 20 failed / 5 passed (whole-bus test passes because HEAD already had the correct override signal). So the test is a genuine regression guard for the v1→v2 regression, not a tautology.
- Scalar-target and bit-override regressions are separately guarded by existing tests (`test_scalar_target_whole_query_dedups_bit_child`, `test_same_root_overlap_*`), all passing; A2 + struct regression set: **54 passed in 6.24s**.

### Boundary notes (pre-existing; not introduced by delta, not blockers)

1. **Slice override on a whole bus** still hides conflict in the whole query (`u=a; u[1:0]=a[7:6]` → `top.u` `[a]`/none vs `top.u[0]` `[a0,a6]`/possible). Identical at HEAD and v2; P2-2 wording is “explicit bit overrides”; the residual list does not mention slice-override whole-bus hiding. Suggest registering under P215.4b if in scope.
2. **1-bit target with same-root bit override** is still deduped by design (`assign b = a; assign b = a[1]`: whole `top.b` `[a]`/none while `top.b[0]` `[a0,a1]`/possible). Identical in the pre-P2-2 tree (frozen v2 behavior); HEAD had `[a,a0]`/possible. This is the deliberate boundary of “single-bit target dedup,” not a delta regression; consider registering under P215.4b if scalar same-root overrides matter.

---

## 3. New tests (21 → 25): correct and non-tautological

Frozen run: **25 passed in 23.49s**. HEAD archive (25 tests): **20 failed, 5 passed in 9.12s** (`out/delta_newtests_head_v.txt`). Pre-P2-2: **24 passed, 1 failed in 22.89s**. Test file: 480 lines, 25 test defs, **+79 lines solely the 4 new tests**; no edits to the prior 21; no skip/xfail/`assert True`.

| New test (lines) | Frozen | HEAD | Pre-P2-2 | Assessment |
|---|---|---|---|---|
| `test_whole_bus_same_root_override_keeps_conflict` (404–423) | PASS | PASS | **FAIL** | Correct regression guard: whole `w` keeps `[a,a3]`/possible, bit `w[3]` `[a3,a4]`, claim `a3` transitive verified, `a4` contradicted. Passes HEAD for the right reason (restores HEAD), catches v2 regression. |
| `test_literal_target_resolution_and_claim_residual` (425–446) | PASS | **FAIL** | PASS | Correct residual/pin: literal IDs exact, resolution `bit_base_fallback`, claims `unknown`; fails HEAD because HEAD IDs are wrong. |
| `test_read_member_struct_concat_residual` (448–463) | PASS | PASS | PASS | Intentional pre-existing-defect guard: pins `p.b → [top.x]` and false transitive `verified`; clearly named residual and registered P2-4. Not a tautology, but must be updated when P215.3.2e/P215.4b fixes it. |
| `test_bit_chain_conflict_metadata_residual` (465–480) | PASS | **FAIL** | PASS | Correct residual/pin: `x[0]` `{1'b0, m[0]}`, dc=1, multi=false, `conflict=possible`; fails HEAD (missing literal fact). Registered P2-3. |

- The 5 HEAD passes are exactly: 3 prior guards (`signed_extension`, `expression_parent_stays_conservative`, `known_residuals`) + whole-bus guard + read-member residual guard. No new test passes on HEAD for the wrong reason; literal and chain guards fail HEAD as intended.
- +4 tests matches 4019→4023; test count 25 matches docs/claims.
- Coverage gaps remaining: bridge-chain metadata remains under A2 inclusion assertions; slice-override/1-bit target boundaries above; all tracked/noted for P215.4b, not blockers.

---

## 4. Docs/claims narrowing audit — no P2 overclaim remains

| P2 | Narrowed text / registration | Evidence / test | Assessment |
|---|---|---|---|
| **P2-1** | P215.4:`66-70, 150-152`; C-242 says driver IDs/values match Verilator but resolution `bit_base_fallback`, claim `unknown`, “P2-1 registered”; P215.3.2d+P215.4b | Literal guard test; `grep` finds no remaining “Literal targets and fills are exact” | **No overclaim**; narrowed accurately. |
| **P2-2** | P215.4:`113-118, 128`; C-242; CURRENT_TODO/PLAN/INDEX updated to 4023 and “P2-2 fixed” | This addendum; matrix/probes; 25 tests; pre-P2-2 failure proof | **No overclaim**; fix verified. |
| **P2-3** | P215.4:`158-161`; C-242 caveat; P215.4b | Bit-chain residual guard | **No overclaim**; noise/IDs distinction stated. |
| **P2-4** | P215.4:`103-106, 153-157`; claim narrowed to members **without** `BIT_SELECT`; read-member false lift/false verify explicitly registered P215.3.2e/P215.4b; C-242 same | Read-member residual guard; Verilator `yb=00` | **No overclaim**; claim narrow and residual explicit. |
| **P2-5** | P215.4:`162-164`; bridge chain duplicates/`dc=0`/false `possible`; A2 tests assert inclusion only; residual list representative, not exhaustive; C-242 caveat | Matrix/bridge probes; A2 tests | **No overclaim**; registered pre-existing. |
| **P2-6** | 4 new guards added; bridge metadata remains A2; P215.4b | 25 tests; 20F/5P HEAD | **Partially closed as intended**; remaining coverage tracked. |

- **P215.4b** is registered in `PLAN.md:832` with the residual scope; `P215.3.2d` is the current item; `P215.4a` is `<已完成>`; P215.4a/P215.4b items and P215.3.2d/e line up with the dispositions.
- Counts consistent: 4023 in CURRENT_TODO, TESTING, docs/INDEX, PLAN, P215.4 doc; 4019 only historical; scanner 2769 in C-104/C-135/C-225 and test. C-242 remains `scoped` with “P2-2 delta re-check pending” / addendum pending — **no premature verified**; C-241 updated appropriately.
- `P215.4` wording “Real conflicts remain reported **at bit queries**; whole-bus/chain caveats enumerated” and root-cause #7 correctly scope P2-2 to bit overrides; residual list explicitly covers P2-1/3/4/5 and representative expression/generate/always_ff families.
- C-242 is suitable to move to `verified` **after** this addendum is archived, provided the P2-1/3/4/5 registrations and P2-2 scope text are retained (current text is accurate).

### Non-blocking doc/evidence nits (fix during planned post-addendum doc edit; not P2)

1. `PLAN.md:40-41` has a duplicated word: “同时按 P215.4b 关闭 / 关闭 P215.4a 复审 P2 残余”.
2. P215.4 Problems-fixed table has a pre-existing query-name typo (`top.e[0]` / `top.f[0]` equal-width row). In `nz_equal`, `top.e[0]` is empty/out-of-range; the verified equality case is `top.f[0] ← top.e[8]` (and `top.d[12] ← top.c[4]`). It does not overclaim P2s, but `top.e[0]` is not the query that shows the cited result.
3. P215.4 Evidence still reports only the pre-delta non-tautology run (“21 tests on clean HEAD: 18 failed / 3 passed”). For the final record add: **25 tests: 20 failed / 5 passed on HEAD; whole-bus guard fails pre-P2-2 (24P/1F); 25 passed frozen**; fill the addendum path/hash and pending placeholders/status.
4. The `slice_bridge` evidence phrase “expected ids/precision/conflict” is slightly loose given the registered `dc=0`/false-`possible` residual; consider “expected IDs/precision; known conflict-metadata residual.”
5. `P215.4` Status says “independent review complete” and INDEX says “P2-2 fixed in delta” while the addendum was pending; after this READY addendum these are accurate; update the addendum line/hash and INDEX registration in the final doc-only pass.

---

## 5. Exact commands / outputs (selected)

```bash
# Integrity
cd /Users/fundou/my_dv_proj/sv_query
git diff HEAD | sha256sum
# 6a53e593b0cc8ca45323aaab51ea69e038f336dc937bbe0698b92404fbf44977
sha256sum docs/dev/P215_4_QUERY_PROVENANCE.md \
  sim/tests/unit/test_p215_4a_query_provenance.py /tmp/gate_p215_4a_v4.log
# cd257ea7… / d129208c… / 0bc492cd…
cd /tmp/p215_4a_frozen_delta && sha256sum -c SHA256SUMS   # all 5 OK
cmp docs/validation/reviews/2026-12-14_p215_4a_review_v2.md /tmp/p215_4a_review_v2.md; echo $?  # 0

# Tests
cd /Users/fundou/my_dv_proj/sv_query
python3 -m pytest sim/tests/unit/test_p215_4a_query_provenance.py -q -p no:randomly -p no:cacheprovider
# 25 passed in 23.49s
python3 -m pytest sim/tests/unit/test_p200_03_struct_layout.py \
  sim/tests/regression/test_accuracy_a1_a2.py -q -p no:randomly -p no:cacheprovider
# 54 passed in 6.24s
cd /tmp/p215review4ab/headtree && PYTHONPATH=$PWD/src python3 -m pytest \
  sim/tests/unit/test_p215_4a_query_provenance.py -q -p no:randomly -p no:cacheprovider
# 20 failed, 5 passed in 9.12s  (passing: signed_extension, expression_parent,
# known_residuals, whole_bus_override, read_member_struct)
cd /tmp/p215review4ab/v1tree && PYTHONPATH=$PWD/src python3 -m pytest \
  sim/tests/unit/test_p215_4a_query_provenance.py -q -p no:randomly -p no:cacheprovider
# pre-P2-2 reconstruction: 24 passed, 1 failed (whole-bus override only; 22.89s)

# Matrix rows (v2 JSONs saved in out/*_fixed.json vs new out/delta_*_fixed.json)
python3 probes/matrix.py ...; python3 probes/rev4a_fx.py ...; python3 probes/extra_fx.py ...
# v2->delta changes: matrix2 2/162, rev4a 0/290, extra 1/128 (3 rows total, all intended)

# P2-2 probes
top.w ['top.a', 'top.a[3]'] dc=1 pre=2 multi=false conflict=possible bus/exact
top.w[3] ['top.a[3]', 'top.a[4]'] dc=1 conflict=possible bit/exact
verify claim top.w <- top.a[3] transitive=true  -> verified
verify claim top.w <- top.a[4] transitive=true  -> contradicted ("... not in fanin(top.w, depth=None)")
verify claim top.w[3] <- top.a[3]/a[4]          -> verified / verified
scalar_target_trunc top.b ['top.a'] dc=1 conflict=none; drivers top.b ['top.a'] conflict=none
drivers top.w ['top.a', 'top.a[3]'] conflict=possible
whole_conflict top.u ['top.a'] none; top.u[0] ['top.a[0]', 'top.a[6]'] possible

# Docs/plan/claims/scanner post-gate
python3 tools/check_docs.py --strict   # 死链0 / 归档引用0 / 未登记0 / 计数漂移0; rc 0
python3 tools/check_plan.py            # PASS, 1008 items
python3 -m pytest sim/tests/unit/test_p200_13_claims_docs.py -q -p no:randomly -p no:cacheprovider
# 5 passed
python3 tools/check_semantic_regex.py --json > out/delta_scan.json   # 2769 findings, 0 new

# Gate evidence
grep -nE '4023 passed|2769|77e74ff548ed|line budget|All checks|GATE_EXIT' /tmp/gate_p215_4a_v4.log
# 4023 passed ... 616.46s; scanner 2769 (10 allowed/2759 known/0 new);
# fingerprint 77e74ff548ed; line budget PASS (2691); All checks passed!; GATE_EXIT=0
```

---

## 6. Verdict and recommended disposition

**READY.** No new P0, P1, or P2 in the delta; P2-2 is verified fixed with no regression to scalar-target dedup, bit overrides, or the prior F1–F4 fixes; new tests are non-tautological; P2-1/P2-3/P2-4/P2-5/P2-6 are accurately narrowed/registered with no remaining overclaim; frozen hashes and gate evidence are sound (with the disclosed doc-only post-gate INDEX registration).

Recommended before commit (all doc-only except none):
1. Archive this addendum verbatim, record its sha256 in P215.4 Evidence and docs/INDEX; fill the addendum/status placeholders; add the 25-test non-tautology evidence and 4023 count.
2. Mark C-242 `verified` (retaining P2-1/3/4/5 registrations and the P2-2 fixed/scope text); keep P215.4b registered.
3. Optional copyedits: PLAN duplicate “关闭”; P215.4 `top.e[0]` table row; evidence slice_bridge phrasing.
4. Consider adding the two pre-existing boundary notes (slice-override whole-bus; 1-bit target same-root dedup) to P215.4b/residual width; neither blocks closure.
5. Rerun `check_docs.py --strict`, `check_plan.py`, and claims-doc tests after final doc edits; no source/test edits or full-gate rerun required under the established doc-only pattern.

No P0/P1; no need to pause before touching the tree. Reviewer made no repo writes; pre-existing `/tmp/p215_4a_review.md` and `/tmp/p215_4a_review_v2.md` untouched.

*Reviewer-4a-b, independent read-only delta addendum; report path `/tmp/p215_4a_review_v2_addendum.md`.*
