# Profile — new_feature

Parent: [dev_loop](../dev_loop.md)
Config:

```text
require_repro: false
require_plan: true
require_tests: true
require_regression_test: false
allow_arch_change: false
human_approval: false
delete_old_implementation: optional
max_iterations: 5
```

## 1. 适用

```text
新增 CLI/查询/能力
新增 JSON 字段或命令
新增分析能力
```

不适用：

```text
修复已有错误 -> issue_fix
必须换架构才能实现 -> arch_update
```

## 2. Stage 0 入口

写 feature spec：

```text
用户能力需求
输入/输出契约
API/JSON/capability 变化
non-goals
acceptance fixture（新能力）
兼容性要求
```

没有 capability gap 的基线输出，不能进入 Stage 1。

## 3. Stage 1 baseline

```text
1. 当前命令/能力缺什么，实际输出是什么
2. 现有命令是否可替代
3. full gate 基线
4. 受影响的 JSON_CONTRACT/capabilities/help
```

## 4. Stage 2 设计缺口

回答：

```text
能力应放在哪一层（core/CLI/session）
现有哪一层无法承载
是否会引入第二份语义实现
是否触碰现有契约
```

## 5. Stage 3 feasibility

```text
最小 vertical slice
默认关闭或仅测试启用
证明输入 -> 新输出可端到端成立
不破坏旧命令
```

## 6. Stage 4/5 实施

```text
先更新契约/JSON/help/capabilities
再实现唯一路径
新增 acceptance tests
旧行为 regression tests
文档同步
```

`allow_arch_change=false`：如果实现需要架构变更，停止并升级为 arch_update，
不要在 feature 里偷偷改架构。

## 7. Stage 6 验收

```text
A. 新能力 acceptance pass
B. 同类输入扩展 pass
C. 旧命令 regression pass
D. full canonical gate 绿
E. JSON_CONTRACT/capabilities/help 一致
F. 文档/INDEX/CLAIMS 更新
G. 独立 review（涉及 public contract 时）
```

## 8. 重试/失败

```text
max_iterations: 5
失败先判断是需求不清、设计缺口、还是实现错误
需求/设计问题回 Stage 0/2，不要靠重试
```

## 9. 退出条件

```text
新能力可用且可验证
旧能力无回归
契约/文档/capability 同步
无临时 flag 遗留
```
