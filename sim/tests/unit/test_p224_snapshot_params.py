"""P224 B02-snapshot: additive instance_parameters metadata authority."""
from __future__ import annotations

import json
import os

from sim.tests.unit.p223_helpers import run_cli_raw, write_sv

SV = """module child #(parameter int W = 2)();
endmodule
module top #(parameter int N = 4, parameter int M = 8)();
  child #(.W(3)) u();
endmodule
"""


def _env(tmp_path):
    return {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
            "SVQ_CACHE_DIR": str(tmp_path / "cache")}


def test_fresh_snapshot_persists_params_and_full_parity(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    env = _env(tmp_path)
    rc, saved, _ = run_cli_raw("snapshot", "save", sv, "--tag", "p",
                               "--json", env=env)
    assert rc == 0 and saved["ok"] is True
    snap = json.loads((tmp_path / "snaps" / "p.json").read_text())
    assert "instance_parameters" in snap
    assert "top" in snap["instance_parameters"]
    assert "top.u" in snap["instance_parameters"]
    assert snap["instance_parameters"]["top.u"]["module_type"] == "child"
    assert "top_modules" in snap
    for path in ("top", "top.u"):
        _rc, live, _ = run_cli_raw("params", path, "-f", sv, "--json")
        _rc, fresh, _ = run_cli_raw("params", path, "--from-snapshot", "p",
                                    "--json", env=env)
        assert fresh["ok"] is True
        assert fresh == live
        assert fresh["module_type"] == live["module_type"]


def test_session_scope_authorship_and_legacy(tmp_path, monkeypatch):
    sv = write_sv(tmp_path, "p.sv", SV)
    env = _env(tmp_path)
    run_cli_raw("snapshot", "save", sv, "--tag", "p", "--json", env=env)
    snap_path = tmp_path / "snaps" / "p.json"
    snap = json.loads(snap_path.read_text())
    legacy = dict(snap)
    legacy.pop("instance_parameters")
    (tmp_path / "snaps" / "legacy.json").write_text(json.dumps(legacy))
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    monkeypatch.setenv("SVQ_CACHE_DIR", str(tmp_path / "cache"))
    from sv_query.graph_session import GraphSession

    live = GraphSession(file=sv, use_cache=False)
    fresh = GraphSession(from_snapshot="p")
    leg = GraphSession(from_snapshot="legacy")
    for path in ("top", "top.u"):
        live_res = live.scope(path)
        fresh_res = fresh.scope(path)
        assert fresh_res["parameters"] == live_res["parameters"]
        assert fresh_res["parameters_authoritative"] is True
        assert live_res["parameters_authoritative"] is True
    legacy_scope = leg.scope("top")
    assert legacy_scope["parameters"] == []
    assert legacy_scope["parameters_authoritative"] is False
    _rc, leg_params, _ = run_cli_raw(
        "params", "top", "--from-snapshot", "legacy", "--json", env=env)
    assert leg_params["ok"] is False
    assert "parameters" not in leg_params
    assert "live sources" in leg_params["error"]


def test_malformed_instance_parameters_explicit_invalid(tmp_path):
    sv = write_sv(tmp_path, "p.sv", SV)
    env = _env(tmp_path)
    run_cli_raw("snapshot", "save", sv, "--tag", "p", "--json", env=env)
    base = json.loads((tmp_path / "snaps" / "p.json").read_text())
    cases = []
    bad_type = dict(base)
    bad_type["instance_parameters"] = []
    cases.append(("badtype", bad_type))
    extra_key = dict(base)
    entry = dict(base["instance_parameters"]["top"])
    entry["bogus"] = 1
    extra_key["instance_parameters"] = {"top": entry}
    cases.append(("extrakey", extra_key))
    bad_row = dict(base)
    row = dict(base["instance_parameters"]["top"]["parameters"][0])
    row["value"] = 3
    bad_row["instance_parameters"] = {"top": {
        "module_type": None, "parameters": [row]}}
    cases.append(("badrow", bad_row))
    missing_entry_key = dict(base)
    entry = dict(base["instance_parameters"]["top"])
    entry.pop("module_type", None)
    missing_entry_key["instance_parameters"] = {"top": entry}
    cases.append(("missingentrykey", missing_entry_key))
    missing_row_key = dict(base)
    row2 = dict(base["instance_parameters"]["top"]["parameters"][0])
    row2.pop("is_local_param", None)
    missing_row_key["instance_parameters"] = {"top": {
        "module_type": None, "parameters": [row2]}}
    cases.append(("missingrowkey", missing_row_key))
    old_snap = os.environ.get("SVQ_SNAPSHOT_DIR")
    old_cache = os.environ.get("SVQ_CACHE_DIR")
    os.environ["SVQ_SNAPSHOT_DIR"] = env["SVQ_SNAPSHOT_DIR"]
    os.environ["SVQ_CACHE_DIR"] = env["SVQ_CACHE_DIR"]
    try:
        from sv_query.trace.core.snapshot_manager import SnapshotManager
        for tag, payload in cases:
            (tmp_path / "snaps" / f"{tag}.json").write_text(json.dumps(payload))
            rc, data, _ = run_cli_raw(
                "params", "top", "--from-snapshot", tag, "--json", env=env)
            assert data["ok"] is False and rc == 1, tag
            assert "invalid snapshot" in json.dumps(
                data.get("error", "")), (tag, data)
            manager = SnapshotManager()
            try:
                manager.load(tag)
                raise AssertionError("load must reject malformed snapshot")
            except ValueError as exc:
                assert "invalid snapshot" in str(exc)
            summary = manager.list_summary()
            entry = next(r for r in summary if r.get("tag") == tag)
            assert "error" in entry and "invalid snapshot" in entry["error"]
            from sv_query.graph_session import GraphSession
            try:
                GraphSession(from_snapshot=tag)
                raise AssertionError("session must reject malformed snapshot")
            except ValueError as exc:
                assert "invalid snapshot" in str(exc)
    finally:
        if old_snap is None:
            os.environ.pop("SVQ_SNAPSHOT_DIR", None)
        else:
            os.environ["SVQ_SNAPSHOT_DIR"] = old_snap
        if old_cache is None:
            os.environ.pop("SVQ_CACHE_DIR", None)
        else:
            os.environ["SVQ_CACHE_DIR"] = old_cache


def test_explicit_null_instance_parameters_is_legacy(tmp_path, monkeypatch):
    sv = write_sv(tmp_path, "p.sv", SV)
    env = _env(tmp_path)
    run_cli_raw("snapshot", "save", sv, "--tag", "p", "--json", env=env)
    snap = json.loads((tmp_path / "snaps" / "p.json").read_text())
    snap["instance_parameters"] = None
    (tmp_path / "snaps" / "nullparams.json").write_text(json.dumps(snap))
    _rc, data, _ = run_cli_raw(
        "params", "top", "--from-snapshot", "nullparams", "--json", env=env)
    assert data["ok"] is False
    assert "parameters" not in data
    assert "live sources" in data["error"]
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    monkeypatch.setenv("SVQ_CACHE_DIR", str(tmp_path / "cache"))
    from sv_query.graph_session import GraphSession
    scoped = GraphSession(from_snapshot="nullparams").scope("top")
    assert scoped["parameters"] == []
    assert scoped["parameters_authoritative"] is False


def test_fresh_class_and_generate_scope_authoritative(tmp_path, monkeypatch):
    from sim.tests.unit.p223_helpers import write_sv
    fixture = write_sv(tmp_path, "cg.sv", """module child; logic z; endmodule
module top;
  class C;
    int x;
    function void f(); x = 1; endfunction
  endclass
  C c;
  generate if (1) begin : g
    child u();
  end endgenerate
endmodule
""")
    env = _env(tmp_path)
    rc, saved, _ = run_cli_raw(
        "snapshot", "save", fixture, "--tag", "cg", "--json", env=env)
    assert rc == 0 and saved["ok"] is True
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    monkeypatch.setenv("SVQ_CACHE_DIR", str(tmp_path / "cache"))
    from sv_query.graph_session import GraphSession
    live = GraphSession(file=fixture, use_cache=False)
    fresh = GraphSession(from_snapshot="cg")
    for path in ("C", "top.g"):
        lr = live.scope(path)
        fr = fresh.scope(path)
        assert lr["parameters_authoritative"] is True
        assert fr["parameters_authoritative"] is True
        assert fr["parameters"] == []
        assert fr["kind"] == lr["kind"]
