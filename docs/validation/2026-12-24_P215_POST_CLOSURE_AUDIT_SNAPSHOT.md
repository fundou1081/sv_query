# Independent adversarial audit — snapshot v2 / versions / cache / IR

- Worktree: `/tmp/svq_audit_w1` @ `5cc12a54` (clean; `git status --porcelain` empty after all probes).
- No tracked file edited; no commit; no full canonical. All fixtures/probes are under `/tmp/svq_audit_w1_probes` and `/tmp/svq_audit_w1_cli`.
- Clean-env prefix used everywhere (`E` below):
  ```bash
  E="env -i HOME=/Users/fundou USER=fundou PATH=/Users/fundou/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 PYTHONPATH=/tmp/svq_audit_w1/src /Users/fundou/miniconda3/bin/python3"
  cd /tmp/svq_audit_w1
  ```
- Default targeted regression set (10 files: `test_p215_5_snapshot_v2`, `p200_09_snapshot_json`, `p158_9_2_snapshot_surface`, `d7_cache_snapshot_atomic`, `p196_1_snapshot_capability`, `p215_4c_typed_first_query`, `p215_4d_phase0a`, `p215_4e_port_connection_provenance`, `p215_4f_task_formal_producer`, `p194_2c_graph_session`): **176 passed**.
- Consolidated finding repro: `/tmp/svq_audit_w1_probes/repro_findings.py` (output `/tmp/svq_audit_w1_probes/repro_findings.out`); fixtures in `/tmp/svq_audit_w1_probes/fixtures/`.

Verdict: **P0=0, P1=1, P2=5, observations=2**. The main compatibility matrix, writers, cache bump and IR guard behave as documented; one real provenance-laundering roundtrip and several malformed-input gaps remain.

## Positive checks (reproduced, not just read from tests)

- Constants: snapshot `2.0`, graph schema `2.0`, supported envelopes `{1.0,2.0}`, cache `5.29`, graph semantics `85`, IR `3`; `to_dict()` has `graph_version:2.0`, **no** `version`, and all 12 authority markers; `SnapshotManager.save` / `SignalGraph.save_snapshot` stamp envelope `2.0`; CLI `snapshot save --filelist sim/tests/fixtures/minimal_3module/filelist.f` wrote 2.0/2.0.
- Compatibility: v1 signal/bit/range loads; v1 literal/repeat is a `ValueError` with edge context (direct `from_dict`, manager load, CLI list-detail, `--from-snapshot`); v2 loads and all five endpoint kinds round-trip through `SnapshotManager.save` → `SignalGraph.load_snapshot` (and tracer load); v2 with no `graph_version` + literal/repeat is rejected by both direct read and `save()`; `V=1.0,G=2.0` rejected by direct `from_dict`; unknown envelope/graph versions and missing envelope rejected by manager/tracer/CLI.
- Roundtrip: loading the 307 KB CLI `base_v2` snapshot preserves `nodes`, `edges`, `expression_store`, `assignments`, `expr_trees`, `const_map`, `func_info`, dynamics, unknowns, connection records; no graph key lost; all 12 markers stay fresh.
- IR: v2 + exact IR marker → `legacy_expression_ir=False`, shift query `top.y` has driver `top.a`, claim verified. Removing only `expression_ir_authority` makes the same query return no driver, `query_unknown.kind=legacy_expression_mapping`, and the claim `unknown` with the actionable reason. A v1 all-marker-legacy snapshot returns explicit unknown (`legacy_snapshot_port_layout` first) and never verified.
- No-launder on the raw snapshot path: v1 payload (all markers absent) → `SnapshotManager.save` gives envelope 2.0 / graph 1.0, still no markers; reload `legacy_expression_ir=True`. `save()` of a missing `graph_version` stamps 1.0 (never mirrors envelope).
- Cache: old/new `BuildIdentity` keys differ (`cache_schema` is in the key); a 5.28 entry under the new key misses via version check, and the old key is not found; a 5.29 key hits. Real two-build probe: build1 `miss`, build2 `hit`/`hydrated`, `legacy_expression_ir=False`, `graph_version=2.0`.
- CLI: valid v2 list/show; compare v2 vs valid v1 completed; `--from-snapshot` works for both valid v1/v2 and rejects v1+literal / unknown version with a structured error.

## Findings

### P1-1 — Graph-payload JSON roundtrip silently promotes legacy provenance to fresh (wrong-exact)

- **Fixture/repro:** `/tmp/svq_audit_w1_probes/fixtures/shift_v1_no_markers.json`; run `E /tmp/svq_audit_w1_probes/repro_findings.py`, section `A`. This is a small `module top(...); assign y = a << 4'd2; endmodule` snapshot with **all** `*_authority` markers removed (v1/legacy).
- **Actual:** `g = SignalGraph.load_snapshot(path)` → `legacy_expression_ir=True` (correct). Then `g2 = SignalGraph.from_json(g.to_json())` → `legacy_expression_ir=False`, `expression_ir_authority="p215.5-ir-v1"`, `legacy_port_layout=False` (all markers resurrected). `g2.to_dict()` (with the original `module_graph` reattached) saved by `SnapshotManager.save` is a v2 snapshot; reloading it reports `legacy_expression_ir=False`; `trace fanin top.y` returns driver `top.a` and `query_unknown=None` (stale IR treated exact). Control `SnapshotManager.save(g.to_dict())` without the JSON roundtrip stays legacy (`legacy_expression_ir=True`), so the promotion is caused by the roundtrip.
- **Expected:** per D11/I7 (`docs/dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md:37,243`) and D3's "legacy-loaded graph omits markers", a graph payload without markers must stay legacy (and an IR-sensitive result must be `legacy_expression_mapping`), or the API must refuse the lossy roundtrip. Instead absence is interpreted as "default fresh".
- **Suspected lines:** `src/sv_query/trace/core/graph/models.py:550-553` (fresh defaults), `:937-946` (`from_dict` uses `cls()`, never applies provenance), `:1126-1139` (`to_json`/`from_json`), `:1141-1162` (`save_snapshot` stamps only envelope); `src/sv_query/trace/core/snapshot_manager.py:195-210`. Only `load_snapshot` (`models.py:1165-1174`) calls `apply_snapshot_provenance`.
- **Confidence:** high on behavior and repro. The design does document "from_dict does not apply provenance" (F12, §5.2), but that leaves the default-fresh promotion through its own public `to_json()`→`from_json()` roundtrip, contradicting the no-launder invariant for a path a library caller can take. Even `SignalGraph.load_snapshot` → `to_json` → `from_json` → `save` launders, so this is not only the unsupported "full snapshot via from_json" usage. This is the only P1-level finding; no wrong-exact path was found through the CLI/trace IR guard itself.

### P2-1 — v1 envelope carrying the current IR marker is treated as fresh

- **Fixture:** `/tmp/svq_audit_w1_probes/fixtures/shift_v1_ir_marker_kept.json` (`V=1.0,G=1.0`, `expression_ir_authority=p215.5-ir-v1`); repro section `B`.
- **Actual:** `SignalGraph.load_snapshot` → `legacy_expression_ir=False`; `trace fanin top.y` has `query_unknown=None` and driver `top.a` (the corresponding CLI claim is `verified`).
- **Expected:** contract table row `V=1.0` says `legacy (v1 cannot carry the new IR marker)` (`docs/dev/P215_5...:202`), and §6.2 says "Treating *all* v1/absent-marker payloads as legacy" (`:377-381`). The loader's provenance decision compares only the marker string (`models.py:109-117`), and `validate_graph_payload` does not reject/ignore an IR marker on v1.
- **Confidence:** high on behavior; medium-high on whether a v1+marker is intended to be rejected vs merely nonstandard. Requires a crafted v1 payload; no normal writer emits one yet. Severity P2.

### P2-2 — `SnapshotManager.save` coerces explicit `graph_version: null` to `1.0`

- **Repro:** section `C`: payload `{"version":"2.0","graph_version":null,"nodes":[],"edges":[]}`.
- **Actual:** direct `validate_graph_payload` → `ValueError: unsupported graph schema version None`; `SnapshotManager.save("nullgv", payload)` writes `graph_version: "1.0"` and `load()` then succeeds.
- **Expected:** `save()` should stamp only when the key is absent (contract: missing → 1.0; unknown values reject). An explicit null is an unknown value, not absence; save and load now disagree.
- **Suspected line:** `src/sv_query/trace/core/snapshot_manager.py:201` (`data.get("graph_version") is None` conflates present-null with absent).
- **Confidence:** high behavior; severity P2 (malformed value silently normalized to legacy; endpoint gate still prevents literal/repeat).

### P2-3 — Non-hashable version/kind values raise raw `TypeError`, not the documented `ValueError`

- **Repro:** section `D`:
  ```python
  validate_graph_payload({"version":"2.0","graph_version":[],"nodes":[],"edges":[]})
  # TypeError: unhashable type: 'list'
  validate_graph_payload({"version":"2.0","graph_version":"2.0","nodes":[],
     "edges":[{"src":"a","dst":"b","src_end":{"kind":[]}}]})
  # TypeError: unhashable type: 'list'
  ```
  CLI `snapshot list list_graph_version --json` → rc 1, `E_INTERNAL`, `retryable=true` (same for `snapshot list` of the kind case and `--from-snapshot`). Expected a structured invalid-snapshot error for malformed `graph_version`/endpoint `kind` (F9/F11 describe explicit versions/kind errors).
- **Suspected lines:** `src/sv_query/trace/core/snapshot_schema.py:72` (`kind not in frozenset`) and `:107` (`ENDPOINT_KINDS_BY_GRAPH_VERSION.get(graph_version)`), neither guarding hashability/str. Contract says validator owns membership checks and malformed entries → ValueError.
- **Confidence:** high. Not silent; severity P2 (error type/envelope classification), and it also makes `validate_graph_payload` preempt the parser with a different error class than the documented one.

### P2-4 — Malformed `nodes`/`edges` containers are not type-validated; empty containers silently yield an empty graph

- **Repro:** section `E`: payload with `"nodes": ""` and `"edges": ""` (or `{}`) → `SnapshotManager.load` returns data, `SignalGraph.load_snapshot` succeeds with 0 nodes / 0 edges. If the container is `null`/`5`/a non-empty string/dict of non-dict entries, the loader later raises raw `TypeError` or `AttributeError`; CLI fits E_INTERNAL.
- **Expected:** structural parse should fail explicitly, not treat an empty string/dict as an empty graph (silent data loss: an all-edge graph becomes empty and "no driver" answers may look valid). `validate_graph_payload` currently only walks endpoints of elements that are dicts and silently skips non-list inputs.
- **Suspected lines:** `src/sv_query/trace/core/graph/models.py:949,1009` (`for node_dict in data.get("nodes", [])`, `for edge_dict in data.get("edges", [])`), `snapshot_schema.py:114-116` (skips non-dict elements). Present at base `0442b28e` too (confirmed: old `SignalGraph.from_dict` also returned 0/0), so **pre-existing**, not introduced by P215.5.
- **Confidence:** high. Severity P2 (hardening); no wrong-exact, but silent empty graph for malformed input.

### P2-5 — "Old reader rejects v2 by version" is false for the old public `SignalGraph.load_snapshot`

- **Repro:** extracted base source read-only with `git archive 0442b28e src | tar -x -C /tmp/svq_audit_old_0442b28e` and ran with that `PYTHONPATH`:
  ```text
  old SnapshotManager.load(v2)                  -> REJECTED ValueError unsupported snapshot version '2.0'
  old UnifiedTracer.load_snapshot(json.load(v2))-> REJECTED ValueError unsupported snapshot version '2.0'
  old SignalGraph.load_snapshot(v2)             -> ACCEPTED SignalGraph
  old SignalGraph.load_snapshot                 -> also ACCEPTED unknown-envelope and v1+literal fixtures
  ```
  (Old `SignalGraph.load_snapshot` in `models.py` did `json.load` → `from_dict` → `apply_snapshot_provenance` with no envelope call.)
- **Expected:** the compatibility matrix claims "reader at 0442b28e: v2 → reject by version" (`docs/dev/P215_5...:224-229`) and I6 says v2 is rejected by old readers by version. That holds for the Manager/Tracer/CLI paths, but not for the public classmethod. This matters because old code accepted an envelope-2.0 legacy snapshot and has no IR guard; compatibility safety depends on the old reader refusing it.
- **Suspected lines:** contract claims at `docs/dev/P215_5...:224-229,242`; old code at `0442b28e:src/sv_query/trace/core/graph/models.py:1141-1149`. No current-code change can fix old binaries; the contract claim/docs should be qualified. The existing residual P2-4 only calls the test a weak proxy; this is the actual path that still accepts v2.
- **Confidence:** high. Severity P2 (compatibility/documentation correctness; old CLI path is safe).

## Other observations (pre-existing / low severity)

- **Deep JSON nesting:** a single snapshot containing 3000-deep arrays makes `snapshot list --json` fail the whole listing with `E_INTERNAL` / `RecursionError: maximum recursion depth exceeded...`; `snapshot list deep --json` same. `SnapshotManager.load` catches only `(OSError, JSONDecodeError, UnicodeDecodeError)` around `json.load` (`snapshot_manager.py:264-268`) and `_list_snapshots` catches only `(OSError, ValueError, TypeError, AttributeError, JSONDecodeError)` (`:123-125`). Expected one bad file to yield an error entry (the list's stated contract). Confirmed the same failure at base 0442b28e, so pre-existing. Fixture `/tmp/svq_audit_w1_cli/snaps2/deep.json`; command `E ... run_cli.py snapshot list --json`.
- **CLI error-code consistency:** the same invalid snapshot gives `E_INVALID_REQUEST` in `snapshot list <tag> --json` (hard-coded at `cli/core/state/snapshot.py:299`), but `snapshot compare` maps its `ValueError` to `E_INVALID_INPUT` (`retryable:true`) and non-hashable/structural failures give `E_INTERNAL`. Expected one invalid-snapshot code. Observation only; no data corruption. Commands in `/tmp/svq_audit_w1_probes/out_cli_list.txt`.

## How to reproduce

```bash
# consolidated findings (A-E)
cd /tmp/svq_audit_w1
env -i HOME=/Users/fundou USER=fundou PATH=/Users/fundou/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 PYTHONPATH=/tmp/svq_audit_w1/src /Users/fundou/miniconda3/bin/python3 /tmp/svq_audit_w1_probes/repro_findings.py

# targeted regression set (176 passed)
env -i HOME=/Users/fundou USER=fundou PATH=/Users/fundou/miniconda3/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 PYTHONPATH=/tmp/svq_audit_w1/src /Users/fundou/miniconda3/bin/python3 -m pytest sim/tests/unit/test_p215_5_snapshot_v2.py sim/tests/unit/test_p200_09_snapshot_json.py sim/tests/unit/test_p158_9_2_snapshot_surface.py sim/tests/unit/test_d7_cache_snapshot_atomic.py sim/tests/unit/test_p196_1_snapshot_capability.py sim/tests/unit/test_p215_4c_typed_first_query.py sim/tests/unit/test_p215_4d_phase0a.py sim/tests/unit/test_p215_4e_port_connection_provenance.py sim/tests/unit/test_p215_4f_task_formal_producer.py sim/tests/unit/test_p194_2c_graph_session.py -q -p no:randomly

# CLI matrix fixtures
SVQ_SNAPSHOT_DIR=/tmp/svq_audit_w1_cli/snaps2 ... run_cli.py snapshot list --json
SVQ_SNAPSHOT_DIR=/tmp/svq_audit_w1_cli/snaps2 ... run_cli.py snapshot list v1_literal_reject --json
SVQ_SNAPSHOT_DIR=/tmp/svq_audit_w1_cli/snaps2 ... run_cli.py snapshot compare v2_ok v1_ok --json
SVQ_SNAPSHOT_DIR=/tmp/svq_audit_w1_cli/snaps2 ... run_cli.py trace fanin top_minimal.valid_i --from-snapshot v1_all_legacy --json
```
(Commands above use the `env -i ... PYTHONPATH=... python3` prefix shown at top; `run_cli.py` is in the worktree. CLI fixture dir contains `v1_ok`, `v1_literal_reject`, `v2_ok`, `v2_missing_gv_with_literal_reject`, `unknown_envelope`, `missing_envelope`, `unknown_graph`, `null_graph_version`, `list_graph_version`, `int_edges`, `deep`, etc. Cache probe: `/tmp/svq_audit_w1_probes/probe_cache.py`.)

## Conclusion

Snapshot v2/graph-2.0 writer/reader compatibility, `CACHE_VERSION 5.29` invalidation, endpoint kind gating, missing-`graph_version` → 1.0, and the IR legacy guard on the intended loader/query/claim paths all check out. The actionable issue is **P1-1**: public graph-payload serialization roundtrip turns a correctly-loaded legacy graph into a fresh-marked one and can silently turn legacy-IR unknown answers into exact/verified answers. P2 findings are edge/error-contract gaps; two malformed/deep-input observations are pre-existing and were not introduced by this commit.
