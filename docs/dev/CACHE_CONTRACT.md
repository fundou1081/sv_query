# Graph cache contract — P194.2a

> **Status**: correctness contract; cache remains default-off in this phase.
> **Investigation**: [p1942_cold_start_investigation_2026-11-21](../architecture/p1942_cold_start_investigation_2026-11-21.md)
> **Date**: 2026-11-21

## 1. BuildIdentity

Every graph cache key comes from one typed object:

```python
BuildIdentity(
    source_hash,          # filelist/source closure content (includes incdirs)
    include_dirs,
    preprocess_macros,
    inject_timescale,
    top_modules,
    target_module,
    bit_bridge,
    cache_schema,         # CACHE_VERSION
    graph_semantics,     # GRAPH_SEMANTICS_VERSION
    pyslang_version,
    sv_query_version,  # PACKAGE_VERSION (single source)
)
```

A command must never assemble a key by concatenating strings.

### Invalidation rules

Changing any field must produce a different key:

- source/filelist/header content;
- include dirs;
- preprocess/timescale/top/target/bit-bridge options;
- cache schema or graph semantics version;
- pyslang or sv_query version.

`compute_filelist_hash` uses the production `parse_filelist` closure: all nested
filelists, resolved source bytes, `+define+` values, filelist `+incdir+` dirs and
all HDL headers under those dirs are hashed. Sources mode hashes explicit
include-dir headers. Missing/unreadable closure members raise `CacheKeyError`
(explicit cache miss), never skip. P195.1.

### Extractor semantics

`GRAPH_SEMANTICS_VERSION` must be bumped when an extractor changes what graph is
produced from the same inputs. This is a manual discipline (like `CACHE_VERSION`);
a code change alone cannot prove extractor semantics changed.

## 2. Payload manifest

Every entry self-describes:

```json
{
  "capabilities": ["graph", "mig"],
  "graph_semantics": "79",
  "cache_schema": "5.22",
  "build_identity": {...}
}
```

Version axes are independent: `CACHE_VERSION` (graph/build schema),
`SNAPSHOT_VERSION` (snapshot payload), `IR_VERSION` (expression IR). A graph-shape
or endpoint-producer change bumps `CACHE_VERSION`; a snapshot endpoint-kind change
bumps `SNAPSHOT_VERSION`. P215.5 moves the axes to: cache `5.29`, snapshot
envelope `2.0` (graph schema `2.0`), expression IR `3` (unchanged). Current
cache schema is 5.29 (P215.5: snapshot v2 payload carries `graph_version` and
the `p215.5-ir-v1` provenance marker; old 5.28 entries miss so a warm hit can
never hydrate a pre-IR-authority graph). The prior cache schema was 5.22
(P215.3.2g: the legacy
bit DRIVER producer, its `slice_bits` stage and the DRIVER bus-bridge branch are
deleted; `typed_applicability` is the only synthesized DRIVER bit producer;
graph semantics 79). The 5.21 schema (P215.3.2f: semantic applicability authority
over every compilable DRIVER edge and the `typed_parent`/`typed_applicability_*`
marker split; graph semantics 78) is superseded. The 5.19 schema (P215.3.2e-2: semantic function/task return and
formal layout, always/struct element destinations, class-property semantic
layout with the duplicate syntax writer deleted, and manual always/function/
struct `DriverRef` migration to the shared factory; graph semantics 76). The
5.18 schema (P215.3.2e-1: select-aware
element/select layout, per-leaf `RefMeta`/`DriverRef` expression metadata and the
single `apply_ref_layout` writer; graph semantics 75) is superseded. The 5.17 schema
(P215.3.3d: one port
declaration layout authority over the shared layout resolver, explicit
port unknown, traversal-boundary map completeness and provenance-driven port
claims; graph semantics 74) is superseded. The 5.16 schema (P215.3.3c: one canonical call-assign/binary-invocation
destination identity and declaration-layout authority sharing the normal-assign
path and layout resolver; graph semantics 73) is superseded. The 5.15 schema
(P215.3.3b: strict
declaration layout, explicit width/signed unknown, known-layout repair and
width-None claim guard; graph semantics 72) is superseded. The 5.14 schema (P215.3.3a: one
shared declared-layout lookup for assign/wire_init/net node creation, canonical
module-relative hierarchical ids, interface-port member layout entries, and
flattened multidimensional packed widths; graph semantics 71) is superseded. The 5.13 schema
(P215.4b: continuous assignment expression IR attached only to the matching
assignment location; graph semantics 70, golden fingerprint unchanged) is
superseded; the 5.12 schema (graph semantics 69) introduced: continuous literal and replication
endpoints produce typed bit nodes/edges with an
edge-unique `typed_parent` identity (src+dst+assign_type+condition+
source_location), a `typed_parent_extra` identity list for coalesced class-3
parents, and identity-based query driver accounting; conditional ternary
branches on bit/slice destinations carry a `conditional_branch` marker and
their branch sets are grouped by assignment identity; continuous and always
extractors share one semantic conditional normalization and ternary-arm
condition traversal for named values, conversions/casts, selects, nested
ternaries and system-cast-wrapped conditionals; materialization
suppression is branch-condition/path aware, so materializing one arm of a
ternary cannot suppress another arm of the same assignment; single-bit
element nodes carry parent/range metadata; pre-existing nodes are filled or
repaired through one idempotent shared helper (bit-expansion, legacy BIT_SELECT
repair and endpoint compiler callers) while creation sites set metadata at
construction, and the shared per-bit resolver enumerates all direct edges per
`(src,dst)`, suppresses only coarse edges superseded by typed children or the
same matched conditional arm, and fails closed when coverage is unknown;
legacy slice dedupe does not hide typed children. The snapshot payload schema is unchanged because
these ride the existing `extra`/node metadata field). Graph semantics was 69
for that change; P215.4b bumped it to 70 for per-assignment IR; P215.3.3a bumps
it to 71 for canonical hierarchy/interface/flat-layout semantics. The 5.11/68
schema is the prior class-3 identity shape
invalidated by the conditional-branch/range-metadata change; the 5.10/67
schema was the rejected initial-tree class-3 shape; the 5.9/66 schema is the
P215.3.2c class-2 shape; the 5.8/65 schema is the P215.3.2b class-1 shape; the
earlier 5.7/64 shape was invalidated by the multidim refusal.

`ResolvedDriver`/`DriverRef` JSON gains an optional `packed_dims` field
(P215.3.2b multidim root fix). P215.3.2e-1 emits it whenever the remaining
packed dimensions differ from `1` (so a bit select's `0` survives round-trip)
and defaults to `1` only for an absent field, so the `SNAPSHOT_VERSION` payload
axis is unchanged; older cache entries are
already rejected by the 5.15/5.16/5.17/5.18/5.19 bump. Snapshot payloads are not keyed by graph
semantics. P215.3.3d adds one **additive payload field**,
`port_layout_authority: "p215.3.3d-v1"` (payload/object metadata only; not a
`SignalGraph.to_dict` node/edge field). P215.3.2e-1 adds two more additive
payload fields, `element_layout_authority: "p215.3.2e-element-v1"` and
`expression_layout_authority: "p215.3.2e-expr-v1"` (also payload/object
metadata only). P215.3.2e-2 adds `procedural_layout_authority:
"p215.3.2e-proc-v1"` for function return/formal and class-property layout.
P215.5 adds `expression_ir_authority: "p215.5-ir-v1"` and promotes all these
markers to self-describing `SignalGraph.to_dict` fields (fresh graphs only;
legacy-loaded graphs omit them). `SNAPSHOT_VERSION` is now 2.0 and
`IR_VERSION` stays 3 (provenance axis, not wire schema); unmarked/unknown/
future markers load as legacy for that fact family and the claim path forces the affected element/
expression (and, in 3.2e-2, function-return/formal/class-property) layout to
explicit unknown. Any local graph snapshot written from the rejected
initial-draft 5.10/67 tree must be regenerated. No committed or released
snapshot has that intermediate marker shape.

Current graph cache stores **graph + MIG + path-resolver state**. The manifest
declares the actual capabilities (`graph`, and `mig` when
`module_graph_data` is present). `build_graph(required_capabilities=...)` only
hydrates when both the declared and actual payload cover every requested
capability; a manifest that claims MIG without `module_graph_data` is a miss.
Class hierarchy is still not cached. P197.7 extends P195.2/P194.2a.

A missing manifest or missing required capability is a **miss**, not a partial
hit. Old entries (schema 3.4 and earlier) are rejected by the cache version. P195.1
covers closure hashing; P195.2 covers capability enforcement; P197.7 covers MIG.

## 3. Default policy

`build_graph(use_cache=False)` remains the library default. Opt-in surface:

- trace commands (`drivers`/`loads`/...) already used it;
- P194.2b adds `graph nodes`, `graph edges`, `graph subgraph` with `--no-cache`;
- `stats` is intentionally not enabled yet: its `modules`/elaboration-error path
  still needs MIG/metadata beyond `graph` capability.

## 4. Tests

- every identity field changes the key;
- manifest declares the actual capabilities (`graph`, optionally `mig`);
- a MIG label without `module_graph_data` is not hydrated;
- entry without manifest rebuilds (not hydrated);
- cold/warm output parity is still required when P194.2b enables commands.

## 5. Non-goals

- graph cache stores MIG/path-resolver, but not class hierarchy;
- no session/server in P194.2a;
- no incremental rebuild.
