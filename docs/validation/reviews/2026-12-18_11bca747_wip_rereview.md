# P215.4d WIP Delta Re-Review (round 2)

- **Reviewer / session / model**: DevEco Code, isolated read-only reviewer session; model `DeepSeek-V4.1-Flash-1017`. Worktree `/private/tmp/svq_p215_4d_review` (clean). No repository edits/commits; this report is written only to `/tmp/p215_4d_wip_rereview.md`.
- **Target HEAD**: `11bca7478af6c6ea110730aae24afc621610e5bf` (`fix(query): close P215.4d WIP P0 and P1 findings`), parent `b0c941ce`.
- **WIP delta**: fix commit for the round-1 findings; versions `CACHE_VERSION=5.26`, `GRAPH_SEMANTICS_VERSION=83`, snapshot 1.0, `graph_sha ff2e82f9…` unchanged, baselines/fingerprint PASS.
- **Prior WIP round 1** (`b0c941ce`): NOT READY P0=1 / P1=3 / P2=7.
- **Verdict**: **READY WITH CAVEATS** — P0 = 0, P1 = 0, **P2 = 2**. The round-1 P0/P1 are fixed and independently re-probed; the remaining items are a deterministic driver-*order* mismatch against the pinned matrix (values/claims correct) and two old-snapshot coverage variants. Merge is not blocked by P0/P1; reconcile the P2s before closure/release.
- **No full canonical was run.** Targeted pytest, static gates and read-only probes only, clean env `PYTHONPATH=$PWD/src /Users/fundou/miniconda3/bin/python3`, `PYTHONDONTWRITEBYTECODE=1`.

---

## 1. Delta scorecard

| Prior finding | Status | Evidence |
|---|---|---|
| **P0-1** packed-member concat bit order reversed | **FIXED** | `concat_materialize.py:184-187,535-538` now `rel = index - lo`; probe `p={x,8'h00}` → `p.a[0]=x[0]`, `p.a[7]=x[7]`; phase2 test corrected (`test_p215_4d_phase2.py:59`). |
| **P1-1** old 4c net-init snapshot false exact | **FIXED** | `query_provenance.py:465-479` now consults `_expr_trees`; real 4c snapshot simulation (`wire w=8'hAA`, 5 old markers fresh, no 4d markers, no w edge/bits) → `legacy_snapshot_exactness_layout` unknown, `[]` exact eliminated; per-family old-snapshot tests added (`test_p215_4d_phase0a.py:369-410`). |
| **P1-2** known-parent packed-member wipe | **FIXED** | `graph_builder.py:653-664` clears stale `layout_source=unknown` when the complete member layout exists; probe `p={x,8'h00}; p.a[0]=y` → `p.a [y,x]`/no unknown_layout, `p [x,8'd0,y]`, `p.a[0] [y,x[0]]`; phase1 known/unknown-parent tests added. |
| **P1-3** concat-LHS literal RHS not materialized | **FIXED** | `concat_materialize.py:339-425` materializes literal/whole RHS bits; probe `{a,b}={2'b10,c}` → `a[0]=1'b0`, `a[1]=1'b1`, `b[0]=c[0]`, `b[1]=c[1]` with no unknown; phase2 test added. |
| **P2** parity delta/comment | **FIXED** | `test_p215_2_6_parity.py:59-63` now `bound 79`, `unresolved_source 1` and the comment matches; the two former `m_concat` unresolved edges now bind. |
| **P2** 1-bit fabricated `[0]` source | **FIXED** | `concat_materialize.py:152-154` returns `"whole"` for width 1; probe `y={a,b}` → `y[0]=top.b`, `y[1]=top.a`; phase2 test asserts no `top.a[0]/top.b[0]` nodes. |
| **P2** unused `bridge_endpoints` schema | **FIXED** | `bit_expansion.py` now constructs `BridgeEndpointPair` for both bridge paths. |
| **P2** `_signal_matches` heuristic / driver-None exception | **FIXED (documented)** | Iron-rule-15 note on `_signal_matches` (`query_provenance.py:353-360`); Q7 driver-None exception documented (`:524-532`); semantic-regex gate reports no new unregistered hits. |
| **P2** missing parity/whole tests | **FIXED** | Phase1 adds F-PACKED-MEMBER-BITCHILD known/unknown, F-WHOLE-OVERRIDE, F-WHOLE-SLICE-OVERRIDE; phase2 adds literal-RHS and 1-bit tests. |
| **M3 F-WHOLE-OVERRIDE** | **IMPLEMENTED (values/claims correct)** | `w=a; w[3]=a[4]` → whole `[top.a, top.a[4]]`, stats `(2, multi=True, cond=False)`, claims `w<-a[4]/a[3]/a[0]` verified, wrong contradicted; slice override `u=a; u[1:0]=a[7:6]` → whole `[a, a[7:6]]`, stats `(2,True,False)`. Order caveat P2-1. |

---

## 2. Findings

### P0

None.

### P1

None.

### P2

- **P2-1 — Driver list order for bit/member/chain targets is the reverse of the pinned matrix/fix claim (values and claims correct).**
  - `top.w[3]` → `[top.a[4], top.a[3]]`, design F-WHOLE-OVERRIDE `:1247` and the fix summary say `[top.a[3], top.a[4]]` (base then override).
  - `p={x,8'h00}; p.a[0]=y` → `top.p.a` `[top.y, top.x]`, `top.p.a[0]` `[top.y, top.x[0]]`; design F-PACKED-MEMBER-BITCHILD `:1242` says `[top.x, top.y]` / `[top.x[0], top.y]` (base then override).
  - `a=4'b1010; b=a` → `top.b` default `[top.a, 4'b1010]`; design F-WHOLE-CHAIN says `[4'b1010, top.a]`.
  - Whole-target lists are correct (`top.w [a, a[4]]`, `top.u [a, a[7:6]]`), and the new tests use **sets** for `w[3]`, `p.a`, `p.a[0]` (and 4a uses a set for the chain), so the pinned order is untested.
  - **Action:** either reorder bit/member/chain lists to base-then-override (matching the matrix and the fix claim), or record the actual nearest-hop-first order as the canonical bit/member order and update the design matrix + tests with order-sensitive assertions. This is a deterministic contract/display-order issue, not a wrong value or false verified.

- **P2-2 — Old-snapshot coverage is still incomplete for two F-SNAPSHOT-4D-LEGACY variants.**
  - The new old-4c fixtures cover net-init const, concat (whole bus), bridge, and array (`test_p215_4d_phase0a.py:369-410`). The design F-SNAPSHOT-4D-LEGACY `:1264` also lists **concat struct `p.b`** and **hier/interface `DriverRef` refs None**; neither has an end-to-end old-payload test (the predicate mechanisms exist: concat predicate and `_driver_ref_incomplete`).
  - **Action:** add the two old-4c payload variants (or explicitly record them as covered by the predicate unit tests). Not a blocker for the mechanism, which is verified by the net-init/contractless tests.

*(Non-blocking observation: `graph_builder.py:653-664` clears `layout_source="unknown"` for every packed-member with known width/span. The internal packedmd `arr[1]` unknown control still passes, so it is not currently over-clearing, but the post-pass does not distinguish a stale selection unknown from an authoritative unknown; consider a negative guard.)*

---

## 3. What is correct (verified)

- **All four round-1 P0/P1 are fixed** (probes above): struct concat LSB order, old-4c net-init legacy unknown, known-parent member no-wipe, literal-RHS concat materialization.
- **The 9 former `test_p200_03_struct_layout.py` failures are fixed**: 15/15 pass; direct-member precedence + known/unknown member tests pass.
- **M3 whole/slice override**: whole lists, stats (`dc2/multi true`), and claims are correct; the 4c F-WHOLE-BUS-RESIDUALS superseded row and 4b boundary test are legitimately updated to `{a, a[4]}` / verified.
- **Versions/gate artifacts**: cache `5.26`, graph `83`, snapshot `1.0`; `graph_sha ff2e82f9…` unchanged; `check_graph_fingerprint --check` PASS; `test_graph_baseline.py` PASS; `./svq-plan check` PASS; `check_docs.py --strict` PASS; `check_semantic_regex.py` no new unregistered hits; no `skip/xfail` in the 4d/4a/4b/4c/parity tests.
- **Single known red**: `test_p198_4_concat_layout.py::test_ascending_part_select_bit_fanin_drops_duplicate_aggregate` (`top.a[4]` vs expected `top.a[5]`), exactly the documented baseline-identical ascending part-select red, P215.6-owned. No new failures.
- **Scope boundaries**: P215.4e (R5) and P215.4f (task-formal producer) remain excluded; no 4e/A02/task-formal closure claims in 4d.

---

## 4. Commands / results (read-only; no full canonical)

```text
git rev-parse HEAD
  11bca7478af6c6ea110730aae24afc621610e5bf
git status --porcelain
  (clean)
CACHE_VERSION=5.26 / GRAPH_SEMANTICS_VERSION=83 / SNAPSHOT_VERSION=1.0

pytest phase0a phase0b phase1 phase2 phase3 \
       test_p215_2_6_parity test_p215_2_5_unsupported \
       test_p215_3_3b_explicit_unknown test_p215_3_3c_call_assign_layout -q
  105 passed
pytest test_p215_4a_query_provenance test_p215_4b_residuals \
       test_p215_4c_typed_first_query test_p197_22_array_range \
       test_p197_24_array_precision test_graph_baseline \
       test_p198_4_concat_layout -q
  1 failed, 119 passed
  (failure = known P215.6 ascending part-select red top.a[4] != top.a[5])
pytest test_p200_03_struct_layout -q
  15 passed

./svq-plan check                          -> PASS
check_graph_fingerprint.py --check        -> PASS (ff2e82f9b2fc)
check_docs.py --strict                    -> PASS
check_semantic_regex.py                   -> PASS (no new unregistered hits)

Probes:
  - p={x,8'h00}: p.a[0]=x[0], p.a[7]=x[7], p.b=8'd0, p=[x,8'd0]
  - p={x,8'h00}; p.a[0]=y: p.a=[y,x] (no unknown), p=[x,8'd0,y], p.a[0]=[y,x[0]]
  - real-4c net-init snapshot: legacy_snapshot_exactness_layout unknown (no false exact)
  - {a,b}={2'b10,c}: a[0]=1'b0, a[1]=1'b1, b=c[0]/c[1] (no unknown)
  - y={a,b} (1-bit): y[0]=top.b, y[1]=top.a; no fabricated a[0]/b[0]
  - w=a; w[3]=a[4]: whole [a,a[4]] (depth1/default), stats (2,True,False),
    w[3]=[a[4],a[3]] (order caveat), claims a[4]/a[3]/a[0] verified
  - u=a; u[1:0]=a[7:6]: whole [a,a[7:6]], stats (2,True,False)
  - scope_contract census: bound 79 / function_summary 9 / unresolved_source 1 /
    dynamic_source 1 (comment and assertion now match)
```

No repository files were modified. No full canonical/GPGPU was run.

---

## 5. Merge recommendation

**Merge with caveats.** The round-1 P0/P1 are closed and re-probed; the implementation is behaviorally correct on the corrected rows, the gate artifacts are consistent, and the only test failure is the documented P215.6 red. Before closure/release:

1. **P2-1**: reconcile the bit/member/chain driver order with the pinned matrix/fix claim (either implement base-then-override or record nearest-hop-first as canonical and add order-sensitive assertions; the values/claims are already correct).
2. **P2-2**: add the concat-struct `p.b` and hier/interface `DriverRef` old-4c snapshot variants (or record predicate-level coverage).
3. Optional: add a negative guard for the `graph_builder` stale-unknown clear.

No P0/P1 remains; a full canonical is still deferred to P215.6.
