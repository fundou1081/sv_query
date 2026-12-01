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

## Workstreams

| ID | Scope | Must prove |
|---|---|---|
| P200.1 | verification authority | `bit` only data edges; `driver` bit-base fallback => unknown; strict boolean claim fields; CLI/session parity |
| P200.2 | bit mapping | constant part-select offset, narrow RHS zero-extension, overlapping slices, bit driver_count/multi_driver |
| P200.3 | struct assignment | packed member offsets, not member names; no false driver/verified |
| P200.4 | evidence provenance | resolve assignments in the correct module; `--chain` data edges only |
| P200.5 | event order | identify clock/reset from guard/edge semantics, not first event position |
| P200.6 | syntax diagnostics | malformed RTL fatal `E_ELABORATION_FAILED`, never `ok:true` partial graph |
| P200.7 | filelist semantics | `+define+` applied; preprocess parity across commands; comma incdir; missing entries structured |
| P200.8 | session contract | scope parameters, `$root`, invalid claim type, error envelopes match CLI |
| P200.9 | snapshot/JSON safety | no prompts in JSON, structured missing errors, skipped files visible, version validation |
| P200.10 | cache determinism/key | fanin independent of hit/order; UVM include dirs in key; eviction only own files |
| P200.11 | control/dataflow | control edges not conditional drivers; register-boundary latency; budgeted timeout; per-path conditions; path dedupe; no fabricated impact path |
| P200.12 | P2 hardening | broad-except gate scope, clock name heuristic, edge dedup key, duplicate path APIs, config packaging |
| P200.13 | claims/docs/CI | C-26/C-39/C-58/C-104, paths canonical wording, FILELIST docs, dependency/CI pins |
| P200.14 | 0.3.11 release gate | full gate, real projects, version bump, wheel smoke, independent release review |

## Order

1. P200.1–P200.3 (false verified / wrong bit/struct answers).
2. P200.4–P200.5 (wrong evidence/clock).
3. P200.6–P200.7 (input semantics).
4. P200.8–P200.10 (JSON/session/cache).
5. P200.11 (control/dataflow).
6. P200.12–P200.13 (smells/claims).
7. P200.14 release gate.

## Exit criteria

- Every P0/P1 repro in the audit is either fixed or explicitly downgraded with
  user approval; no false `verified`.
- Canonical gate green; new regression tests fail on 0.3.10.
- P199 reset/CDC/scanner guarantees remain green.
- Independent worker review archived; no open P0/P1.
- 0.3.11 published only after release review.
