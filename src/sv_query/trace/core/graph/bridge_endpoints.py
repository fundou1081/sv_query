"""P215.4d bridge CONNECTION endpoint provenance (Phase 0B schema only).

This is a 4d-local prerequisite helper: it records the typed endpoints of a
bridge CONNECTION edge.  It is **not** a port/instance connection producer
(that is P215.4e); Phase 3's bridge builder consumes this schema without
changing the 4d bridge contract.  Endpoints are declared ``BitRef``/
``RangeRef`` pairs, never recovered from node-id strings.
"""
from __future__ import annotations

from dataclasses import dataclass

from .endpoints import BitRef, EdgeEnd, RangeRef

BRIDGE_ENDPOINT_SCHEMA = "p215.4d-bridge-endpoint-v1"


@dataclass(frozen=True)
class BridgeEndpointPair:
    """One declared bridge step: a source endpoint mapped to a destination one."""

    src: EdgeEnd
    dst: EdgeEnd

    def __post_init__(self) -> None:
        for end in (self.src, self.dst):
            if not isinstance(end, (BitRef, RangeRef)):
                raise ValueError(
                    "BridgeEndpointPair endpoints must be BitRef/RangeRef")

    def to_dict(self) -> dict:
        return {
            "schema": BRIDGE_ENDPOINT_SCHEMA,
            "src": _end_to_dict(self.src),
            "dst": _end_to_dict(self.dst),
        }

    @classmethod
    def from_dict(cls, data: dict) -> BridgeEndpointPair:
        if not isinstance(data, dict) or data.get("schema") != BRIDGE_ENDPOINT_SCHEMA:
            raise ValueError("BridgeEndpointPair: unsupported schema")
        return cls(_end_from_dict(data.get("src")),
                   _end_from_dict(data.get("dst")))


def _end_to_dict(end: EdgeEnd) -> dict:
    if isinstance(end, BitRef):
        return {"kind": "bit", "signal_id": end.signal_id, "index": end.index}
    if isinstance(end, RangeRef):
        return {"kind": "range", "signal_id": end.signal_id,
                "msb": end.msb, "lsb": end.lsb}
    raise ValueError("unsupported bridge endpoint")


def _end_from_dict(data: object) -> EdgeEnd:
    if not isinstance(data, dict):
        raise ValueError("bridge endpoint must be an object")
    kind = data.get("kind")
    if kind == "bit":
        return BitRef(str(data.get("signal_id", "")), int(data.get("index")))
    if kind == "range":
        return RangeRef(str(data.get("signal_id", "")),
                        int(data.get("msb")), int(data.get("lsb")))
    raise ValueError(f"unsupported bridge endpoint kind {kind!r}")
