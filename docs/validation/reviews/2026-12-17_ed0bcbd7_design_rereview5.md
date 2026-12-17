# P215.4c Design Delta Re-Review — Round 5

- **Reviewer**: independent read-only worker `p215-4c-review-local` (isolated worktree, own session; no repo files edited)
- **Model**: IQ3_S (Strata Local, provider `strata-local`)
- **Target HEAD**: `ed0bcbd79a480e753452e634fcda967307e160c1` — `docs(p215): revise 4c design to r5` (parent `501a335b`)
- **Artifact under review**: `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` (r5, 201827 bytes, 2067 lines)
- **Delta scope** (`git diff --numstat d7c282b8 HEAD`): `CURRENT_TODO.md` 2/2, `PLAN.md` 31/11, `docs/INDEX.md` 2/1, design card 437/176, `PROCESS_LEDGER.jsonl` 1, r4 review artifact 175/0. **No source/test/tool changes.**
- **Prior state**: r4 at `d7c282b8` NOT READY P0=0/P1=1/P2=2 (`/tmp/p215_4c_design_review4.md`, recorded at `docs/validation/reviews/2026-12-17_d7c282b8_design_rereview4.md`)

## Verdict

**READY WITH CAVEATS — P0=0, P1=0, P2=3.**

r4 P1-1 (fresh 2-bit packed struct member classified `unknown_layout`) is **closed** by r5 §3.3 step 3b.3 typed `packed_member` resolution plus removal of the blanket `parent is not None` placeholder predicate in step 3d. r4 P2-1 (nested multi-dimensional write-only unpacked elements) is **closed** by the generalized 3b.2 parent-chain inheritance, and r4 P2-2 (positive-control shape coverage) is **addressed** by the new F-PACKED-MEMBER row and the packed-member / nested 2D-3D / parented-slice controls pinned in F-TYPED-EXACT-CONTROLS, F-ARRAY-MISSING, F-NAME-NONBIT, F-PROFILE-PARITY, F-BITS-ARGS, N-5, N-17 and §3.4 rows 6/7/9/10/14. All new findings are P2 (unpinned adjacent shapes and one probe-row inaccuracy); none reopens the false-unknown axis for the shapes the card pins. Implementation gate can open.

## Prior r4 Findings — Disposition Check

| Prior item | r5 state | Evidence |
|---|---|---|
| r4 P1-1: `top.s.f` (`width=(1,0)`, `parent=top.s`, `extra={packed_member:true}`) classified `unknown_layout` by the `parent is not None` placeholder predicate | **Closed by design (verified against graph facts)** | §3.3 step 3b entry (line 454-457) now admits typed `packed_member` nodes and states "No unmarked node with `parent is not None` ALONE enters this step"; step 3b.3 (lines 514-538) classifies a complete typed member as known member bus / known bit; step 3d placeholder predicate is rewritten as a CLOSED list (lines 563-586) whose only parent-based shape is (vi) the bit-metadata-less packedmd residual; `parent is not None` is explicitly "NOT placeholder context". My probe reproduces the metadata the rule assumes: `top.s.f w=(1,0) parent='top.s' br='[2:1]' pbs=2 pbe=1 extra={'packed_member': True}` (read **and** write-only fixtures), `top.s.g w=(0,0) br='[0]' pbs=pbe=0 packed_member`, nested packed `top.s.i w=(2,0) br='[4:2]' pbs=4 pbe=2` → `top.s.i.f w=(1,0) br='[2:1]' pbs=2 pbe=1`. Applying 3b.3 to these facts yields KNOWN (bus / bit), matching current CLI: `trace fanin top.s.f` → `res=exact prec=bus cf=False dc=1 conf=none drivers=[top.d]`, claim `top.s.f <- top.d` verified; `top.s.i.f` exact bus `[top.d]`; `top.s.g` exact bit dc=1. Internal packedmd negative is preserved by (vi): `top.arr w=(7,0) extra={}`, `top.arr[1] w=(1,0) parent=top.arr br/pbs/pbe=None extra={}` → chain has no `is_array`/semantic root → `unknown_layout` |
| r4 P2-1: nested (multi-dim) write-only unpacked elements unmarked and swallowed by placeholder context | **Closed by design** | §3.3 3b.2 (lines 470-509) walks the parent chain through structural wrappers (existing, `layout_source!="unknown"`, no bit-select metadata, `array_element` OR `ref_select=="element"` OR unmarked width-None wrapper, numeric intermediate width == root width) to an authoritative root (`is_array` truthy OR `layout_source=="semantic"`, numeric non-None declared width) and requires target width == root declared width. My probes reproduce the pinned chain shapes exactly: 2D write-only `top.m (1,0) {is_array}` → `top.m[0] w=None {array_element}` → `top.m[0][0] w=(1,0) extra={}`; 3D write-only adds `top.m[0][0] w=None extra={}` wrapper before the (1,0) leaf; 2D/3D read variants show semantic-marked intermediates/leaves. Current CLI for these leaves: `res=exact prec=bus dc=1 conf=none drivers=[top.d]` with `coarse_fallback=True`; the card explicitly pins `coarse_fallback false` as the r5 target and records the current `true` as the legacy bracket heuristic (F-ARRAY-MISSING, F-TYPED-EXACT-CONTROLS, §17) |
| r4 P2-2: positive-control shape coverage not pinned for member / nested shapes | **Closed by design (with residual shape gaps → new P2-2/P2-3 below)** | New §7 row F-PACKED-MEMBER (line 1271) pins packed read+write-only member, nested packed member, packed bit member, unpacked struct member, struct-array member and keeps internal packedmd `top.arr[1]` as negative ("must become unknown_layout"); F-TYPED-EXACT-CONTROLS (line 1273), F-ARRAY-MISSING, F-NAME-NONBIT, F-PROFILE-PARITY, F-BITS-ARGS, F-PACKEDMD-PRECISION, N-5 (line 1294), N-17, §9 unit rows and §10 C4/C6/C11 all list the same shapes; §13 adds D16 and extends D9/D15 |
| r2 P2-1..P2-7, r3 P2-1/P2-2 | **Accepted / unchanged** | §14/§15/§16 marked historical; re-checked §3.2 reason table (line 409), §3.4 rows, §3.6, §3.7, §4.4 — no regressions introduced by the r5 rewording |

## Findings

### P0

None.

### P1

None new. The r4 false-unknown axis is closed for every shape the card pins, and I found no pinned-shape classification that contradicts the observed graph/CLI facts (see "What is correct" below).

### P2

#### P2-1: nested **unpacked** struct members are rejected by the 3b.3 parent-bounds check (new exact→unknown on the same axis, narrow shape)

- **Card rule** (§3.3 3b.3, lines 524-530; D16 line 1679): "if parent declared width is known numeric non-None, member span `[min(pbs,pbe), max(pbs,pbe)]` is within parent offsets `0..abs(parent_msb-parent_lsb)`"; width-length must equal span length.
- **Observed** (`/tmp/p215probe_r5/risk.txt`, fixture `typedef struct { logic [1:0] f; logic g; } su_t; typedef struct { su_t i; logic z; } ou_t; ou_t s; always_comb s.i.f=d;`):
  ```text
  top.s      w=None  parent=None      extra={}
  top.s.i    w=(0,0) parent=top.s     br='[-1:0]' pbs=-1 pbe=0 packed_member
  top.s.i.f  w=(1,0) parent=top.s.i   br='[1:0]'  pbs=1  pbe=0 packed_member
  top.s.i.g  w=(0,0) parent=top.s.i   br='[2]'    pbs=2  pbe=2 packed_member
  top.s.z    w=(0,0) parent=top.s     br='[3]'    pbs=3  pbe=3 packed_member
  ```
  Producer source: `src/sv_query/trace/core/semantic/exprs_drivers.py:1132-1167` (`_packed_members_of_type` uses `bitWidth`/`bitOffset`, which are 0 / −1 for unpacked-struct members) and `src/sv_query/trace/core/builder/passes/struct_layout.py:238-262`.
- **Consequence under r5 as written**: `top.s.i` fails the width/span equality (1 vs 2) → `unknown_layout`; its child `top.s.i.f` — whose own metadata is complete and self-consistent — fails the parent-bounds check (span [0,1] vs parent offsets 0..0) → `unknown_layout`. Current CLI for that child: `res=exact prec=bus bf=False cf=False dc=1 conf=none drivers=[top.d]` (claim already `unknown`/`unverifiable`). So a correct exact bus becomes an explicit unknown purely because the *parent* member metadata is degenerate.
- **Why P2, not P1**: the shape is nested-unpacked-in-unpacked (not pinned anywhere in the card), the driver/claim side is already unknown today, and the root defect is a graph-producer metadata bug (owned by P215.4d).
- **Required design fix** (batch, no re-review needed unless wording changes the pinned rules):
  1. Apply the parent-bounds check only when the parent is a *validated* packed aggregate: require parent `width` length ≥ 1 **and** parent `pbs/pbe` non-negative **and** parent own span consistent; otherwise treat the parent width as absent (accept the child on its own complete metadata) or classify `packed_member_unknown_mapping` rather than `unknown_layout`.
  2. Pin the nested-unpacked-struct shape in F-PACKED-MEMBER (positive for `top.s.i.f` if the rule is relaxed, or an explicit negative control with the reason), and register the `bitWidth==0 / bitOffset==-1` producer defect in §5/§12 as a P215.4d residual so implementation cannot "fix" it by loosening all member checks.

#### P2-2: struct-array member control is shape-fragile — the read variant of `top.s[0].f` has `width=None` and is UNKNOWN under r5

- **Card claims** (§2 line 219; F-PACKED-MEMBER line 1271): struct array `s_t s [0:3]; always_comb s[0].f=d` gives `top.s[0] w=(2,0) {array_element}` and `top.s[0].f width=(1,0) parent=None extra={}` → "ordinary unmarked 2-bit whole bus".
- **Observed** (`/tmp/p215probe_r5/probe_arr_member.py`, `/tmp/p215probe_r5/r5_struct_arr_wo.sv` and `r5_struct_arr_rw.sv`):
  - write-only-only (card fixture): `top.s[0].f w=(1,0) parent=None br=None extra={}` ✓ card accurate.
  - **same node id with a read added** (`assign o = s[0].f;`): `top.s[0].f w=None parent=None extra={}`; current CLI `res=exact prec=bus cf=False drivers=[top.d]` (with the `driver_count=0` quirk) and claim `unknown`/`unverifiable`.
- **Consequence under r5 as written**: the read variant hits "width None → unknown_layout" (line 556). The card generalizes the write-only measurement as the shape's layout and pins only that one fixture — the same fixture-shape trap the r3 review closed for 1D array elements (r3 P2-2).
- **Required fix**: pin **both** shapes (write-only-only and read+write) in F-PACKED-MEMBER with the intended verdict, state explicitly whether the read shape is accepted as `unknown_layout` (fallback removal) or must stay exact, and correct the §2 row wording so it is scoped to the write-only fixture.

#### P2-3: unpinned adjacent member/array shapes and one probe-row inaccuracy in the negative-control set

1. **Mixed unpacked-array-of-packed-multidim** (`logic [1:0][3:0] p [0:1]; always_comb p[0][0]=d;`): observed `top.p w=(7,0) {is_array}` → `top.p[0] w=(7,0) {array_element}` → `top.p[0][0] w=(1,0) parent=top.p[0] extra={}`. Under 3b.2 the target-vs-**root** width equality (7 bits) fails → `unknown_layout` (current CLI exact bus `cf=True`). Direction is correct (this is the packedmd placeholder axis), but nothing in §7 pins it, so an implementer "fixing" nested arrays by comparing against the *nearest ancestor* width would also swallow the internal `top.arr[1]` negative. Add it to F-PACKEDMD-PRECISION / F-ARRAY-MISSING negatives and state that the equality is against the authoritative **root** width.
2. **Packed union** (`typedef union packed { logic [1:0] f; logic [1:0] g; } u_t;`): observed `top.u w=(1,0)`, `top.u.f` and `top.u.g` both `br='[1:0]' pbs=1 pbe=0 packed_member` (overlapping spans). r5 3b.3 accepts both as member buses; the card never mentions unions. Pin one control (accept or reject) so the shared resolver has an oracle.
3. **Generate-scope declaration** (`for (genvar i...) begin : g logic [1:0] q; end`): observed `top.g[0].q w=(1,0) parent=None extra={}` → known 2-bit bus under 3d (correct, and it proves the removal of the blanket parent predicate does not break scope names). Not pinned; §7 mentions only `g[0]` as a non-bit name control (F-NAME-NONBIT). Add the `top.g[0].q` exact control.
4. **Probe-row inaccuracy**: the §2/F-PACKEDMD-PRECISION output-port row still says the packed-multidim element of an output port is `width=None`. At this HEAD, for `output logic [1:0][3:0] arr; always_comb arr[1]=x;` I observe `top.arr[1] w=(1,0) parent=top.arr br/pbs/pbe=None extra={}` (the width-None shape appears in other output-port variants, e.g. `top.s[0][0]` inside a 2D struct array). The verdict is unchanged (`unknown_layout` via residual (vi) / width None), but the row should be scoped to the fixture that actually produces width None so the F-PACKEDMD-PRECISION negative control is executable.

## What Is Correct in r5

- **r4 P1 fix is real and metadata-accurate.** Every packed-member fact in §2/§17 reproduces byte-for-byte at `ed0bcbd7` (flat packed struct read + write-only, nested packed struct, packed bit member, flat unpacked struct, write-only struct array), and each one passes the 3b.3 validity checks (width length == span length, span inside `0..abs(parent_msb-parent_lsb)`, or parent width None for unpacked structs).
- **Blanket `parent is not None` placeholder is gone everywhere**, consistently: §3.3 3d (lines 563-586), §3.2 reason row (line 409), §3.4 rows 7/14 and P-1 preconditions (lines 686-696), §3.7 whole-endpoint text (line 849), §3.8 I5/I7/F3 (lines 916/958), §4.4 `node_precision` replacement row (line 1055), §5 3.3b row (line 1141), N-5 (line 1294), D9/D15/D16 (lines 1643-1687). The only remaining `parent is not None` occurrences are the negations, the legacy-snapshot guard table (§3.5, lines 784/787 — unchanged, correct) and the historical §15 block.
- **Parented-slice exemption is factually right**: `logic [7:0] w; always_comb w[1:0]=d;` → `top.w[1:0] w=(1,0) parent=top.w br='[1:0]' pbs=0 pbe=1 extra={}`; current CLI `res=exact prec=bus cf=False drivers=[top.d]`, claim `top.w[1:0] <- top.d` **verified** (and the card honestly records the `dc=0` stats quirk). Without r5 this node would have been placeholder-swallowed by the r4 predicate.
- **Unpacked-struct claim attribution is correct**: current `verify claim top.s.f <- top.d` on an unpacked struct returns `status=unknown reason="declaration layout is unknown"` because `_node_layout_unknown` walks the parent chain and trips on the parent's `width=None` (`src/sv_query/trace/core/query/verification.py:193-210`, reason at `:398-408`). The card's "legacy parent width-None guard removed by the shared layout authority" description matches the code, and the change is unknown→verified on a genuine RTL fact (`s.f = d`, 2-bit driver).
- **Nested array chains**: 2D/3D write-only and read shapes in §2 match the graph exactly (including the width-None intermediate in the write-only-only 2D case and the width-None unmarked wrapper in 3D), and the semantic-marked nested read leaves are routed through 3b.1/3c as documented.
- **Negative controls hold**: internal packedmd `top.arr[1]` currently `res=exact prec=bus cf=True drivers=[top.x]` and its claim is currently **verified**; the card turns both into `unknown_layout` (the intended fallback removal), and its (vi) shape is closed to "unmarked, bit-metadata-less, no typed authority, no authoritative root".
- **No new false unknowns in the corpora I could run.** A reference implementation of §3.3 3b/3d applied to every node of `sim/tests/pyslang_type_fixtures/type_taxonomy.sv` (534 nodes) and `sim/tests/integration/dataflow_fixtures/sync_fifo.sv` (28 nodes) and `sim/tests/fixtures/json_contract/types.sv` (7 nodes) produced zero flips among member/element buckets (26 `member_bus` known, 1 `semantic_element`, 4 `semantic_marker`); the only flip is `type_taxonomy.entry_t` (`SIGNAL`, `width=None`, `parent=None`), a typedef-artifact node whose `width None → unknown_layout` verdict is exactly the card's stated rule.
- **Process/doc state**: `./svq-plan check` → `PLAN.md check: PASS`; `PLAN.md` records the r4 review and the r5 revision (lines 374-390) plus the P215.4d leaf; `CURRENT_TODO.md`/`docs/INDEX.md` updated to r5 and the r4 artifact is indexed; r4 review text is unmodified in `docs/validation/reviews/`.

## Commands Run (read-only)

```text
git rev-parse HEAD
  ed0bcbd79a480e753452e634fcda967307e160c1
git log --oneline -4
  ed0bcbd7 docs(p215): revise 4c design to r5
  501a335b docs(p215): record 4c design re-review r4
  d7c282b8 docs(p215): revise 4c design to r4
git diff --numstat d7c282b8 HEAD          # docs-only delta (design card 437/176)
git status --porcelain                    # " M AGENTS.md" (pre-existing harness edit; no reviewer edits)
wc -c -l docs/dev/P215_4C_TYPED_FIRST_QUERY.md   # 201827 bytes / 2067 lines
./svq-plan check                          # PLAN.md check: PASS

env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$HOME" PYTHONPATH="$PWD/src" \
  /Users/fundou/miniconda3/bin/python3 /tmp/p215probe_r5/probe_meta.py
  # 24 inline shapes: packed struct read/wo, nested packed, packed bit member,
  # unpacked struct read/wo, packed union, struct array (read variant),
  # unpacked-array-of-packed-mdim, 2D/3D wo+rw, nested scalar array,
  # parented slice, packedmd internal/output, bit-of-element 1D/2D,
  # slice-of-element, typedef array, packedmd 3D internal, generate scope,
  # struct assign — metadata as quoted in findings
env -i ... python3 /tmp/p215probe_r5/probe_arr_member.py
  # r5_struct_arr_wo.sv: top.s[0].f w=(1,0) parent=None extra={}
  # r5_struct_arr_rw.sv: top.s[0].f w=None  parent=None extra={}
env -i ... python3 /tmp/p215probe_r5/probe_risk.py
  # pmd_arr_wo / pmd_arr_rw / unpacked_arr_member_wo / struct_arr_nested_wo /
  # unpacked_struct_nested_wo (degenerate br='[-1:0]' pbs=-1 parent metadata)
env -i ... python3 /tmp/p215probe_r5/cli_r5b.py
  # trace fanin rows: top.s.f (rw+wo) exact/bus/cf=False/dc=1/[top.d];
  # top.s.i.f exact bus; top.s.g exact bit dc=1; unpacked top.s.f exact bus;
  # top.s[0].f exact bus (dc=0 quirk, wo and rw); top.w[1:0] exact bus cf=False;
  # top.m[0][0] (2D wo) exact bus cf=True; top.m[0][1] (2D rw) exact bus cf=True;
  # top.m[0][0][0] (3D wo) exact bus cf=True; top.arr[1] exact bus cf=True [top.x];
  # nested unpacked top.s.i.f exact bus [top.d]
env -i ... python3 /tmp/p215probe_r5/claims_r5.py
  # claim top.s.f <- top.d (packed rw/wo) verified; top.s.g verified;
  # top.w[1:0] <- top.d verified; top.s[0].f wo verified / rw unknown(unverifiable);
  # unpacked struct top.s.f unknown "declaration layout is unknown";
  # nested unpacked top.s.i.f unknown; top.arr[1] <- top.x currently verified
env -i ... python3 /tmp/p215probe_r5/scan2.py            # r5 reference classifier vs node_precision
  # type_taxonomy.sv 534 nodes: 0 member/element flips; 1 width-None typedef SIGNAL flip
  # sync_fifo.f 28 nodes, types.sv 7 nodes: 0 flips
# industrial filelists (opentitan_tlul.f, openTitan_prim_fifo_sync.f) skipped:
#   SVQ_OPENRTL_ROOT not set in this clean env
```

No full canonical was run (design-only review, per instruction). No repository files were modified; only `/tmp/p215_4c_design_review5.md` was written (fixtures/scripts under `/tmp/p215probe_r5/`).

**Review limitations (stated, per definition of done)**: external industrial corpora were unavailable (`SVQ_OPENRTL_ROOT` unset), so the breadth check covers `type_taxonomy.sv`, `sync_fifo.sv`, `json_contract/types.sv` and ~30 inline shapes rather than the full canonical corpus; `trace profile` output rows were not captured for the new member controls (the profile contract was reviewed by text only, as in r4). These limit breadth-of-coverage confidence for P2-3, not the P1-closure conclusion.

## Implementation Gate

- **Status: OPEN (ready with caveats).** No open P0/P1 at `ed0bcbd7`; P215.4c may start implementation per `docs/dev/CODE_REVIEW_PROTOCOL.md`.
- **Batch into the same r6 doc pass (no re-implementation block)**: P2-1 bounds-check refinement + nested-unpacked-struct control + P215.4d producer-residual registration; P2-2 pin both `top.s[0].f` shapes and scope the §2 row to its fixture; P2-3 add the mixed unpacked/packed-mdim negative, packed-union control, `top.g[0].q` scope control, and correct the output-port packedmd `width=None` row so its fixture actually produces width None.
- **Carry into implementation**: keep the F-PACKEDMD-PRECISION internal `top.arr[1]` negative (currently exact bus **and** claim verified — an intentional known→unknown change that will need golden/test acknowledgment), and the `coarse_fallback false` target for nested element exact rows.
- **Gates during implementation**: targeted tests + affected regression + static gates only (no repeated full canonical for an incremental leaf); P215.4c still requires an independent WIP review and a frozen-tree closure review with no open P0/P1; full canonical remains deferred to P215.6 (N-15/C10).
