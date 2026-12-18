# Agent 职责与现行协作流程记录

> **性质**: 独立、描述性的流程记录（非规范性；不是任务卡，也不是门禁清单）。
> **建立**: 2026-12-18
> **记录时点**: PLAN revision 68；P215.4d 刚关闭；当前叶子 P215.4e。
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

- **主仓库**: `/Users/fundou/my_dv_proj/sv_query`。main 是唯一开发主线。
- **DevEco worker**: `/Users/fundou/.dsh/skills/deveco-worker/scripts/deveco-worker`；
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
  这台机的 Python 是 `/Users/fundou/miniconda3/bin/python3`。不要用到 WorkBuddy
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

## 7. 观察到的低效与量化样本（优化的依据）

这些是事实观察，不是对某个 worker 的评价。问题分布随 leaf 变化，但最近两次很长。

### 7.1 样本：P215.4d（2026-12-18）

| 阶段 | 轮次/结果 |
|---|---|
| design review | r1 P0=0/P1=6/P2=7 → r2 P1=2 → r3 P1=1 → r4 READY WITH CAVEATS P1=0/P2=2（4 轮） |
| implementation | phases 0A→0B→1→2→3；跨多个 worker timeout/session resume；WIP round1 前还发生 2 个 phase 的多次续跑 |
| WIP review | r1 NOT READY P0=1/P1=3/P2=7 → fix 11bca747 → r2 READY WITH CAVEATS P0=0/P1=0/P2=2（2 轮） |
| required gate | attempt1 368 passed/10 failed + 2 line-budget fail；attempt2 378 passed + static FAIL（new CC=20）；attempt3 378 passed/1 deselected + static PASS |
| closure / addendum | closure READY WITH CAVEATS P2=2；addendum READY P2=0 |
| 时间（wall-clock） | 12:02 开始 P215.4d → 13:55 design gate open → 19:06 final addendum；约 7 小时（含等待 quota/模型 timeout；非纯推理时间） |
| review artifacts | 8 个（design 4 + WIP 2 + closure 1 + addendum 1） |

### 7.2 样本：P215.4c（同日较早）

| 阶段 | 轮次/结果 |
|---|---|
| design review | r1 P1=5 → r2 P1=1 → r3 P1=1 → r4 P1=1 → r5 READY WITH CAVEATS（5 轮） |
| WIP review | r1 NOT READY P1=3 → fix → r2 READY WITH CAVEATS（2 轮） |
| required gate | 两次 gate-fix：pyslang attr，随后 CRAP 28 处；第 3 次 green（398 passed / 2 deselected + static） |
| closure | READY WITH CAVEATS P2=4；加 addendum 后发现 CURRENT_TODO 一行 stale（P2=1）→ 再修一次 |

### 7.3 主要浪费来源

1. **设计卡过大（100–200KB）**：大量 matrix 行、逐项 pin 值互相对不上，reviewer
   连续抓 P1（版本/位序/输入 fixture/order contract）。设计本身也在追所有边界，
   常常要 4–5 轮。
2. **gate 后置**：WIP 通过以后才跑 required gate，才发现 version pin、superseded
   test 期望、line budget、CRAP 等；导致 WIP 已通过还要补 gate repair commit，
   又需要 closure 重新覆盖。P215.4d 的 gate 共 3 次才绿。
3. **P2 逐条返工**：P2 本可作为 caveat 登记后再批量处理，但有些轮次花了额外
   reviewer/worker 轮次；文档 addendum 也能再发现一行 stale 再走一轮。
4. **模型额度与 timeout**：worker 经常 20–40 分钟 timeout，需要 resume；
   quota 用尽后要等 reset 或换模型（DevEco ↔ MiniMax ↔ OpenCode free/LAN），
   墙钟时间随之膨胀。session 过大时还会反复重读上下文。
5. **计划/范围中途变大**：P215.4d 在 review 过程中才把 R5/Phase E 拆成 4e、
   task-formal 定到 4f；虽然这是正确的修正，但早期 scope 不够窄会增加前几轮设计
   review 的成本。
6. **文档收口轮次多**：C-claim、card §closure、PLAN、INDEX、CURRENT_TODO、TESTING、
   ledger、addendum 逐项更新；纯表述 stale（如 CURRENT_TODO 首条）“又走一轮 addendum”。

## 8. 候选优化（未获用户批准，暂不生效）

> 这些只是基于 §7 的建议。任何一条要变成规则，需要用户确认，再改 §2–§6 并记入 §9。

| # | 建议 | 预期收益 | 代价/风险 |
|---|---|---|---|
| O1 | **gate-first**：design gate 结束时立即写 required-gate 脚本；implementation worker 请求 WIP 复审前先跑绿（含版本 pin、line-budget、CRAP、superseded 测试盘点） | 少 1–2 轮 WIP→gate→fix→closure | worker 多跑一次 gate；脚本要维护 |
| O2 | **设计 review 只让 P0/P1 阻断；P2 默认集中登记到 implementation record**；同一 leaf 连续 2 次 design re-review 仍有 P1 时，只允许“拆 scope”或“重写一小段”，不无限加轮 | 降低 4–5 轮 design review 的概率 | 可能漏掉本应提前发现的 P2；需 registry 可见 |
| O3 | **先写机器可校验的 pin matrix**（位序、driver list 顺序、fixture 语法）再人工 review；明确 canonical order 只选一种 | 减少 reviewer 反复抓“exact cell 与 fixture 不一致” | 维护成本，矩阵不能替代 semantic review |
| O4 | **早拆 leaf**：一开始就把 port/connection、task-formal 等独立语义轴拆成后续 leaf，P215.4d 的 scope 只含 R1–R4/R6–R11 | 设计卡更短、review 更快 | 需要更早做 scope inventory |
| O5 | **docs closure 合并**：closure review 前先准备好 C-claim/card/PLAN 的草稿，让 closure review 一次覆盖“code + 预期 docs”；只有 addendum 真正失败时才补轮 | 减少“closure→docs→addendum→docs fix” | 可能污染 frozen-tree review 的边界；需明确 docs-only |
| O6 | **fix 批次限时/限轮**：worker 20–30 分钟无结果先 checkpoint；用简短状态文件记录 phase；gate 失败按类别批修，不逐条跑完整 reviewer | 降 waiting；减少重复上下文 | 需要可靠的 checkpoint 交接，可能增加小阶段 overhead |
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
