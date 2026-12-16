# Iteration Summary — P215.3.3b

| Iteration | Purpose | Controlled change | Result | Key evidence | Decision |
|---|---|---|---|---|---|
| 00 | Baseline (P215.3.3a) | None; cited prior full gate at HEAD `3c3a0d8c` | PASS | P215.3.3a gate P215.3.3a gate baseline (counts in docs/INDEX); cache 5.14 / graph 71; historical log `/tmp/gate_p215_3_3a_final1.log` sha256 `2d408cd4…` | Start from the approved design |
| 01 | Initial strict-layout implementation | Strict whole-symbol layout, explicit unknown, placeholder repair, port/internal backfill | FAIL | 7 targeted failures then canonical 4104 successful / 18 failed (log `/tmp/p215_3_3b_pytest1.log`); failures exposed select/port boundary and scanner count | Narrow declaration ownership boundary; preserve legacy select/port placeholders |
| 02 | Boundary correction | Keep selected/element legacy placeholders, skip generic repair for port nodes, declareType-only normalized `_symbol_layout`, scanner 2717, refresh measured graph baselines/fingerprint | PASS | Canonical canonical successful / 0 failed / 126 deselected / 35 subtests (log `/tmp/p215_3_3b_pytest2.log`); scanner 2717/10/0; fingerprint `2ed313513764` | Independent WIP/closure review and frozen full gate remain |

Task card: `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md` (`arch_update`, max 8 implementation attempts; current 2/8).
