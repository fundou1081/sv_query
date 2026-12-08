# GPGPU M — sv_query real-debug scenarios (2026-12-07)

Corpus: [ai4chipc/gpgpum](https://github.com/ai4chipc/gpgpum), RTL under
`gpgpu-p4/rtl`. Local read-only clone at `/tmp/gpgpum`; filelist built from
`gpu_config_pkg.sv` + common/control/core/execution/interconnect/memory/monitor/
top + `technology/generic` (the asic/fpga SRAM variants define the same module
names and were excluded).

```text
sv_query stats: ok=true, 34 modules, 10232 nodes, 23238 edges, elaboration_errors=[]
```

All commands run from `/tmp/gpgpum/gpgpu-p4` with:

```bash
python3 /path/to/sv_query/run_cli.py <cmd> \
  --filelist /tmp/gpgpum-check/gpgpu.f --json
```

## 1. Why does the scoreboard report a hazard?

```bash
sv_query drivers 'gpu_top.g_core[0].u_core.u_issue.u_sb.hazard' \
  --depth 1 --filelist ... --json
```

Result (`.result.signals[0]`):

```text
precision=unknown, count=3
1'b0 (constant)
pend_int_q condition:
  (chk_used_a && chk_type_a == RT_INT && chk_reg_a != 5'b0) ||
  (chk_used_b && chk_type_b == RT_INT && chk_reg_b != 5'b0) ||
  (chk_used_c && ... ) || (chk_used_d && ...)
pend_fp_q condition:
  (chk_used_a && chk_type_a == RT_FP) || ... (four operands)
```

Evidence:

```bash
sv_query trace evidence 'gpu_top.g_core[0].u_core.u_issue.u_sb.hazard' ...
```

```text
rtl/core/gpu_scoreboard.sv:62-72
always_comb begin
  hazard = 1'b0;
  if (chk_used_* && type==RT_INT && reg!=0) hazard |= pend_int_q[warp][reg];
  if (chk_used_* && type==RT_FP) hazard |= pend_fp_q[warp][reg];
end
assignment_authority=semantic, verification_basis=assignment
```

Claims:

```bash
sv_query verify claim --claim '{"type":"driver","signal":"...u_sb.hazard","driver":"...u_sb.pend_int_q","transitive":false}' ...
# verified
# same for pend_fp_q -> verified
```

Proves: hazard is the OR of four operand scoreboard checks, split by INT/FP
pending tables. Does not prove timing (when `pend_*` is set/cleared); that needs
waveform/simulation.

## 2. Is an L1D request bypassing the cache?

```bash
sv_query drivers 'gpu_top.g_core[0].g_l1d.u_l1d.ev_bypass' \
  --depth 1 --filelist ... --json
sv_query trace evidence '...ev_bypass' ...
sv_query verify claim --claim '{"type":"driver","signal":"...ev_bypass","driver":"...s_req","transitive":false}' ...
```

```text
drivers: acc, s_req (count=2; precision=unknown)
evidence: rtl/memory/gpu_cache_l1.sv:496
  assign ev_bypass = acc && !cacheable(s_req);
verify: verified
```

Proves: `ev_bypass` is a combinational function of request acceptance and
`cacheable()`, not a PMU-only counter. Does not prove the numerical bypass rate;
that requires simulation/PMU counters (`phase6_report` documents the intended
write-through/no-write-allocate policy).

## 3. Does `cta_done_count` mean “done now” or “done register”?

```bash
sv_query trace evidence 'gpu_top.u_dispatch.cta_done_count' ...
sv_query verify claim --claim '{"type":"driver","signal":"gpu_top.u_dispatch.cta_done_count","driver":"gpu_top.u_dispatch.done_now","transitive":false}' ...
```

```text
evidence: rtl/control/gpu_cta_dispatch.sv:108
  assign cta_done_count = cta_done_q;
status: contradicted
counterevidence.actual_drivers = [gpu_top.u_dispatch.cta_done_q]
```

Proves: the visible counter is the registered count, not the pulse. Does not
prove the increment condition; query `drivers ...cta_done_q` next.

## 4. Does launch `start_pc` reach the core?

```bash
sv_query trace profile --batch 'gpu_top.u_dispatch.start_pc,gpu_top.start_pc,gpu_top.g_core[0].u_launch.start_pc' ...
sv_query loads 'gpu_top.u_dispatch.start_pc' ...
sv_query dataflow analyze gpu_top.u_dispatch.start_pc 'gpu_top.g_core[0].u_launch.start_pc' ...
```

```text
trace profile: all three resolve exactly
loads: u_dispatch.start_pc -> gpu_top.start_pc (dynamic_index=true)
dataflow: is_reachable=false, search_status=complete, paths_count=0
```

Interpretation: at the module/port level the start PC is connected, but the
static directed dataflow does not cross the launch register/control boundary.
`is_reachable=false` here is not proof that launch never samples the start PC;
`rtl/control/gpu_cta_launch.sv` samples `start_pc` into `pc_q` on launch.
This is a real graph boundary to cross-check with `connections`/waveform, not an
RTL bug claim.

## Reproducible corpus

See `GPGPUM_CORPUS_2026-12-08.md` and `tools/gpgpum_corpus.py` for the pinned
fetch/filelist/smoke recipe (P208.4).

## Agent-worker experience

A standalone OpenCode worker was given the same corpus and 20 minutes to produce
scenarios. It successfully ran `stats`, scoreboard, L1D ports and profile
queries, but did not converge: it repeatedly mixed up `paths`/`dataflow` argument
forms and treated `signal id not found` as a reason to try more variants. It was
stopped at the deadline without a final report.

Onboarding implication: the worker's shell quoting repeatedly produced a
single combined signal id, and it treated `signal id not found` as a reason to
try more variants instead of resolving the ids first with
`graph nodes --match`. The command docs/examples should show the exact
`graph nodes --match` step before `paths`/`dataflow`, and error hints should
point to that resolution step. This is a candidate for the P205.5 runbook
refinement.
