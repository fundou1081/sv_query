"""P215.4e M1/M2 connection record validation and endpoint materialization.

Extracted from ``graph_builder`` to keep the monolith within the shrink-only
line budget.  Behavior is unchanged; functions take the graph explicitly.
"""
from __future__ import annotations


def validate_connection_records(graph) -> None:
    """[P215.4e M1] consistency check for the graph-level record table."""
    for _src, _dst in graph.edges():
        for edge in graph._edge_data.get((_src, _dst), ()):
            rid = (edge.extra or {}).get("connection_record_id")
            if rid is not None and graph._connection_records.get(rid) is None:
                raise ValueError(
                    f"dangling connection_record_id {rid!r} on "
                    f"{edge.src} -> {edge.dst}")


def map_connection_records(graph) -> None:
    """[P215.4e M2] materialize typed connection endpoints, no placeholders.

    Records whose port node did not survive target filtering are dropped
    deterministically (no dangling by_port/by_node entries, no target-mode
    exactness claim).
    """
    existing = set(graph._node_data)
    graph._connection_records = graph._connection_records.keep(
        lambda record: _record_survives(record, existing))
    for record in graph._connection_records.records():
        endpoints = [record.parent_endpoint, record.port_endpoint]
        for seg in record.segments:
            endpoints.extend([seg.get("src_end"), seg.get("dst_end")])
        for endpoint in endpoints:
            _materialize_endpoint(graph, endpoint)
    _drop_unbacked_edges(graph)


_SIGNAL_ENDPOINT_KINDS = frozenset({"bit", "range", "repeat"})


def _endpoint_signal_ids(endpoint) -> list[str]:
    if not endpoint:
        return []
    kind = endpoint.get("kind")
    if kind == "lit" or kind == "literal":
        return []
    if kind == "signal":
        return [endpoint.get("id")] if endpoint.get("id") else []
    if kind in _SIGNAL_ENDPOINT_KINDS:
        return [endpoint.get("signal_id")] if endpoint.get("signal_id") else []
    return []


def _record_survives(record, existing: set[str]) -> bool:
    if record.port_node_id not in existing:
        return False
    ids = _endpoint_signal_ids(record.parent_endpoint)
    ids += _endpoint_signal_ids(record.port_endpoint)
    for seg in record.segments:
        ids += _endpoint_signal_ids(seg.get("src_end"))
        ids += _endpoint_signal_ids(seg.get("dst_end"))
    return all(node_id in existing for node_id in ids)


def _drop_unbacked_edges(graph) -> None:
    """Remove edges whose connection record did not survive filtering."""
    for src, dst in list(graph.edges()):
        edges = graph._edge_data.get((src, dst), ())
        kept = [edge for edge in edges if _edge_backed(graph, edge)]
        if len(kept) == len(edges):
            continue
        if kept:
            graph._edge_data[(src, dst)] = kept
        else:
            graph._edge_data.pop((src, dst), None)
            if graph.has_edge(src, dst):
                graph.remove_edge(src, dst)


def _edge_backed(graph, edge) -> bool:
    rid = (edge.extra or {}).get("connection_record_id")
    return rid is None or graph._connection_records.get(rid) is not None


def _strip_keys(mapping: dict, *keys: str) -> dict:
    return {key: value for key, value in mapping.items() if key not in keys}


def _materialize_endpoint(graph, endpoint) -> None:
    if not endpoint:
        return
    kind = endpoint.get("kind")
    if kind == "bit":
        _materialize_bit_node(graph, endpoint.get("signal_id"),
                              endpoint.get("index"))
    elif kind == "range":
        _materialize_range_node(graph, endpoint.get("signal_id"),
                                endpoint.get("msb"), endpoint.get("lsb"))


def _materialize_bit_node(graph, signal_id, index) -> None:
    if not signal_id or not isinstance(index, int):
        return
    # ``BitRef.signal_id`` is the canonical bit node id (``x[i]``); accept a
    # bare base id too.
    suffix = f"[{index}]"
    if signal_id[-len(suffix):] == suffix:
        node_id = signal_id
        base_id = signal_id[: -len(suffix)]
    else:
        base_id = signal_id
        node_id = f"{base_id}[{index}]"
    node = graph.get_node(node_id)
    if node is None:
        base_node = graph.get_node(base_id)
        if base_node is None:
            return
        from ..graph.models import NodeKind, TraceNode
        node = TraceNode(
            id=node_id, name=f"{getattr(base_node, 'name', base_id)}[{index}]",
            module=getattr(base_node, "module", ""), kind=NodeKind.SIGNAL,
            width=(0, 0), parent=base_id, parent_bit_start=index,
            parent_bit_end=index, bit_range=f"[{index}]",
            is_signed=getattr(base_node, "is_signed", None))
        graph.add_trace_node(node)
        return
    extra = node.extra or {}
    if not extra.get("placeholder") and extra.get("kind_origin") != "edge_placeholder":
        return
    node.width = (0, 0)
    node.parent = base_id
    node.parent_bit_start = index
    node.parent_bit_end = index
    node.bit_range = f"[{index}]"
    node.extra = _strip_keys(extra, "placeholder", "placeholder_reason",
                             "kind_origin")


def _materialize_range_node(graph, base_id, msb, lsb) -> None:
    if not base_id or not isinstance(msb, int) or not isinstance(lsb, int):
        return
    node_id = f"{base_id}[{msb}:{lsb}]"
    node = graph.get_node(node_id)
    if node is None:
        base_node = graph.get_node(base_id)
        if base_node is None:
            return
        from ..graph.models import NodeKind, TraceNode
        node = TraceNode(
            id=node_id, name=f"{getattr(base_node, 'name', base_id)}[{msb}:{lsb}]",
            module=getattr(base_node, "module", ""), kind=NodeKind.SIGNAL,
            width=(msb, lsb), parent=base_id,
            parent_bit_start=min(msb, lsb), parent_bit_end=max(msb, lsb),
            bit_range=f"[{msb}:{lsb}]",
            is_signed=getattr(base_node, "is_signed", None))
        graph.add_trace_node(node)
        return
    node.width = (msb, lsb)
    node.parent = base_id
    node.parent_bit_start = min(msb, lsb)
    node.parent_bit_end = max(msb, lsb)
    node.bit_range = f"[{msb}:{lsb}]"
    node.extra = _strip_keys(node.extra or {}, "placeholder",
                             "placeholder_reason", "kind_origin",
                             "array_element", "dynamic_element")
