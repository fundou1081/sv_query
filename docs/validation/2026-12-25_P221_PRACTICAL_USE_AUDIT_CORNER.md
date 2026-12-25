# Audit 2 — semantic corner cases (read-only), main `adf49e31`

Worker: independent audit 2. No repo edits, no commit. Fixtures/evidence:
`/tmp/svq_audit3_shared/w2/` (fixtures in `.../w2/fx/`, evidence `.../w2/evidence.txt`).
Tools: sv_query (`python3 run_cli.py`), Verilator 5.048 (lint/width oracle; native
C++ sim unavailable — missing libstdc++ headers, so value oracle is RTL semantics
plus Verilator WIDTHEXPAND diagnostics).

## Verdict

P0 = 1, P1 = 3, P2 = 4. The recent hardening made the *no-depth / depth>=2*
path sound (unsupported shapes return explicit `unsupported_expression_mapping`),
but three surfaces still turn an unsupported bit projection into a **definite**
answer. All findings below are new relative to the documented P218/P219 scope,
or violate a documented soundness pin (`KNOWN_LIMITATIONS.md:317-333`).

---

## P0-1 — `verify claim` says `contradicted` for a true direct bit relation

Shape: replication as a concat child (`{{4{a[3]}}, a}`), documented as
unsupported ("RepeatRef … 位查询保持 explicit unknown, 绝不 verified",
`docs/KNOWN_LIMITATIONS.md:330-333`; contract matrix `q03_repeatref`).

Fixture: `/tmp/svq_audit3_shared/w2/fx/sext2.sv`
```systemverilog
assign q = {{4{a[3]}}, a};   // q[7]=a[3] (direct, same assignment)
```

Exact command:
```bash
python3 run_cli.py verify claim --claim \
 '{"type":"bit","source":"top.a[3]","target":"top.q[7]"}' \
 -f /tmp/svq_audit3_shared/w2/fx/sext2.sv --json -q
```
Expected (source/Verilator): `q[7]` is `a[3]` (Verilator 5.048 lints the 8-bit
concat with no WIDTHEXPAND; `{{4{a[3]}},a}` = 8 bits, upper nibble = a[3]).
Status should be `verified`, or at worst `unknown` for an unsupported shape.
Actual: `contradicted`, reason `"no direct edge top.a[3] -> top.q[7]"`,
`machine.unknown_kind = null`.

Same bug for a parameterised target index with a **constant-resolvable** relation:
`/tmp/svq_audit3_shared/w2/fx/p1.sv`
```systemverilog
module top #(parameter P=2, Q=4)(input logic [7:0] a, output logic [7:0] y);
  assign y[P] = a[Q];          // y[2]=a[4] after elaboration
endmodule
```
```bash
python3 run_cli.py verify claim --claim \
 '{"type":"bit","source":"top.a[4]","target":"top.y[2]"}' -f .../p1.sv --json -q
# actual: contradicted "no direct edge top.a[4] -> top.y[2]"
```
Control: literal index `assign y[2]=a[4]` (`p1c.sv`) → `drivers top.y[2] = a[4]`
and no contradiction — so the failure is parameter/unsupported projection, not
the claim contract.

Root cause (line): `src/sv_query/trace/core/query/verification.py:745-760`
`_bit_edge_result` returns `contradicted` for *any* absent edge; `verify_bit`
(`:792-804`) consults only `_bit_node_unknown` (function-call/dynamic markers) and
never `classify_node(...).unknown` / the parent-bus `unsupported_expression_mapping`
that `drivers` itself emits. Contrast: `verify driver` on the same dynamic node
correctly returns `unknown` (see P2 note), so the two claim types disagree.

---

## P1-1 — `--depth 1` silently drops `unsupported_expression_mapping` (unknown → exact empty)

Documented pin: packed-multidim `y[1..3]` must be
`unsupported_expression_mapping` explicit unknown
(`KNOWN_LIMITATIONS.md:318-327`; asserted by
`sim/tests/regression/test_p218_soundness_negatives.py:97-114`).

Fixture: the repo's own `sim/tests/fixtures/p218/mdim2.sv`
(`assign y = p[0]; p[0]=d; p is [1:0][3:0]`).
```bash
python3 run_cli.py drivers 'top.y[1]' -f sim/tests/fixtures/p218/mdim2.sv --depth 1 --json -q
```
Expected: `precision:"unknown"`, `query_unknown.kind == "unsupported_expression_mapping"`.
Actual (`--depth 1`):
`precision:"bit"`, `count:0`, `resolution:"exact"`, `coarse_fallback:false`,
`query_unknown: null`.
Without `--depth` or with `--depth 2` the same query is correct:
`precision:"unknown"`, `query_unknown.kind == "unsupported_expression_mapping"`
(dependencies `top.p[0]`).

Same depth-1 loss for the replication fixture:
`drivers top.q[7] -f .../sext2.sv --depth 1` → bit/0/`query_unknown:null`;
`--depth 2` → `unsupported_expression_mapping`. Snapshot mode reproduces it
(`--from-snapshot w2sx --depth 1` vs `--depth 2`), so it is not a cache artefact.

Why it matters: `--depth 1` is the common documented query. At depth 1 the
result is a **fact** ("this bit has no driver, precision bit") instead of an
explicit unknown — an unsound negative. The existing soundness test never passes
`--depth`, so the regression is untested.

Root cause (line): `src/sv_query/trace/core/query/signal_traversal.py:214`
```python
if max_depth is not None and current_depth >= max_depth:
    return
```
The unsupported marker is produced during the parent-bus expression mapping at
`:716-722` (called from `_trace_parent_bit_drivers`), i.e. at `current_depth+1`.
With `max_depth == 1` that recursion is pruned before the marker is recorded, and
no depth-boundary unknown is emitted. Per AGENTS rule 16 the fix belongs in the
shared traversal/resolver (a depth-boundary unknown), not in per-shape patches.

---

## P1-2 — parameterised LHS bit index loses the real driver with no unknown

Fixture: `/tmp/svq_audit3_shared/w2/fx/p1.sv` (above).
```bash
python3 run_cli.py drivers 'top.y[2]' -f .../p1.sv --depth 1 --json -q
# actual: drivers [], precision:"bit", resolution:"exact", query_unknown:null
# control p1c.sv (literal index): ['top.a[4]']
```
Graph edges for p1.sv contain an unresolved target node:
```
{'src':'top.a','dst':'top.y[P]','kind':'DRIVER'}
{'src':'top.y[2]','dst':'top.y','kind':'BIT_SELECT'}
{'src':'top.a[4]','dst':'top.a','kind':'BIT_SELECT'}
```
No `a[4] -> y[2]` edge and no unknown on the target bit. The source side is
marked (`loads top.a[4]` → `query_unknown: unsupported_expression_mapping`) but
the target `drivers` surface is not, so users get an asymmetric pair
(load is unknown, driver is exact-empty). `verify claim` then reports
`contradicted` (P0-1 variant).

Root cause: target-index layout for a parameterised `y[P]` is not reduced to
bit `2` for DRIVER projection (unresolved `top.y[P]` node retained); the unknown
is attached only on the RHS path. Consumers: `_trace_parent_bit_drivers` /
target layout, `verification._bit_edge_result`.

---

## P1-3 — `paths --bits` reports `found:false` for a true bit path, no unknown/fallback

Fixtures: `.../sext2.sv` (`q[7]=a[3]`), official `mdim2.sv` (`y[1]=d[1]`).
```bash
python3 run_cli.py paths top.a top.q --directed --bits 3,7 -f .../sext2.sv --json -q
```
Expected: found path, or `unknown`/coarse fallback for an unsupported projection.
Actual: `found:false`, endpoints resolved as exact bits
(`bits.src.precision:"bit"`, `bits.dst.precision:"bit"`,
`bits.coarse_fallback:false`), no `bit_exact`/unknown reason.
`paths top.d top.y --directed --bits 1,1` on `mdim2.sv` behaves the same.

Root cause: same missing typed-bit DRIVER edge as P1-1/P1-2; the path surface has
no fallback marker when the endpoints are "exact bit" but the projection is
unsupported.

---

## P2 findings (precision/conservatism only, not unsound)

1. **Bit-level ternary drops branch conditions and downgrades conflict**
   `.../multi.sv`: bus `top.y` → `conditional_drivers:true`,
   `driver_conflict:"proven_exclusive_2state"`, conditions `en` / `!(en)`.
   `top.y[0]` → conditions `''`/`''`, `driver_conflict:"possible"`,
   `conditional_drivers:false`. Conservative but loses the condition contract.
2. **Concat returns duplicate granularity** `.../parts.sv`
   `assign y_concat={a[3:0],b[7:4]}` → `drivers top.y_concat` count 10:
   both `top.a[3:0]` and `top.a[0..3]`, both `top.b[7:4]` and bits. Same sources
   represented at two granularities; inflates `count` (2 logical drivers).
3. **Constant-false ternary keeps impossible branch** `.../bits.sv`
   `assign y_c0 = 1'b0 ? a : b;` → `drivers y_c0[i]` returns both `a[i]` and
   `b[i]`. Known P215.4 item; conservative.
4. **Shift fill bits are empty, not constant 0** `.../shift.sv`
   `a<<2` → `drivers yshl[0..1]` = `[]` (precision bit, no unknown); `a>>2` →
   `yshr[7]` = `[]`. Should be `1'b0` per Verilator semantics.

(Also observed, not scored: `verify driver` is depth-1 direct-only, so an
indirect driver such as `top.d -> top.y` in `mdim2.sv` is `contradicted` rather
than `unknown`; this matches the documented "fanin(depth=1)" direct contract but
is easy for users to misread.)

---

## What passed (commands used)

All on HEAD `adf49e31`, fixtures under `/tmp/svq_audit3_shared/w2/fx/`:

- Ascending ranges `logic [0:7]`: `drivers`/`loads` bit-exact, including
  `z[0:3]=a[4:7]` (bit 0→a[4], bit 3→a[7]).
- Truncation `y[3:0]=a[7:0]` → y[i]=a[i]; part-select `z=a[7:4]` → z[0]=a[4].
- Zero/sign extension `{8'h00,a[7:0]}`, `{{8{a[7]}},a[7:0]}` (bus level) correct.
- Fixed shifts `a<<2`/`a>>2`/`sa>>>2` per-bit correct (`yshl[2]=a[0]`,
  `yashr[4]=sa[6]`, `yashr[7]=sa[7]`); dynamic `a<<s` emits explicit
  `unsupported_expression_mapping` (depth-independent) and `verify driver` is
  `unknown`.
- Bitwise `&|^~`, `a^a`, `s?a:a`, generate-loop bit mapping, packed struct field
  mapping (`s.hi[0]→a[0]`), function-return bus drivers, constant literal index
  (all exact).
- Multi/conditional drivers: `assign y=en?a:b` bus-level gives conditions and
  `proven_exclusive_2state`; multi-driver `z=a; z[0]=1'b1` returns both drivers.
- Snapshot save/load parity reproduces both the good (depth≥2 unknown) and bad
  (depth-1) behaviours exactly.

## Test-gap recommendation

Add soundness negatives that (a) pass `--depth 1` for `mdim2.sv y[1]` /
replication `q[7]`, (b) assert `verify bit` is not `contradicted` for
`{{4{a[3]}},a}` and `y[P]=a[Q]`, (c) assert `paths --bits` is not a silent
`found:false` for those endpoints. These are the scenarios the current P218 pins
miss.
