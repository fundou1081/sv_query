# P215.4c independent design re-review (round 2)

```text
Reviewer / session: p215-4c-review-free (opencode worker, read-only), model
                    opencode/deepseek-v4.1-flash-free (DeepSeek V4.1 Flash 1214 Free)
Target HEAD:        14c882ccef2e6ca24e9fccc0d6b0ef955331dfc4
Design card:        docs/dev/P215_4C_TYPED_FIRST_QUERY.md @ 14c882cc (r2, 1331 lines)
Prior review:       /tmp/p215_4c_design_review.md (d7b5a704, NOT READY P0=0/P1=5/P2=6)
Review class:       design (pre-implementation, read-only, round 2)
Reviewer verdict:   not ready   (P0=0, P1=1, P2=7)
No full canonical run. No repository file edited; report written only to
/tmp/p215_4c_design_rereview_free.md.
```

## Acceptance criteria restated before review

1. Close r1 P1-1..P1-5 in the design (concrete shared result API + projection per
   consumer; exact vs conservative driver representation + UNKNOWN absorption;
   `trace_profile._bit_meta` id heuristic; legacy snapshot guard
   predicates/reasons/projections; metadata precedence for missing layout,
   unknown width, scalar, `(1,0)`), including `verify_driver/verify_bit/verify_path`
   consulting UNKNOWN before membership/edge/reachability and claim-type fixtures.
2. Dispose r1 P2-1..P2-6 (query_unknown JSON contract, `--bits` shapes,
   `resolve_signal` consumers, inventory gaps, Rule Card determinism, test plan).
3. Confirm the P215.4c/P215.4d split is acceptable and that P215.4c can start
   implementation only after P0/P1 are closed.
4. Do not edit repo files; no full canonical; report only to
   `/tmp/p215_4c_design_rereview_free.md`.

## Executive summary

r2 is a large, concrete improvement. It introduces `QueryOutcome`/`QueryUnknown`/
`TargetOutcome` (§3.2), a per-surface projection table (§3.6), concrete `--bits`/
paths/dataflow/impact unknown shapes (§3.7), explicit numeric stats/conflict
semantics, a closed 21-kind reason enum with merge rank, a per-flag legacy
snapshot predicate table (§3.5), a full `_bit_meta`/profile disposition (§4.2),
a metadata-precedence table (§3.3), and an expanded test plan (§9). The r1
P1-1, P1-2, P1-3, P1-4 design gaps are closed, and all six r1 P2s have explicit
dispositions. PLAN rev46 (r46) adds `P215.4d [前置: P215.4c]` and keeps P215.4
open; `./svq-plan check` passes.

It is **not ready** because the r1 P1-5 resolution (§3.3 step 3c + P-1 + C6 + N-5)
classifies **every unmarked `(1,0)` node in a fresh graph** as
`unknown_layout`. Empirically, a genuine 2-bit declaration `logic [1:0] q`
(and `output logic [1:0]`, `logic [1:0] fsm_state`) is stored by the current
builder as `width=(1,0), extra={}` with no legacy flag. Following the card
literally turns those exact rows into UNKNOWN (drivers `[]`, precision unknown,
claims unknown) — a broad false-unknown regression contradicting P4, C4/C6,
§3.4 row 10 and F-TYPED-EXACT-CONTROLS. The same 3c branch has a second
ambiguity ("known width > 1 ... if parent/bit_range metadata present; if
metadata incomplete/ambiguous -> unknown_layout") that, read literally, marks
plain `logic [3:0] a` (`width=(3,0), parent=None, bit_range=None`) unknown as
well. Both are design-table fixes (no graph change), but they must be fixed in
the card before implementation; otherwise the implementer hits failing exact
controls and is pushed toward a call-site patch.

## Closure status of r1 P1s

| r1 P1 | r2 location | Status |
|---|---|---|
| P1-1 shared result API + projections + verify_* unknown-first + claim-type fixtures | §3.2 (QueryOutcome/QueryUnknown/TargetOutcome, outcome APIs, no `last_*`), §3.6 all surfaces incl. GraphSession/profile/driver_stats/consistency/evidence/verify_claim/--bits, §3.4 rule + I11 + §4.6, §7 F-UNKNOWN-CLAIM-NEG (driver+bit+path), F-MISSING-BIT/F-EXACT-EMPTY/F-PROFILE-PARITY | **closed** |
| P1-2 exact vs conservative + UNKNOWN absorption + numeric stats/conflict | §3.2 "exact graph nodes only; conservative coarse deps only in QueryUnknown.dependencies"; §3.4 row 5 (mixed exact-local + unknown-transitive), numeric semantics block (driver_count/multi_driver/conditional_drivers/conflict/analysis/driver_stats); F-LEGACY/F-CONCAT/F-PACKEDMD/F-STATS reconciled; N-8 | **closed** (one P2 wording residue below) |
| P1-3 `_bit_meta` suffix heuristic + profile packed-multidim bit identity | §4.2 row `trace_profile.py:75-114` + `:435` + `:466-467`; §3.6 profile row (semantic metadata only, bit null/kind element, unknown success row, exact counts); F-PACKEDMD-PRECISION internal+output-port; F-PROFILE-PARITY; N-17 | **closed** |
| P1-4 legacy snapshot predicate/reason/projection | §3.5 per-flag table with exact `legacy_snapshot_*` tokens and precedence; §3.3 rank 1-5; §3.6 projection; F-LEGACY-SNAPSHOT-UNKNOWN per flag; N-7 | **closed** |
| P1-5 metadata precedence incl. missing layout, unknown width, scalar, `(1,0)` | §3.3 precedence 1-4; scalar `(0,0)` parent-None; width `None` -> `unknown_layout` w/ direct edge; query-input taxonomy; output-port fixture | **NOT closed** — `(1,0)` and `width > 1` clauses produce false unknown on fresh exact buses (see P1-1 below) |

## Findings

### P1-1: §3.3 step 3c marks genuine fresh `[1:0]` declarations (unmarked `(1,0)`) as `unknown_layout`; the `width > 1` clause is also unsafe as written

- **Locations**:
  - Card: `docs/dev/P215_4C_TYPED_FIRST_QUERY.md:384-411` (§3.3 step 3),
    `:345` (`unknown_layout` row), `:434` (decision row 7),
    `:452-454` (P-1), `:1130` (C6), `:955` (N-5), `:805/:811` (card itself
    defers `(1,0)` provenance cleanup to P215.6).
  - Code: `src/sv_query/trace/core/semantic/layout_resolver.py:335-345`
    (`has_authoritative_layout` is true only for `layout_source` in
    `{semantic, unknown}`); `src/sv_query/trace/core/extractors/
    net_decl_extractor.py:199-216` (`_ensure_net_node` writes declaration width
    with no `layout_source` marker); `src/sv_query/trace/core/graph_builder.py:47-51`
    (`_backfill_array_element_width` treats `(1,0)` as placeholder);
    `src/sv_query/trace/core/extractors/always_extractor.py:440-443` and
    `bit_select_handler.py:497` (placeholder `(1,0)` with the same shape).
- **Observed (read-only probes, fresh graphs, no legacy flags)**:
  - `module top(input logic [3:0] a, output logic [1:0] q); assign q=a[1:0]; endmodule`
    -> node `top.q width=(1, 0) kind=PORT_OUT parent=None extra={}`.
  - `logic [1:0] q` -> `top.q width=(1, 0) extra={}`; `output logic [1:0] sel`
    -> `width=(1, 0) extra={}`; `logic [1:0] fsm_state` in `always_ff` ->
    `top.fsm_state width=(1, 0) extra={}`. All five legacy flags are `False`.
  - Current exact behavior on that fresh graph:
    - `trace fanin top.fsm_state` -> `resolution=exact, precision=bus,
      coarse_fallback=false, driver_count=1, driver_conflict=none,
      drivers=[top.d]`.
    - `verify claim driver top.fsm_state <- top.d` -> `status=verified`.
    - `trace fanin top.q` (`assign q=a[1:0]`) -> `resolution=exact,
      precision=bus, driver_count=1, driver_conflict=none,
      drivers=[top.a[1:0]]` (with `top.a[1:0]` carrying
      `layout_source=semantic, ref_select=range`).
  - Under r2 as written, 3c "width==(1,0) -> UNKNOWN unknown_layout" (and P-1
    "width None/unmarked (1,0)/missing metadata -> UNKNOWN", C6 "unmarked
    (1,0) -> unknown_layout", N-5) converts every row above to precision
    unknown, drivers `[]`, claims unknown.
  - Literal reading of the next 3c bullet ("width tuple known >1 from
    extractor metadata with no marker -> conservative bus/element if
    parent/bit_range metadata present; if metadata incomplete/ambiguous ->
    unknown_layout"): a plain `logic [3:0] a` node has `width=(3,0),
    parent=None, bit_range=None, extra={}` (probe) — no parent/bit_range
    metadata — so it could also be classified `unknown_layout`.
- **Why this is P1**: it is a false-unknown regression on the most common
  shapes (2-bit FSM state, 2-bit regs, 2-bit ports, `[1:0]` slices of
  parameters), directly violating the card's P4 ("no false unknown") and
  C4/R2 (exact controls unchanged). The card cannot distinguish declaration
  `(1,0)` from placeholder `(1,0)` in P215.4c: no node field carries width
  provenance, `has_authoritative_layout` is false for both, and the card
  explicitly defers `(1,0)` provenance cleanup to P215.6/cleanup (lines 805,
  811). §9's adaptation list also contains no `[1:0]` exact-control change,
  showing this blast radius was not intended.
- **Required design action** (small table fix, no graph change):
  1. Replace "unmarked `(1,0)` -> unknown_layout" with the actual placeholder
     predicate: unknown only when the node is in a placeholder context
     (`parent is not None`, `array_element`, `ref_select` present,
     `layout_source == "unknown"`, or a legacy flag is set); a fresh top-level
     `(1,0)` declaration node with none of those is a known 2-bit bus.
  2. Rewrite the `width > 1, no marker` bullet to say explicitly: unmarked
     known numeric width with `parent is None` and no array metadata is a
     known whole bus; `parent`/`bit_range`/`array_element` only classify the
     element/slice subtype, they are not required for whole-bus exactness.
  3. Add the `[1:0]` exact control to F-TYPED-EXACT-CONTROLS and the §3.3 unit
     row table: `logic [1:0] q; assign q=a[1:0]` -> whole `top.q` exact bus,
     `driver_count=1`, claim `top.q <- top.a[1:0]` verified; `output logic
     [1:0]` port variant exact bus; `logic [1:0] fsm_state` always_ff exact.
  4. If the owner instead wants fail-closed on every `(1,0)`, that requires a
     declaration-provenance marker (graph metadata/cache change) — that is
     P215.4d/P215.5, not P215.4c; do not leave both readings in the card.

### P2-1: `resolution` value for "node exists but outcome is UNKNOWN" differs between surfaces

- **Locations**: §3.6 trace/profile/GraphSession rows vs §3.7 `--bits`
  (`docs/dev/P215_4C_TYPED_FIRST_QUERY.md:538-548, 564-567`); matrix
  F-PACKEDMD-PRECISION (`:932`, "output-port width None: resolution exact +
  precision unknown") and F-LEGACY-SNAPSHOT-UNKNOWN (`:935`, "resolution
  exact/relative (node exists)").
- **Observed**: `--bits` maps a width-None/legacy existing node to
  `kind=unresolved_layout, resolved=null`, while trace/profile/session return
  `resolution=exact|relative` together with `precision=unknown` and
  `query_unknown`. Both can be defended (identity vs. query state), but tests
  will assert one value and agents may treat `resolution=exact` as exact.
- **Required**: state the rule once in §3.2/§3.6 ("existing node identity keeps
  `exact`/`relative`; `precision=unknown` + `query_unknown` carries the
  UNKNOWN; `--bits` uses `kind=...`" or switch all surfaces to a single
  `unresolved_layout` status) and align F-PACKEDMD-PRECISION /
  F-LEGACY-SNAPSHOT-UNKNOWN / F-PROFILE-PARITY.

### P2-2: exact-row `coarse_fallback` wording contradicts exact-only drivers

- **Location**: §3.4 numeric block `docs/dev/P215_4C_TYPED_FIRST_QUERY.md:505-508`
  ("coarse_fallback remains true only when an exact bit query includes coarse
  bus/constant nodes").
- **Issue**: §3.2/:§3.4/I11/F11 state conservative/coarse dependencies never
  enter drivers/loads on any row; §3.4 row 6 is UNKNOWN with
  `coarse_fallback=false`. It is unclear when an exact row could still be
  `coarse_fallback=true`.
- **Required**: define exact-row `coarse_fallback` precisely (either always
  false, or true only when an exact list contains a graph node whose
  `semantic_node_precision` is `bus`/`constant` for a bit target) and mirror
  it in §3.6.

### P2-3: closed-kind enum vs existing claim `unknown_kind` tokens

- **Locations**: §3.2 "closed enum" (`:235, 301-329, 332-356`), decision row 15
  (`:442`, `unknown_kind unresolved_endpoint`), §3.6 verify row (`:544`,
  `machine={"status":"unknown","unknown_kind":...}`).
- **Issue**: table has 21 kinds; `unresolved_endpoint` (and existing
  `unverifiable` in `verification.py`) are outside it. State whether claim
  `machine.unknown_kind` is the 21-kind value or may carry those legacy tokens,
  and how it relates to `machine.query_unknown.kind` when both exist.

### P2-4: consistency reciprocity per-node UNKNOWN not specified

- **Locations**: card §3.6 consistency row (`:543`), F-CONSISTENCY-UNKNOWN
  (`:948`); code `src/sv_query/trace/core/query/consistency.py:93-147`
  (`_fanin/_fanout` build sets from `trace_fanin/trace_fanout(depth=1)` for
  every visited node and emit `fanout_not_reciprocal`/reciprocity violations).
- **Issue**: after deletion the list APIs return exact-only subsets; a
  visited node with an UNKNOWN outcome would silently yield an incomplete
  `_fanin/_fanout` set and could fabricate a reciprocity violation. The card
  only defines the queried-signal/legacy-snapshot status.
- **Required**: add rule "any node visited by reciprocity whose outcome is
  UNKNOWN -> check status unknown (or excluded with explicit count), no
  violation derived from an UNKNOWN set", and a fixture node case.

### P2-5: consumer inventory still omits `trace/core/query/covergroup.py`; `--bits` kind vocabulary not aligned

- **Locations**: §8 (`:974-1035`), §4.2 (`:680-683`), §3.7 (`:558-563`);
  code `src/sv_query/trace/core/query/covergroup.py:180`
  (`info.drivers.extend(r.id for r in self._tr.trace_fanin(sid))`).
- **Issue**: `covergroup.py` is an in-repo `trace_fanin` consumer not listed or
  disposed; with exact-only lists its `SamplingInfo.drivers` silently drops
  conservative dependencies. Also §3.7 uses `array_element_unknown` for
  `--bits` while `TargetOutcome` distinguishes `packed_element_missing` /
  `array_element_missing` / `unresolved_layout`.
- **Required**: add a `covergroup.py` row (exact-only + informational, or
  outcome unknown field) and align the `normalize_endpoint.kind` names with the
  resolution taxonomy (or document the mapping).

### P2-6: §3.3 3b should name `layout_source == "unknown"` explicitly

- **Locations**: card `:387-390`; code `layout_resolver.py:335-345`
  (`LAYOUT_SOURCE_SEMANTIC` and `LAYOUT_SOURCE_UNKNOWN` are both
  authoritative; `LAYOUT_SOURCE_UNKNOWN` is written when an element/select
  layout is explicitly unknown).
- **Issue**: 3b lists only `layout_source=="semantic"` / `layout_ref` /
  `ref_select`; a node with `layout_source=="unknown"` and a non-None leftover
  width would fall to 3c. State that `layout_source=="unknown"` is
  authoritative `unknown_layout` (`unresolved_layout`) and never widened.

### P2-7: minor doc/schema nits

- §3.2 line 235 says "closed enum, §3.3 reason table"; the table is in §3.2
  (lines 332-356).
- §9 lists `test_capabilities_bit_precision.py`; actual path is
  `sim/tests/unit/test_capabilities_bit_precision.py` (other §9 names resolve,
  verified below).
- §3.7 paths merges `one` (`found`, `hop_count`, `path`) and `all` (`count`,
  `all_paths`) fields into one shape; say the unknown values per mode.
- §3.7 impact references `requested_range`, which is not in the current
  `impact_signal` registry schema (`cli/_registry.py:894-910`); include the
  registry delta (`query_unknown`, `requested_range`, nullable
  `resolved_signal`, resolution enum).

## Disposition check of r1 P2s

| r1 P2 | r2 disposition | Assessed |
|---|---|---|
| P2-1 query_unknown JSON contract / goldens / capabilities | D1 + §11 + §3.4 numeric block + §9 (test_json_contract optional-field update, `test_capabilities_bit_precision`, `test_p197_25_capabilities_marker`, golden no-delta) | **addressed** |
| P2-2 `--bits`/impact/paths/dataflow shape | §3.7 concrete shapes, exit 0, `found:null`/`is_reachable:null`, F-BITS-ARGS command-level; registry/help update | **addressed** (nits in P2-5/P2-7) |
| P2-3 resolve_signal consumers | §3.3 taxonomy + §3.5 evidence row + §4.2 rows for trace_evidence/locate graph/covergroups/constraints/frontier + §8; F-ARRAY-MISSING | **addressed** (except `query/covergroup.py` trace_fanin, P2-5) |
| P2-4 inventory gaps (dynamic regex, bit hints, consistency, `_confidence`, secondary APIs) | §4.5 rows `_DYNAMIC_INDEX_RE` registered fallback, bit-hints semantic gating, `_is_bit_like`/`_bit_identity`, `_confidence` outcome rule, `trace_detailed`/chains `query_unknown`; fixtures F-DYNAMIC-REGEX/F-BIT-HINT-ELEMENT/F-CONFIDENCE-UNKNOWN/F-TRACE-DETAILED-UNKNOWN | **addressed** |
| P2-5 Rule Card determinism + §5 reconciliation | §3.4 Basis+Fixtures columns; closed 21-kind enum + rank order + legacy-vs-unsupported distinction; §5 lists 3.3a/b/c/d residuals incl. 3.3b `DriverRef` -> P215.4d | **addressed** |
| P2-6 test plan adaptation | §9 new-file list, all 12 "NEW LIST FROM P2-6" entries, prior list, golden/contract expectations | **addressed** |

## What is correct (avoid false positives)

- `unified_tracer.py:1289-1334`, `signal.py:14-29,49-59,97,213,289,440`,
  `load.py:84-103` match the described API surface: outcome wrappers over
  existing `trace_fanin/trace_fanout/trace_fanin_detailed/trace_detailed`,
  `SignalChain`/`DriverChain`/`LoadChain` fields and `_confidence` heuristic
  are where the card says.
- `verification.py:421-499,581-626` confirms the r1 hole: `verify_driver`
  uses `did in drivers` from `trace_fanin`, `_reachable_path` maps no-path to
  `contradicted`, `verify_bit` maps missing edge to `contradicted`; the card's
  rule (§3.6, I11, §4.6 rows at `:761-763`, F-UNKNOWN-CLAIM-NEG) closes it.
- `trace_profile.py:75-114` is exactly the `_bit_meta` suffix heuristic
  (`re.search(r"\[([^\]]+)\]$", source_id)` -> select/kind/offset), `:435`
  calls it, `:466-467` uses raw `len(trace_fanin/trace_fanout)`; §4.2 row and
  §3.6 profile row cover both.
- `verification.py:85-190` legacy guards and `graph/models.py:40-56,470-486`
  conflicting flags match §3.5 family names; existing
  `_legacy_element_claim_unknown` docstring itself notes `(1,0)` is the legacy
  element placeholder (supports the narrowed predicate in P1-1).
- `cli/_registry.py:831-875,894-910` confirms `dataflow_result.is_reachable`
  is already `boolean|null` with `search_status` `complete|truncated|unknown`,
  so the §3.7 dataflow shape extends an existing tri-state; `paths_modes.one.
  found` is `boolean` and `impact_signal.resolution` enumerates
  `bit_base_fallback` — both need the registry deltas the card lists.
- `sim/tests/cli/test_json_contract.py:59-67` asserts `set(sig) ==
  allowed_signal`; the card's "optional query_unknown + update optional-field
  set equality" is the right adaptation and preserves exact rows.
- No `bit_base_fallback` string in `sim/tests/golden/` (grep), so the rename
  `bit_base_fallback -> bit_unknown` does not itself create a golden delta;
  `query_unknown` conditional on new kinds keeps the dynamic golden row
  byte-identical as required by F-DYNAMIC-REGEX/N-13/N-16.
- `resolve_signal` callers enumerated in §4.2/§8 exist at the cited sites:
  `constraints.py:67,167`, `covergroups.py:214`, `locate/graph.py:184`,
  `frontier.py:25`, `trace_evidence.py:294`, `session_ops.py:54-69`.
- Split: PLAN rev46 adds `P215.4d ... [前置: P215.4c] [复核: r46]` and keeps
  P215.4 `<进行中>`; `./svq-plan check` -> `PLAN.md check: PASS`. The split is
  acceptable: P215.4c is query-fallback deletion + explicit-unknown contract,
  P215.4d owns producer/target-fact exactness, P215.5 owns snapshot v2/golden.
  No cache/graph/snapshot version bump is justified for P215.4c.
- The r2 design fixes all five r1 P1s except the `(1,0)`/width-`>1` branch of
  P1-5. Everything else in the r1 finding list is addressed concretely rather
  than nominally.

## Commands / results (read-only; no full canonical)

```text
git rev-parse HEAD
  14c882ccef2e6ca24e9fccc0d6b0ef955331dfc4
git status --porcelain
   M AGENTS.md   (pre-existing worker-harness modification; reviewer made no repo edits)
git show --stat --oneline 14c882cc
  docs(p215): revise 4c design and add 4d leaf (PLAN/CURRENT_TODO/INDEX/card)
./svq-plan check
  PLAN.md check: PASS

Python API probes (clean env, PYTHONPATH=$PWD/src, no repo writes):
  UnifiedTracer(sources=..., inject_timescale=True).build_graph(use_cache=False)
  - logic [1:0] q                 -> top.q        width=(1, 0) kind=SIGNAL   parent=None extra={}
  - output logic [1:0] sel        -> top.sel      width=(1, 0) kind=PORT_OUT parent=None extra={}
  - logic [1:0] fsm_state (always_ff) -> top.fsm_state width=(1, 0) kind=SIGNAL parent=None extra={}
  - logic s (1-bit)               -> top.s        width=(0, 0) extra={}
  - logic [3:0] a                 -> top.a        width=(3, 0) extra={}
  - logic [1:0] mem4 [0:3]        -> top.mem4[0]  width=(1, 0) extra={'array_element': True}
  - top.a[1:0] slice              -> width=(1, 0) extra={'layout_source':'semantic','layout_ref':'top.a[1:0]','ref_select':'range'}
  - graph flags: legacy_port/element/expression/procedural/typed_applicability all False

CLI probes (fresh temp SV in /tmp/p215probe, --json, --no-cache where supported):
  trace fanin top.q  (logic [1:0] q; assign q=a[1:0])
    resolution=exact precision=bus coarse_fallback=false bit_fallback=false
    driver_count=1 driver_conflict=none drivers=[top.a[1:0]]
  trace fanin top.fsm_state (logic [1:0] fsm_state; always_ff <= d)
    resolution=exact precision=bus coarse_fallback=false driver_count=1
    driver_conflict=none drivers=[top.d]
  verify claim {"type":"driver","signal":"top.fsm_state","driver":"top.d"}
    status=verified reason=""

Static inspection:
  layout_resolver.py:335-345 has_authoritative_layout (semantic|unknown only)
  net_decl_extractor.py:199-216 declaration width written without marker
  graph_builder.py:47-51 (1,0) treated as placeholder/backfill
  verification.py:85-190,421-499,581-626 guard and verify_* logic
  trace_profile.py:75-114,435,466-467 _bit_meta + raw counts
  consistency.py:93-147 reciprocity fanin/fanout via list APIs
  query/covergroup.py:180 trace_fanin consumer omitted from inventory
  cli/_registry.py:831-875,894-910 paths/dataflow/impact schemas
  sim/tests/cli/test_json_contract.py:59-67 exact field-set equality
  grep bit_base_fallback sim/tests/golden/ -> no matches
  all §9 "NEW LIST" test files exist (test_capabilities_bit_precision.py is
    under sim/tests/unit/, not cli/)
No full canonical / GPGPU run (deferred to P215.6).
```

## Implementation gate

Implementation must **not start** yet. One P1 is open:

```text
- P1-1 §3.3 3c: fresh unmarked (1,0) declarations (logic [1:0], output logic
  [1:0], 2-bit always_ff state) must stay exact 2-bit buses; only placeholder
  context (parent/array_element/ref_select/layout_source=unknown/legacy flag)
  is unknown_layout. Also state that unmarked known width > 1 with parent None
  is a known whole bus, and add the [1:0] + [3:0] exact controls to §3.3/F-
  TYPED-EXACT-CONTROLS/N-5.
```

Blocking (P1) closed -> re-review can be a delta review of §3.3 + fixtures; no
need to re-litigate P1-1..P1-4, P2 dispositions, or the split. P2-1..P2-7 are
table/doc clarifications that can be folded into the same r3 edit; each
should be reflected in the decision table or projection table so the
implementer has one deterministic answer.

After implementation: Step 1-8 gates in §6.2 + targeted/affected tests + static
gates; full canonical/GPGPU stays deferred to P215.6; WIP and frozen-tree
closure reviews remain independent; no P0/P1 open at closure; P215.4 parent
and P215.6 stay open until P215.4d/P215.5 are closed.

## Open questions / unable to determine from design only

- Product/owner choice for §3.3 3c: narrow `(1,0)` to placeholder context
  (recommended, implementable in P215.4c) vs. strict fail-closed on all
  unmarked `(1,0)` (requires declaration provenance metadata in P215.4d/P215.5
  and would make every fresh `[1:0]` signal unknown in P215.4c).
- Whether claim `machine.unknown_kind` should carry only the 21-kind enum or
  also the existing `unresolved_endpoint`/`unverifiable` tokens.
- Whether `paths`/`dataflow`/`impact` unknown rows (`found:null`,
  `is_reachable:null`, `resolved_signal:null`) are accepted as public schema
  changes by the owner (card Q3); the design provides concrete shapes but the
  schema type docs still need confirmation.
- Whether `SamplingInfo.drivers` in `query/covergroup.py` may remain
  exact-only/informational or needs an explicit unknown field.
