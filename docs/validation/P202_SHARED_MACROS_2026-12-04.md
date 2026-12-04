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

- `test_p202_5_shared_macros.py` (8 tests): positive sharing, line preservation, formatting-conflict,
  block-comment definitions ignored, `undef` removal, conflicting definitions
  are not guessed, and large-prefix `line` reset recognized with a real
  `trace evidence --chain` assertion.
- Existing gate: **3639 passed / 0 failed / 125 deferred**.
- Cache: P202.5 changes preprocessed source/graph metadata; graph semantics is
  now **43**, so pre-P202.5 sem41 cache entries are rejected.
- Known boundary: conflicting definitions are not resolved automatically; they
  produce an explicit unknown-macro failure instead of an order-dependent
  silent choice.

Ibex smoke (OpenTitan `ibex_core.f` + prim/dv_utils incdirs): the prior
`unknown macro ASSERT_KNOWN` / `ASSERT` errors are gone. Large-prefix evidence
chain lines are checked separately against `trace evidence --chain`. Remaining elaboration
errors in that partial filelist are unrelated top-binding / missing-file
issues, not macro resolution.
