# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验。
> **状态**: 0.3.17 已发布（PyPI/GitHub tag v0.3.17 -> 21691418）；0.3.16 为上一版。
> **最后更新**: 2026-12-16（P215.3.3c implementation WIP：DevEco worker 实现已合并；WIP review READY WITH CAVEATS P0=0/P1=0/P2=1（card wording 已修）；cache 5.16/graph 73；final gate/closure pending；当前项 P215.3.3c）

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P215.3.3c call-assign dst layout authority** `[前置: P215.3.3a, P215.3.3b]` `<进行中>`（implementation WIP；design review READY WITH CAVEATS P0=0/P1=0/P2=9；WIP review READY WITH CAVEATS P0=0/P1=0/P2=1；cache 5.16/graph 73；final gate/closure pending；task card [P215_3_3C_CALL_ASSIGN_LAYOUT.md](docs/dev/P215_3_3C_CALL_ASSIGN_LAYOUT.md)）
- **前置与选择**: P215.3.3b 已收口；P215.3.3c 的 P215.3.3a/b 前置均已完成，按计划顺序取 call-assign 路径缺口；实现已由 DevEco worker 完成并合并，WIP review READY WITH CAVEATS P0=0/P1=0/P2=1；final gate/closure 待做；P215.3.3d 前置也已满足但留作下一步；P215.4 final fallback deletion 仍被 3.2e/f/g 阻塞。
- **刚完成**: **P215.3.3b explicit unknown declaration layout** `<已完成>`（24 个回归；final frozen full gate 4135/0、126 deselected、35 subtests；C-246 verified；closure review READY WITH CAVEATS P0=0/P1=0/P2=1 at 12f369ec；final docs addendum READY P0=0/P1=0/P2=0 at 47ac1ff5；cache 5.15/graph 72；矩阵、规则卡、残余与复审见 [P215_3_3B_EXPLICIT_UNKNOWN.md](docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md)；P215.3.3a 保留在 [P215_3_3A_LAYOUT_RESOLVER.md](docs/dev/P215_3_3A_LAYOUT_RESOLVER.md)）
- **阶段结论**:
  - P214 是**可修复性证明**，不是最终架构：typed 路径能工作，但仍是
    `is_target_edge` 白名单 + legacy 双 producer。
  - P214.5–P214.7 已放弃，P212.4c–P212.5 一并放弃；根替换入口
    [P215_ROOT_TYPED_REPLACEMENT.md](docs/dev/P215_ROOT_TYPED_REPLACEMENT.md)。
  - P215.1 契约重置已完成：
    [P215_1_CONTRACT_RESET.md](docs/dev/P215_1_CONTRACT_RESET.md)。
- **端到端确认**:
  - GPGPU pinned corpus smoke：PASS（cta bus/control、l1d ev unknown/data）。
  - bit layout CLI：signed/zero/truncation 目标路径 PASS。
  - P211 scope matrix：**19 pass / 0 xfail**；root scope 行已收口，P211.6/P211.7 未完成前仍不宣称 issue 完成。
- **执行顺序（按前置）**:
  - P215.3.3b（已完成）→ **P215.3.3c**（当前）→ P215.3.3d → P215.3.2e → P215.3.2f → P215.3.2g → P215.4 → P215.5 → P215.6
  - P215.3.2e 前置：P215.3.3a/b/c/d；P215.3.2f 前置：P215.3.2e；P215.3.2g 前置：P215.3.2f
  - P215.3.3c 前置：P215.3.3a/b；P215.3.3d 前置：P215.3.3b（已满足，留待下一步）
  - P215.4 现标 **阻塞**；`stash@{0}`（c359d7fe…）中的 WIP query slice 不在 main，不算当前计划进展，也不能算闭环
  - 已做：P215.1、P215.2、P215.3.1、P215.3.2a-d、P215.3.3a、P215.3.3b、P215.4a、P215.4b（详见 [PLAN.md](PLAN.md)）
- **发布**: 0.3.17 已发布；tag `v0.3.17` -> `21691418`。
- **剩余产品叶子**:

  - P193.10（外部 trial users）
  - P194.5d（blocked，外部 benchmark）


## 📌 当前真实基线

```text
canonical:  4158 passed / 0 xfailed / 0 failed / 126 deferred / 0 unexecuted
cache:      5.16 / graph semantics 73 (P215.3.3c implementation WIP)
opensource: 121 passed / 5 skipped / 0 failed (2026-12-09 after P210.4; CVA6 + SPI/tlul skips)
```

- P213.1/P213.2/P213.3/P213.4/P213.5.1 共新增 111 个测试；canonical 3920 = 旧 3809 + 111，gate 实测（2026-12-12）。
  计数真相源：[docs/INDEX.md](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里)。
- 126 deferred = opensource suite（外部 corpus/tool 缺失时按 marker skip），不是 126 unexecuted；
- 计数真相源：[docs/INDEX.md](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里)。

## 🧭 产品边界

```text
主线：agent RTL 查询 + 客观 verify
```

- 42 core + 6 exp（exp 是 hidden 直接命令，不是 `svq exp` 命名空间）；
- coverage generation 暂不推进；RTL typo detection 属于独立项目；
- interactive debug（P62.2）no-go，不开发 UI/REPL；
- CDC 结论面已移除；clock_domain 仅作为 profile/dataflow 元数据；
- 外部 benchmark / 真实用户验证由 P194.5d / P193.10 承担。

## 🚫 不要再做的事

- 不要回到 `svq exp` 统一入口（已退役）；
- 不要用旧 `visualize` / `cdc` / `timing` / `sva` / `risk` 作为当前示例；
- 不要把 126 deferred 写成 unexecuted；
- 不要把 P212.4c 的 shadow graph + BitLayoutPolicy table 当最终架构（已由 P213
  typed endpoints 取代）；
- 不要再做“全图加一个 typed pass / 一次性 replace”的 P213.5.3 式切换；
  按 P214 垂直切片，先让目标路径只有 typed producer；
- 不要把 P214 与 P211 的 scope xfail 混成一个“issue 已修”的结论；
- 不要在未标定的 `trace impact` 风险分上做绝对风险声明；
- 禁止新增“按信号名猜 reset/clock/CDC/类型”的语义逻辑，除非 PLAN/CLAIMS 显式许可且扫描器上报。
