"""P202-A4 — instance output connection must target the declared parent net."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json", "--no-cache"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def test_connection_uses_parent_net_not_generate_scope(tmp_path):
    sv = tmp_path / "conn.sv"
    sv.write_text("""module sub(output logic [7:0] rdata_o);
  assign rdata_o = 8'hA5;
endmodule
module top(output logic [7:0] fetch_rdata);
  generate if (1'b1) begin : gen
    sub u_sub(.rdata_o(fetch_rdata));
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.fetch_rdata", "--file", str(sv))
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert row["count"] == 1
    assert [d["id"] for d in row["drivers"]] == ["top.gen.u_sub.rdata_o"]
    rc, nodes = _run("graph", "nodes", "--file", str(sv))
    ids = {n["id"] for n in nodes["result"]["nodes"]}
    assert "top.fetch_rdata" in ids
    assert "top.gen.fetch_rdata" not in ids
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", '{"type":"driver","signal":"top.fetch_rdata",'
                    '"driver":"top.gen.u_sub.rdata_o","transitive":false}',
         "--json"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    claim = json.loads(proc.stdout)
    assert claim["result"]["status"] == "verified"


def test_generate_local_connection_stays_local(tmp_path):
    sv = tmp_path / "local.sv"
    sv.write_text("""module sub(output logic [7:0] rdata_o);
  assign rdata_o = 8'h5A;
endmodule
module top(output logic [7:0] out);
  generate if (1'b1) begin : gen
    logic [7:0] local_sig;
    sub u_sub(.rdata_o(local_sig));
    assign out = local_sig;
  end endgenerate
endmodule
""")
    rc, data = _run("drivers", "top.gen.local_sig", "--file", str(sv))
    assert rc == 0, data
    assert [d["id"] for d in data["result"]["signals"][0]["drivers"]] == [
        "top.gen.u_sub.rdata_o"]
