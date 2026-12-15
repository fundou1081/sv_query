# process ledger 的适用边界与泛化记录

> **Status**: reference / design note, 2026-12-15.
> **范围**: 说明 `svq-ledger` 目前是 SVQ 仓库专用适配，还是可复用通用工具；
> 以及未来复用时需要抽出的边界。**本文不实施泛化代码。**

## 结论

当前实现是 **svq_query 仓库专用适配版**，不是开箱即用的通用包：

- **核心算法通用**：追加式 JSONL、哈希链、review event、reflection/process-update
  marker、parity check 都不依赖 `sv_query` 产品，只依赖 Python 标准库和 Git。
- **项目集成专用**：路径、流程版本解析、review artifact 目录、基线 tag、
  `run_gates` 调用方式和 `svq-ledger` 名称都按本仓库约定硬编码。

因此现在复制到其他项目时，若项目采用相同的 `docs/dev` / `docs/validation/reviews`
布局才能直接运行；目录或流程不同就要改代码。

## 当前实现位置

- 核心实现：[tools/process_ledger.py](../../tools/process_ledger.py)
- 仓库入口：[svq-ledger](../../svq-ledger)
- 账本：[PROCESS_LEDGER.jsonl](../dev/PROCESS_LEDGER.jsonl)
- 门禁接入：[tools/run_gates.sh](../../tools/run_gates.sh)
- 流程契约：[REPAIR_PLAYBOOK.md](../dev/REPAIR_PLAYBOOK.md) §0.2/§0.3

## 通用部分

以下设计不依赖 SVQ 业务，可以原样保留：

```text
append-only JSONL
prev_hash / event_hash chain
record-review
record-reflection
record-process-update
record-process-version
REFLECTION_REQUIRED
PROCESS_UPDATE_REQUIRED
consecutive-P1 / new_axis / no_progress triggers
artifact ↔ review event parity
hash-chain verification
```

`tools/process_ledger.py` 没有导入 `sv_query` 的运行时模块，也不依赖 RTL 语义、
pyslang 或 DSH。它是一类通用的**流程审计账本**。

## 当前项目专用部分

下面的内容目前是 SVQ 约定，泛化时需要配置或解耦：

| 项目专用点 | 当前值 | 泛化时需要 |
|---|---|---|
| 账本路径 | `docs/dev/PROCESS_LEDGER.jsonl` | 可配置 `ledger` path |
| 仓库根 | 从 `tools/` 向上两级推断 | 配置/命令行指定 |
| 流程版本来源 | `docs/dev/REPAIR_PLAYBOOK.md` 的 `Process version` 行 | `version_file` + `version_regex`，或显式版本 |
| Review artifact 目录 | `docs/validation/reviews/*.md` | 可配置 artifact glob/root |
| Artifact parity 基线 | `process-2026-12-15.3` | 项目自己的 review baseline ref |
| 流程版本 tag 命名 | `process-YYYY-MM-DD.N` | 项目 tag 约定 |
| 入口名称 | `svq-ledger` | 通用 `process-ledger` + 项目 adapter |
| 强制层 | 本项目 CI/branch protection | 每个项目自己的 required checks/分支保护 |

## 复用方式

### 方式 A：同构项目直接复制

适用于流程布局完全相同的 1–2 个项目：

- 复制 `tools/process_ledger.py`、`svq-ledger`（或改名为 `process-ledger`）；
- 创建对应 `docs/dev/PROCESS_LEDGER.jsonl`；
- 在 `run_gates.sh` 中接入 `check --base <review-baseline>`；
- 替换项目自己的流程版本文件、review 目录和 tag。

代价：每个项目一份实现，后续修 bug 需要同步复制。

### 方式 B：配置化

适合多个项目，推荐作为下一步：

```toml
[ledger]
path = "docs/dev/PROCESS_LEDGER.jsonl"
review_artifacts = ["docs/validation/reviews"]
baseline_ref = "process-2026-12-15.3"

[process]
version_file = "docs/dev/REPAIR_PLAYBOOK.md"
version_regex = "Process version\\*\\*: `([^`]+)`"

[markers]
consecutive_p1 = true
new_axis = true
no_progress = true
```

命令可保持相同，项目只提供 `.process-ledger.toml`；`svq-ledger` 仍可作为 SVQ
的兼容 adapter。

### 方式 C：独立工具包

如果未来有大量项目/agent 共用：

```text
process-ledger/
  pyproject.toml
  src/process_ledger/
  tests/
```

提供独立命令：

```bash
process-ledger check --base <tag>
process-ledger record-review ...
```

各项目可用薄 wrapper 或统一使用 `process-ledger`。通用核心只维护一份。

## 强制边界

泛化能复用**记录和检查逻辑**，但不能自动复用**合并/发布强制**：

- 每个项目仍要配置 CI 运行自己的 full gate；
- 每个项目仍要配置 branch protection、required checks 和 PR 流程；
- 每个项目仍要定义自己的 process version tag、review baseline 和回退命令；
- ledger 只能证明“记录是否完整、哈希链是否一致、marker 是否关闭”，
  不能证明远端分支保护是否开启，也不能阻止管理员改写配置。

## 建议

- **现在**：保留 `svq-ledger` 作为本仓库专用 adapter；把本文作为未来复用时
  的边界说明，不做无必要的包拆。
- **出现第二个/第三个不同结构的项目时**：先做方式 B（配置化），把路径、
  版本语法、review artifact 目录、baseline tag 变成配置。
- **多个项目频繁共用后**：再抽方式 C 的独立包，保持一份核心实现。
