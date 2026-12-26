# 项目流程组件目录（DSH 之外）

> **用途**：给新项目、以及未来接手的新 agent 一份可复制、可链接的流程组件地图。
> **范围**：纪律、loop、计划、iteration、验证、gate、记录、复审、流程反思、版本与回退。
> **不包含**：DSH/agent runtime、产品功能代码、RTL 语义实现本身；这些是执行环境
> 或产品领域，不是这里的流程组件。
> **原则**：复制**结构与约束**，不要复制本仓库的产品特例或全部检查器；链接指向
> 本仓库的真实示例，供对照，不是让新项目直接引用本仓库的路径。

## 最短答案

一个长期维护、允许多 agent 参与的新项目，最少先有七个组件：

1. **规则入口**：`AGENTS.md` + 硬约束 + 文档地图；
2. **唯一计划**：`PLAN.md` + 当前主任务块 + task card；
3. **变更 loop**：`dev_loop.md` + 至少要有一个 issue_fix profile + iteration 预算/停止条件；
4. **验证分层**：目标测试/静态门禁 + 最终 full gate；
5. **独立复审**：review 协议 + 不可篡改的 review artifact；
6. **机械记录**：baseline/claims + 追加式 process ledger + 流程版本 tag；
7. **强制入口**：CI required checks + 分支保护 + PR 模板记录检查。

没有独立复审和机械记录，流程会退化为口头约定；没有 CI/分支保护，检查可以被绕过。
详细分层与可选组件见 [MINIMUM_COMPONENTS.md](MINIMUM_COMPONENTS.md)。

## 怎么使用这个目录

- 新项目第一次建流程：从 [NEW_PROJECT_CHECKLIST.md](NEW_PROJECT_CHECKLIST.md) 的
  M0 开始，按阶段加组件，不要一次复制整个目录。
- 需要判断“这个项目已有的是什么、缺什么”：看
  [MINIMUM_COMPONENTS.md](MINIMUM_COMPONENTS.md) 的组件表，按项目风险选层级。
- 需要对照成熟例子：沿每行的链接读本仓库实际文件。
- 流程变更本身也要记录：版本/tag/baseline/回退方式见
  [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.3。

## 组件地图（本项目示例）

| 层 | 组件 | 本仓库示例 |
|---|---|---|
| 规则/纪律 | agent 入口、根因修复、禁止补丁、显式 unknown、单一实现 | [AGENTS.md](../../AGENTS.md)、[CODING_STYLE.md](../dev/CODING_STYLE.md)、[SEMANTIC_CONTRACTS.md](../dev/SEMANTIC_CONTRACTS.md) |
| 计划 | 唯一计划树、当前主任务、replan 留痕 | [PLAN.md](../../PLAN.md)、[PLANNING_DISCIPLINE.md](../dev/PLANNING_DISCIPLINE.md)、[CURRENT_TODO.md](../../CURRENT_TODO.md) |
| Loop | 通用识别→上下文→计划→执行→验证→回退；profile；语义修复矩阵 | [dev_loop.md](../dev/dev_loop.md)、[loop_profiles/](../dev/loop_profiles/)、[REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) |
| Iteration | 每个 profile 的 `max_iterations`、逐次失败记录、超预算停止/反思；与 review round 区分 | [dev_loop.md](../dev/dev_loop.md) profile 配置、[issue_fix.md](../dev/loop_profiles/issue_fix.md) §8、[REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.2；项目-local skill：[svq-iteration](../../.agents/skills/iteration/SKILL.md) |
| 验证 | 测试分层、full canonical gate、release preflight | [TESTING.md](../../TESTING.md)、[tools/run_gates.sh](../../tools/run_gates.sh)、[tools/release_preflight.py](../../tools/release_preflight.py) |
| Gate | 静态/语义/契约/计数/注册/指纹检查 | `tools/check_*.py`，例如 [check_docs.py](../../tools/check_docs.py)、[check_plan.py](../../tools/check_plan.py)、[check_semantic_regex.py](../../tools/check_semantic_regex.py) |
| 复审 | 独立 worker、P0/P1 阻塞、复审/最终 addendum、设计/WIP/closure 区分 | [CODE_REVIEW_PROTOCOL.md](../dev/CODE_REVIEW_PROTOCOL.md)、[reviews/README.md](../validation/reviews/README.md) |
| 记录 | 唯一计数源、claim 台账、review artifact、流程账本 | [docs/INDEX.md](../INDEX.md)、[CLAIMS.md](../dev/CLAIMS.md)、[PROCESS_LEDGER.jsonl](../dev/PROCESS_LEDGER.jsonl) |
| 流程反思 | 重复失败触发器、reflection/process-update marker、两击重设计 | [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.2/§0.3、[tools/process_ledger.py](../../tools/process_ledger.py) |
| 强制 | CI 运行 full gate、main 分支保护、PR 模板、required checks | [.github/workflows/tests.yml](../../.github/workflows/tests.yml)、[.github/workflows/release.yml](../../.github/workflows/release.yml)、[.github/PULL_REQUEST_TEMPLATE.md](../../.github/PULL_REQUEST_TEMPLATE.md) |
| 版本/回退 | 流程版本 tag、release freeze、证据 hash、cache/snapshot 版本 | [RELEASE_DISCIPLINE.md](../dev/RELEASE_DISCIPLINE.md)、[REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.3、[CACHE_CONTRACT.md](../dev/CACHE_CONTRACT.md) |

## 组件之间的关系

```text
请求/问题
  → PLAN / current task / task card
  → dev_loop（profile）
  → 代码 + 测试
  → 定向/静态 gate
  → 独立 review artifact
  → 记录事件 + process ledger + 版本/tag
  → 必要时 reflection / process update
  → 最终 full gate / CI required checks
  → release freeze / release preflight
```

关键点：

- **计划是意图载体**，不是步骤清单；必须有目的和完成判据。
- **Iteration 有预算**：每次失败留原因，超过 `max_iterations` 停止/重规划/反思，不是“再试一次”。
- **复审是独立角色**，不是实现者的自检。
- **记录不是说明文档**，而是可校验的状态机：baseline、claims、gate 日志、
  review artifact、process ledger 必须能互相对上。
- **Gate 必须能被外部系统执行**：CI + branch protection 才能把约定变成不可静默跳过的条件。
- **流程本身也要版本化**：流程改动有基线 tag、回退命令和预期改善指标。

## 主要维护文件

- [MINIMUM_COMPONENTS.md](MINIMUM_COMPONENTS.md)：必要组件清单、优先级、最小实现与“何时需要”。
- [NEW_PROJECT_CHECKLIST.md](NEW_PROJECT_CHECKLIST.md)：新项目按阶段的落地顺序和 starter tree。
- [PROCESS_LEDGER_SCOPE.md](PROCESS_LEDGER_SCOPE.md)：process ledger 当前是 SVQ 专用 adapter 还是可复用组件；泛化边界与配置建议。
- [iter-debug-all-in-one.md](iter-debug-all-in-one.md)：用户提供的 iter-debug all-in-one 参考文档；用于以后复刻通用 iter-debug skill（本仓库实际使用 svq-iteration）。
- [loop-example-cardinal-ru-ini-generator.md](loop-example-cardinal-ru-ini-generator.md)：用户提供的 agent 创建 loop 示例（Cardinal RU Generator Control Loop）；对照可执行控制契约、阶段门禁、失败/回滚和证据 receipt。
- 本目录是**参考目录**；本仓库的流程契约仍是
  [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md)、[dev_loop.md](../dev/dev_loop.md)、
  [CODE_REVIEW_PROTOCOL.md](../dev/CODE_REVIEW_PROTOCOL.md) 和 [AGENTS.md](../../AGENTS.md)。
