# Root-cause fix: one canonical scoped-signal resolver

> Status: P211 design. This is the required root fix for the P210.4 class of
> bugs. It is not an incremental patch plan.

## 1. Why P210.4 was still a patch

P210.4 fixed the observed `prim_fifo_sync` path by adding:

- a new `scope_signal_name()` helper;
- `genvar_ctx` in two `assign_extractor` ternary calls;
- a condition-text context argument.

Independent review then found that the same wrong-answer mode still existed in:

- call-wrapped ternary branches;
- ternary condition text;
- `always_comb` / `always_ff` ternary branches;
- expression-tree branch metadata.

That is the signature of a missing shared abstraction, not four separate bugs.
The patch moved the failure to the next consumer instead of removing the class.

## 2. Root cause

Signal naming/scoping is reimplemented in at least six paths:

```text
src/sv_query/trace/core/extractors/_common.py
  get_signal()
  scope_signal_name()

src/sv_query/trace/core/semantic/_expr_helpers.py
  _scope_name()
  _expr_named_value() / _expr_call() / ternary helpers

src/sv_query/trace/core/extractor/driver_extractor.py
  RHS name post-processing

src/sv_query/trace/core/extractors/assign_extractor.py
  ternary all/condition/branch name extraction

src/sv_query/trace/core/extractors/always_extractor.py
  duplicate ternary all/condition/branch extraction

src/sv_query/trace/unified_tracer.py + expr_tree_builder.py
  syntax SignalRef labels with module prefix only
```

Each path chooses its own subset of:

```text
module prefix / generate-block path / genvar substitution /
call arguments / bit/range selector / condition text / branch arms
```

Any fix that touches one path leaves the others wrong. Golden refreshes can
make the suite green without making the class correct.

## 3. Canonical design

Introduce one resolver used by every extractor:

```python
@dataclass(frozen=True)
class ScopeContext:
    module_path: str                 # top.gen_loop[2]
    scope_path: str                  # gen_normal_fifo.gen_pass
    locals: Mapping[str, str]        # name -> declaring scope path
    genvars: Mapping[str, int | str] # i -> 0
    # hierarchy/instance paths stay separate from lexical scope

@dataclass(frozen=True)
class ResolvedExpr:
    refs: tuple[str, ...]            # scoped canonical signal ids
    condition: str                   # scoped condition text
    branches: tuple[BranchRef, ...]  # arm -> scoped refs + condition path

class ScopedSignalResolver:
    def resolve(self, expr, ctx: ScopeContext) -> ResolvedExpr: ...
```

Rules:

1. The resolver is the only place that converts a semantic AST reference into
   a node id or condition text.
2. Every reference carries its lexical scope. A name is qualified once, at
   resolution time; callers never prefix/suffix names.
3. Boolean/ternary/call/selector traversal lives in the resolver, not in
   `assign_extractor` and `always_extractor` copies.
4. The expression-tree builder consumes `ResolvedExpr.refs`; it does not
   rebuild SignalRef labels from raw syntax text.
5. Hierarchical instance references (`u_fifo_cnt.empty_o`) are not lexical
   block locals and must remain untouched.
6. Uninstantiated generate branches are filtered before resolution, not after
   node creation.

## 4. Contract test matrix

One parameterized suite must cover, for each form:

```text
plain identifier
packed bit/range select
unpacked array element / dynamic index
system call argument ($signed/$unsigned/$clog2)
user function call argument
ternary condition / true arm / false arm
nested ternary
generate if
generate for (per-iteration)
generate case
always_comb ternary
always_ff ternary with reset/clock
hierarchical instance reference
```

Assertions are on:

```text
no unscoped duplicate node
ref -> dst edge exists
condition text resolves to an existing node
BRANCH_* metadata exists for ternary
parent code fails the test (fix is a real regression test)
```

## 5. Migration order

```text
P211.1  Add ScopeContext/ResolvedExpr/SignalResolver + contract tests,
        no extractor rewiring; prove equivalence on fixtures.

P211.2  ScopeContext + canonical naming core + equivalence tests (done).

P211.3  ResolvedExpr AST traversal + contract comparison (no extractor changes).

P211.4  Migrate continuous assign and always extraction; delete per-call
        scope arguments from those extractors.

P211.5  Migrate expression tree branch metadata; make BRANCH_* use the same
        resolver; remove module-prefix-only SignalRef handling.

P211.6  Delete duplicate scope helpers/mappers; add a guard that fails on a
        second scope mapper; update gates/goldens once, with rationale.
```

No release may claim the scoping class fixed before P211.2 and P211.3 close.

## 6. Anti-patch rule

Prohibited for P0/P1 or semantic fixes:

```text
adding a prefix/suffix at a call site
passing ctx to only one visitor call
adding another scope_* helper beside the existing ones
refreshing a golden or adding a skip to absorb the wrong output
```

Required in the fix record:

```text
input -> wrong output -> shared mechanism -> why the class disappears
consumer/path list searched
contract test matrix rows covered
proof the test fails on the parent commit
```

A reviewer must reject a fix that only makes the reported fixture pass while a
sibling consumer still uses the old traversal.

## 7. Acceptance

```text
grep shows one scope-resolution implementation (plus the resolver tests)
all contract matrix rows pass
no unscoped duplicate nodes in generated graph fixtures
condition text resolves to a graph node
OP_TERNARY branch metadata is present
reviewer PASS on the root-cause artifact
```
