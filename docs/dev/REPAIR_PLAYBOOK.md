# REPAIR PLAYBOOK — 矩阵先行的语义修复流程

> **Status**: active process contract (2026-12-15, P215.3.2d retrospective)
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

## 1. 先矩阵，后代码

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
- 如果共享机制还不存在，先建立它，再更新消费者；评审必须检查 consumer list。
- 不允许用 golden refresh、skip、xfail、policy table 掩盖变体差异。
- 新增/修改的 consumer 要同步进入测试矩阵，而不是只改主路径。

## 3. 正式冻结前做一次对抗预审

在自己跑完目标测试后、正式 freeze 前，增加一次“找反例”的只读检查：

- 按矩阵故意构造 cast、select、nested、mixed、negative、depth 变体；
- 回退修复后的 mutation/反事实检查：新回归应失败；
- 有独立 oracle 的地方（例如 Verilator/控制组）做差分；
- 可以请另一个只读 worker 做预审，但它不是正式 review 结论，
  仍然不能替代 P0/P1 的独立复审。

## 4. 批量修复、批量复审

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
  “哪一行矩阵能提前抓到它”，据此更新矩阵/playbook。

## 7. 计划编排

- 先解依赖再做垂直切片：例如 class 4 layout 前先确认/完成共享 layout resolver，
  所有 class 接管完成后再删除旧 producer；不要靠删除旧 producer 来逼出 layout。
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

## 9. 反模式

```text
只修 reviewer 的最小复现，不做同类变体矩阵
在多个调用点分别补条件，不收敛共享机制
为了快速通过而 skip/xfail/刷新 golden
每个小改动都跑一遍 full gate 或每个 P2 文档 typo 都开一轮 review
没有核对冻结 patch/tree/log hash 就引用旧 gate 日志
把 residual boundary 写成 closed/verified
```

这份 playbook 本身也按 `docs/INDEX.md` 登记，并由
`tools/check_docs.py --strict` 检查链接和索引。
