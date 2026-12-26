# sv_query 文档索引 (DOCS INDEX)

> **唯一文档入口** — 所有文档从本文件进入;新增文档必须在本文件登记
> (由 `tools/check_docs.py` 强制检查)。
> **最后整理**: 2026-11-21（公开仓库裁剪；历史记录已移入私有归档）。

---

## 📌 当前基线 (单一真相源 — 计数只写在这里)

| 项 | 值 | 说明 |
|---|---|---|
| 源码规模 | 207 文件 / 68,853 行 | `find src -name "*.py"`（2026-12-20 实测） |
| 测试规模 | 612 测试文件 / 93,369 行 + 196 SV fixture | `find sim/tests -name "*.py"` / `-name "*.sv"` / `-name "*.v"`（2026-12-17 实测） |
| 全量 (canonical) | **4883 passed / 0 failed / 126 deselected** ✅ (`sim/tests/`, `-m "not opensource"`; 35 subtests) | **2026-12-27 P224 full canonical pass**: static gates all pass; graph fingerprint 8343bebc3304; cache 5.29 / graph semantics 90 / snapshot 2.0; closure evidence [validation/reviews/2026-12-27_d2691f67_p224_closure.md](validation/reviews/2026-12-27_d2691f67_p224_closure.md); prior baselines 4845 passed; 4746 passed; 4703 passed; 4508 passed; 4469 passed; 4158 passed; prior P215.6 evidence [validation/P215_6_ACCEPTANCE_EVIDENCE.md](validation/P215_6_ACCEPTANCE_EVIDENCE.md) |
| [validation/2026-12-24_P215_POST_CLOSURE_DOC_AUDIT.md](validation/2026-12-24_P215_POST_CLOSURE_DOC_AUDIT.md) | **P215 post-closure doc audit**: stale status/version/limits/session op docs corrected; functional CLI spot checks pass |
| [validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SUMMARY.md](validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SUMMARY.md) | **post-P215 independent audit**: 4 workers; P0=1 (ascending width-mismatch), P1=6, P2=24; needs follow-up fix |
| [dev/P215_POST_CLOSURE_AUDIT_ISSUES.md](dev/P215_POST_CLOSURE_AUDIT_ISSUES.md) | **post-P215 audit issue register**: P0=1/P1=6/P2=24; P217 current fix leaf |
| [validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SNAPSHOT.md](validation/2026-12-24_P215_POST_CLOSURE_AUDIT_SNAPSHOT.md) | **post-P215 audit (snapshot/IR/cache)**: P0=0 P1=1 P2=5; graph payload roundtrip loses legacy provenance |
| [validation/2026-12-24_P215_POST_CLOSURE_AUDIT_QUERY.md](validation/2026-12-24_P215_POST_CLOSURE_AUDIT_QUERY.md) | **post-P215 audit (query)**: P0=1 P1=1 P2=5; ascending width-mismatch reversed mapping; dynamic claim false verified |
| [validation/2026-12-24_P215_POST_CLOSURE_AUDIT_CLI.md](validation/2026-12-24_P215_POST_CLOSURE_AUDIT_CLI.md) | **post-P215 audit (CLI/session)**: P0=0 P1=2 P2=9; session checks=[] false verified, unknown target parity, doc/contract mismatches |
| [validation/2026-12-24_P215_POST_CLOSURE_AUDIT_INVARIANTS.md](validation/2026-12-24_P215_POST_CLOSURE_AUDIT_INVARIANTS.md) | **post-P215 audit (invariants)**: P0=0 P1=2 P2=5; paths/dataflow parity and snapshot order drift |
| CLI / integration 子集 | 不再单独维护 | 旧 `2129` / `810` 是 2026-09-08 的子集快照，已过期；一律看全量行 |
| 缓存目录 | 可用 `SVQ_CACHE_DIR` 覆盖 (默认顺序: 显式 > env > `$XDG_CACHE_HOME/svq` > `~/.svq/cache`); 不可写自动降级内存缓存 | iter_172 |
| 文档卫生 | `python3 tools/check_docs.py` 必须 ✅ | 死链 / 归档越界 / 未登记 三项 |
| 静默失败纪律 | `python3 tools/check_except_pass.py` 必须 ✅ | `except ...: pass` 计数 = 0 (iter_190 起) |
| 语义 regex 纪律 | `python3 tools/check_semantic_regex.py` 必须 ✅ | 仅 UVM 宏例外；class/constraint/covergroup 语义走 slang (iter_368) |

> ⚠️ 其他文档**不要**再写死 passed/测试计数 — 计数会漂移;统一引用本表。

---

## 🚪 根目录入口 (项目级)

| 文档 | 作用 |
|---|---|
| [README.md](../README.md) | 项目介绍 + 能力声明 + 快速开始 |
| [AGENTS.md](../AGENTS.md) | **协作入口 (强制)**: 流程 + 铁律速查 + 细则索引 (细则在 `docs/dev/`) |
| [PLAN.md](../PLAN.md) | **全局唯一计划树**: 所有代码修改计划的登记 + 状态 (校验 `tools/check_plan.py`) |
| [CURRENT_TODO.md](../CURRENT_TODO.md) | **此刻在做的事** (唯一当前任务追踪点) |
| [TESTING.md](../TESTING.md) | 测试流程 / marker / 命令 (唯一测试入口) |
| [CHANGELOG.md](../CHANGELOG.md) | 变更日志 (历史记录) |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | 贡献指南 |
| [RELEASE.md](../RELEASE.md) | PyPI 发布清单 / 校验 / 回滚 |

## 🛠️ 开发纪律与流程 (`docs/dev/` — 细则层)

> 入口在 [AGENTS.md](../AGENTS.md)；本节是它链接到的细则文件。
> 规则变更必须**同一次改动**里同步检查器或测试。

| 文档 | 作用 |
|---|---|
| [dev/SEMANTIC_CONTRACTS.md](dev/SEMANTIC_CONTRACTS.md) | **语义契约**: 数据边 / 路径 / verified / snapshot / 完成判定 |
| [dev/SEMANTIC_SCOPE_RESOLVER.md](dev/SEMANTIC_SCOPE_RESOLVER.md) | **P211**: canonical scoped-signal resolver / anti-patch rule |
| [dev/TYPED_EDGE_LAYOUT.md](dev/TYPED_EDGE_LAYOUT.md) | **P212**: typed edge/layout contract for bit/signedness projection |
| [dev/BIT_LAYOUT_MIGRATION.md](dev/BIT_LAYOUT_MIGRATION.md) | **P212.4 (historical)**: rejected policy-table route; see P213 typed endpoints |
| [dev/ISSUE_HISTORY_DYNAMIC_SCOPE_BIT_LAYOUT.md](dev/ISSUE_HISTORY_DYNAMIC_SCOPE_BIT_LAYOUT.md) | **Complete issue history** P208.1→P212.4: commits, reviews, attempts |
| [dev/GRAPH_ENDPOINT_ARCHITECTURE.md](dev/GRAPH_ENDPOINT_ARCHITECTURE.md) | **P213**: typed graph endpoints (SignalRef/BitRef/RangeRef + Precision) |
| [dev/PLANNING_DISCIPLINE.md](dev/PLANNING_DISCIPLINE.md) | **计划纪律**: 目的字段 / 当前主任务 / replan / 垂直切片 |
| [dev/AGENT_WORKFLOW_RECORD.md](dev/AGENT_WORKFLOW_RECORD.md) | **Agent 职责与现行协作流程（独立记录）**: lead / design / implementation / review 角色、gate 与证据流程、量化观察与优化候选 |
| [dev/dev_loop.md](dev/dev_loop.md) | **通用变更循环**: 识别→上下文→计划→执行→验证→回退；所有修复/功能/架构变更的引擎 |
| [dev/REPAIR_PLAYBOOK.md](dev/REPAIR_PLAYBOOK.md) | **语义修复流程**: 变体矩阵 / consumer inventory / 批量复审 / 预审与收口 |
| [process_components/README.md](process_components/README.md) | **新项目流程组件参考**: DSH 之外的纪律/loop/记录/gate 导航（以本仓库为例） |
| [process_components/MINIMUM_COMPONENTS.md](process_components/MINIMUM_COMPONENTS.md) | **新项目必要组件清单**: M0/M1/M2 分层、每类组件最小实现与示例链接 |
| [process_components/NEW_PROJECT_CHECKLIST.md](process_components/NEW_PROJECT_CHECKLIST.md) | **新项目流程落地清单**: starter tree、阶段 checklist、不可照搬项 |
| [process_components/PROCESS_LEDGER_SCOPE.md](process_components/PROCESS_LEDGER_SCOPE.md) | **process ledger 适用范围**: SVQ 专用 adapter / 通用核心边界 / 配置化与独立包方案 |
| [process_components/iter-debug-all-in-one.md](process_components/iter-debug-all-in-one.md) | **iter-debug 参考模板**: 完整 all-in-one 协议、安装命令、记录模板、停止条件、cleanup 与自检 |
| [process_components/loop-example-cardinal-ru-ini-generator.md](process_components/loop-example-cardinal-ru-ini-generator.md) | **agent-created loop 示例**: 可执行控制契约、阶段门禁、失败/回滚策略、证据 receipt、当前活动坐标 |
| [dev/loop_profiles/issue_fix.md](dev/loop_profiles/issue_fix.md) | **issue_fix profile**: reproducer + regression + 删除旧实现；max 3 |
| [dev/loop_profiles/new_feature.md](dev/loop_profiles/new_feature.md) | **new_feature profile**: capability gap + vertical slice + 验收；max 5 |
| [dev/loop_profiles/arch_update.md](dev/loop_profiles/arch_update.md) | **arch_update profile**: ADR + migration + rollback + 人工确认；max 8 |
| [dev/P213_1_ENDPOINT_SCHEMA.md](dev/P213_1_ENDPOINT_SCHEMA.md) | **P213.1**: endpoint schema change inventory, decisions, test matrix, baselines |
| [dev/P213_5_DEFAULT_SWITCH_EXPERIMENT.md](dev/P213_5_DEFAULT_SWITCH_EXPERIMENT.md) | **P213.5**: producer flag-on experiment, type-layout root cause, remaining switch work |
| [dev/P214_VERTICAL_CUTOVER.md](dev/P214_VERTICAL_CUTOVER.md) | **P214**: vertical-slice legacy cutover plan (target path, diff harness, phases) |
| [dev/P215_ROOT_TYPED_REPLACEMENT.md](dev/P215_ROOT_TYPED_REPLACEMENT.md) | **P215**: root typed replacement; sole producer, no whitelist/legacy |
| [dev/P215_4B_RESIDUALS.md](dev/P215_4B_RESIDUALS.md) | **P215.4b**: P215.4a residual task card, variant matrix, consumer inventory |
| [dev/P215_1_CONTRACT_RESET.md](dev/P215_1_CONTRACT_RESET.md) | **P215.1**: snapshot v2 / endpoint unknown / coarse / version contract reset |
| [dev/P215_2_UNIFIED_PRODUCER.md](dev/P215_2_UNIFIED_PRODUCER.md) | **P215.2**: unified expression→endpoint producer ADR |
| [dev/P215_3_2_COVERAGE.md](dev/P215_3_2_COVERAGE.md) | **P215.3.2**: bit producer coverage inventory and staged class plan; class 3 literal/repeat takeover |
| [dev/P215_3_3A_LAYOUT_RESOLVER.md](dev/P215_3_3A_LAYOUT_RESOLVER.md) | **P215.3.3a**: shared semantic layout resolver; closed C-245 verified (final closure READY WITH CAVEATS) |
| [dev/P215_3_3B_EXPLICIT_UNKNOWN.md](dev/P215_3_3B_EXPLICIT_UNKNOWN.md) | **P215.3.3b**: explicit unknown for unresolved declaration layout — closed; final frozen full gate 4135/0; C-246 verified; port layout owned by P215.3.3d |
| [dev/P215_3_3C_CALL_ASSIGN_LAYOUT.md](dev/P215_3_3C_CALL_ASSIGN_LAYOUT.md) | **P215.3.3c**: call-assign destination layout authority — closed; final frozen full gate 4158/0; C-247 verified; closure review READY WITH CAVEATS P0=0/P1=0/P2=1 at 8b4a1056; next P215.3.3d |
| [dev/P215_3_3D_PORT_LAYOUT.md](dev/P215_3_3D_PORT_LAYOUT.md) | **P215.3.3d**: port declaration layout authority incl. explicit unknown — closed; required gate 105 tests + static pass; C-248 verified; closure review READY WITH CAVEATS P0=0/P1=0/P2=3 at 2504a638; full canonical deferred to P215.6 per user; next P215.3.2e |
| [dev/P215_3_2E_CLASS4_LAYOUT.md](dev/P215_3_2E_CLASS4_LAYOUT.md) | **P215.3.2e**: class 4 element/function/struct/always-aware layout — CLOSED as PLAN item; 3.2e-1 + 3.2e-2 closed; required gate 290 tests + static pass; C-250 verified; current item now P215.3.2f |
| [dev/P215_3_2F_CUTOVER_DELETION.md](dev/P215_3_2F_CUTOVER_DELETION.md) | **P215.3.2f**: delete target_cutover whitelist after all classes owned — CLOSED as PLAN item; required gate 337 tests + static pass; C-251 verified; closure at f4859329; current item now P215.3.2g |
| [dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md](dev/P215_3_2G_LEGACY_PRODUCER_DELETION.md) | **P215.3.2g**: delete bit_expansion legacy producer — CLOSED as PLAN item; required gate 439 + static pass; C-252 verified; closure at ec8dd4c5; current leaf P215.4c |
| [dev/P215_4C_TYPED_FIRST_QUERY.md](dev/P215_4C_TYPED_FIRST_QUERY.md) | **P215.4c**: typed-first query fallback removal — CLOSED as PLAN item; required gate 398/2 + static pass; C-253 verified; closure at 623320be; current leaf P215.4d |
| [dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md](dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md) | **P215.4d**: typed-first query semantic exactness residuals — CLOSED as PLAN item; required gate 378/1 + static pass; C-254 verified; closure at ec53331e; current leaf P215.4e |
| [dev/P215_4E_PORT_CONNECTION_PROVENANCE.md](dev/P215_4E_PORT_CONNECTION_PROVENANCE.md) | **P215.4e**: typed port/instance CONNECTION provenance — CLOSED as PLAN item; required gate 569/1 + static pass; C-255 verified; closure at 2ae17d54; current leaf P215.4f |
| [dev/P215_4F_TASK_FORMAL_PRODUCER.md](dev/P215_4F_TASK_FORMAL_PRODUCER.md) | **P215.4f**: task-formal/output formal-node producer ownership — CLOSED as PLAN item; required gate 478/1 + static pass; C-256 verified; closure at 41ea472c; current leaf P215.5 |
| [dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md](dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md) | **P215.5**: snapshot v2 + cache version + one-time golden refresh + contract sync — CLOSED as PLAN item; gate 375 + static pass; C-257 verified; closure at 0a2fa3d6; current leaf P215.6 |
| [dev/P215_6_END_TO_END_ACCEPTANCE.md](dev/P215_6_END_TO_END_ACCEPTANCE.md) | **P215.6**: end-to-end acceptance — **CLOSED**; full canonical run4 4469 passed + static all pass; A–E pass; C-258 verified; P215 root completed |
| [dev/P217_POST_CLOSURE_AUDIT_FIXES.md](dev/P217_POST_CLOSURE_AUDIT_FIXES.md) | **P217**: post-P215.6 independent audit P0/P1 fixes — design r1; design review pending |
| [dev/P218_AUDIT_HARDENING.md](dev/P218_AUDIT_HARDENING.md) | **P218**: post-P215.6 audit hardening B0–B1 — CLOSED; B2–B4 split to P219–P221 |
| [validation/reviews/2026-12-24_c230d4f3_p218_design.md](validation/reviews/2026-12-24_c230d4f3_p218_design.md) | **P218 design review r1**: NOT READY; P0=0/P1=2/P2=15; oracle derivation + mutation gate unsound |
| [validation/reviews/2026-12-24_862c0bec_p218_design_rereview.md](validation/reviews/2026-12-24_862c0bec_p218_design_rereview.md) | **P218 design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=12; design gate open |
| [validation/reviews/2026-12-25_92800d60_p218_b0_wip.md](validation/reviews/2026-12-25_92800d60_p218_b0_wip.md) | **P218 B0 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=9; B0 100 tests + tool gates pass |
| [validation/reviews/2026-12-25_dd0f05bd_p218_b1_wip.md](validation/reviews/2026-12-25_dd0f05bd_p218_b1_wip.md) | **P218 B1 WIP review**: NOT READY; P0=1/P1=0/P2=10; nested Concat&bitwise false driver; S4 split trigger |
| [validation/reviews/2026-12-25_2668fbed_p218_p0fix_review.md](validation/reviews/2026-12-25_2668fbed_p218_p0fix_review.md) | **P218 B1 P0-fix delta review**: READY WITH CAVEATS; P0=0/P1=0/P2=10; B0–B1 closeable, P219 next |
| [validation/reviews/2026-12-25_f7eb5c7e_p218_closure_addendum.md](validation/reviews/2026-12-25_f7eb5c7e_p218_closure_addendum.md) | **P218 B0–B1 closure addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=6; docs-only; P219 may begin |
| [validation/reviews/2026-12-25_1c99c50e_p219_b2_wip.md](validation/reviews/2026-12-25_1c99c50e_p219_b2_wip.md) | **P219 B2 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=5; S02–S05 verified; small cleanup pending |
| [validation/reviews/2026-12-25_a4652c95_p219_b2_wip_rereview.md](validation/reviews/2026-12-25_a4652c95_p219_b2_wip_rereview.md) | **P219 B2 WIP delta review**: READY WITH CAVEATS; P0=0/P1=0/P2=2; 262 pass; last small cleanup |
| [validation/reviews/2026-12-25_5432ea55_p219_b2_final_review.md](validation/reviews/2026-12-25_5432ea55_p219_b2_final_review.md) | **P219 B2 final review**: READY; P0=0/P1=0/P2=0; gate 265; B2 closed; P220 current |
| [validation/reviews/2026-12-25_75d97158_p220_b3_wip.md](validation/reviews/2026-12-25_75d97158_p220_b3_wip.md) | **P220 B3 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=2; I03–I07 verified; small cleanup |
| [validation/reviews/2026-12-25_762a63cf_p220_b3_final_review.md](validation/reviews/2026-12-25_762a63cf_p220_b3_final_review.md) | **P220 B3 final review**: READY; P0=0/P1=0/P2=0; gate 505; B3 closed; P221 current |
| [validation/reviews/2026-12-25_86c188ab_p221_b4_wip.md](validation/reviews/2026-12-25_86c188ab_p221_b4_wip.md) | **P221 B4 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=3; CLI/session parity residuals |
| [validation/reviews/2026-12-25_3e976425_p221_b4_wip_rereview.md](validation/reviews/2026-12-25_3e976425_p221_b4_wip_rereview.md) | **P221 B4 WIP delta review**: READY WITH CAVEATS; P0=0/P1=0/P2=3; 667 pass; final canonical pending |
| [validation/reviews/2026-12-25_eaf2cd4d_p221_closure.md](validation/reviews/2026-12-25_eaf2cd4d_p221_closure.md) | **P221 final closure review**: READY WITH CAVEATS; P0=0/P1=0/P2=5; full canonical 4703 pass; P218–P221 closed |
| [validation/reviews/2026-12-25_401a421c_p221_closure_addendum.md](validation/reviews/2026-12-25_401a421c_p221_closure_addendum.md) | **P221 closure addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=2; planning closure complete |
| [dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md](dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md) | **P222 practical-use audit issue register**: P0=1/P1=7 + 19 low-risk |
| [dev/P222_PRACTICAL_AUDIT_FIXES.md](dev/P222_PRACTICAL_AUDIT_FIXES.md) | **P222**: practical-use audit P0/P1 fixes — CLOSED; P223 low-risk current |
| [dev/P223_LOW_RISK_TRIAGE_HARDENING.md](dev/P223_LOW_RISK_TRIAGE_HARDENING.md) | **P223**: low-risk triage + hardening — CLOSED; P224 closed; P216 only external-blocked |
| [dev/P224_DEFERRED_RESIDUALS.md](dev/P224_DEFERRED_RESIDUALS.md) | **P224**: deferred semantic residuals — CLOSED; full canonical 4883 pass; closure READY WITH CAVEATS P2=3 |
| [validation/reviews/2026-12-26_abbcedec_p224_design.md](validation/reviews/2026-12-26_abbcedec_p224_design.md) | **P224 design review r1**: NOT READY; P0=0/P1=5/P2=8 |
| [validation/reviews/2026-12-26_c095d69d_p224_design_rereview2.md](validation/reviews/2026-12-26_c095d69d_p224_design_rereview2.md) | **P224 design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=4; gate open |
| [validation/reviews/2026-12-26_54977d77_p224_wip.md](validation/reviews/2026-12-26_54977d77_p224_wip.md) | **P224 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=6; cleanup before full canonical |
| [validation/reviews/2026-12-26_f90ed7ad_p224_wip_rereview.md](validation/reviews/2026-12-26_f90ed7ad_p224_wip_rereview.md) | **P224 WIP delta review**: READY WITH CAVEATS; P0=0/P1=0/P2=2; both residuals fixed; full canonical next |
| [validation/reviews/2026-12-27_d2691f67_p224_closure.md](validation/reviews/2026-12-27_d2691f67_p224_closure.md) | **P224 final closure review**: READY WITH CAVEATS; P0=0/P1=0/P2=3; full canonical 4883 pass; P224 closed |
| [validation/reviews/2026-12-27_075c7a72_p224_closure_addendum.md](validation/reviews/2026-12-27_075c7a72_p224_closure_addendum.md) | **P224 closure addendum**: READY; P0=0/P1=0/P2=0; docs-only; P224 closed |
| [validation/reviews/2026-12-25_b3b44f26_p223_design.md](validation/reviews/2026-12-25_b3b44f26_p223_design.md) | **P223 design review r1**: NOT READY; P0=0/P1=1/P2=8 |
| [validation/reviews/2026-12-25_8a119767_p223_design_rereview.md](validation/reviews/2026-12-25_8a119767_p223_design_rereview.md) | **P223 design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=2; gate open |
| [validation/reviews/2026-12-26_3ecdca6a_p223_wip.md](validation/reviews/2026-12-26_3ecdca6a_p223_wip.md) | **P223 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=4; small cleanup, full canonical pending |
| [validation/reviews/2026-12-26_7bca1397_p223_wip_rereview.md](validation/reviews/2026-12-26_7bca1397_p223_wip_rereview.md) | **P223 WIP delta review**: READY; P0=0/P1=0/P2=0; full canonical pending |
| [validation/reviews/2026-12-26_225e175d_p223_closure.md](validation/reviews/2026-12-26_225e175d_p223_closure.md) | **P223 final closure review**: READY WITH CAVEATS; P0=0/P1=0/P2=3 (docs); full canonical 4845 pass; P223 closed |
| [validation/reviews/2026-12-26_c99a767b_p223_closure_addendum.md](validation/reviews/2026-12-26_c99a767b_p223_closure_addendum.md) | **P223 closure addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=2; docs-only; P223 closed |
| [validation/reviews/2026-12-25_674abb02_p222_design.md](validation/reviews/2026-12-25_674abb02_p222_design.md) | **P222 design review r1**: NOT READY; P0=0/P1=3/P2=12 |
| [validation/reviews/2026-12-25_afd7de6b_p222_design_rereview.md](validation/reviews/2026-12-25_afd7de6b_p222_design_rereview.md) | **P222 design re-review r2**: NOT READY; P0=0/P1=1/P2=3; A03 contained slice; r3 |
| [validation/reviews/2026-12-25_1d8d2f85_p222_design_rereview3.md](validation/reviews/2026-12-25_1d8d2f85_p222_design_rereview3.md) | **P222 design re-review r3**: READY WITH CAVEATS; P0=0/P1=0/P2=2; gate open |
| [validation/reviews/2026-12-25_357fe34b_p222_wip.md](validation/reviews/2026-12-25_357fe34b_p222_wip.md) | **P222 WIP review**: NOT READY; P0=0/P1=1/P2=6; A08 precedence bug |
| [validation/reviews/2026-12-25_c9f12b5b_p222_wip_rereview.md](validation/reviews/2026-12-25_c9f12b5b_p222_wip_rereview.md) | **P222 WIP delta review**: READY WITH CAVEATS; P0=0/P1=0/P2=4; full canonical pending |
| [validation/reviews/2026-12-25_9311c7d9_p222_closure.md](validation/reviews/2026-12-25_9311c7d9_p222_closure.md) | **P222 final closure review**: READY WITH CAVEATS; P0=0/P1=0/P2=3; full canonical 4746 pass; P222 closed, P223 current |
| [validation/reviews/2026-12-25_0a9f6613_p222_closure_addendum.md](validation/reviews/2026-12-25_0a9f6613_p222_closure_addendum.md) | **P222 closure addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=3; docs-only; P222 closed |
| [validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_COMMON.md](validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_COMMON.md) | audit: common workflows |
| [validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CORNER.md](validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CORNER.md) | audit: semantic corner cases |
| [validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_LONGCHAIN.md](validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_LONGCHAIN.md) | audit: long chains / scale |
| [validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CONTRACT.md](validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CONTRACT.md) | audit: CLI/session contracts |
| [validation/reviews/2026-12-24_e74e54fb_p217_design.md](validation/reviews/2026-12-24_e74e54fb_p217_design.md) | **P217 design review r1**: NOT READY; P0=0/P1=5/P2=4; 7 causes verified, design r2 pending |
| [validation/reviews/2026-12-24_62fb4e25_p217_design_rereview.md](validation/reviews/2026-12-24_62fb4e25_p217_design_rereview.md) | **P217 design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=6; design gate open |
| [validation/reviews/2026-12-24_be46c8f9_p217_wip.md](validation/reviews/2026-12-24_be46c8f9_p217_wip.md) | **P217 WIP review r1**: READY WITH CAVEATS; P0=0/P1=0/P2=7; gate 372 + static; closure pending |
| [validation/reviews/2026-12-24_e2392d58_p217_wip_rereview.md](validation/reviews/2026-12-24_e2392d58_p217_wip_rereview.md) | **P217 WIP delta review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=5; gate 383 + static |
| [validation/reviews/2026-12-24_50090985_p217_closure.md](validation/reviews/2026-12-24_50090985_p217_closure.md) | **P217 final closure review**: READY; P0=0/P1=0/P2=3; full canonical 4508 pass; gate 387; safe to close P217 |
| [validation/reviews/2026-12-24_0a6baa71_p217_closure_addendum.md](validation/reviews/2026-12-24_0a6baa71_p217_closure_addendum.md) | **P217 closure addendum**: READY; P0=0/P1=0/P2=2; docs-only boundary; P217 closed, P218 current |
| [dev/P215_4_QUERY_PROVENANCE.md](dev/P215_4_QUERY_PROVENANCE.md) | **P215.4a**: query provenance root fix (relative BUS offsets, scalar fill, semantic driver stats; re-review READY WITH CAVEATS + delta READY, P2-2 fixed; direct literal claim closed by P215.3.2d, concat/chain/struct/bridge residuals in P215.4b/P215.4) |
| [dev/SNAPSHOT_SURFACE.md](dev/SNAPSHOT_SURFACE.md) | **快照能力面矩阵 (P158.9.2)**: 字段级保真 / 命令级支持面 / 显式不保证清单 |
| [dev/CLAIMS.md](dev/CLAIMS.md) | **claim 台账**: 公开能力的证据与状态 |
| [dev/CI_PINS.md](dev/CI_PINS.md) | CI action/tool pin policy |
| [dev/CODING_STYLE.md](dev/CODING_STYLE.md) | 编码风格与设计决策: 先探索后决策 / 单一实现 / 修根因 / 函数职责 / 结构化数据 / 影响面 / 协作规则 |
| [dev/LOCAL_GRAPH_SESSION.md](dev/LOCAL_GRAPH_SESSION.md) | **P194.2d**: GraphSession + stdio graph server + snapshot hydrate |
| [dev/P200_ISSUES.md](dev/P200_ISSUES.md) | **P200 issue/test register**: stable IDs, plan mapping, regression-test names |
| [dev/P200_PLAN.md](dev/P200_PLAN.md) | **P200 0.3.11**: audit-fix workstreams and exit criteria |
| [dev/P199_25_CDC_DECISION.md](dev/P199_25_CDC_DECISION.md) | **P199.25**: remove name-based CDC conclusion surfaces in P199.26 |
| [dev/WIDTH_CONVENTION.md](dev/WIDTH_CONVENTION.md) | **P195.3**: scalar width `(0,0)` / width 1; `[1:0]` remains width 2 |
| [validation/reviews/2026-11-24_36b0a0d.md](validation/reviews/2026-11-24_36b0a0d.md) | **P197.4** initial review: FAIL (x/z shift literal P1) |
| [validation/reviews/2026-11-24_618cc16.md](validation/reviews/2026-11-24_618cc16.md) | **P198.2** initial review: FAIL (unary minus / element select) |
| [validation/reviews/2026-11-24_5c396b2.md](validation/reviews/2026-11-24_5c396b2.md) | **P198.3** initial review: FAIL (instance-path IR attach) |
| [validation/reviews/2026-11-24_d594e4d.md](validation/reviews/2026-11-24_d594e4d.md) | **P198.4** initial review: FAIL (legacy concat fallback/dynamic select) |
| [validation/reviews/2026-11-24_d4fe6c3.md](validation/reviews/2026-11-24_d4fe6c3.md) | **P198.5** initial review: FAIL (gate/IR fallback/scope) |
| [validation/reviews/2026-11-25_f4e7e9f.md](validation/reviews/2026-11-25_f4e7e9f.md) | **P198.6** initial review: FAIL (false migration claim) |
| [validation/reviews/2026-11-25_57011a0.md](validation/reviews/2026-11-25_57011a0.md) | **P198.8** initial review: FAIL (little-endian reversed; single-bit refs) |
| [validation/reviews/2026-11-25_703148a.md](validation/reviews/2026-11-25_703148a.md) | **P198.8** re-audit: FAIL (descending split lost per-bit) |
| [validation/reviews/2026-11-25_7e66098.md](validation/reviews/2026-11-25_7e66098.md) | **P198.10c** audit: PASS WITH CAVEATS; depth=1 duplicate aggregate |
| [validation/reviews/2026-11-26_5c5e9d8.md](validation/reviews/2026-11-26_5c5e9d8.md) | **P197.13** first audit: FAIL; ascending slice P1 |
| [validation/reviews/2026-11-26_9057ba7.md](validation/reviews/2026-11-26_9057ba7.md) | **P197.13** re-audit: FAIL; descending slice P1 |
| [validation/reviews/2026-11-27_586bc4fd.md](validation/reviews/2026-11-27_586bc4fd.md) | **P197.23** first audit: FAIL; array width mutation dropped driver |
| [validation/reviews/2026-11-27_4c8d3533.md](validation/reviews/2026-11-27_4c8d3533.md) | **P194.5f** first audit: FAIL; nested == P1 |
| [validation/reviews/2026-11-27_60dd230d.md](validation/reviews/2026-11-27_60dd230d.md) | **P194.5f** re-audit: FAIL; nested `<`/`>` P1 |
| [validation/reviews/2026-11-27_9ecfb875.md](validation/reviews/2026-11-27_9ecfb875.md) | Real-project 0.3.7 audit: FAIL, 3 P1 |
| [validation/reviews/2026-11-27_c0d24e56.md](validation/reviews/2026-11-27_c0d24e56.md) | Real-project P1 re-audit: PASS WITH CAVEATS |
| [validation/reviews/2026-11-27_29b2c707.md](validation/reviews/2026-11-27_29b2c707.md) | P194.5.10 first audit: FAIL (filelist no-op, wrong branch) |
| [validation/reviews/2026-11-27_51635691.md](validation/reviews/2026-11-27_51635691.md) | P194.5.10a first audit: FAIL (timescale off-by-one) |
| [validation/reviews/2026-11-28_664dc7f2.md](validation/reviews/2026-11-28_664dc7f2.md) | **0.3.9 release** independent review: PASS WITH CAVEATS |
| [validation/reviews/2026-11-28_c2e888c9.md](validation/reviews/2026-11-28_c2e888c9.md) | P194.5.19 re-audit: PASS; semantic generate skip |
| [validation/reviews/2026-11-28_46ef7bd6.md](validation/reviews/2026-11-28_46ef7bd6.md) | P194.5.18 review: PASS WITH CAVEATS; declared bounds |
| [validation/reviews/2026-11-28_03067d79_f4.md](validation/reviews/2026-11-28_03067d79_f4.md) | P194.5.17 F4 closure re-audit: PASS |
| [validation/reviews/2026-11-28_03067d79.md](validation/reviews/2026-11-28_03067d79.md) | P194.5.17 semantic fix review: gate F4; behavior PASS |
| [validation/reviews/2026-11-28_aa91c613.md](validation/reviews/2026-11-28_aa91c613.md) | P194.5.17 review: FAIL P1 heuristic; reverted/blocked |
| [validation/reviews/2026-11-28_975a3719.md](validation/reviews/2026-11-28_975a3719.md) | P194.5l review: PASS WITH CAVEATS; serve capabilities |
| [validation/reviews/2026-11-28_a6c3e8fc.md](validation/reviews/2026-11-28_a6c3e8fc.md) | P194.5.13 review: PASS WITH CAVEATS; module-output evidence |
| [validation/reviews/2026-11-28_a4fd3a9d.md](validation/reviews/2026-11-28_a4fd3a9d.md) | P194.5.12 review: PASS WITH CAVEATS; ports parity |
| [validation/reviews/2026-11-28_60f09310.md](validation/reviews/2026-11-28_60f09310.md) | P194.5.11 review: PASS WITH CAVEATS; payload bounded |
| [validation/reviews/2026-11-27_de5f17c9.md](validation/reviews/2026-11-27_de5f17c9.md) | P194.5.15/16 review: PASS WITH CAVEATS; cache/net-decl closed |
| [validation/reviews/2026-11-27_6f38a802.md](validation/reviews/2026-11-27_6f38a802.md) | P194.5.10a re-audit: PASS; P1 closed |
| [validation/reviews/2026-11-27_32b134ed.md](validation/reviews/2026-11-27_32b134ed.md) | P194.5.10 re-audit: FAIL (branch/bit residual); task blocked |
| [validation/reviews/2026-11-27_48224bd1.md](validation/reviews/2026-11-27_48224bd1.md) | **0.3.8 release** independent review: PASS WITH CAVEATS |
| [validation/reviews/2026-11-27_cc26d1bb.md](validation/reviews/2026-11-27_cc26d1bb.md) | **0.3.7 release** independent review: PASS WITH CAVEATS; tag approved after archive |
| [validation/reviews/2026-11-27_7cac2cfa.md](validation/reviews/2026-11-27_7cac2cfa.md) | **P194.7** worker review: PASS WITH CAVEATS; quickstart/onboarding |
| [validation/reviews/2026-11-27_076e9e1d.md](validation/reviews/2026-11-27_076e9e1d.md) | **P194.6** worker review: PASS WITH CAVEATS; mypy + generated schema |
| [validation/reviews/2026-11-27_45d4a69.md](validation/reviews/2026-11-27_45d4a69.md) | **P194.5h** worker review: PASS WITH CAVEATS; charter/reconciliation |
| [validation/reviews/2026-11-27_e8f68481.md](validation/reviews/2026-11-27_e8f68481.md) | **P194.5g** worker review: PASS WITH CAVEATS; paths E_SIGNAL_NOT_FOUND |
| [validation/reviews/2026-11-27_a87f46e4.md](validation/reviews/2026-11-27_a87f46e4.md) | **P194.5f** re-audit 2: PASS WITH CAVEATS; P1 closed |
| [validation/reviews/2026-11-27_7421de40.md](validation/reviews/2026-11-27_7421de40.md) | **P197.25** worker review: PASS WITH CAVEATS; marker/baseline migrated |
| [validation/reviews/2026-11-27_201df6e9.md](validation/reviews/2026-11-27_201df6e9.md) | **P197.24** worker review: PASS WITH CAVEATS; array precision/cache; P197 complete |
| [validation/reviews/2026-11-27_916002aa.md](validation/reviews/2026-11-27_916002aa.md) | **P197.23** re-audit: PASS WITH CAVEATS; P1 closed |
| [validation/reviews/2026-11-27_45e14fb0.md](validation/reviews/2026-11-27_45e14fb0.md) | **P197.22** worker review: PASS WITH CAVEATS; unpacked array range |
| [validation/reviews/2026-11-26_e0b76e49.md](validation/reviews/2026-11-26_e0b76e49.md) | **P197.21** worker review: PASS WITH CAVEATS; IR/cache version bump |
| [validation/reviews/2026-11-26_d162812a.md](validation/reviews/2026-11-26_d162812a.md) | **P197.20** worker review: PASS WITH CAVEATS; out-of-graph parity/CC |
| [validation/reviews/2026-11-26_df994b8e.md](validation/reviews/2026-11-26_df994b8e.md) | **P197.19** worker review: PASS WITH CAVEATS; nested shift inverse |
| [validation/reviews/2026-11-26_30f0b8ec.md](validation/reviews/2026-11-26_30f0b8ec.md) | **P197.18** worker review: PASS WITH CAVEATS; literal driver crash fixed |
| [validation/reviews/2026-11-26_76857a21.md](validation/reviews/2026-11-26_76857a21.md) | **P197.17** worker review: PASS WITH CAVEATS; sign-fill closed |
| [validation/reviews/2026-11-26_c903078f.md](validation/reviews/2026-11-26_c903078f.md) | **P197.16** worker review: PASS WITH CAVEATS; depth/confidence/cache env |
| [validation/reviews/2026-11-26_e64f1c89.md](validation/reviews/2026-11-26_e64f1c89.md) | **P197.15** worker review: PASS WITH CAVEATS; cache CC/privacy/except policy |
| [validation/reviews/2026-11-26_281ab86c.md](validation/reviews/2026-11-26_281ab86c.md) | **P197.14** worker review: PASS WITH CAVEATS; evidence reset/RHS tokens |
| [validation/reviews/2026-11-26_a0b2c73f.md](validation/reviews/2026-11-26_a0b2c73f.md) | **P197.13** re-audit 2: PASS WITH CAVEATS; both slice P1s closed |
| [validation/reviews/2026-11-26_e65b5a2.md](validation/reviews/2026-11-26_e65b5a2.md) | **P197.12** worker review: PASS WITH CAVEATS; verify parity P2s closed |
| [validation/reviews/2026-11-25_37bed29.md](validation/reviews/2026-11-25_37bed29.md) | **P197.10** worker review: PASS WITH CAVEATS; claims/audit reconciliation |
| [validation/reviews/2026-11-25_e16240f.md](validation/reviews/2026-11-25_e16240f.md) | **P197.9** worker review: PASS WITH CAVEATS; semantic bit/gate |
| [validation/reviews/2026-11-25_5e7789d.md](validation/reviews/2026-11-25_5e7789d.md) | **P197.8** worker review: PASS WITH CAVEATS; quiet context/argv |
| [validation/reviews/2026-11-25_cf5cb44.md](validation/reviews/2026-11-25_cf5cb44.md) | **P197.7** worker review: PASS WITH CAVEATS; MIG cache round-trip |
| [validation/reviews/2026-11-25_12f312d.md](validation/reviews/2026-11-25_12f312d.md) | **P197.6** worker review: PASS WITH CAVEATS; real alias fixture restores C-64 |
| [validation/reviews/2026-11-25_c20796a.md](validation/reviews/2026-11-25_c20796a.md) | **P197.5** worker review: PASS WITH CAVEATS; reset/evidence P1s closed |
| [validation/reviews/2026-11-25_360706f.md](validation/reviews/2026-11-25_360706f.md) | **P198.11** worker review: PASS WITH CAVEATS; concat IR enabled |
| [validation/reviews/2026-11-25_f55fb94.md](validation/reviews/2026-11-25_f55fb94.md) | **P198.10c** re-audit: PASS WITH CAVEATS; depth caveat closed |
| [validation/reviews/2026-11-25_21722a6.md](validation/reviews/2026-11-25_21722a6.md) | **P198.9** worker review: PASS WITH CAVEATS; scoped Slice/Cast/Ternary |
| [validation/reviews/2026-11-25_03073e4.md](validation/reviews/2026-11-25_03073e4.md) | **P198.8** final re-audit: PASS WITH CAVEATS |
| [validation/reviews/2026-11-25_e3a14b8.md](validation/reviews/2026-11-25_e3a14b8.md) | **P198.7** worker review: PASS WITH CAVEATS; generate IR refs |
| [validation/reviews/2026-11-25_809f041.md](validation/reviews/2026-11-25_809f041.md) | **P198.6** re-audit: PASS WITH CAVEATS; P1 closed, R1/R2 text fixed |
| [validation/reviews/2026-11-24_c3e8e9f.md](validation/reviews/2026-11-24_c3e8e9f.md) | **P198.5** final review: PASS; shift-only scope complete |
| [validation/reviews/2026-11-24_22c4f2a.md](validation/reviews/2026-11-24_22c4f2a.md) | **P198.5** re-audit: PASS WITH CAVEATS; P1s closed; parity/P198.9 remain |
| [validation/reviews/2026-11-24_c8c31ef.md](validation/reviews/2026-11-24_c8c31ef.md) | **P198.4** re-audit: PASS WITH CAVEATS; F1/F2 closed |
| [validation/reviews/2026-11-24_a163963.md](validation/reviews/2026-11-24_a163963.md) | **P198.3** re-audit: PASS WITH CAVEATS; F1 closed |
| [validation/reviews/2026-11-24_c2b13b7.md](validation/reviews/2026-11-24_c2b13b7.md) | **P198.2** re-audit: PASS WITH CAVEATS; P1s closed |
| [validation/reviews/2026-11-24_1817145d.md](validation/reviews/2026-11-24_1817145d.md) | **P198.1** independent worker review: PASS WITH CAVEATS; P2 strictness/tests fixed |
| [validation/reviews/2026-11-24_99c243f.md](validation/reviews/2026-11-24_99c243f.md) | **P197.4** re-audit: PASS WITH CAVEATS; P1 closed |
| [validation/reviews/2026-11-24_353d687a.md](validation/reviews/2026-11-24_353d687a.md) | **P197.3** independent worker review: PASS WITH CAVEATS (P2-1 fixed post-review) |
| [validation/reviews/2026-11-23_229320f.md](validation/reviews/2026-11-23_229320f.md) | **P197.2** independent worker review: PASS WITH CAVEATS (P2 only) |
| [validation/reviews/2026-11-23_7250285.md](validation/reviews/2026-11-23_7250285.md) | **P197.1** independent worker review: PASS WITH CAVEATS (P2 only) |
| [validation/reviews/README.md](validation/reviews/README.md) | **P197**: worker review artifact location; no P0/P1 open rule |
| [dev/EXPRESSION_IR.md](dev/EXPRESSION_IR.md) | **P198**: typed semantic expression DAG, concat layout, migration contract |
| [dev/CODE_REVIEW_PROTOCOL.md](dev/CODE_REVIEW_PROTOCOL.md) | **P197**: worker-only review, P0/P1 rework/re-audit, release blocking |
| [dev/API_FACADE.md](dev/API_FACADE.md) | **P194.3**: QueryClient/Session/GraphSession tiers; deprecation policy |
| [dev/TYPE_SCHEMA_GATE.md](dev/TYPE_SCHEMA_GATE.md) | **P194.6**: scoped mypy + generated result-key schema |
| [dev/CACHE_CONTRACT.md](dev/CACHE_CONTRACT.md) | **P194.2a**: BuildIdentity/capability manifest; cache default-off; invalidation rules |
| [dev/WIDE_EXCEPT_AUDIT.md](dev/WIDE_EXCEPT_AUDIT.md) | **P193.4**: 核心查询路径宽 except 审计 + 静态门禁；无静默空结果 |
| [dev/REPOSITORY_LAYOUT.md](dev/REPOSITORY_LAYOUT.md) | **开发位置规则**: public 是唯一开发主线；private 是冻结归档 |
| [dev/P193_ASSET_INVENTORY.md](dev/P193_ASSET_INVENTORY.md) | **P193.2**: 私有资产清单、迁移规则、git 历史策略待确认 |
| [dev/REPO_HYGIENE.md](dev/REPO_HYGIENE.md) | **P193.1**: 禁止 tracked absolute-path symlink；clone/Windows 安全 |
| [dev/BIT_SELECT_HINTS.md](dev/BIT_SELECT_HINTS.md) | **P191**: drivers/loads + dataflow 双向 bit-select hint 契约；false/empty 语义不变 |
| [dev/COMMAND_SURFACE_RATCHET.md](dev/COMMAND_SURFACE_RATCHET.md) | **P185.4**: 48/42/2/32/16 命令面 baseline；增删/别名/可见性漂移 gate |
| [dev/ENVELOPE_INVENTORY.md](dev/ENVELOPE_INVENTORY.md) | **P182.1a**: 48 命令 envelope 只读盘点；32 standard（26 core + 6 exp）/ 16 direct；snapshot list 根类型不一致；P182.1b 增加 7-case canary gate；P182.1c 增加 26-case core standard 成功矩阵（当前 26 PASS） |
| [dev/ENVELOPE_FAILURE_INVENTORY.md](dev/ENVELOPE_FAILURE_INVENTORY.md) | **P182.1d**: 26 个 core standard 各一条最小失败输入；只读观测 rc/ok/error_code/errors/result；当前 22 operational rc1 + 4 business rc0/okfalse；不是 gate |
| [dev/ENVELOPE_STATS_COMPLETENESS.md](dev/ENVELOPE_STATS_COMPLETENESS.md) | **P182.3**: stats 成功无 elaboration errors；malformed JSON 结构化失败；stats-completeness gate |
| [dev/ENVELOPE_RESULT_TYPES.md](dev/ENVELOPE_RESULT_TYPES.md) | **P182.2c/2d**: 26 个 core standard 顶层值类型/enum + 2 变体；28/28 PASS |
| [dev/ENVELOPE_RESULT_SCHEMA.md](dev/ENVELOPE_RESULT_SCHEMA.md) | **P182.2b**: 26 个 core standard 的 result 必需键 schema；optional fields 已登记 |
| [dev/ENVELOPE_JSON_SCHEMA.md](dev/ENVELOPE_JSON_SCHEMA.md) | **P182.2**: 从 JSON_CONTRACT 生成 standard success 顶层 schema；26/26 matrix 可执行校验 |
| [dev/ENVELOPE_DIRECT_CONTRACT.md](dev/ENVELOPE_DIRECT_CONTRACT.md) | **P182.1e**: 13 个 direct 命令的显式根契约；snapshot list 双根；静态 direct-contract gate |
| [dev/ENVELOPE_FAILURE_CONTRACT.md](dev/ENVELOPE_FAILURE_CONTRACT.md) | **P182.1f**: 严格失败契约（非 allowlist 必须 rc1+okfalse）；恰好 4 条 hybrid 例外（drivers/loads/trace evidence/trace profile，rc0+okfalse+E_SIGNAL_NOT_FOUND）；`--matrix-failure` gate 当前 26/26 PASS |
| [dev/PROJECT_ADAPTATION.md](dev/PROJECT_ADAPTATION.md) | **项目适配理念**: core 不自动推断特定项目；外部 adapter 模板 |
| [agent/GUIDED_TRACE.md](agent/GUIDED_TRACE.md) | **P139 guided trace**: frontier + next probes；不分类 FIFO |
| [agent/CAPABILITIES_GENERATED.md](agent/CAPABILITIES_GENERATED.md) | **P182.4**: 从 `capabilities --json` 生成的 42 core 命令索引；gate `gen_agent_skill.py --check` |
| [agent/AGENT_FEATURE_MAP.md](agent/AGENT_FEATURE_MAP.md) | **P143 历史快照**（P182.4 起由 [CAPABILITIES_GENERATED](agent/CAPABILITIES_GENERATED.md) 取代） |
| [agent/QUERY_PROTOCOL_ZH.md](agent/QUERY_PROTOCOL_ZH.md) | 中文 query protocol（历史 companion） |
| [agent/QUERY_PROTOCOL_EN.md](agent/QUERY_PROTOCOL_EN.md) | English query protocol |
| [agent/CAPABILITIES_EN.md](agent/CAPABILITIES_EN.md) | English capabilities guide |
| [agent/JSON_ENVELOPE_EN.md](agent/JSON_ENVELOPE_EN.md) | English JSON envelope |
| [MIGRATION_1_0_EN.md](MIGRATION_1_0_EN.md) | English 1.0 migration status |
| [agent/AGENT_TASK_CORPUS.md](agent/AGENT_TASK_CORPUS.md) | **P145**: 15 个可执行 agent 任务 + false-confident/found 指标 |
| [validation/CODE_SMELL_AUDIT_2026-11-23.md](validation/CODE_SMELL_AUDIT_2026-11-23.md) | **P197**: verify/cache/semantic heuristics audit; P194.5d blocked |
| [validation/P19810_PART_SELECT_2026-11-25.md](validation/P19810_PART_SELECT_2026-11-25.md) | **P198.10** part-select investigation; fix split into 10a/10b/10c |
| [dev/P202_ISSUES.md](dev/P202_ISSUES.md) | external FSDB-integration issue register |
| [validation/GPGPUM_SCENARIOS_2026-12-07.md](validation/GPGPUM_SCENARIOS_2026-12-07.md) | Real GPGPU M debug scenarios via sv_query |
| [validation/reviews/2026-12-07_bcfd9d50.md](validation/reviews/2026-12-07_bcfd9d50.md) | **P208.1 re-audit**: PASS WITH CAVEATS; 3 P1 fixed |
| [validation/reviews/2026-12-07_6a990e7c.md](validation/reviews/2026-12-07_6a990e7c.md) | **P208.1 review**: FAIL (3 P1 array/2-D/query precision; reworked) |
| [validation/reviews/2026-12-07_7575d3d2.md](validation/reviews/2026-12-07_7575d3d2.md) | **P208.2b final**: PASS WITH CAVEATS; no P0/P1 |
| [validation/reviews/2026-12-07_63697614.md](validation/reviews/2026-12-07_63697614.md) | **P208.2b re-audit**: FAIL (PortSymbol/NetSymbol + initializer residuals; reworked) |
| [validation/reviews/2026-12-07_6ef14500.md](validation/reviews/2026-12-07_6ef14500.md) | **P208.2b review**: FAIL (shadow/runtime-bound P1; reworked) |
| [validation/reviews/2026-12-08_1cac171a.md](validation/reviews/2026-12-08_1cac171a.md) | **P208.2c re-audit**: FAIL (default/case select P1; reworked) |
| [validation/reviews/2026-12-08_a8eee6fa.md](validation/reviews/2026-12-08_a8eee6fa.md) | **P208.2c re-audit**: FAIL (compound else; reworked) |
| [validation/reviews/2026-12-08_8b426da7.md](validation/reviews/2026-12-08_8b426da7.md) | **P208.2c re-audit**: FAIL (guarded elseif; reworked) |
| [validation/reviews/2026-12-08_d4a97512.md](validation/reviews/2026-12-08_d4a97512.md) | **P208.2c re-audit**: FAIL (elseif/mixed case; reworked) |
| [validation/reviews/2026-12-07_035e4839.md](validation/reviews/2026-12-07_035e4839.md) | **P208.2c re-audit**: FAIL (sequential select P1; reworked) |
| [validation/reviews/2026-12-07_e3e4daab.md](validation/reviews/2026-12-07_e3e4daab.md) | **P208.2c re-audit**: FAIL (ev_bypass/chain P1; reworked) |
| [validation/reviews/2026-12-07_accf8a4e.md](validation/reviews/2026-12-07_accf8a4e.md) | **P208.2c review**: FAIL (false bus/unknown P1; reworked) |
| [validation/reviews/2026-12-09_f0e48972.md](validation/reviews/2026-12-09_f0e48972.md) | **P210.4 re-audit**: PASS WITH CAVEATS (F1/F2 closed; P2 tracked) |
| [validation/reviews/2026-12-09_80ec8e47.md](validation/reviews/2026-12-09_80ec8e47.md) | **P210.4 review**: FAIL (call/condition scoping P1; reworked) |
| [validation/reviews/2026-12-08_2f7f2409.md](validation/reviews/2026-12-08_2f7f2409.md) | **0.3.17 final delta review**: PASS WITH CAVEATS; tag-ready |
| [validation/reviews/2026-12-08_34354650.md](validation/reviews/2026-12-08_34354650.md) | **0.3.17 final re-audit**: PASS WITH CAVEATS; tag-ready |
| [validation/reviews/2026-12-08_79054d03.md](validation/reviews/2026-12-08_79054d03.md) | **0.3.17 re-audit**: FAIL (async-reset constant else; reworked) |
| [validation/reviews/2026-12-08_c94b4041.md](validation/reviews/2026-12-08_c94b4041.md) | **0.3.17 release review**: FAIL (reverse OR guard; reworked) |
| [validation/reviews/2026-12-08_506112cf.md](validation/reviews/2026-12-08_506112cf.md) | **P208.3 review**: PASS WITH CAVEATS; no P0/P1 |
| [validation/reviews/2026-12-12_6b9438b.md](validation/reviews/2026-12-12_6b9438b.md) | **P213.1 review + re-audit**: READY; R-01/R-02/R-03 closed; final gate 3841/4/126 |
| [validation/reviews/2026-12-12_193f635.md](validation/reviews/2026-12-12_193f635.md) | **P213.2 review + 2 re-audits**: READY; R-01 P1 + N-01..N-03 closed; gate 3860/4/126 |
| [validation/reviews/2026-12-12_9b26134f.md](validation/reviews/2026-12-12_9b26134f.md) | **P213.3.1 review + 2 re-audits**: READY WITH CAVEATS; R-01 P1 + N-01 closed; N-02 docs fixed; gate 3873/4/126 |
| [validation/reviews/2026-12-12_245ab82c.md](validation/reviews/2026-12-12_245ab82c.md) | **P213.3.2 review + re-audit**: READY WITH CAVEATS; R-01 P1 closed; producer deferred to P213.5 v2; gate 3892/4/126 |
| [validation/reviews/2026-12-12_338bf745.md](validation/reviews/2026-12-12_338bf745.md) | **P213.3.3 review**: READY WITH CAVEATS; no P0/P1; replication fill/coverage/docs P2 fixed after; gate 3902/4/126 |
| [validation/reviews/2026-12-12_de67cbc9.md](validation/reviews/2026-12-12_de67cbc9.md) | **P213.4.1 review + 2 re-audits**: READY WITH CAVEATS; scope-prefix P1 closed; gate 3911/4/126 |
| [validation/reviews/2026-12-12_5c25edd8.md](validation/reviews/2026-12-12_5c25edd8.md) | **P213.4.2 review + re-audit**: READY WITH CAVEATS; real CLI accessor P1 closed; compact/contract P2 tracked; gate 3915/4/126 |
| [validation/reviews/2026-12-12_ceaa556c.md](validation/reviews/2026-12-12_ceaa556c.md) | **P213.5.1 review + re-audit**: READY WITH CAVEATS; alias-range P1 closed; flag-on 3919/1 fingerprint; gate 3920/4/126 |
| [validation/reviews/2026-12-12_7e72c385.md](validation/reviews/2026-12-12_7e72c385.md) | **P213.5.2 review**: READY WITH CAVEATS; default producer + cache 3.6 + graph_sha-only fingerprint; gate 3920/4/126 |
| [validation/reviews/2026-12-12_fce769cf.md](validation/reviews/2026-12-12_fce769cf.md) | **P214.1/2 review**: READY WITH CAVEATS; apply + target cutover; cache 3.7/equal-width/skip fixes after; gate 3931/4/126 |
| [validation/reviews/2026-12-12_53cabe69.md](validation/reviews/2026-12-12_53cabe69.md) | **P214.3 review + re-audit**: READY WITH CAVEATS; truncation/zero/signed extension; cache 3.8; gate 3937/4/126 |
| [validation/reviews/2026-12-13_cfb2ea7b.md](validation/reviews/2026-12-13_cfb2ea7b.md) | **P214.4.1 review**: READY WITH CAVEATS; literal/whole replication producers; snapshot v2 tracked P214.6; gate 3940/4/126 |
| [validation/reviews/2026-12-13_b066c545.md](validation/reviews/2026-12-13_b066c545.md) | **P211.4e review + re-audit**: READY WITH CAVEATS; nested generate scope P1 closed; cache 4.1; gate 3944/2/126 |
| [validation/reviews/2026-12-13_d29e7a38.md](validation/reviews/2026-12-13_d29e7a38.md) | **P211.5 review + 2 re-audits**: READY WITH CAVEATS; dynamic/user-call/function scope closed; cache 4.4; gate 3948/0 |
| [validation/reviews/2026-12-13_ffa2aa3e.md](validation/reviews/2026-12-13_ffa2aa3e.md) | **P211.5.2 review + re-audit**: READY WITH CAVEATS; lexical branch shadow/nested fixed; cache 4.6; gate 3951/0 |
| [validation/reviews/2026-12-13_feb61ebb.md](validation/reviews/2026-12-13_feb61ebb.md) | **P211.6 review**: READY WITH CAVEATS; legacy scope mapper removed/guard; scanner 2775; gate 3952/0 |
| [validation/reviews/2026-12-13_p211_7.md](validation/reviews/2026-12-13_p211_7.md) | **P211.7 final review**: PASS WITH CAVEATS; scope 19/19 + GPGPU smoke + bit layout; gate 3952/0 |
| [validation/reviews/2026-12-13_p215_2_initial.md](validation/reviews/2026-12-13_p215_2_initial.md) | **P215.2.2 initial review**: NOT READY; multi-branch driver P1 |
| [validation/reviews/2026-12-13_p215_2_readdendum2.md](validation/reviews/2026-12-13_p215_2_readdendum2.md) | **P215.2.2 re-audit 2**: NOT READY; same-condition residual P1 |
| [validation/reviews/2026-12-13_p215_2_readdendum3.md](validation/reviews/2026-12-13_p215_2_readdendum3.md) | **P215.2.2 re-audit 3**: READY WITH CAVEATS; shared-source closed; constant P2 |
| [validation/reviews/2026-12-13_p215_2_readdendum4.md](validation/reviews/2026-12-13_p215_2_readdendum4.md) | **P215.2.2 final review**: READY WITH CAVEATS; constant P2 closed; no P0/P1 |
| [validation/reviews/2026-12-13_p215_2_3_initial.md](validation/reviews/2026-12-13_p215_2_3_initial.md) | **P215.2.3 initial review**: NOT READY; cache 5.1 + dynamic dst P1s |
| [validation/reviews/2026-12-13_p215_2_3_readdendum.md](validation/reviews/2026-12-13_p215_2_3_readdendum.md) | **P215.2.3 final review**: READY WITH CAVEATS; P1s closed; no P0/P1 |
| [validation/reviews/2026-12-13_p215_2_4.md](validation/reviews/2026-12-13_p215_2_4.md) | **P215.2.4 review**: READY WITH CAVEATS; dead writers removed; no P0/P1 |
| [validation/reviews/2026-12-13_p215_2_5_initial.md](validation/reviews/2026-12-13_p215_2_5_initial.md) | **P215.2.5 initial review**: NOT READY; silent unbound struct/assign DRIVER edges |
| [validation/reviews/2026-12-13_p215_2_5_readdendum.md](validation/reviews/2026-12-13_p215_2_5_readdendum.md) | **P215.2.5 final review**: READY WITH CAVEATS; R-01 closed; no P0/P1 |
| [validation/reviews/2026-12-13_p215_2_6.md](validation/reviews/2026-12-13_p215_2_6.md) | **P215.2.6 review**: READY WITH CAVEATS; parity true; no P0/P1 |
| [validation/reviews/2026-12-14_p215_3_1_initial.md](validation/reviews/2026-12-14_p215_3_1_initial.md) | **P215.3.1 initial review**: NOT READY; tautological P214.3 parity |
| [validation/reviews/2026-12-14_p215_3_1_readdendum.md](validation/reviews/2026-12-14_p215_3_1_readdendum.md) | **P215.3.1 re-audit**: NOT READY; truncation/zero still tautological |
| [validation/reviews/2026-12-14_p215_3_1_readdendum2.md](validation/reviews/2026-12-14_p215_3_1_readdendum2.md) | **P215.3.1 final review**: READY WITH CAVEATS; R-01 closed |
| [validation/reviews/2026-12-14_p215_3_3_final.md](validation/reviews/2026-12-14_p215_3_3_final.md) | **P215.3.3 final review**: READY WITH CAVEATS; P1-1/P1-2 closed, P2 tracked |
| [validation/reviews/2026-12-14_p215_3_2b_final.md](validation/reviews/2026-12-14_p215_3_2b_final.md) | **P215.3.2b Round-2 review**: READY WITH CAVEATS; P0/P1=0, multidim P1 closed; P2 tracked (sha256 6ec63729…) |
| [validation/reviews/2026-12-14_c0ff3ae.md](validation/reviews/2026-12-14_c0ff3ae.md) | **P215.3.2c review**: READY WITH CAVEATS; P0/P1=0, 43 fixtures + Verilator; P2 query provenance tracked to P215.4 (sha256 5491e217…) |
| [validation/reviews/2026-12-14_p215_4a_review_v2.md](validation/reviews/2026-12-14_p215_4a_review_v2.md) | **P215.4a re-review**: READY WITH CAVEATS; P0/P1=0, P2=6; F1–F4 closed, P2-2 fixed in delta, P2-1/P2-3/P2-4/P2-5/P2-6 registered for P215.4b/P215.3.2d/e/P215.4 (sha256 06cbe49d…) |
| [validation/reviews/2026-12-15_p215_4a_review_v2_addendum.md](validation/reviews/2026-12-15_p215_4a_review_v2_addendum.md) | **P215.4a delta addendum**: READY; new P0/P1/P2=0; P2-2 closed/verified; 5 P2 residuals retained under P215.4b/P215.3.2d/e/P215.4 (sha256 f844b935…) |
| [validation/reviews/2026-12-15_p215_3_2d_review.md](validation/reviews/2026-12-15_p215_3_2d_review.md) | **P215.3.2d initial review**: FAIL; P0 R-1 marker not edge-unique/slice override hidden; P1 R-2 element-only destinations; P2 R-3..R-7; fixes applied, superseded by second review (sha256 95ddfa80…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview.md](validation/reviews/2026-12-15_p215_3_2d_rereview.md) | **P215.3.2d second re-audit**: FAIL; P0 R-8 explicit-range non-continuous driver hidden; P1 R-9 duplicate-whole overcount; P2 R-10..R-12; R-1/R-2 closed, R-3..R-7 closed/addressed; corrections applied (sha256 30bd0517…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview3.md](validation/reviews/2026-12-15_p215_3_2d_rereview3.md) | **P215.3.2d third re-audit**: FAIL; P0 R-13 expression-RHS explicit-range override hidden by class-3 typed bits; P2 R-14 overlap multiplicity coverage; R-1..R-12 closed as filed; fixes applied, fourth re-audit pending (sha256 3620c15f…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview4.md](validation/reviews/2026-12-15_p215_3_2d_rereview4.md) | **P215.3.2d fourth re-audit**: FAIL; P0 R-13 partial (constant/mixed/nested/always ternary, $unsigned); P0 R-15 default-depth direct driver hidden; P0 R-16 range-less sibling leak/false claim; P2 R-17/R-18; R-1..R-12 and R-14 closed as filed; fixes applied, fifth re-audit pending (sha256 a17236da…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview5.md](validation/reviews/2026-12-15_p215_3_2d_rereview5.md) | **P215.3.2d fifth re-audit**: FAIL; P0 R-13 mixed ternary signal arm suppressed by sibling materialization; P2 R-17/R-18; R-15/R-16 closed as filed; R-1..R-14 closed from prior passes; fixes applied, sixth re-audit pending (sha256 a47fcfad…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview6.md](validation/reviews/2026-12-15_p215_3_2d_rereview6.md) | **P215.3.2d sixth re-audit**: READY WITH CAVEATS; P0=0/P1=0; P2 R-19 always-block condition attribution for signed/cast/select/nested arms; R-13/R-15/R-16/R-17/R-18 closed as filed; R-1..R-12, R-14 closed from prior passes; R-19 fix applied, seventh re-audit pending (sha256 1ed90c51…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview7.md](validation/reviews/2026-12-15_p215_3_2d_rereview7.md) | **P215.3.2d seventh re-audit**: FAIL; P0=0/P1 R-20 system-cast-wrapped conditionals hidden (whole-RHS and nested arm); R-19 closed for listed arm shapes; R-1..R-18 remain closed; R-20 fix applied; eighth re-audit followed (sha256 5e7f5fd6…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview8.md](validation/reviews/2026-12-15_p215_3_2d_rereview8.md) | **P215.3.2d eighth re-audit**: READY WITH CAVEATS; P0=0/P1=0/P2=0 open; R-20 closed, R-19 closed for listed arm shapes; R-1..R-18 remain closed; safe-to-commit Yes, C-243 may leave scoped Yes (sha256 f7f7914b…); C-243 promoted verified |
| [validation/reviews/2026-12-15_p215_3_2d_rereview8_addendum.md](validation/reviews/2026-12-15_p215_3_2d_rereview8_addendum.md) | **P215.3.2d eighth addendum**: READY WITH CAVEATS; P0=0/P1=0; P2 docs/process F1/F2 corrected; final gate hash and v9→v10 code/test delta verified; C-243 verified; safe-to-commit Yes with docs-only caveat (sha256 1ecdac00…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview8_final.md](validation/reviews/2026-12-15_p215_3_2d_rereview8_final.md) | **P215.3.2d eighth final docs check**: NOT CONFIRMED; P0=0/P1=0; F2 resolved, F1 stale evidence line still open at that check; no blocking code/test finding (sha256 e179fb9e…) |
| [validation/reviews/2026-12-15_p215_3_2d_rereview8_final2.md](validation/reviews/2026-12-15_p215_3_2d_rereview8_final2.md) | **P215.3.2d eighth final confirmation**: PASS; P0=0/P1=0/P2=0 open; F1 closed, F2 resolved; final tree safe-to-commit Yes; 44-file patch/gate hashes verified (sha256 c6592aa2…) |
| [validation/reviews/2026-12-15_p215_4b_review1.md](validation/reviews/2026-12-15_p215_4b_review1.md) | **P215.4b round-1 review**: CHANGES REQUIRED; P0=0, P1=2 (multi-source target-wide IR, unknown-mapping false verify), P2=4; mechanisms/tests otherwise valid; fixes applied, re-review pending (sha256 e9192481…) |
| [validation/reviews/2026-12-15_p215_4b_review2.md](validation/reviews/2026-12-15_p215_4b_review2.md) | **P215.4b round-2 review**: CHANGES REQUIRED; P0=0, P1=2 (unknown mapping false-contradicted/dropped driver, multi-bit bracket-ID `_rel_bit` regression), P2=3; multi-source IR and fanout closed; fixes applied, re-review pending (sha256 27dca96f…) |
| [validation/reviews/2026-12-15_p215_4b_review3.md](validation/reviews/2026-12-15_p215_4b_review3.md) | **P215.4b round-3 review**: CHANGES REQUIRED; P0=0, P1=1 (non-function unsupported-operator member layouts still false-verify), P2=1 (stale docs); round-2 P1s closed; fixes applied, re-review pending (sha256 265f7b94…) |
| [validation/reviews/2026-12-15_p215_4b_review4.md](validation/reviews/2026-12-15_p215_4b_review4.md) | **P215.4b round-4 review**: CHANGES REQUIRED; P0=0, P1=1 (existing bit child bypasses packed-parent unknown guard), P2=1 (doc cleanup); whole-member unsupported-operator fix closed; fixes applied, re-review pending (sha256 959383e8…) |
| [validation/reviews/2026-12-15_p215_4b_review5.md](validation/reviews/2026-12-15_p215_4b_review5.md) | **P215.4b round-5 review**: READY WITH CAVEATS; P0=0, P1=0, P2=2 (test-count doc, nested/known bit-child layout residual scope); rectified pending final frozen gate/addendum (sha256 dbd0a436…) |
| [validation/reviews/2026-12-15_p215_4b_final_addendum.md](validation/reviews/2026-12-15_p215_4b_final_addendum.md) | **P215.4b final addendum**: SAFE TO COMMIT; P0=0/P1=0/P2=1 (administrative pre-addendum file-count record, corrected); final gate 4078, code/test/tool hash `23cf7244…`, gate log sha256 `3b3813d9…` (sha256 d97e8698…) |
| [validation/reviews/2026-12-16_bf45ab9b.md](validation/reviews/2026-12-16_bf45ab9b.md) | **P215.3.3a initial WIP review**: NOT READY; P0=0/P1=1/P2=9 (default-mode net-init whole-multidim flat-bit fabrication; guard missed contractless driver refs); P1 fixed and re-audited (sha256 482f2a9d…) |
| [validation/reviews/2026-12-16_1415e286_design.md](validation/reviews/2026-12-16_1415e286_design.md) | **P215.3.3a retrospective design review**: READY WITH CAVEATS; P0=0/P1=0/P2=6; Rule Card/closure dependency now present; explicitly retrospective, not pre-implementation design evidence (sha256 ec75a1fc…) |
| [validation/reviews/2026-12-16_1415e286_wip_rereview.md](validation/reviews/2026-12-16_1415e286_wip_rereview.md) | **P215.3.3a WIP re-audit**: READY WITH CAVEATS; P0=0/P1=0; P1-1 closed at 1415e286; resolver consumer proof and default net-init regression verified; P2 residuals registered (sha256 92dae436…) |
| [validation/reviews/2026-12-16_f98df3f3_closure.md](validation/reviews/2026-12-16_f98df3f3_closure.md) | **P215.3.3a final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=5; P1-1 closed; final code/test/tool tree matches full gate 4111/0; residual backlog and retrospective design-review caveat registered (sha256 c1a59ff1…) |
| [validation/reviews/2026-12-16_f6f3aec9_final_addendum.md](validation/reviews/2026-12-16_f6f3aec9_final_addendum.md) | **P215.3.3a final docs addendum**: SAFE TO CLOSE/COMMIT; P0=0/P1=0/P2=0 new; code/test/tool hash unchanged; C-245 verified, closure artifact archived/indexed, plan revision 3/current P215.3.3b, docs checks pass (sha256 79780fc1…) |
| [validation/reviews/2026-12-16_e507720f_design.md](validation/reviews/2026-12-16_e507720f_design.md) | **P215.3.3b pre-implementation design review**: NOT READY; P0=0/P1=4/P2=5; width-None query false-verify, signedness normalization, repair precedence, port layout ownership; revised card + design re-review required before code (sha256 b7b1f27d…) |
| [validation/reviews/2026-12-16_dc8a69a0_design_rereview.md](validation/reviews/2026-12-16_dc8a69a0_design_rereview.md) | **P215.3.3b design re-review**: READY WITH CAVEATS; P0=0/P1=0/P2=4; all four initial P1s resolved; p215.3.3d owns port layout; implementation may start after bookkeeping fixes (sha256 532cd073…) |
| [validation/reviews/2026-12-16_94e364d4_wip.md](validation/reviews/2026-12-16_94e364d4_wip.md) | **P215.3.3b WIP round 1**: NOT READY; P0=0/P1=2/P2=5; DriverRef width/signed-None query guard missing; approved signed-fill precedence narrowed after design approval; post-approval selected/port boundary needs design addendum; P1 fixes applied pending re-audit (sha256 046bb354…) |
| [validation/reviews/2026-12-16_46b0d9f8_design_addendum.md](validation/reviews/2026-12-16_46b0d9f8_design_addendum.md) | **P215.3.3b design addendum**: NOT READY; P0=0/P1=2/P2=4; ref-wide DriverRef query guard is a new query axis and full-suite-red; narrow to declaration-authority endpoints/claim-relevant edges; residual/PLAN/claims registration pending; selected/port boundaries, signed precedence and shared symbol source accepted (sha256 98f3a671…) |
| [validation/reviews/2026-12-16_50a72f1f_design_rereview.md](validation/reviews/2026-12-16_50a72f1f_design_rereview.md) | **P215.3.3b design-addendum re-review**: READY WITH CAVEATS; P0=0/P1=0/P2=5; narrowed declaration-authority DriverRef guard approved; CRAP/frozen counts/contractless and unrelated-port controls/generate-parent wording remain finalization P2 (sha256 97986279…) |
| [validation/reviews/2026-12-16_12f369ec_closure.md](validation/reviews/2026-12-16_12f369ec_closure.md) | **P215.3.3b final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=1; frozen code/test/tool tree safe to close; final gate 4135/0; P2 is the planned docs-only C-246/PLAN/card/index closure (sha256 159e04e9…) |
| [validation/reviews/2026-12-16_47ac1ff5_final_addendum.md](validation/reviews/2026-12-16_47ac1ff5_final_addendum.md) | **P215.3.3b final docs-only addendum**: READY; P0=0/P1=0/P2=0; docs-only closure, C-246 verified, PLAN revision 8, closure artifact/ledger verified; code/test/tool hash unchanged (sha256 5b89a458…) |
| [validation/reviews/2026-12-16_4015c4e1_design.md](validation/reviews/2026-12-16_4015c4e1_design.md) | **P215.3.3c design review**: READY WITH CAVEATS; P0=0/P1=0/P2=9; call-assign canonical identity + shared layout direction approved; P2 clarifications to incorporate before coding; reviewer worker session `ses_d833bbef4ffeGX9aouR7ukl1Zm` (sha256 a5d855d9…) |
| [validation/reviews/2026-12-16_452f6f96_wip.md](validation/reviews/2026-12-16_452f6f96_wip.md) | **P215.3.3c WIP round 1**: READY WITH CAVEATS; P0=0/P1=0/P2=3; shared destination authority accepted for WIP/merge; C-HIER/C-MISSING, predicate hardening and load-bearing tests P2; reviewer worker session `ses_d82d572a3ffe79igqnzHL8se1R` (sha256 5ee94d40…) |
| [validation/reviews/2026-12-16_fd904820_wip_rereview.md](validation/reviews/2026-12-16_fd904820_wip_rereview.md) | **P215.3.3c WIP P2 delta re-review**: READY WITH CAVEATS; P0=0/P1=0/P2=1 (card claim-contract wording fixed at c948d3d3); code/test P2s resolved; reviewer worker session `ses_d82d572a3ffe79igqnzHL8se1R` (sha256 fb3405a7…) |
| [validation/reviews/2026-12-16_8b4a1056_closure.md](validation/reviews/2026-12-16_8b4a1056_closure.md) | **P215.3.3c final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=1; frozen code/test/tool tree safe to close; final gate 4158/0; only planned docs-only C-247/PLAN/card/index closure remains (sha256 5e54168f…) |
| [validation/reviews/2026-12-16_5d8d03a0_final_addendum.md](validation/reviews/2026-12-16_5d8d03a0_final_addendum.md) | **P215.3.3c final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=1; only stale CURRENT_TODO cache baseline label; code/test/tool hash unchanged; label fixed docs-only (sha256 9c253723…) |
| [validation/reviews/2026-12-16_c665a0ae_design.md](validation/reviews/2026-12-16_c665a0ae_design.md) | **P215.3.3d design review r1**: NOT READY; P0=0/P1=2/P2=13; stale snapshot false-verified and map-miss/unknown-clears-known P1s; design r2 revision pending re-review (header says P2=10, findings enumerate P2-1..13) |
| [validation/reviews/2026-12-16_d67b2df3_wip.md](validation/reviews/2026-12-16_d67b2df3_wip.md) | **P215.3.3d WIP review r1**: READY WITH CAVEATS; P0=0/P1=0/P2=12; port authority/completeness/provenance sound; P2 test/legacy/contract details; merge acceptable for incremental series (sha256 9efba80f…) |
| [validation/reviews/2026-12-16_e4493068_wip_rereview.md](validation/reviews/2026-12-16_e4493068_wip_rereview.md) | **P215.3.3d WIP delta re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=3 (test coverage + old-snapshot residual); merge acceptable for incremental series (sha256 7243d591…) |
| [validation/reviews/2026-12-16_2504a638_closure.md](validation/reviews/2026-12-16_2504a638_closure.md) | **P215.3.3d final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=3; required gate 105 tests + static pass; array-bridge regression fixed; safe to close under incremental-series policy; full canonical deferred to P215.6 (sha256 3f34dbd4…) |
| [validation/reviews/2026-12-16_b64ef9c2_final_addendum.md](validation/reviews/2026-12-16_b64ef9c2_final_addendum.md) | **P215.3.3d final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=1 (stale task-card re-review-pending line); code/test/tool unchanged; required gate evidence consistent; full canonical deferred to P215.6 (sha256 4a56fdd0…) |
| [validation/reviews/2026-12-16_851ce138_design_rereview.md](validation/reviews/2026-12-16_851ce138_design_rereview.md) | **P215.3.3d design re-review r2**: NOT READY; P0=0/P1=2/P2=6; fresh graph-cache provenance unspecified and map completeness has no mechanical producer; design r3 pending (sha256 fa616a47…) |
| [validation/reviews/2026-12-16_6cfb98ea_design_rereview.md](validation/reviews/2026-12-16_6cfb98ea_design_rereview.md) | **P215.3.3d design re-review r3**: READY WITH CAVEATS; P0=0/P1=0/P2=4; cache/snapshot provenance and traversal completeness resolved; implementation may start after P2-20..23 clarifications (sha256 8009a1d2…) |
| [validation/reviews/2026-12-16_04934c21_design.md](validation/reviews/2026-12-16_04934c21_design.md) | **P215.3.2e design review r1**: NOT READY; P0=0/P1=3/P2=10; single element width writer, marker consumption/stale-snapshot, and (0,0) class-property ambiguity; split 3.2e-1/3.2e-2 accepted in principle (sha256 4722e7f8…) |
| [validation/reviews/2026-12-17_1cb6d426_design_rereview.md](validation/reviews/2026-12-17_1cb6d426_design_rereview.md) | **P215.3.2e design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=6; P1-1/2/3 resolved; implementation gate open for 3.2e-1 after P2-A/B/C; split single leaf + milestones (sha256 b4043844…) |
| [validation/reviews/2026-12-17_0df17625_wip.md](validation/reviews/2026-12-17_0df17625_wip.md) | **P215.3.2e-1 WIP round 1**: READY WITH CAVEATS; P0=0/P1=0/P2=10; slice-1 mechanism correct; W-P2s tracked (sha256 1888459f…) |
| [validation/reviews/2026-12-17_91321912_wip_rereview.md](validation/reviews/2026-12-17_91321912_wip_rereview.md) | **P215.3.2e-1 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=3; two closure-blocker P2s (graph_builder guard; legacy no-resolved_driver) (sha256 32345133…) |
| [validation/reviews/2026-12-17_9bc67fac_wip_rereview3.md](validation/reviews/2026-12-17_9bc67fac_wip_rereview3.md) | **P215.3.2e-1 WIP delta round 3**: READY WITH CAVEATS; P0=0/P1=0/P2=2; two residual P2s (array guard condition; legacy conservative scope) (sha256 9c7fe51b…) |
| [validation/reviews/2026-12-17_ffda5a29_wip_rereview4.md](validation/reviews/2026-12-17_ffda5a29_wip_rereview4.md) | **P215.3.2e-1 WIP delta round 4**: READY; P0=0/P1=0/P2=0; no remaining WIP closure blocker; merge acceptable; closure review pending (sha256 02d13658…) |
| [validation/reviews/2026-12-17_374f23ef_closure.md](validation/reviews/2026-12-17_374f23ef_closure.md) | **P215.3.2e-1 milestone closure**: READY WITH CAVEATS; P0=0/P1=0/P2=3; required gate 243 tests + static pass; safe to close milestone 3.2e-1; parent remains in progress for 3.2e-2 (sha256 bbc81d27…) |
| [validation/reviews/2026-12-17_594ebb6b_final_addendum.md](validation/reviews/2026-12-17_594ebb6b_final_addendum.md) | **P215.3.2e-1 final docs-only addendum**: READY; P0=0/P1=0/P2=1 (stale PLAN closure note saying C-249 pending; fixed docs-only); code/test/tool hash unchanged; parent still open for 3.2e-2 (sha256 684949a5…) |
| [validation/reviews/2026-12-17_5b27f99f_wip.md](validation/reviews/2026-12-17_5b27f99f_wip.md) | **P215.3.2e-2 WIP round 5**: NOT READY; P0=0/P1=1/P2=5; function-return DRIVER post-bind missing src_end/dst_end; fix pending |
| [validation/reviews/2026-12-17_205a475d_wip_rereview.md](validation/reviews/2026-12-17_205a475d_wip_rereview.md) | **P215.3.2e-2 WIP delta round 6**: READY WITH CAVEATS; P0=0/P1=0/P2=1 (docs-only task-formal residual); WIP acceptable for merge; final closure pending |
| [validation/reviews/2026-12-17_df0ec7c7_closure.md](validation/reviews/2026-12-17_df0ec7c7_closure.md) | **P215.3.2e final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=2; required gate 290 tests + static pass; both milestones closed; safe to close P215.3.2e; C-250 verified; next P215.3.2f (sha256 aa0e1600…) |
| [validation/reviews/2026-12-17_e9492ecf_final_addendum.md](validation/reviews/2026-12-17_e9492ecf_final_addendum.md) | **P215.3.2e final docs-only addendum**: READY; P0=0/P1=0/P2=1 informational count annotation; code/test/tool hash unchanged; P215.3.2e closed, P215.3.2f current; C-250 verified (sha256 57882135…) |
| [validation/reviews/2026-12-17_e531246e_design.md](validation/reviews/2026-12-17_e531246e_design.md) | **P215.3.2f design review r1**: NOT READY; P0=0/P1=5/P2=5; element-only applicability, Q1 Option A, conditional always rows, mixed-group skip, 3.2g boundary; design r2 revision pending re-review (sha256 ec96f018…) |
| [validation/reviews/2026-12-17_6229af42_design_rereview.md](validation/reviews/2026-12-17_6229af42_design_rereview.md) | **P215.3.2f design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=7; five P1s resolved by design; implementation gate open (sha256 b9edceb8…) |
| [validation/reviews/2026-12-17_13bfb758_wip.md](validation/reviews/2026-12-17_13bfb758_wip.md) | **P215.3.2f WIP round 1**: NOT READY; P0=0/P1=2/P2=8; query/claim fallback overclaim and same-root overlap regression; fix pending |
| [validation/reviews/2026-12-17_d3400658_wip_rereview.md](validation/reviews/2026-12-17_d3400658_wip_rereview.md) | **P215.3.2f WIP delta round 2**: NOT READY; P0=0/P1=1/P2=3; marker schema change without cache/snapshot bump → warm-cache false verified; fix pending |
| [validation/reviews/2026-12-17_af70331d_wip_rereview3.md](validation/reviews/2026-12-17_af70331d_wip_rereview3.md) | **P215.3.2f WIP delta round 3**: READY WITH CAVEATS; P0=0/P1=0/P2=1; cache 5.21/graph 78/snapshot v2; WIP acceptable for merge; final closure pending |
| [validation/reviews/2026-12-17_f4859329_closure.md](validation/reviews/2026-12-17_f4859329_closure.md) | **P215.3.2f final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=2; required gate 337 tests + static pass; safe to close P215.3.2f; C-251 verified; next P215.3.2g (sha256 36a22c68…) |
| [validation/reviews/2026-12-17_d0a53437_final_addendum.md](validation/reviews/2026-12-17_d0a53437_final_addendum.md) | **P215.3.2f final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=2 docs wording; code/test/tool hash unchanged; P215.3.2f closed, P215.3.2g current; C-251 verified (sha256 ce60ceeb…) |
| [validation/reviews/2026-12-17_5d541fd9_design.md](validation/reviews/2026-12-17_5d541fd9_design.md) | **P215.3.2g design review r1**: NOT READY; P0=0/P1=1/P2=4; unmarked+explicit RTL bit edge ambiguity in G2 census; r2 revision pending (sha256 09ec5567…) |
| [validation/reviews/2026-12-17_2bd05c4c_design_rereview.md](validation/reviews/2026-12-17_2bd05c4c_design_rereview.md) | **P215.3.2g design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=4; explicit RTL vs synthesized edge taxonomy closed; implementation gate open after green Step-0 census (sha256 6a3096ba…) |
| [validation/reviews/2026-12-17_819dd979_wip.md](validation/reviews/2026-12-17_819dd979_wip.md) | **P215.3.2g WIP round 1**: READY WITH CAVEATS; P0=0/P1=0/P2=8; legacy producer deletion complete, census verified; P2s pending before closure |
| [validation/reviews/2026-12-17_a4e3f07d_wip_rereview.md](validation/reviews/2026-12-17_a4e3f07d_wip_rereview.md) | **P215.3.2g WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=1; all round1 P2s closed; 3.2g suite 25 pass; merge acceptable; final closure pending |
| [validation/reviews/2026-12-17_ec8dd4c5_closure.md](validation/reviews/2026-12-17_ec8dd4c5_closure.md) | **P215.3.2g final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=4; required gate 439 + static pass; safe to close P215.3.2g; C-252 verified; next P215.4c (sha256 8b3c218c…) |
| [validation/reviews/2026-12-17_49e1ba75_final_addendum.md](validation/reviews/2026-12-17_49e1ba75_final_addendum.md) | **P215.3.2g final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=3 docs wording; docs-only boundary intact; P215.3.2g closed, current leaf P215.4c (sha256 f772eb47…) |
| [validation/reviews/2026-12-17_d7b5a704_design.md](validation/reviews/2026-12-17_d7b5a704_design.md) | **P215.4c design review r1**: NOT READY; P0=0/P1=5/P2=6; unknown projection contract etc.; design r2 revision pending (sha256 35c0af13…) |
| [validation/reviews/2026-12-17_14c882cc_design_rereview.md](validation/reviews/2026-12-17_14c882cc_design_rereview.md) | **P215.4c design re-review r2**: NOT READY; P0=0/P1=1/P2=7; genuine [1:0]/[3:0] bus falsely marked unknown_layout; r3 fix pending (sha256 d9c97c03…) |
| [validation/reviews/2026-12-17_dd4a266a_design_rereview3.md](validation/reviews/2026-12-17_dd4a266a_design_rereview3.md) | **P215.4c design re-review r3**: NOT READY; P0=0/P1=1/P2=2; write-only 2-bit unpacked element misclassified unknown_layout; r4 fix pending |
| [validation/reviews/2026-12-17_d7c282b8_design_rereview4.md](validation/reviews/2026-12-17_d7c282b8_design_rereview4.md) | **P215.4c design re-review r4**: NOT READY; P0=0/P1=1/P2=2; 2-bit packed struct member misclassified unknown_layout; r5 fix pending |
| [validation/reviews/2026-12-17_ed0bcbd7_design_rereview5.md](validation/reviews/2026-12-17_ed0bcbd7_design_rereview5.md) | **P215.4c design re-review r5 (strata-local fallback)**: READY WITH CAVEATS; P0=0/P1=0/P2=3; implementation gate open (sha256 af6c614a…) |
| [validation/reviews/2026-12-18_275cef10_wip.md](validation/reviews/2026-12-18_275cef10_wip.md) | **P215.4c WIP round 1**: NOT READY; P0=0/P1=3/P2=6; GraphSession module, consistency missing-bit, fanout missing mapped bit; fix pending |
| [validation/reviews/2026-12-18_8c106862_wip_rereview.md](validation/reviews/2026-12-18_8c106862_wip_rereview.md) | **P215.4c WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=2; P1s fixed; WIP merge allowed; closure pending |
| [validation/reviews/2026-12-18_623320be_closure.md](validation/reviews/2026-12-18_623320be_closure.md) | **P215.4c final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=4; gate 398/2 + static pass; safe to close P215.4c; C-253 verified; next P215.4d (sha256 275f4c00…) |
| [validation/reviews/2026-12-18_ed17f9a2_final_addendum.md](validation/reviews/2026-12-18_ed17f9a2_final_addendum.md) | **P215.4c final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=1 (CURRENT_TODO one-line stale current fixed); docs-only boundary intact; P215.4c closed, P215.4d current (sha256 f6135ba6…) |
| [validation/reviews/2026-12-18_be74b81d_design.md](validation/reviews/2026-12-18_be74b81d_design.md) | **P215.4d design review r1**: NOT READY; P0=0/P1=6/P2=7; phase order/snapshot/struct precedence/Phase E/variant matrix issues; r2 revision pending |
| [validation/reviews/2026-12-18_8c8547bd_design_rereview.md](validation/reviews/2026-12-18_8c8547bd_design_rereview.md) | **P215.4d design re-review r2**: NOT READY; P0=0/P1=2/P2=7; matrix determinism + M7 naming conflict; r3 revision pending |
| [validation/reviews/2026-12-18_77961ddb_design_rereview3.md](validation/reviews/2026-12-18_77961ddb_design_rereview3.md) | **P215.4d design re-review r3**: NOT READY; P0=0/P1=1/P2=4; two matrix cells inconsistent with Q3; r4 revision pending |
| [validation/reviews/2026-12-18_9d410f2f_design_rereview4.md](validation/reviews/2026-12-18_9d410f2f_design_rereview4.md) | **P215.4d design re-review r4**: READY WITH CAVEATS; P0=0/P1=0/P2=2; implementation gate open |
| [validation/reviews/2026-12-18_b0c941ce_wip.md](validation/reviews/2026-12-18_b0c941ce_wip.md) | **P215.4d WIP round 1**: NOT READY; P0=1/P1=3/P2=7; bit-order reversal, old snapshot false exact, member wipe, literal RHS concat; fix pending |
| [validation/reviews/2026-12-18_11bca747_wip_rereview.md](validation/reviews/2026-12-18_11bca747_wip_rereview.md) | **P215.4d WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=2; P0/P1 fixes verified; WIP merge allowed; final closure pending |
| [validation/reviews/2026-12-18_ec53331e_4d_closure.md](validation/reviews/2026-12-18_ec53331e_4d_closure.md) | **P215.4d final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=2; required gate 378/1 + static pass; safe to close P215.4d; C-254 verified; next P215.4e (sha256 abc9442d…) |
| [validation/reviews/2026-12-18_42104ed3_final_addendum.md](validation/reviews/2026-12-18_42104ed3_final_addendum.md) | **P215.4d final docs-only addendum**: READY; P0=0/P1=0/P2=0; code/test/tool boundary unchanged; P215.4d closed, P215.4e current |
| [validation/reviews/2026-12-18_140daa40_design.md](validation/reviews/2026-12-18_140daa40_design.md) | **P215.4e design review r1**: NOT READY; P0=0/P1=4/P2=7; dynamic select false exact, direction authority split, record schema/storage, multi-source stats parity |
| [validation/reviews/2026-12-18_7b98593e_design_rereview.md](validation/reviews/2026-12-18_7b98593e_design_rereview.md) | **P215.4e design re-review r2**: NOT READY; P0=0/P1=1/P2=12; required matrix row F-PORT-DYNAMIC-SELECT missing; r3 revision pending |
| [validation/reviews/2026-12-18_8bf8c3da_design_rereview3.md](validation/reviews/2026-12-18_8bf8c3da_design_rereview3.md) | **P215.4e design re-review r3**: NOT READY; P0=0/P1=1/P2=7; §3.7 stats profile load_count table wrong; r4 revision pending |
| [validation/reviews/2026-12-18_664710f6_design_rereview4.md](validation/reviews/2026-12-18_664710f6_design_rereview4.md) | **P215.4e design re-review r4**: NOT READY; P0=0/P1=1/P2=5; T19 target_filter mechanism not reproducible; scheduler narrows target_filter out of 4e |
| [validation/reviews/2026-12-18_63214653_design_rereview5.md](validation/reviews/2026-12-18_63214653_design_rereview5.md) | **P215.4e design re-review r5**: READY WITH CAVEATS; P0=0/P1=0/P2=2; scope narrowing closed r4 P1; implementation gate open |
| [validation/reviews/2026-12-19_0517991a_wip.md](validation/reviews/2026-12-19_0517991a_wip.md) | **P215.4e WIP round 1**: NOT READY; P0=0/P1=6/P2=10; direction projections, width mismatch/stats, descendants, interface member, committed test/static red |
| [validation/reviews/2026-12-19_b17f4a2f_wip_rereview.md](validation/reviews/2026-12-19_b17f4a2f_wip_rereview.md) | **P215.4e WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=6; all 6 P1s verified closed; WIP-ready, not closure-ready |
| [validation/reviews/2026-12-19_2ae17d54_4e_closure.md](validation/reviews/2026-12-19_2ae17d54_4e_closure.md) | **P215.4e final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=6; gate 569/1 + static pass; safe to close; C-255 verified; next P215.4f (sha256 f4157712…) |
| [validation/reviews/2026-12-19_8a909d58_final_addendum.md](validation/reviews/2026-12-19_8a909d58_final_addendum.md) | **P215.4e final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=1 administrative prompt rev typo (actual PLAN rev83); code boundary unchanged; P215.4e closed, P215.4f current |
| [validation/reviews/2026-12-19_4c763773_design.md](validation/reviews/2026-12-19_4c763773_design.md) | **P215.4f design review r1**: NOT READY; P0=0/P1=3/P2=7; type_layout authority, formal collision scope, D7 classifier |
| [validation/reviews/2026-12-19_a9498d4c_design_rereview.md](validation/reviews/2026-12-19_a9498d4c_design_rereview.md) | **P215.4f design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=5; P1s verified closed; implementation gate open |
| [validation/reviews/2026-12-19_87ff560c_wip.md](validation/reviews/2026-12-19_87ff560c_wip.md) | **P215.4f WIP round 1**: NOT READY; P0=0/P1=2/P2=11; select-suffixed formal RHS fabrication, formal frames no internal edges |
| [validation/reviews/2026-12-19_d13d340c_wip_rereview.md](validation/reviews/2026-12-19_d13d340c_wip_rereview.md) | **P215.4f WIP delta round 2**: NOT READY; P0=0/P1=1/P2=9; literal-token heuristic merges sized-literal select cross-module; Flow v2 cap hit |
| [validation/reviews/2026-12-20_a8ea185c_wip_rereview3.md](validation/reviews/2026-12-20_a8ea185c_wip_rereview3.md) | **P215.4f WIP delta round 3 (bounded)**: READY WITH CAVEATS; P0=0/P1=0/P2=10; literal grammar/split-select fixed; closure review pending |
| [validation/reviews/2026-12-20_2c6fb002_4f_closure.md](validation/reviews/2026-12-20_2c6fb002_4f_closure.md) | **P215.4f closure review**: NOT READY; P0=0/P1=2/P2=8; unary literal wrong exact, mixed $random dropped |
| [validation/reviews/2026-12-20_19983d06_4f_closure2.md](validation/reviews/2026-12-20_19983d06_4f_closure2.md) | **P215.4f closure re-review round2**: NOT READY; P0=0/P1=1/P2=8; X/Z literals collapse to 8'd0 |
| [validation/reviews/2026-12-20_41ea472c_4f_closure3.md](validation/reviews/2026-12-20_41ea472c_4f_closure3.md) | **P215.4f closure re-review round3**: READY WITH CAVEATS; P0=0/P1=0/P2=9; safe to close; C-256 verified; next P215.5 |
| [validation/reviews/2026-12-20_95a25087_final_addendum.md](validation/reviews/2026-12-20_95a25087_final_addendum.md) | **P215.4f final docs-only addendum**: READY; P0=0/P1=0/P2=0; code boundary unchanged; P215.4f and P215.4 parent closed; current P215.5 |
| [validation/reviews/2026-12-20_f23f0a37_design.md](validation/reviews/2026-12-20_f23f0a37_design.md) | **P215.5 design review r1**: NOT READY; P0=0/P1=1/P2=9; graph_version missing-cell inconsistency; r2 revision pending |
| [validation/reviews/2026-12-20_13b8f694_design_rereview.md](validation/reviews/2026-12-20_13b8f694_design_rereview.md) | **P215.5 design re-review r2**: READY WITH CAVEATS; P0=0/P1=0/P2=4; implementation gate open |
| [validation/reviews/2026-12-20_c171b5bf_wip.md](validation/reviews/2026-12-20_c171b5bf_wip.md) | **P215.5 WIP round 1**: NOT READY; P0=0/P1=1/P2=6; cache 5.29 pins missed in two tests/gate EXTRA |
| [validation/reviews/2026-12-20_88553f35_wip_rereview.md](validation/reviews/2026-12-20_88553f35_wip_rereview.md) | **P215.5 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=8; WIP-ready; closure review pending |
| [validation/reviews/2026-12-20_0a2fa3d6_5_closure.md](validation/reviews/2026-12-20_0a2fa3d6_5_closure.md) | **P215.5 final closure**: READY WITH CAVEATS; P0=0/P1=0/P2=5; gate 375 + static pass; safe to close; C-257 verified; next P215.6 |
| [validation/reviews/2026-12-20_07f01a27_final_addendum.md](validation/reviews/2026-12-20_07f01a27_final_addendum.md) | **P215.5 final docs-only addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=5; code boundary unchanged; P215.5 closed; current P215.6 |
| [validation/reviews/2026-12-20_36cc7e75_accept_review.md](validation/reviews/2026-12-20_36cc7e75_accept_review.md) | **P215.6 acceptance/triage review r1**: READY WITH CAVEATS; P0=0/P1=5/P2=10; 177 triage sums reconciled; card r2 pending |
| [validation/reviews/2026-12-20_1138aced_accept_rereview.md](validation/reviews/2026-12-20_1138aced_accept_rereview.md) | **P215.6 acceptance re-review r2**: READY WITH CAVEATS; P0=0/P1=1/P2=9; 14 unowned reds; implementation may start on F1/F2/F3/F4/F7 |
| [validation/reviews/2026-12-21_6a8a442d_f1_wip.md](validation/reviews/2026-12-21_6a8a442d_f1_wip.md) | **P215.6 F1 WIP round 1**: NOT READY; P0=0/P1=3/P2=9; F1 focused 251 + static pass; fix re-pins/alias/parity P1s |
| [validation/reviews/2026-12-21_feec7a2f_f1_wip_rereview.md](validation/reviews/2026-12-21_feec7a2f_f1_wip_rereview.md) | **P215.6 F1 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=8; gate 255 passed + static pass; F1 can proceed |
| [validation/reviews/2026-12-21_c15cbe9d_f2_wip.md](validation/reviews/2026-12-21_c15cbe9d_f2_wip.md) | **P215.6 F2 WIP review**: NOT READY; P0=1/P1=1/P2=8; 5 p215_4c + 2 p215_4a/4d gate-external reds |
| [validation/reviews/2026-12-21_8ce1aac4_f2_wip_rereview.md](validation/reviews/2026-12-21_8ce1aac4_f2_wip_rereview.md) | **P215.6 F2 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=9; gate 448 + static; F3 may start |
| [validation/reviews/2026-12-22_d321d59d_f3_wip.md](validation/reviews/2026-12-22_d321d59d_f3_wip.md) | **P215.6 F3 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=8; gate 537 + static; F4 can start |
| [validation/reviews/2026-12-23_d6c27b87_f4_wip.md](validation/reviews/2026-12-23_d6c27b87_f4_wip.md) | **P215.6 F4 WIP review**: NOT READY; P0=0/P1=1/P2=8; procedural-IR exception swallow; gate 626 + static |
| [validation/reviews/2026-12-23_d769a8f3_f4_wip_rereview.md](validation/reviews/2026-12-23_d769a8f3_f4_wip_rereview.md) | **P215.6 F4 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=8; gate 627 + static; F5 can start |
| [validation/reviews/2026-12-23_c4fb3d8d_f5_wip.md](validation/reviews/2026-12-23_c4fb3d8d_f5_wip.md) | **P215.6 F5 WIP review**: NOT READY; P0=0/P1=1/P2=6; bit_select_truth filter weakens missing-node guard; gate 696 |
| [validation/reviews/2026-12-23_47255544_f5_wip_rereview.md](validation/reviews/2026-12-23_47255544_f5_wip_rereview.md) | **P215.6 F5 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=6; gate 697 + static; F6 can start |
| [validation/reviews/2026-12-23_3056ea28_f6_wip.md](validation/reviews/2026-12-23_3056ea28_f6_wip.md) | **P215.6 F6 WIP review**: NOT READY; P0=0/P1=1/P2=6; C-243 class_three conflict unresolved; gate 763 |
| [validation/reviews/2026-12-23_92fbc0ba_f6_wip_rereview.md](validation/reviews/2026-12-23_92fbc0ba_f6_wip_rereview.md) | **P215.6 F6 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=7; gate 763 + static; F7 can start |
| [validation/reviews/2026-12-24_3d56aad0_p215_6_final_acceptance.md](validation/reviews/2026-12-24_3d56aad0_p215_6_final_acceptance.md) | **P215.6 final acceptance review**: READY WITH CAVEATS; P0=0/P1=0/P2=7; acceptance A–E pass; safe to close P215.6 and P215 root |
| [validation/reviews/2026-12-24_bd85c037_p215_6_final_addendum.md](validation/reviews/2026-12-24_bd85c037_p215_6_final_addendum.md) | **P215.6 final docs-only closure addendum**: READY WITH CAVEATS; P0=0/P1=0/P2=3; safe to close; after final fix |
| [validation/reviews/2026-12-24_4a1b8c37_p215_6_final_docs_confirm.md](validation/reviews/2026-12-24_4a1b8c37_p215_6_final_docs_confirm.md) | **P215.6 final docs-only confirmation**: READY; P0=0/P1=0/P2=0; closure remains safe; P193.10 next |
| [validation/reviews/2026-12-23_758ef4c1_f7_wip.md](validation/reviews/2026-12-23_758ef4c1_f7_wip.md) | **P215.6 F7 WIP review**: NOT READY; P0=0/P1=2/P2=6; D12 weakening + C-104 attribution; gate 832 |
| [validation/reviews/2026-12-23_2cb42211_f7_wip_rereview.md](validation/reviews/2026-12-23_2cb42211_f7_wip_rereview.md) | **P215.6 F7 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=6; gate 833 + static; F8 can start |
| [validation/reviews/2026-12-23_aaa72a8e_f8_wip.md](validation/reviews/2026-12-23_aaa72a8e_f8_wip.md) | **P215.6 F8 WIP review**: NOT READY; P0=0/P1=1/P2=5; 3_2b whole-multidim copy gate-external red; gate 859 |
| [validation/reviews/2026-12-23_a035212c_f8_wip_rereview.md](validation/reviews/2026-12-23_a035212c_f8_wip_rereview.md) | **P215.6 F8 WIP delta round 2**: READY WITH CAVEATS; P0=0/P1=0/P2=5; gate 873 + static; F9 can start |
| [validation/reviews/2026-12-23_6b301876_f3b_f9_wip.md](validation/reviews/2026-12-23_6b301876_f3b_f9_wip.md) | **P215.6 F3b/F9 WIP review**: READY WITH CAVEATS; P0=0/P1=0/P2=7; gate 878 + static; full canonical next |
| [validation/P211_4_MIGRATION_ATTEMPT_2026-12-09.md](validation/P211_4_MIGRATION_ATTEMPT_2026-12-09.md) | **P211.4** assign migration attempt: 96 failures, reverted |
| [validation/P211_1_SCOPE_MATRIX_2026-12-09.md](validation/P211_1_SCOPE_MATRIX_2026-12-09.md) | **P211.1** scope paths + 13-row contract matrix (9 pass/4 xfail) |
| [validation/OPENSOURCE_TRIAGE_2026-12-08.md](validation/OPENSOURCE_TRIAGE_2026-12-08.md) | OpenSource deferred-suite setup + 121/5/0 findings |
| [validation/P209_1_RELEASE_0_3_17_2026-12-08.md](validation/P209_1_RELEASE_0_3_17_2026-12-08.md) | **0.3.17 release evidence**: tag/PyPI/CI/preflight |
| [validation/GPGPUM_CORPUS_2026-12-08.md](validation/GPGPUM_CORPUS_2026-12-08.md) | P208.4 pinned GPGPU M corpus runner + smoke |
| [validation/P208_3_SIGNAL_RESOLUTION_2026-12-08.md](validation/P208_3_SIGNAL_RESOLUTION_2026-12-08.md) | P208.3 signal-id resolution recovery (PASS WITH CAVEATS) |
| [validation/P208_2C_DATA_CONTROL_2026-12-07.md](validation/P208_2C_DATA_CONTROL_2026-12-07.md) | P208.2c data/control provenance split (PASS) |
| [validation/P208_2B_LOOP_FILTER_2026-12-07.md](validation/P208_2B_LOOP_FILTER_2026-12-07.md) | P208.2b semantic loop-var filter (PASS WITH CAVEATS) |
| [validation/P208_2A_AST_COVERAGE_2026-12-07.md](validation/P208_2A_AST_COVERAGE_2026-12-07.md) | P208.2a loop-var AST coverage spike |
| [validation/P208_2_DYNAMIC_DIAG_2026-12-07.md](validation/P208_2_DYNAMIC_DIAG_2026-12-07.md) | P208.2 dynamic_index over-propagation diagnosis |
| [validation/P208_1_SCALAR_BIT_WIDTH_2026-12-07.md](validation/P208_1_SCALAR_BIT_WIDTH_2026-12-07.md) | P208.1 scalar bit-select width fix (re-audit PASS WITH CAVEATS) |
| [validation/P207_3_DRY_RUN_2026-12-07.md](validation/P207_3_DRY_RUN_2026-12-07.md) | P207.3 0.3.16 release dry-run (2h26m; P1 found/fixed) |
| [validation/P207_RELEASE_DISCIPLINE_2026-12-07.md](validation/P207_RELEASE_DISCIPLINE_2026-12-07.md) | P207 release preflight + discipline |
| [validation/P205_5_ONBOARDING_2026-12-06.md](validation/P205_5_ONBOARDING_2026-12-06.md) | P205.5 onboarding + error runbooks |
| [validation/P205_4_ERROR_RECOVERY_2026-12-06.md](validation/P205_4_ERROR_RECOVERY_2026-12-06.md) | P205.4 JSON usage/recovery |
| [validation/P205_3_DEMO_DOCTOR_2026-12-06.md](validation/P205_3_DEMO_DOCTOR_2026-12-06.md) | P205.3 bundled demo + doctor |
| [validation/P205_2_SKILL_COMMAND_2026-12-06.md](validation/P205_2_SKILL_COMMAND_2026-12-06.md) | P205.2 packaged skill command |
| [validation/P205_1_SKILL_MANIFEST_2026-12-06.md](validation/P205_1_SKILL_MANIFEST_2026-12-06.md) | P205.1 canonical skill + manifest |
| [validation/P204_8_ASSETS_2026-12-06.md](validation/P204_8_ASSETS_2026-12-06.md) | P204.8 docs asset slimming |
| [validation/P204_7_6_COMPLETE_2026-12-06.md](validation/P204_7_6_COMPLETE_2026-12-06.md) | P204.7.6 signal split complete |
| [validation/P204_7_6_EXPR_BIT_MAPPING_2026-12-06.md](validation/P204_7_6_EXPR_BIT_MAPPING_2026-12-06.md) | P204.7.6 expr_bit_mapping phase |
| [validation/P204_7_6_BIT_ALGEBRA_2026-12-06.md](validation/P204_7_6_BIT_ALGEBRA_2026-12-06.md) | P204.7.6 bit_algebra phase |
| [validation/P204_7_5_REEXPORTS_LINE_BUDGET_2026-12-06.md](validation/P204_7_5_REEXPORTS_LINE_BUDGET_2026-12-06.md) | P204.7.5 re-exports + line budget |
| [validation/P204_7_4_COMPLETE_2026-12-06.md](validation/P204_7_4_COMPLETE_2026-12-06.md) | P204.7.4 complete (7 domains) |
| [validation/P204_7_4_BIT_EXPANSION_2026-12-06.md](validation/P204_7_4_BIT_EXPANSION_2026-12-06.md) | P204.7.4 bit-expansion extraction |
| [validation/P204_7_4_STRUCT_LAYOUT_2026-12-06.md](validation/P204_7_4_STRUCT_LAYOUT_2026-12-06.md) | P204.7.4 struct layout extraction |
| [validation/P204_7_4_EXPRESSION_IR_2026-12-06.md](validation/P204_7_4_EXPRESSION_IR_2026-12-06.md) | P204.7.4 expression-IR extraction |
| [validation/P204_7_4_INTERFACE_2026-12-06.md](validation/P204_7_4_INTERFACE_2026-12-06.md) | P204.7.4 interface extraction |
| [validation/P204_7_4_PORT_TERNARY_2026-12-06.md](validation/P204_7_4_PORT_TERNARY_2026-12-06.md) | P204.7.4 port_ternary extraction |
| [validation/P204_7_3_MARKING_PILOT_2026-12-05.md](validation/P204_7_3_MARKING_PILOT_2026-12-05.md) | P204.7.3 marking-domain pilot |
| [validation/P204_10_ENGLISH_DOCS_2026-12-05.md](validation/P204_10_ENGLISH_DOCS_2026-12-05.md) | P204.10 English agent contracts |
| [validation/P204_7_2_TAIL_PASSES_2026-12-05.md](validation/P204_7_2_TAIL_PASSES_2026-12-05.md) | P204.7.2 tail passes in pipeline |
| [validation/P204_7_1_FINGERPRINT_2026-12-05.md](validation/P204_7_1_FINGERPRINT_2026-12-05.md) | P204.7.1 graph/query/order fingerprint |
| [validation/P204_6_BIT_PROPERTIES_2026-12-05.md](validation/P204_6_BIT_PROPERTIES_2026-12-05.md) | P204.6 property-based bit mapping |
| [validation/P204_5_MYPY_RATCHET_2026-12-05.md](validation/P204_5_MYPY_RATCHET_2026-12-05.md) | P204.5 mypy coverage ratchet |
| [validation/P204_4_TEST_HYGIENE_2026-12-05.md](validation/P204_4_TEST_HYGIENE_2026-12-05.md) | P204.4 test path/private-graph ratchet |
| [validation/P204_3_ITER_MARKERS_2026-12-05.md](validation/P204_3_ITER_MARKERS_2026-12-05.md) | P204.3 iteration-marker ratchet |
| [validation/P204_2_SESSION_OPS_2026-12-05.md](validation/P204_2_SESSION_OPS_2026-12-05.md) | P204.2 Session ops generated from registry |
| [validation/P204_1_METADATA_2026-12-05.md](validation/P204_1_METADATA_2026-12-05.md) | P204.1 package metadata alignment |
| [dev/P204_GRAPH_BUILD_SPLIT.md](dev/P204_GRAPH_BUILD_SPLIT.md) | P204.7 graph_builder/signal decomposition plan |
| [validation/P1945K_EVIDENCE_HARDENING_2026-12-04.md](validation/P1945K_EVIDENCE_HARDENING_2026-12-04.md) | P194.5k evidence projection closure |
| [validation/P202_GEN_LABEL_ARRAY_2026-12-04.md](validation/P202_GEN_LABEL_ARRAY_2026-12-04.md) | P202.6 instance array / generate label scope |
| [validation/P202_SHARED_MACROS_2026-12-04.md](validation/P202_SHARED_MACROS_2026-12-04.md) | P202.5 shared function-like macros |
| [validation/P202_IBEX_MACRO_2026-12-04.md](validation/P202_IBEX_MACRO_2026-12-04.md) | P202.4 Ibex ASSERT_KNOWN reproduction/root cause |
| [validation/P202_SUGGESTIONS_2026-12-04.md](validation/P202_SUGGESTIONS_2026-12-04.md) | P202.3 hierarchy-aware suggestions |
| [validation/P202_PREPROCESS_OPTION_2026-12-03.md](validation/P202_PREPROCESS_OPTION_2026-12-03.md) | P202.2 shared --no-preprocess coverage |
| [validation/P202_CONNECTION_SCOPE_2026-12-03.md](validation/P202_CONNECTION_SCOPE_2026-12-03.md) | P202-A4 instance output connection scope fix |
| [validation/P201_AGENT_TRIALS_2026-12-03.md](validation/P201_AGENT_TRIALS_2026-12-03.md) | P201.4 blind agent trials: 8/8 exact, 0 false-confident |
| [validation/P201_3_RESIDUALS_2026-12-03.md](validation/P201_3_RESIDUALS_2026-12-03.md) | P201.3 residual P2 semantics: PASS |
| [validation/P201_DIFFERENTIAL_2026-12-03.md](validation/P201_DIFFERENTIAL_2026-12-03.md) | P201.2 bit/struct/latency differential oracle: PASS |
| [validation/P201_REAL_PROJECTS_2026-12-03.md](validation/P201_REAL_PROJECTS_2026-12-03.md) | P201.1 real-project closure: 4 projects pass |
| [validation/P199_RESET_SEMANTIC_2026-11-30.md](validation/P199_RESET_SEMANTIC_2026-11-30.md) | **P199.21–P199.24 reset semantics** validation: 0 name-reset marks, cache 3→4, limitations |
| [validation/P199_ARCH_REVIEW_2026-11-28.md](validation/P199_ARCH_REVIEW_2026-11-28.md) | **0.3.9 architecture review**: requirement→gap and P1/P2 table |
| [validation/reviews/2026-11-29_e5300635.md](validation/reviews/2026-11-29_e5300635.md) | P199.18 review: FAIL; condition-line merge |
| [validation/reviews/2026-11-29_p19920_initial_fail.md](validation/reviews/2026-11-29_p19920_initial_fail.md) | P199.20 review: FAIL; dead path/scanner breadth |
| [validation/reviews/2026-11-30_1591d6ad.md](validation/reviews/2026-11-30_1591d6ad.md) | **0.3.10 release re-audit**: PASS WITH CAVEATS; artifacts verified, one doc residual |
| [validation/reviews/2026-12-01_869f56f6_p2007.md](validation/reviews/2026-12-01_869f56f6_p2007.md) | P200.7 filelist/preprocessing review: PASS |
| [validation/reviews/2026-12-01_9ef9a8da_p2003b.md](validation/reviews/2026-12-01_9ef9a8da_p2003b.md) | P200.3b struct residual hardening review: PASS |
| [validation/reviews/2026-12-07_b7c86f5b.md](validation/reviews/2026-12-07_b7c86f5b.md) | **0.3.16 final frozen review**: PASS/tag-ready |
| [validation/reviews/2026-12-07_db94df0a.md](validation/reviews/2026-12-07_db94df0a.md) | **0.3.16 final review**: PASS/tag-ready |
| [validation/reviews/2026-12-07_26b1ef6f.md](validation/reviews/2026-12-07_26b1ef6f.md) | **0.3.16 frozen audit**: FAIL (preflight bookkeeping bug; fixed) |
| [validation/reviews/2026-12-07_e4fb24fe.md](validation/reviews/2026-12-07_e4fb24fe.md) | **0.3.15 final-HEAD review**: PASS WITH CAVEATS; final addendum; residual P2 fixed before tag |
| [validation/reviews/2026-12-06_1645deec.md](validation/reviews/2026-12-06_1645deec.md) | **0.3.15 interim review**: FAIL (blocked; fixed on final HEAD) |
| [validation/reviews/2026-12-06_19c9df35.md](validation/reviews/2026-12-06_19c9df35.md) | **0.3.14 release review**: PASS WITH CAVEATS (P2 fixed before tag) |
| [validation/reviews/2026-12-04_3bb7e422.md](validation/reviews/2026-12-04_3bb7e422.md) | **0.3.13 release review**: PASS WITH CAVEATS |
| [validation/reviews/2026-12-04_749ae222.md](validation/reviews/2026-12-04_749ae222.md) | **P202.6 review**: PASS WITH CAVEATS (P2 recorded) |
| [validation/reviews/2026-12-04_b432ec0c.md](validation/reviews/2026-12-04_b432ec0c.md) | **P202.5 re-audit**: PASS WITH CAVEATS (P2 caveats recorded) |
| [validation/reviews/2026-12-04_936dfd00.md](validation/reviews/2026-12-04_936dfd00.md) | **P202.1/P202.2 re-audit**: PASS WITH CAVEATS (one documented residual) |
| [validation/reviews/2026-12-03_84936205.md](validation/reviews/2026-12-03_84936205.md) | **0.3.12 release review**: PASS WITH CAVEATS (P2 fixed in follow-up) |
| [validation/reviews/2026-12-03_ddf92bc4.md](validation/reviews/2026-12-03_ddf92bc4.md) | **0.3.11 final-HEAD re-audit**: PASS WITH CAVEATS (no P0/P1) |
| [validation/reviews/2026-12-02_d950ef1c_p20013.md](validation/reviews/2026-12-02_d950ef1c_p20013.md) | P200.13 docs/CI addendum: PASS WITH CAVEATS (P2 fixed in follow-up) |
| [validation/reviews/2026-12-02_69ae686c.md](validation/reviews/2026-12-02_69ae686c.md) | **0.3.11 release gate**: PASS WITH CAVEATS (R1-R5 closed in follow-up) |
| [validation/reviews/2026-12-02_8a852e8c_p20012.md](validation/reviews/2026-12-02_8a852e8c_p20012.md) | P200.12 P2 hardening review: PASS |
| [validation/reviews/2026-12-02_02ba0da6_p20011.md](validation/reviews/2026-12-02_02ba0da6_p20011.md) | P200.11 control/dataflow review: PASS |
| [validation/reviews/2026-12-02_17688fa8_p20010.md](validation/reviews/2026-12-02_17688fa8_p20010.md) | P200.10 deterministic graph/cache review: PASS |
| [validation/reviews/2026-12-02_7b46ecea_p2009.md](validation/reviews/2026-12-02_7b46ecea_p2009.md) | P200.9 snapshot/JSON safety review: PASS |
| [validation/reviews/2026-12-02_09af3d93_p2008.md](validation/reviews/2026-12-02_09af3d93_p2008.md) | P200.8 QueryService/session contract review: PASS |
| [validation/reviews/2026-12-02_e7ab823a_p2003c.md](validation/reviews/2026-12-02_e7ab823a_p2003c.md) | P200.3c generate-local struct review: PASS |
| [validation/reviews/2026-12-01_342dc1b2_p2006.md](validation/reviews/2026-12-01_342dc1b2_p2006.md) | P200.6 syntax/include review: PASS |
| [validation/reviews/2026-12-01_40cc8d7d_p2005.md](validation/reviews/2026-12-01_40cc8d7d_p2005.md) | P200.5 event clock/reset roles review: READY WITH CAVEATS |
| [validation/reviews/2026-12-01_270d4b84_p2004.md](validation/reviews/2026-12-01_270d4b84_p2004.md) | P200.4 evidence scope/chain review: READY WITH CAVEATS |
| [validation/reviews/2026-12-01_e18da724_p2003.md](validation/reviews/2026-12-01_e18da724_p2003.md) | P200.3 packed struct layout focused re-audit: PASS |
| [validation/reviews/2026-12-01_26508b0d_p2002.md](validation/reviews/2026-12-01_26508b0d_p2002.md) | P200.2 bit layout focused re-audit: PASS |
| [validation/reviews/2026-12-01_e90bf386_p2001.md](validation/reviews/2026-12-01_e90bf386_p2001.md) | P200.1 claim authority re-audit: PASS |
| [validation/reviews/2026-11-30_83139024.md](validation/reviews/2026-11-30_83139024.md) | **0.3.10 release** independent review: PASS WITH CAVEATS |
| [validation/reviews/2026-11-30_d803d5bc.md](validation/reviews/2026-11-30_d803d5bc.md) | P199.28 review: PASS WITH CAVEATS; source/profile/FSM reset helpers retired |
| [validation/reviews/2026-11-30_93ce4b16.md](validation/reviews/2026-11-30_93ce4b16.md) | P199.27 review: PASS WITH CAVEATS; residual reset-name heuristics removed |
| [validation/reviews/2026-11-30_da8786d6.md](validation/reviews/2026-11-30_da8786d6.md) | P199.26 review: PASS WITH CAVEATS; CDC surfaces removed |
| [validation/reviews/2026-11-30_3fbec353.md](validation/reviews/2026-11-30_3fbec353.md) | P199.24 review: PASS WITH CAVEATS; reset validation/cache sem4 |
| [validation/reviews/2026-11-30_05e14a15.md](validation/reviews/2026-11-30_05e14a15.md) | P199.23 review: PASS WITH CAVEATS; semantic reset-aware evidence |
| [validation/reviews/2026-11-29_7601d9d3.md](validation/reviews/2026-11-29_7601d9d3.md) | P199.22 review: PASS WITH CAVEATS; semantic is_reset |
| [validation/reviews/2026-11-29_2965e127.md](validation/reviews/2026-11-29_2965e127.md) | P199.21 review: PASS WITH CAVEATS; semantic reset authority |
| [validation/reviews/2026-11-29_1d828bae.md](validation/reviews/2026-11-29_1d828bae.md) | P199.20 re-audit: PASS WITH CAVEATS; scanner accepted |
| [validation/reviews/2026-11-29_433bf202.md](validation/reviews/2026-11-29_433bf202.md) | P199.19 review: PASS WITH CAVEATS; robust line scanner |
| [validation/reviews/2026-11-29_0a179dc8.md](validation/reviews/2026-11-29_0a179dc8.md) | P199.18 re-audit: PASS WITH CAVEATS; P1 closed |
| [validation/reviews/2026-11-29_4f1d6b61.md](validation/reviews/2026-11-29_4f1d6b61.md) | P199.14 review: PASS WITH CAVEATS; missing/empty source |
| [validation/reviews/2026-11-29_4f1b3cee.md](validation/reviews/2026-11-29_4f1b3cee.md) | P199.12 review: PASS WITH CAVEATS; hostile Mapping merge |
| [validation/reviews/2026-11-29_b6671938.md](validation/reviews/2026-11-29_b6671938.md) | P199.11 review: PASS WITH CAVEATS; snapshot alias assignment_signal |
| [validation/reviews/2026-11-29_663964d4.md](validation/reviews/2026-11-29_663964d4.md) | P199.10 review: PASS WITH CAVEATS; one-line if/else line selection |
| [validation/reviews/2026-11-29_f662a379.md](validation/reviews/2026-11-29_f662a379.md) | P199.17 review: PASS WITH CAVEATS; semantic procedural evidence |
| [validation/reviews/2026-11-29_b2e1507.md](validation/reviews/2026-11-29_b2e1507.md) | P199.9 review: PASS WITH CAVEATS; always @* LHS |
| [validation/reviews/2026-11-29_022c100.md](validation/reviews/2026-11-29_022c100.md) | P199.8 review: PASS WITH CAVEATS; edge policy single-sourced |
| [validation/reviews/2026-11-29_2f57fbf5.md](validation/reviews/2026-11-29_2f57fbf5.md) | P199.7 review: PASS WITH CAVEATS; condition tri-state |
| [validation/reviews/2026-11-29_67edb23c.md](validation/reviews/2026-11-29_67edb23c.md) | P199.6 review: PASS WITH CAVEATS; canonical edge counts |
| [validation/reviews/2026-11-29_ceb95079.md](validation/reviews/2026-11-29_ceb95079.md) | P199.5 review: PASS WITH CAVEATS; ports scope resolution |
| [validation/reviews/2026-11-29_d84f92d7.md](validation/reviews/2026-11-29_d84f92d7.md) | P199.4 re-audit: PASS; session arguments/checks |
| [validation/reviews/2026-11-28_8cc6d9c4.md](validation/reviews/2026-11-28_8cc6d9c4.md) | P199.3 review: PASS WITH CAVEATS; semantic CONST |
| [validation/reviews/2026-11-28_558cd32f.md](validation/reviews/2026-11-28_558cd32f.md) | P199.2 re-audit: PASS; assignment authority |
| [validation/reviews/2026-11-28_93078f13.md](validation/reviews/2026-11-28_93078f13.md) | P199.1 review: PASS; data-edge authority |
| [validation/reviews/2026-11-28_fe379c03.md](validation/reviews/2026-11-28_fe379c03.md) | **0.3.9** independent architecture audit: 3 P1, 7 P2 |
| [validation/P1945M_SERV_BIT_TRIAGE_2026-11-28.md](validation/P1945M_SERV_BIT_TRIAGE_2026-11-28.md) | **P194.5m**: SERV bit_mapping false-positive triage |
| [validation/P1945D_ACCEPTANCE_CHARTER_2026-11-27.md](validation/P1945D_ACCEPTANCE_CHARTER_2026-11-27.md) | **P194.5d** acceptance charter: dataset/oracle/token/baseline gates |
| [validation/P1945_AUDIT_2026-11-23.md](validation/P1945_AUDIT_2026-11-23.md) | **P194.5 audit**: P1 compact/controlflow/paths defects; P194.5d blocked |
| [validation/P1945_LOCAL_MEASURE_2026-11-23.md](validation/P1945_LOCAL_MEASURE_2026-11-23.md) | **P194.5**: local 3-corpus session/cache/token evidence; explicitly not external |
| [validation/P145_VALIDATION_BASELINE_2026-11-10.md](validation/P145_VALIDATION_BASELINE_2026-11-10.md) | **P145**: full gate 环境 skip + agent corpus |
| [validation/P145_WORKER_REVIEW_2026-11-10.md](validation/P145_WORKER_REVIEW_2026-11-10.md) | **P145 worker replay**: APPROVE WITH NITS；nits 已修 |
| [validation/P146_REAL_MATRIX_2026-11-10.md](validation/P146_REAL_MATRIX_2026-11-10.md) | **P146**: UART/I2C real matrix；问题清单与修复 |
| [validation/P147_SPI_HOST_2026-11-10.md](validation/P147_SPI_HOST_2026-11-10.md) | **P147**: 第三 block SPI_HOST snapshot + 6-task smoke |
| [validation/P148_VERIFY_WIDTH_2026-11-10.md](validation/P148_VERIFY_WIDTH_2026-11-10.md) | **P148**: single-bit width sentinel 修复 |
| [validation/P149_CONSISTENCY_SNAPSHOT_2026-11-10.md](validation/P149_CONSISTENCY_SNAPSHOT_2026-11-10.md) | **P149**: consistency --from-snapshot；MIG 缺失显式 unknown |
| [validation/P150_ID_PARENT_2026-11-10.md](validation/P150_ID_PARENT_2026-11-10.md) | **P150**: id_parent 误报修复；SPI bit 171→0 |
| [validation/P151_SNAPSHOT_MIG_2026-11-10.md](validation/P151_SNAPSHOT_MIG_2026-11-10.md) | **P151**: snapshot 持久化 MIG；connection 可离线检查 |
| [validation/P152_SPI_CORPUS_2026-11-10.md](validation/P152_SPI_CORPUS_2026-11-10.md) | **P152**: SPI_HOST 9-task corpus |
| [validation/P153_TRANSITIVE_FANIN_2026-11-10.md](validation/P153_TRANSITIVE_FANIN_2026-11-10.md) | **P153**: wrapper_passthrough transitive fanin 修复 |
| [validation/P154_SNAPSHOT_PROBES_2026-11-10.md](validation/P154_SNAPSHOT_PROBES_2026-11-10.md) | **P154**: snapshot probes 可执行 |
| [validation/P155_RECIPROCITY_2026-11-10.md](validation/P155_RECIPROCITY_2026-11-10.md) | **P155**: reciprocity BIT_SELECT 误报；SPI 128→0 |
| [validation/P156_SNAPSHOT_MIG_METADATA_2026-11-11.md](validation/P156_SNAPSHOT_MIG_METADATA_2026-11-11.md) | **P156**: snapshot MIG 可用性元数据 |
| [validation/P157_SKIP_CLEANUP_2026-11-11.md](validation/P157_SKIP_CLEANUP_2026-11-11.md) | **P157**: canonical skip 清理；12→0 |
| [validation/P158_REMEDIATION_2026-11-11.md](validation/P158_REMEDIATION_2026-11-11.md) | **P158 wave1**: data-edge / bounds / determinism / corpus |
| [validation/P160_OPENSOURCE_TRIAGE_2026-11-11.md](validation/P160_OPENSOURCE_TRIAGE_2026-11-11.md) | **P160**: 38 opensource failures classified |
| [validation/P161_OPENSOURCE_REMEDIATION_2026-11-11.md](validation/P161_OPENSOURCE_REMEDIATION_2026-11-11.md) | **P161**: opensource 38 failed → 0 failed |
| [validation/P167_OPENSOURCE_SKIP_DISPOSITION_2026-11-12.md](validation/P167_OPENSOURCE_SKIP_DISPOSITION_2026-11-12.md) | **P167**: 8 retired tests archived; 9 explicit env skips |
| [validation/P165_4_FILECLOSURE_2026-11-12.md](validation/P165_4_FILECLOSURE_2026-11-12.md) | **P165.4**: .core closure; UART/I2C/SPI 0 elaboration errors |
| [validation/P165_3_EXTERNAL_ORACLE_2026-11-12.md](validation/P165_3_EXTERNAL_ORACLE_2026-11-12.md) | **P165.3.1**: independent Verilator oracle; no OpenTitan git history |
| [validation/P165_3_2_MUTATION_FAULTS_2026-11-12.md](validation/P165_3_2_MUTATION_FAULTS_2026-11-12.md) | **P165.3.2**: mutation pilot; 4/4 passed with Verilator oracle |
| [validation/P165_2_PACKAGING_2026-11-13.md](validation/P165_2_PACKAGING_2026-11-13.md) | **P165.2**: trace→sv_query.trace; wheel/console verified |
| [validation/P171_CI_EVIDENCE_2026-11-13.md](validation/P171_CI_EVIDENCE_2026-11-13.md) | **P171**: hermeticity + structural coverage; CI green at 4d58d7fb (CLAIMS C-16) |
| [validation/P171_4_DRIVERS_CONTROL_2026-11-14.md](validation/P171_4_DRIVERS_CONTROL_2026-11-14.md) | **P171.4.1**: drivers include-clock/reset |
| [validation/P171_5_DESELECTED_METRIC_2026-11-14.md](validation/P171_5_DESELECTED_METRIC_2026-11-14.md) | **P171.5**: 123 deselected are opensource tests |
| [validation/P171_6_BENCHMARK_FAIL_2026-11-14.md](validation/P171_6_BENCHMARK_FAIL_2026-11-14.md) | **P171.6**: benchmark rc -> fail; timeout skip |
| [validation/P171_7_RISK_MODEL_2026-11-14.md](validation/P171_7_RISK_MODEL_2026-11-14.md) | **P171.7**: dataflow risk_model label |
| [validation/P171_4_2_MERGE_ATTEMPT_2026-11-14.md](validation/P171_4_2_MERGE_ATTEMPT_2026-11-14.md) | **P171.4.2**: attempted merge, reverted (CC=32) |
| [validation/P171_4_2_FULL_MERGE_2026-11-14.md](validation/P171_4_2_FULL_MERGE_2026-11-14.md) | **P171.4.2**: merged facts/formatter; worker PASS WITH NITS |
| [validation/P62_2_INTERACTIVE_DEBUG_GATE_2026-11-14.md](validation/P62_2_INTERACTIVE_DEBUG_GATE_2026-11-14.md) | **P62.2**: gate blocked; no review-time/session evidence |
| [validation/P173_STATUS_CLEANUP_2026-11-15.md](validation/P173_STATUS_CLEANUP_2026-11-15.md) | **P173**: CLI/exp truth + status docs + zombie test cleanup |
| [validation/P174_REVIEW_FIXES_2026-11-15.md](validation/P174_REVIEW_FIXES_2026-11-15.md) | **P174**: independent review follow-up |
| [validation/P175_SKILL_REWRITE_2026-11-15.md](validation/P175_SKILL_REWRITE_2026-11-15.md) | **P175**: skill rewrite from 64 short/long tasks |
| [validation/P176_SKILL_REVIEW_FIXES_2026-11-15.md](validation/P176_SKILL_REVIEW_FIXES_2026-11-15.md) | **P176**: skill re-review fixes |
| [validation/P177_SKILL_CORPUS_FIDELITY_2026-11-15.md](validation/P177_SKILL_CORPUS_FIDELITY_2026-11-15.md) | **P177**: paths/driver_count/evidence/class corpus fidelity |
| [validation/P178_PRODUCT_FIXES_2026-11-15.md](validation/P178_PRODUCT_FIXES_2026-11-15.md) | **P178**: consistency/evidence/error fixes |
| [validation/P179_CONTROL_EVIDENCE_2026-11-16.md](validation/P179_CONTROL_EVIDENCE_2026-11-16.md) | **P179**: control alias + evidence source text |
| [validation/P180_NIT_CLEANUP_2026-11-16.md](validation/P180_NIT_CLEANUP_2026-11-16.md) | **P180**: shared assignment scanner + nit cleanup |
| [validation/P180_WORKER_REVIEW_2026-11-16.md](validation/P180_WORKER_REVIEW_2026-11-16.md) | **P180**: worker review record |
| [validation/P181_DISCIPLINE_REMEDIATION_2026-11-16.md](validation/P181_DISCIPLINE_REMEDIATION_2026-11-16.md) | **P181**: discipline remediation |
| [validation/P172_1_COVERAGE_GEN_RETIRE_2026-11-14.md](validation/P172_1_COVERAGE_GEN_RETIRE_2026-11-14.md) | **P172.1**: retire stale coverage-gen workflow |
| [validation/P172_2_CHECK_CRAP_BASE_2026-11-14.md](validation/P172_2_CHECK_CRAP_BASE_2026-11-14.md) | **P172.2**: local gate defaults --base HEAD~1 |
| [validation/P171_6_2_MUTATION_GATE_2026-11-14.md](validation/P171_6_2_MUTATION_GATE_2026-11-14.md) | **P171.6.2**: 20-task repo-only mutation gate |
| [validation/P171_8_DOCS_CLAIMS_2026-11-14.md](validation/P171_8_DOCS_CLAIMS_2026-11-14.md) | **P171.8**: 17→9; 132→9+125 deferred; claims |
| [validation/P171_7_2_ROLE_SOURCE_2026-11-14.md](validation/P171_7_2_ROLE_SOURCE_2026-11-14.md) | **P171.7.2**: audit role_source=name_heuristic |
| [validation/P171_9_REVIEW_FIX_2026-11-14.md](validation/P171_9_REVIEW_FIX_2026-11-14.md) | **P171.9**: worker review fixes; opensource 112/11/0 |
| [validation/P165_3_3_MUTATION_COVERAGE_2026-11-13.md](validation/P165_3_3_MUTATION_COVERAGE_2026-11-13.md) | **P165.3.3**: 10 mutation tasks; driver/path/condition/CDC/bit |
| [validation/P165_3_4_MUTATION_COVERAGE_2026-11-13.md](validation/P165_3_4_MUTATION_COVERAGE_2026-11-13.md) | **P165.3.4**: 14 mutations; detection_rate/by_query |
| [validation/P165_3_5_MUTATION_COVERAGE_2026-11-13.md](validation/P165_3_5_MUTATION_COVERAGE_2026-11-13.md) | **P165.3.5**: 20 mutations; multi/generate/wrapper/case |
| [validation/P165_3_6_MULTI_DRIVER_CONFLICT_2026-11-13.md](validation/P165_3_6_MULTI_DRIVER_CONFLICT_2026-11-13.md) | **P165.3.6**: driver_count/multi_driver/driver_conflict mutation |
| [validation/REVIEW_2026-11-11.md](validation/REVIEW_2026-11-11.md) | **P158 输入**: 4-angle review + 28 项修复账本 |
| [validation/P139_FRONTIER_2026-11-09.md](validation/P139_FRONTIER_2026-11-09.md) | **P139 frontier**: 断点 + next probes；不分类 FIFO |
| [validation/P139_WORKER_REVIEW_2026-11-09.md](validation/P139_WORKER_REVIEW_2026-11-09.md) | **P139 worker review**: APPROVE WITH NITS；nits 已修 |
| [validation/P140_GUIDED_BOUNDARY_2026-11-09.md](validation/P140_GUIDED_BOUNDARY_2026-11-09.md) | **P140**: 显式 boundary map 跑通 I2C S1 |
| [validation/P140_WORKER_REVIEW_2026-11-09.md](validation/P140_WORKER_REVIEW_2026-11-09.md) | **P140 worker review**: APPROVE WITH NITS；nits 已修 |
| [validation/P141_DEEP_PATHS_2026-11-09.md](validation/P141_DEEP_PATHS_2026-11-09.md) | **P141**: 三模块深层 from/to |
| [validation/P142_CONSTRAINT_CHAIN_2026-11-09.md](validation/P142_CONSTRAINT_CHAIN_2026-11-09.md) | **P142**: random 变量 constraint 链 |

## 📜 能力与边界 (对外声明)

| 文档 | 作用 |
|---|---|
| [PRIMARY_FEATURES.md](PRIMARY_FEATURES.md) | 主推功能: 查询/追踪/校验（visualize 已退役） |
| [EXPERIMENTAL_FEATURES.md](EXPERIMENTAL_FEATURES.md) | **当前 exp 层**: 6 个 hidden 直接命令，无 `svq exp` 统一入口 |
| [EXP_IDEAS.md](EXP_IDEAS.md) | **exp 创意清单 (未落地)**: 10 条想法 + 各自要解决的问题场景 |
| [EXP_NAMESPACE.md](EXP_NAMESPACE.md) | **当前 exp 层**: 6 个 hidden 直接命令；`svq exp` 统一入口已退役 |
| [poc/2026-10-23_native_connectivity.md](poc/2026-10-23_native_connectivity.md) | **POC**: slang-native 连通性 vs 现有两套路径实现 (影子节点 30~38%、0 可达; PathResolver 终点错误 60%+) |
| [architecture/signal_graph_accuracy_audit.md](architecture/signal_graph_accuracy_audit.md) | **Accuracy Claim 分层声明** (L1/L2/L3 + 反例表 + covergroup 观察域) |
| [architecture/trace_capability_review_2026-10-27.md](architecture/trace_capability_review_2026-10-27.md) | **信号追踪能力评审** (2026-10-27): 现状矩阵 + P0~P3 缺口 backlog（含缓存模式 P0 bug） |
| [architecture/condition_analysis_plan_2026-10-31.md](architecture/condition_analysis_plan_2026-10-31.md) | **条件化简/互斥设计评估** (2026-10-31, 未排期): L1 局部布尔 / L2 来源互斥 / L3 真值表-BDD |
| [architecture/json_contract_2026-10-31.md](architecture/json_contract_2026-10-31.md) | **Agent JSON 契约** (schema v1): envelope + trace signal/node 字段/版本策略/示例 |
| [architecture/v1_admission_2026-12-05.md](architecture/v1_admission_2026-12-05.md) | **1.0 admission criteria** (ADR) |
| [architecture/pyslang_v12_upgrade_contract_2026-12-05.md](architecture/pyslang_v12_upgrade_contract_2026-12-05.md) | **pyslang v12 upgrade contract** (ADR) |
| [architecture/product_direction_2026-10-31.md](architecture/product_direction_2026-10-31.md) | **产品方向**: agent RTL 查询+客观校验；debug/design 场景、P0 grounding、波形元数据、非目标 |
| [architecture/structural_review_plan_2026-11-02.md](architecture/structural_review_plan_2026-11-02.md) | **可视化重定位/结构审查计划** (2026-11-02): 全设计图退役；动态子图 core；finding 局部 review；P59 清理 → P60~P62 |
| [architecture/visualization_cleanup_inventory_2026-11-03.md](architecture/visualization_cleanup_inventory_2026-11-03.md) | **P59.1 旧可视化资产盘点**: 命令/源码/测试/文档 keep/delete 决策与清理顺序 |
| [architecture/graph_subgraph_contract_2026-11-03.md](architecture/graph_subgraph_contract_2026-11-03.md) | **`graph subgraph` 契约**: 参数/边类型/JSON/预算/boundary/确定性 |
| [architecture/structural_findings_contract_2026-11-03.md](architecture/structural_findings_contract_2026-11-03.md) | **`verify structural` 契约**: symmetry.port_set findings/evidence/subgraph/边界 |
| [architecture/review_artifact_2026-11-03.md](architecture/review_artifact_2026-11-03.md) | **finding 局部 review artifact**: review render SVG/HTML、missing stub、确定性、边界 |
| [architecture/class_constraint_covergroup_contract_2026-11-03.md](architecture/class_constraint_covergroup_contract_2026-11-03.md) | **class/constraint/covergroup 契约**: relations 增强、constraint blocks、covergroup Q1/Q2/Q3 |
| [validation/QUERY_PERF_2026-11-04.md](validation/QUERY_PERF_2026-11-04.md) | **查询性能基准**: picorv32 / verilog-axi / SERV 的 build、warm query、cold CLI、峰值内存 |
| [validation/LONG_RANGE_PILOT_2026-11-05.md](validation/LONG_RANGE_PILOT_2026-11-05.md) | **长程结构查询 pilot**: MiniMax-M3 / DeepSeek-Flash 的 source-only vs sv_query；4 题、含隔离缺陷 |
| [validation/LONG_RANGE_12_2026-11-05.md](validation/LONG_RANGE_12_2026-11-05.md) | **长程结构查询 12-task 对照**: 48 agents；exact 6–7/12 → 12/12；wall time 未下降；输入污染已审计 |
| [validation/LONG_RANGE_SEED2_2026-11-05.md](validation/LONG_RANGE_SEED2_2026-11-05.md) | **seed-2 全 12 题**: T2 两 seed 12/12；source 6–10/12；软隔离但仍有 artifact 污染 |
| [validation/HARD_ISOLATION_2026-11-05.md](validation/HARD_ISOLATION_2026-11-05.md) | **硬隔离 PoC + 审计**: canonical path 泄漏已修；两模型单题正确；硬隔离方差未评估 |
| [architecture/project_audit_2026-11-06.md](architecture/project_audit_2026-11-06.md) | **项目审计**: 原始目标/计划状态/未完成开发/测试缺口/下一步排序 |
| [architecture/arch_eval_2026-11-11.md](architecture/arch_eval_2026-11-11.md) | **架构/产品评估（讨论底稿，2026-11-11）**: 只读评审；不构成已登记计划，采纳需先登记 PLAN |
| [architecture/agent_interface_review_2026-11-16_revised.md](architecture/agent_interface_review_2026-11-16_revised.md) | **面向 agent 的交付层评审 v2（2026-11-16，HEAD `8da675b3`）**: 修正 v1 的 direct/缺参/计数错误；只读评审，建议已登记 P182 |
| [architecture/dto_mapping_audit_2026-11-17.md](architecture/dto_mapping_audit_2026-11-17.md) | **DTO 映射审计（D9 / P183.3）**: snapshot/CLI/core 精确字段集；每上下文一份 canonical projection，不做全局合并 |
| [architecture/p1834_session_seam_decision_2026-11-17.md](architecture/p1834_session_seam_decision_2026-11-17.md) | **P183.4 决策（D15）**: 保留 Session/runner/hidden session；不重写 Typer run() 全量 dispatch |
| [architecture/p1942_cold_start_investigation_2026-11-21.md](architecture/p1942_cold_start_investigation_2026-11-21.md) | **P194.2**: cold-start benchmark; graph cache narrow; snapshot 0.6–0.8s after 46s build |
| [architecture/p1861_shadow_measure_2026-11-19.md](architecture/p1861_shadow_measure_2026-11-19.md) | **P186.1**: 5 fixture 实测 shadow=0；不新增 drop_shadows，保留测量工具 |
| [architecture/p1825_snapshot_cache_session_eval.md](architecture/p1825_snapshot_cache_session_eval.md) | **P182.5**: 13 个命令暴露 --from-snapshot（12 可源替代；tb-join 仍需 TB 源）；不扩 source-dependent / 不做 serve / 不改 cache 默认 |
| [architecture/p1835_candidate_decision_2026-11-18.md](architecture/p1835_candidate_decision_2026-11-18.md) | **P183.5 决策**: DesignView 拒绝全量；ASTFrontend 仅采纳 Phase 0（inventory + degraded） |
| [architecture/agent_review_2026-11-18_intake.md](architecture/agent_review_2026-11-18_intake.md) | **2026-11-18 review intake**: 事实核对；采纳 P185–P190，拒绝旧快照数字与 CLI 压到 10 条 |
| [validation/INTERACTIVE_DEBUG_2026-11-06.md](validation/INTERACTIVE_DEBUG_2026-11-06.md) | **交互式 debug pilot**: 3 场景 × 3 模型；5–20 轮；发现路径粒度/mux/bin 名称/class relative 问题 |
| [validation/INTERACTIVE_P0_2026-11-06.md](validation/INTERACTIVE_P0_2026-11-06.md) | **P0 post-P77**: 3 模型 × deep_chain；clarify 后 3/3 正确；12 节点/11 hops |
| [validation/INTERACTIVE_P1_2026-11-06.md](validation/INTERACTIVE_P1_2026-11-06.md) | **P1**: 3 场景 × 3 模型 × 2 seed；17/18 完整；constraints 1 个字段歧义；429 重跑 |
| [validation/EXPERIMENT_INVENTORY_2026-11-06.md](validation/EXPERIMENT_INVENTORY_2026-11-06.md) | **实验资产盘点**: multi-turn runner / long-range 12 / pilot / hard isolation 的路径与缺口 |
| [validation/LONG_RANGE_RUNNER_2026-11-06.md](validation/LONG_RANGE_RUNNER_2026-11-06.md) | **P81 runner**: hard-isolated source/T2 long-range；单题 smoke exact；未跑矩阵 |
| [validation/LONG_RANGE_4TASK_2026-11-07.md](validation/LONG_RANGE_4TASK_2026-11-07.md) | **P82 4-task pilot**: 32 cells；source 11/16 vs T2 10/16；pico direct fanout 0/8；agent 协议问题 |
| [validation/LONG_RANGE_4TASK_FIXED_2026-11-07.md](validation/LONG_RANGE_4TASK_FIXED_2026-11-07.md) | **P83 修复后**: T2 16/16 vs source 11/16；T2 0 high-conf；query log 11/16 |
| [validation/INTERACTIVE_NEIGHBORHOOD_2026-11-07.md](validation/INTERACTIVE_NEIGHBORHOOD_2026-11-07.md) | **P84 邻域场景**: complex constraints / nested mux；3 模型 ×2 场景 6/6 |
| [validation/NEIGHBORHOOD_SOURCE_T2_2026-11-07.md](validation/NEIGHBORHOOD_SOURCE_T2_2026-11-07.md) | **P85 source/T2**: canonical 0 vs4/12；semantic 11 vs11/12；T2 只有 canonical 优势 |
| [validation/DUAL_SCORING_2026-11-07.md](validation/DUAL_SCORING_2026-11-07.md) | **P86 双评分**: canonical + semantic 统一；direct semantic=n/a；P85 重算 |
| [validation/LONG_RANGE_12_FIXED_2026-11-07.md](validation/LONG_RANGE_12_FIXED_2026-11-07.md) | **P87 12-task fixed**: T2 48/48 vs source 32/48；source high-conf 9；hard-isolated |
| [validation/FINAL_VALIDATION_SUMMARY_2026-11-07.md](validation/FINAL_VALIDATION_SUMMARY_2026-11-07.md) | **最终验证摘要（P89）**: 已支持/未验证/不可宣称；外部 VeriBug 放弃 |
| [validation/QUERY_COST_ATTRIBUTION_2026-11-07.md](validation/QUERY_COST_ATTRIBUTION_2026-11-07.md) | **P90 成本归因**: query 仅 12–13%；模型生成主导；暂停 serve |
| [validation/SESSION_TELEMETRY_2026-11-07.md](validation/SESSION_TELEMETRY_2026-11-07.md) | **P90.3 telemetry 修正**: 真实 sv_query 48/48；`queries` 是 lossy；tool 19–28% |
| [validation/FILELIST_PRUNE_2026-11-07.md](validation/FILELIST_PRUNE_2026-11-07.md) | **P91 top-aware prune**: AXI 55→3, 27.3s→0.84s；SERV 24→17, 3.4→1.23s |
| [validation/SNAPSHOT_2026-11-07.md](validation/SNAPSHOT_2026-11-07.md) | **P92 snapshot D**: AXI 18MB / load 0.54s；paths from snapshot；connections 不支持 |
| [validation/A_D_TEST_2026-11-07.md](validation/A_D_TEST_2026-11-07.md) | **P93 A/D tests**: prune fallback、snapshot paths、8-task matrix；当时全量基线 2571（历史，不代表当前） |
| [validation/MODEL_COMPARISON_AD_2026-11-07.md](validation/MODEL_COMPARISON_AD_2026-11-07.md) | **P94 A+D vs 原版**: T2 准确率不变 24/24；延迟反而更慢（seed1）；不设为默认 |
| [validation/A_D_STRICT_ATTEMPT_2026-11-07.md](validation/A_D_STRICT_ATTEMPT_2026-11-07.md) | **P95 严格 A/D**: query-only/deny repo 失败；agent 搜索/读 JSON；放弃 |
| [validation/SKILL_PILOT_2026-11-07.md](validation/SKILL_PILOT_2026-11-07.md) | **P96 skill pilot**: 3 cells ×2 条件；skill 未被加载；无收益 |
| [validation/SKILL_INLINE_PILOT_2026-11-07.md](validation/SKILL_INLINE_PILOT_2026-11-07.md) | **P97 inline skill**: 3 cells；prompt78.3s vs inline111.8s；无稳定收益 |
| [validation/TOOL_PILOT_2026-11-07.md](validation/TOOL_PILOT_2026-11-07.md) | **P98 受限工具**: DeepSeek 3/3，4–6s，单次 svq_query；MiniMax 429 阻塞 |
| [validation/TOOL_PILOT_12_2026-11-08.md](validation/TOOL_PILOT_12_2026-11-08.md) | **P98 12 题**: 48/48；MiniMax 9.0s / DeepSeek 4.7s；单次工具调用 |
| [validation/WORKER_TOOL_HARDENING_2026-11-08.md](validation/WORKER_TOOL_HARDENING_2026-11-08.md) | **P99 worker 硬化**: compact.js + 12 Node tests；3-cell smoke 6/6 |
| [validation/TOOL_DETAILS_2026-11-08.md](validation/TOOL_DETAILS_2026-11-08.md) | **P100 details**: kind/condition/distance；mux 结构基本正确但 alias/条件语义未解 |
| [validation/TOOL_NEIGHBORHOOD_2026-11-08.md](validation/TOOL_NEIGHBORHOOD_2026-11-08.md) | **P100.3/P101 neighborhood**: bounded fanin BFS；conditions + condition_atoms；mux depth5 结构与条件 2 条 |
| [validation/WORKER_BFS_TESTS_2026-11-08.md](validation/WORKER_BFS_TESTS_2026-11-08.md) | **P102 worker BFS tests**: neighborhood.js 可注入；22 Node tests；3-cell 6/6 |
| [validation/DEEP_CHAIN_TOOL_PROBE_2026-11-08.md](validation/DEEP_CHAIN_TOOL_PROBE_2026-11-08.md) | **P103 deep_chain**: 3-step 协议执行，path 绕过 ternary，xor/combinational 错 |
| [validation/GRANULAR_PATH_2026-11-08.md](validation/GRANULAR_PATH_2026-11-08.md) | **P104 granular path**: deep 12 nodes/11 hops；除 xor_node 外正确；3-cell 6/6 |
| [validation/TOOL_EVIDENCE_2026-11-08.md](validation/TOOL_EVIDENCE_2026-11-08.md) | **P105 evidence**: file/line/source_context；deep 7/7；xor 修复 |
| [validation/TOOL_EVIDENCE_DEFAULT_REGRESSION_2026-11-08.md](validation/TOOL_EVIDENCE_DEFAULT_REGRESSION_2026-11-08.md) | **P106 回归**: evidence 默认关闭；12 题 24/24；Mini 5.1s / Deep 4.0s |
| [validation/WORKER_EVIDENCE_TESTS_2026-11-08.md](validation/WORKER_EVIDENCE_TESTS_2026-11-08.md) | **P107 evidence tests**: evidence.js 注入式；13 tests / 36 total |
| [validation/TOOL_EVIDENCE_COST_2026-11-08.md](validation/TOOL_EVIDENCE_COST_2026-11-08.md) | **P108 evidence 成本**: 3-cell 6/6；token +2.1% |
| [validation/TOOL_DEFAULT_DECISION_2026-11-08.md](validation/TOOL_DEFAULT_DECISION_2026-11-08.md) | **P109 默认决策**: opt-in profile；不做全局默认 |
| [validation/BLIND_REALISTIC_2026-11-08.md](validation/BLIND_REALISTIC_2026-11-08.md) | **P110 blind**: fresh 9/10，false-confident 0；path 默认 bug 修复 |
| [validation/SNAPSHOT_SETUP_2026-11-08.md](validation/SNAPSHOT_SETUP_2026-11-08.md) | **P111 snapshot setup**: 新 snapshot 5 任务 10/10；0 false-confident |
| [validation/UNKNOWN_CONTRACT_2026-11-08.md](validation/UNKNOWN_CONTRACT_2026-11-08.md) | **P112 unknown 合同**: ok/status/found；空 vs not_found；3-cell 6/6 |
| [validation/CONTRACT_BLIND_2026-11-08.md](validation/CONTRACT_BLIND_2026-11-08.md) | **P113 contract**: 10/10；false-confident/false-found 0；F1-F4、deep_path、source root |
| [validation/BLIND_D_2026-11-08.md](validation/BLIND_D_2026-11-08.md) | **P114 fresh blind**: 10/10；false-confident/false-found 0；5 个新任务 |
| [validation/P115_10TASK_2SEED_2026-11-08.md](validation/P115_10TASK_2SEED_2026-11-08.md) | **P115 10-task ×2-seed**: 39/40 valid JSON；false 0；1 单引号格式失败 |
| [validation/ANSWER_FORMAT_2026-11-08.md](validation/ANSWER_FORMAT_2026-11-08.md) | **P116 answer JSON**: strict + single-quote repair；P115 重放 40/40，1 repaired |
| [validation/VERIFY_CLAIM_2026-11-08.md](validation/VERIFY_CLAIM_2026-11-08.md) | **P117 verify**: snapshot claim + tool intent；6/6，单次 verify |
| [validation/OPENTITAN_PILOT_2026-11-09.md](validation/OPENTITAN_PILOT_2026-11-09.md) | **P118 OpenTitan UART**: 4803 nodes；6/10；核心问题是 edge evidence |
| [validation/EDGE_EVIDENCE_2026-11-09.md](validation/EDGE_EVIDENCE_2026-11-09.md) | **P119 edge evidence**: snapshot edge source_location；OpenTitan T3 2/2 |
| [validation/opentitan_uart/agent_results_after_fixes.json](validation/opentitan_uart/agent_results_after_fixes.json) | **P120 OpenTitan final**: 10/10；T3 edge evidence + T5 schema 修复 |
| [validation/OPENTITAN_CONTINUOUS_2026-11-09.md](validation/OPENTITAN_CONTINUOUS_2026-11-09.md) | **P121 continuous**: 9/10；唯一失败是 canonical path 歧义 |
| [validation/CANONICAL_PATH_2026-11-09.md](validation/CANONICAL_PATH_2026-11-09.md) | **P122 canonical path**: 连续 10/10；0 false；runner timeout 修复 |
| [validation/OPENTITAN_I2C_2026-11-09.md](validation/OPENTITAN_I2C_2026-11-09.md) | **P123 I2C**: 9370 nodes；6/6；纠正 worker 两处语义误判 |
| [validation/TASK_DISTRIBUTION_2026-11-09.md](validation/TASK_DISTRIBUTION_2026-11-09.md) | **Task distribution**: 38 tasks；50% direct；discovery 2；非用户研究 |
| [architecture/PENDING_INVENTORY_2026-11-09.md](architecture/PENDING_INVENTORY_2026-11-09.md) | **待做盘点**: 代码 TODO 0；文档债过期；P125 intake 执行优先 |
| [validation/OPENTITAN_INTAKE_RESULTS_2026-11-09.md](validation/OPENTITAN_INTAKE_RESULTS_2026-11-09.md) | **P125 intake results**: 6/6；discovery/verify/path 均通过 |
| [validation/OPENTITAN_P127_2026-11-09.md](validation/OPENTITAN_P127_2026-11-09.md) | **P127 two more DV tasks**: initial 2/4；alias schema fix 4/4 |
| [validation/FREEZE_V0_3_0_AGENT_QUERY_2026-11-09.md](validation/FREEZE_V0_3_0_AGENT_QUERY_2026-11-09.md) | **Freeze v0.3.0-agent-query**: baseline/tag/limits/rules |
| [validation/FREEZE_SMOKE_2026-11-09.md](validation/FREEZE_SMOKE_2026-11-09.md) | **P129 freeze smoke**: clean tag clone + query/verify ✅ |
| [validation/LONG_REGRESSION_2026-11-09.md](validation/LONG_REGRESSION_2026-11-09.md) | **P130 long regression**: 12 tasks ×2 模型 24/24 |
| [validation/OPENTITAN_TB_ANGLE_2026-11-09.md](validation/OPENTITAN_TB_ANGLE_2026-11-09.md) | **P130 TB angle**: candidates exist；coverage 阻塞；v0.4 gate |
| [validation/COVERAGE_LIMITATION_2026-11-09.md](validation/COVERAGE_LIMITATION_2026-11-09.md) | **P131 coverage limitation**: strict；schema 标注 pyslang 限制 |
| [validation/CONSTRAINT_NEIGHBORHOOD_2026-11-09.md](validation/CONSTRAINT_NEIGHBORHOOD_2026-11-09.md) | **P132 constraint neighborhood**: 跨 block 关系图 + importance |
| [validation/ARCHITECTURE_GRAPH_2026-11-09.md](validation/ARCHITECTURE_GRAPH_2026-11-09.md) | **P133 architecture graph**: 实例级真实 net 连接 + SVG |
| [validation/P134_REAL_USE_2026-11-09.md](validation/P134_REAL_USE_2026-11-09.md) | **P134 real-use pilot**: 3 场景；FIFO 断链；architecture 修复 |
| [validation/P135_FIFO_CONNECTIVITY_2026-11-09.md](validation/P135_FIFO_CONNECTIVITY_2026-11-09.md) | **P135 FIFO**: 父总线聚合；`--through-fifo`；I2C 端到端 |
| [validation/P136_FALSE_MISSING_WARNING_2026-11-09.md](validation/P136_FALSE_MISSING_WARNING_2026-11-09.md) | **P136.1 false warning**: source-known 判定；I2C warning=0 |
| [validation/P136_ARCH_SNAPSHOT_2026-11-09.md](validation/P136_ARCH_SNAPSHOT_2026-11-09.md) | **P136.2 architecture snapshot**: `--from-snapshot` |
| [validation/P136_TB_JOIN_2026-11-09.md](validation/P136_TB_JOIN_2026-11-09.md) | **P136.3 TB join**: candidate/ambiguous；I2C 实测 |
| [validation/P136_UNKNOWN_FLAG_2026-11-09.md](validation/P136_UNKNOWN_FLAG_2026-11-09.md) | **P136.4 unknown flag**: machine-readable unknown_kind |
| [validation/DISCIPLINE_AUDIT_2026-11-09.md](validation/DISCIPLINE_AUDIT_2026-11-09.md) | **Discipline audit remediation**: F1–F14 修复 |
| [validation/P138_PROJECT_ADAPTATION_2026-11-09.md](validation/P138_PROJECT_ADAPTATION_2026-11-09.md) | **P138**: 删除自动 FIFO；外部 adapter 模板 |
| [validation/P136_SOLVE_DIST_2026-11-09.md](validation/P136_SOLVE_DIST_2026-11-09.md) | **P136.5 solve/dist**: `solve_before` + `dist` |
| [validation/opentitan_intake/REPORT.md](validation/opentitan_intake/REPORT.md) | **P124 intake**: 3 个 OpenTitan DV 任务；discovery/verify/path |
| [validation/opentitan_uart/WORKER_REPORT.md](validation/opentitan_uart/WORKER_REPORT.md) | **P118 worker onboarding**: filelist/snapshot/tasks/11 issues |
| [validation/COMPARISON_RECORD_2026-11-05.md](validation/COMPARISON_RECORD_2026-11-05.md) | **对比结果冻结记录**: 哈希、模型、指标、单独复验脚本与已知缺陷 |
| [validation/long_range_12_usage_2026-11-05.json](validation/long_range_12_usage_2026-11-05.json) | **token/tool-call 汇总**: 四臂 token、tool calls、tokens/correct |
| [validation/p187_cva6_2026-11-19/README.md](validation/p187_cva6_2026-11-19/README.md) | **P187 local archive**: CVA6 parent/fix blobs, portable filelists, scripts, results, checksums |
| [validation/P187_VALUE_CASES_CVA6_2026-11-19.md](validation/P187_VALUE_CASES_CVA6_2026-11-19.md) |
| [validation/P187_FOLLOWUPS_2026-11-19.md](validation/P187_FOLLOWUPS_2026-11-19.md) |
| [validation/P192_blind_3404/README.md](validation/P192_blind_3404/README.md) |
| [validation/P192_blind_3404/TASK.md](validation/P192_blind_3404/TASK.md) |
| [validation/P192_BLIND_COMPARE_2026-11-20.md](validation/P192_BLIND_COMPARE_2026-11-20.md) |
| [validation/p192_blind_compare_2026-11-20/source_only/ANSWER.md](validation/p192_blind_compare_2026-11-20/source_only/ANSWER.md) | **P192.2 source-only** 盲解答案与证据 |
| [validation/p192_blind_compare_2026-11-20/sv_query/ANSWER.md](validation/p192_blind_compare_2026-11-20/sv_query/ANSWER.md) | **P192.2 sv_query** 盲解答案与证据 | **P192.2**: source-only vs sv_query 盲对照；两臂精确 root cause，sv_query 最小 patch，source-only 动态验证 |
 **P192.1 blind task**: issue #3404 symptom-only task statement（无 fix） |
 **P192.1 blind package**: issue #3404 symptom-only, parent RTL, portable filelist, checksums |
 **P187 follow-ups**: bit-select 查询、dataflow unknown、evidence source、snapshot/filelist 建议 |
 **P187 CVA6 value cases**: 2 个历史 fix 的 grep vs sv_query 对照；位选下钻命中 / 总线级漏报 |
| [architecture/long_range_structural_benchmark_2026-11-05.md](architecture/long_range_structural_benchmark_2026-11-05.md) | **长程结构查询对照基准**: B0/B1/T1/T2 对照、任务族、ground truth 冻结与准确度/成本指标 |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | 已知限制 (含 pyslang 侧限制) |
| [EXTRACTION_COVERAGE.md](EXTRACTION_COVERAGE.md) | SV 语法抽取覆盖率总表 (逐语法 ✅/⚠️/❌) |
| [EXTRACTION_FAILURES.md](EXTRACTION_FAILURES.md) | 提取失败路径集中表 |

## 🏗️ 架构

| 文档 | 作用 |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 架构总览 (四层 L1-L4) ⚠️ **部分过期**, 见 `CLI_SURFACE.md`/iter_230 |
| [CLI_SURFACE.md](CLI_SURFACE.md) | **CLI 能力清单 (生成物, 勿手改)** — 分层/契约/成本/`--json`/filelist; `tools/gen_cli_surface.py` 重新生成 |
| [ARCHITECTURE_EVOLUTION.md](ARCHITECTURE_EVOLUTION.md) | 架构演进历史 |
| [SIGNAL_GRAPH_SPEC.md](SIGNAL_GRAPH_SPEC.md) | SignalGraph 输入输出 Spec |
| [SV_SYNTAX_MAPPING.md](SV_SYNTAX_MAPPING.md) | SV 语法 ↔ 图节点/边 对应 |
| [PYSLANG_ATTR_INVENTORY.md](PYSLANG_ATTR_INVENTORY.md) | **P184**: pyslang 属性/kind 清单；10 个真实 getter baseline，50 不是基线 |
| [PYSLANG_SEMANTIC_USAGE.md](PYSLANG_SEMANTIC_USAGE.md) | pyslang semantic API 使用模式 |
| [architecture/filelist_loader_unification.md](architecture/filelist_loader_unification.md) | filelist 加载器合并决策 (iter_193, 单一解析实现) |
| [architecture/ventus_viz_assertion_migration.md](architecture/ventus_viz_assertion_migration.md) | 🟡 待决: Ventus viz 断言迁移 (iter_195, 13 skip 逐条评估) |
| [PYSLANG_V11.md](PYSLANG_V11.md) | pyslang v11-only 策略 (D5) |
| [PYSLANG_MEMORY_ISSUE.md](PYSLANG_MEMORY_ISSUE.md) | pyslang 内存边界 (大设计) |

### 架构决策记录 (ADR, `docs/architecture/`)

| 决策 | 主题 |
|---|---|
| [case27_signal_graph_completeness_decision.md](architecture/case27_signal_graph_completeness_decision.md) | D1-D5 图完整性 + v11-only 锁定 |
| [class_tracing_architecture_decision.md](architecture/class_tracing_architecture_decision.md) | class/constraint 纳入追踪 (D1-D5) |
| [class_tracing_plan.md](architecture/class_tracing_plan.md) | class 追踪规划 (C1-C5, 已闭环) |
| [covergroup_tracing_plan.md](architecture/covergroup_tracing_plan.md) | covergroup 联系规划 (方案 B / G1-G4, 已闭环) |
| [bitselect_semantic_api_decision.md](architecture/bitselect_semantic_api_decision.md) | BitSelect 提取改用 semantic API |
| [inline_constraint_semantic_unavailable.md](architecture/inline_constraint_semantic_unavailable.md) | inline 约束语义不可达 (暂缓决策) |
| [pyslang11_native_api_g3_plan.md](architecture/pyslang11_native_api_g3_plan.md) | pyslang 11 native API 替换 (G3) |
| [signal_graph_mig_port_to_internal.md](architecture/signal_graph_mig_port_to_internal.md) | MIG port_to_internal 架构 |
| [semantic_adapter_split_plan.md](architecture/semantic_adapter_split_plan.md) | **方案 (待讨论)**: adapter 层拆解 (base.py 死层 + SemanticAdapter 分域) + 回归测试计划 |
| [GRAPH_DIFF_DESIGN.md](architecture/GRAPH_DIFF_DESIGN.md) | graph diff 查询模式 |
| [CORE_RESTRUCTURE.md](architecture/CORE_RESTRUCTURE.md) | core/ 目录重组方案 |
| [CONNECTION_vs_MIG_analysis.md](architecture/CONNECTION_vs_MIG_analysis.md) | ConnectionExtractor vs MIG 分析 |
| [CLASS_CONSTRAINT_PLAN.md](architecture/CLASS_CONSTRAINT_PLAN.md) | class & constraint 拆解方案 |
| [SV_SYNTAX_ROADMAP.md](architecture/SV_SYNTAX_ROADMAP.md) | 语法扩展路线图 |
| [AI_REQUIREMENTS.md](architecture/AI_REQUIREMENTS.md) | AI 功能需求 |
| [code_framework_analysis.md](architecture/code_framework_analysis.md) | 核心模块职责分析 |
| [architecture.md](architecture/architecture.md) | 早期架构设计稿 |

## 🔧 功能文档

| 文档 | 功能 |
|---|---|
| [DATAFLOW.md](DATAFLOW.md) | dataflow 路径分析 |
| [CONTROL_FLOW.md](CONTROL_FLOW.md) | controlflow 分析 |
| [PROTOCOL_DETECTION.md](PROTOCOL_DETECTION.md) | 协议识别 |
| [bus_protocol_detector.md](bus_protocol_detector.md) | Bus 协议检测设计 |
| [SVA_ANALYSIS.md](SVA_ANALYSIS.md) | SVA 分析 |
| [SPEC_UVM_TESTBENCH_EXTRACTOR.md](SPEC_UVM_TESTBENCH_EXTRACTOR.md) | UVM TB 骨架提取 Spec |
| [EVIDENCE_FEATURE.md](EVIDENCE_FEATURE.md) | evidence 追踪 |
| [condition_branch_design.md](condition_branch_design.md) | 条件分支数据层设计 |
| [select_group_design.md](select_group_design.md) | select_group 数据结构 |
| [spec_datapath.md](spec_datapath.md) | 定点数计算功能 Spec |
| [DESIGN_expr_tree_builder.md](DESIGN_expr_tree_builder.md) | expression tree builder 设计 |

## 📖 使用与参考

| 文档 | 作用 |
|---|---|
| [BETA_CONTRACT.md](BETA_CONTRACT.md) | **P193.9**: 外部 beta 契约：稳定面/不承诺面/evidence 等级/冷启动预期 |
| [PRIVACY.md](PRIVACY.md) | **P193.8**: no telemetry / RTL upload; local-only cache/snapshot; static gate |
| [MISS_REPORT_GUIDE.md](MISS_REPORT_GUIDE.md) | **P193.7**: desensitized miss report / minimal fixture / privacy checklist |
| [USER_GUIDE_EN.md](USER_GUIDE_EN.md) | English user guide: install → first query → evidence boundaries |
| [KNOWN_LIMITATIONS_EN.md](KNOWN_LIMITATIONS_EN.md) | English limitations summary; full Chinese doc is canonical |
| [dev/DYNAMIC_PROVENANCE_FIX_PLAN.md](dev/DYNAMIC_PROVENANCE_FIX_PLAN.md) | P208.2a/P208.2b dynamic provenance fix design + AST evidence |
| [dev/RELEASE_DISCIPLINE.md](dev/RELEASE_DISCIPLINE.md) | **P207**: freeze SHA, one full gate, batch P2, CI evidence, preflight |
| [QUICKSTART.md](QUICKSTART.md) | **P205.5**: English 5-minute onboarding (doctor → demo → real filelist) |
| [QUICKSTART_ZH.md](QUICKSTART_ZH.md) | **P205.5**: 中文 5 分钟上手 |
| [agent/ERROR_RUNBOOK_EN.md](agent/ERROR_RUNBOOK_EN.md) | **P205.5**: English error-code/recovery runbook |
| [agent/ERROR_RUNBOOK_ZH.md](agent/ERROR_RUNBOOK_ZH.md) | **P205.5**: 中文报错处理手册 |
| [USER_GUIDE.md](USER_GUIDE.md) | 用户指南 |
| [FILELIST.md](FILELIST.md) | filelist 格式支持 |
| [GLOSSARY.md](GLOSSARY.md) | **术语表** (领域术语的唯一命名处: 分层/查询/门禁/工具四组) |
| [BENCH_BASELINE.md](BENCH_BASELINE.md) | bench 深结构基准 (pr5_wrap: 真实 Cfg wrapper + 指标表 + 已知限制) |
| [OPENTITAN_HOWTO.md](OPENTITAN_HOWTO.md) | OpenTitan 跑通 HOWTO |
| [NAPLESPU_HOWTO.md](NAPLESPU_HOWTO.md) | NaplesPU 跑通 HOWTO |
| [PROJECT_PLAN.md](PROJECT_PLAN.md) | 开源 RTL 验证问题生成计划 (独立工作流) |
| [TODO.md](TODO.md) | 版本级功能待办 (月~季) |


1. **新增文档必须登记在本文件** — `tools/check_docs.py` 检查 (未登记 = 失败)。
   并在该目录 `README.md` 说明原因 (信息不丢, 历史可追)。
3. **计数只写在"当前基线"一节** — 其他文档引用本表, 不写死 passed 数。
4. **提交前跑** `python3 tools/check_docs.py` — 死链 / 归档越界 / 未登记 三项必须 ✅。
| [validation/reviews/2026-12-08_61311895.md](validation/reviews/2026-12-08_61311895.md) | **P208.2c final**: PASS; no P0/P1 |
