# ISSUE FIX LOOP — 修复流程（先证明可修，再做根本修复）

Date: 2026-12-13
Status: active process contract (简称 LOOP)
Applies to: every bug fix, semantic change, migration, or architecture change
Companions: [PLANNING_DISCIPLINE](PLANNING_DISCIPLINE.md),
[CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md),
[SEMANTIC_CONTRACTS](SEMANTIC_CONTRACTS.md)

## 0. 一句话

**先找到可修复方案，再进行根本性修复。**

```text
没有可修复性证明 -> 不进入生产实现
只有临时特调      -> 不算修复
有临时方案        -> 必须标记并最终删除
```

本文件不是建议，是修复流程的门禁。未来 agent 修改代码前必须先走 LOOP。

## 1. 三条硬标准

### 1.1 不特调

禁止为了让某个输入通过而识别“症状形状”：

```text
if 这个 edge 形状 -> 走新路径，否则走 legacy
if 这个模块名/文件名/信号名 -> 特殊处理
if 这个表达式形式 -> 单独 attach
```

允许的“条件”是**语义能力边界**，不是症状：

```text
类型未知 -> 显式 unknown
unpacked/dynamic 不支持 -> 显式 COARSE/unknown
合法输入没有证据 -> explicit no-plan
```

判断句：

> 如果删掉这个 `if`，同一类输入应该仍然正确；否则它就是在按症状特调。

### 1.2 不打补丁

禁止：

```text
调用点加 prefix/suffix
只给单个 extractor 传 ctx
复制一份 scope/name 解析
在旧 producer 旁边再加一个 producer
用 expected-diff 表让已知错误不报错
用 env flag / oracle 让旧路径继续兜底作为最终态
```

补丁与迁移脚手架的唯一区别：

```text
脚手架有明确删除阶段、验收证据和 owner；
补丁没有，且会永久留下。
```

### 1.3 兼容已有测试

已有测试是兼容性护栏，不是可以删除的障碍：

- 默认要求 full canonical gate 绿；
- 行为有意改变时，必须**先更新契约**，再更新测试/golden，并留下 diff 证据；
- 禁止用 skip/xfail/降低断言/删除测试来“通过”；
- 临时 xfail 必须登记 PLAN，并在根本修复完成时清零。

## 2. Loop 总览

```text
0 RECEIVE      收问题，固定输入/输出/范围
1 REPRODUCE    复现，建立 baseline，不改代码
2 ROOT CAUSE   输入 -> 错误输出 -> 共同机制 -> 受影响消费者
3 FIXABILITY   可修复性证明：最小实验/对照，不是最终实现
4 DECIDE       选择根本方案，列出要删除的旧实现和契约变化
5 ROOT FIX     单实现替换，删除旧路径，更新契约
6 ACCEPT       E2E 验收 + full gate + 独立 review
7 CLOSE        归档、清理临时物、更新 CLAIMS/PLAN

               失败/新证据
        ┌──────────────────────┐
        v                      │
   3 FIXABILITY ──> 4 DECIDE ──┘
```

## 3. 每阶段做什么

### Stage 0 — RECEIVE

产物：issue card（模板见 §8）。

必须写清：

```text
输入（最小 RTL/命令/快照）
observed（当前错误输出）
expected（正确输出）
scope（哪些路径/命令受影响）
non-goals（本 issue 不修什么）
acceptance fixture（可重复执行的验收）
```

不允许用“图不对/查询有问题”作为问题描述。必须能落到具体信号、边、位、scope 或 JSON 字段。

### Stage 1 — REPRODUCE

产物：失败测试或只读探针 + baseline 记录。

要求：

```text
1. 可重复、确定性
2. 不改生产代码（除测试 fixture/探针）
3. 记录当前 full gate 基线
4. 记录最小输入的 graph/query 实际输出
```

如果是外部项目（如 GPGPU corpus），记录 pinned commit、filelist、命令和关键 JSON。

### Stage 2 — ROOT CAUSE

必须写出四段：

```text
输入 -> 错误输出
错误输出 -> 哪一层共同机制
共同机制 -> 影响哪些消费者/路径
为什么只修一个调用点不够
```

同时列出：

```text
受影响 extractor / builder pass / consumer
是否存在重复实现
涉及哪些契约（endpoint/precision/snapshot/scope/cache）
哪些测试目前锁定了旧行为
```

没有共同机制结论，不能进入 Stage 3。

### Stage 3 — FIXABILITY（可修复性证明）

目的：证明**根因可以被正确表达**，不是证明“这个 case 能过”。

允许的形式：

```text
隔离分支 / 测试 harness / shadow compare / 只读 prototype
手工 fixture 对照
旧图 vs 新图的 diff 证据
语义 AST 探针
```

要求：

```text
1. 不默认开启
2. 不进入生产主路径
3. 不改契约
4. 明确 success/failure criteria
5. 能证明“换一种实现可以正确”，而不是“绕开旧实现”
```

禁止：

```text
把 prototype 直接变成默认路径
用 expected-diff 例外让 prototype 通过
用 golden 刷新掩盖不完整覆盖
```

Stage 3 结束时必须明确：

```text
可行 / 不可行 / 需要缩小范围
```

不可行就停下来重定义问题或架构，不要降级成补丁。

### Stage 4 — DECIDE（选择根本方案）

产物：root-fix decision，写入 PLAN 或设计文档。

至少包含：

```text
唯一语义实现放在哪
哪些旧代码/旧 producer 将被删除
哪些调用点/分支/白名单会消失
契约变化（schema/version/unknown/兼容矩阵）
迁移顺序（先修什么，后切什么）
验收矩阵（E2E，不只单测）
回滚/兼容策略
```

判定一个方案是否“根本”：

```text
1. 删除旧实现后，新实现仍正确
2. 不依赖输入形状白名单
3. 不增加第二份 scope/name/type/layout 实现
4. 未知输入有显式语义
5. 契约与实现方向一致
```

不满足就回到 Stage 3，不要进入 Stage 5。

### Stage 5 — ROOT FIX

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

禁止在同一 commit 里：

```text
加新 pass + 保留旧 pass + 用 env 二选一
加白名单 + 只测白名单内 case
改契约 + 不更新消费方
```

### Stage 6 — ACCEPT

必须同时满足：

```text
A. issue card 的 acceptance fixture 通过
B. 同类输入的扩展 fixture 通过（不只一个特例）
C. full canonical gate 绿
D. opensource suite 按既定口径绿
E. 临时 xfail/skip 清零或有明确 PLAN 例外
F. 契约文档与实现一致
G. 独立 review 无 P0/P1
H. cache/snapshot 兼容矩阵有测试
```

验收证据必须包含：

```text
命令
输入
实际输出
与 expected 的对照
```

不能只写“测试通过”。

### Stage 7 — CLOSE

产物：

```text
PLAN 状态更新
CLAIMS 登记
INDEX/review artifact 归档
临时 harness/flag/oracle 删除或登记删除项
残留风险写入 KNOWN_LIMITATIONS
```

关闭时必须回答：

```text
这个修复删除了什么旧实现？
还有哪些路径没有覆盖？
下一个 agent 如何验证它没有退化？
```

## 4. 决策门禁

### G0 — 没有复现，不许改代码

### G1 — 没有共同机制，不许进入可修复性证明

### G2 — 可修复性证明不成立，不许进入根修复

### G3 — 根方案仍依赖白名单/特调/双 producer，不许实施

### G4 — 验收只覆盖特例，不许关闭 issue

## 5. 反模式清单（review 必查）

```text
[ ] 新增了按 edge/表达式/模块形状的 if 分支
[ ] 新增了 _attach_special / special_case / fallback 函数
[ ] legacy pass 需要知道新 pass 的 predicate
[ ] 新路径只在 env flag 下运行，默认仍走旧路径
[ ] 同一语义有两份 resolver/compiler/layout 实现
[ ] 用 expected-diff / policy table 让已知差异不报错
[ ] 用 golden refresh / skip / xfail 让测试变绿
[ ] 契约仍描述旧行为，代码已改变
[ ] cache/snapshot 版本没有随 graph schema 变化
[ ] issue 验收只看单测，没有 E2E
```

出现任一项，review 不能判 PASS。

## 6. 临时方案规则

临时方案可以存在，但必须满足：

```text
1. 明确标注 TEMPORARY
2. 默认关闭，或只在 tests/harness 中启用
3. 不写进公共契约
4. PLAN 中有删除项和依赖阶段
5. 最终修复的 acceptance 包含“临时开关已删除”
```

P214 的 `is_target_edge` + legacy skip + `SVQ_P214_LEGACY_ORACLE`
就是临时方案：它证明了可修复性，但不是最终架构；P215 的验收明确要求删除它们。

## 7. 契约与架构更新

允许更新契约，甚至允许架构更新，但必须显式：

```text
1. 写出旧契约
2. 写出新契约
3. 写出兼容矩阵（旧输入/旧快照/旧 cache 如何失败或降级）
4. 更新所有消费者
5. 加版本（schema/version/cache）
6. 加兼容测试
```

常见允许项：

```text
snapshot v1 -> v2（新增 endpoint kind）
cache version bump（graph shape 变化）
endpoint unknown/COARSE 语义重定义
删除 legacy producer
```

不允许：

```text
代码先改，契约以后再说
只改 writer，不改 reader/兼容测试
把“未知 kind”静默当 None
```

## 8. Issue Card 模板

```markdown
## Issue Card

- id:
- 标题:
- 输入:
- observed:
- expected:
- scope:
- non-goals:
- acceptance fixture:
- baseline gate:
- 根因:
- 共同机制:
- 受影响消费者:
- 涉及契约:
- 可修复性证明:
- 根本方案:
- 要删除的旧实现:
- 验收矩阵:
- review artifact:
- 残留风险:
```

## 9. Agent 开工检查

每次修复开始前：

```text
[ ] 读了 issue_fix_loop.md
[ ] 读了 SEMANTIC_CONTRACTS / 相关设计文档
[ ] 写清 issue card
[ ] 复现并记录 baseline
[ ] 找到共同机制，而不是只修一个调用点
[ ] 先做可修复性证明
[ ] 再写 PLAN 的根修复项
[ ] 根修复包含删除项
[ ] 验收包含 E2E
[ ] 独立 review
```

命令基线：

```bash
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
bash tools/run_gates.sh
python3 tools/check_plan.py
python3 tools/check_docs.py --strict
```

外部验收（如涉及 GPGPU）：

```bash
python3 tools/gpgpum_corpus.py smoke --dir /tmp/gpgpum-corpus
```

## 10. 失败模式

| 失败模式 | 正确处理 |
|---|---|
| 只修了一个调用点 | 回到 Stage 2，找共同机制 |
| 测试绿但 issue 没修 | 回到 Stage 0，重写 acceptance |
| 新路径只覆盖白名单 | 拒绝，进入 Stage 4 |
| 旧路径不能删 | 说明根方案还没成立，不要伪装完成 |
| 契约与实现冲突 | 先改契约，再改代码 |
| 临时开关留下 | 不关闭 issue |
| 需要改很多测试 | 先判断是契约变化还是掩盖回归 |

## 11. 示例：P214 -> P215

```text
P214 = Stage 3 可修复性证明
  typed endpoint + compiler + narrow target cutover
  证明：位布局可以由 typed 模型正确表达

P214 的问题：
  is_target_edge 白名单
  legacy skip list
  双 producer
  special attach
  env oracle

P215 = Stage 4/5 根本修复
  唯一 producer
  删除 whitelist/target_cutover/bit_expansion 生产
  先修 P211 scope 根因
  snapshot v2 + 契约同步
  E2E acceptance
```

## 12. 与其它文档的关系

```text
AGENTS.md                 入口与硬边界
PLAN.md                   唯一计划源（当前项写目的/验收）
PLANNING_DISCIPLINE.md    计划格式、目的、replan
issue_fix_loop.md                   修复流程与根因门禁
CODE_REVIEW_PROTOCOL.md   独立审查
SEMANTIC_CONTRACTS.md     跨命令语义契约
P215_ROOT_TYPED_REPLACEMENT.md  当前架构根替换
```

LOOP 管“怎么修”；PLAN 管“现在修什么”；契约管“什么算正确”。
三者冲突时：先停下，更新契约与计划，不要用代码补丁绕过。
