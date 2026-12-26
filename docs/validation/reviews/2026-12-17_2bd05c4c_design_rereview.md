# P215.3.2g — independent design **re-review** (round 2)

- **Reviewer**: independent read-only worker `deveco-code/p215-3-2g-design-rereview` (separate from implementer); no repo edits, no commit/push.
- **Model**: DeepSeek-V4.1-Flash-1017
- **Target HEAD**: `2bd05c4c` ("docs(p215): revise 3.2g design for edge taxonomy"); clean detached worktree. Delta `5d541fd9..2bd05c4c` touches docs/PLAN/CURRENT_TODO/INDEX/ledger/review only — **no source/test/tool change** (verified: cache `5.21`, graph `78`, 22 stages, `graph_builder.py:217` still requires `slice_bits`, verification predicate still marker-only).
- **Review class**: design re-review (pre-implementation). Not WIP, not closure.
- **Prior review**: r1 at `5d541fd9` — NOT READY, P0=0 / P1=1 / P2=4 (`/tmp/p215_3_2g_design_review.md`, archived verbatim as `docs/validation/reviews/2026-12-17_5d541fd9_design.md`, confirmed byte-equal).
- **Semantic Rule Card / decision table reviewed**: yes.

## Verdict: **ready with caveats**

P0=0, P1=0. P1-1 and P2-1..P2-4 are closed by design and verified against the current code/probes. Four non-blocking P2 precision/doc issues remain; none prevent implementation. Implementation may start after the Step-0 census is executed and green in a pyslang environment.

---

## Prior finding status

### P1-1 (explicit-RTL vs synthesized vs carrier taxonomy) — **CLOSED**
- §2.0 adds the three-way taxonomy (explicit RTL bit DRIVER / synthesized DRIVER bit edge / carrier edge) with an origin-based definition and explicitly forbids the bracket-in-id proxy.
- §2.1 adds origin axes and decision rows 10/11; I1/I2/I3, Z1/Z2/Z3/Z4, F-G-ZERO-UNMARKED, F-G-APPLICABLE-*, C2/C3 are now "synthesized-only"; explicit RTL select edges are legitimate and not defects.
- Fixtures F-G-EXPLICIT-BIT (`y[3]=a[3]`) and F-G-EXPLICIT-SLICE (`y[2:0]=a[2:0]`) added; Z1 now compares the **final-graph identity set for the parent** to the `compile_edge` plan (set equality, carrier allowed), not "edges added == plan size". This directly matches the r1 failure.
- Re-probe at HEAD confirms the fixtures are accurate:
  - `assign y[3]=a[3]` → 1 unmarked width-1 edge `a[3]->y[3]`, `compile_edge` non-empty (plan=1), typed added 0 → correctly a carrier, not legacy.
  - `assign y[2:0]=a[2:0]` → 3 marked per-bit + 1 unmarked 3-bit slice-node carrier `a[2:0]->y[2:0]`, exactly as card states.

### P2-1 (`slice_bits` requires removal) — **CLOSED**
- `graph_builder.py:217` now called out in §3.1, §3.6 DELETE, §5 Step 1, and C1, with the exact `GraphPipeline._resolve_order` failure mode. Confirmed `GraphPipeline` raises on an orphan requires token (`graph_pipeline.py:135-143`).

### P2-2 (exact legacy stale predicate + f-v2 regression) — **CLOSED**
- §7/B5 commit to one predicate: on `legacy_typed_applicability`, **any** bit-level DRIVER claim is explicit unknown regardless of marker; explicitly forbids "leave as-is"; §7/§8/F-G-SNAPSHOT/C6 add the unmarked-legacy-bit f-v2 regression. Matches the real hole in the current `_legacy_typed_applicability_claim_unknown` (confirmed still marker-only in code).

### P2-3 (`SVQ_TYPED_DRIVER` sites + import list) — **CLOSED**
- §3.5 B3 / §8 enumerate the four files that actually set it: `test_p212_2_driver_contract.py:57`, `test_p212_4_bit_parity.py:10`, `test_p213_2_assign_endpoints.py:56/229`, `test_p213_3_endpoint_compiler.py:32`; `test_p212_3_bit_layout.py` is the companion dead-producer test. Verified by grep — **this is more precise than my r1 note** (r1 mistakenly counted p212_3 among the setenv sites; the design's four-file list is correct).
- §3.6/§5 add the unused-import deletion list (`re`, `is_conditional_branch`, `get_resolved_driver`, `signal_packed_dims`, `has_typed_parent_marker`).

### P2-4 (all f-v2 → legacy) — **CLOSED**
- §7/C6 state that bumping to `p215.3.2g-v1` flips every `p215.3.2f-v2` snapshot to `legacy_typed_applicability=True`, and §7/§8 require updating tests that currently expect f-v2 to be fresh. Authority plumbing (`unified_tracer.py:596,606`, `cli/core/state/snapshot.py:154-161`) correctly noted as needing no separate call-site list.

---

## New findings (all P2, non-blocking)

### P2-A — §8 census rule must be scoped to **parent/coarse** edges; synthesized per-bit children have `compile_edge == false`
**Location**: card §8 ("every DRIVER edge with `[]`/`None` has no synthesized DRIVER bit edge"), §4 Z1/Z2.
Probe on `assign y[2:0]=a[2:0]`: the three marked per-bit children (`a[k]->y[k]`) each evaluate `compile_edge(...) == false`, while the parent slice edge `a[2:0]->y[2:0]` is the edge with the non-empty plan. If "every DRIVER edge with `[]`/`None` has no synthesized bit" is applied to all edges literally, the marked children themselves would false-fail. Z1 already says "for that parent"; §8 should state explicitly that the plan/identity/`[]`/`None` comparison is evaluated only on parent/coarse DRIVER edges (edges not produced by expansion), with synthesized children treated as the materialization. **Action**: one sentence in §8 (and Z2) making the scope explicit.

### P2-B — §0 Executive decision still says "typed_applicability as the ONLY DRIVER bit producer" (unqualified)
**Location**: card §0 lines ~85-86.
§2.0/C2 correctly say "only **synthesized** producer", but §0's retain bullet omits "synthesized" and reads as absolute, which is exactly the imprecision P1-1 corrected. **Action**: change to "the only synthesized DRIVER bit producer" in §0.

### P2-C — B7 vs §0/§7 cache-bump wording is internally inconsistent
**Location**: card §0/§7 ("mandatory by construction") vs §11 B7 ("graph delta may be zero and the cache bump could be reconsidered").
The expected case is non-zero and the bump is defense-in-depth; B7 should say the bump is mandatory and B7 only means "enumerate the delta from the executed census", not "reconsider the version". **Action**: align B7 with §0/§7.

### P2-D — Deleted non-applicable legacy identities: prove fabricated/unknown, or register as behavior change
**Location**: card §4 Z1/Z2, §5 Step 0.
Z1's "pre-change legacy adds no identity outside the applicable plan" applies to applicable edges. For non-applicable shapes, the census asserts absence post-change (Z2) but does not require showing the deleted identity was fabricated/incorrect vs a real-but-untyped bit. The card's premise (AGENTS rule 11 forbids the heuristics) and R5/B3 narrow-if-contract make this acceptable, but the Step-0 report should record, per deleted non-applicable identity, "fabricated/unknown" classification (e.g. declaration-width / Verilator cross-check where cheap), and align F-G-NONAPP-MULTIDIM/ELEMENT "zero DRIVER bit" wording with the §2.0 allowance for explicit carriers. **Action**: extend the Step-0 record schema and fix the two fixture wordings.

---

## What is correct (no false positives)

- The delta is genuinely docs-only; no source/test/tool/version change leaked into the design commit. Cache `5.21` / graph `78` / 22-stage order / `:217` requires `slice_bits` / marker-only stale predicate all confirmed unchanged, i.e. the card's "observed/current" remains accurate.
- Delete/retain boundaries and the full `file:line` code map are accurate (spot-checked `bit_expansion.py` 22-283/104-150/164-180/307-324/772-806, `typed_bit_layout.py` 13/164-174, `typed_applicability.py`, `endpoint_compiler.py`, `graph_builder.py:217`, `graph/models.py:38/50/484`, `snapshot_manager.py`, `verification.py:175-193`).
- Stage 22→21, CACHE 5.22, GRAPH 79, snapshot `1.0` + `p215.3.2g-v1`, and the all-f-v2→legacy flip are correctly derived.
- Non-applicable inventory (NA1-NA10) is comprehensive; task-formal/no-resolved remain explicit residues owned by P215.4 (not claimed).
- G1-DELETE + G2-ZERO reframing is coherent with 3.2f §3.4; Step-0 census is a hard pre-deletion gate (B1/B6), correct for an incremental series with deferred full canonical.
- Negative control is non-vacuous: `assign y[7:4]=~a[3:0]` still emits 4 unmarked legacy per-bit edges pre-change (re-confirmed).
- Bookkeeping is clean: PLAN rev 39, current `P215.3.2g` `<进行中>` [前置: P215.3.2f]; CURRENT_TODO says "design re-review pending"; r1 artifact archived verbatim; no premature claim of closure.

## Commands / probes / results

```text
git rev-parse HEAD -> 2bd05c4c ; status clean
git diff --stat 5d541fd9..2bd05c4c -> docs/PLAN/CURRENT_TODO/INDEX/ledger/review only (no src/tests/tools)
grep CACHE_VERSION -> 5.21 ; GRAPH_SEMANTICS_VERSION -> 78 ; Stage( count -> 22
graph_builder.py:217 -> requires={..., "slice_bits", ...}   (still present; card says delete it)
rg SVQ_TYPED_DRIVER sim/tests -> p212_2:57, p212_4:10, p213_2:56/229, p213_3:32 (4 files)
verification.py:175-193 -> _legacy_typed_applicability_claim_unknown still marker-only (design requires extension)
pyslang 11.0.0 in /Users/fundou/miniconda3/bin/python3
PROBE assign y[3]=a[3]     -> 1 unmarked width-1 edge, compile_edge plan=1, typed add=0  [P1-1 closed]
PROBE assign y[2:0]=a[2:0] -> 3 marked per-bit + 1 unmarked 3-bit carrier; child compile_edge=false  [P2-A]
PROBE assign p[0]=8'h5A    -> 1 coarse literal->element edge (width 8), compile_edge false (no per-bit)
PROBE assign y[7:4]=~a[3:0]-> 4 unmarked legacy per-bit + slice-node (negative control non-vacuous)
diff /tmp/p215_3_2g_design_review.md vs docs/validation/reviews/2026-12-17_5d541fd9_design.md -> identical
PLAN rev 39, current P215.3.2g 进行中; CURRENT_TODO "design re-review pending"
```

## Open-question recommendations

- **Census scope (P2-A)**: lock "evaluate plan/`[]`/`None`/identity-set on parent/coarse edges only" in §8 before writing the census code, so marked children do not false-fail.
- **Cache/snapshot**: keep 5.22/79 mandatory (P2-C); commit to the §7 stale predicate or loader-refusal (already decided) and assert the all-f-v2 flip.
- **Bridge/legacy tests**: adapt `test_bit_bridge_f4/cache` DRIVER rows by enumeration; confirm `SVQ_BIT_BRIDGE=full` narrowing (B4) is user-accepted and documented — still an open user-visible confirmation.
- **Task-formal residuals**: keep out of any "all DRIVER edges typed" wording (F8) — correctly maintained.

## Implementation gate

**Proceed** to implementation gated on: (1) Step-0 read-only census executes in the pyslang env and is green (Z1-Z4 with the §8 scoped rule) on golden_mini, scheduler_minimal, scope_contract, generate_forms and all §6 synthetic shapes; (2) fold P2-A/P2-B/P2-C/P2-D into the card while implementing; (3) no P0/P1 found at Step-0. Deletion must not start if the census is red (stop/fix/re-scope per B1). Full canonical remains deferred to P215.6; targeted tests + static gates are the stage gate.
