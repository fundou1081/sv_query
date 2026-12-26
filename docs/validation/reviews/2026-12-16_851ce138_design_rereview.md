# P215.3.3d independent design re-review (round 2)

- Reviewer worker/session/model: DevEco independent read-only design-review worker
  (this session; model `deveco/DeepSeek-V4.1-Flash-1017`)
- Target HEAD: `851ce13825374a521fbb1817fcc52a65a978c3e5`
- Review class: design re-review (pre-implementation)
- Scope: `docs/dev/P215_3_3D_PORT_LAYOUT.md` r2 (`git diff c665a0ae..851ce138`)
  and targeted code paths needed to check the two prior P1s: snapshot/graph-cache
  provenance, symbol-map completeness, query guards, and the revised P2
  dispositions. No implementation exists.
- Semantic Rule Card reviewed: yes (status table, snapshot-provenance axis,
  map-miss containment, producer census, negative controls).
- Prior P1 status:
  - P1-1 (stale-snapshot false verified): **snapshot-specific design is
    mechanically sound** (additive provenance marker + legacy/unmarked policy +
    P-SNAPSHOT-STALE test); however the same marker policy leaves the **fresh
    graph-cache path** unspecified, which is a new blocking P1 (P1-3).
  - P1-2 (map miss vs intentional unknown): **not mechanically closed**. The
    card adds `declared_missing`/`map_incomplete` statuses, but the current
    symbol-map traversal silently swallows exceptions and exposes no
    completeness signal, so `map_incomplete` has no producer as described.
- Verdict: **not ready** — P0=0 / P1=2 / P2=6.
- This is a design gate only; it is not a WIP review and does not replace the
  WIP or final frozen-tree closure review/full canonical gate.

## P1 findings (blocking)

### P1-3 (new; P1-1 remains unresolved on the cache path) — The provenance marker
is specified for snapshots but not for the fresh graph cache
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:822-824`, `:891-904`,
  `:333-356`; code: `src/sv_query/trace/unified_tracer.py:584-590`,
  `:602-610`; `src/sv_query/trace/core/graph/models.py:670-784`,
  `:788-1003`; `src/sv_query/graph_session.py:55-61`.
- Issue: the card says fresh in-memory graphs default to `graph_semantics="74"`
  and snapshots serialize the marker, but the **graph cache** path writes
  `_graph.to_dict()` and hydrates via `SignalGraph.from_dict(graph_data)`
  (`unified_tracer.py:588`, `:606`). `SignalGraph.to_dict()` currently has no
  `graph_semantics` field (probe below), and `from_dict` has no source argument.
  So one of these is true:
  1. if `from_dict` defaults missing marker to `legacy_port_layout=True`, a
     fresh 3.3d graph loaded from cache is treated as legacy and every port
     claim becomes unknown — silent unknown inflation on the normal
     `GraphSession(use_cache=True)` path; or
  2. if `from_dict` defaults fresh, the snapshot loader must set legacy
     explicitly; the card says both `SignalGraph.from_dict` and the loader do
     it, so the owner is ambiguous and an old snapshot can still be marked
     fresh if the loader is bypassed.
  The card also does not state whether adding the marker to `SignalGraph.to_dict`
  changes all graph baselines and the `check_graph_fingerprint` `graph_sha`; if
  it does, the six-baseline/fingerprint plan is incomplete.
- Required design action: make the marker home explicit for **all three**
  producers: fresh build, graph cache, snapshot. Either add `graph_semantics` to
  `SignalGraph.to_dict/from_dict` (then enumerate the baseline/fingerprint
  change), or keep it as payload metadata and have `UnifiedTracer.load_snapshot`
  set legacy while `_try_hydrate_cache` sets fresh from the already-required
  cache `manifest.graph_semantics == "74"`. Add a cache-hit claim test.
- Test/proof gap: no P-CACHE-SNAPSHOT row exists. Add: build a known scalar port
  and a real port; write/read the graph cache; assert scalar is verified and
  real is unknown; then load an unmarked 1.0 snapshot and assert the scalar
  port is conservative-unknown (legacy policy). Current probe:
  `SignalGraph().to_dict()` keys contain no `graph_semantics`; the object has
  neither `graph_semantics` nor `legacy_port_layout`.

### P1-2R — `map_incomplete` has no producer under the current silent
`_iter_children` traversal
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:171-183`, `:235-243`,
  `:358-393`, `:488`, `:946-951`; code:
  `src/sv_query/trace/core/semantic/source_core.py:116-166`,
  `src/sv_query/trace/core/semantic/exprs_drivers.py:33-46`, `:1160-1172`.
- Issue: the card's P1-2 containment depends on a symbol-map `complete` flag
  (“a traversal exception sets `complete=False`”). In the current map build,
  `_collect_signal_symbols` calls `adapter._iter_children`, and
  `_iter_children` catches `TypeError` and `RuntimeError`/`Exception`, logs at
  debug and returns a partial/empty list. No exception reaches
  `_collect_signal_symbols`, so there is nothing to set `complete=False`.
  A declared port can disappear from the map and the authority will report
  `complete=True` + `declared_missing` (or worse, an intentional-unknown-like
  empty result), which is exactly the distinction P1-2 was supposed to make.
  Probe: a fake iterable whose `__iter__` raises `TypeError` passed to
  `_iter_children` returns `[]` with no failure flag.
- Required design action: specify the completeness producer at the traversal
  boundary. E.g. add a per-build `map_incomplete` flag set in the
  `_iter_children` except blocks (or return `(children, complete)` / a traversal
  callback) and thread it into the cached symbol entry; do not infer
  completeness from a missing symbol. Keep `get_signal_symbols`'s dict contract
  for existing callers via the separate state accessor, as the card intends.
- Test/proof gap: P-MAP-INCOMPLETE must force an actual traversal failure (not
  just remove a symbol) and assert a known port is preserved and the structured
  `port_layout_map_incomplete` diagnostic is emitted. A bare
  “missing symbol -> unknown” test does not exercise this status.

## P2 findings (tracked; not independently blocking)

- P2-14 — Snapshot marker value is a graph-version string. `graph_semantics`
  `"74"` with “older than 74 -> legacy” means a future 75 snapshot is treated as
  legacy even if its port layout is correct. Decide whether the marker is a
  port-layout schema id (e.g. `authority-v1`) or the graph version; document the
  forward-compatibility rule. (`P215_3_3D_PORT_LAYOUT.md:891-904`)
- P2-15 — P-ASC-UNPACKED is mislabeled/vacuous. The row says “ascending
  unpacked element” but uses `logic [7:0] a [0:3]`, whose element is
  descending; it does not exercise `logic [0:7] a[0:3]` or an ascending element
  layout. Fix the fixture or rename it to “unpacked array element”.
  (`P215_3_3D_PORT_LAYOUT.md:480`)
- P2-16 — P-PORT-CENSUS scope needs exclusions. “every declared port in every
  fixture” includes `ref` ports, interface-port arrays, whole interface ports,
  and module-definition placeholders. State the expected node form/exclusions
  for each so the census is not vacuous or contradictory with P-REF/P-IFACE-*
  residual rows. (`P215_3_3D_PORT_LAYOUT.md:525-528`, `:222`, `:501`)
- P2-17 — P2-7 is still a to-do, not a decision:
  `_collect_one_module` still computes `extract_port_width` into `all_widths`,
  and the card says the surviving `:418-425` membership use “must move or be
  proven redundant”. Require the exact replacement (declared-name set) or a
  targeted test proving `_module_declares_signal` covers it; otherwise the
  “no product consumer” claim remains open.
  (`P215_3_3D_PORT_LAYOUT.md:559-562`, `:873-876`;
  `connection_extractor.py:229-242`, `:418-425`)
- P2-18 — P2-8 census gate is correct but not locally provable. The required
  canonical/SERV/GPGPU census cannot be reproduced by the reviewer; keep it as
  an explicit implementation gate and a registered residual for any resolver
  miss, not a claim closed by the design.
- P2-19 — Baseline impact of the marker is unresolved (tied to P1-3). If
  `SignalGraph.to_dict` gains `graph_semantics`, the six graph baselines and
  `check_graph_fingerprint` `graph_sha` change for reasons unrelated to port
  widths; enumerate that diff or keep the marker out of `to_dict`.
  (`P215_3_3D_PORT_LAYOUT.md:891-904`, `:548-558`)

## Prior P2-1..P2-13 disposition

All thirteen are addressed in text or explicitly registered:
- P2-1 hidden producers: inventory now includes `bit_select_handler.py:461-472`,
  assign/always missing-node creators, plus P-PORT-CENSUS/N-MISSING-PARENT.
- P2-2 setter scope: explicit member key, no node-id parsing.
- P2-3 interface member: modport fixture requirement.
- P2-4 bit-select parent: instance `top.u.p -> (3,0)` fixture.
- P2-5 ascending arithmetic: P-ASC-CLI and presentation-consumer change.
- P2-6 interface-port arrays: P-IFACE-ARRAY/decision row 29.
- P2-7 collect-one-module: classified, but still an implementation to-do
  (P2-17 above).
- P2-8 bitWidth census: gated; external-corpus caveat remains.
- P2-9 matrix: expected claim/resolution and boundary columns added; inout/ref/
  param-range/interface-array rows added.
- P2-10 claim accuracy: plain vs concat-wrapped scalar port current state added.
- P2-11 endpoint binder/stats: inventory added, P-ENDPOINT-STATS.
- P2-12 backfill metadata: deletion preferred or in-place mutation required.
- P2-13 extra width: schema consistency, not load-bearing; P-EXTRA-NONE.

No unowned producer/consumer was found beyond the census/P2-17 gates. The
snapshot marker is a new semantic axis, but it is documented and conservatively
contained **provided** the cache/snapshot provenance path in P1-3 is made
mechanical.

## What is correct (verified read-only)

- The r2 status model (`known`, `declared_unsupported`, `declared_missing`,
  `map_incomplete`, `not_declared`) correctly narrows r1’s unconditional
  “unknown clears known”; only `declared_unsupported` clears, and non-port 3.3b
  precedence is preserved. The concept is right; only the completeness producer
  is missing.
- P1-1’s snapshot idea is correct in principle: a marker plus a legacy/unmarked
  policy prevents a stale 3.3b/3.3c real/string/interface port at
  `(0,0)`/`(63,0)`/`(1,0,0)` from becoming verified; conservative-unknown for
  legacy known scalars is a deliberate documented policy, not a false verified.
  P-SNAPSHOT-STALE and the P215.5 `SNAPSHOT_VERSION` boundary are appropriate.
- The P2 dispositions materially improve the card: census, hidden producers,
  interface-array/modport/ref/inout rows, ascending CLI, endpoint binder/stats,
  backfill metadata, extra-width scope, and the instance bit-select reproducer.
- The 3.3c boundary remains closed; `repair_known_layout` still refuses
  `is_port`; the proposed cache 5.17 / graph 74 bump matches HEAD 5.16 / 73.
- The six-baseline signed-fill recapture and measured fingerprint remain
  required; `golden_mini` has no instance-qualified ports, so a graph
  fingerprint change is still plausible but must be measured, not assumed.

## Commands/probes used (bounded; no full canonical sweep)

- `git rev-parse HEAD` and
  `git diff c665a0ae..851ce138 -- docs/dev/P215_3_3D_PORT_LAYOUT.md`.
- Targeted reads: revised card; `unified_tracer.py:560-610`;
  `graph_session.py:50-65`; `snapshot_manager.py:150-250`;
  `graph/models.py:670-1003`; `semantic/source_core.py:116-166`;
  `semantic/exprs_drivers.py:33-46,1160-1172`;
  `query/verification.py:84-118`.
- Python probe (miniconda 3.11): `SignalGraph().to_dict()` keys contain no
  `graph_semantics`; a `SignalGraph` instance has neither `graph_semantics` nor
  `legacy_port_layout`.
- Python probe: `SourceCoreMixin._iter_children(None, BadIterable())` where
  `__iter__` raises `TypeError` returns `[]` with no completeness/failure flag.
- No repository file modified; no commit/tag; no full test sweep.

## Open-question recommendations

1. Snapshot/graph provenance: accept the marker **only after** the cache path is
   defined. Prefer either (a) `graph_semantics` in `SignalGraph.to_dict/from_dict`
   with an enumerated baseline/fingerprint recapture, or (b) payload metadata
   with `load_snapshot` setting legacy and `_try_hydrate_cache` setting fresh
   from `manifest.graph_semantics`. Add a cache-hit claim test. If neither is
   acceptable, use the contained `SNAPSHOT_VERSION` bump and register the P215.5
   scope expansion.
2. Map completeness: approve the status model, but require the completeness
   flag to be produced at the `_iter_children`/collection boundary; otherwise
   P-MAP-INCOMPLETE is untestable and the P1-2 containment is incomplete.
3. Mark only `declared_unsupported` as clearing; preserve known for
   `declared_missing`/`map_incomplete` (as the card says); register the exception
   in `SEMANTIC_CONTRACTS`/`CLAIMS` at closure.
4. Baseline recapture/fingerprint: do not bless a marker-induced graph-field
   change unless it is enumerated; keep marker metadata out of `to_dict` if
   possible.
5. `_collect_one_module` and `_instance_port_metadata` census: keep both as
   explicit implementation gates/residuals; do not claim “no product consumer”
   until the declared-name set or census proves it.
6. Ref/interface-array/whole-interface census rows: define expected node forms
   or exclusions so P-PORT-CENSUS is executable and non-vacuous.

## Implementation gate

Implementation **must not start** from r2 as written. P1-2R (no mechanical
`map_incomplete` producer) and P1-3 (fresh graph-cache provenance ambiguous)
must be resolved in a design revision and re-reviewed. P1-1’s snapshot-specific
false-verified mechanism is accepted in concept; it becomes fully closed only
when P1-3 makes the same policy apply consistently to snapshots and cache.
This report is a design gate only and does not replace WIP review or the final
frozen-tree closure review.
