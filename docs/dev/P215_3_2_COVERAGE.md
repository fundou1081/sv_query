# P215.3.2 — bit producer coverage inventory

Date: 2026-12-14. This is a **read-only** inventory; no producer was removed.

## Why a blunt takeover failed

Replacing the `target_cutover` stage with `EndpointCompiler` over every
compilable edge produced **65 regressions** (majority of the suite). The reverted
experiment added bit edges for classes the compiler does not yet reproduce
exactly (whole-bus copies, extension/fill, dynamic/always/function shapes).
The typed compiler currently has a narrow, correct slice; it is not a
drop-in replacement for `bit_expansion`.

A second experiment that simply removed `target_cutover` and let
`bit_expansion` own every edge was also reverted: it made the typed producer
dead and made the P214 typed/legacy tests tautological.

## Current ownership

| Graph | DRIVER edges | `is_target_edge` (typed) | producer |
|---|---:|---:|---|
| `golden_mini` | 43 | 0 | `bit_expansion` |
| `scope_contract` | 77 | 0 | `bit_expansion` |
| GPGPU corpus | 6867 | 9 | both |

`target_cutover` therefore owns a very small slice on the canonical fixtures;
the typed producer is not yet load-bearing for them.

### golden_mini classes

```text
16  compiled COARSE port
12  compiled BUS port
10  ref-no-plan (1 ref)
 3  compiled COARSE non-port
 2  compiled BUS non-port
```

### scope_contract classes

```text
28  ref-no-plan
13  compiled BUS port
 9  function_summary (unsupported)
 8  missing_driver (legacy bit edges)
 5  compiled-fill BUS port
 5  compiled COARSE port
 4  compiled BIT port
 2  unresolved_source (unsupported)
 2  compiled-fill COARSE
 1  dynamic_source (unsupported)
```

`is_target_edge` excludes ports, ascending ranges, coarse precision, fills,
constants, replication and dynamic/unsupported forms. That is why the typed
slice is empty on the fixtures.

## Why per-class staging is required

The compiler's bit mapping is only proven for direct, non-port, equal-width
BUS/BIT/Range copies. Other classes have different legacy semantics:

1. **whole-bus internal copy** — legacy emits no bit edges unless a slice is
   explicit; compiler would add them (graph/query delta).
2. **extension/fill** — legacy zero/sign extension is not identical to the
   compiler's fill policy; first takeover changed signed-extension bits.
3. **ports/coarse CONNECTION** — contract keeps coarse bus edges; compiler
   must not expand them.
4. **constants/replication** — different endpoint representation; legacy
   producer still owns.
5. **always/function/struct members** — created or expanded at different
   pipeline stages; final binder binds endpoints but does not own bit layout.

## Staged plan (P215.3.2)

```text
P215.3.2a  inventory + class matrix (this document)              done
P215.3.2b  class 1: direct, non-port, equal-width BUS copies
           dual-produce parity on scope/golden/selected corpus,
           explicit graph/query delta, independent review
P215.3.2c  class 2: BIT/Range direct copies already owned by target_cutover
           append fills/extension one policy at a time
P215.3.2d  class 3: constants/replication endpoints
P215.3.2e  class 4: always/function/struct bit layout handoff
P215.3.2f  delete target_cutover whitelist when every class is owned
P215.3.2g  delete bit_expansion legacy producer; bump snapshot/cache
```

Entry/exit criteria for every class:

- dual-producer comparison (`target_diff` or explicit mapping) is empty;
- scope 19/19, golden/query fingerprint deliberately updated;
- GPGPU smoke cta/ev unchanged;
- independent read-only review before the next class.

No class is allowed to silently widen `is_target_edge`; each addition gets
its own fixture and parity assertion.

## Resolved blocker for P215.3.2b (BUS takeover probe)

A narrow probe allowing only direct, non-port equal-width `BUS` copies
(`is_target_edge` precision `{BIT, BUS}`) produced just 3 suite failures, but
revealed a hard prerequisite: at the `target_cutover` stage the destination
node width is still stale.

```systemverilog
module top();
  logic [7:0] a, b;
  assign b = a;
endmodule
```

At the cutover stage `top.b.width == (1, 0)`; only after later width
normalization does it become `(7, 0)`. The compiler therefore emits a 2-bit
plan, not 8, and the graph ends with only `a[0..1] -> b[0..1]`. The final
binder/query then sees a truncated typed layout.

Root cause: node width normalization runs in `BitSelectHandler` at the end
of the pipeline (ordinary variables; `packed_member_layout` only covers
struct/union members), after `bit_nodes`/`target_cutover`.

Resolved by P215.3.3: a scope-aware semantic declaration map now covers
module body, nets and generate blocks; short-name keys are limited to
module-body declarations so a generate-local shadow cannot override a
module binding. Assign extraction uses it when creating nodes, so at
`target_cutover` the example node is `(7, 0)` and a generated scalar net is
`(0, 0)`. A BUS takeover can now be re-probed on
authoritative widths; it is still gated by dual-producer parity.

Prerequisite:

```text
P215.3.3  authoritative width/signed at extraction (incl. generate) done
```

The same truncated-width condition explains why the blunt all-edge takeover
regressed 65 tests: the compiler was planning against placeholder widths.
The width prerequisite is now a production change (P215.3.3); the bit
producer ownership itself is unchanged and remains gated by the staged plan.

P215.3.3 scope is assign node creation in the module body and generate
blocks (including generate for/if/case). Pre-existing gaps outside that
scope (hierarchical-name folding, interface member refs from a parent
module, call-assign destinations) remain tracked in P215.3.3a/b/c.

Known CI coverage gap: generate `case` whole-bus copy is verified manually
(`logic [4:0] a,b; assign b=a` under an active case branch gives
`(4,0)/False` at cutover and final graph) but is not locked by a dedicated
test; `generate_forms` only locks its scalar net. P215.3.2b must add the
case whole-bus fixture before claiming that class is gate-covered.
