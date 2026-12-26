"""P224 B05: constant ternary conjunction folding (4-state safe)."""
from __future__ import annotations

from sim.tests.unit.p223_helpers import run_cli, write_sv


def _row(sv: str, sig: str) -> dict:
    return run_cli("drivers", sig, "-f", sv)["result"]["signals"][0]


def _ids(row: dict) -> list[str]:
    return [d["id"] for d in row["drivers"]]


def test_const_false_and_true_ternary_bus_and_bit(tmp_path):
    sv = write_sv(tmp_path, "b05.sv", """module top(input logic [7:0] a,
  input logic [7:0] b, output logic [7:0] y0, output logic [7:0] y1);
  assign y0 = 1'b0 ? a : b;
  assign y1 = 1'b1 ? a : b;
endmodule
""")
    assert _ids(_row(sv, "top.y0")) == ["top.b"]
    assert _ids(_row(sv, "top.y0[0]")) == ["top.b[0]"]
    assert _ids(_row(sv, "top.y1")) == ["top.a"]
    assert _ids(_row(sv, "top.y1[0]")) == ["top.a[0]"]
    loads_a = run_cli("loads", "top.a", "-f", sv)["result"]["signals"][0]
    assert [x["id"] for x in loads_a["loads"]] == ["top.y1"]
    loads_b = run_cli("loads", "top.b", "-f", sv)["result"]["signals"][0]
    assert [x["id"] for x in loads_b["loads"]] == ["top.y0"]
    for sig, raw in (("top.y0", "!(1'b0)"), ("top.y1", "1'b1")):
        row = _row(sv, sig)
        drv = row["drivers"][0]
        assert row["conditional_drivers"] is False
        assert drv["condition"] == ""
        assert drv["conditions"] == []
        assert drv["condition_status"] == "unconditional"
        assert drv["condition_path"] == [raw]
        assert drv["condition_analysis"]["tautology"] is True
    import json
    def _claim(signal, driver):
        payload = json.dumps({"type": "driver", "signal": signal,
                              "driver": driver})
        return run_cli("verify", "claim", "--claim", payload, "-f", sv)[
            "result"]["status"]
    assert _claim("top.y0", "top.a") == "contradicted"
    assert _claim("top.y0", "top.b") == "verified"
    assert _claim("top.y1", "top.a") == "verified"
    assert _claim("top.y1", "top.b") == "contradicted"


def test_x_z_not_folded(tmp_path):
    sv = write_sv(tmp_path, "b05xz.sv", """module top(input logic [7:0] a,
  input logic [7:0] b, output logic [7:0] yx, output logic [7:0] yz);
  assign yx = 1'bx ? a : b;
  assign yz = 1'bz ? a : b;
endmodule
""")
    for sig in ("top.yx", "top.yx[0]", "top.yz", "top.yz[0]"):
        assert len(_ids(_row(sv, sig))) >= 2


def test_nested_const_true_outer_keeps_inner_conditions(tmp_path):
    sv = write_sv(tmp_path, "b05nest.sv", """module top(input logic en, input logic c,
  input logic d, input logic b, output logic z);
  assign z = 1'b1 ? (en ? c : d) : b;
endmodule
""")
    row = _row(sv, "top.z")
    ids = _ids(row)
    assert "top.b" not in ids
    assert set(ids) == {"top.c", "top.d"}
    by_id = {d["id"]: d for d in row["drivers"]}
    assert by_id["top.c"]["conditions"] == ["1'b1 && en"]
    assert by_id["top.d"]["conditions"] == ["1'b1 && !(en)"]
    for item in row["drivers"]:
        assert item["condition_status"] == "conditional"
        assert item["condition_analysis"]["tautology"] is False


def test_const_false_outer_drops_inner_arms(tmp_path):
    sv = write_sv(tmp_path, "b05false.sv", """module top(input logic en, input logic c,
  input logic d, input logic b, output logic z);
  assign z = 1'b0 ? (en ? c : d) : b;
endmodule
""")
    assert _ids(_row(sv, "top.z")) == ["top.b"]
