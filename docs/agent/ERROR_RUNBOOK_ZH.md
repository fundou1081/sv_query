# sv_query 报错处理手册（中文）

每个 `--json` 失败先看：

```json
{"ok": false, "error_code": "...", "error": "...", "hint": "...", "next": "...", "doc": "...", "retryable": false}
```

先读 `error_code`，再执行 `hint` / `next`。`retryable=false` 不要原样重试；
`unknown` / `found=false` 不能当成否定事实。

## 1. 任何失败的第一步

```bash
sv_query doctor --json
sv_query capabilities --json
```

- `doctor` 失败：先修 Python/pyslang/资源；
- `capabilities` 失败：安装损坏，重装 wheel；
- 具体命令失败：查下表。

## 2. 错误表

| error_code | 含义 | 处理 |
|---|---|---|
| `E_USAGE` | 缺参数/参数冲突 | 看 `hint`；`capabilities --json`；Typer 用法错误退出码 2 |
| `E_FILE_NOT_FOUND` | `--file` 路径不存在 | 检查 cwd/路径；`doctor` |
| `E_FILELIST_NOT_FOUND` | `--filelist` 路径不存在 | 检查路径/include/define；`filelist prune` |
| `E_FILELIST_INCOMPLETE` | filelist 无有效源文件 | 检查条目与 include |
| `E_FILELIST_INVALID` | filelist 当源码传/格式错误 | 用 `--filelist`；检查 filelist 语法 |
| `E_ELABORATION_FAILED` | pyslang elaboration/语法错误 | 读 `elaboration_errors`；修 RTL；重跑 `stats` |
| `E_SIGNAL_NOT_FOUND` | 目标信号/路径无法解析 | `graph nodes --match`；`trace lookup`；查 bit parent |
| `E_SIGNAL_AMBIGUOUS` | 相对名匹配多个节点 | 用完整层次路径或 `--module` |
| `E_TARGET_NOT_FOUND` | module/instance 不存在 | `hierarchy` / `instances` |
| `E_SNAPSHOT_NO_MIG` | snapshot 缺 MIG | 用当前版本重建 snapshot |
| `E_SNAPSHOT_NOT_FOUND` | snapshot tag 不存在 | `snapshot list --json` 查看有效 tag（`retryable=false`） |
| `E_UNSUPPORTED_OP` | session 未暴露该 op | `capabilities --json` → `json_contract.session` |
| `E_INVALID_REQUEST` | 请求非法/缺必填字段 | 提供非空字符串 `op` 及必需参数（`signal`、`src`/`dst`、`path`、`claim`）；claim 缺必填字段属于请求错误，不是 `unknown` 结论 |
| `E_INTERNAL` | 未预期内部错误 | 重试一次；附 rc/stdout/命令报 bug |
| `E_INVALID_INPUT` | 输入形状/参数非法 | 看 `hint`；`sv_query <command> --help` |
| `E_SKILL_TARGET_EXISTS` | 安装目录非空 | 换空目录或显式 `--force` |

## 3. 空结果与失败

```text
ok=true, rows=[]       查询成功，确实没匹配
found=false            目标未解析，不是肯定答案
unknown / partial      证据不足，不是 false
truncated=true         触发预算，不能声称完整
verified               证据满足 claim
contradicted           证据与 claim 冲突
```

`drivers count=0` **不是** undriven 证明。依次检查：

```bash
sv_query graph nodes --filelist design.f --match "<signal>" --json
sv_query graph edges --filelist design.f --json
sv_query connections <instance-path> --filelist design.f --json
sv_query verify claim ... --json
```

CLOCK/RESET 不是数据边；DUT 输入可能由未编译的 testbench 驱动。


## 3.1 paths/dataflow 前先解析 id

`paths` 和 `dataflow analyze` 需要规范图 id。遇到 `E_SIGNAL_NOT_FOUND` 时，
不要反复更换命令拼写；先解析一次：

```bash
sv_query graph nodes --filelist design.f --match "<leaf>" --json
# 从 result.nodes 选一个 id
sv_query paths <resolved-src> <resolved-dst> --filelist design.f --json
sv_query dataflow analyze <resolved-src> <resolved-dst> --filelist design.f --json
```

JSON 错误的 `hint`/`next` 也指向同一个 `--match` 步骤。没有匹配时，尝试
leaf、父 bit/slice，或 `hierarchy`/`instances`；查不到节点不等于设计里没有该信号。

## 4. 位级结果

总线答案先看 `bit_nodes` / `bit_node_paths` / `has_bit_select_drivers`；
先查 slice，再下结论。`dataflow.is_reachable=false` 仍然是 false，hint 只是补充证据。

## 5. Skill 问题

```bash
sv_query skill --print
sv_query skill --check <dir> --json
```

- `E_SKILL_NOT_FOUND`：`sv_query skill --install <dir>`
- `stale`：重装，已安装副本与 wheel manifest 不一致
- `current`：无需处理

skill 不会安装 Python 包；sv_query 要单独安装。

## 6. 环境 / doctor

`sv_query doctor --json` 检查 Python、pyslang、skill hash、demo fixture 和临时
cache 写入。失败时用干净 venv 重装：

```bash
python3 -m venv /tmp/svq-venv
/tmp/svq-venv/bin/pip install sv_query
/tmp/svq-venv/bin/sv_query doctor --json
```

## 7. 报 bug

附上：

```text
sv_query --version
sv_query doctor --json
完整命令
完整 stdout JSON、rc、stderr
最小 fixture 或仅结构描述
```

参考 [MISS_REPORT_GUIDE](../MISS_REPORT_GUIDE.md)、[BETA_CONTRACT](../BETA_CONTRACT.md)。
