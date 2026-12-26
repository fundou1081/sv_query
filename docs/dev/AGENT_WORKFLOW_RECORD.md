# Agent 职责与现行协作流程记录

> **性质**: 独立流程记录。§2.2（Flow v2）经用户 2026-12-19 指示采纳为调度规则；
> 它仍不是任务卡或产品规范，规范冲突时以 `AGENTS.md` / `CODE_REVIEW_PROTOCOL` /
> `TESTING.md` 为准。
> **建立**: 2026-12-18
> **记录版本**: v3（2026-12-19，Flow v2 采纳）
> **记录时点**: PLAN revision 87；P215.4f 设计 gate open；当前叶子 P215.4f。
> **量化窗口**: 2026-12-16 23:52 → 2026-12-18 19:06 CST；5 个已关闭 leaf，42 个 review 事件。
> **维护**: 由 lead（scheduler）记录，变更由用户确认。
> **规范性来源**: 冲突时以 [AGENTS.md](../../AGENTS.md)、[PLAN.md](../../PLAN.md)、
> [CODE_REVIEW_PROTOCOL](CODE_REVIEW_PROTOCOL.md)、[TESTING.md](../../TESTING.md) 为准。

## 0. 为什么有这份文件

这份文件回答两个问题：

1. 现在有哪些 agent 角色，各自能做什么、不能做什么？
2. 从当前 PLAN 叶子到关闭，实际走的是哪些步骤、产生哪些证据？

它独立于某一个 PLAN 项或某张设计卡。设计卡只说明该切片要改什么；本文说明
**协作与交接方式**。未来的流程优化先对照本文的 observed flow（§2–§6）和
measurements（§7），候选方案放在 §8；在某次用户确认之前，§8 不生效。

本文不自动跟随 PLAN 状态变化。实时状态仍看 `PLAN.md` 和 `CURRENT_TODO.md`。

## 1. 角色与职责

| 角色 | 载体 | 主要权限/职责 | 明确不能做 |
|---|---|---|---|
| **用户 / owner** | 用户本人 | 定目标、授权 worker/模型、决定是否优化流程、接受带 caveat 的收口 | — |
| **lead / scheduler** | 本会话（root agent，name: `lead`） | 维护 PLAN/CURRENT_TODO/CLAIMS/INDEX/ledger；写任务提示、派工、收结果、跑 gate、提交/合并、收口文档 | 不亲自实现产品代码/测试；不替代独立 reviewer 给出 P0/P1 verdict |
| **design worker** | DevEco worker 或 OpenCode worker | 读代码与契约，写/修订设计卡（任务卡、Semantic Rule Card、matrix、consumer inventory、测试与收口计划） | 不改代码/测试；不改 PLAN/CLAIMS/INDEX/ledger；不自行批准设计 |
| **independent design reviewer** | 独立 worker/session（可与 design worker 不同模型） | 只读审查设计卡的语义缺口、依赖、负控、可执行性，给 verdict 和 P0/P1/P2 | 不写设计卡、不改代码、不改 verdict；不能是 design worker |
| **implementation worker** | DevEco worker 或 OpenCode worker；隔离 worktree/branch | 按已开设计 gate 实现代码/测试/工具，跑目标测试和 static gate，报告证据与残余 | 不改 PLAN/CLAIMS/INDEX/ledger；不自行批准/合并；不绕过设计范围 |
| **independent WIP reviewer** | 独立 worker/session | 只读审查实现 branch/commit、设计一致性、测试是否有反事实效力、P0/P1；给 merge recommendation | 不修改实现；不把 P0/P1 留作“以后处理”后放行 |
| **independent closure reviewer** | 独立 worker/session | 在 green 的冻结树上重算 gate log/tree hashes、复测关键行为，给 safe-to-close verdict | 不改 frozen tree；不拿旧 HEAD 的日志替代最终树 |
| **docs-only addendum reviewer** | 独立 worker/session | 只读核对“文档收口不改 code/test/tool”：hash 不变、C-claim、PLAN、INDEX、ledger 一致 | 不改文档正文；不替代 closure review |
| **process auditor（候选，尚未启用）** | 独立只读 worker | 按 §8 审计耗时、轮次、gate 失败分布，提出流程优化建议 | 不直接改流程/PLAN/代码；建议需用户确认 |

### 1.1 独立性规则

- **implementer 不能审自己**。P0/P1、语义/cache/session/verification 改动必须由另一个
  worker/session 只读审查；scheduler 的“我看没问题”不等于独立审查。
- reviewer 要检查实际 HEAD/diff，不是只看实现者摘要；能复现就复现。reviewer 写自己的
  报告（通常先 `/tmp/`），scheduler 原样复制进 `docs/validation/reviews/`，**不改 verdict**。
- 同一个 reviewer 可以跨 design → WIP → closure 连续跟踪同一个 leaf；前提是他从未
  在该 leaf 里做过设计或实现，且一直只读。换模型/换 worker 时把身份写进 artifact。
- scheduler 可以维护计划、证据、账本并做整合判断，但 P0/P1 的关闭要由独立 reviewer 的
  新 verdict 证明；不能以“上轮已经说过”省略复审。

## 2. 现行流程（as-is）

```text
用户授权一个新的 PLAN 叶子
        |
        v
lead: 读 PLAN/前序设计/代码 -> 建任务提示 -> design worker 写设计卡
        |
        v
independent design reviewer  <--- 设计卡修订 (design worker) <--- P0/P1
        |
        | P0/P1 = 0；design gate open
        v
lead: 把设计卡接回 main，写设计 gate 记录，更新 PLAN（当前叶子/状态）并 commit
        |
        v
implementation worker 在独立 worktree/branch 写 source + tests + tools
        |
        v
independent WIP reviewer  ---> P0/P1 fix -> 再实现 -> 再审
        |
        | P0/P1 = 0（可带已经登记的 P2）
        v
lead: commit/整合；构建该叶子的 required gate
        |
        v
required gate: 目标/受影响测试 + static no-pytest gate
        |
        | green
        v
independent closure reviewer（冻结树 + gate log + tree hashes）
        |
        | READY 或 READY WITH CAVEATS
        v
lead: docs closure（C-claim、card closure、PLAN 当前叶子切换、
      CURRENT_TODO / INDEX / TESTING、ledger）
        |
        v
docs-only addendum reviewer
        |
        v
下一叶子
```

### 2.1 CURRENT 实际顺序的一个诚实注记

上面的图是最终必须满足的**依赖关系**，不是每次都严格按图的顺序发生。最近两次
（P215.4c、P215.4d）都出现了“WIP 通过后先合并/继续，然后 required gate 才暴露出
版本 pin、CRAP、line budget 或 superseded 测试的失败”，再回来做 gate repair。
因此实际流程有一个已知缺口：**gate 尚未在实现 worker 请求 WIP 前完全前置。**
这不影响 closure 的最终证据绑定，但增加了返工和等待。它在 §7 记为待优化项。

### 2.2 已采纳的 Flow v2（2026-12-19，用户指示）

从 2026-12-19 起，以下五条是**现行调度规则**（as-is 历史中的旧顺序如与之冲突，
以本节为准；它们也已同步到 `AGENTS.md`、`CODE_REVIEW_PROTOCOL.md`、`TESTING.md`）：

```text
F2-1 gate-first
  设计 gate 通过后，scheduler 先固化 required-gate 脚本
  （/tmp/gate_<item>_required.sh）：选择 = design-gate base 到实现树的 changed
  tests + 受影响 EXTRA + static no-pytest gate，并把脚本/选择写进 WIP prompt。
  implementation worker 请求 WIP review 前，必须在最终工作树上运行同一脚本
  并留下绿色 PYTEST_EXIT:0 / STATIC_EXIT:0 日志（路径 + sha）；不能用 worker
  自选子集替代 scheduler 的选择。scheduler 复核日志（必要时重跑）。
  WIP P1 导致 code/test/tool 再改动后，同一脚本必须重跑绿，再复审。

F2-2 P0/P1 阻断；P2 只登记
  design/WIP review 只有 P0/P1 阻断。P2 写入该 review artifact 的 P2 register，
  标明 owner（本 leaf / 后续 leaf / cleanup）；批量处理，不逐条触发新轮次。
  closure 仍要求 P0/P1=0；P2 不得悄悄忽略或成为隐藏 blocker。

F2-3 两轮收敛上限
  同一 leaf 的 design review：r1 + 最多一次独立 re-review。r2 若仍 P0/P1>0，
  不得继续只补表格：scheduler 必须选择 (a) 缩小 scope/拆新 leaf，或
  (b) 采纳新的设计方向并解释为什么旧方向不可行，再送新的 design review。
  WIP 同理：r1 + 一次 delta re-review 仍 P1 时，停下重评 scope/design 或换 worker。
  超过这个上限继续加轮，必须用户明确批准。

F2-4 timebox / checkpoint / 不隔夜空档
  单次 worker 调度 20–30 分钟上限；超时、无输出、阶段停顿，scheduler 立即检查
  worktree 状态并续跑（带“已完成/剩余”），不得把 worker 放着等到用户来问。
  worktree 本分支的 checkpoint commit 允许（不合并 main、不算 closure）；长任务
  先保存完成状态，再续下一段。

F2-5 完成判定
  gate green + P0/P1=0 + closure verdict 才可进入 docs closure。当前用户授权的
  增量系列仍以 required targeted tests + static gates 为 stage gate；full
  canonical 留到 P215.6，不能把 required gate 绿说成 full canonical 绿。
```

Flow v2 不是取消独立性：design/WIP/closure review 仍必须由非 implementer 的
read-only worker/session 做；P0/P1 修复仍必须独立复审。

## 3. 分阶段细节

### 3.1 计划与设计 gate

1. lead 在 `PLAN.md` 里维护当前 item 与“当前主任务”块；修改走
   `./svq-plan begin-update --changed <id> --date <date>`，改完
   `./svq-plan stamp --all` → `./svq-plan check`。`current item` 的 content 必须和
   对应叶子完全一致；`[复核: rN]` 不能手写。
2. design worker 读 `PLAN.md` 当前块、上一张设计卡和相关代码，产出
   `docs/dev/P...md` 的 r1。design-only 期间不改 source/tests/tools。
3. 独立 design reviewer 输出 `docs/validation/reviews/<date>_<commit>_design*.md`；
   lead 用 `./svq-ledger record-review` 记事件（round、P0/P1/P2、verdict、artifact）。
   P0/P1=0 之前 design gate 不开；P2 可以登记后由 scheduler 决定是否立即修。
4. 设计通过后 lead 把卡合入 main，更新 `CURRENT_TODO.md`、`docs/INDEX.md`，并在
   PLAN 写“design gate open”；design worker 不能改这些。
5. 设计期间需要的范围变化（拆分新 leaf、改前置）由 lead 改 PLAN 并 commit；
   design/reviewer 可提建议，但不直接改。

### 3.2 实现与 WIP review

- implementation worker 从不干净的 main 建独立 worktree + branch（例如
  `/tmp/svq_p215_4d_impl`，branch `worker/p215-4d-impl`）；其 worktree 的 HEAD/基线
  写入提示与报告。main 的提交和合并由 lead 做。
- worker 必须遵守该叶子的设计、source-of-truth 纪律（无 silent fallback、同一语义
  唯一实现等），并报告改动的文件、测试/static 证据、version/fingerprint 变化、
  残余与 blockers。
- 实现者不能改 `PLAN.md`、`CURRENT_TODO.md`、`CLAIMS.md`、`docs/INDEX.md`、
  process ledger 或 review artifacts；不自行 commit main。lead 收下改动后再做
  commit / cherry-pick / merge。
- WIP reviewer 只读检查：设计一致性、反事实测试是否有力、测试适配是否把错误
  期望固定下来、有没有 skip/xfail、version/baseline 是否对、公开 claim 是否过宽。
  P0/P1 必须重改并独立复审；**“已修但未复查”不等于关闭**。
- 复审记录保存为独立 artifact，不可改原文；ledger 追加新 round，不重写旧 round。

### 3.3 Required gate

当前增量系列的用户约定（2026-12-17 起）：

- **中间项门槛 = required targeted tests + static gates**；full canonical 留到 P215.6。
- gate 脚本按叶子的设计 gate base 到当前 HEAD 的 changed tests，再加受影响的
  EXTRA 回归。现有做法是 `git diff --name-only <base>..HEAD -- 'sim/tests/**/*.py'`
  加受影响的旧套件；具体脚本可以放 `/tmp/`，但日志、sha256、选入/排除规则要记录。
- 只有 **base 上同样失败的已知红** 才允许用 `-k` 显式排除，并在 gate 日志/closure
  artifact 写明原因；不能把 4d 新修出来的失败当“已知红”。
- static no-pytest gate 通常包括 `ruff`/mypy 覆盖、line budget、CRAP、pyslang attr、
  semantic regex、schema、command surface、docs、graph fingerprint、PLAN/ledger 等
  （以当时实际脚本为准）。`SVQ_GATE_BASE` 指向该叶子的设计 gate base。
- gate 日志存 `/tmp/gate_<item>_requiredN.log`，记录 sha256；
  code/test/tool 树按 `git diff --no-ext-diff <base>..HEAD -- src sim/tests tools ...`
  sha256 绑定。最终 closure reviewer 会独立重算这些 hash。
- **gate green 后不能再改 code/test/tool**。只改 docs/claims/review artifact 时，
  按 `RELEASE_DISCIPLINE` 可免重跑 full gate，但必须做 docs-only addendum review；
  如果又改了 source/test/tool，必须回到 freeze/gate。

### 3.4 最终 closure 与 docs-only 收口

1. lead 将 gate script/日志的 hash、tree hash、版本、fingerprint、已知红、残余写成
   closure review prompt；独立 closure reviewer 在冻结树上重跑/重算，给 verdict。
2. `READY WITH CAVEATS` 必须明确 P0=0/P1=0、P2 列表和 safe-to-close 条件。P2
   要有 owner（本 leaf / 后续 leaf / P215.5 / P215.6）和是否阻断。
3. closure 通过后 lead 做 docs-only closure（不碰 source/test/tool）：
   - `docs/dev/CLAIMS.md` 新增 `C-NNN` 并标 `verified`（或本项约定的状态）；
   - 设计卡加 status/closure 段（gate 日志 hash、tree hashes、WIP 历史、残余）；
   - `PLAN.md` 把已完成叶子改 `<已完成>`，`current item` 切到下一个 ready 叶子；
   - 更新 `CURRENT_TODO.md`、`docs/INDEX.md`、`TESTING.md`（只在它们各自负责的层）；
   - `docs/dev/PROCESS_LEDGER.jsonl` 追 closure review 事件；
   - closure artifact 原样归档到 `docs/validation/reviews/`；
   - 跑 `./svq-plan check`、`python3 tools/check_docs.py --strict`、
     `./svq-ledger check --base process-2026-12-15.9`（以当时基线为准），commit。
4. **docs-only addendum review**：独立 reviewer 验证 code/test/tool 未变、hash 不变、
   PLAN 当前叶子和 C-claim/ledger/INDEX 一致。它发现 P2 时只做 docs 修正并复审；
   不改 code。之后把 addendum artifact 归档、ledger 记新一轮、INDEX 登记、commit。
5. 若 addendum READY，才在最终汇报中说该 leaf closed；full canonical 不得仅因
   closure 被说成已跑（本系列是 deferred to P215.6）。

## 4. 证据与状态对应表

| 文件/位置 | 负责的东西 | 谁可改 |
|---|---|---|
| `PLAN.md` | 唯一计划树、当前项、前置、状态、复核号 | scheduler；`svq-plan stamp` 管理复核号 |
| `CURRENT_TODO.md` | 此刻上下文快照（不是计划源） | scheduler |
| `docs/dev/P...md` | 设计卡/任务卡/closure 记录 | design worker 起草；scheduler 整合 |
| `docs/validation/reviews/...` | 独立评审原文（不可改写） | reviewer 写 `/tmp`，scheduler 原样复制 |
| `docs/dev/CLAIMS.md` | 公开 claim 台账（`verified` 等） | scheduler，依据 closure evidence |
| `docs/dev/PROCESS_LEDGER.jsonl` | review/closure 事件 ledger | scheduler，仅追加 |
| `docs/INDEX.md` | 文档入口 + 当前基线计数 | scheduler；新 artifact 必须登记 |
| `TESTING.md` | 测试入口/门禁层；顶部摘要 | scheduler 在收口时同步 |
| `/tmp/gate_<item>_required*.log` | 该次 required gate 日志与 sha | scheduler/gate runner；closure 核对 |
| `tools/graph_fingerprint_baseline.json`、`sim/tests/golden/graph_baseline/*.json` | graph/query fingerprint 与 golden；实际 payload 变化时 recapture | implementation worker（设计许可下），closure 核对 |
| worktree branches（`worker/...`, `opencode/...`） | 隔离的实现/审查现场 | worker 写；scheduler 提交/合并 |

## 5. Worker / 工具环境（2026-12-18 的记录）

- **主仓库**: 本仓库的本地 checkout 根。main 是唯一开发主线。
- **DevEco worker**: `~/.dsh/skills/deveco-worker/scripts/deveco-worker`；
  模型 `deveco/DeepSeek-V4.1-Flash-1017`。项目最初要求用 DevEco worker；后续也
  授权了 OpenCode MiniMax DeepSeek。
- **OpenCode worker**: `opencode-worker` skill/manager；本批 worker root 为
  `/private/tmp/opencode-workers-svq2`；模型
  `minimax-cn-coding-plan/Deepseek-Flash`。
- **额度 fallback**（用户授权过）：MiniMax 额度用尽时用过 opencode free DeepSeek；
  更早还用过 `strata-local/iq3_s`。额度恢复后回到 DevEco。切换模型/worker 不改变
  独立性要求；session id、model、worktree 要写进 review artifact。
- **隔离现场**：例如 `/tmp/svq_p215_4d_impl`（implementation branch）、
  `/tmp/svq_p215_4d_review`（独立 reviewer），以及
  `/private/tmp/opencode-workers-svq2/<worker>/workspace`。不要假设它们永远存在；
  需要长期参考的证据是 `docs/validation/reviews/` 的归档，不是 `/tmp`。
- **环境注意**: 跑 worker / Python 用 clean env（`env -i`，保留
  `HOME`/`USER`/`PATH`/`LANG` 等必需变量），`PYTHONPATH=$PWD/src`；
  这台机的 Python 是 `$HOME/miniconda3/bin/python3`。不要用到 WorkBuddy
  shim 的 PATH（历史上曾造成 `mkdir EEXIST`）。
- **会话管理**: DevEco 用 `--session <id>` 续同一 worker；OpenCode 用 budgeted chat
  (`chat start` / `chat send`，有 max_turns/timeout)。观察到的 timeout 常见为
  1200–2400 秒；timeout 不表示没有改动，先看 worktree 状态再 resume。续跑时写清
  “哪些 phase 已完成、还剩什么”，不要让 worker 从头重做。
- **不自动清理所有现场**：保留 worktree 便于 closure 复核；只在确认不再需要时按用户
  约定清理。`/tmp` 的 gate 日志是外部证据，closure reviewer 会要它的 sha256。

## 6. 当前流程的硬边界（不要为了提速破坏）

- 用户只做调度要求：lead 不亲自写产品代码/测试；实现交给 worker。
- 独立 reviewer 不能由 implementer 兼任；P0/P1 未关闭不得合并/发布/宣称完成。
- design gate 没开，不进入实现；实现期间出现新语义轴/未拥有范围要停下，由 scheduler
  拆 leaf 或改 design，而不是在调用点补条件。
- full canonical 本系列留到 P215.6；不能把“required gate 绿”说成“full canonical 绿”。
- docs-only 收口不重跑 full gate，但必须保留最终 addendum；改过 code/test/tool 的
  HEAD 不能用旧日志冒充最终证据。
- 独立 reviewer 的原文 verdict 不编辑；只读、可复核、要留 artifact。

## 7. 量化基线：日期、版本、成功项、时长与质量

> **口径**: 时间均为 Asia/Shanghai (CST, UTC+8)，来自
> `PROCESS_LEDGER.jsonl` 的 review `at` 时间（原为 UTC）加 8 小时。每个 leaf 的
> “活跃窗口” = 第一条 design review 的时间 → 最后一条 docs-only addendum 的时间。
> 这不是纯 agent 推理时间；**包含**用户等待、quota 等待、worker timeout、上下文重读
> 和过夜间隔。取证时间 2026-12-18 20:00 CST；PLAN revision 68；当前叶子 P215.4e。

### 7.1 已完成 leaf：日期、版本、成功项

| Leaf / claim | 活跃窗口（CST，首条 design review → 最后 addendum） | 最终 cache / graph / snapshot | 成功交付（行为/合同） |
|---|---|---|---|
| P215.3.2e / C-250 | 12-16 23:52 → 12-17 10:59（11:06:53） | 5.19 / 76 / 1.0；fp `3210c995c545` | class 4 layout：function/task/struct/always/class-property；3.2e-1、3.2e-2 两 milestone 关闭 |
| P215.3.2f / C-251 | 12-17 12:20 → 16:11（03:51:05） | 5.21 / 78 / 1.0 + `p215.3.2f-v2` | 删 `target_cutover` whitelist；统一 `typed_applicability`；warm-cache/old-snapshot guard |
| P215.3.2g / C-252 | 12-17 17:10 → 19:14（02:04:22） | 5.22 / 79 / 1.0 + `p215.3.2g-v1` | 删 legacy `bit_expansion` DRIVER producer；唯一 typed producer；census 变更 |
| P215.4c / C-253 | 12-17 20:23 → 12-18 10:44（14:21:24） | 5.22 / 79 / 1.0 | 删 query legacy fallback；`query_provenance` 共享 authority；显式 UNKNOWN/UNKNOWN-first verification |
| P215.4d / C-254 | 12-18 12:29 → 19:06（06:37:05） | 5.26 / 83 / 1.0 | phase 0A–3：snapshot authority/guard、concat materialization、bridge/array contract、whole-target override、packed-member precedence |

Graph fingerprint 轨迹：`3210c995c545`（3.2e）→ `02d725af5728`（3.2f–4c）→
`ff2e82f9…`（4d）；4c/4d 的 query_sha 更新。以上版本、指纹和成功项见 C-250..C-254；
Snapshot 始终 1.0，附带的 marker/authority tag 见各 claim。

### 7.2 Review 负载（LEDGER seq 34–75，共 42 个 review 事件）

| Leaf | design rounds | WIP rounds | closure rounds（含 addendum） | 合计 | blocking events（P0 或 P1>0） | P1 字段和 | P2 字段和 |
|---|---:|---:|---:|---:|---:|---:|---:|
| P215.3.2e | 2 | 6 | 4 | 12 | 2 | 4 | 44 |
| P215.3.2f | 2 | 3 | 2 | 7 | 3 | 8 | 28 |
| P215.3.2g | 2 | 2 | 2 | 6 | 1 | 1 | 24 |
| P215.4c | 5 | 2 | 2 | 9 | 5 | 11 | 33 |
| P215.4d | 4 | 2 | 2 | 8 | 4 | 12 | 31 |
| **合计** | **15** | **15** | **12** | **42** | **15** | **36** | **160** |

证据：

- 42 个 review 事件的 verdict：**15 NOT READY、23 READY WITH CAVEATS、4 READY**。
- **5/5 个 leaf 的首次 design review 都是 NOT READY**（首轮 P1 = 3/5/1/5/6）；
  首次 design gate 通过前共需 **10 次**额外 design review；design rounds 均值 3.0、最大 5。
- 有 WIP NOT READY 的 leaf：**4/5**（3.2e/3.2f/4c/4d；3.2g 无 WIP P1）。
- 全部 closure review 的 P1=0；5 个 leaf 的 closure verdict 都是 READY WITH CAVEATS
  或更好。唯一 P0 是 P215.4d WIP round 1 的 packed-member bit order reversal。
- P1=36、P2=160 是各轮 reviewer 的上报字段和，**包含同一 finding 多轮重复，不是独立
  缺陷总数**；blocking events=15/42（35.7%）用于衡量阻断评审轮次。
- 42 个 review 事件 = 42 份归档 artifact；分布在 `docs/validation/reviews/`，
  ledger 有对应 `artifact`、`verdict`、`p0/p1/p2`。

### 7.3 Gate 负载与耗时

| Gate target | 尝试 | 首次结果（非 green） | 最终 green 结果 | 最终 pytest 时间 |
|---|---:|---|---|---:|
| P215.3.2e-1 | 2 | static gate 失败 | 243 passed + static pass | 87.54s |
| P215.3.2e-2 | 2 | static gate 失败 | 290 passed + static pass | 94.21s |
| P215.3.2f | 2 | 4 failed（graph baseline）+ CRAP | 337 passed + static pass | 95.64s |
| P215.3.2g | 3 | 1 failed（graph baseline） | 439 passed / 6 deselected + static | 106.42s |
| P215.4c | 3 | pyslang attr ratchet | 398 passed / 2 deselected + static | 166.34s |
| P215.4d | 3 | 10 failed + 2 line-budget | 378 passed / 1 deselected + static | 80.88s |
| **合计** | **15** | **0/6 首次全绿** | **6/6 targets green** | **26.98 min（15 次 pytest）** |

- 6 个 green target 的最终 pytest 时间合计 **631.03s = 10.52 min**；
  15 次全部 pytest 日志合计 **1619.04s = 26.98 min**（只算 pytest 行，未算 static gate 的
  执行时间，也未算人工/worker 写代码与复审）。
- “first attempt” 是每个 gate target 的第一次 required gate；**6 个 target 没有
  一个第一次就 green**。3.2e 分成两个 milestone，因此 5 个 leaf 对应 6 个 target。
- 15 次 gate 日志位于 `/tmp/gate_p215_{3_2e_1,3_2e_2,3_2f,3_2g,4c,4d}_required*.log`
  （归档时这些是 `/tmp` 证据；最终一致性与 sha256 见 C-250..C-254/closure artifact）。
- **full canonical 在这 5 项中均未运行**。`docs/INDEX.md` 记录的最后 canonical baseline
  是 4158 passed（2026-12-16），不能把它当成这 5 个最终树的新证据；这里没有
  full-suite 时间数据。

### 7.4 时长、性能与效率读数

| 指标 | 数值 | 备注 |
|---|---:|---|
| 5 leaf 首条 design review → 最后 addendum | **43:14:13 wall-clock** | 连续窗口含过夜；均值 8:39/leaf |
| P215.3.2e 窗口 | 11:06:53 | 含两个 milestone |
| P215.3.2f 窗口 | 03:51:05 | |
| P215.3.2g 窗口 | 02:04:22 | |
| P215.4c 窗口 | 14:21:24 | 跨夜；含 quota 等待 |
| P215.4d 窗口 | 06:37:05 | 12:02 开始到 19:06 收口约 7h；含多次 worker timeout/resume |
| 15 次 required-gate pytest 合计 | 26.98 min | 约占 43:14 窗口的 1.04% |
| 6 个最终 green gate pytest 合计 | 10.52 min | 约占窗口的 0.41% |
| 每个最终 gate 的 pytest 样本量 | 243–439 个 test 结果 | 对应 15 个 test 文件级选择；不是 4158 full suite |
| 首次 design review 通过率 | **0/5** | 都经过设计复审；design 共 15 轮 |
| 首次 required gate target 通过率 | **0/6** | gate 共 15 次尝试 |
| design 卡大小（5 份，最终版） | 51–204KB；合计 536.7KB | 4c 203.4KB，4d 138.0KB，3.2e 78.6KB，3.2g 65.7KB，3.2f 51.1KB |

**读法（客观边界）**：

- pytest 机器时间只占整个 wall-clock 的约 1%；至少在这个样本里，**瓶颈不在
  pytest 本身**。差异项主要是设计/复审文本循环、实现/修复、等待 quota、session
  timeout 和上下文重读；ledger 没有把这些分项逐秒记录，所以不能给出精确占比。
- `P215.4d` 的 implementation 期间观察到多次 no-output / 2400s timeout 和续跑；
  quota 用尽也触发过 worker 切换。它们都计入窗口，但没有独立的 active-time 计时器。
- 样本只有 5 个 leaf（且 4c/4d 同一天、同一调度者），不能当作统计显著性结论；
  它是对这几日流程的**可复算事实记录**。

### 7.5 现行流程的优点（有证据）

1. **真的能在发布前抓错**：42 个 review 中有 15 个阻断事件、1 个 P0、36 个 P1
   字段和（含重复）。例如 4d WIP round 1 抓到 packed-member bit order reversal、
   old 4c snapshot false exact；4c WIP 抓到 3 个 P1。最终 closure 全部 P1=0，说明
   阻断后重审—closure 的闭环能工作。
2. **证据绑定强**：每次 closure 都能核对 gate log sha、code/test/tool tree sha、
   最终 HEAD/verdict；最终 docs-only addendum 能证明 code/test/tool 未再变化。
3. **测试与回归不是自说自话**：implementer 的报告只是输入，independent reviewer
   会重算 hash、复测关键行为、检查 skip/xfail 和 vacuity；测试改动与 gate 失败
   都在 closure 之前被公开记录。
4. **增量门禁省下重复全量**：5 个 leaf 共 15 次 required gate，pytest 合计约
   27 分钟；比在每次迭代重跑 4158 full canonical 便宜。full canonical 明确留给
   最终阶段，没有冒充已跑。
5. **范围能被设计 review 纠正**：4d r1 review 将 R5/Phase E 拆成 P215.4e、
   task-formal 定到 P215.4f，减少了单 leaf 过宽和闭口不完整。
6. **可审计、可追责**：42 份 artifact、ledger、C-claim、PLAN revision、INDEX
   能串起来回答“谁在何时以什么证据批准/阻断了什么”。

### 7.6 现行流程的缺点与代价（有证据）

1. **设计复审首次通过率为 0/5**：42 个 review 中 15 个 NOT READY；design 共 15 轮
   （首轮 P1 3/5/1/5/6），需要 10 次额外 design review。设计卡过大（5 份合计
   536.7KB，最大 203.4KB）与 matrix pin 互相矛盾，是可直接观察到的成本来源。
2. **Gate 后置造成返工**：0/6 gate target 首次全绿，15 次尝试才得到 6 次 green。
   4c 前两次分别被 pyslang attr ratchet 和 28 个 CRAP 阻断；4d 前两次是版本/
   superseded 测试 pin、line budget、new CC=20。若 gate 在 WIP 之前跑，能减少
   WIP 后的 repair/closure 轮次。
3. **review 事件数量高**：42 个事件/5 leaf = 8.4/leaf；总 verdict 中 15 NOT READY、
   23 READY WITH CAVEATS，只有 4 READY。blocking events 15/42=35.7%，是实打实的
   往返成本；P2 字段 160 还包含逐轮重复。
4. **wall-clock 长**：5 leaf 连续窗口 43:14:13；4c 单个窗口 14:21:24（跨夜），
   4d 06:37:05。纯 pytest 只有 26.98min（约 1%），所以问题不在测试机器慢，而在
   复审/实现/等待与人机循环；但当前档案没有把“等待 quota/模型思考/上下文重读”
   分成可计时的子项。
5. **full canonical 证据缺位**：这 5 项按约定未跑 full canonical；因此这里没有
   最终树的 4158 全量通过率/耗时，不能对外声称“全量已绿”。
6. **文档收口轮次多**：每个 leaf 还有 closure+addendum 两份 review（5 个 leaf 的
   closure 共 12 次，含 addendum），并要同步 C-claim、card、PLAN、INDEX、
   CURRENT_TODO、TESTING、ledger。4c addendum 曾再发现 CURRENT_TODO 一行 stale，
   又走一轮 docs-only 修正。耗时明显，但具体小时数未分开计。
7. **测量粗糙**：ledger 只记 review 完成时间，没有“开始实现/start waiting/first
   draft ready”等阶段时间戳，也没有 token/context 计数；本表的时间窗含等待，不能
   当作 active effort 或纯模型推理性能。后续优化要先用更细的 phase ledger。

### 7.7 快速结论

- **质量端的收益是真实的**：独立 review 确实阻止了错误 exact/UNKNOWN、bit 顺序、
   snapshot guard 等错误；closure 阶段未出现 P1 是闭环有效的信号。
- **效率端的主成本不是 pytest**：27 分钟 pytest 对 43 小时 wall-clock；
  主要成本在 design/review 轮次、gate 后置返工和 quota/timeout 等待。
- **最值得先验证的改进**（对应 §8 O1–O2）：gate 前置；design review 的
  P0/P1 阻断边界更清楚；把每个 phase 的开始/结束/等待写入结构化 ledger。
- **数据定位**：本文 v2 是 2026-12-16→18 的基线，不是对所有未来 leaf 的统计保证；
  下次记录用同一口径即可做差值。

### 7.8 证据来源与计算方法

- **review 数和 P0/P1/P2**：`docs/dev/PROCESS_LEDGER.jsonl` seq 34–75（5 leaf 共
  42 条 review 事件）；以 `item` 分组、`review_class` 分 design/WIP/closure、
  `round`、`verdict`、`p0/p1/p2` 原值统计。P1/P2 是每轮 reviewer 上报值之和，
  会重复计数。
- **时间窗口**：同上 ledger 每条 `at`（UTC，如 `2026-12-16T15:52:28Z`）加 8 小时，
  取该 leaf 最早的 design review 到最后的 closure addendum；窗口内过夜/等待全部
  计入。**不是**从 worker 启动时刻起算，也不是 active compute 计时。
- **成功项/版本**：`docs/dev/CLAIMS.md` C-250..C-254；`docs/INDEX.md` 当前基线；
  相应设计卡 closure 段和 `docs/validation/reviews/` 的 closure artifacts。
- **gate 次数/测试数/耗时**：`/tmp/gate_p215_3_2e_1_required*.log`、
  `..._3_2e_2...`、`..._3_2f...`、`..._3_2g...`、`..._4c...`、`..._4d...`
  的 `passed/deselected` 行和 pytest 秒数；首次失败的原因取自同一日志。
- **设计卡大小**：`wc -c docs/dev/P215_*.md`（5 份最终版，2026-12-18 实测）。
- **full canonical**：`docs/INDEX.md` 的 4158 passed baseline（2026-12-16）；
  本窗口未重跑，所以不能用作最终树验证。

## 8. 优化候选与采纳状态

> **2026-12-19 用户指示应用优化后的 flow**：采纳 O1 → §2.2 F2-1（gate-first）、
> O2 → F2-2/F2-3（P0/P1 阻断与两轮收敛）、O6 → F2-4（timebox/checkpoint）。
> 其余 O3/O4/O5/O7/O8 仍未采纳，不生效。

| # | 建议 | 预期收益 | 代价/风险 |
|---|---|---|---|
| O1 ✅ | **gate-first**（已采纳 → F2-1）：design gate 结束时立即写 required-gate 脚本；implementation worker 请求 WIP 复审前先跑绿（含版本 pin、line-budget、CRAP、superseded 测试盘点） | 少 1–2 轮 WIP→gate→fix→closure | worker 多跑一次 gate；脚本要维护 |
| O2 ✅ | **设计 review 只让 P0/P1 阻断；P2 默认集中登记到 implementation record**（已采纳 → F2-2/F2-3）；同一 leaf 连续 2 次 design re-review 仍有 P1 时，只允许“拆 scope”或“重写一小段”，不无限加轮 | 降低 4–5 轮 design review 的概率 | 可能漏掉本应提前发现的 P2；需 registry 可见 |
| O3 | **先写机器可校验的 pin matrix**（位序、driver list 顺序、fixture 语法）再人工 review；明确 canonical order 只选一种 | 减少 reviewer 反复抓“exact cell 与 fixture 不一致” | 维护成本，矩阵不能替代 semantic review |
| O4 | **早拆 leaf**：一开始就把 port/connection、task-formal 等独立语义轴拆成后续 leaf，P215.4d 的 scope 只含 R1–R4/R6–R11 | 设计卡更短、review 更快 | 需要更早做 scope inventory |
| O5 | **docs closure 合并**：closure review 前先准备好 C-claim/card/PLAN 的草稿，让 closure review 一次覆盖“code + 预期 docs”；只有 addendum 真正失败时才补轮 | 减少“closure→docs→addendum→docs fix” | 可能污染 frozen-tree review 的边界；需明确 docs-only |
| O6 ✅ | **fix 批次限时/限轮**（已采纳 → F2-4）：worker 20–30 分钟无结果先 checkpoint；用简短状态文件记录 phase；gate 失败按类别批修，不逐条跑完整 reviewer | 降 waiting；减少重复上下文 | 需要可靠的 checkpoint 交接，可能增加小阶段 overhead |
| O7 | **独立 process auditor（周期，不是常驻）**：每 2–3 个 leaf 看 ledger/review/timeouts，出一次“流程 health”报告；只提议，不改流程 | 把 §7 变成可比较的长期数据；防止旧问题复现 | 花一次独立 worker 时间；需要用户安排窗口 |
| O8 | **scheduler 只读自动化**：一个小脚本生成 changed-test 列表、tree/gate hash、INDEX 行、ledger command template，减少手工账和 hash 犯错 | 减少 docs/bookkeeping 往返 | 脚本要验证，不能替代 reviewer/claim |

## 9. 变更程序与修订记录

- 本文件由用户拥有；lead 只负责记录。**描述性文字可以随用户要求更新；流程本身
  只有用户明确批准才改。**
- 每次修改：更新顶部“记录时点”（如涉及 snapshot）、在下面加一行 revision；
  并把被替代的规则标成 historical，不删除历史（给未来优化留依据）。
- 如果只是“候选”，放 §8；只有用户批准后才写进 §2–§6。
- 这份文件不替代 `PLAN.md` 的计划状态、不替代 `AGENTS.md` 的硬规则、也不替代
  `CODE_REVIEW_PROTOCOL`/`TESTING.md`；冲突时以那些规范性来源为准。

| 日期 | revision | 变化 | 记录者 |
|---|---|---|---|
| 2026-12-18 | v1 | 初版：角色表、as-is 流程、证据表、工具环境、P215.4c/4d 观察样本、候选优化 | lead |
| 2026-12-18 20:00 CST | v2 | 增加日期/版本/成功项基线；按 ledger 量化 review 轮次、verdict、P0/P1/P2；按 gate 日志量化 15 次尝试、pass 数、pytest 秒数；增加 wall-clock、设计卡大小、优缺点与证据来源 | lead |
| 2026-12-19 | v2.1 | 移除本地绝对 home 路径（privacy gate），内容不变 | lead |
| 2026-12-19 | v3 | 按用户指示采纳 Flow v2：F2-1 gate-first、F2-2 P0/P1 阻断+P2 register、F2-3 两轮收敛上限、F2-4 timebox/checkpoint、F2-5 完成判定；O1/O2/O6 转 adopted | lead |
