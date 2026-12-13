# P212.4 bit-layout migration: attempts, root cause, and decision

Date: 2026-12-11. Status: historical analysis; **superseded by
[P215_ROOT_TYPED_REPLACEMENT.md](P215_ROOT_TYPED_REPLACEMENT.md)**. The P213.5/P213.6
phases below are not active; P214 was a proof phase and P215 is the root replacement.

## 1. What was attempted

| Attempt | Strategy | Full/focused result | Outcome |
|---|---|---|---|
| A | Replace `_handle_normal_assign` with resolver + inline projector | 96 failed (first full) | reverted |
| A2 | Add scope fixes (nested select, constants, interface) | 54 → 39 → 22 failed | improved resolver, still reverted |
| B | Compatibility projector / flag `SVQ_TYPED_DRIVER` | focused 5–7 failed | flag default off |
| C | Typed RefMeta + ResolvedDriver + BitLayoutPass | 3809 pass, but pass not default | committed contract only |
| C2 | Default-enable BitLayoutPass | 99 failed full | reverted |
| C3 | Add parity probes (slice/load/struct/coarse) | 4 parity tests pass manually | committed probes |
| C4 | Default-enable with parity fixes | focused 1→0, full still broad | not enabled |

Every attempt reduced the immediate failure count but moved the boundary; no
attempt made typed layout the default.

## 2. Root cause is not “a missing branch”

The old pipeline mixes three independent policies inside one edge projection:

```text
1. semantic reference resolution   (names/scopes/signals)
2. edge projection                 (which src -> dst, conditions, source)
3. bit layout policy               (when to stay coarse, when to expand,
                                     sign/zero extension, load-side mapping,
                                     struct-member bridges)
```

`assign_extractor` currently owns 1+2+3. `bit_expansion.py` then re-infers 3
from node shape and `edge.expression` strings. The tests encode a matrix of
intentional precise/coarse behavior:

```text
pure equal-width port-to-port bus : coarse
signed/width-changing copy        : bit/sign extension
explicit slice                    : bit mapping
load-side expression              : same-index bit mapping
concat                            : coarse unless bit nodes already exist
struct member                     : bit bridge
```

A new projector that does not reproduce this **policy matrix** either adds
bits where old behavior is coarse or misses bits where old behavior is precise.

## 3. Why incremental switching keeps failing

- The old and new graphs are not equivalent at the **policy** level, only at
  the expression/ref level.
- Goldens serialize edge metadata; attaching typed drivers changes snapshots
  before behavior is ready.
- Each policy is validated by a different test family (bit precision, signedness,
  evidence, struct, graph baseline), so one global switch produces 50–100 mixed
  failures.
- The implementer cannot tell “intended policy difference” from “bug” without a
  policy diff.

## 4. Fundamental options

### Option 1 (recommended): shadow graph + policy table

Build both graphs for every fixture, never switch the public graph first:

```text
old graph  ─┐
            ├─> layout_diff -> policy classification -> report
new graph  ─┘
```

Then make policy explicit as data:

```python
class BitLayoutPolicy:
    direct_port_copy: "coarse" | "bit"
    width_change: "signed_extend" | "zero_extend" | "coarse"
    explicit_slice: "bit"
    load_side_expression: "same_index" | "coarse"
    concat: "coarse" | "segment"
    struct_member: "bridge" | "coarse"
```

`BitLayoutPass` consumes the policy, not hardcoded branches. Enable one policy
row at a time only after shadow diff is zero for that row.

Pros: no 50–100 failure cliff; every difference labeled; tests become policy
contracts. Cons: shadow build doubles test time temporarily.

### Option 2: big-bang replacement

Replace old bit expansion and refresh all goldens/tests at once.

Pros: single migration boundary. Cons: high risk; “expected” vs “regression”
becomes review-only; not acceptable under current discipline.

### Option 3: compatibility projector

Keep old projection forever and route only names through resolver.

Rejected: two semantics owners, violates AGENTS rule 16.

## 5. Historical plan (superseded 2026-12-11)

> The shadow-graph + policy-table sequence below is **history only**. It was
> superseded by the typed-endpoint architecture because it institutionalized
> the stringly-typed graph defect rather than fixing it. Do not implement this
> sequence. Current plan:
> [GRAPH_ENDPOINT_ARCHITECTURE.md](GRAPH_ENDPOINT_ARCHITECTURE.md) /
> [P213_1_ENDPOINT_SCHEMA.md](P213_1_ENDPOINT_SCHEMA.md).

```text
Resolver
  -> ResolvedDriver (typed refs/select/width/signed/constants)
  -> BitLayoutPolicy (explicit table)
  -> BitLayoutPlan (segments)
  -> apply plan
```

Gate sequence:

```text
P213.1 shadow builder: old + typed graphs, no public switch
P213.2 layout_diff: classify exact/coarse/load/member/sign differences
P213.3 policy table + policy tests from the diff
P213.4 enable one policy row at a time; graph diff must be zero
P213.5 switch default, refresh goldens once, remove old bit inference
P213.6 independent review + full gate
```

## 6. Current state

```text
old graph: public, unchanged
typed contracts: RefMeta / ResolvedDriver / BitLayoutPass
default typed layout: off
full gate: owned by docs/INDEX.md (green at P212.4b)
```

This document is the decision record of the rejected policy-table route.
Do not continue global default switching or implement P212.4c; use the typed
endpoint plan instead.

