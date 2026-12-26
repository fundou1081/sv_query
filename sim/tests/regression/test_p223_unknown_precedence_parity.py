"""P223 §5.5: unknown-precedence parity across depth/snapshot modes."""
from __future__ import annotations

import pytest

from sim.tests.unit.p223_helpers import run_cli_raw

CASES = [
    ("sim/tests/fixtures/p218/mdim2.sv", "top.y[1]"),
    ("sim/tests/fixtures/p222/sext2.sv", "top.q[7]"),
    ("sim/tests/fixtures/p222/p1.sv", "top.y[2]"),
]


def _env(tmp_path):
    return {"SVQ_SNAPSHOT_DIR": str(tmp_path / "snaps"),
            "SVQ_CACHE_DIR": str(tmp_path / "cache")}


def _kind(data: dict) -> str | None:
    row = data["result"]["signals"][0]
    return (row.get("query_unknown") or {}).get("kind")


def _precision(data: dict) -> str | None:
    return data["result"]["signals"][0].get("precision")


@pytest.mark.parametrize("fixture,signal", CASES)
def test_depth_snapshot_parity_keeps_unknown_outcome(tmp_path, fixture, signal):
    env = _env(tmp_path)
    tag = fixture.rsplit("/", 1)[-1].replace(".sv", "")
    rc, saved, _ = run_cli_raw("snapshot", "save", fixture, "--tag", tag,
                               "--json", env=env)
    assert rc == 0 and saved["ok"] is True

    modes = [
        run_cli_raw("drivers", signal, "--depth", "1", "-f", fixture,
                    "--json", env=env)[1],
        run_cli_raw("drivers", signal, "-f", fixture, "--json", env=env)[1],
        run_cli_raw("drivers", signal, "--from-snapshot", tag,
                    "--json", env=env)[1],
    ]
    kinds = [_kind(d) for d in modes]
    precisions = [_precision(d) for d in modes]
    assert kinds == ["unsupported_expression_mapping"] * 3, kinds
    assert precisions == ["unknown"] * 3, precisions
