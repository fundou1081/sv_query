# P215.6 end-to-end acceptance evidence (2026-12-24)

Status: ACCEPTED at 3d56aad0; independent final review READY WITH CAVEATS P0=0/P1=0/P2=7; P215.6 closed.
Base for the P215.6 fix series: `c3eb65d3`.
Final full-canonical code tree: `3cf3972e` (subsequent commits are docs/evidence only).
Code/test/tool diff `c3eb65d3..3cf3972e`: `bd2c263176afea929c016f283ed0e93d7301cd743bafb1c29f36694ea7c2e9fb`.
Full diff including docs: `37f0bbf2b9856cf0c4de65426f55487fab10157b2b48e9ae1200552d9d632de3`.

## E. Full canonical (run 4)

- Command: `SVQ_GATE_BASE=c3eb65d3 bash tools/run_gates.sh`
- Pytest: **4469 pass / 0 fail / 126 deselected**, 35 subtests passed, 755.53s (12:35)
- Static gates (mypy, docs, command surface, graph fingerprint, plan/ledger, CRAP, lint): all pass
- Graph fingerprint: `0c472271130e`
- Log: `gate_p215_6_final.log`, sha256 `e615315f6a9add30bbf0b61750c7df97bd378dcee0b1eadf757064f611dfa1ea`
- Triage reconciliation: run2 4434 pass / 177 fail -> F1–F9 and canonical triage fixes -> run4 4469 pass / 0 fail. All 177 reds are fixed or re-pinned with evidence; gate no skip/xfail.

## A. GPGPU pinned corpus smoke

- Pinned commit: `ca3817b4f19e8cadedbf68ccb3e6bb8fd2bf4285`
- Result: **ok=true**, modules **34**, nodes **200252**
- Checks: `stats_ok=true`, `cta_bus_control=true` (precision bus, dynamic_index false, dynamic_control true), `ev_unknown_data=true` (precision unknown, dynamic_index true)
- JSON: `p215_6_gpgpu_smoke.json`, sha256 `9cea6793c3b3da4719e8835945c4257d763df8d838fc34a1a8a87cf570cdd1f2`

## B. Scope matrix

- `sim/tests/unit/test_p211_scope_contract.py`: **19 pass / 0 failed / 0 xfailed / 0 skipped**
- Log: `p215_6_acceptance_b.log`, sha256 `ae407aef79a7a21c486b404dc011df986371edaec6d23f4e81463364d52e3a9e`

## C. CLI bit-layout probes (all exact)

| query | expected driver | actual |
|---|---|---|
| `xtop.iy[7]` | `xtop.ia[2]` | exact |
| `ztop.iy[7]` | `1'b0` | exact |
| `ttop.iy[2]` | `ttop.ia[2]` | exact |
| `ltop.y[1]` | `1'b1` | exact |
| `ltop.y[2]` | `1'b0` | exact |
| `ltop.r[3]` | `ltop.b[1]` | exact |
| `ltop.r[0]` | `ltop.b[0]` | exact |

All seven probe JSONs are `ok=true`; checker `C_ALL_EXACT=true` over the seven driver sets.

## D. Architecture / census

- D1 no `EdgeKind.DRIVER` in `bit_expansion.py`: grep exit 0 (no hit)
- D2 no `is_target_edge(` / `target_cutover(` / `SVQ_P214_LEGACY_ORACLE` in `src/` or `tools/`: grep exit 0 (no hit)
- D3/D4 combined run: **51 pass**: 25 in `test_p215_3_2g_legacy_deletion.py`, 26 in snapshot v2/JSON tests
- D3/D4 log: `p215_6_acceptance_d.log`, sha256 `c735a73adccfcd3681a76ba8075ff8f5ec2e849fc9ebb5bbeca738a6626933e4`

## Versions

snapshot 2.0; graph schema 2.0; CACHE_VERSION 5.29; GRAPH_SEMANTICS_VERSION 85; IR_VERSION 3.

## Known non-blocking residuals

Residual P2s from the F1–F9 WIP reviews remain owned in the acceptance card and review
artifacts (hardening/negative controls, scanner/c2 comment cleanups, C-243 wording).
They do not change the acceptance facts above.

Final independent acceptance review: `docs/validation/reviews/2026-12-24_3d56aad0_p215_6_final_acceptance.md` (sha256 4a94183d…; READY WITH CAVEATS P0=0/P1=0/P2=7; safe to close P215.6 and P215 root).
