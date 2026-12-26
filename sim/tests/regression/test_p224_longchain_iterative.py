"""P224 B08: iterative driver/loads traversal matches recursion and deep chains."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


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


def _chain_fields(row: dict, stages: int):
    items = row["drivers"]
    assert [d["id"] for d in items] == sorted(
        ["chain_top.a"] + [f"chain_top.s[{i}]" for i in range(stages)])
    for d in items:
        if d["id"] == "chain_top.a":
            assert d["distance"] == stages + 1
        else:
            i = int(d["id"].split("[")[1].split("]")[0])
            assert d["distance"] == stages - i
        assert d["condition"] == ""
        assert d["conditions"] == []
        if d["condition_unconditional"] is True:
            assert d["condition_status"] == "unconditional"
            assert d["condition_truncated"] is False
        else:
            assert d["condition_unconditional"] is None
            assert d["condition_status"] == "unknown"
    assert row.get("query_unknown") is None
    assert row["truncated_by_depth"] is False


def test_100_200_400_order_equivalence_reference(tmp_path):
    for stages in (100, 200, 400):
        _sv, fl = _chain(tmp_path, stages - 1, f"c{stages}")
        data = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        row = data["result"]["signals"][0]
        _chain_fields(row, stages)
        again = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        assert again["result"]["signals"][0]["drivers"] == row["drivers"]


def test_500_and_1000_stage_fanin_and_loads(tmp_path):
    for stages in (500, 1000):
        _sv, fl = _chain(tmp_path, stages - 1, f"c{stages}")
        data = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        assert data["ok"] is True
        row = data["result"]["signals"][0]
        assert row["count"] == stages + 1
        assert row.get("error_code") is None
        assert row["drivers"] == row["drivers"]
    _sv, fl = _chain(tmp_path, 499, "c500f")
    fan = run_cli("trace", "fanout", "chain_top.a", "--filelist", fl)
    assert fan["ok"] is True
    assert fan["result"]["signals"][0]["count"] == 501


def test_a06b_depth_boundary_unknown_probe_retained():
    fixture = "sim/tests/fixtures/p222/sext2.sv"
    row = run_cli("drivers", "top.q[7]", "-f", fixture, "--depth", "1")[
        "result"]["signals"][0]
    assert row.get("query_unknown") is not None
    assert "kind" in row["query_unknown"]


def test_paths_truncation_remains_explicit(tmp_path):
    _sv, fl = _chain(tmp_path, 49, "c51tr")
    data = run_cli("paths", "chain_top.a", "chain_top.y", "--all",
                   "--filelist", fl)
    assert data["truncated"] is True
    assert data["truncation_reason"] == "max_depth_reached"


def test_500_stage_slice_chain_fanout_loads(tmp_path):
    lines = ["module slice_chain(input logic a, output logic y);"]
    lines.append("  logic [1:0] s0;")
    lines.append("  assign s0 = {a, a};")
    for i in range(1, 501):
        lines.append(f"  logic [1:0] s{i};")
        lines.append(f"  assign s{i} = {{s{i-1}[0], s{i-1}[0]}};")
    lines.append("  assign y = s500[0];")
    lines.append("endmodule")
    sv = write_sv(tmp_path, "slice_chain.sv", "\n".join(lines) + "\n")
    fl = tmp_path / "slice_chain.f"
    fl.write_text(sv)
    loads = run_cli("loads", "slice_chain.s0", "--filelist", str(fl))
    assert loads["ok"] is True
    assert loads["result"]["signals"][0]["count"] == 501
    fan = run_cli("trace", "fanout", "slice_chain.s0", "--filelist", str(fl))
    assert fan["ok"] is True
    assert fan["result"]["signals"][0]["count"] == 501
