# P213 — typed graph endpoints (root architecture fix)

Date: 2026-12-11. Status: P213 endpoint architecture plus P214 proof phase;
**P215 is now the active root replacement** (sole typed producer, no whitelist).
P213.1 schema, P213.2 default producer, P213.3 compiler, P213.4 query fallback,
P214.0–P214.4 proof slices are implemented and reviewed. P214.5–P214.7 and
P212.4c–P212.5 are abandoned. See [P215_ROOT_TYPED_REPLACEMENT.md](P215_ROOT_TYPED_REPLACEMENT.md)
and [P215_1_CONTRACT_RESET.md](P215_1_CONTRACT_RESET.md).

P213.1 implementation inventory (file-level blast radius, decisions, test
matrix, baseline updates): [P213_1_ENDPOINT_SCHEMA.md](P213_1_ENDPOINT_SCHEMA.md).

## 1. The architectural defect

`SignalGraph` is stringly typed:

```text
signal identity = "top.a"
bit identity    = "top.a[3]"
slice identity  = "top.a[7:4]"
precision       = inferred later from strings / node shape
```

`TraceEdge.src` and `dst` are plain strings. Bit nodes are synthesized by
`bit_expansion.py` using:

```text
node-id regex  ^(.+?)\[(\d+):(\d+)\]$
edge.expression string equality for direct copy
late node metadata for signedness
```

The resolver already knows `width`, `signed`, `select`, `array_element`, but the
graph model cannot store this. It is flattened into a string, then recovered by
heuristics. Every extractor/pass/query is therefore coupled to a naming
convention, and replacing one projection layer changes the behavior of all
others.

The “policy matrix” observed in tests is not a spec. It is the accidental
behavior of this stringly pipeline. Encoding it as configuration would
institutionalize the defect.

## 2. Target model

### 2.1 Endpoint types

```python
@dataclass(frozen=True)
class SignalRef:
    id: str

@dataclass(frozen=True)
class BitRef:
    signal_id: str
    index: int

@dataclass(frozen=True)
class RangeRef:
    signal_id: str
    msb: int
    lsb: int

@dataclass(frozen=True)
class LiteralRef:
    text: str          # normalized literal token, e.g. 8'd0

@dataclass(frozen=True)
class RepeatRef:
    signal_id: str
    msb: int
    lsb: int
    count: int

EdgeEnd = SignalRef | BitRef | RangeRef | LiteralRef | RepeatRef
```

Rules:

```text
bit identity is (signal_id, index), not "[index]" parsing
range identity is (signal_id, msb, lsb), not "[msb:lsb]" parsing
string ids remain display/CLI aliases only
```

`RangeRef.msb/lsb` are the declared left/right bounds, not numeric min/max:
`[0:7]` stores `msb=0, lsb=7` and `width = abs(msb-lsb)+1`. Direction is needed
for bit-offset conversion and belongs to the endpoint compiler (P213.3), not
to the endpoint type.

P213.1 models **packed bits only**. Unpacked array element/slice and dynamic
selects are explicitly out of the typed endpoint model for now: they keep
their canonical node id as a `SignalRef` with `precision=COARSE`, preserving
trace identity and dynamic provenance. If P213.3 needs typed element identity,
it must add an explicit endpoint type (additive, reviewed); it must not infer
element-ness from `"[" in id`.

### 2.2 Precision

```python
class Precision(StrEnum):
    BIT = "bit"       # exact bit endpoint
    BUS = "bus"       # whole declared signal
    COARSE = "coarse" # intentionally not bit-mapped
```

`COARSE` must be explicit in the edge. It must never be inferred from a missing
bit node or from a test expectation.

### 2.3 TraceEdge additive fields

P213.1 adds fields without changing existing behavior:

```python
TraceEdge:
    src: str                 # legacy/display
    dst: str                 # legacy/display
    src_end: EdgeEnd | None = None
    dst_end: EdgeEnd | None = None
    precision: Precision | None = None
```

Serialization:

```json
{
  "src": "top.a[3]",
  "src_end": {"kind": "bit", "signal_id": "top.a", "index": 3},
  "dst_end": {"kind": "bit", "signal_id": "top.y", "index": 5},
  "precision": "bit"
}
```

Old snapshots without these keys deserialize to `None`; no schema break.

P213.1 always emits the three keys, including `null`, because the snapshot
surface contract derives its edge field set from `dataclasses.fields(TraceEdge)`.
This changes `graph_sha` in `tools/graph_fingerprint_baseline.json` but must
not change `query_sha` or `stage_order`; the inventory doc records the exact
verification. `None` means “not yet typed”, not `COARSE`; `COARSE` must be
written explicitly by a producer.

### 2.4 Invariants

```text
1. Endpoint is source of truth; string id is derived/display.
2. BitRef/RangeRef endpoints carry exact bit identity; edge precision is BIT
   only for a direct copy with no coarse end. A COARSE edge may still
   carry a bit/range endpoint on its resolvable side.
3. Whole-signal copy implies BUS or explicit COARSE.
4. No graph pass may parse node ids to recover endpoints.
5. No query may infer precision from expression strings.
6. Widening/sign extension is a compiler rule, not an extractor rule.
```

## 3. Layout compiler

Replace string post-processing with:

```text
ResolvedDriver (typed)
  -> EndpointCompiler
       direct SignalRef       -> whole-bus edge
       BitRef/RangeRef        -> bit edges
       CONCAT/REPLICATION     -> segments
       constants              -> literal bit endpoints
       unsigned/signed widen  -> explicit extension endpoints
  -> Graph endpoints
```

Compiler inputs carry precision decisions from resolver metadata, not from
`edge.expression` strings.

## 4. Query semantics

```text
trace_fanin("top.y[5]")
  -> resolve BitRef(top.y, 5)
  -> follow BIT edges
  -> only fall back to BUS/COARSE when no BIT edge exists
```

Fallback must be explicit in the result metadata:

```json
{"precision": "bus_fallback", "reason": "no_bit_driver"}
```

P213.4.1 implements the Python query fallback for **direct (depth=1)** bit
queries only:

```text
fanout(bit): legacy direct/bit lookup + filters run first; typed BIT mappings
             are used only when that result is empty (true fallback)
fanin(bit):  typed BIT mappings are tried only when legacy lookup is empty
typed nodes are filtered by range/module scope and only BIT/BUS mappings are used
no typed BIT mapping -> last_endpoint_fallback = bus_fallback / no_bit_driver
```

> **P215.4c**: the query-time recompile/bus fallback described in this
> section was removed. Missing bit/range/element/layout targets now return
> explicit `unknown` (`precision="unknown"` + `query_unknown`) and never a
> parent-bus answer; the `endpoint_fallback`/`last_endpoint_fallback` fields are
> historical (P213.4 era) and no longer emitted.

**Historical (P213.4 era, removed by P215.4c)**: `SignalTracer.last_endpoint_fallback`
was the explicit metadata object; P213.4.2 surfaced it in `trace fanin/fanout
--json` as `endpoint_fallback` (`{precision, reason}`) when a depth=1 bit
fallback was used. Since P215.4c query fallbacks are removed: missing bit/range/
element/layout targets return explicit `unknown` (`precision="unknown"` +
`query_unknown`) and never a parent-bus answer. This paragraph is historical.

## 5. Migration phases

```text
P213.1  EdgeEnd/BitRef/Precision types; additive TraceEdge fields;
        serialization + round-trip tests; no behavior change
P213.2  assign extractor writes src_end/dst_end/precision; default-on
P213.3  EndpointCompiler for bit/range/constant/extension; shadow compare
P213.4  query consumes endpoints + explicit depth=1 fallback
P214.0  target-path contract + read-only legacy/typed diff harness
P214.1  EndpointCompiler apply: BitMapping -> bit nodes/edges
P214.2  continuous-assign direct-copy target cutover (temporary whitelist)
P214.3  truncation + unsigned zero-extension + signed extension
P214.4  literal + whole/ranged replication producers
P215.1  contract reset (snapshot v2, unknown/COARSE, cache/version)
P215.2  unified expression->endpoint producer (assign/always/struct/ports)
P215.3  sole bit producer; delete bit_expansion/target_cutover/oracle
P215.4  typed-first query; remove legacy fallback
P215.5  snapshot v2 + cache + one-time golden + contract sync
P215.6  E2E acceptance + independent review
```

P213.2 was flag-gated; P213.5.2 made the producer default-on. P214.2–P214.4
cut over a narrow target path and remain a whitelist/dual producer. P215
replaces that with a single producer; until P215.3, graph bit expansion outside
the target path remains legacy and query fallback is active only for depth=1
BIT misses. The endpoint bridge
(`src/sv_query/trace/core/endpoint_binding.py`) is structural:

```text
single resolved ref + matching edge dst  -> src_end/dst_end/precision
constant RHS / concat LHS / dynamic RHS  -> None (explicit unknown)
direct single-ref copy                   -> BUS or BIT
non-direct expression / unpacked/dynamic -> COARSE
```

P213.3.1 adds a shadow endpoint compiler (`builder/passes/endpoint_compiler.py`)
that turns direct BUS/BIT/Range endpoints into `BitMapping` plans, including
signed/zero extension. It does not mutate the graph and is not wired into the
pipeline. `shadow_diff` is a **two-way** BIT comparison: it checks that every
expected BIT destination bit has a plan mapping (`missing_plan`), that every
non-fill plan mapping exists in the legacy graph (`missing_legacy`), and that
the legacy source agrees (`mismatched`). Extension fills and ascending-declared
ranges are explicit exceptions (legacy lacks fills or has a known reversed
mapping); BUS stays coarse in the legacy graph by design. Unknown signedness on
a widening copy yields explicit unknown, never a silent zero fill. Literal,
constant and replication sources have their own endpoints and compiler.
P213.3.2 defines `LiteralRef` and compiles b/o/d/h, signed/negative and
zero/sign extension; P214.4.1 makes the assign producer emit the normalized
token (e.g. `8'hA5` -> `LiteralRef("8'd165")`). P213.3.3 defines `RepeatRef`;
P214.4.1/P214.4.2 emit whole-signal and single-range replication. These
endpoints remain COARSE and non-target in P214; the snapshot v2 transition is
completed in P215.5 (envelope 2.0, graph schema 2.0; v1 loads three-kind, v2
loads all five, an old reader rejects v2 by version).

P213.1 must be schema-compatible and green. P213.2–P213.4 use shadow
comparison only as verification, not as a policy table.

## 6. Acceptance

```text
no regex parsing of node ids in graph passes
no expression-string equality in bit layout
no target-shape whitelist; no legacy bit producer after P215.3
every data edge has endpoint + precision, or explicit unknown
bit query uses typed endpoints first; unknown/coarse is explicit
snapshot v1 loads on the v2 reader; v2 is explicit
old endpoint reader rejects v2 by version, not unknown kind
full canonical gate green
independent review at P215.6
```

## 7. Cost and risk

- Touches graph model, serialization, extractors, query, snapshots.
- P213.1 is safe; P213.2–P213.4 can keep old public behavior while dual-writing.
- P214 is a proof phase, not the final architecture; P215 is the only
  intentional root migration and must land with an ADR, contract delta,
  compatibility matrix and independent review.

## 8. Relationship to P212

Keep:

```text
RefMeta typed layout
ResolvedDriver
BitLayoutPass as algorithm prototype
parity probes
```

Stop:

```text
global default switching
shadow-diff policy table as the root fix
```

P212.4c–e and P212.5 are superseded by P213.1–P213.6.
