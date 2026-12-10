# P211.4 assign-extractor migration attempt

Date: 2026-12-09. HEAD after revert: `7d00d4f1` (P211.3).

## What was attempted

Wired `assign_extractor._handle_normal_assign` to
`ScopeContext` + `resolve_expr()` (semantic AST), replacing the old
`_resolve_rhs_signals`/ternary branch/condition traversal for continuous
assigns. The resolver already produced scoped refs, condition text, and
flattened branch leaves.

## Result

Full gate:

```text
96 failed / 3692 passed / 126 deferred / 3 xfailed
```

Representative failures:

```text
trace conditions         expected relative condition text, got full node ids
signal_source            structured source metadata missing
system-function/replication/interface tests
graph baselines          generate_forms / mux branch edges
controlflow / dynamic-index tests
```

The migration was reverted. No broken code was committed.

## Root cause of the attempt failure

The resolver is not yet behavior-equivalent to the old visitor across all
expression forms. Two separate contracts were conflated:

```text
public edge condition text
  currently relative/display form: "c", "c0 && c1"

canonical resolution
  needs full node ids: "m.c", "m.c0 && m.c1"
```

The resolver returned one text for both, so every consumer that displays or
asserts condition text changed at once. It also lacked old behavior for:

```text
constant/parameter RHS
replication / concatenation nuances
signal source metadata (source_op / operands)
function/system-call edge shape
interface/member references
```

Wiring the extractor before fixing these would be another patch: it would
force updates to 96 tests without proving the semantic class.

## P211.4a parity layer (2026-12-09)

`ResolvedExpr` now separates:

```text
refs             canonical full ids
condition        public scope-relative text
condition_refs   full ids used by the condition
leaves           arm refs (full) + display conditions
source           SourceInfo(op, operands)
```

`test_p211_scope_resolver.py` expanded to 13 tests, including:

```text
m_ternary  condition "c", condition_refs ("m_ternary.c",), leaves c/!(c)
m_binary   source.op "&", operands full ids
refs parity for plain/packed/syscall/ternary/nested/gen_if/gen_case/hier
```

This is the contract needed before re-wiring assign extraction. It does not
yet prove full-source parity for replication/interface/function edge shapes;
P211.4b must add those rows.

Full gate after the parity layer: see `docs/INDEX` current baseline.

## Next (P211.4a, required before re-wiring)

Add a parity layer to the resolver:

```text
ResolvedExpr.refs          canonical full ids
ResolvedExpr.condition     public/display text (scope-relative)
ResolvedExpr.condition_refs canonical condition refs
ResolvedExpr.leaves        full-id arm refs + display conditions
ResolvedExpr.source        source metadata descriptor
```

Then add a parity matrix against the old visitor for:

```text
named / bit / range / concatenation / replication / cast /
system call / user call / parameter / constant / ternary / nested ternary
```

Only after the parity matrix passes may P211.4b wire assign extraction.
P211.4c repeats for always extraction.

## Evidence

The full-gate failure list is in `/tmp/p2114a_gate.log` (session-local).
The design rule forbids keeping a green-looking slice while the class is
broken; the attempt was reverted and recorded instead.

## P211.4b second attempt (2026-12-10)

After the parity layer, assign extraction was wired again with display
conditions, full refs, leaves and `store_expr_tree` restored.

Full gate result:

```text
39 failed / 3751 passed / 126 deferred / 3 xfailed
```

Improvement from 96 to 39, but still not shippable. Remaining classes:

```text
dynamic-index precision/provenance
runtime system-call edges ($random/$urandom/$time)
interface/modport member references
parameter/constant branch edges
generate-for RHS expectations (old base vs per-entry)
condition-chain/taint P208 cases
scanner baseline
```

The wiring was reverted again. HEAD stays `5f392775` (P211.4a).

This confirms the required next parity rows before re-wiring:

```text
runtime call node shape
dynamic select node metadata (width/extra)
interface/member path
parameter/constant arm
generate-for expression expectation (source text vs per-entry refs)
```

The resolver should expose these as explicit metadata; extractors must not
reconstruct them locally.

## P211.4b parity metadata (2026-12-10)

The resolver now also exposes:

```text
RefMeta(id, dynamic, width)   dynamic select flag
constants                     literal/parameter/constant arm text
runtime_call                  $random/$urandom/$urandom_range/$time
source_text                   original syntax text (keeps genvar "i")
```

New tests cover runtime calls, dynamic ref metadata, parameter constants and
generate-for source-text vs per-entry refs. This closes the metadata gaps that
caused the 39-failure wiring attempt. Extractor wiring is still not committed;
the next step is the actual P211.4b re-wire plus full gate.

## P211.4b wiring after metadata (2026-12-10)

The metadata layer is committed (`cc3c1285`), but the actual assign wiring
attempt still exposes a graph-semantics coupling:

```text
old graph:  mem --(expr "mem[i]")--> y
new refs:   mem[i] --(expr "mem[i]")--> y
```

Marking/query propagation currently infers dynamic provenance from the
**parent array edge**. With the element as edge source, `top.mem` fanout and
`top.y` fanin can lose `dynamic_index=true`, producing `bus`/`bit` instead of
`unknown`.

Required before re-wiring:

```text
1. propagate RefMeta.dynamic to the parent array node or
2. make marking/query treat a dynamic element edge as tainting its base, and
3. update dynamic-provenance tests/goldens once, not per extractor.
```

The wiring was reverted; no extractor change is committed. This is a graph
semantics task, not another assign-extractor patch.

## Dynamic-provenance contract (2026-12-10)

Marking now treats a dynamic element edge as tainting both the element and
its base array:

```text
mem[i] --DRIVER--> y
  => mem[i] dynamic
  => mem dynamic
  => y dynamic
```

`has_dynamic_index()` also checks neighbor nodes, not only edge expressions.
Contract test: `test_p211_dynamic_contract.py` (2 passed).

This is the graph-semantics prerequisite for re-wiring assign extraction; the
previous wiring attempts failed here (precision bus/bit instead of unknown).

## P211.4c wiring after dynamic contract (2026-12-10)

With the dynamic-taint contract in place, assign extraction was wired again.
Focused results still failed before full gate:

```text
13 failed / 60 passed / 3 xfailed
```

Key remaining issue:

```text
old:  top.mem --(expr "mem[i]")--> top.y     fanout top.mem => [top.y]
new:  top.mem --BIT_SELECT--> top.mem[i] --DRIVER--> top.y
      fanout top.mem at depth 1 => []
```

The public `fanout top.mem` contract currently relies on the direct
array-to-load edge; the resolved element edge inserts a node and changes
depth/load semantics. P208 condition precision also remained `bit` for a
dynamic-condition fanin.

Required before the next wiring:

```text
- define whether a dynamic element is transparent for fanout/path queries,
  or emit an explicit compatibility view;
- propagate dynamic-condition taint through the element edge;
- update the affected P208 expectations once.
```

The assign wiring was reverted again; no extractor change is committed.

## P211.4c element-edge query contract (2026-12-10)

`trace_fanout(base)` now follows a dynamic element child when the base has no
direct data loads:

```text
top.mem --BIT_SELECT--> top.mem[i] --DRIVER--> top.y
fanout top.mem depth=1 => [top.y]
```

Contract test: `test_dynamic_element_fanout_is_transparent` (3 dynamic-contract
tests pass). Full gate after this change: 3795 passed / 4 xfailed.

This preserves the public array fanout depth contract without reintroducing the
old base->load graph edge, so the root element representation can stay.

## P211.4d final re-wire attempt (2026-12-10)

After nested-select and constant-selector resolver fixes, assign extraction was
wired again. Full gate:

```text
63 failed / 3733 passed / 126 deferred / 3 xfailed
```

Remaining failures are no longer dynamic-scope failures; they are the other
half of assign extraction semantics:

```text
bit-precision edge mapping and multi-driver merge
constant/replication/concat source edges
interface/member and cross-module evidence
continuous-assign source location / profile metadata
```

The wiring was reverted. HEAD is `b9ce277d`; no assign extractor change is
committed.

Conclusion: `_handle_normal_assign` cannot be replaced in isolation. P211.4d
must migrate the complete continuous-assign edge contract (bit mapping,
constants, concat/replication, source/evidence metadata) or explicitly keep a
compatibility layer while the resolver gains those fields.

## P211.4d contract matrix rows (2026-12-10)

Added resolver contract rows before re-wiring:

```text
m_bit     a[7:4]        refs full id, dynamic=false
m_concat  {a,b}         refs both operands
m_repl    {3{a}}        refs a
m_const   4'b1010       refs empty, constants contains literal
```

`test_p211_scope_resolver.py`: 17 tests pass.

Full gate: 3796 passed / 4 xfailed.

These rows cover the bit/constant/concat/replication classes that caused the
63-failure wiring attempt; source/evidence and interface/member rows are still
required before the next full extractor wiring.

## Interface/member resolver probe (2026-12-11)

A minimal interface fixture:

```systemverilog
interface bus_if; logic [7:0] data; modport sink(input data); endinterface
module m_if(bus_if.sink bus, output logic [7:0] y);
  assign y = bus.data;
endmodule
```

resolves to:

```text
refs = ()
source_text = "bus.data"
```

The semantic AST node is `ExpressionKind.HierarchicalValue` with a
`ModportPortSymbol` (`data`, hierarchicalPath `bus_if.sink.data`), but the
resolver has no module/interface-port context to map it to the instance path
`m_if.bus.data`.

Required before interface/member contract can pass:

```text
ScopeContext carries the module/interface port map
HierarchicalValue(ModportPort) -> <module>.<interface_port>.<member>
```

No fixture/code was committed; the probe was reverted.

## Interface/member contract resolved (2026-12-11)

`ScopeContext` now carries the module object and resolves
`HierarchicalValue(ModportPort)` through the module interface-port map:

```text
bus.data -> m_if.bus.data
```

Contract test passes. Full gate: 3797 passed / 4 xfailed.

## P211.4d interface re-wire (2026-12-11)

After interface/member resolution landed, assign extraction was wired again.
Full gate:

```text
54 failed / 3744 passed / 126 deferred / 3 xfailed
```

The failure set is still dominated by continuous-assign edge projection:

```text
bit-precision slice/multi-driver mapping
constant source edges
evidence/profile source metadata
cross-module/interface edge shape
```

Reverted. Resolver now covers nested select, constant selector, interface
member and replication/concat refs; the remaining gap is the assign edge
projection layer, not name resolution.

## P211.4d edge projector attempt (2026-12-11)

The inline projector was refined with:

```text
array-element vs packed-bit node shape
constant-arm edges per BranchRef
full-ref source + bit_slice
runtime-call edge
```

Focused bit-precision/evidence tests passed (76/76), and full gate improved from
54 to 22 failures. Remaining classes:

```text
signedness extension bit mapping
generate-for parameter-index expression (x[i-1])
parameter-filter constant node/edge
descending slice destination dependencies
nested generate RHS index
scanner/fingerprint baselines
```

Reverted; no assign extractor change committed. The remaining work is the bit
mapping/parameter constant layer, not scope names.
