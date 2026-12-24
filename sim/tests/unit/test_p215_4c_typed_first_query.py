"""P215.4c — typed-first query fallback removal: explicit unknown only."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sv_query.trace.core.graph.models import (
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
)
from sv_query.trace.core.query import query_provenance as qp
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]


def _run(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    try:
        data = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": proc.stdout[:1000]}
    return proc.returncode, data


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


def _fanin(sv: Path, sig: str, depth: int | None = None, *extra: str) -> dict:
    args = ["trace", "fanin", sig, "--file", str(sv), "--json", "--no-cache"]
    if depth is not None:
        args += ["--depth", str(depth)]
    args += list(extra)
    rc, data = _run(*args)
    assert rc == 0, data
    return data["result"]["signals"][0]


def _fanout(sv: Path, sig: str) -> dict:
    rc, data = _run("trace", "fanout", sig, "--file", str(sv),
                    "--json", "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _fanout_depth(sv: Path, sig: str, depth: int | None) -> dict:
    args = ["trace", "fanout", sig, "--file", str(sv), "--json", "--no-cache"]
    if depth is not None:
        args += ["--depth", str(depth)]
    rc, data = _run(*args)
    assert rc == 0, data
    return data["result"]["signals"][0]


def _profile(sv: Path, sig: str) -> dict:
    rc, data = _run("trace", "profile", sig, "--file", str(sv), "--json")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _claim(sv: Path, **claim) -> dict:
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", json.dumps(claim), "--json")
    assert rc == 0, data
    return data["result"]


def _session(sv: Path):
    from sv_query.graph_session import GraphSession
    return GraphSession(file=str(sv), use_cache=False)


def _graph(src: str) -> SignalGraph:
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


# ---------------------------------------------------------------------------
# Shared QueryUnknown / metadata precedence unit controls
# ---------------------------------------------------------------------------

def test_reason_table_closed_and_merge_rank():
    # P215.4d adds one additive closed kind (21 -> 22).  Existing kinds keep
    # their semantics; the new kind ranks after the five 4c legacy kinds and
    # before bit_node_missing.
    assert len(qp.REASON_TEXT) == 22
    assert len(qp.NEW_QUERY_UNKNOWN_KINDS) == 19
    assert qp.MARKER_ONLY_KINDS == {
        "dynamic_index", "function_call", "runtime_system_call"}
    assert "legacy_snapshot_exactness_layout" in qp.NEW_QUERY_UNKNOWN_KINDS
    a = qp.make_unknown("legacy_expression_mapping", ["top.b", "top.a"])
    b = qp.make_unknown("bit_node_missing")
    assert a.dependencies == ("top.a", "top.b")
    assert a.reason == qp.REASON_TEXT["legacy_expression_mapping"]
    merged = qp.merge_unknown(a, b)
    assert merged.kind == "bit_node_missing"
    assert qp.merge_unknown(b, a).kind == "bit_node_missing"
    legacy = qp.make_unknown("legacy_snapshot_port_layout")
    exactness = qp.make_unknown("legacy_snapshot_exactness_layout")
    assert qp.merge_unknown(legacy, exactness).kind == "legacy_snapshot_port_layout"
    assert qp.merge_unknown(exactness, b).kind == "legacy_snapshot_exactness_layout"


def test_node_metadata_precedence_shapes():
    graph = _graph("""module top(input logic [3:0] d, output logic [3:0] o);
  logic [1:0] q;
  logic [3:0] w;
  logic [1:0] mem [0:3];
  logic [1:0] m [0:1][0:3];
  typedef struct packed { logic [1:0] f; logic g; } s_t;
  typedef struct { logic [1:0] f; logic g; } su_t;
  s_t s;
  su_t su;
  always_comb mem[0] = d;
  always_comb m[0][0] = d;
  always_comb s.f = d;
  always_comb su.f = d;
  assign q = d[1:0];
  assign w = d;
endmodule""")
    for nid in ("top.q", "top.w"):
        assert qp.classify_node(graph, nid).precision == "bus"
    assert qp.classify_node(graph, "top.mem[0]").precision == "bus"
    assert qp.classify_node(graph, "top.m[0][0]").precision == "bus"
    assert qp.classify_node(graph, "top.s.f").precision == "bus"
    assert qp.classify_node(graph, "top.s.g").precision == "bit"
    assert qp.classify_node(graph, "top.su.f").precision == "bus"
    assert qp.classify_node(graph, "top.su.g").precision == "bit"
    assert qp.semantic_bit_index(graph, "top.s.g") == 0


def test_closed_placeholder_unknowns():
    graph = _graph("""module top();
  logic [1:0][3:0] arr;
  logic [3:0] x;
  assign x = 4'hA;
  always_comb arr[1] = x;
endmodule""")
    layout = qp.classify_node(graph, "top.arr[1]")
    assert layout.precision == "unknown"
    assert layout.unknown.kind == "unknown_layout"
    # width None directly overrides any direct edge.
    graph2 = SignalGraph()
    graph2.add_trace_node(TraceNode(
        id="top.u", name="u", module="top", kind=NodeKind.SIGNAL, width=None))
    graph2.add_trace_node(TraceNode(
        id="top.v", name="v", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0)))
    graph2.add_trace_edge(TraceEdge(
        src="top.u", dst="top.v", kind=EdgeKind.DRIVER))
    out = SignalTracer(graph2).trace_fanin_outcome("top.v")
    assert out.nodes == ()
    assert out.unknown is not None and out.unknown.kind == "unknown_layout"


def test_target_resolution_naming_tokens():
    graph = _graph("""module top(input logic [3:0] a, output logic [7:0] y);
  logic [1:0][3:0] arr;
  logic [1:0] mem [0:3];
  always_comb mem[0] = a;
  assign arr[1] = a;
  assign y[7:4] = a;
endmodule""")
    assert qp.resolve_target(graph, "top.y[3]").resolution == "bit_unknown"
    assert qp.resolve_target(graph, "top.mem[9]").resolution == "array_element_missing"
    assert qp.resolve_target(graph, "top.arr[1][9]").resolution == "packed_element_missing"
    assert qp.resolve_target(graph, "top.y[3]").unknown.kind == "bit_node_missing"
    assert qp.resolve_target(graph, "top.nope").resolution == "not_found"
    assert qp.resolve_target(graph, "top.y[7]").resolution == "exact"


# ---------------------------------------------------------------------------
# F-MISSING-BIT / F-DEPTH-PARITY / F-EXACT-EMPTY-VS-UNKNOWN
# ---------------------------------------------------------------------------

def test_f_missing_bit_depth_parity(tmp_path):
    sv = _fixture(tmp_path, "missing.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    for depth in (1, 2, None):
        row = _fanin(sv, "top.y[3]", depth)
        assert row["resolution"] == "bit_unknown"
        assert row["drivers"] == []
        assert row["precision"] == "unknown"
        assert row["coarse_fallback"] is False
        assert row["bit_fallback"] is True
        assert row["driver_count"] == 0
        assert row["driver_conflict"] == "unknown"
        assert row["query_unknown"] == {
            "kind": "bit_node_missing",
            "reason": qp.REASON_TEXT["bit_node_missing"],
            "dependencies": [],
        }


def test_f_depth_parity_whole_scalar_control(tmp_path):
    sv = _fixture(tmp_path, "depth.sv", """module top();
  logic [3:0] a;
  logic b;
  assign b = a[0];
  assign b = a[1];
endmodule
""")
    for depth in (1, 2, None):
        row = _fanin(sv, "top.b[0]", depth)
        assert row["drivers"] == []
        assert row["resolution"] == "bit_unknown"
        assert row["precision"] == "unknown"
    whole = _fanin(sv, "top.b")
    assert {d["id"] for d in whole["drivers"]} == {"top.a[0]", "top.a[1]"}
    assert whole["precision"] in ("bit", "unknown")
    assert whole["resolution"] == "exact"


def test_f_exact_empty_vs_unknown(tmp_path):
    sv = _fixture(tmp_path, "empty.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    exact = _fanin(sv, "top.a[0]")
    assert exact["resolution"] == "exact"
    assert exact["precision"] == "bit"
    assert exact["drivers"] == []
    assert "query_unknown" not in exact
    assert exact["bit_fallback"] is False
    missing = _fanin(sv, "top.y[3]")
    assert missing["resolution"] == "bit_unknown"
    assert missing["precision"] == "unknown"
    assert missing["query_unknown"]["kind"] == "bit_node_missing"
    assert missing["bit_fallback"] is True


# ---------------------------------------------------------------------------
# F-LEGACY-EXPR-UNKNOWN / F-CONCAT-UNKNOWN / F-VIRTUAL-NODE
# ---------------------------------------------------------------------------

def test_f_legacy_expr_unknown_and_absorption(tmp_path):
    sv = _fixture(tmp_path, "and.sv", """module top();
  logic [7:0] a, b, s;
  logic y;
  assign s = a & b;
  assign y = s[3];
endmodule
""")
    row = _fanin(sv, "top.s[3]")
    assert row["drivers"] == []
    assert row["precision"] == "unknown"
    assert row["driver_count"] == 0
    assert row["multi_driver"] is False
    assert row["conditional_drivers"] is False
    assert row["driver_conflict"] == "unknown"
    assert row["query_unknown"]["kind"] == "legacy_expression_mapping"
    assert row["query_unknown"]["dependencies"] == ["top.a", "top.b"]
    for driver in ("top.a", "top.b", "top.a[3]"):
        assert _claim(sv, type="driver", signal="top.s[3]",
                      driver=driver)["status"] == "unknown"

    depth1 = _fanin(sv, "top.y", 1)
    assert [d["id"] for d in depth1["drivers"]] == ["top.s[3]"]
    assert depth1["precision"] == "bit"
    assert "query_unknown" not in depth1
    assert _claim(sv, type="driver", signal="top.y",
                  driver="top.s[3]")["status"] == "verified"

    deep = _fanin(sv, "top.y")
    assert [d["id"] for d in deep["drivers"]] == ["top.s[3]"]
    assert deep["precision"] == "unknown"
    assert deep["query_unknown"]["kind"] == "legacy_expression_mapping"
    assert deep["query_unknown"]["dependencies"] == ["top.a", "top.b"]
    assert _claim(sv, type="driver", signal="top.y", driver="top.a",
                  transitive=True)["status"] == "unknown"


def test_f_concat_unknown_and_direct_literal_control(tmp_path):
    sv = _fixture(tmp_path, "concat.sv", """module top();
  logic [3:0] c;
  logic [15:8] h;
  logic [11:0] d;
  assign h = {c, 4'hA};
  assign d = 12'hA5B;
endmodule
""")
    # P215.4d R1/M1 supersedes the F-CONCAT-UNKNOWN row: exact declared bits.
    expected = {"top.h[8]": "1'b0", "top.h[11]": "1'b1",
                "top.h[12]": "top.c[0]", "top.h[15]": "top.c[3]"}
    for sig, driver in expected.items():
        row = _fanin(sv, sig)
        assert row["resolution"] == "exact"
        assert row["bit_fallback"] is False
        assert [d["id"] for d in row["drivers"]] == [driver]
        assert row["precision"] == "bit"
        assert row["driver_count"] == 1
        assert row["driver_conflict"] == "none"
        assert _claim(sv, type="driver", signal=sig,
                      driver=driver)["status"] == "verified"
    direct = _fanin(sv, "top.d[11]")
    assert [d["id"] for d in direct["drivers"]] == ["1'b1"]
    assert direct["resolution"] == "exact"
    assert direct["bit_fallback"] is False
    assert direct["driver_count"] == 1
    assert direct["driver_conflict"] == "none"
    assert _claim(sv, type="driver", signal="top.d[11]",
                  driver="1'b1")["status"] == "verified"


def test_f_virtual_node_gone(tmp_path):
    sv = _fixture(tmp_path, "struct.sv", """typedef struct packed { logic [7:0] a; logic [7:0] b; } t_t;
module top(input logic [7:0] x, output logic [7:0] ya);
  t_t p;
  assign p = {x, 8'h00};
  assign ya = p.a;
endmodule
""")
    # P215.4d R1/M1 supersedes the P215.3.2g virtual-node negative: p.b[0] is
    # the exact canonical literal bit and the id exists in the graph.
    row = _fanin(sv, "top.p.b[0]")
    assert row["resolution"] == "exact"
    assert [d["id"] for d in row["drivers"]] == ["1'b0"]
    graph = _graph(sv.read_text())
    for d in row["drivers"]:
        assert d["id"] in graph.nodes()


# ---------------------------------------------------------------------------
# F-PACKEDMD-PRECISION / F-PACKED-MEMBER / F-ARRAY-MISSING
# ---------------------------------------------------------------------------

def test_f_packedmd_precision_internal_and_output_port(tmp_path):
    internal = _fixture(tmp_path, "packedmd_i.sv", """module top();
  logic [1:0][3:0] arr;
  logic [3:0] x;
  assign x = 4'hA;
  always_comb arr[1] = x;
endmodule
""")
    output = _fixture(tmp_path, "packedmd_o.sv", """module top(output logic [1:0][3:0] arr,
  input logic [3:0] x);
  assign arr[1] = x;
endmodule
""")
    for sv in (internal, output):
        row = _fanin(sv, "top.arr[1]")
        assert row["resolution"] == "exact"
        assert row["precision"] == "unknown"
        assert row["drivers"] == []
        assert row["coarse_fallback"] is False
        assert row["bit_fallback"] is False
        assert row["query_unknown"]["kind"] == "unknown_layout"
        assert row["driver_count"] == 0
        assert row["driver_conflict"] == "unknown"
        profile = _profile(sv, "top.arr[1]")
        assert profile["resolution"] == "exact"
        assert profile["precision"] == "unknown"
        assert profile["bit"] is None
        assert profile["query_unknown"]["kind"] == "unknown_layout"
        assert _claim(sv, type="driver", signal="top.arr[1]",
                      driver="top.x[0]")["status"] == "unknown"
        assert _claim(sv, type="driver", signal="top.arr[1]",
                      driver="top.x")["status"] == "unknown"


def test_f_packed_member_controls(tmp_path):
    packed = _fixture(tmp_path, "packed_member.sv", """typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(input logic [3:0] d, output logic [1:0] o, output logic og);
  s_t s;
  always_comb s.f = d;
  always_comb s.g = d[0];
  assign o = s.f;
  assign og = s.g;
endmodule
""")
    for sig, prec in (("top.s.f", "bus"), ("top.s.g", "bit")):
        row = _fanin(packed, sig)
        assert row["resolution"] == "exact"
        assert row["precision"] == prec
        assert row["coarse_fallback"] is False
        assert row["bit_fallback"] is False
        assert "query_unknown" not in row
        assert [d["id"] for d in row["drivers"]] == (
            ["top.d"] if sig == "top.s.f" else ["top.d[0]"])
        assert row["driver_count"] == 1
        assert row["driver_conflict"] == "none"
        assert _claim(packed, type="driver", signal=sig,
                      driver=row["drivers"][0]["id"])["status"] == "verified"

    nested = _fixture(tmp_path, "nested_member.sv", """typedef struct packed { logic [1:0] f; logic g; } inner_t;
typedef struct packed { logic [1:0] x; inner_t i; logic z; } outer_t;
module top(input logic [3:0] d);
  outer_t s;
  always_comb s.i.f = d;
endmodule
""")
    row = _fanin(nested, "top.s.i.f")
    assert row["resolution"] == "exact" and row["precision"] == "bus"
    assert [d["id"] for d in row["drivers"]] == ["top.d"]
    assert row["driver_count"] == 1 and "query_unknown" not in row
    assert _claim(nested, type="driver", signal="top.s.i.f",
                  driver="top.d")["status"] == "verified"

    unpacked = _fixture(tmp_path, "unpacked_struct.sv", """typedef struct { logic [1:0] f; logic g; } su_t;
module top(input logic [3:0] d);
  su_t s;
  always_comb s.f = d;
endmodule
""")
    row = _fanin(unpacked, "top.s.f")
    assert row["resolution"] == "exact" and row["precision"] == "bus"
    assert [d["id"] for d in row["drivers"]] == ["top.d"]
    assert row["driver_count"] == 1 and "query_unknown" not in row
    assert _claim(unpacked, type="driver", signal="top.s.f",
                  driver="top.d")["status"] == "verified"

    struct_arr = _fixture(tmp_path, "struct_arr.sv", """typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(input logic [3:0] d);
  s_t s [0:3];
  always_comb s[0].f = d;
endmodule
""")
    row = _fanin(struct_arr, "top.s[0].f")
    assert row["resolution"] == "exact" and row["precision"] == "bus"
    assert "query_unknown" not in row
    assert [d["id"] for d in row["drivers"]] == ["top.d"]

    profile = _profile(packed, "top.s.f")
    assert profile["precision"] == "bus"
    assert profile["bit"]["kind"] is None
    assert profile["bit"]["select"] is None
    assert profile["bit"]["offset"] is None
    profile_bit = _profile(packed, "top.s.g")
    assert profile_bit["precision"] == "bit"
    assert profile_bit["bit"]["kind"] == "bit"
    assert profile_bit["bit"]["select"] == "0"
    assert profile_bit["bit"]["offset"] == 0


def test_f_array_missing_and_element_controls(tmp_path):
    sv = _fixture(tmp_path, "arr.sv", """module top(input logic [3:0] d, output logic [3:0] o);
  logic [1:0] mem [0:3];
  always_comb begin
    mem[0] = d;
    mem[1] = d;
  end
  assign o = mem[1];
endmodule
""")
    for sig in ("top.mem[0]", "top.mem[1]"):
        row = _fanin(sv, sig)
        assert row["resolution"] == "exact"
        assert row["precision"] == "bus"
        assert row["coarse_fallback"] is False
        assert row["bit_fallback"] is False
        assert "query_unknown" not in row
        assert [d["id"] for d in row["drivers"]] == ["top.d"]
        assert row["driver_count"] == 1
        assert row["driver_conflict"] == "none"
        assert _claim(sv, type="driver", signal=sig,
                      driver="top.d")["status"] == "verified"
        profile = _profile(sv, sig)
        assert profile["precision"] == "bus"
        assert profile["bit"]["kind"] == "element"
        assert profile["bit"]["select"] is None
        assert profile["bit"]["offset"] is None
    missing = _fanin(sv, "top.mem[9]")
    assert missing["resolution"] == "array_element_missing"
    assert missing["precision"] == "unknown"
    assert missing["drivers"] == []
    assert missing["bit_fallback"] is False
    assert missing["query_unknown"]["kind"] == "array_element_missing"
    assert _claim(sv, type="driver", signal="top.mem[9]",
                  driver="top.d")["status"] == "unknown"

    nested = _fixture(tmp_path, "arr2d.sv", """module top(input logic [3:0] d);
  logic [1:0] m [0:1][0:3];
  always_comb begin m[0][0] = d; m[0][1] = d; end
endmodule
""")
    for sig in ("top.m[0][0]", "top.m[0][1]"):
        row = _fanin(nested, sig)
        assert row["resolution"] == "exact"
        assert row["precision"] == "bus"
        assert row["coarse_fallback"] is False
        assert [d["id"] for d in row["drivers"]] == ["top.d"]
        assert _claim(nested, type="driver", signal=sig,
                      driver="top.d")["status"] == "verified"


def test_f_parented_slice_exact_control(tmp_path):
    sv = _fixture(tmp_path, "slice.sv", """module top(input logic [3:0] d);
  logic [7:0] w;
  always_comb w[1:0] = d;
endmodule
""")
    row = _fanin(sv, "top.w[1:0]")
    assert row["resolution"] == "exact"
    assert row["precision"] == "bus"
    assert row["coarse_fallback"] is False
    assert "query_unknown" not in row
    assert [d["id"] for d in row["drivers"]] == ["top.d"]
    assert _claim(sv, type="driver", signal="top.w[1:0]",
                  driver="top.d")["status"] == "verified"
    prof = _profile(sv, "top.w[1:0]")
    assert prof["precision"] == "bus"
    assert prof["bit"]["kind"] == "range"
    assert prof["bit"]["select"] is None
    assert prof["bit"]["offset"] is None


# ---------------------------------------------------------------------------
# F-ENDPOINT-FALLBACK-GONE / F-NAME-NONBIT / F-BIT-HINT-ELEMENT
# ---------------------------------------------------------------------------

def test_f_endpoint_fallback_gone_static_and_unknown():
    import importlib.util
    assert importlib.util.find_spec(
        "sv_query.trace.core.query.endpoint_fallback") is None
    for rel in Path("src/sv_query").rglob("*.py"):
        if "core/query" not in rel.as_posix():
            continue
        text = rel.read_text(encoding="utf-8")
        assert "compile_graph" not in text, rel
        assert "endpoint_fallback" not in text, rel
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.y", name="y", module="top", kind=NodeKind.SIGNAL,
        width=(7, 0)))
    tracer = SignalTracer(graph)
    outcome = tracer.trace_fanin_outcome("top.y[0]", depth=1)
    assert outcome.nodes == ()
    assert outcome.unknown is not None
    assert outcome.unknown.kind == "bit_node_missing"
    assert tracer.trace_fanout_outcome("top.y[0]", depth=1).unknown.kind == (
        "bit_node_missing")


def test_f_bit_hint_excludes_packed_element():
    from sv_query.cli.core.semantic._bit_hints import bit_hint_payload
    graph = _graph("""module top();
  logic [1:0][3:0] arr;
  logic [3:0] x;
  assign x = 4'hA;
  always_comb arr[1] = x;
endmodule""")
    payload = bit_hint_payload(graph, "top.arr", "drivers")
    bit_ids = {row["id"] for row in payload.get("bit_nodes", [])}
    assert "top.arr[1]" not in bit_ids
    # metadata-less synthetic id is never semantic bit identity
    graph.add_trace_node(TraceNode(
        id="top.syn[4]", name="syn[4]", module="top",
        kind=NodeKind.SIGNAL, width=(0, 0)))
    assert qp.semantic_bit_index(graph, "top.syn[4]") is None


# ---------------------------------------------------------------------------
# F-TYPED-EXACT-CONTROLS (declaration widths / nested chains / scalar)
# ---------------------------------------------------------------------------

def test_f_typed_exact_controls_declarations(tmp_path):
    _fixture(tmp_path, "decl.sv", """module top(input logic [3:0] d, input logic [1:0] a);
  logic [1:0] q;
  output logic [1:0] sel;
  logic [1:0] fsm_state;
  logic [3:0] w;
  assign q = a;
  assign sel = a;
  assign w = d;
endmodule
""")
    # output port declared separately is invalid in ANSI module; use fixture form
    sv2 = _fixture(tmp_path, "decl2.sv", """module top(input logic [3:0] d, input logic [1:0] a,
  output logic [1:0] sel);
  logic [1:0] q;
  logic [1:0] fsm_state;
  logic [3:0] w;
  assign q = a;
  assign sel = a;
  assign w = d;
endmodule
""")
    for sig in ("top.q", "top.sel", "top.fsm_state", "top.w"):
        row = _fanin(sv2, sig)
        assert row["resolution"] == "exact"
        assert row["precision"] == "bus"
        assert row["coarse_fallback"] is False
        assert "query_unknown" not in row
    q_row = _fanin(sv2, "top.q")
    assert [d["id"] for d in q_row["drivers"]] == ["top.a"]
    assert q_row["driver_count"] == 1


# ---------------------------------------------------------------------------
# F-LEGACY-SNAPSHOT-UNKNOWN (per flag)
# ---------------------------------------------------------------------------

def _save_stale_snapshot(tmp_path: Path, src: str, tag: str, remove_markers: tuple[str, ...]):
    from sv_query.trace.core.snapshot_manager import SnapshotManager
    graph = _graph(src)
    payload = graph.to_dict()
    for key in remove_markers:
        payload.pop(key, None)
    payload["module_graph"] = {"module_ports": {}, "instances": {}}
    snaps = tmp_path / "snaps"
    SnapshotManager(str(snaps)).save(tag, payload, files=["t.sv"])
    return snaps


def test_f_legacy_snapshot_unknown_per_flag(tmp_path):
    import os
    cases = [
        ("port", "module top(input logic a, output logic y); assign y=a; endmodule",
         "legacy_port_layout", "legacy_snapshot_port_layout", "top.y"),
        ("element", "module top(); logic [1:0][7:0] p; logic [7:0] y; assign y=p[0]; endmodule",
         "legacy_element_layout", "legacy_snapshot_element_layout", "top.p[0]"),
        ("expression", "module top(); logic [7:0] p; logic [7:0] y; assign y=p; endmodule",
         "legacy_expression_layout", "legacy_snapshot_expression_layout", "top.y"),
    ]
    for name, src, flag, kind, target in cases:
        graph = _graph(src)
        payload = graph.to_dict()
        marker = {
            "legacy_port_layout": "port_layout_authority",
            "legacy_element_layout": "element_layout_authority",
            "legacy_expression_layout": "expression_layout_authority",
        }[flag]
        payload.pop(marker, None)
        if flag == "legacy_element_layout":
            for node in payload.get("nodes", []):
                if node.get("id") == target:
                    node["width"] = [1, 0]
                    extra = node.setdefault("extra", {})
                    for key in ("layout_source", "layout_ref", "ref_select"):
                        extra.pop(key, None)
        if flag == "legacy_expression_layout":
            for edge in payload.get("edges", []):
                (edge.get("extra") or {}).pop("resolved_driver", None)
        payload["module_graph"] = {"module_ports": {}, "instances": {}}
        snaps = tmp_path / f"snaps_{name}"
        from sv_query.trace.core.snapshot_manager import SnapshotManager
        SnapshotManager(str(snaps)).save(f"s_{name}", payload, files=["t.sv"])
        env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps)}
        proc = subprocess.run(
            [sys.executable, "run_cli.py", "trace", "fanin", target,
             "--from-snapshot", f"s_{name}", "--json"],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stderr[-300:]
        row = json.loads(proc.stdout)["result"]["signals"][0]
        assert row["resolution"] in ("exact", "relative"), (name, row)
        assert row["precision"] == "unknown"
        assert row["query_unknown"]["kind"] == kind, name
        assert row["drivers"] == []
        assert row["driver_count"] == 0

        # profile projection (in-process snapshot hydration)
        from sv_query.cli.core.semantic.trace_profile import _profile_signal
        from sv_query.trace.core.snapshot_manager import SnapshotManager
        snap = SnapshotManager(str(snaps)).load(f"s_{name}")
        tr = UnifiedTracer(sources={}, log_level="ERROR")
        tr.load_snapshot(snap)
        prof = _profile_signal(tr, tr.get_graph(), target)
        assert prof["precision"] == "unknown"
        assert prof["query_unknown"]["kind"] == kind

        claim = {"type": "driver", "signal": target, "driver": "top.a"}
        proc = subprocess.run(
            [sys.executable, "run_cli.py", "verify", "claim",
             "--from-snapshot", f"s_{name}", "--claim", json.dumps(claim),
             "--json"], cwd=ROOT, env=env, capture_output=True, text=True,
            timeout=120)
        assert proc.returncode == 0, proc.stderr[-300:]
        result = json.loads(proc.stdout)["result"]
        assert result["status"] == "unknown"
        assert result["machine"]["unknown_kind"] == kind
        assert result["machine"]["query_unknown"]["kind"] == kind


# ---------------------------------------------------------------------------
# F-PORT-A02-UNKNOWN / F-UNKNOWN-CLAIM-NEG / F-PROFILE-PARITY / F-STATS-UNKNOWN
# ---------------------------------------------------------------------------

def test_f_port_a02_unknown_cli_and_session():
    struct = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    claim = {"type": "driver", "signal": "top.u.y[3]", "driver": "top.u.a[3]"}
    # P215.4e A02 exact closure (supersedes the P215.4c unknown expectation).
    assert _claim(struct, **claim)["status"] == "verified"
    r = _claim(struct, **claim)
    assert r.get("machine", {}).get("unknown_kind") is None
    assert r.get("machine", {}).get("query_unknown") is None
    with _session(struct) as gs:
        session = gs.verify_claim(claim)
    assert session["status"] == "verified"
    assert session.get("machine", {}).get("unknown_kind") is None


def test_f_unknown_claim_negative_driver_bit_path(tmp_path):
    sv = _fixture(tmp_path, "claims.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    for claim in (
        {"type": "driver", "signal": "top.y[3]", "driver": "top.a[0]"},
        {"type": "bit", "source": "top.a[0]", "target": "top.y[3]"},
        {"type": "path", "from": "top.a[0]", "to": "top.y[3]"},
        {"type": "path", "from": "top.a[0]", "to": "top.y[3]",
         "nodes": ["top.a", "top.y[3]"]},
    ):
        result = _claim(sv, **claim)
        assert result["status"] == "unknown", (claim, result)
        machine = result["machine"]
        assert machine["unknown_kind"] == "bit_node_missing"
        assert machine["query_unknown"]["kind"] == "bit_node_missing"
        assert machine["unknown_kind"] in qp.NEW_QUERY_UNKNOWN_KINDS
    # identity error is unresolved_endpoint without query_unknown
    missing = _claim(sv, type="driver", signal="top.nope", driver="top.a")
    assert missing["status"] == "unknown"
    assert missing["machine"]["unknown_kind"] == "unresolved_endpoint"
    assert "query_unknown" not in missing["machine"]
    # depth-1 direct control
    direct = _claim(sv, type="driver", signal="top.y[7]", driver="top.a[3]")
    assert direct["status"] == "verified"


def test_f_stats_unknown_exact_subset(tmp_path):
    sv = _fixture(tmp_path, "stats.sv", """module top();
  logic [7:0] a, b, s, y;
  assign s = a & b;
  assign y = s[3];
endmodule
""")
    row = _fanin(sv, "top.s[3]")
    assert row["driver_count"] == 0
    assert row["multi_driver"] is False
    assert row["conditional_drivers"] is False
    assert row["driver_conflict"] == "unknown"
    assert row["driver_conflict_analysis"]["method"] == "query_unknown"
    deep = _fanin(sv, "top.y")
    assert deep["driver_count"] == 1
    assert deep["multi_driver"] is False
    assert deep["driver_conflict"] == "unknown"
    assert deep["query_unknown"]["dependencies"] == ["top.a", "top.b"]


# ---------------------------------------------------------------------------
# F-PROFILE-PARITY / F-EVIDENCE-UNKNOWN
# ---------------------------------------------------------------------------

def test_f_profile_parity_unknown_and_exact(tmp_path):
    sv = _fixture(tmp_path, "prof.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    missing = _profile(sv, "top.y[3]")
    assert missing["resolution"] == "bit_unknown"
    assert missing["precision"] == "unknown"
    assert missing["bit"] is None
    assert missing["query_unknown"]["kind"] == "bit_node_missing"
    assert missing["driver_count"] == 0 and missing["load_count"] == 0
    exact = _profile(sv, "top.a[0]")
    assert exact["resolution"] == "exact"
    assert exact["precision"] == "bit"
    assert exact["bit"]["kind"] == "bit"
    assert exact["bit"]["select"] == "0"
    assert exact["bit"]["offset"] == 0
    assert "query_unknown" not in exact


def test_f_evidence_unknown(tmp_path):
    sv = _fixture(tmp_path, "ev.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    rc, data = _run("trace", "evidence", "top.y[3]", "--file", str(sv),
                    "--json", "--no-cache")
    assert rc == 0, data
    row = data["result"]["signals"][0]
    assert row["resolution"] == "bit_unknown"
    assert row["precision"] == "unknown"
    assert row["query_unknown"]["kind"] == "bit_node_missing"
    assert row["evidence"] == []
    assert row["error"] == ""


# ---------------------------------------------------------------------------
# F-BITS-ARGS
# ---------------------------------------------------------------------------

def test_f_bits_args_unknown_shapes(tmp_path):
    sv = _fixture(tmp_path, "bits.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    rc, data = _run("paths", "top.a", "top.y", "--bits", "1,3",
                    "--directed", "--file", str(sv), "--json")
    assert rc == 0, data
    assert data["ok"] is True
    assert data["src_resolved"] == "top.a[1]"
    assert data["dst_resolved"] is None
    assert data["found"] is None
    assert data["path"] is None
    assert data["count"] == 0 if "count" in data else True
    assert data["query_unknown"]["kind"] == "bit_node_missing"
    dst = data["bits"]["dst"]
    assert dst["resolved"] is None
    assert dst["precision"] == "unknown"
    assert dst["coarse_fallback"] is False
    assert dst["kind"] == "bit_unknown"
    assert dst["query_unknown"]["kind"] == "bit_node_missing"

    rc, data = _run("paths", "top.a", "top.y", "--bits", "1,3",
                    "--all", "--directed", "--file", str(sv), "--json")
    assert rc == 0, data
    assert data["found"] is None
    assert data["count"] == 0
    assert data["truncated"] is False
    assert data["all_paths"] == []
    assert data["query_unknown"]["kind"] == "bit_node_missing"

    rc, data = _run("dataflow", "analyze", "top.a", "top.y",
                    "--bits", "1,3", "--file", str(sv), "--json")
    assert rc == 0, data
    r = data["result"]
    assert r["from_resolved"] == "top.a[1]"
    assert r["to_resolved"] is None
    assert r["is_reachable"] is None
    assert r["search_status"] == "unknown"
    assert r["paths"] == []
    assert r["query_unknown"]["kind"] == "bit_node_missing"

    rc, data = _run("trace", "impact", "top.y", "--bits", "3",
                    "--file", str(sv), "--json", "--no-cache")
    assert rc == 0, data
    sig = data["result"]["signals"][0]
    assert sig["resolved_signal"] is None
    assert sig["precision"] == "unknown"
    assert sig["resolution"] == "bit_unknown"
    assert sig["total_paths"] == 0
    assert sig["paths"] == []
    assert sig["query_unknown"]["kind"] == "bit_node_missing"

    # exact bit endpoint unchanged
    rc, data = _run("paths", "top.a", "top.y", "--bits", "1,5",
                    "--directed", "--file", str(sv), "--json")
    assert rc == 0, data
    assert data["src_resolved"] == "top.a[1]"
    assert data["dst_resolved"] == "top.y[5]"
    assert data["found"] is True
    assert data["bits"]["src"]["precision"] == "bit"


# ---------------------------------------------------------------------------
# F-CONFIDENCE-UNKNOWN / F-TRACE-DETAILED-UNKNOWN / F-CONSISTENCY-UNKNOWN
# ---------------------------------------------------------------------------

def test_f_confidence_and_detailed_unknown(tmp_path):
    sv = _fixture(tmp_path, "conf.sv", """module top(input logic [7:0] a, b, input logic sel);
  logic [7:0] y;
  assign y = a & b;
  assign y[3] = 1'b0;
endmodule
""")
    tracer = UnifiedTracer(sources={"t.sv": sv.read_text()}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    chain = tracer.trace_detailed("top.y[3]")
    assert chain.query_unknown is not None
    assert chain.query_unknown.kind == "legacy_expression_mapping"
    assert chain.confidence == "uncertain"
    # exact local driver remains in the exact-only subset (UNKNOWN absorbs row)
    assert [d.id for d in chain.drivers] == ["1'b0"]
    # exact precise bit is high confidence
    exact = tracer.trace_detailed("top.a[3]")
    assert exact.confidence == "uncertain"  # input port has no drivers
    # missing target chain carries unknown
    missing = tracer.trace_detailed("top.y[9]")
    assert missing.query_unknown is not None
    assert missing.confidence == "uncertain"
    drivers, outcome = tracer.trace_fanin_detailed_outcome("top.y[3]")
    assert [d.id for d in drivers] == ["1'b0"]
    assert outcome.unknown.kind == "legacy_expression_mapping"


def test_f_consistency_unknown_and_reciprocity(tmp_path):
    sv = _fixture(tmp_path, "cons.sv", """module top(input logic a, output logic y);
  logic [7:0] w;
  assign y = a;
endmodule
""")
    rc, data = _run("verify", "consistency", "--file", str(sv),
                    "--checks", "reciprocity,bit,connection")
    assert rc == 0, data
    with _session(sv) as gs:
        missing = gs.verify_consistency(checks=("reciprocity",), signal="top.w[3]")
    assert missing["verified"] is False
    assert missing["coverage_complete"] is False
    assert missing["unknown_checks"] == ["reciprocity"]
    assert missing.get("signal_error")


# ---------------------------------------------------------------------------
# GraphSession parity + covergroup query_unknown payload
# ---------------------------------------------------------------------------

def test_graph_session_unknown_parity(tmp_path):
    sv = _fixture(tmp_path, "sess.sv", """module top(input logic [3:0] a);
  logic [7:0] y;
  assign y[7:4] = a;
endmodule
""")
    with _session(sv) as gs:
        d = gs.drivers("top.y[3]")
        assert d["resolution"] == "bit_unknown"
        assert d["precision"] == "unknown"
        assert d["bit_fallback"] is True
        assert d["drivers"] == [] and d["count"] == 0
        assert d["query_unknown"]["kind"] == "bit_node_missing"
        known = gs.drivers("top.a[0]")
        assert known["resolution"] == "exact"
        assert known["precision"] == "bit"
        assert "query_unknown" not in known
        loads = gs.loads("top.y[3]")
        assert loads["resolution"] == "bit_unknown"
        assert loads["query_unknown"]["kind"] == "bit_node_missing"


def test_covergroup_sampling_unknown_payload():
    from types import SimpleNamespace

    from sv_query.trace.core.query.covergroup import CovergroupTracer

    class _Tracer:
        def trace_fanin_outcome(self, sid):
            return qp.QueryOutcome((), qp.make_unknown(
                "legacy_expression_mapping", ["top.a", "top.b"]))

    cp = SimpleNamespace(name="c", signal="s", sampled=[
        SimpleNamespace(kind="module", name="s", select="")])
    cg = SimpleNamespace(name="cg", in_class="", host_module="top",
                         coverpoints=[cp])
    info = CovergroupTracer([cg], _Tracer()).trace_sampling_chain("cg")[0]
    assert info.drivers == []
    assert info.query_unknown == [{
        "signal": "top.s", "kind": "legacy_expression_mapping",
        "reason": qp.REASON_TEXT["legacy_expression_mapping"],
        "dependencies": ["top.a", "top.b"],
    }]
    from sv_query.cli.core.semantic.covergroups import _sampling_dict
    payload = _sampling_dict(info)
    assert payload["query_unknown"] == info.query_unknown


# ---------------------------------------------------------------------------
# F-WHOLE-BUS-RESIDUALS (registered residuals remain explicit)
# ---------------------------------------------------------------------------

def test_f_whole_bus_residual_boundaries(tmp_path):
    sv = _fixture(tmp_path, "whole.sv", """module top();
  logic [7:0] a;
  logic [7:0] w;
  assign w = a;
  assign w[3] = a[4];
endmodule
""")
    row = _fanin(sv, "top.w")
    assert {d["id"] for d in row["drivers"]} == {"top.a", "top.a[4]"}
    assert row["driver_conflict"] == "possible"
    bit = _fanin(sv, "top.w[3]")
    assert {d["id"] for d in bit["drivers"]} == {"top.a[3]", "top.a[4]"}
    assert bit["driver_conflict"] == "possible"
    assert _claim(sv, type="driver", signal="top.w",
                  driver="top.a[4]", transitive=True)["status"] == "verified"
    # scalar parent-None declaration control stays exact
    scalar = _fixture(tmp_path, "scalar.sv", """module top(input logic a, output logic q);
  assign q = a;
endmodule
""")
    row = _fanin(scalar, "top.q")
    assert row["resolution"] == "exact"
    assert row["precision"] == "bit"
    assert [d["id"] for d in row["drivers"]] == ["top.a"]


# ---------------------------------------------------------------------------
# r5 P2 coverage: bounds refinement, adjacent shapes, pinned controls
# ---------------------------------------------------------------------------

def test_r5_nested_unpacked_member_bounds_refinement(tmp_path):
    # Degenerate parent metadata (br='[-1:0]' pbs=-1) is a P215.4d producer
    # residual; the child is accepted on its own complete member metadata.
    sv = _fixture(tmp_path, "nested_unpacked.sv", """typedef struct { logic [1:0] f; logic g; } su_t;
typedef struct { su_t i; logic z; } ou_t;
module top(input logic [3:0] d);
  ou_t s;
  always_comb s.i.f=d;
endmodule
""")
    graph = _graph("""typedef struct { logic [1:0] f; logic g; } su_t;
typedef struct { su_t i; logic z; } ou_t;
module top(input logic [3:0] d);
  ou_t s;
  always_comb s.i.f=d;
endmodule
""")
    parent = graph.get_node("top.s.i")
    assert parent.parent_bit_start == -1
    assert qp.classify_node(graph, "top.s.i").precision == "unknown"
    assert qp.classify_node(graph, "top.s.i.f").precision == "bus"
    assert qp.classify_node(graph, "top.s.i.g").precision == "bit"
    row = _fanin(sv, "top.s.i.f")
    assert row["resolution"] == "exact" and row["precision"] == "bus"
    assert [d["id"] for d in row["drivers"]] == ["top.d"]
    assert "query_unknown" not in row
    assert _claim(sv, type="driver", signal="top.s.i.f",
                  driver="top.d")["status"] == "verified"


def test_r5_struct_array_member_both_shapes(tmp_path):
    wo = _fixture(tmp_path, "struct_arr_wo.sv", """typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(input logic [3:0] d);
  s_t s [0:3];
  always_comb s[0].f=d;
endmodule
""")
    row = _fanin(wo, "top.s[0].f")
    assert row["resolution"] == "exact" and row["precision"] == "bus"
    assert [d["id"] for d in row["drivers"]] == ["top.d"]
    assert "query_unknown" not in row
    assert _claim(wo, type="driver", signal="top.s[0].f",
                  driver="top.d")["status"] == "verified"

    rw = _fixture(tmp_path, "struct_arr_rw.sv", """typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(input logic [3:0] d, output logic [1:0] o);
  s_t s [0:3];
  always_comb s[0].f=d;
  assign o = s[0].f;
endmodule
""")
    graph = _graph("""typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(input logic [3:0] d, output logic [1:0] o);
  s_t s [0:3];
  always_comb s[0].f=d;
  assign o = s[0].f;
endmodule
""")
    # Read variant stores width=None at the producer; closed width-None rule.
    assert graph.get_node("top.s[0].f").width is None
    assert qp.classify_node(graph, "top.s[0].f").precision == "unknown"
    row = _fanin(rw, "top.s[0].f")
    assert row["resolution"] == "exact" and row["precision"] == "unknown"
    assert row["drivers"] == []
    assert row["query_unknown"]["kind"] == "unknown_layout"


def test_r5_mixed_unpacked_packed_mdim_negative():
    graph = _graph("""module top(input logic [3:0] d);
  logic [1:0][3:0] p [0:1];
  always_comb p[0][0]=d;
endmodule
""")
    # Equality is against the authoritative ROOT declared width (7 bits), not
    # the nearest ancestor, so the 1-bit packed-mdim leaf stays unknown.
    assert graph.get_node("top.p").width == (7, 0)
    layout = qp.classify_node(graph, "top.p[0][0]")
    assert layout.precision == "unknown"
    assert layout.unknown.kind == "unknown_layout"


def test_r5_packed_union_members_exact():
    graph = _graph("""typedef union packed { logic [1:0] f; logic [1:0] g; } u_t;
module top(input logic [1:0] d);
  u_t u;
  always_comb u.f=d;
  always_comb u.g=d;
endmodule
""")
    for member in ("top.u.f", "top.u.g"):
        node = graph.get_node(member)
        assert node.extra.get("packed_member") is True
        assert (node.parent_bit_start, node.parent_bit_end) == (1, 0)
        assert qp.classify_node(graph, member).precision == "bus"


def test_r5_generate_scope_bus_control():
    graph = _graph("""module top(input logic [1:0] d);
genvar i;
generate for (i=0;i<2;i=i+1) begin : g
  logic [1:0] q;
  always_comb q=d;
end endgenerate
endmodule
""")
    assert qp.classify_node(graph, "top.g[0].q").precision == "bus"
    assert qp.semantic_bit_index(graph, "top.g[0].q") is None
    assert qp.classify_node(graph, "top.g[0].q[0]").precision == "bit"


def test_r5_output_port_width_none_placeholder(tmp_path):
    # A fixture that really produces a width-None output-port element
    # (2D struct array), pinned as unknown_layout, not an exact 2-bit bus.
    sv = _fixture(tmp_path, "out2d.sv", """typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(output s_t s [0:3][0:3], input logic [1:0] d);
  always_comb s[1][1].f=d;
endmodule
""")
    graph = _graph("""typedef struct packed { logic [1:0] f; logic g; } s_t;
module top(output s_t s [0:3][0:3], input logic [1:0] d);
  always_comb s[1][1].f=d;
endmodule
""")
    assert graph.get_node("top.s[1][1]").width is None
    assert qp.classify_node(graph, "top.s[1][1]").precision == "unknown"
    row = _fanin(sv, "top.s[1][1]")
    assert row["resolution"] == "exact" and row["precision"] == "unknown"
    assert row["query_unknown"]["kind"] == "unknown_layout"
    profile = _profile(sv, "top.s[1][1]")
    assert profile["precision"] == "unknown"
    assert profile["bit"] is None


def test_f_name_nonbit_heuristics():
    graph = _graph("""module top(input logic [3:0] a, output logic [7:0] y);
  logic [1:0] mem [0:3];
  always_comb mem[0] = a[1:0];
  assign y[7:4] = a;
endmodule
""")
    # A metadata-less bracketed id is not a semantic bit.
    assert qp.semantic_bit_index(graph, "top.b[9]") is None
    # Known unpacked array element stays a bus, never a bit.
    assert qp.classify_node(graph, "top.mem[0]").precision == "bus"
    # Internal packed-mdim residual placeholder is unknown, never a bit.
    arr_graph = _graph("""module top(input logic [3:0] a);
  logic [1:0][3:0] arr;
  always_comb arr[1] = a;
endmodule
""")
    arr_layout = qp.classify_node(arr_graph, "top.arr[1]")
    assert arr_layout.precision == "unknown"
    assert arr_layout.unknown.kind == "unknown_layout"
    # Missing packed bit is bit_unknown; generate scope is a real bus.
    assert qp.resolve_target(graph, "top.y[3]").resolution == "bit_unknown"
    scope = _graph("""module top(input logic [1:0] d);
genvar i;
generate for (i=0;i<2;i=i+1) begin : g
  logic [1:0] q;
  always_comb q=d;
end endgenerate
endmodule
""")
    assert qp.classify_node(scope, "top.g[0].q").precision == "bus"
    assert qp.semantic_bit_index(scope, "top.g[0].q") is None


def test_f_dynamic_regex_marker_only():
    from sv_query.cli.core.semantic.trace_common import node_precision
    semantic = TraceNode(id="top.mem[0]", name="m", module="top",
                         kind=NodeKind.SIGNAL, width=(1, 0),
                         extra={"dynamic": True})
    regex_only = TraceNode(id="top.mem[idx]", name="m", module="top",
                          kind=NodeKind.SIGNAL, width=(1, 0))
    # extra.dynamic is primary; the registered regex fallback also marks
    # dynamic_index/unknown without fabricating an exact bit.
    assert node_precision(semantic) == "unknown"
    assert node_precision(regex_only) == "unknown"
    # Marker-only dynamic rows are not semantic bits and emit no query_unknown
    # from the shared resolver (golden row stays byte-identical).
    graph = _graph("""module top(input logic [1:0] d);
  logic [1:0] mem [0:3];
  always_comb mem[0]=d;
endmodule
""")
    assert qp.classify_node(graph, "top.mem[0]").precision == "bus"


# ---------------------------------------------------------------------------
# WIP-review regressions: P1-1..P1-3 + cheap P2s
# ---------------------------------------------------------------------------

def test_p1_graphsession_module_qualified_duplicate_leaf(tmp_path):
    sv = _fixture(tmp_path, "dup_leaf.sv", """module sub(input logic [3:0] d, output logic [3:0] a);
  assign a = d;
endmodule
module top(input logic [3:0] d, output logic [3:0] y);
  logic [3:0] a;
  sub u(.d(d), .a(a));
  assign y = a;
endmodule
""")
    from sv_query.graph_session import GraphSession
    with GraphSession(file=str(sv), use_cache=False) as session:
        top = session.drivers("a", module="top")
        assert top["resolution"] == "exact"
        assert [d["id"] for d in top["drivers"]] == ["top.u.a"]
        sub = session.drivers("a", module="top.u")
        assert sub["resolution"] == "exact"
        loads = session.loads("a", module="top")
        assert loads["resolution"] == "exact"
        # Bare duplicate leaf is genuinely ambiguous -> structured failure
        # (P217 C02: unknown/ambiguous target is ok:false, not count:0).
        import pytest as _pytest
        from sv_query.graph_session import SignalAmbiguousError
        with _pytest.raises(SignalAmbiguousError):
            session.drivers("a")


def test_p1_consistency_missing_bit_is_unknown(tmp_path):
    sv = _fixture(tmp_path, "missingbit.sv", """module top(input logic [7:0] a, output logic [7:0] y);
  assign y[7:4]=a;
endmodule
""")
    rc, data = _run("verify", "consistency", "--file", str(sv),
                    "--signal", "top.y[3]", "--checks", "reciprocity")
    assert rc == 0, data
    result = data["result"]
    assert result["verified"] is False
    assert result["coverage_complete"] is False
    assert result["total_violations"] == 0
    assert result["unknown_checks"] == ["reciprocity"]
    assert result["signal_error"] == "bit_node_missing"
    assert result["checks"][0]["violations"] == []
    assert result["checks"][0]["status"] == "unknown"


def test_p1_fanout_missing_mapped_bit_is_unknown(tmp_path):
    sv = _fixture(tmp_path, "shift_extra.sv", """module top(input logic [7:0] a, output logic [7:0] y);
  logic [7:0] s;
  assign s = a << 2;
  assign y[3] = a[1];
endmodule
""")
    for depth in (1, 2, None):
        fanout = _fanout_depth(sv, "top.a[1]", depth)
        assert fanout["resolution"] == "exact"
        assert fanout["precision"] == "unknown"
        assert fanout["coarse_fallback"] is False
        assert fanout["query_unknown"]["kind"] == "bit_node_missing"
        # The direct exact load remains; the coarse destination is not added.
        assert [x["id"] for x in fanout["loads"]] == ["top.y[3]"]
    fanin = _fanin(sv, "top.s[3]")
    assert fanin["resolution"] == "bit_unknown"
    assert fanin["query_unknown"]["kind"] == "bit_node_missing"


def test_p2_missing_child_of_unknown_base_kind():
    graph = _graph("""module top(input logic [7:0] x);
  logic [1:0][3:0] arr;
  always_comb arr[1] = x;
endmodule
""")
    assert qp.classify_node(graph, "top.arr[1]").unknown.kind == "unknown_layout"
    outcome = qp.resolve_target(graph, "top.arr[1][0]")
    assert outcome.resolution == "unresolved_layout"
    assert outcome.unknown.kind == "unresolved_layout"


def test_p2_connection_unknown_source_is_symmetric():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.u", name="u", module="top", kind=NodeKind.SIGNAL, width=None))
    graph.add_trace_node(TraceNode(
        id="top.v", name="v", module="top", kind=NodeKind.SIGNAL, width=(0, 0)))
    graph.add_trace_edge(TraceEdge(
        src="top.u", dst="top.v", kind=EdgeKind.CONNECTION))
    tracer = SignalTracer(graph)
    fanin = tracer.trace_fanin_outcome("top.v")
    fanout = tracer.trace_fanout_outcome("top.u")
    assert fanin.nodes == () and fanin.unknown.kind == "unknown_layout"
    assert fanout.nodes == () and fanout.unknown.kind == "unknown_layout"


def test_p2_evaluate_unknown_graph_none_uses_valid_kind():
    outcome = qp.evaluate_unknown(None)
    assert outcome is not None
    assert outcome.kind in qp.REASON_TEXT
