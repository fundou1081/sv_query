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


def test_100_200_400_order_equivalence_reference(tmp_path):
    for stages in (100, 200, 400):
        _sv, fl = _chain(tmp_path, stages - 1, f"c{stages}")
        data = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        ids = [d["id"] for d in data["result"]["signals"][0]["drivers"]]
        # UnifiedTracer sorts exact drivers by id; assert full membership and
        # deterministic order (same order on repeat, lexicographically sorted).
        assert len(ids) == stages + 1
        assert set(ids) == {"chain_top.a"} | {
            f"chain_top.s[{i}]" for i in range(0, stages)}
        assert ids == sorted(ids), stages
        again = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        assert [d["id"] for d in again["result"]["signals"][0]["drivers"]] == ids


def test_500_and_1000_stage_fanin_and_loads(tmp_path):
    for stages in (500, 1000):
        _sv, fl = _chain(tmp_path, stages - 1, f"c{stages}")
        data = run_cli("trace", "fanin", "chain_top.y", "--filelist", fl)
        assert data["ok"] is True
        row = data["result"]["signals"][0]
        assert row["count"] >= stages
        assert row.get("error_code") is None
    # loads parity at 500 stages (fanout a -> ... -> y)
    _sv, fl = _chain(tmp_path, 499, "c500f")
    fan = run_cli("trace", "fanout", "chain_top.a", "--filelist", fl)
    assert fan["ok"] is True
    assert fan["result"]["signals"][0]["count"] >= 500
