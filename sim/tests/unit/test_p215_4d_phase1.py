"""P215.4d Phase 1 — query-core exactness.

Covers M2 direct-member precedence over a redundant parent coarse edge, M6/Q2
packed-member fanout/Session/trace parity, and the Q7 contractless-edge claim
mapping.
"""
from __future__ import annotations

from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.unified_tracer import UnifiedTracer

STRUCT = """typedef struct packed { logic [7:0] data; logic [7:0] other; } a_t;
typedef struct packed { logic [7:0] other; logic [7:0] data; } b_t;
module top(input logic [7:0] din, output logic [7:0] dout);
  a_t p1; b_t p2;
  assign p1.data = din; assign p1.other = 8'hAA;
  assign p2 = p1; assign dout = p2.data;
endmodule
"""

PACKED_UNKNOWN = """module top(input logic [7:0] x, output logic [7:0] ya, yb);
typedef struct packed { logic [3:0] a; logic [3:0] b; } t_t;
t_t p;
function automatic t_t ext(input logic [7:0] v); ext = v; endfunction
assign p = ext(x);
assign ya = p.a; assign yb = p.b;
endmodule
"""

REAL = "module top; real r; wire [7:0] w = r; endmodule"


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def test_direct_member_precedence_is_exact_not_parent_unknown():
    graph = _graph(STRUCT)
    tracer = SignalTracer(graph)
    depth1 = tracer.trace_fanin_outcome("top.p2.data", depth=1)
    assert [n.id for n in depth1.nodes] == ["top.p1.other"]
    assert depth1.unknown is None
    default = tracer.trace_fanin_outcome("top.p2.data")
    assert [n.id for n in default.nodes] == ["top.p1.other", "8'd170"]
    assert default.unknown is None


def test_unknown_packed_member_fanout_is_empty_plus_unknown():
    graph = _graph(PACKED_UNKNOWN)
    tracer = SignalTracer(graph)
    fanout = tracer.trace_fanout_outcome("top.p.a")
    assert fanout.nodes == ()
    assert fanout.unknown is not None
    assert fanout.unknown.kind == "packed_member_unknown_mapping"
    assert fanout.unknown.dependencies == ("top.p",)
    chain = tracer.trace("top.p.a")
    assert chain.loads == []
    assert chain.precision == "unknown"
    assert chain.query_unknown.kind == "packed_member_unknown_mapping"


def test_exact_packed_member_fanout_stays_exact():
    graph = _graph("""module top(input logic [7:0] d, output logic [7:0] o);
typedef struct packed { logic [7:0] f; logic [7:0] g; } t_t;
t_t s;
assign s.f = d;
assign o = s.f;
endmodule
""")
    fanout = SignalTracer(graph).trace_fanout_outcome("top.s.f")
    assert [n.id for n in fanout.nodes] == ["top.o"]
    assert fanout.unknown is None


def test_contractless_edge_claim_is_unknown(tmp_path):
    sv = tmp_path / "real.sv"
    sv.write_text(REAL)
    import json
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    claim = {"type": "driver", "signal": "top.w", "driver": "top.r"}
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "verify", "claim", "--file", str(sv),
         "--claim", json.dumps(claim), "--json"],
        cwd=root, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-300:]
    result = json.loads(proc.stdout)["result"]
    assert result["status"] == "unknown"
    assert result["machine"]["unknown_kind"] in (
        "missing_driver_contract", "unknown_layout")
