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
| 测试 | [TESTING.md](TESTING.md) |
| 命令面 | [COMMAND_SURFACE_RATCHET](docs/dev/COMMAND_SURFACE_RATCHET.md) |
| bit-select hints | [BIT_SELECT_HINTS](docs/dev/BIT_SELECT_HINTS.md) |
| 用户查询 | [USER_GUIDE](docs/USER_GUIDE.md) / [query-protocol](.agents/skills/query-protocol/SKILL.md) |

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

0. 任何修复先走 [issue fix loop](docs/dev/issue_fix_loop.md)：复现 -> 根因 -> 可修复性证明 ->
   根本方案 -> 单实现替换 -> E2E 验收；禁止把临时特调当最终修复。
1. 更新 `PLAN.md`：当前阶段每个计划项写 `(目的: ...)`，并在 `current item`
   下写“当前主任务”块（目的/本步只做/完成判据/禁止/下一步）；
   规则见 [PLANNING_DISCIPLINE](docs/dev/PLANNING_DISCIPLINE.md)；
2. 做窄的可观察改动；
3. 补测试与文档；
4. 跑：
   ```bash
   bash tools/run_gates.sh
   python3 tools/check_plan.py
   python3 tools/check_docs.py --strict
   ```
5. P0/P1 或语义/缓存/session/verification 改动，必须由**独立 worker 只读审查**
   （[CODE_REVIEW_PROTOCOL](docs/dev/CODE_REVIEW_PROTOCOL.md)）。审查发现 P0/P1
   必须重改并复审；未关闭不得提交发布。

## 5. 核心命令

```bash
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
python3 run_cli.py capabilities --json
python3 run_cli.py stats --filelist <filelist> --json
```

## 6. 汇报

**现状 → 问题 → 建议 → 代价**；不谎报完成。公开 claim 必须有 `CLAIMS.md` 一行。
