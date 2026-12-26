# Independent audit report — worker 4 (CLI/session/contract truthfulness + stateful workflows)

- Repo: `/private/tmp/svq_audit3_w4` (sv_query)
- Base: `adf49e31` (after P218–P221 audit-hardening closed)
- Mode: read-only. No repo edits, no commits. Scratch under `/tmp/svq_audit3_shared/w4/`.
- Date: 2026-12-25
- Timebox: ~35 min

## Method

Exercised the real `run_cli.py` surface with JSON envelopes and exact exit codes on
`sim/tests/fixtures/minimal_3module/filelist.f` plus scheduler_minimal / golden_mini /
minimal_arbiter / wrapper_chain / generate_forms / deep_cross_module / scope_contract /
strict_uart, a synthetic single-module design, and deliberately broken/malformed inputs.
Compared CLI vs Python `open_query` / `GraphSession` / `session --serve`; tested
snapshot save→list→load→compare with isolated `SVQ_SNAPSHOT_DIR`/`SVQ_CACHE_DIR`, cache
cold/warm/`--no-cache`, live source refresh, malformed/truncated/future-version snapshots.
Read `ENVELOPE_FAILURE_CONTRACT`, `ENVELOPE_DIRECT_CONTRACT`, `ENVELOPE_RESULT_SCHEMA`,
`ENVELOPE_INVENTORY`, `ENVELOPE_JSON_SCHEMA`, `LOCAL_GRAPH_SESSION`, `CACHE_CONTRACT`,
`COMMAND_SURFACE_RATCHET`, `docs/agent/JSON_ENVELOPE_EN.md`, `KNOWN_LIMITATIONS`,
`CLAIMS` (C-259), and the P218 audit hardening record.

---

## P1

### P1-1 CLI and session `verify consistency` disagree on default checks and produce contradictory `verified` / `coverage_complete`

**Same op, same filelist, opposite verdict.**

CLI (`verify.py:114` default `--checks "reciprocity,bit,connection"`):

```
$ python3 run_cli.py verify consistency --filelist sim/tests/fixtures/scheduler_minimal/filelist.f --json
{"ok": true, "command": "verify_consistency",
 "params": {..., "checks": ["reciprocity", "bit", "connection"]},
 "result": {"verified": false, "coverage_complete": false,
            "unknown_checks": ["reciprocity"], "total_violations": 0,
            "checks": [{"check":"reciprocity","status":"unknown"},
                       {"check":"bit_mapping","status":"pass"},
                       {"check":"connection","status":"pass"}]}, ...}
```

Session (`graph_session.py:400` and `:455` default `checks=("connection",)`,
matches `capabilities --json .json_contract.session.verify_consistency.default =
["connection"]`):

```
$ printf '%s\n' '{"op":"verify_consistency"}' \
    | python3 run_cli.py session --serve --filelist sim/tests/fixtures/scheduler_minimal/filelist.f
{"ok": true, "op": "verify_consistency",
 "result": {"verified": true, "coverage_complete": true,
            "unknown_checks": [], "total_violations": 0,
            "checks": [{"check":"connection","status":"pass"}]}}
```

Reproduced verdict divergence on 4 fixtures (CLI verified=false → session verified=true):
`scheduler_minimal`, `wrapper_chain`, `generate_forms`, `minimal_arbiter`.

- Expected: one documented default for the same op; `verified`/`coverage_complete` must
  not contradict across surfaces for identical input.
- Actual: session omits reciprocity/bit and reports `coverage_complete: true` +
  `verified: true`; CLI (which includes them, reciprocity unknown) reports
  `coverage_complete: false` + `verified: false`.
- Extra truthfulness problem: verified claim **C-259** states "explicit empty `checks`
  verifies nothing; absent defaults `connection`". That is true only for the session
  API. The CLI default is all three checks, and CLI `--checks ""` is an operational
  error (`rc=1`, `"no checks selected"`), not "verifies nothing". The only test is
  `sim/tests/unit/test_p217_session_checks_empty.py:31`
  (`test_absent_checks_defaults_to_connection`) — session-only; the CLI path was never
  pinned.
- Root cause:
  - `src/sv_query/cli/core/semantic/verify.py:114` — CLI default
    `"reciprocity,bit,connection"`.
  - `src/sv_query/graph_session.py:400` — `def verify_consistency(..., checks=("connection",))`.
  - `src/sv_query/graph_session.py:450-458` — serve handler defaults absent key to
    `("connection",)`.
- Minimal repro: commands above.

---

## P2

### P2-1 `drivers`/`loads` params echo a bogus `"file": "None"` string and drop `filelist`

```
$ python3 run_cli.py drivers top_minimal.sa1.sum_o --filelist sim/tests/fixtures/minimal_3module/filelist.f --json
"params": {"signals": ["top_minimal.sa1.sum_o"], "file": "None", ... }   # no "filelist" key
```

`trace evidence`, `trace profile`, `stats` correctly emit `"file": null` and
`"filelist": "..."` for the same inputs.

- Expected: `params` is "echo of resolved request parameters" (`capabilities`
  `.json_contract.top_level.params`); `file` should be `null` and `filelist` present.
- Actual: literal string `"None"` for `file`, `filelist` absent — the request parameters
  are not truthfully echoed.
- Root cause: `src/sv_query/cli/core/semantic/trace.py:774` (and `:1174`) build
  `"file": str(file)` and never include `filelist`.
- Minimal repro: command above; compare with
  `trace profile top_minimal.sa1.sum_o --filelist ...` (`file: null`, `filelist` present).

### P2-2 `verify consistency` operational failures omit `error_code`

```
$ python3 run_cli.py verify consistency --checks "" --filelist .../minimal_3module/filelist.f --json
{"ok": false, "command": "verify_consistency",
 "error": "no checks selected (use --checks reciprocity,bit,connection)",
 "errors": ["no checks selected (...)"]}      # rc=1, no error_code
```

Same for `--checks bogus` (`"unknown check(s): bogus"`, no code) and
`--signal nosuch` (`"signal 'nosuch' not_found"`, no code). `rc=1`, `ok=false`, but
no `error_code`.

- Expected: `ENVELOPE_INVENTORY` §2 ("失败路径应带 `ok:false` 和
  `error_code`/`errors`") and `docs/agent/JSON_ENVELOPE_EN.md` ("operational failure:
  `rc=1`, `ok=false`, top-level/structured `error_code`").
- Actual: standard command failure has only `ok/command/error/errors`.
- Root cause: `src/sv_query/cli/core/semantic/verify.py:207-210` generic `except
  Exception` emits `{"ok": False, "command": "verify_consistency", "error": str(e),
  "errors": [str(e)]}` with no `error_code`.
- Minimal repro: command above.

### P2-3 CLI and session disagree on unsupported `verify consistency` check names

- CLI: `verify consistency --checks bogus` → `rc=1`, `ok=false`,
  `error: "unknown check(s): bogus"` (operational failure).
- Session: `{"op":"verify_consistency","arguments":{"checks":["bogus"]}}` →
  `ok=true`, `verified=false`, `coverage_complete=false`, `unknown_checks=["bogus"]`.
- `LOCAL_GRAPH_SESSION` §4 explicitly documents the *session* behaviour
  ("unsupported names are returned as unknown checks"), so the CLI contradicts the
  documented contract for the same op.
- Root cause: CLI `verify.py:164`/input validation rejects unknown names before
  building `wanted`; session passes them through to `session_ops.verify_consistency`
  (`graph_session.py:450-458`).
- Minimal repro: both commands above.

### P2-4 Session requests missing required arguments report `E_SIGNAL_NOT_FOUND` (not `E_INVALID_REQUEST`)

```
$ printf '%s\n' '{"op":"drivers"}' '{"op":"paths","arguments":{}}' '{"op":"dataflow","arguments":{}}' \
    | python3 run_cli.py session --serve --filelist .../minimal_3module/filelist.f
{"ok": false, "op": "drivers",  "error_code": "E_SIGNAL_NOT_FOUND",
 "error": {"type": "SignalNotFound", "message": "... signal id not found in graph"}}
{"ok": false, "op": "paths",    "error_code": "E_SIGNAL_NOT_FOUND", ...}
{"ok": false, "op": "dataflow", "error_code": "E_SIGNAL_NOT_FOUND", ...}
```

- Expected: a request that omits `signal`/`src`/`dst` is malformed input
  (`E_INVALID_REQUEST`), per `capabilities .json_contract.session.failure`.
- Actual: `None` is passed to the resolver, which raises `SignalNotFoundError`, so a
  caller is told a signal named "None" does not exist.
- Root cause: `src/sv_query/graph_session.py:419-436` handlers pass
  `request.get(...)` straight through with no required-argument validation.
- Minimal repro: lines above.

### P2-5 `verify claim` silently reports `ok=true / status=unknown` when a required claim field is missing; wrong-type/null is `E_INVALID_REQUEST`

```
{"type":"driver"}                                -> ok=true  status=unknown unknown_kind=unverifiable
{"type":"driver","signal":"top_minimal.sa1.sum_o"} -> ok=true  status=unknown unknown_kind=unverifiable
{"type":"driver","signal":123,"driver":"x"}      -> ok=false E_INVALID_REQUEST
{"type":"driver","signal":null,"driver":null}    -> ok=false E_INVALID_REQUEST
```

`capabilities .json_contract.claim_schema.types.driver.required = ["signal","driver"]`
and `type_rule` says invalid type is an input error.

- Expected: a claim missing a required field is malformed input, not a successful
  "unknown" verification; at minimum it should be flagged distinctly from an
  unresolved endpoint / genuinely unverifiable claim.
- Actual: missing key → `ok=true`, `status=unknown`; an agent can log "no proof"
  instead of fixing the request.
- Root cause: `src/sv_query/trace/core/query/verification.py:485-487`
  (`if not sig or not drv: return claim_result(..., "unknown", reason="claim requires
  signal + driver")`).
- Minimal repro: claims above.

### P2-6 Snapshot "not found" uses wrong/inconsistent error codes

```
$ python3 run_cli.py snapshot list nosuchtag --json
{"ok": false, "tag": "nosuchtag", "error": "snapshot not found", "error_code": "E_INVALID_REQUEST"}   # rc=1

$ python3 run_cli.py snapshot compare w4tag nosuchsnap --json
{"ok": false, "command": "snapshot_compare", "error": "Snapshot not found: nosuchsnap", "error_code": "E_INVALID_REQUEST"}

$ python3 run_cli.py drivers top_minimal.sa1.sum_o --from-snapshot nosuchsnap --json
{"ok": false, ..., "error_code": "E_INVALID_INPUT", "retryable": true}   # rc=1
```

- Expected: missing snapshot is not a malformed request; a stable
  `E_SNAPSHOT_NOT_FOUND` (or existing `E_TARGET_NOT_FOUND`) across all snapshot
  consumers, and `retryable=false`.
- Actual: `E_INVALID_REQUEST` for `snapshot list`/`compare`, `E_INVALID_INPUT`
  (retryable=true) for `--from-snapshot`; the same condition maps to different codes.
- Root cause: `src/sv_query/cli/core/state/snapshot.py:290-291, 349-350, 387-388`
  hard-code `E_INVALID_REQUEST` for "snapshot not found"; the load path raises
  `ValueError`, mapped later to `E_INVALID_INPUT`.
- Note: overlaps P218 OBS-S2 ("one invalid-snapshot taxonomy", C08/S04), but the
  *missing-tag* legs above are still inconsistent at `adf49e31`.
- Minimal repro: commands above.

### P2-7 `snapshot save` silently ignores the required PATH positional when `--filelist` is supplied

```
$ python3 run_cli.py snapshot save /definitely/not/a/path --tag ghost \
    --filelist sim/tests/fixtures/minimal_3module/filelist.f --json
{"ok": true, "tag": "ghost", "path": ".../ghost.json", "files": 3, "node_count": 104, ...}
```

- Expected: the required `path` argument is validated or explicitly documented as
  unused when `--filelist` is provided (at minimum a warning / no silent ignore).
- Actual: nonexistent path accepted; the positional is ignored entirely.
- Root cause: `src/sv_query/cli/core/state/snapshot.py:119-123`
  (`if filelist: _get_tracer_from_filelist(...) else: _get_tracer_from_file(path)`).
- Minimal repro: command above (use an isolated `SVQ_SNAPSHOT_DIR`).

### P2-8 `session --serve` is not quiet in JSON mode; emits `[Phase 4] ...` to stderr

```
$ printf '%s\n' '{"op":"drivers","arguments":{"signal":"t.y"}}' \
    | python3 run_cli.py session --serve --file /tmp/.../reflive.sv >/tmp/s.out 2>/tmp/s.err
# stdout: one valid JSON line
# stderr (71 bytes):
[Phase 4] target=None: configured 1 instance paths for DriverExtractor
```

The equivalent CLI call has empty stderr:
`python3 run_cli.py drivers t.y --file ... --json >/dev/null 2>...` → 0 bytes.

- Expected: `README.md` ("JSON mode is quiet by default; use `--verbose` to keep
  stderr") and claims C-63/C-77 ("JSON mode quiet by default with `--verbose` escape";
  "JSON default suppresses logger stderr"). Serve mode is a JSON surface.
- Actual: a raw `print(..., file=sys.stderr)` guard via `is_quiet()`, which the serve
  entry point never enables; also fires on the live-refresh rebuild path (twice in a
  2-request session).
- Root cause: `src/sv_query/trace/core/builder/passes/instances.py:159-166` guarded by
  `is_quiet()`; `src/sv_query/cli/core/locate/session_cmd.py:54-84` (`_serve`) never
  enters a quiet context.
- Minimal repro: command above (also observable in `session --serve` with a filelist
  when a rebuild happens).

### P2-9 Snapshot restore loses top-module metadata and reports `top_ambiguous:false`

```
# fresh
$ python3 run_cli.py drivers top_minimal.sa1.lp1.stage1_q --filelist .../minimal_3module/filelist.f --json
"top_ambiguous": true, "top_modules": ["synchronizer", "top_minimal"]

# same graph restored from a snapshot saved from that filelist
$ python3 run_cli.py drivers top_minimal.sa1.lp1.stage1_q --from-snapshot a --json
"top_ambiguous": false, "top_modules": []
```

- Expected: if top-module information is unavailable from a graph-only snapshot, it
  should be explicit (`null`/unknown), not `false` ("provably not ambiguous").
- Actual: a false negative for top ambiguity; the result metadata contradicts the
  fresh build for the same graph.
- Root cause: snapshot save persists graph + MIG only
  (`src/sv_query/cli/core/state/snapshot.py:145-150`), while
  `tops = tracer.list_top_modules()` (`src/sv_query/cli/core/semantic/trace.py:416`)
  returns `[]` for a snapshot-hydrated tracer, which the result reports as
  `top_ambiguous: false`.
- Minimal repro: commands above.

### P2-10 Ambiguous signals use `rc=0 / ok=false` with `E_SIGNAL_AMBIGUOUS`, outside the closed failure-contract allowlist (and with inconsistent top-level `error_code`)

```
$ python3 run_cli.py drivers data_i --filelist .../minimal_3module/filelist.f --json
rc=0, ok=false, top error_code=E_SIGNAL_AMBIGUOUS, errors[0].error_code=E_SIGNAL_AMBIGUOUS
$ python3 run_cli.py loads data_i --filelist ...
rc=0, ok=false, top error_code=E_SIGNAL_AMBIGUOUS
$ python3 run_cli.py trace evidence data_i --filelist ...
rc=0, ok=false, top error_code=None,  errors[0].error_code=E_SIGNAL_AMBIGUOUS
$ python3 run_cli.py trace profile data_i --filelist ...
rc=0, ok=false, top error_code=None,  errors[0].error_code=E_SIGNAL_AMBIGUOUS
```

- `ENVELOPE_FAILURE_CONTRACT` §3 declares the hybrid allowlist **closed** and lists only
  the four commands with `E_SIGNAL_NOT_FOUND`; §4 says "not found" is only allowed in
  those four commands with that code. Ambiguous targets add a fifth semantic case
  across 6 commands (drivers/loads/fanin/fanout/evidence/profile), and the top-level
  `error_code` presence is inconsistent between them.
- `docs/architecture/json_contract_2026-10-31.md:271` does document ambiguous →
  `ok=false` + `errors[].error_code=E_SIGNAL_AMBIGUOUS`, so this is primarily a
  contract/doc drift (failure contract vs architecture doc) plus surface inconsistency,
  not a crash.
- Root cause: per-signal error mapping at
  `src/sv_query/cli/core/semantic/trace.py:655` / `:1086`,
  `trace_evidence.py:303`, `trace_profile.py:328`.
- Minimal repro: commands above (`data_i` is ambiguous in minimal_3module).

---

## Parity observations (not raised as defects, may be intended)

- `session` `paths` drops `src_resolved`, `dst_resolved`, and `bits` relative to CLI
  `paths` (`graph_session.py:337-360`). A session caller cannot see bit precision /
  coarse fallback for the endpoints.
- `session` `dataflow` returns a much narrower payload (`from/to/is_reachable/
  paths_count/truncated/truncation_reason/paths` as signal-name lists) than CLI
  `dataflow analyze` (bits, expansions, timing_risk, segments, evidence, ...). Docs note
  "dataflow endpoint parity remains P194.5h", so likely known.
- `session --request` (hidden one-shot adapter) accepts `--filelist`/`--from-snapshot`
  but ignores them and returns `E_UNSUPPORTED_OP` for every declared graph op; it only
  serves `version`/`capabilities`. This is already documented in review artifacts /
  KNOWN_LIMITATIONS §3.17, so not re-filed.

---

## What passed

- **Standard success envelopes / result schemas**: `stats`, `drivers`, `loads`,
  `dataflow analyze`, `verify claim`, `trace evidence/profile` all emit
  `{ok,command,params,result,errors}`; result keys match
  `capabilities .json_contract.commands[...]`. `drivers`/`loads` result keys match
  `['signals','total_signals','total_count','total_pre_filter','truncated',
  'failed_signals']`.
- **Direct envelopes**: `instances`, `connections`, `hierarchy`, `scope`, `ports`,
  `params`, `class`, `paths`, `capabilities`, `snapshot *` expose their documented
  per-command roots.
- **Operational error handling**: missing filelist → `rc=1/ok=false/E_FILELIST_NOT_FOUND`;
  elaboration errors → `E_ELABORATION_FAILED` with compiler text; unknown command →
  `rc=2/E_USAGE`; unknown signal → `E_SIGNAL_NOT_FOUND`; ambiguous → explicit candidates
  (e.g. `data_i` lists `top_minimal.sa1.data_i`, `top_minimal.sa1.lp1.data_i`).
- **Suggestions/candidates**: near-miss paths produce candidate lists
  (`top_minima.sa1` → `top_minimal.sa1, ...`); `trace lookup`/`manifest` unknown path is
  data (`ok=true, found=false`) exactly as `ENVELOPE_FAILURE_CONTRACT` §4 requires.
- **Verification semantics**: `verify claim` driver verified/contradicted/unknown are
  correct on probes; unknown endpoint carries
  `machine:{status:unknown,unknown_kind:unresolved_endpoint}`; wrong/unknown claim type
  → `E_INVALID_REQUEST`; `verify structural` is honest (`verified:false`,
  `coverage_complete:false`, `unknown_checks:["symmetry"]`); `verify evidence` exposes
  `is_verified:false, verification_basis:"none", credibility_score:0.0` instead of
  pretending evidence exists.
- **Snapshot lifecycle**: save→list→load→compare roundtrip works; `snapshot list` is a
  list without tag and an object with a tag (documented dual root); malformed JSON and
  truncated payloads fail explicitly (`E_INVALID_INPUT`, `result` absent); future/old
  schema versions are rejected (`unsupported snapshot version '99.0'`); legacy snapshots
  without MIG correctly return `E_SNAPSHOT_NO_MIG` for `instances` (`m3snap`,
  `audit_snap`); `connections --from-snapshot` works.
- **Cache**: cold vs warm vs `--no-cache` outputs are identical for `drivers`;
  `--no-cache` writes no cache entry; editing source between runs invalidates the cache
  and returns the new driver.
- **Session/statefulness**: `session --serve` supports the declared ops
  (`graph_nodes/edges`, `drivers`, `loads`, `paths` with `src/dst`, `dataflow` with
  `src/dst`, `scope`, `instances`, `verify_claim`, `verify_consistency`,
  `capabilities`, `version`), `stats`/unknown ops return `E_UNSUPPORTED_OP`, parse
  errors return a structured `E_INVALID_REQUEST`, and a live source edit between two
  serve requests is picked up (`t.a` → `t.c`).
- **Docs/README**: README quickstart (`graph nodes`, `drivers Scheduler_minimal.s0_reg`)
  works; capability counts `48 canonical / 42 core / 6 exp`, `32 standard / 16 direct`,
  `2 aliases` match `COMMAND_SURFACE_RATCHET`.
- **Constants**: `8'd171` reporting width `[0,0]` / driver width 1 is a documented
  known limitation (`KNOWN_LIMITATIONS` §3.16), not re-filed.

## Cleanup

- Only `/tmp/svq_audit3_shared/w4/` and `~/.svq/cache/snapshots/w4t1.json` were written;
  `w4t1` was deleted via `snapshot delete --force`. Repo tree untouched.
