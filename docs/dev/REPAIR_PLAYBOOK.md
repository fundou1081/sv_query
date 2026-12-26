# REPAIR PLAYBOOK — 状态表与矩阵先行的语义修复流程

> **Status**: active process contract (2026-12-15, expanded after P215.4 nested-slice WIP review: matrix-first + semantic rule card + closure dependency + design review)
> **Process version**: `process-2026-12-15.9` (previous: `process-2026-12-15.8` @ `a5c581aa`)
> **Applies to**: semantic/graph/query/verification/cache repairs with multiple
> variants, especially P0/P1-class fixes. Use it for every P215 remaining item.
> **Companions**: [dev_loop](dev_loop.md),
> [CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md), [TESTING](../../TESTING.md),
> [RELEASE_DISCIPLINE](RELEASE_DISCIPLINE.md).

## 0. 目标

减少“修一个复现 → 复审发现下一个变体 → 再冻结再审”的串行返工，同时**不减少**
独立复审、不复现省略和最终全量门禁。

核心原则：

```text
先把变体空间铺开，再把同类语义收敛成一个共享机制，
然后把一批修复一起冻结、复审和收口。
```

P215.3.2d 的经验：R-13（mixed ternary）、R-19（always 转换/位选臂）、
R-20（cast 包裹 conditional）不是三类孤立 bug，而是同一个 conditional
语义空间的三个变体。它们应该在第一次冻结前就进入同一张矩阵。

## 0.1 2026-12-15 增补：从症状矩阵到判定状态表

P215.4 nested packed-member WIP slice 的五轮 WIP 复审说明：同一个三值判定
反复出现新反例——DRIVER successor、自身直接驱动、反向父子驱动、parent/
ancestor 整信号源、bit-select 范围重叠、packed-union 重叠、missing range
metadata。它们不是七个独立 bug，而是同一个判定函数没有写全状态空间。

结论：**feature matrix 只描述残余类别，不能替代判定函数的真值表。**
新增语义轴必须在冻结前进入 Semantic Rule Card；复审应验证表的实现，
不应替实现补表。

## 0.2 多次尝试失败后的流程反思

满足以下任一条件，停止继续加代码/加特判，进入流程反思：

- 同一 item/slice 连续两轮（WIP 或正式）出现 P1，且命中同一判定或同一语义轴；
- 两次重写 Semantic Rule Card / design review 后仍不能收敛；
- 修复批次没有可量化进展：finding 未减少、共享机制未收敛、关键依赖未明确；
- profile 的 `max_iterations` 耗尽，或同一失败在修复后回归。

处理顺序：

1. 写 Process Reflection Card：症状、尝试记录、失败所在的 gate/artifact、流程
   根因、拟修改的流程、预期改善指标、回退基线、owner/deadline；
2. 先区分“执行问题”和“流程问题”：一次性实现错误修代码，不把流程当逃生门；
   重复出现的模式才改流程；
3. 一次流程修改只改一个 gate/artifact；先做 design/process review，再小范围
   应用；与基线比较，无改善就回退；
4. 流程反思不替代 P0/P1 修复、独立复审或 full gate；不得用“流程需要优化”
   跳过当前失败的验证。

## 0.3 流程版本、备份与回退

- 流程文档每次修改前，先把当前版本固定为 Git baseline（tag/commit）；修改
  提交后再给新版本打 tag，并在下表登记版本、基线、摘要、预期效果和回退方式。
- **Git tag/commit 是备份的唯一事实源**。不要把复制一份 Markdown 当主备份；
  副本会漂移。需要查看旧流程用 `git show <tag>:docs/dev/...`，需要回退用
  `git restore --source=<tag> -- <process docs>`。
- 当前版本 `process-2026-12-15.9`；上一版 `process-2026-12-15.8`（`a5c581aa`）。
  本次变更的基线 tag 为 `process-2026-12-15.8`。

| 版本 | 基线/标签 | 变更摘要 | 对比/回退 |
|---|---|---|---|
| `process-2026-12-15.1` | `8d9c54dd` / `process-2026-12-15.1` | Semantic Rule Card、closure dependency、design review、WIP/two-strike | `git diff process-2026-12-15.1..process-2026-12-15.2 -- docs/dev/` |
| `process-2026-12-15.2` | `f30b8a1e` / `process-2026-12-15.2` | 多次失败后的流程反思、流程版本/备份/回退 | `git restore --source=process-2026-12-15.1 -- docs/dev/REPAIR_PLAYBOOK.md docs/dev/dev_loop.md docs/dev/CODE_REVIEW_PROTOCOL.md docs/dev/loop_profiles/arch_update.md` |
| `process-2026-12-15.3` | `b1bbdd30` / `process-2026-12-15.3` | 追加式哈希链 process ledger、review/reflection/process-update 记号、门禁检查 | `git restore --source=process-2026-12-15.2 -- docs/dev/REPAIR_PLAYBOOK.md docs/dev/dev_loop.md docs/dev/CODE_REVIEW_PROTOCOL.md tools/process_ledger.py tools/run_gates.sh` |
| `process-2026-12-15.4` | `36118ba0` / `process-2026-12-15.4` | `./svq-ledger` 便利入口；review artifact ↔ ledger parity 检查；run_gates 以 `.3` 为 artifact 基线 | `git restore --source=process-2026-12-15.3 -- svq-ledger tools/process_ledger.py tools/run_gates.sh docs/dev/REPAIR_PLAYBOOK.md docs/dev/dev_loop.md docs/dev/CODE_REVIEW_PROTOCOL.md` |
| `process-2026-12-15.5` | `d57ccd3e` / `process-2026-12-15.5` | GitHub main 分支保护/required CI；PR 模板记录 ledger/reflection 检查 | `git restore --source=process-2026-12-15.4 -- docs/dev/REPAIR_PLAYBOOK.md .github/PULL_REQUEST_TEMPLATE.md` |
| `process-2026-12-15.6` | `dbe25502` / `process-2026-12-15.6` | PLAN 前置条件/任务选择/历史矛盾修整；`check_plan.py` P10-P13 机械门禁；PR 模板检查计划依赖与状态一致 | `git restore --source=process-2026-12-15.5 -- AGENTS.md docs/dev/PLANNING_DISCIPLINE.md docs/dev/REPAIR_PLAYBOOK.md tools/check_plan.py sim/tests/unit/test_check_plan.py .github/PULL_REQUEST_TEMPLATE.md` |
| `process-2026-12-15.7` | `df31105f` / `process-2026-12-15.7` | 每次计划更新后重扫未完成叶子的前置条件；P194.5d/P193.10 补齐显式前置；变更记录留痕 | `git restore --source=process-2026-12-15.6 -- AGENTS.md docs/dev/PLANNING_DISCIPLINE.md docs/dev/REPAIR_PLAYBOOK.md .github/PULL_REQUEST_TEMPLATE.md` |
| `process-2026-12-15.8` | `a5c581aa` / `process-2026-12-15.8` | `svq-plan` 计划维护工具：plan revision、活跃叶子复核戳、begin-update/audit/stamp/check、P16/P17、门禁接入 | `git restore --source=process-2026-12-15.7 -- svq-plan tools/plan_guard.py tools/check_plan.py tools/run_gates.sh sim/tests/unit/test_check_plan.py sim/tests/unit/test_plan_guard.py AGENTS.md docs/dev/PLANNING_DISCIPLINE.md docs/dev/REPAIR_PLAYBOOK.md .github/PULL_REQUEST_TEMPLATE.md` |
| `process-2026-12-15.9` | 本提交 / `process-2026-12-15.9` | 计划依赖环检查 P14 + 计划死锁检查 P15；审计/状态仍由 svq-plan 统一输出 | `git restore --source=process-2026-12-15.8 -- tools/check_plan.py sim/tests/unit/test_check_plan.py docs/dev/PLANNING_DISCIPLINE.md docs/dev/REPAIR_PLAYBOOK.md` |

流程变更若超过两轮仍无预期改善，按 §0.2 回退到上一版 tag，并记录失败原因。

### 0.3.1 Process ledger（机械记录与不可磨灭记号）

便利入口（推荐仓库内使用）：

```bash
./svq-ledger status
./svq-ledger check --base process-2026-12-15.3
./svq-ledger record-review ...
./svq-ledger record-reflection ...
./svq-ledger record-process-update ...
```

`./svq-ledger` 只是调用 `tools/process_ledger.py` 的薄封装；CI/门禁也可直接用
`./svq-ledger check --base process-2026-12-15.3`。完整门禁通过
`tools/run_gates.sh` 自动执行该检查。


`docs/dev/PROCESS_LEDGER.jsonl` 是追加式事件账本；每项含 `seq`、时间、
`prev_hash`、`event_hash`。事件不能静默改写：`check` 会重算哈希链，改动任意
历史行都会失败。Git commit/tag 是版本锚点，用于对比和回退。

记录命令：

```bash
# 一次 review（WIP/design/closure/process）
./svq-ledger record-review   --item P215.4 --slice nested --review-class WIP --round 1   --verdict changes_required --p0 0 --p1 2 --p2 1   --predicate packed_member_unknown   --artifact docs/validation/reviews/....md --new-axis

# 流程反思（反思结论为 update_process 时产生 PROCESS_UPDATE_REQUIRED）
./svq-ledger record-reflection   --item P215.4 --predicate packed_member_unknown   --trigger new_axis --decision update_process --summary "..."

# 流程更新（清除对应的 PROCESS_UPDATE_REQUIRED）
./svq-ledger record-process-update   --version process-2026-12-15.4   --baseline-tag process-2026-12-15.3   --rollback "git restore --source=process-2026-12-15.3 -- docs/dev/..."   --expected-metric "next review rounds" --summary "..."

# 当前 open markers / 完整性检查（full gate 会运行 check）
./svq-ledger status
./svq-ledger check --base process-2026-12-15.3
```

记号：

- `REFLECTION_REQUIRED`：同一 `(item, predicate)` 连续两轮 P1、`new_axis` 或
  `no_progress` 后产生；由后续 `reflection` 记录清除。
- `PROCESS_UPDATE_REQUIRED`：reflection 的 `decision=update_process` 后产生；
  由对应 `process_update` 记录清除，或由全局 process_update 清除。
- `check` 在哈希链损坏或仍有 open marker 时非 0 退出；因此“反思/更新流程”
  不是口头承诺，而是全量门禁的机械条件。WIP review 也会进入触发器；WIP
  review 本身仍不是 closure review。

**不可磨灭的边界**：文件系统本身可写；不可磨灭性来自追加式哈希链 +
Git 提交/tag。不要编辑旧行来清除 marker；只能追加 reflection/process_update。
如需保留更强外部证据，推送对应 process tag。

**GitHub 强制状态（2026-12-15 已启用）**：main 分支保护已启用——
`require pull request before merging`（0 approvals，允许 owner 自合并）、
`enforce_admins=true`、禁止 force push/deletion；required checks 为
`Lint with ruff` 和四个 `Test on ... / Python ...` matrix job。
每个 Test job 都运行 `run_gates.sh`，因此包含 `./svq-ledger check
--base process-2026-12-15.3`。PR 模板要求作者确认 review event/reflection
检查。只有拥有仓库管理员权限并主动修改 GitHub 设置的人才能改变这层强制；
仓库文件本身无法代替远端设置。


## 1. 先状态表与矩阵，后代码

在改任何实现前，先写 task card 与变体矩阵（可以放在
`docs/dev/<ITEM>_RESIDUALS.md` / 验收文档，或在 PLAN 当前主任务块中链接）。

### 必须列出的维度

```text
source shape:     signal / constant / cast / element-select / bit-select / concat
destination:      whole / slice / bit / element / multidim packed
assignment:       continuous / always_comb / always_ff / function / struct member
condition:        simple / mixed / nested / negated / redundant
signedness:       unsigned / signed / mixed / $signed / $unsigned / implicit
layout:           LSB zero / nonzero LSB / width extension / truncation / dynamic
query:            fanin / fanout / drivers / stats / verify claim
projection:       default depth / depth-1 / CLI / session / JSON compact
contract:         graph shape / condition chain / cache / golden / docs claim
```

矩阵的每一行至少写：

```text
输入变体 | 当前错误输出 | 期望 driver 集合 | 期望 condition/stats
         | 期望 resolution/claim | 是否合法 boundary
```

规则：

1. 每行必须有可执行测试或明确的 boundary 声明；不得只写“已覆盖”。
2. 至少一个回归测试必须在修复前的树上失败；新增测试要证明非空洞。
3. 不能只测 reviewer 给的最小复现；要覆盖同类扩展与反向/否定变体。
4. 若某个变体故意留给后续阶段，写入 PLAN/CLAIMS 的 residual，不得在
   当前 item 中宣称 closed/verified。

### 1.1 Semantic Rule Card（多状态修复的强制前置）

凡涉及以下任一情况，先写 Semantic Rule Card（与 task card 同文档或单独链接）：

- tri-state / unknown / partial 语义，或 `None` 传播；
- 节点、边、ownership 组合（self / parent / ancestor、DRIVER / BIT_SELECT、
  whole / bit / slice、overlap / non-overlap、top-level / nested）；
- 多个 consumer 共享的分类或 guard。

模板：

```text
Semantic Rule Card
输入事实:
  nodes: ...
  edges: ...
  metadata: ...
状态轴:
  ...
判定表:
| 状态 | 结果 | 依据 | 正向测试 | 负例/控制 |
unknown/缺失传播:
  required fact missing -> ...
producer preconditions:
  fact -> producer -> missing 时处理
negative-space controls:
  complement / non-overlap / missing metadata / edge-kind negative /
  top-level-nested boundary
```

强制规则：

1. feature matrix 的每行必须映射到 Rule Card 状态；没有状态行，就没有
   closed/verified 的资格。
2. 每条 guard 至少覆盖正向、反向、补集状态；组合爆炸时可用 pairwise
   covering，但每个 tri-state 的每个值都必须出现。
3. `None`/缺失 metadata 的处理必须由表驱动；禁止隐式布尔回退或把未知
   折叠成空/覆盖/确定结果。
4. 某个状态依赖尚未产出的 producer fact 时，标为 unknown 或 residual，
   并建立 producer 依赖；不得在 query/consumer 层伪造事实。
5. tri-state 分类器是唯一共享实现；消费者读取同一个结果，不能在各调用点
   各写一份 guard。

### 1.2 Closure dependency gate

改代码前，task card 必须列出 closure dependency：

```text
依赖的 producer/class:
依赖的 typed metadata/edge:
依赖的 cache/snapshot/version:
缺依赖时本 slice 能关闭什么、不能关闭什么:
residual 的 owner:
```

如果本 slice 的 exit criteria 依赖尚未完成的 producer/class，只能：

- 把它拆成不依赖该 producer 的 slice；或
- 标为 blocked 并转去完成依赖项。

不要开始一个“永远无法收口”的 slice，再用 query 层特判假装它已经成立。
例如删除 legacy fallback 前，必须先完成 typed class 覆盖；class 未覆盖时
最多只能登记 unknown/residual，不能宣称 fallback 已删除。

## 2. 先收敛共享机制，再适配消费者

改代码前写 consumer inventory。至少检查：

```text
extractor → graph builder → endpoint/binder → bit expansion
→ metadata/layout → query resolver → driver_stats → verify claim
→ CLI / session / JSON → cache / snapshot → golden / contracts / docs
```

必须记录：

```text
输入 → 错误输出 → 哪一层共同机制 → 哪些消费者共用 → 为什么只改一个调用点不够
```

实现规则：

- 同类语义只允许一个共享实现；禁止在调用点补 prefix/suffix 或复制 resolver。
- tri-state/unknown 分类器必须是共享 resolver；消费者不得各自维护一套
  “是否覆盖”的条件。
- 如果共享机制还不存在，先建立它，再更新消费者；评审必须检查 consumer list。
- 不允许用 golden refresh、skip、xfail、policy table 掩盖变体差异。
- 新增/修改的 consumer 要同步进入测试矩阵，而不是只改主路径。

## 3. 正式冻结前做一次对抗预审

在自己跑完目标测试后、正式 freeze 前，增加一次“找反例”的只读检查：

- 按矩阵和 Semantic Rule Card 故意构造 cast、select、nested、mixed、negative、depth 变体；
- 从 Rule Card 直接生成 negative-space 控制：补集状态、非重叠兄弟、缺失
  metadata、错误 edge kind、top-level/nested 边界；
- 新反例若揭示一个**新的语义轴**，先停代码、改 Rule Card/依赖表，不要
  只新增一个特判；
- 回退修复后的 mutation/反事实检查：新回归应失败；
- 有独立 oracle 的地方（例如 Verilator/控制组）做差分；
- 可以请另一个只读 worker 做预审，但它不是正式 review 结论，
  仍然不能替代 P0/P1 的独立复审。

## 4. 设计复审、WIP 复审与批量复审

### 4.1 设计复审先于实现

多状态 / tri-state / 多 consumer / 新语义轴的 slice，在实现前由独立只读
worker 审 task card、Semantic Rule Card 和 closure dependency。它找缺状态，
不审代码风格；不是 final code review，不替代 P0/P1 独立复审，也不需要
full gate。设计表未通过，不进入实现。

### 4.2 WIP 复审不是收口

WIP review artifact 必须在标题/正文显式标 `WIP`。`WIP acceptable` 只表示
slice 可作为未冻结工作进行，不是 P215 item closure，也不是最终 full-gate
review。可以据此继续迭代，但不能拿它关闭最终 P0/P1 或支持发布；最终冻结
代码/测试树上的 closure review 仍然必需。

### 4.3 两击重设计

同一判定函数连续两轮（WIP 或正式）出现 P1，或复审发现一个新的语义轴，
必须停止在该 helper 上补条件：

1. 重写 Rule Card 和 closure dependency；
2. 重新做设计复审；
3. 若缺口需要未准备的 producer/typed layout，标 blocked、split 或 rehome；
4. 不得用第 N 个特判继续“续命”。

### 4.4 批量修复、批量复审

- 一次 review 返回的 P0/P1/P2 应在一个修复批次内全部处理，再进入下一次
  freeze/review；不要为同一批里的每个小改动各开一轮正式复审。
- 正式 review 的 scope 必须包含矩阵和 consumer inventory，而不是只看
  reviewer 最初给的 repro。
- P0/P1 的独立复现、修复验证和复审不可省略；P2 可以带明确 note 发布。
- P2 的 docs-only 收口修订不应机械地触发新一轮 official review；按
  `RELEASE_DISCIPLINE` 的 bookkeeping 例外处理，必要时用一个最终 addendum
  覆盖整个 docs delta。
- 收口前用一次 grep/checklist 清掉 active 文本中的 `pending`/旧结论，
  避免 F1 这类“只改漏一行”的往返。

## 5. 门禁分层

详见 [TESTING.md](../../TESTING.md)「门禁分层」：

```text
中间修复轮      目标测试 + 受影响回归 + static gates；不重复 full canonical
中间 delta 复审 核对冻结树/full-gate 日志；独立跑目标/静态验证
最终代码树       只跑一次完整 bash tools/run_gates.sh
docs/bookkeeping 按 RELEASE_DISCIPLINE 例外，不重跑全量；最终 addendum 覆盖 delta
```

任何代码/测试/工具变更都必须重新冻结并重跑最终 full gate；纯 docs/claims/
review artifact 收口按 `RELEASE_DISCIPLINE` 允许 bookkeeping 提交。

## 6. 文档与证据收口

- 当前状态只维护一个来源（`docs/INDEX.md` / `CLAIMS.md` 的 review ledger），
  其他文件只做引用或机械镜像，避免多处手改。
- review report 原文归档，不改 verdict/severity；最终提交前登记索引。
- 冻结证据必须能对应：`HEAD`、patch hash、待提交 diff hash、full-gate 日志 hash。
- 当前状态段落不能残留 `pending`；历史 disposition 可以保留历史措辞，
  但必须有更晚的 closed disposition 覆盖。
- 每个 item 收口后记录：复审轮数、full gate 次数、每轮 finding 类型、
  “哪一条 Rule Card 状态能提前抓到它”，据此更新 Rule Card/矩阵/playbook。
- design review、WIP review、closure review 分开归档并明确标签；WIP 复审
  不能当收口证据。每个 P1 都必须归因到一条状态轴或 producer 依赖。

## 7. 计划编排

- 先解依赖再做垂直切片：例如 class 4 layout 前先确认/完成共享 layout resolver，
  所有 class 接管完成后再删除旧 producer；不要靠删除旧 producer 来逼出 layout。
- 开始 slice 前先过 §1.2 closure dependency gate；依赖未完成时，PLAN 当前
  item 应转去依赖项，或明确标 blocked/split，不能把“不能收口”留给复审阶段。
- 每个 slice 有明确 exit criteria 和 residual；slice 之间可以只跑定向测试，
  最终冻结代码树再跑一次全量。
- 当前大任务在 PLAN 的当前主任务块只写：本步只做、完成判据、禁止、下一步；
  详细矩阵/消费者证据放 item 文档并在 PLAN 链接。

## 8. 模板

### Task card

```text
id / profile:
标题:
输入/需求:
observed / current:
expected / target:
scope / non-goals:
acceptance fixture(s):
baseline gate:
closure dependencies:       （producer/class/metadata/cache 依赖；缺依赖时的 boundary）
semantic rule card:         （状态轴、判定表、unknown 传播、negative controls）
design review artifact:     （设计复审路径；无则说明不需要的理由）
variant matrix:             （引用具体表格）
consumer inventory:         （逐消费者列出）
shared mechanism:           （输入→错误→共同机制→消费者）
要删除的旧实现:
review artifact:            （归档路径）
residual risks:
```

### 矩阵行

| 变体 | 当前 | 期望 drivers | 期望 condition/stats | 期望 resolution/claim | 处理 |
|---|---|---|---|---|---|
|  |  |  |  |  | fix / boundary / residual |

### Semantic Rule Card

```text
输入事实: nodes / edges / metadata
状态轴: ...
判定表: 状态 -> 结果 -> 依据 -> 正向测试 -> 负例/控制
unknown/缺失传播: ...
producer preconditions: fact -> producer -> missing 处理
negative-space controls: ...
```

矩阵行只负责残余变体；Rule Card 负责判定函数本身。两者必须交叉引用。

### Process Reflection Card

```text
item / slice / predicate:
trigger: consecutive_p1 | new_axis | no_progress | attempts_exhausted
attempts（轮次/证据路径）:
failed gate / artifact / state row:
process root cause（流程而非代码）:
proposed change（只改一个 gate/artifact）:
expected improvement metric:
baseline tag / rollback command:
decision: fix_code | update_process | dependency | rehome
owner / deadline:
ledger reflection event: seq / hash
```

## 9. 反模式

```text
只修 reviewer 的最小复现，不做同类变体矩阵
把“症状矩阵”当成“判定状态表”，靠复审轮次补语义轴
在同一个 tri-state guard 被连续打回后继续加特判，不做两击重设计
slice 的 closure 依赖 producer 未完成，却先写 query 层补丁并宣称可收口
删除 legacy fallback 早于对应 typed class/producer 覆盖
把 WIP review 的 WIP acceptable 当成 closure/full-gate 证据
design review 缺失却直接进入实现
在多个调用点分别补条件，不收敛共享机制
为了快速通过而 skip/xfail/刷新 golden
每个小改动都跑一遍 full gate 或每个 P2 文档 typo 都开一轮 review
没有核对冻结 patch/tree/log hash 就引用旧 gate 日志
把 residual boundary 写成 closed/verified
```

这份 playbook 本身也按 `docs/INDEX.md` 登记，并由
`tools/check_docs.py --strict` 检查链接和索引。
