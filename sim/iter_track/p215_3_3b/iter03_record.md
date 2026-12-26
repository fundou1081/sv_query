# Iteration 03

## Purpose

Close the WIP-round-1 P1 findings (DriverRef query guard and approved signed-fill precedence) while restoring the shared symbol-type source.

## Conditions

- Project/PRD: sv_query P215.3.3b, profile `arch_update`.
- HEAD/build/C-model: `46b0d9f8` (WIP fix commit; design-approved parent `3c3a0d8c`).
- Simulator and dependency versions: Python 3.11, pyslang v11, project dependency set.
- Testlist/case/seed: canonical plus P215.3.2d/SPI claim controls.
- Source changes: ref-wide DriverRef guard, approved signed-fill restoration, unified `_symbol_type`, P215.4a/P215.4b claim updates, 19-test file.
- Compile options: not applicable.
- Run options: `-q -p no:randomly`.

## Check Method

- Evidence command or observation: design addendum inspection and canonical run log `/tmp/p215_3_3b_pytest3.log`.
- Pass criteria: zero canonical failures; design addendum accepts the driver-claim contract.
- Failure criteria: known-node claims become unknown or design addendum rejects the new query axis.

## Result

FAIL — canonical 4123 successful / 7 failed (six P215.3.2d claims and SPI synthetic); design addendum NOT READY P0=0/P1=2/P2=4. The ref-wide guard was rejected as a new query axis and full-suite-red.

## Findings

Known non-port declarations with expression/per-ref width-None metadata are not declaration-layout unknown. The guard must be narrowed to declaration-authority endpoints and claim-relevant refs; per-ref metadata remains P215.3.2e. Next decision: narrow the guard, not update seven historical known claims.
