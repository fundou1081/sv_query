"""P223 §5.4: long-chain / scale visibility gates (no silent truncation)."""
from __future__ import annotations

import json

from sim.tests.unit.p223_helpers import run_cli, run_cli_raw, write_sv


def _chain(tmp_path, stages: int, tag: str) -> tuple[str, str]:
    lines = ["module chain_top(input logic a, output logic y);",
             f"  logic [0:{stages}] s;", "  assign s[0] = a;"]
    for i in range(1, stages + 1):
        lines.append(f"  assign s[{i}] = s[{i-1}];")
    lines.append(f"  assign y = s[{stages}];")
    lines.append("endmodule")
    sv = write_sv(tmp_path, f"{tag}.sv", "\n".join(lines) + "\n")
    fl = tmp_path / f"{tag}.f"
    fl.write_text(sv)
    return sv, str(fl)


def test_51_edge_dataflow_unknown_not_false_unreachable(tmp_path):
    _sv, fl = _chain(tmp_path, 50, "c51")
    result = run_cli("dataflow", "analyze", "chain_top.a", "chain_top.y",
                     "--filelist", fl)["result"]
    assert result["is_reachable"] is None
    assert result["truncated"] is True
    assert result["truncation_reason"] == "max_depth_reached"


def test_51_edge_path_and_claim_still_find_it(tmp_path):
    _sv, fl = _chain(tmp_path, 50, "c51")
    paths = run_cli("paths", "chain_top.a", "chain_top.y", "--filelist", fl)
    assert paths["ok"] is True
    assert paths["found"] is True
    assert paths["hop_count"] == 52

    claim = json.dumps({"type": "path", "from": "chain_top.a",
                        "to": "chain_top.y"})
    data = run_cli("verify", "claim", "--claim", claim, "--filelist", fl)
    assert data["result"]["status"] == "verified"


def test_paths_all_truncation_is_visible_and_max_depth_recovers(tmp_path):
    _sv, fl = _chain(tmp_path, 50, "c51")
    truncated = run_cli("paths", "chain_top.a", "chain_top.y",
                        "--all", "--filelist", fl)
    assert truncated["truncated"] is True
    assert truncated["truncation_reason"] == "max_depth_reached"

    recovered = run_cli("paths", "chain_top.a", "chain_top.y",
                        "--all", "--max-depth", "60", "--filelist", fl)
    assert recovered["truncated"] is False
    assert recovered["count"] == 1


def test_500_stage_fanin_succeeds_exact(tmp_path):
    _sv, fl = _chain(tmp_path, 499, "c500")
    rc, data, _ = run_cli_raw("trace", "fanin", "chain_top.y",
                              "--filelist", fl, "--json")
    assert data.get("ok") is True, (rc, data)
    row = data["result"]["signals"][0]
    assert row["query_unknown"] is None if "query_unknown" in row else True
    assert row["count"] == 501


def test_explicit_depth_budget_failure_stays_explicit(tmp_path):
    sv = write_sv(tmp_path, "depth_budget.sv", """module top(input logic a, output logic y);
  logic b;
  assign b = a;
  assign y = b;
endmodule
""")
    data = run_cli("drivers", "top.y", "-f", sv, "--depth", "1")
    row = data["result"]["signals"][0]
    assert row["truncated_by_depth"] is True


def test_diamond_determinism(tmp_path):
    sv = write_sv(tmp_path, "diamond.sv", """module top(input logic a, output logic y);
  logic b, c;
  assign b = a;
  assign c = a;
  assign y = b | c;
endmodule
""")
    first = run_cli("dataflow", "analyze", "top.a", "top.y", "-f", sv)
    second = run_cli("dataflow", "analyze", "top.a", "top.y", "-f", sv)
    def _stable(result: dict) -> dict:
        return {k: v for k, v in result.items() if "elapsed" not in k}
    assert _stable(first["result"]) == _stable(second["result"])
    assert first["result"]["truncated"] is False
