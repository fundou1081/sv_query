# AGENTS.md — sv_query contributor / agent entry

> **开发位置**: 本仓库 `fundou1081/sv_query`（public）是**唯一开发主线**。
> 私有仓库 `fundou1081/sv_query_private` 只保存旧历史/开发资产，是**冻结归档，只读**；
> 不要在那里继续开发产品代码。详见 [REPOSITORY_LAYOUT](docs/dev/REPOSITORY_LAYOUT.md)。

> **产品方向**: [Agent RTL 查询 + 客观校验层](docs/architecture/product_direction_2026-10-31.md)。
> 本文件只做入口、路由和硬边界；细节用链接渐进披露。

> **Agent 查询入口**: CLI + [`capabilities --json`](docs/agent/CAPABILITIES_GENERATED.md)；
> 查询协议见 [`.agents/skills/query-protocol/SKILL.md`](.agents/skills/query-protocol/SKILL.md)。

## 0. 架构鸟瞰

```text
RTL/filelist/snapshot
  -> pyslang v11 semantic AST          (src/sv_query/trace/core)
  -> SignalGraph / ModuleInstanceGraph (graph, verification, queries)
  -> CLI/JSON or Python Session        (src/sv_query/cli, src/sv_query/session.py)
```

- Python 3.11+ / pyslang v11 / NetworkX / Typer / Rich。
- `src/sv_query/`: 查询引擎、图模型、编译、语义适配、cache/snapshot。
- `src/sv_query/cli/`: agent 查询面、JSON envelopes、分层 registry、capabilities。
- `sim/tests/`: canonical 测试与 fixture；`docs/`: 契约、限制、验证报告。
- `tools/`: 门禁、扫描器、生成器。

## 1. 真理源层级

1. [产品方向](docs/architecture/product_direction_2026-10-31.md)
2. [PLAN.md](PLAN.md) — 唯一计划源
3. [SEMANTIC_CONTRACTS](docs/dev/SEMANTIC_CONTRACTS.md)
4. [CLAIMS](docs/dev/CLAIMS.md)
5. [docs/INDEX.md](docs/INDEX.md)
6. [TESTING.md](TESTING.md) / [KNOWN_LIMITATIONS](docs/KNOWN_LIMITATIONS.md)
7. [CURRENT_TODO.md](CURRENT_TODO.md)

## 2. 修改前阅读

| 要改的东西 | 先读 |
|---|---|
| Python 实现 | [CODING_STYLE](docs/dev/CODING_STYLE.md) |
| 语义/路径/证据 | [SEMANTIC_CONTRACTS](docs/dev/SEMANTIC_CONTRACTS.md) |
| 大规模语义修复 | [REPAIR_PLAYBOOK](docs/dev/REPAIR_PLAYBOOK.md)（矩阵先行 / consumer inventory / 批量复审） |
| 测试 | [TESTING.md](TESTING.md) |
| 命令面 | [COMMAND_SURFACE_RATCHET](docs/dev/COMMAND_SURFACE_RATCHET.md) |
| bit-select hints | [BIT_SELECT_HINTS](docs/dev/BIT_SELECT_HINTS.md) |
| 用户查询 | [USER_GUIDE](docs/USER_GUIDE.md) / [query-protocol](.agents/skills/query-protocol/SKILL.md) |
| 新项目流程组件参考 | [docs/process_components/README.md](docs/process_components/README.md) |
| 重试/停止/流程反思 | [iteration skill](.agents/skills/iteration/SKILL.md) |

## 3. 铁律

1. 禁 `--no-strict`；失败先诊断根因。
2. 禁 silent fallback；失败必须显式：异常/sentinel/结构化错误。
3. 禁 `except ...: pass`。
4. filelist 一律 `--filelist`，禁止 `-f/--file` 传 filelist。
5. 失败归因顺序：fixture → 功能代码 → filelist → 环境 → 工具自身。
6. 不改用户 RTL/工程文件；写能力只进 `tools/` 且默认关闭。
7. `core` 只读 + JSON + 稳定 schema。
8. 同一语义只允许一份实现。
9. 降级必须显式；实验能力进 `exp/`。
10. 缺陷登记写“什么输入 → 什么错误输出”。
11. 语义提取走 pyslang semantic AST；仅 UVM 宏允许源码 regex。禁止以信号名/字符串启发式推断 reset/clock/CDC/类型等 RTL 语义。
12. 项目适配放 `examples/project_adaptations/`。
13. CLOCK/RESET 不是数据边；sample/truncated 不得写成 verified。
14. **审核独立性**: P0/P1 或语义/cache/session/verification 改动必须由**独立 worker 只读审查**
    （[CODE_REVIEW_PROTOCOL](docs/dev/CODE_REVIEW_PROTOCOL.md)）；implementer 自审无效。
    审查发现 P0/P1 必须重改并由独立 worker 复审；未关闭不得合并/发布。审查产物存
    `docs/validation/reviews/`，原文不得改写。
15. **字符串启发式禁止默认放行**: 任何字符串/regex 语义判断（含历史遗留和“已许可”例外）
    都必须被扫描并上报；allowlist 只能标注风险，不得静默跳过。是否接受由用户最终判断，
    新增例外必须在 PLAN/CLAIMS 明确登记。
16. **根因修复，禁止补丁式修复**: 同类语义错误若在多个消费路径存在，必须收敛到唯一共享
    resolver；禁止在调用点追加 prefix/suffix、只给单个 extractor 传 ctx、复制一份 scope 逻辑，
    也禁止用刷新 golden / 加 skip 掩盖。例外必须由用户书面批准并登记 PLAN/CLAIMS。
    P0/P1 修复记录必须写“输入 → 错误输出 → 共同机制 → 为什么这类错误消失”，并由独立 worker
    审查。详见 [SEMANTIC_SCOPE_RESOLVER](docs/dev/SEMANTIC_SCOPE_RESOLVER.md)。

### 发布纪律 (P207)

发布必须冻结 SHA、review 目标等于 HEAD、P2 批量修、全量 gate 只在冻结/收口跑；
tag 前必须通过 `tools/release_preflight.py --tag <tag> --review <artifact> --build`。
详见 [RELEASE_DISCIPLINE](docs/dev/RELEASE_DISCIPLINE.md)。

## 4. 工作流程

> 多 agent 的现行分工与协作流程（独立、非规范性记录，复盘/优化依据）：
> [AGENT_WORKFLOW_RECORD](docs/dev/AGENT_WORKFLOW_RECORD.md)。
>
> **Flow v2（2026-12-19 采纳）**: gate-first（scheduler 固化的 required-gate 在
> 请求 WIP review 前必须绿）；design/WIP 仅 P0/P1 阻断，P2 登记 owner；同一
> leaf 两轮独立 review 仍 P0/P1 则缩 scope/拆 leaf/换设计，不得无限加轮；
> worker timeout 立即检查续跑。细则与边界见 AGENT_WORKFLOW_RECORD §2.2、
> CODE_REVIEW_PROTOCOL §3.2.1、TESTING.md「Flow v2 gate-first」。

0. 任何变更先走 [dev loop](docs/dev/dev_loop.md)，并选择 profile：issue_fix /
   new_feature / arch_update；先定 profile，再按对应门禁执行。多变量语义修复
   还必须先按 [REPAIR_PLAYBOOK](docs/dev/REPAIR_PLAYBOOK.md) 写变体矩阵和
   consumer inventory。
1. 更新 `PLAN.md`：当前阶段每个计划项写 `(目的: ...)`；当前项/活跃叶子写
   `[前置: 无]` 或 `[前置: P...]`，并在 `current item` 下写“当前主任务”块
   （前置/选择理由/目的/本步只做/完成判据/禁止/下一步）；发现矛盾先按
   [PLANNING_DISCIPLINE](docs/dev/PLANNING_DISCIPLINE.md) 做历史调整；更新后
   重新扫描全部未完成叶子，判断是否需要新增前置条件，并写回 `[前置:]`；
   计划更新用 `./svq-plan begin-update` → 复核 → `stamp --all` → `check`，不得手改复核号；
2. 做窄的可观察改动；
3. 补测试与文档；
4. 按门禁分层跑（细则见 [TESTING.md](TESTING.md)「门禁分层」）：
   - **中间修复轮**：目标测试 + 受影响回归 + static gates（scanner/CRAP/docs/plan/fingerprint，按改动面另跑 mypy/ruff）；**不重复跑完整 canonical**。
   - **最终收口/发布前**：对最终冻结树跑一次完整 `bash tools/run_gates.sh`；此后若再改代码/测试/工具，必须重新冻结并重跑；仅做 docs/claims/review artifact 收口时按 [RELEASE_DISCIPLINE](docs/dev/RELEASE_DISCIPLINE.md) 例外处理，不重跑全量但需最终 addendum review。
   - **中间 delta 独立复审**：可核对冻结树的 full-gate 日志并跑定向/静态检查，不要求重复全量；**P0/P1 的独立复审不可省略**。最终提交/发布必须覆盖最终冻结树。
5. 同一任务在失败后准备重试、或 review 出现重复 P1 / 新语义轴时，先读
   [iteration skill](.agents/skills/iteration/SKILL.md)，按预算决定 fix/redesign/block/reflect。
6. P0/P1 或语义/缓存/session/verification 改动，必须由**独立 worker 只读审查**
   （[CODE_REVIEW_PROTOCOL](docs/dev/CODE_REVIEW_PROTOCOL.md)）。审查发现 P0/P1
   必须重改并复审；未关闭不得提交发布。

## 5. 核心命令

```bash
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
python3 run_cli.py capabilities --json
python3 run_cli.py stats --filelist <filelist> --json
./svq-plan status --json
./svq-plan audit --json
```

## 6. 汇报

**现状 → 问题 → 建议 → 代价**；不谎报完成。公开 claim 必须有 `CLAIMS.md` 一行。
