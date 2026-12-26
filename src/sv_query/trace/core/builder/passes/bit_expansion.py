from __future__ import annotations

import logging

from ...._safe import safe_attr, safe_str
from ...graph.bit_metadata import apply_element_bit_metadata
from ...graph.bridge_endpoints import BridgeEndpointPair
from ...graph.endpoints import BitRef
from ...graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from ...semantic.layout_resolver import (
    declared_port_ids,
    has_authoritative_layout,
)
from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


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
        if any((e.extra or {}).get("connection_record_id") for e in edges):
            continue  # P215.4e record-backed mapping owns its bit edges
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
            pair = BridgeEndpointPair(BitRef(src_i, i), BitRef(dst_i, i))
            ctx.graph.add_trace_edge(TraceEdge(
                src=src_i, dst=dst_i, kind=EdgeKind.CONNECTION,
                assign_type=getattr(conn_e, "assign_type", "connection"),
                src_end=pair.src, dst_end=pair.dst,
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
        if (bhi - blo) < (shi - slo):
            continue  # 切片比总线宽 → 不能序对齐 (防错桥)
        edges = ctx.graph.get_edges(src, dst)
        conn_e = next((e for e in edges
                       if e.kind == EdgeKind.CONNECTION), None)
        if conn_e is None:
            continue
        if any((e.extra or {}).get("connection_record_id") for e in edges):
            continue  # P215.4e record-backed mapping owns its bit edges
        for off in range(0, shi - slo + 1):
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
                base_node = ctx.graph.get_node(base)
                ctx.graph.add_trace_node(TraceNode(
                    id=sl_i,
                    name=sl_i.rsplit(".", 1)[-1],
                    module=(base.rsplit(".", 1)[0]
                            if "." in base
                            else (ctx.target_module or "")),
                    kind=NodeKind.SIGNAL,
                    width=(0, 0),
                    parent=base,
                    parent_bit_start=slo + off,
                    parent_bit_end=slo + off,
                    bit_range=f"[{slo + off}]",
                    is_signed=getattr(base_node, "is_signed", None),
                ))
            # 桥方向 = 原 CONNECTION 方向 (切片 src → bus dst, 反之亦然)
            e_src, e_dst = ((sl_i, bus_i) if s_br else (bus_i, sl_i))
            if ctx.graph.get_edge(e_src, e_dst) is None:
                si = (slo + off) if s_br else (blo + off)
                di = (blo + off) if s_br else (slo + off)
                pair = BridgeEndpointPair(BitRef(e_src, si), BitRef(e_dst, di))
                ctx.graph.add_trace_edge(TraceEdge(
                    src=e_src, dst=e_dst, kind=EdgeKind.CONNECTION,
                    assign_type=getattr(conn_e, "assign_type", "connection"),
                    src_end=pair.src, dst_end=pair.dst,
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

    P215.3.2g: this structural pass creates bit nodes and BIT_SELECT edges
    only; it never emits a DRIVER edge.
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
    """[iter_293 / PLAN P5.5 F4] bus↔bus **CONNECTION** 的位桥（缺位一侧合成位节点）。

    iter_137/143 的位桥只在**两侧位节点都已存在**时补边；纯总线连接
    （`sub .y(w)`）两侧都没有位节点 → 位查询停在总线。

    本 pass 的两种模式（环境变量 `SVQ_BIT_BRIDGE`）：
      - `one`（默认）: 只处理**一侧已有位节点**的连接 —— 给缺位一侧补位节点，
        再建位对位边。不改 iter_126 的"纯总线不造假节点"契约。
      - `full`: 纯总线连接也两侧合成位节点（`i ↔ i` 同索引），位查询可全贯通；
        图会变大（verilog-axi 实测见迭代记录），需显式开启。

    P215.3.2g: only `EdgeKind.CONNECTION` groups are bridged.  The former
    equal-width DRIVER (`assign bus = bus`) branch was deleted with the legacy
    DRIVER producer; `SVQ_BIT_BRIDGE` now narrows to CONNECTION synthesis only
    and can never re-enable a DRIVER producer.  Synthesized nodes never get a
    BIT_SELECT aggregation edge (avoids parent-bus promotion pollution) and are
    bounded by the total-node cap.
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

    def _declared_array_indices(node, count: int) -> list[int]:
        bounds = (node.extra or {}).get("array_bounds") or {}
        lower = bounds.get("lower")
        upper = bounds.get("upper")
        if isinstance(lower, int) and isinstance(upper, int):
            if bounds.get("direction") == "descending":
                return [upper - k for k in range(count)]
            return [lower + k for k in range(count)]
        return list(range(count))

    def add_edge(a: str | None, b: str | None, kind) -> None:
        nonlocal new_edges
        if a is None or b is None:
            return
        if any(e.kind == kind for e in ctx.graph._edge_data.get((a, b), [])):
            return
        ctx.graph.add_trace_edge(TraceEdge(src=a, dst=b, kind=kind, assign_type="continuous"))
        new_edges += 1

    # 最多 3 轮：合成位节点会让"另一侧有位"的 pair 变为可处理（端口/内部
    # 的先后顺序不应影响结果）。稳定或达上限即停。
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
            if EdgeKind.CONNECTION not in {e.kind for e in edges}:
                continue
            if any((e.extra or {}).get("connection_record_id") for e in edges):
                continue  # P215.4e record-backed mapping owns its bit edges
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
                src_idx = _declared_array_indices(src_node, w)
                dst_idx = _declared_array_indices(dst_node, w)
                for k in range(w):
                    sb = ensure_bit(src, src_idx[k])
                    db = ensure_bit(dst, dst_idx[k])
                    add_edge(sb, db, EdgeKind.CONNECTION)
                continue
            else:
                w = width_of(src_node)
                if not w or w <= 1 or w != width_of(dst_node):
                    continue

            src_has = has_bits(src, w)
            dst_has = has_bits(dst, w)
            if src_has and dst_has:
                continue  # iter_137 已处理
            if mode != "full" and not (src_has or dst_has):
                continue  # one 模式：纯总线不合成

            for i in range(w):
                sb = ensure_bit(src, i) if (mode == "full" or src_has or dst_has) else None
                db = ensure_bit(dst, i) if (mode == "full" or src_has or dst_has) else None
                add_edge(sb, db, EdgeKind.CONNECTION)

        if (new_nodes, new_edges) == (before_nodes, before_edges):
            break

    if new_nodes or new_edges:
        logger.info(
            "_synthesize_missing_bit_bridges (%s): +%d 位节点 / +%d 位边",
            mode, new_nodes, new_edges,
        )
