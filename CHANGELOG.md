# 更新日志 (Changelog)

> 完整历史 changelog. README 短版只展示"为什么用 sv_query" + 5 分钟上手.
> 详细 release notes 看这里.

## 2026-12-08 (0.3.17 beta — P208 corrections, release candidate)

- P208.1 packed element-select width: scalar `[0,0]`, not legacy `(1,0)`;
  arrays keep element width; scalar whole-signal queries report bit.
- P208.2b procedural loop variables (`ForLoopStatement.loopVars`) no longer
  seed dynamic provenance; shadowed/runtime-bound loops stay conservative.
- P208.2c split `dynamic_index` (value unknown) from `dynamic_control`; GPGPU
  completion counters can be bus/control while runtime-indexed events stay
  unknown; `dynamic_control` is exposed in JSON and compact rows.
- P208.3 `E_SIGNAL_NOT_FOUND` points to `graph nodes --match`; paths/trace/
  dataflow carry concrete recovery metadata.
- P208.4 pinned GPGPU M corpus runner (`tools/gpgpum_corpus.py`) with no RTL
  bundled and no network in CI.
- Cache graph semantics 58; gate 3763 passed / 126 deferred.
- Known limits: conservative same-value gates and non-canonical boolean
  spellings; old snapshots keep historical dynamic flags.

## 2026-12-07 (0.3.16 beta — release discipline dry-run, published)

- P207.1 `tools/release_preflight.py`: clean tree, tag absence, version/docs,
  review target SHA, non-FAIL verdict, optional wheel/twine.
- P207.2 RELEASE_DISCIPLINE: freeze one SHA, one full gate at freeze and one
  after batched P2 fixes, batch P2 closure, CI must show changed files > 0.
- P207.3 uses this release as the first freeze-to-publish dry-run.
- No runtime/query/semantic change; gate 3711 passed / 126 deferred.

## 2026-12-06 (0.3.15 beta — packaged agent skill + first-run onboarding, published)

- P205.1 canonical agent skill in `_assets` + hash/version manifest; 15 generated
  host mirrors (`.agents`, `skills`) checked by the gate.
- P205.2 `sv_query skill --print/--install/--check`; command surface becomes
  48 canonical / 42 core / 32 standard / 16 direct.
- P205.3 `sv_query demo` (wheel-bundled fixture, asserts drivers==["demo.y"])
  and `sv_query doctor` (Python/pyslang/skill/demo/cache).
- P205.4 JSON usage failures use `E_USAGE` with hint/next/doc/retryable;
  recovery mapping for operational errors.
- P205.5 EN/ZH quickstarts and error runbooks.
- No graph/query semantics change; full gate 3703 passed / 0 failed / 126 deferred.

## 2026-12-06 (0.3.14 beta — P204 structural-debt closure, published)

- P204.1 package metadata aligned with agent query/verify positioning.
- P204.2 Session op list generated from the CLI registry; Session stays CLI-free.
- P204.3 iteration-marker ratchet; P204.4 test path/private-graph ratchet;
  P204.5 mypy coverage ratchet.
- P204.6 Hypothesis property tests for concat/slice/truncate bit layout.
- P204.7 graph_builder/query.signal staged decomposition:
  graph_builder 2712 -> 836 lines; query/signal 2204 -> 468 lines;
  21-stage declarative pipeline; full-field graph/query/order fingerprint.
- P204.8 removed 60 unreferenced docs images (~6.7 MB); validation evidence kept.
- P204.9 1.0 admission + pyslang v12 upgrade ADRs.
- P204.10 English query-protocol/capabilities/envelope/migration contracts.
- No semantic behavior change: graph_sha and the 21-stage order are unchanged;
  the query fingerprint baseline was intentionally refreshed after fixing the
  invalid `verify claim --no-cache` fingerprint probe (query_sha only).
- Fingerprint probe now uses a throwaway cache directory; CI cross-platform
  macOS Python 3.12 caught the former invalid-query drift.
- Full gate: 3687 passed / 0 failed / 126 deferred; graph semantics 44.

## 2026-12-04 (0.3.13 beta — P202 empirical hardening, published)

- P202.1 connection scope: nested/instance-array/same-name generate nets.
- P202.2 shared `--no-preprocess` option coverage.
- P202.3 hierarchy-aware suggestions with opt-in unique segment gap.
- P202.4/P202.5 function-like macro sharing across per-file trees.
- P202.6 instance array named like its generate block.
- P194.5k real-project evidence projection closure.
- Full gate: 3639 passed / 0 failed / 126 deferred; graph semantics 44.

## 2026-12-03 (0.3.12 beta — P201 empirical hardening, published)

- P201.1 real-project closure (picorv32/SERV/CVA6 MMU subset/darkriscv).
- P201.2 Verilator differential oracle (bit/struct/latency).
- P201.3 nested generate layouts, snapshot children, define guard; sem35.
- P201.4 blind agent trials (8/8 exact, 0 false-confident).
- Full gate: 3592 passed / 0 failed / 125 deferred; graph semantics 35.

## 2026-12-03 (0.3.11 beta — P200 audit fixes, published)

- P200.1–P200.13: bit/struct layouts, evidence, event roles, syntax,
  filelist/preprocess, session parity, snapshot safety, determinism/cache,
  control/dataflow, P2 hardening, claims/docs/CI.
- Graph semantics 33; full gate 3584 passed.

## 2026-11-30 (0.3.10 beta — semantic reset / CDC removal)

- P199.21–24: async reset identity from semantic event+guard polarity;
  `is_reset` only from semantic RESET edges; evidence no longer uses reset
  names; graph cache semantics 3 → 4.
- P199.20: full-src semantic regex/string scanner reports allowlisted and known
  hits; new unreviewed findings fail.
- P199.26: removed heuristic CDC conclusion surfaces (`audit` cdc section,
  `ClockDomainTracer`, `trace_clock_domain`, `check_cdc_violations`, dead
  formatter). `clock_domain` edge metadata remains for profile/dataflow.
- P199.28: retired remaining source_assignment/profile/FSM reset-name helpers;
  FSM reset_state falls back to minimum state, profile active_low is condition-only.
- No reset-name guessing: sync/unguarded resets are unknown; profile resets may
  be empty (KNOWN_LIMITATIONS §3.32).

## 2026-11-28 (0.3.9 beta — P194.5 provenance/cache/evidence)

- P194.5.10a/10: semantic assignment provenance on DRIVER edges; `drivers
  --evidence` and `trace evidence` bind assignment lines (picorv32 trap 1488,
  cpuregs active branch 1344).
- P194.5.11: bounded evidence payload (snippet 1600, source 4000, chain 8)
  with explicit truncation flags; picorv32 trap 453 KB → 17 KB without losing
  `is_verified`.
- P194.5.12: `ports` includes output-reg ports via is_port/direction fallback;
  SERV csr 28 = connections 28.
- P194.5.13: connection-edge evidence follows the source port driver, including
  snapshot mode.
- P194.5.15/16: graph cache semantics 3 invalidates old keys; net-decl
  initializers carry assignment provenance.
- P194.5.17–19: nested bit-selects anchored under elaborated instance paths;
  inactive generate branches skipped via semantic `isUninstantiated` +
  `VisitAction.Skip`; active OOB RangeSelect still reported.
- P194.5l: `session --serve` exposes `capabilities`.
- Canonical 3406 passed / 0 failed / 123 deferred.

## 2026-11-27 (0.3.8 beta — real-project P1 fixes)

- P194.5j: JSON/`--quiet` now suppresses logger stderr; SERV
  `stats --filelist --json` 24 KB warning flood → 0 B.
- Generate-scoped parameterized instances use elaborated port directions and
  widths (`serv_csr.o_q` output, not fallback input; 8-bit override correct).
- `trace evidence` binds the driver assignment line instead of a condition
  line, searches nested module definitions, and ignores string literals.
  picorv32 `trap` → line 1488, `instr_trap` → line 679, SERV `mcause` →
  `serv_csr.v:92`; no false `is_verified` from `"trap"` debug text.
- Canonical 3389 passed / 0 failed / 123 deferred.

## 2026-11-27 (0.3.7 beta — P194/P197/P198 correctness + docs)

- P198: typed expression IR concat bit mapping, declared-direction ranges,
  part-select bit authority; 3306→3386 canonical growth.
- P197: verify/cache/session/evidence semantics from the 2026-11-23 audit,
  scoped mypy gate, generated result-key schema, unpacked-array precision.
- P194.5f–h: mixed controlflow `partial`, structured `E_SIGNAL_NOT_FOUND`
  paths failures, P194.5d acceptance charter and onboarding quickstart.
- P194.6: scoped mypy + generated result schema gate.
- P194.7: 5-minute quickstart; README slimmed.
- Canonical 3386 passed / 0 failed / 123 deferred.

## 2026-11-23 (0.3.6 beta — P196 snapshot/session correctness)

- P196.1: legacy snapshot without MIG raises `SnapshotCapabilityError`; MIG
  queries never rebuild from empty sources or empty the graph.
- P196.2: all stdio parse/startup/refresh errors use the structured Session
  failure envelope; `op` is omitted only when the request is unparseable.
- P196.3: file-mode `GraphSession.refresh()` re-reads disk content and increments
  generation; missing files fail explicitly.
- P196.4: packed-struct scalar members and declared/default extraction fallbacks
  use canonical `(0,0)` / width 1.
- P196.5: claims/docs/test reconciliation; C-39 gate covers 11 files.
- Canonical 3203 passed / 0 failed / 123 deferred.

## 2026-11-22 (0.3.5 beta — P195 review hardening)

- P195.1: cache key hashes resolved filelist closure, `+define+`, `+incdir+`
  headers; missing/unreadable closure is an explicit miss.
- P195.2: `graph` vs `graph+mig` capabilities enforced; graph-only cache no longer
  satisfies trace/GraphSession MIG queries.
- P195.3: scalar widths normalized to `(0,0)`/width 1; `[1:0]` remains width 2.
- P195.4: release workflow blocks publish on tests + tag/version consistency.
- P195.5: session ops/envelope/unsupported published in `capabilities.json_contract`.
- P195.6: GraphSession context/close lifecycle; stdio BrokenPipe cleanup.
- P195.7: BuildIdentity version single-sourced from `PACKAGE_VERSION`.
- P195.8: `--version`, discoverable `--quiet`, cache/error-code user docs.
- P195.9: dead cache stubs removed; except gate covers 10 core/library files.
- Canonical 3188 passed / 0 failed / 123 deferred.

## 2026-11-22 (0.3.4 beta — cache correctness + local graph session)

- P194.1: remove CLI entry sys.path bootstrap, author pyslang/UVM paths,
  duplicate imports; explicit `SVQ_PYSLANG_BINDINGS` / `SVQ_UVM_SRC`.
- P194.2a: single `BuildIdentity` graph-cache key (preprocess/timescale/top/
  target/versions/semantics); payload capability manifest; cache schema 3.0;
  missing manifest/capability is a miss.
- P194.2b: `graph nodes/edges/subgraph` use graph cache with `--no-cache` and
  `params.cache` hit/miss/disabled; verilog-axi 47.22s cold -> 0.85s warm.
- P194.2c1: `GraphSession` + hidden stdio `session --serve` graph-only server;
  snapshot hydration for graph+MIG.
- Canonical 3159 passed / 0 failed / 123 deferred.

## 2026-11-21 (0.3.3 beta — CLI namespace + external trial readiness)

- CLI moved from top-level `cli` to `sv_query.cli`; console entry
  `sv_query.cli._entry:main`; wheels install only `sv_query`.
- Core query paths audited for silent wide-except; new `check_core_except` gate.
- Public tree cleaned: private development assets/history moved to
  `sv_query_private`; absolute test symlink removed; privacy + repo hygiene gates.
- Architecture page refreshed (no expired snapshot banner).
- English USER_GUIDE / KNOWN_LIMITATIONS added.
- Miss-report workflow, privacy/no-telemetry statement, and beta contract page.
- Canonical 3148 passed / 0 failed / 123 deferred.

## 2026-11-20 (0.3.2 beta — MissingTimeScale diagnostic fix)

- `diagnose timescale` now disables timescale injection for its own compile path;
  a mixed design (some files with `timescale, some without) is reported correctly.
- Other analysis paths keep the default injection behavior.
- Add 3 regressions: mixed design, all-present, default stats unchanged.
- Canonical 3133 passed / 0 failed.

## 2026-11-20 (0.3.1 beta — PyPI metadata fix)

- 修复 0.3.0 PyPI 页面仍显示“尚未上传/从 Git 安装”的构建时 README；
- README 恢复 PyPI badge 与 `pip install sv_query`；
- 版本同步到 0.3.1；代码与 canonical 不变（3130 passed / 0 failed）。

## 2026-11-19 (0.3.0 beta release preparation)

- Release engineering: remove root npm artifacts, move typer/click/rich to compatible ranges.
- CI matrix now Ubuntu + macOS, Python 3.11/3.12.
- Add trusted-publishing release workflow, RELEASE checklist, issue/PR templates.
- README: pip install, CI/PyPI badges, English summary, Beta/known-limitations links.
- Canonical 3130 passed / 0 failed（发布准备后基线；含 P191 bit-select hints）。

## 2026-11-09 (freeze v0.3.0-agent-query)

- 冻结 constrained `svq_query` + snapshot edge evidence + verify claim + canonical path + unknown/abstain contract。
- 基线：Python 2571 passed / 0 failed；Node tool 73 passed。
- OpenTitan UART 连续 10/10；I2C 6/6；P125 DV intake 6/6；P127 schema 修正后 4/4。
- 详细边界与冻结规则：[docs/validation/FREEZE_V0_3_0_AGENT_QUERY_2026-11-09.md](docs/validation/FREEZE_V0_3_0_AGENT_QUERY_2026-11-09.md)

## 2026-09-02 (测试资产扩充 + 缺陷修复: truth 32→130, 全层全绿)

### Truth 层扩充 T1-T12 (iter_088~100)
- 12 个新 truth 文件 + 5 fixture (golden_dataflow_32~36): assign 链 / clock-reset /
  case 分支 / 位选 / concat / function-task / parameter 过滤 / alias / class /
  generate-if-case / SVG 布局 / 查询精确驱动集 — 集合相等断言 (多节点/边=偏离)
- truth 层 32 → 112 测试, 补齐"完整支持"语法无 1:1 锁定的缺口

### 缺陷 A-F 修复 (iter_101~104, truth 层顺带发现)
- A: assign 边 expression 提取损坏 → get_source_text 按 sourceRange **字节**切片
  (pyslang offset 是 UTF-8 字节)
- B: net-decl 显式位宽忽略 → declaredType.type.getBitVectorRange() + _ensure_net_node
- C: LHS 拼接笛卡尔积 → zip 位置对齐
- D: ternary 分支 localparam 无常量边 → _resolve_const_value (lookupName→sym.value)
- E: 动态 part-select 宽度假数据 → '?' 占位 width=None (未知)
- F: generate-if 单块内 always 不提取 → get_generate_always_blocks + GenerateBlock 分支
- 无 init net 宽度残留意 (iter_105) + EXTRACTION_COVERAGE 同步

### picorv32 ELK dangling port 修复 (iter_106)
- elk_bridge: 短名 fallback 已-emit 优先 (_resolve_emitted_port_id) + 最终兜底补发
- integration **419 passed + 0 failed 历史首次全绿**

### #23/#24 generate-if/case 单块 wire (iter_107~108)
- get_generate_net_declarations + GenerateBlock 分支 (镜像 F)
- 遍历去重: _iter_generate_children 共享 helper (~44 行)

### 顺带修复
- models.py to_dict/from_dict 支持 width=None 往返 (cache 序列化根因, iter_087)
- test_known_limitations / subfunction golden ×4 更新 (锁定旧 bug 的测试)

### 全量基线 (2026-09-02)
- 329 文件 / 3148 测试收集; unit+cli+integration+truth = **2843 passed + 0 failed**
  (usage 层 ventus 14 failed 为外部项目依赖, pre-existing)
- truth 层 17 文件 130 测试

## 2026-08-26 (V100: --dot → --svg flag 重命名 + 文档同步修正)

### V100: --dot flag → --svg (canonical) (commit `7701a4e`)
- `visualize.py` 主 flag `--dot` 改名为 `--svg` (更直观, 实际输出 SVG)
- `--dot` 保留为 deprecated alias (`-d` 也保留)
- 文档同步: README/ARCHITECTURE/PRIMARY_FEATURES/VIZ_COMMANDS/ARCH_VISUALIZATION 全部更新

### V99: Plan B Step G CLOSED (commit `52bedd1`)
- picorv32_wb cross-module port fix
- V15 cross-instance port shapes emit 修正
- 7h 后 (commit `7701a4e` 之前) 重新验证, 全部 7 sub-targets PASS

### V98: case_item 颜色修复 + 区分 ternary vs case (commit `c92db0d`)
- `_is_ternary_dst` per-dst 检测 + `_branch_edge_kind` 内部逻辑
- 32/32 regression PASS, case_demo 8 blue + fsm_demo 16 blue + ternary_scope 7 green + 2 red

### V97: BRANCH_FALSE 边 emit (commit `f459e4f`)
- 用户要求: "branch false 也应该画出来, 和 branch true 一样的处理方式"
- elk_bridge.py 加 _branch_edge_kind 判断 (default / ! 前缀 / else)
- viz_engine.py 修复 `if False else ` 调试残留 + 3 色 stroke 映射 (branch_true 绿 / branch_false 红 / case_item 蓝)


## 2026-07-19/20/21 (V6: 教学型可视化 + 源码溯源)

### V6.0: `visualize teach` 子命令 (commit `8c099f2`)
- 4 个 use case A/B/C/D 全实现:
  - A: 速懂陌生模块 (HTML 概览页 — ports + FSM + pipeline + coverage)
  - B: 查 1 条信号路径 (--focus SIGNAL + --depth N)
  - C: 看控制关系 (--focus + --show-drives)
  - D: 看覆盖缺口 (--show-coverage)

### V6.1: 4 bug 修复 (commit `0c67f97`)
- golden self-eval 发现 4 个问题, 修复 3 个 (coverage counter / width display / show-drives 语义)
- VIZ_UNDERSTANDING_CRITERIA.md 评分卡片: 评分 5/10 → 7/10

### V6.2 + V6.2.1: `--show-source` 源码溯源 (commits `1afbb9e`, `7904e8f`, `b85509c`, `ccb5969`)

**问题**: 用户问"这条信号在哪里定义的?" 传统 viz 不告诉源码在哪.

**V6.2 (1afbb9e)**: 给 `teach` 加 `--show-source`
  - 每个节点 label 加上 `<file>:<line>` 后缀
  - DOT 输出带 `tooltip=` + `URL=file.sv#line` 属性 (浏览器可点击跳转)
  - 限制: 只对 port 节点生效, 内部 SIGNAL 节点 file/line 多为空

**V6.2.1 (7904e8f)**: 在 `UnifiedTracer.build_graph()` 末尾加 `_backfill_source_locations()` pass
  - 遍历 `module.body` 中所有 PortSymbol / NetSymbol / VariableSymbol
  - 通过 `semantic_adapter.get_source_location(sym)` 拿真实 file/line (走 syntax.sourceRange + SourceManager)
  - 在 graph 节点上 fill-in file/line
  - **结果 (ventus Scheduler.v)**:
    - V6.2: 72/283 (25%) 节点有 location
    - V6.2.1: 278/283 (98%) 节点有 location (5 个剩余是 `4'b1` 这样的 CONST literals, 本就没源)
  - **结果 (darkriscv)**: 26/172 (15%) → 142/172 (82%)

**V6.2.1 (b85509c + ccb5969)**: `--show-source` 扩展到 `graph` 和 `dataflow` viz
  - `cli/_viz_common.py`: 新增 `SHOW_SOURCE_OPTION` + `format_source_annotation()` + `render_source_tooltip_and_url()`
  - `signal_graph_viewer.py` + `dataflow_viz.py`: 接受 `show_source` 参数, 在 label 后缀 + tooltip + URL 三个地方都启用

**现在所有 3 个常用 viz 命令 (teach/graph/dataflow) 都能**:
  - DOT label 显示 `name\nkind\nfile:line`
  - DOT tooltip 显示完整 `file:line`
  - DOT URL 让浏览器跳转到 `code -g file:line` 编辑器位置
  - 浏览器 SVG viewer 直接点击节点跳源码

**测试**: 5 backfill tests + 4 teach source tests + 3 graph source tests = 12 个新 tests 全过

### V6.3: `teach` 边加 guard condition label (commit `2c3183b`)

**问题**: `--focus y --upstream` 画出的图能看 MUX 结构, 但**看不出哪条路是 if/case 的哪一支**. 用户问"if 里面没有条件信息".

**解决**: `_render_teach_dot` 在每条 `DRIVER` 边自动带 `label=...`:
  - `if (sel) y <= a; else y <= b;` → `a → y [label="sel"]`, `b → y [label="!sel"]`
  - `case(op) 2'd0: y<=d0; ...` → `d0 → y [label="op == 2'd0"]`, `d3 → y [label="op == default"]`
  - `assign y = sel ? a : b;` → `a → y [label="sel"]`, `b → y [label="!(sel)"]`

**实现细节**:
  - 优先用 raw `edge.condition` (含 `op == X` 完整形式), 兜底用 `effective_condition`
  - 只在 `EdgeKind.DRIVER` 输出 label (CLOCK/ENABLE/RESET 的 condition 是 always-块守卫, 跳过)

**测试**: 4 个新 tests (if_demo_then/case_demo_each/ternary_demo_inverted/clock_no_label) 全过

### V6.3+1: 画图命令综合文档 (commit `cd8d032`)

**新增**: `docs/VIZ_COMMANDS.md` (483 行, ~12 KB)

**内容**:
  - 全部 7 个 `visualize.*` 子命令 + `arch show` + 4 个 `* analyze` + `design show --graph`
  - 每个命令: 一句话功能 + 什么时候用 + 真实示例 (golden_mini fixtures) + 输出特点 + 额外选项
  - 实战选择指南 (10 种场景 → 推荐命令表)
  - 所有示例都已在 commit `2c3183b` 上验证可跑

**作用**: 让"我要画 X, 用哪个命令" 一查就到. 老 `docs/VISUALIZATION.md` 标记为 V5 era (只覆盖 visualize graph), 已加 deprecation 指针.

## 2026-07-17/18 (Phase B Refactor)

### visualize 命令重构 (Phase B 2026-07-17)

- **Phase 1A** (commit `e759e87`): 提取共享 viz CLI plumbing
  - 新建 `src/sv_query/cli/_viz_common.py`:
    - `FILE_OPTION`, `FILELIST_OPTION`, `INCLUDE_OPTION`, `STRICT_OPTION` —共享 typer option 常量 (单点修改, 5 子命令同步生效)
    - `build_viz_tracer(file, filelist, include, strict, ...)` —统一 tracer build + 错误处理 (替换 5 份重复 ~12 行 try/except)
    - `get_viz_sources(tracer, file, filelist)` —统一 SVA/Covergroup 提取器取源码逻辑
  - 5 viz 子命令 (`graph`/`dataflow`/`pipeline`/`chain`/`module`) 都改为共享 imports.

- **Phase 2** (commit `9b89240`): 4 个 DOT helper 移到 analyzer
  - 从 `cli/commands/visualize.py` 移到 `src/trace/core/graph/analyzer/_dot_common.py`:
    - `escape_dot_label(s)` — DOT label 特殊字符转义
    - `format_node_label_chain(node_id, top)` — chain 模式多行 label
    - `sanitize_dot_id_inner(s)` — chain 模式 sanitizer
    - `render_with_engine(dot_text, output_path, engine='dot', fmt='png')` — graphviz engine 调用封装

- **代码减少**: `visualize.py` 1750 → 1682 LOC (**-68 LOC, -3.9%**).
  - 5 viz 子命令间重复 boilerplate 从 ~85 行降到 ~0 行.
- **测试**: 80/80 active viz tests 通过. 2 个 pre-existing golden diff 失败与本次 refactor 无关.

### Pipeline visualization 加强 (V4 2026-07-17)

- **Commit `b793a62`**: 每个 fold group 现在是 `subgraph cluster_stage_X_Y` (蓝色虚线 + 浅蓝填充)
  - 修复 user feedback: "看起来还是不够清楚"
  - `openofdm_tx`: 10 cluster 替代原本散落的 28 个 REG 节点
- **跨 stage DRIVER 边**: 一条粗蓝色 `#226699` 箭头连接相邻 cluster, 标签 `flow_S0_to_S1` 等
- **state_reg → stage 关系边**: 橙色虚线带 `affects SN` 标签显示 state machine 影响哪个 stage
- **检测的能力**: openofdm 2 个 state regs → affects S5/S6/S9; scheduler 1 个 → affects S2

### Pipeline defaults 调整 (`a6a50dc`)

- `max_regs_per_fold`: 1 → **3** (每个 fold 现在显示 3 个 REG 节点)
- `target_folds`: 5 → **10** (fold_every 从 18 变为 10, 更细粒度折叠)
- `max_control_nodes` 默认: 8 → **12** (更多 AXI 控制信号可见)
- 新增 `cluster_state_regs`: 橙色 `#cc8844` 节点簇, 显示 state machine registers (FSM context 首个可见)

### CONDITION edges 可视化 (`a22c641`)

- 修复 user feedback: 条件信号 (if/case/ternary 的条件) 之前用 dim 虚线, 看不清
- 改为橙色 (`#ff9900`) 节点 + 橙色虚边带 `COND` label
- 实测 4 个开源项目: ventus 13 条 COND 边, openofdm 2 条, opentitan 2 条, darkriscv 2 条

## 2026-07-02

### 安装流程修复

- 修复 `pip install -e .` 报 `tool.setuptools must not contain {'package_dir'} properties` 错误
- 用 `[tool.setuptools.packages.find]` 替代手写 `packages + package_dir`
- 加 `src/__init__.py` + `src/sv_query/cli/_entry.py` 让 `sv_query` console script 工作
- 修复 `import trace` 跟 Python stdlib `trace` 冲突 (用 sys.path.insert 绕开)
- README 安装步骤 3 段式 (最简/完整/graphviz)

## 2026-06

### arch 命令 (2026-06-25)

- `arch` 一键生成项目架构图: 模块层级 + 跨模块端口连线
- 5 种输出格式: `summary`/`dot`/`mermaid`/`html`/`svg`
- v2 features: `--cluster-by-type`, `--max-nodes`, `--with-ports`
- 5 个开源项目实测: CoralNPU 28 inst / CVA6 31 ports / Vortex / SERV / darkriscv

### Coverage gap 检测 (2026-06-23)

- `coverage gap` 自动检测 covergroup ↔ constraint 一致性缺口
- 支持 `--class` 过滤、`--json` 输出、`--fail-on-gap` CI 集成
- 修 CovergroupAnalyzer cross.items NAME vs SIGNAL 错位 bug

### 协议检测 (Phase A)

- `protocol detect` 自动识别 AXI4 / TL-UL / AHB / APB / Wishbone / Stream
- 4 项置信度融合 (name + structural + pattern + handshake)
- `--protocol TL-UL` 单协议模式避免多协议竞争误识别

### Dataflow / Pipeline 可视化

- `visualize dataflow` 自动分类 clock/reset/control/data
- `visualize pipeline` 自动检测 pipeline registers, 按 stage 分组
- 7 stages for uart 子项目

### fix 修复子系统

- `fix timescale` 自动补 `` `timescale ``
- `fix report` 按错误类别分组
- `fix imports` 找 UndeclaredIdentifier 来源
- `fix widths` 用 pyslang.clog2 解析 typedef 真实位宽

### SV Preprocessor

- 跨文件 `\`MACRO` 展开, 解决 NaplesPU 12 个 TooFewArguments
- NaplesPU 完整跑通 (125 文件, strict pass with stubs)
- 配套 [docs/NAPLESPU_HOWTO.md](docs/NAPLESPU_HOWTO.md)

### OpenTitan TL-UL 适配

- TileLink Uncached Lightweight 协议检测
- TOP_PKG stub + filelist 排序方案
- 配套 [docs/OPENTITAN_HOWTO.md](docs/OPENTITAN_HOWTO.md)

### 多文件 filelist 支持

- Verilator 风格: `+incdir+`, `-F`, `${VAR}` 完整支持
- CVA6 工业级 RISC-V CPU 解析 (macro_decoder 等模块)
- CLI 新选项: `--include`, `--filelist` 处理大型项目

### 4 维能力闭环 (L1-L4, 2026-06-13 ~ 2026-06-15)

7 PR 阶段 (Commits `0ddd63d` ~ `bba4491`):

- **L1** (PR1): `visualize module` 抽取 target module 的 sub-instance hierarchy
- **L2** (PR2): 跨模块 trace, wrapper port passthrough + port_to_internal 映射
- **L3** (PR3): `SignalTracer` 复用 `ModuleInstanceGraph` (MIG) fallback
- **L4** (PR4): `visualize module` 加 cluster + instance-to-instance 边
- **端到端 benchmark** (PR5): `tools/benchmark/run_benchmark.py`
- **CI 集成** (PR6): `.github/workflows/benchmark.yml` + regression check
- **picorv32 第二个项目** (PR7): `--files` 单文件模式 + baselines

### Coverage Generator 工具 (Phase 1+2)

- `tools/coverage_gen_demo.py` 自动从 RTL 信号生成 SystemVerilog covergroup
- 6/7 Phase 2 任务完成: CLI 集成, 跨 module signal, typed package, nested packed struct
- **Coverage Gen CI** (Phase 2 #7): `.github/workflows/coverage-gen.yml` 4 job 专门验证
- **SV 编译验证** (Phase 3 #C): `tools/coverage_gen_sv_compile.py` 用 pyslang 实际编译, 修 2 个真 bug (bins 关键字 + wrapper clk/rst 命名)

### pyslang 10 + 11 双版本完整支持 (2026-06-04)

- 1501/1501 全过在 pyslang 10.0.0 和 11.0.0
- v11 拆了 submodule + 改了 4 个语义点
- 详见 [docs/PYSLANG_V11.md](docs/PYSLANG_V11.md)

### Evidence 召回扩展 (2026-06-04)

- cdc / verify / risk / dataflow / controlflow 都支持 `--evidence` flag
- JSON 返回完整 evidence 字段含 credibility_score
- 详见 [docs/EVIDENCE_FEATURE.md](docs/EVIDENCE_FEATURE.md)

## 早期版本

完整历史看本文件下方更新日志
