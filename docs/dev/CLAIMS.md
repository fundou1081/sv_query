# Claim Ledger

> **公开 claim 的唯一登记处。** 纪律依据: [SEMANTIC_CONTRACTS.md](SEMANTIC_CONTRACTS.md) §8。
> 没有 gate 的 claim = `unverified`；已知反例 = `known-broken`；不得写成“已支持”。
> **最后更新**: 2026-11-26 (P197.10 audit claims/docs reconciliation)

---

## 状态词

| 状态 | 含义 |
|---|---|
| `verified` | 有 gate/runner 可复现，当前通过 |
| `known-broken` | 已复现反例，尚未修复 |
| `unverified` | 没有 gate，或只有一次性 worker 证据 |
| `scoped` | 只在明确范围内成立，范围写在 claim 里 |

---

## 当前 claims

| ID | Claim | 证据等级 | Gate | 状态 |
|---|---|---|---|---|
| C-01 | `paths --directed` 只返回数据路径，不含 CLOCK/RESET | fixture | `test_p158_data_edge_contract` | `verified` |
| C-02 | `verify claim type=path` 为 verified 时是真实数据关系 | fixture | `test_p158_data_edge_contract` | `verified` |
| C-03 | 无向 `paths` 在大图上不会静默卡死 | real-corpus | `test_p158_data_edge_contract` / SPI 0.6s truncated | `verified` |
| C-04 | 同一输入重复构建得到同一张图 | fixture/snapshot | `test_determinism` + SPI 3× | `verified` |
| C-05 | SPI corpus 是可执行的 real-project 回归 | real-corpus | `run_spi_corpus.py` 9/9 | `verified` |
| C-06 | `filelist prune` 不会修改用户 RTL | fixture | `test_filelist_prune` | `verified` |
| C-07 | `verify consistency` 的 verified 覆盖全部请求证据；unknown/truncated 时 coverage_complete=false（P197.1 worker-reviewed） | fixture/snapshot | `test_verify_coverage.py::test_unknown_check_is_not_complete` / `::test_consistency_command_wires_unknown_to_coverage` / `::test_zero_check_bit_and_connection_are_unknown` / `test_verify_consistency_snapshot.py::test_bit_and_connection_statuses_are_explicit` | `verified` |
| C-08 | 新 snapshot 可从 MIG 离线执行 connection 检查 | fixture | `test_verify_consistency_snapshot` / `test_snapshot_robust` | `verified` |
| C-09 | 旧 snapshot 缺 MIG 时显式 unknown，不静默 fallback | fixture | `test_verify_consistency_snapshot` legacy case | `verified` |
| C-10 | canonical 0 skipped 代表测试健康 | CI | `run_gates.sh` + opensource 112/11/0；123 deferred | `scoped`（canonical 与 opensource 分开；deferred 不等于 unexecuted；0 skip 仍不是健康指标） |
| C-11 | SPI `verify consistency` 的 bit/connection/reciprocity 全绿 | real-corpus | `--full` 实测 3152/3261/1734，0 violations | `scoped`（外部 snapshot） |
| C-12 | worker `APPROVE` 等于真实项目通过 | 过程 | 无 | **known-broken**（需主会话复现） |
| C-13 | 安装包不含 top-level `trace`，查询引擎为 `sv_query.trace` | packaging | `test_packaging_rename` + `tests.yml` wheel build/install smoke | `verified`（CI @ 6ae1d947） |
| C-14 | 20 个 repo-only mutation 能被查询事实检测，并有独立 Verilator oracle | mutation | `tools/run_mutation_gate.py` + `test_p171_mutation_gate` | `scoped`（注入故障，不是历史 bug benchmark） |
| C-15 | `.core` → 可 elaborate filelist 对 UART/I2C/SPI 成立 | real-corpus | `filelist_closure` profiles + 0 elaboration errors | `unverified`（一次性外部 OpenTitan 证据；需重复 gate） |
| C-16 | Tests 与 Benchmark workflow 在 `4d58d7fb` 为绿色；Coverage Gen 已退役 | CI | GitHub Actions runs 43576810042 / 43576809982 | `scoped`（时点证据；Coverage Gen 测试已归档，workflow 删除，不是 pass） |
| C-17 | `trace evidence` 在 source/filelist/snapshot 中选择 functional LHS 赋值行；reset/comment/comparison 不冒充 assignment | fixture | `test_evidence_stability.py` | `scoped`（启发式分支扫描，不覆盖所有 SV 语法） |
| C-18 | `trace profile.source.line` 对自带 timescale 和预处理注入 timescale 的 file-backed 源文件给出磁盘声明行 | fixture | `test_declaration_line_with_own_timescale` / `test_sequential_signal_profile` | `scoped`（in-memory source 不保证） |
| C-19 | class property evidence 使用 `ClassPropertySymbol` 声明位置，不由 regex 扫 class 文本 | fixture | `test_class_property_uses_member_declaration_line` / `test_class_comment_is_not_property_evidence` / `test_virtual_class_property_evidence` | `scoped`（class/constraint 上下文 evidence 仍非赋值） |
| C-20 | `graph subgraph --edge-kinds control` 包含 branch/ternary 和 conditional DRIVER；`control,driver` 保留无条件 DRIVER | fixture | `test_subgraph_control_includes_branch_edges` / `test_subgraph_control_plus_driver_keeps_unconditional_driver` | `scoped`（CLI 子图，不是全图语义） |
| C-21 | `build_graph` 失败时不暴露半成品图；phase=failed 且可重试 | fixture | `test_d6_build_transaction.py` | `verified`（库层；CLI 尚未暴露 phase） |
| C-22 | cache/snapshot 写入原子化；graph cache key 使用 CACHE_VERSION；损坏 cache/snapshot 显式失败/miss | fixture | `test_d7_cache_snapshot_atomic.py` | `verified`（库层） |
| C-23 | `sv_query.Session.execute` 是只读、无 CLI/环境依赖的请求接缝；`version` 返回结构化结果，非法 request/未知 op 返回结构化错误 | fixture | `test_d10_session_contract.py` | `verified`（库层；仅 version op） |
| C-24 | `sv_query.Session(handlers=...)` 可把只读 op 委派给注入 handler（`version` 不可覆盖）；handler 异常/非 mapping result 返回结构化 `E_HANDLER_FAILED`；CLI `capabilities` 经 Session 调用 `sv_query.cli._registry.to_json`，六个输出 case 与 D11 前逐字节一致；P182.1c 仅改 paths registry envelope（standard→direct），其余不变 | fixture | `test_d11_capabilities_session.py` | `verified`（库层 + capabilities adapter；调用形式 `Session(...).execute(...)`；result 仅顶层拷贝；CLI 失败信封自 D12 起经 `cli._session_adapter` 映射，见 C-25） |
| C-25 | Session 三个错误码与 `error.type` 单一来源 `sv_query.errors`；`sv_query.cli.errors.ErrorCode` 逐值接纳同一组码；Session 失败响应经唯一 adapter（`cli._session_adapter.fail_from_session`）映射到 CLI `fail`，未知 code → `E_INTERNAL` 且原值保留在 `session_error_code`；`capabilities` 成功输出与 D12 前逐字节一致 | fixture | `test_d12_error_envelope.py` | `verified`（capabilities 失败路径；全量 run() dispatch 评估为不采纳（D15 ADR）） |
| C-26 | `stats` 成功时 `elaboration_errors=[]`；malformed RTL 的 `--json` 返回 `E_ELABORATION_FAILED`、rc=1、无 result | fixture | `test_p182_3_stats_completeness.py` / `tools/check_stats_completeness.py` | `verified`（CLI 路径；不恢复 partial graph） |
| C-27 | `capabilities --json` 是 agent 命令索引唯一真相源；`docs/agent/CAPABILITIES_GENERATED.md` 由其生成；旧 AGENT_FEATURE_MAP 自 P182.4 起为历史快照；exp 默认不入 capabilities | fixture | `test_p182_4_agent_entry.py` / `gen_agent_skill.py --check` | `verified` |
| C-28 | 旧 snapshot 缺少 `module_graph` 时，instances/hierarchy/connections 返回 `E_SNAPSHOT_NO_MIG`，不返回 ok=true 空结果 | fixture | `test_p182_6_snapshot_mig.py` | `verified` |
| C-29 | pyslang 属性扫描只拦新增真实 getter/unknown；baseline 不是 50 处名字启发式；safe_attr 可选 on_degraded 不改变返回/default | fixture | `test_p184_pyslang_attr_scan.py` / `test_safe.py` / `scan_pyslang_attrs.py --check` | `verified`（Phase 0） |
| C-30 | CLI command surface 以 baseline 锁定 48 canonical / 42 default-visible / 2 aliases / 32 standard / 16 direct；增删/别名/默认可见性/逐命令元数据/隐藏命令漂移必须显式更新 | fixture | `test_p185_4_command_surface.py` / `check_command_surface.py --check` | `verified` |
| C-31 | 5 个 canonical fixture 当前 shadow=0，保留默认定名空间；不新增 drop_shadows API | fixture | `test_p186_1_shadow_measure.py` / `measure_shadow_nodes.py` | `verified`（fixture 范围） |
| C-32 | CVA6 2 个历史 fix 的 non-blind 对照：drivers --evidence 命中驱动表达式；bit-select 需下钻；非自动发现率、无本地动态 oracle | doc | `P187_VALUE_CASES_CVA6_2026-11-19.md` / `P187_FOLLOWUPS_2026-11-19.md` | `scoped`（non-blind，C2 总线级漏报已记录） |
| C-33 | bit-select hints: drivers/loads 附 has_bit_select_*/bit_nodes；dataflow bus false 附 bit_node_paths_exist；不改变 false/empty | fixture | `test_p191_1_bit_hints.py` / `test_p191_2_trace_bit_hints.py` / `test_p191_3_dataflow_bit_hints.py` | `verified` |
| C-34 | P192.2 N=1 同模型盲对照：两臂均精确 root cause；sv_query 给上游等价 2 行 patch，source-only 给有效替代 patch + Verilator 验证；不能外推为准确率/提速 | doc | `P192_BLIND_COMPARE_2026-11-20.md` | `scoped`（N=1、同模型、症状已知） |
| C-35 | `diagnose timescale` 在混合 timescale 设计上能触发 MissingTimeScale；仅诊断路径关闭注入，其他分析保持默认 | fixture | `test_p190_1_timescale_diagnostic.py` | `verified` |
| C-36 | tracked symlink 不得指向绝对路径；`check_repo_hygiene.py` 进 gate | tool | `test_p193_1_repo_hygiene.py` | `verified` |
| C-37 | 公开仓库无私人开发资产/作者绝对路径；privacy + repo-hygiene gate 绿 | tool | `test_p193_2_privacy.py` | `verified` |
| C-38 | 安装后顶层包只有 `sv_query`；CLI 位于 `sv_query.cli`，entry `sv_query.cli._entry:main` | wheel / test | `test_packaging_rename.py` | `verified` |
| C-39 | 核心查询/库/session 路径无静默宽 except；`check_core_except.py` 进 gate | tool | `test_p193_4_core_except.py` | `verified`（32 文件） |
| C-40 | English USER_GUIDE + KNOWN_LIMITATIONS available; README links them; Chinese full docs remain canonical | doc/test | `test_p193_6_english_docs.py` | `verified` |
| C-41 | Miss report template + guide require desensitized fixture / structural-only fallback; no proprietary RTL | template/doc/test | `test_p193_7_miss_report.py` | `verified` |
| C-42 | installed runtime has no network/telemetry imports; cache/snapshot are local-only | tool/test | `test_p193_8_privacy.py` | `verified`（static） |
| C-43 | external beta contract page defines stable/no-promise/evidence/cold-start expectations | doc/test | `test_p193_9_beta_contract.py` | `verified` |
| C-44 | 安装/运行路径无作者 home、entry 无 sys.path bootstrap、无重复 safe_str import | static/test | `test_p194_1_cleanup.py` | `verified` |
| C-45 | graph cache key from single BuildIdentity; payload declares actual graph+mig capability and restores MIG/path-resolver; no manifest => miss; closure includes defines/files/headers (P195.1/P197.7) | code/test | `test_p194_2a_build_identity.py`, `test_p195_1_cache_closure.py`, `test_p197_7_mig_cache.py` | `verified` |
| C-46 | graph nodes/edges/subgraph opt into graph cache with hit/miss/disabled status and --no-cache | code/test | `test_p194_2b_graph_cache.py` | `verified` |
| C-47 | GraphSession reuses one graph; stdio session serves supported graph/query ops; legacy no-MIG snapshot fails explicitly instead of emptying the graph (P196.1) | code/test | `test_p194_2c_graph_session.py`, `test_p196_1_snapshot_capability.py` | `verified` |
| C-48 | GraphSession exposes drivers/loads/paths/dataflow; file-mode refresh re-reads disk; MIG-required callers hydrate only entries with actual MIG payload (P195.2/P196.3/P197.7) | code/test | `test_p194_2c_graph_session.py`, `test_p195_2_capability_enforcement.py`, `test_p196_3_file_refresh.py`, `test_p197_7_mig_cache.py` | `verified` |
| C-49 | scalar port/variable/profile and packed-struct 1-bit members are `(0,0)` / width 1; `[1:0]` remains width 2; **scoped: lazy extractor defaults, bit_select/ports_ifaces fallbacks, and explicitly-unknown connection widths may use `(1,0)`** | code/test | `test_p195_3_scalar_width.py`, `test_p196_4_packed_width.py` | `scoped` |
| C-50 | PyPI publish is blocked by tests + version/tag gate | code/test | `test_p195_4_release_gate.py` | `verified` |
| C-51 | session protocol ops/envelope/unsupported are documented and machine-readable; all stdio error paths use the structured failure envelope (op omitted only when unparseable) | code/test | `test_p195_5_session_contract.py`, `test_p196_2_stdio_envelopes.py` | `verified` |
| C-52 | GraphSession context/close/idempotence and stdio BrokenPipe cleanup | code/test | `test_p195_6_session_lifecycle.py` | `verified` |
| C-53 | BuildIdentity version is sourced from PACKAGE_VERSION; release check compares pyproject/session/identity/tag | code/test | `test_p195_4_release_gate.py` | `verified` |
| C-54 | --version/--quiet discoverable; cache controls and error_code locations documented | code/test | `test_p195_8_user_surface.py` | `verified` |
| C-55 | dead ASTCache get/put removed; except gate covers library/session; claims headers refreshed | code/test | `test_p193_4_core_except.py` | `verified` |
| C-56 | hydrated snapshot without required MIG raises explicit SnapshotCapabilityError and preserves graph | code/test | `test_p196_1_snapshot_capability.py` | `verified` |
| C-57 | file-mode GraphSession.refresh detects on-disk changes and increments generation | code/test | `test_p196_3_file_refresh.py` | `verified` |
| C-58 | stdio/GraphSession serve scope/instances/verify_claim/verify_consistency; CLI and session share claim/connection/reciprocity/bit semantics, `$root` normalization, and E_INVALID_REQUEST envelopes (P197.2/P200.8 worker-reviewed) | code/test | `test_p197_2_verify_parity.py::test_bidirectional_path_claim_parity` / `test_p194_2f_session_queries.py::test_verify_claim_and_consistency` / `test_p200_08_query_service.py` | `verified` |
| C-59 | stable QueryClient/open_query facade; lazy package exports; deprecation policy documented | code/test | `test_p194_3_api_facade.py` | `verified` |
| C-60 | ConnectionExtractor.extract split under 500 lines; behavior preserved by graph baselines | code/test | `test_graph_baseline.py` | `verified` |
| C-61 | compact capabilities + opt-in compact drivers/evidence surfaces; compact preserves uncertainty/truncation markers | code/test | `test_p194_5a_compact.py` | `verified` |
| C-62 | controlflow labels inline/unmodeled conditions and mixed if/case + inline drivers as `partial`; claim schema published (P194.5f) | code/test | `test_p194_5b_controlflow_claims.py` | `verified` |
| C-63 | JSON mode quiet by default with --verbose escape; session paths exposes directed/mode; unknown endpoints raise structured `E_SIGNAL_NOT_FOUND` in CLI and session (P194.5g) | code/test | `test_p194_5c_paths_quiet.py`, `test_p194_5g_paths_errors.py` | `verified` |
| C-64 | depth=1 does not return a dangling full-range bit alias as its own driver; real parameterized `always_comb` fixture builds `gray_out[31:0]`/`bin_in[31:0]` aliases | code/test | `test_p194_5i_depth_alias.py` | `verified` |
| C-66 | P198.6 exposes typed IR as DriverInfo.expression_ir and provides an IR→viz/const collector hook; these hooks are NOT yet wired into production viz/const extraction. Legacy syntax tree remains functional (including OP_TERNARY/CASE emission); P198.11 enables concat bit mapping but IR→viz/const hooks remain unwired. | code/test | `test_p198_6_ir_viz.py`, `test_p198_11_concat_ir.py` | `scoped` |

| C-70 | dangling full-range alias fixture is non-vacuous and depth=1 suppresses self alias (P197.6) | code/test | `test_p194_5i_depth_alias.py` | `verified` |
| C-71 | quiet is context-local (`sv_query.quiet_context`); CLI does not mutate sys.argv and filters flags into a local argv copy (P197.8) | code/test | `test_p197_8_quiet_context.py`, `test_p194_5c_paths_quiet.py` | `verified` |
| C-72 | bit index/children prefer node metadata; core-except gate classifies AST actions rather than source-text markers (P197.9) | code/test | `test_p197_9_bit_heuristics.py`, `test_p193_4_core_except.py` | `verified` |
| C-73 | P197.10 reconciles audit P1/P2 dispositions with claims/tests and records remaining P2 debt | doc/test | `test_p197_10_claims.py` | `scoped`（doc reconciliation, not a semantic capability） |
| C-74 | shift/part-select IR bit mapping preserves declared ascending/descending direction for full buses and legal slices; signed `>>>` sign fill is mapped (P197.17); nested signed shift inverse and unsigned `>>>` zero-fill are mapped (P197.19); **scoped: CLI slice-bit drivers may report bus precision** | code/test | `test_p197_13_shift_direction.py`, `test_p197_17_sign_fill.py`, `test_p197_19_nested_shift.py` | `scoped` |
| C-75 | bit queries with a coarse parent-bus driver report `confidence=low`; instance depth is relative to the root/top; managed cache rebuilds on `SVQ_CACHE_DIR` change (P197.16) | code/test | `test_p197_16_provenance.py` | `verified` |
| C-76 | scoped mypy gate on errors/session/verification plus a generated result-key schema checked for drift (P194.6) | code/test | `test_p194_6_type_schema.py` | `verified` |
| C-77 | real-project review fixes: JSON default suppresses logger stderr, generate-scoped ports use elaborated directions/widths, evidence binds the assignment line and ignores string literals (P194.5j) | code/test | `test_p197_8_quiet_context.py`, `test_p194_5g_instance_ports.py`, `test_p197_5_reset_evidence.py` | `verified` |
| C-78 | conditional `drivers --evidence` binds the target assignment line, not condition text (P194.5.10) | code/test | `test_p194_5_10a_assignment_provenance.py` (5 tests; timescale/filelist/ifdef/net-decl/generate) + real picorv32/SERV audit | `verified` |
| C-79 | graph cache identity is bumped to graph_semantics=44 for semantic reset/evidence and bit-layout 200.2; old entries cannot hydrate post-reset graphs (P194.5.15/P199.24) | code/test | `test_p194_2a_build_identity.py` | `verified` |
| C-80 | net-declaration initializers (`wire x = y;`) carry assignment-line provenance, including generate/ifdef (P194.5.16) | code/test | `test_p194_5_10a_assignment_provenance.py` | `verified` |
| C-81 | trace-evidence payload is bounded (snippet 1600, source 4000, chain 8) with explicit truncation markers while preserving `is_verified` (P194.5.11) | code/test | `test_p194_5_11_evidence_budget.py` + real picorv32 audit | `verified` |
| C-82 | `ports` includes output-reg ports (is_port + declared direction fallback), matching `connections` on SERV csr (28=28) and top-level clocked output regs (P194.5.12) | code/test | `test_p194_5_12_ports_reg.py` + SERV audit | `verified` |
| C-83 | module-output evidence follows CONNECTION edges to the driver (direct-file and snapshot); multi-driver ambiguity remains scoped out (P194.5.13) | code/test | `test_p194_5_13_module_output_evidence.py` (2 tests) | `verified` |
| C-84 | `session --serve` exposes `capabilities` with the same provider/result as `session --request`; graph ops unchanged (P194.5l) | code/test | `test_p194_5l_serve_capabilities.py` (4 variants) | `verified` |
| C-85 | nested bit-select nodes anchor under elaborated instance paths (RangeSelect.value), shadow nodes removed, SERV bit verify 0 (P194.5.17) | code/test | `test_p194_5_17_semantic_bits.py` + SERV audit | `verified` |
| C-86 | bit-select walker skips inactive generate branches via semantic `GenerateBlockSymbol.isUninstantiated` + `VisitAction.Skip`; active OOB RangeSelect and absolute `[7:4]` selects are reported (P194.5.18/19) | code/test | `test_p194_5_17_semantic_bits.py` (active OOB, inactive OOB, [7:4]) | `verified` |
| C-87 | all default fanin surfaces exclude CLOCK/RESET; `drivers --depth 1`, `verify claim type=driver`, recursive fanin and snapshot evidence all use `DATA_EDGE_KINDS` (W039-01/04) | code/test | `test_p199_1_edge_authority.py` (4 tests) + real CLI cross-surface | `verified` |
| C-88 | `trace evidence is_verified=true` requires an authoritative LHS assignment (or class/constraint declaration), not condition/token text; connection aliases bind via assignment_signal (W039-02) | code/test | `test_p199_2_evidence_authority.py` + `test_p199_17_semantic_assignment.py` | `scoped` (non-reset procedural uses semantic `AssignmentExpression`; reset branches/continuous/class keep line/declaration fallback) |
| C-89 | verification classifies literals by semantic `NodeKind.CONST`, not ID regex (W039-03) | code/test | `test_p199_3_literal_kind.py` + picorv32 full (36->0) | `verified` |
| C-90 | session accepts documented `arguments` mapping and verify_consistency supports connection/reciprocity/bit with CLI parity; unresolved signal/empty checks are not verified (P199.4) | code/test | `test_p199_4_session_contract.py` (11 tests) | `verified` |
| C-91 | `ports <module>` resolves every elaborated instance of that module, reports all scopes + `ambiguous`; exact instance paths remain single-scope (P199.5) | code/test | `test_p199_5_ports_scope.py`; SERV 84=3x28, exact 28 | `verified` |
| C-92 | snapshot `edge_count` is canonical unique pairs; `edge_record_count` preserves raw edge records; `snapshot save --json` errors are structured `E_INVALID_REQUEST` with clean stderr (P199.6) | code/test | `test_p199_6_snapshot_metadata.py`; picorv32 4540/5771 | `verified` |
| C-93 | driver condition availability is tri-state: `condition_unconditional` is true/false/null and `condition_status` is unconditional/conditional/unknown; no path evidence is null, never guessed false (P199.7) | code/test | `test_p199_7_condition_tristate.py`; picorv32 cpuregs 145 null, trap true/false | `verified` |
| C-94 | fanin/fanout defaults, `_is_control_edge`, and `include_conditional` are single-sourced from `DATA_EDGE_KINDS`/`CONTROL_EDGE_KINDS`/`CONDITIONAL_EDGE_KINDS`; real-project output byte-identical to parent (P199.8) | code/test | `test_p199_8_edge_policy.py`; picorv32/SERV probe parity | `verified` |
| C-95 | `trace evidence` recognizes `always @*` / `always @(*)` one-line and begin-block LHS assignments as assignment authority (P199.9) | code/test | `test_p199_9_at_star.py` + `test_p199_17_semantic_assignment.py` | `scoped` (non-reset always uses semantic binding; line regex remains fallback) |
| C-96 | non-reset procedural (always/initial) evidence binds to a semantic `AssignmentExpression`, emits `semantic_assignment`/`assignment_line`/`assignment_authority`, and validates the corrected line is a real LHS (P199.17) | code/test | `test_p199_17_semantic_assignment.py`; picorv32 mem_rdata_q 470 | `scoped` (reset branches, macro-expanded lines, and continuous assigns fall back to text) |
| C-97 | snapshot connection-alias evidence carries the driver `assignment_signal`, so alias LHS verification uses the driver leaf (P199.11) | code/test | `test_p199_11_snapshot_alias.py` | `scoped` (snapshot fallback; reset/multi-driver follow P199.18) |
| C-98 | hostile request/`arguments` mappings that raise during access, copy, or merge return structured `E_INVALID_REQUEST`; handlers are not invoked (P199.12) | code/test | `test_p199_4_session_contract.py` hostile tests | `verified` |
| C-99 | `snapshot save` rejects missing and empty `.sv` sources with structured `E_INVALID_REQUEST` and writes no empty snapshot (P199.14) | code/test | `test_p199_14_missing_sv.py` (3 tests) | `verified` |
| C-100 | human `snapshot list`/detail show canonical unique and raw edge counts; legacy missing raw displays unknown, not zero (P199.15) | code/test | `test_p199_15_snapshot_human_counts.py` | `verified` |
| C-102 | evidence resolver selects only data edges and binds initial/non-reset procedural assignments; condition-line authority merge is blocked (P199.18) | code/test | `test_p199_18_initial_and_driver.py`; picorv32 4→0 false condition verifies | `verified` |
| C-103 | `line_is_lhs` handles else-only, compound-condition and deep-prefix one-line assignments; declarations/strings/comments/function args are rejected (P199.19) | code/test | `test_p199_19_line_scanner.py` | `verified` |
| C-104 | full-source semantic regex/string scanner reports allowed and known debt, fails new findings, scans all src, and `check_discipline` uses it (P199.20) | code/test | `test_discipline_semantic_regex.py`; scanner 2629 findings/10 allowed/0 new | `verified` |
| C-105 | async reset identity is semantic: event-control signal must appear in a guard with matching polarity; name-only, unguarded, sync, ambiguous => unknown (P199.21) | code/test | `test_p199_21_semantic_reset.py`; picorv32/SERV reset probes | `scoped` |
| C-106 | graph `is_reset` is set only from semantic RESET edges; connection ports/architecture/dead helpers no longer infer reset by name (P199.22) | code/test | `test_p199_22_reset_flags.py`; picorv32/SERV 0 name-reset marks | `scoped` |
| C-107 | procedural evidence no longer uses reset-name heuristics; semantic candidates prefer non-literal functional assignments and reset-only evidence remains semantic (P199.23) | code/test | `test_p199_23_evidence_reset.py`; 104 targeted tests | `scoped` |
| C-108 | reset-removal graph semantics was 4; current P200.2/P200.3 bumps are 6..44 and hydration rejects manifests with other graph semantics; old sem2-43 keys are invalid (P199.24/P200.2) | code/test | `test_p194_2a_build_identity.py`; picorv32/SERV metrics in validation doc | `verified` |
| C-109 | heuristic CDC conclusion surfaces are removed; `clock_domain` remains metadata only (P199.26) | code/test | `test_audit_checks.py`; no CDC exports/API; gate | `verified` |
| C-110 | residual reset-name heuristics removed from graph effective-condition/edge priority, audit roles, SVA exclusions, and advisory risk/suggestions (P199.27) | code/test | `test_p199_27_residual_reset.py`; gate green | `verified` |
| C-111 | source_assignment/profile/FSM no longer infer reset from names; active_low is condition-only and FSM reset_state is a deterministic fallback (P199.28) | code/test | `test_p199_28_source_profile.py`; gate green | `verified` |
| C-112 | sv_query 0.3.10 is published on PyPI from tag v0.3.10 after release gate + independent review (P199.0) | release | PyPI JSON latest 0.3.10; release workflow 46413058945 success | `verified` |
| C-113 | bit claims require data edges (bus->bit/scalar/bus-bus allowed; CLOCK/RESET rejected); bit-base fallback is unknown; claim booleans strict; CLI/session consistency fallback false (P200.1) | code/test | `test_p200_01_claim_authority.py`; gate green | `verified` |
| C-114 | bit layout: unsigned constant slices and narrow zero-extension are bit-precise; overlapping slices expose both drivers; bit stats merge whole-bus conflicts; signed/unknown cases stay unknown (P200.2) | code/test | `test_p200_02_bit_layout.py`; gate green; graph semantics 44 | `scoped` |
| C-115 | packed struct whole assignments expand by semantic member offsets (not names); nested/instance/generate-local structs and chains covered; unknown destination members are not parent-lifted (P200.3/3b/3c) | code/test | `test_p200_03_struct_layout.py`; gate green; graph semantics 44 | `scoped` |
| C-116 | evidence resolves continuous/procedural syntax in the signal module and `--chain` follows data edges only, not CLOCK/RESET/control (P200.4) | code/test | `test_p200_04_evidence.py`; gate green; graph semantics 44 | `scoped` |
| C-117 | async clock/reset roles come from guard/edge semantics, not event-list position; reversed event lists keep CLOCK/RESET distinct (P200.5) | code/test | `test_p200_05_event_role.py`; gate green; graph semantics 44 | `scoped` |
| C-118 | syntax diagnostics are fatal; local quoted/macro/repeated includes resolve per file; header closure participates in cache keys (P200.6) | code/test | `test_p200_06_syntax.py`; gate green; graph semantics 44 | `scoped` |
| C-119 | filelist +define/+incdir drive sequential preprocessing (headers/ifdef/one-line); missing entries and syntax are structured fatal; define/order/header inputs are in cache keys (P200.7) | code/test | `test_p200_07_filelist_plan.py`; gate green; graph semantics 44 | `scoped` |
| C-120 | QueryService/GraphSession and CLI share scope/instances/verify semantics, `$root` normalization, and E_INVALID_REQUEST for malformed claims/scopes (P200.8) | code/test | `test_p200_08_query_service.py`; gate green | `scoped` |
| C-121 | snapshot JSON failures are structured/non-interactive; unreadable files/dirs abort save; snapshot version 1.0 is validated on load/list (P200.9) | code/test | `test_p200_09_snapshot_json.py`; gate green | `scoped` |
| C-122 | fanin/fanout ordering is canonical and cache-hit independent; UVM include content (incl. local headers) is part of the build key; cache eviction only removes svq-owned files (P200.10) | code/test | `test_p200_10_determinism_cache.py`; gate green; graph semantics 44 | `scoped` |
| C-123 | controlflow never reports CLOCK/RESET as conditional data drivers; REG-source latency counts boundaries after the source; bit-hint probes share the dataflow timeout budget (P200.11) | code/test | `test_p200_11_control_dataflow.py`; gate green | `scoped` |
| C-124 | clock role is semantic (CLOCK edges/aliases/CONNECTION), edge identity includes bit_slice/clock_domain/source_location/condition_chain, except gate covers 29 declared files, config is packaged (P200.12) | code/test | `test_p200_12_smells.py`; gate green; graph semantics 44 | `scoped` |
| C-125 | claims C-26/C-39/C-58/C-104, paths canonical wording, FILELIST contract and CI tool pins match shipped behavior/docs (P200.13) | docs/test | `test_p200_13_claims_docs.py`; `check_docs --strict`; gate green | `verified` |
| C-126 | 0.3.11 is prepared from P200.1–P200.13 fixes: version single-sourced, full gate 3584 green, wheel/twine/venv smoke pass, independent release review PASS WITH CAVEATS; not tagged/published pending CI (P200.14) | release | `docs/validation/reviews/2026-12-03_ddf92bc4.md`; gate 3584; wheel smoke | `scoped` |
| C-127 | sv_query 0.3.11 published on PyPI from tag v0.3.11 (commit 3065ab35) after CI matrix green + release workflow 46935763327 success; PyPI latest and clean-venv smoke verified (P200.15) | release | PyPI JSON 0.3.11; workflow 46935763327; `pip install sv_query==0.3.11` smoke | `verified` |
| C-128 | P201.1 real-project closure: picorv32, SERV, CVA6 MMU subset and darkriscv pass stats/drivers/paths/dataflow/verify; openofdm/neorv32 are explicitly skipped for external-corpus reasons (P201.1) | code/test | `tools/run_real_project_gate.py`; `test_p201_real_projects.py`; `docs/validation/P201_REAL_PROJECTS_2026-12-03.md` | `verified` |
| C-129 | P201.2 differential oracle: bit-slice fanin, packed-struct member offset and pipeline latency match Verilator simulation on generated fixtures (P201.2) | code/test | `tools/verilator_oracle.py`; `test_p201_2_verilator_oracle.py`; `docs/validation/P201_DIFFERENTIAL_2026-12-03.md` | `verified` |
| C-130 | P201.3 fixes: nested for/if/else/case generate struct layouts, outer-local scope, snapshot root children, precise cross-file define guard; sem35 at P201.3, current sem44 (P202.6) | code/test | `test_p201_3_semantics.py`; historical gate 3592 | `verified` |
| C-131 | P201.4 blind trials: two independent workers answered 4 real-RTL tasks from the public query surface with 8/8 exact, 0 false-confident, 8/8 reproducible evidence (pilot, not accuracy calibration) | code/test | `tools/agent/task_corpora/p201_blind_trials.json`; `tools/agent/score_blind_trials.py`; `docs/validation/P201_AGENT_TRIALS_2026-12-03.md` | `scoped` |
| C-132 | sv_query 0.3.12 published on PyPI from tag v0.3.12 (commit 209c64a3) after CI matrix green + release workflow 47098932488 success (P201.5) | release | PyPI JSON 0.3.12; workflow 47098932488; clean-venv smoke | `verified` |
| C-133 | instance output port connections resolve to the declared scope for single/nested/instance-array sites and same-name instances; instance array named like its containing generate block remains a documented residual (P202-A4) | code/test | `test_p202_connection_scope.py` (9 tests); gate 3638; graph semantics 44 | `scoped` |
| C-134 | 25 core/public tracer commands share one `PREPROCESS_OPTION`; all P202-A1 commands accept `--no-preprocess` (stats/graph/hierarchy/lookup/manifest/profile/verify/ports/scope/connections) (P202.2) | code/test | `test_p202_preprocess_option.py`; gate 3639 | `verified` |
| C-135 | connection scope resolution uses path-string declaration-scope walking (generate blocks, instance-array parents, module data/params, array-element self paths); accepted as a scoped heuristic, scanner-baselined, not a general signal-name inference (P202.1/P202.6) | code/test | `test_p202_connection_scope.py`; semantic scanner 2629/10/0 | `scoped` |
| C-136 | not_found suggestions carry same_parent/segment_gap/leaf_only ranking; --accept-unique-segment-gap accepts only a unique one-segment gap and reports segment_gap_accepted (P202.3) | code/test | `test_p202_3_suggestions.py`; historical gate 3630 | `scoped` |
| C-137 | function-like macros defined in one source/include closure were not shared with later per-file syntax trees; Ibex `ASSERT_KNOWN` reproduced and root-caused (P202.4), then fixed by P202.5 (see C-138) | code/docs | `docs/validation/P202_IBEX_MACRO_2026-12-04.md`; history | `verified` |
| C-138 | missing function-like macro definitions are shared across per-file compilation units with guarded prefixes and a `line reset preserving original evidence lines; Ibex ASSERT macros resolve (P202.5) | code/test | `test_p202_5_shared_macros.py` (8 tests); gate 3639; comments/undef/conflict/large-prefix/formatting-conflict covered; sem44; P2 caveats recorded | `verified` |
| C-139 | instance-array elements no longer append their element name twice, and the containing generate block resolves parent nets to the module; `drivers top.y` works for `sub G[2]` inside `begin : G` (P202.6) | code/test | `test_p202_connection_scope.py` (10 tests); gate 3639; graph semantics 44; P2 caveats recorded | `verified` |
| C-140 | P194.5k evidence projection closure: picorv32 trap binds assignment 1488 (not condition 1188) in both file/filelist modes; ack_arvalid keeps condition-specific lines 2798/2803; literal/port evidence stays null (P194.5k) | code/test | `test_p201_real_projects.py::test_p194_5k_picorv32_evidence_projection`; opensource suite | `scoped` |
| C-141 | sv_query 0.3.13 published from tag v0.3.13 (commit 95ba6fd1) after CI green + release workflow 47340986185 success; PyPI wheel/sdist 0.3.13 (P203) | release | PyPI JSON 0.3.13; workflow 47340986185; clean-venv smoke | `verified` |
| C-142 | public package metadata describes agent-facing SystemVerilog query + objective verification; keywords drop retired CDC/SVA/TCL terms; public URLs declared (P204.1) | config/test | `test_p204_1_metadata.py` | `scoped` |
| C-143 | Session protocol op list is generated from CommandSpec.session_op/session_exposed; Session imports generated constants without CLI imports; stats remains explicitly unsupported (P204.2) | code/test | `test_p204_2_session_ops.py`; `gen_session_ops --check`; gate 3645 | `scoped` |
| C-144 | new source iteration/process markers are blocked by a token-count ratchet; existing 498 markers are baselined and can only shrink (P204.3) | tool/test | `check_iter_markers.py`; `test_p204_3_iter_markers.py`; gate 3649 | `scoped` |
| C-145 | test-suite path-hack/private-graph debt is ratcheted at 316 sys.path and 65 _edge_data uses; new tests may not grow it; public APIs required for new tests (P204.4) | tool/test | `check_test_hygiene.py`; `test_p204_4_test_hygiene.py`; gate 3652 | `scoped` |
| C-146 | mypy configured scope is ratcheted: baseline (3 files) can grow, never shrink; unrecorded growth fails until --update-baseline records it (P204.5) | tool/test | `check_mypy_coverage.py`; `test_p204_5_mypy_ratchet.py`; gate 3655 | `scoped` |
| C-147 | concat/slice/truncate bit layout has property-based coverage: contiguous offsets, exact once coverage, mismatch => unknown, slice range preservation (P204.6) | code/test | `test_p204_6_bit_properties.py`; gate 3659 | `scoped` |
| C-148 | full-field graph/query/Stage-order fingerprint baseline (17 stages) gates graph_builder refactors; no-cache builds, golden_mini mandatory (P204.7.1) | tool/test | `check_graph_fingerprint.py`; `graph_fingerprint_baseline.json`; gate 3662 | `scoped` |
| C-149 | four former imperative tail passes are declared GraphPipeline Stages with an explicit all-prior barrier; 21-stage order preserves graph/query fingerprints (P204.7.2) | code/test | `test_p204_7_1_fingerprint.py`; `graph_fingerprint_baseline.json`; gate 3662 | `scoped` |
| C-150 | 1.0 admission criteria and pyslang v12 upgrade contract are documented as measurable ADRs; 1.0 requires contract stability, real-project/differential/external gates, no open P0/P1, and owned limitations (P204.9) | docs | `docs/architecture/v1_admission_2026-12-05.md`; `docs/architecture/pyslang_v12_upgrade_contract_2026-12-05.md` | `scoped` |
| C-151 | English agent contracts cover query semantics, capabilities, JSON envelope, 1.0 migration, and the English skill; they point to runtime capabilities instead of stale counts (P204.10) | docs/test | `test_p204_10_english_docs.py`; gate 3666 | `scoped` |
| C-152 | marking provenance passes are extracted behind GraphBuildContext; graph/stage fingerprints unchanged and pilot cost is bounded (P204.7.3) | code/test | `test_p204_7_3_marking_pass.py`; gate 3669 | `scoped` |
| C-153 | port_ternary lowering is extracted behind GraphBuildContext; branch edges/lowering unchanged and idempotent (P204.7.4 partial) | code/test | `test_p204_7_4_port_ternary.py`; gate 3671 | `scoped` |
| C-154 | interface bridge/modport passes are extracted behind GraphBuildContext; graph/order fingerprints unchanged (P204.7.4 partial) | code/test | `test_p204_7_4_interface.py`; gate 3673 | `scoped` |
| C-155 | expression-IR attachment is extracted behind GraphBuildContext with explicit instance_paths; assignment/expr IDs unchanged (P204.7.4 partial) | code/test | `test_p204_7_4_expression_ir.py`; gate 3675 | `scoped` |
| C-156 | packed struct layout and expansion passes are extracted behind GraphBuildContext with explicit member/layout state; offsets and widths unchanged (P204.7.4 partial) | code/test | `test_p204_7_4_struct_layout.py`; gate 3677 | `scoped` |
| C-157 | bit node/slice/bridge passes are extracted behind GraphBuildContext with explicit target/root; bit topology unchanged (P204.7.4 partial) | code/test | `test_p204_7_4_bit_expansion.py`; gate 3679 | `scoped` |
| C-158 | P204.7.4 domain extraction complete: seven pass modules behind GraphBuildContext; graph_builder 2712->836 lines with unchanged graph/query/21-stage fingerprints (P204.7.4) | code/test | domain regression files; `graph_fingerprint_baseline.json`; gate 3681 | `scoped` |
| C-159 | graph_builder/driver_extractor no longer advertise compatibility re-exports; three monolith files are guarded by a shrink-only line budget (P204.7.5) | code/test | `test_p204_7_5_line_budget.py`; gate 3684 | `scoped` |
| C-160 | pure bit/literal algebra is extracted from SignalTracer into query/bit_algebra.py; bit behavior preserved after fixing orphan decorators (P204.7.6 partial) | code/test | `test_p204_7_6_bit_algebra.py`; gate 3687 | `scoped` |
| C-161 | expression bit mapping lives in ExprBitMapper mixin; SignalTracer keeps public APIs and traversal/expr private names; pure bit/literal helpers are module functions (P204.7.6 partial) | code/test | existing bit-mapping tests; gate 3687 | `scoped` |
| C-162 | query/signal.py split complete: 2204->468 lines with traversal/expr/bit modules; facade and traversal/expr private names preserved, pure bit helpers are functions; fingerprints unchanged (P204.7.6) | code/test | `test_signal_no_full_graph_scan.py`; gate 3687 | `verified` |
| C-163 | docs/images was reduced by 60 unreferenced files (~6.7MB); docs/validation evidence and POC evidence remain; check_docs strict passes (P204.8) | docs | `docs/validation/P204_8_ASSETS_2026-12-06.md`; check_docs | `verified` |
| C-164 | canonical agent skill lives in package assets with a hash/version manifest; 15 host mirrors are generated and gate-checked; wheel packages SKILL/manifest/references (P205.1) | tool/test | `test_p205_1_skill_manifest.py`; `sync_agent_skill.py --check`; gate 3690 | `verified` |
| C-165 | `sv_query skill --print/--install/--check` exposes the packaged canonical skill; install is confined to the requested dir and check detects stale hashes (P205.2) | code/test | `test_p205_2_skill_command.py`; command-surface 46/40/2/32/14; gate 3694 | `verified` |
| C-166 | first-run `sv_query demo` runs a wheel-bundled fixture and asserts drivers==["demo.y"]; `sv_query doctor` checks Python/pyslang/skill hash/demo/cache (P205.3) | code/test | `test_p205_3_demo_doctor.py`; wheel contains demo.sv; gate 3697 | `verified` |
| C-167 | JSON usage failures use E_USAGE with hint/next/doc/retryable; manual and Typer usage paths converge; recovery mapping covers known operational codes (P205.4) | code/test | `test_p205_4_error_recovery.py`; gate 3700 | `verified` |
| C-168 | EN/ZH quickstarts and error runbooks cover doctor→demo→real query, usage/error recovery, unknown semantics and skill states; docs gate passes (P205.5) | docs/test | `test_p205_5_onboarding_docs.py`; gate 3703 | `verified` |
| C-169 | release preflight mechanically blocks moved review targets, existing tags, version/doc drift and optional wheel failure; freeze/one-gate/batch-P2/CI-evidence rules documented (P207.1/P207.2) | tool/test | `test_p207_1_release_preflight.py`; `release_preflight.py`; gate 3710 | `verified` |

---

## 维护规则

1. 新增能力先加 claim，再加实现；没有 claim 的能力不得对外宣传。
2. 修复 P0/P1 后，必须把 claim 从 `known-broken` 移到 `verified` 或 `scoped`，
   并给出 gate 命令。
3. 删除/降级能力时，把 claim 标 `scoped`/归档，不得静默删除。
4. 文案中的 “支持 / 保证 / 已验证 / byte-identical” 必须能对应到本表一行。

| C-67 | filelist refresh raises on unreadable closure; load_graph requires declared capabilities instead of silently rebuilding an empty graph (P197.3) | code/test | `test_p197_3_refresh_guard.py` | `verified` |
| C-68 | shift bit mapping uses the semantic shift amount, not the literal's width (`4'd2` = 2) (P197.4) | code/test | `test_p197_4_shift_semantic.py` | `verified` |
| C-69 | reset classification rejects assignments and recognizes compound reset guards; evidence matches whole identifiers, not `data`/`metadata` substrings (P197.5) | code/test | `test_p197_5_reset_evidence.py` | `verified` |
