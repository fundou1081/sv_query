# SNAPSHOT_SURFACE — 快照能力面矩阵（P158.9.2，2026-11-11）

> 验收标准（arch_eval P0.2 采纳）：快照缺失的字段**要么补齐、要么显式声明不保证**，
> 不许中间态。本文档是快照能力面的**单一权威清单**；改动 to_dict/from_dict 或
> 命令的 snapshot 支持时必须同步本文档。
>
> 契约依据：[SEMANTIC_CONTRACTS §3](SEMANTIC_CONTRACTS.md)；测试锁定：
> `sim/tests/unit/test_p158_9_2_snapshot_surface.py`。

## 1. 字段级矩阵（SignalGraph 往返）

实测基线：`minimal_3module`（31 nodes / 72 edges，含 if 条件链、函数元数据、
port direction）。2026-11-11 实测损失面曾为：condition_chain 32/32 丢、
source 11/11 丢、node.extra 16 条丢 —— 本迭代已全部补齐。

| 字段 | 处置 | 说明 |
|---|---|---|
| TraceNode 全部标量字段 | ✅ 序列化 | id/name/module/kind/width/bit_range/file/line/is_*/parent/modport_dir/is_signed |
| TraceNode.extra | ✅ 序列化（JSON-safe 值） | `_filter_json_safe`：不可序列化值显式丢弃（运行期对象不持久化）；实测键 direction/width 均恢复 |
| TraceEdge 全部标量字段 | ✅ 序列化 | 含 2026-11-11 新增的 condition_chain / function_return / is_function_call / source / extra |
| TraceEdge.source（SignalSource） | ✅ 序列化 | `asdict` 全字段往返；派生 property（bit_slice/full_expression）随之恢复 |
| TraceEdge.effective_condition | 🔁 重算恢复 | `add_trace_edge` 在 from_dict 路径自动重算（实测 72/72 一致），不占快照体积 |
| TraceEdge.condition_ast | ❌ **显式不保证** | 运行期 AST 对象（pyslang 节点），不可 JSON 序列化。快照路径恒为 None；消费方仅 `driver_extractor`（build 期回填 source_location），查询路径不受影响 |
| TraceEdge.extra（非 JSON-safe 值） | ❌ **显式不保证** | 同 `_filter_json_safe` 策略 |
| TraceEdge.src_end / dst_end（P213.1，P214.4 起含 literal/repeat） | ✅ 序列化 | typed endpoint：`signal` / `bit` / `range` / `literal` / `repeat`；`null` = 尚未 typed/unknown（**不是** `coarse`）；损坏的 kind/字段显式 `ValueError`。P215.5 起 snapshot 2.0/graph schema 2.0 允许全部五种；snapshot 1.0（graph schema 1.0）只允许 signal/bit/range，含 literal/repeat 显式 `ValueError` |
| TraceEdge.precision（P213.1） | ✅ 序列化 | `bit` / `bus` / `coarse`；`null` = 尚未 typed；未知值显式 `ValueError`，不回退 |
| MIG（module_graph） | ✅ 序列化 | `snapshot save` 恒随图保存（`state/snapshot.py:124`） |
| 顶层 payload `top_modules`（P223 B18） | ✅ 加法元数据 | fresh save 写入有序去重顶层模块名；hydrate 后 `list_top_modules()` 返回它；**缺失 = legacy/unknown**：trace 的 `top_modules`/`top_ambiguous` 返回 `null/null`（不是 `[]/false`）。快照不存在统一 `E_SNAPSHOT_NOT_FOUND` (`retryable=false`) |
| 顶层 payload `instance_parameters`（P224 B02） | ✅ 加法元数据 | fresh save 写入 live 解析器枚举的实例/顶层路径 → `{module_type: string|null, parameters: [{name,value,is_overridden,is_local_param}]}`；缺失或显式 `null` = legacy unknown（`parameters_authoritative=false`，params 显式限制错误）；present 时共享 `validate_graph_payload` 严格校验（未知额外键/缺必填/类型错误 → `invalid snapshot` `ValueError`）。envelope 仍 2.0 |
| class hierarchy / covergroup | ❌ **显式不保证** | `load_snapshot` 显式置 None/[]（`unified_tracer.py:470`），不静默沿用陈旧状态 |
| 顶层 payload `port_layout_authority`（P215.3.3d） | ✅ 加法元数据 | 值为 `p215.3.3d-v1` 时端口声明布局可用；缺失/未知/未来值按 legacy 端口声明策略加载（端口相关 claim 拒绝）。P215.5 起为 `SignalGraph.to_dict` 字段（fresh graph 自描述）；缺失/未知/未来值按 legacy 加载 |
| 顶层 payload `element_layout_authority` / `expression_layout_authority`（P215.3.2e-1） | ✅ 加法元数据 | 值分别为 `p215.3.2e-element-v1` / `p215.3.2e-expr-v1` 时元素/表达式布局可用；缺失/未知/未来值按该 fact family 的 legacy 加载，claim 路径强制元素/选择引用为显式 unknown（`query/verification.py`），不是 inert marker。P215.5 起为 `SignalGraph.to_dict` 字段（fresh graph 自描述）；缺失/未知/未来值按 legacy 加载 |
| 顶层 payload `procedural_layout_authority`（P215.3.2e-2） | ✅ 加法元数据 | 值为 `p215.3.2e-proc-v1` 时函数 return/formal 与 class-property 布局可用；缺失/未知/未来值按 legacy 加载，claim 路径对 CLASS_PROPERTY、函数返回节点（`_func_info`）或带 `procedural_layout` 标记的节点强制显式 unknown（`query/verification.py`，STALE-SNAPSHOT-PROC）。P215.5 起为 `SignalGraph.to_dict` 字段（fresh graph 自描述）；缺失/未知/未来值按 legacy 加载 |
| 顶层 payload `typed_applicability_authority`（P215.3.2g） | ✅ 加法元数据 | 只有值 `p215.3.2g-v1` 时 `typed_applicability` 的 DRIVER 位生产可视为 fresh；**所有**旧值（含 `p215.3.2f-v2`）与缺失/未知/未来值一律加载为 `legacy_typed_applicability=True`。legacy 状态下**任何 bit 级 DRIVER claim**（无论是否带 `typed_parent`/`typed_applicability_parent` 标记）都强制显式 unknown，绝不 verified（`query/verification.py`，STALE-SNAPSHOT-TYPED）。P215.5 起为 `SignalGraph.to_dict` 字段（fresh graph 自描述）；缺失/未知/未来值按 legacy 加载 |

**旧格式兼容**：from_dict 对缺少相应键的旧快照（含 2026-11-11 前、P213.1 前）
保持默认值语义（condition_chain=[]、function 标记 False、typed endpoint=None），
加载不炸。P213.1 的端点字段始终写入（`null` 也写），因此新快照的 edge 字段集
仍可由 `dataclasses.fields(TraceEdge)` 推导。

**Snapshot 版本契约（P215.1，P215.5 已实现）**：envelope `version` 与 graph
payload `graph_version` 是两条独立轴；缺 `graph_version` 恒为 1.0，绝不镜像
envelope。v1.0 只允许 `signal`/`bit`/`range`；v2.0 允许全部五种 endpoint。
目标 reader 接受 1.0/2.0，writer 写 2.0；`version=1.0` 不得携带
`graph_version=2.0`（显式 `ValueError`）。旧 endpoint-aware reader 对 2.0 按
版本显式拒绝；pre-endpoint reader 忽略字段但同样拒绝 2.0 版本。fresh
`to_dict()` 自描述（`graph_version` + authority markers），`snapshot save`
再显式 stamp envelope。完整矩阵见
[P215_1_CONTRACT_RESET.md](P215_1_CONTRACT_RESET.md) §6。
**EdgeKind/NodeKind 严格化（P183.1 / D1+D4）**：未知、缺失或非字符串
`EdgeKind` 显式失败，不再回退 `DRIVER`；未知/缺失 `NodeKind` 显式失败，不再回退
`SIGNAL`。合法旧快照（均写 `kind`）不受影响。
**Edge placeholder（P183.1 / D5）**：`add_trace_edge` 自动补的 placeholder 节点在
`extra` 中写 `placeholder=true`、`kind_origin=edge_placeholder`、
`placeholder_reason`，可序列化并由 agent 过滤。
**体积影响**：字段补齐使快照增大约 1/3（fixture 实测 33%）；默认上限 64MB
（`SVQ_SNAPSHOT_MAX_MB` 可调），超限 save 显式报错而非静默截断。

## 1.1 Build phase（P183.2 / D6）

`UnifiedTracer.build_phase` 取值：

```text
empty -> building -> ready
                    -> failed   # graph/tracers/MIG/path_resolver 清空
                    -> hydrated # cache 或 snapshot 恢复，语义不完整
```

`failed` 不对外返回半图；重试 build 可恢复。`hydrated` 的 MIG/class 派生语义仍受限，
依赖命令应显式 unknown，而不是 not_found。旧快照（无 `top_modules`）的顶层状态
同样是 unknown（`null`），不是 `[]/false`。

## 2. 命令级矩阵（--from-snapshot 支持面）

| 命令 | 快照依赖 | 快照下行为 |
|---|---|---|
| `snapshot save/list/compare/delete` | —（state 写入方） | graph+MIG+`top_modules` 恒同存；`snapshot save PATH --filelist F` 以 filelist 为准并回报 `ignored_path`（非致命；仅 PATH 或仅 filelist 均可；两者皆缺 → `E_INVALID_INPUT`）；缺失 tag → `E_SNAPSHOT_NOT_FOUND` |
| `trace fanin` / `trace fanout` | graph-only | 等价（字段补齐后含条件语义） |
| `trace impact`（exp） | graph-only | 等价；风险分未标定的限制与 live 相同 |
| `dataflow analyze` | graph 为主（MIG 可选增强） | 等价；条件语义依赖 condition_chain（已补齐，有 parity 测试） |
| `frontier` | graph-only | 等价 |
| `ports` | graph-only | 等价 |
| `instances`（含详情） | graph + MIG | 等价（save 恒带 MIG） |
| `connections` | graph + MIG | 等价 |
| `hierarchy` | graph（实例树来自图节点 parent 关系） | 等价 |
| `paths` | graph + MIG（path resolver） | 等价 |
| `tb_join` | RTL 侧快照（`--from-snapshot` 必填）+ **TB 源文件仍 live 读取** | RTL 免 parse；TB 侧仍需 `--tb-file` |
| `trace evidence` | graph + **源码文本（semantic adapter）** | **降级为 location-only**：source_location（file/line）完整，源码 snippets 不可用（快照不存源码文本）。实测确认（2026-11-11） |
| `verify consistency` / `verify claim` | graph + MIG | 等价（结构一致性检查不依赖源码文本） |
| `params`（P224 B02） | graph + `instance_parameters` | fresh snapshot 与 live full-result 等价（rows + `module_type`）；legacy/缺键或 `null` 显式报限制错误（含 "live sources"），不伪造参数列表 |
| `scope`（P224 B02） | graph + `instance_parameters` | 所有 branch 输出 `parameters_authoritative`（fresh/live true；legacy false）；fresh 顶层参数等于 live，legacy 顶层 `parameters=[]`（显式 flag） |

## 3. 不支持 --from-snapshot 的命令（现状记录）

其余 core 命令（loads、locate 系列、state diff 等）走 live parse；是否加快照
支持由使用证据驱动（agent 实际出现"parse 一次查多次"的 >2 跳探索再加，见
PLAN P165 方案 C 暂缓决策）。

## 4. 维护规则

1. to_dict/from_dict 增删字段 → 同步 §1 矩阵 + 跑
   `test_p158_9_2_snapshot_surface.py`；
2. 命令增删 --from-snapshot → 同步 §2 矩阵；
3. 任何"半保真"状态（字段有时在有时不在）都是 P0 级回归，验收口径见
   SEMANTIC_CONTRACTS §3。

## 5. Old-reader compatibility qualification (P218 S06)

"旧 reader 拒绝 v2" 只对 `SnapshotManager` / `UnifiedTracer` / CLI 这些走
`validate_snapshot_envelope` + `validate_graph_payload` 的入口成立。已发布旧版本
（历史 `0442b28e`）的公开 `SignalGraph.load_snapshot` 类方法不做 envelope 版本
拒绝，因此对 v2 文件可能"读入"而不报错。该历史二进制无法修改：本矩阵按
"Manager/Tracer/CLI reject；old `SignalGraph.load_snapshot` does not" 限定声明，
不得把它推广为所有旧 reader 都拒绝 v2。

Empty-graph decision (P219 S05): an explicit `"nodes": [], "edges": []` is a
valid empty graph; a payload that omits either container is malformed and is
rejected with `invalid snapshot: missing <container>`.

OBS-S2 (P219 S04 partial): the manager surface returns one structured
`ValueError` for malformed envelope/schema values. CLI error-code unification
(`E_INVALID_REQUEST`/`E_INVALID_INPUT`/`E_INTERNAL`) remains C08 / P221.
