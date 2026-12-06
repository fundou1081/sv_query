# sv_query capabilities (English guide)

The authoritative command surface is always the runtime JSON:

```bash
sv_query capabilities --json
sv_query capabilities --json --recommended
sv_query capabilities --json --include-exp
```

This page explains how to use it; it intentionally does not duplicate the
command table or counts, which would drift.

## Layers

```text
core  read-only + JSON + schema_version=1, agent-facing
view  human presentation (currently no registered commands)
exp   experimental, no schema promise, hidden by default
dev   internal diagnostics
out   mutating tools moved out of the CLI
```

`capabilities --json` lists `core` by default; `--include-exp` adds `exp`.

## What to read

```text
layers            layer contract/stability/readonly/json
core_groups       semantic / locate / verify / scope / state
commands[]        key, layer, group, kind, cost, json, envelope,
                  recommended, aliases, note
counts            runtime counts; never copy them into docs
json_contract     envelope and command payload contracts
json_contract.session  local session ops and unsupported ops
```

`recommended=true` marks the default agent entry points. Aliases are
compatibility names; prefer the canonical `key`.

## Envelope choice

- `standard`: `ok`, `command`, `params`, `result`, `errors`.
- `direct`: command-specific top-level fields; still has `ok`.
- Hybrid exceptions: unknown targets in `drivers`/`loads`/`trace evidence`/
  `trace profile` can return `rc=0` with `ok=false` and
  `error_code=E_SIGNAL_NOT_FOUND`.

See [JSON envelope](JSON_ENVELOPE_EN.md),
[query protocol](QUERY_PROTOCOL_EN.md) and the
[error runbook](ERROR_RUNBOOK_EN.md).

## First-run commands

```bash
sv_query doctor --json   # Python/pyslang/assets/demo checks
sv_query demo --json     # bundled fixture -> drivers == ["demo.y"]
```

## Packaged skill

```bash
sv_query skill --print
sv_query skill --install <dir>
sv_query skill --check <dir> --json
```

The wheel carries the canonical skill + references + manifest. `--check` returns
`current`/`stale` (or `E_SKILL_NOT_FOUND`); it never installs packages.

## Session ops

The local stdio session intentionally exposes a subset. The machine-readable
truth is:

```text
capabilities --json -> .json_contract.session.ops
                        .json_contract.session.unsupported_ops
```

Do not hard-code the list; it is generated from the CLI registry and checked by
the release gates.

## Stability

- core schema version is `1`; additive optional fields are allowed;
- removing/renaming fields or changing types requires a schema/version decision;
- exp/view/dev behavior is not part of the stable promise;
- 0.3.x remains beta; 1.0 admission is defined in the
  [1.0 ADR](../architecture/v1_admission_2026-12-05.md).

## Common entry points

```bash
sv_query capabilities --json
sv_query stats --filelist design.f --json
sv_query drivers top.u.q --filelist design.f --json
sv_query trace evidence top.u.q --filelist design.f --json
sv_query verify claim --filelist design.f --json --claim '{...}'
```

Always check `ok` and the command envelope, not only the exit code.
