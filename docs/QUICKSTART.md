# 5-minute quickstart (English)

This is the installed-user path: verify the environment, run a bundled query,
then point sv_query at a real RTL filelist.

## 0. Install

```bash
pip install sv_query
# repository development:
pip install -e ".[dev]"
```

## 1. Verify the environment

```bash
sv_query --version
sv_query doctor --json
```

`doctor` checks Python, pyslang, the packaged agent skill and the demo fixture.
If it fails, jump to [ERROR_RUNBOOK_EN](agent/ERROR_RUNBOOK_EN.md).

## 2. First successful query

```bash
sv_query demo --json
```

Expected result:

```json
{"ok": true, "result": {"drivers": ["demo.y"]}}
```

`demo` uses a fixture bundled in the wheel; no repository checkout is required.

### Repository fixture (contributors)

From a source checkout, the scheduler fixture is a second smoke test:

```bash
export FL=sim/tests/fixtures/scheduler_minimal/filelist.f
sv_query graph nodes --filelist "$FL" --json
sv_query drivers Scheduler_minimal.s0_reg --filelist "$FL" --json
sv_query verify consistency --checks reciprocity,bit --filelist "$FL" --json
```



## 3. Discover the command surface

```bash
sv_query capabilities --json --recommended
sv_query capabilities --json
```

Read `layer`, `envelope`, `recommended` and `json_contract.session`; do not rely
on stale command lists.

## 4. Query a real filelist

```bash
sv_query stats --filelist design.f --json
sv_query graph nodes --filelist design.f --match "state" --json
sv_query trace lookup --filelist design.f --path "top.u.state" --json
```

For a single file use `--file`, never pass a filelist to `--file`.

## 5. Follow one signal end to end

```bash
sv_query drivers top.u.state --filelist design.f --depth 1 --json
sv_query loads   top.u.state --filelist design.f --depth 1 --json
sv_query trace evidence top.u.state --filelist design.f --json
sv_query verify claim --filelist design.f --json \
  --claim '{"type":"driver","signal":"top.u.state","driver":"top.u.next"}'
```

Rules:

- `ok=true` with no rows is data, not proof;
- `found=false`/`unknown` is not false;
- `drivers count=0` needs graph/connection inspection before saying "undriven";
- follow bit hints (`bit_nodes`, `bit_node_paths`) for bus answers.

## 6. Use the agent skill

```bash
sv_query skill --print
sv_query skill --install ~/.skills/sv-query
sv_query skill --check ~/.skills/sv-query --json
```

The canonical skill is also inside the wheel; `--check` reports `current`,
`stale`, or `E_SKILL_NOT_FOUND`.

## 7. Repeated queries

Use a snapshot:

```bash
sv_query snapshot save top.sv --filelist design.f --tag before --json
sv_query drivers top.u.state --from-snapshot before --depth 1 --json
```

Or the local session:

```bash
sv_query session --serve
```

## 8. When something fails

Every `--json` usage failure (`E_USAGE`) includes `error_code` plus `hint`,
`next`, `doc` and `retryable`. Start with:

```bash
sv_query doctor --json
sv_query stats --filelist design.f --json
```

Full table: [ERROR_RUNBOOK_EN](agent/ERROR_RUNBOOK_EN.md).
中文： [QUICKSTART_ZH](QUICKSTART_ZH.md)。

Next: [USER_GUIDE](USER_GUIDE.md) · [BETA_CONTRACT](BETA_CONTRACT.md) ·
[KNOWN_LIMITATIONS_EN](KNOWN_LIMITATIONS_EN.md)
