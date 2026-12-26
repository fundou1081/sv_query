# P222 WIP delta re-review (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only reviewer
- **Session**: p222-wip-rereview (this session)
- **Model**: DeepSeek-V4.1-Flash-1017
- **Target**: HEAD `c9f12b5b` (fix `94e5531e`; range `87b32ee5..HEAD`)
- **Provided diff sha**: `cdb3633f…`. Note: my `git diff 87b32ee5..HEAD | sha256sum`
  is `56ce659b…` (different hashing recipe/context); HEAD and range verified directly.
  12 files, +232/−46.
- **Prior WIP**: `357fe34b` — NOT READY P0=0/P1=1/P2=6 (A08 precedence).
- **Gate inputs**: `/tmp/gate_p222_pytest4.log` sha `7769e2be…` (869 passed, 3 skipped),
  `/tmp/gate_p222_static4.log` sha `242e19c5…` (All checks passed). SHAs match.
- **Mode**: delta WIP review, read-only. No repo edits. No full canonical. Probes under
  `/tmp/p222wip2/`; red-first replay in `/tmp/p222prev/` (git archive, outside repo).

## Verdict

**READY WITH CAVEATS** — P0=0, **P1=0**, P2=4.

The A08 precedence P1 is closed: the projection unknown is now consulted only after a
search finds nothing, and the new precedence tests prove `found`/`verified` outrank an
unrelated unsupported projection. The A07 P2s are closed as claimed (orphan node dropped,
typed `BitRef` destination bound, IR-bearing bit-select edges no longer false-exact). Gate
(869/3 skipped) and static are green; version/scanner/C-39 pins are unchanged from the
prior green state. Remaining items are P2 coverage/residual issues; closure can proceed
under caveats (full canonical on the frozen tree + final addendum review).

---

## P1 closure

| Prior P1 | Status | Evidence |
|---|---|---|
| A08 — projection checked before search suppressed real paths | **Closed** | `paths.py` now calls `_unknown_if_empty(...)` only in the `found`-empty / `best is None` / `one is None` branches. Probe `precedence.sv` (`md2`): `paths --bits 1,1` → `found=true`, path `[md2.a[1], md2.y[1]]`, no `query_unknown`; `--all` → `count>=1`; `--canonical` → `found=true`. `verify claim bit` and `verify claim path` both `verified`. sext2 `--bits 3,7` still `found=null` + `unsupported_expression_mapping`. |
| SEMANTIC_CONTRACTS §3.1 over-general wording | **Closed** | §3.1 now states unknown outranks only `contradicted`/`found:false`, never a proven data edge/path. |

New tests: `test_p222_a08_paths_bits_unknown.py` V4/V5/V6 (precedence, `--all`, verify
parity). Red-first replayed against `357fe34b`: V4/V5 fail there (6 delta tests fail,
including A07 orphan/dst_end/IR-const), pass at HEAD.

## P0

None.

## P1

None.

## P2 (remaining / accepted)

### P2-1 (tests) — dedicated red-first matrices still incomplete vs design r3

- A02: only V1/V4; V2/V3/V5/V6 absent (V3 covered by `test_p200_11_control_dataflow`,
  V2/V6 partly by `test_controlflow_mutex`; V5 nested-ternary not).
- A03: V1/V8/V9/V11/V12 present; V4 (constant-base `+:`), V5 (dynamic), V6 (packed
  multidim), V10 (2-hop depth) absent — V5/V6 declared "unchanged", V2 covered by
  `test_expr_bit_mapping`.
- A04: V1–V4 present; V5/V6 covered by `test_p158_11_dataflow_budget`; V7 short-in-deep
  absent.
- A06: V1/V2/V3/V5 + regression chain_mdim depth 2/3 present; V8 materialized-child and
  V9 snapshot absent.
Not a correctness blocker given the broad gate, but the design's red-first matrix is not
fully materialized; register as P2 and add rows where feasible.

### P2-2 (A07/IR) — scalar-bit `a & 0` false exact remains (bit-select fixed)

The broader IR gate now works for **bit-select** sources: fixture `irconst.sv`
(`ic.a[0] & 1'b0`) → `loads ic.a[0]` = `{ic.z[0]}` only (new test passes; red on
`357fe34b`). But a **scalar** source still bypasses `_expr_dst_bits_outcome` because
`_bit_index_of('a0')` is `None`, so the coarse append runs:
`/tmp/p222wip2/bitand0.sv` (`assign y0 = a0 & 1'b0;`) → `loads ba.a0` = `['ba.y0','ba.z0']`.
This is pre-existing (not introduced by P222) and outside the audited bit-select class;
record it as a residual (adjacent to P223-B05/B06) or add a scalar-bit branch. The fix
claim "accepted IR gate broader" is true for the bit-select class only.

### P2-3 (A07) — `_drop_orphan_node` checks edges but not `node.parent` references

`assign_extractor.py` `_drop_orphan_node` removes the placeholder when no edge references
it. On `p1.sv` no node is parented to `top.y[P]` (probe: `[]`), so it is safe today and the
node is gone (`top.y[P]` absent; `dst_end=BitRef(top.y,2)`). If a future shape parents a
child node to the raw placeholder, removal could leave a dangling `parent` string. Add a
cheap parent-reference guard (and a regression fixture) — low risk.

### P2-4 (A08) — unknown payload hardcodes `truncated=False`

`_projection_unknown_payload` sets `truncated: False` / empty reason. If a bit path search
was both depth-truncated and has an unsupported endpoint, the truncation signal is lost
(unknown dominates, but the payload under-reports). Carry the search's truncation fields
when present. Minor; no observed failing case (sext2 is short/complete).

### Observation (not a finding) — complexity

`paths_cmd` improved (CC 48→52, down from 54 after extraction of the payload helper).
`_trace_loads_recursive` 58→60 (still over threshold; policy does not block, but it is the
one function that grew). No action required for closure.

---

## Gate / static / pins (verified)

- `869 passed, 3 skipped` (skips are pre-existing external OpenTitan fixtures); static
  `All checks passed!`.
- scanner `2539` (allowed 10, known debt 2529, new 0); core-except `38`; graph fingerprint
  unchanged from the prior green static log; `GRAPH_SEMANTICS_VERSION="90"` and all literal
  pins unchanged (no `"89"` left).
- Complexity gate passes by existing-over-threshold policy (reported functions listed in
  the log).
- Targeted replay at HEAD: `71 passed` across the 8 P222 test files + `test_p198_10`,
  `test_p218_soundness_negatives`, `test_expr_bit_mapping`, `test_p217_session_checks_empty`.

## Red-first (delta, executed)

`git archive 357fe34b` → `/tmp/p222prev`, copied the new A07/A08 tests + fixtures:
```
6 failed, 10 passed
```
Failures: `test_v1_placeholder_node_is_dropped`,
`test_v1_retargeted_edge_has_typed_dst_end`, `test_v3_ir_bearing_bit_source_not_false_exact`,
`test_v3_irless_bit_copy_still_exact`, `test_v4_proven_bit_path_outranks_unsupported_parent`,
`test_v5_proven_bit_path_all_outranks_unsupported_parent`. V6 (verify parity) passes on both
(parity control). This confirms the delta tests are red on the prior commit and green at
HEAD.

## Commands run (read-only; no full canonical / no edits)

```bash
git rev-parse HEAD; git diff --stat 87b32ee5..HEAD; sha256sum gate4 logs
python3 -m pytest sim/tests/unit/test_p222_a0*.py test_p198_10_depth_authority.py \
  test_p218_soundness_negatives.py test_expr_bit_mapping.py \
  test_p217_session_checks_empty.py -q -p no:randomly            # 71 passed
# probe A08 precedence (md2): paths --bits 1,1 / --all / --canonical;
#   sext2 --bits 3,7 remains unknown
# probe A07 p1: nodes {top.y, top.y[2]} (orphan gone), dst_end=BitRef(top.y,2)
# probe irconst/bitand0: bit-select fixed, scalar residual
# red-first: git archive 357fe34b; copy delta tests/fixtures; pytest → 6 failed, 10 passed
```

## P222 closure gate

**Ready with caveats.** P0=0/P1=0; the A08 precedence defect and A07 P2-1/P2-2/P2-3 (as
scoped to bit-select) are closed and covered by red-first tests; gate/static are green.
Before marking P222 closed:
1. Run the full canonical gate on the **frozen** final tree (per TESTING/RELEASE_DISCIPLINE;
   the 869-test scheduler gate is not the full canonical).
2. Register/own the remaining P2s (test-matrix rows, scalar-bit IR-const residual, orphan
   parent-ref guard, A08 truncation-field carry) in P223/backlog; no silent allowlist.
3. Final independent closure/addendum review of the frozen tree.

Out of scope (unchanged): P223 B01–B19, P221 P2 residuals, P216.

## Unverified limits

- Full canonical not run (per instruction); the 869/3 scheduler gate + static log are the
  evidence used.
- Provided diff sha `cdb3633f…` did not match my `git diff | sha256sum` (`56ce659b…`);
  HEAD/range verified directly — provenance note only.
- The scalar-bit residual (P2-2) was reproduced at the CLI but not traced through a later
  folding pass; it is pre-existing and outside the audited bit-select class.
