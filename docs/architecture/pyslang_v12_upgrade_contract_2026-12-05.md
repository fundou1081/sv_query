# pyslang v12 upgrade contract — decision (ADR)

**Status**: accepted 2026-12-05. Current runtime remains `>=11.0.0,<12.0.0`.
**Related**: [PYSLANG_V11](../PYSLANG_V11.md), D5 v11-only decision.

## Decision

Do not add v12 compatibility to the product path preemptively. A v12 upgrade is
a **dedicated, evidence-gated migration**, not a dependency bump and not a dual
runtime.

```text
v11 remains the only supported version until this ADR is amended.
No permanent v9/v10/v11/v12 shim; no dual-version import matrix.
```

## Allowed triggers

Start a v12 probe only when at least one is true:

1. a security or correctness fix required by a supported use case exists only in v12;
2. a required SystemVerilog construct cannot be modeled on v11;
3. v11 is no longer installable/supported on a required Python/platform;
4. a deliberate 1.0+ maintenance decision approves the migration.

"v12 is newer" alone is not a trigger.

## Migration stages

### S0 — freeze evidence

```bash
python3 tools/check_graph_fingerprint.py --check
bash tools/run_gates.sh
python3 tools/run_real_project_gate.py --out /tmp/pre_v12.json
python3 tools/verilator_oracle.py --out /tmp/pre_v12_oracle.json
```

Archive graph/query/stage-order hashes and real-project outputs.

### S1 — isolated probe branch

```bash
git switch -c pyslang-v12-probe
python3 -m pip install 'pyslang>=12,<13'
python3 tools/scan_pyslang_attrs.py --check
bash tools/run_gates.sh
```

Do not mix product changes with the dependency probe.

### S2 — API and semantics contract

Required checks:

- `sim/tests/integration/test_pyslang_v11_aliases.py` (or a renamed v12 probe)
  passes; the PEP 562 alias bridge still resolves all used symbols;
- semantic AST extraction: modules/instances/generates/structs/interfaces/
  expressions unchanged in the fixture matrix;
- source locations and evidence line numbers unchanged;
- error diagnostics still structured (`E_ELABORATION_FAILED` etc.);
- `BuildIdentity` includes the new pyslang version; old caches miss, never
  hydrate.

A temporary adapter is allowed only on the probe branch. It must have a deletion
condition; no permanent v11+v12 branch in `src/`.

### S3 — differential and real projects

```bash
python3 tools/check_graph_fingerprint.py --check   # after intentional baseline update
python3 tools/run_real_project_gate.py --out /tmp/v12_real.json
python3 tools/verilator_oracle.py --out /tmp/v12_oracle.json
python3 -m build && python3 -m twine check /tmp/dist/*
```

Fingerprint differences are allowed only when each is explained as an upstream
semantic change, with a corresponding test and limitations update. Unexplained
graph/query/order differences block the upgrade.

### S4 — release decision

- green canonical + real-project + differential gates;
- independent read-only review artifact;
- changelog + migration note;
- version pin updated in `pyproject.toml` and `docs/dev/CI_PINS.md`;
- old wheel/snapshot behavior documented;
- rollback tag/commit recorded.

Only then amend this ADR and publish.

## Acceptance matrix

| Check | Required |
|---|---|
| canonical gate | pass |
| real projects | pass |
| differential oracle | pass |
| graph/query fingerprint | explained diff only |
| evidence line numbers | identical |
| cache identity | new pyslang version => miss |
| install/wheel | Ubuntu/macOS 3.11/3.12 |
| compatibility shim | none in product path |

## Rollback

Keep the v11 release tag and a v12 probe branch. Roll back by restoring the v11
pin and the pre-upgrade fingerprint baseline; do not rewrite published tags.

## Open decision after 1.0

After 1.0, a v12 upgrade may be scheduled as a maintenance release if it does not
break G1/G2 admission gates. Before 1.0 it needs a correctness/security trigger.
