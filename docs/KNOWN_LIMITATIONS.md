# 已知限制

> 更新: 2026-12-24 (0.3.17 beta：P215.6 CLOSED / graph semantics 85 / cache 5.29 / snapshot 2.0)
> 测试状态: 见 [INDEX.md 当前基线](INDEX.md#-当前基线-单一真相源--计数只写在这里)
>
> **架构决策**: `docs/architecture/case27_signal_graph_completeness_decision.md` (D1-D5 锁定, 含 v11-only)

#### P208 dynamic provenance — conservative residuals

- same-value hold/update gates can remain `unknown` rather than `bus`;
- non-canonical boolean spellings may still be false-bus;
- old snapshots keep historical `dynamic_index` flags and do not gain
  `dynamic_control` until rebuilt.

These affect conservative interpretation, not a verified positive answer.
Use `dynamic_index` for value uncertainty and `dynamic_control` for update
gating; neither is a proof of bit-level connectivity.

## 5. pyslang 版本兼容代码（历史，已删除）

D5 锁定: 只支持 v11 API, 不再考虑 v9/v10 兼容。

`src/sv_query/trace/core/_pyslang_compat.py` **已删除**（commit 6199a03b）；
当前直接使用 `pyslang.ast.*`。本节保留为历史记录，不是当前文件。

---

## 当前已知限制

### 1. generate-if/else 限制 (pyslang 已知)

当 `generate if (PARAM)` 控制哪个 always 块运行时，pyslang 的 `get_always_blocks()` 可能不枚举 else 分支。

**影响**: picorv32 `alu_shr`, `alu_add_sub`, `alu_eq`, `alu_lts`, `alu_ltu` 等信号没有 leaf driver。

**文档**: V6.4 `test_known_limitations.py`

### 2. ElementSelect 解析 (pyslang 已知)

`arr[N]` 被 pyslang `_get_signal` 解析为两个独立信号，位索引丢失。

### 3. pyslang 内存不足问题 — **归因已更正 (iter_185)**

> ⚠️ 2026-09-08 iter_185: "内存不足导致 elaboration 静默失败" 的归因**已被证伪** —
> 真因是 `SVCompiler` 的 `SourceManager` 生命周期 bug (buffer 提前释放 → 符号名悬垂
> `string_view`), 已修复。修复后同一输入 3 次完全一致 (stdev = 0.0)。
> 内存压力仍然会让 pyslang 变慢/失败, 但不再产生乱码名与结果漂移。

**文档**: `docs/PYSLANG_MEMORY_ISSUE.md` (已按真因改写),
`private iteration archive: iter_185_slang_sourcemanager_lifetime.md`

### 3.1 `-f` / `--file` 传 filelist → 原生 SIGTRAP (用法不一致, 不是上游缺陷)

> **方豆判定 (2026-09-09)**: 这是**用法不一致**问题 —— **不向上游 pyslang 报 issue**,
> 记录清楚并**避免这样使用**即可 (见 project rules §4)。

**正确用法**: `-f` / `--file` 只接受 SystemVerilog **源码**; filelist 一律用 `--filelist`。

```bash
# 全设计图命令已于 2026-11-03 退役；请使用 graph nodes/edges 或 scope/hierarchy。
sv_query stats -f design.sv                     # ✅ 单文件源码
```

**为什么会崩 (机制)**: filelist 的内容 (如 `/path/to/mod.sv`) 被当源码解析 →
slang 走 script 模式 → 根节点成了**表达式** (`DivideExpression`, 因为路径里有 `/`) →
`pyslang` 的 `Compilation.addSyntaxTree()` **直接 SIGTRAP** (exit 133, 无输出、
无 Python 异常可捕获, `faulthandler` 也拿不到栈)。

**本项目已加的守卫 (机械保障)**: `src/sv_query/trace/core/compiler.py::_reject_non_design_unit`
在 `addSyntaxTree` 之前检查根节点类型, 表达式根 → 抛可行动的 `CompilationError`
(提示"请用 `--filelist`")。合法输入 (根节点 `CompilationUnit` /
`ModuleDeclaration` / `ClassDeclaration` / 空文件 / 仅 `define`) 不受影响。

回归测试: `sim/tests/unit/test_compiler_non_design_unit_guard.py` (守卫失效时测试进程
会以 exit 133 死掉, 信号明确)。

### 3.2 `MissingTimeScale` 诊断 (P190.1 已修复)

pyslang 11 **能**报 `MissingTimeScale`，但条件是**混合设计**：

- 至少一个文件有 `` `timescale``；
- 另一个文件没有。

单独一个无 timescale 文件、且设计中没有其他 timescale 时，pyslang 不报。

旧 `diagnose timescale` 看不到它的根因不是 pyslang，而是
`preprocess_all()` 默认给每个文件注入 `` `timescale 1ns/1ps``，把触发条件抹掉了。

**P190.1 修复**：只对 `diagnose timescale` 关闭 timescale 注入
（`inject_timescale=False`），宏展开/import 注入和所有其他分析路径保持默认注入。

回归：

- 混合 fixture → 列出缺 timescale 文件；
- 全部有 timescale → 空；
- 单文件无混合 → 不误报；
- `stats` 默认仍注入，行为不变。

见 `test_p190_1_timescale_diagnostic.py`。

### 3.3 查询作用域与跨模块遍历 (iter_240)

`loads` / `drivers` / `fanin` / `fanout` 的跨模块能力**按查询作用域开关**:

| 查询形式 | 行为 |
|---|---|
| 全局 (`module=None`, 即不给 `--module`) | **跨模块**: 端口↔内部信号映射成为遍历的一步 (每跳 1 层深度) |
| 限定 (`--module M`) | **不跨模块**: 只答 M 内 (保护"在 M 里看"的语义与 golden 断言) |

**已知不足 (登记, 未修)**:

| # | 问题 | 状态 |
|---|---|---|
| 1 | `--from-snapshot` 模式没有 MIG (快照只存图) | ✅ **已修 (iter_278 实测)**: 单一命名空间后, 跨模块端口边**就在图里**, 快照查询与 live 逐条一致 (`loads`/`impact` 实测相同结果) |
| 2 | `distance` 字段恒为 1 | ✅ **已修 (iter_278)**: `trace_common.attach_distances()` 在响应组装阶段按 BFS 最短跳数填真实 distance (不 mutate 图节点) |
| 3 | **两套路径实现**: `paths` (无向) 与 `dataflow analyze` (有向但不跨模块) | ✅ **已修 (iter_268)** —— 见下方 |

**已修 (iter_268)**: 两套路径实现的分歧，根因由 [POC iter_267](poc/2026-10-23_native_connectivity.md) 定位:

| 根因 | 修法 |
|---|---|
| `PathResolver.find_path` 把 dst 规范化成"模块定义命名空间"的影子节点 | 端点不再改写 —— 返回路径**必须以用户请求的 dst 结尾** (POC 实测修前 65~78/120 个采样对端点漂移) |
| `dataflow` 的 `_resolve_cross_module` 把图里**已存在**的实例端口改写成影子节点 (孤立节点) | 图里已有的 id 一律原样返回；只有不在图里的名字才走旧映射 |
| `dataflow` 因此对一切跨模块查询报不可达 | 修后 `top_minimal.valid_i → top_minimal.sa1.valid_i` 等跨模块对可达 (实测 3/3) |
| 无向/有向语义混在一个入口 | `PathResolver` 增加 `directed` 模式；CLI 增加 `paths --directed`，与 `dataflow analyze` 走同一张有向图 |

**验收**: `sim/tests/unit/test_path_directed_parity.py` 锁定三条不变式 ——
① `paths --directed` 与 `dataflow analyze` 对同一对信号结论一致 (6 对)
② 逆流查询有向不可达、无向可达 (语义差异显式)
③ 任何返回路径的最后一项必须等于请求的 dst —— **例外 (P217 I01)**: 仅当
`paths --directed` 无法找到整体总线数据边、需要做 typed-bit 端点归一化时，路径以
真实数据边在 bit 级给出；此时 `path[0]`/`path[-1]` 是 `path_src`/`path_dst`
(BIT_SELECT 成员)，请求端点仍单独报告在 `src`/`dst`，并由 `endpoint_normalized:true`
显式标注；路径每一跳都必须是 `DATA_EDGE_KINDS` (BIT_SELECT 不作路径段)。
未归一化的对仍满足 `path[0]==src`、`path[-1]==dst`。端点归一化用于有向单路径
(`paths` one-path / `GraphSession.paths`)，并同样扩展 `--all` / `--canonical` 的
可达性 (归一化时其 `all_paths` / `path` 元素为 bit 级真实数据边路径)；单路径模式额外
以 `path_src`/`path_dst`/`endpoint_normalized` 显式报告归一化端点；`--all`/`--canonical`
的 `all_paths`/`path` 是数组元素，不附带这三个字段 (需要端点元数据时用单路径模式)。

**遗留**: 影子节点仍留在图里 (占 30~38%)，只用于"按模块定义名查询"。
`--from-snapshot` 无 MIG 与 `distance` 恒为 1 已分别在 iter_278 修复；
详见上文“已知不足”表中的 ✅。

**已修 (iter_241)**: 原第 3 条 `LoadTracer` 无跨模块支持 —— 实测比登记更严重:
`module=None` 时它自己拼 `f"{module}.{signal}"` 得到 `"None.sig"`, 连**单模块**查询都
静默返回空且 `root` 是伪造 id。根因是**存在第二份遍历实现** (`GraphTraversal` 子类);
已改为 `SignalTracer.trace_fanout` 的薄适配层并删除死基类, `trace_loads` 与
`trace_fanout` 现由测试锁定为逐节点一致 (`sim/tests/unit/test_load_tracer_adapter.py`)。

### 3.4 `trace impact` 的风险分是**未标定的启发式** (iter_266)

> ✅ **2026-11-11 处置（P158.12.1 / R-025）**：已从 core 降级到 **exp 层**
> （默认从 capabilities 隐藏，`--include-exp` 才列出；`kind=experimental`）。
> 未标定启发式不得伪装稳定（铁律 9 / 不变量 I4）。本节保留作为降级依据。

**可观察后果** — 同一个设计，风险分的绝对值没有物理含义，只有**同一份图内的相对排序**有意义：

| 场景 | 实测输出 |
|---|---|
| `trace impact calc_chain.a -f calc_chain.sv` | 8 条路径全部 `HIGH`（32~34 分） |
| 其中任一路径 | 分数构成 = 路径长度 2×5 + 扇出 1×2 + **无 SVA/无 covergroup +20** + 条件 +10 |
| 换一个"有 SVA 有 coverage"的信号 | 同样路径长度/扇出下，分数直接少 20 → 可能从 HIGH 掉到 MEDIUM |

**结论**：等级主要由"有没有断言/覆盖率"驱动（这部分是**真实数据**，来自
`SVAExtractor` / `CovergroupExtractor`），其余权重（长度 ×5、扇出 ×2、名字含
`clk|rst` +20、有条件 +10）是**手工设定、从未用真实项目标定**。

**因此**：
- ❌ 不要把它当"改动风险有多大"的度量，也不要跨设计比较分数
- ✅ 可以在**一次运行内**用它排序（"先看哪条路径"）
- 输出里已加 `result.risk_model = "heuristic_v1 (未标定; 仅用于相对排序)"` 做显式标注

**要修的前提**：拿真实项目 + 已知 bug 位置做标定（哪些信号改动真的引发问题），
否则调权重只是换一组同样未经验证的魔数。

### 3.5 generate 块内的局部信号作用域 —— **已修 (iter_274)**

**原缺陷 (iter_273 实测)**：同一个 generate 循环里每轮各有一个同名局部信号时，它们会合并成
**一个**节点 `top.local_wire`，并产生跨轮假边（`din[0..3]` 全部驱动它，它又驱动全部 4 个实例端口）。

**修法（方案 A：作用域限定）**：

| 位置 | 改动 |
|---|---|
| `semantic/exprs_drivers.py` | `get_assignments` 进入 GenerateBlock(Array) 时，把块路径（如 `G[0]`）+ 块内局部声明名并入 ctx |
| `extractors/_common.py::get_signal` | 名字命中"块内局部"时返回带块路径的名字（`G[0].local_wire`） |
| `semantic/exprs_drivers.py` | 新增 `get_generate_locals_index()`：`{块路径 → 块内声明名}`（供连接侧复用） |
| `connection_extractor.py` | 实例端口连到块内局部信号时，父侧 id 用**完整块路径**（不再剥掉 generate 段） |

**验证**：`sim/tests/unit/test_generate_local_scope.py` 从 xfail 转正 ——
`top.G[i].local_wire` 四个独立节点、`din[i] → G[i].local_wire → G[i].u_leaf.a` 无跨轮边。
`test_genvar_for.py` 同步断言每轮各自的 `top.g[i].w`。


### 3.6 位级 drive/load 精度 —— **部分精确**（iter_289 审计）

**能精确的形态**（有测试/实测）：

| 形态 | 例子 | 实测 |
|---|---|---|
| 显式位赋值 | `assign y[3] = a[7];` | `fanin(y[3]) = {a[7]}` ✅ |
| 寄存器位 | `q[3] <= d[1];` | `fanin(q[3]) = {d[1]}` ✅ |
| struct 成员位 | `y = p.addr[3];` | `fanin(y) = {p.addr[3]}` ✅ |
| generate per-entry 位 | `G[i].u.a(a[i]) → y[i]` | 各 entry 独立 ✅ |
| 两侧都有位节点的跨模块位 | 子模块内部有 per-bit 逻辑 | 位对位贯通 ✅（iter_137/143 的既测场景） |

**不能精确的形态**（总线/切片粒度，属既定契约）：纯总线直连、拼接、动态索引、
叶子端口边界（`iter_126`/`iter_132` 的"粒度停"）。

> **F1/F2 已修（iter_290）**：下面 3 类反例已消除；剩余的是"粗但不假"的粒度问题
> （F3 slice 展开 / F4 合成位桥，见文末）。

**曾存在的 3 类反例（iter_290 已修，保留原始证据供回归参照）**：

1. **切片 LHS 的跨位污染**（`assign y[7:4]=a; assign y[3:0]=4'h0;`）：

   ```
   fanin(top.y[5]) = [top.a, 4'b0]    ← 4'b0 只驱动 bit[3:0]，与 y[5] 无关
   fanin(top.y[2]) = [top.a, 4'b0]    ← top.a 只驱动 bit[7:4]，与 y[2] 无关
   ```
   根因：`y[7:4]`/`y[3:0]` 是 **slice 节点**（未展开成 per-bit），缺位回退到父总线后
   `BIT_SELECT` 聚合把两个切片的驱动合并。

2. **多驱动的跨位污染**（`assign y=a; assign y[3]=1'b1;`）：

   ```
   fanin(top.y[4]) = [top.a, 1'b1]    ← 1'b1 只驱动 bit[3]
   fanout(top.a[3]) = [top.y]         ← 无法区分 a[3] 与 a[4]
   ```
   根因同上：`top.y[3]` 的 `BIT_SELECT` 聚合边在父总线提升时被无条件采用。

3. **位节点断链**（表达式结果取位）：

   ```
   assign s = a & b; assign y = s[3];   → fanin(top.y) = [top.s[3]]  ← 缺 a/b
   assign z = w[3]; (w 由子模块总线驱动) → fanin(top.z) = [top.w[3]] ← 缺 w 的上游
   ```
   根因：`s[3]`/`w[3]` 只有 `BIT_SELECT` 出边、没有 incoming 驱动；提升到父总线
   要求 `not drivers`（iter_128 的防污染条件），而此路径下已经 append 了该位节点，
   于是**停在死胡同**，不返回父总线的真实驱动。

**修复结果（iter_290 / PLAN P5.1+P5.2）**：

| 反例 | 修复前 | 修复后 |
|---|---|---|
| 切片 LHS | `fanin(y[5])={a, 4'b0}` | `{a}`（4'b0 被位过滤掉） |
| 多驱动 | `fanin(y[4])={a, 1'b1}` | `{a}` |
| 死胡同位 | `fanin(y)={s[3]}` | `{s[3], a, b}`（补父总线） |
| 切片外悬空位 | `{u_sub.y}`（跨位污染） | `{}`（该位确实无驱动） |

回归守卫：`sim/tests/regression/test_bit_precision.py`（19 个：精确 6 + 防污染 5 +
防断链 4 + 粗粒度契约 4）。**注意**：load 方向仍是总线粒度（表达式驱动只有总线边），
不在本次修复范围。

**根因位置（历史）**：
- `src/sv_query/trace/core/query/signal.py::_trace_missing_node`（缺位回退不带位索引 → 无法过滤切片父）
- `src/sv_query/trace/core/query/signal.py::_maybe_lift_to_parent_bus`（`not drivers` 门槛挡住死胡同位）
- `src/sv_query/trace/core/graph_builder.py::_expand_bus_conn_bit_bridges`（只在**两侧都有位节点**时建位桥）

**测试缺口**：位相关测试 27 个（3 个文件）+ A2 若干，但断言多为"节点存在 / 边存在 /
`len(drivers)>=1`"；`test_accuracy_a1_a2.py:97` 明确接受总线粒度结果。
**没有**任何测试断言"按位对应关系"或"不得出现跨位源"。所以：
当前测试不足以支撑"位精确"的对外表述。

**剩余项**：
1. 表达式位映射的**未覆盖算子**：比较/逻辑/归约/变量移位（所有位都可能影响）
   —— 仍返回总线（已文档化）
2. 有符号字面量/signed 信号的**扩展方向已建模**（P9）；`integer/int/byte/shortint/longint/time`
   位宽已修正（P10）。其算术逐位（进位链）仍无 per-bit 节点 → 位查询回落总线
3. 动态 part-select（`bus[base +: 8]`）不展开；变量移位不做逐位（运行期决定）
4. packed struct/union 聚合宽度/signedness、成员位段、成员位级查询桥已建模（P11/P12：
   `fanin(p.a[1])` → `p[5]`）；但更深层成员节点（`o.inner.a`）不会自动创建
5. `SVQ_BIT_BRIDGE=full` 在超大设计（新增位节点 > 30000）会部分展开（显式 warning）；
   默认 `one` 模式不做纯总线合成。P215.3.2g 起该开关**仅影响 CONNECTION 位桥**，
   不再合成 DRIVER 位桥（legacy DRIVER 位生产者已删除）

> **F3 已修（iter_291）**：切片赋值按位展开（逐位节点 + 偏移映射），
> `y[5]`（`y[7:4]=a[3:0]`）现在精确回答 `a[1]`；`y=a[7:4]` → `y[2]` 回答 `a[6]`。
> 代价：verilog-axi 节点 +172（13,629 → 13,801，+1.3%）、边 +275；上限 20,000 个新节点。
>
> **F5 已修（iter_292）**：load 方向同样精确 —— `fanout(a[1])` → `y[5]`、
> `fanout(d[1])` → `q[3]`；位节点无负载时回退父总线（与 fanin F2 对称）。
>
> **P11 已落地（iter_299）**：packed struct/union 聚合宽度/signedness（含嵌套、端口/net）
> 与成员布局（`p.a` 4 位、父 p、位段 [7:4]；union 成员重叠 offset=0）。
>
> **P12 已落地（iter_300）**：packed 成员位级查询桥——`p.a[1]` ↔ `p[5]`，
> fanin/fanout 双向贯通；未被引用的成员节点自动补齐。缓存 1.4。
>
> **P10 已落地（iter_298）**：整数类型宽度修正——`integer` 从假 `(1,0)` 改为
> `(31,0)` signed，`byte/shortint/int/longint/time` 各归其位；懒建节点回填声明宽度；
> 缓存 1.2。integer 的逐位算术仍无 per-bit 节点（位查询回落总线）。
>
> **P9 已落地（iter_297）**：`TraceNode.is_signed` 入图（端口/net/变量/generate），
> 有符号字面量 `4'shF` 符号扩展为 1、有符号信号加宽高位映射到符号位；
> 拼接内字面量自决定（不扩展）。缓存版本 1.1，图基线因新增字段有意重生成。
>
> **P8 已落地（iter_296）**：常量位分解——`y=4'hA` 的 `fanin(y[1])` 返回 `1'b1`；
> 拼接字面量段 `{a,4'b10}` 逐位；`a & 4'hF` 高位零扩展后不再误导依赖。
> 无符号零扩展/32 位无宽度常量已覆盖；有符号字面量仍粗粒度（见剩余项 2）。
>
> **P7 已落地（iter_295）**：直接拷贝 `assign y=a` 在 `one` 模式下也位精确
> （源位节点存在时）；多驱动 `y=a; y[3]=1'b1` 两个驱动都返回；
> 纯拼接 `{a,b}` / `{a[3:0],b}` 按表达式顺序切段。
>
> **P6 已落地（iter_294）**：表达式按运算符逐位映射（查询层，图不变）——
> 位运算同索引、加/减/乘前缀/后缀、常量移位偏移、切片低位对齐；
> `fanin(y)` 从 `{s[3], a, b}` 变为 `{s[3], a[3], b[3]}`（位节点存在时）。
> 比较/逻辑/变量移位/纯拼接仍总线粒度（见剩余项 1）。
>
> **F4 已落地（iter_293，方豆拍板"要 f4"）**：bus↔bus 位桥合成。
> 默认 `SVQ_BIT_BRIDGE=one`（只补"一侧已有位节点"的连接，不改 iter_126 契约）；
> `=full` 时纯总线连接也按同索引合成位节点（verilog-axi 图 14.2k→31.5k 节点，
> 构建时间不变、gzip 0.4→0.7MB）。表达式/算术赋值两种模式都不展开。
>
> **P215.3.2g（legacy DRIVER 位生产者删除）**：`expand_slice_bit_nodes`、DRIVER
> 位桥分支和死生产者 `typed_bit_layout` 已删除，`typed_applicability` 成为唯一
> **synthesized** DRIVER 位生产者。显式 RTL 位/切片边仍保留（未被标记但合法）。
> 非适用形状（whole-multidim、element-only、dynamic、concat/cast/unary、
> parameterized repeat、unknown width、missing-driver、task-formal）只保留粗粒度
> DRIVER 边作为显式 unknown：位查询可能回落总线/为空，且绝不 `verified`。
> `SVQ_BIT_BRIDGE` 的 `one|full` 自此仅收敛 CONNECTION 桥。精确→粗粒度/unknown
> 的恢复（concat 余位空 fanin、常量 ternary 字面量、unpacked element 位）属 P215.4。
> **P218 Q07（packed-multidim element）**：`assign y = p[0]`（`p` 为
> `[1:0][3:0]`）只对 `y[0]` 给出 coarse_fallback/bus；`y[1..3]` 为
> `unsupported_expression_mapping` explicit unknown，绝不 `verified`。该逐位
> 不一致是已接受 scope，soundness pin 见 `test_p218_soundness_negatives.py`。
> **P218 Q03 表达式 IR 覆盖**：`~^`（Xnor）与 `{2{a}}`（RepeatRef）目前在
> 表达式 IR 中解析为 `Unknown`，位查询保持 explicit unknown，绝不当精确；
> 记为 P219 解析器 follow-up（contract matrix `q03_xnor`/`q03_repeatref`）。
>
> **P222 位投影口径（A01/A03/A06/A07/A08）**：含表达式 IR 的参数化索引/
> repeat/part-select 在低 depth、总线 `loads`、`verify claim bit`、`paths --bits`
> 上都返回 explicit `unsupported_expression_mapping` unknown，绝不 `contradicted`
> / `found:false` / 空集。`loads a` 现聚合直接静态 part-select 切片（含被包含/
> 重叠切片）到其真实总线父；A07 的 `y[P]=a[Q]` 会把 DRIVER 边重定向到已解析的
> 具体 `y[2]`，但符号范围（`y[P+:2]`）与字面 RHS 保持既有精确边不动。参数常量
> 代换仍是后续 feature，P222 只保证 sound unknown。

### 4. 测试已知失败（2026-07-29 历史快照 — 不代表当前状态）

> **2026-11-11 校准**：本表是当时的子集基线，只用于追溯口径。
> P160/P161 之后 canonical 记录为 0 failed，opensource 为 112 passed / 11 skipped
> （计数以 [INDEX 当前基线](INDEX.md#-当前基线-单一真相源--计数只写在这里) 为准）。
> **不要**用本表判断当前失败数。

| 模块 | 数量 | 原因 |
|------|------|------|
| test_fix_timescale | 6 | MissingTimeScale 检测差异 |
| test_fix_report | 2 | 报告格式变化 |
| test_dataflow_else_if | 36 | 条件表达式比较差异 |
| test_dataflow_else_if_typo | 4 | 同上 |
| test_dataflow_golden | 3 | golden 比较差异 |
| test_ventus_all_viz | 5 | arch/trace/PNG 波动 |

**当时结论（2026-07-29）**：上表全部为既存问题，与 V6.5-V6.7 改动无关；其后大部分已修或被重新分类（见 P160/P161）。

---

### 3.7 信号追踪能力评审（2026-10-27）—— **P0 静默错误已登记**

完整盘点与 P0~P3 backlog: [architecture/trace_capability_review_2026-10-27.md](architecture/trace_capability_review_2026-10-27.md)。

**P0（已修，iter_302 / P13.1）**: 图缓存 key 未包含 `SVQ_BIT_BRIDGE` 模式 —— 先 `one`
建图后切 `full` 会命中旧图（实测 5 vs 37 节点）。现在 key 带 `-bb{one|full}`，
切换模式自动重建；同模式仍命中。

**P1/P2**: 粗粒度回退已显式标记（✅ iter_303 / P13.2：结果节点 `precision: bit|bus|constant`，
signal 级 `precision` + `coarse_fallback`）；`capabilities.bit_precision` 契约与 trace 输出 `is_signed`/`parent`/`bit_range`
已补（✅ iter_304 / P13.3）；深层成员已可建/可查（✅ iter_305 / P13.4：
`fanin(o.inner.a[1])` → `o[9]`）；三元/case 分支在源位节点存在时按位
（✅ iter_306 / P13.5）；多驱动/条件分支标记（`driver_count`/`multi_driver`/
`conditional_drivers`）与**静态索引 memory 位精度**（`mem[1][3]`）已补
（✅ iter_307 / P13.6）。动态 memory 索引**显式标注** `precision=unknown` +
`dynamic_index=true`，并沿数据流**递归传播**：含 depth=1、动态写污染整个数组
（✅ iter_308/P14.1 + iter_310/P16）、**条件/时钟/复位/控制依赖**（if/case、计算条件、
动态 clock/reset；✅ iter_311/P17）。参数/常量索引不误报（同 module 作用域解析）。

---

## 🆕 3.8~3.13 — 2026-11-09 刷新新增（P118~P125 期间的边界）

> 本节由 P126.3 文档刷新新增。全部来自 2026-11-07~11-09 的真实项目验证
> （OpenTitan UART / I2C、independent intake），**不是**推演。

### 3.8 Snapshot 的边证据：新 snapshot 有，**旧 snapshot 没有**

**事实**：`SignalGraph.to_dict()` 现在保存每条边的 `expression` / `bit_slice` /
`source_location {file, line_start, line_end, column}`；`from_dict()` 会恢复它们。

| snapshot | 边级证据 | 来源 |
|---|---|---|
| P119 之后重建的 | ✅ 有 `expression` / `bit_slice` / `source_location` | `src/sv_query/trace/core/graph/models.py` |
| P119 **之前**生成的 | ❌ **没有**（旧格式仍可反序列化，但字段缺失） | 兼容性保留，不回填 |

**可观察后果**：拿旧 snapshot 跑 `intent=evidence`，模型拿到的仍然只是**节点声明行**
（`uart_core.sv:43`），会像 OpenTitan T3 那样把声明行当成赋值行 → **高置信答错**。
证据：[edge evidence 记录](validation/EDGE_EVIDENCE_2026-11-09.md) §1。

**怎么办**：改过边证据相关行为后**重建 snapshot**，别复用旧的。

### 3.9 Snapshot **不含源码文本**；CLI evidence 的 fallback **只给位置**

**事实**：snapshot 存的是图（节点/边/位置），**不存 `.sv` 源码**。

| 路径 | 能给什么 | 不能给什么 |
|---|---|---|
| `trace evidence --from-snapshot` | 边的 `file` / `line` / `expression` / `condition`；能访问源码树时读真实 `source_text` | 无源码树时的源码行（不伪造） |
| tool 侧 `intent=evidence` | `edge_evidence[]`：src/dst/file/line/expression/condition/`source_line` | `source_line` 需 `SVQ_SOURCE_ROOT` 下能按 basename 唯一命中 |

**可观察后果**：CLI 的 snapshot 路径**只给位置**，不给源码行；agent 侧要拿到
`source_line` 必须能访问源码树（`SVQ_SOURCE_ROOT`）。没有源码树时，
snapshot 路径的 evidence 精度**低于** live 路径。

### 3.9.3 `build_phase=hydrated` 的 class 语义仍不完整

**事实（P183.2/D6，P197.7 更新）**：cache 命中会把 phase 标为 `hydrated`；cache
现在恢复 graph、MIG 和 path_resolver，但**仍不恢复 class hierarchy**。依赖 class 的
查询在 cache 路径可能缺少完整语义。

**可观察后果**：cache 命中与 `--no-cache` 的 class 查询可能不同；需要完整 class
语义时用 `--no-cache` / `--from-snapshot` 重建。D7 继续处理 cache 完整性/原子写。

### 3.9.2 Snapshot 中未知/缺失 `EdgeKind`/`NodeKind` 现在拒绝加载

**事实（P183.1 / D1+D4）**：`SignalGraph.from_dict` 对未知、缺失或非字符串
`EdgeKind` 抛 `ValueError`，不再静默回退 `DRIVER`；对未知/缺失 `NodeKind`
同样抛 `ValueError`，不再静默回退 `SIGNAL`。
`add_trace_edge` 的隐式 placeholder 仍为 `SIGNAL`，但写 `extra.placeholder=true` /
`kind_origin=edge_placeholder` / `placeholder_reason`；消费者需读 `extra` 才能过滤。

**可观察后果**：手工编辑、第三方 schema 或未来版本写入的未知 edge kind 快照会
`rc=1` + 明确错误；仓库内现有快照均含合法 `kind`。需要兼容时应显式提供 legacy opt-in，
不要恢复静默回退。

### 3.9.1 默认预处理会插入 `timescale` 行，enclosing snippet 行号可能 +1

**事实**：默认 `--preprocess` 会在 in-memory source 前插入 `` `timescale `` 行；
pyslang snippet 的 `line_start/end` 来自编译后文本，因此 class/always 的
enclosing snippet 行号可能比磁盘源文件大 1。assignment 的 `source_text` 由
文件 LHS 扫描修正，通常不受影响；`--no-preprocess` 可消除偏移。

**可观察后果**：P180 起 file-backed source 的 class/snippet 行号已按磁盘文件
修正；手工构造的 in-memory source 或极端非 ASCII/预处理组合仍可能偏差。
需要精确 enclosing 行号时用 `--no-preprocess` 或回读文件。

### 3.10 Path 语义：是 **canonical path**，没有"最短路径"这个意图

**事实**（P122）：`intent=path` / `intent=deep_path` 都走 canonical：

```text
CLI:  svq paths <src> <dst> --canonical --directed
      输出 canonical_policy=max_nodes_then_lexicographic + candidate_count
tool: intent=path / intent=deep_path  →  path_kind=canonical
```

**canonical 的定义**：在候选结构变体里选**节点数最多**的那条（tie-break 字典序），
**不是**最短路径。

**可观察后果**：
- **不存在**"给用户一条最短路"的意图。深度优先/最长优先才是当前语义。
- 用户拿到的 path 长度**不会**是最短路；OpenTitan T2 曾出现 13-hop vs 18-hop 的
  歧义，修法就是 pin canonical 而不是选最短。
- `--canonical` 与 `--all` 互斥；`candidate_count` 让 agent 能知道有几个候选。

证据：[canonical path 记录](validation/CANONICAL_PATH_2026-11-09.md)。

### 3.11 OpenTitan UART/I2C/SPI 的依赖闭包：已有工具，但仍需 profile

**事实（2026-11-12 P165.4）**：新增 `tools/agent/filelist_closure.py`，
从 CAPI=2 `.core` 递归解析 `depend`、应用 mapping、剥离 include-only header、
复用 top-reachable prune，并输出 `+incdir+` + compile files。

| block | files | nodes | edges | elaboration_errors |
|---|---:|---:|---:|---:|
| UART | 52 | 4253 | 6919 | 0 |
| I2C | 66 | 9366 | 16969 | 0 |
| SPI_HOST | 73 | 6875 | 10989 | 0 |

复现：

```bash
python3 tools/agent/filelist_closure.py   --root ~/my_dv_proj/openrtl/opentitan   --core hw/ip/uart/uart.core   --profile tools/agent/filelist_profiles/opentitan_uart.json   --prune-top uart --output /tmp/uart_closure.f --json
```

**仍未自动化/未宣称**：
- 这是 OpenTitan adapter，不是通用 `.core` 标准实现；
- profile 仍含项目特定 mapping/exclude/incdir（如 `prim_generic`、`ram_1p_pkg`）；
- 依赖 PyYAML；生成的是候选 filelist，必须再 `snapshot save` 证明 0 errors；
- OpenTitan source/snapshot 未固化进 repo（体积/许可/策略未拍板）。

证据：[P165.4 closure](validation/P165_4_FILECLOSURE_2026-11-12.md)、
[UART pilot](validation/OPENTITAN_PILOT_2026-11-09.md) §P2、
[I2C pilot](validation/OPENTITAN_I2C_2026-11-09.md) §P4。

### 3.12 Snapshot 的 MIG 兼容性

**新事实（P151/P156）**：新 snapshot 同时保存 `SignalGraph` 和
`ModuleInstanceGraph`（`module_graph`）。

| 能力 | live | 新 snapshot | 旧 snapshot（无 module_graph） |
|---|---|---|---|
| `drivers` / `loads` / `paths` | ✅ | ✅ | ✅ |
| `connections` / `instances` / `hierarchy` / `ports` | ✅ | ✅ | ❌ 显式 unknown/失败 |
| `verify consistency` bit/reciprocity | ✅ | ✅ | ✅ |
| `verify consistency` connection | ✅ | ✅ | ❌ unknown |
| evidence 源码原文 | ✅ | ❌ | ❌（见 §3.9） |

旧 snapshot 不会静默 fallback；`snapshot list` 的
`module_graph_present=false` 可用于预检。

证据：[P151](validation/P151_SNAPSHOT_MIG_2026-11-10.md)、
[P156](validation/P156_SNAPSHOT_MIG_METADATA_2026-11-11.md)。

### 3.13 任务语料是**自撰**的，不是用户研究

**事实**：现有 task corpus（38 个 instance，6 个任务文件）**我们自己 authored/frozen**：

- ground truth 大多由 `sv_query` CLI **反向**产生；
- 任务选择反映**我们知道怎么问**的内容；
- 唯一一次 tool 与 source 不一致时，**修正的是 task 而不是 tool**；
- 没有用户日志、issue、DV failure 的真实分布。

independent intake（P124/P125）是从 OpenTitan DV testplan/checklist 提取的 3 个任务，
ground truth 由 worker 先从 spec/source 人工确认、再 CLI 交叉验证 —— 比自撰强，但
**仍然是 task-author 与 tool 作者同一团队**。

**因此不能宣称**：

```text
用户最需要 discovery
用户不需要 fault localization
真实任务 50% 是 direct neighbors
```

**只能宣称**：

```text
我们的 benchmark 目前 50% 是 direct neighbors；
real-project 和 verify 样本不足；
discovery 只有 2 个，且模式单一。
```

**其他已知边界**（independent intake 实测）：只有 UART/I2C 两个 block；
fault localization / patch 类任务 = 0；不是外部 fault set。

证据：[任务分布](validation/TASK_DISTRIBUTION_2026-11-09.md) §3、
[intake 结果](validation/OPENTITAN_INTAKE_RESULTS_2026-11-09.md) §5。

### 3.14 covergroup elaboration 局限（pyslang builtin shadow）

**事实**：pyslang 对 covergroup body 内 `start`/`stop` 等内建名遮蔽，导致
`InvalidCoverageExpr` / `VoidAssignment` / `InvalidBinsTarget`。
sv_query **不绕过** Semantic AST 严格性，也不返回 partial coverage；
`trace covergroups` 失败时输出 `coverage_limitation` + 源码位置 +
`agent_action`，要求 agent 自己读 source。

**边界**：

- coverage 定义仍不可提取；
- 没有 bins 命中/仿真结果；
- 没有 TB-inclusive snapshot；
- 等 pyslang 修复后再打开 coverage 语义。

证据：[COVERAGE_LIMITATION_2026-11-09.md](validation/COVERAGE_LIMITATION_2026-11-09.md)。

### 3.15 FIFO/SRAM 跨边界查询断链

**事实**：FIFO 是时序存储，core **不做自动 FIFO 识别**，也不在共享图里
按名字生成 FIFO 边。需要跨 FIFO 的项目必须使用外部
`examples/project_adaptations/` adapter，显式提供
`src/dst/evidence/confidence` boundary map。

因此默认路径/verify 不会跨 FIFO，也不会把 OpenTitan 的命名约定写进 core。
详见：[PROJECT_ADAPTATION.md](dev/PROJECT_ADAPTATION.md) 与
[P138](validation/P138_PROJECT_ADAPTATION_2026-11-09.md)。

### 3.19 `drivers`/`loads` 未知信号返回 rc=0 + ok=false（P182.1b）

**事实**：`drivers` / `loads` / `trace evidence` / `trace profile` 对不存在的 target 返回：

```json
{"ok": false, "...": "...", "errors": [{"error_code": "E_SIGNAL_NOT_FOUND", ...}]}
```

但进程退出码仍是 **0**。这违反 P182.1 的候选规则 `rc≠0 ⟺ ok:false`。

**可观察后果**：agent 只看 rc 会把“信号不存在”当成功；只看 ok 又和 CLI 常规失败退出不一致。
P182.1d 只读盘点已记录 4 条同形输入：`drivers`/`loads`/`trace evidence`/`trace profile`。
P182.1d phase 1 的 7-case canary **不覆盖**此形态；P182.1f 已裁决：见 [ENVELOPE_FAILURE_CONTRACT](dev/ENVELOPE_FAILURE_CONTRACT.md)（4 条 hybrid 例外）。

### 3.18 pyslang 属性读取仍可静默降级（P183.5 / P184）

**事实（P184 Phase 0 后）**：`safe_attr` 仍返回 caller 的 default，但现在支持可选
`on_degraded` 回调（默认 None，现有调用点不变）；`scan_pyslang_attrs.py` 已成为
`run_gates.sh` 中的 gate，baseline 只登记 10 个真实 getter，50 处名字启发式不是基线。

**可观察后果（按输入形态）**：

| 输入形态 | 结果 |
|---|---|
| 非 UTF-8 identifier / pyslang getter 抛错 | `safe_attr` 返回 default → 节点/边缺失，但命令 rc=0 |
| 直接 `.name` 读取（真实 pyslang getter 10 处） | 同上；P184 只做可观察性，未改这 10 处调用点 |
| 新增 dataclass `.name` 读取 | scanner 分类为 wrapper，不进 ratchet |
| 新增无 annotation、名字不含 pyslang 词的 getter | 可能仍是 unknown/不可见；见 §3.25 |

**决策**：P184 Phase 0 已完成 inventory/ratchet + 可选 degraded 回调；调用点迁移不在 Phase 0。

### 3.17 Session seam 的未覆盖范围（P183.4 / D15）

**事实**：`Session.execute` 当前只覆盖 `version` / `capabilities`；完整 CLI 命令仍由
Typer 分发，并受进程全局态 `_QUIET` / `_ACTIVE_CONFIG` 影响。`RequestContext` 未实现。

**可观察后果**：

- 库调用 `Session` 不读全局态，但不能替代 38 条 core 命令的查询面；
- hidden `session` 成功响应丢弃 `request_id`，transport 无法关联请求；
- 库失败 `error` 是 dict，CLI 失败 `error` 是字符串（按 transport 保留分叉）。

**决策**：D15 ADR 不重写 Typer `run()`；触发条件见
[architecture/p1834_session_seam_decision_2026-11-17.md](architecture/p1834_session_seam_decision_2026-11-17.md)。

### 3.16 DTO 投影：`precision` / `width` 在 trace 与 subgraph 是两套规则（P183.3 / D9）

**事实**：`TraceNode` 有两个 `precision` 判定实现：

- CLI trace `trace_common.node_precision`：额外看 function/runtime/dynamic 标记、
  字面量 regex、位后缀；
- core subgraph `subgraph._precision`：只看 `kind == CONST` 与 `width`。

`width` 公式也不同：trace `max(0, msb - lsb + 1)`；subgraph
`max(0, abs(msb - lsb) + 1)`。

**可观察后果**（按输入形态）：

| 真实输入形态 | CLI trace（`trace fanin`） | `graph subgraph` |
|---|---|---|
| `0`（CONST，width=(0,0)） | `width=1`，`precision=bit` | `width=1`，`precision=constant` |
| `Scheduler_minimal.s0_reg[0]`（位节点，width=(1,0)） | `precision=bit` | `precision=bus` |

`trace lookup` 不输出 `precision`（`width` 也是 `[msb,lsb]`），不属于此表；真实图中不存在
`msb < lsb` 节点，trace `width=0` 分支目前无真实输入形态。

**为什么没统一**：D9 禁止改变现有 CLI/JSON 字段语义；两份投影服务不同上下文
（查询结果 vs 有界结构子图）。统一需要 schema 版本 + contract 变更 + 方豆拍板。
**现状**：字段集已审计并锁定（`sim/tests/unit/test_d9_dto_mapping_contract.py`），
值差异保留。详见 [dto_mapping_audit_2026-11-17.md](architecture/dto_mapping_audit_2026-11-17.md) §4。


| 限制 | 修复版本 |
|------|---------|
| Binary operator 分解无法检测 op | V6.5 (DriverSource→SignalSource) |
| expression/bit_slice 用纯字符串存储 | V6.5 (SignalSource 结构化) |
| DriverInfo 不含位精确信息 | V6.6 (source: SignalSource) |
| pipeline 图 5 种变体混乱 | V6.6/V6.7 (deprecated load_dot) |
| NodeKind/EdgeKind 混乱 | V6.6 (命名空间分区) |
| interface 设计构建崩溃（成员桥 `TraceNode` 漏 `width`） | iter_285 (P2.1) |
| `fanout(<bit>)` 位节点不存在时返回空集（与 fanin 总线下沉不对称） | iter_285 (P2.1) |

---

## ⚠️ 2026-08-26 case27 架构决策生效

### 接受为设计选择 (不再修)

| 项 | 原因 | 决策文档 |
|---|---|---|
| **case27 Gap 1** — `acc[i]` 显示模板 label `[i]` 而非 `[0..4]` | Semantic API 不展开 genvar 替换 | D2 |
| **case27 Gap 2** — generate-block 内 `prod[0..3]` 4 个 `*` op 节点缺失 | Semantic API 不 walk generate-block body | D2 |

### 仍待修 (核心约束: 信号图信息完整)

| 项 | 优先级 | 决策 |
|---|---|---|
| **case27 Gap 3** — module 顶层 `sum_out` ternary `?:` op 节点缺失 | ⭐⭐⭐⭐⭐ | iter_033 必做 |
| **"信号图信息完整" 定义** (A/B/C/D) | ⏳ 待用户选 | 待 Feishu 回复 |

---

## 📞 相关引用

- 决策文件: `docs/architecture/case27_signal_graph_completeness_decision.md`
- iter_032 (前置已知问题): `private iteration archive: iter_032_case27_semantic_gaps.md`
- iter_033 (待开工): `private iteration archive: iter_033_*.md` (创建中)

### 2026-11-09 新增 §3.8~3.13 的证据文档

| 限制 | 证据 |
|---|---|
| §3.8 边证据 / 旧 snapshot | [validation/EDGE_EVIDENCE_2026-11-09.md](validation/EDGE_EVIDENCE_2026-11-09.md) |
| §3.9 snapshot 无源码 | [validation/EDGE_EVIDENCE_2026-11-09.md](validation/EDGE_EVIDENCE_2026-11-09.md) §6.1 |
| §3.10 canonical path | [validation/CANONICAL_PATH_2026-11-09.md](validation/CANONICAL_PATH_2026-11-09.md) |
| §3.11 依赖闭包手工 | [validation/OPENTITAN_PILOT_2026-11-09.md](validation/OPENTITAN_PILOT_2026-11-09.md) §P2、[validation/OPENTITAN_I2C_2026-11-09.md](validation/OPENTITAN_I2C_2026-11-09.md) §P4 |
| §3.12 snapshot 无 MIG | [validation/SNAPSHOT_2026-11-07.md](validation/SNAPSHOT_2026-11-07.md) §3 |
| §3.13 语料自撰 | [validation/TASK_DISTRIBUTION_2026-11-09.md](validation/TASK_DISTRIBUTION_2026-11-09.md)、[validation/OPENTITAN_INTAKE_RESULTS_2026-11-09.md](validation/OPENTITAN_INTAKE_RESULTS_2026-11-09.md) |


### 3.20 stats 失败 JSON 仍有两种形状

- `CompilationError` → `make_error`：`error` 是字符串，含 `errors[]`；
- `FileNotFoundError` 等 → `emit_json_error`：`error` 是 `{type,message}` 对象，无 `errors[]`。

两者 `command` 字段也不同（`stats` vs `stats <path>`）。P182.3 未统一，留给 P182.4；
agent 解析失败信封时必须分支。


### 3.21 旧 benchmark skill 已移出公开仓库

旧 `.dsh` 旁路 skill 已随私有开发资产移除。公开 agent 入口以
`.agents/skills/query-protocol/SKILL.md` + generated capability table 为准。


### 3.22 PyPI wheel top-level `cli` package

Wheel 同时安装 top-level `cli` 与 `sv_query`（P165.2 入口决策）。首次公开 PyPI 发布时
存在与第三方 `cli` 包撞名/覆盖风险；当前只保证本仓库安装顺序可用，后续发布前需评估
namespace 迁移。


### 3.23 旧 snapshot 缺 module_graph 时 instances/hierarchy 显式 E_SNAPSHOT_NO_MIG

拿缺少 `module_graph` 的旧 snapshot：

```text
instances --from-snapshot old --json    -> ok=true, count=0, instances=[]
hierarchy --from-snapshot old --json    -> ok=true, root_count=0, tree=[]
connections ...                         -> ok=false, target is not an instance path
```

`instances`/`hierarchy`/`connections` 现在会显式返回 `ok=false` +
`error_code=E_SNAPSHOT_NO_MIG`（P182.6 修复），不再伪装成空结果。


### 3.24 `trace evidence --no-cache` 当前是 no-op

`trace evidence` 暴露 `--no-cache`，但没有把该参数接到 resolver/build 路径；
P182.5 评估记录、P182.6 未改行为。需要 cache 语义时应先接线并补对照测试。


### 3.25 scanner 的静态覆盖边界（P184.1）

`scan_pyslang_attrs.py` 是 AST 静态工具，以下位置不会进入当前 walker：

- 嵌套 class 的方法体、class 体赋值、装饰器表达式、默认参数值；
- 无 annotation 且 receiver 名不含 `PYSLANG_ISH` 的 pyslang 读取完全不可见。

当前树穷举 277 处与 scanner 277 处差集为 0；这是潜在覆盖缺口，不是现有树漏报。
新增这些位置的 pyslang 读取时，ratchet 可能不会红，必须靠 review。


### 3.26 P187 CVA6 案例已完成，但属于 non-blind 验证

通过临时 blobless 历史 clone 完成 2 个 CVA6 历史 fix 的 grep vs `sv_query` 对照：

- 47b72e31（canonical address check，fixes #3404）
- 378ed3bc（DTLB PPN/index，fixes #3347）

完整证据保存在 `docs/validation/p187_cva6_2026-11-19/`。限制：

- 案例按 fix diff 选取，不是盲测；不能声称自动发现率；
- 动态 Verilator/Spike oracle 未本地重跑；
- C2 总线级查询漏报，位选节点下钻后才命中；
- 不对外宣称“真实历史 bug 上普遍优于 grep”。

### 3.27 `drivers --evidence` conditional edge line (P194.5j R1)

For conditional nonblocking drivers, `drivers --evidence` can report the
condition line rather than the assignment line (picorv32 `trap`: line 1189
debug text instead of `trap <= 1` at 1488). `trace evidence <signal>` is
authoritative and now resolves the assignment line. Do not infer the driver
line from `drivers --evidence` for conditional edges.

### 3.28 SERV bit_mapping shadows (P194.5m / P194.5.17)

The four `parent_range_out_of_bounds` shadows for `serv_rf_top.rdata0[1:1]`,
`rdata1[0:1]` and synth-wrapper variants are fixed by P194.5.17: nested
bit-selects now anchor under the elaborated instance path. Active OOB RangeSelects are reported and inactive generate branches are skipped
using pyslang's semantic ``GenerateBlockSymbol.isUninstantiated``
(P194.5.19). Declared absolute ranges are handled correctly since P194.5.18. Re-run `verify consistency --checks bit`
for SERV; do not use the old workaround.

### 3.29 active OOB RangeSelect in non-driver contexts (P194.5.19 — fixed)

The walker now uses the compiled semantic AST's
``GenerateBlockSymbol.isUninstantiated`` to skip inactive generate branches
(``VisitAction.Skip``), so active OOB RangeSelects are reported without
width/text heuristics. This limitation is closed.

### 3.30 0.3.9 architecture review — known P1s (W039-01/02/03)

- W039-01/04 (CLOCK on `drivers --depth 1` / snapshot evidence) are **fixed**
  by P199.1.
- W039-02 (condition text as `is_verified`) is **fixed** by P199.2:
  `verification_basis` is assignment|condition|declaration and verification
  requires an authoritative LHS assignment (or class declaration).
- W039-03 (`32'dx`/`1'bx` false reciprocity) is **fixed** by P199.3:
  literals are classified by semantic `NodeKind.CONST`; picorv32 full
  reciprocity is 36 violations -> 0 with the checked set unchanged.

Accepted P2: `always @*` one-line LHS (P199.9, now semantic for non-reset
always), snapshot connection alias authority (P199.11), and else-only /
compound-condition / >5-prefix one-line forms (P199.19).

### 3.31 evidence event-control recognition is text-layer, not semantic assignment authority

P199.17 binds non-reset procedural assignments to a semantic
`AssignmentExpression` (resolver-side `semantic_assignment`,
`assignment_line`, `assignment_authority`), so `always @* q = d` no longer
depends on the `line_is_lhs` `@*` regex. The corrected line is accepted only if
it is a real LHS assignment. Reset branches deliberately fall back to the
existing functional-line heuristic; continuous assigns, class/constraint
declarations, macro-expanded lines, and snapshot evidence keep text or
declaration authority. These remaining scopes are tracked under P199.17
follow-ups, not claimed as fully semantic.

### 3.32 Reset semantics after P199.21–P199.24

- Async reset identity requires an event-control signal plus a same-signal guard
  with matching polarity. Sync reset, unguarded async events, OR guards, and
  left-literal comparisons produce no RESET edge / no `is_reset` flag (unknown).
- `is_reset` comes only from semantic RESET edges; signal names are not used.
- Evidence prefers non-literal functional assignments; a non-literal reset-branch
  RHS can still be selected for display. This is line selection, not verification
  authority.
- `trace profile` may therefore report `resets=[]` on projects whose reset idiom
  is not recognized. Do not infer reset from the empty list.
- Cache graph semantics is 44. Old sem<=43 cache entries are invalid; old snapshot
  files may retain historical `is_reset` flags.
- Source_assignment reset-name helpers, profile name-based active_low fallback,
and FSM reset-condition detection were removed in P199.28. FSM `reset_state`
falls back to deterministic minimum state; profile `active_low` is derived only
from the edge condition (`!sig` or literal 0/1) and is null otherwise.

### 3.33 CDC conclusion surfaces removed

P199.26 removes the exp `audit` CDC section, `ClockDomainTracer`,
`trace_clock_domain`, `check_cdc_violations`, and the dead CDC formatter. CDC was
based on signal-name synchronizer hints and cannot support a verification claim.
`TraceEdge.clock_domain` remains as metadata for profile/dataflow; it is not a
CDC conclusion. A future CDC feature needs semantic synchronizer detection,
confidence contract, tests, and independent review. Historical fixture/corpus names
(`sim/test_cdc.sv`, `cdc_bypass_first_stage`) remain as dataflow test labels only.

## P201.3 residual

- Gated clock outputs (`gclk = clk & en`) used by a clocked block are marked
  `is_clock`; the upstream gate inputs are not automatically tagged because the
  graph has no semantic distinction between the clock and enable operands.
- P201.3 fixed nested generate-local struct paths (`OUTER.INNER`, no doubled
  `OUTER`), snapshot root `children`, and cross-file `define` guards for
  `--no-preprocess`.

### P202.5 zero drives are not proof

`drivers` returns only modeled data-side (DRIVER/CONNECTION) evidence. A
`count:0` result is not a proof that the net is undriven: CLOCK/RESET are
intentionally excluded, and unmodeled interface/package constructs may not
produce edges. Cross-check `graph edges` / `connections`, then report
`unknown` rather than `undriven` if the graph has no evidence. The P202.1 fix
covers the common instance-output connection case; this discipline remains for
other unmodeled cases.

### P202.1/P202.6 instance array named like its generate block

Fixed in P202.6: instance-array elements no longer append their name twice, and
the generate block resolves the containing module for parent nets. Graph
semantics 44.

### P202.4/P202.5 function-like macros across compilation units

Function-like macro definitions are now shared across per-file trees by
prefixing missing definitions and resetting reported line numbers with a
`` `line `` directive. The Ibex `ASSERT_KNOWN` / `ASSERT` unknown-macro errors
are fixed for the repro filelist. Macro bodies still depend on pyslang; exotic
preprocessor constructs or incomplete filelists can still produce unrelated
elaboration errors.

### P202.6 2D instance arrays

Multi-dimensional instance arrays (e.g. `leaf arr[2][2]`) are not supported;
currently this can surface as an `E_INTERNAL` `InstanceArraySymbol` error rather
than a structured `E_UNSUPPORTED_ARRAY` result. 1D instance arrays are covered
by P202.6.

### 3.31 P223 practical-use audit — fixed / deferred residuals

**Fixed (P223)**: B02 top-instance `params`/`scope.parameters` in live mode;
B09 controlflow relative names; B10 request echo (`file:null`, `filelist`);
B11 `verify consistency` failure `error_code`; B12/B12x shared checks
parser+summary (CLI==session, canonical order, empty→`verified:false`);
B13 missing session args → `E_INVALID_REQUEST`; B14 claim required-field schema
→ `E_INVALID_REQUEST`; B15 one `E_SNAPSHOT_NOT_FOUND` (`retryable:false`) across
CLI snapshot commands/`--from-snapshot`/`GraphSession`/serve; B16 snapshot save
PATH/`--filelist` truthfulness (`ignored_path`); B17 quiet JSON serve
(`--verbose` escape); B18 snapshot `top_modules` metadata (legacy `null/null`);
B19 ambiguity inside the closed two-code allowlist; Q04 `driver_count` counts
**distinct exact drivers excluding the target/self node** (self-loop keeps the
driver list but counts 1, so `driver_count != len(drivers)` is documented);
B22 orphan-parent ref; B23 projection unknown carries truncation budget;
P221-Q04/vocab/C07/C08.

**P223 deferred to P224 — fixed by P224 below (this block is historical)**:
- B01 dynamic-read `req_i[ptr]` classification/completeness (still explicit
  unknown `unknown_layout`, never false exact);
- B03 bit-ternary branch conditions; B04 concat slice+bit granularity
  (`driver_count` stays `len(distinct)` until then); B05 constant-false ternary;
  B06 shift-fill constant; B21 scalar-bit `a0 & 1'b0` — one shared
  constant-folding/projection authority in P224;
- B08 iterative deep fanin (~500 stages raises explicit error, never
  `ok=true`+empty);
- B02 snapshot `params <top>`/`scope.parameters` (no symbol bodies after
  hydration; live mode fixed).

**B07 (no-action)**: `paths --all/--canonical` default depth truncation is
labelled (`truncated` + `truncation_reason=max_depth_reached`) and
`--max-depth` recovers; long-chain visibility gate pins it.

### 3.30 P220 O-1 bounded residual (recorded)

The P218 O-1 `parent_range_out_of_bounds` residual is pinned by
`sim/tests/regression/test_p218_invariants.py` as an exact multiset:
`golden_dataflow_39_cordic_pipeline` = 24 nodes, `golden_dataflow_41_...` = 4.
The P218 design estimate said 20+4; the measured base count is 24+4 (nested
`iteration[1..3]` nodes). Any new/removed violation fails the test.

## P224 deferred semantic residuals (2026-12-26)

**Fixed (P224)**: B01 chain-mismatch dynamic-index child now classifies as
explicit `dynamic_index` unknown (generic marker-only `mem`/`mem[i]` rows stay
neutral, no `query_unknown` row); B03 bit/scalar-whole ternary conditions and
conflict use the shared per-bit driver facts and composed condition paths; B04
concat slice+bit granularity canonicalizes to coarse concat segments
(`driver_count == len(distinct canonical drivers)` for concat rows); B05
constant condition conjunction folding (only provably 0/1 literals fold; x/z
conservative); B06 in-result-width shift fill is constant `1'b0` (signed
arithmetic right sign preserved; out-of-result-width stays `[]`); B08 iterative
driver/loads traversal handles 500/1000-stage chains; B21 scalar 1-bit target
projects IR at bit 0; B02-snapshot fresh snapshots persist additive
`instance_parameters` (rows + `module_type`), authoritative `params`/`scope`
match live, legacy snapshots stay explicit limitation/`parameters_authoritative=false`
and malformed metadata is an explicit invalid snapshot.

**Retained explicit boundaries (P224)**: dynamic-index condition-consumer
modelling is not inferred (data-edge explicit unknown only); legacy snapshots
without `instance_parameters` lack parameter metadata; `is_dynamic_index`
numeric-base-literal rule-15 audit item remains open/out-of-scope; B07
no-action unchanged.
