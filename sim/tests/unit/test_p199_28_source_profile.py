"""P199.28 — source/profile/FSM reset name helpers retired."""
from __future__ import annotations

from sv_query.cli.core.semantic.trace_profile import _active_low
from sv_query.trace.core import source_assignment


def test_source_assignment_no_longer_exports_reset_name_helpers():
    for name in ("is_reset_condition", "signal_is_active_low",
                 "_nearest_if_is_reset", "_active_reset_branch"):
        assert not hasattr(source_assignment, name)


def test_functional_assignment_is_last_lhs_not_reset_filtered():
    text = """always_ff @(posedge clk or negedge rst_n) begin
  if (en) q <= d;
  else if (!rst_n) q <= 0;
end
"""
    found = source_assignment.find_functional_assignment("q", text, 1, 5)
    assert found is not None
    assert found[0] == 3


def test_profile_active_low_does_not_fall_back_to_signal_name():
    assert _active_low("", "top.rst_n") is None
    assert _active_low("!rst_n", "top.rst_n") is True
    assert _active_low("rst == 1'b0", "top.rst") is True


def test_fsm_reset_state_is_deterministic_min_fallback():
    from pathlib import Path

    from sv_query.trace.unified_tracer import UnifiedTracer

    root = Path(__file__).resolve().parents[3]
    tracer = UnifiedTracer(
        files=[str(root / "sim/tests/fixtures/golden_mini/fsm_demo.sv")],
        log_level="ERROR")
    fsm = tracer.analyze_fsm("state_q", "fsm_demo")
    assert fsm is not None
    assert fsm.states
    assert fsm.reset_state == min(fsm.states)
