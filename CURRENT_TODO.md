# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验；动态值由外部波形工具提供。
> **状态**: 0.3.11 已发布（PyPI/GitHub tag v0.3.11）；P200.1–P200.15 完成；下一阶段 P201 real-project/differential hardening。
> **最后更新**: 2026-12-03 (P200.14 release gate complete; not tagged/published)

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P201.1 real-project closure** `<待做>`（CVA6/openofdm/neorv32 + >=4 real projects）
- **0.3.11**: 计划见 [docs/dev/P200_PLAN.md](docs/dev/P200_PLAN.md)；issue/test 台账见 [docs/dev/P200_ISSUES.md](docs/dev/P200_ISSUES.md)；P200.1–P200.14 ✅；0.3.11 已准备，未 tag/publish。
- **发布**: 0.3.10 已上 PyPI/GitHub（tag `v0.3.10`）；0.3.10 不 retag，修复走 0.3.11。
- **未完成叶子**:
  - P201.1–P201.5（0.3.12：real-project closure / differential oracle /
    residual P2 / blind trials / release gate）
  - P194.5d（blocked，外部 benchmark）
  - P193.10（外部 trial users，排在 hotfix 后）

### 0.3.11 audit-fix order

```text
1. P200.1–P200.3 false verified / wrong bit/struct answers
2. P200.4–P200.5 evidence / clock ordering
3. P200.6–P200.7 syntax / filelist semantics
4. P200.8–P200.10 session / snapshot / cache
5. P200.11 control / dataflow
6. P200.12–P200.13 smells / claims
7. P200.14 release gate + independent review
```

审计基线：0 P0 / 20 P1；详细验收见 [docs/dev/P200_PLAN.md](docs/dev/P200_PLAN.md)。

### 0.3.11 发布结果（P200.15 ✅）

```text
✅ CI: ubuntu 3.11/3.12 + macOS 3.11/3.12 + lint + benchmark 全绿
✅ v0.3.10 tag/commit 未变
✅ tag v0.3.11 -> 3065ab35，已 push
✅ GitHub release workflow 46935763327: release-check/build/publish 全绿
✅ PyPI latest 0.3.11; wheel/sdist 已发布
✅ clean venv: pip install sv_query==0.3.11 -> 0.3.11
✅ paths $root / stats smoke 通过
```

### 0.3.12 实践计划（P201，待做）

```text
P201.1 real-project closure: CVA6 / openofdm / neorv32 filelist 修复，
       至少 4 个真实项目跑 stats/drivers/paths/dataflow/verify
P201.2 differential oracle: bit/struct/dataflow/latency 对照 Verilator/iverilog
P201.3 residual P2: gated clock、nested generate-local、snapshot children、
       cross-file `define guard
P201.4 agent blind trials: false-verified / evidence reproducibility
P201.5 0.3.12 release gate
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
canonical:  3584 passed / 0 failed / 123 deferred / 0 unexecuted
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
