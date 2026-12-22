"""P215.4d M1 — typed concat plan materialization.

ONE flatten/pair/layout implementation: ``concat_layout`` + Expression IR.  This
module turns a concat assignment into canonical declared destination bits and
shared literal/signal bit facts.  It is consumed by the assign extractor; the
typed-applicability stage skips the marked coarse parents because the exact bits
already exist.
"""
from __future__ import annotations

from typing import Any

from ..builder.passes.endpoint_compiler import parse_literal
from ..concat_layout import Segment, flatten, pair
from ..expression_builder import build_expr
from ..graph.models import EdgeKind, NodeKind, TraceEdge, TraceNode
from ..semantic.driver_contract import DriverRef, ResolvedDriver, attach_resolved_driver


def _unwrap_cast(expr):
    while expr is not None and expr.op == "Cast" and expr.children:
        expr = expr.children[0]
    return expr


def _find(result, node_id: str):
    for node in result.nodes:
        if node.id == node_id:
            return node
    return None


def _ensure_node(result, node_id: str, name: str, module_name: str,
                 width=None, signed=None, kind=NodeKind.SIGNAL,
                 parent=None, index=None) -> Any:
    node = _find(result, node_id)
    if node is not None:
        return node
    node = TraceNode(
        id=node_id, name=name, module=module_name, kind=kind, width=width,
        is_signed=signed, parent=parent,
        parent_bit_start=index, parent_bit_end=index,
        bit_range=f"[{index}]" if index is not None else None)
    result.nodes.append(node)
    return node


def _qual(module_name: str, signal: str) -> str:
    if not signal:
        return signal
    qualified = signal[:1] == "$"
    for ch in signal:
        if ch == ".":
            qualified = True
            break
    return signal if (not module_name or qualified) else f"{module_name}.{signal}"


def _tag_child(edge, parent_edge) -> None:
    if parent_edge is None:
        return
    edge.extra.update({
        "typed_applicability_parent": parent_edge.src,
        "typed_applicability_parent_dst": parent_edge.dst,
        "typed_applicability_assign_type": parent_edge.assign_type,
        "typed_applicability_condition": parent_edge.condition,
        "typed_applicability_condition_chain": list(parent_edge.condition_chain),
        "typed_applicability_source_location": (
            parent_edge.source_location.to_dict()
            if parent_edge.source_location is not None else None),
        "concat_parent_src": parent_edge.src,
        "concat_parent_dst": parent_edge.dst,
    })


def _declared_index(msb: int, lsb: int, offset: int) -> int:
    return lsb + offset if msb >= lsb else lsb - offset


def _bit_node(result, base_id: str, msb: int, lsb: int, offset: int,
              module_name: str) -> str:
    base_id = _qual(module_name, base_id)
    index = _declared_index(msb, lsb, offset)
    node_id = f"{base_id}[{index}]"
    _ensure_node(result, node_id, node_id, module_name, width=(0, 0),
                 parent=base_id, index=index)
    return node_id


def _ref(result, node_id: str) -> DriverRef:
    node = _find(result, node_id)
    width = getattr(node, "width", None) if node is not None else None
    signed = getattr(node, "is_signed", None) if node is not None else None
    if isinstance(width, (tuple, list)) and len(width) >= 2:
        width = (int(width[0]), int(width[1]))
    else:
        width = None
    return DriverRef(id=node_id, base_id=node_id, width=width, signed=signed,
                     array_element=False, dynamic=False, select=None,
                     packed_dims=1)


def _attach(result, edge, src: str, dst: str, *,
            refs=(), constants=(), direct: bool = True) -> None:
    driver = ResolvedDriver(
        dst=dst, dst_ref=_ref(result, dst),
        refs=tuple(_ref(result, r) for r in refs),
        constants=tuple(constants), direct_copy=direct)
    attach_resolved_driver(edge, driver)


def _emit_edge(result, src: str, dst: str, *, module_name: str,
               refs=(), constants=(), direct=True):
    """Append one DRIVER edge with a complete contract (dedup by src/dst/kind)."""
    for node in result.edges:
        if (node.src == src and node.dst == dst and node.kind == EdgeKind.DRIVER):
            return node
    edge = TraceEdge(src=src, dst=dst, kind=EdgeKind.DRIVER,
                     assign_type="continuous")
    _attach(result, edge, src, dst, refs=refs, constants=constants,
            direct=direct)
    edge.extra["concat_materialized"] = True
    result.edges.append(edge)
    return edge


def _literal_bits(text: str) -> list[str] | None:
    parsed = parse_literal(text)
    if parsed is None:
        return None
    width, value, _signed = parsed
    return [f"1'b{(value >> k) & 1}" for k in range(width)]


def _whole_literal(text: str) -> str | None:
    parsed = parse_literal(text)
    if parsed is None:
        return None
    width, value, _signed = parsed
    return f"{width}'d{value}"


def _segment_expr_bit(seg: Segment, offset: int):
    """Return ('literal', token) / ('signal', ...) / ('whole', name) for a bit."""
    expr = seg.expr
    if expr.op == "Literal":
        bits = _literal_bits(expr.literal)
        if bits is None or offset >= len(bits):
            return None
        return ("literal", bits[offset])
    if expr.op == "SignalRef" and expr.signal:
        return _signal_bit_kind(expr, offset)
    if expr.op == "Slice" and expr.bit_range is not None and expr.children:
        msb, lsb = expr.bit_range
        child = expr.children[0]
        signal = child.signal if child.op == "SignalRef" else expr.signal
        return ("signal", signal, msb, lsb, offset)
    return None


def _signal_bit_kind(expr, offset: int):
    width = expr.width
    if width is None:
        return None
    if width == 1:
        return ("whole", expr.signal)
    return ("signal", expr.signal, width - 1, 0, offset)


def _dest_target(result, dst_node_id: str, dst_msb: int, dst_lsb: int,
                 offset: int):
    """Resolve one destination bit to (base_id, base_msb, base_lsb, rel_offset).

    A whole-struct destination bit that falls inside a packed member maps to the
    member's own declared bit; otherwise it maps to the whole destination.
    """
    index = _declared_index(dst_msb, dst_lsb, offset)
    for node in result.nodes:
        if getattr(node, "parent", None) != dst_node_id:
            continue
        if not (node.extra or {}).get("packed_member"):
            continue
        pbs = getattr(node, "parent_bit_start", None)
        pbe = getattr(node, "parent_bit_end", None)
        width = node.width
        if pbs is None or pbe is None or not isinstance(width, (tuple, list)):
            continue
        lo, hi = sorted((int(pbs), int(pbe)))
        if lo <= index <= hi:
            width_len = abs(int(width[0]) - int(width[1])) + 1
            rel = index - lo
            if 0 <= rel < width_len:
                return node.id, int(width[0]), int(width[1]), rel
    return dst_node_id, dst_msb, dst_lsb, offset


def _engage_bit(result, kind, dst_bit_id, dst_parent, module_name):
    src_id = None
    if kind[0] == "literal":
        token = kind[1]
        _ensure_node(result, token, token, "", width=(0, 0), kind=NodeKind.CONST)
        src_id = token
        return _emit_edge(result, src_id, dst_bit_id, module_name=module_name,
                          constants=(token,))
    if kind[0] == "whole":
        src_id = _qual(module_name, kind[1])
        return _emit_edge(result, src_id, dst_bit_id, module_name=module_name,
                          refs=(src_id,))
    _tag, signal, msb, lsb, off = kind
    src_id = _bit_node(result, signal, msb, lsb, off, module_name)
    return _emit_edge(result, src_id, dst_bit_id, module_name=module_name,
                      refs=(src_id,))


def _materialize_segment(result, seg: Segment, dst_node_id: str,
                         dst_msb: int, dst_lsb: int, module_name: str,
                         parent_edge=None) -> None:
    for k in range(seg.width):
        bit = _segment_expr_bit(seg, k)
        if bit is None:
            continue
        base, bmsb, blsb, rel = _dest_target(
            result, dst_node_id, dst_msb, dst_lsb, seg.offset + k)
        dst_bit = _bit_node(result, base, bmsb, blsb, rel, module_name)
        edge = _engage_bit(result, bit, dst_bit, base, module_name)
        _tag_child(edge, parent_edge)


def _whole_segment_edge(result, seg: Segment, dst_node_id: str,
                        dst_msb: int, dst_lsb: int, module_name: str):
    """Emit a whole-segment DRIVER fact (literal node or source slice)."""
    expr = seg.expr
    if expr.op == "Literal":
        token = _whole_literal(expr.literal)
        if token is None:
            return
        _ensure_node(result, token, token, "", width=(expr.width - 1, 0)
                     if (expr.width or 0) > 1 else (0, 0), kind=NodeKind.CONST)
        edge = _emit_edge(result, token, dst_node_id, module_name=module_name,
                          constants=(token,))
        edge.extra["concat_materialized"] = True
        return edge
    if expr.op == "SignalRef" and expr.signal:
        sig = _qual(module_name, expr.signal)
        edge = _emit_edge(result, sig, dst_node_id,
                          module_name=module_name, refs=(sig,))
        edge.extra["concat_materialized"] = True
        return edge
    return None


def _mark_parent_edges(result, dst_node_id: str, sources: set[str]) -> None:
    for edge in result.edges:
        if (edge.dst == dst_node_id and edge.kind == EdgeKind.DRIVER
                and edge.src in sources):
            edge.extra["concat_materialized"] = True


def materialize_concat_rhs(raw_rhs, dst_node_id: str, module_name: str,
                           result) -> bool:
    """Materialize a whole-destination concat RHS into canonical bits."""
    if raw_rhs is None:
        return False
    dst = _find(result, dst_node_id)
    if dst is None or not isinstance(dst.width, (tuple, list)):
        return False
    dst_msb, dst_lsb = int(dst.width[0]), int(dst.width[1])
    dst_len = abs(dst_msb - dst_lsb) + 1
    rhs_ir = _unwrap_cast(build_expr(raw_rhs))
    if rhs_ir.op != "Concat":
        return False
    segments = flatten(rhs_ir)
    if segments is None or sum(s.width for s in segments) != dst_len:
        return False
    if dst_msb < dst_lsb or _has_ascending(result, segments, module_name):
        return False
    _mark_parent_edges(result, dst_node_id,
                       _rhs_segment_sources(segments, module_name))
    for seg in segments:
        parent = _whole_segment_edge(result, seg, dst_node_id, dst_msb,
                                     dst_lsb, module_name)
        _materialize_segment(result, seg, dst_node_id, dst_msb, dst_lsb,
                             module_name, parent_edge=parent)
    _tag_rhs_group(result, dst_node_id)
    return True


def _rhs_segment_sources(segments, module_name: str) -> set[str]:
    sources: set[str] = set()
    for seg in segments:
        expr = seg.expr
        if expr.op == "Literal":
            token = _whole_literal(expr.literal)
            if token:
                sources.add(token)
        elif expr.op == "SignalRef" and expr.signal:
            sources.add(_qual(module_name, expr.signal))
    return sources


def _tag_rhs_group(result, dst_node_id: str) -> None:
    group = f"concat:{dst_node_id}:{len(result.edges)}"
    prefix = dst_node_id + "["
    for edge in result.edges:
        if (edge.dst == dst_node_id or edge.dst[:len(prefix)] == prefix) and \
                (edge.extra or {}).get("concat_materialized"):
            edge.extra["concat_group"] = group


def _seg_is_ascending(result, seg: Segment, module_name: str) -> bool:
    """Ascending declared orientation is out of 4d concat scope (P215.6)."""
    expr = seg.expr
    if expr.op == "Slice" and expr.bit_range is not None:
        return expr.bit_range[0] < expr.bit_range[1]
    if expr.op == "SignalRef" and expr.signal:
        node = _find(result, _qual(module_name, expr.signal))
        width = getattr(node, "width", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            return int(width[0]) < int(width[1])
    return False


def _has_ascending(result, segments: list[Segment], module_name: str) -> bool:
    return any(_seg_is_ascending(result, seg, module_name) for seg in segments)


def _expand_bits(segments: list[Segment]):
    for seg in segments:
        for k in range(seg.width):
            yield seg, k


def _emit_rhs_bit(result, rbase, dst_bit, module_name: str) -> None:
    if rbase[0] == "literal":
        _ensure_node(result, rbase[1], rbase[1], "", width=(0, 0),
                     kind=NodeKind.CONST)
        _emit_edge(result, rbase[1], dst_bit, module_name=module_name,
                   constants=(rbase[1],))
    elif rbase[0] == "whole":
        src_id = _qual(module_name, rbase[1])
        _emit_edge(result, src_id, dst_bit, module_name=module_name,
                   refs=(src_id,))
    else:
        _rt, rsignal, rmsb, rlsb, roff = rbase
        src_bit = _bit_node(result, rsignal, rmsb, rlsb, roff, module_name)
        _emit_edge(result, src_bit, dst_bit, module_name=module_name,
                   refs=(src_bit,))


def _pair_groups(result, left_bits, module_name: str) -> None:
    bases = set()
    for lseg, _lk in left_bits:
        lb = _segment_expr_bit(lseg, 0)
        if lb is not None and lb[0] == "signal":
            bases.add(_qual(module_name, lb[1]))
    for base in bases:
        _apply_pair_group(result, base)


def _apply_pair_group(result, base: str) -> None:
    group = f"concat:{base}:{len(result.edges)}"
    for edge in result.edges:
        if edge.kind != EdgeKind.DRIVER:
            continue
        if not (edge.dst == base or edge.dst[:len(base) + 1] == base + "["):
            continue
        if not (edge.extra or {}).get("concat_materialized"):
            edge.extra["concat_materialized"] = True
            edge.extra["concat_group"] = group
        else:
            edge.extra.setdefault("concat_group", group)


def _pair_bits(lhs_ir, rhs_ir, result, module_name: str):
    pairs = pair(lhs_ir, rhs_ir)
    left = flatten(lhs_ir)
    right = flatten(rhs_ir)
    if pairs is None or left is None or right is None:
        return None
    if _has_ascending(result, left, module_name) or _has_ascending(
            result, right, module_name):
        return None
    left_bits = list(_expand_bits(left))
    right_bits = list(_expand_bits(right))
    if len(left_bits) != len(right_bits):
        return None
    return left_bits, right_bits


def materialize_concat_pair(raw_lhs, raw_rhs, module_name: str,
                            result) -> bool:
    """Materialize a concat-LHS / concat-RHS assignment into bit pairs."""
    lhs_ir = _unwrap_cast(build_expr(raw_lhs))
    rhs_ir = _unwrap_cast(build_expr(raw_rhs))
    if lhs_ir.op != "Concat" or rhs_ir.op != "Concat":
        return False
    bits = _pair_bits(lhs_ir, rhs_ir, result, module_name)
    if bits is None:
        return False
    left_bits, right_bits = bits
    for (lseg, lk), (rseg, rk) in zip(left_bits, right_bits, strict=True):
        lbase = _segment_expr_bit(lseg, lk)
        rbase = _segment_expr_bit(rseg, rk)
        if lbase is None or rbase is None:
            continue
        if lbase[0] == "whole":
            dst_bit = _qual(module_name, lbase[1])
        elif lbase[0] == "signal":
            _lt, lsignal, lmsb, llsb, loff = lbase
            dst_bit = _bit_node(result, lsignal, lmsb, llsb, loff, module_name)
        else:
            continue
        _emit_rhs_bit(result, rbase, dst_bit, module_name)
    _pair_groups(result, left_bits, module_name)
    return True


def _compatible_lhs_bits(lhs_ir, rhs_ir, result, module_name: str):
    left = flatten(lhs_ir)
    if left is None:
        return None
    total = sum(s.width for s in left)
    right = flatten(rhs_ir)
    if right is None or sum(s.width for s in right) != total:
        return None
    if _has_ascending(result, left, module_name) or _has_ascending(
            result, right, module_name):
        return None
    return list(_expand_bits(left)), list(_expand_bits(right))


def materialize_concat_lhs_nonconcat(raw_lhs, raw_rhs, module_name: str,
                                     result) -> bool:
    """Concat LHS with a compatible single RHS: map canonical LHS bits."""
    lhs_ir = _unwrap_cast(build_expr(raw_lhs))
    rhs_ir = _unwrap_cast(build_expr(raw_rhs))
    if lhs_ir.op != "Concat":
        return False
    bits = _compatible_lhs_bits(lhs_ir, rhs_ir, result, module_name)
    if bits is None:
        return False
    left_bits, right_bits = bits
    for (lseg, lk), (rseg, rk) in zip(left_bits, right_bits, strict=True):
        lbase = _segment_expr_bit(lseg, lk)
        rbase = _segment_expr_bit(rseg, rk)
        if lbase is None or rbase is None:
            continue
        if lbase[0] == "whole":
            dst_bit = _qual(module_name, lbase[1])
        elif lbase[0] == "signal":
            _lt, lsignal, lmsb, llsb, loff = lbase
            dst_bit = _bit_node(result, lsignal, lmsb, llsb, loff, module_name)
        else:
            continue
        _emit_rhs_bit(result, rbase, dst_bit, module_name)
    return True


def _graph_ensure(graph, node_id: str, *, module: str = "", width=None,
                  kind=NodeKind.SIGNAL, parent=None, index=None):
    node = graph.get_node(node_id)
    if node is not None:
        return node
    node = TraceNode(id=node_id, name=node_id, module=module, kind=kind,
                     width=width, parent=parent,
                     parent_bit_start=index, parent_bit_end=index,
                     bit_range=f"[{index}]" if index is not None else None)
    graph.add_trace_node(node)
    return node


def _graph_edge(graph, src: str, dst: str):
    for edge in graph.get_edges(src, dst):
        if edge.kind == EdgeKind.DRIVER:
            return edge
    return None


def _graph_contract(graph, edge, src, dst, *, refs=(), constants=()):
    def _ref_of(node_id):
        node = graph.get_node(node_id)
        width = getattr(node, "width", None) if node is not None else None
        signed = getattr(node, "is_signed", None) if node is not None else None
        if isinstance(width, (tuple, list)) and len(width) >= 2:
            width = (int(width[0]), int(width[1]))
        else:
            width = None
        return DriverRef(id=node_id, base_id=node_id, width=width,
                         signed=signed, array_element=False, dynamic=False,
                         select=None, packed_dims=1)
    attach_resolved_driver(edge, ResolvedDriver(
        dst=dst, dst_ref=_ref_of(dst),
        refs=tuple(_ref_of(r) for r in refs),
        constants=tuple(constants), direct_copy=True))


def _add_journal_edge(graph, src: str, dst: str, *, refs=(), constants=()):
    edge = _graph_edge(graph, src, dst)
    if edge is None:
        edge = TraceEdge(src=src, dst=dst, kind=EdgeKind.DRIVER,
                         assign_type="continuous")
        _graph_contract(graph, edge, src, dst, refs=refs, constants=constants)
        edge.extra["concat_materialized"] = True
        graph.add_trace_edge(edge)
    return edge


def _concat_parent_ids(graph) -> set[str]:
    out = set()
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if (edge.kind == EdgeKind.DRIVER
                    and (edge.extra or {}).get("concat_materialized")
                    and (edge.extra or {}).get("concat_group")):
                out.add(dst)
    return out


def _member_sources(graph, member, lo: int, hi: int):
    sources = {}
    for index in range(lo, hi + 1):
        bit_id = f"{member.parent}[{index}]"
        if graph.get_node(bit_id) is None:
            return None
        incoming = [e for s in graph.predecessors(bit_id)
                    for e in graph.get_edges(s, bit_id)
                    if e.kind == EdgeKind.DRIVER]
        if not incoming:
            return None
        sources[index] = incoming
    return sources


def _classify_member_sources(graph, sources):
    bases = set()
    literal = True
    for edges in sources.values():
        for edge in edges:
            src_node = graph.get_node(edge.src)
            if src_node is None:
                return None
            if (src_node.kind == NodeKind.CONST
                    and (src_node.id == "1'b0" or src_node.id == "1'b1")):
                continue
            literal = False
            base = getattr(src_node, "parent", None)
            if not base:
                return None
            bases.add(base)
    if not literal and len(bases) != 1:
        return None
    return bases, literal


def _emit_member_bits(graph, member, sources, lo: int, hi: int):
    created = 0
    rel_of = {}
    for index in range(lo, hi + 1):
        rel = index - lo
        rel_of[index] = rel
        bit_node = _graph_ensure(
            graph, f"{member.id}[{rel}]", module=getattr(member, "module", ""),
            width=(0, 0), parent=member.id, index=rel)
        for edge in sources[index]:
            src_node = graph.get_node(edge.src)
            if src_node is not None and src_node.kind == NodeKind.CONST:
                be = _add_journal_edge(graph, edge.src, bit_node.id,
                                       constants=(edge.src,))
                parent_src = edge.src
            else:
                be = _add_journal_edge(graph, edge.src, bit_node.id,
                                       refs=(edge.src,))
                parent_src = getattr(src_node, "parent", None)
            be.extra["concat_parent_src"] = parent_src
            be.extra["concat_parent_dst"] = member.id
        created += 1
    return created, rel_of


def _emit_member_whole(graph, member, sources, lo, hi, rel_of, literal, bases):
    if literal:
        value = 0
        for index in range(lo, hi + 1):
            if sources[index][0].src == "1'b1":
                value |= 1 << rel_of[index]
        span = hi - lo + 1
        text = f"{span}'d{value}"
        _graph_ensure(graph, text, module="", kind=NodeKind.CONST,
                      width=(0, 0) if span == 1 else (span - 1, 0))
        _add_journal_edge(graph, text, member.id, constants=(text,))
        for index in range(lo, hi + 1):
            rel = rel_of[index]
            for bedge in graph.get_edges(sources[index][0].src,
                                         f"{member.id}[{rel}]"):
                if (bedge.extra or {}).get("concat_parent_dst") == member.id:
                    bedge.extra["concat_parent_src"] = text
        return
    base = next(iter(bases))
    _add_journal_edge(graph, base, member.id, refs=(base,))


def materialize_concat_member_facts(graph) -> int:
    """Project concat whole-destination bits onto packed-member facts."""
    created = 0
    concat_parents = _concat_parent_ids(graph)
    members = [n for n in (graph.get_node(nid) for nid in graph.nodes())
               if (n.extra or {}).get("packed_member")
               and getattr(n, "parent", None) in concat_parents]
    for member in members:
        pbs = getattr(member, "parent_bit_start", None)
        pbe = getattr(member, "parent_bit_end", None)
        width = getattr(member, "width", None)
        if pbs is None or pbe is None or not isinstance(width, (tuple, list)):
            continue
        lo, hi = sorted((int(pbs), int(pbe)))
        sources = _member_sources(graph, member, lo, hi)
        if sources is None:
            continue
        classified = _classify_member_sources(graph, sources)
        if classified is None:
            continue
        bases, literal = classified
        bits, rel_of = _emit_member_bits(graph, member, sources, lo, hi)
        created += bits
        _emit_member_whole(graph, member, sources, lo, hi, rel_of,
                           literal, bases)
    return created


def repair_concat_member_unknown(graph) -> int:
    """Clear a stale selection unknown on a complete packed-member layout."""
    repaired = 0
    for nid in list(graph.nodes()):
        node = graph.get_node(nid)
        if node is None or not (node.extra or {}).get("packed_member"):
            continue
        if (node.extra or {}).get("layout_source") != "unknown":
            continue
        if (getattr(node, "width", None) is not None
                and getattr(node, "parent_bit_start", None) is not None
                and getattr(node, "parent_bit_end", None) is not None):
            node.extra["layout_source"] = "semantic"
            repaired += 1
    return repaired
