"""P223 B02: top-instance parameters via one shared resolver."""
from __future__ import annotations

from sv_query.graph_session import GraphSession
from sv_query.trace.core.query import session_ops

from sim.tests.unit.p223_helpers import run_cli_raw, write_sv

SV = """module child #(parameter int W = 2)();
endmodule
module top #(parameter int N = 4, parameter int M = 8)();
  child #(.W(3)) u();
endmodule
"""


def _names(rows: list[dict]) -> dict[str, str]:
    return {r["name"]: r["value"] for r in rows}


def test_params_top_live_returns_parameters(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    rc, data, _ = run_cli_raw("params", "top", "-f", sv, "--json")
    assert rc == 0 and data["ok"] is True
    assert _names(data["parameters"]) == {"N": "4", "M": "8"}


def test_scope_top_exposes_parameters(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    rc, data, _ = run_cli_raw("scope", "top", "-f", sv, "--json")
    assert rc == 0
    rows = data["result"]["parameters"]
    assert _names(rows) == {"N": "4", "M": "8"}


def test_sub_instance_params_unchanged(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    rc, data, _ = run_cli_raw("params", "top.u", "-f", sv, "--json")
    assert rc == 0
    rows = data["parameters"]
    assert _names(rows) == {"W": "3"}
    assert rows[0]["is_overridden"] is True


def test_missing_instance_still_errors(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    rc, data, _ = run_cli_raw("params", "nope", "-f", sv, "--json")
    assert rc == 1
    assert data["ok"] is False
    assert "instance not found" in data["error"]


def test_shared_resolver_returns_none_on_miss(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    from sv_query.trace.unified_tracer import UnifiedTracer
    tracer = UnifiedTracer(sources={sv: SV}, log_level="ERROR")
    tracer.build_graph()
    assert session_ops.params_for_instance(tracer, "top") is not None
    assert session_ops.params_for_instance(tracer, "top.u") is not None
    assert session_ops.params_for_instance(tracer, "nope") is None


def test_snapshot_mode_reports_live_source_limitation(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    env = {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
           "SVQ_CACHE_DIR": str(tmp_path / "cache")}
    rc, saved, _ = run_cli_raw("snapshot", "save", sv, "--tag", "p",
                               "--json", env=env)
    assert rc == 0 and saved["ok"] is True
    rc, data, _ = run_cli_raw("params", "top", "--from-snapshot", "p",
                              "--json", env=env)
    # Snapshot has no symbol bodies: explicit live-source error, never fabricated rows.
    assert data["ok"] is False
    assert "parameters" not in data
    assert "live sources" in data["error"]
