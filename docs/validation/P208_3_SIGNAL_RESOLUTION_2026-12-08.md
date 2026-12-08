# P208.3 — signal-id resolution hints

## Change

`E_SIGNAL_NOT_FOUND` recovery now points at a concrete resolution step:

```json
{
  "hint": "resolve the id before paths/dataflow: list candidates with graph nodes --match <leaf>, then retry with a returned id; for a bit/slice, query the parent first",
  "next": "sv_query graph nodes --filelist <filelist> --match <signal-or-leaf> --json",
  "retryable": true
}
```

Command/error surfaces:

- `paths`: explicit `hint`/`next` includes the missing leaf (`--match missing`);
- `trace fanin/fanout`: every `not_found` row carries `error_code`,
  `hint`, `next`, `doc`, `retryable`;
- `dataflow analyze`: missing endpoints return `E_SIGNAL_NOT_FOUND` with the
  same recovery metadata;
- `_output.fail` now lets explicit command metadata override recovery defaults
  (previously the generic `next` overwrote the concrete one).

Runbooks `docs/agent/ERROR_RUNBOOK_EN.md` / `_ZH.md` gained a
"resolve before paths/dataflow" section.

## Verification

```text
test_p208_3_signal_resolution.py: 5 passed
paths/custom hint and --match <leaf> preserved
trace row retains recovery fields
dataflow missing endpoint returns E_SIGNAL_NOT_FOUND
full gate: 3754 passed / 0 failed / 126 deferred / 35 subtests
```

Status: **P208.3 PASS WITH CAVEATS at 506112cf; P2 fixes applied**.

P2 follow-up: compact trace rows retain recovery fields; dataflow's
`"not found in graph"` classifier no longer labels a missing snapshot tag as
E_SIGNAL_NOT_FOUND; trace entry contract lists hint/next/doc/retryable; CURRENT
item aligned. Remaining: zero-hit `graph nodes --match` has no fallback command;
the review artifact is registered in INDEX.
