# P199.25 CDC retention decision

**Date**: 2026-11-30
**Status**: executed in P199.26 (2026-11-30)
**Decision**: **remove CDC conclusion surfaces from core/exp audit**; keep only
clock-domain edge metadata used by profile/dataflow.

## 1. Current surface

| Surface | Status | Evidence |
|---|---|---|
| `audit --checks cdc` | exp command section | `src/sv_query/cli/core/semantic/audit.py`; `analysis/audit.py` `CHECKS` |
| Dedicated `cdc` CLI | already retired | `docs/USER_GUIDE.md`, `sim/tests/unit/test_skill_surface.py` |
| `UnifiedTracer.trace_clock_domain()` | Python API, no CLI | `unified_tracer.py` |
| `UnifiedTracer.check_cdc_violations()` | Python API, no CLI | `unified_tracer.py` |
| `ClockDomainTracer` | core export | `trace/core/query/clock_domain.py`, re-exported by `trace/__init__.py` |
| `format_cdc_human()` | dead helper | `cli/_evidence_helpers.py`, no caller |
| CLAIMS row | none | `docs/dev/CLAIMS.md` |
| Current docs | no independent CDC guarantee | `USER_GUIDE`; `EXP_IDEAS` #9 still advertises `audit → cdc` |

## 2. Heuristic dependencies

- `analysis/audit.py`: `_SYNC_RE = sync|ff2|meta|cdc|async` and
  `_has_sync_between()` walks up to 6 graph hops and reports a synchronizer hint
  from the **node name**.
- `query/clock_domain.py`: `_assess_risk()` uses `"sync" in edge.dst.lower()`;
  `check_cdc_violations()` turns low confidence into "CDC violation".
- Clock-domain propagation is graph-based, but domain identity still depends on
  clock/edge metadata produced by name-sensitive extraction (P199.27 scope).
- No two-flop semantic proof exists: a name hint is not a synchronizer proof, and
  absence of a hint is not a CDC violation.

## 3. Test / consumer inventory

- `sim/tests/regression/test_audit_checks.py::test_cdc_candidate` asserts
  `audit["sections"]["cdc"]`.
- `sim/tests/integration/test_cdc.py`, `test_cdc_multiclock.py`,
  `test_reset_edge.py`, `test_port_reg_detection.py` exercise
  `ClockDomainTracer` / `UnifiedTracer.trace_clock_domain`.
- `sim/tests/integration/test_human_output.py`,
  `test_pyslang_v11_cli_smoke.py` reference the retired cdc CLI path.
- `sim/tests/unit/test_mutation_faults.py::test_cdc_bypass_mutation` is a
  dataflow mutation named "cdc"; it does not consume CDC API.
- `format_cdc_human()` has no production caller.

## 4. Decision

1. Remove `cdc` from `CHECKS`, `audit --checks` help/default, and
   `analysis.audit.check_cdc` / `_SYNC_RE` / `_has_sync_between`.
2. Remove `ClockDomainTracer`, `trace_clock_domain()`,
   `check_cdc_violations()`, and their core/package exports.
3. Delete dead `format_cdc_human()`.
4. Delete/rewrite CDC tests so no test claims CDC conclusions.
5. Update `EXP_IDEAS` #9, `USER_GUIDE`, `CHANGELOG`, and any `audit` examples to
   say CDC was removed because it was a name-based candidate, not a proof.
6. Keep `TraceEdge.clock_domain` metadata: it is consumed by `trace profile`,
   `dataflow`, and path timing display. It is not a CDC conclusion.

## 5. User-visible result after P199.26

```text
audit --checks cdc
  -> structured unknown-check error (available checks no longer include cdc)

audit (default)
  -> sections have no "cdc" key

Python
  -> ClockDomainTracer / trace_clock_domain / check_cdc_violations absent
```

No existing CLAIMS entry is removed because none claims CDC.

## 6. Residual

- Clock/domain **metadata** remains; clock name heuristics are P199.27.
- No replacement CDC proof is added. A future CDC feature needs semantic
  synchronizer detection, a confidence contract, tests, and independent review.
