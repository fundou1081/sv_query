# P215.1 — contract reset for the sole typed producer

Date: 2026-12-13
Status: complete (2026-12-13); no runtime change
Profile: [arch_update](loop_profiles/arch_update.md)
Parent: [P215_ROOT_TYPED_REPLACEMENT.md](P215_ROOT_TYPED_REPLACEMENT.md)

## 1. Task card

```text
id:        P215.1
profile:   arch_update
input:     P214 proof phase + P215 root replacement decision
observed:  contracts still describe literal/repeat as "not written", snapshot
           v1 as sufficient, and legacy as the public bit producer
expected:  contracts describe the sole typed producer, explicit unknown/COARSE,
           snapshot v1->v2 compatibility, and cache/version rules
scope:     docs/contracts only; no runtime, no graph change
non-goals: implement snapshot v2; switch producer; fix P211 scope
acceptance: docs consistent; P215.5 implementation list explicit; no false claim
baseline:  3941 / 4 xfailed / 126 deselected (at P215.1)
```

## 2. Baseline contradictions (observed)

```text
SNAPSHOT_SURFACE:
  "literal/repeat only schema/compiler, not written"
  reality: default assign producer writes LiteralRef/RepeatRef

P213_1_ENDPOINT_SCHEMA:
  LiteralRef("8'hA5") example
  reality: producer stores normalized LiteralRef("8'd165")

GRAPH_ENDPOINT_ARCHITECTURE:
  "producer does not emit literal endpoints"
  "old snapshots still load"
  "P213.5 is the only behavior migration"

CACHE_CONTRACT / EXPRESSION_IR:
  cache_schema 3.5
  reality: CACHE_VERSION 4.0 at P215.1 (4.1 after P211.4e)

P214 doc:
  describes target whitelist as current architecture
  reality: P214 is proof only; P215 deletes the whitelist
```

These are not runtime bugs yet, but they make the next implementation
ambiguous. P215.1 resolves them before code.

## 3. Endpoint semantics (normative)

### 3.1 Endpoint kind

```text
SignalRef(id)                   whole declared signal/bus
BitRef(signal_id, index)        one packed bit
RangeRef(signal_id, msb, lsb)   declared packed range (direction preserved)
LiteralRef(text)                constant token, normalized by the producer
RepeatRef(signal_id, msb, lsb, count)
                                repeated packed range (single operand)
```

`LiteralRef` contract:

```text
- text is the producer's normalized token, not necessarily source spelling
- example: 8'hA5 -> "8'd165"
- compiler parses b/o/d/h, signed/negative, zero/sign extension
- unsupported literal forms produce no plan, never a guessed value
```

`RepeatRef` contract:

```text
- single concat operand only
- whole signal, single range, or single element operand
- multi-operand concat / concat literal / mixed replication -> untyped
- compiler expands the repeated range bits LSB-first
```

### 3.2 Precision

```text
BIT      explicit packed bit/range mapping
BUS      whole declared bus, no per-bit claim
COARSE   known non-bit semantics (literal, repeat, unpacked/dynamic/coarse bridge)
None     not typed / unknown; must not be silently treated as COARSE
```

Rules:

```text
SignalRef/BitRef/RangeRef : BIT or BUS (COARSE only for unpacked/dynamic)
LiteralRef/RepeatRef      : COARSE, never BIT fallback
None                      : explicit unknown; query must report unknown/coarse
                            fallback, not silently use legacy as truth
```

`None` and `COARSE` are different. A missing endpoint is not a coarse mapping.

## 4. Producer semantics (target)

```text
one expression -> endpoint producer
  assign / always / struct / ports / literals / replication
  share the semantic resolver and the same endpoint binding
```

Rules:

```text
- no is_target_edge whitelist
- no _attach_special_endpoint shape branch
- no legacy producer retained as fallback
- unsupported semantics -> explicit None/COARSE + structured reason where
  the query surface needs it
```

P214's target predicate is explicitly temporary and is deleted in P215.3.

## 5. Port / whole-bus / coarse decision

Coarse is a semantic precision, not an accident:

```text
CONNECTION bus/port/instance bridge -> BUS/COARSE, no fabricated bit nodes
DRIVER packed assign/always         -> typed bit producer
```

Therefore:

```text
- port/whole-bus CONNECTION does not have to expand to bits
- a query for a bit through a coarse bridge may return explicit
  coarse_fallback/unknown; it must say so
- P215 does not turn every bus into bits
```

This preserves the P212.4b “pure bus port connection stays coarse” contract
while removing the legacy **producer** for DRIVER edges.

## 6. Snapshot v2 contract (target)

Current writer: `SNAPSHOT_VERSION = "1.0"`, but default graphs already contain
LiteralRef/RepeatRef. That is a contradiction.

Target:

```text
v1.0: SignalRef / BitRef / RangeRef only (historical snapshots)
v2.0: all five endpoint kinds allowed
reader: accepts 1.0 and 2.0
writer: writes 2.0 after P215.5
old endpoint-aware reader: rejects 2.0 by version (explicit, not unknown kind)
pre-endpoint reader: ignores unknown fields, but 2.0 version is rejected
```

Compatibility matrix:

| snapshot | current endpoints | v1 reader | v2 reader | pre-endpoint reader |
|---|---|---|---|---|
| v1, no literal/repeat | Signal/Bit/Range | OK | OK | ignores fields |
| v1, literal/repeat | invalid | error | error (version/kind) | ignores fields |
| v2, no literal/repeat | Signal/Bit/Range | reject version | OK | reject version |
| v2, literal/repeat | all kinds | reject version | OK | reject version |

Implementation note for P215.5:

```text
SignalGraph.to_dict() currently hardcodes version "1.0".
SnapshotManager.save() uses setdefault, so bumping SNAPSHOT_VERSION alone does
not change the payload.
P215.5 must separate graph schema version from snapshot envelope version, or
override the envelope version explicitly, and test both readers.
```

## 7. Cache/version rule

```text
CACHE_VERSION       graph/build schema; any graph-shape or endpoint producer
                    change must bump it
SNAPSHOT_VERSION    snapshot payload schema; independent axis
IR_VERSION          expression IR wire schema; independent axis
```

Current cache version is 4.0. Contract docs must not hardcode an old sample.

## 8. Target predicate deletion

P215.3 deletes:

```text
target_cutover stage
is_target_edge
bit_expansion target skip
SVQ_P214_LEGACY_ORACLE
target_diff as production acceptance
```

P215.1 does not delete them; it records that they are temporary.

## 9. Contract updates in this phase

```text
SNAPSHOT_SURFACE          literal/repeat row + v1/v2 matrix
P213_1_ENDPOINT_SCHEMA    producer status, normalization, repeat limits, v2
GRAPH_ENDPOINT_ARCH       status/migration/acceptance updated to P215
CACHE_CONTRACT            current version + bump rule
EXPRESSION_IR             stale 3.5 reference
BIT_LAYOUT_MIGRATION      marked superseded by P215
CLAIMS                    C-206/207/215/218 historical clarification
```

## 10. Acceptance for P215.1

```text
[ ] no contract says literal/repeat are not produced
[ ] no contract says snapshot v1 is sufficient for new endpoint kinds
[ ] unknown vs COARSE vs BUS vs BIT is unambiguous
[ ] port/whole-bus coarse decision is documented
[ ] cache/snapshot/IR version axes are separated
[ ] P215.3 deletion list is explicit
[ ] no runtime/code change in this phase
[ ] check_docs --strict and check_plan pass
```

## 11. Next

```text
P211.4e always generate scope (issue_fix profile)
P211.5 dynamic element + user-call (issue_fix)
P211.6 duplicate mapper removal (issue_fix)
P215.2 unified expression->endpoint producer (arch_update)
```


## 12. Evidence

```text
contracts updated:
  SNAPSHOT_SURFACE
  P213_1_ENDPOINT_SCHEMA
  GRAPH_ENDPOINT_ARCHITECTURE
  CACHE_CONTRACT
  EXPRESSION_IR
  BIT_LAYOUT_MIGRATION
  CLAIMS (C-204/206/207/215/218 + C-221)
code/runtime: unchanged
checks: check_docs --strict PASS; check_plan PASS
next: P211.4e (issue_fix profile)
```
