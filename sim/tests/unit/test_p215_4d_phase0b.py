"""P215.4d Phase 0B — typed-edge/driver-contract prerequisites.

Covers the M5 synthesized typed-edge contract writer, supported net-init
const/direct/expression contracts, unsupported net-init staying explicit
unknown (Q7), and the standalone bridge CONNECTION endpoint schema.
"""
from __future__ import annotations

from sv_query.trace.core.graph.bridge_endpoints import (
    BRIDGE_ENDPOINT_SCHEMA,
    BridgeEndpointPair,
)
from sv_query.trace.core.graph.endpoints import BitRef, RangeRef
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _driver_edges(graph, dst=None):
    for src, d in graph.edges():
        if dst is not None and d != dst:
            continue
        for edge in graph.get_edges(src, d):
            if edge.kind.name == "DRIVER":
                yield edge


def _outcome(graph, target):
    return SignalTracer(graph).trace_fanin_outcome(target)


# ---------------------------------------------------------------------------
# M5 synthesized typed edge contracts
# ---------------------------------------------------------------------------

def test_synthesized_typed_edges_have_complete_contracts():
    graph = _graph("module top(input logic [7:0] a, output logic [3:0] z);\n"
                   "  assign z = a[3:0];\nendmodule")
    typed = [e for e in _driver_edges(graph)
             if (e.extra or {}).get("typed_applicability_parent") is not None]
    assert typed
    for edge in typed:
        driver = get_resolved_driver(edge)
        assert driver is not None, edge
        assert driver.unsupported == "", edge
        assert (driver.refs or driver.constants), edge
        assert edge.src_end is not None and edge.dst_end is not None, edge


# ---------------------------------------------------------------------------
# Supported net-init shapes
# ---------------------------------------------------------------------------

def test_net_init_const_is_exact_literal_and_bits():
    graph = _graph("module top; wire [7:0] w = 8'hAA; assign y = w; endmodule")
    literal_edges = [e for e in _driver_edges(graph)
                     if e.dst == "top.w"]
    assert len(literal_edges) == 1
    driver = get_resolved_driver(literal_edges[0])
    assert driver is not None and driver.constants == ("8'd170",)
    whole = _outcome(graph, "top.w")
    assert [n.id for n in whole.nodes] == ["8'd170"]
    assert whole.unknown is None
    for bit, value in enumerate([0, 1, 0, 1, 0, 1, 0, 1]):
        bit_out = _outcome(graph, f"top.w[{bit}]")
        assert [n.id for n in bit_out.nodes] == [f"1'b{value}"], bit
        assert bit_out.unknown is None


def test_net_init_direct_copy_contract():
    graph = _graph("module top(input logic [7:0] a);\n"
                   "  wire [7:0] w = a;\nendmodule")
    edge = next(e for e in _driver_edges(graph) if e.dst == "top.w")
    driver = get_resolved_driver(edge)
    assert driver is not None
    assert driver.unsupported == ""
    assert [r.id for r in driver.refs] == ["top.a"]
    assert driver.direct_copy is True
    out = _outcome(graph, "top.w")
    assert [n.id for n in out.nodes] == ["top.a"]


def test_net_init_expression_whole_exact_bit_legacy_unknown():
    graph = _graph("module top(input logic [7:0] a);\n"
                   "  wire [7:0] v = a + 8'h1;\nendmodule")
    edge = next(e for e in _driver_edges(graph) if e.dst == "top.v")
    driver = get_resolved_driver(edge)
    assert driver is not None and driver.unsupported == ""
    whole = _outcome(graph, "top.v")
    assert [n.id for n in whole.nodes] == ["top.a"]
    assert whole.unknown is None
    bit = _outcome(graph, "top.v[0]")
    assert bit.nodes == ()
    assert bit.unknown is not None
    # Exact bit kind (legacy_expression_mapping with deps [top.a]) is pinned by
    # the Phase 1 target-fact projection.
    assert bit.unknown.kind in ("legacy_expression_mapping", "bit_node_missing")


# ---------------------------------------------------------------------------
# Unsupported net-init / Q7
# ---------------------------------------------------------------------------

def test_net_init_real_stays_contractless_and_unknown():
    graph = _graph("module top; real r; wire [7:0] w = r; endmodule")
    edge = next(e for e in _driver_edges(graph) if e.dst == "top.w")
    driver = get_resolved_driver(edge)
    assert driver is not None
    assert driver.unsupported == "missing_driver"
    assert driver.dst_ref is None and driver.refs == ()
    out = _outcome(graph, "top.w")
    assert out.nodes == ()
    assert out.unknown is not None
    assert out.unknown.kind == "missing_driver_contract"


def test_truly_undriven_input_is_exact_empty():
    graph = _graph("module top(input logic [7:0] a, output logic [7:0] y);\n"
                   "  assign y = a;\nendmodule")
    out = _outcome(graph, "top.a")
    assert out.nodes == ()
    assert out.unknown is None


# ---------------------------------------------------------------------------
# Standalone bridge endpoint schema round-trip (no producer yet)
# ---------------------------------------------------------------------------

def test_bridge_endpoint_schema_roundtrip():
    pair = BridgeEndpointPair(BitRef("top.u.y[0]", 0), BitRef("top.y[4]", 4))
    data = pair.to_dict()
    assert data["schema"] == BRIDGE_ENDPOINT_SCHEMA
    assert BridgeEndpointPair.from_dict(data) == pair
    rng = BridgeEndpointPair(RangeRef("top.a", 3, 0), RangeRef("top.y", 15, 12))
    assert BridgeEndpointPair.from_dict(rng.to_dict()) == rng
