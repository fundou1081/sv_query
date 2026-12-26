"""P222 A04: a depth-pruned dataflow search is incomplete, never complete."""
from __future__ import annotations

from sim.tests.unit.p222_helpers import fixture, run_cli


def _analyze(name: str, *extra: str) -> dict:
    return run_cli("dataflow", "analyze", "chain_top.a", "chain_top.y",
                   "--filelist", fixture(name), *extra)["result"]


def test_v1_chain48_complete():
    r = _analyze("chain48.sv.f")
    assert r["is_reachable"] is True
    assert r["truncated"] is False


def test_v2_chain49_depth_pruned_unknown():
    r = _analyze("chain49.sv.f")
    assert r["is_reachable"] is None
    assert r["truncated"] is True
    assert r["truncation_reason"] == "max_depth_reached"


def test_v3_chain49_escape_max_depth():
    r = _analyze("chain49.sv.f", "--max-depth", "60")
    assert r["is_reachable"] is True
    assert r["truncated"] is False


def test_v4_chain47_complete():
    r = _analyze("chain47.sv.f")
    assert r["is_reachable"] is True
    assert r["truncated"] is False


def test_v5_max_expansions_keeps_its_own_reason():
    r = _analyze("chain48.sv.f", "--max-expansions", "5")
    assert r["is_reachable"] is None
    assert r["truncated"] is True
    assert r["truncation_reason"] == "max_expansions_reached"


def test_v6_deadline_keeps_its_own_reason():
    r = _analyze("chain48.sv.f", "--timeout", "0.000001")
    assert r["is_reachable"] is None
    assert r["truncated"] is True
    assert r["truncation_reason"] == "deadline_reached"


def test_v7_51_edge_chain_is_unknown_not_false(tmp_path):
    lines = ["module chain_top(input logic a, output logic y);",
             "  logic [0:50] s;", "  assign s[0] = a;"]
    for i in range(1, 51):
        lines.append(f"  assign s[{i}] = s[{i-1}];")
    lines += ["  assign y = s[50];", "endmodule"]
    p = tmp_path / "c51.sv"
    p.write_text("\n".join(lines) + "\n")
    fl = tmp_path / "c51.f"
    fl.write_text(str(p))
    r = run_cli("dataflow", "analyze", "chain_top.a", "chain_top.y",
                "--filelist", str(fl))["result"]
    assert r["is_reachable"] is None
    assert r["truncated"] is True
    assert r["truncation_reason"] == "max_depth_reached"
