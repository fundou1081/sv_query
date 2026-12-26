# TESTING.md — 测试指南

> 最后更新: 2026-12-24 (P217 CLOSED: full canonical 4508 passed / 0 failed / 126 deselected + static all pass; C-259 verified; P218 current)

## 📌 当前基线（**引用** [docs/INDEX.md 当前基线](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里)）

> ⚠️ **单一真相源是 INDEX.md**。下表是它的**镜像快照**，只为方便查测试命令时一眼看到数字；
> 计数漂移时以 INDEX 为准。**本文件其余部分不写死 passed/测试计数**。

| 项 | 值（引自 INDEX） | 说明 |
|---|---|---|
| 全量 (canonical) | **4845 passed / 0 failed / 126 deselected** | `sim/tests/`, `-m "not opensource"`；0 skipped / 0 unexecuted / 126 deferred；35 subtests（2026-12-26 P223 closure；full canonical pass；cache 5.29 / graph semantics 90 / snapshot 2.0；log sha 705321a4…）。**0 skipped 不代表测试健康**，见 §语义测试 |
| 回归基线 (unit + regression) | 见 INDEX | `-m "not opensource"` |
| CLI / integration | 见 INDEX | `sim/tests/cli sim/tests/integration` |

**P224 matrices**: unit `test_p224_dynamic_index.py`, `test_p224_bit_ternary.py`, `test_p224_concat_granularity.py`, `test_p224_const_ternary.py`, `test_p224_shift_fill.py`, `test_p224_scalar_bit_exact.py`, `test_p224_snapshot_params.py`; regression `test_p224_longchain_iterative.py`; deliberate re-pins P223 deferred invariants/Q04/top-params/longchain, P218 Q03/Q04 shift, P197.13 slice lanes, `test_p158_9_2_snapshot_surface.py` instance_parameters key. Static: semantic-regex scanner (5 lead-approved condition-text fingerprints, 2527/10 allowed/0 new), fingerprint 8343bebc3304, CRAP/lint, core-except 39 files, docs/plan/ledger/agent-docs. Full canonical remains the closure gate.

**Tool（Node）测试 —— 与上面的 Python 基线是两套，互不加总**：

| 项 | 值 | 说明 |
|---|---|---|
| Node tests | **73 passed / 0 failed** | `tools/agent/svq-query-tool/`（`npm test` → `node --test test/`）；2026-11-09 实测。**不计入** Python 基线 |

```bash
# 提交前全量门禁（Python）
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly

# 提交前全量门禁（Node tool，独立于 Python 基线）
cd tools/agent/svq-query-tool && npm test
```

## P224 deferred-residual matrices

P224 targets B01/B03/B04/B05/B06/B08/B21/B02-snapshot in the new
`sim/tests/unit/test_p224_*.py` + `sim/tests/regression/test_p224_longchain_iterative.py`
suites, with deliberate re-pins in P218/P197.13/P223 suites. Query-local CONST
consumers (drivers/stats/conflict/verify-claim/paths/evidence), literal-only Q04
multiplicity, B05 folded-condition metadata, whole-bus partial-shift semantics,
iterative 100/200/400 equivalence + 500/1000 exact scale, and fresh/legacy/malformed
snapshot parameter metadata are pinned. Focused gate:
`python3 -m pytest sim/tests/unit/test_p224_*.py sim/tests/regression/test_p224_longchain_iterative.py sim/tests/unit/test_p223_* sim/tests/unit/test_p200_13_claims_docs.py sim/tests/cli/test_json_contract.py -q -p no:randomly` plus reconstructed static gates.

## 门禁分层（修复迭代 vs 最终收口）

> 2026-12-15 P215.3.2d 收口约定。全量 canonical 是**冻结/收口门禁**，不是每一轮局部修复的迭代门禁。
> 修复流程、变体矩阵和 consumer inventory 见
> [REPAIR_PLAYBOOK](docs/dev/REPAIR_PLAYBOOK.md)。
> 这套分层节省重复的全量运行，**不改变** P0/P1 必须独立复审、必须复现原失败、必须验证新行为的要求。

| 阶段 | 必跑 | 不必跑 |
|---|---|---|
| 中间修复轮（单条 finding 修复） | 目标测试 + 受影响回归 + static gates（`check_semantic_regex.py`、`check_crap.py`、`check_docs.py --strict`、`./svq-plan check`、`./svq-ledger check --base process-2026-12-15.3`、`check_graph_fingerprint.py --check`、按改动面的 mypy/ruff） | 不重复跑完整 canonical |
| 中间 delta 独立复审 | 核对冻结 patch/tree hash 与 full-gate 日志 hash；独立跑目标/受影响测试和 static gates，复现原失败并验证新行为 | 不要求每轮独立重跑完整 canonical |
| 最终收口/发布前 | 对**最终冻结树**跑一次完整 `bash tools/run_gates.sh` | 跑完后不得再改代码/测试/工具；docs/claims/review artifact 收口修订按 [RELEASE_DISCIPLINE](docs/dev/RELEASE_DISCIPLINE.md) 例外处理，不重跑全量，但须 docs/static 与最终 addendum review；代码/测试/工具若修改则重新冻结并重跑 |
| 最终评审 | 最终冻结树（含 docs/claims 收口）的独立 review artifact；必要时补最终 SHA 的 addendum | 不能用中间 delta 的日志替代最终结论 |

规则：

1. 中间轮可以在 finding 之间批处理修复；只有最终收口需要完整 canonical。
2. 最终提交前，全量日志必须与最终冻结代码/测试树匹配：待提交 patch/diff 的 code/test/tool 内容与日志对应冻结树一致，日志时间晚于已纳入该冻结树的改动；允许在提交前冻结工作区运行，无需先 commit 再跑。
3. 中间 delta 复审可以引用冻结树的 full-gate 日志，但必须独立核对 hash 并跑定向/静态验证；不能只凭实现者摘要关闭 P0/P1。
4. 最终收口或发布评审必须覆盖最终冻结树；HEAD/SHA 移动后，旧日志不能直接当作最终证据。代码/测试/工具不变、仅做 review artifact/bookkeeping 收口时，按 RELEASE_DISCIPLINE 规则允许 docs-only 后续提交，不重跑全量，最终 addendum 必须覆盖该 delta。
5. 本分层不适用于“省掉复审”：P0/P1 未独立关闭、或 final SHA 未有评审结论时，不得宣称完成。

### Flow v2 gate-first（2026-12-19 采纳）

当前 agent 工作流按 [AGENT_WORKFLOW_RECORD §2.2](docs/dev/AGENT_WORKFLOW_RECORD.md)：

- design gate 通过后，scheduler 先固化该 leaf 的 required-gate 脚本与选择（design-gate
  base 到实现树的 changed tests + 受影响 EXTRA + static no-pytest gate），并写进 WIP
  prompt；implementation worker 必须先在同一最终树跑绿并给出日志路径/sha，才可请求
  WIP review。worker 自选子集不等于 scheduler 的 required selection；scheduler 复核
  （必要时重跑）日志。WIP 修复导致 source/test/tool 再改动后必须重跑。
- P0/P1 才阻断；P2 登记 owner 后批量处理。design/WIP 的 r1 + 一次 re-review 后仍
  P0/P1>0，scheduler 必须缩 scope/拆 leaf 或换设计方向，不允许继续无界加轮。
- worker timeout/停顿按 timebox 立即检查并续跑，不得留隔夜空档。
- 这些规则不取消独立复审，也不把 required targeted gate 说成 full canonical；当前
  用户授权的增量系列 full canonical 仍留到 P215.6。

## 快速启动

```bash
# 核心回归测试 (不含 opensource 外部项目)
python3 -m pytest sim/tests/ -m "not opensource" -v

# 全量测试 (含外部项目)
python3 -m pytest sim/tests/ -v

# 只跑 golden 标记 (基准对比)
python3 -m pytest sim/tests/ -m golden -v

# 只跑 unit 测试 (不依赖外部项目)
python3 -m pytest sim/tests/unit/ -v
```

## 测试标记 (pytest markers)

| Marker | 含义 | CI |
|--------|------|-----|
| `golden` | 基准对比测试 (期望值与 pyslang 输出比较) | ✅ |
| `opensource` | 依赖外部开源项目 (ventus/picorv32/darkriscv/OpenTitan) | ❌ 本地跳过 |
| `slow` | 慢速测试 (>10s) | ⚠️ |

**本地开发推荐**: `python3 -m pytest sim/tests/ -m "not opensource"`

## 语义测试 / 反事实测试 (P158 起强制)

> 背景: 2026-11-11 评审发现，bit/reciprocity 检查被整体关闭后测试仍全绿；
> SPI corpus 只有 JSON，没有 runner；`0 skipped` 只是把失败移出 canonical。

### 测试必须回答的四个问题

```text
1. true-negative: 没有错误时，检查是否不报？
2. true-positive: 构造真实错误，检查是否必报？
3. mutation: 关闭/破坏检查实现，测试是否必红？
4. oracle: expected 是否独立于实现，而不是同一实现反向生成？
```

只有第 1 条的测试 = **不完整验证**，不能作为 verify/检查器的唯一证据。

### 验证器/检查器的最低测试集

| 测试 | 要求 |
|---|---|
| true-negative | 正常输入无 violation |
| true-positive | 构造 parent 宽度错误、reciprocity 不对称等真实错误，必须有 violation |
| mutation | 关闭检查实现，测试必须失败 |
| 状态机 | `verified/partial/unknown/truncated/not_found` 各有一条 |
| legacy | 旧 snapshot 缺 MIG 必须显式 unknown |

### 确定性测试

涉及图构建 / snapshot / canonical 顺序的改动：

```bash
# 同一输入至少 3 次，比较 canonical hash / nodes / edges
python3 run_cli.py snapshot save ... --tag det1 --json
python3 run_cli.py snapshot save ... --tag det2 --json
python3 run_cli.py snapshot save ... --tag det3 --json
```

一次 fresh parse 与 snapshot 一致，不能证明 determinism。

### 真实项目 corpus

声称 real-project 的测试必须有 runner：

```text
读取固定 task JSON
→ 映射到 CLI 命令
→ 断言 expected
→ 进 canonical 或显式 real-corpus 套件
```

没有 runner 的 JSON 只是文档，不是测试。

### 指标报告

禁止只报：

```text
passed / 0 skipped
```

必须同时报：

```text
passed
failed
unknown
truncated
unexecuted
skipped-with-reason
external-not-run
```

`opensource` 套件的失败必须单独计数，不能通过 deselect/移出来变绿。

---

## 外部项目 (opensource) 管理

以下测试依赖外部开源项目源码，本地开发时自动跳过：

| 外部项目 | 本地路径 | 标记文件 |
|----------|---------|----------|
| ventus-gpgpu-verilog | `~/my_dv_proj/openrtl/ventus-gpgpu-verilog` | `test_ventus_*_validation.py` |
| picorv32 | `~/my_dv_proj/openrtl/picorv32` | `test_picorv32_validation.py` |
| darkriscv | `~/my_dv_proj/openrtl/darkriscv` | `test_dataflow_latency_open_source.py` |
| OpenTitan | `~/my_dv_proj/openrtl/opentitan` | `test_pyslang_type_extraction.py` |

**设计原则**: 测试的核心代码模式从这些项目中抽取，存储为 `sim/tests/integration/dataflow_fixtures/` 下的独立 `.sv` 文件。完整的开源项目使用场景见 `docs/validation/` 与 `docs/agent/`，不作为回归测试。

## 环境依赖

### 运行时依赖

- `/tmp/cdc_test/` — 部分 golden 测试的 fixture 文件存储位置
  - 从 `sim/tests/integration/dataflow_fixtures/` 复制
  - 文件: `sync_fifo.sv`, `two_flop_sync.sv`, `golden_mux5.sv`, `comprehensive.sv`, `edge2.sv`, `typo3.sv`, `typo4.sv`, `nested_not2.sv`

### CI 环境

- macOS runner (macos-latest)
- Python 3.11 / 3.12
- pyslang via `requirements.txt` pin (`pyslang>=11.0.0,<12.0.0`)

## 落盘位置与测试隔离 (2026-09-09 iter_239 新增)

**规则: 涉及落盘的测试必须显式指定写入位置**, 不许依赖默认值 —— 默认值一改就会写进
用户 home 或项目目录 (历史上仓库根累积过 5035 个测试快照 / 137MB)。

| 落盘 | 环境变量 | 默认位置 | 测试里怎么做 |
|---|---|---|---|
| AST / 图缓存 | `SVQ_CACHE_DIR` | `$XDG_CACHE_HOME/svq` → `~/.svq/cache` | 指到 `tmp_path` |
| 缓存淘汰 | `SVQ_CACHE_MAX_MB` / `SVQ_CACHE_MAX_ENTRIES_PER_PROJECT` / `SVQ_CACHE_MAX_AGE_DAYS` | 1024 MB / 8 / 30 天 | 需要时显式覆盖（0=不限） |
| **快照** | `SVQ_SNAPSHOT_DIR` | `<cache_dir>/snapshots` | 指到 `tmp_path` (子进程要传 `env=`) |

**只读行为证明**: `sim/tests/unit/test_cli_readonly_guarantee.py` 在临时项目目录跑一遍只读命令,
比对**目录树 sha256 指纹** (无新增/删除/修改) —— 与 `tools/check_cli_layers.py` 的 R3 静态检查互为双保险。

---

## 图快照基线 (2026-10-25 iter_280 新增, PLAN P0.1)

重构建图/查询层前，用**图快照**证明行为没变（节点 + 边 + 语义属性，不含 file/line）。

```bash
# 1) 采集基线（重构前）
python3 tools/graph_snapshot.py capture --name minimal_3module \
    --filelist sim/tests/fixtures/minimal_3module/filelist.f \
    --out sim/tests/golden/graph_baseline/minimal_3module.json

# 2) 重构后验证（差异 → 退出码 1 + 前 20 处明细）
python3 tools/graph_snapshot.py verify \
    --snapshot sim/tests/golden/graph_baseline/minimal_3module.json \
    --filelist sim/tests/fixtures/minimal_3module/filelist.f

# 3) 两份快照直接 diff
python3 tools/graph_snapshot.py diff a.json b.json [--json]
```

- 基线目录: `sim/tests/golden/graph_baseline/`（6 个 fixture: inst_demo / minimal_3module /
  minimal_arbiter / wrapper_chain / generate_forms / scheduler_minimal）
- 测试: `sim/tests/regression/test_graph_baseline.py`（含确定性 + diff 自校验）
- **不自动 bless**：基线缺失时测试失败；有意改图语义才重新 `capture` 并在迭代记录写原因

---

## 测试套件已知限制 (2026-07-29, iter_187 更新)

> 本表是 **2026-07-29 当时的状态快照**，保留作历史参照；**当前**的测试基线与已知限制
> 见 [docs/INDEX.md 当前基线](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里) 与
> [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)。
> 计数请勿从本表引用 —— 它是历史值。

| 限制 | 状态 | 处理方式 |
|------|------|---------|
| pyslang 11.0+ 不再报 MissingTimeScale | 🔴 blocked | `test_fix_timescale.py` 相关 5 tests skipped |
| ventus 开源项目测试 | 🟡 opensource | pytest marker `opensource`，本地跳过 |
| `test_ventus_all_viz_validation.py` (opensource 集内) | ✅ **0 failed (iter_188 分诊: 15 passed / 13 明确 skip)** | 原 14 failed 系四类根因: ①`--dot` 自 V100 起是 `--svg` 别名(输出 SVG)而断言基于旧 DOT 语义 → 改 `_read_dot()` 内容判定后 skip 并说明; ②trace 子命令无 `--dot`, 正确用法 `--format dot --output`; ③生成器静默+用了被禁的 `--no-strict` (已全去) → 现在记录 rc≠0 原因并上抛到 skip 原因; ④相邻发现: `visualize module` **原生崩溃 (SIGTRAP)**。见 `private iteration archive: iter_188_ventus_viz_suite_triage.md` |
| `-f/--file` 传 filelist (非设计单元) | ✅ **已修 (iter_189)** + **已立为纪律 (iter_229)** | 根因 = pyslang `Compilation.addSyntaxTree()` 对**表达式根**语法树 SIGTRAP (把 filelist 当 `--file` 传入即触发); 已在 `SVCompiler` 加守卫 → 现在报可行动的 `CompilationError` (rc=1)。**方豆判定 (2026-09-09): 这是用法不一致, 不向上游报 issue; 已写入 `AGENTS.md` 核心纪律 4 — `-f` 只接源码, filelist 一律 `--filelist`**。回归测试 `sim/tests/unit/test_compiler_non_design_unit_guard.py`; 见 `docs/KNOWN_LIMITATIONS.md` §3.1 |
| picorv32/naplespu 项目测试 | 🟡 opensource | 已有 `skipif` |
| benchmark baseline 漂移 | ✅ 已修 (iter_187) | 3 个 baseline 曾全部与当前行为不符且不可复现 → 已重生成 + `regen_baselines.py --check` (rc=2) + "活体==baseline" 守卫测试 |
| `/tmp/cdc_test/` fixture 依赖 | 🟡 runtime | conftest.py 可加 fixture setup |
| `~/.svq/cache` 不可写 (沙箱/受限 HOME) | ✅ 已修 (iter_172) | 缓存目录可用 `SVQ_CACHE_DIR` 覆盖 (显式 > env > `$XDG_CACHE_HOME/svq` > `~/.svq/cache`), 不可写自动降级内存缓存 + 告警 → **不再需要 HOME 重定向**; 下方 2026-07-29 原文保留为历史 |

### 沙箱 / 受限环境验证手段 (iter_082 定型, iter_086 补警告)

`src/sv_query/trace/core/cache/ast_cache.py` 的 `resolve_cache_dir()` (顺序: 显式 > `SVQ_CACHE_DIR` >
`$XDG_CACHE_HOME/svq` > `~/.svq/cache`) — 当运行环境的 HOME 不可写 (如沙箱), 所有走
`run_cli.py` subprocess 的测试 (human_output / tree_output / real_project_viz /
trace_include_flags 等) 会报 `Operation not permitted: ~/.svq/cache/...` 假失败,
**不是代码回归**。

**验证方法** (沙箱内跑 CLI 测试):

```bash
mkdir -p /tmp/svq_home/.svq/cache
HOME=/tmp/svq_home python3 -m pytest sim/tests/integration -q
# → integration 套件 (计数见 docs/INDEX.md 基线; 沙箱内 ~/.svq/cache 不可写会假失败)
#   1 failed = test_real_project_viz[picorv32] ELK dangling port (方豆拍板暂缓, iter_086)
```

⚠️ **HOME 重定向的 `~` 展开副作用 (iter_086 教训)**: 重定向 HOME 后, 测试里
`~/my_dv_proj/openrtl/picorv32/...` 等真实项目路径会展开到不存在的位置 → 测试被动态
`pytest.skip('not found')` 跳过 → **假绿**。iter_082 的 "0 failed" 正是因此漏掉了
real_project_viz 的 2 个真实失败。**判定时必须数清 skip 数量并与预期对比**,
或对这些测试改用绝对路径。

**判定原则**: 失败信息含 `Operation not permitted` / `~/.svq/cache` → 先按环境
限制排除, 再判断是否为真回归。可写 HOME 下全绿 = 测试正确。

## 2026-07-29 修复记录（历史快照）

> 以下为 2026-07-29 当日的历史修复记录，保留作追溯用；**不代表当前基线**。

本日共 8 个 commits，修复了 65 个测试失败中的核心问题：

### 纪律类修复 (10 failures → 3 fix + 7 skip)
- `test_evidence_assign_comb.py`: 行号漂移 6→7
- `test_localparam_driver_filter.py`: Conversion unwrap 修复 `_expr_is_compile_time`
- `test_advanced_syntax.py`: cross_module 新增 port 边界穿越 (3 drivers)
- `test_fix_timescale.py`: pyslang MissingTimeScale 不再支持 (5 skipped)
- `test_fix_report.py`: 同上 (2 skipped)

### Golden 修复 (34 failures → fix)
- `test_dataflow_else_if_comprehensive.py`: 铁律0 `2'b00`→`2'b0`
- `test_dataflow_golden.py`: fixture 文件 `/tmp/cdc_test/` 创建
- `test_dataflow_latency_open_source.py`: fixture 文件创建

### 新增功能
- `trace overview A B` (B 复合命令): `sim/tests/cli/test_trace_overview.py`
- CVA6 代码模式 fixture: `cva6_alu_pattern.sv`, `cva6_scoreboard_pattern.sv`, `cva6_frontend_pattern.sv`
- dataflow golden DOT 重新生成: `strict_uart.dot`


## Independent worker review

P0/P1 or semantic/cache/session/verification changes require a read-only review
by a separate worker before merge/release:

[CODE_REVIEW_PROTOCOL](docs/dev/CODE_REVIEW_PROTOCOL.md)

The artifact is stored under `docs/validation/reviews/`; open P0/P1 findings
block release and require rework + re-audit.
