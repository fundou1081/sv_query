# DEV LOOP — 通用变更循环（profile-driven）

Date: 2026-12-13
Status: active process contract
Applies to: issue fix, new feature, architecture update
Profiles: [issue_fix](loop_profiles/issue_fix.md),
[new_feature](loop_profiles/new_feature.md),
[arch_update](loop_profiles/arch_update.md)
Companions: [PLANNING_DISCIPLINE](PLANNING_DISCIPLINE.md),
[CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md),
[SEMANTIC_CONTRACTS](SEMANTIC_CONTRACTS.md),
[REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md)

## 0. 结论

**一个通用 loop 引擎 + 三个轻量 profile；不要写三套完整独立循环。**

```text
共同部分：识别 -> 上下文 -> 计划 -> 执行 -> 验证 -> 重试/回退 -> 记录
差异部分：profile 决定需要什么产物、什么门禁、几次重试、是否允许架构变更
```

三类 profile：

```text
new_feature   新增能力
issue_fix     修复缺陷
arch_update   架构调整
```

早期只把差异放进 profile 配置和钩子；等状态机、权限、验证、失败策略真的分叉，
再把 profile 升级成独立 loop。

## 1. 为什么不是三套 loop

三类事情本质相同：

```text
识别任务类型 -> 收集上下文 -> 制定计划 -> 执行变更
-> 验证 -> 失败回退/重试 -> 记录结果
```

如果现在写三套完整流程：

```text
80% 内容重复
改一处要同步三处
agent 会选错 loop
review 标准漂移
```

所以：

```text
一个引擎：状态机、重试、日志、门禁、产物格式
三个 profile：目标、必需产物、允许的变更、重试上限、人工确认
```

## 2. 通用引擎

```text
IDENTIFY  识别任务类型 + 固定目标/范围/验收
CONTEXT   收集代码、契约、baseline、历史证据
PLAN      写计划：根因/设计/架构方案，删除项，验收
EXECUTE   做最小可验证改动
VERIFY    跑验收 + 兼容 + gate（中间轮定向/静态；最终冻结树 full gate）
  |-- pass -> RECORD
  |-- fail -> RETRY（未超预算）
  |-- fail -> REFLECT/STOP（超预算、两轮同 P1、无进展或高风险）
REFLECT   流程反思；必要时用 baseline tag 备份流程、只改一个 gate、复审/测量
  |-- 改善 -> RETRY
  |-- 无改善 -> ROLLBACK/STOP
RECORD    归档证据、清理临时物、更新 PLAN/CLAIMS
```

每次 run 必须有：

```text
profile
task card
baseline
plan
diff/证据
verification log
decision/record
iteration count
```

概念入口：

```python
run_loop(profile="new_feature", input=...)
run_loop(profile="issue_fix", input=...)
run_loop(profile="arch_update", input=...)
```

本轮只定义流程契约；是否实现成代码工具由 PLAN 决定。

## 3. Profile 配置

| 字段 | new_feature | issue_fix | arch_update |
|---|---|---|---|
| goal | 新增能力 | 修复缺陷 | 架构调整 |
| require_repro | false | **true** | false |
| require_plan | true | true | true |
| require_tests | true | true | true |
| require_regression_test | false | **true** | true |
| require_adr | false | false | **true** |
| require_migration_plan | false | false | **true** |
| allow_arch_change | false | false | **true** |
| human_approval | false | false | **true** |
| delete_old_implementation | 可选 | **必须** | **必须** |
| max_iterations | 5 | 3 | 8 |

Profile 只放差异，不复制引擎阶段。每个 profile 文档必须回答：

```text
Stage 0 需要什么入口产物
Stage 2 需要证明什么机制
Stage 3 什么算“可成立”
Stage 5 必须删除什么
Stage 6 的 E2E 验收是什么
失败时何时重试、何时停
```

## 4. 三条硬标准

### 4.1 不特调

禁止按症状形状分支：

```text
if 这个 edge/表达式/模块/信号形状 -> 走新路径，否则走 legacy
```

允许的条件是语义能力边界：

```text
类型未知 -> 显式 unknown
不支持的能力 -> 显式 COARSE/unknown/no-plan
```

判断句：

> 删掉这个 `if` 后，同一类输入仍应正确；否则它是在按症状特调。

### 4.2 不打补丁

禁止：

```text
调用点 prefix/suffix
只给单个 extractor 传 ctx
复制一份 scope/name/type/layout 解析
旧 producer 旁边再加 producer
用 expected-diff / policy table 让已知错误不报错
用 env flag / oracle 让旧路径永久兜底
```

临时脚手架必须有删除阶段、验收证据和 owner；否则就是补丁。

### 4.3 兼容已有测试

已有测试是兼容性护栏：

```text
最终冻结树 full canonical gate 绿（中间修复轮按 Stage 6 门禁分层跑定向/静态验证）
行为有意改变 -> 先更新契约，再更新测试/golden，并留 diff 证据
禁止 skip/xfail/删测试/降低断言来“通过”
临时 xfail 必须登记 PLAN，并在根本修复完成时清零
```

## 5. 阶段详情

### Stage 0 — IDENTIFY

通用产物：task card。

必须写清：

```text
id / 类型
输入（最小 RTL/命令/快照/需求）
observed 或 current capability
expected 或 target capability
scope
non-goals
acceptance fixture
baseline gate
```

Profile 差异：

```text
issue_fix   必须有 failing reproducer
new_feature 必须有 capability gap + 使用场景 + API/JSON 目标
arch_update 必须有当前/目标架构 + ADR 草案
```

### Stage 1 — CONTEXT / BASELINE

```text
1. 读相关契约与设计文档
2. 记录 full gate 基线
3. 记录最小输入的实际输出/指标
4. 找历史 review、CLAIMS、KNOWN_LIMITATIONS
5. 列出受影响消费者
```

外部项目记录 pinned commit、filelist、命令、关键 JSON。

### Stage 2 — ANALYSIS

多变量语义修复先按 [REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md) 写变体矩阵和
consumer inventory，再进入实现。

必须写出四段：

```text
输入/需求 -> 当前错误/缺口
错误/缺口 -> 哪一层共同机制
共同机制 -> 哪些消费者/路径
为什么只改一个调用点/模块不够
```

Profile 差异：

```text
issue_fix   根因：共同机制
new_feature 设计缺口：能力应放在哪一层
arch_update 架构耦合：为什么旧结构无法承载
```

没有机制/缺口结论，不能进入 Stage 3。

### Stage 2.1 — SEMANTIC RULE CARD / DEPENDENCY GATE (2026-12-15)

多变量、tri-state/unknown、跨节点/边/ownership 或跨 consumer 的语义 slice，
进入 Stage 3 前必须先产出：

```text
Semantic Rule Card（[REPAIR_PLAYBOOK] §1.1）:
  输入事实 / 状态轴 / 判定表 / unknown 传播 / producer preconditions
closure dependency（§1.2）:
  依赖的 producer/class/metadata/cache，以及缺依赖时能关闭的 slice
negative-space controls:
  补集、非重叠、缺 metadata、edge-kind、top-level/nested 边界
```

设计复审（[REPAIR_PLAYBOOK] §4.1 / [CODE_REVIEW_PROTOCOL] §3.2）先审这张表，
再进入实现。没有状态表或 closure 依赖未满足，不能进入 Stage 3，也不能
开始一个无法收口的 slice。

### Stage 3 — FEASIBILITY

目的：证明方案**可以成立**，不是证明“这个 case 能过”。

允许形式：

```text
隔离分支 / test harness / shadow compare / 只读 prototype
手工 fixture 对照 / 旧新 diff / 语义 AST 探针
```

要求：

```text
1. 不默认开启
2. 不进入生产主路径
3. 不改公共契约
4. 明确 success/failure criteria
5. 能证明“换一种实现可以正确”，不是“绕开旧实现”
```

Profile 差异：

```text
issue_fix   可修复性证明：根因可被正确表达
new_feature vertical slice：最小能力可端到端成立
arch_update  old/new parity 或 ablation：新架构可承载旧能力
```

### Stage 4 — DECIDE

产物：root/design decision，写入 PLAN 或设计文档。

至少包含：

```text
唯一实现放在哪
哪些旧代码/旧 producer/旧分支将被删除
契约变化（schema/version/unknown/兼容矩阵）
迁移顺序
验收矩阵（E2E，不只单测）
Rule Card / design review artifact
回滚/兼容策略
```

判定“根本”：

```text
1. 删除旧实现后，新实现仍正确
2. 不依赖输入形状白名单
3. 不增加第二份核心解析实现
4. 未知输入有显式语义
5. 契约与实现方向一致
```

### Stage 5 — EXECUTE

顺序固定：

```text
1. 先改契约（如果语义/版本变化）
2. 再改唯一实现
3. 删除旧实现/白名单/特调/临时开关
4. 更新测试与 golden（一次性，有 diff 证据）
5. 更新 cache/snapshot/version
```

要求：

```text
一个语义只有一份实现
删掉的代码比新增的分支更重要
不保留“以防万一”的 legacy 兜底
临时开关必须有删除项和 deadline
```

禁止同一 commit：

```text
加新 pass + 保留旧 pass + env 二选一
加白名单 + 只测白名单内 case
改契约 + 不更新消费方
```

### Stage 6 — VERIFY

必须同时满足：

```text
A. task card 的 acceptance fixture 通过
B. 同类扩展 fixture 通过（不只一个特例）
C. 最终冻结树 full canonical gate 绿（中间修复轮按 Stage 6.1 门禁分层跑定向/静态；最终收口必须全量）
D. opensource suite 按既定口径绿
E. 临时 xfail/skip 清零或有明确 PLAN 例外
F. 契约文档与实现一致
G. 独立 review 无 P0/P1
H. cache/snapshot 兼容矩阵有测试
I. Semantic Rule Card 的每个状态行都有测试/control 或明确 residual
```

验收证据必须包含：

```text
命令
输入
实际输出
与 expected 的对照
```

不能只写“测试通过”。

### Stage 6.1 — 门禁分层（2026-12-15）

```text
中间修复轮（finding 修复/批处理）：
  目标测试 + 受影响回归 + static gates
  （scanner/CRAP/docs/plan/fingerprint，按改动面另跑 mypy/ruff）
  不重复跑完整 canonical

中间 delta 独立复审：
  核对冻结 patch/tree hash 与 full-gate 日志；
  独立跑目标/受影响测试与 static gates；
  复现原失败、验证新行为。
  可以引用冻结树的 full-gate 日志，不要求每轮重复全量。

最终收口/发布前：
  对最终冻结树跑一次完整 `bash tools/run_gates.sh`；
  此后不得再改代码/测试/工具；docs/claims/review artifact 收口修订
  按 RELEASE_DISCIPLINE 例外处理（不重跑全量，须 docs/static + addendum）；
  代码/测试/工具若修改则重新冻结并重跑。
```

P0/P1 的根因修复仍必须独立复审并关闭；分层只减少重复全量，不减少复审或复现责任。
WIP review 必须显式标 `WIP`，不能当 closure/full-gate 证据。同一判定连续两轮
出现 P1 或出现新语义轴时，按 [REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md) §4.3
停止补丁、重写 Rule Card/依赖并重新设计复审。细则见
[TESTING.md](../../TESTING.md) 的「门禁分层」与
[CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md) §6.1。

### Stage 6.2 — REFLECT (process-level, 2026-12-15)

出现 §0.2 的反射触发条件时，停止继续加代码/特判，按
[REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md) §0.2 写 Process Reflection Card，并选择：

- 执行问题：回到当前 item 修代码，不改流程；
- 流程问题：建立流程 baseline tag，只改一个 gate/artifact，做 design/process
  review，应用后对比预期指标；
- 依赖问题：blocked/split/rehome，转去补 producer/typed layout；
- 无改善或超过两轮：回退到 baseline tag，保留失败记录。

流程文档改动必须记录在 [REPAIR_PLAYBOOK](REPAIR_PLAYBOOK.md) §0.3 的版本表，
并保留可比较的 Git tag；不以 Markdown 副本作为唯一备份。review、reflection、
process-update 事件通过 `tools/process_ledger.py` 追加到
`docs/dev/PROCESS_LEDGER.jsonl`；open marker 由 `check` 机械拦截。

### Stage 7 — RECORD / CLOSE

```text
PLAN 状态更新
CLAIMS 登记
INDEX/review artifact 归档
临时 harness/flag/oracle 删除或登记删除项
残留风险写入 KNOWN_LIMITATIONS
```

关闭时必须回答：

```text
这个变更删除了什么旧实现？
还有哪些路径没有覆盖？
下一个 agent 如何验证它没有退化？
```

## 6. 决策门禁

```text
G0 没有 baseline/reproducer/capability gap，不许改代码
G0.5 没有 Semantic Rule Card / closure dependency 结论，或 slice 依赖的
     producer/class 未就绪，不许进入实现；只能 split/block/rehome
G1 没有共同机制/设计缺口/架构耦合结论，不许进入 feasibility
G2 feasibility 不成立，不许进入根实现
G3 方案仍依赖白名单/特调/双 producer，不许实施
G4 验收只覆盖特例，不许关闭
G5 arch_update 没有 ADR/迁移/回滚/人工确认，不许实施
G6 多次失败后没有流程反思记录，或改了流程却没有 baseline/回退方案，不许继续扩大范围
```

## 7. 反模式清单（review 必查）

```text
[ ] 新增按 edge/表达式/模块形状的 if
[ ] 新增 _attach_special / special_case / fallback
[ ] legacy pass 需要知道新 pass 的 predicate
[ ] 新路径只在 env flag 下运行，默认旧路径
[ ] 同一语义两份 resolver/compiler/layout
[ ] expected-diff / policy table 让已知差异不报错
[ ] golden refresh / skip / xfail 让测试变绿
[ ] 契约仍描述旧行为
[ ] cache/snapshot 版本没随 schema 变化
[ ] 验收只看单测
[ ] arch_update 没有删除旧实现/回滚方案
```

任一项存在，review 不能 PASS。

## 8. 临时方案规则

```text
1. 明确标注 TEMPORARY
2. 默认关闭，或只在 tests/harness 启用
3. 不写进公共契约
4. PLAN 中有删除项和依赖阶段
5. 最终验收包含“临时开关已删除”
```

P214 的 `is_target_edge`、legacy skip、`SVQ_P214_LEGACY_ORACLE`
是临时方案；P215 的验收明确要求删除它们。

## 9. 契约与架构更新

允许更新契约/架构，但必须显式：

```text
1. 写旧契约
2. 写新契约
3. 写兼容矩阵（旧输入/旧快照/旧 cache 如何失败或降级）
4. 更新所有消费者
5. 加版本（schema/version/cache）
6. 加兼容测试
```

常见允许项：

```text
snapshot v1 -> v2
cache version bump
endpoint unknown/COARSE 重定义
删除 legacy producer
架构替换
```

不允许：

```text
代码先改，契约以后再说
只改 writer，不改 reader/兼容测试
把“未知 kind”静默当 None
```

## 10. Task card 模板

```markdown
## Task Card

- id:
- profile: new_feature | issue_fix | arch_update
- 标题:
- 输入/需求:
- observed / current:
- expected / target:
- scope:
- non-goals:
- acceptance fixture:
- baseline gate:
- 机制/缺口/架构分析:
- 受影响消费者:
- 涉及契约:
- feasibility 证明:
- 根本方案:
- 要删除的旧实现:
- 验收矩阵:
- review artifact:
- 残留风险:
```

Profile 专属模板见 [loop_profiles/](loop_profiles/)。

## 11. Agent 开工检查

```text
[ ] 读了 dev_loop.md 和对应 profile
[ ] 选了 profile，不混用
[ ] 写了 task card
[ ] 建立 baseline/复现/能力缺口
[ ] 写 Semantic Rule Card（tri-state/多 consumer/新轴时）
[ ] 写 closure dependency 并确认 slice 可收口
[ ] 找到共同机制/设计缺口/架构耦合
[ ] 做 design review（如适用）
[ ] 做 feasibility，不直接改默认路径
[ ] PLAN 写根修复项，包含删除项
[ ] 验收包含 E2E
[ ] 独立 review
[ ] 临时物清理或登记
[ ] 多次失败时已做流程反思；流程改动有 baseline tag/回退与改善指标
```

基线命令（中间修复轮：定向/静态；最终收口：全量）：

```bash
# 中间修复轮：目标/受影响测试 + static gates
python3 -m pytest <targeted tests> -q -p no:randomly
python3 tools/check_semantic_regex.py
python3 tools/check_crap.py
python3 tools/check_docs.py --strict
python3 tools/check_plan.py
python3 tools/process_ledger.py check
python3 tools/check_graph_fingerprint.py --check

# 最终收口/发布前：对最终冻结树只跑一次完整 canonical
bash tools/run_gates.sh
```

外部验收（GPGPU）：

```bash
python3 tools/gpgpum_corpus.py smoke --dir /tmp/gpgpum-corpus
```

## 12. 失败模式

| 失败模式 | 正确处理 |
|---|---|
| 只修一个调用点 | 回 Stage 2 找共同机制 |
| 测试绿但 issue 没修 | 回 Stage 0 重写 acceptance |
| 新路径只覆盖白名单 | 拒绝，回 Stage 4 |
| 旧路径不能删 | 根方案未成立，不要伪装完成 |
| 契约与实现冲突 | 先改契约，再改代码 |
| 临时开关留下 | 不关闭 |
| 需要改很多测试 | 先判断是契约变化还是掩盖回归 |
| feature 无 acceptance | 回 Stage 0 |
| arch 无 migration/rollback | 回 Stage 4 |

## 13. 什么时候拆成独立 loop

满足任一条件再拆：

```text
1. 状态机明显不同（审批/迁移/回滚节点）
2. 权限/风险不同
3. 验证方式不同（验收测试 vs 复现 vs ADR/迁移验证）
4. 失败策略不同
5. 不同团队独立演进且接口稳定
```

拆分后仍保留：

```text
docs/dev/dev_loop.md       唯一引擎
docs/dev/loop_profiles/*   轻量 profile
```

不允许三个平级权威各自定义流程。

## 14. 当前项目映射

```text
P211.4e / P211.5 / P211.6   issue_fix
P215 root typed replacement  arch_update
后续新增 CLI/查询能力        new_feature
```

P214 是 issue_fix 的“可修复性证明”阶段：它证明根因可被 typed 模型表达，
但不是最终实现；P215 用 arch_update profile 做唯一 producer 根替换。

## 15. 与其它文档的关系

```text
AGENTS.md                  入口与硬边界
PLAN.md                    唯一计划源（当前项写目的/验收）
PLANNING_DISCIPLINE.md     计划格式、目的、replan
dev_loop.md                本文件：通用引擎
loop_profiles/*            三类差异配置
CODE_REVIEW_PROTOCOL.md    独立审查
SEMANTIC_CONTRACTS.md      跨命令语义契约
P215_ROOT_TYPED_REPLACEMENT.md  当前架构根替换
```

dev_loop 管“怎么变”；PLAN 管“现在变什么”；契约管“什么算正确”。
冲突时先停下，更新契约与计划，不要用代码补丁绕过。
