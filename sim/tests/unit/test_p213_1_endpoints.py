"""P213.1 — typed graph endpoint schema."""
from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from sv_query.trace.core.graph.endpoints import (
    BitRef,
    LiteralRef,
    Precision,
    RangeRef,
    RepeatRef,
    SignalRef,
    edge_end_from_dict,
    edge_end_to_dict,
    precision_from_value,
    precision_to_value,
)
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)


def _edge(src="top.a[3]", dst="top.y[3]", **kwargs) -> TraceEdge:
    return TraceEdge(src=src, dst=dst, kind=EdgeKind.DRIVER, **kwargs)


def _graph_with_endpoints() -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.a", name="a", module="top", kind=NodeKind.SIGNAL, width=(7, 0),
    ))
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL, width=(7, 0),
    ))
    graph.add_trace_edge(_edge(
        src_end=BitRef("top.a", 3),
        dst_end=BitRef("top.y", 3),
        precision=Precision.BIT,
    ))
    graph.add_trace_edge(_edge(
        src="top.a", dst="top.y",
        src_end=RangeRef("top.a", 7, 4),
        dst_end=SignalRef("top.y"),
        precision=Precision.BUS,
    ))
    return graph


@pytest.mark.parametrize(("end", "field"), [
    (SignalRef("top.a"), "id"),
    (BitRef("top.a", 3), "index"),
    (RangeRef("top.a", 7, 4), "msb"),
    (LiteralRef("8'd0"), "text"),
    (RepeatRef("top.a", 3, 0, 2), "count"),
])
def test_endpoint_types_are_frozen(end, field):
    with pytest.raises(FrozenInstanceError):
        setattr(end, field, "changed")


def test_range_ref_width_uses_declared_bounds():
    assert RangeRef("top.a", 7, 0).width == 8
    assert RangeRef("top.a", 0, 7).width == 8


def test_precision_values():
    assert {p.value for p in Precision} == {"bit", "bus", "coarse"}
    assert Precision("bit") is Precision.BIT


def test_signal_ref_roundtrip():
    end = SignalRef("top.a")
    assert edge_end_from_dict(edge_end_to_dict(end)) == end


def test_bit_ref_roundtrip():
    end = BitRef("top.a", 3)
    assert edge_end_from_dict(edge_end_to_dict(end)) == end


def test_range_ref_roundtrip():
    end = RangeRef("top.a", 7, 4)
    assert edge_end_from_dict(edge_end_to_dict(end)) == end


def test_literal_ref_roundtrip():
    end = LiteralRef("8'd0")
    assert edge_end_from_dict(edge_end_to_dict(end)) == end


def test_repeat_ref_roundtrip():
    end = RepeatRef("top.a", 3, 0, 2)
    assert edge_end_from_dict(edge_end_to_dict(end)) == end
    assert end.width == 8
    assert RepeatRef("top.a", 0, 3, 2).width == 8


def test_endpoint_dict_kinds():
    assert edge_end_to_dict(SignalRef("top.a")) == {
        "kind": "signal", "id": "top.a",
    }
    assert edge_end_to_dict(BitRef("top.a", 3)) == {
        "kind": "bit", "signal_id": "top.a", "index": 3,
    }
    assert edge_end_to_dict(RangeRef("top.a", 7, 4)) == {
        "kind": "range", "signal_id": "top.a", "msb": 7, "lsb": 4,
    }
    assert edge_end_to_dict(LiteralRef("8'd0")) == {
        "kind": "literal", "text": "8'd0",
    }
    assert edge_end_to_dict(RepeatRef("top.a", 3, 0, 2)) == {
        "kind": "repeat", "signal_id": "top.a",
        "msb": 3, "lsb": 0, "count": 2,
    }


def test_null_endpoint_is_none():
    assert edge_end_to_dict(None) is None
    assert edge_end_from_dict(None) is None


def test_unknown_endpoint_kind_is_explicit_error():
    with pytest.raises(ValueError, match="unknown endpoint kind"):
        edge_end_from_dict({"kind": "element", "signal_id": "top.a"})


@pytest.mark.parametrize("payload", [
    {"kind": "signal"},
    {"kind": "bit", "signal_id": "top.a"},
    {"kind": "range", "signal_id": "top.a", "msb": 7},
    {"kind": "literal"},
    {"kind": "repeat", "signal_id": "top.a", "msb": 3, "lsb": 0},
])
def test_missing_endpoint_key_is_explicit_error(payload):
    with pytest.raises(ValueError, match="missing required endpoint key"):
        edge_end_from_dict(payload)


@pytest.mark.parametrize("payload", [
    {"kind": "bit", "signal_id": "top.a", "index": "3"},
    {"kind": "bit", "signal_id": "top.a", "index": True},
    {"kind": "range", "signal_id": "top.a", "msb": "7", "lsb": 4},
    {"kind": "range", "signal_id": "top.a", "msb": 7, "lsb": False},
])
def test_wrong_endpoint_type_is_explicit_error(payload):
    with pytest.raises(ValueError, match="must be an int"):
        edge_end_from_dict(payload)


@pytest.mark.parametrize("payload", [
    {"kind": "signal", "id": ""},
    {"kind": "bit", "signal_id": "", "index": 3},
    {"kind": "range", "signal_id": "", "msb": 7, "lsb": 4},
    {"kind": "literal", "text": ""},
    {"kind": "repeat", "signal_id": "", "msb": 3, "lsb": 0, "count": 2},
])
def test_empty_signal_id_is_explicit_error(payload):
    with pytest.raises(ValueError, match="non-empty string"):
        edge_end_from_dict(payload)


@pytest.mark.parametrize("count", [0, -1])
def test_repeat_count_must_be_positive(count):
    with pytest.raises(ValueError, match="count must be > 0"):
        RepeatRef("top.a", 3, 0, count)


@pytest.mark.parametrize("payload", [[], "top.a", 3])
def test_non_object_endpoint_is_explicit_error(payload):
    with pytest.raises(ValueError, match="object or null"):
        edge_end_from_dict(payload)


def test_unknown_endpoint_precision_is_explicit_error():
    with pytest.raises(ValueError, match="unknown precision"):
        precision_from_value("BIT")
    with pytest.raises(ValueError, match="unknown precision"):
        precision_from_value("foo")
    with pytest.raises(ValueError, match="string or null"):
        precision_from_value(1)


def test_precision_roundtrip():
    assert precision_to_value(None) is None
    assert precision_to_value(Precision.COARSE) == "coarse"
    assert precision_from_value(None) is None
    assert precision_from_value("coarse") is Precision.COARSE
    with pytest.raises(TypeError):
        precision_to_value("coarse")


def test_trace_edge_endpoint_defaults():
    edge = _edge()
    assert edge.src_end is None
    assert edge.dst_end is None
    assert edge.precision is None


def test_graph_roundtrip_preserves_endpoints():
    graph = _graph_with_endpoints()
    restored = SignalGraph.from_dict(graph.to_dict())

    bit_edge = restored.get_edge("top.a[3]", "top.y[3]")
    assert bit_edge.src_end == BitRef("top.a", 3)
    assert bit_edge.dst_end == BitRef("top.y", 3)
    assert bit_edge.precision is Precision.BIT

    bus_edge = restored.get_edge("top.a", "top.y")
    assert bus_edge.src_end == RangeRef("top.a", 7, 4)
    assert bus_edge.dst_end == SignalRef("top.y")
    assert bus_edge.precision is Precision.BUS


def test_snapshot_projection_always_has_endpoint_keys():
    graph = SignalGraph()
    graph.add_trace_edge(_edge(src="top.a", dst="top.y"))
    payload = graph.to_dict()["edges"][0]
    assert payload["src_end"] is None
    assert payload["dst_end"] is None
    assert payload["precision"] is None


def test_legacy_edge_dict_without_endpoint_keys_loads():
    data = _graph_with_endpoints().to_dict()
    for edge in data["edges"]:
        for key in ("src_end", "dst_end", "precision"):
            edge.pop(key, None)

    restored = SignalGraph.from_dict(data)
    for src, dst in (("top.a[3]", "top.y[3]"), ("top.a", "top.y")):
        edge = restored.get_edge(src, dst)
        assert edge.src_end is None
        assert edge.dst_end is None
        assert edge.precision is None


def test_malformed_endpoint_reports_edge_identity():
    data = SignalGraph().to_dict()
    data["nodes"] = []
    data["edges"] = [{
        "src": "top.a", "dst": "top.y", "kind": "DRIVER",
        "src_end": {"kind": "bit", "signal_id": "top.a"},
    }]
    with pytest.raises(ValueError, match=r"top\.a.*top\.y.*missing required"):
        SignalGraph.from_dict(data)


def test_malformed_precision_reports_edge_identity():
    for bad in ("unknown", "BIT"):
        data = SignalGraph().to_dict()
        data["nodes"] = []
        data["edges"] = [{
            "src": "top.a", "dst": "top.y", "kind": "DRIVER",
            "precision": bad,
        }]
        with pytest.raises(ValueError, match=r"top\.a.*top\.y.*unknown precision"):
            SignalGraph.from_dict(data)
