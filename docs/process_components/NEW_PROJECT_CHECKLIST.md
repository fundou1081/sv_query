# 新项目流程落地清单

> 以本项目为参照。按 M0→M1→M2 逐步加；不要第一天把全部检查器搬过来。

## 阶段 M0：第一个可验证改动之前

- [ ] 写 `AGENTS.md`：项目入口、铁律、文档地图、必须读的文件。
- [ ] 写 `PLAN.md`：唯一计划树；当前项带目的、完成判据、当前主任务块；
      当前项/活跃叶子写 `[前置:]`，current 前置必须已完成，并记录任务选择理由；
  用 `svq-plan`/等价工具维护 `plan revision`、`[复核: rN]`，不要在更新时手改编号。
- [ ] 写 `CURRENT_TODO.md`：只记录此刻；不复制整个计划树。
- [ ] 选一个 dev loop profile（至少 issue_fix）并写清验收/失败停止条件。
- [ ] 给每个 profile 设 `max_iterations`，要求每次失败记录 gate、根因是否变化、
      下一步；超预算停止/重规划，不无限重试。
- [ ] 可选但推荐：提供项目-local iteration skill，把上述规则变成 agent 的
      统一操作流程；本仓库示例：
      [.agents/skills/iteration/SKILL.md](../../.agents/skills/iteration/SKILL.md)。
     参考：[dev_loop.md](../dev/dev_loop.md)、[issue_fix.md](../dev/loop_profiles/issue_fix.md)。
- [ ] 建立一个可重复的测试命令和最小静态检查；
     中间轮可以定向，冻结前必须有 full gate。
- [ ] 写一个 baseline：当前测试通过数、已知限制、环境/命令。
- [ ] 确定“什么时候需要 full gate”：最终冻结/发布前，不是每个小修复。

完成判据：

```text
新 agent 能从 AGENTS → PLAN → loop → test 命令走完一次最小变更；
失败时知道该读哪个规则、跑哪个检查、证据放哪里。
```

## 阶段 M1：多 agent / 长期维护之前

- [ ] 建 claim 台账：每条公开能力/结论有证据与状态；
- [ ] 建唯一计数源：测试基线/规模只写一处，其他文档只链接；
- [ ] 写独立 code-review 协议：P0/P1 阻塞、复审、artifact 原文归档；
- [ ] 建 review artifact 目录和命名/索引规则；
- [ ] 对多状态语义写 Semantic Rule Card（状态轴、判定表、unknown 传播）；
     参考：[REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md)。
- [ ] 建 process ledger（追加式哈希链）：review/reflection/process-update；
     参考：[tools/process_ledger.py](../../tools/process_ledger.py) 与
     [PROCESS_LEDGER.jsonl](../dev/PROCESS_LEDGER.jsonl)；
     review event 记录 `round`，不要把 review round 与 task `max_iterations` 混用。
- [ ] 定义 process version tag 与 baseline；task iteration、review round、process
     version 三类计数分开记录。
- [ ] 建便利入口（本仓库是 `./svq-ledger`），并把 `check` 接入 gate；
- [ ] 建 CI：运行与本地相同的 gate；设 required checks；开启 branch protection；
- [ ] PR 模板要求 review 事件/ledger 检查；
- [ ] 给 review artifact 与 ledger event 做 parity check：新 artifact 缺事件即失败；
- [ ] 流程版本用 tag 固定（base tag + 新 tag + 回退命令）。

完成判据：

```text
不使用记录工具，PR 无法通过 required checks；
不写 review artifact，独立 review 缺失会被检查/gate 发现；
流程改变能从 tag 回退。
```

## 阶段 M2：发布/兼容性之前

- [ ] 写 release discipline：冻结 SHA、review target==HEAD、一次 full gate；
- [ ] 建 release preflight：版本、docs、review verdict、打包/安装 smoke；
- [ ] 若维护 cache/snapshot/golden：写版本轴和兼容契约；
- [ ] 设计指纹/基线：稳定输出不可静默变化；
- [ ] 设计回滚/兼容矩阵；
- [ ] 关闭 P0/P1；P2 明确解释并批量关闭。

参考：[RELEASE_DISCIPLINE.md](../dev/RELEASE_DISCIPLINE.md)、
[test workflow](../../.github/workflows/tests.yml)、
[release workflow](../../.github/workflows/release.yml)、
[tools/release_preflight.py](../../tools/release_preflight.py)。

## Starter tree（参考本仓库）

```text
AGENTS.md                         # 入口、铁律、阅读顺序
PLAN.md                           # 唯一计划树
CURRENT_TODO.md                   # 此刻状态
TESTING.md                        # 目标测试 vs full gate
docs/INDEX.md                     # 文档与计数导航
docs/dev/
  dev_loop.md
  loop_profiles/issue_fix.md
  REPAIR_PLAYBOOK.md              # 有多状态语义时
  CODE_REVIEW_PROTOCOL.md
  PLANNING_DISCIPLINE.md
  RELEASE_DISCIPLINE.md
  CLAIMS.md
  PROCESS_LEDGER.jsonl
docs/validation/reviews/           # 独立 review artifact
tools/
  check_*.py                      # 机械检查
  run_gates.sh                    # 统一 gate
  process_ledger.py               # 追加式流程账本
svq-ledger                        # 便利入口
.github/
  workflows/tests.yml
  workflows/release.yml
  PULL_REQUEST_TEMPLATE.md
```

## 不要照搬的东西

- 本仓库的产品语义特例、RTL 语法规则、领域 `check_*.py`；
- 全部历史遗留 gate 的当前实现，而不是它们保护的风险；
- `P215`/`P215.4` 等产品计划项，而不是它们的结构（task card/状态表/证据）；
- 任何固定通过数/缓存版本，必须由新项目自己的 baseline 重新产生。

## 接入检查（建议做成首次 PR checklist）

- [ ] 新 agent 只读 `AGENTS.md` 能找到所有入口；
- [ ] 失败时 gate 报错具体、可复现；
- [ ] review artifact/ledger/CI 三者能互相追溯；
- [ ] 流程改动有 baseline tag 和回退命令；
- [ ] 没有“跳过 gate 也能合并/发布”的路径。
