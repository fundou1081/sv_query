# sv_query error-handling runbook (English)

Start every `--json` failure with:

```json
{"ok": false, "error_code": "...", "error": "...", "hint": "...", "next": "...", "doc": "...", "retryable": false}
```

Read `error_code` first, then `hint`/`next`. Do not retry a non-retryable error
unchanged, and never convert `unknown`/`found=false` into a negative fact.

## 1. First response to any failure

```bash
sv_query doctor --json
sv_query capabilities --json
```

- `doctor` failure: fix Python/pyslang/assets first.
- `capabilities` failure: the install is broken; reinstall the wheel.
- command failure: continue with the table below.

## 2. Error table

| error_code | Meaning | Recovery |
|---|---|---|
| `E_USAGE` | missing/conflicting option | read `hint`; run `sv_query capabilities --json`; exit code is 2 for Typer usage errors |
| `E_FILE_NOT_FOUND` | `--file` path missing | check cwd/path; `sv_query doctor --json` |
| `E_FILELIST_NOT_FOUND` | `--filelist` path missing | check path and include/define closure; `filelist prune` |
| `E_FILELIST_INCOMPLETE` | filelist has no usable sources | inspect entries/includes; rebuild the filelist |
| `E_FILELIST_INVALID` | filelist passed as source or malformed | use `--filelist`, not `--file`; check filelist syntax |
| `E_ELABORATION_FAILED` | pyslang elaboration/syntax error | read `elaboration_errors`; fix RTL/toolchain; rerun `stats` |
| `E_SIGNAL_NOT_FOUND` | target signal/path unresolved | `graph nodes --match`; `trace lookup`; check bit parent |
| `E_SIGNAL_AMBIGUOUS` | relative name matches multiple nodes | use a full hierarchical path or `--module` |
| `E_TARGET_NOT_FOUND` | module/instance not found | `hierarchy` / `instances`; check spelling |
| `E_SNAPSHOT_NO_MIG` | snapshot lacks MIG | rebuild the snapshot with the current version |
| `E_SNAPSHOT_NOT_FOUND` | snapshot tag not found | `snapshot list --json`; retry with a valid tag (`retryable=false`) |
| `E_UNSUPPORTED_OP` | session op not exposed | `capabilities --json` → `json_contract.session` |
| `E_INVALID_REQUEST` | malformed request / missing required field | include non-empty `op` and required handler args (`signal`, `src`/`dst`, `path`, `claim`); a claim missing a required field is a request error, not an unverifiable verdict |
| `E_INTERNAL` | unexpected implementation error | retry once; attach rc/stdout/command to a bug report |
| `E_INVALID_INPUT` | input shape/flags invalid | read `hint`; `sv_query <command> --help` |
| `E_SKILL_TARGET_EXISTS` | install target non-empty | choose an empty dir or pass `--force` |

## 3. Empty result vs failure

```text
ok=true, rows=[]        query succeeded, matched nothing
found=false            target unresolved; not a positive answer
unknown / partial      insufficient evidence; not false
truncated=true         budget hit; do not claim completeness
verified               evidence satisfies the documented claim
contradicted           evidence conflicts with the claim
```

`drivers count=0` is **not** proof of undriven. Check:

```bash
sv_query graph nodes --filelist design.f --match "<signal>" --json
sv_query graph edges --filelist design.f --json
sv_query connections <instance-path> --filelist design.f --json
sv_query verify claim ... --json
```

CLOCK/RESET and control conditions are not data drivers. DUT inputs may be driven
by a testbench outside the compiled design.


## 3.1 Resolve an id before paths/dataflow

`paths` and `dataflow analyze` need canonical graph ids. On
`E_SIGNAL_NOT_FOUND`, do **not** keep changing command spelling. Resolve once:

```bash
sv_query graph nodes --filelist design.f --match "<leaf>" --json
# pick an id from result.nodes
sv_query paths <resolved-src> <resolved-dst> --filelist design.f --json
sv_query dataflow analyze <resolved-src> <resolved-dst> --filelist design.f --json
```

`hint`/`next` in the JSON error carry the same `--match` step. If no node
matches, try the leaf, the parent slice, or `hierarchy`/`instances`; a missing
node is not proof that the design lacks the signal.

## 4. Bit-level answers

For a bus answer, follow `bit_nodes` / `bit_node_paths` / `has_bit_select_drivers`.
Query the slice before concluding; `dataflow.is_reachable=false` remains false,
hints are additive evidence.

## 5. Skill problems

```bash
sv_query skill --print
sv_query skill --check <dir> --json
```

- `E_SKILL_NOT_FOUND`: `sv_query skill --install <dir>`
- `stale`: reinstall; the installed copy differs from the wheel manifest
- `current`: no action

A skill must never install the Python package; install `sv_query` separately.

## 6. Environment / doctor

`sv_query doctor --json` checks Python, pyslang, skill hash, demo fixture and a
temporary cache write. On failure, reinstall in a clean venv:

```bash
python3 -m venv /tmp/svq-venv
/tmp/svq-venv/bin/pip install sv_query
/tmp/svq-venv/bin/sv_query doctor --json
```

If `pyslang` is missing/broken, install a supported Python 3.11/3.12 environment.

## 7. Reporting a bug

Include:

```text
sv_query --version
sv_query doctor --json
the exact command
full stdout JSON, rc, and stderr
a minimal fixture or structural-only description
```

See [MISS_REPORT_GUIDE](../MISS_REPORT_GUIDE.md) and
[BETA_CONTRACT](../BETA_CONTRACT.md).
