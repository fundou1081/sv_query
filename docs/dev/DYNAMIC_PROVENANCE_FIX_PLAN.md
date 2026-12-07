# Dynamic provenance fix plan (P208.2a/P208.2b)

Status: design recorded; no code change yet.
Inputs: `docs/validation/P208_2_DYNAMIC_DIAG_2026-12-07.md`,
GPGPU M corpus, pyslang v11 semantic AST.

## 1. What the semantic AST actually provides

Procedural loop:

```systemverilog
for (int i = 0; i < 4; i++) begin
  if (done_valid[i]) y = y + dcr_q[i];
end
```

```text
ForLoopStatement
  loopVars:
    VariableSymbol "i"
      hierarchicalPath = "top.i"
      lifetime         = VariableLifetime.Automatic
      type.bitWidth    = 32
  initializers / stopExpr / steps / body
```

`done_valid[i]`:

```text
ElementSelectExpression
  value:    NamedValueExpression done_valid  (PackedArrayType)
  selector: NamedValueExpression i           (symbol = VariableSymbol i)
  type.bitWidth = 1
  syntax = IdentifierSelectName "done_valid[i]"
```

`dcr_q[i]` has `FixedSizeUnpackedArrayType` on the base; `element.type.bitWidth`
is the element width (4 in the fixture).

Indexed part-select:

```text
RangeSelectExpression
  value: NamedValueExpression start_pc
  left:  BinaryExpression i * XLEN
  right: IntegerLiteral XLEN
  type.bitWidth = XLEN
```

Generate genvar:

```text
GenerateBlockArraySymbol "blk"
GenvarSymbol "g"
expression g resolves to SymbolKind.Parameter (elaboration-time constant)
```

So the semantic distinction is:

```text
procedural int i -> VariableSymbol, lifetime Automatic
genvar / elaboration constant -> ParameterSymbol
```

## 2. P208.2b — semantic loop-variable filter

### Design

- Walk the semantic root for `ForLoopStatement`.
- Collect `loopVar.hierarchicalPath` into `procedural_loop_vars`.
- In `marking.runtime_index`, subtract that exact set before deciding that a
  bracket contains a runtime value.
- Do **not** use `file == ""`, "no driver", or a name regex as the primary
  signal; those can skip real undriven signals.

Expected outcome on GPGPU:

```text
done_valid[i] / dcr_q[i] / start_pc[i*XLEN +:] no longer seed dynamic
done_now: dynamic -> false
dynamic nodes: 5013 -> smaller (probe with a heuristic gave 4880)
cta_done_count: still dynamic via real dcr_q[dcr_addr] control path
ev_bypass: still dynamic via real t_addr_q[leader] data path
```

### Remaining research (P208.2a)

1. Nested loops and multiple loopVars: confirm every `loopVars` entry has a
   usable `hierarchicalPath`.
2. Loop-carried external variable (`for (i = 0; ...)` without `int i`): check
   whether `loopVars` is empty or points at the outer variable; do not skip a
   real signal.
3. Functions/tasks/classes: confirm their loop variables are absent from the
   graph or safely skipped.
4. Generate/genvar: verify no ParameterSymbol/path lands in the skip set.
5. Instance/generate array paths: compare `hierarchicalPath` with graph node ids
   for nested scopes.
6. Measure dynamic-node delta and add a GPGPU assertion that a real
   `mem[rt_idx]` still marks dynamic.

### P208.2a result (2026-12-07)

Fixtures and GPGPU confirmed the exact-path approach:

```text
for (int i=0,j=0)   loopVars [i,j] with top.i/top.j paths
for (outer=...)      loopVars [] -> not skipped
function loop        top.f.k (usually not a graph node)
genvar               ParameterSymbol, not a loop var
GPGPU                424 loops / 337 vars / 18 graph-matched
temporary filter     dynamic 5013 -> 4864; u_dispatch.i/done_now static
                     cta_done_count/ev_bypass remain dynamic (real paths)
```

Decision: proceed to P208.2b. Do not broaden the filter to source-location
heuristics.

## 3. P208.2c — split data and control provenance

Current `mark_dynamic_provenance` merges:

```text
data edges DRIVER/CONNECTION
control edges CLOCK/RESET/BRANCH/CASE
condition references
```

into one `dynamic` set. That is why a counter whose **data** is static but whose
**update condition** depends on runtime config becomes `unknown`.

Proposed contract:

```text
dynamic_data     value itself depends on a runtime index -> precision unknown
dynamic_control  update/select condition depends on dynamic values
                 -> precision may stay bus; expose dynamic_control only
```

Expected:

```text
cta_done_count: dynamic_data=false, dynamic_control=true, precision=bus
ev_bypass:      dynamic_data=true, precision=unknown
done_now:       dynamic_data=false
```

This is a schema/semantic change:

- add optional `dynamic_control` to JSON/trace output;
- keep `dynamic_index` meaning data dynamic only;
- update `_registry`, capabilities/docs, claims, tests;
- decide whether control-only nodes still count as "unknown drivers" in
  verification;
- independent review is mandatory.

Open design questions (need answer before implementation):

1. Should a dynamic **condition** alone make `drivers` precision unknown? The
   proposed answer is no for value width, but yes as a separate control flag.
2. How should `verify claim` treat a control-dynamic path? Current claim
   semantics are about connectivity, not value determinism.
3. Does any existing consumer depend on `dynamic_index=true` for control-only
   nodes?
4. Can `dynamic_control` be optional without breaking the stable schema?

## 4. P208.2d — field-level struct precision (deferred)

`ev_bypass = acc && !cacheable(s_req)` currently inherits dynamic from the whole
`s_req` struct. A field-level provenance (`s_req.addr` vs `s_req.attr`) could
narrow this, but it is a larger precision feature and is not needed for
P208.2a/P208.2b. Keep as a follow-up only if users need `ev_bypass` bit-level
answers.

## 5. Sequence

```text
P208.2a AST coverage spike — DONE (no production change)
P208.2b semantic loop-var filter + tests + review — IMPLEMENTED, review pending
P208.2c data/control split + schema + tests — IMPLEMENTED, re-audit pending
P208.2d field-level struct (deferred)
P208.3    path/dataflow id-resolution hints (separate)
```
