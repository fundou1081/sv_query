# P202 — external FSDB-integration issue register

Issues reported from a real Ibex / FSDB integration session. This register is
the single summary; detailed repros belong in the linked validation docs.
No user RTL/project files are modified.

| ID | Sev | Issue | Status / plan |
|---|---|---|---|
| P202-A1 | P2 | `--no-preprocess` is documented for line-number work but is accepted by only part of the command surface; `PREPROCESS_OPTION` is unused and options are duplicated inline | ✅ fixed for the 25 core/public tracer commands in P202.2; hidden/exp commands are outside the claim |
| P202-A2 | P1 | Ibex filelist fails with `unknown macro ASSERT_KNOWN`; root cause: function-like macros were not shared across per-source syntax trees | ✅ fixed — P202.5, 8 tests (comments/undef/conflicts/line reset/formatting) |
| P202-A3 | P2 | `not_found` suggestions rank by leaf name only; correct same-subtree candidates are pushed out by common CSR names | ✅ fixed — P202.3, `test_p202_3_suggestions.py` |
| P202-A4 | P1 | instance output port connection is attached to a generate-scope net instead of the declared parent net, so `drivers` returns 0 for `fetch_rdata` | ✅ fixed — `d3660ad4`, graph semantics 41, `test_p202_connection_scope.py` |
| P202-A5 | P1 (discipline) | `drivers count=0` must not be reported as "undriven"; CLOCK/RESET, controlflow, bit-precision and DUT-boundary cases are intentional boundaries | ✅ documented — query protocol / KNOWN_LIMITATIONS |
| P202-A6 | P1 (same class as A4) | Ibex had 41 pairs of same-net nodes split between parent and generate scopes; instance array named like its generate block also split paths | ✅ fixed — P202.6, `test_instance_array_named_like_generate_block`; Ibex 41-pair count still not independently reproduced |

## Not bugs (documented boundaries)

- **controlflow conditions**: `rdata_offset_q` selecting `rdata_w_ext` is a
  control condition, not a data driver; use `controlflow analyze`.
- **CLOCK/RESET**: excluded from data drivers by design; `--include-clock` /
  `--include-reset` exist only where documented.
- **bit precision**: `drivers` may return `data_rdata_i[7:0]` rather than the
  whole bus; that is precision, not a missing signal.
- **DUT boundary**: `ibex_core.instr_rdata_i` / `data_rdata_i` are top-level
  inputs driven by the testbench, outside the compiled design.

## Reverse-verification note

The reporter's strict Ibex scan found 0 whole-net nodes with an in-module
continuous/procedural assignment but no incoming edge. Their regex only matches
line-start assignments and does not cover inline ternaries or spanning
assignments, so this is supporting evidence, not a proof of completeness.

## Follow-up order

1. P202.2 shared preprocess option coverage (low risk).
2. P202.4 Ibex case once filelist + `_upstream/macro_repro/` are available.
3. P202.3 hierarchy-aware suggestions (additive, opt-in).
4. Re-run the 41-pair Ibex probe after A4 to see whether it drops to zero.

## P202.6 review caveats

- Ordinary instance-array `top.arr[0].arr[0]` absence is covered by the
  gen-label test but not a generic assertion.
- `loads` default is transitive; `test_instance_array_instantiation_site`
  intentionally checks `--depth 1` (default returns 6 for two elements).
- `_array_self_parent` path-string heuristic is scanner-baselined; 2D arrays
  remain a pre-existing unsupported case.
