"""P200-A19 — QueryService/GraphSession agrees with CLI scope/verify envelopes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = "sim/tests/fixtures/scheduler_minimal/filelist.f"


def _cli(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
        env={**os.environ, "SVQ_CACHE_DIR": "/tmp/p2008_cli_cache"},
    )
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _session(tmp_path):
    from sv_query.graph_session import GraphSession
    os.environ["SVQ_CACHE_DIR"] = str(tmp_path / "cache")
    return GraphSession(filelist=FIXTURE)


def test_a19_scope_matches_cli(tmp_path):
    rc, cli = _cli("scope", "Scheduler_minimal", "--filelist", FIXTURE)
    assert rc == 0, cli
    gs = _session(tmp_path)
    try:
        sess = gs.scope("Scheduler_minimal")
    finally:
        gs.close()
    for key in ("scope", "canonical_id", "module_type", "parent", "kind"):
        assert sess[key] == cli["result"][key]
    assert [p["canonical_id"] for p in sess["ports"]] == [
        p["canonical_id"] for p in cli["result"]["ports"]]
    assert [s["canonical_id"] for s in sess["signals"]] == [
        s["canonical_id"] for s in cli["result"]["signals"]]


def test_a19_instances_module_depth_match_cli(tmp_path):
    rc, cli = _cli("instances", "--filelist", FIXTURE,
                   "--module", "Scheduler_minimal", "--depth", "1")
    assert rc == 0, cli
    gs = _session(tmp_path)
    try:
        sess = gs.instances(module="Scheduler_minimal", depth=1)
    finally:
        gs.close()
    assert [i["full_path"] for i in sess["instances"]] == [
        i["full_path"] for i in cli["instances"]]


def test_a19_root_scope_and_signals(tmp_path):
    rc, cli = _cli("scope", "$root", "--filelist", FIXTURE)
    assert rc == 0, cli
    gs = _session(tmp_path)
    try:
        assert gs.scope("$root")["scope"] == cli["result"]["scope"]
        assert gs.drivers("$root.Scheduler_minimal.clk")["count"] >= 0
    finally:
        gs.close()


def test_a19_invalid_claim_and_missing_scope_envelopes(tmp_path):
    rc, cli = _cli("verify", "claim", "--filelist", FIXTURE,
                   "--claim", '{"type":"bogus"}')
    assert rc != 0
    assert cli["ok"] is False
    assert cli["error_code"] == "E_INVALID_REQUEST"

    from sv_query.graph_session import InvalidClaimError
    from sv_query.session import Session

    gs = _session(tmp_path)
    try:
        try:
            gs.verify_claim({"type": "bogus"})
        except InvalidClaimError as exc:
            assert exc.error_code == "E_INVALID_REQUEST"
        else:
            raise AssertionError("invalid claim did not raise")
        session = Session(gs.handlers())
        bad = session.execute({"op": "verify_claim", "claim": {"type": "bogus"}})
        assert bad["ok"] is False and bad["error_code"] == "E_INVALID_REQUEST"
        missing = session.execute({"op": "scope", "path": "no.such.scope"})
        assert missing["ok"] is False
        assert missing["error_code"] == "E_INVALID_REQUEST"
    finally:
        gs.close()

    rc, cli_missing = _cli("scope", "no.such.scope", "--filelist", FIXTURE)
    assert rc != 0
    assert cli_missing["error_code"] == "E_INVALID_REQUEST"


def test_a19_root_verify_claim_parity(tmp_path):
    claim = json.dumps({"type": "driver", "signal": "$root.Scheduler_minimal.clk",
                        "driver": "$root.Scheduler_minimal.clk",
                        "transitive": False})
    rc, cli = _cli("verify", "claim", "--filelist", FIXTURE, "--claim", claim)
    assert rc == 0, cli
    gs = _session(tmp_path)
    try:
        sess = gs.verify_claim(json.loads(claim))
    finally:
        gs.close()
    assert sess["status"] == cli["result"]["status"]
