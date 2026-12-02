# P200 — 0.3.11 audit-fix plan

**Created**: 2026-12-01
**Source**: four independent read-only audits of 0.3.10 (HEAD `87681472`).
**Verdict**: no P0, 20 deduped P1, multiple P2 smells; 0.3.10 is immutable.
**Target**: 0.3.11 hotfix, followed by independent release review.

## Principles

- Fix false verified / wrong-answer defects before smells.
- Every P1 gets a minimal regression fixture that fails on 0.3.10.
- One semantic implementation; no name-based reset/clock/CDC/type inference.
- No repair by weakening `unknown` into `verified`; when proof is missing, return
  `unknown` with a machine-readable reason.
- 0.3.10 is not retagged or overwritten.

## Architecture boundaries

These are the shared boundaries required to prevent recurrence; they are
implemented inside the listed P200 items, not as a separate rewrite:

1. **ClaimEvaluator** (P200.1): one schema/resolver/edge-policy/verdict path for
   CLI, GraphSession, and all claim types.
2. **BitProjection + PackedLayout** (P200.2/P200.3): reuse `bit_mapping.py` /
   expression IR as the only bit-projection implementation; one canonical
   declared-index/LSB-offset coordinate; constants and zero/sign extension are
   explicit `BitSource` values.
3. **CompilationPlan** (P200.7): one input model for sources, include dirs,
   defines, preprocessing, timescale, top modules, missing entries; cache key
   derived from it.
4. **QueryService + Envelope** (P200.8/P200.9): CLI and GraphSession call the
   same scope/instances/verify functions and the same error/JSON writer.
5. **Deterministic graph** (P200.10): canonical node/edge order, stable edge
   identity including clock_domain/source_location/bit_slice/condition_chain,
   order-independent query results.

## Workstreams

| ID | Scope | Must prove |
|---|---|---|
| P200.1 | verification authority (ClaimEvaluator) | `bit` only data edges; `driver` bit-base fallback => unknown; strict boolean claim fields; CLI/session parity |
| P200.2 | bit mapping (BitProjection) | constant part-select offset, narrow RHS zero-extension, overlapping slices, bit driver_count/multi_driver |
| P200.3 | struct assignment (PackedLayout) | packed member offsets, not member names; no false driver/verified |
| P200.4 | evidence provenance | resolve assignments in the correct module; `--chain` data edges only |
| P200.5 | event order | identify clock/reset from guard/edge semantics, not first event position |
| P200.6 | syntax diagnostics | malformed RTL fatal `E_ELABORATION_FAILED`, never `ok:true` partial graph |
| P200.7 | filelist semantics (CompilationPlan) | `+define+` applied to RTL preprocessing (including `ifdef`); preprocess parity across commands; comma incdir; missing entries structured |
| P200.8 | session contract (QueryService) | scope parameters, `$root`, invalid claim type, error envelopes match CLI |
| P200.9 | snapshot/JSON safety | no prompts in JSON, structured missing errors, skipped files visible, version validation |
| P200.10 | deterministic graph/cache | fanin independent of hit/order; UVM include dirs in key; eviction only own files |
| P200.11 | control/dataflow | control edges not conditional drivers; register-boundary latency; budgeted timeout; per-path conditions; path dedupe; no fabricated impact path |
| P200.12 | P2 hardening | broad-except gate scope, clock name heuristic, edge dedup key, duplicate path APIs, config packaging |
| P200.13 | claims/docs/CI | C-26/C-39/C-58/C-104, paths canonical wording, FILELIST docs, dependency/CI pins |
| P200.14 | 0.3.11 release gate | full gate, real projects, version bump, wheel smoke, independent release review |

## Issue/test register

Every audited finding has an ID and a planned regression test:

[docs/dev/P200_ISSUES.md](P200_ISSUES.md)

Rules: the issue repro is the test; it must fail on 0.3.10 and pass after the
fix; tests are added per P200 item, not all upfront.

## Resolved decisions (2026-12-01)

- `+define+` is **RTL preprocessing**: defines must reach the preprocessor,
  including `ifdef`; filelist variable expansion alone is insufficient.
- `verify bit` **allows bus→bit data edges**. Control edges are never proof;
  missing bit nodes/`bit_base_fallback` remain `unknown`.
- **0.3.11 fixes all P200.1–P200.13** in one release; P200.14 gates it.

## Order

1. P200.1–P200.3 (false verified / wrong bit/struct answers).
2. P200.4–P200.5 (wrong evidence/clock).
3. P200.6–P200.7 (input semantics).
4. P200.8–P200.10 (JSON/session/cache).
5. P200.11 (control/dataflow).
6. P200.12–P200.13 (smells/claims).
7. P200.14 release gate.

## Architecture acceptance

- No CLI/session/standard path may reimplement claim, scope, or bit projection
  logic outside the five boundaries.
- Any fallback must carry `status=unknown` / `coarse_fallback`; no fabricated
  bit/verified result.
- Existing P199 reset/CDC/scanner guarantees remain green.

## Exit criteria

- Every P0/P1 repro in the audit is either fixed or explicitly downgraded with
  user approval; no false `verified`.
- Canonical gate green; new regression tests fail on 0.3.10.
- P199 reset/CDC/scanner guarantees remain green.
- Independent worker review archived; no open P0/P1.
- 0.3.11 published only after release review. ✅ tag `v0.3.11` (3065ab35), release workflow 46935763327, PyPI latest 0.3.11.

## After 0.3.11 (P201, planned)

P200 closes the audit findings; it is not evidence that no semantic gaps
remain. The next phase is deliberately empirical:

1. **P201.1 real-project closure** — repair CVA6/openofdm/neorv32 filelists and
   run stats/drivers/paths/dataflow/verify on at least four real projects.
2. **P201.2 differential oracle** — compare bit/struct/dataflow/latency answers
   against Verilator/iverilog or external simulation, not only golden JSON.
3. **P201.3 residual P2 semantics** — gated clocks, nested generate-local
   structs, snapshot root children, cross-file `` `define `` guard.
4. **P201.4 agent blind trials** — score false-verified and evidence
   reproducibility on real RTL queries.
5. **P201.5 0.3.12 release gate** — full gate, wheel smoke, independent review.

No full re-audit of already-reviewed P200 code is planned; reviews target
changed surfaces and the new empirical failures.
