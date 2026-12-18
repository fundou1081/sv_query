"""[P191.1] Additive bit-select discoverability hints.

Truth layer unchanged: a bus query answers the bus node. These helpers only
produce optional road signs pointing at descendant bit-select nodes.
"""
from __future__ import annotations

import time


def split_bit_range(node_id: str, bus_id: str) -> dict[str, str] | None:
    """Return {msb, lsb} for a direct ``bus_id[...]`` descendant."""
    prefix = bus_id + "["
    if not node_id.startswith(prefix) or not node_id.endswith("]"):
        return None
    inner = node_id[len(prefix):-1]
    if not inner:
        return None
    if ":" in inner:
        msb, lsb = inner.split(":", 1)
    else:
        msb = lsb = inner
    return {"msb": msb, "lsb": lsb}


def _is_bit_hint_node(graph, node_id: str, node, inner: str) -> bool:
    from sv_query.trace.core.query.query_provenance import semantic_bit_index
    extra = getattr(node, "extra", None) or {}
    # Packed/array elements are not bit-selects; exclude them explicitly.
    if extra.get("array_element") or extra.get("packed_member"):
        return False
    # A range entry (``bus[hi:lo]``) is a bit-range road sign; keep it.
    if ":" in inner:
        return True
    return (semantic_bit_index(graph, node_id) is not None
            or extra.get("ref_select") in ("bit", "range")
            or getattr(node, "bit_range", None) is not None
            or bool(extra.get("dynamic")))


def descendant_bit_nodes(graph, bus_id: str) -> list[dict]:
    """List direct semantic bit-select nodes for a bus (hint-only)."""
    if bus_id.endswith("]"):
        return []
    rows = []
    for node_id in graph.nodes():
        bit_range = split_bit_range(str(node_id), bus_id)
        if bit_range is None:
            continue
        node = graph.get_node(str(node_id))
        if node is None:
            continue
        inner = str(node_id)[len(bus_id) + 1:-1]
        if not _is_bit_hint_node(graph, str(node_id), node, inner):
            continue
        rows.append({
            "id": str(node_id),
            "parent_bus": bus_id,
            "bit_range": bit_range,
        })
    return sorted(rows, key=lambda row: row["id"])


def bit_hint_payload(graph, bus_id: str, direction: str) -> dict:
    """Return additive hints for drivers/loads at the bus node."""
    nodes = descendant_bit_nodes(graph, bus_id)
    if direction == "drivers":
        has_bits = any(graph.in_degree(row["id"]) > 0 for row in nodes)
        key = "has_bit_select_drivers"
    elif direction == "loads":
        has_bits = any(graph.out_degree(row["id"]) > 0 for row in nodes)
        key = "has_bit_select_loads"
    else:
        raise ValueError(f"direction must be drivers or loads, got {direction!r}")
    payload: dict = {key: has_bits}
    if nodes:
        payload["bit_nodes"] = nodes
    return payload


def _probe_bit(dfg, bit: str, to_id: str, max_expansions: int,
               deadline: float | None) -> tuple[dict | None, bool, bool]:
    """Return (row, truncated, expired) for one bit probe."""
    remaining = None
    if deadline is not None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None, True, True
    try:
        result = dfg.analyze(
            bit, to_id, max_paths=1,
            max_expansions=max_expansions, timeout_s=remaining)
    except ValueError:
        return None, False, False
    row = None
    if result.is_reachable is True and result.paths_count > 0:
        row = {"from": bit, "path_count": result.paths_count}
    return row, bool(result.truncated), False


def dataflow_bit_paths(dfg, graph, from_id: str, to_id: str,
                       *, max_expansions: int = 200_000,
                       timeout_s: float | None = None) -> dict:
    """Return additive dataflow hints when a bus endpoint has bit paths.

    ``timeout_s`` is one shared wall-clock budget for **all** bit probes, not a
    fresh budget per bit (P200-A13).
    """
    rows = []
    deadline = None if timeout_s is None else time.monotonic() + max(0.0, timeout_s)
    truncated = False
    for bit in descendant_bit_nodes(graph, from_id):
        if graph.out_degree(bit["id"]) == 0:
            continue
        row, bit_truncated, expired = _probe_bit(
            dfg, bit["id"], to_id, max_expansions, deadline)
        truncated = truncated or bit_truncated
        if expired:
            break
        if row:
            rows.append(row)
    payload = {}
    if rows:
        payload.update({"bit_node_paths_exist": True, "bit_node_paths": rows})
    if truncated:
        payload["bit_node_paths_truncated"] = True
    return payload
