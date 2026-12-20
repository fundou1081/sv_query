# P213.1 — typed endpoint schema: change inventory

Date: 2026-12-11 (inventory), 2026-12-12 (implementation)
Status: **implemented; final gate verified at 863a83ed (3841 pass / 4 xfail); R-01/R-02/R-03 closed**
Parent: [GRAPH_ENDPOINT_ARCHITECTURE.md](GRAPH_ENDPOINT_ARCHITECTURE.md)
PLAN: `P213.1`

## 0. 结论

P213.1 只铺 schema 地基，不做行为切换：

```text
新增 EdgeEnd 类型 (SignalRef / BitRef / RangeRef) + Precision
TraceEdge 增加三个可选字段
快照增加三个可空键，旧快照仍可加载
不改 extractor / query / bit_expansion / golden 图语义
```

这一阶段**不解决**位布局正确性，只保证后续 P213.2–P213.4 有一个类型化的
载体可以写，而不是继续往字符串里编码语义。

## 1. 纪律约束（本阶段必须遵守）

- AGENTS 铁律 8：同一语义只允许一份实现 → 端点解析/序列化只写在
  `graph/endpoints.py`，`models.py` 只调用，不复制。
- AGENTS 铁律 16：禁止调用点补丁、禁止只给单个 extractor 传 ctx、禁止靠
  刷新 golden / 加 skip 掩盖。P213.1 不碰这些路径。
- CODING_STYLE §6：结构化数据优于字符串 → 端点身份不再靠 `"[i]"` 解析。
- CODING_STYLE §7：改动前列影响面 → 本文档即影响面清单。
- 快照契约：`SNAPSHOT_SURFACE.md` 是字段能力面唯一权威；新增字段必须在
  实现提交里同步该矩阵。
- 迭代标记棘轮：**不要**在源码里新增 `[P213.1]` 这类 bracket marker
  （`check_iter_markers.py` 只允许基线收缩）；用普通注释/docstring。
- 测试卫生棘轮：新测试不得 `sys.path.insert`、不得访问 `._edge_data`。

## 2. 变更面总览

| # | 文件 | 动作 | 内容 |
|---|---|---|---|
| 1 | `src/sv_query/trace/core/graph/endpoints.py` | **新增** | 3 个 frozen dataclass、`Precision`、`EdgeEnd` alias、dict 往返 |
| 2 | `src/sv_query/trace/core/graph/models.py` | 修改 | `TraceEdge` 增 3 字段；`to_dict` 写 3 键；`from_dict` 严格解析 |
| 3 | `sim/tests/unit/test_p213_1_endpoints.py` | **新增** | 类型/序列化/兼容性/图往返测试矩阵（§6） |
| 4 | `sim/tests/unit/test_p158_9_2_snapshot_surface.py` | 修改 | `NEW_EDGE_KEYS` 增加 3 个新键，让“旧快照兼容”测试真正覆盖它们 |
| 5 | `tools/graph_fingerprint_baseline.json` | 修改 | `graph_sha` 因新增可空键而变；`query_sha` / `stage_order` 必须不变（§7） |
| 6 | `docs/dev/SNAPSHOT_SURFACE.md` | 修改 | §1 字段矩阵补 3 行；维护规则写明端点字段 |
| 7 | `docs/dev/CLAIMS.md` | 修改 | 新增 C-203（P213.1 端点 schema 契约） |
| 8 | `docs/INDEX.md` | 修改 | 登记本文档；gate 后更新 canonical 计数 |
| 9 | `TESTING.md` / `CURRENT_TODO.md` | 修改 | gate 后同步 canonical 计数；TODO 指向 P213.1 |
| 10 | `docs/dev/BIT_LAYOUT_MIGRATION.md` | 修改 | 把旧的 P213 shadow/policy 序列标成历史、指向新架构（本次记录已完成） |

**明确不改**（P213.1 非目标）：

```text
edge_factory.py                  # P213.2 再添可选参数
任意 extractor / graph pass      # P213.2/P213.3 再接线
bit_expansion.py                 # P213.5 才删除字符串推断
query/*                          # P213.4 才读端点
snapshot_manager.py              # P215.5 起 envelope 2.0（graph schema 2.0）
graph/__init__.py                # 暂不扩大公开 facade
golden graph baseline/*.json     # graph_snapshot 只投影 EDGE_FIELDS，不受影响
mypy 配置 / 覆盖率基线            # 新模块暂不进 mypy scope
```

## 3. 新模块 API

`src/sv_query/trace/core/graph/endpoints.py`：

```python
from dataclasses import dataclass
from enum import StrEnum
from typing import TypeAlias


@dataclass(frozen=True)
class SignalRef:
    id: str


@dataclass(frozen=True)
class BitRef:
    signal_id: str
    index: int


@dataclass(frozen=True)
class RangeRef:
    signal_id: str
    msb: int
    lsb: int

    @property
    def width(self) -> int:
        return abs(self.msb - self.lsb) + 1


@dataclass(frozen=True)
class LiteralRef:
    text: str          # normalized literal token, e.g. 8'd0


@dataclass(frozen=True)
class RepeatRef:
    signal_id: str
    msb: int
    lsb: int
    count: int

    @property
    def width(self) -> int:
        return (abs(self.msb - self.lsb) + 1) * self.count


EdgeEnd: TypeAlias = SignalRef | BitRef | RangeRef | LiteralRef | RepeatRef


class Precision(StrEnum):
    BIT = "bit"
    BUS = "bus"
    COARSE = "coarse"


def edge_end_to_dict(end: EdgeEnd | None) -> dict | None: ...
def edge_end_from_dict(data: object) -> EdgeEnd | None: ...
def precision_to_value(precision: Precision | None) -> str | None: ...
def precision_from_value(value: object) -> Precision | None: ...
```

约定：

```text
SignalRef.id         非空；canonical node id（声明信号，或显式的 element/slice 节点）
BitRef.index         int，不是 bool；SV 允许负 index，不在这里拒绝
RangeRef.msb/lsb     int；按声明顺序 (left/right) 存储，不做数值归一化
Precision.BIT        端点有精确位映射（单 bit 或一条声明 range）
Precision.BUS        整个声明信号；1-bit scalar 也归 BUS
Precision.COARSE     有意不做位映射；必须显式写，不能靠缺节点推断
```

### 3.1 RangeRef 方向（关键决策）

`msb`/`lsb` 是 SystemVerilog 声明里的 **left/right**，不是数值大小：

```text
logic [7:0] a;   RangeRef(a, 7, 0)   # width 8
logic [0:7] a;   RangeRef(a, 0, 7)   # width 8，msb < lsb
```

理由：

- `SelectInfo("range", left, right)` 已经保存声明顺序；normalize 会丢掉
  方向信息，之后无法还原 `[0:7]` 的位偏移；
- 位偏移换算（`index -> offset`）需要方向，是 P213.3 compiler 的职责，
  不是 endpoint 构造函数的职责；
- 若以后需要数值区间，用 `width` + 显式方向判断，不再引入第二套字段。

### 3.2 packed bit / unpacked element / dynamic select 边界（关键决策）

P213.1 的 `BitRef` / `RangeRef` **只表示 packed bit**：

| 输入 | 表示 | precision |
|---|---|---|
| `a[3]` packed bit | `BitRef("top.a", 3)` | `BIT` |
| `a[7:4]` packed range | `RangeRef("top.a", 7, 4)` | `BIT` |
| `a` whole bus | `SignalRef("top.a")` | `BUS` |
| `mem[3]` unpacked element | `SignalRef("top.mem[3]")` | `COARSE` |
| `mem[i]` dynamic element | `SignalRef("top.mem[i]")` | `COARSE` |
| `mem[3:0]` unpacked slice | `SignalRef("top.mem[3:0]")` | `COARSE` |
| `8'hA5` literal | `LiteralRef("8'd165")`（producer 归一化） | `COARSE`（P214.4.1 起写出） |
| `{2{a[3:0]}}` replication | `RepeatRef("top.a", 3, 0, 2)` | `COARSE`（P214.4.2 起写出；单 operand） |

这不是把 unpacked 混成 packed，而是显式声明：**P213.1 不建模 unpacked
element/slice 的 typed endpoint**。trace 仍靠 canonical node id 保持身份，
`COARSE` 把“未位映射”写进边；动态索引继续由 `dynamic_nodes` /
`dynamic_control_nodes` 机制承载。

如果 P213.3 发现必须区分 element 身份，再增量添加 `ElementRef`（或给
`BitRef` 加显式 space 字段），并走 review；禁止在 P213.2 用字符串前缀
或 `if "[" in id` 临时补。

## 4. TraceEdge 与序列化

`TraceEdge` 末尾追加（保持既有 positional 构造兼容）：

```python
src_end: EdgeEnd | None = None
dst_end: EdgeEnd | None = None
precision: Precision | None = None
```

`None` 的语义是 **legacy / 尚未 typed**，不是 `COARSE`：

```text
None      = 这条边还没有 typed endpoint（P213.1–P213.4 的过渡态）
COARSE    = 明确决定不做位映射（必须由 producer 写入）
```

为什么不复用 `TraceEdge.extra`：

- `extra` 是自由 metadata，`_filter_json_safe` 会显式丢弃不可序列化值，
  不能提供稳定快照字段；
- snapshot 字段能力面用 `dataclasses.fields(TraceEdge)` 做 oracle，
  放进 `extra` 等于把契约藏进字典，测试和 reader 都无法锁定；
- query/compiler 需要一个可类型分派的字段，不能靠字符串键。

`precision` 放在 edge 而不是 endpoint 上，因为它是**这条边如何投影**的决定：
同一个 `SignalRef` 在 bus copy 里是 `BUS`，在明确不做位映射的路径里是
`COARSE`，由 producer 决定，不能由 endpoint 自身推断。

### 4.1 to_dict：始终写三个键

```json
{
  "src": "top.a[3]",
  "src_end": {"kind": "bit", "signal_id": "top.a", "index": 3},
  "dst_end": {"kind": "bit", "signal_id": "top.y", "index": 5},
  "precision": "bit"
}
```

即使值为 `None` 也写 `null`。原因：

- `test_d9_dto_mapping_contract.py` 用 `dataclasses.fields(TraceEdge)` 做
  oracle，断言 snapshot edge 字段集 = 全部字段 − 两个声明不持久化字段。
  条件省略会让该契约测试失败；
- `null` 是显式的“尚未 typed”，比“键不存在”更不容易被误读成旧格式；
- 旧 reader 构造 `TraceEdge` 时只取已知键，不认识这三个键会忽略，兼容。

### 4.2 from_dict：严格解析，不静默降级

```text
缺键 / null                         -> None
{"kind": "signal", "id": str}       -> SignalRef
{"kind": "bit", "signal_id": str,
 "index": int}                      -> BitRef
{"kind": "range", "signal_id": str,
 "msb": int, "lsb": int}            -> RangeRef
{"kind": "literal", "text": str}    -> LiteralRef
{"kind": "repeat", "signal_id": str,
 "msb": int, "lsb": int,
 "count": int}                       -> RepeatRef
未知 kind / 缺必需键 / 类型不对      -> ValueError（带 src->dst 上下文）
precision 未知值                    -> ValueError
```

规则：

- `bool` 不算 `int`（`type(v) is int`），避免 `true` 被当成 1；
- `id` / `signal_id` 必须非空字符串；
- 已知 kind 里多余的可选键忽略（前向兼容），未知 kind 不忽略、直接失败；
- 错误消息包含边 `src -> dst` 与字段名，便于定位损坏快照。

### 4.3 不参与 dedup

`SignalGraph.add_trace_edge` 的完全重复判定**不比较** `src_end` /
`dst_end` / `precision`。理由：P213.1 的端点只是同一条边的附加 metadata，
edge identity 仍是 `(src, dst, kind, condition, assign_type, expression,
expr_id, assignment_id, clock_domain, bit_slice, source_location,
condition_chain)`。如果 P213.3 让端点参与 identity，必须单独改 dedup 并补
测试，不能顺手加字段比较。

### 4.4 不做构造期一致性校验

P213.1 不在 `TraceEdge.__post_init__` 里强制
`BitRef/RangeRef => BIT`、`SignalRef => BUS/COARSE`。原因：过渡期允许
partial dual-write（例如只写 `dst_end`），构造期硬校验会把迁移路径卡死。
一致性由 P213.2 的 producer 测试和 P213.3 的 compiler 测试锁定；到 P213.5
删除 legacy 时再决定是否把校验升为构造期 invariant。

## 5. 兼容性矩阵

| 场景 | 结果 |
|---|---|
| 旧 snapshot 无 3 个键 | 加载为 `None`，行为不变 |
| P214.4 后 snapshot 含 LiteralRef/RepeatRef，被旧 endpoint reader 读取 | 旧 reader 对未知 kind 显式失败；pre-endpoint reader 忽略字段。P215.5 用 snapshot 2.0 显式化 |
| 新 snapshot 被新 reader 读取 | 端点/精度完整往返 |
| endpoint 有值、precision=None | 允许（P213.1 过渡态） |
| endpoint=None、precision=有值 | 允许（P213.1 过渡态），P213.2 测试应避免生产 |
| 损坏 endpoint dict | `ValueError`，不静默变成 None |
| 损坏 precision 值 | `ValueError`，不回退 BUS/COARSE |

**版本号**：P214.4 起默认 graph 已可能写出 `LiteralRef` / `RepeatRef`；
P215.5 起 `SNAPSHOT_VERSION="2.0"` 且 graph payload 用独立
`graph_version`：v1（graph schema 1.0）只允许 signal/bit/range，v2 允许全部
五种；target reader 接受 1.0/2.0，`version=1.0` 不得携带 `graph_version=2.0`。完整矩阵见
[P215_1_CONTRACT_RESET.md](P215_1_CONTRACT_RESET.md) §6。

## 6. 测试矩阵

新文件 `sim/tests/unit/test_p213_1_endpoints.py`（不使用 private graph 字段）：

| 测试 | 断言 |
|---|---|
| `test_endpoint_types_are_frozen` | 5 个 dataclass 赋值抛 `FrozenInstanceError` |
| `test_range_ref_width_uses_declared_bounds` | `[7:0]` 与 `[0:7]` 都得 width 8 |
| `test_precision_values` | 三个 StrEnum 值精确为 `bit/bus/coarse` |
| `test_signal_ref_roundtrip` | dict 往返相等 |
| `test_bit_ref_roundtrip` | `signal_id/index` 保真 |
| `test_range_ref_roundtrip` | `msb/lsb` 保真 |
| `test_endpoint_dict_kinds` | 三种 `kind` 的名称/字段固定 |
| `test_unknown_endpoint_kind_is_explicit_error` | 未知 kind → `ValueError` |
| `test_missing_endpoint_key_is_explicit_error` | 每种 kind 缺必需键 → `ValueError` |
| `test_wrong_endpoint_type_is_explicit_error` | `index`/`msb` 为字符串或 bool → `ValueError` |
| `test_empty_signal_id_is_explicit_error` | 空 `id`/`signal_id` → `ValueError` |
| `test_null_endpoint_is_none` | `None` / `null` → `None` |
| `test_trace_edge_endpoint_defaults` | 新字段默认 `None` |
| `test_graph_roundtrip_preserves_endpoints` | `SignalGraph.to_dict` → `from_dict` 后三字段相等 |
| `test_snapshot_projection_always_has_endpoint_keys` | 即使全 `None`，edge dict 仍有 3 个键 |
| `test_legacy_edge_dict_without_endpoint_keys_loads` | 手工删 3 键后仍能加载 |
| `test_unknown_endpoint_precision_is_explicit_error` | `"BIT"`/`"foo"` → `ValueError` |
| `test_malformed_precision_reports_edge_identity` | 经 `SignalGraph.from_dict` 的坏 precision 也抛 `ValueError`，含 `src -> dst` 上下文（R-02 回归锁） |

图往返测试用 `SignalGraph.add_trace_edge` 公开方法，不读 `._edge_data`；
需要遍历边时用 `graph.get_edges(src, dst)` 或 `graph.edges()`。

同时修改 `test_p158_9_2_snapshot_surface.py`：

```python
NEW_EDGE_KEYS = (
    "condition_chain", "function_return", "is_function_call",
    "source", "extra", "src_end", "dst_end", "precision",
)
```

这会让既有“旧格式快照”测试真正删掉新键，而不是只删旧键后仍带着
`null` 新键。

## 7. 工具基线变化（必须显式记录）

`tools/check_graph_fingerprint.py` 用 `SignalGraph.to_dict()` 做全字段
指纹。新增三个 `null` 键会改变 `graph_sha`，因此必须更新
`tools/graph_fingerprint_baseline.json`。

但只能接受 `graph_sha` 变化；`stage_order` 与 `query_sha` 必须不变，
否则说明混入了行为改动。更新步骤：

```bash
git show HEAD:tools/graph_fingerprint_baseline.json > /tmp/fp_before.json
python3 tools/check_graph_fingerprint.py --update-baseline
python3 - <<'PY'
import json
b = json.load(open("/tmp/fp_before.json"))["fixtures"]["golden_mini"]
a = json.load(open("tools/graph_fingerprint_baseline.json"))["fixtures"]["golden_mini"]
print("stage_order changed:", a["stage_order"] != b["stage_order"])
print("query_sha changed:", a["query_sha"] != b["query_sha"])
print("graph_sha changed:", a["graph_sha"] != b["graph_sha"])
PY
```

期望：

```text
stage_order changed: False
query_sha changed:   False
graph_sha changed:   True
```

这是 P213.1 唯一需要更新的工具基线。`sim/tests/golden/graph_baseline/*.json`
由 `tools/graph_snapshot.py` 生成，只投影 `EDGE_FIELDS`，不含新字段，
**不刷新**。

## 8. 实现顺序

```text
1. endpoints.py + 单元测试（纯类型，先绿）
2. models.py: TraceEdge 字段 + to_dict 三键
3. models.py: from_dict 严格解析 + 错误上下文
4. 新测试补齐图往返 / 旧快照 / 投影键集
5. test_p158_9_2 NEW_EDGE_KEYS 扩展
6. 更新 fingerprint baseline，确认 query_sha 不变
7. SNAPSHOT_SURFACE / CLAIMS C-203 / CURRENT_TODO / INDEX 计数
8. 全量 gate + check_plan + check_docs --strict
```

## 9. 验证命令与期望

```bash
python3 -m pytest \
  sim/tests/unit/test_p213_1_endpoints.py \
  sim/tests/unit/test_p158_9_2_snapshot_surface.py \
  sim/tests/unit/test_d9_dto_mapping_contract.py \
  sim/tests/unit/test_p212_2_driver_contract.py \
  -q -p no:randomly

python3 tools/check_graph_fingerprint.py --check
python3 tools/check_iter_markers.py
python3 tools/check_test_hygiene.py
bash tools/run_gates.sh
python3 tools/check_plan.py
python3 tools/check_docs.py --strict
```

期望：

```text
targeted tests: pass (49 passed in the four snapshot/endpoint files)
fingerprint: PASS (graph_sha 新基线；query_sha / stage_order 未变)
full gate: exit 0
canonical at P213.1 gate: 3841 pass / 4 xfail / 126 deselected / 35 subtests
```

计数只在 gate 跑完后写入 `docs/INDEX.md` / `TESTING.md` /
`CURRENT_TODO.md`，不在本文档写死。

## 10. 风险与回滚

| 风险 | 处理 |
|---|---|
| snapshot JSON 变大（每条边 +3 个 null 键） | 可接受；这是 schema 显式化的成本；限制仍由 `SVQ_SNAPSHOT_MAX_MB` 兜底 |
| `graph_sha` 基线变化被误当成语义漂移 | §7 要求同时证明 `query_sha` / `stage_order` 不变；review 检查 |
| 旧 cache 里的图没有端点字段 | P213.2 必须把 `None` 当“尚未 typed”，不得静默当 `COARSE`；cache 版本策略在 P213.2 决定 |
| unpacked element 仍靠字符串 id | 显式记为 `COARSE`；P213.3 若需要再增量加类型，禁止临时字符串补丁 |
| 新测试推高 canonical 计数，历史文档出现旧数字 | gate 后同步 INDEX/TESTING；历史文档只保留“当时 gate”表述或去掉 `passed` 字样 |

回滚：

```text
revert 本提交
restore tools/graph_fingerprint_baseline.json
无数据迁移、无用户 RTL 改动
```

## 11. P213.2 assign dual-write（已实现）

P213.2 的 `ResolvedDriver` → endpoint 映射是唯一实现
（`src/sv_query/trace/core/endpoint_binding.py`）。P213.5.2 起默认开启，
`SVQ_TYPED_DRIVER` 仅为历史 no-op：

```text
select=None, !array_element, !dynamic      -> SignalRef(base_id) + BUS
select=("bit", i, i)                        -> BitRef(base_id, i) + BIT
select=("range", left, right)               -> RangeRef(base_id, left, right) + BIT
array_element or dynamic                    -> SignalRef(ref.id) + COARSE
ref 无法解析 / base 为空                     -> None（显式 unknown，不伪造 COARSE）
```

P213.2（P213.5.2 起默认开启）只在 **src/dst 都能解析为单个 ref，且 edge.dst 与 LHS ref id 一致**
时写端点；single literal RHS 写 `LiteralRef` + `COARSE`；replication RHS、
concat LHS、dynamic RHS 保持 `None`（显式 unknown）。写出的边同时写
`src_end`、`dst_end`、`precision`。

`precision` 规则（COARSE 优先）：

```text
non-direct expression / unpacked element / dynamic select -> COARSE
direct single-ref copy, either end BitRef/RangeRef          -> BIT
direct single-ref copy, both ends SignalRef                 -> BUS
```

非 direct 表达式即使 ref layout 被折叠（如 concat 只有一个 ref），也写
canonical node id 的 `SignalRef` + `COARSE`；BIT 只在 direct copy 且两端
都不是 coarse 时成立。因此 COARSE 边仍可携带 `BitRef`/`RangeRef` 的
resolvable 端点（例如 `arr[2] = a[3:0]`）。

19 个 flag-on 测试：`test_p213_2_assign_endpoints.py`。默认 flag-off 的图仍
是 `None`，因此 public 行为与 fingerprint 不变。

flag-on 的 `ResolvedDriver` 只对 **single-literal edge id** 附加；
constant expression（如 `1 + 2`、`8'hFF & 8'h0F`）不合成 driver，端点
保持 `None`，由 P213.3 的 constant/extension 编译阶段处理。

## 12. 审核

P213.1 改的是 graph/snapshot schema，属于 cache/session 契约面。按
AGENTS 铁律 14，**合并前必须由独立 worker 只读审查**；若作为 P213 整体
的一部分，则审查范围并入 P213.6，但不得以“后面还会改”为由跳过。

**状态：已完成。** 独立只读审查（含两轮 P2 关闭）见
[`docs/validation/reviews/2026-12-12_6b9438b.md`](../validation/reviews/2026-12-12_6b9438b.md)：
最终 verdict READY，无 P0/P1；R-01（文档示例）、R-02（graph 级坏 precision
回归测试）、R-03（历史计数措辞）均已关闭。

审查重点：

```text
1. 是否真的没有行为变化（query_sha 不变）
2. 是否只有一份端点序列化实现
3. 旧 snapshot / 旧 reader 兼容是否成立
4. 错误路径是否显式（无 silent fallback）
5. 是否又把 packed/unpacked 混成一个字符串判断
```
