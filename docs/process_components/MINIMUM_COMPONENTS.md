# 新项目必要流程组件清单

> 不是每个项目第一天都要全部具备；下面先给**长期多 agent 项目的最小必要集**，
> 再按阶段/风险给出加强项。DSH runtime 不在本节范围。

## 0. 最小必要集（按风险分层）

| 层级 | 何时需要 | 必要组件 |
|---|---|---|
| **M0 第一天** | 任何会持续修改代码的项目 | 规则入口、唯一计划+当前任务、dev loop（含 iteration 预算/重试记录）、测试+定向 gate、baseline |
| **M1 多 agent/长期** | 第二个 agent 接手、或工作跨天/多人 | claims+索引计数、独立复审+artifact、语义/反补丁纪律、process ledger+流程版本 tag、CI+branch protection |
| **M2 发布/规模** | 对外发布、改 cache/snapshot/version、长期兼容 | release discipline、full gate 冻结、release preflight、cache/snapshot 契约、版本/回退 |
| **M3 按需加强** | 有对应风险 | mutation gate、benchmark、覆盖率、跨平台矩阵、额外 ratchet、评估/研究 harness |

如果只能先做五项：**规则入口、唯一计划、dev loop、可重复 gate、独立 review**。
这五项缺一项，后面的记录/gate 很容易变成形式。

## 1. 组件表

### A. 规则与纪律（must）

**作用**：让 agent 在没看到具体 bug 时也知道什么行为禁止、什么证据才算完成。

必要内容：

- 根因修复；禁止调用点特调、复制 resolver、golden/refresh/skip 掩盖；
- 显式 unknown/partial/sample；不能把未知伪装成确定；
- 同一语义一份实现；公共 claim 必须有证据；
- 独立 review；P0/P1 未关闭不得合并/发布；
- 计划/purpose、release 冻结、process reflection 的纪律。

本仓库示例：

- [AGENTS.md](../../AGENTS.md) — 入口、铁律、阅读顺序；
- [CODING_STYLE.md](../dev/CODING_STYLE.md)；
- [SEMANTIC_CONTRACTS.md](../dev/SEMANTIC_CONTRACTS.md)；
- [SEMANTIC_SCOPE_RESOLVER.md](../dev/SEMANTIC_SCOPE_RESOLVER.md)；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) — 多状态语义修复的状态表/反补丁纪律。

**最小实现**：一个 `AGENTS.md` 写清“禁补丁、显式 unknown、独立 review、证据优先”，
并链接到下列 loop/review/gates 文档。

### B. 唯一计划与当前任务（must）

**作用**：把“做什么、为什么、什么算完、现在做哪一步”从聊天记录移到仓库。

必要内容：

- 一个 `PLAN.md` 是计划唯一源；
- 一个 `CURRENT_TODO.md` 只记当前上下文；
- 每个当前项有 `(目的: ...)`；
- 当前主任务块有：目的/本步只做/完成判据/禁止/下一步；
- replan 留痕；slice 有 exit criteria；
- 当前项和活跃叶子写 `[前置: 无]` 或 `[前置: P...]`，current 的前置必须已完成；
- 每次选 current 时写“选择理由”；发现父/子状态或依赖矛盾时修正历史项并登记修正记录
  （机械守卫：[check_plan.py](../../tools/check_plan.py) P10-P13）；
- 计划修订号 + 活跃叶子复核戳，使用 `./svq-plan` 的 begin-update/audit/stamp/check；
  机械守卫 P16/P17；
- 前置依赖环与“无 ready 叶子”的计划死锁检查（P14/P15）。

本仓库示例：

- [PLAN.md](../../PLAN.md)；
- [PLANNING_DISCIPLINE.md](../dev/PLANNING_DISCIPLINE.md)；
- [CURRENT_TODO.md](../../CURRENT_TODO.md)；
- [P215_4B_RESIDUALS.md](../dev/P215_4B_RESIDUALS.md) — task card / matrix 实例。

### C. 变更 Loop（must）

**作用**：让不同 agent 对同一类任务走同一套识别、设计、实现、验证和回退。

至少要有：

```text
识别 profile
→ 收集上下文/基线
→ 计划与根因分析
→ 实现最小可验证改动
→ 验证（中间定向/最终 full）
→ 失败重试/停止
→ 记录证据
```

本仓库示例：

- [dev_loop.md](../dev/dev_loop.md) — 通用引擎；
- [loop_profiles/issue_fix.md](../dev/loop_profiles/issue_fix.md)、
  [new_feature.md](../dev/loop_profiles/new_feature.md)、
  [arch_update.md](../dev/loop_profiles/arch_update.md) — profile；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) — 多变量语义修复的 loop 扩展。

**加在 Loop 里的两个反馈环**：

1. **复审失败环**：P0/P1 → 重改 → 独立复审 → 关闭；
2. **流程反思环**：重复 P1/新语义轴/无进展 → Process Reflection Card →
   必要时改流程、打 baseline tag、比较指标、无改善回滚。

### C2. Iteration 预算与尝试记录（must）

**作用**：防止“再试一次”的无限循环；把每次失败变成可审计的尝试，并知道
何时停止、重规划或进入流程反思。

必要内容：

- 每个 profile 有 `max_iterations` 预算；本仓库为
  [issue_fix](../dev/loop_profiles/issue_fix.md) `max_iterations=3`、
  [new_feature](../dev/loop_profiles/new_feature.md) `max_iterations=5`、
  [arch_update](../dev/loop_profiles/arch_update.md) `max_iterations=8`；
- 每次失败记录：哪个 gate/state 失败、根因判断是否被推翻、下一步是改实现、
  回 Stage 2、缩小范围还是停止；
- 预算耗尽必须停止重规划/反思，不能靠“再试一次”绕过根因；
- **不同 iteration 概念要区分**：
  - task iteration：同一个 task 的实现/验证尝试（`max_iterations`）；
  - review round：独立 review 的轮次（process ledger 的 review event 有
    `round`，可触发 reflection）；
  - process iteration：流程版本（`process-YYYY-MM-DD.N` tag）；
  - source history marker：代码注释里的历史 `[iter_...]` 只做考古，不参与
    RTL 语义；本仓库用 [check_iter_markers.py](../../tools/check_iter_markers.py)
    限制新增这类标记；
- 超预算/无进展的触发进入 [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.2，
  不是继续在当前 helper 上追加特判。

本仓库示例：

- [dev_loop.md](../dev/dev_loop.md) — profile 表 `max_iterations` 与 `iteration count`；
- [issue_fix.md](../dev/loop_profiles/issue_fix.md) §8 — 失败记录和 >3 次停止；
- [new_feature.md](../dev/loop_profiles/new_feature.md)、
  [arch_update.md](../dev/loop_profiles/arch_update.md)；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.2/§0.4；
- [tools/check_iter_markers.py](../../tools/check_iter_markers.py)；
- 项目-local skill：[.agents/skills/iteration/SKILL.md](../../.agents/skills/iteration/SKILL.md)
  （把上述规则变成 agent 的操作流程，含五段式记录模板、`summary.md`、
  `run_iterNN.sh`、五条停止条件和 cleanup checklist；tracking root 为
  `sim/iter_track/<task-name>/`）。

### D. 验证与 Gate（must）

**作用**：把“完成”从感觉变成可执行命令。

必须区分：

- **目标/静态门禁**：修复迭代时只跑受影响测试 + 静态检查；
- **最终 full gate**：冻结代码/测试树后一次完整运行；
- **release preflight**：发布前的版本/审阅/构建检查。

本仓库示例：

- [TESTING.md](../../TESTING.md) — 测试口径与门禁分层；
- [tools/run_gates.sh](../../tools/run_gates.sh) — canonical gate；
- `tools/check_*.py` — 文档注册、计划格式、语义 regex、复杂度、指纹、
  计数、隐私、依赖层等机械约束；
- [tools/release_preflight.py](../../tools/release_preflight.py)；
- [.github/workflows/tests.yml](../../.github/workflows/tests.yml) /
  [release.yml](../../.github/workflows/release.yml)。

**最小实现**：一个命令（如 `run_gates.sh`）能跑测试和至少三条机械检查；
CI 调用同一命令，PR 必须通过。

### E. 独立 Review（must for multi-agent）

**作用**：实现者自审不能发现自己不知道的边界；复审是独立角色，不是“再看一眼”。

必要内容：

- reviewer 独立只读、基于实际 diff/HEAD 复现；
- 区分 P0/P1/P2；P0/P1 阻塞合并/发布；
- review artifact 原文归档、不可改 summary；
- design review（写代码前审状态表）、WIP review（不是 closure）、
  closure review（冻结树）分开；
- 两击重设计：同一判定连续两轮 P1 / 新语义轴，停止补丁，重写状态表/依赖。

本仓库示例：

- [CODE_REVIEW_PROTOCOL.md](../dev/CODE_REVIEW_PROTOCOL.md)；
- [reviews/README.md](../validation/reviews/README.md)；
- `docs/validation/reviews/` 下的实际 review 与 addendum；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §4。

### F. 记录与单一真相源（must）

**作用**：让未来 agent 能知道“当前基线/某 claim 是真是假/流程是否该反思”，
而不是依赖聊天记忆。

至少要有：

- **基线计数唯一源**：例如 [docs/INDEX.md](../INDEX.md) 的当前基线；
- **claim 台账**：[CLAIMS.md](../dev/CLAIMS.md)，每条公开能力对应证据与状态；
- **review 账本**：review artifact 目录 + 索引；
- **流程账本**：[PROCESS_LEDGER.jsonl](../dev/PROCESS_LEDGER.jsonl)，
  追加式、哈希链、review/reflection/process-update marker；
- **冻结证据**：HEAD、patch hash、full-gate 日志 hash、version tag。

本仓库示例：

- [docs/INDEX.md](../INDEX.md)；
- [CLAIMS.md](../dev/CLAIMS.md)；
- [PROCESS_LEDGER.jsonl](../dev/PROCESS_LEDGER.jsonl)；
- [tools/process_ledger.py](../../tools/process_ledger.py) /
  [svq-ledger](../../svq-ledger)；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.3。

**记录的最低机械属性**：

- 追加式（append-only），旧事件不可靠编辑清除；
- 可校验（hash chain），不是纯表格；
- 触发条件可计算（连续 P1、new axis、no progress 等）；
- 有版本锚点（Git tag）和回退命令。

### G. CI 与不可绕过强制（must before merge/release）

**作用**：把本地约定变成合并/发布的真实门槛。

必要设置：

- CI 运行与本地同一个 gate 脚本；
- required status checks；
- branch protection：PR-only、禁止 force push/delete、管理员不可绕过；
- PR 模板要求记录 ledger/review 检查；
- new/modified review artifact 必须有 ledger review event（artifact parity）。

本仓库示例：

- [tests.yml](../../.github/workflows/tests.yml)；
- [release.yml](../../.github/workflows/release.yml)；
- [PULL_REQUEST_TEMPLATE.md](../../.github/PULL_REQUEST_TEMPLATE.md)；
- [run_gates.sh](../../tools/run_gates.sh) 中的 `./svq-ledger check --base ...`；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.3.1 的强制状态。

### H. 版本、备份与回退（must before release）

必要内容：

- 流程版本：base tag + 新 tag + compare/rollback；（本仓库 `process-2026-12-15.*`）
- 发布版本：release freeze、不可移动的 SHA、review target==HEAD；
- cache/snapshot/IR 语义变化必须 bump version；
- 失败回退：回滚到上一 tag/baseline，记录失败原因。

本仓库示例：

- [RELEASE_DISCIPLINE.md](../dev/RELEASE_DISCIPLINE.md)；
- [CACHE_CONTRACT.md](../dev/CACHE_CONTRACT.md)；
- [REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.3 的版本表。

## 2. 按项目类型裁剪

| 项目类型 | 最少需要 | 可以推迟 |
|---|---|---|
| 临时脚本/实验 | 规则入口、计划、测试命令 | claims 台账、独立 review、CI、流程版本 tag |
| 内部工具 | M0 + 基础 CI + review artifact | release discipline、cache/snapshot 契约 |
| 多 agent 长期产品 | M0 + M1 全部 | 额外 ratchet、mutation、benchmark |
| 对外发布/兼容性要求 | M0–M2 全部 | 领域特定验收、额外性能门禁 |

## 3. 常见反模式

- 只有 `README` 没有硬约束和 gate；
- 计划只写步骤，没有目的/完成判据；
- 测试只在本地跑，没有 CI/required checks；
- review 没有独立 artifact，或者只有 reviewer 口头同意；
- 计数/claim 分散在多个文档，彼此漂移；
- 流程改动只改文档，不记录 baseline/tag/回退；
- 记录是普通可改 Markdown，没有哈希链/版本锚点；
- 把“review 通过”当成产品语义正确，不区分 WIP/closure/production。
