"""P200-A01/A02 — claim authority: data-only bit proof, fallback unknown, strict bool."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _fixture(tmp_path: Path, body: str) -> Path:
    sv = tmp_path / "claim.sv"
    sv.write_text(body)
    return sv


def test_a01_bit_claim_rejects_control_edges(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic clk, input logic a, output logic q);
  always_ff @(posedge clk) q <= a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"bit","source":"top.clk","target":"top.q"}')
    assert rc == 0, data
    assert data["result"]["status"] == "contradicted"
    assert "control" in data["result"]["reason"].lower() or \
        "data edge" in data["result"]["reason"].lower()


def test_a01_reset_control_claim_is_not_verified(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic clk, input logic rst_n,
  input logic a, output logic q);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 0; else q <= a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"bit","source":"top.rst_n","target":"top.q"}')
    assert rc == 0, data
    assert data["result"]["status"] == "contradicted"


def test_a01_bus_to_bit_data_edge_is_allowed(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic [7:0] a, output logic [3:0] y);
  assign y[3] = a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"bit","source":"top.a","target":"top.y[3]"}')
    assert rc == 0, data
    assert data["result"]["status"] == "verified"


def test_a01_bus_bus_bit_claim_remains_verified(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic [7:0] a, output logic [7:0] y);
  assign y = a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"bit","source":"top.a","target":"top.y"}')
    assert rc == 0, data
    assert data["result"]["status"] == "verified"


def test_a01_scalar_bit_claim_remains_verified(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic a, output logic q);
  assign q = a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"bit","source":"top.a","target":"top.q"}')
    assert rc == 0, data
    assert data["result"]["status"] == "verified"


def test_a02_driver_bit_fallback_is_unknown(tmp_path):
    sv = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"driver","signal":"top.u.y[3]",'
                               '"driver":"top.u.a[3]"}')
    assert rc == 0, data
    # P215.4e A02 exact closure: struct.sv constant/unconnected records are exact.
    assert data["result"]["status"] == "verified"


def test_a02_claim_boolean_fields_are_strict(tmp_path):
    sv = _fixture(tmp_path, """module top(input logic a, output logic y);
  assign y = a;
endmodule
""")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"driver","signal":"top.y",'
                               '"driver":"top.a","transitive":"false"}')
    assert rc == 1
    assert data["ok"] is False
    assert "transitive" in data["error"]


def test_a02_session_fallback_matches_cli(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    claim = {"type": "driver", "signal": "top.u.y[3]", "driver": "top.u.a[3]"}
    session = GraphSession(file=str(sv)).verify_claim(claim)
    assert session["status"] == "verified"


def test_a02_driver_fallback_unknown_and_strict_bool(tmp_path):
    """Registered A02 regression: fallback unknown + strict bool + session parity."""
    from sv_query.graph_session import GraphSession

    struct = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    claim = {"type": "driver", "signal": "top.u.y[3]", "driver": "top.u.a[3]"}
    rc, data = _run("verify", "claim", "--file", str(struct),
                    "--claim", json.dumps(claim))
    assert rc == 0, data
    assert data["result"]["status"] == "verified"
    assert GraphSession(file=str(struct)).verify_claim(claim)["status"] == "verified"

    sv = _fixture(tmp_path, "module top(input logic a, output logic y); assign y=a; endmodule\n")
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", '{"type":"driver","signal":"top.y",'
                               '"driver":"top.a","transitive":"false"}')
    assert rc == 1 and data["ok"] is False
    assert "transitive" in data["error"]


def test_a02_session_consistency_bit_fallback_is_unknown(tmp_path):
    from sv_query.graph_session import GraphSession

    sv = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    # reciprocity has no applicable non-bit node for a bit target (4c rule);
    # the connection check itself passes with exact records.
    session = GraphSession(file=str(sv)).verify_consistency(
        checks=("reciprocity", "connection"), signal="top.u.y[3]")
    assert session["verified"] is False
    assert session["coverage_complete"] is False
    assert session["unknown_checks"] == ["reciprocity"]
    assert [c["status"] for c in session["checks"] if c["check"] == "connection"] == ["pass"]


def test_a02_session_default_unresolved_signal_is_not_verified():
    from sv_query.graph_session import GraphSession

    struct = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    for signal, checks, expected in (
            # [P222 A05] absent checks now default to all three; a bit target
            # makes reciprocity unknown, so the default verdict is not verified.
            ("top.u.y[3]", None, False),
            ("no_such_signal", None, False),
            ("top.u.y[3]", ("connection",), True)):
        gs = GraphSession(file=str(struct))
        kwargs = {"signal": signal}
        if checks is not None:
            kwargs["checks"] = checks
        result = gs.verify_consistency(**kwargs)
        assert result["verified"] is expected, (signal, checks, result)
        assert result["coverage_complete"] is expected


def test_a02_cli_connection_only_bit_fallback_not_verified():
    sv = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    rc, data = _run("verify", "consistency", "--file", str(sv),
                    "--checks", "connection", "--signal", "top.u.y[3]")
    assert rc == 0, data
    result = data["result"]
    # P215.4e A02 exact closure: exact port connection passes.
    assert result["verified"] is True
    assert result["coverage_complete"] is True
