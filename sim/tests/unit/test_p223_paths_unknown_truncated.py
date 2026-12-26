"""P223 B23: projection unknown carries the search truncation budget."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli


def test_pruned_unsupported_projection_reports_truncated_and_unknown():
    data = run_cli(
        "paths", "top.d", "top.y", "--directed", "--all",
        "--bits", "1,1", "--max-depth", "1",
        "-f", "sim/tests/fixtures/p218/mdim2.sv")
    assert data["found"] is None
    assert data["query_unknown"]["kind"] == "unsupported_expression_mapping"
    assert data["bits"]["coarse_fallback"] is True
    assert data["truncated"] is True
    assert data["truncation_reason"] == "max_depth_reached"
    assert isinstance(data["expansions"], int)


def test_unpruned_unsupported_projection_stays_untruncated():
    data = run_cli(
        "paths", "top.d", "top.y", "--directed", "--all",
        "--bits", "1,1", "-f", "sim/tests/fixtures/p218/mdim2.sv")
    assert data["found"] is None
    assert data["query_unknown"]["kind"] == "unsupported_expression_mapping"
    assert data["truncated"] is False
