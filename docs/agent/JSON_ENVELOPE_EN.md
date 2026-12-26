# sv_query JSON envelope (English)

Status: schema `v1`, additive optional fields only. Machine truth:
`sv_query capabilities --json -> .json_contract`.

## Standard success

```json
{
  "ok": true,
  "command": "trace_fanin",
  "params": {},
  "result": {},
  "errors": []
}
```

## Standard failure

Operational failures are not one universal shape. A `stats` failure uses an
`error` object plus `error_code`:

```json
{
  "ok": false,
  "command": "stats /tmp/missing.sv",
  "error": {"type": "FileNotFoundError", "message": "Source file not found: /tmp/missing.sv"},
  "error_code": "E_FILE_NOT_FOUND"
}
```

A direct command may use a plain `error` string and may omit `error_code`
(for example `graph nodes`). Read `ok`, then `error_code`/`error`, then
`errors[]` where present; do not assume every failure has an `errors` array.

`direct` envelopes expose command-specific fields at the top level but still
carry `ok`.

## Error placement

- operational failure: `rc=1`, `ok=false`, top-level/structured `error_code`;
- hybrid business failure: `rc=0`, `ok=false`, top-level `error_code` mirroring
  `errors[0].error_code` (for `drivers`/`loads`/`trace evidence`/`trace profile`):
  `E_SIGNAL_NOT_FOUND` for an unknown target, `E_SIGNAL_AMBIGUOUS` for an
  ambiguous relative name. Both codes are inside the closed four-command
  allowlist; strict commands return `rc=1` for ambiguity;
- check both `ok` and `error_code`; exit code alone is not the contract.

## Recovery metadata

Usage failures with `--json` include additive recovery fields:

```json
{
  "ok": false,
  "command": "stats",
  "error": "--file or --filelist is required",
  "error_code": "E_USAGE",
  "hint": "check the command's required options; use capabilities --json for the surface",
  "next": "sv_query capabilities --json",
  "doc": "docs/agent/CAPABILITIES_EN.md",
  "retryable": false
}
```

`sv_query.cli._recovery` maps `E_USAGE`, `E_SIGNAL_NOT_FOUND`,
`E_SIGNAL_AMBIGUOUS`, `E_FILE_NOT_FOUND`, `E_FILELIST_NOT_FOUND`,
`E_ELABORATION_FAILED`, `E_SNAPSHOT_NO_MIG`, `E_SNAPSHOT_NOT_FOUND` and
`E_UNSUPPORTED_OP` to recovery guidance. `E_SNAPSHOT_NOT_FOUND` is
`retryable=false` and is one code for snapshot list/compare/delete,
`--from-snapshot`, and live `GraphSession`/`session --serve`. They are
additive; existing `ok`/`error`/`error_code` semantics do not change.

## Consistency checks (`verify consistency`)

- accepted **input tokens** (canonical order): `reciprocity,bit,connection`;
  the `bit` check produces a result row whose `check` name is `bit_mapping`;
- absent `--checks` / request key: all three checks; session `checks: []` /
  `null` and CLI `--checks ""` verify nothing →
  `verified=false`, `coverage_complete=false`, `checks=[]`;
- CLI has no JSON-typed option: `--checks "[]"` / `--checks null` are literal
  unknown tokens → `unknown` rows, not empty;
- unknown check names are `unknown` rows (not an operational error; `ok=true`,
  `verified=false`);
- `params.checks` echoes the canonicalised request input tokens (e.g.
  `--checks bit` → `["bit"]`), never result-row names;
- CLI and session embed the same parser/summary formula (P223 B12).
- Ambiguity / unresolved `--signal` remains a structured failure (`rc=1`) with
  `E_SIGNAL_AMBIGUOUS` / `E_SIGNAL_NOT_FOUND`.

## Unknown vs false

```text
found=false / status=unknown  -> no proof; not a negative fact
contradicted                 -> evidence conflicts with the claim
verified                     -> evidence satisfies the documented claim
```

Optional fields may be absent; required fields may not change type or disappear
without a schema version decision. `null` is used for an explicitly unavailable
value, not for "no evidence" at the envelope level.

## Snapshot and session

- snapshots store derived graph data, not source text; old snapshots may lack
  MIG/evidence and fail explicitly;
- session ops are machine-readable under `.json_contract.session`;
- unsupported session ops return `E_UNSUPPORTED_OP`.

## When in doubt

Use the runtime JSON contract, not this page:

```bash
sv_query capabilities --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["json_contract"])'
```
