# Planning discipline — PLAN 是意图载体，不只是任务清单

Date: 2026-12-12
Status: active; companion to [PLAN.md](../../PLAN.md) and [AGENTS.md](../../AGENTS.md)
Mechanical guard: `python3 tools/check_plan.py`

## 1. 为什么需要这份纪律

项目已经多次出现“计划项完成了，但用户的问题没动”：

```text
P213.1–P213.5.2 全绿
issue 仍未修复
P213.5.3 全图切换 19 failed
```

根因不是任务没写，而是任务只写“做什么”，没写“为什么做、做到什么算完成”。
本文件把“目的”和“当前主任务”提升为计划的一部分，防止：

```text
为了绿而做
把补丁当根因
把 shadow 当交付
把全图切换当第一步
```

## 2. PLAN 的唯一性

- `PLAN.md` 是所有代码修改计划的**唯一真相源**；`CURRENT_TODO.md` 只记录此刻上下文。
- 一个 id 只出现一次；状态只能是 `待做 / 进行中 / 已完成 / 阻塞 / 放弃`。
- 最多一个叶子项 `进行中`，且 `current item` 必须与树中该项的 content/status 完全一致。
- 父项可以整体 `进行中`；父项的子项全部完成/放弃后，父项才能 `已完成`。
- 不允许用 3 个以上短横线缩进；会被 `check_plan.py` 视为格式错误。

## 3. 每个当前阶段项必须写目的

当前阶段（P214、P211 未完成项）每个计划项末尾必须写：

```text
(目的: <为什么做 / 做到什么程度>)
```

好目的：

```text
P214.0 ... (目的: 先定义可验收切片与只读对照，不切运行行为)
P214.2 ... (目的: target 路径只保留 typed producer，legacy 对该路径关闭)
```

不合格目的：

```text
(目的: 做测试)          # 步骤，不是目的
(目的: 修 bug)          # 没有说明哪类输入/哪个机制
(目的: 让测试变绿)      # 目标错位
```

历史项不追溯；新增项一律带目的。

## 4. 当前主任务块

`current item` 下方必须有一个“当前主任务（每次开工先读）”块，至少包含：

```text
目的       本步改变什么，为什么必须现在做
本步只做   明确边界，防止顺手扩大
完成判据   可机械验证的条件
禁止       本步明确不能用的手段（skip/golden/全图切换/补丁）
下一步     下一项是什么
```

主任务块是**人读**的；`check_plan.py` 只校验计划项格式，不校验语义。
因此主任务块写错，机械门禁不会拦；这是贡献者/agent 的纪律责任。

## 5. 重新规划（replan）

允许 replan，但必须留下可追溯链：

```text
1. 旧项标 放弃，并在 content 写“被什么取代 / 为什么放弃”
2. 新计划写新的目的和完成判据
3. 相关决策写入 docs/dev，不只在对话里
4. CLAIMS 登记设计决策（如 C-212）
5. 不让旧项静默消失
```

本次 P213.5.3 → P214 的例子：

```text
P213.5.3 additive switch  放弃（19 failed；双 producer）
P214 vertical cutover     进行中（目标路径独占；legacy 只做 oracle）
```

## 6. 大切换必须先垂直切片

来自 P213.5.3 的教训，后续大迁移默认遵守：

```text
先定义一条可闭合路径
该路径只有一个 producer
legacy 只作为测试 oracle
target diff == 0 / non-target diff == 0
再逐路径扩展
最后才删除 legacy + golden 迁移
```

禁止：

```text
全图加一个 pass 然后观察
先刷 golden 再看测试
用 policy table 固化 legacy 偶然行为
把不同 issue（bit layout / scope）混成一个验收结论
```

## 7. 与其它纪律的关系

- AGENTS 铁律 14：语义/cache/session/verification 改动必须独立审查。
- AGENTS 铁律 16：根因修复，禁止调用点补丁、golden/skip 掩盖；
  修复流程按 [issue_fix_loop.md](issue_fix_loop.md) 的“先证可修、再做根修复”执行。
- `SEMANTIC_CONTRACTS`：一个语义只允许一份实现。
- 本文件只加计划纪律，不替代上述硬规则。
