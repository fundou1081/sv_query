# P215.4c Design Delta Re-Review — Round 4

- **Reviewer**: independent read-only worker `p215-4c-review-free` (isolated worktree; session = worker workspace session; harness serialized session)
- **Model**: DeepSeek V4.1 Flash 1214 Free (opencode)
- **Target HEAD**: `d7c282b8cc05a770389ccc4306487a15144139ba` — `docs(p215): revise 4c design to r4` (parent `6828942e`)
- **Worktree status**: clean except pre-existing harness ` M AGENTS.md`; no repository files edited by this review
- **Artifact under review**: `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` (r4, 171055 bytes, 1806 lines)
- **Scope**: delta design re-review of r4 §3.3 + F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING + P2 dispositions; prior state r3 at `dd4a266a` NOT READY P0=0/P1=1/P2=2 (`/tmp/p215_4c_design_review3.md`). Delta from `dd4a266a` touches only `PLAN.md`, `CURRENT_TODO.md`, `docs/INDEX.md`, design card (no source/test/tool changes).

## Verdict

**NOT READY — P0=0, P1=1, P2=2.**

The r3 P1 (write-only fresh 2-bit unpacked-array element without per-node semantic marker classified `unknown_layout`) is **closed** by r4 §3.3 step 3b parent-layout inheritance, and r3 P2-1/P2-2 are addressed. However, the closed placeholder predicate in §3.3 step 3d still misclassifies another ordinary fresh 2-bit existing node with parent metadata: a **packed struct member** (`width=(1,0)`, `parent=top.s`, `extra={'packed_member': True}`) with no semantic marker and no `array_element` flag. Current code returns exact bus with driver `top.d` and verified claim; r4 as written turns it into UNKNOWN `unknown_layout`. That is the same false-unknown inflation axis and blocks implementation. A second, edge-shape residual exists for nested (multi-dimensional) unpacked array write-only elements. All prior r2 P2-1..P2-7 and r3 P2-1/P2-2 dispositions are accepted.

## Findings

### P0

None.

### P1

#### P1-1 (r4): §3.3 step 3d placeholder predicate still misclassifies fresh 2-bit packed struct member nodes as `unknown_layout`

- **What the card says**:
  - §3.3 step 3b (lines 448-476) rescues only `extra.array_element` children via parent semantic array layout; it does not cover `extra.packed_member`.
  - §3.3 step 3c semantic marker is defined only as `extra.layout_source=="semantic"` or `layout_ref`/`ref_select` present; the final bullet (lines ~515-522) explicitly excludes `(1,0)` as "not unresolved placeholder (1,0)" for known numeric member subtypes.
  - §3.3 step 3d (lines 491-505): any unmarked node with `width==(1,0)` and placeholder context (`parent is not None` OR `array_element` OR `ref_select` OR ...) -> UNKNOWN `unknown_layout`, with the sole exception of array_element already classified by 3b.
  - §3.4 row 7 (line 573), N-5 (line 1174), §6 F3/§13 D15 restate the placeholder-context predicate as `parent non-None` etc.
- **Observed graph fact** (`/tmp/p215probe/r4_struct_member.sv` and `/tmp/p215probe/probe_r4_nested.py`):
  ```systemverilog
  module top(input logic [1:0] d, output logic [1:0] o);
    typedef struct packed { logic [1:0] f; logic g; } s_t;
    s_t s;
    always_comb s.f = d;
    assign o = s.f;
  endmodule
  ```
  Probe output:
  ```text
  top.s    w=(2, 0) parent=None   extra={}
  top.s.f  w=(1, 0) parent='top.s' extra={'packed_member': True}
  top.s.g  w=(0, 0) parent='top.s' extra={'packed_member': True}
  ```
  (Write-only variant `r4_struct_wo.sv`, where `s.f` is only assigned and never read, produces the identical `top.s.f` metadata.)
- **Observed current behavior (fresh graph, CLI, `--no-cache`)**:
  ```text
  trace fanin 'top.s.f' -> signal=top.s.f resolution=exact precision=bus coarse_fallback=False
                            driver_count=1 driver_conflict=none query_unknown=None drivers=['top.d']
  verify claim driver top.s.f <- top.d -> verified
  ```
  Same result for write-only-only struct fixture.
- **Consequence if implemented as r4 written**: step 3d sees `top.s.f` width `(1,0)`, parent `top.s` non-None, no semantic marker (packed_member is not in 3b/3c markers) -> UNKNOWN `unknown_layout` with empty drivers and claim unknown. This is false-unknown inflation and a verified→unknown regression for an ordinary 2-bit packed struct field.
- **Root cause in the design**: the placeholder predicate keys on `parent is not None` and only exempts `array_element` resolved by 3b. It ignores the typed `extra.packed_member` member metadata already present on the node (and the known parent `top.s` width `(2,0)`). Unlike the internal packed multidim placeholder `top.arr[1]` (`width=(1,0) parent=top.arr extra={}`, parent extra `{}` non-authoritative), a packed struct member carries explicit `packed_member=True`; yet the rule classifies both as placeholder.
- **Required design fix**:
  1. Extend §3.3 step 3 (parallel to 3b array_element inheritance, or a 3b member clause) so an existing node with `extra.packed_member` truthy and a known numeric width `(1,0)` under a parent with known layout classifies as a known member bus/element (exact whole-target precision bus; scalar `(0,0)` known bit; width None/unknown layout/mismatch remains `unknown_layout`). Do not rely on parent non-None alone; update the step 3d placeholder predicate and N-5/§3.4 row 7 wording accordingly so `packed_member` is not placeholder context.
  2. Add read and write-only 2-bit packed struct member controls to F-TYPED-EXACT-CONTROLS (and/or a packed-member fixture row) asserting `trace fanin 'top.s.f'` resolution exact, precision bus, drivers `[top.d]`, dc=1, conflict none, `query_unknown` none, and claim `top.s.f <- top.d` verified. Also add the internal packedmd placeholder negative control remains unknown so the exemption cannot swallow `top.arr[1]`.
  3. Since the closed predicate is shared, audit all non-`array_element` unmarked `(1,0)` node metadata shapes with parent non-None (at minimum `packed_member`, nested array chain below) in the same fix rather than adding a one-off shape whitelist (N-14).

### P2

#### P2-1: Nested (multi-dimensional) write-only unpacked array elements are still unmarked and would hit placeholder context

Observed with `/tmp/p215probe/r4_nested_wo.sv`:
```systemverilog
module top(input logic [1:0] d, output logic [1:0] o);
  logic [1:0] m [0:1][0:3];
  always_comb m[0][0] = d;
endmodule
```
Graph (`probe_r4_nested.py`):
```text
top.m        w=(1, 0) parent=None      extra={'is_array': True}
top.m[0]     w=None   parent='top.m'    extra={'array_element': True}
top.m[0][0]  w=(1, 0) parent='top.m[0]' extra={}
```
Current CLI: `trace fanin 'top.m[0][0]'` -> `resolution=exact`, `precision=bus`, `coarse_fallback=True`, `driver_count=1`, `conflict=none`, `query_unknown=None`, drivers `['top.d']`. Under r4: `top.m[0][0]` lacks `extra.array_element` (parent `top.m[0]` has width None + array_element), so it skips 3b and falls to 3d `parent is not None` + `(1,0)` -> UNKNOWN `unknown_layout`. This is an edge shape (nested unpacked arrays) rather than ordinary 1D arrays; either extend 3b parent-chain inheritance for intermediate array_element parents or explicitly document the nested shape as out-of-scope behavior change with a fixture. Add nested shape to F-ARRAY-MISSING/F-TYPED-EXACT-CONTROLS coverage so 1D controls cannot hide it.

#### P2-2: Positive-control shape coverage for member metadata not pinned

r4 §2 row and F-ARRAY-MISSING/F-TYPED-EXACT-CONTROLS pin declaration-width, read/referenced 1D element, write-only 1D element, write-only-only 1D array, and output unpacked array shapes, but no packed-member or nested-array shape. Add the P1-1 packed member control (read + write-only) and rank/route the nested-array decision in the card so future implementation cannot pass with only the 1D fixtures.

## Prior r2/r3 Findings Disposition Check

| Prior item | r4 state | Evidence |
|---|---|---|
| r3 P1-1: write-only fresh 2-bit unpacked array element misclassified `unknown_layout` | **Closed by design** | §3.3 3b.2/3b.3 (lines 448-476): parent authoritative iff parent exists, `parent.extra.is_array` truthy OR `parent.extra.layout_source=="semantic"`, `layout_source!="unknown"`, not legacy snapshot, parent declared packed width known non-None; child width known non-None equal to parent declared packed width -> KNOWN element (width `(1,0)` or >1 => element bus, `(0,0)` => scalar); otherwise unknown. Probes confirm 1D read/write-only/write-only-only/output unpacked shapes match card and current exact behavior; internal packedmd `top.arr[1]` placeholder and output-port width None remain unknown |
| r3 P2-1: §2 probe row overstates universal semantic marking | **Fixed** | §2 now has separate "unpacked array element shapes (r4 P1/P2-1 evidence; shape-dependent...)" row (line 214) recording read semantic-marked element vs write-only unmarked `{array_element:true}` vs write-only-only parent `{is_array:true}` vs output unpacked array vs scalar unpacked; §15 marked historical/superseded |
| r3 P2-2: F-ARRAY-MISSING existing mem[0] exact control fixture-shape sensitive | **Fixed** | F-ARRAY-MISSING (line 1161) pins both shapes (A read semantic-marked `mem[1]`, B write-only unmarked `mem[0]`, plus write-only-only `m[0]`), asserts all exact element bus drivers `[top.d]` dc=1 conflict none no query_unknown claim verified profile kind element; F-TYPED-EXACT-CONTROLS/F-PROFILE-PARITY/F-NAME-NONBIT/N-5 updated consistently |
| r2 P2-1..P2-7 | **Accepted / closed by design (unchanged from r3)** | §3.2 resolution/kind naming rule; §3.4 exact `coarse_fallback` rule; claim `unknown_kind` closed set; consistency reciprocity outcome/excluded.unknown rule; covergroup refs verified (`query/covergroup.py:180`, `SamplingInfo:31-38`, `covergroups.py:45-52`) and §9 files exist; `layout_source=="unknown"` explicit; §9 path/§3.7/registry nits corrected |
| r3 P1-1 closure control + same-axis sanity | **Correct for covered shapes; misses packed_member/nested array** | Unpacked 1D array shapes pass; packed struct member 2-bit (`extra.packed_member=True`) is not covered and is P1-1 above |

## What Is Correct in r4

- **r3 P1 fix works for all covered fresh array shapes** (fresh graph probes at `d7c282b8`, all legacy flags false; current CLI exact bus):
  - `logic [1:0] m [0:3]` read `top.m[1]`: `width=(1,0) parent=top.m extra={layout_source:semantic, layout_ref:top.m[1], ref_select:element, array_element:true}`
  - write-only `top.m[0]`: `width=(1,0) parent=top.m extra={array_element:true}`; parent `top.m width=(1,0) extra={is_array:true, layout_source:semantic, layout_ref:top.m}` -> authoritative, width matches -> known element bus -> CLI exact, precision bus, `coarse_fallback=False`, `dc=1`, conflict none, drivers `['top.d']`, `query_unknown=None`, claim `top.m[0] <- top.d` verified
  - write-only-only `top.m[0]`: parent `top.m width=(1,0) extra={is_array:true}` (no layout_source semantic), child `extra={array_element:true}` -> authoritative via `is_array` -> CLI exact bus drivers `['top.d']`, dc=1, query_unknown None; claim verified
  - output unpacked array write-only `top.mo[0]`: parent `top.mo width=(1,0) extra={array_count:4, is_array:true}`, child `extra={array_element:true}` -> CLI exact bus drivers `['top.d']`
  - 4-bit write-only array element `top.n[0]` `width=(3,0) extra={array_element:true}`, scalar unpacked `top.s[0]` `width=(0,0) extra={array_element:true}`, packed-multidim unpacked `top.parr[0]` `width=(7,0) extra={array_element:true}` -> all consistent with numeric/member rules
- **Placeholder negative controls preserved**:
  - internal packedmd placeholder `logic [1:0][3:0] arr; always_comb arr[1]=x;` (write-only, no read/no semantic marker): `top.arr width=(7,0) extra={}`, `top.arr[1] width=(1,0) parent=top.arr extra={}` -> parent non-authoritative (no is_array/layout_source) -> step 3d placeholder -> UNKNOWN `unknown_layout`
  - output-port packedmd `top.arr[1] width=None parent=top.arr extra={}` -> UNKNOWN `unknown_layout`
  - semantic packedmd read shape `top.arr[1] width=(3,0) extra={layout_source:semantic,...}` -> known bus (step 3c)
  - fresh declarations `top.q/top.sel/top.fsm_state width=(1,0) parent=None extra={}`, `top.w width=(3,0) parent=None extra={}`, scalar `top.a[1] (0,0)` bit, semantic range `top.a[1:0] (1,0) ref_select=range` bus -> unchanged
- **Internal consistency of r4 updates**: §2 probe rows shape-dependent split, §3.3, §3.4 rows 6/7/10/14, §3.6 profile row, §3.7 `--bits` whole endpoint, §3.8 I5/I7/F3, §4.4 node_precision, §5 residuals, §6 Step 5, §7 F-PACKEDMD-PRECISION/F-TYPED-EXACT-CONTROLS/F-PROFILE-PARITY/F-BITS-ARGS/F-NAME-NONBIT/F-ARRAY-MISSING, N-5/N-17, §9 unit rows, §10 C4/C6/C11, §13 D15, §15 historical, §16 r4 summary are mutually consistent for the covered shapes.
- **Process/doc state**: `PLAN.md` rev 50 / `CURRENT_TODO.md` / `docs/INDEX.md` consistent with r4 pending final delta re-review; `./svq-plan check` PASS; no code/test/tool changes.

## Commands Run (read-only)

```text
git rev-parse HEAD
  d7c282b8cc05a770389ccc4306487a15144139ba
git log --oneline -2
  d7c282b8 docs(p215): revise 4c design to r4
  6828942e docs(p215): record 4c design re-review r3
git status --porcelain
  " M AGENTS.md" (pre-existing harness edit; no reviewer edits)
git diff --stat dd4a266a HEAD
  CURRENT_TODO.md, PLAN.md, docs/INDEX.md, docs/dev/P215_4C_TYPED_FIRST_QUERY.md,
  docs/dev/PROCESS_LEDGER.jsonl, docs/validation/reviews/..._dd4a266a_design_rereview3.md
./svq-plan check
  PLAN.md check: PASS
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe/probe_r4.py
  writeonly_read / writeonly_only / output_unpacked_wo / writeonly_4bit /
  scalar_unpacked / packedmd_unpacked / packedmd_internal / packedmd_output /
  fresh_controls graph node metadata as quoted above
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe/probe_r4b.py
  packedmd write-only placeholder top.arr[1] w=(1,0) parent=top.arr extra={};
  packedmd output-port top.arr[1] w=None; r4_writeonly_only top.m[0] unmarked
  parent top.m is_array; r4_output_wo top.mo[0] unmarked parent top.mo is_array
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe/probe_r4_nested.py
  struct member top.s.f w=(1,0) parent=top.s extra={'packed_member': True};
  nested write-only top.m[0][0] w=(1,0) parent=top.m[0] extra={}
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py trace fanin 'top.m[0]' \
  --file /tmp/p215probe/r4_writeonly_only.sv --json --no-cache
  exact/bus/coarse False/dc=1/conflict none/query_unknown None/drivers ['top.d']
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py trace fanin 'top.mo[0]' \
  --file /tmp/p215probe/r4_output_wo.sv --json --no-cache
  exact/bus/coarse False/dc=1/conflict none/query_unknown None/drivers ['top.d']
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py verify claim \
  --file /tmp/p215probe/r4_writeonly_only.sv \
  --claim '{"type":"driver","signal":"top.m[0]","driver":"top.d"}' --json
  result.status = verified
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py trace fanin 'top.s.f' \
  --file /tmp/p215probe/r4_struct_member.sv --json --no-cache
  exact/bus/coarse False/dc=1/conflict none/query_unknown None/drivers ['top.d']
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py trace fanin 'top.s.f' \
  --file /tmp/p215probe/r4_struct_wo.sv --json --no-cache
  exact/bus/coarse False/dc=1/conflict none/query_unknown None/drivers ['top.d']
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py verify claim \
  --file /tmp/p215probe/r4_struct_member.sv \
  --claim '{"type":"driver","signal":"top.s.f","driver":"top.d"}' --json
  result.status = verified
(multi-shape CLI helper loop for r4_struct_member/r4_struct_wo/r4_nested_wo
  produced the same exact rows quoted in findings)
```

No full canonical was run (design-only review, per instruction). No repository files were modified; only `/tmp/p215_4c_design_review4.md` was written (probe fixtures/scripts under `/tmp/p215probe/`).

## Implementation Gate

- **Status: BLOCKED / not open.** Target HEAD `d7c282b8` is a design-only revision; P1-1 (r4) is open. Per `CODE_REVIEW_PROTOCOL.md` P1 blocks implementation/merge.
- **To open the gate**: revise `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` to r5 fixing §3.3 step 3 so typed `packed_member` nodes (and nested unpacked-array element chains per P2-1) are not swallowed by the `parent is not None` `(1,0)` placeholder predicate; update §3.3/§3.4 row 7/N-5/§13 D15; add read+write-only 2-bit packed struct member controls and nested-array decision/fixture to F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING; keep internal packedmd placeholder negative control. Then an independent read-only delta re-review must close P0/P1. P2-1/P2-2 should be batched into the same doc fix.
- **Once open (implementation phase)**: implement r5 with targeted tests + affected regression + static gates only (no full canonical in intermediate rounds per incremental-series instruction); P215.4c still requires independent WIP/closure review and its required gate before completion; full canonical remains deferred to P215.6.
