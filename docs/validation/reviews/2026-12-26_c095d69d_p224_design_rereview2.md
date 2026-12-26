# P224 design delta re-review r2 (independent, read-only)

- **Reviewer**: DevEco Code — independent read-only design reviewer
- **Session**: `p224-design-rereview2` (this session)
- **Model**: DeepSeek-V4.1-Flash-1214
- **Target HEAD**: `c095d69dc0cfd6a7f9aca817a390049418dfa97f`
  (`docs(p224): revise deferred residual design to r2`); source/test/tool tree is
  unchanged from `fe75ecb0`/`abbcedec` (`git diff fe75ecb0..HEAD -- src sim tools` empty).
- **Prior review**: `/tmp/p224_design_review.md` (target `abbcedec`, NOT READY
  P0=0/P1=5/P2=8/P3=3), archived byte-identical at
  `docs/validation/reviews/2026-12-26_abbcedec_p224_design.md`.
- **Artifact under review**: `docs/dev/P224_DEFERRED_RESIDUALS.md` r2 (1123 lines).
- **PLAN**: rev232 (`PLAN.md:31`; r1 review commit bumped 230→231, r2 commit bumped
  231→232; P224 current, `[复核: r232]`, design r2 note added).
- **Mode**: read-only design delta re-review; no repo edits, no implementation, no full
  canonical. Only this file written under `/tmp/`.

## Verdict

**READY WITH CAVEATS** — **P0=0, P1=0, P2=4, P3=4**.

All five r1 P1s are closed in r2 and match verified source/test behavior at HEAD; all
r1 P2/P3 dispositions are recorded in §15 and substantively addressed. The remaining
P2s are implementation-touchpoint/contract clarifications (no semantic contradiction
and no missing re-pin). Design gate can open for implementation with these P2s owned
by the implementation/closure side.

---

## P0 — none

## P1 — none (all five r1 P1s verified closed)

1. **r1 P1-1 B01** — closed. `P224_DEFERRED_RESIDUALS.md:39`, `:71-93`, `:501-537`
   now returns `NodeLayout("unknown", make_unknown("dynamic_index"), marker)` only for
   the chain-mismatch dynamic-index path, keeps the generic marker-only branch
   `unknown=None` for `mem`/`mem[idx]`/`y` (golden `trace_batch/fanin_2signals.json`
   neutral), and states `marker_kind` has no reader. Verified against
   `query_provenance.py:573-583,694-712,903-922`, `signal_traversal.py:58-60`,
   `:1362-1366`, `:1602-1606`, `session_ops.py:169-189`; loads/consistency/`_find_drivers`
   consumers read `layout.unknown`. Probe confirmed `mem`/`mem[idx]`/`y` are currently
   `unknown=None, marker=dynamic_index` and `req_i[ptr]` is `unknown_layout`.
2. **r1 P1-2 B04** — closed. `:144-175`, `:565-606` now identify
   `whole_target.project_whole_target_overrides`/`_override_source_nodes`/
   `_is_override_edge` (`whole_target.py:63-143`) as root cause, note raw
   `_collect_all_drivers`/`_find_drivers` already return `[a[3:0], b[7:4]]`, define the
   override-seam/post-override fix, group by assignment identity + slice coverage
   (coarse slice edges lack concat markers), preserve literal/partial concat, and
   pre-commit `[top.a[3:0], top.b[7:4]]`, count/driver_count=2, `multi_driver=true`,
   conflict `possible`. Probes re-verified: override sources are the 8 bits; coarse
   slice nodes carry `parent_bit_start/end` (0..3, 4..7) and `src_end RangeRef`; literal
   concat `{c,4'hA}` whole `h` remains `["top.c","4'd10"]`; Q04 reconcile yields
   `len(unique)=2` since `_bit_select_source_expansion` is true for slice parents.
3. **r1 P1-3 B06** — closed. `:43`, `:198-245`, `:633-653`, `:768-776`,
   `:899-914` pin in-result-width fill `1'b0` vs out-of-result-width `[]`, enumerate
   the four missed tests (`test_p218_b1_bit_semantics.py:64-72` fixed_shift y[0]/y[1],
   `:98-103` shift_only y[7], `test_p197_13_shift_direction.py:56-80,88-101` slice
   lanes), keep legacy `_expr_source_bits`/`_expr_dst_bits` `[]` via adapter, and lock
   graph-build `endpoint_compiler.py:738-744,800-807` on the legacy adapter. Probes
   verified shift_only IR is exactly `Cast(width=1, ShiftLeft(width=8))` and
   fixed_shift IR is `ShiftLeft(width=4)`; base outcomes for y[0]/y[1]/y[7] are `[]`.
4. **r1 P1-4 B03** — closed. `:124-142`, `:390-435`, `:539-563` add scalar-whole
   target enumeration via materialized bit children/`BIT_SELECT` expansion (not
   `bit_driver_candidates` alone), compose transitive bit condition paths matching bus
   `_path_condition`, reject the dead `_driver_is_conditional` as root cause, and add
   scalar-whole + nested bit ternary matrix rows (`:747-748`). Probe confirmed base
   depth=1 `top.y` returns `[]` and no-depth returns `[a[0], b[0]]`; edges
   `a[0]->y[0]` cond `en`, `b[0]->y[0]` cond `!(en)`, `y[0]->y` BIT_SELECT.
5. **r1 P1-5 B05** — closed. `:177-196`, `:327-345`, `:608-631` replace first-chain-
   element folding with the all-elements conjunction rule (false if any element
   provably false; true only if all elements provably true; else `None`; whole
   `edge.condition` only if entirely constant, never partial match in `"1'b1 && en"`),
   with nested `1'b1 ? (en?c:d) : b` fixture, `1'b0` outer fixture, x/z conservative
   boundary and unchanged `1'bx` mutex behavior (`:750-751`, `:965`).

All r1 P2-1..P2-8 / P3-1..P3-3 dispositions in §15 (`:1104-1123`) match the r2 text:
B02 module_type parity (`:46`, `:291-315`, `:437-493`, `:713-733`, `:755`); capture via
live resolver enumerator; strict schema in shared `validate_graph_payload`; scope
`parameters_authoritative` on all branches; B04 multi/order pre-committed; B06 builder
boundary/query-local CONST consumer rows; B03 dead-helper note/transitive composition;
B08 frame/order equivalence contract (`:661-693`) + 100/200/400 byte-identical matrix
(`:754`); matrix gaps filled; docs/closure pack adds P224 card CLOSED segment
(`:859`), points at P223 `### 3.31` (~886) not earlier duplicate (~805), and lists
`svq-plan check`/`svq-ledger check`/`check_docs --strict`/`check_agent_docs`
(`:940-943`). PLAN rev232 + archived r1 review + INDEX/ledger verified.

---

## P2 — implementation-side clarifications (non-blocking; owner implementation)

### P2-1 — B02 fresh-snapshot `scope top` fallback branch currently hardcodes `parameters: []`
`P224_DEFERRED_RESIDUALS.md:488-493`, `:727-733`, `:755` expect fresh snapshot
`scope top` parameters equal live with `parameters_authoritative=true`. At HEAD,
hydrated snapshots resolve `scope top` through `_scope_fallback`'s top branch
(`src/sv_query/trace/core/query/session_ops.py:411-446`), which hardcodes
`"parameters": []` in all three fallback dicts (class/top/generate). R2 explicitly
requires adding `parameters_authoritative` to every branch, but does not explicitly say
the fallback **top** branch must replace the hardcoded `[]` with
`_scope_parameters(tracer, path)`. The matrix will catch it, but add this touchpoint so
fresh snapshot top parameters actually reach the persisted rows; class/generate keep
`[]` with authoritative true/false.

### P2-2 — B02 `params_for_instance` return-shape wording conflicts with its existing list|None contract
`P224_DEFERRED_RESIDUALS.md:481-486` says `params_for_instance(tracer, path)` snapshot
branch "authoritative → return rows + persisted module_type". At HEAD the function
returns `list[dict] | None` and is consumed by `_scope_parameters` (`... or []`,
`session_ops.py:361`) and tested directly by
`sim/tests/unit/test_p223_top_params.py::test_shared_resolver_returns_none_on_miss`
(asserts `None` on miss). To avoid breaking that contract, specify that
`params_for_instance` keeps returning rows/`None`, and add a separate
`module_type`/record accessor (or have `params_cmd._module_type` read the persisted
`module_type` when `parameters_authoritative()` is true). R2's §3.8 intent ("params.py
persisted module_type for full result parity") is clear; the §2.3 phrasing is the only
ambiguity.

### P2-3 — B03 Authority B fact record needs an explicit composed-path link for nested bit ternaries
`P224_DEFERRED_RESIDUALS.md:392-425` lists `BitDriverFact` fields
(`driver_id, node, edge, condition, condition_chain, assignment_identity,
branch_identity, distance, origin`) and asks `attach_edge_conditions` to "build a
virtual bit-edge path from item to target using fact edges". For nested bit ternaries
(item `c[0]` -> bus edge `c->a` -> bit child `a[0]` -> bus edge `a->y` -> bit target
`y[0]`), the single producing edge per item does not itself link `c[0]` to `a[0]`.
Specify that facts carry the composed condition path/edge-list (or parent-fact hop)
accumulated during traversal so `_apply_paths`/`_path_condition` can reproduce
`en && en2` exactly without re-deriving bit mapping in CLI trace_common. The expected
semantics and nested matrix row (`:748`) are correct; this is a data-model detail.

### P2-4 — Snapshot strict validation ownership in `validate_graph_payload`
`P224_DEFERRED_RESIDUALS.md:468-478` places the new strict `instance_parameters`
validator in `snapshot_schema.validate_graph_payload`. That function's docstring says
it "Owns exactly three checks" (`src/sv_query/trace/core/snapshot_schema.py:139-152`)
and is also called from `SnapshotManager.save` (`:272`), `load` (`:322-323`), and
`_list_snapshots` (`:176-177`), plus `UnifiedTracer.load_snapshot`. Either extend that
owner's contract/docstring explicitly or add a dedicated metadata validator invoked
from the same four shared sites. Also keep r2's rule consistent: explicit `null`
`instance_parameters` = legacy unknown (allowed), present wrong types/missing required
fields/unknown extra keys = explicit `invalid snapshot` `ValueError`.

---

## P3 — nits

- **Design-only boundary / PLAN edit wording.** Card `:3-5` and `:992-993` claim
  "no PLAN edits; no commit", while r2 commit `c095d69d` changes `PLAN.md` (rev
  231→232, design r2 note). If the lead integrated the worker card + PLAN bump, state
  that split explicitly or avoid claiming the r2 commit did not edit PLAN. Also card
  `:803` still says "PLAN rev230" while the current revision is rev232 (historical base
  at `:6-7` is fine).
- **B21 plain-copy wording.** `P224_DEFERRED_RESIDUALS.md:701-702` lists plain copies
  as `SignalRef`/`Slice` IR or no IR; `_plain_source_edge`
  (`expr_bit_mapping.py:443-452`) also treats `Cast` as a plain copy. Mention `Cast`
  (or use the shared predicate) so scalar copy/cast ids stay stable.
- **§15 typo**: "§2.1/§2.1-same" (`:1112`) — cosmetic.
- **B06 additional re-pin scan.** I sampled remaining shift-containing tests
  (`test_expr_bit_mapping.py` in-range bits, `test_p218_bit_oracle_table.py` accepts
  absent-or-literal-0 constant, `test_complex_conditions.py`/`test_known_limitations.py`
  graph-only, `test_signal_source_bitprecision.py` edge metadata-only) and found no
  further query-level fill `[]` pin beyond the four r2 listed; §7.2's "implementer
  enumerates any additional query-level shift-fill `[]` pins by global diff" remains a
  good safety net.

---

## What is correct (verified)

- Scope exactly B01, B03, B04, B05, B06, B08, B21, B02-snapshot; all FIX; B07
  no-action; P216 and `is_dynamic_index` numeric-base rule-15 residual out of scope.
- r2's corrected empirical claims verified at HEAD by read-only probes: B01
  `req_i[ptr]` vs `mem`/`mem[idx]`/`y` classification; B03 scalar-whole edges and
  depth-1/no-depth difference; B04 raw 2 vs override 8 bits and coarse slice
  `parent_bit_start/end`/`src_end`; B05 nested ternary condition/chain; B06
  `Cast(width=1, ShiftLeft(width=8))` and size-4 `ShiftLeft`, base fill `[]`; B21
  scalar width `(0,0)` classifies `bit`; B02 live `module_type("top.u")="child"` vs
  hydrated `_module_type=None`, snapshot lacks `instance_parameters`.
- Shared authorities A/B/C, graph-neutral query-time boundary with builder on legacy
  adapter, additive snapshot 2.0 tri-state metadata, version/fingerprint/query_sha
  stance, deliberate re-pin list (incl. shift-fill P218/P197.13 and P223 rows),
  red-first matrices, phase/split policy (P224.snapshot seam), closure criteria
  (P0=0/P1=0, full `run_gates.sh`, independent closure review), docs/claims/registry
  plan, and risk table are coherent and complete.
- PLAN rev232, r1 review archive byte-identical to `/tmp/p224_design_review.md`,
  INDEX/ledger entries, no `src`/`sim`/`tools` diff since `fe75ecb0`.

---

## Commands run (read-only; no repo edits, no full canonical)

```
pwd; git rev-parse HEAD; git status --short; git log --oneline -5
wc -l docs/dev/P224_DEFERRED_RESIDUALS.md PLAN.md
git show --stat HEAD; git show --stat 604ce8ab
git diff abbcedec..HEAD --stat; git diff fe75ecb0..HEAD --stat -- src sim tools
git diff abbcedec..HEAD -- PLAN.md; git show c095d69d -- docs/dev/P224_DEFERRED_RESIDUALS.md
diff -q /tmp/p224_design_review.md docs/validation/reviews/2026-12-26_abbcedec_p224_design.md
grep/read r1 review verdict/P1..P3 and r2 §0-§15
Read-only UnifiedTracer probes:
  - shift_only.sv / fixed_shift.sv edge IR desc (Cast(1, ShiftLeft(8)); ShiftLeft(4))
  - concat {a[3:0],b[7:4]} slice node pbs/pbe/src_end + literal concat {c,4'hA}
  - b03 scalar whole assign y[0]=en?a[0]:b[0] depth=1 [] vs depth=None [a0,b0]
  - test_p215_3_2c_bus_fill_policy.py:55-75, test_p158_9_2_snapshot_surface.py
  - session_ops._scope_fallback branches (hardcoded parameters [] at :411-446)
  - snapshot_schema.validate_graph_payload docstring / manager load/list/save calls
  - shift-containing test scan for extra query-level fill pins
```

No implementation, no full canonical, no gate runs.

---

## Design gate

**DESIGN GATE OPEN — READY WITH CAVEATS** — P0=0, **P1=0**, P2=4 (implementation-side
clarifications above, none blocking), P3=4. All five r1 P1 blockers are closed and
verified; r2 is ready to hand to implementation with the P2s registered/owned
(B02 scope fallback top params, `params_for_instance` return contract, B03 fact
composed-path link, snapshot validator ownership/docstring). Do not treat P224 as
closed until the closure criteria/gates in §8 pass and independent closure review is
done.

## Explicitly unverified limits

- No pytest/canonical, `tools/run_gates.sh`, fingerprint, semantic-regex scanner,
  docs/plan/ledger checks, or mutation/oracle gates were run (design-only review).
- Shift-fill re-pin scan was a sampled grep over test files, not an exhaustive census
  of every fixture/query; the card's global-diff safety net is still required.
- B03 virtual bit-edge path composition, B04 override-seam canonicalization, B06
  adapter/query-local CONST paths, and B08 iterative stack are validated by design
  reasoning and probes at HEAD, not by a prototype implementation.
- Snapshot validation/capture was checked against source/probes for the two-module
  `top`/`top.u` fixture only; other live-resolvable path shapes (generate/arrays)
  remain for implementation tests.
