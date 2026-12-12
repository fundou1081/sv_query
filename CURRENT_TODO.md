# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验。
> **状态**: 0.3.17 已发布（PyPI/GitHub tag v0.3.17 -> 21691418）；0.3.16 为上一版。
> **最后更新**: 2026-12-12（P213.5.1 type-layout alias fix + flag-on producer experiment; gate 3920）

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P213.5.2 default producer + fingerprint/snapshot migration** `<待做>`
- **刚完成**: P213.2（commit `193f6358`）：assign 边 dual-write typed endpoints，审查 READY。
- **刚完成**: P213.3.1 shadow compiler（审查 READY；N-02 文档已修）。
- **刚完成**: P213.3.2 `LiteralRef` + literal compiler（审查 READY；producer 延到 v2）。
- **刚完成**: P213.3 compiler 全部阶段（审查 READY）。
- **刚完成**: P213.4.1 typed bit fallback（审查 READY）。
- **刚完成**: P213.4.2 CLI endpoint fallback metadata（审查 READY）。
- **当前动作**: P213.5.1 修复 `TypeAliasType`/struct/union 的 type layout（`getBitVectorRange` 缺失时
  回退 `bitWidth`）；`SVQ_TYPED_DRIVER=1` 全量 3919 pass / 1 预期 fingerprint / 4 xfail。
  commit `ceaa556c`；默认 gate 3920/4/126 绿，审查 READY。
- **下一步**: P213.5.2 默认 producer + fingerprint/snapshot 迁移（会改 graph payload）。
- **发布**: 0.3.17 已发布；tag `v0.3.17` -> `21691418`。
- **剩余产品叶子**:

  - P193.10（外部 trial users）
  - P194.5d（blocked，外部 benchmark）


## 📌 当前真实基线

```text
canonical:  3920 passed / 4 xfailed / 0 failed / 126 deferred / 0 unexecuted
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
- 不要在未标定的 `trace impact` 风险分上做绝对风险声明；
- 禁止新增“按信号名猜 reset/clock/CDC/类型”的语义逻辑，除非 PLAN/CLAIMS 显式许可且扫描器上报。
