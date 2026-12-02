# P200 issue / regression-test register

Each audited issue has a stable ID. **The issue repro is the test specification**:
the regression test must fail on 0.3.10 (HEAD `87681472`) and pass after its
P200 fix. Tests are added in the P200 implementation, not before, so the 0.3.11
work can be reviewed as vertical slices.

| ID | Sev | Issue | Plan | Regression test |
|---|---|---|---|---|
| P200-A01 | P1 | `verify bit` accepts CLOCK/RESET as data proof | P200.1 | `test_p200_01_claim_authority.py::test_a01_bit_claim_rejects_control_edges` |
| P200-A02 | P1 | `verify driver` bit-base fallback is contradicted; boolean fields truthy | P200.1 | `...::test_a02_driver_fallback_unknown_and_strict_bool` |
| P200-A03 | P1 | packed struct assignment maps by member name | P200.3 | `test_p200_03_struct_layout.py::test_a03_packed_layout_offsets` |
| P200-A04 | P1 | evidence resolves same leaf in wrong module | P200.4 | `test_p200_04_evidence.py::test_a04_evidence_is_module_scoped` |
| P200-A05 | P1 | evidence `--chain` includes CLOCK/RESET | P200.4 | `...::test_a05_chain_only_data_edges` |
| P200-A06 | P1 | reversed event list misidentifies clock/reset | P200.5 | `test_p200_05_event_role.py::test_a06_event_roles_not_positional` |
| P200-A07 | P1 | constant part-select bits are wrong (double offset) | P200.2 | `test_p200_02_bit_layout.py::test_a07_const_part_select` |
| P200-A08 | P1 | narrow RHS slice misses zero-extension bits | P200.2 | `...::test_a08_narrow_rhs_zero_extension` |
| P200-A09 | P1 | overlapping part-select fanin drops a driver | P200.2 | `...::test_a09_overlapping_part_select_drivers` |
| P200-A10 | P1 | bit `driver_count`/`multi_driver` uses parent bus | P200.2 | `...::test_a10_bit_driver_count_and_multi_driver` |
| P200-A11 | P1 | controlflow reports CLOCK/RESET as conditional driver | P200.11 | `test_p200_11_control_dataflow.py::test_a11_control_edges_not_drivers` |
| P200-A12 | P1 | dataflow REG-source latency is off by one | P200.11 | `...::test_a12_register_boundary_latency` |
| P200-A13 | P1 | dataflow timeout bypassed by bit-hint searches | P200.11 | `...::test_a13_timeout_budget_covers_bit_hints` |
| P200-A14 | P1 | syntax errors return `ok:true` partial graph | P200.6 | `test_p200_06_syntax.py::test_a14_syntax_error_fatal` |
| P200-A15 | P1 | filelist `+define+` parsed/hashed but not applied | P200.7 | `test_p200_07_filelist_plan.py::test_a15_define_reaches_preprocess` |
| P200-A16 | P1 | preprocess parity differs by command surface | P200.7 | `...::test_a16_preprocess_parity` |
| P200-A17 | P1 | comma `+incdir+` breaks most commands | P200.7 | `...::test_a17_comma_incdir` |
| P200-A18 | P1 | missing filelist entry silently yields partial JSON graph | P200.7 | `...::test_a18_missing_entry_structured` |
| P200-A19 | P1 | session scope/verify differs from CLI | P200.8 | `test_p200_08_query_service.py::test_a19_session_cli_parity` |
| P200-A20 | P1 | snapshot JSON prompts / missing errors are human stdout | P200.9 | `test_p200_09_snapshot_json.py::test_a20_snapshot_json_contract` |
| P200-A21 | P2 | snapshot skips unreadable files and hides them; version unvalidated | P200.9 | `...::test_a21_snapshot_fidelity` |
| P200-A22 | P1 | cache hit/order changes fanin; UVM include dir absent from key | P200.10 | `test_p200_10_determinism_cache.py::test_a22_deterministic_fanin_and_uvm_key` |
| P200-A23 | P2 | clock name heuristic marks data as clock | P200.12 | `test_p200_12_smells.py::test_a23_no_clock_name_inference` |
| P200-A24 | P2 | edge dedup drops distinct semantic edges | P200.12 | `...::test_a24_edge_identity_keeps_semantics` |
| P200-A25 | P2 | broad-except gate scope is narrower than claim | P200.12 | `...::test_a25_except_gate_scope` |
| P200-A26 | P2 | config file not packaged / CWD-dependent load | P200.12 | `...::test_a26_config_packaged` |
| P200-A27 | P2 | claims/docs drift (C-26/C-39/C-58/C-104, paths, FILELIST) | P200.13 | docs checks + claim-specific tests in P200.13 |

## Test rules

- Each Axx test carries the original audit repro as a fixture/comment.
- The test must be **revert-sensitive**: fail on 0.3.10, pass on fixed HEAD.
- P1 tests are added before the corresponding behavior change; a red test is
  expected locally until that P200 item is implemented.
- Do not add a test that asserts a known-wrong fallback as correct.
- Tests use temp dirs and `/tmp`; no user RTL or project files are modified.

## Known decisions before P200.7 / P200.1

1. `+define+` means RTL preprocessing, or only filelist variable expansion?
   The current parser stores it; the compiler does not apply it, and the custom
   preprocessor explicitly does not implement `ifdef`.
2. `verify bit` proof: exact bit data edge only, or bus→bit data edge allowed?
   Missing bit node must be `unknown`, never `contradicted`.

## Completed

- ✅ P200-A01, P200-A02 — P200.1; tests in `sim/tests/unit/test_p200_01_claim_authority.py`
  (12 tests; CLI/session fallback parity, control-edge rejection, strict bool).
- ✅ P200-A27 — P200.13; claims/docs/CI pins reconciled; `test_p200_13_claims_docs.py`.
- ✅ P200-A23/A24/A25/A26 — P200.12; tests in `sim/tests/unit/test_p200_12_smells.py`
  (4 tests; semantic clock, edge identity, except scope, packaged config).
- ✅ P200-A11/A12/A13 — P200.11; tests in `sim/tests/unit/test_p200_11_control_dataflow.py`
  (5 tests; timing edges not drivers, REG-source latency, bit-hint budget).
- ✅ P200-A22 — P200.10; tests in `sim/tests/unit/test_p200_10_determinism_cache.py`
  (2 tests; deterministic fanin, UVM header key, eviction scope).
- ✅ P200-A20/A21 — P200.9; tests in `sim/tests/unit/test_p200_09_snapshot_json.py`
  (6 tests; non-interactive JSON, strict files/dirs, version validation).
- ✅ P200-A19 — P200.8; tests in `sim/tests/unit/test_p200_08_query_service.py`
  (7 tests; snapshot/class scope, $root, invalid claim/instance envelopes).
- ✅ P200-A15–A18 — P200.7; tests in `sim/tests/unit/test_p200_07_filelist_plan.py`
  (16 tests; defines/ifdef, one-line directives, headers, incdir, missing, cache).
- ✅ P200-A14 — P200.6; tests in `sim/tests/unit/test_p200_06_syntax.py`
  (12 tests; fatal syntax, local/macro/repeated includes, sem17).
- ✅ P200-A06 — P200.5; tests in `sim/tests/unit/test_p200_05_event_role.py`
  (3 tests; reversed order, normal, sync reset).
- ✅ P200-A04, P200-A05 — P200.4; tests in `sim/tests/unit/test_p200_04_evidence.py`
  (2 tests; module-scoped evidence, data-only chain).
- ✅ P200-A03 — P200.3; tests in `sim/tests/unit/test_p200_03_struct_layout.py`
  (15 tests; offset layout, chain/net/port/block, nested/instance/generate-local, no parent-lift on unknown members).
- ✅ P200-A07, P200-A08, P200-A09, P200-A10 — P200.2; tests in
  `sim/tests/unit/test_p200_02_bit_layout.py` (12 tests; const/narrow/overlap,
  conditions, mixed/single-bit stats, sem6). Residual: explicit RHS slice and
  signed narrow constant remain coarse unknown, never verified.
