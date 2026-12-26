# P223 — post-P221 practical-use audit low-risk triage + hardening (design card r2)

Status: **CLOSED at c99a767b (code freeze bac6d26f); final closure review READY WITH CAVEATS P0=0/P1=0/P2=3.**

Original design status: **r2** — revised after independent design review r1
(`/tmp/p223_design_review.md`, target `b3b44f26`: NOT READY P0=0/P1=1/P2=8). r2 closes
P1-1 (B15 live `GraphSession`/serve callsite) and P2-1..P2-8; see §15 for the
disposition table. Ready for design re-review.
Base: `e868a357` (`worker/p223-design`, off P222 closure `9311c7d9`); r1 doc at
`b3b44f26`.
Scope: all 19 low-risk findings B01–B19 in
`docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md`, the P222 closure residuals B20–B23, and
the four open P221 closure residuals (deep Q04 `driver_count`, error vocabulary, C07
hardcoded code, C08 `loads` envelope test). Plus durable common/corner/long-chain
regression/hardening gates. Out of scope: P216 (external-blocked); P222's closed
A01–A08 conclusions are not reopened.

Design-only worker: no `src/`, `sim/tests/`, `tools/`, `PLAN.md`, `CURRENT_TODO.md`,
`CLAIMS.md`, or `docs/INDEX.md` edits; no commit. All root causes below were verified
read-only on this tree with `run_cli.py`/`UnifiedTracer` probes (fixtures under
`/tmp/p223probe/`); evidence is in §13.

---

## 0. Thesis

P223 closes the **contract-truthfulness** half of the post-P221 audit. Ten of the 19
low-risk findings are envelope/authority defects (B10–B19): the request echo lies
(`"file":"None"`, no `filelist`), `verify consistency` omits `error_code`, CLI and
session disagree on check selection, a malformed request is reported as an unresolvable
signal, a missing claim field is reported as an unverifiable claim, one missing snapshot
condition maps to three codes, a required CLI positional is silently ignored, JSON
`serve` writes stderr, snapshot top metadata is lost, and ambiguity sits outside the
closed failure allowlist. They are quick, high-value, and share one rule: **the envelope
describes the request and the failure exactly once, through one authority.** The two
remaining fixes are resolution/query semantics (B02 top-instance parameters, B09
relative names), not envelope defects.

P223 also fixes the three carried P221 P2s of the same class (error vocabulary, C07
single-site target error, C08 `loads` envelope test), the Q04 deep `driver_count`
contract regression, and two latent P222 residuals (`_drop_orphan_node` parent refs,
A08 unknown payload `truncated=false`). Six semantic precision items (B01, B03–B06,
B08) are **deferred with owners**: a correct fix is a modelling/constant-folding
project, not a low-risk patch. B07 is **no-action** (already visibly truncated, with a
documented `--max-depth` workaround). P223 then installs durable common/corner/
long-chain/error-vocabulary gates so the P221/P222 escapes cannot silently recur.

Version/fingerprint stance: **no change expected** to `GRAPH_SEMANTICS_VERSION` (90),
`CACHE_VERSION`, `IR_VERSION` (3), `SNAPSHOT_VERSION` (2.0), or fingerprint
`8343bebc3304`. Deliberate re-pins: B14 (one P218 soundness pin) and B18 (one snapshot
golden) — §6.2.

### 0.1 Recorded decisions (r1 review questions)

- **B12 — CLI unifies on the documented session pass-through.** Unknown check names are
  `unknown` rows, never an operational error; absent `checks` = shared default
  `reciprocity,bit,connection`; explicit empty/`[]`/`null` verifies nothing. Canonical
  check order wins (A05 parity pin), so `parse_consistency_checks` canonicalises order
  rather than preserving caller order. **CLI must adopt the shared
  `session_ops._consistency_summary` verified/coverage formula**, not merely drop the
  `raise` (over `[]` the current CLI formula is `true`).
- **B16 — `snapshot save PATH --filelist` stays non-fatal.** PATH is optional; when
  both are supplied the filelist wins and the result carries `ignored_path` (plus a
  text-mode stderr warning). No JSON stderr warning; JSON stays quiet.
- **B19 — keep `rc=0` for the four per-signal commands; extend the closed allowlist by
  a second *code*, not by a fifth command.** The gate must not widen the existing
  `E_SIGNAL_NOT_FOUND` assertion: existing rows keep the single-code assertion and four
  dedicated ambiguity rows assert `E_SIGNAL_AMBIGUOUS` (P2-1).

---

## 1. Triage — all 19 + carried residuals

Decision legend: **FIX** in P223; **DEFER → P224** with owner; **NO-ACTION** documented.

| ID | Sev | Decision | Prio | Root cause (verified) | Interaction / bump |
|---|---|---|---|---|---|
| B01 | P2 | **DEFER → P224** | — | Dynamic read `req_i[ptr]` classifies `unknown_layout` because `classify_node` runs `_classify_array_chain` before the marker (`query_provenance.py:694,:903`). The read's consumers are not modelled (child only has BIT_SELECT back to the port), so relabelling cannot make fanout exact. | P217 Q02; B21 family. Current answer explicit unknown, never false exact. |
| B02 | P2 | **FIX** | High | `params`/`scope` search only emitted instances; the native walker omits the top instance (`params.py:34`, `scope.py:19`, `native_adapter.py:130-178`). Top parameters unreachable. | One shared resolver; already promised by `USER_GUIDE`. **Snapshot top-params remains unreachable** (no symbol body) and is registered as a P224 residual (§11). |
| B03 | P2 | **DEFER → P224** | — | Bit traversal drops branch conditions; conflict downgraded to `possible`. Conservative. | B04/B05. |
| B04 | P2 | **DEFER → P224** | — | Concat keeps slice + bit granularities (`a[3:0]` and `a[0..3]`), inflating count. Needs one granularity authority. | Q04 (count stays `len(distinct)` until B04). |
| B05 | P2 | **DEFER → P224** | — | Constant-false ternary keeps impossible branch. | B06/B21. |
| B06 | P2 | **DEFER → P224** | — | Shift fill bits empty instead of constant `1'b0` (`src/sv_query/trace/core/bit_mapping.py:31`). | B05/B21. |
| B07 | P2 | **NO-ACTION** | — | `paths` default 50 nodes (`paths.py:41`) vs dataflow 50 edges; truncation is labelled and `--max-depth` exists. Not a silent lie. | Long-chain gate pins visible truncation. |
| B08 | P2 | **DEFER → P224** | — | Recursive fanin `RecursionError` ~500 stages; explicit error, not silent. Iterative walk is the fix. | Gate: never `ok=true` + empty without error. |
| B09 | P3 | **FIX** | High | `controlflow` tests raw `signal` against node ids before resolving (`controlflow.py:151`). | Shared `resolve_signal`. |
| B10 | P2 | **FIX** | High | `_build_trace_data` (drivers/loads) and `impact` params blocks (`cli/core/semantic/trace.py:774,:1174`) echo `str(file)` (`"None"`) and omit `filelist`. | One request-echo helper; C08. |
| B11 | P2 | **FIX** | High | `verify consistency` failure paths emit no `error_code` (`verify.py:207`, `--signal` branch). | Shared error mapping; B12 removes check-leg failures. |
| B12 | P2 | **FIX** | High | CLI duplicates check parsing and rejects unknown/empty; session passes unknown through (`verify.py:164`, `session_ops.py:91-176`). CLI also has its own `verified = total==0 and all_known and coverage_complete` formula, which is `true` over `[]`. | One checks authority **and one summary formula**; aligns to documented session behaviour and the A05 canonical order. |
| B12x | P2 | **FIX** (extension) | Medium | Same defect class in `verify structural`: `--checks bogus` raises `ValueError` (`verify.py:397-401`) and the generic `except` emits `ok:false` with no `error_code` (`:405-410`). | Extend the one-checks authority to the `symmetry` check; no second parser. Not in the audit register, recorded here so the completeness claim is true. |
| B13 | P2 | **FIX** | High | Session handlers pass `request.get(...)` (`None`) into resolvers (`graph_session.py:419-436`) → `E_SIGNAL_NOT_FOUND`. | Shared required-argument guard. |
| B14 | P2 | **FIX** | High | `validate_claim` checks types not presence (`verification.py:63-76`); missing fields become `ok=true/unknown` (`:485`). | One claim schema; **re-pin** P218 pin. |
| B15 | P2 | **FIX** | High | Missing snapshot = `E_INVALID_REQUEST`/`E_INVALID_INPUT`/`retryable:true` (`snapshot.py:290,349,387`; `trace_common.py:1413`), **and the live session path** `GraphSession.__init__` raises a plain `ValueError` (`graph_session.py:71`) that `_serve` maps to `E_INVALID_REQUEST` (`session_cmd.py:71-75`). | New `E_SNAPSHOT_NOT_FOUND` + one exception raised at the single snapshot-load authority; covers CLI **and** GraphSession/serve. |
| B16 | P2 | **FIX** | High | `snapshot save PATH --filelist` silently ignores PATH (`snapshot.py:119-123`). | Explicit `ignored_path`; path optional. |
| B17 | P2 | **FIX** | High | `_serve` never enters a quiet context; builder prints `[Phase 4]` (`trace/core/builder/passes/instances.py:159-166`, `session_cmd.py:54-84`). | `quiet_context` + `--verbose`. |
| B18 | P2 | **FIX** | High | Snapshot persists graph+MIG only; hydrated `list_top_modules()` → `[]` → `top_ambiguous:false` (`snapshot.py:137-150`, `unified_tracer.py:837-875,1461`, `trace.py:416`). | Additive snapshot metadata; tri-state; one golden refresh. |
| B19 | P2 | **FIX** | High | Ambiguous = `rc=0/ok=false/E_SIGNAL_AMBIGUOUS` outside the closed allowlist; evidence/profile omit top-level code (`trace.py:655`, `trace_evidence.py:303`, `trace_profile.py:328`). | Two-code closed allowlist; consistent top-level code. |
| B20 | P2 | **FIX** (tests/docs) | Medium | A02/A03/A04/A06 variant matrices incomplete. | New rows in P222 tests. |
| B21 | P2 | **DEFER → P224** | — | Scalar-bit `a0 & 1'b0` keeps false dependency; conservative. | B05/B06. |
| B22 | P2 | **FIX** | Medium | `_drop_orphan_node` ignores `node.parent` (`assign_extractor.py:255`). | A07 retarget; unit test. |
| B23 | P2 | **FIX** | Medium | `_projection_unknown_payload` hardcodes `truncated=false` (`paths.py:49`). | Carry search budget; A08 precedence unchanged. |
| P221-Q04 | P2 | **FIX** | High | `_reconcile_exact_count` uses `min(srcs, len(unique))` (`trace_common.py:~740`); deep `y=s[3]` has 3 drivers but count 1. | Self-exclusion rule; re-pin deep row. |
| P221-vocab | P2 | **FIX** | High | `SESSION_ERROR_CODES`/`ERROR_TYPES` omit target/filelist/snapshot-MIG; `HandlerFailed` fallback (`errors.py:33-60`; `session.py:256-259,317`). | One vocabulary; adds snapshot-not-found. |
| P221-C07 | P2 | **FIX** | Medium | Hard-coded `"E_TARGET_NOT_FOUND"` (`instances.py:145-148`, `scope.py:114-117`). | `TargetNotFoundError`; static check. |
| P221-C08 | P2 | **FIX** (test) | Medium | Only `drivers` asserts the envelope fix; `loads` untested. | Add loads envelope test. |
| P222 closure P2-1 | docs | **FIX** (docs/claims) | High | C-259 C01 still said "absent defaults connection" (superseded by A05). | Correct the public claim wording to "absent = all three; `[]`/`null` = nothing" (§6). |
| P222 closure P2-2 | docs | **FIX** (docs) | High | `docs/INDEX.md`/PLAN still carried pre-closure P222 status; P223 index row absent. | Implementation side only (this worker does not edit PLAN/INDEX). |
| P222 closure P2-3 | residual reg | **FIX** | Medium | B20/B21/B22/B23 were only in a review artifact. | B20/B22/B23 fixed; B21 deferred here; registered in §11. |

Counts: fixed 12 audit lows (B02, B09–B19) + 7 carried (+1 same-class extension B12x); deferred 6 (B01, B03–B06, B08)
+ B21; no-action 1 (B07). All 19 dispositioned.

---

## 2. Shared-authority rules (no special cases)

1. **One request echo** — `request_params(file, filelist, **extra)`; no command
   re-spells `str(file)`.
2. **One error vocabulary** — `sv_query/errors.py`, referenced by `cli/errors`.
3. **One required-argument rule** — `InvalidRequestError` + `require()` in handlers.
4. **One claim schema** — `CLAIM_REQUIRED_FIELDS` shared with `capabilities`.
5. **One checks parser/builder + one summary** — `session_ops` owns parsing,
   canonical order (`reciprocity,bit,connection`), result construction and the
   `verified`/`coverage_complete` formula; CLI **embeds that summary** instead of keeping
   its own `total==0 and …` expression.
6. **One snapshot-not-found exception/code at the load authority** —
   `SnapshotManager.load`/`_load_tracer_from_snapshot` raise `SnapshotNotFoundError`;
   CLI `snapshot *`, CLI `--from-snapshot`, and live `GraphSession`/serve all surface
   `E_SNAPSHOT_NOT_FOUND` (no consumer re-raises a plain `ValueError`).
7. **One snapshot top state** — list + authoritative flag; absence is `null`, not
   `false`.
8. **One driver-count rule** — `_reconcile_exact_count`, self excluded, no per-command
   adjustment.
9. **Deferred items are not patched locally:** B03–B06/B21 must land later as one
   constant-folding/projection authority, not four shape branches.

---

## 3. Design — fixed items

### 3.1 B10 — truthful request echo
Add `cli/core/semantic/_request_params.py::request_params(file, filelist, **extra)`
returning `{"file": str(file) if file else None, "filelist": filelist, ...}`; replace
`trace.py:774` and `:1174`. `trace evidence/profile` are the reference shape.

### 3.2 B11 — operational failures carry a code
`verify consistency`: add the resolver code to the `--signal` failure envelope; replace
the generic `except Exception` body with `code_for_exception(e)` + `make_error(...)`.
After B12 the `--checks` legs are no longer failures; missing file stays
`E_FILE_NOT_FOUND`.

### 3.3 B12 — one consistency-checks authority (and one summary formula)
`session_ops`: `CONSISTENCY_CHECKS = ("reciprocity","bit","connection")`;
`parse_consistency_checks(raw)` **canonicalises order** (A05 pin) and rejects nothing; a
public `consistency_results(...)` from the existing `_consistency_check` aggregation and
the existing `_consistency_summary` (`bool(results)` ⇒ empty is *not* verified), shared
by CLI and session. CLI removes both `raise ValueError` branches **and its local
`verified = total==0 and all_known and coverage_complete` formula**: over `[]` that
formula is `true`, so merely deleting the raise would regress empty selection to
`verified:true`. CLI must embed the shared summary verbatim. Unknown names become
`unknown` rows; empty selection yields `checks: []`, `verified:false`,
`coverage_complete:false` on both surfaces (C-259 C01). Test compares the whole
`verified/coverage_complete/unknown_checks/checks` tuple.

### 3.3a B12x — `verify structural` same-class extension
`verify structural --checks bogus` currently raises a bare `ValueError` and its generic
`except` emits `ok:false` with no `error_code` (`verify.py:397-410`). Route the
`symmetry` check name through the same shared checks helper (`unknown` row / explicit
`error_code`), not a second parser. This is an extension, not a new audit item; it exists
so the "one checks authority" claim is true across `verify *`. Test:
`test_p223_verify_failures.py` adds `verify structural --checks bogus` → `ok:false`,
`error_code` non-empty (or an `unknown` check row, whichever the shared helper defines),
never a bare `ValueError` envelope.

### 3.4 B13 — required session arguments
Add `InvalidRequestError(ValueError)` with `error_code = E_INVALID_REQUEST`; one
`require(request, *keys)` helper in handlers. Required: `drivers/loads: signal`;
`paths/dataflow: src,dst`; `scope: path`; `verify_claim: claim` object. Missing/None →
`E_INVALID_REQUEST`/`InvalidRequest`.

### 3.5 B14 — one claim schema authority
Move `CLAIM_REQUIRED_FIELDS` into `verification.py`; `_registry.py:408` references it.
Required fields: driver `signal,driver`; path `from,to`; connection
`instance,port,internal`; bit `target,source`. Missing/non-string → `ClaimValidationError`
(→ `E_INVALID_REQUEST` on both surfaces). Defensive `verify_driver` fallback stays but is
unreachable publicly. **Re-pin** the P218 pin (§6.2).

### 3.6 B15 — snapshot-not-found taxonomy (CLI **and** session)
**Single raise site:** `SnapshotManager.load(tag)` (and/or
`_load_tracer_from_snapshot`, which delegates to it) raises
`SnapshotNotFoundError(FileNotFoundError)` with `error_code = E_SNAPSHOT_NOT_FOUND`;
callers must not convert it to a plain `ValueError`.
Consumers covered by the one code:
- CLI `snapshot list TAG` / `snapshot compare` / `snapshot delete` (`snapshot.py:290,
  349,387`);
- CLI `--from-snapshot` via `_load_tracer_from_snapshot` (`trace_common.py:1413`);
- **live session path** `GraphSession.__init__` (`graph_session.py:71`), whose plain
  `ValueError` is today mapped by `_serve` (`session_cmd.py:71-75`) to
  `E_INVALID_REQUEST`. r2 explicitly names this callsite: `GraphSession` must call the
  shared loader/raise the shared error, so `session --serve --from-snapshot nosuch`
  returns `E_SNAPSHOT_NOT_FOUND`, matching CLI.

Required plumbing (the r1 table omitted these):
- add `E_SNAPSHOT_NOT_FOUND` to `src/sv_query/cli/errors.py::ErrorCode` (by reference to
  the neutral constant) so `code_for_exception`'s `ErrorCode(explicit)` does not fall
  back to `E_FILE_NOT_FOUND` (`cli/errors.py:119-131`);
- add a `src/sv_query/cli/_recovery.py` entry mapping `E_SNAPSHOT_NOT_FOUND →
  retryable=false` (and the runbook hint), so the promised `retryable:false` is actually
  produced;
- `SnapshotNotFoundError` keeps `retryable=false` as an attribute for non-CLI surfaces.
Missing ≠ invalid version/kind (P219 S04 unchanged). Test includes the live
`GraphSession`/`session --serve --from-snapshot` case, not only the three snapshot
subcommands.

### 3.7 B16 — snapshot save path truthfulness
`path: Optional[Path] = None`; `path is None and not filelist` → `E_INVALID_INPUT`;
both → build from `--filelist`, set `"ignored_path": str(path)`, warn once in text mode;
do not error (existing `test_cli_layering` passes a path).

### 3.8 B17 — quiet serve
Wrap `_serve()` (build + loop) in `quiet_context(enabled=not verbose)`; add `--verbose`
to `session_cmd`. JSON serve stderr empty by default.

### 3.9 B18 — snapshot top metadata
Save `top_modules` via optional `SnapshotManager.save(..., top_modules=...)`; hydrate
`_snapshot_top_modules`; `list_top_modules()` returns it; `top_modules_authoritative()`
false for legacy. Trace snapshot without metadata and no `--top` → `(None, None)`
(unknown), never `[]/false`. Registry fields nullable.

### 3.10 B19 — ambiguity inside the closed contract
The allowlist stays the same four per-signal commands. The **contract document** lists
two admissible codes (`E_SIGNAL_NOT_FOUND`, `E_SIGNAL_AMBIGUOUS`), but the **gate keeps
row-level expectations**: existing not-found rows still require `E_SIGNAL_NOT_FOUND`;
four new ambiguity rows require `E_SIGNAL_AMBIGUOUS` (P2-1, §5.3). Add top-level
`error_code = errors[0].error_code` to evidence/profile; keep `rc=0`. Update the
envelope contract, JSON envelope doc, architecture doc and the 30-row failure manifest.

### 3.11 Carried P221/P222 residuals
- **Vocabulary:** add `E_TARGET_NOT_FOUND→TargetNotFound`,
  `E_FILELIST_NOT_FOUND→FilelistNotFound`, `E_SNAPSHOT_NO_MIG→SnapshotNoMig`,
  `E_SNAPSHOT_NOT_FOUND→SnapshotNotFound`; drop `session._run_handler` `allowed_extra`;
  update `test_p196_2` to `FilelistNotFound`; completeness test.
- **C07:** derive code/message from `TargetNotFoundError`/enum; static assertion that
  no literal `"E_TARGET_NOT_FOUND"` remains under `cli/core/semantic/`.
- **C08:** `loads` envelope + B10 params test.
- **B22:** `_drop_orphan_node` returns early if any node has `parent == node_id`; unit
  test.
- **B23:** `_projection_unknown_payload` copies `truncated/reason/expansions`; A08
  precedence unchanged.

### 3.12 B02 — top-instance parameters
One `session_ops.params_for_instance(tracer, path)`: (1) emitted instances by
`hierarchicalPath`; (2) `compiler.get_root().topInstances` by name/hierarchicalPath;
(3) `[]` only after both miss. Both `params_cmd` and `scope._params_for` call it.
**Scope boundary:** live mode only — a hydrated snapshot has no `compiler.get_root()`
symbol body, so snapshot `params <top>`/`scope.parameters` remains unreachable. That
residual is registered in §11 (owner P224) rather than silently claimed as fixed; the
command must keep returning an explicit "requires live sources" error/empty in snapshot
mode, never a fabricated parameter list.

### 3.13 B09 — controlflow relative names
Before the raw membership check, use `resolve_signal(graph, signal)`: ok → resolved;
ambiguous → `E_SIGNAL_AMBIGUOUS` + candidates; not found → `E_SIGNAL_NOT_FOUND` +
suggestions. Full paths unchanged.

### 3.14 Q04 deep `driver_count` (contract wording + global scope)
`_reconcile_exact_count`: `unique = {ids} - {node_id}`; absent/empty → keep `srcs`;
keep literals-only; else return `len(unique)` (no `min`). **Contract wording is amended
to "distinct exact drivers excluding the target/self node"**: a self-driving row
(`assign y = y | a`) keeps `drivers = [top.a, top.y]` (2) but
`driver_count = 1`, and the card explicitly documents that count ≠ driver-list length
because self is excluded. (Do not silently ship the old "count == len(drivers)"
sentence; C-259/Q04 text must be amended in the same change.)
Matrix: deep `y=s[3]` = 3 (`multi_driver=true`), bitwise `s[3]` = 2, concat =
`len(distinct)` (10 until B04), self-loop = 1 **with list length 2**, unknown = `srcs`.
Re-pin the deep row 1→3 / False→True **and** add the self-loop row pinning both
`driver_count` and `len(drivers)`.

**Global blast radius:** `_reconcile_exact_count` feeds every `driver_count` pin
(`driver_stats_outcome` → `trace.py:531`, `trace_profile.py:457`). Implementation must
enumerate and assert that **no other existing pin changes**: at minimum
`test_p215_4c_typed_first_query.py:265,317,604` (bitwise/direct), profile/evidence rows,
`sim/tests/cli/test_trace_driver_stats.py`, the trace goldens (`trace_filters`,
`trace_batch`, `trace_snapshot`), and the Q04 matrix. Only the deep-transitive row is an
intended change; any other diff is a regression to triage, not a re-pin.

---

## 4. Red-first tests

All under `sim/tests/`; **no skips/xfail/allowlists**.

| File | ID | Core assertions |
|---|---|---|
| `unit/test_p223_request_echo.py` | B10 | drivers/loads/impact `--filelist`: `file is None`, `filelist` present, no `"None"`; `-f`: path/None. |
| `unit/test_p223_verify_failures.py` | B11/B12x | `--signal nosuch` → rc1/okfalse/error_code; missing file → `E_FILE_NOT_FOUND`; `verify structural --checks bogus` → structured failure/unknown, no bare `ValueError` envelope; no `ok=false` without code. |
| `unit/test_p223_consistency_checks.py` | B12 | CLI vs session absent/`[]`/`""`/known/unknown → identical checks/unknown/verified/coverage; CLI empty `[]` **must be verified:false**; order canonical. |
| `unit/test_p223_session_required_args.py` | B13 | missing signal/src/dst/path/claim → `E_INVALID_REQUEST`; never `E_SIGNAL_NOT_FOUND`. |
| `unit/test_p223_claim_required_fields.py` | B14 | each type missing each required field (CLI+session) → `E_INVALID_REQUEST`, **rc=1** (a test helper that assumes rc=0 must be bypassed/rewritten, not just given a new `assert`). |
| `unit/test_p223_snapshot_taxonomy.py` | B15 | list/compare/delete + `--from-snapshot` missing **and live `GraphSession`/`session --serve --from-snapshot nosuch`** → `E_SNAPSHOT_NOT_FOUND`, `retryable=false`, never `E_INVALID_REQUEST`. |
| `unit/test_p223_snapshot_save_path.py` | B16 | PATH+filelist → `ignored_path`; PATH-only works; neither → `E_INVALID_INPUT`. |
| `unit/test_p223_session_serve_quiet.py` | B17 | serve stderr empty; `--verbose` non-empty; stdout JSON-lines. |
| `unit/test_p223_snapshot_top_metadata.py` | B18 | save→load equals live; legacy → `null/null`; multi-top True. |
| `unit/test_p223_ambiguous_contract.py` | B19 | six surfaces: rc0/okfalse, top+errors `E_SIGNAL_AMBIGUOUS`; **existing not-found rows still require `E_SIGNAL_NOT_FOUND`**; dedicated ambiguity rows reject a third code. |
| `unit/test_p223_error_vocabulary.py` | P221 | code↔type completeness; target/filelist/snapshot types; C07 static scan. |
| `unit/test_p223_loads_envelope.py` | C08 | loads envelope keys + params echo. |
| `unit/test_p223_top_params.py` | B02 | `params top` N/W; scope top params; sub-instance unchanged; missing errors; **snapshot mode returns the explicit live-source limitation, not fabricated params** (residual §11). |
| `unit/test_p223_controlflow_relative.py` | B09 | unique relative == full path; ambiguous candidates; unknown suggestions. |
| `unit/test_p223_driver_count_q04.py` | Q04 | deep 3/true, bitwise 2, concat len, self-loop **count=1 and len(drivers)=2** (self-exclusion documented), unknown srcs; global no-other-pin-change list. |
| `unit/test_p223_orphan_parent_ref.py` | B22 | orphan removal keeps a referenced parent. |
| `unit/test_p223_paths_unknown_truncated.py` | B23 | pruned + unsupported → truncated true + reason + unknown. |

### 4.1 P222-B20 variant matrices (extend existing P222 files)
- A02: nested ternary, RHS ≥2 signals (>2-condition pair loop), identical `!x` vs
  `!x`, `always_ff` two-condition → zero contradictions, one legal `[Mutex]`.
- A03: member/array slice consumer stays at member granularity; non-data-edge consumer
  fabricates no load.
- A04: `max_expansions`/deadline keeps its own reason; 51-edge chain →
  `is_reachable=None` + `max_depth_reached`, never false.
- A06: snapshot depth-1 parity; direct literal copy at depth 1 stays exact.
Any new P1 → stop and re-triage; do not weaken the row.

---

## 5. Durable hardening gates

### 5.1 Common (contract)
The B10–B19/C07/C08 tests above; every fixed ID has an assertion that fails on base.

### 5.2 Corner (semantic)
`test_p223_top_params`, `test_p223_controlflow_relative`,
`test_p223_driver_count_q04`, `test_p223_orphan_parent_ref`,
`test_p223_paths_unknown_truncated`.
Positive deferred invariants (not skips):
- B01: minimal_arbiter `loads req_i` stays an explicit unknown (`query_unknown`
  present); never `count=0/precision=bus/query_unknown=null`.
- B03/B05/B06: conservative rows must not fabricate `proven_exclusive_2state` or a
  non-constant driver.
- B21: scalar-bit row stays conservative; no rewritten driver claim.

### 5.3 Error vocabulary / single-site ratchet
`test_p223_error_vocabulary` + the C07 static scan. **Do not widen the existing
not-found assertion.** Keep `tools/check_envelope_contract.py`'s current
`HYBRID_ERROR_CODE = "E_SIGNAL_NOT_FOUND"` check for the existing 26 rows unchanged;
**add four dedicated ambiguity manifest rows** (one per hybrid command:
`drivers`/`loads`/`trace evidence`/`trace profile`) that assert
`E_SIGNAL_AMBIGUOUS` for an ambiguous fixture. The row-level expectation becomes a
per-case code (or a per-case set only for the ambiguity rows), so an ambiguous code
cannot satisfy a not-found row and a third code fails both. **Wire
`--matrix-failure` into `tools/run_gates.sh`** (currently manual); the manifest count
moves from 26 to 30 and the gate must still fail loudly on `NO_FAILURE_INPUT`. The
manifest's static "one case per command" check must be relaxed to "at least one
not-found case per command + one ambiguity case per hybrid command"; otherwise the four
new rows are rejected as duplicates. No row-level allowlist is added.

### 5.4 Long-chain / scale
`regression/test_p223_longchain_visibility.py` generates chains in `tmp_path`:
- 51-edge dataflow → `is_reachable=None`, `truncated=true`, `max_depth_reached`;
  `paths`/`verify claim path` still find it.
- `paths --all/--canonical` beyond default → visible truncation/reason; `--max-depth`
  recovers (B07).
- 500-stage `trace fanin` → explicit error + `ok=false`, never `ok=true` + empty
  without error (B08).
- Diamond determinism (two identical runs, no silent truncation).

### 5.5 Unknown-precedence parity (P222 escape gate)
`regression/test_p223_unknown_precedence_parity.py`: unsupported-projection fixtures
(`mdim2`, `sext2`, param-LHS) at `--depth 1`, no depth, and snapshot mode keep the same
unknown outcome (the class P222 escaped).

### 5.6 CLI/session parity
The B12/B13/B14 tests double as parity gates: same op+input → same ok/error_code.

### 5.7 No silent skips / allowlists
No skip/xfail/new skipif/manifest allowlist for P223 rows; `NO_FAILURE_INPUT` remains a
failure; deferred invariants are positive assertions.

---

## 6. Docs / contract / version

| Artifact | Change |
|---|---|
| `docs/dev/ENVELOPE_FAILURE_CONTRACT.md` | §3 two-code allowlist for the same four commands; §4 wording. |
| `docs/agent/JSON_ENVELOPE_EN.md` | hybrid codes; `E_SNAPSHOT_NOT_FOUND`; checks semantics. |
| `docs/architecture/json_contract_2026-10-31.md` | ambiguous rc/ok/error alignment; snapshot not-found. |
| `docs/agent/ERROR_RUNBOOK_*.md` | snapshot-not-found; missing claim/args = request errors. |
| `docs/dev/SNAPSHOT_SURFACE.md` | additive `top_modules`; legacy unknown. |
| `docs/USER_GUIDE.md` | `params <top>`; snapshot save PATH/`--filelist`; checks. |
| `docs/KNOWN_LIMITATIONS.md` | B01/B03–B06/B08/B21 residuals; B07 boundary; Q04/B22/B23 fixed. |
| `src/sv_query/cli/errors.py` | `ErrorCode.E_SNAPSHOT_NOT_FOUND` (by reference) so `code_for_exception`/`ErrorCode(explicit)` do not fall back to `E_FILE_NOT_FOUND`; vocabulary mirror test. |
| `src/sv_query/cli/_recovery.py` | `E_SNAPSHOT_NOT_FOUND → retryable=false` (plus hint) so the promised flag is produced. |
| `src/sv_query/cli/_registry.py` | nullable top fields; claim required single authority; codes; structural checks semantics. |
| `docs/agent/CAPABILITIES_GENERATED.md`, `docs/INDEX.md` | regenerate/add P223 row (implementation side). |
| `docs/dev/CLAIMS.md` | **C-265** at closure (facts, canonical counts, versions, re-pins, residuals); amend **C-259 C01** wording (P222 closure P2-1: absent = all three; `[]`/`null` = nothing) and the **Q04 `driver_count`** wording (distinct exact drivers **excluding target/self**) — r1 omitted both. |
| `PLAN.md`/`CURRENT_TODO.md` | implementation owner only; design worker must not edit. |

### 6.1 Version/fingerprint
- No bump expected for graph semantics 90, cache, IR 3, snapshot 2.0, fingerprint
  `8343bebc3304`.
- B18 additive: missing key = legacy/unknown; no envelope/graph-schema bump.
- B22 contingency: if `graph_sha` changes, treat as a graph-semantic correction: bump
  `GRAPH_SEMANTICS_VERSION` 90→91 + cache key + one-time baseline regen, enumerate the
  diff in C-265. Current fixtures expected neutral.
- `query_sha` expected neutral (fingerprint queries are `calc_chain`, unaffected by
  these fixes at depth 1). If it changes, stop and re-triage.

### 6.2 Deliberate re-pins (full list; no silent losses)
1. **Correct path:** `sim/tests/regression/test_p218_soundness_negatives.py:90`
   (`test_missing_claim_field_unknown_unverifiable`) → `E_INVALID_REQUEST` (B14). Its
   `_claim` helper at `:34-39` hard-asserts `proc.returncode == 0`; the re-pin must
   **rewrite/bypass the helper for this case** (accept/expect rc=1), not merely change
   the final `assert`. Only this partial-claim literal exists in `sim/tests/` (scanned).
2. `sim/tests/golden/trace_snapshot/snapshot_fanin_type_REG.json` → `top_modules`
   `["uart_top"]`, `top_ambiguous:false` (fresh save; B18); verify only those fields
   change.
3. `test_p215_4c_typed_first_query.py::test_f_stats_unknown_exact_subset` deep row
   `driver_count 1→3`, `multi_driver False→True` (Q04). **Every other `driver_count`
   pin must remain byte-identical:** at least `:265`, `:317`, `:604`, the profile/
   evidence rows, `sim/tests/cli/test_trace_driver_stats.py`, and the three trace
   goldens; enumerate them in the WIP diff and assert no unintended diff.
4. `test_p196_2_stdio_envelopes.py::test_startup_failure_is_structured`
   `HandlerFailed → FilelistNotFound`.
5. Existing `test_cli_layering::test_snapshot_save_filelist_json` stays green;
   `ignored_path` is additive.
6. B15: existing snapshot missing-tag tests that assert `E_INVALID_REQUEST`/`E_INVALID_INPUT`
   are re-pinned to `E_SNAPSHOT_NOT_FOUND`; add the live `GraphSession`/serve row. No
   other snapshot-invalid-version/kind pin changes.
7. B02: **no pin change for live mode**; the snapshot `params top` residual stays an
   explicit limitation (no new green claim).

---

## 7. Task card / phases / completion

**Item:** P223 low-risk triage + hardening (final closure). Pre-req P222 satisfied.
Independent review mandatory (semantic/session/snapshot/verification changes).

### Phase 1 — contract/envelope pack
B10–B19, carried vocabulary, C07, C08, B22, B23. Red-first tests; docs/contracts/schema
in the same batch. Targeted tests + affected regressions + static gates.

### Phase 2 — semantic quick pack
B02, B09, Q04, B20 matrices. Red-first; re-run semantics + snapshot goldens; confirm
fingerprint neutral.

### Phase 3 — hardening + closure
Install §5 gates (incl. `run_gates.sh` wiring), docs §6, capabilities regen, then:
1. freeze the tree; run full `bash tools/run_gates.sh` (`-p no:randomly`); record log sha;
2. independent read-only closure review against the frozen SHA;
3. fix P0/P1 and re-review; **max two review rounds**;
4. add C-265, INDEX row, PLAN/CURRENT_TODO closure markers (implementation side).

### Completion criteria
- All 19 IDs dispositioned; every fixed ID has a red-first failing-on-base test.
- CLI/session parity for checks, required args, claim validation.
- One code per snapshot-missing; one ambiguous failure class; no `ok=false` without
  `error_code` in touched commands.
- No silent skips/allowlists; envelope contract gate wired and green.
- Full canonical + static green on frozen tree; independent review P0=0/P1=0 (P2s
  recorded/owned); C-265 added.
- No version/fingerprint bump unless B22 actually changes the graph payload.

### Split policy (pre-committed, not only after two rounds)
Phase 2 (B02/B09/Q04/B20) is a **separately landable commit batch**. Pre-commit:
- if the Phase-1 WIP review returns any P0/P1, Phase 2 moves to P224 **immediately**
  (no waiting for round 2), because its semantic re-pins would otherwise compete with
  contract fixes for the review budget;
- if Phase 1 is green on its first WIP review, Phase 2 proceeds inside P223;
- Phase 3 (gates/docs/full canonical) always follows whichever subset landed.
Keep P223 = the landed subset + Phase 3 hardening/gates. Move the remainder and all
deferrals into a new **P224** leaf "semantic precision + dynamic-read modelling"; do
not ship half of Phase 1. Implementation owner records the split in PLAN.

**B22 isolation:** land B22 last in Phase 1 and run the fingerprint before/after it
alone, so the only possible `GRAPH_SEMANTICS_VERSION` bump is quarantined from the
contract pack.

---

## 8. Closure gates / independent review
- Required gate: `bash tools/run_gates.sh` on the frozen tree; record log sha.
- Independent review: read-only, frozen SHA, targeted probes; P0/P1 → fix + re-review;
  no close before P0=0/P1=0.
- Closure artifacts: `docs/validation/reviews/<sha>_p223_{design,wip,closure}.md`,
  C-265, todos updated. Docs-only addendum may skip full canonical per
  RELEASE_DISCIPLINE.
- Evidence: base red logs, frozen green logs, probes per fixed ID, fingerprint output.

---

## 9. Risks / regressions

| Risk | Mitigation |
|---|---|
| B12 changes CLI `--checks ""`/`bogus` from rc1 to `ok=true` + none/unknown. | Documented session contract; parity tests; manifest failure uses missing file, not checks. |
| B14 re-pins a P218 soundness pin. | Required presence is a request error per `claim_schema`; valid claims unchanged; recorded in C-265. |
| B18 changes snapshot metadata + one golden. | Additive + tri-state; legacy explicit `null`; refresh only the snapshot golden. |
| B19 looks like widening tolerance. | Closed set of codes, same four per-signal commands; gate rejects a third; architecture doc already defines it. |
| Q04 overcounts expanded bits / undercounts self-loops. | Matrix + self-exclusion; B04 owns granularity until P224. |
| B22 changes the graph payload. | Fingerprint first; documented bump contingency; no silent refresh. |
| Docs drift. | Same-commit doc pack; `check_docs --strict`, `check_agent_docs`, generated-capabilities checks. |
| B20 rows expose new defects. | Stop-and-re-triage; defer rather than local-patch; never weaken a row. |

---

## 10. What is NOT fixed
- B01 dynamic-read classification/completeness (still explicit unknown; consistency may
  stay incomplete because consumers are unmodelled).
- B03 bit-ternary conditions; B04 concat granularity; B05 constant-false ternary; B06
  shift-fill constants; B08 iterative fanin; B21 scalar constant-fold.
- B07 default path depth (no-action; visible truncation + `--max-depth`).
- **B02 snapshot mode:** top-module parameters stay unreachable without live symbol
  bodies; registered to P224 (§11). Live mode is fixed.
- **Audit "parity observations" are not defects:** session `paths` omitting
  `src_resolved/dst_resolved/bits`, session `dataflow` returning a narrower payload,
  and `session --request` ignoring filelist are documented/in-scope-known; P223 does
  not change them (closes the register-vs-audit gap).
- `verify structural` is fixed only for the same-class checks/error-code defect (B12x);
  its symmetry semantics are unchanged.
- P222 A01–A08 are closed and not reopened. P216 remains external-blocked.

---

## 11. Remaining residuals / future

| Residual | Owner | Note |
|---|---|---|
| B01 + dynamic-read consumer modelling | P224 | Needs a modelling decision, not a label change. |
| B03/B04/B05/B06/B21 constant-folding/projection authority | P224 | One shared authority. |
| B08 iterative deep traversal | P224 | Explicit error meanwhile. |
| B02 snapshot `params <top>` / `scope.parameters` | P224 | No symbol bodies after hydration; live mode fixed, snapshot mode explicitly limited. |
| B07 default-depth sizing | P224 (optional) | Revisit only with a measured perf budget. |
| `is_dynamic_index` string heuristic (numeric base literals like `32'd55:12` marked dynamic; duplicate implementations in `query_provenance`/`trace_common`) | P224 | Rule 15/16 audit item; not silently changed here. |
| P216 external-blocked inputs | P216 | Unchanged. |

---

## 12. Boundary notes
- Design worker honours: no source/tests/tools/PLAN/CURRENT_TODO/CLAIMS/INDEX edits, no
  commit.
- B01 and B07 are "low-risk" in the register, but this card refuses a cosmetic fix
  where correctness cannot be established (AGENTS rule 16: no patch-style fixes;
  explicit unknown over a false fact).
- The two-round cap is honoured; the split above is the pre-agreed escape if Phase 1 is
  not closable.

---

## 13. Feasibility probes (read-only, @ e868a357)
All with `PYTHONPATH=src python3 run_cli.py … --json`, fixtures `/tmp/p223probe/`,
`SVQ_CACHE_DIR=/tmp`.

| ID | Observed |
|---|---|
| B01 | `loads arb_inst.req_i --depth 1` → `precision unknown/count 0/unknown_layout`; children marker `dynamic_index`, layout `unknown_layout`; consistency reciprocity unknown at that node. |
| B02 | `params top` → `ok:false "instance not found"`; `scope top` → `parameters: []`; `root.topInstances` exposes `top` with N=4/W=8. |
| B04 | `drivers y_concat` → 10 drivers incl. `a[0..3]` + `a[3:0]`. |
| B05 | `drivers y_c0` → both `a` and `b[7:4]`. |
| B06 | `drivers yshl[0]`/`yshr[7]` → `[]`, bit, no unknown. |
| B09 | `controlflow analyze y` → `ok:false "signal not found"`; full path works. |
| B10 | `drivers … --filelist` → `"file":"None"`, no `filelist`. |
| B11 | `verify consistency --checks ""` → rc1/okfalse, no `error_code`. |
| B12 | CLI rejects unknown checks rc1; session returns `unknown_checks`. |
| B13 | session `{"op":"drivers"}` → `E_SIGNAL_NOT_FOUND` for `'None'`. |
| B14 | CLI `{"type":"driver"}` → `ok:true/unknown/unverifiable`; session missing claim object → `E_INVALID_REQUEST`. |
| B15 | `snapshot list nosuchtag` → `E_INVALID_REQUEST`; `--from-snapshot nosuchsnap` → `E_INVALID_INPUT`, retryable true; `GraphSession(from_snapshot=…)` raises plain `ValueError` → serve maps `E_INVALID_REQUEST`. |
| B16 | `snapshot save /definitely/not/a/path --filelist …` → `ok:true`. |
| B17 | serve stderr 71 bytes `[Phase 4] …`; stdout JSON. |
| B18 | snapshot trace → `top_ambiguous:false/top_modules:[]`; live multi-top → true/two tops. |
| B19 | `drivers data_i` → rc0, top+errors `E_SIGNAL_AMBIGUOUS`. |
| B22 | code inspection: only edge check in `_drop_orphan_node`. |
| B23 | code inspection: `truncated:false` hardcoded; callers hold `result.truncated`. |
| Q04 | deep `y=s[3]` → 3 drivers, `driver_count 1`; golden `count_q` row 2 items incl. self, count 1; self-loop `y=y|a` → drivers `[a,y]` (2), count 1 (self excluded; contract wording must say so). |
| Vocab | `errors.py` sets omit target/filelist/snapshot; `allowed_extra` fallback. |
| Fingerprint | queries are `calc_chain` only (`tools/check_graph_fingerprint.py:100-105`) → expected neutral. |

---

## 14. Design-review readiness

- [x] All 19 lows + carried residuals triaged with decision/priority/root cause.
- [x] Selected fixes have red-first tests and one shared authority per rule.
- [x] Durable common/corner/long-chain/error-vocabulary gates with wiring; no silent
      skips/allowlists.
- [x] Version/fingerprint stance + deliberate re-pins.
- [x] Phases, completion, closure gates, risks, residuals, NOT-fixed list.
- [x] Split policy (pre-committed Phase-2 split on first Phase-1 P0/P1).
- [x] Read-only feasibility probes; no repo edits; no commit.

**No open questions remain:** r1's three questions are now **recorded decisions**
(§0.1): B12 unifies on the session pass-through + shared summary; B16 stays non-fatal
with `ignored_path`; B19 keeps `rc=0` with a two-code closed allowlist and four
dedicated ambiguity rows.

---

## 15. Design review r1 disposition (r2 changes)

| Review ID | r2 disposition |
|---|---|
| **P1-1** B15 live session callsite | **Closed:** §3.6 now names `GraphSession.__init__` (`graph_session.py:71`) and `_serve` (`session_cmd.py:71-75`), centralises the raise in `SnapshotManager.load`/`_load_tracer_from_snapshot`, and adds the live `GraphSession`/`session --serve --from-snapshot` case to `test_p223_snapshot_taxonomy.py`. |
| **P2-1** B19 gate widening | **Closed:** §5.3 keeps the existing 26-row `E_SIGNAL_NOT_FOUND` assertion and adds four dedicated ambiguity rows (manifest 26→30); no row accepts both codes. |
| **P2-2** B14 re-pin path/helper | **Closed:** §6.2 item 1 corrects to `sim/tests/regression/test_p218_soundness_negatives.py:90` and requires rewriting/bypassing the `_claim` helper's rc=0 assertion; the test table also states rc=1. |
| **P2-3** B12 summary/order | **Closed:** §3.3/§4 now require CLI to embed `session_ops._consistency_summary` (empty `[]` ⇒ verified false), canonical order wins, and a parity test; §0.1 records the decision. |
| **P2-4** B15 ErrorCode/_recovery | **Closed:** §3.6 and §6 table add `cli/errors.ErrorCode.E_SNAPSHOT_NOT_FOUND` and the `cli/_recovery` `retryable=false` entry. |
| **P2-5** Q04 self mismatch | **Closed:** §3.14 amends the contract wording to "distinct exact drivers excluding target/self"; the test pins self-loop `count=1` **and** `len(drivers)=2`; C-259 wording is updated in the doc list. |
| **P2-6** Q04 global blast radius | **Closed:** §3.14/§6.2 enumerate all other `driver_count` pins (`test_p215_4c:265,317,604`, profile/evidence, `test_trace_driver_stats`, three goldens) and require an explicit no-other-diff assertion. |
| **P2-7** B02 snapshot residual | **Closed:** §3.12 scope boundary + §10/§11 register the snapshot top-params residual (P224); live mode is the only claimed fix. |
| **P2-8** `verify structural` same class | **Closed:** B12x row in §1 and §3.3a extend the shared checks/error-code authority to `symmetry`; `test_p223_verify_failures.py` covers it. |
| **P3 thesis miscount** | **Closed:** "Twelve" → "Ten" (B10–B19); B02/B09 called out as resolution/query fixes. |
| **P3 duplicate closure bookkeeping** | **Closed:** §1 now names C-259 C01 wording, INDEX/PLAN markers, and the WIP-delta residual separately; C-259 C01 is in the §6 doc list. |
| **P3 path citations** | **Closed:** corrected `trace/core/builder/passes/instances.py`, `trace_common.py:1413`, `src/sv_query/trace/core/bit_mapping.py`, and the `trace.py` params-block anchors. |
| **P3 parity observations** | **Closed:** §10 records the three audit parity observations as documented/not-defects, out of P223 scope. |
| **Scope/size recommendation** | **Closed:** §7 now pre-commits Phase 2 to P224 on the first Phase-1 P0/P1 (not only after two rounds), and isolates B22 last for fingerprint/bump quarantine. |


**Closure correction (2026-12-26)**: Q04 implementation keeps `min(structural srcs, distinct exact)` after self-exclusion and literal-only multiplicity; it uses distinct exact only when a multi-bit target direct driver source is a bit-select expanded through its parent bus. The earlier “no min” wording is superseded by the full-canonical fix and C-265.
