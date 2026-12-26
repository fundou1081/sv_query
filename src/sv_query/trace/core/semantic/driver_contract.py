"""P212.2 — typed driver descriptor carried on TraceEdge.extra.

No extractor is wired to this contract yet. The serializer already preserves
JSON-safe `edge.extra`, so snapshot round-trip needs no schema fork.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .scope_resolver import RefMeta, ResolvedExpr


@dataclass(frozen=True)
class DriverRef:
    id: str
    base_id: str = ""
    width: tuple[int, int] | None = None
    signed: bool | None = None
    array_element: bool = False
    dynamic: bool = False
    select: tuple[str, int | None, int | None] | None = None
    packed_dims: int = 1

    @classmethod
    def from_meta(cls, meta: RefMeta) -> DriverRef:
        select = None
        if meta.select is not None:
            select = (meta.select.kind, meta.select.msb, meta.select.lsb)
        return cls(id=meta.id, base_id=meta.base_id, width=meta.width,
                   signed=meta.signed, array_element=meta.array_element,
                   dynamic=meta.dynamic, select=select,
                   packed_dims=meta.packed_dims)

    @classmethod
    def from_node_fact(cls, *, node_id: str, base_id: str = "",
                       width: tuple[int, int] | None = None,
                       signed: bool | None = None,
                       array_element: bool,
                       select: tuple[str, int | None, int | None] | None,
                       packed_dims: int,
                       dynamic: bool = False) -> DriverRef:
        """Node-only fact factory; select/packed_dims/array_element are explicit.

        The keyword-only, no-default shape prevents the manual-construction field
        loss (packed_dims silently defaulting to 1) tracked for 3.2e-2.

        Reserved: this factory is exercised by the 3.2e-1 round-trip test but is
        not yet a live producer.  3.2e-2 wires the always/function/struct
        node-only facts to it; do not delete it as unused before then.
        """
        return cls(id=node_id, base_id=base_id or node_id, width=width,
                   signed=signed, array_element=array_element, dynamic=dynamic,
                   select=select, packed_dims=packed_dims)

    def to_dict(self) -> dict[str, Any]:
        data = {
            "id": self.id,
            "base_id": self.base_id,
            "width": list(self.width) if self.width else None,
            "signed": self.signed,
            "array_element": self.array_element,
            "dynamic": self.dynamic,
            "select": list(self.select) if self.select else None,
        }
        # P215.3.2e: remaining packed dims 0/2+ must survive round-trip; 0 is a
        # real value (a bit select), not the absent-field default.
        if self.packed_dims != 1:
            data["packed_dims"] = self.packed_dims
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DriverRef:
        width = data.get("width")
        select = data.get("select")
        return cls(
            id=str(data.get("id", "")),
            base_id=str(data.get("base_id", "")),
            width=(int(width[0]), int(width[1])) if width else None,
            signed=data.get("signed"),
            array_element=bool(data.get("array_element", False)),
            dynamic=bool(data.get("dynamic", False)),
            select=(str(select[0]), select[1], select[2]) if select else None,
            packed_dims=int(data.get("packed_dims", 1)),
        )


@dataclass(frozen=True)
class ResolvedDriver:
    dst: str
    dst_ref: DriverRef | None = None
    refs: tuple[DriverRef, ...] = ()
    constants: tuple[str, ...] = ()
    condition: str = ""
    source_text: str = ""
    direct_copy: bool = False
    unsupported: str = ""
    segments: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    @classmethod
    def from_expr(cls, dst: str, resolved: ResolvedExpr,
                  *, direct_copy: bool = False) -> ResolvedDriver:
        return cls(
            dst=dst,
            dst_ref=None,
            refs=tuple(DriverRef.from_meta(m) for m in resolved.ref_meta),
            constants=tuple(resolved.constants),
            condition=resolved.condition,
            source_text=resolved.source_text,
            direct_copy=direct_copy,
        )

    def to_dict(self) -> dict[str, Any]:
        data = {
            "dst": self.dst,
            "dst_ref": self.dst_ref.to_dict() if self.dst_ref else None,
            "refs": [r.to_dict() for r in self.refs],
            "constants": list(self.constants),
            "condition": self.condition,
            "source_text": self.source_text,
            "direct_copy": self.direct_copy,
            "segments": [dict(s) for s in self.segments],
        }
        if self.unsupported:
            data["unsupported"] = self.unsupported
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResolvedDriver:
        return cls(
            dst=str(data.get("dst", "")),
            dst_ref=(DriverRef.from_dict(data["dst_ref"])
                     if data.get("dst_ref") else None),
            refs=tuple(DriverRef.from_dict(r) for r in data.get("refs") or []),
            constants=tuple(str(c) for c in data.get("constants") or []),
            condition=str(data.get("condition", "")),
            source_text=str(data.get("source_text", "")),
            direct_copy=bool(data.get("direct_copy", False)),
            unsupported=str(data.get("unsupported", "")),
            segments=tuple(dict(s) for s in data.get("segments") or []),
        )


def attach_resolved_driver(edge: Any, driver: ResolvedDriver) -> None:
    edge.extra["resolved_driver"] = driver.to_dict()
    edge._resolved_driver_obj = driver


def get_resolved_driver(edge: Any) -> ResolvedDriver | None:
    cached = getattr(edge, "_resolved_driver_obj", None)
    if cached is not None:
        return cached
    data = (getattr(edge, "extra", None) or {}).get("resolved_driver")
    if not isinstance(data, dict):
        return None
    driver = ResolvedDriver.from_dict(data)
    edge._resolved_driver_obj = driver
    return driver
