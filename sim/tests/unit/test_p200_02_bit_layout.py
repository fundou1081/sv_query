"""P200-A07/A08/A09/A10 — bit projection, zero-extension, overlap, counts."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--no-cache", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


def _fanin(sv: Path, signal: str) -> dict:
    rc, data = _run("trace", "fanin", signal, "--file", str(sv))
    assert rc == 0, data
    return data["result"]["signals"][0]


def _drivers(sv: Path, signal: str) -> dict:
    rc, data = _run("drivers", signal, "--file", str(sv))
    assert rc == 0, data
    return data["result"]["signals"][0]


def test_a07_constant_part_select_bits(tmp_path):
    sv = _fixture(tmp_path, "const.sv", """module top(input logic [7:0] d,
  output logic [7:0] v);
  assign v[7:4] = 4'b1010;
endmodule
""")
    expected = {7: "1'b1", 6: "1'b0", 5: "1'b1", 4: "1'b0"}
    for bit, const in expected.items():
        row = _fanin(sv, f"top.v[{bit}]")
        assert [d["id"] for d in row["drivers"]] == [const]
        assert row["precision"] == "bit"


def test_a08_narrow_rhs_zero_extension(tmp_path):
    sv = _fixture(tmp_path, "narrow.sv", """module top(input logic [1:0] a,
  output logic [7:0] y);
  assign y[7:4] = a;
endmodule
""")
    assert [d["id"] for d in _fanin(sv, "top.y[7]")["drivers"]] == ["1'b0"]
    assert [d["id"] for d in _fanin(sv, "top.y[6]")["drivers"]] == ["1'b0"]
    assert [d["id"] for d in _fanin(sv, "top.y[5]")["drivers"]] == ["top.a[1]"]
    assert [d["id"] for d in _fanin(sv, "top.y[4]")["drivers"]] == ["top.a[0]"]
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", '{"type":"driver","signal":"top.y[7]","driver":"top.a",'
                    '"transitive":true}', "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    data = json.loads(proc.stdout)
    assert data["result"]["status"] != "verified"


def test_a09_overlapping_part_select_drivers(tmp_path):
    sv = _fixture(tmp_path, "overlap.sv", """module top(input logic [7:0] d,
  output logic [15:0] q);
  always_comb begin
    q[14:12] = d[2:0];
    q[15:13] = ~d[2:0];
  end
endmodule
""")
    for bit, expected in ((13, {"top.d[1]", "top.d[0]"}),
                          (14, {"top.d[2]", "top.d[1]"})):
        row = _drivers(sv, f"top.q[{bit}]")
        assert {d["id"] for d in row["drivers"]} == expected
        assert row["driver_count"] == 2
        assert row["multi_driver"] is True
        assert row["precision"] == "bit"


def test_a10_bit_driver_count_and_multi_driver(tmp_path):
    sv = _fixture(tmp_path, "dcount.sv", """module top(input logic [7:0] a,
  input logic [1:0] b, output logic [7:0] y);
  assign y[7:4] = a[7:4];
  assign y[6:5] = b;
endmodule
""")
    row = _drivers(sv, "top.y[5]")
    assert {d["id"] for d in row["drivers"]} == {"top.a[5]", "top.b[0]"}
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True
    assert row["precision"] == "bit"
