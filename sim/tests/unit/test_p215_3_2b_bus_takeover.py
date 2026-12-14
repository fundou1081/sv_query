"""P215.3.2b — class 1: direct non-port equal-width BUS copies are typed."""
from __future__ import annotations

from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes import bit_expansion
from sv_query.trace.core.builder.passes.cutover_contract import is_target_edge
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.graph.endpoints import Precision
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.unified_tracer import UnifiedTracer


def _build(monkeypatch, src: str, *, legacy: bool = False):
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_target_edges", lambda graph: 0)
        monkeypatch.setattr(bit_expansion, "is_target_edge",
                            lambda graph, edge: False)
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _bus_edge(graph, src: str, dst: str):
    for edge in graph.get_edges(src, dst):
        if edge.kind == EdgeKind.DRIVER:
            return edge
    raise AssertionError(f"missing driver {src} -> {dst}")


def _bit_edges(graph) -> set[tuple[str, str]]:
    return {
        (src, dst)
        for src, dst in graph.edges()
        for edge in graph.get_edges(src, dst)
        if edge.kind == EdgeKind.DRIVER
        and edge.precision not in (Precision.BUS, Precision.COARSE)
        and ("[" in src or "[" in dst)
    }


INTERNAL = """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule"""


def test_internal_bus_copy_is_target_and_expands_bits(monkeypatch):
    """Class 1: the BUS edge is typed and produces 8 bit edges."""
    graph = _build(monkeypatch, INTERNAL)
    edge = _bus_edge(graph, "top.a", "top.b")
    assert edge.precision is Precision.BUS
    assert is_target_edge(graph, edge)
    assert graph.get_node("top.b").width == (7, 0)
    assert graph.get_node("top.b").is_signed is False
    assert _bit_edges(graph) == {
        (f"top.a[{i}]", f"top.b[{i}]") for i in range(8)
    }


def test_legacy_producer_emits_no_bits_for_whole_bus(monkeypatch):
    """Non-tautology check: disabling the typed producer gives the old graph."""
    graph = _build(monkeypatch, INTERNAL, legacy=True)
    assert _bit_edges(graph) == set()


def test_port_bus_copy_stays_legacy(monkeypatch):
    """Port/whole-bus CONNECTION stays coarse by contract."""
    src = """module top(input logic [7:0] a, output logic [7:0] y);
  assign y = a;
endmodule"""
    graph = _build(monkeypatch, src)
    edge = _bus_edge(graph, "top.a", "top.y")
    assert edge.precision is Precision.BUS
    assert not is_target_edge(graph, edge)
    assert _bit_edges(graph) == set()


def test_noncontinuous_extension_and_truncation_stay_legacy(monkeypatch):
    """Class 1 is continuous, direct, equal-width only."""
    always_src = """module top();
  logic [7:0] a, b;
  always_comb b = a;
endmodule"""
    graph = _build(monkeypatch, always_src)
    assert not is_target_edge(graph, _bus_edge(graph, "top.a", "top.b"))
    assert _bit_edges(graph) == set()

    ext_src = """module top();
  logic [3:0] a;
  logic [7:0] b;
  assign b = a;
endmodule"""
    graph = _build(monkeypatch, ext_src)
    assert not is_target_edge(graph, _bus_edge(graph, "top.a", "top.b"))
    assert _bit_edges(graph) == set()

    trunc_src = """module top();
  logic [7:0] a;
  logic [3:0] b;
  assign b = a;
endmodule"""
    graph = _build(monkeypatch, trunc_src)
    assert not is_target_edge(graph, _bus_edge(graph, "top.a", "top.b"))
    assert _bit_edges(graph) == set()


CASE = """module top #(parameter logic [1:0] SEL = 2'd2) ();
  generate case (SEL)
    2'd0: begin : c0 logic [4:0] a, b; assign b = a; end
    2'd2: begin : c2 logic [4:0] a, b; assign b = a; end
    default: begin : cd logic [4:0] a, b; assign b = a; end
  endcase
endgenerate
endmodule"""


def test_generate_case_whole_bus_is_typed(monkeypatch):
    """P2-2: the active generate-case whole-bus copy is class 1 target."""
    graph = _build(monkeypatch, CASE)
    edge = _bus_edge(graph, "top.c2.a", "top.c2.b")
    assert is_target_edge(graph, edge)
    assert graph.get_node("top.c2.a").width == (4, 0)
    assert _bit_edges(graph) == {
        (f"top.c2.a[{i}]", f"top.c2.b[{i}]") for i in range(5)
    }
    assert graph.get_node("top.c0.a") is None
    assert graph.get_node("top.cd.a") is None


def test_bus_takeover_is_deterministic(monkeypatch):
    """Two builds of the same class-1 input produce identical bit edges."""
    first = _build(monkeypatch, INTERNAL)
    second = _build(monkeypatch, INTERNAL)
    assert first.number_of_nodes() == second.number_of_nodes()
    assert first.number_of_edges() == second.number_of_edges()
    assert _bit_edges(first) == _bit_edges(second)


MULTIDIM = """module top();
  logic [15:0] a;
  logic [1:0][7:0] p;
  logic [7:0] y;
  assign p = a;
  assign y = p[0];
endmodule"""


def test_multidim_whole_copy_is_explicitly_not_expanded(monkeypatch):
    """P1 regression: element indices must not become flat bit identities."""
    graph = _build(monkeypatch, MULTIDIM)
    edge = _bus_edge(graph, "top.a", "top.p")
    assert not is_target_edge(graph, edge)
    assert compile_edge(graph, edge) == []
    assert _bit_edges(graph) == set()


def test_multidim_element_select_stays_coarse(monkeypatch):
    """P1 regression: p[0] is an element, so its driver must stay coarse."""
    tracer = UnifiedTracer(sources={"t.sv": MULTIDIM}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    element_edges = [
        edge
        for src, dst in graph.edges()
        if dst == "top.y"
        for edge in graph.get_edges(src, dst)
        if edge.kind == EdgeKind.DRIVER
    ]
    assert len(element_edges) == 1
    assert element_edges[0].precision is Precision.COARSE
    ids = {node.id for node in tracer.trace_fanin("top.p[0]")}
    assert "top.a" in ids
    assert "top.a[0]" not in ids


def test_multidim_cross_shape_copy_is_not_expanded(monkeypatch):
    """P1 regression: [3:0][3:0] -> [1:0][7:0] has no flat bit mapping."""
    src = """module top();
  logic [3:0][3:0] p1;
  logic [1:0][7:0] p2;
  assign p2 = p1;
endmodule"""
    graph = _build(monkeypatch, src)
    edge = _bus_edge(graph, "top.p1", "top.p2")
    assert not is_target_edge(graph, edge)
    assert compile_edge(graph, edge) == []
    assert _bit_edges(graph) == set()


STRUCT = """typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top();
  a_t p1;
  b_t p2;
  assign p2 = p1;
endmodule"""


def test_packed_struct_whole_copy_is_class_one(monkeypatch):
    """Packed struct whole-variable copy is a BUS copy; member layout stays."""
    graph = _build(monkeypatch, STRUCT)
    edge = _bus_edge(graph, "top.p1", "top.p2")
    assert is_target_edge(graph, edge)
    assert _bit_edges(graph) == {
        (f"top.p1[{i}]", f"top.p2[{i}]") for i in range(16)
    }
    assert graph.get_edge("top.p1.data", "top.p2.other") is not None
    assert graph.get_edge("top.p1.other", "top.p2.data") is not None


def test_multidim_reverse_and_same_shape_copies_are_not_expanded(monkeypatch):
    """Both copy directions and same-shape 2D copies have no flat identity."""
    src = """module top();
  logic [15:0] a;
  logic [1:0][7:0] p, q;
  assign p = a;
  assign a = p;
  assign q = p;
endmodule"""
    graph = _build(monkeypatch, src)
    for left, right in (("top.a", "top.p"), ("top.p", "top.a"),
                        ("top.p", "top.q")):
        edge = _bus_edge(graph, left, right)
        assert not is_target_edge(graph, edge)
        assert compile_edge(graph, edge) == []
    assert _bit_edges(graph) == set()


def test_three_dimensional_whole_copy_is_not_expanded(monkeypatch):
    """A 3D packed whole variable is refused, not flattened to 64 bits."""
    src = """module top();
  logic [31:0] a;
  logic [1:0][1:0][7:0] q;
  assign q = a;
  assign a = q;
endmodule"""
    graph = _build(monkeypatch, src)
    for left, right in (("top.a", "top.q"), ("top.q", "top.a")):
        edge = _bus_edge(graph, left, right)
        assert not is_target_edge(graph, edge)
        assert compile_edge(graph, edge) == []
    assert _bit_edges(graph) == set()


UNION = """typedef union packed {
  logic [15:0] word;
  logic [1:0][7:0] pair;
} u_t;
module top();
  u_t p1;
  u_t p2;
  assign p2 = p1;
endmodule"""


def test_packed_union_whole_copy_is_class_one(monkeypatch):
    """Packed union whole-variable copies are identity BUS copies too."""
    graph = _build(monkeypatch, UNION)
    edge = _bus_edge(graph, "top.p1", "top.p2")
    assert is_target_edge(graph, edge)
    assert _bit_edges(graph) == {
        (f"top.p1[{i}]", f"top.p2[{i}]") for i in range(16)
    }
