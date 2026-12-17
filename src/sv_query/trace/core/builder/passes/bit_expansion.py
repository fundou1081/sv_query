from __future__ import annotations

import logging
import re

from ...._safe import safe_attr, safe_str
from ...graph.bit_metadata import apply_element_bit_metadata
from ...graph.conditional_branch import is_conditional_branch
from ...graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from ...graph.typed_parent import has_typed_parent_marker
from ...semantic.driver_contract import get_resolved_driver
from ...semantic.layout_resolver import (
    declared_port_ids,
    has_authoritative_layout,
    signal_packed_dims,
)
from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


def expand_slice_bit_nodes(ctx: GraphBuildContext) -> None:
    """[iter_291 / PLAN P5.4 F3] 把切片赋值展开成**逐位节点 + 位对位 DRIVER**。

    背景：`assign y[7:4] = a;` 只在图里产生 slice 节点 `y[7:4]` 和一条
    `a → y[7:4]` 的总线 DRIVER，查询 `y[5]` 只能回答 `a`（粗粒度）。
    本 pass 对**显式切片**建逐位节点，让查询能回答 `a[1]`：

      低位对齐（SV 声明序，与 iter_143 一致）:
        LHS 切片 X[hi:lo] (hi>lo)      bit k ← 源 bus/slice 的 bit k
        RHS 切片 S[hi:lo] (hi>lo)      bus[k] ← S[lo+k]

    约束（避免造假节点 / 爆炸）：
      - 只处理**显式切片节点**（id 带 `[hi:lo]`、hi>lo、宽度 = 源宽）
      - 无符号常量源逐位展开；有符号常量/未知宽度 placeholder 保守回退
      - 窄无符号源高位补 1'b0；有符号窄源暂不扩高位（方向未定）
      - 逐位节点**不加 BIT_SELECT 聚合边**（iter_143 的教训：避免父总线提升
        把兄弟位的驱动带回来）
      - 新节点总量上限 20000；超限显式 warning 并停止（不静默截断）
    """
    from ...graph.models import NodeKind, TraceEdge

    MAX_NEW_NODES = 20000
    import re as _re

    SLICE_RE = _re.compile(r"^(?P<base>.+?)\[(?P<hi>\d+):(?P<lo>\d+)\]$")
    new_nodes = 0

    def _slice_range(node_id: str):
        m = SLICE_RE.match(node_id)
        if not m:
            return None
        hi, lo = int(m.group("hi")), int(m.group("lo"))
        return m.group("base"), hi, lo

    def _ensure_bit(base: str, bit: int):
        nonlocal new_nodes
        bit_id = f"{base}[{bit}]"
        if bit_id in ctx.graph._node_data:
            return bit_id
        base_node = ctx.graph.get_node(base)
        if base_node is None:
            return None
        if new_nodes >= MAX_NEW_NODES:
            logger.warning(
                "_expand_slice_bit_nodes: 新增位节点达到上限 %d，停止展开（图可能不完整）",
                MAX_NEW_NODES,
            )
            return None
        ctx.graph.add_trace_node(TraceNode(
            id=bit_id,
            name=f"{base.rsplit('.', 1)[-1]}[{bit}]",
            module=getattr(base_node, "module", ""),
            kind=NodeKind.SIGNAL,
            width=(0, 0),
            parent=base,
            parent_bit_start=bit,
            parent_bit_end=bit,
            bit_range=f"[{bit}]",
            # [iter_304 / PLAN P13.3] 位节点继承声明 signedness（供输出/扩展判断）
            is_signed=getattr(base_node, "is_signed", None),
        ))
        new_nodes += 1
        return bit_id

    def _width_of(node) -> int | None:
        w = getattr(node, "width", None)
        if isinstance(w, (tuple, list)) and len(w) >= 2:
            try:
                return abs(int(w[0]) - int(w[1])) + 1
            except (TypeError, ValueError):
                return None
        return None

    def _slice_bit(msb: int, lsb: int, k: int) -> int:
        return lsb + k if msb > lsb else lsb - k

    def _bus_bit(node, k: int) -> int:
        w = getattr(node, "width", None)
        if isinstance(w, (tuple, list)) and len(w) >= 2:
            return int(w[1]) + k if int(w[0]) > int(w[1]) else int(w[1]) - k
        return k

    def _add_driver(src_bit: str, dst_bit: str, *, edge=None) -> None:
        if src_bit is None or dst_bit is None:
            return
        existing = ctx.graph._edge_data.get((src_bit, dst_bit), [])
        # P215.3.2f expansion-level dedupe: if the typed producer already
        # materialized this exact (src_bit,dst_bit) for the same (src,dst)
        # expansion group, the legacy producer must not add a second edge.
        # Group-level (not full assignment identity) so a mixed applicable/
        # non-applicable group still yields exactly one producer per identity
        # (F-MIXED-GROUP); conditional branches are already materialized by the
        # typed stage, which is branch-aware.
        if edge is not None and any(
            e.kind == EdgeKind.DRIVER
            and (
                ((e.extra or {}).get("typed_parent") == getattr(edge, "src", None)
                 and (e.extra or {}).get("typed_parent_dst") == getattr(edge, "dst", None))
                or ((e.extra or {}).get("typed_applicability_parent") == getattr(edge, "src", None)
                    and (e.extra or {}).get("typed_applicability_parent_dst") == getattr(edge, "dst", None))
            )
            for e in existing
        ):
            return
        same_identity = [e for e in existing
                         if e.kind == EdgeKind.DRIVER
                         and not has_typed_parent_marker(e)]
        conditional = is_conditional_branch(edge)
        if same_identity:
            if not conditional:
                return
            # Conditional branches can share a source literal but differ by
            # condition.  Keep each branch edge, skip only an identical one.
            if any(
                is_conditional_branch(e)
                and e.assign_type == (getattr(edge, "assign_type", "continuous") or "continuous")
                and e.condition == (getattr(edge, "condition", "") or "")
                and e.condition_chain == list(getattr(edge, "condition_chain", ()) or ())
                for e in same_identity
            ):
                return
        extra = {"conditional_branch": True} if conditional else {}
        ctx.graph.add_trace_edge(TraceEdge(
            src=src_bit, dst=dst_bit, kind=EdgeKind.DRIVER,
            assign_type=getattr(edge, "assign_type", "continuous") or "continuous",
            condition=getattr(edge, "condition", "") or "",
            condition_chain=list(getattr(edge, "condition_chain", ()) or ()),
            source_location=getattr(edge, "source_location", None),
            extra=extra))

    for (src, dst), edges in list(ctx.graph._edge_data.items()):
        if not any(e.kind == EdgeKind.DRIVER for e in edges):
            continue
        src_node = ctx.graph.get_node(src)
        dst_node = ctx.graph.get_node(dst)
        if src_node is None or dst_node is None:
            continue

        # [iter_352 / PLAN P51.2] 只有“直接拷贝”边才做位展开。
        # expression 是整条 RHS 表达式；例如 full = (... && wr_ptr_reg[4:0] ...)
        # 的 leaf edge expression 仍是长表达式，不能把 wr_ptr_reg[4:0]
        # 当成 full 的 5 位 RHS 展开（否则会造 full[0..4] 假位节点）。
        def _direct_expr(e, src=src) -> bool:
            expr = (getattr(e, "expression", "") or "").strip()
            if not expr:
                return True
            short = src.rsplit(".", 1)[-1]
            return expr in (src, short)

        def _unary_slice_expr(e, src=src) -> bool:
            # Exactly `~<src-slice>` / `!<src-slice>` is a bitwise copy of
            # dependencies.  Comparisons/reductions are not.
            if ":" not in src:
                return False
            expr = (getattr(e, "expression", "") or "").strip()
            if not expr or expr[0] != "~":
                return False  # `!` is logical, not bitwise copy
            operand = expr[1:].strip()
            return operand in (src, src.rsplit(".", 1)[-1])

        if not any(_direct_expr(e) or _unary_slice_expr(e)
                   for e in edges if e.kind == EdgeKind.DRIVER):
            continue

        driver_edge = next(
            (e for e in edges if e.kind == EdgeKind.DRIVER), None)
        dst_slice = _slice_range(dst)
        src_slice = _slice_range(src)

        def _const_literal(token: str):
            tok = (token or "").strip().replace("_", "")
            m = re.match(
                r"^(-?)(\d+)'([sS]?)([bodhBODH])([0-9a-fA-F]+)$", tok)
            if not m:
                return None
            width = int(m.group(2))
            signed = bool(m.group(3)) or m.group(1) == "-"
            base = {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(4).lower()]
            try:
                value = int(m.group(5), base)
            except ValueError:
                return None
            if m.group(1) == "-":
                value = (-value) & ((1 << max(width, 1)) - 1)
            return value, width, signed

        def _const_bit(value: int, width: int, bit: int) -> str:
            if bit < 0 or bit >= width:
                return "1'b0"
            return f"1'b{(value >> bit) & 1}"

        # --- LHS 切片: X[hi:lo] = source ---
        if dst_slice is not None:
            base, hi, lo = dst_slice
            width = abs(hi - lo) + 1
            if src_slice is not None:
                sbase, shi, slo = src_slice
                if (abs(shi - slo) + 1) != width:
                    continue
                for k in range(width):
                    _add_driver(_ensure_bit(sbase, _slice_bit(shi, slo, k)),
                                _ensure_bit(base, _slice_bit(hi, lo, k)),
                                edge=driver_edge)
            elif src_node.kind.name == "CONST":
                edge_expr = next(
                    (getattr(e, "expression", "") for e in edges
                     if e.kind == EdgeKind.DRIVER and getattr(e, "expression", "")),
                    "")
                parsed = _const_literal(edge_expr or src)
                # Signed constants need full SV sign-extension semantics;
                # do not fabricate zero bits for them.  Unsigned constants
                # map exactly.
                if parsed is not None and not parsed[2]:
                    value, cwidth, _signed = parsed
                    for k in range(width):
                        _add_driver(
                            _const_bit(value, cwidth, k),
                            _ensure_bit(base, _slice_bit(hi, lo, k)),
                            edge=driver_edge)
                continue
            elif src_node.kind.name in ("OP_TERNARY", "OP_CASE"):
                continue  # 运算节点：值位映射不在本版
            else:
                if (src_node.extra or {}).get("placeholder"):
                    # Unary/unsized literal placeholders have no trustworthy
                    # width/sign; keep the coarse edge instead of fabricating.
                    continue
                src_w = _width_of(src_node)
                signed_src = bool(getattr(src_node, "is_signed", False))
                limit = min(width, src_w) if src_w else width
                for k in range(limit):
                    _add_driver(_ensure_bit(src, _bus_bit(src_node, k)),
                                _ensure_bit(base, _slice_bit(hi, lo, k)),
                                edge=driver_edge)
                if width > limit and not signed_src:
                    # Unsigned zero-extension is exact.  Signed extension is
                    # deferred until ascending declaration orientation is
                    # authoritative at this stage.
                    for k in range(limit, width):
                        _add_driver(
                            "1'b0",
                            _ensure_bit(base, _slice_bit(hi, lo, k)),
                            edge=driver_edge)
            continue

        # --- RHS 切片: bus = S[hi:lo] ---
        if src_slice is not None and "[" not in dst:
            sbase, shi, slo = src_slice
            width = abs(shi - slo) + 1
            dst_width = dst_node.width if isinstance(dst_node.width, tuple) else None
            if dst_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                continue
            dst_w = None
            if dst_width is not None and dst_width[0] != dst_width[1]:
                dst_w = abs(int(dst_width[0]) - int(dst_width[1])) + 1
            limit = min(width, dst_w) if dst_w is not None else width
            for k in range(limit):
                _add_driver(_ensure_bit(sbase, _slice_bit(shi, slo, k)),
                            _ensure_bit(dst, _bus_bit(dst_node, k)),
                            edge=driver_edge)

    logger.debug("_expand_slice_bit_nodes: 新增 %d 个位节点", new_nodes)




def _instance_module_for_node(ctx: GraphBuildContext, node_id: str):
    """Resolve a graph node id to its instance module and relative path."""
    best_path = ""
    best_module = None
    best_relative = ""
    for path, module in ctx.instance_paths or []:
        path = str(path)
        if node_id == path:
            relative = ""
        else:
            prefix = path + "."
            if node_id[:len(prefix)] != prefix:
                continue
            relative = node_id[len(prefix):]
        if len(path) >= len(best_path):
            best_path, best_module, best_relative = path, module, relative
    return best_module, best_relative


def _whole_multidim_packed_endpoint(ctx: GraphBuildContext, node_id: str) -> bool:
    """Same whole-multidim decision as resolved drivers, using the shared map."""
    if not node_id or ctx is None or ctx.adapter is None or not ctx.instance_paths:
        return False
    module, relative = _instance_module_for_node(ctx, node_id)
    if module is None or not relative:
        return False
    dims = signal_packed_dims(ctx.adapter, module, relative)
    return bool(dims and dims > 1)

def _whole_multidim_packed_driver(edge) -> bool:
    """True when a driver carries a whole multidim packed ref (P215.3.2e pending)."""
    driver = get_resolved_driver(edge)
    if driver is None:
        return False
    refs = (*((driver.dst_ref,) if driver.dst_ref is not None else ()), *driver.refs)
    return any(getattr(ref, "packed_dims", 1) > 1
               and getattr(ref, "select", None) is None for ref in refs)

def expand_bus_conn_bit_bridges(ctx: GraphBuildContext):
    """[iter_137 A2 位对位] 同宽同构 bus↔bus CONNECTION 的位级桥边.

    iter_126 A2 后: 子模块输出总线直连顶层位时 fanin(top.y[3]) 停在总线
    粒度 (top.u_sub.y) — bus CONNECTION (u_sub.y→top.y) 无位级桥, 顶层位
    top.y[3] 只有 BIT_SELECT 出边, 无 incoming 驱动链到 sub 内部位逻辑
    (u_sub.y[3] 由 driver 层按 RTL 位选建的位节点及其 DRIVER 存在, 但
    查询跨不过 bus 边界)。

    修: 对 bus↔bus CONNECTION 边 (两端无 [N]、宽度相等), 若**两侧位节点
    都存在** (driver/_create_hierarchical_bit_nodes 按 RTL 真实位选建的),
    补位级 CONNECTION 边 (u_sub.y[i]→top.y[i]; 输入侧 top.a[i]→
    u_sub.a[i] 同规则)。位节点不存在 (纯 bus 直通, BUSFIX 型) 不建 —
    保持 iter_126 总线粒度契约, 不造假节点 (AGENTS.md §2)。
    切片连接 (.y(y[7:4]) 偏移位映射) 不在本版 — audit 后续项。
    """
    added = 0
    for src, dst in list(ctx.graph.edges()):
        if "[" in src or "[" in dst:
            continue  # 已位/切片粒度
        snode = ctx.graph.get_node(src)
        dnode = ctx.graph.get_node(dst)
        if snode is None or dnode is None:
            continue
        if snode.width is None or dnode.width is None:
            continue
        if any((n.extra or {}).get("is_array")
               or (n.extra or {}).get("array_count") for n in (snode, dnode)):
            continue  # unpacked array element identity is P215.3.2e
        if snode.width != dnode.width:
            continue  # 非同宽 → 位映射不可同构推断, 跳过 (防错桥)
        # width=(msb,lsb) 方向不定 → min/max 枚举
        lo, hi = min(snode.width), max(snode.width)
        if hi <= lo:
            continue  # 1 位 bus (单 bit) 无需桥
        edges = ctx.graph.get_edges(src, dst)
        if not any(e.kind == EdgeKind.CONNECTION for e in edges):
            continue
        for i in range(lo, hi + 1):
            src_i = f"{src}[{i}]"
            dst_i = f"{dst}[{i}]"
            if (src_i not in ctx.graph.nodes()
                    or dst_i not in ctx.graph.nodes()):
                continue  # 任一侧无位节点 → 不建 (不造假节点)
            if ctx.graph.get_edge(src_i, dst_i) is not None:
                continue  # 已有
            conn_e = next((e for e in edges
                           if e.kind == EdgeKind.CONNECTION), None)
            ctx.graph.add_trace_edge(TraceEdge(
                src=src_i, dst=dst_i, kind=EdgeKind.CONNECTION,
                assign_type=getattr(conn_e, "assign_type", "connection"),
            ))
            added += 1

    # [iter_143 A2 切片偏移桥] 一端 bus 一端切片 (.y(y[7:4]) / [k]) 的
    # CONNECTION: 切片连接隐含每 bit 真实驱动 — bus 侧位节点存在时,
    # 按声明序低位对齐建 bus[blo+off] ↔ slice[slo+off] 位桥 (偏移映射);
    # 切片侧单 bit 节点缺失则创建 (真实位: 由切片连接驱动, 非造假 —
    # iter_137 '不造假节点' 指 bus 直通无真实位逻辑, 与此不同)。
    # 位宽不匹配 (leaf 1 位接 2 位切片等, iter_136 场景) → skip。
    import re as _re
    for src, dst in list(ctx.graph.edges()):
        s_br = "[" in src
        d_br = "[" in dst
        if s_br == d_br:
            continue  # bus↔bus (上段) 或 bit↔bit
        bus, sl_id = (dst, src) if s_br else (src, dst)
        bnode = ctx.graph.get_node(bus)
        if bnode is None or bnode.width is None:
            continue
        blo, bhi = min(bnode.width), max(bnode.width)
        _m = _re.match(r"^(.*)\[(\d+):(\d+)\]$", sl_id)
        if _m:
            base, slo, shi = (_m.group(1), int(_m.group(2)),
                              int(_m.group(3)))
            slo, shi = min(slo, shi), max(slo, shi)
        else:
            _m2 = _re.match(r"^(.*)\[(\d+)\]$", sl_id)
            if not _m2:
                continue
            base = _m2.group(1)
            slo = shi = int(_m2.group(2))
        if (bhi - blo) != (shi - slo):
            continue  # 宽度不匹配 → 不能序对齐 (防错桥)
        edges = ctx.graph.get_edges(src, dst)
        conn_e = next((e for e in edges
                       if e.kind == EdgeKind.CONNECTION), None)
        if conn_e is None:
            continue
        for off in range(0, bhi - blo + 1):
            bus_i = f"{bus}[{blo + off}]"
            if bus_i not in ctx.graph.nodes():
                continue  # bus 侧无位节点 → 不造 (bus 直通保持粒度)
            sl_i = f"{base}[{slo + off}]"
            if sl_i not in ctx.graph.nodes():
                if base not in ctx.graph.nodes():
                    continue
                # 只建位节点作查询落点, **不建 BIT_SELECT → base 聚合边**:
                # 聚合边会让 bus 提升查询 (悬空位 top.y[3] → bus top.y →
                # BIT_SELECT 子递归) 收到这些位驱动 → 污染 (iter_143 实测
                # top.y[3] 悬空位 fanin 串入 a[0..3])。位查询本身经桥可达,
                # 无需聚合边。
                ctx.graph.add_trace_node(TraceNode(
                    id=sl_i,
                    name=sl_i.rsplit(".", 1)[-1],
                    module=(base.rsplit(".", 1)[0]
                            if "." in base
                            else (ctx.target_module or "")),
                    kind=NodeKind.SIGNAL,
                    width=None,
                ))
            # 桥方向 = 原 CONNECTION 方向 (切片 src → bus dst, 反之亦然)
            e_src, e_dst = ((sl_i, bus_i) if s_br else (bus_i, sl_i))
            if ctx.graph.get_edge(e_src, e_dst) is None:
                ctx.graph.add_trace_edge(TraceEdge(
                    src=e_src, dst=e_dst, kind=EdgeKind.CONNECTION,
                    assign_type=getattr(conn_e, "assign_type", "connection"),
                ))
                added += 1
    if added:
        logger.debug(f"_expand_bus_conn_bit_bridges: added {added} bit edges")


def create_hierarchical_bit_nodes(ctx: GraphBuildContext):
    """方案C: 为位选择节点创建父子关系
    - 识别 data[3] / data[3:0] 形式的节点
    - 创建/找到父节点 data
    - 设置 child.parent = data
    - 创建聚合边 child → data (BIT_SELECT)
    - 重命名边: 所有引用 child 的边保持不变

    [ARCHITECTURE_TODOLIST #2 G3 Option 3 (通用方案 a) 2026-08-28 07:23]
    集成 pyslang native API (`_common.iter_bit_selects` + BitSelectHit).
    - helper 返回 BitSelectHit (full_id + base_chain + msb/lsb via pyslang eval)
    - 走 base_chain 创建多条 BIT_SELECT 边 (处理 struct.field.[] 嵌套场景):
      * chain=['top.data', 'top.data[3:0]'] -> 1 边 (top.data[3:0] -> top.data)
      * chain=['top.pkt', 'top.pkt.addr', 'top.pkt.addr[3:0]'] -> 2 边:
        (top.pkt.addr -> top.pkt) + (top.pkt.addr[3:0] -> top.pkt.addr)
    - 设 RangeSelect 4 属性 (bit_range / parent_bit_start / parent_bit_end / width)
    - ElementSelect 只创 BIT_SELECT 边, 不设 4 属性 (跟路径 A 一致)
    """
    from ...extractors._common import iter_bit_selects

    # [G3 Option 3 2026-08-28] target_module 为空时 (trace_signal 内部 build_graph 无 target),
    # 用首个 top instance 的实际名字当前缀, 跟 DriverExtractor 的 top.out[0] 前缀一致.
    # 否则产生 bare 'out[0]' duplicate 节点族, 破坏 driver trace 聚合 (for-loop 回归).
    instance_path = ''
    pyslang_root = None
    adapter_root = getattr(ctx.adapter, '_root', None)
    if adapter_root is not None:
        if hasattr(adapter_root, 'get_root'):
            pyslang_root = adapter_root.get_root()
        elif hasattr(adapter_root, 'topInstances'):
            pyslang_root = adapter_root

    if pyslang_root is None:
        # [2026-08-28 纪律修正] 原为 `return` (静默跳过全部位选处理)。
        # SemanticAdapter.__init__ 恒设 ctx.root, 故 None 只可能是调用方传错
        # adapter 类型 —— 静默 return 会让整张图的 BIT_SELECT 边凭空消失,
        # 且与"该设计本来就没有位选"无法区分。依 AGENTS.md 纪律 #2 改为显式报错。
        raise ValueError(
            f"GraphBuilder._create_hierarchical_bit_nodes: 无法从 adapter "
            f"({type(ctx.adapter).__name__}) 取得 pyslang root。"
            "位选处理需要 semantic root; 静默跳过会导致 BIT_SELECT 边全部缺失。"
        )

    if ctx.target_module:
        instance_path = ctx.target_module
    else:
        # 无 target: 用第一个 top instance 名当前缀 (匹配 DriverExtractor 行为)
        toplevel = pyslang_root.topInstances
        if len(toplevel) > 0:
            # [iter_184 加, iter_185 定性] safe_attr 兜住 name getter 异常 —
            # 真因 (SourceManager 生命周期, iter_185) 已修, 此处保留为廉价防御。
            tname = safe_str(safe_attr(toplevel[0], "name", ""))
            instance_path = tname if tname else ''

    # [G3 Option 3] Step 2: 遍历所有 top instance 拿 BitSelectHit
    # [iter_352 / PLAN P51.2] 每个 top 用自己的 hierarchicalPath/name；
    # 共用第一个 top 的 instance_path 会把 axi_crossbar 的位选错挂到
    # axi_adapter 命名空间，制造跨模块 parent 越界。
    top = pyslang_root.topInstances
    for i in range(len(top)):
        mod = top[i]
        instance_path = (safe_str(safe_attr(mod, "hierarchicalPath", ""))
                         or safe_str(safe_attr(mod, "name", "")) or "")

        for hit in iter_bit_selects(mod, instance_path=instance_path):
            # [G3 Option 3 2026-08-28] 符号下标 (e.g. for-loop 里 q[i] / generate out[i]):
            # index=None (变量 i 非字面量), 但仍要走 base_chain 创 BIT_SELECT 边 + 设 parent
            # (pre-G3 regex helper 无条件为 graph 已有节点反推 parent, 保持对齐).
            if hit.select_kind == 'RangeSelect' and (hit.msb is None or hit.lsb is None):
                # 参数位选边界不 evaluate (节点 ID 用 raw text), 仍走 BIT_SELECT 边
                pass

            # base_chain 最后一位是 immediate parent 含 sel 后缀
            # 前面是 ancestor chain
            # 走链上每个相邻对创 BIT_SELECT 边
            chain = hit.base_chain
            if len(chain) < 2:
                # 只有 immediate 没 ancestor (e.g. simple RangeSelect 都在 chain[0])
                continue

            # 创各 chain entry 对应的 TraceNode (如果不存在)
            # 从 ancestor 到 immediate 逐一创节点 + 创 BIT_SELECT 边
            for j in range(1, len(chain)):
                parent_id = chain[j - 1]
                child_id = chain[j]

                # [G3 Option 3 2026-08-28] 符号下标 (e.g. for-loop q[i], i 是变量):
                # _extract_base_chain 把 sel 转成 [?] placeholder 但 graph 实际节点是 q[i] (raw text).
                # 用 hit.full_id (保留原始 [i]) 覆盖末位 child_id, 才能匹配 DriverExtractor 建的节点.
                # [FIX iter_071 2026-08-29] 只在 chain 末位含 '?' placeholder 时覆盖 —
                # 多级 ElementSelect (data_o[i][j]) 的 chain 末位已完整 ('top.data_o[2][1]'),
                # 无条件下用 full_id 首个 '[' 起的整个 select 文本追加, 会错拼成
                # data_o[0][0][0] (多一个维度), 导致 data_o[i][j] → data_o[i] 聚合边缺失
                # (test_sub_bytes_genvar_iteration 失败根因).
                if j == len(chain) - 1 and hit.full_id and '?' in child_id:
                    # full_id 是 'q[i]' (无 instance_path 前缀), child_id 是 'top.q[?]' (有前缀)
                    # 用 full_id 的 select 文本替换 chain 末位的 placeholder
                    bracket = hit.full_id.find('[')
                    if bracket > 0:
                        sel_text = hit.full_id[bracket:]  # '[i]' or '[3:0]'
                        base_no_sel = child_id.rsplit('[', 1)[0] if '[' in child_id else child_id
                        child_id = f"{base_no_sel}{sel_text}"

                # 确保 parent 节点存在.  A declared port parent must already
                # exist from the authority/connection producer; never synthesize
                # a non-port shadow from a select hint (P215.3.3d P2-4).
                if parent_id not in ctx.graph.nodes():
                    if parent_id in declared_port_ids(ctx.adapter):
                        logger.warning(
                            "declared port parent %s absent; skipping bit-select "
                            "parent synthesis (port census failure)", parent_id)
                        continue
                    parent_node = TraceNode(
                        id=parent_id,
                        name=parent_id.rsplit('.', 1)[-1],
                        module=instance_path or '',
                        kind=NodeKind.SIGNAL,
                        width=None,
                        file='',
                        line=0,
                    )
                    ctx.graph.add_trace_node(parent_node)

                # [P194.5.17] The elaborated select proves the parent is at
                # least this wide; driver width extraction can miss
                # parameterized generate widths (SERV cnt_lsb[2:0]).
                if (j == len(chain) - 1 and hit.msb is not None
                        and hit.lsb is not None):
                    parent_node = ctx.graph.get_node(parent_id)
                    # P215.3.3d: a select never widens a port parent; the port
                    # declaration authority owns its layout (P-BITSEL-PARENT).
                    # P215.3.2e: an apply_ref_layout-tagged parent is a no-op.
                    if (parent_node is not None
                            and not getattr(parent_node, "is_port", False)
                            and not has_authoritative_layout(parent_node)
                            and parent_node.width):
                        want = max(hit.msb, hit.lsb)
                        have = abs(int(parent_node.width[0])
                                   - int(parent_node.width[1])) + 1
                        if want + 1 > have:
                            parent_node.width = (want, 0)

                # 确保 child 节点存在
                child_node = ctx.graph.get_node(child_id)
                if child_node is None:
                    child_node = TraceNode(
                        id=child_id,
                        name=child_id.rsplit('.', 1)[-1],
                        module=instance_path or '',
                        kind=NodeKind.SIGNAL,
                        width=None,
                        file='',
                        line=hit.line,
                    )
                    ctx.graph.add_trace_node(child_node)

                # 设 child.parent
                if not child_node.parent:
                    child_node.parent = parent_id

                # ElementSelect result type is authoritative: a packed
                # bit select / scalar unpacked element is exactly one bit. Legacy
                # extractor fallback (1,0) means two bits; only overwrite when the
                # semantic result width is 1. Arrays-of-vectors stay at element
                # width; multi-dimensional packed selects keep their real width.
                # P215.3.2e: explicit unknown is read-only for width just like
                # semantic; structural ElementSelect metadata (parent / bit
                # position) is still applied below.
                semantic_layout = has_authoritative_layout(child_node)
                if (j == len(chain) - 1 and hit.select_kind == 'ElementSelect'
                        and hit.element_width == 1):
                    if not semantic_layout:
                        child_node.width = (0, 0)
                    # A single-bit packed select is a real parent bit; arrays
                    # of scalars keep their unpacked element semantics.
                    if hit.index is not None:
                        apply_element_bit_metadata(
                            child_node, parent_id, hit.index,
                            parent_node=ctx.graph.get_node(parent_id))

                # [G3 Option 3] RangeSelect 4 属性 (只在最末位 child, 即 hit.full_id 对应节点)
                if j == len(chain) - 1 and hit.select_kind == 'RangeSelect' and hit.msb is not None and hit.lsb is not None:
                    msb, lsb = hit.msb, hit.lsb
                    child_node.bit_range = f"[{msb}:{lsb}]"
                    child_node.parent_bit_start = min(msb, lsb)
                    child_node.parent_bit_end = max(msb, lsb)
                    if not semantic_layout:
                        child_node.width = (max(msb, lsb), min(msb, lsb))

                if child_node.kind is None:
                    child_node.kind = NodeKind.SIGNAL

                # 创 BIT_SELECT 边
                agg_edge = TraceEdge(
                    src=child_id,
                    dst=parent_id,
                    kind=EdgeKind.BIT_SELECT,
                )
                ctx.graph.add_trace_edge(agg_edge)



def synthesize_missing_bit_bridges(ctx: GraphBuildContext) -> None:
    """[iter_293 / PLAN P5.5 F4] bus↔bus 连接/赋值的位桥（缺位一侧合成位节点）。

    iter_137/143 的位桥只在**两侧位节点都已存在**时补边；纯总线连接
    （`sub .y(w)`、`assign y = a`）两侧都没有位节点 → 位查询停在总线。

    本 pass 的两种模式（环境变量 `SVQ_BIT_BRIDGE`）：
      - `one`（默认）: 只处理**一侧已有位节点**的连接 —— 给缺位一侧补位节点，
        再建位对位边。不改 iter_126 的"纯总线不造假节点"契约。
      - `full`: 纯总线连接也两侧合成位节点（`i ↔ i` 同索引），位查询可全贯通；
        图会变大（verilog-axi 实测见迭代记录），需显式开启。

    覆盖两类边：CONNECTION（端口/网络连接）与 DRIVER（`assign bus = bus`）。
    合成节点**不加 BIT_SELECT 聚合边**（防父总线提升污染），并受总量上限保护。
    """
    import os as _os

    from ...graph.models import NodeKind, TraceEdge

    mode = (_os.environ.get("SVQ_BIT_BRIDGE") or "one").strip().lower()
    if mode not in ("one", "full"):
        logger.warning("SVQ_BIT_BRIDGE 取值非法 (%r)，用默认 one", mode)
        mode = "one"

    MAX_NEW_NODES = 30000
    new_nodes = 0
    new_edges = 0

    def width_of(node) -> int | None:
        w = getattr(node, "width", None)
        if isinstance(w, (tuple, list)) and len(w) >= 2:
            try:
                return abs(int(w[0]) - int(w[1])) + 1
            except (TypeError, ValueError):
                return None
        return None

    def has_bits(base: str, width: int) -> bool:
        return any(f"{base}[{i}]" in ctx.graph._node_data for i in range(width))

    def ensure_bit(base: str, bit: int) -> str | None:
        nonlocal new_nodes
        bit_id = f"{base}[{bit}]"
        if bit_id in ctx.graph._node_data:
            return bit_id
        base_node = ctx.graph.get_node(base)
        if base_node is None:
            return None
        if new_nodes >= MAX_NEW_NODES:
            logger.warning(
                "_synthesize_missing_bit_bridges: 新节点达到上限 %d，停止（图可能不完整）",
                MAX_NEW_NODES,
            )
            return None
        ctx.graph.add_trace_node(TraceNode(
            id=bit_id,
            name=f"{base.rsplit('.', 1)[-1]}[{bit}]",
            module=getattr(base_node, "module", ""),
            kind=NodeKind.SIGNAL,
            width=(0, 0),
            parent=base,
            parent_bit_start=bit,
            parent_bit_end=bit,
            bit_range=f"[{bit}]",
            # [iter_304 / PLAN P13.3] 位节点继承声明 signedness（供输出/扩展判断）
            is_signed=getattr(base_node, "is_signed", None),
        ))
        new_nodes += 1
        return bit_id

    def add_edge(a: str | None, b: str | None, kind) -> None:
        nonlocal new_edges
        if a is None or b is None:
            return
        if any(e.kind == kind for e in ctx.graph._edge_data.get((a, b), [])):
            return
        ctx.graph.add_trace_edge(TraceEdge(src=a, dst=b, kind=kind, assign_type="continuous"))
        new_edges += 1

    # 最多 3 轮：合成位节点会让"另一侧有位"的 pair 变为可处理（端口/内部
    # DRIVER 的先后顺序不应影响结果）。稳定或达上限即停。
    def _is_bit_like(nid: str) -> bool:
        """[iter_307 / PLAN P13.6] 位节点 vs unpacked array 元素节点。

        array 元素 id 也带 `[index]`（mem[1]），但它本身是完整元素（宽度=元素宽度），
        应参与位桥；真正的位/切片节点才跳过。
        """
        if "[" not in nid:
            return False
        node = ctx.graph.get_node(nid)
        return not (node is not None and (node.extra or {}).get("array_element"))

    for _round in range(3):
        before_nodes, before_edges = new_nodes, new_edges
        for (src, dst), edges in list(ctx.graph._edge_data.items()):
            if _is_bit_like(src) or _is_bit_like(dst):
                continue
            kinds = {e.kind for e in edges}
            is_conn = EdgeKind.CONNECTION in kinds
            is_drv = EdgeKind.DRIVER in kinds
            if not (is_conn or is_drv):
                continue
            src_node = ctx.graph.get_node(src)
            dst_node = ctx.graph.get_node(dst)
            if src_node is None or dst_node is None:
                continue
            if src_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                continue
            if dst_node.kind.name in ("CONST", "OP_TERNARY", "OP_CASE"):
                continue
            src_count = (src_node.extra or {}).get("array_count")
            dst_count = (dst_node.extra or {}).get("array_count")
            if src_count or dst_count:
                if not src_count or src_count != dst_count:
                    continue
                w = src_count
            else:
                w = width_of(src_node)
                if not w or w <= 1 or w != width_of(dst_node):
                    continue

            # DRIVER 只对**直接拷贝**（assign y = a）做同索引位桥：
            # 算术/逻辑表达式（s = a + b）的位映射不是同索引（进位/移位），
            # 合成会给出错误的位依赖。CONNECTION 是网络连接，同索引恒成立。
            if is_drv and not is_conn:
                src_short = src.rsplit(".", 1)[-1]
                drv_edges = [e for e in edges if e.kind == EdgeKind.DRIVER]
                if not drv_edges or any((e.expression or "") != src_short for e in drv_edges):
                    continue
                # Whole multidim packed layout is authoritative now, but element
                # identity/bit expansion waits for P215.3.2e.  Expanding it here
                # would make element p[0] collide with bit p[0].
                if any(_whole_multidim_packed_driver(e) for e in drv_edges):
                    continue
                if (_whole_multidim_packed_endpoint(ctx, src)
                        or _whole_multidim_packed_endpoint(ctx, dst)):
                    continue
                # dst 已有位级驱动（多驱动/部分赋值）→ 不做，避免把总线拷贝
                # 混进已有位驱动（语义是多驱动解析，不是同索引覆盖）
                if any(f"{dst}[{i}]" in ctx.graph._node_data
                       and any(True for _ in ctx.graph.predecessors(f"{dst}[{i}]"))
                       for i in range(w)):
                    continue

            src_has = has_bits(src, w)
            dst_has = has_bits(dst, w)
            if src_has and dst_has:
                continue  # iter_137 已处理
            if mode != "full" and not (src_has or dst_has):
                continue  # one 模式：纯总线不合成

            edge_kind = EdgeKind.CONNECTION if is_conn else EdgeKind.DRIVER
            for i in range(w):
                sb = ensure_bit(src, i) if (mode == "full" or src_has or dst_has) else None
                db = ensure_bit(dst, i) if (mode == "full" or src_has or dst_has) else None
                add_edge(sb, db, edge_kind)

        if (new_nodes, new_edges) == (before_nodes, before_edges):
            break

    if new_nodes or new_edges:
        logger.info(
            "_synthesize_missing_bit_bridges (%s): +%d 位节点 / +%d 位边",
            mode, new_nodes, new_edges,
        )
