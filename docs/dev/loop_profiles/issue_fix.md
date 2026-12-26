# Profile — issue_fix

Parent: [dev_loop](../dev_loop.md)
Config:

```text
require_repro: true
require_plan: true
require_tests: true
require_regression_test: true
allow_arch_change: false
human_approval: false
delete_old_implementation: required
max_iterations: 3
```

## 1. 适用

```text
已有错误输出
可写成 failing reproducer
预期行为明确
```

不适用：

```text
只是新增能力 -> new_feature
需要换架构才能修 -> 先走 arch_update，或在 PLAN 中明确升级
```

## 2. Stage 0 入口

必须写 issue card：

```text
输入（最小 RTL/命令/快照）
observed（错误输出）
expected（正确输出）
scope / non-goals
failing reproducer 命令
baseline gate
```

没有 failing reproducer，不能进入 Stage 1。

## 3. Stage 1 baseline

```text
1. 运行 reproducer，记录实际 graph/query/JSON
2. 运行 full gate，记录基线
3. 找同类输入，确认不是单例
```

## 4. Stage 2 根因

必须写：

```text
输入 -> 错误输出
错误输出 -> 共同机制
共同机制 -> 受影响消费者
为什么只修一个调用点不够
```

同类错误在多个消费路径存在，必须收敛到共享 resolver；否则 G1 不通过。

## 5. Stage 3 可修复性证明

允许：

```text
隔离 harness
旧/新对照
语义 AST 探针
最小 prototype（默认关闭）
```

禁止：

```text
把 prototype 当最终修复
用 expected-diff 让错误不报
用 golden refresh 掩盖不完整覆盖
```

## 6. Stage 4/5 根修复

```text
先更新受影响的契约（如有）
再改唯一实现
删除旧路径/特调/白名单
补 regression test（revert 后必须失败）
一次性 golden 迁移（有 diff 证据）
```

不允许只加分支不删旧路径。

## 7. Stage 6 验收

```text
A. failing reproducer 变 pass
B. 同类扩展 fixture pass
C. regression test 在 revert 后 fail
D. full canonical gate 绿
E. 没有新增 skip/xfail 掩盖
F. 契约/cache/snapshot 版本一致
G. 独立 review 无 P0/P1
```

## 8. 重试/失败

```text
max_iterations: 3
每次失败必须记录：
  - 哪个 gate 失败
  - 根因判断是否被推翻
  - 下一步是改实现还是回 Stage 2
超过 3 次 -> STOP，重新评估根因/架构
```

不能靠“再试一次”绕过可行性问题。

## 9. 退出条件

```text
issue card 的输入 -> expected 实际通过
旧实现/补丁已删除
regression test 锁定
PLAN/CLAIMS/review 归档
```

## 10. 当前示例

```text
P211.4e always generate scope
P211.5 dynamic element + user-call
P211.6 duplicate mapper removal
```

这些必须先把 4 个 strict xfail 转 pass，才能关闭原始 issue。
