# OpenSource deferred-suite configuration and first triage

Date: 2026-12-08. Canonical version: 0.3.17 (tag 21691418).

## Setup applied

External corpus root: `/Users/fundou/my_dv_proj/openrtl` (52 projects).

```text
1. Created OpenTitan generated include dir:
   openrtl/opentitan/hw/ip/prim/prim_gen/rtl
   (empty; satisfies +incdir in openTitan_prim_full.f)

2. Created long-range pilot mirror from openrtl:
   /tmp/lr_pilot/axi/*.v   <- openrtl/verilog-axi/rtl/*.v
   /tmp/lr_pilot/pico/picorv32.v
   /tmp/lr_pilot/serv/*.v  <- openrtl/serv/**/*.v (75 files)
```

The SPI snapshot and OpenTitan tlul generated file were not fabricated.

## Result

Before setup:

```text
109 passed / 8 skipped / 9 failed
```

After setup:

```text
111 passed / 6 skipped / 9 failed
```

The two pilot skips disappeared; pico/serv now execute (and can fail on
ground-truth/include issues instead of skipping). Six skips remain.

## Remaining skips (6)

```text
2  SPI snapshot absent:
   /tmp/opentitan_svq_spi/snapshots/opentitan_spi.json
2  OpenTitan tlul fixture incomplete (tlul_xbar.sv missing)
2  OpenTitan latency tests invoke a single .sv without prim_util_pkg /
   generated dependency closure (CVA6/prim_fifo)
```

These are environment/upstream-generated artifacts, not product verdicts.

## Failures (9)

### In-repo golden drift

```text
strict_uart stats                 BIT_SELECT 17->21, SIGNAL 8->5
strict_uart controlflow_analyze   condition_status complete -> unknown
strict_uart dataflow_analyze      golden mismatch
prim_arbiter stats                total_nodes 514 -> 213
prim_arbiter controlflow_analyze  condition_status complete -> unknown
```

Reproduced with both sv_query 0.3.16 and 0.3.17 (`strict_uart`: 32 nodes/53
edges/5 SIGNAL/21 BIT_SELECT; `prim_arbiter`: 213/427/163/265 in both). These
goldens are stale relative to the current implementation, not a 0.3.17
regression; they still need an intentional golden refresh or a decision that
the current graph shape is wrong.

### External ground truth / runner

```text
picorv32 L2 node count vs baseline
picorv32 baseline matches current behavior
pico long-range fact check (loads/count changed)
serv long-range fact check (copied tree lacks pll.vh include)
```

The serv failure is a runner limitation: `_copy_design` copies only `*.v` and
drops `*.vh` (`ice40_pll.v` includes `pll.vh`).
The pico failures are stale benchmark/task ground truth, not missing sources.

The runner copies only `*.v` and drops `.vh`; serv's `ice40_pll.v` needs
`pll.vh`. The pico/serv task ground truth is older than the local corpora.

## Findings

1. Canonical `3764 passed / 126 deferred` is unaffected; opensource is a
   separate external-project suite.
2. The documented `opensource: 112 passed / 11 skipped / 0 failed` is stale.
   Measured now: **111 passed / 6 skipped / 9 failed** in this environment.
3. Two failures are clearly environment/upstream generated:
   SPI snapshot and OpenTitan tlul/latency fixtures.
4. Five golden failures need a product-vs-golden decision; strict_uart is the
   most actionable because the fixture is in-repo.
5. Long-range runner should copy include files (`.vh`) or preserve directory
   structure; currently serv cannot elaborate from the mirrored pilot.
6. No source RTL or user project files were modified.

## Historical check (2026-12-08)

The five subfunction golden failures were re-run against released wheels:

```text
strict_uart  0.3.14 / 0.3.15 / 0.3.16 / 0.3.17
             32 nodes / 53 edges / 5 SIGNAL / 21 BIT_SELECT
prim_arbiter 0.3.14 / 0.3.15 / 0.3.16 / 0.3.17
             213 nodes / 427 edges
```

The golden files were last updated in `aad81cc4` (P166) and expect
`strict_uart 35/49/8/17` and `prim_arbiter 514/740`. Therefore:

```text
- this is not a 0.3.17 regression;
- the exact-count goldens are stale for the whole 0.3.14+ line;
- prim_arbiter also lacks a pinned openrtl revision, so its golden is
  environment-sensitive.
```

`strict_uart` still contains malformed dynamic memory-select nodes
(`mem[wr_ptr_q[$clog2 - 1:0]]`), but the graph has been stable across four
releases; that needs a separate graph-shape decision, not a blind golden refresh.

## Next

```text
P210.1 complete external fixtures (SPI snapshot + tlul generated file)
P210.2 triage strict_uart/prim_arbiter golden drift and pico/serv ground truth
P210.3 rerun 126 and update opensource counts/claims
```

Do not claim opensource is green until these are resolved and the suite is
rerun.
