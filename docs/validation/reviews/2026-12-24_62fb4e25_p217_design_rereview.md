# P217 design delta re-review — round 2

- **Reviewer**: DevEco independent design reviewer (read-only)
- **Session**: p217-design-rereview-2026-12-24
- **Model**: deveco/DeepSeek-V4.1-Flash-1017
- **Target**: `docs/dev/P217_POST_CLOSURE_AUDIT_FIXES.md` r2 (885 lines; user said 882)
- **Tree / HEAD**: `/tmp/svq_p217_review` @ `62fb4e2538b8f1cf7c1494576bb7aa26f9f87e41` (detached; no repo edits made)
- **Basis**: r1 review `docs/validation/reviews/2026-12-24_e74e54fb_p217_design.md`; register + 4 audit reports; PLAN r170
- **Scope check**: exactly P0=1 (Q01) + P1=6 (Q02/S01/C01/C02/I01/I02); P2=24 → P218. Correct.
- **Source delta since r1 base** `e74e54fb..HEAD`: only `PLAN.md`, `docs/INDEX.md`, this card, ledger, review artifact — **no `src/sim/tools` change**, so the 7 root-cause dossiers remain exact.

## Verdict: **READY WITH CAVEATS**

All five r1 P1s are substantively closed; the P0 cause and the other six causes are unchanged/exact;
no new P0/P1. But I01 (P1-E) introduces a public output-contract change whose **gate/schema/doc
integration is under-scoped**: as written, implementation will fail the existing
`test_json_contract` exact-key assertions and leave `KNOWN_LIMITATIONS` invariant ③ false unless
the caveats below are folded into the implementation scope. These are P2-level (gate/doc/schema
debt), not new wrong answers.

---

## P1 closure verification (r1 findings A–E)

### P1-A Q01 graph-content / baseline — **CLOSED** (independently reproduced)
I re-ran an in-memory monkeypatch of `_compile_pair` (reversal removed) and diffed graph edge sets:
- `golden_mini` filelist: **185 before / 185 after, 0 removed / 0 added**
- baseline cases `generate_forms`, `minimal_3module`, `minimal_arbiter`, `scheduler_minimal`,
  `wrapper_chain`, `inst_demo`: all **0/0**
- sanity: dedicated `asc.sv` shows **8 removed / 8 added** (detector works; `a[3]->y[3]` → `a[3]->y[4]`)

So the r2 scan claim is true: `apply_endpoint_edge` (`endpoint_compiler.py:592-610`) does rewrite
graph bit edges, but no current baseline/fingerprint fixture is affected. The withdrawn
"must not change" claim, the dedicated `asc_*` baseline, and the 0/0 record are correct.

### P1-B GRAPH_SEMANTICS_VERSION 85→86 — **CLOSED** (mechanism confirmed)
`BuildIdentity.canonical()` includes `graph_semantics` (`build_identity.py:43-57`), `key()` hashes
`canonical()` (`:59-61`), `manifest()` includes it (`:63-70`), and the hydrate gate compares
`manifest["graph_semantics"]` to the constant (`unified_tracer.py:568-569`). Bumping 85→86 changes
both the key and the manifest gate → pre-fix caches miss and cannot re-hydrate wrong bit edges.
`CACHE_VERSION` need not change (graph_semantics already in key/manifest) — correct.

### P1-C fingerprint canonicalization — **CLOSED** (with minor note)
`tools/check_graph_fingerprint.py:36-52` builds the payload from `graph.to_dict()` and does not sort
edges (`_canon` sorts dict keys only) → order/content sensitive as r1 said. Canonicalizing edge order
in `_graph_payload` + one-time baseline regen (old/new sha, set-identical proof) is a sound, justified
re-pin; Q01 is 0/0 on the fingerprint golden set (verified above). Minor: only edges are canonicalized,
not nodes — see P2-N6.

### P1-D Q02 marker-only shape — **CLOSED** (and the r1 concern was even milder than stated)
`dynamic_index ∉ NEW_QUERY_UNKNOWN_KINDS` (`query_provenance.py:79`, by construction
`ALL − MARKER_ONLY`), and `claim_result` only attaches `query_unknown` when the kind is in
`NEW_QUERY_UNKNOWN_KINDS` (`verification.py:45-47`); `_bit_node_unknown` emits `unknown_kind` with no
`query_unknown` (`:722-724`). The r2 choice — return `(reason, "dynamic_index", None)` so callers pass
`query_unknown=None` — yields exactly the marker-only shape (and is belt-and-suspenders beyond the
NEW-set exclusion). Shape assertions added. Correct.

### P1-E I01 exact path/hop contract — **CLOSED at decision level; integration P2s remain**
The chosen contract (report the real data-edge node path; expose requested `src`/`dst` plus
`path_src`/`path_dst`/`endpoint_normalized`; `hop_count = len(path)-1` data hops; every adjacent pair
in `DATA_EDGE_KINDS`; never fabricate a bus hop) is defensible and resolves the r1 folding hazard.
Mechanism matches dataflow's main bus-pair candidate construction (BIT_SELECT predecessors,
`dataflow.py:486-522`), and directed BFS filters to `DATA_EDGE_KINDS`
(`module_instance_graph.py:337-345`). Caveats N1–N4 below are the missing integration.

---

## P2 findings (must be folded into implementation scope)

### P2-N1 — I01 output fields break the JSON-contract gate unless the registry is updated
`test_json_contract.py:117-125,130` asserts `set(paths_result) == base_fields | modes.one` (and `--all`
likewise), and `:380-381` does the same for `--evidence`. Adding `path_src`/`path_dst`/
`endpoint_normalized` without editing `_registry.py` paths `base_fields`/`modes` (`_registry.py:600-614`)
**fails these tests**. The design omits `_registry.py` and `test_json_contract`. Mandatory.

### P2-N2 — I01 changes a documented acceptance invariant; only the parity-test text is planned
`KNOWN_LIMITATIONS.md:~133` states invariant ③ "任何返回路径的最后一项必须等于请求的 dst", and
`module_instance_graph.py:457,531` say "路径必须以 dst 结尾". For normalized pairs the r2 path ends at
a bit (`path_dst != dst`). The design only says "update `test_path_directed_parity.py` invariant C text";
it does not plan updating `KNOWN_LIMITATIONS` invariant ③, the module docstrings, or a CLAIMS note.
Add these to scope; and in the updated test assert **non-normalized pairs keep `path[0]==src`,
`path[-1]==dst`**, while normalized pairs assert `path_src`/`path_dst` are genuine BIT_SELECT members
of `src`/`dst` and every hop is a `DATA_EDGE_KIND` (so the change is an extension, not a silent weakening).

### P2-N3 — I01 `find_path` return API, `--all`/`canonical` modes, and `GraphSession.paths` unspecified
`find_path` returns `list[str]|None` and is called by CLI (`paths.py:180-230`), `GraphSession.paths`, and
`find_all_paths`/parity tests. Exposing `path_src`/`path_dst` needs a concrete plan (e.g. derive
`path_src=path[0]`, `path_dst=path[-1]`, `endpoint_normalized` from `src_resolved`/`dst_resolved` in the
CLI, keeping `find_path` signature) so callers don't break; `--all`/`canonical` modes and the session
`paths` shape also need the same fields or an explicit exemption. The design does not say which.

### P2-N4 — I01 parity mechanism is bounded to the main bus-pair analysis path
The single `bit_select_expand` helper reproduces `_get_bit_select_children/_members` only. Dataflow also
has `_expand_bit_select` (regex, `dataflow.py:478-484`) for bit-range input names and
`_find_struct_member_paths` (dot-notation, `:561-580`) as a separate fallback. For the 105 top-level
**bus** pairs the main path is `:623-720`, so the helper should suffice — but the design should state the
105 corpus is bus-pairs only (or prove the struct/bit-range shapes too), so "105/105 agree" is
substantiated rather than assumed.

### P2-N5 — Q02 guard ordering / bit-path routing unspecified
Within `_claim_unknown_info` (`verification.py:314-345`), if the new dynamic guard is placed after
`_claim_has_unknown_layout`/`packed_member_has_unknown_parent_mapping`, Q02-1 could return a *different*
unknown_kind (with `query_unknown`) instead of marker-only `dynamic_index`. State that the dynamic check
must not be preempted. Also do not route `_bit_node_unknown` through a parent-chain helper unless proven
identical (it is self-only today; widening it would change Q02-4).

### P2-N6 — Residual risk-row contradiction + fingerprint scope wording
`P217…:840` still hedges "`_slice_is_ascending` … if affected, fix", but Q01-11 (and my r1 probe:
`y[4]->a[3],b[3]`, `y[7]->a[0],b[0]`, `y[0..3]->1'b0`) show the expression path is a verified **control**;
de-hedge the row. Also "fingerprint is order-insensitive" is edge-only (nodes remain insertion-ordered);
fine because I02/Q01 do not reorder nodes on the fingerprint set, but say so.

---

## What is correct in r2
- Scope exactly 1 P0 + 6 P1; P2 → P218; no P2 bundled. ✅
- P0 fix (delete the reversal) and the 3 contract-correct re-pins unchanged and still valid
  (`test_p198_10:28,:56`; `test_p198_4:192-193`). ✅
- P0-first sequencing with Q01 now carrying version bump + baseline/fingerprint handling before I02. ✅
- P1-A scan independently reproduced (0/0); P1-B key/manifest mechanism correct; P1-C canonicalization
  sound; P1-D marker-only correct; P1-E contract sound. ✅
- P2-F (S01-8 cache-hit row), P2-G (Q01-11 control + broadened recurrence gate), P2-H (C02-7 envelope
  shape + ambiguous), P2-I (header reworded) all resolved. ✅
- No string/regex heuristic added by any fix (the dataflow `_expand_bit_select` regex remains an
  out-of-scope P2 residual, correctly noted). ✅

## Commands used (read-only)
```bash
git rev-parse HEAD                      # 62fb4e25
git diff --stat e74e54fb HEAD -- src sim tools   # empty
# Q01 edge scan (monkeypatched _compile_pair, no-reversal): golden_mini 185/185 0/0; 6 baselines 0/0;
#   dedicated asc.sv 8 removed/8 added
sed -n '43,70p' src/sv_query/trace/core/cache/build_identity.py    # canonical/key/manifest include graph_semantics
sed -n '36,52p' tools/check_graph_fingerprint.py                   # edge-order/content sensitive
sed -n '43,52p' src/sv_query/trace/core/query/verification.py      # claim_result NEW-kind gating
python3 -c "…NEW_QUERY_UNKNOWN_KINDS…"                              # dynamic_index excluded
sed -n '117,131p' sim/tests/cli/test_json_contract.py              # exact paths key-set assertions
sed -n '600,614p' src/sv_query/cli/_registry.py                    # paths base_fields/modes
sed -n '120,134p' docs/KNOWN_LIMITATIONS.md                        # acceptance invariant ③
```
No full canonical. No repo files modified; only `/tmp/p217rev/*` probes and this review file.

## Design gate (proceed to implementation only after these)
1. Fold P2-N1 (registry `_registry.py` paths schema + `test_json_contract` exact-key updates) and P2-N2
   (`KNOWN_LIMITATIONS` invariant ③ + module docstrings + CLAIMS note; extension-not-weakening
   assertions) into the I01 implementation scope. These are gate/docs-required, not optional.
2. Clarify P2-N3/N4/N5/N6 (find_path API/`--all`, bus-pair corpus bound, Q02 guard order, de-hedge row).
3. Then: P0 isolation review first; middle-round gates incl `test_paths_contract_matches`,
   `test_json_contract`, `check_graph_fingerprint --check` after the one-time canonicalization regen;
   final full `bash tools/run_gates.sh` on the frozen tree; independent WIP review must find P0=0/P1=0.

**Not claimed:** P217 is not closed; this is a design-readiness delta review only.
