# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验；动态值由外部波形工具提供。
> **状态**: 0.3.10 release candidate；P199.1–P199.28 全部完成；P199.0 release gate 进行中。
> **最后更新**: 2026-11-30 (0.3.10 release gate)

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P199.0 0.3.10 release gate** `<进行中>`
- **发布**: 0.3.9 已上 PyPI/GitHub；0.3.10 已 bump/build/review，等待 tag/publish。
- **未完成叶子**:
  - P199.0（0.3.10 release gate，最后）
  - P194.5d（blocked，外部 benchmark）
  - P193.10（外部 trial users）

### 0.3.10 release gate

```text
[x] P199.1–P199.28 closed
[x] version 0.3.10 single-sourced
[x] canonical gate 3483
[x] build + twine check
[x] clean-venv wheel smoke
[x] independent release review archived
[ ] push tag v0.3.10
[ ] PyPI publish verified
```

P199 完成摘要：

```text
P199.20 full-src regex/string scanner; allowed/known reported, new fails
P199.21 async reset from event+guard polarity
P199.22 is_reset only from semantic RESET edges
P199.23 evidence prefers semantic functional assignment
P199.24 reset validation/cache semantics 4
P199.25/26 CDC conclusion surfaces removed; clock_domain metadata kept
P199.27 residual graph/audit/SVA/advisory reset-name heuristics removed
P199.28 source_assignment/profile/FSM reset-name helpers retired
```

---

## 📌 当前真实基线

```text
canonical:  3483 passed / 0 failed / 123 deferred / 0 unexecuted
opensource: 112 passed / 11 skipped / 0 failed
```

- 123 deferred = opensource suite（112 passed + 11 skipped），不是 123 unexecuted；
- 计数真相源：[docs/INDEX.md](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里)。

## 🧭 产品边界

```text
主线：agent RTL 查询 + 客观 verify
```

- 39 core + 6 exp（exp 是 hidden 直接命令，不是 `svq exp` 命名空间）；
- coverage generation 暂不推进；RTL typo detection 属于独立项目；
- interactive debug（P62.2）no-go，不开发 UI/REPL；
- CDC 结论面已移除；clock_domain 仅作为 profile/dataflow 元数据；
- 外部 benchmark / 真实用户验证由 P194.5d / P193.10 承担。

## 🚫 不要再做的事

- 不要回到 `svq exp` 统一入口（已退役）；
- 不要用旧 `visualize` / `cdc` / `timing` / `sva` / `risk` 作为当前示例；
- 不要把 123 deferred 写成 unexecuted；
- 不要在未标定的 `trace impact` 风险分上做绝对风险声明；
- 禁止新增“按信号名猜 reset/clock/CDC/类型”的语义逻辑，除非 PLAN/CLAIMS 显式许可且扫描器上报。
