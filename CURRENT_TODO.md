# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验。
> **状态**: 0.3.17 已发布（PyPI/GitHub tag v0.3.17 -> 21691418）；0.3.16 为上一版。
> **最后更新**: 2026-12-12（P214.2 target cutover implemented + review READY; gate 3931）

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P214.3 slice/range/bit destination + signed/zero extension parity** `<待做>`
- **刚完成**: P214.0 diff harness；P214.1 endpoint apply。
- **刚完成**: P214.2 target cutover：`target_cutover` stage + legacy 对全 target 边组跳过；
  cache 3.7，equal-width，oracle env；`golden_mini` graph_sha/query_sha 不变；审查 READY。
- **下一步**: P214.3 range/bit/符号扩展 parity，扩大 target 路径。
- **阶段结论**:
  - P213.1–P213.5.2 已完成：typed endpoint schema、assign producer（默认开启）、
    endpoint compiler（shadow）、query/CLI fallback、cache 3.6、graph_sha-only fingerprint。
  - P213.5.3 全图 additive switch **已放弃**：19 failed / 3901 pass，双 producer 冲突；
    记录见 [P213_5_DEFAULT_SWITCH_EXPERIMENT.md](docs/dev/P213_5_DEFAULT_SWITCH_EXPERIMENT.md) §6。
- **新方案**: [P214_VERTICAL_CUTOVER.md](docs/dev/P214_VERTICAL_CUTOVER.md)
  - P214.0 target-path contract + diff harness ✅
  - P214.1 compiler apply ✅
  - P214.2 continuous-assign direct-copy cutover（当前，审查中）
  - P214.3 range/bit/signedness/extension parity
  - P214.4 literal/constant/replication producer
  - P214.5 struct/always/port/array parity
  - P214.6 delete bit_expansion + snapshot v2 + golden refresh
  - P214.7 independent review + full gate
- **scope issue 独立**: 4 个 xfail 由 P211.4e/P211.5–P211.7 负责，不由 P214 冒充修复。
- **发布**: 0.3.17 已发布；tag `v0.3.17` -> `21691418`。
- **剩余产品叶子**:

  - P193.10（外部 trial users）
  - P194.5d（blocked，外部 benchmark）


## 📌 当前真实基线

```text
canonical:  3931 passed / 4 xfailed / 0 failed / 126 deferred / 0 unexecuted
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
