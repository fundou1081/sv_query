"""P204.7.4 — instance-path configuration uses explicit context."""
from __future__ import annotations

from pathlib import Path

from sv_query.trace.core.builder.context import GraphBuildContext
from sv_query.trace.core.builder.passes.instances import (
    configure_instance_paths,
    find_target_top,
)
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]
INST = ROOT / "sim/tests/fixtures/golden_mini/inst_demo.sv"


def _tracer():
    return UnifiedTracer(files=[str(INST)], log_level="ERROR")


def test_instance_paths_are_context_driven_and_stable():
    tracer = _tracer()
    tracer.build_graph()
    adapter = tracer._get_adapter()
    ctx = GraphBuildContext(tracer.get_graph(), adapter)
    paths = configure_instance_paths(ctx)
    assert paths
    assert paths == configure_instance_paths(ctx)


def test_find_target_top_uses_adapter():
    tracer = _tracer()
    tracer.build_graph()
    adapter = tracer._get_adapter()
    top = find_target_top(adapter, "inst_demo")
    assert top is not None
