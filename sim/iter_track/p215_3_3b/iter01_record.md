# Iteration 01

## Purpose

Test whether the strict whole-symbol layout implementation closes fabricated declaration widths without changing non-declaration select/port owners.

## Conditions

- Project/PRD: sv_query P215.3.3b, profile `arch_update`.
- HEAD/build/C-model: `3c3a0d8c` plus working implementation.
- Simulator and dependency versions: Python 3.11, pyslang v11, project dependency set.
- Testlist/case/seed: canonical suite `sim/tests/ -m "not opensource"`.
- Source changes: initial strict-layout implementation across resolver, assign/wire_init/net, generic helper, bit-select backfill, query guard, cache versions, tests.
- Compile options: not applicable.
- Run options: `-q -p no:randomly`.

## Check Method

- Evidence command or observation: first targeted run (7 failures) then `python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly`; evidence log `/tmp/p215_3_3b_pytest1.log`.
- Pass criteria: zero failed canonical tests and expected matrix controls.
- Failure criteria: any canonical failure, including behavior weakened outside the task.

## Result

FAIL — canonical run: 4104 successful / 18 failed / 126 deselected / 35 subtests. Failures exposed port/select boundary, ascending part-select mapping, type-layout raw helper, and scanner count changes.

## Findings

The implementation correctly turned unresolved whole declarations into `None`, but treating trailing select/element references as whole declarations changed existing P197/P198/P208/P215.4b semantics. Port nodes were also being repaired by the generic declaration helper, changing ascending port mapping owned by P215.3.3d. The next action was to narrow the ownership boundary, not to refresh goldens or skip tests.
