"""P222 A06: a depth prune must not turn an unsupported projection into exact."""
from __future__ import annotations

from sim.tests.unit.p222_helpers import drivers


def _kind(row: dict) -> str | None:
    return (row.get("query_unknown") or {}).get("kind")


def test_v1_sext2_depth1_unknown():
    row = drivers("top.q[7]", "sext2.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v2_mdim2_depth1_unknown():
    row = drivers("top.y[1]", "../p218/mdim2.sv", "--depth", "1")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v3_chain_mdim_depth3_unknown():
    row = drivers("top.y[1]", "chain_mdim.sv", "--depth", "3")
    assert _kind(row) == "unsupported_expression_mapping"


def test_v5_chain_mdim_depth1_direct_exact():
    row = drivers("top.y[1]", "chain_mdim.sv", "--depth", "1")
    assert row["precision"] == "bit"
    assert row.get("query_unknown") is None


def test_v6_snapshot_depth1_parity_keeps_unknown(tmp_path):
    from sim.tests.unit.p223_helpers import run_cli_raw
    env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    fixture = "sim/tests/fixtures/p222/sext2.sv"
    rc, saved, _ = run_cli_raw("snapshot", "save", fixture, "--tag", "a06",
                               "--json", env=env)
    assert rc == 0 and saved["ok"] is True
    live = run_cli_raw("drivers", "top.q[7]", "-f", fixture,
                       "--depth", "1", "--json", env=env)[1]
    snap = run_cli_raw("drivers", "top.q[7]", "--from-snapshot", "a06",
                       "--depth", "1", "--json", env=env)[1]
    live_kind = (live["result"]["signals"][0].get("query_unknown") or {}).get("kind")
    snap_kind = (snap["result"]["signals"][0].get("query_unknown") or {}).get("kind")
    assert live_kind == snap_kind == "unsupported_expression_mapping"


def test_v7_direct_literal_copy_at_depth1_stays_exact(tmp_path):
    from sim.tests.unit.p223_helpers import run_cli, write_sv
    sv = write_sv(tmp_path, "lit.sv",
                  "module top(output logic y); assign y = 1'b0; endmodule\n")
    r = run_cli("drivers", "top.y", "-f", sv, "--depth", "1")
    row = r["result"]["signals"][0]
    assert row["precision"] == "bit"
    assert row["driver_count"] == 1
    assert row.get("query_unknown") is None
