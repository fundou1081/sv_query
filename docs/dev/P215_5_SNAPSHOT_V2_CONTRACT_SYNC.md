# P215.5 — snapshot v2 + cache version + one-time golden refresh + contract sync

Status: **CLOSED as a PLAN item at 0a2fa3d6** (implementation 0a42e523; WIP fix a988c5ab; closure READY WITH CAVEATS P0=0/P1=0/P2=5). See §16 for closure evidence.

## 0. Scope decisions and grounding

### 0.1 Ownership boundary (what P215.5 owns)

| Family | In P215.5? | Decision / owner |
|---|---|---|
| Snapshot **envelope version** `1.0 -> 2.0`; reader accepts `1.0`/`2.0`; writer emits `2.0` | **YES** | P215.1 §6 target. Explicit v2 refusal by old readers. |
| **Graph schema version** separated from the snapshot envelope | **YES** | New `graph_version` axis in the graph payload; envelope `version` owned by the snapshot writer. Closes the `to_dict` / `SnapshotManager.save` mismatch. |
| Five endpoint kinds under v2; v1 restricted to `signal`/`bit`/`range` | **YES** | Version-gated kind validation, one shared implementation; `literal`/`repeat` under v1 is an explicit error, never a silent load. |
| Writer paths (`snapshot save`, `SnapshotManager.save`, `SignalGraph.save_snapshot`) produce a self-describing payload | **YES** | One payload writer; provenance markers are no longer lost by direct API save. |
| Reader paths (`SnapshotManager`, `UnifiedTracer.load_snapshot`, `GraphSession`, `SignalGraph.load_snapshot`, `--from-snapshot`) validate version + kinds | **YES** | One shared validator; legacy 1.0 loads, 2.0 loads, unknown version explicit error. |
| Cache version bump and warm-cache provenance refresh | **YES** | `CACHE_VERSION 5.28 -> 5.29`; old cache entries miss (no hydration of pre-P215.5 graphs). |
| Pre-5.13 expression-IR snapshot **invalidation / re-save** | **YES** | New IR provenance family; v1/absent marker is legacy; IR-sensitive targets return explicit unknown; re-save means rebuild from source, never re-stamp. |
| One-time **query golden** refresh (`tools/graph_fingerprint_baseline.json`) | **YES** | Refresh once with enumerated delta; graph baselines and stored query goldens stay byte-identical. |
| Contract/docs sync (SNAPSHOT_SURFACE, CACHE_CONTRACT, P213.1, GRAPH_ENDPOINT_ARCH, SIGNAL_GRAPH_SPEC) | **YES** | Same implementation batch as the code. |
| Reopening endpoint/query semantics, new unknown kinds, new producer behavior | **NO** | P213/P215.2–4 own semantics; P215.5 is schema/provenance only. |
| P215.6 full canonical / GPGPU / E2E acceptance | **NO** | Deferred by the incremental-series instruction. |

### 0.2 Accepted decisions D1–D12

| D | Decision | Consequence in this card |
|---|---|---|
| D1 | **Two independent version axes.** `SNAPSHOT_VERSION = "2.0"` is the envelope; `GRAPH_SCHEMA_VERSION = "2.0"` is the graph node/edge/endpoint payload. Supported envelopes are `{"1.0","2.0"}`. | `to_dict()` writes `graph_version`; the snapshot writer writes envelope `version` explicitly. The two strings coincide today but move independently later. |
| D2 | **Writer stamps the envelope explicitly** (`data["version"] = SNAPSHOT_VERSION`), never `setdefault`. | Bumping the constant actually changes the payload (probe G2). |
| D3 | **A serialized fresh graph is self-describing.** `to_dict()` emits the `graph_version` plus all authority-family markers (only when the graph is fresh). A legacy-loaded graph omits markers. | Supersedes P215.3.3d's “markers are not `to_dict` fields” for the P215.5+ tree. Fixes the direct-API marker-loss red (G5). |
| D4 | **Endpoint kinds are version-gated by the graph schema.** `1.0` allows `signal`/`bit`/`range`; `2.0` allows all five. Envelope `1.0` requires graph schema `1.0`. | One validator; `v1 + literal/repeat` raises `ValueError`, never loads. |
| D5 | **v2 is never silently downgraded.** Pre-P215.5 readers reject envelope `2.0` by version (they already support only `1.0`). | Explicit error, not unknown-kind or ignored fields. |
| D6 | **`CACHE_VERSION` bumps (5.28 -> 5.29); `GRAPH_SEMANTICS_VERSION` stays `"85"`.** | The graph payload/provenance set changes; no extractor/node/edge semantic delta exists. Old caches must miss so a warm hit cannot hydrate a pre-IR-authority graph. |
| D7 | **`IR_VERSION` stays `3`.** Pre-5.13 expression-IR staleness is a *provenance* axis, not an IR wire-schema bump. | New `expression_ir_authority = "p215.5-ir-v1"` + `legacy_expression_ir`; v1/absent is legacy. Reuse closed kind `legacy_expression_mapping`; no new enum. |
| D8 | **One-time golden refresh touches only `tools/graph_fingerprint_baseline.json`.** | `graph_sha` changes (payload keys); `query_sha` refreshed once and recorded even if unchanged; `stage_order` unchanged. Graph baselines and stored query goldens stay byte-identical (verified §9). |
| D9 | **No full canonical in this leaf.** | Required targeted tests + static gates are the stage gate; P215.6 owns canonical/GPGPU. |
| D10 | **No new `query_unknown` kind.** | Reuse existing `legacy_expression_mapping` (rank 14). |
| D11 | **No load→save laundering.** A v1 snapshot loaded and re-saved keeps `legacy_expression_ir=True` and omits the IR marker. | Re-save never promotes stale IR to fresh; only a rebuild from source does. |
| D12 | **Re-save uses the existing `snapshot save` path.** A `snapshot resave` alias is not required for closure. | Avoids a command-surface ratchet change; the actionable error points to `snapshot save --tag <same>` from the original filelist. |

### 0.3 Internal phase order

Keep one PLAN leaf. Two internal phases, independently revertable:

- **S1 — schema/version core:** version module, `to_dict` self-description,
  writer stamping, reader validation, endpoint-kind gate, IR provenance family,
  cache bump, contract sync, targeted tests.
- **S2 — one-time refresh/evidence:** fingerprint baseline refresh, byte-identical
  proof for graph baselines/query goldens, pre-5.13 IR re-save control, docs
  contract checks, WIP/closure evidence.

S1 must be green before S2 refreshes any baseline; otherwise a semantics change
could hide inside the refresh.

---

## 1. Task card

```text
id / profile:        P215.5 / arch_update
iteration:           design r1 (pre-implementation; independent review pending)
input / requirement: snapshot envelope v2, separate graph schema version,
                     cache version bump, pre-5.13 expression-IR invalidation/
                     re-save, one-time query golden refresh, contract sync.
precondition:        P215.3.2g closed (C-252); P215.4 parent closed; P215.4e/f
                     closed (C-255/C-256); P215.6 not started.
in scope:            snapshot v1/v2 compatibility matrix; writer v2; reader
                     accepts 1.0/2.0; five endpoint kinds; graph_version vs
                     envelope; direct-API marker preservation; cache 5.29;
                     IR provenance family + legacy guard; re-save guidance;
                     fingerprint refresh once; docs/contract sync.
out of scope:        endpoint/query semantics; new unknown kinds; new producers;
                     P215.6 full canonical/GPGPU; `snapshot resave` alias.
phases:              S1 schema/version core -> S2 one-time refresh/evidence.
target:              (1) a fresh graph serializes with graph_version + provenance
                     markers; (2) snapshot save writes envelope 2.0 explicitly;
                     (3) v1 and v2 load, v1+literal/repeat is an explicit error,
                     unknown versions are explicit errors; (4) a v1/absent IR
                     marker forces IR-sensitive queries/claims to explicit unknown;
                     (5) old cache entries miss; (6) one-shot fingerprint refresh
                     with graph baselines/query goldens byte-identical.
negative controls:   no setdefault envelope; no version-stripping fallback; no
                     silent v2->v1 downgrade; no promotion of legacy IR; no new
                     query_unknown kind; no query semantics change; no golden
                     blessing of a semantic delta.
closure deps:        independent design review before implementation; WIP review;
                     frozen-tree closure review; scheduler owns PLAN/CLAIMS/
                     CURRENT_TODO/INDEX updates at closure.
```

---

## 2. Observed baseline probes at `0442b28e` (read-only)

All probes used the in-repo public API; probe scripts lived under `/tmp`.
No repository file was modified. `git rev-parse HEAD` = `0442b28e…`, clean tree.

| Probe | Before (at 0442b28e) | Evidence |
|---|---|---|
| P1 `SignalGraph.to_dict()["version"]` on a default graph that writes literals | `'1.0'` | `models.py:887` hardcodes `"version": "1.0"`; default graph emits `LiteralRef`/`RepeatRef`. |
| P2 `SnapshotManager.save` after `SNAPSHOT_VERSION="2.0"` (in-memory only) | Saved payload still `'1.0'` | `snapshot_manager.py:195` uses `data.setdefault("version", SNAPSHOT_VERSION)`; `to_dict()` already supplied `version`. |
| P3 `validate_snapshot_version({"version":"2.0"})` | `ValueError: unsupported snapshot version '2.0'` | `snapshot_manager.py:31–40`. |
| P4 `SignalGraph.from_dict` on a `version="2.0"` dict | Accepts silently | `from_dict` never reads `version` (`models.py:914`). |
| P5 v1 payload containing literal/repeat | Reloads fine (23 edges) | Kind gate absent; `test_p215_4d_phase0a.py:335` still asserts `version=="1.0"`. |
| P6 Direct-API save: `SnapshotManager.save(tag, graph.to_dict())` then hydrate | `drivers("Scheduler_minimal.s0_reg")["count"] == 0`; all 11 legacy flags true | Markers are not in `to_dict`; `save` gets no authority args from the test. **This is a real base red** (`test_p196_1_snapshot_capability.py::test_snapshot_with_mig_allows_mig_queries`). Passing the markers explicitly restores `drivers == 3`. |
| P7 `ExpressionStore.to_dict()["version"]` | `3` (`IR_VERSION=3`) | `expression_ir.py:14`, `:343`. |
| P8 Fingerprint baseline | `graph_sha=3864e016aeb8…`, `query_sha=7222f1f5…`, stage_order 23 stages | `tools/graph_fingerprint_baseline.json`; `check_graph_fingerprint.py --check` PASS. |
| P9 Graph baselines | Generated from `NODE_FIELDS`/`EDGE_FIELDS` only | `tools/graph_snapshot.py:64–110`; top-level version/markers are not projected. |
| P10 `SignalGraph.save_snapshot` | Second writer; `to_dict()` + `_save_authority_markers`, no envelope override | `models.py:1116–1138`. |

Baseline targeted run (8 files, no repo change):

```text
128 passed, 1 failed
FAILED test_p196_1_snapshot_capability.py::test_snapshot_with_mig_allows_mig_queries
```

The single red is P6 and is assigned to P215.5 (writer provenance), not hidden.
It is **not** a query-semantics change: the same fresh graph queried live (or
hydrated with its markers passed explicitly) already returns `drivers == 3`.
The Before snapshot was a fresh graph incorrectly marked legacy because the
writer dropped the markers. The P215.6-owned ascending part-select red is out
of this leaf's gate.

---

## 3. Semantic Rule Card

### 3.1 Input facts (schema/provenance authority only)

```text
V  snapshot envelope version      data["version"]                 ∈ {1.0, 2.0} (missing/unknown -> reject)
G  graph schema version           data["graph_version"]           ∈ {1.0, 2.0}; absent -> 1.0 (never mirrors V)
E  endpoint kind on an edge end   src_end/dst_end["kind"]         ∈ {signal,bit,range,literal,repeat}
P  expression-IR provenance       data["expression_ir_authority"] exact / absent / unknown
M  authority-family markers       data["<family>_authority"]      exact / absent / unknown
O  origin                         fresh build / loaded legacy / stripped payload / manual dict
```

No RTL semantic is inferred here. Endpoint kinds are already produced by the
sole P215 producer; P215.5 only decides whether a serialized payload is
admissible and how its provenance is trusted.

### 3.2 State axes

- **A. Envelope** `V`: `1.0`, `2.0`, missing, unknown.
- **B. Graph schema** `G`: `1.0`, `2.0`, missing (defaults to `1.0`, **never**
  mirrors `V`), unknown.
- **C. Endpoint kind** `E`: five legal kinds, `null`, unknown.
- **D. IR provenance** `P`: fresh marker, legacy/absent, unknown/future.
- **E. Origin** `O`: fresh build, loaded legacy, stripped payload, manual dict.

Freshness is **per family**: a payload can be v2 + graph 2.0 and still be legacy
for a family whose marker is absent. v2 means “endpoint kinds allowed”, not
“provenance fresh”.

### 3.3 Shared authoritative mechanisms (one implementation each)

1. **One version module** — `src/sv_query/trace/core/snapshot_schema.py` (leaf):
   `SNAPSHOT_VERSION`, `SUPPORTED_SNAPSHOT_VERSIONS`, `GRAPH_SCHEMA_VERSION`,
   `LEGACY_GRAPH_SCHEMA_VERSION`, `ENDPOINT_KINDS_BY_GRAPH_VERSION`,
   `validate_snapshot_envelope()`, `validate_graph_payload()`,
   `stamp_snapshot_envelope()`, `effective_graph_version()`.
   `effective_graph_version(data)` returns `data.get("graph_version", "1.0")`
   and never reads `version` (P1).
   Imported by `graph/models.py`, `snapshot_manager.py`, `unified_tracer.py`.
   No duplicate literal `1.0`/`2.0` strings in call sites.
   **Ownership (P2-A):** `validate_snapshot_envelope(data)` owns only envelope
   membership. `validate_graph_payload(data)` owns graph-version membership,
   endpoint-**kind** membership, and the `V↔G` cross-rule when
   `data.get("version")` is present. `SignalGraph.from_dict()` always calls
   `validate_graph_payload(data)`, so a direct `from_dict` caller
   (`test_d1_from_dict_edge_kind.py`, `test_p215_4d_phase0a.py:359`,
   `sim/tests/integration/test_snapshot.py:89`) cannot bypass the `V=1.0/G=2.0`
   reject. Precision/structure parsing stays in `edge_end_from_dict` /
   `precision_from_value`; `validate_graph_payload` must not preempt their
   messages (P2-G).
2. **One endpoint-kind source** — `graph/endpoints.py` exports the five kind
   constants / `endpoint_kind(end)`; the validator consumes them instead of
   re-spelling strings.
3. **One provenance-family table** — extend `_PROVENANCE_FAMILIES`
   (`models.py:57–80`) with the IR family. `_save_authority_markers` and
   `apply_snapshot_provenance` remain the only writer/reader.
4. **One payload writer** — `SignalGraph.to_dict()` emits `graph_version` and
   the family markers; `SnapshotManager.save()` / `SignalGraph.save_snapshot()`
   stamp the envelope and, only when `graph_version` is absent, the legacy
   `1.0` graph-version stamp. Callers never assemble the payload.
5. **One IR gate** — `ExprBitMapper` (and the verification claim helper) consult
   the same `legacy_expression_ir` predicate before consuming `expr_id`/
   `assignment_id`; no per-call-site condition.

### 3.4 Deterministic decision table

**One missing-`G` rule (P1 closure):** `G` absent means `G=1.0` **always**,
independent of `V`. It is never inferred from / mirrored to the envelope. A
fresh payload always carries `G=2.0` because `to_dict()` stamps it; the writer
therefore never needs to infer `G` for fresh payloads.

| V | G | E | Result | P |
|---|---|---|---|---|
| missing | any | any | **reject** `unsupported snapshot version None` | — |
| unknown | any | any | **reject** `unsupported snapshot version '<x>'` | — |
| 1.0 | missing -> 1.0 | signal/bit/range/`null` | load | legacy (v1 cannot carry the new IR marker) |
| 1.0 | missing -> 1.0 | literal/repeat | **reject** “kind requires graph schema 2.0” | — |
| 1.0 | 1.0 | literal/repeat | **reject** “kind requires graph schema 2.0” | — |
| 1.0 | 2.0 | any | **reject** “envelope 1.0 cannot carry graph schema 2.0” | — |
| 2.0 | missing -> 1.0 | signal/bit/range/`null` | load (legacy graph shape) | legacy unless marker present |
| 2.0 | missing -> 1.0 | literal/repeat | **reject** “kind requires graph schema 2.0” | — |
| 2.0 | 1.0 | signal/bit/range/`null` | load | legacy unless marker present |
| 2.0 | 2.0 | any of five/`null` | load | per marker (`fresh` / `legacy`) |
| any | unknown | any | **reject** `unsupported graph schema version '<x>'` | — |
| any | any | unknown kind | **reject** `ValueError` with edge `src -> dst` context | — |

The `missing -> 1.0` rows are the P1 closure: a raw payload with no
`graph_version` cannot admit literal/repeat whether it is read directly or
first passed through `save()`. `save()` stamps `graph_version=1.0` when it is
absent (never `2.0`, never mirrored from `V`), so the save round-trip and the
direct read agree.

`null` endpoint means “not typed/unknown”, never `COARSE`; it is legal in both
graph schema versions.

### 3.5 Reader compatibility matrix (normative, from P215.1 §6)

| snapshot payload | endpoint kinds | reader at 0442b28e (“v1 reader”) | P215.5 reader (“v2 reader”) | pre-endpoint reader |
|---|---|---|---|---|
| v1, no literal/repeat | signal/bit/range | OK | OK | ignores fields |
| v1, literal/repeat | literal/repeat | **currently loads (defect)** | **explicit error** | ignores fields |
| v2, no literal/repeat | signal/bit/range | reject by version | OK | reject by version |
| v2, all kinds | all five | reject by version | OK | reject by version |

The defect cell is the only behavior change in the v1 row; every other cell is
preserved or tightened to an explicit error.

### 3.6 Invariants, negative controls, forbidden patterns

```text
I1  Envelope and graph schema are separate constants; no call site hardcodes them.
I2  A fresh graph's to_dict() carries graph_version + all current family markers.
I3  A legacy-loaded graph's to_dict() omits the markers it does not own.
I4  save() never uses setdefault for the envelope.
I5  v1 + literal/repeat is a ValueError, not a load and not unknown.
I6  v2 is rejected by old readers by version, not by unknown kind.
I7  No load->save path promotes legacy IR to fresh.
I8  No cache hit can hydrate a graph missing the current IR authority family:
    this holds because `CACHE_VERSION 5.28->5.29` makes old entries miss, not
    because hydrate inspects provenance (hydrate forces the fresh constants,
    `unified_tracer.py:592-622`). The P2-I wording is intentional.
I9  No query/claim is verified from legacy-IR provenance.
I10 No new query_unknown kind; no query result delta outside legacy guards.
I11 Graph baselines and stored query goldens are byte-identical after refresh.
I12 No full canonical run in this leaf.
I13 Missing `graph_version` is `1.0` always; it never mirrors the envelope.
```

Forbidden: `setdefault("version", ...)`; `version or "1.0"` fallbacks that hide
a missing envelope; `kind in ("literal","repeat") and version == "2.0"` checks
scattered across readers; setting `legacy_expression_ir = False` on load; using
a golden refresh to absorb a semantic delta; adding a second endpoint kind list.

---

## 4. Version axes and exact pinned strings

| Axis | Before | After P215.5 | Owner / module |
|---|---|---|---|
| Snapshot envelope | `SNAPSHOT_VERSION="1.0"`, supported `{1.0}` | `"2.0"`, supported `{1.0, 2.0}` | `snapshot_schema.py` / `SnapshotManager` |
| Graph schema | implicit `"1.0"` inside `to_dict` | `GRAPH_SCHEMA_VERSION="2.0"` under `graph_version` | `snapshot_schema.py` / `SignalGraph.to_dict` |
| Cache | `CACHE_VERSION="5.28"` | `"5.29"` | `cache/ast_cache.py:64` |
| Graph semantics | `"85"` | `"85"` (unchanged) | `cache/build_identity.py:15` |
| Expression IR wire | `IR_VERSION=3` | `3` (unchanged) | `expression_ir.py:14` |
| IR provenance | none | `EXPRESSION_IR_AUTHORITY="p215.5-ir-v1"` | `graph/models.py` family table |

Notes:

- **Why snapshot `2.0` is mandated:** P215.1 §6 fixes `1.0`/`2.0` and the
  five-kind domain. This is not a preassigned arbitrary number.
- **Why graph schema `2.0`:** the endpoint *kind domain* changes from three to
  five. `1.0` remains the legacy three-kind schema; the node/edge field set is
  unchanged.
- **Why cache `5.29`:** the serialized graph payload now carries `graph_version`
  and the provenance markers, and the current source tree is 5.28. The exact
  next value is confirmed at implementation freeze against the then-current
  constant; no other leaf may bump it concurrently.
- **Why graph semantics stays `85`:** no extractor produces a different
  node/edge set from the same inputs. This is a schema/provenance delta only.
  If independent review insists on a defense-in-depth bump, the enumerated
  delta must state “zero node/edge semantic change”.
- **Why IR stays `3`:** `ExpressionStore.from_dict` already rejects any other
  wire version (`expression_ir.py:351–352`). Pre-5.13 staleness is about *which
  assignment* the IR was attached to, not the wire schema.

---

## 5. Writer/reader architecture

### 5.1 Writers

| Writer | Change |
|---|---|
| `SignalGraph.to_dict()` (`models.py:792`) | Replace `"version": "1.0"` with `"graph_version": GRAPH_SCHEMA_VERSION`; call `_save_authority_markers(data, self)` after building the dict. No envelope `version`. |
| `SnapshotManager.save()` (`snapshot_manager.py:161`) | Stamp `graph_version` **only if absent**, always as `LEGACY_GRAPH_SCHEMA_VERSION` (`"1.0"`); never derive it from `version` (P1/D1). Then `data["version"] = SNAPSHOT_VERSION` (overwrite). A fresh `to_dict()` already carries `"2.0"`, so the stamp is a no-op there. Keep explicit authority kwargs for compatibility; `_set_marker` only fills absent keys. |
| `SignalGraph.save_snapshot()` (`models.py:1116`) | Use `to_dict()` (already self-describing) and stamp `data["version"] = SNAPSHOT_VERSION` before writing. |
| CLI `snapshot save` (`cli/core/state/snapshot.py:137`) | Keep passing the authority kwargs (idempotent); `graph_data` already carries them. No envelope assembly in the CLI. |
| `to_json()` | `to_dict()` without envelope; document that it is a graph payload, not a loadable snapshot. |

The direct-API call `SnapshotManager.save(tag, graph.to_dict())` now preserves
provenance, closing P6 without a query change.

### 5.2 Readers

| Reader | Change |
|---|---|
| `snapshot_manager.validate_snapshot_version()` | Delegate to `validate_snapshot_envelope()` (envelope membership only; kept as a re-export for existing imports). |
| `SnapshotManager.load()` / `_list_snapshots()` / `show()` / `compare()` | Envelope + graph-payload validation before returning/parsing. |
| `UnifiedTracer.load_snapshot()` (`unified_tracer.py:831`) | Envelope + graph-payload validation; then `from_dict` + `apply_snapshot_provenance`. |
| `GraphSession(from_snapshot=…)` (`graph_session.py:63`) | Inherits the manager/tracer validation; no local version logic. |
| `SignalGraph.from_dict()` (`models.py:914`) | Call `validate_graph_payload(data)` so every deserialization is version/kind/cross-rule gated; then parse. This covers direct callers and `compare`/cache paths. It does **not** apply provenance; provenance needs `apply_snapshot_provenance` (loader path). |
| `SignalGraph.load_snapshot()` (`models.py:1141`) | Envelope + graph-payload validation; then `from_dict` + `apply_snapshot_provenance`. |
| `from_json()` | Uses `from_dict` gate; document that it is not an envelope reader. |
| Cache hydrate (`unified_tracer.py:573–622`) | Add `expression_ir_authority` to the explicit fresh list (defensive; the `__init__` default is already fresh). Old entries miss via `CACHE_VERSION`; hydrate does not inspect markers (P2-I). |

**Validation boundary (P2-A/P2-G):** `validate_graph_payload()` checks only
`graph_version` membership, endpoint **kind** membership, and (when `version`
is present) the `V↔G` cross-rule. It must not re-parse precision/fields or
raise before `edge_end_from_dict` / `precision_from_value`; the existing
parser-owned messages (`unknown precision`, missing-field context) remain the
single source for structural errors.

### 5.3 Envelope / graph-schema separation

```text
fresh graph:      to_dict()  -> {"graph_version":"2.0", ..., "<family>_authority": ...}
snapshot save:    + {"version":"2.0", tag, created_at, files, module_graph, ...}
load:             validate envelope(V) -> validate graph(G,E) -> from_dict -> apply provenance
cache save:       outer {"version": CACHE_VERSION, ... "data": {"graph_data": to_dict()}}
cache load:       outer CACHE_VERSION gate -> from_dict (graph_version/G/E gate) -> fresh defaults
```

`graph_version` is schema; `version` is envelope; `CACHE_VERSION` is the cache
outer schema; `IR_VERSION` is the expression-store wire schema. Four axes, four
owners, no shared literal.

---

## 6. Cache / IR invalidation

### 6.1 Cache

- Bump `CACHE_VERSION` 5.28 -> 5.29.
- Rationale: (a) the graph payload key set changes (`graph_version` + markers);
  (b) a 5.28 warm cache was produced before the IR authority family existed and
  must not hydrate as fresh. The cache hash includes `cache_schema`
  (`CACHE_CONTRACT.md` §1), so old entries miss before any payload parse.
- Keep `GRAPH_SEMANTICS_VERSION="85"`: no node/edge semantic change.
- Add the IR family to the explicit fresh list in `_try_hydrate_cache` so the
  invariant is visible even though `__init__` defaults fresh.
- No cache-schema migration: old entries are rejected, not rewritten.

### 6.2 Expression IR

- `IR_VERSION` stays `3`; `ExpressionStore` wire format is unchanged.
- New provenance family:

```text
EXPRESSION_IR_AUTHORITY = "p215.5-ir-v1"
legacy_expression_ir    = (snapshot marker != EXPRESSION_IR_AUTHORITY)
```

- Fresh build: `SignalGraph.__init__` sets the marker; `to_dict` writes it when
  present; cache hydrate keeps it fresh.
- Snapshot load: `apply_snapshot_provenance` sets legacy for v1, missing,
  unknown, or future markers.
- **Invalidation:** any target that would consume `expr_id`/`assignment_id`
  through `ExprBitMapper` or a claim helper returns explicit unknown kind
  `legacy_expression_mapping` when `legacy_expression_ir` is true. This is the
  existing closed kind (rank 14); no new enum.
- **Conservative loss (P2-C):** this rule downgrades **all** v1/absent-marker
  payloads, including legitimate v1 snapshots produced after cache 5.13 whose
  IR attribution is actually correct. That is a deliberate loss of exactness
  (explicit unknown, never false-verified), not only a pre-5.13 hazard. The
  closure claim must say so; the actionable repair is a rebuild, not a re-stamp.
- **Actionable reason (P2-C):** update the `legacy_expression_mapping` text in
  `query_provenance.py:33` to say that the snapshot lacks the P215.5 IR
  authority and must be rebuilt with `snapshot save` from source. The kind is
  unchanged; only the message becomes actionable.
- **Re-save:** `snapshot save <source-or-filelist> --tag <same>` rebuilds from
  source and emits a fresh marker. A load->save of a v1 payload keeps the
  marker absent; it is not promoted (D11).
- **Why not detect “pre-5.13” by cache schema:** snapshots do not record the
  cache schema. Treating *all* v1/absent-marker payloads as legacy IR is the
  only deterministic rule; it is conservative (explicit unknown, never
  false-verified) and closes the pre-5.13 hazard by construction.

Consumer wiring (both paths, one predicate):

- `query/query_provenance.py`: append `("legacy_expression_ir", "legacy_expression_mapping")`
  at the **end** of `_LEGACY_CHECKS`, after `legacy_driver_contract_layout`
  (P2-B). `evaluate_legacy_unknown` returns the first truthy tuple entry, while
  `REASON_RANK` puts `legacy_expression_mapping` at rank 14; appending keeps the
  tuple order consistent with the rank and avoids changing the surfaced reason
  for `legacy_snapshot_*` kinds.
- `query/verification.py`: add the same predicate to `_ref_layout_unknown` /
  driver-edge ref checks so claims cannot verify from legacy IR.
- `query/expr_bit_mapping.py`: early guard at the IR entry point; return `None`
  + `legacy_expression_mapping` before reading the store.

---

## 7. Consumer inventory (P215.5 scope)

```text
version constants:
  trace/core/snapshot_manager.py        SNAPSHOT_VERSION / supported set
  trace/core/graph/models.py            hardcoded to_dict version
  trace/core/cache/ast_cache.py         CACHE_VERSION
  trace/core/cache/build_identity.py    GRAPH_SEMANTICS_VERSION (unchanged)
  trace/core/expression_ir.py           IR_VERSION (unchanged)

writers:
  cli/core/state/snapshot.py            snapshot save (authority kwargs)
  trace/core/snapshot_manager.py        save()
  trace/core/graph/models.py            to_dict(), save_snapshot(), to_json()

readers:
  trace/core/snapshot_manager.py        load(), _list_snapshots(), show(), compare()
  trace/unified_tracer.py               load_snapshot(), _try_hydrate_cache()
  graph_session.py                      from_snapshot
  cli/core/semantic/trace_common.py     snapshot load for --from-snapshot
  trace/core/graph/models.py            from_dict(), load_snapshot(), from_json()
  cli/core/state/snapshot.py            list/show/compare/delete

provenance / query:
  trace/core/graph/models.py            _PROVENANCE_FAMILIES, _save_authority_markers,
                                        apply_snapshot_provenance
  trace/core/query/query_provenance.py  _LEGACY_CHECKS, evaluate_legacy_unknown
  trace/core/query/verification.py      _ref_layout_unknown, driver-edge ref checks
  trace/core/query/expr_bit_mapping.py  IR entry guard
  trace/core/query/query_provenance.py  REASON_RANK (reuse rank 14)

tooling / contracts:
  tools/check_graph_fingerprint.py + tools/graph_fingerprint_baseline.json
  tools/graph_snapshot.py + sim/tests/golden/graph_baseline/*.json
  docs/dev/SNAPSHOT_SURFACE.md
  docs/dev/CACHE_CONTRACT.md
  docs/dev/P213_1_ENDPOINT_SCHEMA.md
  docs/dev/GRAPH_ENDPOINT_ARCHITECTURE.md
  docs/SIGNAL_GRAPH_SPEC.md
  docs/dev/EXPRESSION_IR.md
  CLAIMS.md (C-257 at closure)
```

CLI/session surface behavior:

- `snapshot save` -> v2 envelope + self-describing graph.
- `snapshot list/show` -> v1/v2 accepted; unknown version is an error entry.
- `snapshot compare` -> v1 vs v2 both load; kinds validated per graph version.
- `--from-snapshot` (all commands in `SNAPSHOT_SURFACE.md` §2) -> v1/v2 load;
  v1 IR targets explicit unknown; v1+literal explicit error.
- `GraphSession` and stdio session inherit the same validation.
- No new command; no capabilities/JSON-contract shape change beyond the
  snapshot `version` value.

---

## 8. Variant matrix (executable Before/After fixtures)

Legend: `V` envelope, `G` graph schema, `E` endpoint kinds, `P` IR provenance.
“Before” is behavior at `0442b28e`; “After” is the required P215.5 behavior.

| ID | Fixture | Before | After | Control / assertion |
|---|---|---|---|---|
| F1 | v1 snapshot, signal/bit/range only, all markers absent | loads | loads; all families legacy | `drivers`/`loads` empty or unknown, never verified; unrelated signal resolves |
| F2 | v1 snapshot with `LiteralRef` | loads (23 edges) | `ValueError` naming `literal` + edge | explicit; no partial graph returned |
| F3 | v1 snapshot with `RepeatRef` | loads | `ValueError` naming `repeat` + edge | same |
| F4 | v2 snapshot, signal/bit/range | `ValueError` unsupported 2.0 | loads | compat row |
| F5 | v2 snapshot, all five kinds | `ValueError` unsupported 2.0 | round-trip all five | endpoint equality |
| F6 | v2 snapshot on the old supported set `{1.0}` | `ValueError` | `ValueError` (unchanged) | explicit version rejection, not unknown kind |
| F7 | v1 edge dict without `src_end`/`dst_end`/`precision` | loads as `None` | loads as `None` | unchanged |
| F8 | envelope 2.0, no `graph_version`, no literal | loads (V=2.0) | `G` defaults to `1.0` (never mirrors V), loads | manual-dict compatibility |
| F8b | envelope 2.0, no `graph_version`, `LiteralRef`/`RepeatRef` | loads (V=2.0) | **reject** “kind requires graph schema 2.0” | P1 closure: same result direct and after `save()` |
| F9 | `graph_version="9.9"` | ignored | `ValueError` | explicit |
| F10 | missing envelope `version` | `ValueError` | `ValueError` | explicit |
| F11 | unknown endpoint kind | `ValueError` | `ValueError` | unchanged |
| F12 | v1 payload with `expr_id`/`assignment_id`, no IR marker, loaded through `SnapshotManager.load` / `UnifiedTracer.load_snapshot` | legacy flags true; `drivers` empty | explicit `legacy_expression_mapping`; claims unknown; actionable reason | `legacy_expression_ir=True`; **must use a loader**, because bare `from_dict` never applies provenance (`models.py:97`) |
| F13 | fresh v2 payload with IR marker | n/a | exact where computed; claims may verify | marker present, `legacy_expression_ir=False` |
| F14 | load v1 -> `save` same payload | n/a | envelope 2.0; IR marker still absent; legacy remains | no laundering |
| F15 | direct `save(tag, graph.to_dict())` (fresh graph) | 0 drivers, 11 legacy flags | markers preserved; `drivers==3` on scheduler fixture | closes P6 red; provenance restoration, not a resolution-rule change |
| F16 | stripped payload (markers popped) saved | legacy | legacy | no promotion |
| F17 | old `CACHE_VERSION` entry | miss | miss/rebuild | `get_by_key` returns None |
| F18 | warm cache built by P215.5 | n/a | `legacy_expression_ir=False` | cache hydrate fresh |
| F19 | `snapshot list` with a v2 file | error entry | listed | no crash |
| F20 | `snapshot compare` v1 vs v2 | `ValueError` | diff result | both load |
| F21 | `V=1.0, G=2.0` read through direct `SignalGraph.from_dict` | ignored | **reject** cross-rule | P2-A: `validate_graph_payload` owns the cross-rule, so direct callers cannot bypass |
| F22 | malformed `precision` on a v2 edge | parser `ValueError` | same parser `ValueError` | P2-G: the version/kind validator must not preempt the parser message |

Determinism/freeze items:

- Endpoint kind names are the five fixed strings from `endpoints.py`.
- `graph_version` is written before markers; JSON key order is not a contract.
- No timestamps/paths enter the variant assertions.
- Fixtures are synthetic sources committed under `sim/tests/fixtures/` or built
  inline; no external RTL.

---

## 9. One-time golden refresh and byte-identical inventory

### 9.1 Refreshed exactly once

| Artifact | Expected delta |
|---|---|
| `tools/graph_fingerprint_baseline.json` `graph_sha` | changes: top-level `version` -> `graph_version`, plus family marker keys |
| `tools/graph_fingerprint_baseline.json` `query_sha` | refreshed once; expected unchanged (no query semantics). Record `changed: no` if so. |
| `tools/graph_fingerprint_baseline.json` `stage_order` | **must not change** (23 stages) |

### 9.2 Byte-identical (must be proven, not blessed)

| Artifact | Why unchanged |
|---|---|
| `sim/tests/golden/graph_baseline/*.json` | `graph_snapshot` projects only `NODE_FIELDS`/`EDGE_FIELDS`; no top-level version/marker, no endpoint fields. |
| `sim/tests/golden/trace_snapshot/snapshot_fanin_type_REG.json` | query result only; no version field; regenerated at test time from a fresh snapshot. |
| `sim/tests/golden/trace_batch/fanin_2signals.json` | same. |
| `sim/tests/golden/trace_filters/type_REG_width_min_2.json` | same. |
| Query result values (targeted) | P215.5 changes schema/provenance, not resolution for fresh graphs. |
| `stage_order` | no stage added/removed. |

**Fingerprint scope (P2-H):** the `graph_sha` claim applies to tools that hash
the full `to_dict()` (`tools/check_graph_fingerprint.py:_graph_payload` pops only
`created_at`). Graph baselines and stored query goldens are not affected because
they project node/edge fields only or are regenerated at test time. Do not
extend the “graph_sha changes” statement to `tools/graph_snapshot.py`.

Refresh procedure (S2 only, after S1 green):

```bash
git show HEAD:tools/graph_fingerprint_baseline.json > /tmp/p2155_fp_before.json
python3 tools/check_graph_fingerprint.py --update-baseline
python3 - <<'PY'
import json
b = json.load(open("/tmp/p2155_fp_before.json"))["fixtures"]["golden_mini"]
a = json.load(open("tools/graph_fingerprint_baseline.json"))["fixtures"]["golden_mini"]
print("graph_sha changed:", a["graph_sha"] != b["graph_sha"])
print("query_sha changed:", a["query_sha"] != b["query_sha"])
print("stage_order changed:", a["stage_order"] != b["stage_order"])
PY
```

Expected: `graph_sha True`, `query_sha False` (or enumerated), `stage_order False`.
Graph baselines are **not** recaptured; if they differ, S1 introduced a
node/edge delta and must be split/fixed before refresh.

---

## 10. Test plan and required gates

### 10.1 New test file

`sim/tests/unit/test_p215_5_snapshot_v2.py`:

- F1–F22 above, each as a named test with a Before/After assertion.
- Missing-`G` rule: `V=2.0, G=absent, E=literal/repeat` rejects both when read
  directly and when passed through `save()` (F8b).
- Cross-rule through direct `from_dict`: `V=1.0, G=2.0` rejects without a
  loader (F21).
- Parser-message preservation: malformed precision/fields still raise the
  existing `edge_end_from_dict`/`precision_from_value` message (F22).
- Version-constant test: `SNAPSHOT_VERSION == "2.0"`, supported set, graph
  schema, `CACHE_VERSION == "5.29"`, `GRAPH_SEMANTICS_VERSION == "85"`,
  `IR_VERSION == 3`.
- Writer test: `to_dict()` has `graph_version`, no envelope `version`; markers
  present for a fresh graph and absent after a legacy load.
- Reader test: the four-row compatibility matrix, including the defect cell.
- IR test: v1 legacy loaded through a loader -> `legacy_expression_mapping`;
  fresh v2 -> exact.
- No-launder test: load v1 -> save -> marker absent.
- Direct-API provenance test: `save(tag, graph.to_dict())` -> `drivers > 0`.

### 10.2 Adapted existing tests (known-red/contract changes)

| Test | Change | Reason |
|---|---|---|
| `test_p215_4d_phase0a.py:335` | assert envelope `"2.0"` and `graph_version == "2.0"` | output contract moved |
| `test_p215_3_2f_cutover_deletion.py::test_snapshot_marker_is_additive_and_consumed` | build the “stale” payload by popping the marker(s) | `to_dict` now self-describes |
| `test_p215_3_3d_port_layout.py::test_p_snapshot_stale_and_writer_roundtrip` | `_snapshot_data`/`default_legacy` strip authority keys before save | same |
| `test_p196_1_snapshot_capability.py::test_snapshot_with_mig_allows_mig_queries` | **no change**; expected to go green | closes P6 |
| `test_p200_09_snapshot_json.py` | add a `2.0` accepted case; keep `9.9` rejected | new supported set |
| `test_d7_cache_snapshot_atomic.py` | optionally assert the envelope is `2.0` | envelope stamping |
| `test_p158_9_2_snapshot_surface.py` | no functional change; confirm v2 CLI save/load parity | v2 writer/reader |
| `test_p215_4c/4d/4e/4f` snapshot helpers | already pop/set markers explicitly; verify no double-stamp | self-describing payload |

No test may be skipped/xfailed to hide a red. The P215.6-owned ascending
part-select red stays out of this leaf's required set.

### 10.3 Required gates (no full canonical)

```bash
python3 -m pytest \
  sim/tests/unit/test_p215_5_snapshot_v2.py \
  sim/tests/unit/test_p213_1_endpoints.py \
  sim/tests/unit/test_p158_9_2_snapshot_surface.py \
  sim/tests/unit/test_d9_dto_mapping_contract.py \
  sim/tests/unit/test_p200_09_snapshot_json.py \
  sim/tests/unit/test_d7_cache_snapshot_atomic.py \
  sim/tests/unit/test_p196_1_snapshot_capability.py \
  sim/tests/unit/test_p215_4c_typed_first_query.py \
  sim/tests/unit/test_p215_4d_phase0a.py \
  sim/tests/unit/test_p215_4e_port_connection_provenance.py \
  sim/tests/unit/test_p215_4f_task_formal_producer.py \
  sim/tests/unit/test_p194_2c_graph_session.py \
  sim/tests/regression/test_graph_baseline.py \
  -q -p no:randomly

python3 tools/check_graph_fingerprint.py --check
python3 tools/check_docs.py --strict
python3 tools/check_plan.py
python3 tools/check_iter_markers.py
python3 tools/check_semantic_regex.py
python3 tools/check_test_hygiene.py
python3 tools/check_command_surface.py --check   # only if a CLI change slips in
python3 tools/check_crap.py --base <frozen-base>
python3 -m mypy <touched modules>
python3 -m ruff check <touched modules>
```

Static gate expectations: no new semantic-regex allowance; no new iteration
marker; docs links resolve; no absolute path/count in new docs.

---

## 11. Document/contract sync checklist

| Doc | Required update |
|---|---|
| `docs/dev/SNAPSHOT_SURFACE.md` | §1 rows: replace “`SNAPSHOT_VERSION` stays 1.0; v2/re-save P215.5” with v2 facts; **delete/replace the “不是 `SignalGraph.to_dict` 节点/边字段” phrasing in every §1 authority row** (D3 makes them `to_dict` fields) (P2-E); add `graph_version` and envelope separation; add the five-kind version matrix; restate the reader matrix. |
| `docs/dev/CACHE_CONTRACT.md` | Current cache 5.29; snapshot 2.0; IR 3; marker list includes `p215.5-ir-v1`; cache hydrate freshness note; keep the “axes independent” paragraph accurate. |
| `docs/dev/P213_1_ENDPOINT_SCHEMA.md` | §2 row 4 “snapshot_manager version 1.0, no bump” -> P215.5 bump; §5 version note; add the v1-kind restriction. |
| `docs/dev/GRAPH_ENDPOINT_ARCHITECTURE.md` | §5 P215.5 line and §6 acceptance: v1 loads, v2 loads, old reader rejects v2 by version; mark the snapshot-v2 transition complete. |
| `docs/SIGNAL_GRAPH_SPEC.md` | **Update now (B4 accepted)**, not defer: add `src_end`/`dst_end`/`precision`/`expr_id`/`assignment_id` to the TraceEdge field table and note the snapshot envelope/graph schema split (`docs/SIGNAL_GRAPH_SPEC.md:147–167`). Broader staleness can be a P2 follow-up. |
| `docs/dev/EXPRESSION_IR.md` | Note `IR_VERSION` unchanged; pre-5.13 attachment staleness is invalidated by the snapshot IR provenance family. |
| `docs/dev/CLAIMS.md` | New C-257 at closure (P215.5) with versions, fingerprint delta, gate log. |
| `docs/INDEX.md` | Already registered at `INDEX.md:84` (B5 moot). Scheduler updates the status text at closure; this design step does not edit it. |

**Docstring/tooling naming (P2-F):** update the `to_dict()` docstring
(`models.py:790` block) to show `graph_version` + markers. `tools/graph_snapshot.py:51`
defines an unrelated graph-baseline *format* `SNAPSHOT_VERSION = 1`; it is not
the snapshot envelope and must not be imported into or swept into the “one
version module” claim.

`check_docs --strict` passes at the r1-reviewed HEAD because the INDEX row
already exists (B5 moot); keep it green after the r2 edits.

---

## 12. Rollout / rollback

Rollout order:

1. S1: version module + `to_dict`/writer/reader + endpoint gate + IR family +
   cache bump + contract docs + targeted tests.
2. S2: fingerprint refresh once + byte-identical proof + WIP review.
3. Frozen-tree closure review; scheduler updates PLAN/CLAIMS/CURRENT_TODO/INDEX.

Rollback:

```text
revert the S1 commit(s); restore tools/graph_fingerprint_baseline.json
no user RTL/filelist change; no data migration
old v1 snapshots remain loadable by the reverted tree
new v2 snapshots become unsupported after revert (explicit version error)
```

No cache/snapshot directory rewrite is performed; old cache entries simply miss.

---

## 13. Closure criteria (P215.5 scope only)

```text
C1  Version module is the only owner of 1.0/2.0 literals; to_dict emits
    graph_version; the writer stamps the envelope explicitly.
C2  v1 and v2 load; v1+literal/repeat is an explicit error; unknown versions
    are explicit errors; no silent downgrade.
C3  All five endpoint kinds round-trip under v2; v1 remains three-kind.
C4  Fresh graph serialization is self-describing; direct-API save preserves
    provenance; the P6 red is green without a query change.
C5  CACHE_VERSION 5.29; old cache entries miss; warm cache is IR-fresh.
C6  IR_VERSION 3; v1/absent IR marker yields explicit legacy_expression_mapping
    for IR-sensitive queries/claims; re-save never promotes.
C7  Fingerprint refreshed once: graph_sha delta enumerated; query_sha recorded;
    stage_order unchanged; graph baselines and query goldens byte-identical.
C8  Docs/contracts synced; C-257 added at closure; INDEX registered.
C9  Required targeted/static gates green; no full canonical in this leaf.
C10 Independent design/WIP/closure reviews P0/P1 closed; no self-approval.
```

---

## 14. Dependencies, residual ownership, blockers

```text
P215.3.2g / P215.4 closed: prerequisites satisfied.
P215.5 owns: snapshot v2, graph/envelope separation, cache 5.29, IR provenance
  invalidation/re-save guidance, one-time query-golden refresh, contract sync.
P215.6 owns: full canonical, GPGPU smoke, E2E acceptance, ascending part-select
  baseline red (if still present), target_filter mismatch cleanup.
No new semantics leaf is opened by P215.5.

Potential blockers / splits (scheduler decisions on r1):

```text
B1 RESOLVED (endorsed): keep D3, markers in to_dict(). to_json() is a graph
   payload, not a loadable envelope. No to_snapshot_dict helper.
B2 RESOLVED (endorsed): keep the separate graph_version axis. Envelope-only
   keying would fuse axes the contract requires separate.
B3 RESOLVED (endorsed): defer snapshot resave. Rebuild via snapshot save <same
   tag> is sufficient; no command-surface ratchet change.
B4 RESOLVED (accepted): update SIGNAL_GRAPH_SPEC endpoint rows in this batch;
   broader staleness may be P2 follow-up.
B5 MOOT: INDEX.md:84 already registers this card; scheduler updates status text
   at closure. No unregistered-doc gate exists at r1.
```

No scope split is proposed. The leaf stays P215.5 unless review finds a P0/P1
that cannot be closed without reopening query/producer semantics.

### 14.1 P2 register (r1 review dispositions)

| ID | Finding | Disposition in r2 | Owner / target |
|---|---|---|---|
| P2-A | V↔G cross-rule owner unspecified; direct `from_dict` bypass | §3.3/§5.2 pin `validate_graph_payload` as the sole owner (G membership + kind + V↔G when `version` present); `from_dict` always calls it; F21 control | S1 implementation |
| P2-B | IR check insertion breaks `REASON_RANK` order | §6.2 appends the IR check at the **end** of `_LEGACY_CHECKS`, after `legacy_driver_contract_layout` | S1 implementation |
| P2-C | “all v1/absent IR = legacy” is a false-negative for correct post-5.13 v1 snapshots | §6.2 states the conservative loss explicitly; actionable reason text; F12 uses a loader, not bare `from_dict` | S1 implementation + contract text |
| P2-D | B5 stale: INDEX already registers the card | §11/§14 restate B5 as moot; no unregistered gate | r2 (done) |
| P2-E | `SNAPSHOT_SURFACE.md` §1 will contradict D3 | §11 requires deleting/replacing the “not a to_dict field” phrasing in every §1 authority row | S1 docs |
| P2-F | `to_dict` docstring stale; `graph_snapshot.SNAPSHOT_VERSION` unrelated | §11 requires docstring update and calls out the unrelated format constant | S1 docs/code |
| P2-G | Validator could preempt parser error messages | §3.3/§5.2 limit `validate_graph_payload` to version + kind + cross-rule; F22 preserves parser messages | S1 implementation |
| P2-H | Fingerprint claim must be scoped to `to_dict`-hashing tools | §9.2 adds the explicit scope note; graph baselines/query goldens unchanged | S1/S2 evidence |
| P2-I | I8 is enforced by `CACHE_VERSION`, not hydrate validation | §3.6 rephrases I8 to the cache-version mechanism; §5.2 notes hydrate forces fresh | r2 (done) |

---

## 15. Design-review readiness

This card is ready for an independent read-only **pre-implementation design
re-review** of r2. It provides:

- grounded probes for every claimed Before state (P1–P10);
- one missing-`G` rule (`1.0` always, never mirrors `V`) with explicit reject
  cells for `V=2.0/G=absent/literal` (P1 closed);
- a deterministic decision table with no implicit fallback;
- an executable variant matrix (F1–F22) including the one base red (P6), the
  direct-`from_dict` cross-rule (F21) and parser-message preservation (F22);
- a single shared mechanism for versions, endpoint kinds, provenance, writers,
  readers and the IR gate, with one V↔G owner (P2-A) and rank-consistent IR
  placement (P2-B);
- an explicit cache/IR/graph/envelope version strategy with pinned strings and
  a rationale for every unchanged axis;
- a byte-identical inventory and a one-time refresh procedure (P2-H scope);
- a consumer inventory covering CLI/session/query/claim/cache/tooling/docs;
- closure criteria and residual ownership, plus the P2-A…P2-I disposition table.

r1 findings: **P1 closed** (missing-`G` rule unified and explicit reject cell
added). **P2-A…P2-I disposed**: A/B/C/E/F/G/H are implementation/doc targets in
S1–S2; D and I are closed in-card; none reopens query/producer semantics.

The card does **not** claim closure. Implementation must not start until the r2
independent re-review closes P0/P1 and the scheduler records the verdict.

## 16. P215.5 final closure

```text
status:          CLOSED as a PLAN item
target HEAD:     0a2fa3d6
base:            0442b28e
required gate:   /tmp/gate_p215_5_required2.log sha256 6fe9b753…
                 375 passed + static pass
versions:        snapshot 2.0 / graph 2.0 / cache 5.29 / graph semantics 85 / IR 3
fingerprint:     68843dc2fe7f; query_sha/stage_order/goldens unchanged
closure review:  READY WITH CAVEATS P0=0/P1=0/P2=5 at 0a2fa3d6
                 docs/validation/reviews/2026-12-20_0a2fa3d6_5_closure.md sha256 58a94f68…
tree binding:    0442b28e..0a2fa3d6 code/test/tool 0d6764ff…; full 71459c45…
WIP:             rounds 1 (P1=1) → fix a988c5ab → delta2 READY WITH CAVEATS P2=8
C-257:           verified
residuals:       coverage named tests, weak old-reader proxy, IR-guard placement note,
                 test_p194_2a BASE fixture 5.28, stale pending status text (docs closure fixes)
final addendum:  READY WITH CAVEATS P0=0/P1=0/P2=5 (docs-only boundary)
                 docs/validation/reviews/2026-12-20_07f01a27_final_addendum.md
next:            PLAN current P215.6 (end-to-end acceptance)
```
