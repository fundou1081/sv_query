"""P215.4e typed connection provenance record (schema p215.4e-connection-v1).

This module is the single serialized authority for instance-port connection
relations.  A record is produced once per ``(instance_path, port_name)``
connection relation (including unconnected and unresolved relations) and lives
in the graph-level ``connection_records`` table.  Graph edges/nodes reference a
record only by ``record_id``; segments are stored once here (no O(W^2) edge
duplication).

Endpoints are JSON-native via ``graph/endpoints.py``::

    edge_end_to_dict / edge_end_from_dict

Nothing in this module parses node-id strings to recover semantics.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from .endpoints import edge_end_from_dict, edge_end_to_dict

SCHEMA = "p215.4e-connection-v1"

DIRECTIONS = ("input", "output", "inout", "ref", "interface", "unknown")
ROLES = ("parent_to_port", "port_to_parent", "bidirectional", "unconnected",
         "interface_link", "unresolved")
WHOLE_STATUSES = ("exact", "unresolved", "unsupported", "unknown_direction",
                  "legacy")
BIT_MAP_STATUSES = ("exact", "unknown_width_mismatch", "unknown_range",
                    "unsupported", "unknown_direction", "unresolved_select",
                    "legacy")
SOURCE_EXPR_KINDS = ("signal", "part_select", "slice", "constant", "concat",
                     "repeat", "expression", "dynamic_select", "unconnected",
                     "interface", "array_instance", "array_element",
                     "positional", "unknown")
REASON_KINDS = ("port_connection_unresolved", "unknown_layout",
                "legacy_snapshot_exactness_layout")
SEGMENT_PRECISIONS = ("bit", "bus", "coarse")


def _require_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


def _require_enum(value: object, field_name: str, allowed: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(
            f"{field_name} must be one of {list(allowed)}, got {value!r}")
    return value


def _canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)


def compute_record_id(payload_without_id: dict[str, Any]) -> str:
    """Deterministic content hash id ``conn:<sha256[:16]>``."""
    digest = hashlib.sha256(
        bytes(_canonical_json(payload_without_id), "utf-8")).hexdigest()
    return "conn:" + digest[:16]


@dataclass(frozen=True)
class ConnectionRecord:
    """One typed instance-port connection relation (frozen)."""

    schema: str
    record_id: str
    instance_path: str
    port_name: str
    port_node_id: str
    direction: str
    role: str
    port_layout: dict[str, Any]
    parent_endpoint: dict[str, Any] | None = None
    port_endpoint: dict[str, Any] | None = None
    segments: list[dict[str, Any]] = field(default_factory=list)
    whole_status: str = "exact"
    bit_map_status: str = "exact"
    reason_kind: str | None = None
    dependencies: list[str] = field(default_factory=list)
    source_expr_kind: str = "unknown"
    source_location: dict[str, Any] | None = None
    array: dict[str, Any] | None = None

    def payload(self) -> dict[str, Any]:
        """Field dict excluding ``record_id`` (input to the content hash)."""
        return {
            "schema": self.schema,
            "instance_path": self.instance_path,
            "port_name": self.port_name,
            "port_node_id": self.port_node_id,
            "direction": self.direction,
            "role": self.role,
            "port_layout": self.port_layout,
            "parent_endpoint": self.parent_endpoint,
            "port_endpoint": self.port_endpoint,
            "segments": self.segments,
            "whole_status": self.whole_status,
            "bit_map_status": self.bit_map_status,
            "reason_kind": self.reason_kind,
            "dependencies": list(self.dependencies),
            "source_expr_kind": self.source_expr_kind,
            "source_location": self.source_location,
            "array": self.array,
        }

    def to_dict(self) -> dict[str, Any]:
        data = self.payload()
        data["record_id"] = self.record_id
        return data

    @property
    def is_exact(self) -> bool:
        return (self.whole_status == "exact"
                and (self.bit_map_status == "exact"
                     or self.bit_map_status == "unknown_width_mismatch"))

    @property
    def is_unconnected(self) -> bool:
        return (self.source_expr_kind == "unconnected"
                and self.role == "unconnected"
                and self.whole_status == "exact")


# ---------------------------------------------------------------------------
# Builder (single normalizer used by producers and loaders)
# ---------------------------------------------------------------------------


def make_connection_record(
    *,
    instance_path: Any,
    port_name: Any,
    port_node_id: Any,
    direction: Any,
    role: Any,
    port_layout: Any,
    parent_endpoint: Any = None,
    port_endpoint: Any = None,
    segments: Any = None,
    whole_status: Any = "exact",
    bit_map_status: Any = "exact",
    reason_kind: Any = None,
    dependencies: Any = None,
    source_expr_kind: Any = "unknown",
    source_location: Any = None,
    array: Any = None,
) -> ConnectionRecord:
    """Validate inputs and build a record with a computed ``record_id``."""
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "instance_path": _require_str(instance_path, "instance_path"),
        "port_name": _require_str(port_name, "port_name"),
        "port_node_id": _require_str(port_node_id, "port_node_id"),
        "direction": _require_enum(direction, "direction", DIRECTIONS),
        "role": _require_enum(role, "role", ROLES),
        "port_layout": _normalize_port_layout(port_layout),
        "parent_endpoint": _normalize_endpoint(parent_endpoint),
        "port_endpoint": _normalize_endpoint(port_endpoint),
        "segments": _normalize_segments(segments or []),
        "whole_status": _require_enum(whole_status, "whole_status", WHOLE_STATUSES),
        "bit_map_status": _require_enum(
            bit_map_status, "bit_map_status", BIT_MAP_STATUSES),
        "reason_kind": _normalize_reason(reason_kind),
        "dependencies": sorted({d for d in (dependencies or []) if isinstance(d, str) and d}),
        "source_expr_kind": _require_enum(
            source_expr_kind, "source_expr_kind", SOURCE_EXPR_KINDS),
        "source_location": _normalize_location(source_location),
        "array": _normalize_array(array),
    }
    return ConnectionRecord(record_id=compute_record_id(payload), **payload)


def _normalize_endpoint(endpoint) -> dict[str, Any] | None:
    # Round-trip through the strict endpoint codec so only real EdgeEnd dicts
    # (or None) can enter a record.  In-memory EdgeEnd objects are accepted and
    # serialized the same way.
    if endpoint is not None and not isinstance(endpoint, dict):
        endpoint = edge_end_to_dict(endpoint)
    return edge_end_to_dict(edge_end_from_dict(endpoint))


def _normalize_layout_width(width: object) -> list[int] | None:
    if width is None:
        return None
    if not (isinstance(width, (list, tuple)) and len(width) == 2
            and all(type(v) is int for v in width)):
        raise ValueError("port_layout.width must be [int,int] or null")
    return [int(width[0]), int(width[1])]


def _normalize_layout_scalars(layout: dict) -> tuple[object, object]:
    signed = layout.get("signed")
    if signed is not None and type(signed) is not bool:
        raise ValueError("port_layout.signed must be bool or null")
    array_count = layout.get("array_count")
    if array_count is not None and type(array_count) is not int:
        raise ValueError("port_layout.array_count must be int or null")
    return signed, array_count


def _normalize_port_layout(layout: object) -> dict[str, Any]:
    if not isinstance(layout, dict):
        raise ValueError("port_layout must be an object")
    status = layout.get("status")
    if not isinstance(status, str):
        raise ValueError("port_layout.status must be a string")
    width = _normalize_layout_width(layout.get("width"))
    signed, array_count = _normalize_layout_scalars(layout)
    bounds = layout.get("array_bounds")
    if bounds is not None:
        bounds = _normalize_array(bounds)
    return {
        "status": status,
        "width": width,
        "signed": signed,
        "array_count": array_count,
        "array_bounds": bounds,
    }


def _normalize_segment(seg: object) -> dict[str, Any]:
    if not isinstance(seg, dict):
        raise ValueError("segment must be an object")
    precision = _require_enum(seg.get("precision"), "segment.precision",
                              SEGMENT_PRECISIONS)
    literal_bits = seg.get("literal_bits")
    if literal_bits is not None:
        if (not isinstance(literal_bits, list)
                or not all(isinstance(b, str) for b in literal_bits)):
            raise ValueError("segment.literal_bits must be list[str] or null")
        literal_bits = [str(b) for b in literal_bits]
    element_index = seg.get("element_index")
    if element_index is not None and type(element_index) is not int:
        raise ValueError("segment.element_index must be int or null")
    return {
        "src_end": _normalize_endpoint(seg.get("src_end")),
        "dst_end": _normalize_endpoint(seg.get("dst_end")),
        "precision": precision,
        "literal_bits": literal_bits,
        "element_index": element_index,
    }


def _normalize_segments(segments: object) -> list[dict[str, Any]]:
    if not isinstance(segments, (list, tuple)):
        raise ValueError("segments must be a list")
    return [_normalize_segment(s) for s in segments]


def _normalize_reason(reason: object) -> str | None:
    if reason is None:
        return None
    return _require_enum(reason, "reason_kind", REASON_KINDS)


def _normalize_location(location: object) -> dict[str, Any] | None:
    if location is None:
        return None
    if not isinstance(location, dict):
        raise ValueError("source_location must be an object or null")
    out: dict[str, Any] = {}
    for key in ("file", "line_start", "line_end", "column"):
        value = location.get(key)
        if key == "file":
            if value is not None and not isinstance(value, str):
                raise ValueError("source_location.file must be string or null")
            out[key] = value
        else:
            if value is not None and type(value) is not int:
                raise ValueError(f"source_location.{key} must be int or null")
            out[key] = value
    return out


def _normalize_array(array: object) -> dict[str, Any] | None:
    if array is None:
        return None
    if not isinstance(array, dict):
        raise ValueError("array must be an object or null")
    lower = array.get("lower")
    upper = array.get("upper")
    count = array.get("count")
    direction = array.get("direction")
    index = array.get("index")
    for name, value in (("lower", lower), ("upper", upper), ("count", count)):
        if type(value) is not int:
            raise ValueError(f"array.{name} must be int")
    if not isinstance(direction, str):
        raise ValueError("array.direction must be a string")
    if index is not None and type(index) is not int:
        raise ValueError("array.index must be int or null")
    return {"lower": lower, "upper": upper, "count": count,
            "direction": direction, "index": index}


# ---------------------------------------------------------------------------
# Strict deserialization
# ---------------------------------------------------------------------------


def record_from_dict(data: object) -> ConnectionRecord:
    """Parse a serialized record; malformed data raises ``ValueError``."""
    if not isinstance(data, dict):
        raise ValueError("connection record must be an object")
    declared_id = data.get("record_id")
    if not isinstance(declared_id, str) or not declared_id:
        raise ValueError("record_id must be a non-empty string")
    if data.get("schema") != SCHEMA:
        raise ValueError(f"unsupported connection record schema {data.get('schema')!r}")
    record = make_connection_record(
        instance_path=data.get("instance_path"),
        port_name=data.get("port_name"),
        port_node_id=data.get("port_node_id"),
        direction=data.get("direction"),
        role=data.get("role"),
        port_layout=data.get("port_layout"),
        parent_endpoint=data.get("parent_endpoint"),
        port_endpoint=data.get("port_endpoint"),
        segments=data.get("segments"),
        whole_status=data.get("whole_status"),
        bit_map_status=data.get("bit_map_status"),
        reason_kind=data.get("reason_kind"),
        dependencies=data.get("dependencies"),
        source_expr_kind=data.get("source_expr_kind"),
        source_location=data.get("source_location"),
        array=data.get("array"),
    )
    if record.record_id != declared_id:
        raise ValueError(
            f"record_id mismatch: declared {declared_id!r} != recomputed "
            f"{record.record_id!r}")
    return record


def record_from_fields(data: dict[str, Any]) -> ConnectionRecord:
    """Rebuild from an in-memory payload that already contains ``record_id``."""
    return record_from_dict(data)


# ---------------------------------------------------------------------------
# Graph-level table + ephemeral indexes
# ---------------------------------------------------------------------------


class ConnectionRecordTable:
    """Graph-level ``connection_records`` store with rebuilt lookup indexes.

    The serialized form is just a list sorted by ``record_id``; indexes are
    ephemeral and rebuilt on load/cache hydrate.  Differing records that share
    ``(instance_path, port_name)`` are retained and marked conflict by
    ``by_port`` -- never first/last resolution.
    """

    def __init__(self) -> None:
        self._by_id: dict[str, ConnectionRecord] = {}
        self._by_port: dict[tuple[str, str], list[ConnectionRecord]] = {}
        self._by_node: dict[str, list[str]] = {}
        self._by_edge: dict[str, list[str]] = {}
        self._conflicts: set[tuple[str, str]] = set()

    def add(self, record: ConnectionRecord) -> None:
        if record.record_id in self._by_id:
            # Identical content hash -> idempotent merge (double extraction).
            return
        self._by_id[record.record_id] = record
        port_key = (record.instance_path, record.port_name)
        self._by_port.setdefault(port_key, []).append(record)
        if len(self._by_port[port_key]) > 1:
            self._conflicts.add(port_key)
        for node_id in self._record_node_ids(record):
            self._by_node.setdefault(node_id, []).append(record.record_id)

    def add_serialized(self, data: object) -> None:
        self.add(record_from_dict(data))

    def extend(self, records) -> None:
        for record in records:
            self.add(record)

    @staticmethod
    @staticmethod
    def _endpoint_ids(endpoint) -> set[str]:
        ids: set[str] = set()
        if not endpoint:
            return ids
        if endpoint.get("id"):
            ids.add(str(endpoint["id"]))
        if endpoint.get("signal_id"):
            ids.add(str(endpoint["signal_id"]))
        return ids

    @staticmethod
    def _record_node_ids(record: ConnectionRecord) -> set[str]:
        ids: set[str] = {record.port_node_id}
        ids |= ConnectionRecordTable._endpoint_ids(record.parent_endpoint)
        ids |= ConnectionRecordTable._endpoint_ids(record.port_endpoint)
        for seg in record.segments:
            ids |= ConnectionRecordTable._endpoint_ids(seg.get("src_end"))
            ids |= ConnectionRecordTable._endpoint_ids(seg.get("dst_end"))
        ids |= set(record.dependencies)
        return ids

    def records(self) -> list[ConnectionRecord]:
        return [self._by_id[rid] for rid in sorted(self._by_id)]

    def get(self, record_id: str) -> ConnectionRecord | None:
        return self._by_id.get(record_id)

    def for_port(self, instance_path: str, port_name: str) -> list[ConnectionRecord]:
        return list(self._by_port.get((instance_path, port_name), ()))

    def for_port_node(self, node_id: str) -> list[ConnectionRecord]:
        return [self._by_id[rid] for rid in self._by_node.get(node_id, ())]

    def record_ids_for_node(self, node_id: str) -> list[str]:
        return list(self._by_node.get(node_id, ()))

    def is_conflict(self, instance_path: str, port_name: str) -> bool:
        return (instance_path, port_name) in self._conflicts

    def conflict_ids(self, instance_path: str, port_name: str) -> list[str]:
        return sorted(r.record_id for r in self.for_port(instance_path, port_name))

    def keep(self, predicate) -> ConnectionRecordTable:
        """Return a new table containing only records accepted by predicate."""
        table = ConnectionRecordTable()
        for record in self.records():
            if predicate(record):
                table.add(record)
        return table

    def to_list(self) -> list[dict[str, Any]]:
        return [r.to_dict() for r in self.records()]

    def __len__(self) -> int:
        return len(self._by_id)
