# Migrating to sv_query 1.0 (English)

**Current status**: 0.3.17 beta. **1.0 is not released and has no date.**

1.0 means a stable contract plus measured external utility, not complete
SystemVerilog semantics. The admission gates are in the
[1.0 ADR](architecture/v1_admission_2026-12-05.md).

## What stays stable in 0.3.x

- core CLI command names and JSON success/failure envelopes;
- `capabilities --json` as the command/envelope truth source;
- read-only behavior: no RTL/project mutation;
- `verified` / `contradicted` / `unknown` as distinct states;
- explicit `ok`/`rc`/`error_code` semantics;
- documented source evidence fields.

Additive optional fields may appear in patch releases. Breaking required-field,
type, or failure-semantics changes need a documented contract change.

## What is not promised

```text
semantic completeness for all SystemVerilog
accuracy/recall on arbitrary designs
external benchmark parity
exp/view/dev behavior
performance or memory bounds
old snapshots from another schema/MIG version
automatic bug discovery
```

## Practical migration rules

1. Read `capabilities --json` at runtime; do not cache a command list.
2. Treat `unknown` and `partial` as distinct from false/verified.
3. Keep `drivers=0` as unresolved until graph/connection evidence is checked.
4. If you consume snapshots, record the snapshot/schema version.
5. Re-run `sv_query --version`, the release gate, and a clean-wheel smoke before
   moving production scripts.
6. For pyslang v12, follow the
   [upgrade contract](architecture/pyslang_v12_upgrade_contract_2026-12-05.md);
   v11 is the supported version today.

## Before 1.0

The remaining product gate is the external validation closure (P216), which
merges the former P193.10 / P210.1 / P194.5d external-validation leaves. Until
P216 is resolved with real external inputs, keep the beta caveat in downstream
documentation.
