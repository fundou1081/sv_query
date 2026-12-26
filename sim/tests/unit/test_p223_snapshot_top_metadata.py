"""P223 B18: snapshot persists top-module metadata; legacy is unknown (null)."""
from __future__ import annotations

import json

from sim.tests.unit.p223_helpers import FIX_MIN3, run_cli_raw


def _env(tmp_path):
    return {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
            "SVQ_CACHE_DIR": str(tmp_path / "cache")}


def _row(data: dict) -> dict:
    return data["result"]["signals"][0]


def test_save_load_equals_live_top_state(tmp_path):
    env = _env(tmp_path)
    live = run_cli_raw("trace", "fanin", "top_minimal.clk",
                       "--filelist", str(FIX_MIN3), "--json", env=env)[1]
    rc, saved, _ = run_cli_raw(
        "snapshot", "save", "--filelist", str(FIX_MIN3),
        "--tag", "tops", "--json", env=env)
    assert rc == 0 and saved["ok"] is True
    snap = json.loads((tmp_path / "snaps" / "tops.json").read_text())
    assert "top_modules" in snap
    assert sorted(snap["top_modules"]) == ["synchronizer", "top_minimal"]
    loaded = run_cli_raw("trace", "fanin", "top_minimal.clk",
                         "--from-snapshot", "tops", "--json", env=env)[1]
    assert _row(loaded)["top_modules"] == _row(live)["top_modules"]
    assert _row(loaded)["top_ambiguous"] == _row(live)["top_ambiguous"]


def test_multi_top_snapshot_is_ambiguous_when_no_top_selected(tmp_path):
    env = _env(tmp_path)
    run_cli_raw("snapshot", "save", "--filelist", str(FIX_MIN3),
                "--tag", "multi", "--json", env=env)
    data = run_cli_raw("trace", "fanin", "top_minimal.clk",
                       "--from-snapshot", "multi", "--json", env=env)[1]
    row = _row(data)
    assert row["top_ambiguous"] is True
    assert len(row["top_modules"]) == 2


def test_legacy_snapshot_without_metadata_reports_unknown_null(tmp_path):
    env = _env(tmp_path)
    run_cli_raw("snapshot", "save", "--filelist", str(FIX_MIN3),
                "--tag", "fresh", "--json", env=env)
    path = tmp_path / "snaps" / "fresh.json"
    snap = json.loads(path.read_text())
    snap.pop("top_modules", None)
    (tmp_path / "snaps" / "legacy.json").write_text(json.dumps(snap))
    data = run_cli_raw("trace", "fanin", "top_minimal.clk",
                       "--from-snapshot", "legacy", "--json", env=env)[1]
    row = _row(data)
    assert row["top_modules"] is None
    assert row["top_ambiguous"] is None
