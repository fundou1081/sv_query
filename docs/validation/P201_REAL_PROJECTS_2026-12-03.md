# P201.1 real-project closure — 2026-12-03

Tool: `tools/run_real_project_gate.py` (read-only; no user RTL is modified).
External RTL root: `$SVQ_OPENRTL_ROOT` (default `~/my_dv_proj/openrtl`).

| Project | Nodes | Edges | data edge checked | drivers | loads | path | dataflow | claim | connection |
|---|---:|---:|---|---|---|---|---|---|---|
| picorv32 | 2530 | 4606 | `mem_axi_bvalid -> mem_ready` | pass | pass | 1 hop | pass | verified | pass |
| SERV | 2282 | 4297 | `rf_ram_if.i_wreq -> o_ready` | pass | pass | 1 hop | pass | verified | pass |
| CVA6 MMU subset | 13293 | 22192 | `u_mmu.flush_i -> i_ptw.flush_i` | pass | pass | 1 hop | pass | verified | pass |
| darkriscv | 269 | 517 | `RES -> XRES` | pass | pass | 1 hop | pass | verified | unknown |

The CVA6 entry is the portable real `cva6_mmu` subset archived at
`docs/validation/p187_cva6_2026-11-19/fl_c2_fix.f`; the full upstream
`cva6.f` remains unusable because the local corpus lacks generated files and
vendored submodules (`hpdcache_typedef.svh`).

Explicitly skipped, with reasons:

```text
openofdm_tx : missing generated openofdm_tx_pre_def.v and upstream
              use-before-declaration; external corpus incomplete
neorv32     : upstream RTL is VHDL; pyslang v11 cannot compile VHDL
```

Reproduce:

```bash
SVQ_OPENRTL_ROOT=$HOME/my_dv_proj/openrtl \
  python3 tools/run_real_project_gate.py \
  --out docs/validation/P201_REAL_PROJECTS.json
```

Canonical JSON result: [P201_REAL_PROJECTS.json](P201_REAL_PROJECTS.json).
