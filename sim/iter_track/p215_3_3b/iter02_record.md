# Iteration 02

## Purpose

Test whether preserving selected/element and port placeholders while applying explicit unknown to whole declarations produces a clean canonical run.

## Conditions

- Project/PRD: sv_query P215.3.3b, profile `arch_update`.
- HEAD/build/C-model: `3c3a0d8c` plus boundary-corrected working implementation.
- Simulator and dependency versions: Python 3.11, pyslang v11, project dependency set.
- Testlist/case/seed: canonical suite `sim/tests/ -m "not opensource"`.
- Source changes: preserve selected/element legacy placeholders; generic repair excludes `is_port`; declaredType-only `_symbol_layout` with width-None normalization; scanner baseline 2717; measured graph baselines/fingerprint.
- Compile options: not applicable.
- Run options: `-q -p no:randomly`.

## Check Method

- Evidence command or observation: `python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly`; evidence log `/tmp/p215_3_3b_pytest2.log`.
- Pass criteria: zero failed canonical tests; new P215.3.3b tests pass; static gates pass.
- Failure criteria: any canonical failure or an explicit-unknown control regression.

## Result

PASS — canonical successful / 0 failed / 126 deselected / 35 subtests. Focused P215.3.3b tests: 11 passed. Scanner 2717 findings / 10 allowed / 0 new; fingerprint PASS `2ed313513764`.

## Findings

The explicit-unknown contract now applies to whole declaration references while P215.3.2e (selected/element) and P215.3.3d (port) keep their registered ownership. P215.3.3b still needs independent WIP/closure review and the final frozen full gate; the working tree must not claim closure before those.
