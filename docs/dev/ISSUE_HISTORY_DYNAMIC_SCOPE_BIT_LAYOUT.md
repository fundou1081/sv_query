# Issue history: dynamic provenance, generate scoping, and bit layout

Scope: from P208.1 (2026-12-07) through P212.4 (2026-12-11).
This is the complete change record for the issue that started as GPGPU
dynamic-provenance false positives and ended as a typed edge/bit-layout
migration.

## 1. Original symptom

GPGPU completion counters (`l1i/l2 ev_bypass`) were reported as `bus` even
though their value depended on a runtime index. The first fixes addressed
width (P208.1), then procedural loop variables (P208.2b), then the
data-vs-control split (P208.2c). Each fix exposed the next consumer of the
same scoping/name logic.

## 2. Phase summary

| Phase | Commits | What changed | Verification |
|---|---|---|---|
| P208.1 scalar select | `6a990e7c`, `bcfd9d50`, `24cad1f8` | packed element-select scalar width; semantic element width | PASS WITH CAVEATS (`bcfd9d50`) |
| P208.2 diagnosis | `331d0af5`, `22f2bd7a`, `857fe991`, `1de5b733`, `f8d6e30a` | GPGPU dynamic diagnosis, loop-var design, plan IDs | docs/spike |
| P208.2b loop vars | `6ef14500`, `63697614`, `7575d3d2`, `7f02440a` | exclude procedural loop vars; preserve shadowed/runtime starts | PASS WITH CAVEATS (`7575d3d2`) |
| P208.2c data/control | `accf8a4e` … `61311895` | split `dynamic_index`/`dynamic_control`; value-select/update-gate; constants/cases/chains; compound else | final PASS (`61311895`) |
| P208.2c hardening | `5a87977f` | De Morgan provenance, compact control marker | later release review FAIL at `c94` |
| P208.2c release rework | `79054d03`, `34354650` | reverse OR guard; reset constant else | FAIL then PASS |
| P208.3 recovery | `625fb080`, `506112cf`, `69c87183` | concrete `E_SIGNAL_NOT_FOUND` recovery | PASS WITH CAVEATS (`506112cf`) |
| P208.4 corpus | `c28c09dc` | pinned GPGPU corpus runner | tooling |
| 0.3.17 release | `c94b4041` … `796808ea` | freeze/review/tag/publish | final PASS `2f7f2409` |
| P210 opensource | `00cfcff2` … `b7b2617f` | 126 deferred setup/triage, 120→121 pass | 5 external skips |
| P210.4 scoping | `80ec8e47`, `f0e48972` | generate-block ternary scope, call/condition ctx | PASS WITH CAVEATS (`f0e48972`) |
| P211 resolver | `41212f03` … `64aa0894`, `f59ae646`, `7d00d4f1` | canonical naming core, semantic-AST ResolvedExpr | contracts |
| P211.4a/b | `5f392775`, `cc3c1285` | display-vs-canonical condition, parity metadata | contracts |
| P211.4c | `8eb80928`, `d5d76f92`, `5c574d6f` | dynamic taint; element fanout transparency | query contract |
| P211.4d | `b9ce277d`, `4d29a492`, `40e22d91` | nested select/constant selector, interface member, parity probes | contracts |
| P212 design/contracts | `c8f49338`, `78306f9a`, `80f3ff74`, `326b0d88`, `e4aff49d` | typed RefMeta, ResolvedDriver, BitLayoutPass, bridge flag | 3809 pass / 4 xfail |
| P212.4 decision | `4d62e90c` | shadow graph + BitLayoutPolicy table | design |

## 3. P208.2c commit chain (the core provenance work)

```text
accf8a4e  split dynamic data and control provenance
e3e4daab  value-select vs update-gate classification
035e4839  broaden value select to constants/chains/cases
1cac171a  sequential default/constant/ternary selects
d4a97512  unconditional defaults and constant cases
8b426da7  else-if guard and mixed constant case
a8eee6fa  simplify guarded else-if conditions
61311895  canonical compound else conditions
```

Reviews along the chain:

```text
accf8a4e review  FAIL (2 P1 false-bus, 1 false-unknown)
e3e4daab review  FAIL (new P1 false-bus)
1cac171a review  FAIL
d4a97512 review  FAIL
8b426da7 review  FAIL
a8eee6fa review  FAIL
61311895 review  PASS
```

Then release reviews found more:

```text
c94b4041  FAIL  reverse OR guard
79054d03  FAIL  async-reset constant else
34354650  PASS  reset-constant all-candidates fix
2f7f2409  PASS  preflight HEAD-target parser fix
```

## 4. P211 resolver work

```text
41212f03  anti-patch rule + canonical resolver design
089077fe  P211 phases
64aa0894  scope inventory + 13-row matrix (9 pass/4 xfail)
f59ae646  ScopeContext + naming core
7d00d4f1  semantic-AST ResolvedExpr traversal
5f392775  display condition vs canonical refs
cc3c1285  RefMeta metadata rows
8eb80928  dynamic element edge taints base+dst
d5d76f92  dynamic fanout transparency
5c574d6f  dynamic child discovery by parent
b9ce277d  nested select + constant selector
4d29a492  interface member resolution
```

Contract matrix:

```text
13 rows: 9 pass / 4 xfail at P211.1
19 resolver tests after P212.1
```

## 5. P212 typed layout

```text
78306f9a  RefMeta: width/signed/select/array_element/dynamic
80f3ff74  ResolvedDriver on edge.extra + JSON roundtrip
326b0d88  BitLayoutPass: direct copy/signed/constant/range
e4aff49d  real assign edges carry ResolvedDriver behind flag
40e22d91  parity probes + pass fixes
4d62e90c  shadow graph + BitLayoutPolicy decision
```

Full-gate attempts and outcomes:

```text
first full projector             96 failed
after scope fixes                54 failed
after dynamic/constant fixes     39 failed
after more resolver fixes        22 failed
default typed + coarse policy    99 failed
focused parity-only               0 failed (pass invoked manually)
```

Current public default remains old bit expansion; typed layout is **not**
default. The full gate at that point was 3809 pass / 4 xfail.

## 6. Review artifacts (complete)

P208/P210 review files:

```text
2026-12-07_6a990e7c.md     P208.1            FAIL
2026-12-07_bcfd9d50.md     P208.1 rework     PASS WITH CAVEATS
2026-12-07_6ef14500.md     P208.2b           FAIL
2026-12-07_63697614.md     P208.2b rework    FAIL
2026-12-07_7575d3d2.md     P208.2b rework 2  PASS WITH CAVEATS
2026-12-07_accf8a4e.md     P208.2c           FAIL
2026-12-07_e3e4daab.md     P208.2c rework    FAIL
2026-12-07_035e4839.md     P208.2c rework    FAIL
2026-12-08_1cac171a.md     P208.2c rework    FAIL
2026-12-08_d4a97512.md     P208.2c rework    FAIL
2026-12-08_8b426da7.md     P208.2c rework    FAIL
2026-12-08_a8eee6fa.md     P208.2c rework    FAIL
2026-12-08_61311895.md     P208.2c closure   PASS
2026-12-08_506112cf.md     P208.3            PASS WITH CAVEATS
2026-12-08_c94b4041.md     0.3.17 freeze     FAIL
2026-12-08_79054d03.md     0.3.17 rework     FAIL
2026-12-08_34354650.md     0.3.17 final      PASS WITH CAVEATS
2026-12-08_2f7f2409.md     0.3.17 delta      PASS WITH CAVEATS
2026-12-09_80ec8e47.md     P210.4            FAIL
2026-12-09_f0e48972.md     P210.4 rework     PASS WITH CAVEATS
```

Release context reviews (not P208 issue-specific):

```text
2026-12-07_26b1ef6f.md     0.3.16 frozen-HEAD audit
2026-12-07_b7c86f5b.md     0.3.16 frozen-HEAD audit
2026-12-07_db94df0a.md     0.3.16 frozen-HEAD audit
2026-12-07_e4fb24fe.md     0.3.15 final-HEAD audit
```

P211 resolver and P212 typed layout have **no independent review artifact
yet**. P212.5 is the scheduled review; until then the P212 contracts are
code/test verified, not independently reviewed.

## 7. Validation/design documents

```text
docs/validation/P208_1_SCALAR_BIT_WIDTH_2026-12-07.md
docs/validation/P208_2_DYNAMIC_DIAG_2026-12-07.md
docs/validation/P208_2A_AST_COVERAGE_2026-12-07.md
docs/validation/P208_2B_LOOP_FILTER_2026-12-07.md
docs/validation/P208_2C_DATA_CONTROL_2026-12-07.md
docs/validation/P208_3_SIGNAL_RESOLUTION_2026-12-08.md
docs/validation/P211_1_SCOPE_MATRIX_2026-12-09.md
docs/validation/P211_4_MIGRATION_ATTEMPT_2026-12-09.md
docs/dev/SEMANTIC_SCOPE_RESOLVER.md
docs/dev/TYPED_EDGE_LAYOUT.md
docs/dev/BIT_LAYOUT_MIGRATION.md
```

## 8. Lessons

1. Fixing one extractor path is not fixing the class; call args, conditions,
   always blocks, and branch metadata each had their own traversal.
2. Name resolution and bit layout are different layers; replacing assign
   projection changes both and produces 50–100 mixed failures.
3. Old bit expansion encodes a policy matrix (coarse/bit/signed/load/struct),
   not a single algorithm.
4. Golden refreshes and skip changes cannot be used to make a partial
   migration look complete.
5. The correct next step is shadow old/new graph diff plus an explicit
   BitLayoutPolicy table, one policy row at a time.

## 9. Full commit appendix (P208.1 through P212.4)

```text
6a990e7c fix(P208.1): normalize packed element-select scalar width
bcfd9d50 fix(P208.1): use semantic element width for scalar selects
24cad1f8 docs(P208.1): close P1 after re-audit; record P2 caveats
331d0af5 docs(P208.2): diagnose GPGPU dynamic provenance
22f2bd7a plan(P208.2a): record semantic loop-var fix design and research spike
857fe991 fix(plan): current item format for P208.2a.0
1de5b733 fix(plan): valid P208.2a-d ids and design labels
f8d6e30a docs(P208.2a): record AST coverage spike and proceed to P208.2b
6ef14500 fix(P208.2b): exclude procedural loop vars from dynamic seeds
63697614 fix(P208.2b): preserve shadowed and runtime-bounded loop indexes
7575d3d2 fix(P208.2b): preserve port/net shadowing and runtime loop starts
7f02440a docs(P208.2b): close after PASS WITH CAVEATS
accf8a4e feat(P208.2c): split dynamic data and control provenance
e3e4daab fix(P208.2c): value-select vs update-gate classification
035e4839 fix(P208.2c): broaden value select to constants/chains/cases
1cac171a fix(P208.2c): sequential default/constant/ternary selects
d4a97512 fix(P208.2c): unconditional defaults and constant cases
8b426da7 fix(P208.2c): else-if guard and mixed constant case
a8eee6fa fix(P208.2c): simplify guarded else-if conditions
61311895 fix(P208.2c): canonical compound else conditions
d34c438d docs(P208.2c): close after PASS; record De Morgan P2
625fb080 feat(P208.3): concrete signal-id resolution recovery
506112cf test(P208.3): update scanner baseline count
69c87183 docs(P208.3): close with P2 follow-ups
c28c09dc feat(P208.4): pinned GPGPU corpus runner
5a87977f fix(P208.2c): De Morgan provenance and compact control marker
c94b4041 release: freeze 0.3.17 candidate
79054d03 fix(P208.2c): reverse OR guard provenance for 0.3.17
34354650 fix(P208.2c): reset constant else and release docs
a890107d release: record 0.3.17 final review and CI
deecd984 fix(release): preflight reads HEAD review target
2f7f2409 docs: correct test line count
21691418 release: record 0.3.17 final delta review
796808ea release: mark 0.3.17 published
00cfcff2 docs(P210): record opensource suite triage
c4623793 docs(P210): refine opensource triage evidence
22c8e943 docs(P210.2): prove stale opensource goldens predate 0.3.17
1710ccd6 fix(P210.2): preserve selector call args and refresh goldens
1a89f57d fix(P210.2): backfill dynamic array element widths
b7b2617f fix(P210.2): clear opensource baseline and runner drift
1f6a6a94 docs(P210.1): record generation blockers
892b16c8 docs(P210.1): keep plan item consistent
4bdd1e51 docs(P210.1): record filelist attempt and analyzer finding
80ec8e47 fix(P210.4): scope ternary branch signals in generate blocks
f0e48972 fix(P210.4): close call/condition scoping P1s
fd174e63 docs(P210.4): record PASS WITH CAVEATS and close docs drift
41212f03 docs(P211): mandate canonical scoped-signal resolver
089077fe plan(P211): break root resolver into reviewable phases
64aa0894 test(P211.1): inventory scope paths and add contract matrix
f59ae646 feat(P211.2): add canonical scope naming core
7d00d4f1 feat(P211.3): add semantic-AST ResolvedExpr traversal
68ff87fa docs(P211.4): record failed assign migration, require parity first
5f392775 feat(P211.4a): separate display conditions from canonical refs
f439072b docs(P211.4b): record second failed assign attempt, 39 failures
cc3c1285 feat(P211.4b): add resolver parity metadata rows
71c1382f docs(P211.4b): document dynamic provenance coupling
85ac76cf docs(P211.4b): fix current plan item
8eb80928 feat(P211.4b1): taint base and dst from dynamic element edges
95acd47f plan(P211.4c): valid plan id for assign wiring
6ebb5a78 plan(P211.4d): unique id for always wiring
7292bbda docs(P211.4c): record element-edge query incompatibility
d5d76f92 feat(P211.4c): make dynamic element fanout transparent
5c574d6f fix(P211.4c): discover dynamic element children by parent
b9ce277d fix(P211.4d): resolve nested selects and constant selectors
7fe896cc docs(P211.4d): record 63-failure full-contract blocker
a8908e0b test(P211.4d): add assign contract matrix rows
6ee818c2 docs(P211.4d): correct test line count
fef7a1ad docs(P211.4d): record interface member resolver gap
4d29a492 feat(P211.4d): resolve interface member references
818ee0c1 docs(P211.4d): correct interface test line count
45ef2895 docs(P211.4d): record 54-failure edge projection gap
613719d6 docs(P211.4d): record 22-failure bit/constant projection gap
c8f49338 docs(P212): choose typed edge/layout contract over projector copies
78306f9a feat(P212.1): add typed semantic layout to RefMeta
80f3ff74 feat(P212.2): add ResolvedDriver edge contract and serialization
07fc91d8 docs(P212.2): correct test line count
326b0d88 feat(P212.3): add typed BitLayoutPass
e4aff49d feat(P212.4a): attach typed drivers to real assign edges behind flag
40e22d91 test(P212.4b): add bit-layout parity probes and pass fixes
4d62e90c docs(P212.4): record migration attempts and choose shadow graph + policy table
9748f140 docs: record complete P208.1-P212.4 issue history
```
