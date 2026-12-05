"""P204.7.4 — interface bridge/modport domain uses explicit context."""
from __future__ import annotations

from pathlib import Path

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.interface import (
    bridge_interface_member_signals,
    set_interface_modport_dirs,
)
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]
IFACE = ROOT / "sim/tests/fixtures/json_contract/iface.sv"


def _tracer():
    return UnifiedTracer(files=[str(IFACE)], log_level="ERROR")


def test_interface_passes_are_idempotent_and_context_driven():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    before = graph.number_of_nodes(), graph.number_of_edges()
    ctx = GraphBuildContext(graph, tracer._get_adapter())
    bridge_interface_member_signals(ctx)
    bridge_interface_member_signals(ctx)
    set_interface_modport_dirs(ctx)
    set_interface_modport_dirs(ctx)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


def test_interface_modport_direction_is_materialized():
    tracer = _tracer()
    tracer.build_graph()
    graph = tracer.get_graph()
    assert any(node.modport_dir for nid in graph.nodes()
               if (node := graph.get_node(nid)) is not None)
