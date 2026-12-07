"""P208.2b — procedural loop variables are not runtime dynamic indexes."""
from __future__ import annotations

from types import SimpleNamespace

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.marking import (
    _collect_procedural_loop_vars,
    mark_dynamic_provenance,
)
from sv_query.trace.core.compiler import compile_sources
from sv_query.trace.core.graph.models import EdgeKind, NodeKind, SignalGraph, TraceEdge, TraceNode

SRC = """module top(
  input logic [7:0] a,
  input logic [1:0] idx,
  output logic y
);
  int outer;
  function automatic int f(input int x);
    int s;
    for (int k = 0; k < 4; k++) s = s + x;
    return s;
  endfunction
  always_comb begin
    for (int i = 0; i < 4; i++) y = a[i];
    for (outer = 0; outer < 4; outer++) y = a[outer];
    y = y ^ f(idx);
  end
endmodule
"""


def _root():
    _comp, root = compile_sources({"loop.sv": SRC})
    return root


def _graph(*ids: str) -> SignalGraph:
    graph = SignalGraph()
    for nid in ids:
        graph.add_trace_node(TraceNode(
            id=nid, name=nid.rsplit(".", 1)[-1], module="top",
            kind=NodeKind.SIGNAL, width=(7, 0)))
    return graph


def test_collects_procedural_loop_vars_only():
    paths = _collect_procedural_loop_vars(_root())
    assert "top.i" in paths
    assert "top.f.k" in paths
    assert "top.outer" not in paths  # for (outer=...) has loopVars=[]


def test_loop_index_is_not_a_dynamic_seed():
    graph = _graph("top.a", "top.i", "top.a[i]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.a[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="a[i]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=_root())))
    assert "top.y" not in graph._dynamic_nodes
    assert "top.a[i]" not in graph._dynamic_nodes


def test_external_loop_carried_value_stays_dynamic():
    graph = _graph("top.a", "top.outer", "top.a[outer]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.a[outer]", dst="top.y", kind=EdgeKind.DRIVER,
        expression="a[outer]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=_root())))
    assert "top.a[outer]" in graph._dynamic_nodes
    assert "top.y" in graph._dynamic_nodes


SHADOW_SRC = """module top(input logic [3:0] a, input logic [1:0] idx,
  output logic [3:0] q, output logic y);
  int i;
  always_comb begin
    for (int i = 0; i < 4; i++) q[i] = a[i];
    i = 4'(idx);
    y = q[i];
  end
endmodule
"""

RTBOUND_SRC = """module top(input logic [3:0] a, input logic [1:0] n,
  output logic [3:0] q, output logic y);
  always_comb begin
    y = 0;
    for (int i = 0; i < n; i++) begin
      q[i] = a[i];
      y = q[i];
    end
  end
endmodule
"""


def _root_for(src: str):
    _comp, root = compile_sources({"loop.sv": src})
    return root


def test_shadowed_loop_path_is_not_skipped():
    root = _root_for(SHADOW_SRC)
    assert "top.i" not in _collect_procedural_loop_vars(root)
    graph = _graph("top.q", "top.i", "top.q[i]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.q[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="q[i]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=root)))
    assert "top.y" in graph._dynamic_nodes
    assert "top.q[i]" in graph._dynamic_nodes


def test_runtime_loop_bound_is_not_skipped():
    root = _root_for(RTBOUND_SRC)
    assert "top.i" not in _collect_procedural_loop_vars(root)
    graph = _graph("top.q", "top.i", "top.n", "top.q[i]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.q[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="q[i]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=root)))
    assert "top.y" in graph._dynamic_nodes


PORT_SHADOW_SRC = """module top(input wire [1:0] i, input logic [3:0] a,
  output logic [3:0] q, output logic y);
  always_comb begin
    for (int i = 0; i < 4; i++) q[i] = a[i];
    y = q[i];
  end
endmodule
"""

INIT_SRC = """module top(input logic [1:0] s, input logic [3:0] a,
  output logic [3:0] q, output logic y);
  always_comb begin
    y = 0;
    for (int i = s; i < 4; i++) begin
      q[i] = a[i];
      y = q[i];
    end
  end
endmodule
"""


def test_port_net_shadow_is_not_skipped():
    root = _root_for(PORT_SHADOW_SRC)
    assert "top.i" not in _collect_procedural_loop_vars(root)
    graph = _graph("top.q", "top.i", "top.q[i]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.q[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="q[i]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=root)))
    assert "top.y" in graph._dynamic_nodes


def test_runtime_initializer_is_not_skipped():
    root = _root_for(INIT_SRC)
    assert "top.i" not in _collect_procedural_loop_vars(root)
    graph = _graph("top.q", "top.i", "top.s", "top.q[i]", "top.y")
    graph.add_trace_edge(TraceEdge(
        src="top.q[i]", dst="top.y", kind=EdgeKind.DRIVER, expression="q[i]"))
    mark_dynamic_provenance(GraphBuildContext(
        graph, adapter=SimpleNamespace(_root=root)))
    assert "top.y" in graph._dynamic_nodes


REASSIGN_SRC = """module top(input logic [1:0] n, input logic [3:0] a,
  output logic [3:0] q, output logic y);
  always_comb begin
    for (int i = 0; i < 4; i++) begin
      i = n;
      q[i] = a[i];
      y = q[i];
    end
  end
endmodule
"""


def test_body_reassignment_is_not_skipped():
    root = _root_for(REASSIGN_SRC)
    assert "top.i" not in _collect_procedural_loop_vars(root)
