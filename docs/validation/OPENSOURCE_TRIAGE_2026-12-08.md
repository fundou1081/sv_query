# OpenSource deferred-suite configuration and first triage

Date: 2026-12-08. Canonical version: 0.3.17 (tag 21691418).

## Setup applied

External corpus root: `~/my_dv_proj/openrtl` (52 projects).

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

After the selector fix, golden refresh, and remaining runner/baseline fixes:

```text
121 passed / 5 skipped / 0 failed
```

The two pilot skips disappeared; pico/serv now execute (and can fail on
ground-truth/include issues instead of skipping). Five skips remain.

## Remaining skips (5)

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

The five subfunction golden failures were re-run against released wheels
(before the selector fix):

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

## Selector fix and golden refresh (P210.2)

`get_signal()` dropped call arguments in dynamic selectors:
`mem[wr_ptr_q[$clog2(SIZE)-1:0]]` became `mem[wr_ptr_q[$clog2 - 1:0]]`.
The fix keeps semantic syntax text for Element/Range selectors.

```text
strict_uart graph: 31 nodes / 52 edges
malformed id `$clog2 -` is gone
regression: test_p210_2_selector_syntax.py (1 passed)
```

Refreshed 5 subfunction goldens for strict_uart + prim_arbiter after the
graph-shape audit. OpenTitan corpus used for the prim golden:
`openrtl/opentitan` HEAD `a82c4892e88253924b3f7af05ce7494232ab263a` (not yet
mechanically pinned in the filelist).

Remaining failures: **0**.

The remaining 4 issues were fixed as follows:

```text
picorv32  stale baseline -> regenerated at 1078 nodes / 1614 edges
pico      list ordering -> fact-check drivers/loads are order-insensitive
serv      copied all .v including servant/ice40_pll.v with missing pll.vh
          -> copy serv/rtl only and include .vh/.svh files
```

The 5 skips are unchanged (SPI snapshot, tlul generated file, CVA6 latency
single-file dependencies).

## Dynamic array element width (P210.2 follow-up)

After the selector-id fix, dynamic array elements still had `(1,0)` / `None`
width. `_fix_array_element_widths()` now backfills both the write and read
views from the unpacked array's element width:

```text
uart_top.rx_fifo.mem[wr_ptr_q[$clog2(SIZE)-1:0]]  REG    width [7,0]
uart_top.rx_fifo.mem[rd_ptr_q[$clog2(SIZE)-1:0]]  SIGNAL width [7,0]
```

`graph nodes --detail` exposes the width. `drivers` keeps
`precision=unknown` and `dynamic_index=true` by the P208.2c contract (the
runtime index is still unknown), while the concrete driver is 8-bit bus.

## P210.1 attempt — 2026-12-09

Attempted to materialize the three generated/external fixtures.

```text
tlgen dependencies (hjson/mako/pyyaml) installed in a temp venv
tlgen generated xbar_peri.sv + tl_peri_pkg.sv into /tmp/tlgen_out
```

But there is no source `tlul_xbar.sv`; `tlul_xbar` is a generic crossbar
generated from a top config, not a checked-in file. Broad tlul+prim filelists
cascade into `top_pkg` -> `prim_*_pkg` -> `edn_pkg` and cannot be closed
without the OpenTitan build dependency graph. FuseSoC also fails dependency
resolution for `lowrisc:ip:tlul` because package/submodule cores are missing.

```text
SPI snapshot: no filelist/recipe in the corpus; not fabricated
tlul xbar:    generated xbar_peri exists, but generic tlul_xbar closure missing
latency:      tests pass one .sv, so prim_util_pkg cannot be resolved by config
```

Therefore the 5 skips remain. Closing P210.1 requires either:

1. an OpenTitan build environment (FuseSoC + all package cores) to generate
   the pin/tlul artifacts, or
2. explicit fixture filelists passed by the tests, instead of single `.sv`
   invocations, or
3. a documented decision to keep these as external skips.

No RTL or product source was modified for this attempt.

## P210.1 option B results — 2026-12-09

Tried replacing single-file latency invocations with explicit filelists.

### prim_fifo_sync

A closure filelist was built with:

```text
prim_util_pkg.sv
prim_fifo_sync_cnt.sv
prim_fifo_sync.sv
```

Initially compilation succeeded but `is_reachable=false`: ternary branch
signals inside the generate block were extracted without scope, so
`gen_normal_fifo.rdata_int` was disconnected from `rdata_o`.

Fixed `assign_extractor` to pass `genvar_ctx` into ternary condition/branch
signal extraction. `prim_fifo_sync.wdata_i -> rdata_o` is now reachable and
returns 0 cycles; the test uses the explicit filelist.

### CVA6

Initialized CVA6 submodules (`register_interface`, `riscv-dbg`, `rv_plic`,
`hpdcache`, `cvfpu` and nested `fpu_div_sqrt_mvp`), and added the missing
`hpdcache` include path to the external `Flist.ariane`. CVA6 still fails
elaboration (`axi_adapter.sv` unknown bits and further dependency errors), so
the test remains skipped.

No repo RTL or product source was changed for option B.

## Next

```text
P210.1 complete external fixtures (SPI snapshot + tlul generated file)
P210.2 triage strict_uart/prim_arbiter golden drift and pico/serv ground truth
P210.3 rerun 126 and update opensource counts/claims
```

Do not claim opensource is green until these are resolved and the suite is
rerun.
