# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验。
> **状态**: 0.3.17 已发布（PyPI/GitHub tag v0.3.17 -> 21691418）；0.3.16 为上一版。
> **最后更新**: 2026-12-15（P215.4b 收口：20 tests、full gate 4078/0、第五轮独立复审 P0=0/P1=0；C-244 verified；cache 5.13/graph 70；下一项 P215.4 typed-first）

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P215.4 typed-first query: remove legacy fallback paths; explicit unknown only** `<待做>`（先按 [REPAIR_PLAYBOOK.md](docs/dev/REPAIR_PLAYBOOK.md) 写 task card/矩阵/consumer inventory；输入为 P215.4a/P215.4b 已登记残余）
- **刚完成**: **P215.4b P215.4a review P2 closure** `<已完成>`（20 个回归、full gate 4078/0、35 subtests；第五轮独立复审 READY WITH CAVEATS P0=0/P1=0、P2 已关闭；C-244 verified；cache 5.13/graph 70；矩阵与根因分析见 [P215_4B_RESIDUALS.md](docs/dev/P215_4B_RESIDUALS.md)）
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
- **执行顺序**:
  - P215.1 契约重置 ✅
  - P211 scope 全部完成 ✅；P215.2.1 ADR ✅；P215.2.2 resolved drivers ✅（READY WITH CAVEATS，无 P0/P1）。下一步 P215.2.3 唯一 EndpointBinder。
  - P215.2 统一 expression→endpoint producer
  - P215.3.3 width/signed layout authoritative（完成）
  - P215.3.2b 第一类 BUS typed producer 接管 ✅（P1 多维 packed 根因已修复；独立复审 READY WITH CAVEATS P0/P1=0；gate 3987/0）
  - P215.3.2c 整信号 BUS 截断/零扩展/符号扩展 typed ✅（独立复审 READY WITH CAVEATS P0/P1=0；gate 3998/0）
  - P215.3.2d 连续非端口 literal/repeat typed bit takeover（cache 5.12 / graph semantics 69）：已完成；gate 4058/0，测试 35；第八轮 READY WITH CAVEATS（P0=0/P1=0/P2=0 open；R-20 关闭）；C-243 `verified`
  - P215.4a query provenance 根因修复（父 BUS 相对位、scalar fill、语义 driver_stats、slice 聚合去重、多实例 generate/scope lift、同根冲突、whole-bus override）✅（gate 4023/0；独立复审 READY WITH CAVEATS P0/P1=0 + delta addendum READY；P2-2 已修，P2-1/P2-3/P2-4/P2-5/P2-6 登记 P215.4b/P215.3.2d/e/P215.4）
- P215.3 单一 bit producer，删除 legacy/whitelist
  - P215.4 typed-first query
  - P215.5 snapshot v2/cache/golden
  - P215.6 E2E acceptance + review
- **发布**: 0.3.17 已发布；tag `v0.3.17` -> `21691418`。
- **剩余产品叶子**:

  - P193.10（外部 trial users）
  - P194.5d（blocked，外部 benchmark）


## 📌 当前真实基线

```text
canonical:  4078 passed / 0 xfailed / 0 failed / 126 deferred / 0 unexecuted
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
