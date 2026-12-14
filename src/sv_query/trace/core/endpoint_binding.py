"""Map resolved refs to typed graph endpoints.

This is the P213.2 bridge used by the assign extractor while the legacy string
projection remains the public behavior. The mapping is structural: it consumes
resolved select/index metadata and never parses node-id strings.

``EndpointBinding.coarse`` is True for unpacked element / dynamic-select
endpoints, which stay ``SignalRef`` + ``Precision.COARSE`` (see
docs/dev/P213_1_ENDPOINT_SCHEMA.md §3.2).
"""

from __future__ import annotations

from dataclasses import dataclass

from .graph.endpoints import BitRef, EdgeEnd, Precision, RangeRef, SignalRef
from .semantic.driver_contract import DriverRef


@dataclass(frozen=True)
class EndpointBinding:
    end: EdgeEnd
    coarse: bool


def is_dynamic_ref(ref: DriverRef) -> bool:
    """True for runtime-index refs; P213.2 deliberately leaves them untyped."""
    return ref.dynamic or bool(ref.select and ref.select[0] == "dynamic")


def binding_for_ref(ref: DriverRef, *, allow_collapsed: bool = False) -> EndpointBinding | None:
    """Return the typed endpoint for one resolved ref.

    Returns ``None`` when the ref cannot be represented without guessing
    (missing id/base, or an unknown select kind). It never falls back to a
    string-derived endpoint.
    """
    if not ref.id:
        return None
    if ref.array_element or ref.dynamic:
        return EndpointBinding(SignalRef(ref.id), True)
    if ref.select is not None and ref.packed_dims > 1:
        # An index on a multidimensional packed value selects an element,
        # not a bit; element-aware identity is P215.3.2e, so stay coarse.
        return EndpointBinding(SignalRef(ref.id), True)
    if ref.select is None:
        # A direct bare ref must have a resolved base matching its id.
        # Non-direct expressions may have a collapsed layout (e.g. concat);
        # allow_collapsed keeps their canonical node id as an explicit
        # coarse endpoint instead of guessing a base.
        if not allow_collapsed and (not ref.base_id or ref.base_id != ref.id):
            return None
        return EndpointBinding(SignalRef(ref.id), False)
    return _binding_for_select(ref, ref.select)


def _binding_for_select(
        ref: DriverRef, select: tuple[str, int | None, int | None],
) -> EndpointBinding | None:
    kind, msb, lsb = select
    if kind == "dynamic":
        return EndpointBinding(SignalRef(ref.id), True)
    if kind == "element":
        return EndpointBinding(SignalRef(ref.id), True)
    if not ref.base_id:
        return None
    if kind == "bit" and msb is not None:
        return EndpointBinding(BitRef(ref.base_id, msb), False)
    if kind == "range" and msb is not None and lsb is not None:
        return EndpointBinding(RangeRef(ref.base_id, msb, lsb), False)
    return None


def edge_precision(src: EndpointBinding, dst: EndpointBinding, *,
                   direct_copy: bool) -> Precision:
    """Classify the edge-level projection.

    ``COARSE`` whenever the edge is not a direct single-ref copy or either end
    is an unpacked/dynamic endpoint. ``BIT`` when either end has bit-level
    identity; otherwise ``BUS`` (whole declared signals).
    """
    if not direct_copy or src.coarse or dst.coarse:
        return Precision.COARSE
    if isinstance(src.end, (BitRef, RangeRef)) or isinstance(dst.end, (BitRef, RangeRef)):
        return Precision.BIT
    return Precision.BUS
