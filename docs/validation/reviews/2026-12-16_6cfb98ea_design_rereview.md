# P215.3.3d independent design re-review (round 3)

- Reviewer worker/session/model: DevEco independent read-only design-review worker
  (this session; model `deveco/DeepSeek-V4.1-Flash-1017`)
- Target HEAD: `6cfb98ea7f8fb8d2675b2e3e2cfcd546b771e3fe`
- Review class: design re-review (pre-implementation)
- Scope: `docs/dev/P215_3_3D_PORT_LAYOUT.md` r3 (`git diff 851ce138..6cfb98ea`)
  plus targeted reads of the graph-cache/snapshot paths, `_iter_children`, and
  the query guards. No implementation exists.
- Semantic Rule Card reviewed: yes (status table, three-producer provenance,
  `_iter_children_checked` completeness, census, negative controls).
- Prior P1 status:
  - P1-3 (marker home for fresh build/cache/snapshot): **resolved** in design.
    The marker is payload/object metadata, not `SignalGraph.to_dict`; fresh
    build sets current id, cache hydrate sets fresh only after the existing
    `manifest.graph_semantics == 74` check, snapshot loader sets legacy for
    missing/unknown id. P-CACHE-SNAPSHOT covers both paths. Remaining snapshot
    writer detail is P2-20.
  - P1-2R (mechanical `map_incomplete` producer): **resolved** in design.
    `_iter_children_checked` sets `complete=False` on both existing exception
    paths, `_collect_signal_symbols` threads it recursively, the cached state is
    exposed via `get_signal_symbols_state`, and P-MAP-INCOMPLETE forces an actual
    traversal failure. Non-port 3.3b precedence is explicitly unchanged.
- Verdict: **ready with caveats** — P0=0 / P1=0 / P2=4.
- This is a design gate only; it is not a WIP review and does not replace the
  WIP or final frozen-tree closure review/full canonical gate.

## What is correct

- P1-3 is now mechanically explicit for all three consumers:
  - fresh `SignalGraph` defaults to `p215.3.3d-v1` / `legacy=False`;
  - `_try_hydrate_cache` sets fresh only after `_cache_entry_usable` accepts
    `manifest.graph_semantics == GRAPH_SEMANTICS_VERSION` (5.16/73 is rejected);
  - snapshot loading reads payload `port_layout_authority`; missing/unknown id
    sets `legacy_port_layout=True`, exact current id sets fresh;
  - `SignalGraph.to_dict()` is unchanged, so the six graph baselines and
    `graph_sha` are not changed by the marker.
- P1-2R is now mechanically specified: `_iter_children_checked` (the existing
  `_iter_children` remains a list wrapper), both exception paths set
  `complete=False`, recursive GenerateBlock results AND the interface-member
  body result, the cached entry is `(symbols, complete)`, and
  `get_signal_symbols_state` preserves the existing dict contract for other
  callers. The test forces a real traversal failure rather than symbol removal.
- P2-14..P2-19 are incorporated:
  - P2-14: marker is a port-layout schema id (`p215.3.3d-v1`), not graph version.
  - P2-15: P-ASC-UNPACKED now uses `logic [0:7] a[0:3]` and asserts element
    `(0,7)` (not the array count).
  - P2-16: census expected-form table added for ref/interface/interface-array/
    module-def/structure forms.
  - P2-17: `_collect_one_module` width map is deleted for layout and membership;
    `_module_declares_signal`/`_module_local_names` covers ports/data/net/
    parameters, with a scope-resolution regression.
  - P2-18: bitWidth census remains an explicit gate/residual.
  - P2-19: marker causes no baseline/graph_sha diff.
- The 3.3c boundary remains closed; cache 5.17 / graph 74 matches HEAD 5.16/73;
  P215.5 still owns snapshot v2/re-save; the port census and P-CACHE-SNAPSHOT
  controls are a material improvement over r2.
- No new unowned producer/consumer or uncontained semantic axis was found. The
  provenance axis is contained by the fresh/cache/legacy states and the
  conservative legacy policy.

## P2 findings (tracked; do not block implementation)

### P2-20 — Snapshot writer ownership for `port_layout_authority` is not named
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:970-1000`; code:
  `src/sv_query/cli/core/state/snapshot.py:137-145`,
  `src/sv_query/trace/core/snapshot_manager.py:155-180`.
- Issue: the card defines the snapshot **loader** behavior and says the payload
  “gains” the marker, but not which writer sets it. `SnapshotManager.save`
  receives only `graph_data`, not the `SignalGraph`; the CLI `snapshot save`
  builds `graph_data = graph.to_dict()`. If the marker is omitted there, every
  fresh 3.3d snapshot is treated as legacy and known ports become
  conservative-unknown. If the writer always stamps the current id, a re-save of
  a legacy graph would promote stale port widths to fresh. There is no
  from-snapshot CLI save today, but `SnapshotManager.save` is public.
- Required action: name the writer (`SnapshotManager.save` or
  `cli/core/state/snapshot.py`) and define legacy re-save behavior; test that a
  normal `snapshot save` round-trips `port_layout_authority` and that loading it
  yields fresh behavior.
- Test gap: P-CACHE-SNAPSHOT covers unmarked/marked load but not the normal save
  writer; add a writer round-trip assertion.

### P2-21 — P-PORT-CENSUS universe omits ordinary module-definition ports
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:222`, `:600-613`; code:
  `src/sv_query/trace/core/driver_extractor.py:1245-1268`,
  `src/sv_query/trace/core/semantic/ports_ifaces.py:111-126`.
- Issue: row 35 says “every declared port in each owner scope has exactly one
  `is_port=True` node”, but `DriverExtractor` creates port nodes only for the
  configured instance paths (target/top and instances). A module definition that
  is not an instantiated body can declare `sub.a` with no `sub.a` graph node.
  The census table covers `sub.ifp.p` member placeholders but not an ordinary
  module-definition port `sub.a`.
- Required action: define the census universe explicitly (live instance bodies /
  target instances) and exclude uninstantiated module-definition declarations,
  or add an expected node form for them. Otherwise P-PORT-CENSUS is ambiguous
  and can fail or be vacuous on multi-module fixtures.
- Test gap: apply the census to a fixture with an uninstantiated module or a
  module whose definition is present but whose ports are only instantiated.

### P2-22 — `SignalGraph.load_snapshot(path)` classmethod bypasses provenance
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:354-390`; code:
  `src/sv_query/trace/core/graph/models.py:997-1003`,
  `src/sv_query/trace/unified_tracer.py:780-800`.
- Issue: the design correctly says `SignalGraph.from_dict` does not decide
  provenance and `UnifiedTracer.load_snapshot`/`SnapshotManager.load` own the
  decision. The public classmethod `SignalGraph.load_snapshot(path)` calls
  `from_dict` directly and would return a fresh-default graph for an unmarked
  legacy snapshot, bypassing the legacy policy.
- Required action: route the classmethod through the provenance-aware loader,
  add a provenance argument, or mark/deprecate it as non-query legacy. Add a
  test that an unmarked snapshot loaded through every public path is legacy.
- Test gap: no control currently exercises `SignalGraph.load_snapshot` directly.

### P2-23 — Interface-member completeness path should be explicit
- Card: `docs/dev/P215_3_3D_PORT_LAYOUT.md:407-416`; code:
  `src/sv_query/trace/core/semantic/exprs_drivers.py:56-93`.
- Issue: the card says `_add_interface_port_symbols` returns completeness for
  the interface-member body, but that path currently calls
  `_interface_port_member_symbols`, which uses `adapter._iter_children(body)`
  directly. The implementation must switch that helper to
  `_iter_children_checked` and AND its completeness; otherwise a failed
  interface-member body traversal still silently shrinks the map while the
  overall scope map reports complete.
- Required action: name `_interface_port_member_symbols` in the completeness
  plumbing and add a forced interface-body traversal failure to
  P-MAP-INCOMPLETE.
- Test gap: P-MAP-INCOMPLETE currently describes a generic scope; add an
  interface-member scope variant.

## Commands/probes and results

- `git rev-parse HEAD` and
  `git diff 851ce138..6cfb98ea -- docs/dev/P215_3_3D_PORT_LAYOUT.md`.
- Targeted reads: revised card; `unified_tracer.py:560-610` (cache hydrate and
  cache write); `snapshot_manager.py:150-250`; `graph_session.py:50-65`;
  `graph/models.py:670-1003`; `semantic/source_core.py:116-166`;
  `semantic/exprs_drivers.py:33-46,56-93,1160-1172`;
  `query/verification.py:84-118`.
- Python probe (miniconda 3.11): `SignalGraph().to_dict()` keys still contain no
  `graph_semantics`/`port_layout_authority`; `SignalGraph` has neither a
  `port_layout_authority` nor `legacy_port_layout` attribute yet. This confirms
  the marker is purely additive as r3 claims and that the writer/loader work is
  still implementation.
- No repository file modified; no commit/tag; no full canonical sweep.

## Open-question recommendations

1. **Marker home:** accept the r3 payload/object marker with no
   `SignalGraph.to_dict` field. It resolves the prior cache/snapshot split and
   avoids baseline/fingerprint churn. Add P2-20 writer ownership and P2-22
   classmethod coverage.
2. **Map completeness:** accept `_iter_children_checked` as the single
   traversal-boundary producer; require P2-23 interface-member plumbing and a
   forced failure test. This is the expected mechanical closure of P1-2R.
3. **Port clearing:** keep the r2/r3 rule (only `declared_unsupported` clears;
   `declared_missing`/`map_incomplete` preserve known). Register it in
   `SEMANTIC_CONTRACTS`/`CLAIMS` at closure.
4. **Census:** accept P2-16’s table after P2-21 defines the universe; otherwise
   the “every declared port” claim is not executable on multi-module fixtures.
5. **P215.5 boundary:** sound. `SNAPSHOT_VERSION` stays 1.0; the marker is not
   v2. If the writer cannot preserve legacy on re-save, register that as a
   P215.5 re-save residual rather than silently stamping fresh.
6. **P2-17/P2-18:** accept the width-map deletion and `_module_declares_signal`
   replacement; keep the SERV/GPGPU bitWidth census as an explicit implementation
   gate, not a design claim.

## Implementation gate

Implementation **may start** after these P2 clarifications are incorporated into
the implementation record/tests (P2-20..P2-23); no P0/P1 design blocker remains
and no replan/split is required. The design gate is open. WIP review and the
final frozen-tree closure review with the full canonical gate remain mandatory;
this report does not replace them.
