# PLAN — 全局唯一计划树

> **唯一真相源**：sv_query **所有代码修改计划**只登记在本文件。
> 迭代记录（private iteration archive: ）是**历史**；本文件是**现在做什么、做到哪**。
>
> 维护规则见 [AGENTS.md §2](AGENTS.md) 与 [PLANNING_DISCIPLINE](docs/dev/PLANNING_DISCIPLINE.md)；
> 变更流程见 [dev loop](docs/dev/dev_loop.md)；机械校验：`./svq-plan check`。
>
> 格式（每行一项，子项用 `-- ` 前缀，id 全局唯一）：
> ```
> current item : P56.2 测试与文档 [前置: 无] <已完成>
>
> P0 建图层与查询层的结构化拆分 <已完成>
> -- P0.1 图快照基线工具 [前置: 无] <待做>
> ```
> 状态词表：`待做` / `进行中` / `已完成` / `阻塞` / `放弃`（只能这五个）。
> **目的字段**：当前阶段（P214、P211 未完成项）每项末尾必须写 `(目的: ...)`；
> 新增计划项同样必须写目的，历史项不追溯。目的写“为什么做/做到什么程度”，不写步骤。
> **前置条件**：当前项及所有活跃叶子（待做/进行中/阻塞）末尾必须带
> `[前置: 无]` 或 `[前置: P..., ...]`；当前项前置必须全部 `已完成`。当前项必须是叶子。
> 机械校验：`python3 tools/check_plan.py`。
> 执行顺序：先满足前置，再按 PLAN 顺序选择当前项；不得跳跃执行未完成前置的后继项。
> 每次更新计划后，必须重新扫描所有未完成叶子，判断是否需新增前置条件；新增/修正必须写回
> `[前置:]` 并记入变更记录。
> 父项可整体标 `进行中`（表示该组在做）；**叶子项**最多一项 `进行中`，
> 且当 `current item` 标为 `进行中` 时，它必须是那个叶子项。
> **全部完成时**：`current item` 可指向最后完成项并标 `已完成`（无 `待做/进行中/阻塞` 时才允许）。

## 计划修订

plan revision : 243
last update : 2026-12-27
last changed item : P225

## 当前项

current item : P216 external validation closure (P193.10/P210.1/P194.5d merged; external inputs pending) [前置: 无] [复核: r243] <待做>

## 🎯 当前主任务（每次开工先读）

**P216 external validation closure（外部阻塞；P225 docs hygiene 已完成）。**

```text
前置     无
目的     三份真实外部证据（trial users / fixtures / benchmark）
本步只做  P225 已收口；等待外部输入，不用本地模拟替代
完成判据 三份外部证据可复核；不得部分宣称完成
禁止     把 P216 blocked 写成完成；重开 P224/P225 已闭项
下一步   外部输入到齐后恢复 P216
来源     PLAN P216；P193.10/P210.1/P194.5d
```
> **计划修正（2026-12-16）**：P215.3.3a 已完成（shared layout resolver、
> canonical hierarchy、interface-port member、flat multidim packed、net-init
> guard；见 [P215_3_3A_LAYOUT_RESOLVER.md](docs/dev/P215_3_3A_LAYOUT_RESOLVER.md)）。
> 重新扫描所有未完成叶：3.3b/3.3c 的 `[前置: P215.3.3a]` 已满足；3.2e 仍等
> 3.3b/3.3c；3.2f/3.2g 依赖链不变；P215.4 仍阻塞。没有新增前置冲突。当前项
> 按依赖顺序改为 3.3b。

> **计划修正（2026-12-16，P215.3.3b design review）**：port declaration layout 原先
> 被 3.3a card 写成 P215.3.2e/P215.3.3b，设计复审指出没有确定 owner；新增
> P215.3.3d 作为 port node/connection/bit-select 布局与 explicit-unknown 的 owner，
> P215.3.2e 增加 P215.3.3d 前置。P215.3.3b 的 node/edge agreement 仅限非 port
> declaration；port fallback 不再算作本项闭环。

> **计划修正（2026-12-16，P215.3.3b WIP round 1 / design addendum）**：approved
> signedness precedence 已恢复，`_symbol_layout`/`signal_packed_dims` 共享
> `_symbol_type`；DriverRef query guard 收窄为仅检查 declaration-authority
> endpoints（node width None 或 `is_port` legacy placeholder）的 claimed-driver
> source refs 与 target incoming refs。已知非 port/已知宽度节点的 expression
> per-ref metadata（multi-ref concat/casts/selects/ternary）继续 P215.3.2e，
> 不让 P215.4a/P215.4b/P215.3.2d/SPI 已有 known-node claims 变成 unknown。
> 重新扫描未完成叶：P215.3.3b 完成后 P215.3.3c 增加 P215.3.3b 前置；其余依赖
> 不变。P215.3.2e 增加 expression/per-ref metadata、class-property width 回退与
> generate-parent trailing-parser residual；P215.3.3d / 3.2e / 3.2f / 3.2g /
> P215.5 / P215.6 前置链保持。

> **计划修正（2026-12-16，P215.3.3b closure）**：P215.3.3b 已收口（24 个 P215.3.3b
> 回归；final frozen full gate 4135/0、126 deselected、35 subtests；C-246 verified；
> final gate log sha256 `7a03baa6…`；final-tree diff sha256 `2ea35714…`；
> code/test/tool diff sha256 `4dbaae78…`；closure review READY WITH CAVEATS
> P0=0/P1=0/P2=1 at `12f369ec`；closure artifact
> `docs/validation/reviews/2026-12-16_12f369ec_closure.md`；final docs-only addendum
> READY P0=0/P1=0/P2=0 at `47ac1ff5`）。设计复审、WIP round 1、
> design addendum 与 re-review 的 P0/P1 均已关闭；P215.4a/P215.4b/P215.3.2d/SPI
> known-node 声明保持原结果。重新扫描未完成叶：P215.3.3b 完成后按顺序取
> P215.3.3c；P215.3.3d 前置 P215.3.3b 已完成但留待下一步；P215.3.2e 仍等待
> 3.3c/3.3d，3.2f/3.2g/P215.4/P215.5/P215.6 依赖链不变，无新死锁或前置冲突。
> 表达式 per-ref metadata、class-property 宽度回退、generate-parent parser、
> `(1,0)` sentinel 与 missing_driver contract 继续由 P215.3.2e/P215.3.2f/P215.3.3c
> 登记。

> **计划修正（2026-12-16，P215.3.3c 开始）**：P215.3.3c 进入设计阶段；
> [P215_3_3C_CALL_ASSIGN_LAYOUT.md](docs/dev/P215_3_3C_CALL_ASSIGN_LAYOUT.md) 由
> DevEco worker 设计稿（session `ses_d834e2e97ffe4XiwgOG62mY3OA`，模型
> `deveco/DeepSeek-V4.1-Flash-1017`）产出，当前无实现代码/测试/PLAN/claims
> 变更，等待独立设计复审。设计稿提出 call-assign 目标使用共享 canonical LHS
> identity + layout resolver，并拟以 cache 5.16 / graph 73 标定节点 id/width
> 变化；这些仍需 design review 接受。未完成叶依赖复查：P215.3.3c 作为 current
> 前置 P215.3.3a/b 均已完成，P215.3.3d 仍按顺序等待，其他依赖链不变。

> **计划修正（2026-12-16，P215.3.3c design review）**：独立 DevEco design review
> （worker session `ses_d833bbef4ffeGX9aouR7ukl1Zm`，模型
> `deveco/DeepSeek-V4.1-Flash-1017`）READY WITH CAVEATS P0=0/P1=0/P2=9 at
> `4015c4e1`；设计 worker session `ses_d834e2e97ffe4XiwgOG62mY3OA` 已按 P2
> 修订卡（canonical identity/module-relative normalization、claimed/not-claimed
> helper contract、concat 保真、parent-path ownership、test/cache/snapshot
> detail）。实现 gate 已打开，但尚未开始代码/测试。P2-9/P2-5 residual 登记到
> P215.3.2e（function definitions inside generate invocation expansion、
> call-argument/function-return folded identity）。未完成叶依赖复查不变。

> **计划修正（2026-12-16，P215.3.3c implementation/WIP）**：DevEco implementation
> worker（session `ses_d82ecd0bbffeHUVXoMdRZFZiIx`）在隔离分支完成实现
> `452f6f96`、WIP P2 修复 `fd904820`、card wording `c948d3d3`，已 fast-forward
> 合入 main；cache 5.16 / graph semantics 73，SNAPSHOT_VERSION 1.0 保持。独立
> DevEco WIP 复审（session `ses_d82d572a3ffe79igqnzHL8se1R`）round 1 READY
> WITH CAVEATS P0=0/P1=0/P2=3 at 452f6f96，delta re-review READY WITH CAVEATS
> P0=0/P1=0/P2=1 at fd904820；P2-1..3 已实质解决，剩余 card wording 已由
> c948d3d3 修复。当前无实现 P0/P1；final frozen full gate 与 closure review
> pending。未完成叶依赖/前置复查：P215.3.3d 仍待 P215.3.3c 收口后按顺序取；
> P215.3.2e 仍等待 3.3c/3.3d，其他依赖链不变。

> **计划修正（2026-12-16，P215.3.3c closure）**：P215.3.3c 已收口（22 个 P215.3.3c
> 回归；final frozen full gate 4158/0、126 deselected、35 subtests；C-247 verified；
> final gate log sha256 `31a41268…`；final-tree diff `1ab6f22a…`；code/test/tool
> diff `1fda363e…`；closure review READY WITH CAVEATS P0=0/P1=0/P2=1 at
> `8b4a1056`）。WIP P2 修订及 card wording 已关闭；cache 5.16 / graph 73；
> snapshot 1.0。重新扫描未完成叶：P215.3.3d 的 P215.3.3b 前置已完成，成为
> current；P215.3.2e 继续等待 3.3d，3.2f/3.2g/P215.4/P215.5/P215.6 依赖链不变，
> 无新前置冲突。

> **计划修正（2026-12-16，P215.3.3d 开始）**：P215.3.3d 进入设计阶段；
> [P215_3_3D_PORT_LAYOUT.md](docs/dev/P215_3_3D_PORT_LAYOUT.md) 由 DevEco
> design worker（session `ses_d8209c261ffeFHcASNsPT2ir3d`，模型
> `deveco/DeepSeek-V4.1-Flash-1017`）产出；当前无实现代码/测试/PLAN/claims
> 变更。设计稿提出共享 `signal_layout` 端口 authority、explicit unknown、
> 迁移至少八条 port producer，拟 cache 5.17 / graph 74；这些仍需独立 design
> review 接受。未完成叶依赖复查不变：P215.3.3d 前置 P215.3.3b 已完成，当前
> 设计阶段；P215.3.2e 继续等待 3.3d，其他依赖链不变。

> **计划修正（2026-12-16，P215.3.3d design review r1）**：独立设计 review
> （session `ses_d81d683fcffeS74zZJYTvySG7f`）在 `c665a0ae` 判定 NOT READY
> P0=0/P1=2/P2=13（report header 写 P2=10，findings 枚举到 P2-13；以 findings
> 13 计）。P1-1：移除 legacy port query guard 且保持 snapshot 1.0 会让 stale
> 3.3b/3.3c snapshot 上的 real/string/interface port 变成 false verified；
> P1-2：port unknown 清除 fabricated known 无法区分语义 unknown 与
> get_signal_symbols map miss。设计 worker 已产出 r2，提出 additive
> graph_semantics snapshot marker（目标 74）与 port_layout 状态完整性区分；
> 代码/测试仍未开始，需独立 design re-review 关闭 P1 后才可实现。未完成叶
> 依赖不变。

> **计划修正（2026-12-16，P215.3.3d design review r2）**：独立设计 re-review
> 在 `851ce138` 仍判定 NOT READY P0=0/P1=2/P2=6。P1-3：provenance marker 只写进
> snapshot，未覆盖 fresh graph cache hydrate（`SignalGraph.to_dict/from_dict`），
> 会把 fresh 3.3d cache 误当 legacy 或让旧 snapshot 绕过 legacy；P1-2R：
> `map_incomplete` 没有真实 producer，因为 `_iter_children` 吞掉遍历异常，必须
> 在 traversal/collection 边界提供机械完整性信号。P1-1 的 snapshot 方案概念上
> 已接受，P2-1..13 已处置，新 P2-14..19 为 marker 版本/基线影响等。设计 worker
> 已产出 r3；代码/测试仍未开始，需 design re-review 关闭 P1 后才可实现。

> **计划修正（2026-12-16，P215.3.3d WIP + array fix）**：DevEco implementation
> worker 完成 `d67b2df3`（实现）与 `e4493068`（WIP P2 修复），WIP reviewer
> round1/2 均 P0=0/P1=0（P2=12 -> P2=3，剩余仅测试覆盖/旧 snapshot 标记
> residual），已合并主分支。后补固定 `graph_builder` 行数超限与
> `test_p197_22_array_range::test_driven_array_missing_element_is_not_parent_bus_bit`
> 回归（db51a8ca pass -> 3.3d fail）：root cause 是 3.3d 正确将 unpacked array
> 实例端口 width 从 array count 改为 element width，而 bridge 仍用 width 当
> 元素数量；修补 `array_count` 元数据并保持 element identity 由 P215.3.2e 拥有，
> 修复在 `1637f5bd`。required 子集（6 个焦点文件 98 passed + array 文件 7
> passed）与 static no-pytest gate 通过；full canonical 按用户 2026-12-16
> incremental-series 指示推迟到 series 收口/P215.6。当前实现 WIP 已合并，final
> closure review/docs closure pending。C-248 scoped。

> **计划修正（2026-12-16，P215.3.3d closure）**：P215.3.3d 实现/WIP 与 array
> bridge 回归修复已收口；required gate 105 tests（98 focused + 7 array）通过，
> static no-pytest gate 全通过，fingerprint 2ed313513764，cache 5.17/graph 74，
> baseline 仅 is_signed None->False。closure review READY WITH CAVEATS P0=0/
> P1=0/P2=3，WIP P2 测试覆盖/旧 snapshot 标记 residual 已登记；full canonical
> 按用户 2026-12-16 增量系列指示留到 P215.6。C-248 将随本 closure docs 更新为
> verified；当前项切换 P215.3.2e（待设计）。未完成叶依赖复查：P215.3.2e 前置
> 3.3a/b/c/d 全部完成；3.2f/3.2g/P215.4 依赖链不变。

> **计划修正（2026-12-16，P215.3.2e 开始）**：P215.3.2e 进入设计阶段；
> [P215_3_2E_CLASS4_LAYOUT.md](docs/dev/P215_3_2E_CLASS4_LAYOUT.md) 由 DevEco
> design worker（session `ses_d80bae690ffeWvSZfUW2V9259v`）产出。设计稿建议把
> 大类拆为 3.2e-1 element/select layout + per-leaf metadata 与 3.2e-2
> function/always/struct/class-property layout；父项 3.2e 保持打开直到两片都
> 收口。当前无代码/测试/PLAN/claims 变更，待独立 design review 接受设计及
> 拆分。未完成叶依赖复查不变。

> **计划修正（2026-12-17，P215.3.2e design re-review r2 + 3.2e-1 WIP）**：
> 设计 review r1 在 `04934c21` NOT READY P0=0/P1=3/P2=10；设计 r2 在
> `1cb6d426` design re-review READY WITH CAVEATS P0=0/P1=0/P2=6，P1 关闭且
> 实现 gate 对 3.2e-1 打开。DevEco implementation worker 在隔离分支完成
> `0df17625`、`91321912`、`9bc67fac`；WIP 复审 round1 P2=10，round2 余 2 个
> closure-blocker P2，round3 READY WITH CAVEATS P0=0/P1=0；余 P2：array guard
> 需恢复 `(None,(1,0))` 占位符条件，legacy 无 `resolved_driver` 的保守 unknown
> 范围需登记/控制。**实现尚未合并 main**；PLAN 仍为单叶 P215.3.2e（3.2e-1/
> 3.2e-2 是里程碑，不是 child plan leaves）；P215.3.2f/g/P215.4 仍 blocked
> 于父项 P215.3.2e。完成 P2 关闭并 merge 3.2e-1 后，仍在同一 leaf 内继续
> 3.2e-2；P215.3.2e 未收口，不能提前 switch 到 P215.3.2f。未完成叶依赖不变。

> **计划修正（2026-12-17，P215.3.2e-1 merge + WIP closure state）**：
> implementation branch 已合并 main（merge commit `0068e00f`）；最终实现
> `ffda5a29`，WIP 复审四轮：round1 P2=10、round2 P2=3、round3 P2=2、
> round4 READY P0=0/P1=0 且无剩余 WIP blocker。cache 5.18 / graph 75，
> snapshot 1.0，fingerprint `3210c995c545`；slice 1 仍待独立 closure review
> 与 required gate。P215.3.2e 仍为 current 单叶，3.2e-2 同叶后续；P215.3.2f/g
> 与 P215.4 仍 blocked on parent。未完成叶依赖不变。

> **计划修正（2026-12-17，P215.3.2e-1 milestone closure）**：P215.3.2e-1 的
> required gate log `/tmp/gate_p215_3_2e_1_required2.log` sha256 `bf9c788d…`：
> 243 required tests 通过，static no-pytest gate 全通过；fingerprint
> `3210c995c545`，cache 5.18/graph 75/snapshot 1.0。closure review 在
> `374f23ef` READY WITH CAVEATS P0=0/P1=0（安全关闭 milestone 3.2e-1）；
> 实现/测试树未再改动，docs-only closure。P215.3.2e 仍是 current 单叶
> `<进行中>`，**3.2e-2 尚未开始**；P215.3.2f/g 与 P215.4 仍 blocked on
> parent P215.3.2e，不能因 3.2e-1 关闭而提前切换。C-249 已 verified。未完成叶
> 依赖不变。

> **计划修正（2026-12-17，P215.3.2f 开始）**：P215.3.2f 进入设计阶段；
> [P215_3_2F_CUTOVER_DELETION.md](docs/dev/P215_3_2F_CUTOVER_DELETION.md) 由
> DevEco design worker（session `ses_d7ded03f7ffen7kk3C4XnC861g`）产出。发现
> target_cutover whitelist 仍编码 class 1-3 规则，且 legacy bit_expansion 的
> all(is_target_edge) 整组 skip 会造成 mixed-group 双 producer 隐患；设计提出
> 用 compile_edge/endpoint completeness 的单一语义适用性替代 whitelist，并
> 把 legacy skip 改成 per-edge。任务卡记录“all classes owned”仅指四类矩阵 +
> 可编译工程契约，task-formal、no-resolved_driver、non-applicable 等残差仍需
> 3.2g/P215.4/P215.5 处理。当前无代码/测试；待独立 design review。

> **计划修正（2026-12-17，P215.3.2f design review r1）**：独立设计 review
> 在 `e531246e` 判定 NOT READY P0=0/P1=5/P2=5。P1-1：element-only literal/
> repeat 的 compile_edge 非空但被 _destination_layout_ready 拒，非空⇔适用
> 不成立，必须先把 element-only 拒绝移入 compiler；P1-2：Q1 必须选 A，
> Option B 是重新 scoping；P1-3：conditional always 120 edges 无状态行/
> fixture；P1-4：per-driver marker 不能止住 bit_expansion 组级 all() 的重复
> producer；P1-5：3.2g “legacy body dead” 过度声明。设计 r2 修订与
> re-review pending；当前无代码/测试。

> **计划修正（2026-12-17，P215.3.2f design r2）**：设计 worker 已按 review
> P1 修订 card r2：element-only 拒绝移入 compiler（在 literal/repeat dispatch
> 前）；决定 Option A、强制 cache 5.20/77；增加 conditional always/case 行与
> F-ALWAYS-COND/F-CASE-MULTIBRANCH；legacy skip 在 expansion 层做
> `_add_driver` marker dedupe / all-identities-typed 组 skip；3.2g 重新
> scoped（G1/G2 + residual owner）；补全 query consumers、additive 1.0
> marker + stale 消费规则、`typed_applicability` 名称、GPGPU smoke 与 Rule
> Card 缺项。当前无代码/测试；待独立 design re-review。

> **计划修正（2026-12-17，P215.3.2f design re-review r2）**：独立 design
> re-review 在 `6229af42` 判定 READY WITH CAVEATS P0=0/P1=0/P2=7；确认 element-
> only 拒绝在 `_compile_edge`、Option A + cache 5.20/77、conditional always/
> case 行、expansion-level legacy dedupe 与 3.2g G1/G2 scope。实现 gate 打开；
> P2s（condition_chain branch identity、conditional literal fixture、
> F-MIXED-GROUP wording、packed_dims>1 拒绝镜像、snapshot marker consumer、
> binder order、3.2g PLAN wording）在 implementation batch 跟踪。当前无
> 代码/测试；下一步 implementation worker。未完成叶依赖不变。

> **计划修正（2026-12-17，P215.3.2f implementation/WIP）**：3.2f 实现已
> fast-forward 合并 main（最终 `af70331d`）。WIP round1 NOT READY P1=2
> （query/claim overclaim、同根 overlap driver_count），fix `d3400658`；round2
> NOT READY P1=1（marker schema 变但 cache 5.20/77 未 bump，warm cache false
> verified），fix `af70331d` 升 cache 5.21/graph 78 + snapshot
> `p215.3.2f-v2` + 旧 marker 兼容 guard；round3 READY WITH CAVEATS
> P0=0/P1=0/P2=1（corpus census `carried` 未断言 >0）。fingerprint
> `02d725af5728`；cache 5.21/graph 78/snapshot 1.0；新 3.2f 测试 34。
> 当前 implementation WIP 已合并，final closure review/gate 待做。未完成叶
> 依赖不变；P215.3.2g/P215.4/P215.5 仍未开始。

> **计划修正（2026-12-17，P215.3.2g closure）**：P215.3.2g 已完成并收口
> （design re-review r2 READY；WIP round1/round2；required gate 439 passed /
> 6 deselected（4 baseline-identical pre-existing failures + 2 passing params）+
> static pass，log sha a1f27add…；closure review READY WITH CAVEATS P0=0/P1=0/
> P2=4 at ec8dd4c5；C-252 verified；cache 5.22/graph 79/snapshot 1.0 +
> p215.3.2g-v1；fingerprint 02d725af5728）。P215.4a/P215.4b 已完成；P215.4 父项
> 的剩余 typed-first query 由新 leaf **P215.4c** 承载。P215.5/P215.6 依赖链不变。
> full canonical 仍留 P215.6。
> **P215.4 结构修正**：P215.4 是父项，原有 P215.4a/P215.4b 两个子项均已完成，但
> “typed-first query: remove legacy fallback paths; explicit unknown only” 的剩余
> 工作没有叶子承载。按 PLANNING_DISCIPLINE 新增 **P215.4c**（前置
> P215.3.2e/f/g/P215.4a/P215.4b）承载剩余 scope，把 P215.4 父项标为 `<进行中>`，
> current item 选 P215.4c；不把父项当叶子，也不声称 P215.4 已完成。

> **计划修正（2026-12-17，P215.4c 开始）**：P215.4c 进入设计阶段；
> `docs/dev/P215_4C_TYPED_FIRST_QUERY.md` 由 OpenCode MiniMax design worker
> 产出（session `ses_d7c1fbd11ffeowH04EbvyervQL`）。发现：query-time recompile
> fallback（endpoint_fallback）、缺失 bit base-bus/dynamic redirect fallbacks、
> legacy expression/string/op bit mapping 与虚拟节点、id/name heuristics 等
> 仍 live；建议 P215.4c 收敛到单一 semantic bit-identity/mapping/unknown
> authority，显式 unknown only，无 graph/cache/snapshot bump。设计还提出剩余
> graph-producer/target-fact exactness residuals 需要新 leaf P215.4d（待
> scheduler replan；P215.4 是 parent，不能提前关闭）。当前无代码/测试；待
> 独立 design review。

> **计划修正（2026-12-17，P215.4c design review r1）**：独立 design review 在
> `d7b5a704` 判定 NOT READY P0=0/P1=5/P2=6。P1s：unknown state 无具体共享
> result/consumer projection contract（verification/GraphSession/profile/
> driver_stats 仍可 false verified/contradicted）；exact/conservative driver
> representation 与 UNKNOWN absorption 不一致；trace_profile._bit_meta id
> heuristic 遗漏；legacy snapshot guard 传播无 family predicate/reason/
> projection；metadata precedence 冲突。Reviewer 接受 4c/4d split，认可无
> cache/snapshot bump，建议 clean status `bit_unknown`、IR ops 保持 exact、
> legacy op/string mapping 转 explicit unknown、纳入 --bits/profile。设计 r2
> 修订/re-review pending；无代码/测试。

> **计划修正（2026-12-17，P215.4c design r2）**：设计 worker 已按 review r1 修订
> r2；design reviewer 接受 4c/4d split。新增 **P215.4d** leaf（前置 P215.4c）
> 承载 graph-producer/target-fact exactness residuals：typed concat/segments/
> literals、outer bridge metadata、positive/nested packed-member layout、
> whole-target/whole-bus driver facts、typed port/connection claims、
> concat-remainder lift、task-formal/no-resolved-driver producer ownership、
> expression/per-ref DriverRef metadata。P215.4c 仅做 query fallback removal /
> explicit unknown contract；P215.4 parent 必须保持 open，不能提前关闭。r2 设计
> 已补 QueryOutcome/QueryUnknown 共享 API、全 consumer projection、metadata
> precedence、legacy snapshot flags、逐 consumer unknown shape、status rename
> 和测试计划。待独立 design re-review。

> **计划修正（2026-12-17，P215.4c design re-review r2）**：由 opencode free
> DeepSeek fallback 完成 design re-review r2（MiniMax Token Plan 用量上限），
> 在 `14c882cc` 判定 NOT READY P0=0/P1=1/P2=7。r1 P1-1..5 已关闭、split 已
> 接受，新增 P1：§3.3 step 3c 将真正的 `[1:0]`/`[3:0]` 总线误判为
> `unknown_layout`（unmarked width=(1,0) 无 parent 的合法声明被当 legacy
> placeholder）。需把 `(1,0)` UNKNOWN 限定在 placeholder context
> （parent/array_element/ref_select/layout_source=unknown/legacy flag），
> unmarked known width >1 parent=None 视为 whole bus，增加 exact controls。
> P2 细节（resolution/kind 命名一致、coverage consumer 等）在 r3 处理。
> 设计 r3 修订/re-review pending；无代码/测试。

> **计划修正（2026-12-17，P215.4c design r3）**：设计 worker 用 opencode free
> DeepSeek 修订 r3（152KB/1637 行）：§3.3 step 3 将 `(1,0)`→`unknown_layout`
> 限定于 placeholder context（parent/array_element/ref_select/layout_source=
> unknown/legacy flag），unmarked top-level `[1:0]`/`[3:0]` 为 known whole bus；
> 增加 exact controls 及 §9 元数据 precedence rows/N-5/C4/C6；P2-1..7 已按
> review dispositions 修表（resolution/kind、coarse_fallback、unknown_kind、
> consistency reciprocity、covergroup consumer、layout_source==unknown 名）。
> 待独立 delta design re-review；无代码/测试。

> **计划修正（2026-12-17，P215.4c design re-review r3）**：opencode free
> DeepSeek reviewer 在 `dd4a266a` 判定 NOT READY P0=0/P1=1/P2=2。r2 P1
> （fresh [1:0]/[3:0] whole bus）已关闭，P2-1..7 accepted。新增 P1：fresh
> write-only 2-bit unpacked-array element（如 top.m[0]，只有
> extra.array_element，无 per-node semantic marker）被 §3.3 3b/3d 当
> unknown_layout，而 current code 给 exact bus + verified；要求 array_element
> child 继承 authoritative parent semantic layout/declared packed width，无
> per-node marker 不等于 placeholder；仅 parent layout None/unknown/ambiguous
> 才 unknown_layout。P2：§2 probe row 与 F-ARRAY-MISSING shape。设计 r4 修订/
> re-review pending。

> **计划修正（2026-12-17，P215.4c design r4）**：设计 worker 用 opencode free
> DeepSeek 修订 r4（171KB/1806 行）。r3 P1 修复：unmarked array_element child
> 不再当 placeholder；仅在 per-node semantic marker 缺失且 parent layout 为
> authoritative semantic array layout（is_array 或 layout_source=semantic，
> 非 unknown/legacy，declared width known matching）时继承 parent semantic
> layout/declared packed width；parent None/unknown/ambiguous 或 width mismatch
> 才 unknown_layout；packedmd internal arr[1] 仍 unknown_layout。增加
> F-TYPED-EXACT-CONTROLS/F-ARRAY-MISSING 的 read、write-only、write-only-only、
> output unpacked array controls；§2 probe row 改为 shape-dependent，P2-1/2
> closed。待 final delta design re-review；无代码/测试。

> **计划修正（2026-12-17，P215.4c design re-review r4）**：opencode free reviewer
> 在 `d7c282b8` 判定 NOT READY P0=0/P1=1/P2=2。r3 write-only array P1 已关闭；
> 新 P1：§3.3 step 3d 仍把 fresh 2-bit packed struct member（parent=top.s,
> extra.packed_member=True，无 semantic marker）判为 unknown_layout，而 current
> code 是 exact bus + verified；需把 `extra.packed_member` 与 array_element 一样
> 纳入 parent semantic layout width/parent inheritance，不能以 parent 非空作为
> placeholder。P2：nested (multi-dim) write-only unpacked element 也需父链
> inheritance / fixture；positive controls 需 pin packed-member / nested array
> shapes。设计 r5 修订/re-review pending。

> **计划修正（2026-12-17，P215.4c design r5）**：设计 worker 用 opencode free
> DeepSeek 完成 r5（~183KB）。P1：§3.3 step 3b 泛化：array_element 完整父链
> inheritance、typed extra.packed_member 解析（parent layout、numeric width、
> bit_range/pbs/pbe、bounds、width mismatch 拒绝），移除 blanket `parent is
> not None` placeholder；新增 F-PACKED-MEMBER 以及 packed/unpacked struct、
> struct-array、nested 2D/3D array、parented slice 等 controls，internal
> packedmd top.arr[1] 仍 negative control。P2 nested-array inheritance 与
> fixture 覆盖 closed。文件由 r4→r5 改动 437 insertions/176 deletions。待
> final delta design re-review；无代码/测试。

> **计划修正（2026-12-17，P215.4c design re-review r5）**：由 LAN strata-local
> iq3_s fallback（MiniMax / DevEco / opencode free quotas exhausted）完成设计
> delta re-review r5，在 `ed0bcbd7` 判定 READY WITH CAVEATS P0=0/P1=0/P2=3。
> r4 packed-member P1 closed；nested array P2 closed；实现 gate OPEN。P2：
> unpinned adjacent shapes、probe row inaccuracy、packed-union/scope/output-port
> control 等 carry into implementation batch。Review breadth limited to
> type_taxonomy/sync_fifo/json_contract + inline shapes (SVQ_OPENRTL_ROOT unset);
> 未跑 full canonical。P215.4c implementation 尚未开始。

> **计划修正（2026-12-18，P215.4c implementation/WIP）**：P215.4c 实现已
> fast-forward 合并 main（`8c106862`；前序 checkpoint 30a6cecf→626d775f→
> f127a0c0→275cef10→8c106862）。新增 query_provenance 共享 authority，
> 删除 endpoint_fallback.py 与 legacy fallback 路径。WIP round1 NOT READY
> P1=3：GraphSession module-qualified 解析、`verify consistency --signal`
> missing bit 误 fail、fanout 丢 mapped missing bit 仍 exact；fix 8c106862 关闭
> 三 P1 + 五 P2，WIP round2 READY WITH CAVEATS P0=0/P1=0/P2=2（connected
> instance-array residual 登记、两处旧文档段）。无 cache/graph/snapshot bump；
> fingerprint graph_sha 02d725af5728，query_sha 更新。required gate/final
> closure pending；P215.4d/P215.5/P215.6 未开始。

> **计划修正（2026-12-18，P215.4c gate green）**：P215.4c 的 static gate
> 修复：`a014927d` 给 trace_profile node 加 TraceNode 注解，令 pyslang attr
> ratchet 归零（非 baseline 抑制）；`569d6e06` 行为保持地拆分 28 处 CRAP
> 复杂度（query_provenance/expr_bit_mapping/trace_common/signal/verification/
> consistency 等），无 noqa/阈值上调。required gate 在 main `569d6e06`：
> 398 passed / 2 deselected（`test_trace_lookup::test_exact_root_and_bit_parent`、
> `test_trace_manifest::test_manifest_bit_parent_and_missing`，WIP 复核确认在
> base 0cde27f9 同样失败）+ static no-pytest gate 全通过；log sha
> `52d87edf…`。no cache/graph/snapshot version bump；fingerprint graph_sha
> 02d725af5728；query_sha 更新。final closure review pending。

> **计划修正（2026-12-18，P215.4c closure）**：P215.4c 已完成并收口；required gate
> 398 passed / 2 baseline-identical deselected + static pass，log sha
> `52d87edf…`；closure review READY WITH CAVEATS P0=0/P1=0/P2=4 at 623320be；
> C-253 verified；cache 5.22/graph 79/snapshot 1.0 未变；graph fingerprint
> 02d725af5728，query_sha updated。**当前叶子切换为 P215.4d**（前置 P215.4c
> 已完成；P215.4 parent 仍 `<进行中>`），P215.5/P215.6 依赖链不变。
> P215.4c 残余归 P215.4d（connected instance-array、packed-member fanout/
> Session unknown projection、latent predicate refactor）、P215.5（contract/
> snapshot v2/golden）、P215.6（full canonical/GPGPU）。full canonical 仍留
> P215.6。未完成叶依赖不变。

> **计划修正（2026-12-18，P215.4d 开始）**：P215.4d 进入设计阶段；
> `docs/dev/P215_4D_TYPED_FIRST_QUERY_EXACTNESS.md` 由 OpenCode MiniMax design
> worker（session `ses_d78af20c6ffeVk6AkPY3rIoahk`）产出。覆盖 11 个 residual
> families（R1 concat、R2 bridge、R3 packed-member、R4 whole-target、R5 port/
> connection、R6 range lift、R7 driver contract、R8 per-ref DriverRef、R9
> instance-array、R10 packed-member fanout/Session parity、R11 legacy predicate）
> 与 phases A–E；任务 formal producer 建模仍 defer（不伪造 formal 节点）。
> 提出 Q1–Q7 待设计 review 确认；可能把 Phase E 拆 P215.4e（待 review 判定）。
> 版本策略未预分配：query-only phase 不 bump；真实 graph payload 改动需成对
> bump cache/graph 并枚举 fingerprint 变更；snapshot 1.0 不变，v2/golden 留
> P215.5。当前无代码/测试；待独立 design review。

> **计划修正（2026-12-18，P215.4d design review r1）**：独立 design review 在
> `be74b81d` 判定 NOT READY P0=0/P1=6/P2=7。P1：phase 依赖与 §6.2 执行顺序
> 自相矛盾；snapshot 1.0 old-snapshot classification 无机制（4c snapshot 缺 4d
> facts 仍可 exact）；R3/M2 direct member edge vs packed_member_unknown_mapping
> precedence 未定义（9 个 struct controls 红）；known-red/test adapt list 不准；
> Phase E connection contract 未充分；variant matrix 非确定且 range_lift 不可
> 执行。scheduler 接受 reviewer 决定：Q1 不加 range_lift / 不实现 M7（改 concat
> materialization，余者 bit_unknown）；Q2 packed-member fanout empty exact
> loads+unknown；Q3 canonical whole-target list；Q4 task-formal 仅作 limitation
> 不宣称 closed，需专 owner；Q5 把 R5/Phase E 拆为 **P215.4e** leaf（前置
> P215.4d，已新增）；Q6 版本策略待 P1-2/P2-5 修正；Q7 closed-enum mapping
> 按推荐。设计 r2 修订/re-review pending；无代码/测试。

> **计划修正（2026-12-18，P215.4d design r2）**：设计 r2 已按 review r1 的六个
> P1 修订：接受 Q1（无 range_lift/M7）、Q2（packed-member fanout empty exact
> loads + unknown）、Q3（canonical whole-target list）、Q4（task-formal
> formal-node producer 为 limitation，不冒充 closed）、Q5（R5/Phase E 归
> P215.4e）、Q6（版本策略待 snapshot 机制修）、Q7（missing_driver_contract
> mapping）；phase 顺序、snapshot 1.0 4d authority marker/legacy guard、
> R3 direct-member precedence、known-red/adaptation list、deterministic matrix
> 等在第一轮修订中重写。新增 **P215.4f** leaf 记录 task-formal formal-node
> producer 专 owner（前置 P215.4d）；scheduler 也记录 Q4 限制。设计 re-review
> pending；无代码/测试。

> **计划修正（2026-12-18，P215.4d design re-review r2）**：DevEco design review
> 在 8c8547bd 判定 NOT READY P0=0/P1=2/P2=7。P1-1..5 已关闭；P1-6 matrix
> determinism 未闭合（多个变更行仍 `?`/`or`/`pin`/`maybe`，F-PACKED-MEMBER-
> BITCHILD 的 `[top.y, top.x[0]]` 与 Q3 base-then-override 矛盾）；新 P1：M7
> 命名冲突（snapshot authority 机制称 M7，Q1 又说 remove M7 range-lift）。
> P2：intermediate/fresh snapshot marker 激活歧义、closed 21-kind 却加 22nd
> kind、task-formal owner P215.6 vs P215.4f、4d title 仍含 port-connection、
> F-BRIDGE-SLICE fixture 非法 SV、ascending part-select red 与 M4 边界、R5
> 标签冲突。设计 r3 修订/re-review pending。

> **计划修正（2026-12-18，P215.4d design r3）**：设计 worker 修订 r3 并解决
> 两个 P1：§7 matrix 去除非确定措辞并修正 F-PACKED-MEMBER-BITCHILD 与 Q3 一致；
> M7 现专指 snapshot authority，retired range-lift 改名 R7-old；P2s 修正
> 包括 phase-gated marker activation、22nd enum wording、task-formal owner
> P215.4f、R5=4e、legal bridge fixture、ascending boundary、rollback O1–O7。
> 依 r3 P2-4，本 note 前已把 4d leaf 标题中的 port-connection 移除；R5 仅归
> P215.4e。待独立 delta design re-review。

> **计划修正（2026-12-18，P215.4d design re-review r3）**：DevEco design review
> 在 77961ddb 判定 NOT READY P0=0/P1=1/P2=4。P1-B M7 naming closed；P1-A
> matrix partial：F-PACKED-MEMBER-NESTED-WHOLE 的 whole s.i/s 只 pin `[top.d]`
> /count1，但 fixture 还有 `s.i.g=d[0]`，应含 `top.d[0]`/count2 或拆 fixture；
> F-STRUCT-COPY-DIRECT-MEMBER depth1 应 `top.p2.data` 而非 `top.p.data`。
> P2：control-cell 条件措辞、§0.2 仍说 PLAN title 有 port-connection（已 trim）、
> block/generate default list 未全 pin、provenance header 旧 base。设计 r4
> 修订/re-review pending。

> **计划修正（2026-12-18，P215.4d design r4）**：设计 worker 修订 r4 关闭
> r3 P1-A：nested packed whole 改为 `[top.d, top.d[0]]` count2 并拆 g-only control；
> F-STRUCT-COPY-DIRECT-MEMBER depth1 改 `top.p2.data`/default 三段；block/
> generate depth1/default 全 pin。P2-1..4（条件措辞、§0.2 旧标题、default
> 列表、provenance header）已处理；matrix scan 无 ?/maybe/pin/or/if。设计
> r4 待独立 delta design re-review。

> **计划修正（2026-12-18，P215.4d design gate open）**：design re-review r4 在
> 9d410f2f 判定 READY WITH CAVEATS P0=0/P1=0/P2=2；P1-A/P1-B closed，matrix
> fully deterministic，Q1–Q7 recorded，R5=P215.4e、task-formal=P215.4f。
> Implementation gate OPEN：按 phase 0A→0B→1→2→3 实施，逐 phase targeted
> tests/static gates + WIP review + frozen-tree closure review；无 full
> canonical。两个 minor P2（partial-g claim status enum 明示、generate-local
> shadow / instance-sub 形状在 §9 权威）在 implementation record 中 settle。
> 尚无 P215.4d code/test 实现。

> **计划修正（2026-12-18，P215.4d implementation WIP round1）**：DevEco
> implementation worker 完成 branches phases 0A–3 的初版（commit b0c941ce，
> 尚未合 main）。独立 WIP review 判 NOT READY P0=1/P1=3/P2=7：P0 packed-
> member concat bit order reversed（p.a[0]=x[7] 而应 x[0]）；P1 old 4c
> net-init snapshot 仍 false exact；known-parent packed-member wipe；
> concat-LHS literal RHS 未 materialize。版本 5.25/82，graph_sha ff2e82f9…，
> 225 passed / 1 known ascending red。fix 后重新 WIP review。

> **计划修正（2026-12-18，P215.4d WIP round2 / merge）**：P215.4d 实现
> （phases 0A–3，commit 11bca747）已通过 WIP 复审 delta round2 READY WITH
> CAVEATS P0=0/P1=0/P2=2，并 merge 到 main（merge `061bb062`，base 18c1b48e）。
> WIP round1 NOT READY P0=1/P1=3/P2=7 的 P0（packed-member concat 位序）、P1
> （old 4c snapshot false exact、packed-member wipe、concat-LHS literal RHS）
> 已修；F-WHOLE-OVERRIDE M3 也已补齐。cache 5.26/graph 83，graph_sha
> ff2e82f9…，query_sha 更新，graph baseline 已 recapture。P2 残余：bit/member/
> chain list 为 nearest-hop-first 而非 pinned base-then-override（values/
> claims correct），old-snapshot concat-struct/hier-interface 端到端覆盖缺。
> required gate/final closure review pending。

> **计划修正（2026-12-18，P215.4d gate green）**：P215.4d 的 required gate
> 在 main `e5b5a46a` 通过：**378 passed / 1 deselected**（deselect 为
> base-identical P215.6-owned `test_ascending_part_select_bit_fanin_drops_duplicate_aggregate`）
> + static no-pytest gate 全通过；log sha `214bb957…`。Gate 修复：`02dae045`
> 修正版本 pin 5.26/83 与 R1/M1 已生效的 superseded expectations、线预算/
> CRAP 拆分（新 `array_metadata.py`/`whole_target.py`）；`e5b5a46a` 再拆
> whole_target CC20。Version 5.26/graph 83，graph_sha ff2e82f9…，graph
> baselines recaptured；无 full canonical。最终 closure review pending。

> **计划修正（2026-12-18，P215.4d closure）**：P215.4d 已完成并收口；required
> gate 378 passed / 1 deselected + static pass，log sha `214bb957…`；
> closure review READY WITH CAVEATS P0=0/P1=0/P2=2 at ec53331e；C-254
> verified；cache 5.26/graph 83/snapshot 1.0；graph fingerprint
> ff2e82f9…，graph baselines recaptured。**当前叶子切换为 P215.4e**
> （前置 P215.4d 已完成；P215.4 parent 仍 `<进行中>`），P215.4f/P215.5/
> P215.6 跟在后面。P2 残余：bit/member/chain driver order nearest-hop-first
> 与 pinned base-then-override 未统一、两个 old-snapshot end-to-end 覆盖缺、
> 部分存量函数 CC 增长；不阻断 4d closure。full canonical 留 P215.6。

> **计划修正（2026-12-18，P215.4e design start）**：P215.4e 进入设计阶段；
> OpenCode MiniMax design worker 产出 `docs/dev/P215_4E_PORT_CONNECTION_PROVENANCE.md`
> r1（146KB）。初稿覆盖 R5a–R5h：connection record schema/single producer、
> bit/range mapping、A02 exact claim closure、port endpoint stats、direction /
> constants、interface/instance-array/unpacked-array ports、traversal/projection
> parity、snapshot 1.0 additive connection marker/legacy guard；提出 M1–M6
> 共享 authority 链和 D1–D8 开放决策。版本不预分配；snapshot 1.0 不变；
> P215.5/P215.6 边界保留。独立 design review pending；尚无代码/测试。

> **计划修正（2026-12-18，P215.4e design review r1）**：独立 design review 在
> `140daa40` 判 NOT READY P0=0/P1=4/P2=7。P1：dynamic/unresolved select
> `top.arr[?]` placeholder 被当 exact（缺 T17/Rule Card state 与 `[?]` 删除）；
> port direction authority 分裂（ref/interface/top-level/consumer 漏列）；
> connection record schema/storage 不能保存 unconnected/unresolved 且 edge payload
> 可能 O(W²)；multi-source/whole-target stats/profile parity 未定义。P2 包括
> snapshot legacy predicate/phase timing、测试清单、matrix 条件措辞、modport
> direction context、expression escape、pipeline 插入顺序。接纳 reviewer D1–D8
> 推荐：graph-level `connection_records` + record_id 单权威、A02 exact closure、
> port stats 计入 exact connection facts、width mismatch/whole+bit 规则、
> additive 1.0 `connection_provenance_authority`/`legacy_connection_provenance`
> 复用 4d reason kind、interface whole port 不提升、thin wrapper、additive JSON
> contract 同批。设计 r2 修订/re-review pending；尚无代码。

> **计划修正（2026-12-18，P215.4e design r2）**：design worker 修订 r2（180KB）
> 并接受/记录 D1–D8：graph-level `connection_records`+record_id、A02 exact
> closure、port endpoint stats、width-mismatch/whole+bit 规则、additive 1.0
> connection authority marker（沿用 4d legacy kind）、interface whole port
> 不提升、thin get_instance_connection wrapper、additive JSON contract 同批；
> 补 dynamic/unresolved select 状态并移除 `arr[?]` false-exact、统一 direction
> authority/consumer inventory、multi-source/whole-target stat parity。以
> DevEco design re-review pending；无代码/测试。

> **计划修正（2026-12-18，P215.4e design re-review r2）**：DevEco design review
> 在 7b98593e 判 NOT READY P0=0/P1=1/P2=12。r1 的四个 P1 在规则/authority
> 层已实质关闭，但 §6 缺 `F-PORT-DYNAMIC-SELECT`（及 `F-PORT-DUP-RECORD`），
> 使 P1-1 closure artifact 不可执行；12 个 P2 包括 stale D1 prose、matrix
> disjunction、phase marker timing、warm-cache A02/消费者测试清单、stats 计数
> 引用、interface member direction/schema、target-filter pruning、M4 duplicate
> stats、fresh missing record 范围、direction write point、revision references。
> 设计 r3 修订/re-review pending。

> **计划修正（2026-12-18，P215.4e design r3）**：design worker 修订 r3：补
> §6 `F-PORT-DYNAMIC-SELECT`、`F-PORT-DUP-RECORD`，并处理 P2-1..13（stale D1、
> matrix disjunction、snapshot marker timing、warm-cache A02/direction-consumer
> tests、stats count 表、interface member schema、target-filter pruning、M4
> authority、missing-record 范围、direction write point/stale refs）。
> design re-review pending；无代码。

> **计划修正（2026-12-18，P215.4e design re-review r3）**：DevEco design review
> 在 8bf8c3da 判 NOT READY P0=0/P1=1/P2=7。r2 的 P1 已关闭（F-PORT-DYNAMIC-SELECT/
> DUP-RECORD 行完整）；新 P1：§3.7 stats 表 profile load_count 对 F-PORT-CONST/
> CONCAT/UNCONNECTED/UNPACKED-ARRAY-PORT 错写 0，与 §6/§2 和 F-PORT-A02-EXACT
> 的 depth1 fanout 矛盾。P2：dup-record deps 排序、top-level 无 record.direction、
> parent_endpoint_pruned T 行、interface-array 语义、M4 authority 措辞、iface
> modport claims、PLAN rev 72 vs 73。r4 修订/re-review pending。

> **计划修正（2026-12-18，P215.4e design r4）**：修订 §3.7 stats profile load_count
> 四个格（CONST/CONCAT/UNCONNECTED/UNPACKED-ARRAY-PORT →1），与前表一致；
> 加 parent_endpoint_pruned/T19、dup-record deps 顺序、top-level direction
> 范围、interface array 语义、M4 单 `driver_stats_outcome` authority、iface
> modport fixture、revision refs。design re-review pending；无代码。

> **计划修正（2026-12-18，P215.4e design re-review r4）**：DevEco review 在
> 664710f6 判 NOT READY P0=0/P1=1/P2=5。r3 stats P1 已修；新 P1 T19/M2
> target-filter retention 用 `--module top.u` 的示范不真实（--module 是结果
> fnmatch filter，不会 prune graph；build_graph(target_module='top.u') 反而
> 丢 top.u.a 保留 top.ia）。Scheduler 决定**缩 scope**：移除 T19/
> parent_endpoint_pruned 及 `--module` 目标滤波声明，记 `--module` vs
> GraphBuilder.target_module 语义不一致为 out-of-scope residual（P215.6/
> cleanup）；4e 不做新 filter API。P2 修正 DriverStatsResult/helper move、
> (0,0) canonical bit exemption、conn prefix、iface fixture 拆分、rev refs。
> 设计 r5 修订/re-review pending。

> **计划修正（2026-12-18，P215.4e design r5）**：完成 target_filter 缩 scope：
> 移除 T19/state D `parent_endpoint_pruned`/`--module top.u` 控制，记录 CLI
> `--module` 与 `GraphBuilder.target_module` 语义不一致为 P215.6/cleanup
> residual，不加新 filter API。修 P2：DriverStatsResult/helpers 核心化、
> canonical bit node (0,0) exemption、record_id 全串、iface fixture 拆分、
> PLAN rev 76。design re-review pending。

> **计划修正（2026-12-18，P215.4e design gate open）**：design re-review r5 在
> 63214653 判 READY WITH CAVEATS P0=0/P1=0/P2=2；design gate OPEN，implementation
> pending。残留 P2：target-filtered builds 可能留下 pruned port records（需 pin
> drop/build-after-filter 规则）；M4 仍允许两种 module layout（需 pin 一种）。
> target_filter 语义不一致继续归 P215.6/cleanup。下一步按设计 phase 实施 +
> WIP review + required gate + closure。

> **计划修正（2026-12-19，P215.4e implementation WIP round1）**：DevEco
> implementation worker 实现并 commit 503efafe（main merge 0517991a；并入
> ae0b4548 privacy docs fix）。独立 WIP review 判 NOT READY P0=0/P1=6/P2=10：
> direction 公共 projection 仍旧 NodeKind；width-mismatch shape 不一致/false
> exact；whole-target stats 与 profile mismatch；missing-record UNKNOWN 漏
> bit/port-derived descendants；interface member provenance 仍 heuristic/claim
> wrong；committed suite/static red（4c A02 KeyError machine、ruff duplicate
> imports）。版本 5.27/84，graph_sha 3864e016aeb8，无 full canonical。
> fix 后 WIP re-review pending。

> **计划修正（2026-12-19，P215.4e WIP round2）**：WIP round1 的 6 个 P1 全部修好
> 并独立验证（commit b17f4a2f）；WIP delta round2 判 READY WITH CAVEATS
> P0=0/P1=0/P2=6，merge allowed。残余 P2：inout partial-slice width、M4 物理 relocation/
> profile load_count、prefix fallback、top-boundary depth-1 exception、shared-parent
> any-exact、coverage 缺口。required gate 和 frozen-tree closure review pending。
> 版本 5.27/84，fingerprint 3864e016aeb8；无 full canonical。

> **计划修正（2026-12-19，P215.4e gate green）**：required gate 在 main
> `455ba415` 通过：569 passed / 1 deselected + static gate 全通过（mypy/schema/docs/
> stats/hygiene/privacy/semantic regex/iter markers/fingerprint/CRAP/line budget/
> lint）；log sha `c2f7ff81…`。Gate repair 455ba415 修正 3 个 path truncation
> regression（module_instance_graph _filter_neighbors 去除 owner→sub-signal
> BIT_SELECT hop；根因 3 paths/41 expansions → 75/5909 expansions 的 bit 回边绕行）、test_p197_2 A02 supersession（contradicted/
> verified，前后 base 证据）、target_top.body ratchet 与 ruff 清理。Version
> 5.27/84，graph_sha 3864e016aeb8，snapshot 1.0，无 full canonical。最终 closure
> review pending。

> **计划修正（2026-12-19，P215.4e closure）**：P215.4e 已完成并收口；required
> gate 569 passed / 1 deselected + static pass，log sha `c2f7ff81…`；closure
> review READY WITH CAVEATS P0=0/P1=0/P2=6 at 2ae17d54；C-255 verified；cache
> 5.27/graph 84/snapshot 1.0；graph_sha 3864e016aeb8。**当前叶子切换为
> P215.4f**（P215.4 parent 仍 `<进行中>`），P215.5/P215.6 跟在后面。P2 残余
> 见 C-255；target_filter mismatch 留 P215.6/cleanup。full canonical 留 P215.6。

> **计划修正（2026-12-19，P215.4f design start）**：P215.4f 进入设计阶段；
> DevEco design worker 产出 `docs/dev/P215_4F_TASK_FORMAL_PRODUCER.md` r1
>（607 行，45KB）。初稿覆盖 task-formal/output formal-node producer ownership：
> M-FORMAL（subroutine-scoped formals/locals）、M-CALLDEST、M-SUPPRESS、
> M-UNKNOWN；18 条 F-TASK-* variants；Before gaps 包括 task outputs false
> exact-empty、bare formals fabricated/collision、control-flow dependence、
> claim parity split、task_formal_unmodeled unproduced。设计 review pending；
> 尚无代码/测试。版本不预分配；snapshot 1.0；full canonical 留 P215.6。

> **计划修正（2026-12-19，P215.4f design review r1）**：DevEco design review
> 在 4c763773 判 NOT READY P0=0/P1=3/P2=7。P1：formal layout 用错
> `type_layout(declaredType)` authority（应 `symbol_layout`/`type_layout(type)`）；
> M-SUPPRESS 缺 symbol-scope resolver，formal 与 module-signal 同名会碰撞并错宽；
> D7 function/task parity completeness classifier 未定义。P2 含测试库存漏项、
> nested-call/initial 轴、snapshot legacy family marker、is_automatic 实际来源
> defaultLifetime、F1-a 顺序、token trigger、matrix count、consumer 漏项。
> reviewer 建议 F1=call-site/tokens/D7，F2=formals/suppress/collision。设计 r2
> 修订/re-review pending；无代码。

> **计划修正（2026-12-19，P215.4f design r2）**：设计 r2 关闭 review r1 的 3 个 P1：
> 改用 symbol_layout/type_layout(formal.type)；BitSelectHit 带 canonical
> symbol scope、加入 formal/module 同名 collision 与 top.f.tmp adoption；
> CallCompleteness 单权威定义 function/task 可建模性；采用内部 F1/F2
> 阶段。P2：补 adapted-test 清单、T21/T22、additive 1.0 family-level legacy
> marker、defaultLifetime、token trigger、24-row matrix、consumer
> classify_node/resolve_target/expr_bit_mapping。design re-review pending。

> **计划修正（2026-12-19，P215.4f design gate open）**：design re-review r2 在
> a9498d4c 判 READY WITH CAVEATS P0=0/P1=0/P2=5；design gate OPEN，implementation
> pending。内部 F1（call-site/tokens/D7）→ F2（M-FORMAL/M-SUPPRESS/collision）
> 计划保留。P2：NO_BINDING/PARTIAL 顺序、function reason kind、D12 目标检测、
> r2 docs commit 陈述、packed-struct width；在 implementation 过程中处理/记录。
> 无代码/测试。

> **计划修正（2026-12-19，Flow v2 应用）**：用户指示应用优化后的 flow；
> G1 gate-first 立即应用到 P215.4f：scheduler 已在 design gate 后固化
> `/tmp/gate_p215_4f_required.sh`（base d465bfb0；required §8 tests + affected
> controls + static no-pytest gate）。implementation worker 必须在请求 WIP
> review 前跑该脚本并绿；G2 P0/P1-only + P2 register；G3 design/WIP 两轮收敛
> 上限；G4 timebox/checkpoint；G5 closure 判定。详见 AGENT_WORKFLOW_RECORD
> §2.2 与 CODE_REVIEW_PROTOCOL §3.2.1 / TESTING.md Flow v2。

> **计划修正（2026-12-19，P215.4f WIP round1）**：Flow v2 gate-first 完成
> `87ff560c` 实现（F1/F2 + D7/D12），required gate 466 passed /1 deselected
> + static pass（log sha 9babc314…）；独立 WIP review 判 NOT READY P0=0
> P1=2/P2=11。P1：select-suffixed formal/local RHS 回归成 fabricated bare
> nodes（`i[0]`/`tmp[0]`）；formal/local frame 无 internal driver edges
> （fanin exact-empty）。P2：task D7 missing、`$random` output、unused arg、
> module metadata、literal id、recursion、coverage 等。仍需 fix 后 delta WIP
> re-review。

> **计划修正（2026-12-19，P215.4f WIP delta2 / Flow v2 cap）**：WIP round1 的
> 2 个 P1 已修（select-suffixed formal RHS、formal internal DRIVER edges）；但
> delta re-review round2 仍 NOT READY P0=0 P1=1/P2=9。新 P1：
> `_is_literal_token` 把任何含 `'` 的 token 当 literal，`o=i[2'd1]` 经
> module-unscoped `i[2'b1]` cross-module merge。按刚采纳的 Flow v2 F2-3
> （同一 leaf r1 + 一次 delta re-review 仍 P1 后不再盲加轮）**停在 cap**：
> 建议 scheduler 做一小范围 scope/design 决策：要么批准一次有界 third delta
> （只修 literal-token 根因 + two-module regression），要么把 sized-literal
> select 记明确 residual 并缩 scope/换方向。未获用户决定前不继续 patch。

> **计划修正（2026-12-20，P215.4f WIP delta3）**：用户批准**一次有界第三轮**并
> 要求以根因方向决定修复；round2 P1（literal-token 误判 indexed literal
> select）已按根因修：whole-token literal grammar、split select 先于 literal
> detection、two-module regression；commit a8ea185c。WIP delta3 判
> READY WITH CAVEATS P0=0/P1=0/P2=10；gate 474 passed/1 deselected + static。
> P2 含 unary-minus literal、task dynamic/mixed-runtime、input-binding edge 等，
> 已记录；closure review pending。

> **计划修正（2026-12-20，P215.4f closure review）**：frozen-tree closure
> review 在 2c6fb002 判 NOT READY P0=0/P1=2/P2=8，未 safe-to-close。它把 WIP
> round3 的两条 P2 重新按 severity 表定性为 P1：unary-operator literal 丢符号/
> 位取反（`~0`→0、`-1`→1）是 wrong exact；mixed `i+$random` 标 COMPLETE 并
> 丢掉 runtime driver。dynamic-task 与 input-binding 仍 P2。按用户“根因方向
> 修复”的授权继续：先修这两个 P1，再重跑 required gate，再 closure re-review。

> **计划修正（2026-12-20，P215.4f closure re-review round2）**：19983d06 的
> closure re-review 判 NOT READY P0=0/P1=1/P2=8。上一轮两条 P1（unary
> literals、mixed runtime）已验证修好；新 P1：X/Z and partial-X literals 在
> `_literal_eval`/`_format_literal` 中因 `hasUnknown` 被 collapse 成 `8'd0`
> （always producer 保留 `8'dx`）→ wrong exact。按用户根因授权，修同一 literal
> evaluator 的 unknown 保持，重跑 gate 和 closure re-review。

> **计划修正（2026-12-20，P215.4f / P215.4 closure）**：P215.4f 已完成并收口；
> closure re-review round3 在 41ea472c 判 READY WITH CAVEATS P0=0/P1=0/P2=9；
> required gate 478 passed /1 deselected + static pass（log sha 8287cf42…）；
> C-256 verified；cache 5.28/graph 85/snapshot 1.0；graph_sha 3864e016aeb8。
> 至此 P215.4 的全部子项 a/b/c/d/e/f 完成，**P215.4 parent <已完成>**；**当前
> 叶子切换为 P215.5**（snapshot v2 + cache version + golden refresh + contract
> sync）。P215.5 前置 P215.3.2g/P215.4 已满足；P215.6 full canonical 仍等待。

> **计划修正（2026-12-20，P215.5 design start）**：P215.5 进入设计阶段；
> DevEco design worker 产出 `docs/dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md` r1
>（695 行）。初稿覆盖 snapshot envelope 2.0、graph schema 2.0、cache 5.29、
> graph semantics 85 unchanged、IR 3 unchanged；一 writer/一 schema/一 IR gate；
> v1 reader compatibility matrix；pre-5.13 IR 显式 unknown/re-save by rebuild；
> one-time refresh only fingerprint baseline；contract docs sync。开放 B1–B5
> 待 design review。尚无代码/测试。

> **计划修正（2026-12-20，P215.5 design review r1）**：DevEco design review
> 在 f23f0a37 判 NOT READY P0=0/P1=1/P2=9。P1：missing `graph_version` 有三处
> 不一致定义（按 V 推断/镜像 envelope vs 固定 1.0）→ 同一 V2+literal payload
> direct read 拒绝但 save roundtrip 后接受，false-exact，破坏轴独立；需单一定义
> （missing G ⇒ 1.0 always，never mirror V）并补拒绝细胞。P2 含 V↔G 规则 owner、
> IR predicate 与 REASON_RANK、legacy IR false-negative、SNAPSHOT_SURFACE
> 矛盾等；B1/B2/B3 认可，B4 现做，B5 INDEX 已登记 moot。设计 r2 修订/re-review
> pending。

> **计划修正（2026-12-20，P215.5 design r2）**：r2 统一 missing graph_version
> 规则（always 1.0，never mirror V）；加 reject cells/F8b/I13；V↔G
> validate_graph_payload owner；IR check 放 REASON_RANK 末位；legacy IR
> 全文一致；B1/B2/B3 接受、B4 现在更新 SIGNAL_GRAPH_SPEC、B5 moot；P2 A–I
> 全部记录/处置。design re-review pending。

> **计划修正（2026-12-20，P215.5 design gate open）**：design re-review r2 在
> 13b8f694 判 READY WITH CAVEATS P0=0/P1=0/P2=4；design gate OPEN。残留 P2：
> PLAN detail 仍 r1、decision table 缺显性 2.0|1.0|literal reject row、F14 re-save
> 后 graph_version 未 pin、unknown V-present 行为隐含；cleanup only，implementation
> 记录中处置。下一步进 S1 实现与 gate-first。

> **计划修正（2026-12-20，Flow v2 应用 P215.5）**：design gate 后 scheduler
> 固化 `/tmp/gate_p215_5_required.sh`（base daf31829；§10 required tests +
> affected + static no-pytest gate）；implementation worker 请求 WIP review
> 前必须跑绿并报告 log path/sha。当前无实现代码/测试；版本仍 5.28/85/1.0。

> **计划修正（2026-12-20，P215.5 implementation checkpoint）**：DevEco
> implementation worker 在 /tmp/svq_p215_5_impl 完成 S1+S2，checkpoint
> `0a42e523`，新 `snapshot_schema.py` + tests 等；worker 自报
> `SVQ_WORKTREE=/tmp/svq_p215_5_impl /tmp/gate_p215_5_required.sh` 得到
> 347 passed / PYTEST_EXIT:0 / STATIC_EXIT:0（log /tmp/p2155_gate_committed2.log
> sha cf1d6b67…），fingerprint `68843dc2fe7f`；cache 5.29 graph 85 snapshot 2.0。
> 未合并 main；scheduler 复核 gate 和独立 WIP review pending。

> **计划修正（2026-12-20，P215.5 WIP round1）**：scheduler 复核 gate 后送
> independent WIP review；WIP NOT READY P0=0/P1=1/P2=6。唯一 P1：CACHE_VERSION
> 5.28→5.29 bump 后两个既有版本 pin 测试（test_p194_2a_build_identity:58、
> test_p215_3_3c_call_assign_layout:408）仍断言 5.28，且未进 gate EXTRA；
> 需更新为 5.29、将两文件加入 required gate、重跑并给新 log sha。其余
> 版本/兼容/IR/golden/contract 实测正确；6 P2 residuals。

> **计划修正（2026-12-20，P215.5 WIP delta2）**：WIP round1 的 P1（cache
> 5.29 两个测试 pin）已修；WIP delta2 判 READY WITH CAVEATS P0=0/P1=0/P2=8；
> required gate 375 passed + static pass（log sha 6fe9b753…）；版本 snapshot 2.0/
> cache 5.29/graph 85/IR 3，fingerprint 68843dc2fe7f。closure review pending。

> **计划修正（2026-12-20，P215.5 closure）**：P215.5 已完成并收口；closure
> review READY WITH CAVEATS P0=0/P1=0/P2=5 at 0a2fa3d6；required gate 375
> passed + static pass（log sha 6fe9b753…）；C-257 verified；snapshot 2.0/
> cache 5.29/graph semantics 85/IR 3；fingerprint 68843dc2fe7f。**当前叶子切换
> 为 P215.6**（end-to-end acceptance + independent review），其前置 P215.5 已满足。
> P215.6 将执行 full canonical/GPGPU/scope/CLI 验收；不再重开已闭语义。

> **计划修正（2026-12-20，P215.6 full canonical first run）**：P215.6 进入
> 验收；`SVQ_GATE_BASE=0a2fa3d6 bash tools/run_gates.sh` 的 full pytest 结果：
> **4287 pass / 177 failed / 126 deselected / 35 subtests passed（17m18s）**，
> log `/tmp/gate_p215_6_full1.log` sha256 `bbed88e5…`。由于 pytest 非零，脚本
> 在 static gates 前停止；当前不能 closure。下一步必须由 P215.6 triage 这 177
> 个失败（旧测试/已知 red/真实回归）并给对应 fix 或显式更新，之后重跑 full
> canonical + GPGPU/scope/CLI 等所有 P215.6 验收。

> **计划修正（2026-12-20，P215.6 acceptance/triage card r1）**：DevEco 产出
> `docs/dev/P215_6_END_TO_END_ACCEPTANCE.md`，triage 177 fails @c3eb65d3：
> **102 actual regression、40 stale pre-P215 test、31 update re-pin、1 env/unrelated、
> 3 documented P215.6-owned known-red**（76 files，合计 177）。首要修复顺序：
> F1 typed bit production/typed-first query → F2 condition/provenance → F3
> replication/alias/system-call → F4 ambiguity probes → F8 reds → F5–F7 re-pins
> after source freeze → F9 env rerun → static + full canonical。B2 scheduler
> 需裁定 “no bit_expansion producer call path” 与 P215.3.2g 仅保留 structural/
> CONNECTION use 的边界。Card review 尚未开始；P215.6 不 close。

> **计划修正（2026-12-20，P215.6 acceptance review r1）**：independent review
> 判 READY WITH CAVEATS P0=0/P1=5/P2=10。P1：p191_2 c2 误归 ENV（实为 >105s
> performance/hang regression）；scanner re-pin 方向为 actual 2548 vs claim
> 2717，不 account 169；acceptance C 的 CLI probe 被改；F1/F2 同 function_call
> 根因且 confidence 误归 producer；D1/D3 grep-only。可先做 F1/F3/F4 修复，
> 但 acceptance/closure 未 ready。card r2 修订/re-review pending。

> **计划修正（2026-12-20，P215.6 acceptance card r2）**：r2 关闭 review r1
> 五条 P1：p191_2 c2 改 REG perf/hang；scanner re-pin 改为 prove 169 delta；
> §5 C CLI probes 恢复并加 literal/repeat；F1/F2 按共同根因重分（F2a/b/c）；
> D1/D3 改精确 producer/census evidence。177 triage 重新和为 REG 102 / STALE
> 40 / UPDATE 32 / ENV 0 / KNOWN 3。acceptance re-review pending。

> **计划修正（2026-12-20，P215.6 acceptance re-review r2）**：r2 关闭 r1 的 5 个
> P1；仍判 READY WITH CAVEATS P0=0/P1=1/P2=9。新 P1：8 个文件/14 reds 没有
> fix-matrix owner（p191_1、load_tracer_adapter、boundary、trace_dynamic_index、
> p208_1、per_edge_evidence、verify_structural、waveform_end_to_end），另有
> 13 个 STALE failures 在 mixed files 无显式 pin owner，p200_13 仍 conditional。
> **implementation 可在已分配 batch F1/F2/F3/F4/F7 上开始，但 acceptance/closure
> 仍 blocked**。下一动作：先补齐未归属 owner，然后 F1 typed-bit/high-impact 修复。

> **计划修正（2026-12-21，P215.6 F1 first checkpoint）**：F1 worker 在
> /tmp/svq_p215_6_impl commit `f3b088c7`（未合 main）。共享根因：
> typed DRIVER stage 在 packed_member_layout 之前；packed-member bit target
> 缺 metadata→aggregate bit 映射；packed lift 拒绝只有 BIT_SELECT 的 aggregate。
> 修：stage 移到 packed_member_layout 后、`_packed_member_bit_target`、
> `_has_any_incoming`。F1 focused baseline 37 failed/98 passed → **31 failed/104
> passed**（6 fixed，0 new F1 fail）；控制 76p/18f（17 pre-existing +1 F7 baseline
> fingerprint）。Remaining F1: expression/const accepted-IR & literal operands
> (shared), memory bit synthesis, cross-module/generate bridges, dynamic fanout,
> deep nested member, p212_4 coarse-bus contract ruling. Full canonical 未重跑。

> **计划修正（2026-12-21，P215.6 F1 second checkpoint）**：F1 worker
> checkpoint `e4ca6ef6`（/tmp/svq_p215_6_impl；未合 main）。共享 expression/const
> authority：bit_mapping 二元 And/Or/Xor/Xnor 位传播、literal_bits、unsized
> decimal；expr_bit_mapping 接受 literal-foldable ops；endpoint_compiler
> unsized literal + materialize_expression_facts；typed_applicability calls it。
> F1 focused failures 37→31→**25**（passed 98→104→**110**；sha 6aeea428…）；
> 相关控制 47 passed/0。Remaining F1: signal-only dead-end lift vs green
> legacy_expression_mapping control（needs scheduler contract ruling）；memory
> array-element typed edge；cross-module/generate bridge；dynamic fanout；
> p212_4 coarse-bus contract. Full canonical not rerun; F1 not green。

> **计划修正（2026-12-21，P215.6 F1 third checkpoint）**：checkpoint
> `0a3205ef`（/tmp/svq_p215_6_impl；未合 main）。Scheduler 合同裁定：
> explicit unknown 优先；`TestDeadEndBitLifts` 的旧 bus fallback 是 legacy，
> 两行已按 ruling re-pin（无 fallback）。修 memory array-element typed copy
> 经同一 `_compile_edge` 的 `_compile_pair`，dynamic read transparency
> traversal；F1 focused **20 failed/136 passed**（从 37/98 → 31/104 → 25/110
> → 20/136）；controls 81p/15f（13 F6-preexisting +2 F7 baseline count）。
> Remaining F1：fanin parent-projection policy (cross-module/generate)、
> load-side/sign-bit、p212_4 coarse-bus、deep member、integer_width 等。
> Full canonical 未重跑。

> **计划修正（2026-12-21，P215.6 F1 fifth checkpoint）**：checkpoint
> `ad311ccb`（/tmp/svq_p215_6_impl；未合 main）。Scheduler ruling: 保持
> `inst_demo.in_a → u_adder.a → u_adder.sum → add_out` 整链（不 re-pin）。
> 修 `signal.py` top-boundary depth clamp（cross-module transitivity），并加
> unknown packed-parent guard；F1 focused **18 failed/138 passed**（20/136→18/138）；
> controls 92p/0。`generate_entry_isolation` 仍需 M3 whole-bus parent-source
> projection (driver side)。p212_4 `expression_load_is_bitwise` 是 load-direction
> signal-only bitwise gap（需 ruling），`struct_member_bit_layout` 与 P215.3.2g
> coarse-bus 注释冲突，`pure_bus` 合同保持 coarse。Full canonical 未重跑。

> **计划修正（2026-12-21，P215.6 F1 sixth checkpoint）**：checkpoint
> `ff4d41a9`（/tmp/svq_p215_6_impl；未合 main）。M3 whole-bus parent-source
> projection on fanin（whole_target.finalize_fanin_result）修 generate isolation；
> symmetric same-index bitwise exactness（expr_bit_mapping + source operand
> materialization）修 expression load；按 scheduler ruling re-pin superseded
> expr/dead-end tests 与 struct member；pure_bus 保持 coarse。F1 focused
> **11 failed/145 passed**（18/138→11/145）；controls 96p/2f（2 F7 baselines）。
> Remaining F1：deep nested member 2、signedness sign-bit 1、integer_width 1、
> p199_1/p194_5i/advanced_sv_features 1 each、documented coarse/STALE 3。

> **计划修正（2026-12-21，P215.6 F1 eighth checkpoint）**：checkpoint
> `1ca54a4a`（/tmp/svq_p215_6_impl；未合 main）。F1 focused 11→7→**4 failed/152
> passed**。第七轮：nested packed-member climb、concat whole-bus load
> canonicalization、signedness sign-bit，contract-justified re-pins。第八轮：
> pure-bus coarse 合同按 P215.1 恢复（source fix in `_handle_connection_source`），
> `multi_driver_no_cross_bit` 只 re-pin 旧 whole-bus 期待为 exact typed；
> controls 96p/2f（2 F7 baseline count）。Remaining F1：integer_width、
> p199_1 verify disposition、p194_5i dangling alias、advanced_sv_features
> parameter-width propagation。Full canonical 未重跑。

> **计划修正（2026-12-21，P215.6 F1 focused green）**：checkpoint
> `71809d09`（/tmp/svq_p215_6_impl；未合 main）。F1 focused **156 passed / 0
> failed**（log sha 2b3955b2…）；controls 130p/2f，2 个为 F7 frozen-count
> baseline（p215_2_6_parity bound/tag）。第九轮：p199_1 CLOCK 控制边→
> contradicted、advanced_sv_features parent width、integer_width 按 ruling
> explicit bit_node_missing、p194_5i 参数化 full-range alias 规范化。
> Next: independent F1 WIP review → F7 baseline re-pin → full canonical.
> F2–F9 untouched；无 full canonical。

> **计划修正（2026-12-21，P215.6 F1 merged + scheduler gate）**：F1 范围
> cherry-pick 到 main（最终 `ce251c81`，含静态修复）。scheduler-owned
> `/tmp/gate_p215_6_f1.sh`：251 passed + **static pass**（semantic-regex new 0,
> CC split, lint/type/docs/fingerprint green）；log sha `be38d5ff…`。此前 gate
> 17 new semantic-regex findings 已由 worker 结构性修复（无 allowlist）。
> 下一步 independent F1 WIP review；F2–F9/full canonical 仍未做。

> **计划修正（2026-12-21，P215.6 F1 WIP review）**：independent WIP review at
> main 6a8a442d 判 NOT READY P0=0/P1=3/P2=9。F1 focused 251 passed + static
> pass 已复核；P1：`test_add_suffix_bits` 将 REG re-pin 成 legacy + 删 guard；
> `test_p194_5i` 删除 dangling-alias fixture 前提；`test_p215_2_6_parity`
> 两个 count failures（79→87,22→38）未归 F7。下一步 worker 修这三个 P1，
> re-review；F7 parity re-pin 作为 F7 owner 记录。

> **计划修正（2026-12-21，P215.6 F1 WIP round2 READY）**：F1 WIP delta
> re-review at feec7a2f 判 **READY WITH CAVEATS P0=0/P1=0/P2=8**；三个前 P1
> 已关闭。scheduler gate `255 passed + STATIC_EXIT:0`（log sha ca13224b…）。
> F1 可进入 F7 baseline re-pin；随后 F2/F3/F4 等与最终 full canonical。
> 8 P2 residuals：integer/advanced_sv re-bucket、stage/fingerprint delta、
> coarse-direct-copy controls、concat promotion、focused tests、stale test name、
> scanner B6、F9 c2 hang。

> **计划修正（2026-12-21，P215.6 F2 progress）**：F2a 已修 query-confidence
> shared rule（scalar-bit confidence、fanin-only driver confidence、scalar const
> dedup），F2 focused 29 passed；F2b 经 scheduler D7 裁定（P215.4f D7 权威：
> COMPLETE call 必须 exact 且不 blanket mark）将 8 个旧期待 re-pin，无 source
> change；F2c port_ternary driver contract/provenance 已修。main `a1647cf9`。
> 扩 scheduler gate 后 **328 passed / 1 failed**：只剩
> `test_trace_batch::test_golden_batch_fanin_2_signals`（fanin 2 drivers + condition
> 期待未达）；static pass。未 full canonical。

> **计划修正（2026-12-21，P215.6 F2c closed）**：F2c trace_batch 根因是
> fanin top-boundary depth clamp（不是 condition 缺失）；移除后 conditional
> rx_fifo.mem driver 回收，且 dynamic-index push_data_i 按 explicit-unknown
> 不再作为 exact。golden 经 evidence re-pin。main `ef10addf`；scheduler gate
> 扩到 F2 后 **329 passed + STATIC_EXIT:0**（log sha 8019a196…）。
> F3 baseline 10 failed/57 passed。下一步 F3 producer clusters / F2 WIP review。

> **计划修正（2026-12-21，P215.6 F2 WIP review）**：F2 WIP review at c15cbe9d
> 判 NOT READY **P0=1 / P1=1 / P2=8**。F2 自身 74 passed、gate 329+static 已核，
> 但 merged tree 有 gate 外红：**5 `test_p215_4c_typed_first_query`（unknown
> absorption/confidence lost）**，以及 **2 P215.4a/4d（额外 top.u.y parent，
> 破 conservative/depth-1）**；在 F1 base 也失败，未归 F1/F2 gate。下一步
> 将 4a/4c/4d 加入 scheduler gate，修复/恰当地 re-pin 这 7 个 red 后重跑
> F1+F2，才可开 F3。

> **计划修正（2026-12-21，P215.6 F2 WIP round2 READY）**：F2 P0/P1 修复后
> delta re-review 判 **READY WITH CAVEATS P0=0/P1=0/P2=9**；4a/4c/4d 119 passed，
> expanded gate **448 passed + STATIC_EXIT:0**（log sha 34548a9c…），semantic-regex
> new 0，snapshot/IR 等 144 passed。F3 可开始；P2 residuals + F7/F9 + full
> canonical 仍待。

> **计划修正（2026-12-22，P215.6 F3 fixed）**：F3 baseline 10 failed/57 passed
> → **67 passed/0 failed**。修 replication/unknown-placeholder aggregation、
> alias driver contract、bit-select typed re-pin、runtime system-call marker
> retention（$random/$time）、scalar LHS concat materialization；F3 main code
> `6ddfa22b`。scheduler gate 扩到 F3 后 **537 passed + STATIC_EXIT:0**（log sha
> ea57f61a…）。下一步 F3 WIP review；F4–F9/full canonical 未做。

> **计划修正（2026-12-22，P215.6 F3 WIP READY）**：F3 WIP review 判
> **READY WITH CAVEATS P0=0/P1=0/P2=8**；F3 focused 67/67，expanded gate 537
> passed + static pass。主 caveat：`test_bit_select_hierarchical` 应从 REG
> 重分桶到 STALE/UPDATE，并加 bounded negative control。F4 可开始；acceptance
> 仍 open。

> **计划修正（2026-12-22，P215.6 F4 partial）**：F4 baseline 22 failed/70 passed
> → **14 failed/78 passed**；两轮 shared fixes：interface member bridge authority
> (wired builder), scalar port-bus fanin stop, cross-module bit-select typed re-pin,
> generate per-entry isolation；partial merged main `6e8e1a7f`，gate 537 passed
> + static pass（log sha 5a496d14…）。F4 remaining：genfor aggregation、wrapper/
> nested generate、project_adaptation、verify_consistency、p200_02、p198_10、
> instance_scope literal probes、p215_3_3a net-init flat bits。未 full canonical。

> **计划修正（2026-12-22，P215.6 F4 continued）**：F4 14→12 failed/80
> passed；修 scalar typed bit child authority、genfor single-bit dataflow、
> wrapper_passthrough contract、scalar port stop refine、F7 parity bound
> 87→89；latest partial merged main `e648fa8d`；gate 537 passed + static
> （log sha 0b05c5cb…）。F4 remaining 12：genfor bus aggregate、nested_generate、
> project_adaptation×2、verify_consistency、p200_02×2、p198_10×2、以及
> instance_scope literal 和 p215_3_3a net-init 两个需 scheduler contract ruling 的
> probes。未 full canonical。

> **计划修正（2026-12-22，P215.6 F4 partial 11）**：F4 12→11 failed/81
> passed；p200_02 mixed-bus/slice stats 按 typed-first 事实 re-pin；latest partial
> merged main `27383961`；gate 537 passed + static（log sha 9f60ba07…）。
> 诊断：a09 overlapping part-select 根因是 always_comb unary 表达式无 expression
> IR；p198_10 与 known p198_4 共享 ascending offset；project_adaptation runner
> exit 2/boundary 需诊断；verify consistency snapshot 返 verified=true 而非
> unknown；probe 项 (instance_scope literal / p215_3_3a net-init) 仍待 ruling。

> **计划修正（2026-12-22，P215.6 F4 partial 8）**：F4 11→9→8 failed
> / 84 passed。Scheduler ruling 应用：instance_scope typed literal 通过
> parse_const_token 排除；p215_3_3a net-init 不 synthesize flat bits，经
> signal_packed_dims + endpoint guard 源修。latest partial merged main
> `120161e6`；gate 537 passed + static（log sha 5c0b1ca6…）。Remaining 8：
> p200_02 a09 always_comb unary IR gap、p198_10×2 ascending、genfor bus
> aggregate、nested_generate、project_adaptation×2、verify_consistency。

> **计划修正（2026-12-22，P215.6 F4 partial 5）**：F4 8→5 failed/87 passed。
> 修 placeholder metadata 在真实 declaration layout 后残留（repair_known_layout
> 清 placeholder），通过 project_adaptation×2、verify_consistency；latest main
> `2ee407a6`，gate 537 passed+static（log sha be84a4be…）。Remaining 5：
> p200_02 a09 procedural unary IR attachment（always_comb expression IR 不存在）、
> p198_10×2 ascending declaration order（共享 p198_4 contract）、genfor bus
> aggregate、nested_generate wrapper chain。未 full canonical。

> **计划修正（2026-12-22，P215.6 F4 partial 4）**：F4 5→4 failed/88
> passed；nested_generate 修 wrapper port bit source 递归（reported vs expanded
> 分离），latest main `12111132`，gate 537 passed+static（log sha 51f76132…）。
> Remaining 4：p200_02 a09 需 procedural raw-RHS IR authority；genfor bus
> aggregate 需 DataFlowGraph segment expansion；p198_10×2 已 defer 到 F8b
> (ascending declaration-order contract)。未 full canonical。

> **计划修正（2026-12-22，P215.6 F4 partial 3）**：F4 4→3 failed/89
> passed；procedural expression-IR attachment authority landed：always_extractor
> attaches raw RHS AST, expression_ir stores procedural IR, endpoint_compiler
> compiles only marker + mappable structural op; Not same-index with guards。
> latest main `c387cff9`，gate 537 passed+static（log sha 6af41241…），fingerprint
> `0c472271…`。Remaining 3：genfor bus segment expansion；p198_10×2 deferred F8b。
> 未 full canonical。

> **计划修正（2026-12-23，P215.6 F4 batch almost complete）**：F4 22→2 failed
> （2 为明确的 p198_10 ascending F8b deferred）；genfor bus aggregate 修
> DataFlowGraph canonical parent dedup + typed bit projection，4 paths/y[i]。
> scheduler gate 扩 F4（除 p198_10）后 **626 passed + STATIC_EXIT:0**
> （log sha 46a5e7c0…）。F4 WIP review pending。未 full canonical。

> **计划修正（2026-12-23，P215.6 F4 WIP review）**：F4 WIP review 判
> **NOT READY P0=0/P1=1/P2=8**。F4 focused 90 passed，expanded gate 626
> passed+static；P1：新增 procedural-IR attachment 在 always_extractor
> `except Exception: return` 静默吞 build_expr 异常，违反 explicit-failure/
> S2 规则；需修并加负向控制。2 个 p198_10 仍 defer F8b。

> **计划修正（2026-12-23，P215.6 F4 WIP P1 fixed）**：always_extractor 不再
> except Exception 吞 build_expr 错误；expected ValueError/TypeError → edge
> 显式 procedural_ir_error marker + detail，无 root；其它异常 propagate。
> 新增 monkeypatch negative control。F4 focused 91 passed/2 deferred F8b；
> gate **627 passed + static**（log sha 1ebec9fc…）。F4 delta re-review pending。

> **计划修正（2026-12-23，P215.6 F4 WIP READY）**：F4 delta re-review 判
> **READY WITH CAVEATS P0=0/P1=0/P2=8**；F4 focused 91 passed / 2 deferred
> p198_10(F8b)，gate 627 passed+static（log sha 1ebec9fc…）。F5 可开始；
> acceptance 仍待 F5–F9、F7 re-pin、full canonical。

> **计划修正（2026-12-23，P215.6 F5 fixed）**：F5 baseline 24 failed/45 passed →
> **69 passed/0 failed**，typed exact-set re-pins with old→new reasons; thresholds
> replaced with exact typed graph pins + invariants. main `1d3b845f`; scheduler
> gate 扩 F5 后 **696 passed + STATIC_EXIT:0**（log sha b066e2d4…）。下一步
> F5 WIP review；之后 F6/F7/F8/F9、full canonical。

> **计划修正（2026-12-23，P215.6 F5 WIP review）**：F5 WIP review 判
> NOT READY P0=0/P1=1/P2=6。P1：`test_bit_select_truth.py:142-147` 把 expected
> filter 成 `n in graph.nodes()`，缺 required node 两侧同时消失；需只排除
> typed single-bit children，并加 missing-node negative control。F5 focused
> 69/69、gate 696 passed+static。下一步修 P1 re-review，然后 F6。

> **计划修正（2026-12-23，P215.6 F5 WIP P1 fixed）**：bit_select_truth 不再
> intersect expected with actual graph nodes；只排除 typed single-bit children，
> 并加 `_assert_required_nodes` + missing-node negative control；pure-bus test
> 改名、clock 3 bus+24 typed 显式分区。F5 focused 70 passed；gate **697
> passed + static**（log sha fc36f9df…）。F5 delta re-review pending。

> **计划修正（2026-12-23，P215.6 F5 WIP READY）**：F5 WIP round2 判
> READY WITH CAVEATS P0=0/P1=0/P2=6；F5 focused 70 passed，gate 697 passed+static
> （log sha fc36f9df…）。F6 可开始；acceptance 仍待 F6–F9、F7 re-pin、full
> canonical。

> **计划修正（2026-12-23，P215.6 F6 fixed）**：F6 baseline 23 failed/43 passed
> → 66 passed/0；helpers 改 `dst_end is not None` + typed marker、RangeRef、
> class-3 typed fanin re-pins。main `b785e270`；scheduler gate 扩 F6 后
> **763 passed + STATIC_EXIT:0**（log sha 4f2591ed…）。C-243 dispatch-class
> claim vs materialized typed facts 的 doc/claim 选项待 F6 review 裁定。

> **计划修正（2026-12-23，P215.6 F6 WIP review）**：F6 WIP review 判
> NOT READY P0=0/P1=1/P2=6。P1：C-243 仍称 port/always/ascending literal
> destination 是 legacy/boundary，但 `test_p215_3_2d` 现在断言 Option A typed
> facts。Scheduler 选择 **Option A**：更新 C-243/claims 为 dispatch-class
> authority 且 materialized typed facts coexist，并记录 supersession evidence；
> 不改回 source/test。待 worker 更新后 F6 re-review。

> **计划修正（2026-12-23，P215.6 F6 WIP P1 fixed）**：按 Option A 更新
> `CLAIMS.md` C-243 与 acceptance F6 row：C-243 是 dispatch-class authority，
> 不禁止 endpoint compiler 在完整 typed plan 下物化 port/always/ascending
> literal 的 typed bits；记录 old→new evidence。main `055f2779`；gate **763
> passed + static**（log sha 1ef89b21…）。F6 delta re-review pending。

> **计划修正（2026-12-23，P215.6 F6 WIP READY）**：F6 WIP round2 判
> READY WITH CAVEATS P0=0/P1=0/P2=7；C-243 Option A 记录 accepted，gate 763
> passed+static。F7 可开始；acceptance 仍待 F7–F9、F3b、scanner/c2、F8b、full
> canonical。

> **计划修正（2026-12-23，P215.6 F7 fixed）**：F7 baseline 16 failed/53 passed
> → 69 passed/0；baseline/API/stage/hints/scanner delta 2717→2546 proved
> (no allowlist additions) 等更新。main `2bfcdea0`；scheduler gate 扩 F7 后
> **832 passed + STATIC_EXIT:0**（log sha c961669f…）。F7 WIP review pending。

> **计划修正（2026-12-23，P215.6 F7 WIP review）**：F7 WIP review 判
> NOT READY P0=0/P1=2/P2=6。P1：D12 把 json_contract/bit_precision 整段 pop 后
> 比较 → 合同回归不可见；需只归一 intentional fields 并加 negative control。
> P1：C-104 scanner attribution 错（c3eb65d3 已 2548，F1–F6 只 -2；2717→2548
> 的 169 delta 早于 F1）。gate 832 passed+static。

> **计划修正（2026-12-23，P215.6 F7 WIP P1 fixed）**：D12 schema-key 路径
> 子集检查 + negative control 恢复合同可见性；C-104 attribution 改正为
> 2717→2548 早于 P215.6，2548→2546 是 F1–F6；C-149/C-158 stage 21→23
> 更正。gate **833 passed + static**（log sha 6db3d286…）。F7 delta re-review
> pending。

> **计划修正（2026-12-23，P215.6 F7 WIP READY）**：F7 WIP round2 判
> READY WITH CAVEATS P0=0/P1=0/P2=6；D12/C-104 P1s closed，gate 833 passed+
> static（log sha 6db3d286…）。F8 可开始；acceptance 仍待 F8/F9、F3b、c2、
> full canonical、独立 acceptance review。

> **计划修正（2026-12-23，P215.6 F8 fixed）**：F8 baseline 5 failed/21
> passed → 26 passed/0。F8a typed bit_parent lookup/manifest re-pins；F8b ascending
> destination pairing source fix in endpoint_compiler._compile_pair; p198_4/
> p198_10 green. main `70028612`; scheduler gate 扩 F8 后 **859 passed +
> STATIC_EXIT:0**（log sha d06bc0b5…）。F8 WIP review pending。

> **计划修正（2026-12-23，P215.6 F8 WIP review）**：F8 WIP review 判 NOT READY
> P0=0/P1=1/P2=5。P1：gate 外 `test_p215_3_2b_bus_takeover.py::
> test_multidim_whole_copy_is_explicitly_not_expanded` fail，actual
> top.p[0][i]→top.y[i] typed edges；F7 base 已存在，不是 F8 引发，但未拥有。
> 需把 3_2b suite 加 gate 并修 whole-multidim/element-select refusal 或 ruling。

> **计划修正（2026-12-23，P215.6 F8 WIP P1 fixed）**：3_2b gate-external
> red 根因是 packed element select 被当 flat 8-bit source；新增
> `_packed_element_source()` 拒绝 `ref_select=="element"` packed multidim
> 且无 array_element 的 SignalRef，保留 unpacked array elements；3_2b 13/13
> green，F8 focused+3_2b 40 passed；expanded gate 873 passed+static
> （log sha e0bfca3d…）。F8 delta re-review pending。

> **计划修正（2026-12-23，P215.6 F8 WIP READY）**：F8 WIP round2 判
> READY WITH CAVEATS P0=0/P1=0/P2=5；3_2b P1 closed，gate 873 passed+
> static（log sha e0bfca3d…）。F9 可开始；acceptance 仍待 F9、full canonical、
> P2 hardening。

> **计划修正（2026-12-23，P215.6 F3b/F9 fixed）**：F3b mode-switch cache
> re-pin 单 producer；F9 c2 16-file corpus 冷构建 **73s→34s**（不增 timeout），
> shared hot-path indexes/caching。gate **878 passed + static**（log sha
> 3f9b0d6f…）。下一步 F3b/F9 WIP review → full canonical/acceptance。

> **计划修正（2026-12-23，P215.6 F3b/F9 WIP READY）**：WIP review 判 READY
> WITH CAVEATS P0=0/P1=0/P2=7；focused 7/7，gate 878 passed+static；c2 cold
> probe 30.2s（formerly >105s）。Full canonical 可在 frozen HEAD 尝试；carry
> P2s (mode-change proof, cache invalidation test, equivalence controls, C-104
> comment 2546/2545, F1-F8/full-canonical residuals)。

> **计划修正（2026-12-23，P215.6 full canonical run2）**：`SVQ_GATE_BASE=c3eb65d3
> bash tools/run_gates.sh`：**4434 pass / 35 failed / 126 deselected / 35
> subtests passed**，12m34s；log sha 68e859a7…；pytest 非零，static gates
> 未跑。35 fails 分布 23 文件，含 graph_baseline 5、p213_3/p191_1 各3、
> p215_3_2f/conditional_bit_mapping/boundary/trace_overview 各2 等。全量仍不
> green，下一步 triage 并修这35（扩大 gate），再重跑 full canonical。

> **计划修正（2026-12-23，P215.6 canonical triage partial）**：35→16 failed
> （expanded gate 1130 pass/16 failed，static pass）；修 graph baselines 5
> recapture、ascending only width-mismatch reversal、unsized literal 42、
> p191_1 hint metadata、conditional_bit_mapping/boundary/load_tracer/p198_6/
> p215_3_3b/p198_10 mix re-pins 等。main code `23bfd15a`。Remaining 16：
> per_edge_evidence/trace_overview×2/precision_markers/verify_structural/
> waveform_end_to_end, function_task_truth, parameter_filter_truth, p200_03,
> p204_7_4, p215_3_2e, p208_1, p210_2, p215_3_2f, p215_3_3b, transitive_wrapper。

> **计划修正（2026-12-23，P215.6 canonical triage 35→9）**：array whole
> precision（is_array→bus）、packed element dims/refusal、ascending equal-width
> 等修；expanded gate 1137 pass/9 failed；main code fe54148c。Remaining 9：
> per_edge_evidence、trace_overview latency/async、trace_precision_markers、
> verify_structural、waveform_end_to_end、p200_03 struct port expand、p215_3_3b
> width-none、transitive_wrapper_fanin。未 full canonical。

> **计划修正（2026-12-23，P215.6 canonical triage 35→7）**：transitive wrapper
> PORT_OUT dispatch fallback（结构 metadata）修；p215_3_3b real-valued claim
> 原因 re-pin；expanded gate 1139 pass/7 failed，static pass。Remaining 7：
> per_edge_evidence、trace_overview×2、trace_precision_markers、verify_structural
> missing-port duplicate、waveform_end_to_end、p200_03 struct variable width
> placeholder (0,0)。

> **计划修正（2026-12-23，P215.6 canonical triage complete）**：剩余7→0 targeted
> 通过；scheduler gate **1146 pass / 0 fail**，static 在修正 PLAN 的计数措辞后
> 应 pass。修 typed connection exact、path evidence、overview latency/clock、
> structural dedup、struct placeholder layout、waveform bit_parent profile、
> gate conftest PYTHONPATH。main code `8d82a47b`。下一步 full canonical run3 +
> 独立 acceptance review。

> **计划修正（2026-12-23，P215.6 full canonical run3）**：**4467 pass / 2 fail**
> （test_p202_connection_scope instance-array 两个 old coarse expectation 未
> typed-aware）；修 P202 期望为 exact typed connection（5 whole-bus driver facts），
> 并由 worker 将 p202_connection_scope 加入 gate；main `521666ce`；gate **1156
> pass + static pass**（log sha a80c7f28…）。下一步 full canonical run4。

> **计划修正（2026-12-24，P215.6 full canonical run4 + acceptance B/C/D）**：
> full canonical run4 **4469 pass / 0 fail / 126 deselected**，static all pass；
> log sha e615315f…，freeze `3cf3972e`。B scope 19 pass，D1/D2 0 hits，D3 25 pass，
> D4 26 pass；C 7 CLI probes 全部 exact。GPGPU A smoke 进行中（已准备 pinned
> corpus；第一次用 /tmp/gpgpum-corpus 运行>30min 后中断重试）。

> **计划修正（2026-12-24，P215.6 acceptance A–E all PASS）**：GPGPU smoke
> ok=true, commit ca3817b4, modules 34, nodes 200252, all checks true; A–E 全
> PASS；evidence doc `docs/validation/P215_6_ACCEPTANCE_EVIDENCE.md`。full
> canonical run4 4469 pass / 0 fail / 126 deselected，static all pass；log sha
> e615315f…；freeze 3cf3972e。独立 final acceptance review pending。

> **计划修正（2026-12-24，P215.6 closure）**：P215.6 已 CLOSED；P215 root
> `<已完成>`。full canonical run4 4469 pass / 0 fail / 126 deselected + static
> all pass；A–E all PASS（GPGPU ok、scope 19、CLI 7 exact、D 51）；final
> acceptance review READY WITH CAVEATS P0=0/P1=0/P2=7 at 3d56aad0，safe to close；
> C-258 verified。当前项切换到 P193.10（P193.1–P193.9 已完成，audit ready）。

> **计划修正（2026-12-24，合并剩余三个外部验证叶为 P216）**：按用户
> 「可以，合并吧，这样维护成本少」将 P193.10 / P210.1 / P194.5d 合并为单一
> 阻塞叶 `P216 external validation closure`，内部保留三份证据包。外部输入
> （真实 trial users、SPI/tlul fixtures、external benchmark harness）未到，不
> 伪造数据、不宣称完成；当前项 P216 <阻塞>。

> **计划修正（2026-12-24，post-P215.6 独立审计 → P217）**：4 个独立 worker
> 在 5cc12a54 做 post-closure audit，发现 **P0=1 / P1=6 / P2=24**，并归档
> `docs/dev/P215_POST_CLOSURE_AUDIT_ISSUES.md`。用户要求记录 issue、调查
> 原因、更新 plan。新增当前叶 **P217 post-P215.6 independent audit P0/P1
> fixes**（前置 P215.6 已完成；其 closure 的 P0=0/P1=0 不再覆盖这些新反例）；
> P216 仍 <阻塞>（外部输入）。P0=`endpoint_compiler._compile_pair` 对
> width-mismatched ascending destination 反向映射；P1 含 dynamic claim false
> verified、snapshot from_json provenance 丢失、session checks=[] false verified、
> session unknown-target parity、paths/dataflow parity、snapshot order drift。

> **计划修正（2026-12-24，按 audit 分析重排 P217/P218）**：P217 = 先
> AUDIT-Q01 P0，再 Q02/S01/C01/C02/I01/I02 六个 P1，并新增差分/属性/跨 surface
> parity/roundtrip tests；新增 **P218 post-P215.6 audit hardening**（前置
> P217）固化 adversarial acceptance、逐项 triage 24 个 P2、收紧 re-pin 证据；
> P216 仍阻塞。验收从"测试绿/P0=0"升级为覆盖矩阵 + 独立语义 oracle + 最终
> full canonical；P215.6 的历史 closure 不再覆盖新反例。

> **计划修正（2026-12-24，语义正确性检查扩充 P218）**：按用户追问补全语义
> 检查面：Verilator 参数化 bit differential、invariant sweep、unknown/legacy/
> dynamic soundness 负控、serialization/order determinism、CLI×session×API×
> snapshot surface parity、contract-to-test traceability、mutation/coverage matrix。
> 这些是 P218 必须落地的 exit criteria，不是可选项；P217 仍先修 P0/P1。

> **计划修正（2026-12-24，P217 design r1）**：DevEco design worker 已验证 7 个
> 根因并产出 `docs/dev/P217_POST_CLOSURE_AUDIT_FIXES.md`（691 行）：Q01
> endpoint_compiler 反转 LSB-first dst specs（Verilator 证实）、Q02 dynamic
> claim 无 guard、S01 from_json 丢 provenance、C01 checks=[] 默认 connection、
> C02 session unknown-target 成功、I01 path/dataflow parity、I02 edge-order
> 漂移。10 Q01 variant matrix + 其他 6 个矩阵；P217 设计复审 pending。

> **计划修正（2026-12-24，P217 design review r1）**：独立 design review 判
> NOT READY P0=0/P1=5/P2=4；7 个根因已验证、Q01 删除反转正确。P1：Q01 也改
> graph bit edges（需 justified baseline recapture）、需 graph-sem/cache version
> bump、fingerprint 内容敏感需 recapture、Q02 unknown 不得生成 query_unknown、
> I01 folded-hop 输出合同不清。design r2 修订/re-review pending。

> **计划修正（2026-12-24，P217 design r2）**：r2 关闭 review r1 的 5 个 P1：
> Q01 graph-content 变化 + dedicated asc baseline；GRAPH_SEMANTICS_VERSION 85→86
> + cache invalidation；fingerprint edge-order-insensitive canonicalization + 一次
> recapture；Q02 marker-only dynamic unknown 无 query_unknown；I01 exact path/hop
> contract。P2 F–I 也处理。design re-review pending。

> **计划修正（2026-12-24，P217 design gate open）**：design re-review r2 判
> READY WITH CAVEATS P0=0/P1=0/P2=6。5 个 C P1 全部闭合；7 root cause verified。
> P2 N1–N6 必须纳入 implementation scope（paths JSON registry keys、KNOWN_LIMITATIONS
> ③ parity invariant docs、find_path/--all/GraphSession shape、I01 bus-pair scope、
> Q02 guard order、expression/fingerprint caveats）。design gate OPEN。

> **计划修正（2026-12-24，P217 implementation checkpoint）**：worker checkpoint
> `585f17e8`（worktree /tmp/svq_p217_impl，未合 main）完成 7 个 in-scope 修复：
> Q01 删反转 + GRAPH_SEMANTICS_VERSION 85→86 + edge-order canonical；
> Q02 marker-only dynamic guard；S01 from_dict provenance；C01 checks=[] sentinel；
> C02 session E_SIGNAL_NOT_FOUND/E_SIGNAL_AMBIGUOUS；I02 insertion order；I01 shared
> bit_select_expand。worker 报 targeted 248 passed + static pass（log sha 94a31a18…）；
> full canonical 未跑；scheduler gate/WIP review 待办。

> **计划修正（2026-12-24，P217 implementation merged + scheduler gate）**：
> implementation 585f17e8 → main `6d97226c`（含 generated result schema、privacy
> redaction、test hygiene、ruff fix）。scheduler gate `/tmp/gate_p217_required.sh`:
> **372 passed + STATIC_EXIT:0**（log sha 584167df…）。下一步独立 WIP review；
> full canonical after.

> **计划修正（2026-12-24，P217 WIP READY）**：independent WIP review 判
> READY WITH CAVEATS P0=0/P1=0/P2=7。7 个 audit findings 已复现并修复，gate
> 372 passed+static；WIP merge acceptable。P2 待办：`--all/--canonical`
> false-negative、find_path "shortest" docstring、coverage matrix gaps、
> P0 isolation sequencing deviation、缺 CLAIMS、Q02 dynamic/legacy precedence、
> raw audit report path normalization。下一步 CLAIMS + closure review/full canonical。

> **计划修正（2026-12-24，P217 WIP r2 READY）**：P2 cleanup 后 delta WIP
> review 判 READY WITH CAVEATS P0=0/P1=0/P2=5；383 passed+static；992-pair sweep
> 0 mismatch、--all/canonical normalize、find_path shortest fixed、legacy precedence
> fixed、CLAIMS C-259 added。剩余 P2：--all hash-seed order、cache test 未入 gate、
> C-259 引用 log sha 不一致、minor coverage。下一步修这些小项 → full canonical → closure。


> **计划修正（2026-12-24，P217 final P2 cleanup）**：--all sorted candidates
> determinism、cache_version test 入 gate、C-259 hash pin、Q01 负控与 asc baselines
> 补齐；main `e4377597`；official scheduler gate **387 passed + STATIC_EXIT:0**
> （log sha 46d91974…）。下一步 frozen-tree full canonical + independent closure review。

> **计划修正（2026-12-24，P217 full canonical pass）**：`SVQ_GATE_BASE=555635b0
> bash tools/run_gates.sh`：**4508 pass / 0 fail / 126 deselected**，static all pass；
> log sha 04fbf22d…（run1 7 fail 是 85→86/2545→2543 stale pins 已修）。
> independent closure review pending。

> **计划修正（2026-12-24，P217 closure）**：P217 完成并 CLOSED；full canonical
> 4508 pass / 0 fail / 126 deselected + static all pass；final closure review
> READY P0=0/P1=0/P2=3 at 50090985；C-259 verified。当前项切换至 P218。
> P216 仍阻塞。

> **计划修正（2026-12-24，P218 design r1）**：DevEco design worker 产出
> `docs/dev/P218_AUDIT_HARDENING.md`（643 行）：B0 harness（Verilator oracle/
> contract matrix/mutation）、B1 query/bit、B2 snapshot/IR、B3 structural、
> B4 CLI/session/docs、closure；24 P2 triage: 22 fix-now + Q07/S06 no-action
> with rationale；AUDIT-S02 = snapshot S02。design review pending。

> **计划修正（2026-12-24，P218 design review r1）**：independent design review
> 判 NOT READY P0=0/P1=2/P2=15。P1-1 oracle 单零向量探测对 bitwise/ternary/
> shift/sign-extension 不成立（需全赋值或真值表）；P1-2 5 个 Python mutation
> tasks 不能由 SV mutation gate 执行（需 Python mutation harness 或改 SV mutants）。
> design r2 pending。

> **计划修正（2026-12-24，P218 design r2）**：r2 831 行关闭 review r1 的
> 2 个 P1 + 15 个 P2：oracle 改 exhaustive truth-table support + AST guard
> independent generator；mutation 拆 SV mutants + new Python-mutation harness；
> 15 P2 decisions recorded，B0+B1 split checkpoint pre-declared。design re-review pending。

> **计划修正（2026-12-24，P218 design gate open）**：design re-review r2 判
> READY WITH CAVEATS P0=0/P1=0/P2=12；design gate OPEN。B0 harness 先行，
> B0+B1 后有 split checkpoint；P2 12 项作为 implementation caveats with owners。

> **计划修正（2026-12-24，P218 B0 checkpoint）**：B0 harness worker checkpoint
> `df755649`（worktree /tmp/svq_p218_impl，未合 main）：p218 oracle generator +
> checked-in oracle table + 8 B0 suites (worker measured 100 passed / 8.6s) +
> contract matrix + Python mutation gate + run_gates wiring。B1–B4 untouched。
> O-1 cordic residual actual 24 vs design 20 noted. Scheduler gate/WIP review pending。

> **计划修正（2026-12-25，P218 B0 gate green）**：B0 df755649 → main
> `99052210`。scheduler B0: 8 suites **100 passed**、contract matrix 9 rows、
> Python mutation 2/2、Verilator oracle 12 fixtures PASS、static PASS；
> B0 WIP review pending。

> **计划修正（2026-12-25，P218 B0 WIP READY）**：B0 WIP review 判 READY
> WITH CAVEATS P0=0/P1=0/P2=9；100 tests/gates verified。B1（Q03–Q06 + Q07 pin）
> next；B0+B1 后按 design 评估 split checkpoint。

> **计划修正（2026-12-25，P218 B1 gate green）**：B1 c52567d6 → main 6d042759；
> Q03-Q06 + Q07 pin；GRAPH_SEMANTICS_VERSION 86→87 + fingerprint recapture。
> scheduler: 242 passed; contract 10 rows; oracle 18 fixtures; mutation pass;
> static pass。B1 WIP review pending；其后检查 split S1–S4（S2 已现 graph churn）。

> **计划修正（2026-12-25，P218 B1 WIP NOT READY + S4 split）**：B1 WIP review
> 判 NOT READY P0=1/P1=0/P2=10；新 P0 `P218-B1-P0`（`{a[1],b[0]} & 2'b11`
> 两位双向 false drivers, precision=bit, no unknown；lead 复现）；触发 S4。
> 按 design §1.1 split B2–B4 → **P219**（B2 snapshot/IR/cache）、**P220**（B3
> structural）、**P221**（B4 CLI/session/docs + closure）。P218 缩到 B0–B1，
> 当前先修该 P0；B2 未开。

> **计划修正（2026-12-25，P218 B1 P0 fix）**：877aadb9 → main d1d29587：
> 修 `{a[1],b[0]} & 2'b11` 双向 false driver；`expr_bit_mapping`/`signal_traversal`
> fastpath 只用于非-IR/CONST，source base 修正，identity literal 去除；新增
> concat_and_bits/arith_shift oracle rows (20 fixtures)。scheduler gate 254 pass；
> oracle 20、contract 11、mutation pass、static pass；P218 delta WIP review pending。

> **计划修正（2026-12-25，P218 B0–B1 closure / P219 current）**：B1 WIP 新 P0
> 已由 `d1d29587` 修复；delta WIP review READY WITH CAVEATS P0=0/P1=0/P2=10。
> P218 B0–B1 现 `<已完成>`（full canonical 留到 P221 closure gate）；
> **P219** B2 snapshot/IR/cache 当前，P220 B3 / P221 B4 依次；P216 仍阻塞。

> **计划修正（2026-12-25，P219 B2 gate green）**：B2 e5f2edd6 → main b76bde14，
> 后修 semantic-string finding f396d5f0 → 7e980a80。scheduler gate **255 passed**
> + static PASS；contract 11/oracle 20。scheduler static 新发现修掉 (sentinel)。
> WIP review pending。

> **计划修正（2026-12-25，P219 B2 WIP READY）**：B2 WIP review 判 READY WITH
> CAVEATS P0=0/P1=0/P2=5；red-first 9 failures on base；S02–S05 verified。
> P2-1 S02 save-path laundering、P2-2 S05 missing/empty containers 待修；
> P2-3 scanner 2543→2542、P2-4 version-comment、P2-5 OBS-S2 CLI → P221。

> **计划修正（2026-12-25，P219 B2 P2 cleanup gate green）**：B2 P2s fixed:
> S02 save-path provenance stripping, S05 absent containers structured error, scanner
> 2542 pin, version comments, OBS-S2→P221. main 410900c2; gate **262 passed**
> + static PASS；delta WIP review pending。

> **计划修正（2026-12-25，P219 B2 delta READY）**：delta WIP review 判 READY
> WITH CAVEATS P0=0/P1=0/P2=2；prior P2 closed；262 pass。剩余：save 信任
> 非-1.0 crafted envelope、C-104 缺 P219 reason；修后 P219 close → P220。

> **计划修正（2026-12-25，P219 final B2 P2 fix）**：8bcf333a → main 2ee72b9f：
> SnapshotManager.save 对非1.0/None envelope 结构化拒绝，避免洗成 fresh；C-104
> 2542 provenance补因。scheduler gate **265 passed** + static PASS；review pending。

> **计划修正（2026-12-25，P219 B2 closure / P220 current）**：B2 final delta
> review READY P0=0/P1=0/P2=0 at 5432ea55；B2 closure（S02–S05 + S06 docs；
> final P2 全闭，gate 265+static）。**P219 `<已完成>`**；**P220** B3 structural
> 当前，P221 B4 最后。P216 仍阻塞。

> **计划修正（2026-12-25，P220 B3 gate green）**：B3 8136d872 + follow-ups
> (d1a03509, 5d5e50dd, 25d78b2e) → main 4cb0afdd。scheduler broad gate:
> **504 passed / 3 skipped (known external fixtures)**, static PASS; oracle 20,
> contract 11。graph semantics 88, fingerprint 8343bebc3304。WIP review pending。

> **计划修正（2026-12-25，P220 B3 WIP READY）**：B3 WIP review 判 READY WITH
> CAVEATS P0=0/P1=0/P2=2；7/7 red-first; 504 pass/static。P2: I05 dst_end node
> existence guard; version-88 content-change evidence prose-only。cleanup pending。

> **计划修正（2026-12-25，P220 B3 cleanup gate green）**：B3 WIP P2s closed：
> dst_end node-existence guard + version-88 14-edge content-change evidence.
> main 91207595; scheduler gate **505 passed / 3 skipped**, static PASS。
> delta WIP review pending。

> **计划修正（2026-12-25，P220 B3 closure / P221 current）**：B3 final delta
> review READY P0=0/P1=0/P2=0 at 762a63cf；I03–I07 + --all fields fixed,
> graph semantics 88，scheduler 505 pass + static。**P220 `<已完成>`**；
> **P221** B4 CLI/session/docs + audit-hardening closure 当前。P216 blocked。

> **计划修正（2026-12-25，P221 B4 gate green）**：B4 61893d19 + broad-gate fixes
> (9ddfc6ac) + generated schema (302b3927) → main 372536c8。scheduler gate
> **664 passed** + static PASS；oracle 20, contract 11。graph semantics 89；
> WIP review pending；之后 final full canonical closure。

> **计划修正（2026-12-25，P221 B4 WIP READY）**：B4 WIP review 判 READY WITH
> CAVEATS P0=0/P1=0/P2=3；664 pass+static。P2：session C07 仍 E_INVALID_REQUEST；
> session --filelist 仍 E_INVALID_REQUEST；CLI drivers/loads graph-only 顶层
> error_code null。修/登记后 final full canonical/closure。

> **计划修正（2026-12-25，P221 B4 P2 cleanup gate green）**：511d131f → main 2a48c9c6
> 关闭 session C07/C06 parity 与 C08 CLI 顶层 error_code。scheduler gate
> **667 passed** + static PASS；delta review pending，之后 final full canonical。

> **计划修正（2026-12-25，P221 B4 delta READY）**：delta review 判 READY WITH
> CAVEATS P0=0/P1=0/P2=3；3 new P2 留 closure note。frozen final full canonical +
> independent closure audit 下一步。

> **计划修正（2026-12-25，P221 full canonical pass）**：frozen main `0d2a570b`，
> `SVQ_GATE_BASE=19245a20 bash tools/run_gates.sh`：**4703 passed / 0 failed /
> 126 deselected** (+35 subtests), static all pass; oracle 20, contract 11,
> Python mutation pass, SV mutation 20/20; log sha 41e7c9fa…。independent closure
> review pending。

> **计划修正（2026-12-25，P221 final closure / full canonical 4703）**：P221 full
> canonical 4703 pass / 0 fail / 126 deselected + static pass；closure review
> READY WITH CAVEATS P0=0/P1=0/P2=5；C-263 added。P221 `<已完成>`；
> **P218–P221 hardening 全部关闭，当前只剩 P216（外部阻塞）**。

> **计划修正（2026-12-25，post-P221 practical-use audit → P222/P223）**：4 个
> 独立 worker 在 adf49e31 做实际使用审计：common/corner/long-chain/session，发现
> **P0=1 / P1=7 / low-risk=19** 并归档到 docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md。
> 新增 **P222** 当前（A01–A08：P0 verify-claim contradicted + 7 P1），**P223**
> 后继（19 low-risk triage + common/corner/long-chain gates + 最终 closure）；
> P216 回到 `<阻塞>`（外部输入仍 pending）。

> **计划修正（2026-12-25，P222 design r1）**：design worker 验证 8 root causes 并产出
> `docs/dev/P222_PRACTICAL_AUDIT_FIXES.md` (698 lines)：A01 verify_bit contradicted
> 优先 unknown；A02 controlflow；A03 static loads；A04 dataflow depth；A05 consistency
> default；A06 depth unknown；A07 param LHS；A08 paths bits。设计复审 pending。

> **计划修正（2026-12-25，P222 design review r1）**：independent design review 判
> NOT READY P0=0/P1=3/P2=12。P1: A03 descendant bit nodes overcollect; A07 retarget
> needs existing-typed-child guard; A07 expr shortcut gate still keeps false exact。
> design r2 pending。

> **计划修正（2026-12-25，P222 design r2）**：r2 关闭 review r1 的 P1+P2：
> A03 maximal static slices + bus project; A07 retarget same-assignment guard +
> accepted IR bypass shortcut; A01 both-endpoint parity; etc. design re-review pending。

> **计划修正（2026-12-25，P222 design re-review r2）**：NOT READY P0=0/P1=1/P2=3；
> P1-2/P1-3 已闭，A03 maximal-only 会漏掉 contained slice z=a[8]；A07 range V8
> 误述 + endpoint convention。design r3 pending。

> **计划修正（2026-12-25，P222 design r3）**：r3 收 A03 all static slices (including
> contained/single-bit), A07 numeric-select/existing-node retarget guard, typed
> BitRef dst_end, source-side fanout residual. design re-review pending。

> **计划修正（2026-12-25，P222 design gate open）**：design re-review r3 READY WITH
> CAVEATS P0=0/P1=0/P2=2；design gate OPEN。P2 caveats: A07 guard must check node
> *after* selected-destination materialization; A03 real-bus-parent projection predicate。
> implementation pending。

> **计划修正（2026-12-25，P222 implementation gate green）**：A01–A08 implemented;
> main a5403224 (incl. design gate, gate fixes, hygiene, complexity refactor).
> scheduler broad gate **862 passed / 3 skipped**; static PASS; graph semantics 90.
> WIP review pending。

> **计划修正（2026-12-25，P222 WIP review）**：WIP review NOT READY
> P0=0/P1=1/P2=6。A08 在 path 搜索前就查 projection，存在 found path 被压成
> found:null；P2: A07 orphan node / dst_end、IR gate、coverage、complexity、
> DEFAULT string。fix/re-review pending。

> **计划修正（2026-12-25，P222 WIP fix gate green）**：A08 precedence fixed (search
> first, unknown only on found:false), A07 orphan/dst_end/IR-gate, tests. main
> 94e5531e; broad gate **869 passed / 3 skipped**, static PASS. delta WIP review pending。

> **计划修正（2026-12-25，P222 WIP delta READY）**：delta WIP review READY WITH
> CAVEATS P0=0/P1=0/P2=4；A08 precedence fixed; A07 orphan/dst_end/IR gate fixed；
> 6 delta tests red-first; full canonical + closure pending。

> **计划修正（2026-12-25，P222 full canonical pass）**：full2 on f7805341:
> **4746 passed / 0 failed / 126 deselected** + static PASS; log sha abae400e…。
> full1 had 1 trace-profile precision regression, fixed by plain SignalRef bit-copy
> shortcut. independent closure review pending。

> **计划修正（2026-12-25，P222 closure / P223 current）**：final closure review
> READY WITH CAVEATS P0=0/P1=0/P2=3 (docs-only)。P222 A01–A08 fixed; full
> canonical 4746 pass / 0 fail / 126 deselected + static; closure gates pass.
> **P222 `<已完成>`**；**P223** low-risk triage + hardening 当前；P216 blocked。

> **计划修正（2026-12-25，P223 design r1）**：design worker 产出
> `docs/dev/P223_LOW_RISK_TRIAGE_HARDENING.md` (464 lines)：19 low + carried
> residuals 全部 triage；12 low fix + 6 defer+P224 + B07 no-action；加 common/
> corner/long-chain gates；design review pending。

> **计划修正（2026-12-25，P223 design review r1）**：NOT READY P0=0/P1=1/P2=8。
> P1: B15 snapshot-not-found taxonomy 遗漏 GraphSession `from_snapshot` 活路径；
> design r2 pending（B19/B14/B12/B15 ErrorCode/Q04 self-exclusion/B02 snapshot/split）。

> **计划修正（2026-12-25，P223 design r2）**：r2 613 lines 关闭 r1 P1 + P2s:
> B15 live GraphSession from_snapshot taxonomy; B19 ambiguity rows; B14 helper;
> B12 shared summary; B15 ErrorCode/_recovery; Q04 wording; B02 snapshot P224 residual;
> B12x structural. design re-review pending。

> **计划修正（2026-12-25，P223 design gate open）**：design re-review r2 READY WITH
> CAVEATS P0=0/P1=0/P2=2；design gate OPEN。P2: B15 SnapshotManager.load error
> behavior helper; B12x structural vocabulary. implementation pending。

> **计划修正（2026-12-26，P223 implementation checkpoint — incomplete）**：
> worker checkpoint `/tmp/svq_p223_impl` e3fd5007 (未合 main)：B10–B19/Q04/B02/
> B09/B22/B23 部分 source 已在；缺 new test_p223_* red-first、B19 manifest、
> docs/contracts、static/full gates。P223 未 closure；下一轮继续。

> **计划修正（2026-12-26，P223 implementation gate green）**：P223 implementation
> e3fd5007..79141558 merged; broad gate **1038 pass / 3 skipped**, static PASS;
> tests/docs/envelope gate included; WIP review pending。

> **计划修正（2026-12-26，P223 WIP READY）**：WIP review READY WITH CAVEATS
> P0=0/P1=0/P2=4。P2: deferred invariant assertions/C-265; nullable registry;
> docs bit_mapping token; params.checks echo。small cleanup → full canonical。

> **计划修正（2026-12-26，P223 WIP cleanup gate green）**：WIP P2s fixed;
> main e193340e; broad gate **1044 pass / 3 skipped**, static PASS. delta WIP review pending。

> **计划修正（2026-12-26，P223 WIP delta READY）**：delta review 判 READY
> P0=0/P1=0/P2=0；1044 pass/static。final full canonical + closure pending。

> **计划修正（2026-12-26，P223 full canonical pass）**：full1 had 17 failures
> (Q04 count regression etc), fixed by bac6d26f; full2 **4845 passed / 0 failed /
> 126 deselected** + static PASS (log sha 705321a4…); closure-only gates pass;
> closure review pending。

> **计划修正（2026-12-26，P223 closure / P224 current）**：P223 full canonical
> **4845 passed / 0 failed / 126 deselected** + static; closure review READY WITH
> CAVEATS P0=0/P1=0/P2=3 (docs-only)。P223 `<已完成>`；新增 P224 处理 design
> 承诺的 deferred items（7 low + B02 snapshot top-params）；P216 external blocked。

> **计划修正（2026-12-26，P224 design r1）**：design worker 产出
> `docs/dev/P224_DEFERRED_RESIDUALS.md` (789 lines)：8 deferred items 全 FIX；
> shared bit projection/fact/snapshot metadata authorities；design review pending。

> **计划修正（2026-12-26，P224 design review r1）**：NOT READY P0=0/P1=5/P2=8。
> P1: B01 dynamic unknown mechanism; B04 root cause; B06 missing shift re-pins;
> B03 scalar fixture; B05 nested conditional fold。design r2 pending。

> **计划修正（2026-12-26，P224 design r2）**：r2 关闭 review r1 的 5 个 P1：
> B01 explicit dynamic unknown; B04 override seam; B06 full shift re-pins; B03
> scalar Authority B; B05 full condition conjunction；P2/P3 addressed。design re-review pending。

> **计划修正（2026-12-26，P224 design gate open）**：design re-review r2 READY
> WITH CAVEATS P0=0/P1=0/P2=4；design gate OPEN。implementation pending。

> **计划修正（2026-12-26，P224 implementation checkpoint）**：worker checkpoint
> `/tmp/svq_p224_impl` 5df3860（未合 main）实现 8 项 P224；P224 tests 25 pass
> + regressions; static mostly pass；5 new semantic-regex findings（condition text
> composition）需 lead approval/baseline，未合 main；WIP review pending。

> **计划修正（2026-12-26，P224 implementation gate green）**：implementation
> 5df3860..ee897fc7 merged; lead approved 5 condition-text semantic-regex baseline
> entries; broad gate **1138 pass / 3 skipped**, static PASS; WIP review pending。

> **计划修正（2026-12-26，P224 WIP READY）**：WIP review READY WITH CAVEATS
> P0=0/P1=0/P2=6：docs/claims pack; Q04 literal-only wording; B05 metadata;
> B06 query-local CONST verify/paths + whole-bus; B08 loads recursion/matrix。
> small cleanup → full canonical → closure。

> **计划修正（2026-12-26，P224 WIP cleanup static green）**：WIP P2s + core-except
> fix + query_sha rationale/fingerprint recapture (tautology true) + CRAP refactor；
> main 29cb9ac2; static PASS. delta WIP review and final full canonical pending。

> **计划修正（2026-12-26，P224 WIP delta review）**：READY WITH CAVEATS
> P0=0/P1=0/P2=2。两个残余（KNOWN_LIMITATIONS stale deferred wording;
> longchain test queried top.s0 vacuous）已修；full canonical next。

> **计划修正（2026-12-26，P224 full canonical fail）**：frozen 6c0b45fd full canonical:
> 4864 pass / 19 failed / 126 deselected (log /tmp/gate_p224_full.log, sha adb1dbcb…).
> Clusters: bit query drift, rhs_syntax 0 results, extra const, unknown kind drift.
> triage/fix pending。

> **计划修正（2026-12-27，P224 full canonical pass）**：after 19-failure triage
> (a6ab4c15) full2 **4883 passed / 0 failed / 126 deselected** + static PASS;
> closure-only gates pass; closure review pending。

> **计划修正（2026-12-27，P224 closure / 只余 P216）**：P224 full canonical
> 4883 passed/0 failed/126 deselected + static PASS；closure review READY WITH
> CAVEATS P0=0/P1=0/P2=3 (docs-only, folded)。P224 `<已完成>`；current → P216
> external-blocked（用 `<待做>` 仅因 current 不能 `<阻塞>`）；无其他非阻塞 leaf。

> **计划修正（2026-12-27，P225 docs hygiene）**：P224 closure review P3 两个 docs nit（CURRENT_TODO closure HEAD label、KNOWN_LIMITATIONS 历史 block stale wording）做成 P225 docs-only leaf；P216 回 `<阻塞>`；当前 P225。

> **计划修正（2026-12-27，P225 docs hygiene closed）**：P225 已完成（CURRENT_TODO closure HEAD/addendum label; KNOWN_LIMITATIONS 历史 block 已收敛）；current 回到 P216 external-blocked。无其他非阻塞 leaf。

## 计划树

P0 建图层与查询层的结构化拆分 <已完成>
-- P0.1 图快照基线工具：图的节点/边 snapshot diff（拆 P0.2 的前提） <已完成>
-- P0.2 拆 `_trace_drivers_recursive`（343 行）：wrapper 跨实例 / 位级提升 / 自环分类 / q-d 互补 / 边过滤 / 源分类 六类规则拆成独立策略函数 <已完成>
-- P0.3 `GraphBuilder` 6 个后处理 pass 改声明式 pipeline（inputs/outputs，与 UnifiedTracer 一致） <已完成>
P1 视图层去双命名空间 <已完成>
-- P1.1 `visualize module` 换实例级边推导（不再依赖 MIG 的类型映射） <已完成>
-- P1.2 删 `ModuleInstanceGraph.port_to_internal` / `internal_to_port` / `get_internal_signal` / `get_port_path` <已完成>
P2 边缘场景补测 <已完成>
-- P2.1 位选跨模块 / interface 成员 / inout 三态 / class-struct 成员 的 drive-load 回归 <已完成>
P3 长期 backlog <已完成>
-- P3.1 `UnifiedTracer` 三个巨型私有方法（173 / 134 / 151 行） <已完成>
-- P3.2 缓存只有总量 LRU 上限，无"按工程过期" <已完成>
-- P3.3 [docs/EXP_IDEAS.md](docs/EXP_IDEAS.md) 的 10 条退役想法 —— 未来逐个重做 <已完成>

P57 ub-mode 纪律合并：复杂度棘轮门禁 + 术语表 <已完成>
-- P57.1 复杂度棘轮门禁 tools/check_crap.py（crapper 为唯一复杂度实现） <已完成>
-- P57.2 术语表 docs/GLOSSARY.md（四组归类，唯一命名处） <已完成>
-- P57.3 文档登记与检查器接入（WORKFLOW §5 / INDEX / REVIEW_CHECKLIST / CODING_STYLE §12） <已完成>
-- P57.4 提交与全量回归验证（独立分支，可撤销） <已完成>

P58 可视化重定位：结构审查与动态子图计划 <已完成>
-- P58.1 决策记录 + P59~P62 完整计划 <已完成>

P59 旧可视化资产清理 <已完成>
-- P59.1 资产盘点与冻结 <已完成>
-- P59.2 删除/归档旧命令与渲染器 <已完成>
-- P59.3 文档/测试/registry 收口 <已完成>

P60 graph subgraph 动态子图 <已完成>
-- P60.1 设计与 JSON schema <已完成>
-- P60.2 core 实现 <已完成>
-- P60.3 CLI/测试/文档 <已完成>

P61 结构审查 findings（对称性；typo 为独立项目） <已完成>
-- P61.1 结构特征与对称性检查 <已完成>
-- P61.2 finding schema + verify structural <已完成>
-- P61.3 测试/文档 <已完成>

P62 局部 review artifact / debug 交互 <已完成>
-- P62.1 finding 局部 SVG/HTML <已完成>
-- P62.2 交互式 debug gate 评估（结论 no-go，不开发 UI） <已完成>

P63 class / constraint / covergroup 语义增强 <已完成>
-- P63.1 class relations 增强（约束块/covergroup 摘要） <已完成>
-- P63.2 trace constraints <已完成>
-- P63.3 trace covergroups/coverpoints/covergroup <已完成>
-- P63.4 测试与文档 <已完成>

P64 constraint 继承链 + rand 标记 <已完成>
-- P64.1 继承成员 CLASS_PROPERTY 升级 <已完成>
-- P64.2 constraint defined_in/inherited <已完成>
-- P64.3 rand 标记 + 测试/文档 <已完成>

P65 UVM sequence/factory 静态关系 <已完成>
-- P65.1 role + factory registration <已完成>
-- P65.2 factory_create/sequence_calls/p_sequencer <已完成>
-- P65.3 测试与文档 <已完成>

P66 语义提取 regex 纪律（仅 UVM 宏例外） <已完成>
-- P66.1 规则/检查器/方法调用 semantization <已完成>
-- P66.2 测试/文档/全量回归 <已完成>

P67 可用性验证包：性能 + 反幻觉 walkthrough <已完成>
-- P67.1 查询性能 harness + 3 设计 <已完成>
-- P67.2 反幻觉 CDC walkthrough <已完成>
-- P67.3 结果文档/README/回归 <已完成>

P68 README 项目描述校准 <已完成>
-- P68.1 定位/能力/验证状态同步 <已完成>

P69 长程结构查询对照基准 <已完成>
-- P69.1 对比矩阵/任务/评分协议 <已完成>
-- P69.2 4-task pilot + ground truth <已完成>
-- P69.3 12 题 + source 隔离 <已完成>
-- P69.4 12-task 准确率/成本报告 <已完成>
-- P69.5 token/tool-call 统计 <已完成>
-- P69.6 12-task seed2 + 软隔离 <已完成>
-- P69.7 硬隔离 12×2 fixed（P87；3rd seed 不做） <放弃>

P71 agent 查询可靠性修复 <已完成>
-- P71.1 --top + top_modules/top_ambiguous <已完成>
-- P71.2 driver_count 与 self-edge 对齐 <已完成>
-- P71.3 bit_fallback / top 字段显式化 <已完成>
-- P71.4 测试/契约/文档 <已完成>

P72 filelist 编译失败显式分类 <已完成>
-- P72.1 E_FILELIST_INCOMPLETE/INVALID + E_ELABORATION_FAILED <已完成>
-- P72.2 测试/文档 <已完成>

P73 项目目标/计划/测试缺口审计 <已完成>
-- P73.1 审计文档与下一步排序 <已完成>

P74 交互式 debug 场景 pilot <已完成>
-- P74.1 三场景 fixture + ground truth <已完成>
-- P74.2 连续追问 harness / 模型运行 <已完成>
-- P74.3 结果与场景评估 <已完成>

P75 covergroup bin_details 暴露 <已完成>
-- P75.1 CLI bin name/kind/values + contract/test <已完成>

P76 interactive debug 后续修复 <已完成>
-- P76.1 paths --canonical <已完成>
-- P76.2 未建模 control 显式 unknown <已完成>
-- P76.3 class relative name/scope 提示 <已完成>
-- P76.4 测试/契约/文档 <已完成>

P77 port-map ternary expression 子图 <已完成>
-- P77.1 AGENTS ub-mode + failing tests <已完成>
-- P77.2 PortBinding/lowering -> OP_TERNARY + BRANCH_* <已完成>
-- P77.3 trace/controlflow 读分支边 <已完成>
-- P77.4 文档/全量门禁 <已完成>

P78 P0：post-P77 deep_chain 行为验证 <已完成>
-- P78.1 3 模型 × 1 seed 重跑 <已完成>
-- P78.2 结果/失败点/下一步 <已完成>

P79 P1 交互式 debug 稳定性 <已完成>
-- P79.1 P1 harness + seed2 运行 <已完成>
-- P79.2 结果/稳定性/下一步 <已完成>

P80 实验资产盘点 <已完成>
-- P80.1 multi-turn / long-range / hard-isolation 清单 <已完成>

P81 long-range 统一 runner <已完成>
-- P81.1 run_long_range.py + hard sandbox <已完成>
-- P81.2 1 task smoke + 文档 <已完成>

P82 long-range 4-task pilot <已完成>
-- P82.1 4 题 × 2 模型 × 2 臂 × 2 seed <已完成>
-- P82.2 结果/失败点 <已完成>

P83 long-range 查询协议修复 <已完成>
-- P83.1 --depth 1 / queries / fact check <已完成>
-- P83.2 4 题 ×2 seed 复跑 <已完成>

P84 constraint/mux 邻域场景 <已完成>
-- P84.1 邻域 fixture + deterministic truth <已完成>
-- P84.2 agent pilot <已完成>
-- P84.3 结果/边界 <已完成>

P85 neighborhood source/T2 pilot <已完成>
-- P85.1 neighborhood runner + fact check <已完成>
-- P85.2 2 场景 ×3 模型 ×2 臂 ×2 seed <已完成>
-- P85.3 结果/决策 <已完成>

P86 统一双评分 <已完成>
-- P86.1 canonical + semantic scorer <已完成>
-- P86.2 bench 接入/测试/文档 <已完成>

P87 12-task fixed protocol <已完成>
-- P87.1 12-task fixed seed1 <已完成>
-- P87.2 seed2/汇总 <已完成>

P88 外部 VeriBug 验证（成本过高，跳过） <放弃>
-- P88.1 Icarus/VeriBug adapter 与小样本 <放弃>

P89 最终验证摘要 <已完成>
-- P89.1 能力边界/未验证项固化 <已完成>

P90 agent 查询成本归因 <已完成>
-- P90.1 3 任务 cold/warm 归因 <已完成>
-- P90.2 决策：暂停 serve/batch，先修 cache/telemetry <已完成>
-- P90.3 DSH session 真实 telemetry 调查 <已完成>

P91 大 filelist top-aware 裁剪 <已完成>
-- P91.1 保守 scanner + `filelist prune` CLI <已完成>
-- P91.2 AXI/SERV 实测与边界 <已完成>

P92 snapshot 预构建（D） <已完成>
-- P92.1 snapshot PathResolver + paths --from-snapshot <已完成>
-- P92.2 AXI/SERV 实测与边界 <已完成>

P93 A/D 充分测试 <已完成>
-- P93.1 prune fallback/边界测试 <已完成>
-- P93.2 snapshot/paths 一致性与 12-task pruned matrix <已完成>

P94 A+D vs 原版模型对比 <已完成>
-- P94.1 A+D T2 snapshot runner <已完成>
-- P94.2 12 题 seed1 对比/边界 <已完成>

P95 严格 A/D agent 协议 <放弃>
-- P95.1 repo deny + query-only workspace <放弃>
-- P95.2 24-cell 严格重跑 <放弃>

P96 sv_query skill pilot <已完成>
-- P96.1 通用 skill + 3-cell pilot <已完成>
-- P96.2 负结果/边界 <已完成>

P97 inline skill prompt pilot <已完成>
-- P97.1 skill 内容直接注入 prompt <已完成>
-- P97.2 3-cell A/B/负结果 <已完成>

P98 受限 svq_query 工具 pilot <已完成>
-- P98.1 DSH tool + patch（禁 bash/fs） <已完成>
-- P98.2 DeepSeek 3-cell pilot <已完成>
-- P98.3 12 题 ×2 模型 ×2 次 <已完成>

P99 Worker 辅助工具硬化 <已完成>
-- P99.1 compact.js/tests/README <已完成>
-- P99.2 重装 + 3-cell smoke <已完成>

P100 svq_query details / neighborhood <已完成>
-- P100.1 kind/condition/distance details <已完成>
-- P100.2 mux details probe <已完成>
-- P100.3 bounded neighborhood BFS <已完成>

P101 neighborhood condition schema <已完成>
-- P101.1 conditions + condition_atoms <已完成>
-- P101.2 mux depth5 条件复测 <已完成>

P102 Worker 辅助 BFS 测试 <已完成>
-- P102.1 可注入 queryFn 的 neighborhood.js <已完成>
-- P102.2 7 个 BFS Node tests + smoke <已完成>

P103 deep_chain tool probe <已完成>
-- P103.1 3-step path+neighborhood <已完成>
-- P103.2 负结果/边界 <已完成>

P104 granular path <已完成>
-- P104.1 path --all + 最细变体 <已完成>
-- P104.2 deep_chain 复测 <已完成>
-- P104.3 xor 语义边界 <已完成>

P105 svq_query evidence intent <已完成>
-- P105.1 file/line/source_context <已完成>
-- P105.2 deep_chain 7/7 复核 <已完成>

P106 evidence 默认关闭回归 <已完成>
-- P106.1 12 题 ×2 模型 evidence=false <已完成>

P107 Worker 辅助 evidence 测试 <已完成>
-- P107.1 evidence.js 注入式重构 <已完成>
-- P107.2 13 tests / 36 total <已完成>

P108 evidence=true 成本 <已完成>
-- P108.1 3-cell ×2 模型对照 <已完成>

P109 svq_query 默认决策 <已完成>
-- P109.1 opt-in profile，不做全局默认 <已完成>

P110 Blind realistic validation <已完成>
-- P110.1 首轮 blind/发现 path 默认 bug <已完成>
-- P110.2 fresh set 9/10，false-confident 0 <已完成>

P111 Snapshot/evidence 一键化 <已完成>
-- P111.1 setup_snapshot.py + env <已完成>
-- P111.2 新 snapshot e2e 10/10 <已完成>

P112 Explicit unknown/abstention 合同 <已完成>
-- P112.1 not_found/ambiguous/truncated <已完成>
-- P112.2 confidence + evidence 绑定 <已完成>

P113 Contract blind + interface fixes <已完成>
-- P113.1 5 contract tasks <已完成>
-- P113.2 F1-F4 contract fixes <已完成>
-- P113.3 deep_path + source-root inference <已完成>

P114 Fresh untouched blind validation <已完成>
-- P114.1 5 new tasks ×2 models <已完成>
-- P114.2 10/10, false 0 <已完成>

P115 10-task ×2-seed validation <已完成>
-- P115.1 10 new tasks ×2 seed <已完成>
-- P115.2 39/40 valid JSON, false 0 <已完成>

P116 Answer JSON format robustness <已完成>
-- P116.1 tolerant parser + json_repaired <已完成>
-- P116.2 P115 rescore 40/40 <已完成>

P117 Constrained verify claim <已完成>
-- P117.1 verify claim --from-snapshot <已完成>
-- P117.2 tool intent=verify <已完成>
-- P117.3 3 claims ×2 模型 6/6 <已完成>

P118 OpenTitan UART real-project pilot <已完成>
-- P118.1 filelist + snapshot <已完成>
-- P118.2 5 real tasks ×2 模型 <已完成>
-- P118.3 记录 edge-evidence 缺口 <已完成>

P119 Edge-level source evidence <已完成>
-- P119.1 snapshot edge source_location/expression <已完成>
-- P119.2 tool edge_evidence + source fallback <已完成>
-- P119.3 OpenTitan T3 复测 <已完成>
-- P119.4 trace evidence --from-snapshot edge fallback <已完成>

P120 OpenTitan T5 answer schema <已完成>
-- P120.1 explicit verify claims + status-only schema <已完成>
-- P120.2 T5 2/2 <已完成>

P121 OpenTitan continuous run <已完成>
-- P121.1 5 tasks ×2 模型连续跑 <已完成>
-- P121.2 9/10；canonical path 歧义 <已完成>

P122 Canonical path + runner hardening <已完成>
-- P122.1 path 默认 canonical <已完成>
-- P122.2 per-cell timeout/isolation <已完成>
-- P122.3 continuous 10/10 <已完成>

P123 OpenTitan I2C second-block pilot <已完成>
-- P123.1 i2c filelist/snapshot <已完成>
-- P123.2 3 tasks ×2 模型 6/6 <已完成>
-- P123.3 纠正 worker 两处语义误判 <已完成>

P124 Independent task intake <已完成>
-- P124.1 从 OpenTitan DV testplan/checklist 提取 3 个任务 <已完成>
-- P124.2 人工 spec/source ground truth <已完成>

P125 Execute independent intake tasks <已完成>
-- P125.1 修正 discovery/direct-driver/unknown/canonical schema <已完成>
-- P125.2 3 tasks ×2 模型执行 <已完成>
-- P125.3 决定 search/verify/stop <已完成>

P126 文档/运维刷新 <已完成>
-- P126.1 CURRENT_TODO 刷新 <已完成>
-- P126.2 TESTING 刷新 <已完成>
-- P126.3 EXTRACTION_COVERAGE / KNOWN_LIMITATIONS 刷新 <已完成>

P127 两个新增 DV-derived 任务 <已完成>
-- P127.1 UART TX override + I2C SDA interference <已完成>
-- P127.2 alias/root schema 修正 <已完成>

P128 Freeze v0.3.0-agent-query <已完成>
-- P128.1 freeze doc + tag <已完成>

P129 Clean-clone/tag install smoke <已完成>
-- P129.1 tag clone + setup_snapshot + query/verify smoke <已完成>

P130 冻结后长任务回归 + testbench 角可行性 <已完成>
-- P130.1 12-task regression 24/24 <已完成>
-- P130.2 OpenTitan TB 候选调查 <已完成>

P131 coverage limitation schema <已完成>
-- P131.1 builtin-shadow root cause <已完成>
-- P131.2 explicit CLI/schema limitation <已完成>
-- P131.3 strict regression tests <已完成>

P132 constraint neighborhood query <已完成>
-- P132.1 cross-block co-constraint graph <已完成>
-- P132.2 importance metrics <已完成>
-- P132.3 synthetic + I2C smoke <已完成>

P133 module/instance architecture graph <已完成>
-- P133.1 MIG ports + CONNECTION edges <已完成>
-- P133.2 JSON/DOT/SVG view <已完成>
-- P133.3 synthetic + I2C smoke <已完成>

P134 real-use three-scenario pilot <已完成>
-- P134.1 random→constraint→RTL <已完成>
-- P134.2 verify incl unknown <已完成>
-- P134.3 architecture/connection <已完成>
-- P134.4 fix architecture --json --svg <已完成>

P135 FIFO/bus connectivity <放弃>
-- P135.1 FIFO read/write boundary model <放弃>
-- P135.2 parent bus / bit-select aggregation <放弃>

P136 remaining real-use issues <已完成>
-- P136.1 false missing-file warning <已完成>
-- P136.2 architecture snapshot/cache <已完成>
-- P136.3 TB random → RTL snapshot join <已完成>
-- P136.4 unknown machine flag <已完成>
-- P136.5 solve…before / dist extraction <已完成>

P137 discipline remediation <已完成>
-- P137.1 semantic AST solve/dist (regex gate) <已完成>
-- P137.2 FIFO edge visibility centralized <已完成>
-- P137.3 warning/unknown/tb-join cleanup <已完成>
-- P137.4 check_crap commit range <已完成>

P138 Project adaptation policy <已完成>
-- P138.1 remove automatic FIFO inference <已完成>
-- P138.2 external adapter template <已完成>
-- P138.3 retain parent bus / bit aggregation <已完成>

P139 boundary-aware guided trace <已完成>
-- P139.1 trace frontier command <已完成>
-- P139.2 guided trace protocol <已完成>
-- P139.3 tests <已完成>
-- P139.4 worker validation nits <已完成>

P140 explicit-boundary guided trace <已完成>
-- P140.1 external boundary runner <已完成>
-- P140.2 I2C S1 replay <已完成>
-- P140.3 negative tests <已完成>
-- P140.4 worker validation nits <已完成>

P141 deep from/to scenarios <已完成>
-- P141.1 deep cross-module path tests <已完成>

P142 random constraint chain <已完成>
-- P142.1 trace constraint-chain <已完成>
-- P142.2 chain schema/tests <已完成>

P143 agent feature inventory <已完成>
-- P143.1 40 core JSON command map <已完成>
-- P143.2 schema/caveat/unresolved inventory <已完成>

P144 schema ambiguity resolution <已完成>
-- P144.1 envelope/direct + readonly/write_scope <已完成>
-- P144.2 optional/null + errors union <已完成>
-- P144.3 constraint id/truncated + coverage reason <已完成>

P145 reproducible validation baseline + agent tasks <已完成>
-- P145.1 reproducible full gate <已完成>
-- P145.2 agent task regression corpus <已完成>
-- P145.3 independent worker replay <已完成>

P146 real-project agent matrix <已完成>
-- P146.1 I2C real-task matrix <已完成>
-- P146.2 UART real-task matrix <已完成>
-- P146.3 schema/UX adversarial matrix <已完成>
-- P146.4 issue triage + fixes <已完成>
-- P146.5 late UART BLOCK findings <已完成>

P147 third block SPI_HOST <已完成>
-- P147.1 snapshot/filelist <已完成>
-- P147.2 SPI task matrix <已完成>
-- P147.3 worker validation <已完成>

P148 verify consistency single-bit width <已完成>
-- P148.1 bit_range sentinel fix <已完成>
-- P148.2 SPI regression <已完成>

P149 verify consistency from snapshot <已完成>
-- P149.1 --from-snapshot option <已完成>
-- P149.2 explicit MIG-unknown test <已完成>

P150 verify id_parent false positives <已完成>
-- P150.1 direct-child relation fix <已完成>
-- P150.2 SPI regression <已完成>

P151 snapshot MIG persistence <已完成>
-- P151.1 MIG serialize/rehydrate <已完成>
-- P151.2 consistency connection from snapshot <已完成>

P152 SPI_HOST 9-task corpus <已完成>
-- P152.1 corpus file + 9 tasks <已完成>
-- P152.2 worker validation <已完成>

P153 transitive wrapper fanin <已完成>
-- P153.1 append wrapper source <已完成>
-- P153.2 regression test <已完成>

P154 snapshot-executable frontier probes <已完成>
-- P154.1 snapshot instances/connections/ports <已完成>
-- P154.2 probe suffix + regression <已完成>

P155 reciprocity BIT_SELECT false positives <已完成>
-- P155.1 data-edge-only reciprocity <已完成>
-- P155.2 regression test <已完成>

P156 snapshot MIG metadata <已完成>
-- P156.1 show module_graph presence <已完成>
-- P156.2 legacy compatibility test <已完成>

P157 canonical skip cleanup <已完成>
-- P157.1 delete obsolete deadlock tests <已完成>
-- P157.2 mark external tests opensource <已完成>


P159 history lessons capture <已完成>
-- P159.1 independent worker retrospective <已完成>
-- P159.2 local lessons document <已完成>

P160 opensource failure triage <已完成>
-- P160.1 classify 38 failures <已完成>
-- P160.2 CI visible policy <已完成>

P161 opensource remediation <已完成>
-- P161.1 retire obsolete exp tests <已完成>
-- P161.2 fix stale IDs/assertions <已完成>
-- P161.3 review golden/baseline <已完成>
-- P161.4 explicit external-fixture skips <已完成>

P162 handoff document <已完成>
-- P162.1 handoff state and next tasks <已完成>

P163 session/history record <已完成>
-- P163.1 conversation/work log <已完成>

P164 文档状态校准（2026-11-11 接手） <已完成>
-- P164.1 计划树修正：current item / P158.9 拆分 / 四级缩进不可见项 <已完成>
-- P164.2 CURRENT_TODO / private archive / 会话日志状态同步 <已完成>
-- P164.3 契约与基线文档过期状态清理 <已完成>
-- P164.4 计数漂移检查器覆盖根文档 <已完成>

P165 arch_eval 评审采纳（2026-11-11，来源 architecture/arch_eval_2026-11-11.md，方豆确认采纳） <已完成>
评审同时给出"不采纳"决策：方案 B（迁 Verilator/Yosys IR）拒绝——与验证语义目标错位；
方案 C（agent 工具 daemon 化）暂缓——等 >2 跳探索的真实使用证据再启动。
-- P165.1 SignalTracer/structural 全图扫描 pred/succ 化（signal.py 7 处 O(V×E)；NetworkX 原生视图，零索引成本） <已完成>
-- P165.2 packaging 重命名消除 stdlib trace 冲突（src/trace → src/sv_query/trace；开源发布前必须，随破坏性变更窗口一起做） <已完成>
-- P165.3 外部故障集（非自撰；不依赖 OpenTitan 历史） <已完成>
-- P165.3.1 independent Verilator elaboration oracle <已完成>
-- P165.3.2 mutation fault set under independent oracle <已完成>
-- P165.3.3 mutation coverage expansion (driver/load/path/condition/CDC/bit-select) <已完成>
-- P165.3.4 mutation coverage 14 + detection_rate <已完成>
-- P165.3.5 mutation coverage 20 (multi-driver/generate/wrapper) <已完成>
-- P165.3.6 multi-driver conflict facts <已完成>
-- P165.4 filelist 依赖闭包自动化（当前人工整理是真实项目落地最大摩擦；与 P159 E-3 同源） <已完成>

P171 CI / evidence-chain repair (2026-11-13 worker review) <已完成>
-- P171.1 pin pyslang/jsonschema + CI green <已完成>
-- P171.2 fixture hermeticity (absolute .f paths + mutation CWD) <已完成>
-- P171.3 verify structural coverage contract <已完成>
-- P171.4 merge fanin/fanout + drivers control opt-in <已完成>
-- P171.4.1 drivers include-clock/reset opt-in <已完成>
-- P171.4.2 full fanin/fanout merge <已完成>
-- P171.5 unexecuted/metric correctness <已完成>
-- P171.6 benchmark fail->fail + mutation gate <已完成>
-- P171.6.1 benchmark fail->fail <已完成>
-- P171.6.2 mutation corpus gate <已完成>
-- P171.7 timing_risk/clock-reset heuristic labeling <已完成>
-- P171.7.1 dataflow risk_model label <已完成>
-- P171.7.2 clock/reset role source label <已完成>
-- P171.8 docs/CLAIMS/plan cleanup <已完成>
-- P171.9 worker review fixes <已完成>

P183 implementation/abstraction review intake (2026-11-16) <已完成>
-- P183.1 failure-as-state quick fixes <已完成>
-- P183.2 build/cache/snapshot robustness <已完成>
-- P183.3 DTO/Stage context <已完成>
-- P183.4 Session.execute library seam <已完成>
-- P183.5 DesignView/ASTFrontend candidate evaluation <已完成>
P184 ASTFrontend Phase 0 (inventory + degraded observability) <已完成>
-- P184.1 classify scan_pyslang_attrs by receiver type and ratchet <已完成>
-- P184.2 safe_attr degraded signal without changing return/default <已完成>

P185 CLI command-surface subtraction (2026-11-18 review) <已完成>
-- P185.1 T2 merge audit (classes/diagnose/graph/instances already done; list-conditioned retained) <已完成>
-- P185.2 bus/verif domain merge (no current CLI commands; abandoned) <放弃>
-- P185.3 rebaseline default-visible surface (45 canonical / 2 aliases / 39 default) <已完成>
-- P185.4 command-surface ratchet/check <已完成>

P186 shadow-node graph cleanup (2026-11-18 review) <已完成>
-- P186.1 measure shadow nodes by module/query path <已完成>
-- P186.2 decide definition namespace vs drop_shadows API <已完成>

P187 value case studies (2026-11-18 review)（只做 CVA6） <已完成>
-- P187.1 select CVA6 historical signal bugs <已完成>
-- P187.2 compare manual grep vs sv_query with time/accuracy（依赖 P187.1） <已完成>

P188 packaging/community (2026-11-18 review) <已完成>
-- P188.1 PyPI packaging + release readiness <已完成>
-- P188.2 issue/PR templates + CI badge <已完成>
-- P188.3 externalize legacy archive <已完成>

P189 docs surface consistency gate (2026-11-18 review) <已完成>
-- P189.1 agent-doc self-consistency gate (paths/commands/version/counts) <已完成>

P191 bit-select discoverability + dual hints (P187 P0) <已完成>
-- P191.1 dual bit-select hint contract（drivers/loads + dataflow） <已完成>
-- P191.2 drivers/loads: has_bit_select_drivers + bit_nodes hints <已完成>
-- P191.3 dataflow: bit_node_paths_exist + bit_node_paths hints（false 不变） <已完成>
-- P191.4 C1/C2 regression：hint 必现、默认键不变、无 bit-select 不提示 <已完成>
-- P191.5 query-protocol skill 五步协议 + docs（hint 之后） <已完成>

P192 blind external value validation (P2) <已完成>
-- P192.1 issue #3404 symptom-only protocol（不给 fix diff） <已完成>
-- P192.2 source-only vs sv_query blind comparison <已完成>

P194 external review follow-up (2026-11-21) <进行中>
-- P194.1 remove sys.path bootstrap + personal pyslang path + duplicate imports <已完成>
P194.2 cold-start cache contract and session reuse <已完成>
-- P194.2a BuildIdentity + payload capability manifest + mutation tests <已完成>
-- P194.2b enable graph-only cache + cold/warm measurements <已完成>
P194.2c local session/server reuse + snapshot persistence <已完成>
-- P194.2d GraphSession + stdio graph server + snapshot hydrate <已完成>
-- P194.2e expose remaining core query ops + invalidation <已完成>
-- P194.2f session coverage for verify/scope/instances <已完成>
-- P194.3 API facade + deprecation policy <已完成>
-- P194.4 split 500+ line extractor functions <已完成>
-- P194.5 external benchmark + token cost validation <阻塞>
-- P194.5a compact capabilities + compact result/evidence surface <已完成>
-- P194.5b controlflow semantic labeling + claim schema discoverability <已完成>
-- P194.5c session/CLI paths parity + JSON-mode quiet default <已完成>
-- P194.5e compact trace must preserve uncertainty/truncation markers <已完成>
-- P194.5f controlflow mixed-driver labeling + semantic inline classification <已完成>
-- P194.5g session paths endpoint validation + failure parity <已完成>
-- P194.5h docs/claims/count reconciliation + P194.5d acceptance charter <已完成>
-- P194.5i depth=1 dangling bit-range alias semantics <已完成>
-- P194.5j real-project review P1 fixes: quiet logging, generate ports, evidence binding <已完成>
-- P194.5.15 P2: bump GRAPH_SEMANTICS_VERSION for assignment provenance (warm-cache poisoning) <已完成>
-- P194.5.16 P2: net-declaration continuous DRIVER provenance (wire x = y) <已完成>
-- P194.5k real-project evidence projection hardening (2026-11-27 audit P2): audit points closed; residual boundaries documented <已完成>
-- P194.5.10 P2: drivers --evidence conditional edge uses condition line (picorv32 trap: 1189) instead of assignment line; fixed via P194.5.10a semantic provenance <已完成>
-- P194.5.14 semantic assignment provenance at edge creation (P194.5.10a) <已完成>
-- P194.5.11 P2: trace evidence payload bloat (trap 453 KB, instr_trap 373 KB); cap/compact enclosing_chain while preserving verification <已完成>
-- P194.5.12 P2: ports vs connections parity for open/generate outputs (SERV csr o_new_irq: 27 vs 28) <已完成>
-- P194.5.13 P2: module-output evidence (e.g. top.u.q) returns empty; bind connection/assignment line or explicit unknown <已完成>
-- P194.5l P2: session `--serve` op parity for `capabilities` / `graph_nodes` (E_UNSUPPORTED_OP) <已完成>
-- P194.5m P2: SERV 4 pre-existing `bit_mapping` violations triage: tool false positive vs RTL <已完成>
-- P194.5.17 P2: hierarchy-aware bit-select parent path (SERV rdata0[1:1]); fixed via value-based path + width filter + parent width <已完成>
-- P194.5.18 P2: bit-select width filter uses declared range, not bitWidth (absolute [7:4]) <已完成>
-- P194.5.19 P2: active OOB RangeSelect walker coverage; fixed via semantic isUninstantiated + VisitAction.Skip <已完成>
-- P194.6 pyright/mypy + generated JSON schema <已完成>
-- P194.7 docs slimming + human onboarding <已完成>

P195 external user + maintainer review follow-up (2026-11-22) <已完成>
-- P195.1 cache closure correctness: hash resolved files + +define+ + +incdir+ headers; unreadable => explicit miss <已完成>
-- P195.2 capability enforcement: required graph/mig capabilities; graph-only entry must not satisfy MIG ops <已完成>
-- P195.3 scalar width normalization: 1-bit signal must not report width=[1,0]/width=2 <已完成>
-- P195.4 release gating: publish only after tests + tag/version consistency check <已完成>
-- P195.5 session docs/envelope: document ops/envelope, add verify support or explicit unsupported <已完成>
-- P195.6 stdio lifecycle: try/finally, BrokenPipeError, context manager, closed-state guard <已完成>
-- P195.7 single-source version: BuildIdentity uses PACKAGE_VERSION; release check <已完成>
-- P195.8 user docs: --version, --quiet, cache controls, error_code/envelope semantics <已完成>
-- P195.9 maintenance cleanup: dead cache APIs, except gate coverage, claims freshness <已完成>

P196 independent review follow-up (2026-11-22) <已完成>
-- P196.1 P0 legacy snapshot must not rebuild from empty sources; explicit unsupported/MIG result <已完成>
-- P196.2 P1 stdio error envelopes for parse/startup/refresh; contract tests <已完成>
-- P196.3 P1 file-mode GraphSession.refresh reads disk content; regression test <已完成>
-- P196.4 P1 remaining packed/fallback scalar width normalization; C-49 scope <已完成>
-- P196.5 reconcile C-49 scope + stdio envelope contract + docs/count attribution <已完成>

P199 requirements → architecture hardening (0.3.9 worker review) <已完成>
-- P199.20 string-heuristic policy + full-source scanner: scan all src, report allowlisted exceptions too, fix dead check_discipline path <已完成>
-- P199.21 semantic reset authority: match event-control signal + guard polarity (negedge+!rst / posedge+rst); async only, sync reset and unprovable cases => unknown; no signal-name substring <已完成>
-- P199.22 remove name-based reset inference: graph_builder is_reset flag, connection_extractor port reset flag, dead event-reset name helper, architecture reset-name filtering; mark is_reset only from semantic RESET edges; never true by name <已完成>
-- P199.23 evidence reset selection: main semantic evidence path no longer uses reset-name heuristics; prefer non-literal functional assignment; reset-only remains semantic; residual source_assignment fallback/profile/FSM tracked P199.24/P199.27 <已完成>
-- P199.24 reset-removal validation: update tests/goldens/claims; SERV/picorv32 real-project regression; profile resets may be empty/unknown; bump graph/cache semantics if serialized flags change; document OR-guard/left-literal/sync-reset and non-literal reset-branch selection limitations <已完成>
-- P199.25 CDC retention decision: audit API/CLI/tests/claims + name-based clock/reset/sync dependencies <已完成>
-- P199.26 CDC execute: remove CDC from audit/API/core exports, delete dead formatter/tests, document removal <已完成>
-- P199.27 residual name-based reset heuristics outside P199.22 scope: graph/models condition reset, audit role, sva auto-signal exclusion, advisory trace/main; semantize or label unknown <已完成>
-- P199.28 residual source_assignment/profile/FSM reset-name helpers: remove or label unknown; profile active_low/reset_state schema <已完成>
-- P199.0 0.3.10 fast-follow release gate: P199.1–P199.28 closed + independent review <已完成>
-- P199.1 data-edge authority for all fanin surfaces (drivers depth=1, verify_driver, snapshot evidence; W039-01/04) <已完成>
-- P199.2 evidence is_verified requires assignment/semantic assignment_id, not token/condition (W039-02) <已完成>
-- P199.3 semantic NodeKind.CONST literal classification (no id regex) in verification (W039-03) <已完成>
-- P199.4 session contract: documented `arguments` shape + verify_consistency check support (W039-06/07) <已完成>
-- P199.5 ports module-name -> elaborated instance resolution (W039-08) <已完成>
-- P199.6 snapshot canonical edge_count + structured JSON save errors (W039-09/10) <已完成>
-- P199.7 condition availability tri-state instead of false/unconditional sentinel (W039-05) <已完成>
-- P199.8 consolidate hardcoded control/data edge sets in recursive fanin onto contracts.py <已完成>
-- P199.9 line_is_lhs support @* event control (always @* q = d) <已完成>
-- P199.10 evidence source-line selection for one-line if/else condition branches <已完成>
-- P199.11 snapshot connection alias carries assignment_signal (top.y from snapshot) <已完成>
-- P199.12 hostile Mapping during arguments merge must return structured E_INVALID_REQUEST <已完成>
-- P199.13 ports_cmd complexity extraction (CC 18->20; non-blocking) <已完成>
-- P199.14 snapshot save missing .sv path must fail structured (not empty snapshot) <已完成>
-- P199.15 snapshot list human output shows raw + canonical edge count <已完成>
-- P199.16 condition tri-state golden coverage + D12 type lock + condition_status naming review <已完成>
-- P199.17 semantic assignment authority for procedural evidence (resolver binds non-reset always/initial AssignmentExpression; semantic_assignment/assignment_line) <已完成>
-- P199.18 semantic candidate selection per driver/bit (multi-driver trap, reset scope) + initial evidence; remove dead pool filter <已完成>
-- P199.19 line_is_lhs else-only/compound-condition/deep-prefix gaps (P2) <已完成>
P198 typed semantic expression IR (2026-11-24) <已完成>
-- P198.1 Expr/AssignmentExpr/ExpressionStore + strict serialization <已完成>
-- P198.2 semantic AST builder for IR <已完成>
-- P198.3 graph/cache integration + edge expr_id + assignment table <已完成>
-- P198.4 concat LHS/RHS bit-layout pairing <已完成>
-- P198.5 shift bit mapping through IR + CLI/session parity <已完成>
-- P198.6 migrate viz/expression_tree + docs/claims/cache schema <已完成>
-- P198.7 generate-scope continuous assign IR (bit-select LHS) <已完成>
-- P198.8 concat P2 debt: overlap segmentation, IR refs, diagnostics, F6 test <已完成>
-- P198.9 Slice/Cast/Ternary/array-guarded IR bit-mapping parity <已完成>
-- P198.11 concat bit-mapping IR parity <已完成>
-- P198.10 wider-bus part-select concat/plain silent-drop/coarse-gap hardening <已完成>

P197 independent code-smell / robustness audit follow-up (2026-11-23) <已完成>
-- P197.1 verify consistency zero-check must return unknown, not verified <已完成>
-- P197.2 unify CLI/session verify_claim + verify_consistency semantics <已完成>
-- P197.3 filelist refresh failure + load_graph capability guard <已完成>
-- P197.4 semantic shift amount for per-bit mapping <已完成>
-- P197.5 semantic reset classification + evidence LHS verification <已完成>
-- P197.6 real dangling-alias regression fixture; restore C-64 evidence <已完成>
-- P197.7 cache capability/MIG manifest round-trip <已完成>
-- P197.8 explicit quiet context; no argv mutation/dead flags <已完成>
-- P197.9 remaining P2 heuristics + except-gate strength <已完成>
-- P197.10 claims/docs/test reconciliation for this audit <已完成>
-- P197.11 worker-only code-review protocol + release wiring + AGENTS iron rule 14 <已完成>
-- P197.12 verify-parity P2 debt: bit fallback, endpoint guard, envelope docs, port_node_missing test <已完成>
-- P197.13 shift mapping direction matrix hardening <已完成>
-- P197.14 evidence RHS substring + compound-reset heuristic debt <已完成>
-- P197.15 cache build_graph CC + privacy-review artifact policy + except name-substring marker <已完成>
-- P197.16 confidence provenance + instances depth + diagnostic fallbacks + cache singleton env <已完成>
-- P197.17 arithmetic-shift sign-fill bits (F2 from P197.13) <已完成>
-- P197.18 literal-driver NetworkXError in trace_fanin_detailed (P197.16 N6) <已完成>
-- P197.19 nested $signed(shift) fanout inverse + unsigned >>> coarse bits (IR_VERSION budget moved to P197.21) <已完成>
-- P197.20 out-of-graph bit detailed-fanin asymmetry + trace_fanin_detailed CC <已完成>
-- P197.21 IR_VERSION bump + schema/cache fixture migration <已完成>
-- P197.23 instance-qualified unpacked array metadata <已完成>
-- P197.22 array-element vs packed-bit range provenance <已完成>
-- P197.24 array-element CLI precision + warm-cache metadata test <已完成>
-- P197.25 capabilities marker baseline migration for array-element precision <已完成>

P206 0.3.14 release gate (P204 closure) <已完成>
-- P206.1 version/changelog/README + full gate at final HEAD <已完成>
-- P206.2 independent release review artifact <已完成>
-- P206.3 fix P2 release/docs caveats (RELEASE/PLAN/TODO/INDEX/claims/help) <已完成>
-- P206.4 tag v0.3.14, GitHub release-check, PyPI publish + clean-venv smoke <已完成>

P205 onboarding + skill packaging (2026-12-06 external trial feedback) <已完成>
-- P205.1 consolidate canonical agent skill + manifest/hash + generated mirrors <已完成>
-- P205.2 bundle skill assets in wheel + `sv_query skill` print/install/check <已完成>
-- P205.3 `sv_query demo` bundled fixture + `sv_query doctor` <已完成>
-- P205.4 JSON usage errors + unified hint/next/doc recovery metadata <已完成>
-- P205.5 step-by-step onboarding + error-handling runbook (EN/ZH) <已完成>
-- P205.6 0.3.15 release + review <已完成>

P209 release 0.3.17 (P208 corrections) <已完成>
-- P209.1 freeze/gate/CI/review/preflight/tag/PyPI smoke <已完成>

P208 GPGPU real-corpus findings (2026-12-07) <已完成>
-- P208.1 [P1 candidate] instance-port bit-select width off-by-one <已完成>
-- P208.2 dynamic_index over-propagation diagnostic <已完成>
-- P208.2a AST coverage spike: nested/multi-var/loop-carried/genvar/generate paths; measure dynamic delta <已完成>
-- P208.2b semantic loop-var filter (ForLoopStatement.loopVars.hierarchicalPath) + GPGPU/regression tests + independent review <已完成>
-- P208.2c data/control provenance split + optional dynamic_control field; schema/semantic review <已完成>
-- P208.2d field-level struct precision for ev_bypass (deferred) <已完成>
-- P208.3 path/dataflow signal-id resolution hints: `graph nodes --match` recovery + worker/runbook lesson; no silent retry loops <已完成>
-- P208.4 pinned external GPGPU corpus recipe/runner (no RTL bundled; commit-pinned clone + filelist) <已完成>

P207 release engineering discipline (2026-12-07 retrospective) <已完成>
-- P207.1 mechanical release preflight (freeze SHA, review target, version/docs, tag absence, optional wheel) <已完成>
-- P207.2 RELEASE/CODE_REVIEW_PROTOCOL/AGENTS freeze + batch-P2 + CI-evidence rules <已完成>
-- P207.3 0.3.16 dry-run: measure freeze-to-publish time and close the loop <已完成>

P213 typed graph endpoint architecture (2026-12-11) <已完成>
-- P213.1 EdgeEnd/BitRef/Precision types + TraceEdge schema fields (inventory: docs/dev/P213_1_ENDPOINT_SCHEMA.md) <已完成>
-- P213.2 assign extractor dual-writes typed endpoints <已完成>
-- P213.3 EndpointCompiler for bit/range/constant/extension <已完成>
-- P213.3.1 EndpointCompiler for direct BUS/BIT/Range + shadow compare <已完成>
-- P213.3.2 literal/constant typed endpoints + compiler <已完成>
-- P213.3.3 replication typed endpoints + compiler <已完成>
-- P213.4 query consumes endpoints + explicit coarse fallback <已完成>
-- P213.4.1 endpoint-bit fanin/fanout fallback + explicit metadata <已完成>
-- P213.4.2 CLI surfacing of fallback metadata <已完成>
-- P213.5 delete legacy string inference + snapshot migration (superseded by P214 vertical cutover) <放弃>
-- P213.5.1 typed producer robustness + flag-on suite evidence <已完成>
-- P213.5.2 default producer + fingerprint/snapshot migration <已完成>
-- P213.5.3 switch graph expansion + delete legacy + golden refresh (additive attempt rejected; P214 replaces) <放弃>
-- P213.5.4 independent review + full gate (moved to P214.7) <放弃>
-- P213.6 independent review + full gate (moved to P214.7) <放弃>

P214 vertical-slice legacy cutover (2026-12-12) (目的: 证明 typed 路径可修复；已被 P215 根本替换取代) <放弃>
-- P214.0 target-path contract + legacy/typed diff harness (目的: 先定义可验收切片与只读对照，不切运行行为) <已完成>
-- P214.1 EndpointCompiler apply: plan -> bit nodes/edges (目的: 让 BitMapping 成为能写图的唯一 producer) <已完成>
-- P214.2 continuous-assign direct-copy cutover: typed only, legacy off for target (目的: target 路径只保留 typed producer) <已完成>
-- P214.3 slice/range/bit destination + signed/zero extension parity (目的: 补齐 range/bit 与符号扩展的 bit-exact parity) <已完成>
-- P214.3.1 truncation + unsigned zero-extension parity (目的: 先扩大等宽之外的 bit-exact 路径) <已完成>
-- P214.3.2 signed extension semantics/parity (目的: 决定 signed extension 是修 legacy 还是保持 frontier) <已完成>
-- P214.4 literal/constant/replication producer + compiler parity (目的: 让 literal/constant/replication 不再留 None 空洞) <已完成>
-- P214.4.1 literal + whole-signal replication producer + compiler parity (目的: 消除常量与整信号复制的 None 空洞) <已完成>
-- P214.4.2 ranged replication producer (目的: 让 {N{a[msb:lsb]}} 也有 typed endpoint) <已完成>
-- P214.5 struct/always/port/array paths parity (目的: 缩小 legacy 覆盖的剩余路径) (superseded by P215) <放弃>
-- P214.5.1 whole-bus copy + port bridge semantics decision (目的: 决定 coarse 端口契约保持还是升级为 bit) (superseded by P215) <放弃>
-- P214.5.2 struct member endpoints + packed struct parity (目的: 让 struct 成员复制进入 typed 路径) (superseded by P215) <放弃>
-- P214.5.3 always-block endpoints + bit layout parity (目的: 让 always_comb/ff 位边也走 typed producer) (superseded by P215) <放弃>
-- P214.5.4 unpacked array/dynamic select boundaries (目的: 把 array/dynamic 留在明确的 legacy frontier) (superseded by P215) <放弃>
-- P214.6 delete bit_expansion string inference + snapshot v2 + golden refresh (目的: 目标路径独占后才删 legacy 并一次性迁移) (moved to P215.5) <放弃>
-- P214.7 independent review + full gate (目的: 独立审查确认无 P0/P1 后才算收敛) (moved to P215.6) <放弃>

P215 root typed graph replacement (2026-12-13) (目的: 让 typed endpoint compiler 成为唯一位布局 producer，删除白名单/双轨) <已完成>
-- P215.1 contract reset: snapshot v2 + endpoint/unknown semantics + acceptance matrix (目的: 先定义唯一 producer 的契约与验收面) <已完成>
-- P215.2 unified expression-to-endpoint producer for assign/always/struct/ports (目的: 删除形状特调与 _attach_special_endpoint) <已完成>
-- P215.2.1 ADR + endpoint binder acceptance matrix (目的: 定义唯一 writer 与迁移顺序) <已完成>
-- P215.2.2 always/function extraction attaches ResolvedDriver (目的: 让统一 binder 有完整输入) <已完成>
-- P215.2.3 EndpointBinder.bind_graph; assign stops writing endpoints (目的: 建立唯一 endpoint writer) <已完成>
-- P215.2.4 remove dead assign endpoint writers (目的: 旧 producer 只保留 driver 契约) <已完成>
-- P215.2.5 struct/port/concat driver or explicit unsupported marker (目的: 覆盖剩余 endpoint 来源) <已完成>
-- P215.2.6 parity: every DRIVER edge bound, scope 19/19 + GPGPU + gate (目的: 验收统一 producer) <已完成>
-- P215.3 single bit producer: EndpointCompiler applies all edges; delete bit_expansion/target_cutover/oracle (目的: 一份语义只留一份实现) <已完成>
-- P215.3.1 delete SVQ_P214_LEGACY_ORACLE switch from producers (目的: 单一行为, 无环境特调) <已完成>
-- P215.3.2 single producer: endpoint compiler owns all compilable edges; remove target_cutover stage (目的: 让 typed producer 进默认流水线) <已完成>
-- P215.3.2a bit producer coverage inventory + class matrix (目的: 证明每类归属, 禁止一次性替换) <已完成>
-- P215.3.2b class 1: direct non-port equal-width BUS copies take over (目的: 第一个可验收的 typed 类) <已完成>
-- P215.3.2c class 2: BIT/Range direct copies + one fill/extension policy at a time (目的: 逐策略接管剩余可编译边) <已完成>
-- P215.3.2d class 3: constants/replication endpoints (目的: 统一 literal/repeat 端点) <已完成>
-- P215.3.2e class 4: always/function/struct/element-aware bit layout handoff (目的: 关闭元素身份、expression/per-ref metadata、成员布局与 class-property 宽度回退残余；含多维 packed 元素) [前置: P215.3.3a, P215.3.3b, P215.3.3c, P215.3.3d] [复核: r29] <已完成>
   deferred inputs: 3D q[0][0] and unpacked m[0][1] report width-2 bit instead of 8-bit element; manual DriverRef paths eventually use from_meta; expression/per-ref metadata for multi-ref concat/casts/selects/ternary; class-property width syntax fallback; generate-parent trailing name-parser boundary; function definitions inside generate invocation expansion and call-argument/function-return folded identity
-- P215.3.2f delete target_cutover whitelist after all classes owned (目的: 删除双 producer) [前置: P215.3.2e] [复核: r35] <已完成>
-- P215.3.2g delete bit_expansion legacy producer; bump snapshot/cache (目的: 唯一 producer 收口) [前置: P215.3.2f] [复核: r42] <已完成>
-- P215.3.3 width/signed layout authoritative before bit producer (目的: 修复 BUS probe 暴露的 stale width) <已完成>
-- P215.3.3a shared layout resolver across assign/wire_init/net node creation incl. hier/interface scope (目的: 关闭 P2-2 重复实现、flat width of multidim packed 与 P2-5 残余) [前置: 无] [复核: r2] <已完成>
-- P215.3.3b explicit unknown when declaration layout cannot be resolved (目的: 关闭 P2-1 silent fallback) [前置: P215.3.3a] [复核: r7] <已完成>
-- P215.3.3c call-assign dst layout authority (目的: 关闭 P2-4 路径缺口) [前置: P215.3.3a, P215.3.3b] [复核: r11] <已完成>
-- P215.3.3d port declaration layout authority incl. explicit unknown (目的: 关闭 port node/connection/bit-select 的 (1,0,0) 默认与 node/DriverRef 不一致) [前置: P215.3.3b] [复核: r19] <已完成>
-- P215.4a query provenance root fix: relative parent-BUS bit mapping + scalar extension + semantic driver_stats (目的: 关闭 P215.3.2c 复审 P2-1/P2-2 query 残差) <已完成>
-- P215.4b P215.4a review P2 closure: literal-target claim/resolution, bit-chain conflict dedup, read-member struct concat, bridge chain metadata, slice-override/1-bit-target boundary, residual tests (目的: 系统性关闭 P215.4a 复审 P2 残余) <已完成>
-- P215.4 typed-first query: remove legacy fallback paths; explicit unknown only (目的: 查询不再依赖旧图兜底) [前置: P215.3.2e, P215.3.2f, P215.3.2g] <已完成>
-- P215.4c typed-first query fallback removal: explicit unknown only (目的: 移除 query legacy fallback paths，查询不再依赖旧图兜底) [前置: P215.3.2e, P215.3.2f, P215.3.2g, P215.4a, P215.4b] [复核: r55] <已完成>
-- P215.4d typed-first query semantic exactness residuals: graph-producer/target-fact gaps (目的: typed concat/bridge/packed-member/whole-target exactness) [前置: P215.4c] [复核: r67] <已完成>
-- P215.4e typed port/instance CONNECTION provenance: R5 connection producer, A02 closure, port endpoint stats (目的: typed port/instance CONNECTION provenance and A02 exact claim closure) [前置: P215.4d] [复核: r82] <已完成>
-- P215.4f task-formal/output formal-node producer ownership: typed function/task formal nodes (目的: task-formal producer formal nodes, no fabricated formal nodes) [前置: P215.4d] [复核: r93] <已完成>
-- P215.5 snapshot v2 + cache version + one-time golden refresh + contract sync, including invalidation/re-save of pre-5.13 expression-IR snapshots (目的: 版本与契约跟随唯一 producer) [前置: P215.3.2g, P215.4] [复核: r102] <已完成>
-- P215.6 end-to-end acceptance + independent review (目的: 用 GPGPU/scope/CLI 证明 issue 真修好) [前置: P215.5] [复核: r161] <已完成>

P212 typed edge/layout contract (2026-12-11) (superseded by P215) <放弃>
-- P212.1 RefMeta semantic layout: width/signed/select/array/dynamic <已完成>
-- P212.2 ResolvedDriver + TraceEdge metadata + serialization <已完成>
-- P212.3 BitLayoutPass: copy/slice/constant/concat/replication <已完成>
-- P212.4a attach ResolvedDriver to real assign edges behind flag <已完成>
-- P212.4b typed layout parity probes (slice/load/struct/coarse) <已完成>
-- P212.4c shadow graph diff + BitLayoutPolicy table (superseded by P215) <放弃>
-- P212.4d enable policy rows one at a time; default switch (superseded by P215) <放弃>
-- P212.4e delete legacy inference; golden refresh (superseded by P215) <放弃>
-- P212.5 full gate + one-time golden refresh + independent review (superseded by P215) <放弃>

P211 root-cause scoped-signal resolver (2026-12-09) <已完成>
-- P211.1 inventory every scope/name path + 13-row contract matrix fixtures <已完成>
-- P211.2 ScopeContext + canonical naming core + equivalence tests <已完成>
-- P211.3 ResolvedExpr AST traversal + contract comparison <已完成>
-- P211.4a resolver parity: display condition vs full refs + source metadata <已完成>
-- P211.4b dynamic-provenance contract for element edges <已完成>
-- P211.4c dynamic element query contract (fanout transparency) <已完成>
-- P211.4d wire assign extractor after dynamic contract (superseded by P213.2 producer) <放弃>
-- P211.4e wire always extractor after parity matrix (目的: always 提取接入 resolver，修 generate scope xfail) <已完成>
-- P211.5 migrate expression-tree/OP_TERNARY branch metadata (目的: 消除 expression/branch 重复映射) <已完成>
-- P211.5.1 dynamic element + user-call + function scope (目的: 关闭剩余 scope xfail，function 调用保持语句上下文) <已完成>
-- P211.5.2 expression-tree/OP_TERNARY branch metadata (目的: 消除 expression/branch 重复映射) <已完成>
-- P211.6 delete duplicate mappers + anti-patch guard + one-time golden refresh (目的: 删重复 mapper 并一次性迁移 golden) <已完成>
-- P211.7 independent review + full gate + CLAIMS/INDEX closure (目的: 独立 review 收口 scope issue) <已完成>

P210 opensource deferred-suite triage (2026-12-08) <阻塞>
-- P210.2 triage strict_uart/prim_arbiter goldens and pico/serv ground truth <已完成>
-- P210.3 rerun 126 and update opensource counts/claims <已完成>
-- P210.4 generate-block RHS scoping for prim_fifo reachability <已完成>

P193 external trial readiness (2026-11-21 review) <阻塞>
-- P193.1 fix sim/tests/config absolute symlink + clone hygiene <已完成>
-- P193.2 strip private development assets + privacy scan <已完成>
-- P193.3 migrate bare cli package to sv_query.cli（独立 PR） <已完成>
-- P193.4 audit wide-except on core query paths（unknown/partial 显式） <已完成>
-- P193.5 regenerate/archive ARCHITECTURE.md <已完成>
-- P193.6 English USER_GUIDE + KNOWN_LIMITATIONS <已完成>
-- P193.7 desensitized miss-report template + local redaction guide <已完成>
-- P193.8 local-only logs + no-telemetry statement <已完成>
-- P193.9 external beta contract page（稳定/不承诺/冷启动预期） <已完成>

P190 diagnose timescale trigger investigation (2026-11-18 review) <已完成>
-- P190.1 reproduce MissingTimeScale conditions + fix or retire claim <已完成>

P182 agent delivery-layer plan from corrected review (2026-11-16) <已完成>
-- P182.1 envelope inventory + check_envelope_contract gate <已完成>
-- P182.1a envelope inventory (read-only; no gate) <已完成>
-- P182.1b canary standard envelope gate (phase 1) <已完成>
-- P182.1c core standard success matrix (26) <已完成>
-- P182.1d core standard failure inventory (read-only report) <已完成>
-- P182.1f strict failure contract + hybrid allowlist <已完成>
-- P182.1e direct envelope contract (read-only) <已完成>
-- P182.2 executable top-level envelope schema <已完成>
-- P182.2b per-command result key schemas <已完成>
-- P182.2c result value types (high-value slice) <已完成>
-- P182.2d remaining result value types <已完成>
-- P182.3 stats/elaboration completeness contract <已完成>
-- P182.4 agent entry convergence + capabilities-generated skill <已完成>
-- P182.5 snapshot/cache/session evaluation <已完成>
-- P182.6 governance/claims/structural cleanup <已完成>

P181 discipline remediation after worker audit (2026-11-16) <已完成>
-- P181.1 active-high reset polarity + tests <已完成>
-- P181.2 profile line source/disk offset <已完成>
-- P181.3 class property semantic source <已完成>
-- P181.4 hermetic verify test <已完成>
-- P181.5 process/claims/iterations <已完成>
-- P181.6 lint gate + tests/gate + worker review <已完成>

P180 nit cleanup with worker review (2026-11-16) <已完成>
-- P180.1 shared assignment scanner + non-ASCII offsets <已完成>
-- P180.2 class evidence / docs wording <已完成>
-- P180.3 tests/gate + worker review <已完成>

P179 control alias + evidence source text (2026-11-16) <已完成>
-- P179.1 control/evidence fixes <已完成>
-- P179.2 tests/gate <已完成>

P178 product fixes from skill/corpus review (2026-11-15) <已完成>
-- P178.1 verify consistency coverage + evidence fallback <已完成>
-- P178.2 class/constraints JSON errors <已完成>
-- P178.3 tests/gate <已完成>

P177 skill/corpus fidelity after task-corpus review (2026-11-15) <已完成>
-- P177.1 paths/driver_count/evidence semantics <已完成>
-- P177.2 mux/class/corpus examples <已完成>
-- P177.3 skill/corpus regression tests <已完成>

P176 skill re-review fixes (2026-11-15) <已完成>
-- P176.1 runnable templates + field contract <已完成>
-- P176.2 corpus workflows <已完成>
-- P176.3 skill regression tests <已完成>

P175 agent skill rewrite from short/long task corpora (2026-11-15) <已完成>
-- P175.1 corpus extraction + protocol <已完成>
-- P175.2 skill rewrite <已完成>
-- P175.3 skill regression tests <已完成>

P174 independent-review follow-up (2026-11-15) <已完成>
-- P174.1 CLI/help truth <已完成>
-- P174.2 boundary docs <已完成>
-- P174.3 structural coverage semantics <已完成>
-- P174.4 status/count/example hygiene <已完成>

P173 full status/evidence cleanup (2026-11-15 review) <已完成>
-- P173.1 CLI/exp truth <已完成>
-- P173.2 status docs <已完成>
-- P173.3 examples/tests hygiene <已完成>

P172 CI hygiene after P171 <已完成>
-- P172.1 Coverage Gen workflow 收口 <已完成>
-- P172.2 check_crap 默认 base <已完成>

P166 opensource golden calibration after P158.12.4/11.2b <已完成>
-- P166.1 rebaseline stats/dataflow goldens <已完成>

P167 opensource skip disposition <已完成>
-- P167.1 classify 17 explicit skips <已完成>

P158 review remediation backlog <已完成>
-- P158.0 纪律语义契约升级 <已完成>
-- P158.1 数据边策略 + CLOCK/RESET 反例 <已完成>
-- P158.2 路径/查询 budget + timeout <已完成>
-- P158.3 构建确定性 + canonical hash <已完成>
-- P158.4 SPI corpus runner <已完成>
-- P158.5 filelist 写入安全 <已完成>
-- P158.6 truncated/verified 状态机 <已完成>
-- P158.7 snapshot 构造与损坏输入 <已完成>
-- P158.8 测试真实性 / legacy / true-positive <已完成>
-- P158.9 snapshot surface + schema + capabilities <已完成>
-- P158.9.1 capabilities / json_contract coverage <已完成>
-- P158.9.2 snapshot surface 矩阵（命令 → graph-only / graph+MIG / 需 semantic adapter）；验收：缺失 edge 字段要么补齐要么显式声明不保证，不许中间态（arch_eval P0.2 采纳） <已完成>
-- P158.10 CI/gate 咬合 <已完成>
-- P158.11 dataflow/snapshot/frontier 性能与界限 <已完成>
-- P158.11.1 dataflow snapshot + frontier cap <已完成>
-- P158.11.2a snapshot size guard <已完成>
-- P158.11.2b generic long-query timeout <已完成>

-- P158.12 P2 清理 <已完成>
-- P158.12.1 trace impact 降级 exp（R-025：未标定启发式不得伪装稳定） <已完成>
-- P158.12.2 测试硬编码路径清除（26 文件 → 仓库相对 + SVQ_OPENRTL_ROOT 显式 skip） <已完成>
-- P158.12.3 no:randomly no-op 修复（pytest-randomly 入 dev 依赖，默认禁用随机）+ auto-bless 核查（非问题） <已完成>
-- P158.12.4 空 expression DRIVER 自环清除（R-026：connection_extractor 恒自环边，408 条） <已完成>
-- P158.12.5 benchmark runner task 异常计数（R-027 最小面：异常留行不挂整轮） <已完成>
-- P158.12.6 R-028 绿色口径统一（报告分离 passed/failed/unknown/skipped/unexecuted） <已完成>
-- P158.12.7 skills 文档漂移（命令面 39+6；可参考 replay/agent-3530f163 旁路分支内容重做） <已完成>


P216 external validation closure (P193.10/P210.1/P194.5d merged; external inputs pending) [前置: 无] [复核: r243] <待做>
  合并证据包 1 (原 P193.10): 2–3 个异构 trial users + feedback loop（前置 P193.1–P193.9 已完成）
  合并证据包 2 (原 P210.1): complete external fixtures（SPI snapshot、OpenTitan tlul generated file）
  合并证据包 3 (原 P194.5d): defensible external benchmark harness + real token measurement（P194.5h 已完成，外部 benchmark/charter 仍需外部输入）
  合并日期 2026-12-24；三份证据独立，全部真实可用前本项保持 <阻塞>，不得部分宣称完成

P217 post-P215.6 independent audit P0/P1 fixes [前置: P215.6] [复核: r177] <已完成>
  审计 issue register: docs/dev/P215_POST_CLOSURE_AUDIT_ISSUES.md（P0=1, P1=6, P2=24; 先 P0、再 P1）
  证据: docs/validation/2026-12-24_P215_POST_CLOSURE_AUDIT_*
  次序: P0 AUDIT-Q01 → P1 Q02/S01/C01/C02/I01/I02 → P2 register (P218)
  必须新增: 语义差分的 range direction × width 网格、unknown claim guard、
            snapshot roundtrip provenance、CLI/direct/session parity、edge-order 稳定 tests
  完成判据: 独立 WIP review P0/P1=0 + required gate + 最终 full canonical；不得以 test count 当正确性证明

P218 post-P215.6 audit hardening: durable adversarial acceptance + P2 triage (目的: 防同类漏检再次发生) [前置: P217] [复核: r189] <已完成>
  语义正确性检查必须落地（不能只补已发现 case）:
  1. Verilator differential: 扩展 tools/verilator_oracle.py 为参数化 bit oracle，覆盖 copy /
     part-select / signed-zero-trunc / concat-replicate / bitwise-ternary-shift / ascending-
     descending / width-delta / signedness / LSB offset，并同时校验 trace fanin/fanout/claim。
  2. Invariant sweep: endpoints resolve；parent/child bit metadata；driver_count 必须来自 exact
     subset；无 dangling typed endpoint；fanin/fanout reciprocity；paths vs dataflow；dedup 保留
     distinct condition path。
  3. Soundness negatives: dynamic index、legacy IR、layout unknown、truncated/partial、missing
     contract 不得被标成 verified/exact。
  4. Serialization/determinism: load→to_dict→from_json→load provenance preserved；edge order
     canonical（缓存 hit/miss 同结果）；JSON tuple/list roundtrip idempotent。
  5. Surface parity: CLI × GraphSession × direct API × snapshot load 对同一 query 同结论。
  6. Contract traceability: SEMANTIC_CONTRACTS / BETA_CONTRACT / QUERY_PROTOCOL / SNAPSHOT_SURFACE
     的规范要求 → positive test + negative control + oracle/evidence。
  7. Mutation: 用 run_mutation_gate 检查新增语义回归测试；allowlist 不增，coverage matrix /
     skipped categories 要写清。
  验收: hardening 后重跑 full canonical + 独立 audit；发现新 P0/P1 必须回写 issue register 并重开。
  对 24 个 P2 逐项 owner triage；re-pin 必须有独立语义依据，不再只看 P0/P1 计数。

P219 post-P218 B2 snapshot/IR/cache P2 remediation (目的: 关闭 S02–S05 并 qualify S06; 设计 §8.2) [前置: P218] [复核: r194] <已完成>
  设计: docs/dev/P218_AUDIT_HARDENING.md §8.2 (S02 S03 S04 S05 fix; S06 docs qualification; OBS-S1/S2 folded)

P220 post-P218 B3 structural/path/dataflow P2 remediation (目的: 关闭 I03–I07 + --all endpoint fields; 设计 §8.4/§8.5) [前置: P219] [复核: r198] <已完成>
  设计: docs/dev/P218_AUDIT_HARDENING.md §8.4–8.5 (I03 I04 I05 I06 I07 + --all/--canonical field parity)

P221 post-P218 B4 CLI/session/docs P2 remediation + audit-hardening closure (目的: 关闭 C03–C11 + observations, 最终 full canonical/closure) [前置: P220] [复核: r204] <已完成>
  设计: docs/dev/P218_AUDIT_HARDENING.md §8.3/§8.0; 24 P2 fully triaged across P218–P221

P222 post-P221 practical-use audit P0/P1 fixes (目的: 关闭 common/corner/long-chain/session 实测审计的 1 P0 + 7 P1) [前置: P221] [复核: r217] <已完成>
  审计 issue register: docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md
  范围: A01 (P0 verify claim contradicted); A02–A08 (controlflow warnings, static loads, dataflow depth, consistency default, depth unknown, param LHS, paths bits)
  完成判据: P0/P1=0 + red-first regressions + independent WIP review; do not touch P223 low-risk scope

P223 post-P221 practical-use audit low-risk triage + hardening (目的: 19 low-risk + P221 residuals; common/corner/long-chain regression gates; 最终 closure) [前置: P222] [复核: r228] <已完成>
  审计 issue register: docs/dev/P222_PRACTICAL_USE_AUDIT_ISSUES.md（B01–B19 + P221 closure P2 residuals）
  完成判据: 每项 fix/defer/no-action 有 owner + common/corner/long-chain gates + full canonical + independent closure review

P224 post-P223 deferred semantic residuals (目的: 关闭 P223 deferred B01/B03–B06/B08/B21 + B02 snapshot-top-params) [前置: P223] [复核: r240] <已完成>
  来源: P223 design §7/§10/§13; P222 issue register B01/B03–B06/B08/B21 + snapshot top-params
  范围: dynamic-index child layout, ternary condition/conflict, concat granularity, constant-false ternary, shift fill zero, deep recursion, scalar IR false exact, top params snapshot
  完成判据: 逐项 fix/defer no-action + owner；common/corner/long-chain 回归；最终 full canonical + closure

P225 post-P224 closure P3 docs hygiene (目的: fold P224 closure review docs-only P3 nits; keep P216 external blocked) [前置: P224] [复核: r242] <已完成>
  范围: CURRENT_TODO closure HEAD/addendum label; KNOWN_LIMITATIONS P223 historical block stale wording; no code/test
  完成判据: docs/plan/ledger checks pass; no code/test change, no full canonical

## 已完成（保留最近记录，便于核查上一轮）

P5 位级 drive/load 精度修复 <已完成>
P6 表达式驱动的逐位映射 <已完成>
P7 位精确性扩展（续） <已完成>
P8 常量位分解 <已完成>
P9 signedness 建模与符号扩展 <已完成>
P10 整数类型位宽提取 <已完成>
P11 packed struct/union 宽度、signedness 与成员布局 <已完成>
P12 packed 成员位级查询桥 <已完成>
-- P12.1 成员位 → 聚合位换算（parent 链，struct/union/嵌套） <已完成>
-- P12.2 未被引用的成员节点补齐（查询可达） <已完成>
-- P12.3 测试与文档 <已完成>

P13 信号追踪能力补强（2026-10-27 评审 backlog） <已完成>
-- P13.1 缓存 key 纳入 SVQ_BIT_BRIDGE 模式（P0 静默错误） <已完成>
-- P13.2 粗粒度回退显式标记（precision/warnings） <已完成>
-- P13.3 capabilities bit_precision 契约 + 输出 is_signed/parent/bit_range <已完成>
-- P13.4 深层 packed 成员节点（o.inner.a） <已完成>
-- P13.5 三元/case 分支按位映射 <已完成>
-- P13.6 多驱动标记 + 静态 memory 位精度 <已完成>

P14 不可静态判定项显式标注 <已完成>
-- P14.1 动态 memory 索引显式 unknown（precision/dynamic_index） <已完成>
-- P14.2 测试与文档 <已完成>

P15 位级端点便捷入口 <已完成>
-- P15.1 `--bits` 归一化（paths/dataflow/impact；缺失回退总线 + 标记） <已完成>
-- P15.2 测试与文档 <已完成>

P16 动态索引递归传播 <已完成>
-- P16.1 图级动态传播（种子/下游/动态写污染/作用域解析/缓存） <已完成>
-- P16.2 测试与文档 <已完成>

P17 动态条件传播 <已完成>
-- P17.1 条件/时钟/复位/控制依赖传播（含计算条件、多边同对） <已完成>
-- P17.2 测试与文档 <已完成>

P18 可信性与测试入口补强（方豆 2026-10-29 排序：1→2→3，不做函数 inline/signed 逐位） <已完成>
-- P18.1 层次化条件作用域解析（u.q → 实例路径/端口，修动态漏标） <已完成>
-- P18.2 函数调用诚实标记（function_call + precision=unknown，不做 inline） <已完成>
-- P18.3 `--bits` 范围（3:0）与显式映射（src=1,dst=5） <已完成>
-- P18.4 全量测试与文档收尾 <已完成>

P19 函数条件诚实标记 <已完成>
-- P19.1 函数调用出现在 if/case/ternary/clock 条件（图上无结果节点）时标 function_call <已完成>
-- P19.2 测试与文档 <已完成>

P20 宏/动态拼接函数条件覆盖 <已完成>
-- P20.1 宏展开/令牌拼接/ifdef/DPI/层次函数在条件中的识别 <已完成>
-- P20.2 测试与文档 <已完成>

P21 真实工程查询 smoke <已完成>
-- P21.1 strict_uart/verilog-axi/picorv32 构建+查询+缓存冒烟 <已完成>
-- P21.2 smoke 工具/基线/文档 <已完成>

P22 fanin/fanout 条件输出 <已完成>
-- P22.1 driver/load 条件文本与条件信号输出（JSON 字段/过滤） <已完成>
-- P22.2 测试与文档 <已完成>

P23 路径条件组合 <已完成>
-- P23.1 depth>1 沿最短路径组合条件（含嵌套 chain） <已完成>
-- P23.2 测试与文档 <已完成>

P24 多路径条件 OR <已完成>
-- P24.1 枚举多路径 + per-path 原始条件保留 + OR 组合（含截断标记） <已完成>
-- P24.2 测试与文档 <已完成>

P26 遍历完整性与运行期系统函数 <已完成>
-- P26.1 fanin/fanout truncated_by_depth + cycles_detected（capped 三态） <已完成>
-- P26.2 $random/$urandom 等运行期系统调用标记（unknown） <已完成>
-- P26.3 测试与文档 <已完成>

P27 Agent JSON 契约 <已完成>
-- P27.1 capabilities json_contract（字段/版本/精度/错误） <已完成>
-- P27.2 契约测试与文档 <已完成>

P28 JSON 契约扩展 <已完成>
-- P28.1 paths/dataflow/impact/graph nodes/error_entry 契约 <已完成>
-- P28.2 测试与文档 <已完成>

P29 JSON 契约扩展（locate/evidence/controlflow） <已完成>
-- P29.1 graph edges/search/stats/trace evidence/controlflow analyze+list 契约 <已完成>
-- P29.2 测试与文档 <已完成>

P30 JSON 契约扩展（结构/元数据） <已完成>
-- P30.1 instances/hierarchy/ports/params/connections/class 契约 <已完成>
-- P30.2 测试与文档 <已完成>

P31 功能分层收敛：低完成度能力降级到 exp <已完成>
-- P31.1 audit/diagnose/view 降级到 exp + 默认隐藏（capabilities 默认不提供） <已完成>
-- P31.2 测试与文档 <已完成>

P32 trace evidence 稳定性 <已完成>
-- P32.1 evidence source_text/always 回退与字段一致性 <已完成>
-- P32.2 测试与契约 <已完成>

P33 Grounding P0：canonical signal identity <已完成>
-- P33.1 canonical resolver / not_found / ambiguous + resolved_signal <已完成>
-- P33.2 测试、JSON 契约与文档 <已完成>

P34 双向一致性与 claim verification <已完成>
-- P34.1 fanin/fanout/path/connection/bit 一致性检查 + verify 原语 <已完成>
-- P34.2 测试与文档 <已完成>

P35 include_control API 修复 <已完成>
-- P35.1 显式 unsupported + 测试与文档 <已完成>

P36 trace profile（波形关联元数据） <已完成>
-- P36.1 signal profile：clock/reset/sequential/source/bit/aliases <已完成>
-- P36.2 测试与契约 <已完成>

P37 evidence 粒度（driver/path） <已完成>
-- P37.1 per-driver/per-path evidence <已完成>
-- P37.2 测试与文档 <已完成>

P38 class 关系查询 <已完成>
-- P38.1 继承/成员/实例/方法调用链 relations <已完成>
-- P38.2 测试与文档 <已完成>

P39 波形路径联调 <已完成>
-- P39.1 waveform path lookup（严格完整路径/别名/位回退） <已完成>
-- P39.2 profile 类型/时钟边沿/复位语义增强 <已完成>
-- P39.3 测试与契约 <已完成>

P40 波形值语义（type/stage） <已完成>
-- P40.1 type/enum/struct/array 元数据 <已完成>
-- P40.2 sequential stage / 时间语义 <已完成>

P41 波形联调收尾 <已完成>
-- P41.1 struct member type <已完成>
-- P41.2 waveform manifest 联调输出 <已完成>

P42 波形路径别名收尾 <已完成>
-- P42.1 interface/modport connection 别名 <已完成>
-- P42.2 测试与文档 <已完成>

P43 generate 路径覆盖 <已完成>
-- P43.1 genblk 路径 lookup + generate scope type <已完成>
-- P43.2 测试与文档 <已完成>

P44 Scope 层收敛 <已完成>
-- P44.1 产品方向 scope/trace/verify 分层文档 <已完成>
-- P44.2 capabilities mode <已完成>
-- P44.3 scope 聚合命令 + canonical ID <已完成>
-- P44.4 测试与文档 <已完成>
-- P44.5 scope 可发现性（interface/generate/class） <已完成>

P45 模拟 waveform 端到端 <已完成>
-- P45.1 fixture: $root/generate/interface/modport/struct/bit <已完成>
-- P45.2 测试与修复 <已完成>

P46 其他功能收尾 <已完成>
-- P46.1 stats.modules 修正（模块清单） <已完成>
-- P46.2 测试与文档 <已完成>

P47 class member / UVM 可发现性 <已完成>
-- P47.1 语义推导 member candidates（不造图节点） <已完成>
-- P47.2 测试与文档 <已完成>

P48 条件化简 / 互斥 <已完成>
-- P48.1 L1 局部布尔化简 + 语法级互斥 <已完成>
-- P48.2 测试与文档 <已完成>

P49 全图证明级一致性 <已完成>
-- P49.1 全图 reciprocity（--full） <已完成>
-- P49.2 测试与文档 <已完成>

P50 bit-level consistency <已完成>
-- P50.1 bit parent/range/width/edge 结构检查 <已完成>
-- P50.2 测试与文档 <已完成>

P51 位选越界源头修正 <已完成>
-- P51.1 indexed part-select 归一化（+:/ -:） <已完成>
-- P51.2 multi-top 位选 namespace 修正 <已完成>
-- P51.3 直接表达式位展开 guard <已完成>
-- P51.4 测试与文档 <已完成>

P52 parent width 元数据 <已完成>
-- P52.1 定位 out_hdr_next width <已完成>
-- P52.2 定位 mem_done[1] <已完成>
-- P52.3 修正/测试/文档 <已完成>

P53 取实例 width <已完成>
-- P53.1 实例 body width 提取 <已完成>
-- P53.2 测试与文档 <已完成>

P54 generate parameter width 验证 <已完成>
-- P54.1 fixture + 文档 <已完成>

P55 generate if/case width 强化 <已完成>
-- P55.1 if/case 活跃分支 fixture <已完成>
-- P55.2 测试与文档 <已完成>

P56 generate if/case 嵌套 generate-for <已完成>
-- P56.1 嵌套 fixture/测试 <已完成>
-- P56.2 测试与文档 <已完成>
-- P11.1 聚合宽度/signedness（var/net/port，含嵌套） <已完成>
-- P11.2 成员宽度/位偏移（p.a → 4 位 + 在 p 中的位段） <已完成>
-- P11.3 测试与文档：聚合/成员矩阵 + 基线 <已完成>
-- P10.1 `integer/int/byte/shortint/longint/time` 位宽（syntax keyword + semantic bitWidth） <已完成>
-- P10.2 懒建节点宽度回填 + 缓存版本 <已完成>
-- P10.3 测试与文档：类型矩阵 + 图基线 <已完成>
-- P9.1 图节点 signedness：TraceNode.is_signed + adapter 提取 + 序列化/缓存版本 <已完成>
-- P9.2 查询层：有符号字面量 & 有符号信号扩展（符号位/零扩展） <已完成>
-- P9.3 测试与文档：signed/unsigned 扩展矩阵 + 图基线 <已完成>
-- P8.1 拼接字面量段逐位（`{a, 4'h0}`） <已完成>
-- P8.2 常量源切片值位（`y=4'hA` → 1'b1/1'b0） <已完成>
-- P8.3 测试与文档：常量/零扩展/位运算常量 <已完成>
-- P7.1 直接拷贝 `assign y=a` 的查询层位映射（one 模式也能位精确） <已完成>
-- P7.2 纯拼接 `{a,b}` 逐位映射（按表达式顺序 + 操作数宽度切段） <已完成>
-- P7.3 测试与文档：拷贝/拼接/多驱动/常量边界 <已完成>
-- P6.1 查询层 fanin：按运算符把 s[i] 映射到操作数位（同索引/前缀/移位） <已完成>
-- P6.2 查询层 fanout：按运算符把 a[i] 映射到结果位（前缀/移位） <已完成>
-- P6.3 测试与文档：运算符矩阵 + 粗粒度回落 + 不得跨位 <已完成>
-- P5.1 F1 缺位回退按位过滤（消切片/多驱动跨位污染） <已完成>
-- P5.2 F2 位节点死胡同补父总线追溯（消断链） <已完成>
-- P5.3 位级测试加强：逐位对应 + 负向污染/断链守卫 + 反例固化 <已完成>
-- P5.4 F3 slice 节点按位展开（LHS/RHS 切片 → 逐位节点 + 偏移映射） <已完成>
-- P5.6 F5 load 方向位精度（fanout 按位；表达式驱动需逐位边） <已完成>
-- P5.5 F4 bus↔无位节点侧合成位桥（one 默认 / full 可选；iter_293） <已完成>

P200 0.3.11 audit fixes from 2026-12-01 worker review <已完成>
-- P200.1 verification authority (ClaimEvaluator): bit claim data edges only but bus->bit allowed; driver bit_base_fallback => unknown; strict boolean claim fields; CLI/session verdict parity (issues P200-A01/A02; test test_p200_01_claim_authority.py) <已完成>
-- P200.2 bit mapping (BitProjection): constant part-select offset; narrow RHS zero-extension; overlapping part-select fanin; bit driver_count/multi_driver (issues P200-A07/A08/A09/A10; test test_p200_02_bit_layout.py) <已完成>
-- P200.3 struct assignment (PackedLayout): packed member offset layout, not member-name mapping (issue P200-A03; test test_p200_03_struct_layout.py) <已完成>
-- P200.4 evidence provenance: resolve assignment in correct module; evidence --chain only data edges, no CLOCK/RESET (issues P200-A04/A05; test test_p200_04_evidence.py) <已完成>
-- P200.5 clock/reset event order: derive from guard/edge semantics, not first event (issue P200-A06; test test_p200_05_event_role.py) <已完成>
-- P200.6 syntax diagnostics: malformed RTL => E_ELABORATION_FAILED, never ok:true partial graph (issue P200-A14; test test_p200_06_syntax.py) <已完成>
-- P200.7 filelist semantics (CompilationPlan): +define+ applied to RTL preprocessing incl ifdef; preprocess parity; comma incdir; missing entry structured (issues P200-A15/A16/A17/A18; test test_p200_07_filelist_plan.py) <已完成>
-- P200.8 session contract (QueryService): scope parameters, $root, invalid claim type, error envelopes match CLI (issue P200-A19; test test_p200_08_query_service.py) <已完成>
-- P200.9 snapshot/JSON safety: no prompt in JSON; structured missing errors; skipped files visible; snapshot version validated (issues P200-A20/A21; test test_p200_09_snapshot_json.py) <已完成>
-- P200.10 deterministic graph/cache: order/hit-independent fanin; UVM include dirs in key; eviction only own files (issue P200-A22; test test_p200_10_determinism_cache.py) <已完成>
-- P200.11 control/dataflow: control edges not conditional drivers; register-boundary latency; budgeted timeout; per-path conditions; path dedupe; no fabricated impact path (issues P200-A11/A12/A13; test test_p200_11_control_dataflow.py) <已完成>
-- P200.12 P2 hardening: broad-except gate scope, clock name heuristic, edge dedup key, duplicate path APIs, config packaging (issues P200-A23/A24/A25/A26; test test_p200_12_smells.py) <已完成>
-- P200.13 claims/docs/CI: C-26/C-39/C-58/C-104, paths canonical wording, FILELIST docs, dependency/CI pins (issue P200-A27; checks tools/check_docs.py + claim tests) <已完成>
-- P200.14 0.3.11 release gate (P200.1–P200.13 all fixed): full gate, real projects, version bump, wheel smoke, independent release review <已完成>
-- P200.15 0.3.11 publication after CI: wait for all matrix jobs green, verify v0.3.10 immutable, tag/push v0.3.11, PyPI smoke <已完成>

P201 0.3.12 real-project + differential hardening <已完成>
-- P201.1 real-project closure: assess CVA6/openofdm/neorv32 filelists; run stats/drivers/paths/dataflow/verify on 4 real projects <已完成>
-- P201.2 differential oracle: compare bit/struct/dataflow/latency answers against Verilator/iverilog or external simulation <已完成>
-- P201.3 residual P2 semantics: gated clocks, nested generate-local structs, snapshot root children, cross-file `define guard <已完成>
-- P201.4 agent blind trials: false-verified / evidence-reproducibility scoring on real RTL queries <已完成>
-- P201.5 0.3.12 release gate: full gate, wheel smoke, independent release review <已完成>

P202 external FSDB-integration issue triage <已完成>
-- P202.1 instance output connection scope: parent net, not phantom generate node; minimal fixed, Ibex 41-pair validation pending materials <已完成>
-- P202.2 --no-preprocess option coverage: shared PREPROCESS_OPTION across all tracer commands <已完成>
-- P202.3 hierarchy-aware suggestions: suggestion_kind + opt-in unique segment-gap acceptance <已完成>
-- P202.4 Ibex macro/include reproduction: filelist + prim_assert closure; no guessing <已完成>
-- P202.5 function-like macro support across compilation units: design and regression <已完成>
-- P202.6 residual connection-scope hardening: instance array named like its generate block <已完成>

P203 0.3.13 release gate for P202/P194.5k fixes <已完成>
-- P203.1 version bump, full gate, wheel smoke, independent release review <已完成>
-- P203.2 publish after CI green + immutable tag check, PyPI smoke <已完成>

P204 structural-debt review follow-up (2026-12-05 external review) <已完成>

# P204 execution order (IDs stable; completed items keep their historical IDs).
# S01 P204.7.2 -> S02 P204.9 -> S03 P204.10 -> S04 P204.7.3
# -> S05 P204.7.4 -> S06 P204.7.5 -> S07 P204.7.6 -> S08 P204.8

| Seq | ID | Why now |
|---|---|---|
| S01 | P204.7.2 | low-risk tail-pass formalization; fingerprint baseline ready |
| S02 | P204.9 | define 1.0 admission and pyslang upgrade conditions |
| S03 | P204.10 | English agent contracts for external adoption |
| S04 | P204.7.3 | marking pilot; stop if migration cost exceeds value |
| S05 | P204.7.4 | continue domains only after pilot evidence |
| S06 | P204.7.5 | remove internal re-exports + size ratchet |
| S07 | P204.7.6 | split query/signal.py last |
| S08 | P204.8 | docs/images + POC slimming; validation evidence stays |

-- P204.1 pyproject description/keywords align "agent query + verify" positioning <已完成>
-- P204.2 Session op list derived from CLI registry + parity tests <已完成>
-- P204.3 iteration-marker ratchet for new code; no mass historical rewrite <已完成>
-- P204.4 test bootstrap/private-graph-access ratchet (`sys.path.insert`, `_edge_data`) <已完成>
-- P204.5 mypy coverage ratchet (scoped -> measured, only grow) <已完成>
-- P204.6 property-based bit-mapping tests (concat/slice/truncate conservation) <已完成>
-- P204.7 graph_builder/query.signal staged decomposition; not a blanket 6-9 day rewrite <已完成>
-- P204.7.1 full-field graph/evidence/verify fingerprint + Stage-order baseline (fresh/no-cache; golden_mini mandatory, CVA6/darkriscv optional) <已完成>
-- P204.7.2 absorb 4 tail passes into GraphPipeline with explicit barrier + order assertion (packed/dynamic/function/runtime) <已完成>
-- P204.9 1.0 admission criteria + pyslang upgrade contract/ADR <已完成>
-- P204.10 English agent-facing contract docs (query-protocol/capabilities/envelope) <已完成>
-- P204.7.3 marking-domain pilot: context/ownership + characterization tests; stop if migration cost exceeds gate <已完成>
-- P204.7.4 continue domain extraction after pilot: port_ternary -> interface -> expression_ir -> struct -> bit -> instances <已完成>
-- P204.7.5 remove internal compatibility re-exports + line ratchet (whitelist shrink-only) <已完成>
-- P204.7.6 split query/signal.py serially after builder acceptance: bit_algebra -> expr_bit_mapping -> traversal facade <已完成>
-- P204.8 docs asset slimming (docs/images + POC only; docs/validation evidence stays) <已完成>

P4 已完成归档 <已完成>
-- P4.1 单一命名空间收口：影子节点归零、extractor 4→2（iter_276） <已完成>
-- P4.2 删除 `port_to_internal` 自映射（iter_277） <已完成>
-- P4.3 `distance` 真实跳数 + 底座健壮性审计（iter_278） <已完成>

## 变更记录

| 日期 | 变更 |
|---|---|
| 2026-10-25 | 建立本计划树；P0~P3 来自底座审计结论（iter_278） |
| 2026-10-26 | P0/P1/P2/P3 全部完成（iter_279~288）；计划树进入"无待办"状态 |
| 2026-10-27 | P5~P12 位精确性系列完成（iter_289~300）；P13 评审 backlog 登记（iter_301，见 architecture/trace_capability_review_2026-10-27） |
| 2026-11-11 | 接手校准（P164）：current item 按 private archive 建议指向 P158.11.2b 前置的文档校准；P158.9 拆出 9.2；`--`/`----` 缩进统一，check_plan 新增 P9（不可见项）与字母后缀 id |
| 2026-11-11 | P158.11.2b 完成（iter_491）：SearchBudget 抽为 graph/search_budget.py 唯一实现；dataflow 有界 DFS + `--max-expansions/--timeout` + truncated 契约；P158.11 整体收口；current item → P158.9.2 |
| 2026-11-11 | arch_eval 评审采纳（P165 登记，方豆确认）：P165.1 signal.py pred/succ 化 / P165.2 packaging 重命名 / P165.3 外部故障集 / P165.4 filelist 闭包自动化；方案 B 拒绝、方案 C 暂缓；P158.9.2 验收补"不许中间态" |
| 2026-11-12 | P158.12.6 完成（iter_495）：7 类状态分类（report_status.py）+ canonical/opensource 合并视图 + false_confident 分母=answered_n（默认口径待确认）；8 项机械 gate |
| 2026-11-12 | P158.12.2~12.5 完成（iter_494）：26 文件硬编码路径清零（SVQ_OPENRTL_ROOT + 显式 skip）；pytest-randomly 入 dev；R-026 恒自环边清除 + 4 回归测试；R-027 异常留行；剩余 12.6 口径 / 12.7 skills |
| 2026-11-11 | P158.9.2 快照保真（iter_493）：to_dict/from_dict 补齐 condition_chain/source/function 标记/extra；condition_ast 显式不保证；SNAPSHOT_SURFACE.md 矩阵；CLI live/snapshot parity 测试 |2026-11-11 后接 |
| 2026-11-11 | P158.12.1 trace impact 降级 exp（方豆拍板）：core 40→39 / exp 5→6；capabilities 默认隐藏、kind=experimental；KNOWN_LIMITATIONS §3.4 加处置注记 |
| 2026-11-13~14 | P171 CI/evidence-chain repair：依赖 pin、fixture hermeticity、verify structural coverage、fanin/fanout 合并、deferred 口径、mutation gate、risk_model/role_source、docs/CLAIMS；canonical 2746 |
| 2026-11-14 | P172 CI hygiene：退役 stale coverage-gen workflow；check_crap 本地默认 --base HEAD~1；P62.2 gate 评估 no-go |
| 2026-11-15 | P173 full status/evidence cleanup（review 后）：CLI/exp truth、当前状态文档、zombie tests/旧示例 |
| 2026-12-01 | 2026-12-01 worker audit（0 P0 / 20 P1）登记 P200.1–P200.14；0.3.10 保持不可变，目标 0.3.11 |
| 2026-12-03 | P200.1–P200.14 完成（3584 gate）；0.3.11 已准备但未 tag/publish；新增 P200.15 发布收尾与 P201.1–P201.5 real-project/differential/blind-trial 计划 |
| 2026-12-03 | P201.1 real-project closure 完成：picorv32/SERV/CVA6 MMU subset/darkriscv 通过 stats/drivers/paths/dataflow/verify；openofdm/neorv32 外部语料限制已记录 |
| 2026-12-03 | P201.2 differential oracle 完成：bit slice / packed struct / pipeline latency 对 Verilator 5.048 全部一致 |
| 2026-12-03 | P201.3 完成：nested for/else-if/case layout、outer-local scope、snapshot children、精确 cross-file define guard；sem35 |
| 2026-12-03 | P201.4 完成：2 个 blind worker × 4 real-RTL tasks，8/8 exact，0 false-confident，8/8 evidence-reproducible |
| 2026-12-03 | P201.5 完成：0.3.12 发布（tag v0.3.12, workflow 47098932488, PyPI latest）；P201.1–P201.5 全部完成 |
| 2026-12-03 | P202 triage：A4 connection scope 已修复（sem36, gate 3594）；登记 option coverage / hierarchy suggestions / Ibex macro 三项 |
| 2026-12-03 | P202.2 完成：PREPROCESS_OPTION 单一实现，25 个 core/public tracer 命令统一支持 --no-preprocess；gate 3627 |
| 2026-12-04 | P202.3 完成：suggestion_kind + 唯一 segment-gap 可选接受；gate 3630 |
| 2026-12-04 | P202.4 完成：用真实 Ibex + prim_assert 复现 ASSERT_KNOWN；根因 function-like macro + per-file tree，修复转入 P202.5 |
| 2026-12-04 | P202.5 完成：function-like macro 跨 source 共享 + `line 保留行号；Ibex ASSERT 宏错误消失；gate 3638 |
| 2026-12-04 | P202.6 完成：instance array 与 generate 同名路径修复；gate 3639；P202 全部完成 |
| 2026-12-04 | P194.5k 完成：picorv32 trap 1488 / ack 分支行 / filelist 模式回归；instr_trap/cpu_state 边界记录 |
| 2026-12-04 | P203 完成：0.3.13 发布（tag v0.3.13, workflow 47340986185, PyPI latest）；P202 全部完成 |
| 2026-12-05 | P204.1 完成：PyPI 描述/关键词/URL 对齐 agent query + verify |
| 2026-12-05 | P204.2 完成：Session ops 从 CLI registry 生成，Session 保持无 CLI import |
| 2026-12-05 | P204.3 完成：iteration-marker ratchet + 基线 498；gate 3649 |
| 2026-12-05 | P204.4 完成：test hygiene ratchet（316 sys.path / 65 _edge_data 基线）；gate 3652 |
| 2026-12-05 | P204.5 完成：mypy scope ratchet（3 文件基线，只增不减）；gate 3655 |
| 2026-12-05 | P204.6 完成：Hypothesis 位映射属性测试（concat/slice/truncate）；gate 3659 |
| 2026-12-05 | P204.7.1 完成：全字段 graph/query/Stage-order 指纹（17 stages）；gate 3662 |
| 2026-12-05 | P204.7.2 完成：4 个尾部 pass 进 pipeline（21 Stage）；graph/query 指纹不变，仅 stage_order 更新 |
| 2026-12-05 | P204.9 完成：1.0 admission ADR + pyslang v12 upgrade contract/ADR |
| 2026-12-05 | P204.10 完成：英文 query-protocol/capabilities/envelope/migration 文档 + 链接；gate 3666 |
| 2026-12-06 | P204.7.3 完成：marking 域试点迁出（graph_builder -380 行），指纹/stage 不变；gate 3669 |
| 2026-12-06 | P204.7.4 完成：7 个域迁出，graph_builder 2712→845 行，指纹/Stage 不变；gate 3681 |
| 2026-12-06 | P204.7.5 完成：移除 graph_builder/driver_extractor 兼容 re-export，加 3 文件行数 shrink-only 预算；gate 3684 |
| 2026-12-06 | P204.7.6 完成：signal.py 2204→468，拆出 traversal/expr/bit 三模块；P204.7 整体收口；gate 3687 |
| 2026-12-06 | P204.8 完成：删除 60 个未引用 docs/images（6.7MB），docs/validation 保留；P204 全部收口 |
| 2026-12-06 | P206 完成：v0.3.14 tag 5bd851b7；release workflow 全绿；PyPI 0.3.14 clean-venv smoke 通过 |
| 2026-12-06 | P205.1 完成：canonical skill + manifest/hash + 15 mirrors；wheel 已验证打包；gate 3690 |
| 2026-12-06 | P205.2 完成：`sv_query skill --print/--install/--check`；命令面 46/40/2/32/14；gate 3694 |
| 2026-12-06 | P205.3 完成：bundled demo + doctor；命令面 48/42/2/32/16；gate 3697 |
| 2026-12-06 | P205.4 完成：JSON usage E_USAGE + hint/next/doc/retryable 恢复映射；gate 3700 |
| 2026-12-06 | P205.5 完成：EN/ZH quickstart + error runbook；gate 3703 |
| 2026-12-07 | P205.6 完成：v0.3.15 tag ea03e328；release workflow 全绿；PyPI 0.3.15 clean-venv demo/doctor smoke 通过 |
| 2026-12-07 | P207.1/P207.2 完成：release_preflight + freeze/单次 gate/批量 P2/CI 证据纪律；gate 3710 |
| 2026-12-07 | P207.3 dry-run：0.3.16 发布，实测 2h26m（超 60m 目标）；发现并修复 preflight bookkeeping P1 |
| 2026-12-15 | 计划树语义修正：P215.2 进行中→已完成；P215.3.2 待做→进行中；P215.3.3 已完成→进行中；P215.4 待做→阻塞；P194/P194.5/P193 父项状态随子项修正；current P215.4→P215.3.3a；引入 [前置:] 与任务选择理由；P215.4 WIP stash 不计为计划进展 |
| 2026-12-15 | 未完成项前置复查：P194.5d 补前置 P194.5h；P193.10 补前置 P193.1–P193.9；确认其他活跃叶子前置无需新增；新增“每次计划更新后重扫未完成叶子”的强制规则 |
| 2026-12-15 | 计划维护工具 svq-plan 接入：plan revision 1 / last changed P215.3.3a；11 个活跃叶子 [复核: r1]；检查器增加 P16/P17；run_gates 改用 svq-plan check |
| 2026-12-15 | 计划维护工具增加 P14 依赖环与 P15 计划死锁检查；当前计划树无环且存在可执行叶子，检查通过 |
