# P205.4 — JSON usage errors + recovery metadata

`--json` usage failures now return a structured envelope instead of plain text:

```text
ok=false / error_code=E_USAGE / error{type,message}
hint / next / doc / retryable
```

Covered both paths:

- manual source checks (`stats`, `classes`, `constraints`, `controlflow`,
  `trace overview`) now use one `emit_usage_error`;
- Typer `BadParameter`-style failures are captured and converted to E_USAGE
  (exit 2), without losing stderr diagnostics for `--verbose`/debug runs.

`sv_query.cli._recovery` maps E_USAGE, E_SIGNAL_NOT_FOUND, E_TARGET_NOT_FOUND,
E_FILE_NOT_FOUND, E_FILELIST_NOT_FOUND, E_ELABORATION_FAILED,
E_SNAPSHOT_NO_MIG and E_UNSUPPORTED_OP to recovery guidance. Existing
`ok`/`error`/`error_code` semantics are unchanged.

Regression: `test_p205_4_error_recovery.py` (3 tests). Gate: 3700 passed.
