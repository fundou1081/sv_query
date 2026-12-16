# P215.4b — P215.4a review P2 residual closure (matrix-first pilot)

> **Status**: query-layer + per-assignment IR fixes applied; independent
> re-review READY WITH CAVEATS (P0=0, P1=0, P2=2, both closed); final full gate
> 4078/0 cases; final-tree addendum **SAFE TO COMMIT** (P0=0/P1=0, P2=1
> administrative file-count record corrected), 2026-12-15
> **Base**: `e19fe501` (P215.3.2d; cache 5.12 / graph semantics 69) plus
> `d4bc4a2f` repair-playbook docs. P215.4b bumps the contract to cache 5.13 /
> graph semantics 70 for per-assignment expression IR attachment.
> **Profile**: issue_fix, following [REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md)
> **Scope**: close actionable P215.4a review P2 residuals; explicit residuals
> remain registered, not silently claimed.

## Task card

```text
id / profile:        P215.4b / issue_fix
input:               P215.4a residual fixtures (concat literal, bit-chain,
                     packed-struct read-member, bridge chain, slice/1-bit
                     override) at e19fe501, plus read-only root-cause probes
observed / current:  literal concat targets fallback/unknown; struct member
                     parent-lift false; bit-chain and bridge conflict metadata
                     noisy; whole-bus slice override hidden; a 1-bit target
                     bit query loses one driver
expected / target:   each row has the correct semantic result or an explicit,
                     documented residual; no false verified claim; no dropped
                     driver at a bit target
scope:               query provenance/resolution/claims/stats; shared IR
                     validation and packed-member participation; per-assignment
                     expression IR attachment with cache/semantics bump
non-goals:           P215.4 typed-first query, class-4 always/struct layout,
                     deleting old producers, graph shape changes, golden reset,
                     adding concat/literal graph nodes in this item
acceptance fixture:  variant matrix below + non-vacuous regressions
baseline gate:       4058 cases / 0 failed (canonical v13 at e19fe501)
variant matrix:      this document
consumer inventory:  this document
shared mechanism:    edge-scoped IR validation + packed-member range
                     participation; reviewer must check consumer coverage
explicit residuals:  concat literal/signal, outer bridge metadata, whole-bus
                     slice override, depth-1 missing-bit fallback, typed
                     positive member layout
review:              independent review required for P0/P1 and final closure
```

## Baseline variant matrix (probed at e19fe501)

`ids` = driver IDs; `res` = resolution; `dc` = driver_count; `multi` =
multi_driver; `conflict` = driver_conflict. Decisions were made after the
read-only analyses below.

| # | Variant / query | Current | Decision |
|---|---|---|---|
| L1 | `h={c,4'hA}`; `h[8]` / `h[11]` literal targets | IDs `1'b0`/`1'b1`; `bit_base_fallback`; claim `unknown` | **explicit residual** to P215.4/P215.3.2e: concat needs typed destination/source/literal nodes; do not relax fallback/verify |
| L2 | same; `h[12]` / `h[15]` signal segment | coarse `[top.c]`; bus | **explicit residual**: source bit nodes/typed concat layout |
| L3 | `p={x,8'h00}`; `p.a` / `p.b` | both `[top.x]`, bus, exact; `p.b` false, Verilator expects 0 | **fix query guard**: packed-member range participation; preserve true `p.a`, block nonparticipating `p.b`; positive typed member layout remains residual |
| C1 | `m=4'hA; x=m;`; `x[0]` | `[1'b0,top.m[0]]`; dc=1; multi=false; conflict possible | **fix conflict facts**: upstream `1'b0` is not a second target driver; keep provenance IDs, conflict none |
| C2 | `m=4'hA; x=m; y=x`; `y[0]` | `[1'b0,top.m[0],top.x[0]]`; conflict possible; depth-2 duplicate ID | **fix conflict facts** and final driver-ID dedup; keep reachability/claim distinctions |
| B1 | bridge `top.y[4]` / `top.y[7]` | `[top.a[k],top.u_sub.a[k]]`; dc=0; conflict possible | **explicit residual** for outer bridge: synthetic node lacks semantic bit metadata; local `u_sub.y[0]` does not acquire upstream chain as second target driver |
| U1 | `u=a; u[1:0]=a[7:6]`; whole `top.u` | `[top.a]`; override hidden | **explicit whole-target boundary**; revise C-242/test wording that implies `w=a; w[3]=a[4]` preserves the override; real whole-target resolver is P215.4 |
| U2 | same; `top.u[0]` | `[top.a[0],top.a[6]]`; conflict possible | preserve both; real conflict |
| S1 | `b=a[0]; b=a[1]`; whole `top.b` | `[top.a[0],top.a[1]]`; dc=2; multi=true | preserve both |
| S2 | same; `top.b[0]` | only `[top.a[1]]`; dc=2; multi=true | **fix P1**: edge-scoped IR validation; both `a[0]` and `a[1]` must survive |
| S3 | `w[3]=a[0]; w[3]=c[1]` on an existing bit node | only `[c[1]]`; claim `a[0]` falsely contradicted | **fix P1** with same edge-scoped IR validation; both claims verified |
| S4 | multi-assignment target where the last RHS is concat/ternary | earlier assignment driver hidden at bit query (pre-existing) | **fix P1**: attach expression IR per assignment edge in the builder; multi-source edge validation retains earlier edge provenance |
| S5 | packed member driven by unknown function/operator layout | false `verified`/`contradicted` possible | **fix P1**: known nonparticipation blocks; unknown mapping keeps conservative parent drivers with `precision=unknown` and claims `unknown` for one-level packed members |
| F1 | fanout from a bit target with two assignments | fanout uses the last target-wide IR | **fix**: same edge-scoped IR rule for fanout; `drivers` command regression added |
| S6 | unknown packed-member parent with an explicit bit child (`p.a[0]=y`) | bit node bypasses the unknown-parent guard; claim can be a false `contradicted`/`verified` | **fix P1**: ancestor packed-member guard propagates `precision=unknown`/claim `unknown`; whole-member parent lift retains conservative parent drivers; nested layouts remain residual |
| A1 | unpacked array element query (`mem[0]`) | conflict classification uses raw suffix | **fix P2**: conflict fact filter is gated by semantic `precision == "bit"`, not a query-string regex |
| B2 | `p.b[0]` virtual literal member | driver list contains `1'b0` but `driver_count=0` | **pin boundary**: literal member node absent; stats/typed member count remains P215.3.2e/P215.4 residual |
| W1 | `wire [3:0] a; wire [7:0] b; a=4'b1010; b=a`; whole `b` | `[4'b1010,top.a]`; conflict possible | explicit whole-bus chain boundary; unchanged in this item |
| E1 | `b=a[3:0]`; `b[4]` | `[]`, precision unknown | legacy explicit-slice extension; P215.3.2e/P215.4 boundary |

Additional read-only findings:

- Depth-1 missing bit nodes return `[]` while recursive traversal applies the
  parent-bit fallback (`h[8]`, `x[0]`, `b[0]`). This is a broad pre-existing
  depth/projection boundary; do not expand P215.4b to fix it, add explicit
  guards and register it.
- Whole-bus override `w=a; w[3]=a[4]`: whole query `[top.a, top.a[3]]`
  corresponds to base-derived `a[3]`; explicit `a[4]` is present only at
  `top.w[3]`. C-242's "whole-bus override preserved" wording is too broad and
  must be narrowed with a regression that distinguishes `a[3]` (base-derived)
  from `a[4]` (explicit override).
- Packed-struct read member `p.b` is not a duplicate child of `p.a`; both
  parent-lift and stats currently treat the nonparticipating parent source as
  covering. A query-only fix must touch traversal, stats, and claims together.

## Consumer inventory

```text
extractor / binder:      assign_extractor, always_extractor,
                         endpoint_compiler, graph_builder
graph metadata:          bit_select_handler, bit_expansion, bit_metadata,
                         endpoints, conditional_branch, typed_parent,
                         expression_ir (incl. builder/passes/expression_ir.py),
                         struct_layout
query bit resolution:    query/bit_drivers.py, signal_traversal.py, signal.py,
                         expr_bit_mapping.py, signal_traversal._find_drivers
query stats/conflict:    cli/core/semantic/trace_common.py,
                         cli/core/semantic/condition_analysis.py,
                         cli/core/semantic/trace.py
claims:                  verification.py, cli/core/semantic/verify.py,
                         session_ops.py, trace_profile.py
projections:             CLI/session JSON, depth-1 vs recursive traversal
contracts/evidence:      CLAIMS C-242/C-243, CACHE_CONTRACT (5.13/70),
                         P215_4_QUERY_PROVENANCE, P215_3_2_COVERAGE,
                         PLAN/CURRENT_TODO, reviews
tests:                   test_p215_4b_residuals.py,
                         test_p215_4a_query_provenance.py,
                         test_p215_3_2d_constant_repeat.py,
                         test_accuracy_a1_a2.py, test_trace_driver_stats.py,
                         test_p198_3/7/9 graph IR tests,
                         test_p200_03_struct_layout.py,
                         test_p200_13_claims_docs.py, graph baseline
```

## Shared mechanisms (decided before coding)

1. **Per-assignment expression IR attachment + edge-scoped validation.**
   `attach_expression_ir` now attaches each assignment's IR only to edges whose
   source location matches that assignment (file/line/column), using the shared
   `assignment_source_location` helper and failing closed when no location is
   available. `ExprBitMapper` validates single-source edge provenance against
   the IR as a defense; multi-source IR is made edge-specific by the builder.
   Target-wide IR from the last assignment must no longer replace earlier
   assignment provenance. This changes IR metadata semantics, so cache/graph
   semantics move to 5.13/70.
2. **Packed-member range participation.** For a packed member `M` with parent
   `P`, range `R`, and parent driver `S -> P`, the source participates in `M`
   only if at least one bit in `R` maps to `S` under the shared per-bit
   mapping. Proven nonparticipation (`False`) blocks the parent source; unknown
   (`None`) keeps the conservative source but sets query precision and claims to
   `unknown`; it is never collapsed to false absence or a verified claim. Apply
   the decision in traversal, parent candidates, stats and the precision/claim
   guard. Preserve single-bit exact mappings and true `p.a` participation;
   preserve positive typed member residual for `p.b`.
3. **Conflict facts from nearest-hop target assignments.** Conflict is a target
   multi-driver property; it must not be inferred from transitive provenance
   chain depth. Use nearest-hop target facts, dedup by fact key, and keep
   conditions for mutual-exclusion checks. Gate the filter with semantic
   `precision == "bit"` (never a query-string regex), preserving whole-bus and
   unpacked-array behavior. Do not change whole-target boundary behavior;
   outer bridge metadata and whole-bus chain cases remain explicit residuals.
4. **Regression matrix.** `sim/tests/unit/test_p215_4b_residuals.py` now has
   20 tests covering every matrix row, including positive controls (real
   conflicts stay possible, true claims stay verified), fanout/drivers parity,
   multi-source IR, unknown function/operator mapping, explicit bit children, array
   elements, packed-multidim bracket IDs, and negative controls. Pre-fix reconstruction:
   15 failed / 5 passed (the 5 are intentional positive/boundary controls).

## Scope boundaries (explicit residuals, not verified)

- Concatenation literal/signal precision and exact claims (L1/L2, all-literal
  concat): requires producer concat endpoint/segment plan, destination/source
  bit nodes, literal CONST nodes, and graph/cache/golden changes. Owner:
  P215.4 typed-first with P215.3.2e.
- Outer bridge `top.y[4]`/`top.y[7]` semantic conflict/count metadata:
  synthetic bridge nodes lack width/parent/bit metadata and bridge edges lack
  typed endpoints. Do not dedup A2 alias IDs; nested `u_sub.y[0]` conflict is
  handled only as a typed local case. Owner: P215.4.
- Whole-bus slice override exposure (`u`/`w` whole target): needs a target
  level driver-fact resolver; P215.4b narrows C-242/claim wording and records
  the boundary; owner P215.4.
- Depth-1 missing-bit fallback (`[]` vs recursive parent fallback), whole-bus
  chain values (`wire_ext`), and explicit-slice extension (`b=a[3:0]`): broad
  pre-existing boundaries, kept as residual guards.
- Unknown packed-member function/operator layouts: conservative parent drivers
  remain, query precision and claims are `unknown` for one-level packed members;
  an explicit bit child does not inherit the parent source into its driver list
  but its precision/claims are marked unknown. Nested packed-member layouts
  (`p.i.a[0]`) and known-mapping bit-child parent projection are pre-existing
  residual behavior, explicitly owned by the typed-member-layout work
  (P215.3.2e/P215.4). Positive typed member layout (`p.b` literal zero, exact
  `p.a` segment, member stats/claim counts) also remains P215.3.2e/P215.4.
  `p.b[0]` reports the virtual literal driver with `driver_count=0`; this stats
  boundary is pinned and owned by P215.3.2e/P215.4.
- Multi-source IR assignment attribution is fixed in the builder for normal
  source-location-bearing continuous assignments; same-location/elaborated
  identity cases remain part of the existing residual risk note.
- Snapshot payloads written before P215.4b may retain target-wide IR metadata;
  cache 5.13 does not invalidate snapshot v1 (SNAPSHOT_VERSION stays 1.0).
  Re-save snapshots in P215.4b or wait for P215.5 snapshot v2/validation; do not
  use old snapshots as evidence for IR-sensitive claims.
- `query_precision`/`_BIT_SUFFIX_RE` still treats bracketed packed-multidimensional
  and generate-scope IDs as bit-like; the semantic conflict gate inherits that
  pre-existing boundary. It is registered for P215.4/P215.3.2e layout hardening
  and is not claimed as fully semantic here.

## Evidence and tests

## Implementation evidence

Applied shared mechanisms:

1. `attach_expression_ir` attaches each assignment's IR only to edges whose
   source location matches that assignment (multi-source edge attribution is
   builder-owned); `ExprBitMapper` validates single-source edge provenance as a
   defense. This fixes missing `b[0]`/`w[3]`/cast/multi-source/ternary
   assignments and the fanout path. The IR metadata semantics change is covered
   by cache 5.13 / graph semantics 70.
2. `packed_member_source_participates` checks a parent source across the whole
   member range via the shared per-bit mapper; traversal, parent candidates and
   `driver_stats` use the same decision. Known nonparticipation blocks;
   unknown function/operator mapping (one-level packed member) retains
   conservative drivers and propagates `precision=unknown` and claim `unknown`;
   source hierarchy (whole struct `p1`
   → member `p1.other`) is followed without name heuristics.
3. `driver_conflict_facts` selects nearest-hop target facts (gated by semantic
   `precision == "bit"`) and dedups identical fact keys; whole-bus and
   array-element targets retain their existing conflict behavior. Final driver
   IDs are deduped without changing ordering.
4. Packed-member bit queries preserve the bit context through
   `_packed_parent_step`; unknown mapping keeps conservative parent drivers but
   propagates `precision=unknown` and claim `unknown` (no false verified or
   contradicted verdict). `p.b[0]` literal-virtual stats (`driver_count=0`) are
   pinned as an explicit typed-member residual.

Independent round-1 review (`p215-4b-reviewer`) found P1 multi-source
target-wide IR, P1 unknown-mapping false verify, and four P2 documentation/test
issues. The report is archived at
`docs/validation/reviews/2026-12-15_p215_4b_review1.md` (sha256 e9192481…).
Round-2 re-review found two P1s: unknown mapping collapsed to definite absence
(falsely `contradicted`/dropped true driver) and a `_rel_bit` regression for
multi-bit bracket-ID nodes; report archived at
`docs/validation/reviews/2026-12-15_p215_4b_review2.md` (sha256 27dca96f…).
Round-5 re-review returned **READY WITH CAVEATS — P0=0, P1=0, P2=2** (test-count
doc and nested/known bit-child layout scope), report archived at
`docs/validation/reviews/2026-12-15_p215_4b_review5.md` (sha256 dbd0a436…).
Both P2 items were corrected: the test count is 20, and nested packed-member
layouts plus known-mapping bit-child parent projection are explicitly under the
typed-member-layout residual (P215.3.2e/P215.4). The final frozen full gate and
addendum remain.

Round-3 re-review found unsupported-operator whole-member layouts still
false-verifying; report archived at
`docs/validation/reviews/2026-12-15_p215_4b_review3.md` (sha256 265f7b94…).
That P1 was fixed for whole members. Round-4 re-review then found an existing
bit child (`p.a[0]=y`) bypassing the unknown-parent guard (false
`contradicted` possible for a true shift-derived parent, plus doc cleanup);
report archived at
`docs/validation/reviews/2026-12-15_p215_4b_review4.md` (sha256 959383e8…).
The current revision resolves the enclosing packed-member ancestor for bit
roots, propagates `precision=unknown`/claim `unknown` to explicit bit children,
retains conservative whole-member parent drivers, and cleans the docs.
Re-review and final gate remain required.

Verification so far:

```text
P215.4b regressions            20 tests (single/multi-source IR, ternary,
                                fanout/drivers, casts, struct participation,
                                unknown function/operator mapping, explicit
                                bit children, array elements, packed-multidim
                                bracket IDs, member stats, chain/real conflict,
                                local/outer bridge, whole override, depth-1)
P215.4a suite                 25 tests; residual expectations updated for
                                struct parent-lift and bit-chain conflict
pre-fix reconstruction         15 failed / 5 passed for the 20 new tests
targeted trace/struct/IR set  235 tests passed at the last run
full gate                      4078 cases / 126 deselected / 35 subtests, exit 0
                                (/tmp/gate_p215_4b_v1.log sha256 3b3813d9…)
scanner                       2742 findings / 10 allowed / 0 new
final tree                    29 changed files (incl. reviews 1-5 and final addendum);
                              pre-addendum review tree 28 files
C-242                         narrowed to scoped; whole-target override
                                exposure is P215.4, not claimed here
C-243                         remains verified
C-244                         P215.4b verified (20 tests; gate 4078/0)
```

Final full gate passed on the frozen code/test tree; final addendum returned
SAFE TO COMMIT (P0=0/P1=0; only an administrative pre-addendum file-count record
required correction). All P0/P1 findings are closed; concat producer nodes,
outer bridge metadata, whole-target override, depth-1 missing-bit fallback,
positive/nested/known bit-child typed member layouts, snapshot-v1 IR under
P215.5 and packed-multidim precision remain the explicitly registered residuals.
Ready to commit.

## P215.3.3b subsequent contract note (2026-12-16)

P215.3.3b adds the DriverRef width/signed-None query guard. The multi-reference
concat in `test_struct_member_parent_lift_uses_range_participation` produces a
width/signed-None `DriverRef` for `top.x`, so its `top.p.a <- top.x` and
`top.p.b <- top.x` claims now return explicit `unknown` instead of
`verified`/`contradicted`; the fanin and parent-participation rows remain. The
other 19 P215.4b tests are unchanged. Per-reference layout for multi-ref
expressions is P215.3.2e. This supersedes only the two claim-status expectations
in this historical document; C-244 remains the historical gate claim and C-246
records the current explicit-unknown contract.
