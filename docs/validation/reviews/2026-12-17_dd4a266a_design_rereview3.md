# P215.4c Design Delta Re-Review — Round 3

- **Reviewer**: independent read-only worker `p215-4c-review-free` (isolated worktree; session = worker workspace session; harness serialized session)
- **Model**: DeepSeek V4.1 Flash 1214 Free (opencode)
- **Target HEAD**: `dd4a266a65a7d0321ce8310ab025d645a9577ba6` — `docs(p215): revise 4c design to r3`
- **Worktree status**: clean except pre-existing harness ` M AGENTS.md`; no repository files edited by this review
- **Artifact under review**: `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` (r3, 152818 bytes)
- **Scope**: delta design re-review of r3 §3.3 + F-TYPED-EXACT-CONTROLS + §15 P2-1..P2-7 dispositions; prior state r2 at `14c882cc` NOT READY P0=0/P1=1/P2=7 (`/tmp/p215_4c_design_rereview_free.md`). No implementation code/test/tool changes exist in the delta (`git diff --stat 14c882cc HEAD`: `PLAN.md`, `CURRENT_TODO.md`, `docs/INDEX.md`, design card only).

## Verdict

**NOT READY — P0=0, P1=1, P2=2.**

The r2 P1 (fresh `[1:0]`/`[3:0]` declarations misclassified `unknown_layout`) is closed for all named r2 scenarios and the added exact controls. However, one residual false-unknown on the same semantic axis remains in §3.3 steps 3b/3d: a genuine fresh 2-bit unpacked-array element node that lacks a per-node semantic marker (write-only element, only `extra={'array_element': True}`) is explicitly classified as `unknown_layout`, even though its parent node carries authoritative semantic array layout and declares packed width `[1:0]`. Current code returns exact bus with driver `top.d` and verified claim; r3 as written would turn both into UNKNOWN. Implementation must not start until the card is revised (r4) and delta re-review closes P0/P1. All r2 P2-1..P2-7 dispositions are accepted (two documentation/fixture-shape P2s below, one coupled to the P1).

## Findings

### P0

None.

### P1

#### P1-1 (r3): §3.3 step 3b/3d misclassifies fresh write-only 2-bit unpacked array element nodes as `unknown_layout`

- **What the card says** (`docs/dev/P215_4C_TYPED_FIRST_QUERY.md:441-445`):
  > `b. array_element/is_array metadata -> element-level bus if semantic width known (e.g. logic [1:0] mem4 [0:3] node top.mem4[0] width=(1,0), parent=top.mem4, extra={layout_source:semantic, ref_select:element, array_element:true} => known element bus); semantic width None or unmarked array_element (1,0) is placeholder -> unknown_layout; never bit.`
  and step 3d (line 460 onward) placeholder context is closed and includes `parent is not None` and `extra.array_element`; §3.4 row 7, N-5 (line 1117), and §15 P1-1 restate that unmarked `array_element` `(1,0)` is placeholder -> UNKNOWN `unknown_layout`.
- **Observed graph fact** (fixture `/tmp/p215probe/mem_writeonly2.sv`):
  ```systemverilog
  module top(input logic [1:0] d, output logic [1:0] o);
    logic [1:0] m [0:3];
    always_comb begin
      m[0] = d;
      m[1] = d;
    end
    assign o = m[1];
  endmodule
  ```
  Probe output (`/tmp/p215probe/probe_wo_final.py`):
  ```text
  top.m        w=(1, 0)   parent=None     extra={'is_array': True, 'layout_source': 'semantic', 'layout_ref': 'top.m'}
  top.m[0]     w=(1, 0)   parent='top.m'  extra={'array_element': True}
  top.m[1]     w=(1, 0)   parent='top.m'  extra={'layout_source': 'semantic', 'layout_ref': 'top.m[1]', 'ref_select': 'element', 'array_element': True}
  legacy flags: all False
  ```
  A second probe (`/tmp/p215probe/probe_controls_r3.py`) shows the same split in a mixed fixture: `top.mem4[0]` (written, never read) has `extra={'array_element': True}`, while `top.mem4[2]` (read by `assign o = mem4[2]`) has the semantic marker. The per-element semantic marker is present only for elements referenced/read in expressions, not for write-only procedural destinations.
- **Observed current behavior (fresh graph, CLI, `--no-cache`)**:
  ```text
  trace fanin 'top.m[0]' -> signal=top.m[0] resolution=exact precision=bus coarse_fallback=False
                            driver_count=1 driver_conflict=none query_unknown=None drivers=['top.d']
  verify claim driver top.m[0] <- top.d -> verified
  ```
- **Consequence if implemented as r3 written**: step 3b explicitly maps unmarked `array_element` `(1,0)` (and 3d maps parent/array_element context) to UNKNOWN `unknown_layout`: identity resolution exact + precision unknown + `query_unknown.kind="unknown_layout"`, exact drivers empty, claim becomes unknown. That is false-unknown inflation on a well-typed genuine fresh node (protocol P1: unknown inflation), and a verified→unknown regression versus current code. It is the same semantic axis as r2 P1-1 (fresh declaration `(1,0)` treated as placeholder).
- **Root cause in the design**: the predicate treats absence of a per-node semantic marker as "semantic width unknown", ignoring the authoritative parent layout. But the parent `top.m` is a semantic unpacked array with declared packed width `(1,0)` (`is_array=True`, `layout_source="semantic"`), and the child's width `(1,0)` matches it. Only 2-bit elements collide with the `(1,0)` sentinel; 4-bit write-only elements get `(3,0)` and step 3d classifies them as known bus, which is why the issue is invisible in 4-bit-array fixtures.
- **Required design fix (no graph-producer change; P-6 preserved)**:
  1. In §3.3 step 3b/3d, for an `array_element` child lacking a per-node semantic marker, resolve element packed width from the parent node's authoritative semantic layout (`layout_source=="semantic"` / `is_array` with declared packed width non-None and not itself unknown/placeholder). When the parent layout is authoritative and the width matches, classify the node as a known element bus (exact whole-target, `precision=bus`); emit `unknown_layout` only when parent layout is None/unknown/ambiguous or semantic width cannot be derived. (Alternatively, if the product decision is deliberately fail-closed for these write-only elements, the card must say so explicitly as an accepted behavior change; that would still contradict the "no false unknown" positive-control goal and require all fixture/N-5 updates. Parent-layout inheritance is the recommended fix.)
  2. Correct §2 probe row (line 207) and §15 wording: the semantic marker on `mem4[0]` is fixture-shape dependent, not universal.
  3. Add a write-only 2-bit unpacked element control to F-TYPED-EXACT-CONTROLS / F-ARRAY-MISSING and adjust N-5/§3.4 rows 7/10 so the control asserts `trace fanin 'top.m[0]'` exact bus drivers `[top.d]` dc=1 conflict none and claim `top.m[0] <- top.d` verified, with no `query_unknown`.

### P2

#### P2-1: §2 probe row overstates universal semantic marking of 2-bit unpacked array elements

Line 207 and §15 assert `logic [1:0] mem4 [0:3] -> top.mem4[0] width=(1,0) parent=top.mem4 extra={layout_source:semantic, ref_select:element, array_element:true}` as a general probe fact. Empirically this holds only for elements referenced/read in expressions (e.g. `assign o = mem4[...]` or a referenced element), not for write-only elements (probe above). Update the row to record both shapes (semantic marked read/referenced element vs unmarked write-only element with authoritative parent). Coupled to P1-1 but tracked separately as a documentation correctness issue.

#### P2-2: F-ARRAY-MISSING existing `mem[0]` exact control is fixture-shape sensitive

§3.4 row 10 and F-ARRAY-MISSING (lines 532, 1104) rely on "existing `mem[0]` semantic element bus exact control". If the fixture constructs `mem[0]` as a read/referenced element it passes; if it constructs a write-only element it hits P1-1. Pin the fixture shape in the card (or test both read and write-only elements) so the positive control cannot pass while the P1-1 shape fails.

## Prior r2 P1 and P2 Disposition Check

| Prior item | r3 state | Evidence |
|---|---|---|
| r2 P1-1: fresh `[1:0]`/`[3:0]` declarations misclassified `unknown_layout` | **Closed by design for named scenarios**; residual write-only `array_element` case is P1-1 (r3) above | §3.3 steps 3c/3d rewritten (lines 447-505); probes below reproduce fresh nodes with `parent=None`, `extra={}`, all legacy flags false, classified known whole bus; slice/range semantic marker known bus; internal packedmd `arr[1]` (parent non-None, extra `{}`) and output-port width-None remain unknown |
| P2-1 resolution/kind naming for existing UNKNOWN node | **Accepted / closed by design** | §3.2 resolution/kind naming rule (lines ~256-306): existing node keeps identity `exact/relative/segment_gap_accepted` + `precision="unknown"` + `query_unknown.kind` actual; `--bits`/impact use `unresolved_layout` + `resolved:null`; F-BITS-ARGS/F-PROFILE-PARITY aligned |
| P2-2 exact-row `coarse_fallback` wording | **Accepted / closed by design** | §3.4 exact-row rule: true only for exact bit/range query whose exact outcome contains a `semantic_node_precision` bus/constant graph node; false for whole-bus/empty/pure-bit and ALL UNKNOWN rows; never coexists with `query_unknown`; §3.6/§11/F-CONFIDENCE-UNKNOWN mirror |
| P2-3 closed claim `unknown_kind` enum | **Accepted / closed by design** | §3.4 numeric block + §3.6 verify row + §15: 21 QueryUnknown kinds + claim-only `{unresolved_endpoint, unverifiable}`; `unknown_kind == query_unknown.kind` when emitted; marker-only dynamic/function/runtime rows no `query_unknown` |
| P2-4 consistency reciprocity per-node UNKNOWN | **Accepted / closed by design** | §3.6 consistency row + §4.5 `query/consistency.py:93-147` update to outcome APIs depth=1, `excluded.unknown`, `unknown_nodes [{node,kind,reason}]`, violations only from both-exact nodes, status `violated > unknown > passed`, `coverage_complete=false`; F-CONSISTENCY-UNKNOWN |
| P2-5 covergroup consumer inventory + `--bits` kind naming | **Accepted / closed by design** | Code refs verified: `trace/core/query/covergroup.py:180` `info.drivers.extend(r.id for r in self._tr.trace_fanin(sid))`; `SamplingInfo:31-38`; `cli/core/semantic/covergroups.py:45-52` `_sampling_dict`. §3.6/§4.2/§8/§9 add `trace_fanin_outcome`, exact-only union, optional `SamplingInfo.query_unknown`, conditional `_sampling_dict` emission, explicit missing/error logging, never verified; `--bits` tokens aligned (`bit_unknown`, `packed_element_missing`, `array_element_missing`, `unresolved_layout`; removed `range_unknown`/`array_element_unknown`/`bit_base_fallback`) |
| P2-6 §3.3 3b explicit `layout_source=="unknown"` | **Accepted / closed by design** | §3.3 step 3a (line ~434): explicit authoritative unknown marker -> UNKNOWN `unknown_layout` regardless of leftover non-None width, never widened/backfilled; `has_authoritative_layout` semantic/unknown noted |
| P2-7 doc/schema/test-path nits | **Accepted / closed by design** | §9 path corrected to `sim/tests/unit/test_capabilities_bit_precision.py` (file exists); §3.7 paths per-mode null shapes, impact registry delta, QueryUnknown comment points to reason table |

## What Is Correct in r3

- Fresh top-level declaration controls are correct by rule and empirically match current graph facts (`/tmp/p215probe/probe_controls_r3.py`, fresh graph, all legacy flags false):
  - `logic [1:0] q` -> `width=(1,0) parent=None br=None extra={}`
  - `output logic [1:0] sel` -> `width=(1,0) parent=None extra={}`
  - `logic [1:0] fsm_state` (always_ff) -> `width=(1,0) parent=None extra={}`
  - `logic [3:0] w` -> `width=(3,0) parent=None extra={}`
- Placeholder/unknown negative controls remain sound:
  - internal packed multidim `top.arr[1]` -> `width=(1,0) parent='top.arr' br=None extra={}` -> placeholder context -> UNKNOWN `unknown_layout` (r3 correctly moved this from r2's inconsistent exact-bus claim to UNKNOWN)
  - output-port packed multidim `top.out_arr[1]` -> `width=None parent='top.out_arr' extra={}` -> UNKNOWN `unknown_layout` (even with direct edge)
  - semantic slice/range `top.a[1:0]` -> `width=(1,0) parent='top.a' br='[1:0]' extra={layout_source:semantic, layout_ref:'top.a[1:0]', ref_select:'range'}` -> known bus, not sentinel
  - scalar bit `top.a[1]` -> `width=(0,0) parent='top.a' pbs=pbe=1 br='[1]' extra={}` -> canonical bit
- r2 probes still hold: fresh `top.q`, `top.sel`, `top.fsm_state`, `top.w` exact/verified buses, no `query_unknown`; current CLI `trace fanin 'top.m[0]'` exact bus driver `[top.d]` dc=1 conflict none; claim verified.
- P2-1..P2-7 dispositions are concrete, reference real code/test locations, and are internally consistent with §3.2/§3.4/§3.6/§3.7/§4/§9.
- `PLAN.md` rev 48 / `CURRENT_TODO.md` / `docs/INDEX.md` are consistent with r3 pending delta re-review; `./svq-plan check` PASS; no source/test/tool changes in delta.

## Commands Run (read-only)

```text
git rev-parse HEAD
  dd4a266a65a7d0321ce8310ab025d645a9577ba6
git status --porcelain
  " M AGENTS.md" (pre-existing harness edit; no reviewer edits)
git show --stat --oneline HEAD
  4 files changed: CURRENT_TODO.md, PLAN.md, docs/INDEX.md, docs/dev/P215_4C_TYPED_FIRST_QUERY.md
git diff --stat 14c882cc HEAD | tail
  docs-only delta (design card + PLAN/CURRENT_TODO/INDEX; prior review artifact/ledger already at 14c882cc)
./svq-plan check
  PLAN.md check: PASS
ls -la sim/tests/regression/test_covergroup_query_api.py sim/tests/cli/test_verify.py sim/tests/unit/test_capabilities_bit_precision.py
  all exist (7388 / 5449 / 2365 bytes)
sed -n '170,190p' src/sv_query/trace/core/query/covergroup.py
  line 180: info.drivers.extend(r.id for r in self._tr.trace_fanin(sid))
sed -n '25,45p' src/sv_query/trace/core/query/covergroup.py
  SamplingInfo dataclass fields (drivers/missing) at lines 31-37
sed -n '40,60p' src/sv_query/cli/core/semantic/covergroups.py
  _sampling_dict at lines 45-52 (coverpoint/signal_raw/sampled/drivers/missing)
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe/probe_controls_r3.py
  fresh declarations/placeholders/slice controls as quoted in "What Is Correct"
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe/probe_wo_final.py
  write-only 2-bit element top.m[0] width=(1,0) parent=top.m extra={'array_element': True};
  parent top.m semantic array; all legacy flags False
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py trace fanin 'top.m[0]' \
  --file /tmp/p215probe/mem_writeonly2.sv --json --no-cache
  exact/bus/dc=1/conflict none/drivers ['top.d']/query_unknown None
env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 run_cli.py verify claim \
  --file /tmp/p215probe/mem_writeonly2.sv \
  --claim '{"type":"driver","signal":"top.m[0]","driver":"top.d"}' --json
  result.status = verified
```

No full canonical was run (design-only review, per instruction). No repository files were modified; only `/tmp/p215_4c_design_review3.md` was written (probe fixtures/scripts under `/tmp/p215probe/`).

## Implementation Gate

- **Status: BLOCKED / not open.** Target HEAD `dd4a266a` is a design-only revision; P1-1 (r3) is open. Per `CODE_REVIEW_PROTOCOL.md` P1 blocks implementation and merge.
- **To open the gate**: revise `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` to r4 fixing §3.3 step 3b/3d parent-semantic-layout inheritance for unmarked `array_element` children, correcting §2 probe row / §3.4 rows / N-5 / F-TYPED-EXACT-CONTROLS / F-ARRAY-MISSING and adding the write-only 2-bit unpacked element control; then an independent read-only delta re-review must close P0/P1 (P2-1/P2-2 should be batched into the same doc fix).
- **Once open (implementation phase)**: implement per r4 with target tests + affected regression + static gates only (no full canonical in intermediate rounds per the incremental-series instruction); P215.4c still requires independent WIP/closure review and its required gate before completion; full canonical remains deferred to P215.6.
