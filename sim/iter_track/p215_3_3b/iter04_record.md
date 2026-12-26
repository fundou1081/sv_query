# Iteration 04

## Purpose

Test the design-addendum recommended narrowing: DriverRef checks only declaration-authority endpoints and claim-relevant refs, preserving known node-authority claims.

## Conditions

- Project/PRD: sv_query P215.3.3b, profile `arch_update`.
- HEAD/build/C-model: `50a72f1f` (narrowed guard; design-approved parent `3c3a0d8c`).
- Simulator and dependency versions: Python 3.11, pyslang v11, project dependency set.
- Testlist/case/seed: P215.3.3b, P215.4a/b, P215.3.2d, build-identity and claims tests.
- Source changes: narrowed `_claim_has_unknown_driver_ref`; declaration-authority predicate; reverted P215.4a/b claim expectations; 22-test P215.3.3b file; C-246 and PLAN revision 7 registration.
- Compile options: not applicable.
- Run options: `-q -p no:randomly`.

## Check Method

- Evidence command or observation: `python3 -m pytest sim/tests/unit/test_p215_3_3b_explicit_unknown.py sim/tests/unit/test_p215_4a_query_provenance.py sim/tests/unit/test_p215_4b_residuals.py sim/tests/unit/test_p215_3_2d_constant_repeat.py sim/tests/unit/test_p194_2a_build_identity.py sim/tests/unit/test_p200_13_claims_docs.py -q -p no:randomly`.
- Pass criteria: all targeted tests pass; known P215.3.2d/SPI/P215.4 claims retain statuses; real-port false-verified remains unknown.
- Failure criteria: any known-node claim becomes unknown or the real-port claim verifies.

## Result

PASS (targeted) — 113 passed; the final frozen canonical gate is still pending and must be run after docs/plan/docs closure.

## Findings

The narrowed guard preserves known-node authority and closes the real-port false-verified. Expression/per-ref metadata remains P215.3.2e. Final design re-review and frozen full gate remain; this record is not closure evidence.
