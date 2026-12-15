# P215.4a — query provenance root fix

Date: 2026-12-14. Base: `39d6fbf6` (P215.3.2c). Scope: the query-layer residuals
P2-1/P2-2 found by the P215.3.2c independent review, plus query failures found
while verifying them on multi-instance generate, nonzero-LSB constants,
same-root overlaps and packed struct members. No graph producer, cache schema
or golden changed.

Status: implementation, tests and independent review complete. Re-review v2
verdict: **READY WITH CAVEATS — P0=0, P1=0, P2=6**; the P2-2 regression found
in that review was fixed in a small delta and re-checked: addendum verdict
**READY**, new P0=0, P1=0, P2=0; P2-2 closed/verified, 5 P2 residuals remain
narrowed and registered for P215.4b / P215.3.2d/e / P215.4 (see "Review and P2
dispositions").

## Problems fixed

Scalar extension (`b = a`, unsigned/signed):

| query | before P215.4a | after P215.4a |
|---|---|---|
| `top.b[0]` | `[top.a]`, exact | `[top.a]`, exact |
| `top.b[4]` unsigned | `[1'b0, top.a]`, `multi=true`, conflict `possible` | `[1'b0]`, `dc=1`, `multi=false`, conflict `none` |
| `top.b[4]` signed | `[1'b0, top.a]` (or coarse) | `[top.a]`, signed fill, `dc=1`, conflict `none` |
| `top.b` whole | `[top.a]` (scalar target whole was clean) | `[top.a]` |

Whole-bus nonzero-LSB copy (`d = c`, `[15:8] = [3:0]`):

| query | before P215.4a | after P215.4a |
|---|---|---|
| `top.d[8]` | `[1'b0, top.c[0]]`, conflict `possible` | `[top.c[0]]`, `dc=1`, conflict `none` |
| `top.d[12]` | `[1'b0]`, `dc=2`, `multi=true` | `[1'b0]`, `dc=1`, `multi=false` |
| `top.d[12]` ← `top.c[4]` / `top.f[0]` ← `top.e[8]` (equal width, nonzero LSB target / source) | coarse parent + bit composite | exact `top.c[4]` / exact `top.e[8]` |

Scalar target whole query (`assign b = a` where `b` is 1 bit):

- `top.b` was `[top.a, top.a[0]]` (`pre=2`, conflict `possible`);
- now `[top.a]` (`pre=1`, `dc=1`, conflict `none`).

Multi-instance generate (`for (genvar i = 0; i < 5; i++) begin : h ... assign b = a;`):

| query | before P215.4a | after P215.4a |
|---|---|---|
| `top.g.h[1].b[0]` | `[top.g.h[1].a[0], top.g.h[1].a[1]]` (bogus genvar `src_info`), conflict `possible`, claim `a[1]` verified | `[top.g.h[1].a[0]]`, exact, conflict `none`, claim `a[1]` contradicted |
| `top.g.h[4].b[0]` | coarse parent `top.g.h[4].a` | `[top.g.h[4].a[0]]`, exact |
| `top.g.h[1].b[4]` unsigned / signed | coarse or wrong sibling | `[1'b0]` / `[top.g.h[1].a[3]]` |

Generate siblings (`if (1) begin : g for (...) begin : h ... assign bu = u; assign bs = s;`):

- `top.g.h[0].bs[4]` was `[top.g.h[0].s[3], top.g.h[0].u[3]]` (sibling leak through
  the generate-scope aggregate);
- now `[top.g.h[0].s[3]]`, `exact`, `dc=1`, conflict `none`;
- `top.g.h[1].bu[1]` now `[top.g.h[1].u[1]]` only; no sibling and no cross-instance
  drivers.

Same-root overlaps:

| RTL | query | before P215.4a | after P215.4a |
|---|---|---|---|
| `assign w = a[3:0]; assign w[0] = a[0];` | `top.w[0]` | `[top.a[0], top.a[0]]`, `dc=2`, conflict `possible` | `[top.a[0]]`, `dc=1`, conflict `none` |
| `assign w = a[3:0]; assign w[0] = a[1];` | `top.w[0]` | `[top.a[1]]` only (lost real conflict) | `[top.a[0], top.a[1]]`, `dc=2`, conflict `possible`; claims `a[0]` and `a[1]` verified, `a[2]` contradicted |
| `assign w = a; assign w[3] = a[4];` | `top.w` whole | `[top.a, top.a[3]]`, conflict `possible`, claim `a[3]` verified | same (`[top.a, top.a[3]]`, conflict `possible`, claim `a[3]` verified; `top.w[3]` keeps both `a[3]`/`a[4]`) |

Nonzero-LSB constants / concatenation (`logic [15:8] d = 8'hAB; e = 4'hF; h = {c, 4'hA};`):

- `top.d[8..15]` and `top.e[8..15]` driver IDs/values match the Verilator oracle
  (`d8=1 d9=1 d10=0 d11=1 d12=0 d15=1`; `e8..11=1`, `e12..15=0`);
- `top.h[8]` = `1'b0`, `top.h[11]` = `1'b1`; signal segment `top.h[12]` remains
  coarse `[top.c]` (residual below);
- resolution is `bit_base_fallback` and `verify claim` returns `unknown` for
  these synthesized literal targets (P2-1, not claimed exact).

Other fixes retained: zero-fill metadata (`z8[4]`: `[1'b0]`, `dc=1`), signed
fills, mixed signedness, scalar target truncation, generate-for fill bits
(`top.g.h[0].b[4]` → `[1'b0]`), mixed bus+bit conflict at a bit query
(`top.y[12]` → `[top.a[4], top.c]`, `dc=2`, `multi=true`, conflict `possible`)
and overlapping slices (`top.y[0]` → `[top.a[0], top.b[0]]`).

## Root causes and shared fixes

1. **One endpoint-keyed source layout resolver.** Source indices for bit
   mapping, fill coverage and `driver_stats` all use the same helpers in
   `expr_bit_mapping`: `src_end` (`RangeRef` / `BitRef`) when present, otherwise
   the source node's declared layout, and for non-whole bridge/port bit nodes
   without `parent_bit_start` the selected source range
   (`SignalSource.bit_start/bit_end`). Whole-bus nodes ignore legacy `src_info`
   because generate metadata can hold an unrelated genvar index. This removes
   the bogus genvar mapping and bit-0 collapse on bridge nodes while keeping
   nonzero-LSB whole sources exact.
2. **Destination offsets are LSB-relative.** Whole-bus destinations use
   `physical_to_lsb_offset`; bit/slice nodes use their declared selection, and
   constant/literal targets map against the destination's declared LSB.
3. **Scalar fill follows signedness.** A 1-bit source maps only to offset 0;
   higher offsets are the source's declared sign bit (signed) or `1'b0`
   (unsigned). Known-empty mappings (`[]`) no longer fall back to the parent
   bus.
4. **`driver_stats` counts only sources that cover the bit.** It asks the shared
   copy coverage resolver; slice aggregates deduplicate their bit children even
   when `parent_bit_start` is missing (physical index from metadata or id
   suffix), and `array_element` nodes are excluded. Real conflicts remain
   reported at bit queries; whole-bus/chain caveats are enumerated below.
5. **Generate-scope lifting goes to the declared parent bus.** Leaf/bit nodes
   lift only through their semantic parent (`_parent_bus_target`), not through
   arbitrary `BIT_SELECT` successors such as an enclosing generate scope (which
   aggregates unrelated siblings). Packed struct members **without** a
   `BIT_SELECT` relation to the parent do not lift (unequal-partition, widening
   and whole-struct-concat non-lift tests); read-member concat remains P2-4.
6. **Assignment IR requires its own provenance.** An edge may inherit an
   assignment `expr_id` from the target while carrying no source/expression/
   endpoint of its own (a bit-expanded edge from another assignment). The IR
   path now rejects edges without own provenance, so a same-root aggregate
   assignment cannot replace the explicit bit assignment's source; both
   conflicting drivers are reported.
7. **Child dedup is scoped to single-bit targets.** A scalar/bit target can see
   both a whole-bus parent driver and its bit child as the same provenance path
   (scalar projection); multi-bit whole-bus targets keep child drivers because
   they may be explicit bit overrides (`w = a; w[3] = a[4]`) and carry a real
   conflict. This preserves the P2-2 whole-bus override signal and its
   transitive claim.

## Review and P2 dispositions

Independent re-review v2: **READY WITH CAVEATS**, P0=0, P1=0, P2=6; delta
addendum: **READY**, new P0=0, P1=0, P2=0 (both reports archived verbatim under
`docs/validation/reviews/`). Disposition:

| P2 | Finding | Disposition |
|---|---|---|
| P2-1 | Nonzero-LSB literal targets: IDs exact, but resolution `bit_base_fallback` and `verify claim` `unknown`; doc overstated "exact" | Doc narrowed; residual guard test added. **Direct literal targets closed by P215.3.2d** (exact/verified, C-243); concatenation literal targets (`top.h[8]/[11]`) remain fallback/unknown for P215.4b |
| P2-2 | Whole-bus same-root override hidden by root dedup; transitive claim flipped verified→contradicted | **Fixed in delta**: dedup scoped to single-bit targets; `top.w` keeps `[top.a, top.a[3]]`, conflict `possible`, claim `a[3]` transitive verified; regression test added |
| P2-3 | New `conflict=possible` noise for bit queries through a constant-driven bus (`m=4'hA; x=m`) | Driver IDs/values correct; heuristic chain conflict noise narrowed and registered (residual guard test); chain-fact dedup tracked for P215.4b |
| P2-4 | Packed-struct read member over whole concat still lifts to parent (`p.b` → `[top.x]`, transitive claim verified; Verilator `yb=00`); pre-existing, claim wording too broad | Claim narrowed to members without `BIT_SELECT`; residual guard test added; false verify registered for P215.3.2e/P215.4b (typed struct/concat layout) |
| P2-5 | Bridge/hierarchy chain duplicates, `dc=0`, false `possible`; residual family enumeration not exhaustive | Registered as pre-existing P215.4 residuals (below); no wrong new IDs |
| P2-6 | Test gaps: literal claim/resolution, whole-bus override, read-member concat, bit-chain conflict, bridge metadata | Added whole-bus override, literal claim/resolution, read-member struct, bit-chain conflict guards (25 tests total); bridge chain IDs remain covered by A2 regression tests |

## Scope and residuals

- P215.4a is the query provenance root fix, not the full P215.4 typed-first
  query. Legacy fallback paths and typed BUS bit-edge provenance
  (`missing_driver` on synthesized bits) remain P215.4.
- Whole-BUS wire/constant-chain provenance is unchanged: for `wire_ext`
  (`assign a = 4'b1010; assign b = a;`), whole `top.b` still returns
  `[4'b1010, top.a]` with `driver_count=1`, conflict `possible` — same as
  `39d6fbf6`, outside the fixed bit-query scope.
- Legacy explicit-slice extension (`assign b = a[3:0]`) remains legacy:
  `top.b[4]` still returns `[]` with `precision=unknown`; it does not become a
  typed fill policy (P215.3.2e/P215.4).
- Missing source bit nodes still fall back to the coarse source bus: for
  `assign h = {c, 4'hA}` with `c` 4 bits, `top.h[12]` / `top.h[15]` return
  `[top.c]` (`precision=bus`). Literal driver IDs are exact; exact signal-segment
  mapping requires source bit nodes (P215.4 typed-first).
- Literal-target resolution/claim: direct literal targets (`top.d[11]`,
  `top.e[8]`) were closed by P215.3.2d: they now return the correct ID with
  `resolution=exact`, `driver_count=1`, conflict `none`, and `verify claim`
  `verified` (C-243). Concatenation literal targets (`top.h[8]`, `top.h[11]`)
  still return the right literal ID with `resolution=bit_base_fallback` and
  `verify claim` `unknown`, because the signal-segment bit node is absent
  (P2-1 narrowed to P215.4b).
- Packed-struct read member over a whole-concat parent: `assign p = {x, 8'h00};
  assign ya = p.a; assign yb = p.b;` still returns `[top.x]` for **both** members
  and can falsely verify `p.b ← top.x` transitively; unread members stay `[]`.
  This is pre-existing (identical at `39d6fbf6`) and is P2-4, not fixed by this
  query-layer patch; needs typed concat/struct layout (P215.3.2e/P215.4b).
- Bit-chain conflict metadata: `m = 4'hA; x = m;` yields `top.x[0]` drivers
  `[1'b0, top.m[0]]` with `dc=1`, `multi=false`, conflict `possible`; IDs/values
  are correct, but the heuristic counts a chain's intermediate and constant
  facts as conflict (P2-3; P215.4b).
- Pre-existing boundary notes (identical at HEAD/v2/delta; P215.4b): slice
  override on a whole bus (`u = a; u[1:0] = a[7:6]`) still hides the override in
  whole `top.u` (`[top.a]`/none) while `top.u[0]` reports `[a0, a6]`/possible;
  a single-bit target with same-root bit override (`b = a; b = a[1]`) is still
  deduped to `[top.a]`/none at whole `top.b` while `top.b[0]` reports
  `[a0, a1]`/possible. This is the deliberate single-bit-target dedup boundary,
  registered for P215.4b.
- Bridge/hierarchy chains (`slice_bridge`) can still return duplicate chain
  drivers with `dc=0` / conflict `possible`; A2 tests assert bit-index inclusion,
  not clean metadata (P2-5; P215.4).
- Nonzero-LSB expression/generate-slice/always_ff queries remain coarse/unknown
  as at HEAD; the residual list above is representative, not exhaustive.
- Four `"["` checks remain in the fanout mapping path (`_expr_dst_bits` and its
  same-index/concat helper); whole-bus detection for source mapping is semantic.
- Cache stays `5.9` / graph semantics `66`; golden fingerprint stays
  `77e74ff548ed` — no graph/cache shape change.

## Evidence

```text
test_p215_4a_query_provenance.py   25 tests
  scalar unsigned/signed fill, scalar target dedup
  nonzero-LSB target/source, equal width both directions
  zero-fill metadata, mixed signedness, nonzero-LSB signed fill
  real conflict preserved, slice aggregate dedup + real conflict
  generate-for fill, expression parent conservative, verify claims
  multi-instance generate mapping + claims, generate signed fill / no sibling leak
  same-root overlap dedup + real-conflict retention
  whole-bus same-root override + transitive claim restored
  nonzero-LSB constant / concat literal fill
  literal-target resolution/claim residual guard
  read-member struct concat residual guard
  bit-chain conflict metadata residual guard
  known residuals (whole-BUS chain, explicit-slice fill, concat signal segment)
tests previously failing under this worktree and now green
  test_accuracy_a1_a2.py::TestA2BitBridge (2), TestA2SliceBridge (1)
  test_p200_03_struct_layout.py (3)
non-tautology (25 tests on clean HEAD: 20 failed / 5 passed)
  passing tests are intentional regression/residual guards (signed fill,
  conservative expression, known residuals, whole-bus override, read-member
  struct concat); whole-bus override guard fails on the pre-P2-2 tree
  (24 passed / 1 failed) and passes frozen/HEAD; literal and bit-chain guards
  fail HEAD as intended
reviewer P2-1/P2-2 fixtures           scalar/nonzero-LSB/zero-fill cases
  (branch_ext, wire_ext, mixed, lsb, lsb_eq, cov_zero, exotic4) rerun clean
                                     for the cited bit queries
reviewer-4a fixtures                  gen2_unsigned, gen5, generate_gen,
  agg_min, agg_overlap, overlap, nz_const, slice_bridge rerun with expected
  IDs/precision (known conflict-metadata residual); Verilator 5.048 oracle for
  gen2, nz_const, struct_c8
full gate (P215.4a frozen)          4023 total / 0 failed / 126 deselected /
                                     35 subtests in 616.46s; exit 0
                                     log /tmp/gate_p215_4a_v4.log
                                     sha256 0bc492cdf30dc0ba2b274e33c95e3e4f
                                     659251277a3bf017f91302376fc6173f
semantic string scanner              2769 findings / 10 allowed / 0 new;
                                     six `"["` whole-bus checks replaced by
                                     semantic endpoint/layout detection
mypy / schema / docs / plan / CRAP   PASS (docs counts 4023; line budget 2691;
                                     no new >10 CC)
cache / golden                       unchanged 5.9 / 66; 77e74ff548ed
```

Historical note: the evidence block above records the P215.4a frozen tree
(cache 5.9 / graph semantics 66, gate 4023). P215.3.2d subsequently added the
class-3 literal/replication typed producer (cache 5.12 / graph semantics 69;
gate 4058 after the seventh-review corrections; the 5.11/68 class-3 identity
shape and rejected initial 5.10/67 shape are invalidated) and closed the direct
literal-target part of P2-1. Its fourth-review corrections materialize
constant/mixed/nested/always/bit-target ternary branches, retain `$unsigned`
slice dependencies, centralize direct-candidate enumeration across depth-1 and
recursive traversal, fail closed on unknown element coverage, and make scalar
projection assignment-identity aware. The fifth review found that a
materialized constant arm could suppress a sibling mixed signal arm; the
resolver is now branch-condition/path aware, `$signed`/`$unsigned` cast slices
are covered, whole-target ternaries keep their legacy graph shape, and
pre-existing single-bit range metadata goes through one idempotent fill helper.
The sixth re-audit returned READY WITH CAVEATS (P0=0/P1=0, R-19): always-block
condition attribution was lost for conversions/casts, element/bit selects and
nested arms. Continuous and always extraction now share one semantic
ternary-arm traversal, so those arms retain conditions/chains. The seventh
re-audit then found cast-wrapped conditionals (R-20 P1): shared normalization
now descends `$signed`/`$unsigned` around whole conditionals and nested arms
for both extractors, and branch-leaf traversal excludes those condition
signals. The eighth independent re-audit returned READY WITH CAVEATS
(P0=0/P1=0/P2=0 open; R-20 closed) and allowed C-243 to leave `scoped`;
C-243 is now `verified`. The document's P2-3/P2-5/P2-6 and concatenation/struct residuals
remain P215.4b/P215.4.

Independent review artifacts (archived verbatim):
- v2 frozen target report: `docs/validation/reviews/2026-12-14_p215_4a_review_v2.md`
  (sha256 `06cbe49d6838158609a4918ff51245929e8a85964571bf8ca8064c4ba33a31f1`);
  verdict READY WITH CAVEATS, P0=0/P1=0/P2=6.
- P2-2 delta addendum: `docs/validation/reviews/2026-12-15_p215_4a_review_v2_addendum.md`
  (sha256 `f844b93560e7e885ea6e8ffd8dd321e6c9ba3fa3ffcd949fbe63f8b1d8ee42b8`);
  verdict READY, new P0=0/P1=0/P2=0; P2-2 closed/verified, 5 P2 residuals tracked.
