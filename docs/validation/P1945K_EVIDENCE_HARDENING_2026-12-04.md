# P194.5k — real-project evidence projection closure

Closure audit of the 2026-11-27 evidence findings at current HEAD.

## Picorv32

Both `--file` and `--filelist`:

| Signal | Expected | Observed |
|---|---|---|
| `picorv32_axi.picorv32_core.trap` | assignment line `1488` (`trap <= 1;`), not debug string `1188` | `1488` in both modes; `1188` absent |
| `picorv32_axi.axi_adapter.ack_arvalid` | condition-specific branches `2798` / `2803` | both present, no file-wide last-assignment collapse |

The old file-wide “last assignment” rebinding is gone; evidence now comes from
semantic assignment provenance at edge creation (P194.5.10a/P194.5.14).

## Remaining boundaries (not evidence bugs)

- `instr_trap` has many literal/port drivers without `condition_ast`; `None`
  evidence is correct rather than a fabricated line.
- `cpu_state` has no data driver because its RHS values are enum localparams,
  not data signals; condition signals are intentionally not data drivers.
  This is a data-graph boundary, not a line-projection error.
- `P194.5d` remains blocked by the external benchmark charter.

Regression: `sim/tests/usage/test_p201_real_projects.py::test_p194_5k_picorv32_evidence_projection`
(opensource suite; skips when the external corpus is absent).
