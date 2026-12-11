# P212 — typed edge/layout contract (root fix for assign projection)

> Status: design decision. Supersedes the A/B framing for P211.4d.

## Why A and B are both wrong

A. **Full projector that copies old edge construction**
- reproduces the legacy node-shape contract;
- keeps bit/signedness decisions in the extractor;
- forces the new resolver to imitate implementation details;
- not a root fix.

B. **Compatibility projector**
- keeps old bit/constant/source projection as the real owner;
- only routes names through the resolver;
- permanently leaves two semantics owners;
- violates AGENTS rule 16 (no compatibility patch).

Both preserve the actual root defect: **bit layout is inferred late, from
strings and node shape, instead of being carried as semantic data**.

## Root cause

`graph/core/builder/passes/bit_expansion.py` infers:

```text
direct copy   from edge.expression string equality
slice range   from node-id regex
constant bits from literal text
signedness    from late node metadata
```

The new resolver already knows the semantic expression, but that knowledge is
discarded before the bit pass. Different extractors create different node
shapes, and the bit pass depends on those shapes. Any replacement of the
extractor therefore changes bit expansion indirectly.

## C. Typed edge + layout contract

### 1. Resolver returns typed references

Extend `RefMeta` with semantic layout:

```text
id              canonical node id
base_id         array/signal base
select          None | BitSelect(bit) | RangeSelect(msb, lsb)
width           declared width or None
signed          True | False | None
array_element   bool
dynamic         bool
```

### 2. Edge projection emits `ResolvedDriver`

Every DRIVER edge carries a typed driver descriptor:

```text
src_ref, dst_ref
direct_copy: bool
segments: tuple[LayoutSegment]   # bit/range/concat/replication
constant: ConstantLiteral | None
condition: display text
source_text
```

No bit pass string matching; no node-shape inference.

### 3. `BitLayoutPass` consumes `ResolvedDriver`

```text
direct copy      -> bit k -> bit k, sign/zero extend by declared signedness
slice             -> offset from select
concat            -> segment concatenation layout
replication       -> repeated segment layout
constant          -> literal bits at declared width
```

It owns bit-node creation, orientation and sign extension. Extractors never
create bit nodes.

### 4. Delete legacy inference

After migration:

```text
remove _direct_expr / unary-slice string checks in bit_expansion.py
remove old assign bit/source helpers
remove per-extractor node-shape assumptions
```

## Migration

```text
P212.1  RefMeta semantic layout (width/signed/select/array/dynamic)
P212.2  ResolvedDriver + TraceEdge metadata + serialization
P212.3  BitLayoutPass: direct copy / slice / constant / concat / replication
P212.4  wire assign + always through ResolvedDriver; delete old builders
P212.5  full gate, one-time golden refresh, independent review
```

## Acceptance

```text
signedness extension tests pass from typed layout, not node shape
bit precision / p7 / p8 pass
generate-for x[i-1] / parameter selectors pass
constant/replication/concat edges pass
no expression-string equality in bit expansion
one bit-layout implementation
```

## Consequence

P211.4d is superseded, not completed. The resolver contracts from P211.1–P211.4c
remain useful; P211.4d wiring waits for P212.2/P212.3.
