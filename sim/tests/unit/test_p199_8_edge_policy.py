"""P199.8 — fanin/fanout policy is single-sourced from graph.contracts."""
from __future__ import annotations

import inspect

from sv_query.trace.core.graph.contracts import (
    CONDITIONAL_EDGE_KINDS,
    CONTROL_EDGE_KINDS,
    DATA_EDGE_KINDS,
)
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.core.query import signal as signal_mod
from sv_query.trace.core.query import signal_traversal as traversal_mod
from sv_query.trace.core.query.signal import SignalTracer


def test_signal_module_imports_contract_sets():
    assert traversal_mod.DATA_EDGE_KINDS is DATA_EDGE_KINDS
    assert traversal_mod.CONTROL_EDGE_KINDS is CONTROL_EDGE_KINDS
    assert signal_mod.CONDITIONAL_EDGE_KINDS is CONDITIONAL_EDGE_KINDS
    assert CONDITIONAL_EDGE_KINDS == CONTROL_EDGE_KINDS - {
        EdgeKind.CLOCK, EdgeKind.RESET}


def test_control_predicate_matches_contract_for_every_kind():
    for kind in EdgeKind:
        assert SignalTracer._is_control_edge(kind) == (kind in CONTROL_EDGE_KINDS)


def test_no_local_driver_connection_sets_remain():
    source = inspect.getsource(signal_mod)
    assert "{EdgeKind.DRIVER, EdgeKind.CONNECTION}" not in source
    assert "EdgeKind.BRANCH_CONDITION," not in source
