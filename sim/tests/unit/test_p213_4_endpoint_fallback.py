"""P213.4.1/P215.4c — query-time endpoint recompile fallback removed.

The old endpoint_fallback module consulted the endpoint compiler at query time.
P215.4c deletes it: missing bit targets return explicit unknown only.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.graph.endpoints import Precision, RangeRef, SignalRef
from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.core.semantic.driver_contract import (
    DriverRef,
    ResolvedDriver,
    attach_resolved_driver,
)
from sv_query.trace.core.snapshot_manager import SnapshotManager

ROOT = Path(__file__).resolve().parents[3]


def _graph(*, typed: bool = True) -> SignalGraph:
    graph = SignalGraph()
    for node in (
        TraceNode(id="top.a", name="a", module="top", kind=NodeKind.SIGNAL,
                  width=(3, 0)),
        TraceNode(id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
                  width=(7, 0)),
        TraceNode(id="top.a[0]", name="a[0]", module="top",
                  kind=NodeKind.SIGNAL, width=(0, 0), parent="top.a",
                  parent_bit_start=0, parent_bit_end=0, bit_range='[0]'),
        TraceNode(id="top.y[0]", name="y[0]", module="top",
                  kind=NodeKind.SIGNAL, width=(0, 0), parent="top.y",
                  parent_bit_start=0, parent_bit_end=0, bit_range='[0]'),
    ):
        graph.add_trace_node(node)
    if typed:
        edge = TraceEdge(
            src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
            precision=Precision.BIT,
            src_end=RangeRef("top.a", 3, 0),
            dst_end=SignalRef("top.y"))
        attach_resolved_driver(edge, ResolvedDriver(
            dst="top.y", direct_copy=True,
            refs=(DriverRef(id="top.a", base_id="top.a", width=(3, 0),
                            signed=False),)))
        graph.add_trace_edge(edge)
    return graph


def test_missing_bit_target_is_explicit_unknown_no_recompile():
    tracer = SignalTracer(_graph())
    outcome = tracer.trace_fanin_outcome("top.y[3]", depth=1)
    assert outcome.nodes == ()
    assert outcome.unknown is not None
    assert outcome.unknown.kind == "bit_node_missing"
    assert tracer.trace_fanin("top.y[3]", depth=1) == []
    assert not hasattr(tracer, "last_endpoint_fallback")


def test_missing_bit_fanout_is_explicit_unknown():
    tracer = SignalTracer(_graph())
    outcome = tracer.trace_fanout_outcome("top.a[3]", depth=1)
    assert outcome.nodes == ()
    assert outcome.unknown is not None
    assert outcome.unknown.kind == "bit_node_missing"


def test_no_query_module_calls_endpoint_compiler():
    for rel in (ROOT / "src/sv_query").rglob("*.py"):
        if "core/query" not in rel.as_posix():
            continue
        text = rel.read_text(encoding="utf-8")
        assert "endpoint_fallback" not in text, rel
        assert "compile_graph" not in text, rel


def test_cli_missing_bit_snapshot_explicit_unknown(tmp_path):
    snaps = tmp_path / "snaps"
    data = _graph(typed=False).to_dict()
    data["module_graph"] = {"module_ports": {}, "instances": {}}
    SnapshotManager(str(snaps)).save("p2134", data, files=["t.sv"])
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps)}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "trace", "fanin", "top.y[3]",
         "--from-snapshot", "p2134", "--depth", "1", "--json"],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
        timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    row = json.loads(proc.stdout)["result"]["signals"][0]
    assert row["resolution"] == "bit_unknown"
    assert row["precision"] == "unknown"
    assert row["drivers"] == []
    assert row["bit_fallback"] is True
    assert row["query_unknown"]["kind"] == "bit_node_missing"
    assert "endpoint_fallback" not in row
