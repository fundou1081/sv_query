# P215 post-closure documentation coherence + functional spot-check audit

- Worktree: `/tmp/svq_post_p215_docs`, branch `worker/post-p215-docs`, base `7cc254e7`
- Date: 2026-12-24
- Scope: read-only audit of top-level/current docs after P215.6 closure; plus docs-only safe edits (no source/tests/tools/PLAN/CURRENT_TODO-logic/CLAIMS/INDEX edits).
- Facts assumed: P215.6 CLOSED, P215 root completed, current PLAN item P216 (merged P193.10/P210.1/P194.5d), final canonical 4469/0/126 + static all pass (log sha e615315f…), cache 5.29 / graph semantics 85 / snapshot 2.0.

## 1. Stale doc table (line numbers are pre-edit)

| file:line | old claim | actual status | recommended edit |
|---|---|---|---|
| docs/BETA_CONTRACT.md:66-79 (§5b) | Session supports only `graph_nodes graph_edges drivers loads paths dataflow`; explicitly "does not support `verify_claim`, `verify_consistency`, `scope`, `instances`, `stats` → E_UNSUPPORTED_OP" | `capabilities --json` `json_contract.session.ops` = `dataflow, drivers, graph_edges, graph_nodes, instances, loads, paths, scope, verify_claim, verify_consistency` + builtin `version`; only `stats` is unsupported. Contradicts capabilities and USER_GUIDE_EN §2b. | Fixed: corrected op list, "only stats unsupported". |
| docs/KNOWN_LIMITATIONS.md:3 | `更新: 2026-12-08 (… graph semantics 62)` | graph semantics is 85 (and cache 5.29 / snapshot 2.0) per P215.6 evidence. Stale semantics number. | Fixed: date + `graph semantics 85 / cache 5.29 / snapshot 2.0`. |
| docs/MIGRATION_1_0_EN.md:3 | `Current status: 0.3.15 beta` | Released version is 0.3.17 (PyPI/tag v0.3.17). Stale version. | Fixed: `0.3.17 beta`. |
| docs/MIGRATION_1_0_EN.md:47-48 | "remaining gates are external trial users (P193.10) and external benchmark (P194.5d)… until both resolved" | Per current PLAN, P193.10/P210.1/P194.5d are merged into single P216 external validation closure. Wording predates the merge. | Fixed: now references P216 merge; beta caveat retained until P216 resolves. |
| CURRENT_TODO.md:6 | last-update note ends "当前项 P193.10" | Current item is P216 (merged) per line 12. Self-contradiction. | Fixed: "当前项 P216". |
| CURRENT_TODO.md:29 | execution-order note "当前项 P193.10" | Same as above; P216 is the current leaf. | Fixed: "当前项 P216". |
| TESTING.md:12 | mirror row value 4469 but description still cites P215.3.3c gate 4158/0, cache 5.16 / graph semantics 73 | Current closure is P215.6 run4 4469/0, cache 5.29 / graph 85 / snapshot 2.0, fingerprint 0c472271130e. Mirror text was behind the value column. | Fixed: description aligned to P215.6 acceptance, links evidence doc. |
| docs/architecture/v1_admission_2026-12-05.md:34 (G9) | references `MIGRATION_1_0.md` (no such file) | Only `docs/MIGRATION_1_0_EN.md` exists. | Fixed: `MIGRATION_1_0_EN.md`. (In backticks, so check_docs did not flag it.) |

### Checked but NOT changed (intentionally)
- README.md: update line `2026-12-08 (0.3.17 … P208 …)` and `验证状态（2026-11-11）` table are explicitly dated historical snapshots, not false current-status claims; no "P215 in progress" text. Left as-is to avoid broad rewrite.
- docs/INDEX.md: fully current for P215.6 (4469, cache 5.29, graph semantics 85 at CURRENT_TODO, fingerprint, evidence link). Historical "prior canonical baseline 4158 passed" and P215 phase cards are history-only; not rewritten.
- P215 phase cards (INDEX dev rows, review artifacts) describe their own snapshot; not stale status.
- No live "P215.6 pending" / "P215 in progress" / "bit_expansion legacy debt" claim found in the audited top-level docs. The only `bit_expansion`/legacy/target_cutover mentions are history cards and CURRENT_TODO's P214 phase-conclusion narrative (explicitly historical), which is accurate.

## 2. Functional spot checks (clean env: PYTHONPATH=$PWD/src, SVQ_CACHE_DIR=/tmp/svq_audit_cache, SVQ_SNAPSHOT_DIR=/tmp/svq_audit_snap)

Fixture: `sim/tests/fixtures/scheduler_minimal/filelist.f`.

| check | command | result |
|---|---|---|
| version | `run_cli.py --version` | `0.3.17`, rc=0 |
| capabilities rc/schema | `run_cli.py capabilities --json` | rc=0; direct envelope; `schema_version=1`; `counts.total=48`, `core=42`, `exp=6`; 42 visible; groups semantic 24 / verify 3 / scope 1 / locate 10 / state 4 |
| exp surface | `capabilities --json --include-exp` | exp = `audit, trace impact, diagnose, trace overview, review render, architecture graph` (6) — matches 42 core + 6 exp |
| session contract | `capabilities.json_contract.session` | ops = dataflow/drivers/graph_edges/graph_nodes/instances/loads/paths/scope/verify_claim/verify_consistency; builtin_ops=[version]; unsupported_ops=[stats] → confirms BETA_CONTRACT §5b was stale |
| stats | `stats --filelist FL --json` | ok=true, rc=0; result keys modules/nodes/edges/elaboration_errors |
| drivers (trace) | `drivers Scheduler_minimal.s0_reg --filelist FL --json` | ok=true, rc=0; command=trace_fanin |
| paths | `paths Scheduler_minimal.s0_reg Scheduler_minimal.s1_reg --filelist FL --json` | ok=true, rc=0; directed=false, found=true, hop_count=1, structural |
| dataflow | `dataflow analyze s0_reg s1_reg --filelist FL --json` | ok=true, rc=0; from/to resolved, precision=bus |
| trace evidence | `trace evidence Scheduler_minimal.s0_reg --filelist FL --json` | ok=true, rc=0; command=trace_evidence |
| verify consistency | `verify consistency --filelist FL --json` | ok=true, rc=0; checks reciprocity/bit/connection; total_violations=0 |
| verify claim | `verify claim --claim '{"type":"driver",...}' --filelist FL --json` | ok=true, rc=0; status=verified for s0_reg→s1_reg |
| snapshot save v2 | `snapshot save Scheduler_minimal.sv --filelist FL --tag audit_v2 --json` | ok=true, rc=0; node_count=356, edge_count=720, elaboration_errors=0; file `snapshot_version=2.0` |
| snapshot list | `snapshot list --json` | list-root (direct double-root contract); 1 entry; `module_graph_present=true`, instances=7, ports=25 |
| snapshot load | `drivers Scheduler_minimal.s1_reg --from-snapshot audit_v2 --json` | ok=true, rc=0; loads v2 snapshot live-equivalent |

Notes:
- `paths` uses the direct envelope (payload at top level, no `result`), consistent with docs. My first attempt passed a non-existent signal (`s0_next`) → got `ok=false`, `E_SIGNAL_NOT_FOUND`, rc=1 for dataflow — correct explicit behavior (no silent empty).
- `snapshot save` requires a positional PATH (source); path + `--filelist` works. Documented only implicitly by CLI help; not a doc contradiction.

## 3. Unresolved conflicts / caveats
- None blocking docs coherence. The only true current-behavior contradiction found (BETA_CONTRACT §5b vs capabilities) is now fixed.
- Residual (out of scope / intentionally untouched): README dated snapshot blocks (2026-11-11/2026-12-08) still show older context; they are labeled historical and were not treated as false current claims.
- `capabilities.json_contract.session.request.op` advertises a shorter op string (`graph_nodes|graph_edges|drivers|loads|paths|dataflow|version`) than `session.ops`; that is a source-side descriptor nuance, not a doc edit target here.

## 4. Safe doc edits applied (docs-only; no tests/source)
1. docs/BETA_CONTRACT.md — §5b session supported-op list corrected; only `stats` now described as unsupported.
2. docs/KNOWN_LIMITATIONS.md — header refreshed to P215.6 (graph semantics 85 / cache 5.29 / snapshot 2.0).
3. docs/MIGRATION_1_0_EN.md — version 0.3.15→0.3.17; remaining-gates wording → P216 merged external closure.
4. CURRENT_TODO.md — two "当前项 P193.10" labels → "P216".
5. TESTING.md — canonical mirror description aligned to P215.6 run4 (cache 5.29 / graph 85 / fingerprint 0c472271130e) + evidence link.
6. docs/architecture/v1_admission_2026-12-05.md — G9 `MIGRATION_1_0.md` → `MIGRATION_1_0_EN.md`.

Verification: `python3 tools/check_docs.py` → 死链 0 / 归档引用 0 / 未登记 0 / 计数漂移 0, ✅ pass. No full canonical run (docs-only changes). No commit performed.

## 5. Blockers
- None. All spot checks pass; docs check green; edits are docs-only and uncommitted.
