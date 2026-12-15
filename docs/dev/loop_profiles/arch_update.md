# Profile — arch_update

Parent: [dev_loop](../dev_loop.md)
Config:

```text
require_repro: false
require_plan: true
require_tests: true
require_regression_test: true
require_adr: true
require_migration_plan: true
allow_arch_change: true
human_approval: true
delete_old_implementation: required
max_iterations: 8
```

## 1. 适用

```text
替换 producer/consumer
改 graph/schema/version
改变语义边界
删除 legacy 实现
多阶段迁移
```

不适用：

```text
单点缺陷 -> issue_fix
纯新增能力且不动架构 -> new_feature
```

## 2. Stage 0 入口

必须写 ADR（架构决策记录）：

```text
当前架构
目标架构
为什么旧结构无法承载
影响范围
契约变化
迁移/回滚策略
验收矩阵
```

没有 ADR，不能进入 Stage 1。

## 3. Stage 1 baseline

```text
old/new 能力对照
full gate 基线
graph/snapshot 基线
性能/规模基线（如相关）
受影响消费者清单
```

## 4. Stage 2 架构分析

回答：

```text
旧架构的耦合点
为什么换实现而不是加分支
哪些旧代码必须删除
哪些契约必须更新
迁移顺序
```

## 4.1 Stage 2.1 Rule Card / closure dependency (2026-12-15)

多变量或 tri-state 语义架构切片，必须在 Stage 3 前按
[REPAIR_PLAYBOOK](../REPAIR_PLAYBOOK.md) §1.1/§1.2 写 Semantic Rule Card 和
closure dependency，并在实现前完成 design review（[REPAIR_PLAYBOOK](../REPAIR_PLAYBOOK.md) §4.1）。依赖的 producer/
class 未完成时，先转去依赖项或明确标 blocked/split；不得先写 query 侧补丁，
再在复审阶段解释为什么不能收口。

## 5. Stage 3 feasibility

```text
old/new parity 或 ablation
隔离分支/harness
证明新架构能承载旧能力
证明删除旧实现后仍正确
```

只证明“新路径能跑”不够；必须证明**旧路径可删除**。

## 6. Stage 4 决策

必须包含：

```text
唯一实现位置
旧实现删除清单
契约/版本变化
兼容矩阵
迁移阶段
回滚策略
Semantic Rule Card / design review artifact
human approval
```

G5：没有迁移/回滚/人工确认，不许实施。

## 7. Stage 5 实施

```text
1. 先改契约/版本
2. 实现唯一路径
3. 删除旧 producer/whitelist/fallback
4. 迁移 cache/snapshot
5. 一次性 golden + diff 证据
```

禁止长期双轨：

```text
env flag 二选一
legacy 兜底
policy table
```

## 8. Stage 6 验收

```text
A. old/new parity 或明确行为变更
B. 全量 E2E（GPGPU/scope/CLI）
C. 旧实现已删除
D. 契约/快照/cache 兼容矩阵通过
E. full gate 绿
F. 独立 review 无 P0/P1
G. 回滚方案可执行
```

## 9. 重试/失败

```text
max_iterations: 8
高风险/回滚失败 -> STOP，人工确认
不允许为了绿而保留双轨
```

## 10. 退出条件

```text
旧架构删除
唯一 producer 生效
契约/版本/兼容测试完成
E2E + review 通过
```

## 11. 当前示例

```text
P215 root typed graph replacement
P215.1 contract reset -> P211 scope roots -> P215.2 producer
-> P215.3 delete legacy -> P215.4 typed-first query
-> P215.5 snapshot v2 -> P215.6 E2E/review
```
