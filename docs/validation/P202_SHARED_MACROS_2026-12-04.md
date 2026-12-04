# P202.5 — shared function-like macros across compilation units

Plan B: keep per-file syntax trees, but make function-like macro definitions
visible to every source that references them.

Implementation (`sv_preprocessor.py`):

1. Collect active `` `define NAME ...`` blocks from all preprocessed sources,
   including multiline continuations.
2. For each source, find function-like references (`` `NAME(...) ``) that are
   not defined locally; recursively include their dependent macro definitions.
3. Prefix the missing blocks, each guarded by `` `ifndef NAME ``, then emit
   `` `line 1 "<original file>" 0 `` so pyslang reports the original RTL lines.
4. `compiled_line_shift` treats this marker as a reset, not a timescale shift.

Object-like macros continue to use the existing expansion path; pyslang expands
the injected function-like macros natively.

Tests:

- `test_p202_5_shared_macros.py`: defs.sv includes a header defining
  `MY_ASSERT`; later source uses it -> graph builds; deliberate syntax error at
  line 3 is still reported at line 3.
- Existing gate: **3632 passed / 0 failed / 125 deferred**.

Ibex smoke (OpenTitan `ibex_core.f` + prim/dv_utils incdirs): the prior
`unknown macro ASSERT_KNOWN` / `ASSERT` errors are gone. Remaining elaboration
errors in that partial filelist are unrelated top-binding / missing-file
issues, not macro resolution.
