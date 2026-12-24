# sv_query independent contract audit #3 (post-P215.6)

- **Audited tree**: `/tmp/svq_audit_w3` detached worktree, HEAD `5cc12a546ac0642036125f98b111ba2c6b867a18`
- **Date**: 2026-12-24 (Asia/Shanghai)
- **Scope**: read-only public CLI / `session --serve` / `capabilities --json` / error-contract / documentation consistency.
- **No source changes, no commit, no full canonical run.** Final `git status --porcelain` in the worktree: empty.
- **Runtime (clean env)**: `env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin PYTHONPATH=/tmp/svq_audit_w3/src /Users/fundou/miniconda3/bin/python3 run_cli.py ...`
- **Isolation**: `SVQ_CACHE_DIR=/tmp/svq_audit3/cache*`, `SVQ_SNAPSHOT_DIR=/tmp/svq_audit3/snap`; all fixtures/output under `/tmp/svq_audit3/`.
- **Main fixture**: `sim/tests/fixtures/scheduler_minimal/filelist.f` (356 nodes / 720 edges).
- **Docs read**: `docs/BETA_CONTRACT.md`, all `docs/agent/*.md` (incl. `CAPABILITIES_GENERATED.md`), `docs/USER_GUIDE*.md`, the P215 post-closure audit and P215.6 acceptance evidence, plus session/snapshot-relevant `docs/dev/LOCAL_GRAPH_SESSION.md` and `docs/KNOWN_LIMITATIONS*.md`.

## 0. Verdict

**No P0. 2 P1, 9 P2, and 4 observations.** All findings below were reproduced against this HEAD.

**Headline asked-for answer: yes — `capabilities --json -> json_contract.session.request.op` is a stale, inconsistent descriptor.** It enumerates 7 names (`graph_nodes|graph_edges|drivers|loads|paths|dataflow|version`) while the sibling `ops` list has 10 entries (missing `instances`, `scope`, `verify_claim`, `verify_consistency`) and `builtin_ops` separately contains `version`. All 10 listed ops actually work through `session --serve`; the missing 4 were exercised. Details in **P2-1**.

Other high-impact findings: session `verify_consistency` with an explicit empty `checks: []` silently runs `connection` and returns `verified: true` (**P1-1**), and session `drivers`/`loads` on an unresolved target return `ok: true, count: 0` instead of the documented hybrid failure (**P1-2**).

---

## 1. Issues

### P0
None found.

### P1

#### P1-1 — Session `verify_consistency` with explicit `checks: []` silently defaults to `connection` and reports `verified: true` (false verified)

- **Severity**: P1 (false `verified`; matches the repo's P1 definition "false verified").
- **Confidence**: high (reproduced; direct `GraphSession` and CLI disagree).
- **Repro**:
  ```bash
  printf '%s\n' '{"op":"verify_consistency","checks":[]}' \
    | env ... run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
  ```
- **Actual** (one response line):
  ```json
  {"ok": true, "op": "verify_consistency",
   "result": {"verified": true, "coverage_complete": true,
              "partial_checks": [], "total_violations": 0,
              "unknown_checks": [],
              "checks": [{"check": "connection", "status": "pass", "checked": 25, "skipped": 0, "violations": []}]}}
  ```
- **Expected**: an explicitly selected empty check set must not verify anything. `GraphSession.verify_consistency(checks=[])` returns `checks == []`, `verified == false`, `coverage_complete == false` (asserted by `sim/tests/unit/test_p199_4_session_contract.py:97-103`, `test_empty_check_set_is_not_verified`). The CLI rejects an explicit empty check set:
  `run_cli.py verify consistency --checks '' --filelist FL --json` → rc=1, `ok:false`, `error:"no checks selected (use --checks reciprocity,bit,connection)"` (`src/sv_query/cli/core/semantic/verify.py:164`).
- **Mechanism**: the session handler uses truthiness:
  `src/sv_query/graph_session.py:422` — `checks=request.get("checks") or ("connection",)`
  and the `SESSION_CONTRACT["verify_consistency"]["default"]` is described at `src/sv_query/session.py:80-84`. An omitted key being defaulted is documented; turning the explicitly supplied empty list into `connection` is not, and contradicts the direct API/CLI.
- **Why P1**: a machine client that passes an empty check set receives `verified:true` for a check it did not request.
- **Suggested expectation (no fix applied)**: preserve explicit `[]` (`checks ... if "checks" in request else default`), so `[]` returns `checks: []` / `verified:false` (or CLI-style usage error), matching the other two surfaces.

#### P1-2 — Session `drivers` / `loads` unresolved target returns success (`ok:true`, `count:0`) instead of the documented hybrid failure (`ok:false`, `E_SIGNAL_NOT_FOUND`)

- **Severity**: P1 under `docs/BETA_CONTRACT.md` §7 (JSON failure contract); if that section is declared CLI-only, this is at least a P2 CLI/session parity gap.
- **Confidence**: high for the behavior; medium-high for contract applicability to the session.
- **Repro (session)**:
  ```bash
  printf '%s\n' '{"op":"drivers","signal":"Scheduler_minimal.zzz_no_such","request_id":"drv_miss"}' \
    | env ... run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
  ```
  plus the same for `loads`.
- **Actual session result**:
  ```json
  {"ok": true, "op": "drivers", "request_id": "drv_miss",
   "result": {"signal": "Scheduler_minimal.zzz_no_such", "drivers": [], "count": 0,
              "resolution": "not_found", "precision": "unknown",
              "bit_fallback": false, "coarse_fallback": false}}
  ```
  (`loads` is identical with `loads: []`.) `query_unknown` is absent. No `error_code` and no failure.
- **Actual CLI for the same input**:
  ```bash
  run_cli.py drivers Scheduler_minimal.zzz_no_such --filelist ... --json
  ```
  rc=0, `ok:false`, `errors[].error_code == "E_SIGNAL_NOT_FOUND"`, top-level `error_code` absent, per-signal `resolution:"not_found"` — the documented hybrid success/failure split.
- **Expected**: `docs/BETA_CONTRACT.md:90-96` says unknown targets in `drivers`/`loads` are hybrid business failures returning `ok:false` + `E_SIGNAL_NOT_FOUND`; `docs/agent/QUERY_PROTOCOL_EN.md:18-19` says `ok=false` / `found=false` for missing/unresolved (not an empty result). In the session, `resolution:"not_found"`/`precision:"unknown"` prevent absolute silence, but `ok` — the field the docs tell consumers to check first — is `true`.
- **Sources**: session `drivers`/`loads` are `src/sv_query/graph_session.py:272-311` via `_query_projection` (`:215-270`), which records `resolution` and returns rows instead of raising; the CLI raises `SignalResolutionError` at `src/sv_query/cli/core/semantic/trace.py:651-665`. Session `paths` does raise `SignalNotFoundError` (`graph_session.py:317-320`), so the op set is internally inconsistent as well.
- **Note**: this was also a P1-shaped area in past reviews; no current test appears to lock session `drivers`/`loads` unknown-target failure.

### P2

#### P2-1 — `capabilities.json_contract.session.request.op` is stale and contradicts `ops`/`builtin_ops` (confirmed the specific lead question)

- **Severity**: P2 (machine-contract truthfulness; runtime ops still work and the correct `ops` list is present).
- **Confidence**: high.
- **Repro**:
  ```bash
  env ... run_cli.py capabilities --json > capabilities.json
  python3 - <<'EOF'
  import json; s=json.load(open('capabilities.json'))['json_contract']['session']
  print(s['ops']); print(s['builtin_ops']); print(s['request']['op'])
  EOF
  ```
  `ops` = `dataflow, drivers, graph_edges, graph_nodes, instances, loads, paths, scope, verify_claim, verify_consistency` (10)
  `builtin_ops` = `version`
  `unsupported_ops` = `stats`
  `request.op` = `graph_nodes|graph_edges|drivers|loads|paths|dataflow|version` (7)
- **Actual vs expected**: `request.op` omits `instances`, `scope`, `verify_claim`, `verify_consistency` (all confirmed working via `session --serve`, see §3) and mixes in `version`, which the contract itself classifies as `builtin_ops`, not `ops`. `docs/BETA_CONTRACT.md:76-79` says the exact op list is machine-readable under `json_contract.session`; the two fields do not agree.
- **Sources**: `src/sv_query/session.py:65` (`ops`), `:66` (`builtin_ops`), `:69` (`request.op` string literal). This is a source-side constant, not generated from `SESSION_QUERY_OPS`.
- **Corroboration**: the post-closure doc audit itself flagged this at `docs/validation/2026-12-24_P215_POST_CLOSURE_DOC_AUDIT.md:55` as a "source-side descriptor nuance" but left it. This audit confirms it is a current inconsistency at HEAD and that a client following `request.op` would consider four working ops unsupported.
- **Repro of actual dispatch of omitted ops**: lines `{"op":"instances"}`, `{"op":"scope","path":"Scheduler_minimal"}`, `{"op":"verify_claim","claim":{"type":"driver",...}}`, `{"op":"verify_consistency","checks":["connection"]}` all returned `ok:true` (see §3).
- **Suggested expectation**: derive `request.op` from `ops + builtin_ops` (or make it a documented pointer to those fields) so it cannot drift.

#### P2-2 — `json_contract.session.entrypoint` advertises `--no-cache`, but `session --serve` has no such option

- **Severity**: P2 (documented invocation returns Typer usage error rc=2).
- **Confidence**: high.
- **Repro**:
  ```bash
  env ... run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f --no-cache < /dev/null
  ```
  rc=2; stderr: `No such option '--no-cache'.`
  `run_cli.py session --help` lists `--request/--serve/--file/--filelist/--from-snapshot/--json/--pretty/--help` — no `--no-cache`.
- **Expected**: `capabilities.json_contract.session.entrypoint` is `sv_query session --serve --filelist PATH [--no-cache]` (`src/sv_query/session.py:64`). Either the option should exist or the descriptor should drop `[--no-cache]`.
- **Sources**: `src/sv_query/session.py:64`; option definitions `src/sv_query/cli/core/locate/session_cmd.py:89-97`; `_serve` calls `GraphSession(...)` without a `use_cache=` argument (`session_cmd.py:60-62`), so there is currently no way to disable the cache for a serve session.
- **Corroborating docs**: `docs/dev/LOCAL_GRAPH_SESSION.md:47-49` shows the entrypoint without `--no-cache`; only the machine contract has the stale flag.

#### P2-3 — Session `dataflow` with an unresolved endpoint returns `E_HANDLER_FAILED` instead of `E_SIGNAL_NOT_FOUND` (CLI and session `paths` use `E_SIGNAL_NOT_FOUND`)

- **Severity**: P2 (explicit failure, but wrong error taxonomy / CLI-session parity).
- **Confidence**: high for behavior; medium-high for expected code.
- **Repro**:
  ```json
  {"op":"dataflow","src":"Scheduler_minimal.zzz_no_such","dst":"Scheduler_minimal.s1_reg","request_id":"df_miss"}
  ```
- **Actual session**: `ok:false`, `error_code:"E_HANDLER_FAILED"`, `error.type:"HandlerFailed"`, message `handler for op 'dataflow' raised ValueError: signal id not found in graph`.
  **Actual CLI**: `dataflow analyze ... --json` → rc=1, `ok:false`, top-level `error_code:"E_SIGNAL_NOT_FOUND"`.
  **Actual session `paths`** (same missing endpoint): `ok:false`, `error_code:"E_SIGNAL_NOT_FOUND"`, `error.type:"SignalNotFound"`.
- **Mechanism**: `GraphSession.paths` raises `SignalNotFoundError` (`src/sv_query/graph_session.py:317-320`) while `GraphSession.dataflow` raises plain `ValueError("signal id not found in graph")` (`:336-337`); the generic `Session._run_handler` maps an exception without `error_code` to `E_HANDLER_FAILED` (`src/sv_query/session.py:232-248`). `docs/dev/LOCAL_GRAPH_SESSION.md:103-105` still says "`dataflow` endpoint parity remains P194.5h" (P194.5h is closed), so the known gap is still observable.
- **Expected**: an unresolved endpoint should carry `E_SIGNAL_NOT_FOUND` (as in CLI and session paths), not look like an internal handler failure.

#### P2-4 — Documented error code `E_FILELIST_NOT_FOUND` is never emitted; a missing `--filelist` path returns `E_FILE_NOT_FOUND`

- **Severity**: P2 (docs/error-table contract mismatch).
- **Confidence**: high.
- **Repro**:
  ```bash
  env ... run_cli.py stats --filelist /tmp/svq_audit3/does_not_exist.f --json
  ```
  rc=1, `ok:false`, top-level `error_code:"E_FILE_NOT_FOUND"`, `error.message:"Filelist not found: ..."`, `error.type:"FileNotFoundError"`.
  Same for `--file /tmp/.../does_not_exist.sv` (`E_FILE_NOT_FOUND`, expected).
- **Docs**: `docs/agent/ERROR_RUNBOOK_EN.md:29` maps `E_FILELIST_NOT_FOUND` to "`--filelist` path missing" (ZH equivalent `docs/agent/ERROR_RUNBOOK_ZH.md:29`). `docs/agent/CAPABILITIES_EN.md`/`JSON_ENVELOPE_EN.md` defer to this contract.
- **Code**: `src/sv_query/cli/_common.py:76-77` raises a plain `FileNotFoundError` for a missing filelist; `src/sv_query/cli/errors.py:70` maps `FileNotFoundError` to `E_FILE_NOT_FOUND`. Grep over `src/` finds `E_FILELIST_NOT_FOUND` only in the enum (`errors.py:48`) and recovery metadata (`_recovery.py:53`) — no emit site. (Note: `E_FILELIST_INCOMPLETE` for an empty/missing-source filelist worked as documented.)
- **Expected**: either emit `E_FILELIST_NOT_FOUND` for missing `--filelist` paths or update the runbook to state the real code.

#### P2-5 — Documented error code `E_TARGET_NOT_FOUND` is never emitted; missing `scope`/`instances` targets return `E_INVALID_REQUEST`

- **Severity**: P2 (docs/error-table contract mismatch).
- **Confidence**: high.
- **Repro**:
  ```bash
  env ... run_cli.py scope NoSuchScopeZZZ --filelist FL --json
  # rc=1, ok:false, error_code:"E_INVALID_REQUEST", error:"scope not found"
  env ... run_cli.py instances NoSuchInstanceZZZ --filelist FL --json
  # rc=1, ok:false, error_code:"E_INVALID_REQUEST", error:"instance not found"
  ```
  Session gives the same `E_INVALID_REQUEST` (confirmed via `{"op":"scope","path":"NoSuchScopeZZZ"}` and `{"op":"instances","path":"NoSuchInstanceZZZ"}`).
- **Docs**: `docs/agent/ERROR_RUNBOOK_EN.md:35` (ZH `:35`) says `E_TARGET_NOT_FOUND` means "module/instance not found" and points to `hierarchy`/`instances`. A `grep` over `src/` finds `E_TARGET_NOT_FOUND` only in `src/sv_query/cli/errors.py` (enum) and `src/sv_query/cli/_recovery.py` (recovery map) — there is no producer. No source path emits it.
- **Expected**: either use `E_TARGET_NOT_FOUND` for missing scopes/instances or correct the table. As written, agents following the runbook will not see that code.

#### P2-6 — Old snapshot missing `module_graph`: `instances` reports `E_SNAPSHOT_NO_MIG` but `drivers` reports `E_INTERNAL` (CLI) / `E_HANDLER_FAILED` (session)

- **Severity**: P2 (explicit failure but wrong error taxonomy vs the beta contract).
- **Confidence**: high for behavior; medium for interpretation (a synthetic graph-only snapshot was used).
- **Repro (simulated legacy graph-only snapshot)**: take the saved v2 snapshot and remove its `module_graph` key (equivalent capability state to the legacy fixture in `sim/tests/unit/test_p196_1_snapshot_capability.py`), then:
  ```bash
  env ... run_cli.py instances --from-snapshot audit3_nomig --json   # rc=1, E_SNAPSHOT_NO_MIG
  env ... run_cli.py drivers Scheduler_minimal.s1_reg --from-snapshot audit3_nomig --json
  # rc=0, ok:false, errors[0].error_code = "E_INTERNAL"
  # "hydrated graph/snapshot lacks required capabilities ['mig']; available=['graph']"
  printf '%s\n' '{"op":"drivers","signal":"Scheduler_minimal.s1_reg"}' \
    | env ... run_cli.py session --serve --from-snapshot audit3_nomig
  # ok:false, error_code:"E_HANDLER_FAILED" (same message)
  ```
- **Docs**: `docs/BETA_CONTRACT.md:83-85` says old snapshots may lack MIG and fail explicitly (`E_SNAPSHOT_NO_MIG`).
- **Code**: `SnapshotCapabilityError` has no `error_code` attribute (`src/sv_query/trace/unified_tracer.py:132-141`); CLI `code_for_exception` falls through to `E_INTERNAL` for `RuntimeError` (`src/sv_query/cli/errors.py:126-130`); session maps to `E_HANDLER_FAILED` (`src/sv_query/session.py:232-248`). The `instances`/`hierarchy` commands special-case the condition to `E_SNAPSHOT_NO_MIG` (`src/sv_query/cli/core/semantic/instances.py:48-50`), but MIG ops reached via `trace`/session do not.
- **Expected**: all MIG-required snapshot hydration failures should surface the documented `E_SNAPSHOT_NO_MIG` (or the contract should document the `E_INTERNAL` behavior). Reproduced with `instances` returning the documented code while `drivers` does not, so the contract is not uniformly true.

#### P2-7 — `USER_GUIDE_EN` claims session `verify_consistency` only implements `connection`; it implements all three checks

- **Severity**: P2 (stale documentation undersells/contradicts behavior).
- **Confidence**: high.
- **Docs**: `docs/USER_GUIDE_EN.md:160-162`: "`verify_consistency` currently implements the `connection` check; unsupported checks return `unknown`, not a false `verified`."
- **Actual**: session `{"op":"verify_consistency","checks":["reciprocity","bit","connection"]}` returns three check objects — `reciprocity` (`status:"unknown"` because `truncated:true`, `mode:"sample"` at default `max_nodes=200`), `bit_mapping` (`pass`), `connection` (`pass`). `SESSION_CONTRACT["verify_consistency"]["checks"]` lists all three (`src/sv_query/session.py:81-83`), and the repo test `test_p199_4_session_contract.py:54-66` (`test_session_verify_consistency_supports_all_checks`) asserts all three. This is not "connection only"; the `reciprocity` unknown is sampling, not unimplemented.
- **Expected**: update the guide to say all three are implemented (and that default sampling can yield `unknown`/`verified:false` until `--full`/higher `max_nodes`).

#### P2-8 — `docs/dev/LOCAL_GRAPH_SESSION.md` status line says `verify`/`scope`/`instances` are "explicitly unsupported", contradicting its own §4 and actual output

- **Severity**: P2 (current-doc contradiction; the same page says "All graph/query/verify ops are supported").
- **Confidence**: high.
- **Docs**: line 3: `> **Status**: local/stdio query session; verify/scope/instances explicitly unsupported.`; conversely lines 71-88 ("Current coverage") list `instances`, `scope`, `verify_claim`, `verify_consistency` and say "All graph/query/verify ops are supported; the only deliberately unsupported op is `stats`" — matching the runtime and `capabilities.ops` exactly.
- **Repro**: §3 responses show `instances` count 7, `scope` `Scheduler_minimal`, `verify_claim` `verified`, `verify_consistency` report `ok:true`; `stats` only is rejected with `E_UNSUPPORTED_OP`.
- **Expected**: update the header/status line (or remove it). The file's date `2026-11-21` indicates it was not updated for P204.2/P197.2 coverage.

#### P2-9 — `version` skips `arguments` validation: non-mapping `arguments` is accepted rather than `E_INVALID_REQUEST`

- **Severity**: P2 (contract validation inconsistency; lower impact).
- **Confidence**: high for behavior; medium for expected error (the machine contract only says "arguments: optional mapping" and the session's own code calls non-mapping arguments `E_INVALID_REQUEST` for other ops).
- **Repro**:
  ```json
  {"op":"version","arguments":"not-a-mapping","request_id":"arg1"}
  ```
  → `ok:true`, `op:"version"`, `request_id:"arg1"`, result `{schema_version:"1.0", package_version:"0.3.17"}`.
  For comparison, `{"op":"drivers","arguments":["top.y"]}` → `ok:false`, `E_INVALID_REQUEST`, "arguments must be a mapping" (`test_p199_4_session_contract.py::test_invalid_arguments_are_structured`).
- **Source**: `src/sv_query/session.py:134-135` returns the builtin version result before `_merge_arguments(request)` at `:139`; the validation error is at `:213`.
- **Expected**: validate the documented request fields (`arguments` mapping) for `version` too, or explicitly document that builtin `version` ignores `arguments`.

### Observations (reproduced; not counted as P0-P2 above)

- **O-1 — `session --serve` also accepts `capabilities`, but it is absent from `ops` and `builtin_ops`.** `{"op":"capabilities"}` → `ok:true` with the full capabilities result; can be combined with `compact`/`recommended`/`include_exp`. This is intentional per `docs/dev/CLAIMS.md:104` (C-84) and is injected solely in `src/sv_query/cli/core/locate/session_cmd.py:74`, not in `GraphSession.handlers()`. Behavior is verified; the machine contract's "exact op list" omits a usable op. Consider listing it as a serve-only utility op or documenting it in `SESSION_CONTRACT`.
- **O-2 — `docs/KNOWN_LIMITATIONS.md:588-595` (§3.17) is stale/ambiguous.** It says `Session.execute` currently only covers `version`/`capabilities` and "hidden `session` success response drops `request_id`". In fact `session --serve` has 10 graph/verify ops plus `capabilities`/`version` and echoes `request_id` on both success and failure (verified). Only the hidden `session --request` path prints the bare result (no envelope), so its `request_id` is indeed not visible; the text needs to say which transport it refers to.
- **O-3 — `docs/KNOWN_LIMITATIONS.md:697-708` (§3.23) is internally contradictory.** The code block still shows old `instances` → `ok=true, count=0`, while the paragraph below says it now returns `ok=false` + `E_SNAPSHOT_NO_MIG`. At this HEAD, `instances --from-snapshot` (no `module_graph`) returns `ok=false`, `E_SNAPSHOT_NO_MIG` (verified); the block appears to be pre-fix history but is not labelled as such.
- **O-4 — Snapshot freshness is point-in-time (no stale detection), consistent with the docs.** After editing a copied source (`s1_reg <= s0_reg` → `s1_reg <= s2_reg`), an old snapshot still gave `s0_reg` as a driver while live/session-refresh gave `s2_reg`. `snapshot list` has no freshness flag; docs do not promise one. Not a defect, but clients must know snapshots are immutable point-in-time artifacts. (Cache, in contrast, correctly missed on the content change; see §5.)

---

## 2. Capabilities / counts / visibility results (all pass)

Command: `run_cli.py capabilities --json` (rc=0, direct envelope; no `result` wrapper), plus `--json --include-exp`, `--json --compact`, `--json --recommended`.

- Top level: `schema_version=="1"`, keys `layers, core_groups, counts, planned_new, bit_precision, json_contract, commands`.
- `counts`: `total=48`, `by_layer={core:42, exp:6}`, `core_by_group={semantic:24, verify:3, scope:1, locate:10, state:4}`.
- Default `commands`: 42 (all `layer=="core"`); with `--include-exp`: 48 (6 exp). Envelope distribution: default core 26 `standard` + 16 `direct`; include-exp 32 `standard` + 16 `direct` — matches `docs/BETA_CONTRACT.md:99-104` (`48 canonical / 42 default-visible / 2 aliases`, `32 standard / 16 direct`).
- Aliases: exactly 2 (`trace fanin`→`drivers`, `trace fanout`→`loads`).
- Layers in JSON: `core` (42), `view` (0 commands; human, stable, json_required=false), `exp` (6, hidden by default), `dev` (0), `out` (0). Only `core` is listed by default; matches `docs/agent/CAPABILITIES_EN.md:14-24`.
- All core commands: `json=true`, `readonly=true`, `schema_version=="1"`; `write_scope` values `none|cache|output`. No invariant break.
- `--recommended` lists 20 commands (subset); counts remain the global counts (documented runtime counts, not a subset count).
- `.json_contract.session`: `ops` (10) / `builtin_ops=[version]` / `unsupported_ops=[stats]`; `verify_consistency.checks=[reciprocity,bit,connection]`, default `[connection]`.
- `--compact` session block = `{"ops":[...10...],"unsupported":["stats"]}`; no builtin list in compact. Full contract is the documented place for it.
- `python3 tools/gen_agent_skill.py --check` → `agent-capabilities: PASS` (generated capability reference is in sync). This gate does not check `request.op`/`entrypoint` consistency.

## 3. `session --serve` JSON-lines results

Startup/clean env, one process, all requests via stdin; per-line responses, process rc=0.

| request | result summary |
|---|---|
| `{"op":"version"}` | `ok:true`; `schema_version:"1.0"`, `package_version:"0.3.17"` |
| `graph_nodes` match `s1_reg` | `ok:true`; `total=9` |
| `graph_edges` | `ok:true`; `total=720` |
| `drivers` signal `Scheduler_minimal.s1_reg` depth 1 | `ok:true`; `count=2` |
| `loads` signal `Scheduler_minimal.s0_reg` | `ok:true`; `count=32` |
| `paths` src s0_reg → dst s1_reg | `ok:true`; `found:true`, `hop_count:1`, `directed:false`, `mode:"structural"` |
| `dataflow` src s0_reg → dst s1_reg | `ok:true`; `is_reachable:true`, `paths_count:1`, `truncated:false` |
| `instances` | `ok:true`; `count:7` |
| `scope` path `Scheduler_minimal` | `ok:true`; `scope:"Scheduler_minimal"`, `module_type:"Scheduler_minimal"` |
| `verify_claim` driver s1_reg ← s0_reg | `ok:true`; `status:"verified"` |
| `verify_consistency` checks `[reciprocity,bit,connection]` | `ok:true`; `verified:false`, `coverage_complete:false` (reciprocity unknown because sample truncated), bit_mapping pass, connection pass |
| `verify_consistency` (no checks) | `ok:true`; `verified:true`, coverage_complete true, checks=[connection pass] |
| missing `op` / `op:""` / `op:123` | `ok:false`; `E_INVALID_REQUEST`; `op` omitted (or `""` echoed for empty string); `error.type:"InvalidRequest"` |
| non-string `request_id` | `ok:false`; `E_INVALID_REQUEST`, response omits `request_id` |
| `{"op":"stats"}` | `ok:false`; `E_UNSUPPORTED_OP`, `error.type:"UnsupportedOperation"`, msg `unsupported op: stats`; `request_id` echoed |
| `{"op":"bogus_op"}` | `ok:false`; `E_UNSUPPORTED_OP` |
| unknown show target `drivers`/`loads` | see **P1-2** (`ok:true`, `resolution:"not_found"`) |
| unknown `paths` source | `ok:false`; `E_SIGNAL_NOT_FOUND`, `error.type:"SignalNotFound"` |
| unknown `dataflow` source | `ok:false`; `E_HANDLER_FAILED` (see **P2-3**) |
| unknown `scope` path | `ok:false`; `E_INVALID_REQUEST` |
| unknown `instances` path | `ok:false`; `E_INVALID_REQUEST` |
| invalid claim type `{"type":"bogus_type"}` | `ok:false`; `E_INVALID_REQUEST`; message includes `InvalidClaimError` and lists valid types |
| claim missing required field (`driver`) | `ok:true`; `status:"unknown"`, `machine.unknown_kind:"unverifiable"` (same as CLI `ok:true`/unknown) |
| `verify_consistency` unknown check name | `ok:true`; `unknown_checks:["not_a_check"]`, check status `unknown`, `verified:false` |
| `verify_consistency` `checks:[]` | see **P1-1** |
| `arguments` nested mapping | merged; e.g. `{"op":"drivers","arguments":{"signal":"Scheduler_minimal.s1_reg","depth":1}}` → `ok:true`, count 2 |
| `version` with non-mapping arguments | see **P2-9** (accepted) |

- **Envelope shape**: success = `{ok:true, op, [request_id], result}`; failure = `{ok:false, [op], [request_id], error_code, error:{type,message}}`; matches `json_contract.session.success/failure`. `op` is omitted for unparseable JSON/non-object roots; present when known; `request_id` is echoed when it is a string. Process rc is 0 for per-line errors (including invalid JSON, invalid ops); stderr only has compiler diagnostics.
- **Unparseable lines**: `not json`, `[]`, `"str"` each produced a structured `E_INVALID_REQUEST` line, `op` omitted, and the next valid request still succeeded. Blank lines are skipped (no response).
- **Startup failure**: `session --serve --filelist /nonexistent` printed one structured `E_INVALID_REQUEST` (op omitted) and exited rc=1. Missing both `--file`/`--filelist` also yields startup error rc=1.
- **`session --serve --from-snapshot <tag>`**: works (v2 snapshot: `version`/`drivers`/`instances` all ok); no-MIG snapshot yields `E_HANDLER_FAILED` (see P2-6).
- **Session refresh/freshness**: with a live session, changing the copied source between requests (`s1_reg <= s0_reg` → `s1_reg <= s2_reg`) changed the `drivers` result from containing `s0_reg` to containing `s2_reg` on the next request (refresh checks source identity per request, as contract `notes` say). Verified no stale graph.
- **`session --request`** (hidden transport): `{"op":"version","request_id":"rq1"}` prints only `{"schema_version":"1.0","package_version":"0.3.17"}` (result-only; no envelope/request_id echo); `capabilities` works. It is not covered by the `session --serve` contract's op lists; only architecture/review/claims artifacts mention the hidden adapter.

## 4. CLI JSON failure / no-silent-empty checks

All commands used `--json`; rc printed is the real process rc.

| case | command | result |
|---|---|---|
| missing source option | `stats --json` | rc=1, ok=false, top `error_code=E_USAGE`, recovery fields present (hint/next/doc/retryable) — matches JSON_ENVELOPE_EN example |
| nonexistent `--file` | `stats --file /tmp/.../missing.sv --json` | rc=1, ok=false, top `E_FILE_NOT_FOUND`; `command:"stats <path>"`; message `Source file not found: ...` |
| nonexistent `--filelist` | `stats --filelist /tmp/.../missing.f --json` | rc=1, ok=false, top `E_FILE_NOT_FOUND` (NOT documented `E_FILELIST_NOT_FOUND`; **P2-4**) |
| empty filelist | `stats --filelist empty.f --json` | rc=1, ok=false, `E_FILELIST_INCOMPLETE`, errors[]; no silent empty |
| filelist with missing source | `stats --filelist missing_source.f --json` | rc=1, ok=false, `E_FILELIST_INCOMPLETE` "有 1 个条目缺失/不可解析" |
| malformed filelist line | `stats --filelist bad.f --json` | rc=1, ok=false, `E_FILELIST_INCOMPLETE` |
| syntax-error SV | `stats --filelist broken.f --json` | rc=1, ok=false, `E_ELABORATION_FAILED`, elaboration_errors |
| unknown target `drivers` | rc=0, ok=false, top error_code absent, `errors[0].error_code=E_SIGNAL_NOT_FOUND`, per-signal `resolution:not_found` (documented hybrid) |
| unknown target `loads` | same as drivers |
| unknown target `paths` | rc=1, ok=false, top `E_SIGNAL_NOT_FOUND`, hint/next/doc/retryable |
| unknown target `dataflow analyze` | rc=1, ok=false, top `E_SIGNAL_NOT_FOUND` |
| unknown target `scope` / `instances` | rc=1, ok=false, `E_INVALID_REQUEST` (**P2-5** vs runbook's `E_TARGET_NOT_FOUND`) |
| invalid claim type `verify claim` | rc=1, ok=false, `E_INVALID_REQUEST`, error text lists valid types |
| malformed `--claim` JSON | rc=1, ok=false, `E_INVALID_REQUEST` ("invalid claim JSON: ...") |
| `--claim-file` missing | rc=1, ok=false, `E_INVALID_REQUEST` ("invalid claim JSON: [Errno 2]...") — arguably file-related, not in runbook table |
| `verify claim` unresolved endpoint | rc=0, ok=true, `status:"unknown"`, `machine.unknown_kind:"unresolved_endpoint"` — correct, unknown ≠ false |
| `verify consistency --checks not_a_check` | rc=1, ok=false, error "unknown check(s): ...", no top-level error_code (allowed by JSON_ENVELOPE_EN "some standard failures") |
| `verify consistency --checks ''` | rc=1, ok=false, error "no checks selected (...)" (**contrast P1-1**) |
| `verify consistency` default | rc=0, ok=true, verified=false/coverage_complete=false due to reciprocity sample truncation; checks all three implemented |
| `verify consistency --checks <all>` | same; bit_mapping/connection pass, reciprocity sample-truncated unknown |
| missing required flag | `stats --json` rc=1 E_USAGE (as above) |
| unknown Typer option | `session --serve ... --no-cache` rc=2, Typer "No such option" (runbook says Typer usage = 2) |

The CLI's missing/bad-path cases are all explicit failures (no silent empty results); the only `ok:true` unresolved case observed is the session `drivers`/`loads` issue P1-2.

## 5. Snapshot / cache / fresh-vs-stale results (passes)

Environment variables used and honored:

- `SVQ_CACHE_DIR=/tmp/svq_audit3/cache` held cache files (e.g. `/tmp/svq_audit3/cache/9e133770e3177e5a.pff384298.json.gz`).
- `SVQ_SNAPSHOT_DIR=/tmp/svq_audit3/snap` held snapshots; default resolution also verified: with only `HOME=/tmp/svq_audit3/home2` (no snapshot env), `snapshot save` wrote `~/.svq/cache/snapshots/homepath3.json`; with only `SVQ_CACHE_DIR`, it wrote `/tmp/svq_audit3/xdgcache/snapshots/defaultpath3.json`. Matches `docs/agent/CAPABILITIES_GENERATED.md:64` / `docs/USER_GUIDE_EN.md:63-70`.
- Cache metadata (only where a command exposes it): `graph nodes ... --json` → `params.cache = {status:"miss"|"hit"|"disabled", key: "...", capabilities:["graph","mig"]}`. First run miss, repeat hit, `--no-cache` disabled (key null). (Trace commands show `no_cache` in params but no `cache` field, consistent with "when a command exposes cache metadata".)
- Cache freshness: after editing `s1_reg <= s0_reg` → `s1_reg <= s2_reg` in a copied fixture, the key changed (`57685fda064976c9` → `b18aa3b6ac4493df`), status became `miss`, and `drivers ... s1_reg` returned `s2_reg` (no stale hit). Good.
- Snapshot save: `snapshot save <sv> --filelist FL --tag audit3_v2 --json` → rc=0, `path:/tmp/svq_audit3/snap/audit3_v2.json`, `node_count:356`, `edge_count:720`, `elaboration_errors:0`, file has `version:"2.0"`/`module_graph` present. Requires the positional source path (help confirms).
- `snapshot list --json` (no tag) returned a JSON **array** (list root) with 1 entry, `module_graph_present:true`, instances 7, ports 25; `snapshot list audit3_v2 --json` returned an **object** root with `version:"2.0"` — matches `CAPABILITIES_GENERATED.md:74`.
- `drivers ... --from-snapshot audit3_v2 --json` → rc=0 `ok:true` (loaded v2 snapshot).
- Snapshot missing-MIG simulation: `instances --from-snapshot audit3_nomig --json` → rc=1, `E_SNAPSHOT_NO_MIG`; `drivers` → rc=0, `ok:false`, `errors[0].error_code=E_INTERNAL` (P2-6); session → `E_HANDLER_FAILED`.
- Snapshot missing tag: `drivers ... --from-snapshot nosuchtag --json` → rc=1, ok=false, top `E_INVALID_INPUT`, "Snapshot not found: nosuchtag" (explicit, not silent).
- Stale snapshot after source change: old snapshot (created before changing `s1_reg <= s2_reg`) returned `s0_reg` drivers; live and session-refresh returned `s2_reg`. Expected for a point-in-time snapshot (docs do not promise freshness checks) — observation O-4.
- Snapshot of source text: snapshot bytes contain nodes/edges/module_graph, no source text field; consistent with docs.

## 6. Other documentation / contract checks

- `USER_GUIDE_EN` §2b "Supported ops" lists all 10 ops + `version`; all 10 were exercised and work; `stats` is rejected with `E_UNSUPPORTED_OP`. **However**, the same §2b line 160 `verify_consistency` statement is stale (**P2-7**).
- `USER_GUIDE_EN` §2c error-code placement (`trace/hybrid errors[].error_code`, operational top-level `error_code`, "some standard failures only error + errors[]", session `error_code + error object`) matches probes (drivers hybrid, stats missing file, verify consistency unknown-check, session failures).
- `JSON_ENVELOPE_EN.md` "unknown vs false" and `verify_claim` `machine` fields matched (session and CLI unresolved claim → `status:unknown`).
- `docs/agent/CAPABILITIES_EN.md:35` points at `json_contract.session`; present. `CAPABILITIES_GENERATED.md` generated check passes.
- `docs/agent/QUERY_PROTOCOL_EN.md:98-100` says exact op list is in `capabilities` (true via `ops`; request.op stale is P2-1) and "not a network service" (not independently verified; no listener is started by the code path).
- `docs/validation/2026-12-24_P215_POST_CLOSURE_DOC_AUDIT.md` general functional checks match this HEAD where retested (version 0.3.17, counts 48/42/6, session ops, snapshot v2, verify consistency total_violations 0). Its line 55 acknowledged the stale `request.op` but did not treat it as an issue.
- `docs/dev/LOCAL_GRAPH_SESSION.md` also says "dataflow endpoint parity remains P194.5h"; still observable via P2-3, and its status line is stale (P2-8).
- **Not tested/claimed**: full canonical (forbidden by scope), all 48 commands, all e2e fixtures, network behavior, wheel packaging. All results are at detached HEAD `5cc12a54` with the clean env above.

## 7. Key raw artifacts (all under `/tmp/svq_audit3/`)

- `session_probe.jsonl` / `.out` — all 10 ops, version, stats, invalid requests.
- `session_probe2.jsonl` / `.out` — unknown targets, checks=[], verify null/malformed.
- `session_badlines.jsonl` / `.out` — malformed JSON/non-object root recovery.
- `cli_*.out` — CLI error envelopes (`drv_miss`, `lod_miss`, `path_miss`, `df_miss`, `scope_miss`, `inst_miss`, `vc_all`, `vc_unknowncheck`, `vc_emptychecks`, `stats_*`, ...).
- `gn_run1/2/3_changed.json`, `gn_true_nocache.json`, `drv_after_change.json` — cache hit/miss/disabled and source-change freshness.
- `snap_save.out`, `snap_list.out`, `snap_list_tag.out`, `snap_nomig_*.out`, `session_snap*.out`, `session_refresh.py` — snapshot paths, list roots, no-MIG, session refresh.
- `cap_exp.json`, `cap_compact.json`, `cap_rec.json`, `/tmp/svq_audit3_capabilities.json` — capabilities counts/visibility.
- `fl_empty.out`, `fl_mssrc.out`, `fl_broken.out` — no-silent-empty checks.
- Audit worktree remains unmodified: `git status --porcelain` empty.

## 8. Suggested order if someone acts on this (no fixes performed)

1. **P1-1** — preserve explicit empty `checks` (remove `or` defaulting for present keys).
2. **P1-2** — make session `drivers`/`loads` unresolved-target behavior match the documented hybrid failure (or explicitly document the session's `resolution`-only success semantics).
3. **P2-1** — fix the `session.request.op` string (and add a contract test over `ops+builtin_ops`).
4. **P2-2** — remove `[--no-cache]` from the session entrypoint or add the option.
5. **P2-3** — map session `dataflow` unresolved endpoints to `E_SIGNAL_NOT_FOUND`.
6. **P2-4/P2-5** — make the error-runbook codes match emitted codes (or emit them).
7. **P2-6** — map missing-MIG snapshot failures to `E_SNAPSHOT_NO_MIG` across MIG ops/session.
8. **P2-7/P2-8** — refresh the two stale doc statements.
9. **P2-9** — validate `arguments` for `version`.
