# CURRENT_TODO — 当前正在做的事

> **计划源**: 代码修改计划以 [PLAN.md](PLAN.md) 为**全局唯一真相源**；本文件只记录"此刻"的上下文。
> **产品方向**: [product_direction_2026-10-31](docs/architecture/product_direction_2026-10-31.md) — agent RTL 查询 + 客观校验；动态值由外部波形工具提供。
> **状态**: 0.3.9 已发布；P199.1–P199.19 完成；regex/字符串审计后进入 P199.20–P199.26。
> **最后更新**: 2026-11-29 (regex/string heuristic audit)

---

## 🎯 当前计划（以 [PLAN.md](PLAN.md) 为准）

- **当前 item**: **P199.20 string-heuristic policy + full-source scanner** `<进行中>`
- **发布**: 0.3.9 已上 PyPI/GitHub；0.3.10 未发布，等 P199.20–P199.26 和 release gate。
- **regex 审计**: 166 条命中（130 semantic-critical；40 P1 候选；77 P2；13 P3）。
- **未完成叶子**:
  - P199.20–P199.26（内部）
  - P199.0（0.3.10 release gate，最后）
  - P194.5d（blocked，外部 benchmark）
  - P193.10（外部 trial users）

### 0.3.10 顺序

```text
1. P199.20 全 src 字符串启发式扫描 + 允许项也上报 + 修死门禁
2. P199.21 semantic reset authority（event-control + guard；async only，sync/不可证 => unknown）
3. P199.22 删除 is_reset 名字标志/边（graph_builder / connection_extractor / source_assignment / architecture）
4. P199.23 evidence reset 选择 semantic/unknown，禁止文本 reset 决定 is_verified
5. P199.24 tests/goldens/claims + SERV/picorv32；必要时 bump graph/cache semantics
6. P199.25 CDC 留存评估
7. P199.26 CDC 执行（移出 core 或 exp）
8. P199.0 release gate + independent review
```

---

## 📌 当前真实基线

```text
canonical:  3466 passed / 0 failed / 123 deferred / 0 unexecuted
opensource: 112 passed / 11 skipped / 0 failed
```

- 123 deferred = opensource suite（112 passed + 11 skipped），不是 123 unexecuted；
- 11 skip 中 2 个是 SPI snapshot 外部 fixture 缺失；
- 计数真相源：[docs/INDEX.md](docs/INDEX.md#-当前基线-单一真相源--计数只写在这里)。

---

## 🚨 字符串启发式审计（2026-11-29）

完整清单：`/tmp/regex_inventory.md` / `/tmp/regex_inventory.csv`（worker 只读产物）。

结论：

```text
最近 P199 的 evidence authority 仍叠加在 line_is_lhs 文本层上。
clock/reset 名字启发式、CDC "sync" 名字、wrapper/bit-select ID regex
等是更高风险的历史债。
```

规则（已写入 AGENTS.md 铁律 15 / CODING_STYLE §13）：

```text
禁止用信号名/字符串启发式推断 reset/clock/CDC/类型等 RTL 语义。
任何字符串/regex 语义判断（含已许可例外）都必须被扫描并上报；
allowlist 只能标注风险，不得静默跳过；用户做最终判断。
```

Reset 计划要点（P199.21–24）：

```text
- 只从 event control + 同信号 guard 推导 async reset
- 同步 reset / 无法证明 -> unknown，不按名字猜
- 删除 is_reset 名字标志与 RESET 边名字过滤
- profile resets 允许为空/unknown，不伪造
- evidence reset 分支不再由文本启发式决定 is_verified
```

已知高风险（待 P199.20+ 处理）：

```text
graph_builder is_clock/is_reset 按名字 -> role/profile
connection_extractor port is_clock/is_reset 按名字
driver_extractor reset 名字/第二 event 假设
source_assignment reset condition/polarity/near-if 文本
clock_domain CDC 依赖 is_clock/is_reset + "sync" 名字
```

## 🧭 产品边界

```text
主线：agent RTL 查询 + 客观 verify
```

- 39 core + 6 exp（exp 是 hidden 直接命令，不是 `svq exp` 命名空间）；
- coverage generation 暂不推进；RTL typo detection 属于独立项目；
- interactive debug（P62.2）no-go，不开发 UI/REPL；
- CDC 当前无 CLI 命令，仅有内部 `ClockDomainTracer` 和 Python API；P199.25/26 决定去留；
- 外部 benchmark / 真实用户验证由 P194.5d / P193.10 承担。

## 🚫 不要再做的事

- 不要回到 `svq exp` 统一入口（已退役）；
- 不要用旧 `visualize` / `cdc` / `timing` / `sva` / `risk` 作为当前示例；
- 不要把 123 deferred 写成 unexecuted；
- 不要在未标定的 `trace impact` 风险分上做绝对风险声明；
- 禁止新增“按信号名猜 reset/clock/CDC/类型”的语义逻辑，除非 PLAN/CLAIMS 显式许可且扫描器上报。
