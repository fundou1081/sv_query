# P208.2a — semantic loop-variable coverage spike

No production code change. Goal: verify that filtering
`ForLoopStatement.loopVars.hierarchicalPath` is precise before implementing
P208.2b.

## Fixtures

A synthetic fixture covered:

- `for (int i = 0, j = 0; ...)` (multiple loop vars)
- nested `for (int i...) for (int j...)`
- `for (outer = 0; ...)` with an external `int outer`
- loop inside an automatic function
- `generate for (genvar g...)`
- real runtime array index (`a[outer]`)
- loop index bit-select (`a[i]`)

## Semantic AST facts

```text
for (int i=0, j=0; ...)
  loopVars = [
    VariableSymbol i  hierarchicalPath=top.i  lifetime=Automatic type=32
    VariableSymbol j  hierarchicalPath=top.j  lifetime=Automatic type=32
  ]

for (outer=0; ...)          # no declaration
  loopVars = []             # nothing to skip; outer stays a real variable

function automatic int f(input int x);
  for (int k...) ...
  loopVars = [VariableSymbol k hierarchicalPath=top.f.k]
```

Generate:

```text
GenerateBlockArraySymbol "gen"
genvar expression g resolves to SymbolKind.Parameter
(not ForLoopStatement / not VariableSymbol)
```

Element/range selects:

```text
done_valid[i]:
  ElementSelectExpression
    value    NamedValueExpression done_valid (PackedArrayType)
    selector NamedValueExpression i (VariableSymbol)
    type.bitWidth=1

start_pc[i*XLEN +: XLEN]:
  RangeSelectExpression
    value NamedValueExpression start_pc
    left  BinaryExpression i*XLEN
    right IntegerLiteral XLEN
    type.bitWidth=XLEN
```

## GPGPU coverage

```text
ForLoopStatement:          424
loop vars:                 337
loop var paths in graph:    18
gpu_top.u_dispatch.i:      matched
```

## Temporary semantic filter result (not committed)

Filter: subtract exact `loop_var_paths` from `runtime_index` refs.

```text
dynamic nodes:      5013 -> 4864
u_dispatch.i:       dynamic -> false
u_dispatch.done_now: dynamic -> false
cta_done_count:     still dynamic (real dcr_addr control path)
ev_bypass:          still dynamic (real leader-indexed data path)
```

Real indexes preserved:

```text
dcr_q[dcr_addr - 12'h010]  still dynamic
top.a[outer]               still dynamic
top.a[i]                   not dynamic (loop var skipped)
```

## Verdict

The semantic loop-var skip is precise on both fixtures and GPGPU:

- no heuristic based on file/line/driver count;
- external loop-carried variables have `loopVars=[]` and are not skipped;
- genvar is a ParameterSymbol, not a loop var;
- function loop vars may not be graph nodes, so filtering is a no-op;
- only exact graph-node paths are affected (18 on GPGPU).

P208.2b is ready to implement. It does not clear `cta_done_count` or
`ev_bypass`; those need P208.2c data/control separation.
