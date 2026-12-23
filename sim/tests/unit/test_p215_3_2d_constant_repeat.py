"""P215.3.2d — class 3: continuous literal/replication bit takeover."""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from sv_query.cli.core.semantic.trace_common import driver_stats
from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.endpoint_compiler import (
    compile_edge,
)
from sv_query.trace.core.builder.passes.typed_applicability import (
    apply_typed_applicability,
)
from sv_query.trace.core.graph.endpoints import LiteralRef, Precision, RepeatRef
from sv_query.trace.core.graph.models import EdgeKind
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]


def _tracer(monkeypatch, src: str, *, legacy: bool = False) -> UnifiedTracer:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_typed_applicability",
                            lambda graph: 0)
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")


def _build(monkeypatch, src: str, *, legacy: bool = False):
    return _tracer(monkeypatch, src, legacy=legacy).build_graph(use_cache=False)


def _applicable(graph, edge) -> bool:
    return bool(compile_edge(graph, edge))


def _driver(graph, dst: str):
    for src, other in graph.edges():
        if other != dst:
            continue
        for edge in graph.get_edges(src, other):
            if edge.kind == EdgeKind.DRIVER:
                return edge
    raise AssertionError(f"missing driver to {dst}")


def _typed_edges(graph) -> set[tuple[str, str]]:
    return {
        (src, dst)
        for src, dst in graph.edges()
        for edge in graph.get_edges(src, dst)
        if edge.kind == EdgeKind.DRIVER and edge.dst_end is not None
        and ((edge.extra or {}).get("typed_parent") is not None
             or (edge.extra or {}).get("typed_applicability_parent") is not None)
    }


def _fanin(monkeypatch, src: str, signal: str, depth: int | None = None) -> list[str]:
    tracer = _tracer(monkeypatch, src)
    tracer.build_graph(use_cache=False)
    return sorted(str(getattr(node, "id", node))
                  for node in tracer.trace_fanin(signal, depth=depth))


def _run(*args: str):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", *args, "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def _query_fanin(sv: Path, signal: str) -> dict:
    rc, data = _run("trace", "fanin", signal, "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _drivers(sv: Path, signal: str) -> dict:
    rc, data = _run("drivers", signal, "--file", str(sv), "--no-cache")
    assert rc == 0, data
    return data["result"]["signals"][0]


def _claim(sv: Path, **claim) -> dict:
    rc, data = _run("verify", "claim", "--file", str(sv),
                    "--claim", json.dumps(claim))
    assert rc == 0, data
    return data["result"]


def _fixture(tmp_path: Path, name: str, body: str) -> Path:
    sv = tmp_path / name
    sv.write_text(body)
    return sv


LITERAL = """module top();
  logic [7:0] d;
  assign d = 8'hAB;
endmodule"""


def test_literal_whole_target_bits(monkeypatch):
    graph = _build(monkeypatch, LITERAL)
    edge = _driver(graph, "top.d")
    assert edge.src_end == LiteralRef("8'd171")
    assert _applicable(graph, edge)
    expected = {("1'b1", f"top.d[{bit}]") if (0xAB >> bit) & 1
                else ("1'b0", f"top.d[{bit}]") for bit in range(8)}
    assert _typed_edges(graph) == expected
    typed = next(edge for src, dst in graph.edges()
                 for edge in graph.get_edges(src, dst)
                 if (edge.extra or {}).get("typed_parent") == "8'd171")
    assert typed.extra["typed_kind"] == "literal"
    assert typed.extra["typed_parent_dst"] == "top.d"
    assert typed.extra["typed_parent_assign_type"] == "continuous"
    assert typed.extra["typed_parent_condition"] == ""
    assert typed.extra["typed_parent_source_location"]["line_start"] == 3
    assert _fanin(monkeypatch, LITERAL, "top.d[0]") == ["1'b1"]
    assert _fanin(monkeypatch, LITERAL, "top.d[2]") == ["1'b0"]
    assert _fanin(monkeypatch, LITERAL, "top.d") == ["8'd171"]


def test_literal_legacy_has_no_bit_edges(monkeypatch):
    graph = _build(monkeypatch, LITERAL, legacy=True)
    assert _typed_edges(graph) == set()
    assert _applicable(graph, _driver(graph, "top.d"))


def test_literal_extension_truncation_and_range(monkeypatch):
    source = """module top();
  logic [7:0] zero;
  assign zero = 4'hF;
  logic [7:0] sign;
  assign sign = 4'shF;
  logic [3:0] trunc;
  assign trunc = 8'hA5;
  logic [15:0] ranged;
  assign ranged[7:0] = 8'hAB;
endmodule"""
    graph = _build(monkeypatch, source)
    assert _applicable(graph, _driver(graph, "top.zero"))
    assert _applicable(graph, _driver(graph, "top.sign"))
    assert _applicable(graph, _driver(graph, "top.trunc"))
    assert _applicable(graph, _driver(graph, "top.ranged[7:0]"))
    assert _fanin(monkeypatch, source, "top.zero[0]") == ["1'b1"]
    assert _fanin(monkeypatch, source, "top.zero[4]") == ["1'b0"]
    assert _fanin(monkeypatch, source, "top.sign[4]") == ["1'b1"]
    assert _fanin(monkeypatch, source, "top.trunc[0]") == ["1'b1"]
    assert _fanin(monkeypatch, source, "top.trunc[2]") == ["1'b1"]
    assert _fanin(monkeypatch, source, "top.ranged[0]") == ["1'b1"]
    assert _fanin(monkeypatch, source, "top.ranged[7]") == ["1'b1"]


def test_literal_whole_override_keeps_conflict(monkeypatch, tmp_path):
    source = """module top();
  logic [3:0] b;
  logic [7:0] d;
  assign d = 8'hAB;
  assign d[3] = b[1];
endmodule"""
    _build(monkeypatch, source)
    assert _fanin(monkeypatch, source, "top.d[2]") == ["1'b0"]
    assert _fanin(monkeypatch, source, "top.d[3]") == ["1'b1", "top.b[1]"]
    sv = _fixture(tmp_path, "whole_bit_count.sv", source)
    whole = _query_fanin(sv, "top.d[2]")
    assert whole["driver_count"] == 1
    assert whole["multi_driver"] is False
    override = _query_fanin(sv, "top.d[3]")
    assert override["driver_count"] == 2
    assert override["multi_driver"] is True


REPEAT = """module top();
  logic [3:0] a;
  logic [7:0] r;
  assign r = {2{a}};
endmodule"""


def test_repeat_whole_target_bits(monkeypatch):
    graph = _build(monkeypatch, REPEAT)
    edge = _driver(graph, "top.r")
    assert edge.src_end == RepeatRef("top.a", 3, 0, 2)
    assert _applicable(graph, edge)
    assert _typed_edges(graph) == {
        (f"top.a[{bit}]", f"top.r[{bit + width}]")
        for bit in range(4) for width in (0, 4)
    }
    typed = next(edge for src, dst in graph.edges()
                 for edge in graph.get_edges(src, dst)
                 if (edge.extra or {}).get("typed_kind") == "replication")
    assert typed.extra["typed_parent_assign_type"] == "continuous"
    assert typed.extra["typed_parent_condition"] == ""
    assert _fanin(monkeypatch, REPEAT, "top.r[0]") == ["top.a[0]"]
    assert _fanin(monkeypatch, REPEAT, "top.r[4]") == ["top.a[0]"]


def test_repeat_legacy_has_no_bit_edges(monkeypatch):
    graph = _build(monkeypatch, REPEAT, legacy=True)
    assert _typed_edges(graph) == set()
    assert _applicable(graph, _driver(graph, "top.r"))


def test_repeat_widen_truncate_and_ascending(monkeypatch):
    source = """module top();
  logic [3:0] a;
  logic [9:0] widen;
  assign widen = {2{a}};
  logic [3:0] b;
  logic [5:0] trunc;
  assign trunc = {2{b}};
  logic [0:3] asc;
  logic [7:0] asc_r;
  assign asc_r = {2{asc}};
endmodule"""
    graph = _build(monkeypatch, source)
    assert _applicable(graph, _driver(graph, "top.widen"))
    assert _applicable(graph, _driver(graph, "top.trunc"))
    assert _applicable(graph, _driver(graph, "top.asc_r"))
    assert _fanin(monkeypatch, source, "top.widen[0]") == ["top.a[0]"]
    assert _fanin(monkeypatch, source, "top.widen[8]") == ["1'b0"]
    assert _fanin(monkeypatch, source, "top.trunc[5]") == ["top.b[1]"]
    assert _fanin(monkeypatch, source, "top.asc_r[0]") == ["top.asc[3]"]
    assert _fanin(monkeypatch, source, "top.asc_r[3]") == ["top.asc[0]"]


def test_repeat_range_bit_dest_and_override(monkeypatch):
    source = """module top();
  logic [3:0] a;
  logic [15:0] ranged;
  assign ranged[7:0] = {2{a}};
  logic [3:0] b;
  logic [3:0] one;
  assign one[0] = {2{b}};
  logic [3:0] c;
  logic [3:0] o;
  logic [7:0] override;
  assign override = {2{c}};
  assign override[0] = o[1];
endmodule"""
    graph = _build(monkeypatch, source)
    assert _applicable(graph, _driver(graph, "top.ranged[7:0]"))
    assert _applicable(graph, _driver(graph, "top.one[0]"))
    assert _applicable(graph, _driver(graph, "top.override"))
    assert _fanin(monkeypatch, source, "top.ranged[0]") == ["top.a[0]"]
    assert _fanin(monkeypatch, source, "top.ranged[4]") == ["top.a[0]"]
    assert _fanin(monkeypatch, source, "top.one[0]") == ["top.b[0]"]
    assert _fanin(monkeypatch, source, "top.override[0]") == ["top.c[0]", "top.o[1]"]
    assert _fanin(monkeypatch, source, "top.override[1]") == ["top.c[1]"]


def test_class_three_query_resolution_and_claim(tmp_path):
    sv = _fixture(tmp_path, "literal_query.sv", """module top();
  logic [15:8] d;
  assign d = 8'hAB;
  logic [7:0] zero;
  assign zero = 4'hF;
  logic [7:0] sign;
  assign sign = 4'shF;
  logic [3:0] trunc;
  assign trunc = 8'hA5;
endmodule
""")
    for signal, expected in (("top.d[11]", "1'b1"), ("top.zero[4]", "1'b0"),
                             ("top.sign[4]", "1'b1"), ("top.trunc[2]", "1'b1")):
        row = _query_fanin(sv, signal)
        assert [d["id"] for d in row["drivers"]] == [expected]
        assert row["resolution"] == "exact"
        assert row["driver_count"] == 1
        assert row["multi_driver"] is False
        assert row["driver_conflict"] == "none"
        assert _claim(sv, type="driver", signal=signal,
                      driver=expected)["status"] == "verified"
    assert [d["id"] for d in _drivers(sv, "top.d[11]")["drivers"]] == ["1'b1"]
    assert [d["id"] for d in _query_fanin(sv, "top.d")["drivers"]] == ["8'd171"]


def test_class_three_repeat_query_and_driver_stats(tmp_path):
    sv = _fixture(tmp_path, "repeat_query.sv", """module top();
  logic [3:0] a;
  logic [7:0] r;
  assign r = {2{a}};
  logic [3:0] b;
  logic [3:0] one;
  assign one[0] = {2{b}};
endmodule
""")
    row = _query_fanin(sv, "top.r[4]")
    assert [d["id"] for d in row["drivers"]] == ["top.a[0]"]
    assert row["resolution"] == "exact"
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"
    row = _query_fanin(sv, "top.one[0]")
    assert [d["id"] for d in row["drivers"]] == ["top.b[0]"]
    assert row["driver_count"] == 1
    assert row["driver_conflict"] == "none"


def test_class_three_negative_boundaries_and_option_a_takeover(monkeypatch):
    source = """module top(input logic [3:0] a, output logic [7:0] port_lit);
  assign port_lit = 8'hAB;
  logic [7:0] always_lit;
  always_comb always_lit = 8'hAB;
  logic [7:0] negative;
  assign negative = -4'sd1;
  logic [0:7] ascending;
  assign ascending = 8'hAB;
  logic [3:0] s;
  logic [7:0] cast_r;
  assign cast_r = $signed({2{s}});
  parameter int N = 2;
  logic [3:0] p;
  logic [7:0] param_r;
  assign param_r = {N{p}};
endmodule"""
    graph = _build(monkeypatch, source)
    # Option A: compilable port/always/ascending literal destinations are typed.
    for dst in ("top.port_lit", "top.always_lit", "top.ascending"):
        assert _applicable(graph, _driver(graph, dst)), dst
        assert any(other.startswith(dst + "[")
                   for _, other in _typed_edges(graph)), dst
    # Negative/unary, explicit cast and parameterized repeat stay non-applicable.
    for dst in ("top.negative", "top.cast_r", "top.param_r"):
        assert not _applicable(graph, _driver(graph, dst)), dst
        assert not any(other == dst for _, other in _typed_edges(graph)), dst


def test_multidim_packed_constant_and_repeat_refused(monkeypatch):
    source = """module top();
  logic [1:0][7:0] md;
  assign md = 8'hAB;
  logic [1:0][3:0] mda;
  logic [7:0] mdr;
  assign mdr = {2{mda}};
  logic [7:0] element;
  assign element = {2{mda[1]}};
endmodule"""
    graph = _build(monkeypatch, source)
    assert not _applicable(graph, _driver(graph, "top.md"))
    assert not _applicable(graph, _driver(graph, "top.mdr"))
    assert not _applicable(graph, _driver(graph, "top.element"))
    assert not any(dst in {"top.md", "top.mdr", "top.element"}
                   for _, dst in _typed_edges(graph))


def test_multidim_element_repeat_is_bound_and_exact(monkeypatch):
    source = """module top();
  logic [1:0][3:0] a;
  logic [7:0] r;
  assign r = {2{a[1][3:0]}};
endmodule"""
    graph = _build(monkeypatch, source)
    edge = _driver(graph, "top.r")
    assert isinstance(edge.src_end, RepeatRef)
    assert _applicable(graph, edge)
    assert _typed_edges(graph) == {
        (f"top.a[1][{bit}]", f"top.r[{off}]")
        for off in range(8) for bit in (off % 4,)
    }
    assert _fanin(monkeypatch, source, "top.r[5]") == ["top.a[1][1]"]


def test_compile_edge_literal_plan_matches_literal_bits(monkeypatch):
    """The single authority owns the literal plan (no cutover re-validation)."""
    graph = _build(monkeypatch, LITERAL)
    edge = _driver(graph, "top.d")
    plan = compile_edge(graph, edge)
    assert plan is not None and len(plan) == 8
    for bit, mapping in enumerate(plan):
        assert mapping.literal is True
        assert mapping.src == f"1'b{(0xAB >> bit) & 1}"


def test_compile_edge_literal_plan_ignores_edge_precision(monkeypatch):
    """Precision was a cutover whitelist input; the compiler reads endpoints."""
    graph = _build(monkeypatch, LITERAL)
    edge = _driver(graph, "top.d")
    assert _applicable(graph, edge) is True
    assert _applicable(graph, replace(edge, precision=Precision.BIT)) is True


def test_compile_edge_repeat_fill_is_zero(monkeypatch):
    source = """module top();
  logic [3:0] a;
  logic [9:0] r;
  assign r = {2{a}};
endmodule"""
    graph = _build(monkeypatch, source)
    edge = _driver(graph, "top.r")
    plan = compile_edge(graph, edge)
    assert plan is not None
    fills = [m for m in plan if m.fill]
    assert fills and all(m.src == "1'b0" for m in fills)


def test_noncontinuous_same_source_is_not_suppressed(tmp_path):
    """The class-3 marker must not hide an always-block with the same RHS."""
    sv = _fixture(tmp_path, "same_source_always.sv", """module top();
  logic [7:0] d;
  assign d = 8'hAB;
  always_comb d = 8'hAB;
endmodule
""")
    row = _query_fanin(sv, "top.d[3]")
    assert row["driver_count"] == 2
    assert row["multi_driver"] is True


def test_same_source_slice_override_keeps_driver_multiplicity(tmp_path):
    sv = _fixture(tmp_path, "same_source_slice_override.sv", """module top();
  logic [7:0] w;
  assign w = 8'hAB;
  assign w[7:4] = 8'hAB;
endmodule
""")
    for bit in ("top.w[5]", "top.w[6]", "top.w[7]", "top.w[4]"):
        row = _query_fanin(sv, bit)
        assert row["driver_count"] == 2, bit
        assert row["multi_driver"] is True, bit


def test_element_only_destinations_stay_legacy(monkeypatch):
    source = """module top();
  logic [1:0][7:0] m_lit;
  logic [1:0][7:0] m_rep;
  logic [3:0] a;
  logic [7:0] arr [0:1];
  logic [7:0] arr_rep [0:1];
  assign m_lit[1] = 8'hAB;
  assign m_rep[1] = {2{a}};
  assign arr[1] = 8'hAB;
  assign arr_rep[1] = {2{a}};
endmodule"""
    graph = _build(monkeypatch, source)
    for dst in ("top.m_lit[1]", "top.m_rep[1]", "top.arr[1]",
                "top.arr_rep[1]"):
        assert not _applicable(graph, _driver(graph, dst)), dst
    assert not any(dst.startswith(("top.m_lit[1]", "top.m_rep[1]",
                                   "top.arr[1]", "top.arr_rep[1]"))
                   for _, dst in _typed_edges(graph))


def test_explicit_element_range_destinations_remain_exact(monkeypatch):
    source = """module top();
  logic [1:0][7:0] md;
  logic [7:0] arr [0:1];
  assign md[1][3:0] = 4'hA;
  assign arr[1][3:0] = 4'hA;
endmodule"""
    graph = _build(monkeypatch, source)
    for dst in ("top.md[1][3:0]", "top.arr[1][3:0]"):
        assert _applicable(graph, _driver(graph, dst)), dst
    assert _fanin(monkeypatch, source, "top.md[1][2]") == ["1'b0"]
    assert _fanin(monkeypatch, source, "top.arr[1][1]") == ["1'b1"]


def test_explicit_range_noncontinuous_override_keeps_drivers(tmp_path,
                                                              monkeypatch):
    source = """module top();
  logic clk;
  logic [7:0] comb;
  assign comb = 8'hAB;
  always_comb comb[7:0] = 8'hAB;
  logic [7:0] ff;
  assign ff = 8'hAB;
  always_ff @(posedge clk) ff[7:0] <= 8'hAB;
  logic [7:0] bitc;
  assign bitc = 8'hAB;
  always_comb bitc[5] = 1'b1;
  logic [7:0] diffc;
  assign diffc = 8'hAB;
  always_comb diffc[7:0] = 8'hCD;
endmodule
"""
    sv = _fixture(tmp_path, "range_noncontinuous_override.sv", source)
    graph = _build(monkeypatch, source)
    comb5 = graph.get_edges("1'b1", "top.comb[5]")
    # P215.3.2f: the always_comb range literal is now typed too (Option A);
    # both parent assignments must remain as distinct typed identities.
    identities = {(e.extra or {}).get("typed_parent_assign_type")
                  + "|" + str((e.extra or {}).get("typed_parent_dst"))
                  for e in comb5 if (e.extra or {}).get("typed_parent")}
    assert len(identities) >= 2, (
        "continuous and always_comb literal assignments were collapsed")
    for bit in range(8):
        for prefix in ("top.comb", "top.ff"):
            row = _query_fanin(sv, f"{prefix}[{bit}]")
            assert row["driver_count"] == 2
            assert row["multi_driver"] is True
            assert row["resolution"] == "exact"
            assert row["driver_conflict"] == "none"
            assert [d["id"] for d in row["drivers"]] == [
                f"1'b{(0xAB >> bit) & 1}"]
        row = _query_fanin(sv, f"top.diffc[{bit}]")
        assert row["driver_count"] == 2
        assert row["multi_driver"] is True
        assert row["resolution"] == "exact"
        a_bit, c_bit = (0xAB >> bit) & 1, (0xCD >> bit) & 1
        expected_ids = ([f"1'b{a_bit}"] if a_bit == c_bit else
                        ["1'b0", "1'b1"])
        assert sorted(d["id"] for d in row["drivers"]) == expected_ids
        assert row["driver_conflict"] == ("possible" if a_bit != c_bit
                                          else "none")
    assert _query_fanin(sv, "top.bitc[5]")["driver_count"] == 2
    assert _query_fanin(sv, "top.bitc[4]")["driver_count"] == 1


def test_duplicate_whole_assignments_count_each_assignment(tmp_path):
    sv = _fixture(tmp_path, "duplicate_whole_assignments.sv", """module top();
  logic [7:0] same;
  assign same = 8'hAB;
  assign same = 8'hAB;
  logic [7:0] diff;
  assign diff = 8'hAB;
  assign diff = 8'hCD;
endmodule
""")
    same = _query_fanin(sv, "top.same[5]")
    assert same["driver_count"] == 2
    assert same["multi_driver"] is True
    assert [d["id"] for d in same["drivers"]] == ["1'b1"]
    equal_bit = _query_fanin(sv, "top.diff[4]")
    assert equal_bit["driver_count"] == 2
    assert equal_bit["multi_driver"] is True
    assert [d["id"] for d in equal_bit["drivers"]] == ["1'b0"]
    differing_bit = _query_fanin(sv, "top.diff[5]")
    assert differing_bit["driver_count"] == 2
    assert differing_bit["multi_driver"] is True
    assert sorted(d["id"] for d in differing_bit["drivers"]) == ["1'b0", "1'b1"]


def test_apply_target_edges_is_metadata_idempotent(monkeypatch):
    overlap = """module top();
  logic [7:0] w;
  assign w = 8'hAB;
  assign w[7:4] = 8'hAB;
endmodule"""
    for source, signal in ((LITERAL, "top.d[0]"),
                           (overlap, "top.w[5]")):
        graph = _build(monkeypatch, source)
        before_stats = driver_stats(graph, signal)
        before_meta = _typed_parent_metadata(graph)
        assert before_meta, "no class-3 metadata to make idempotence non-vacuous"
        assert apply_typed_applicability(graph) == 0
        assert driver_stats(graph, signal) == before_stats
        assert _typed_parent_metadata(graph) == before_meta


def test_expression_rhs_overrides_keep_drivers(tmp_path, monkeypatch):
    """R-13: expression-RHS slice overrides must not be hidden by typed bits."""
    source = """module top(input logic clk, input logic sel);
  logic [7:0] x;
  logic [3:0] a;
  logic [3:0] b;
  logic [3:0] c;
  assign x = 8'hAB;
  assign x[7:4] = ~8'hAB;

  logic [7:0] y;
  assign y = 8'hAB;
  assign y[7:4] = ~a;

  logic [7:0] z;
  assign z = 8'hAB;
  assign z[7:4] = {b[1:0], c[1:0]};

  logic [7:0] u;
  assign u = 8'hAB;
  assign u[7:4] = a + b;

  logic [7:0] t;
  assign t = 8'hAB;
  assign t[7:4] = sel ? a : b;

  logic [7:0] q;
  assign q = 8'hAB;
  always_comb q[7:4] = ~8'hAB;

  logic [7:0] r;
  assign r = 8'hAB;
  always_ff @(posedge clk) r[7:4] <= {b[1:0], c[1:0]};

  logic [7:0] xr;
  assign xr = {2{a}};
  assign xr[7:4] = ~8'hAB;

  logic [7:0] qr;
  assign qr = {2{a}};
  always_comb qr[7:4] = ~8'hAB;

  logic [7:0] rr;
  assign rr = {2{a}};
  always_ff @(posedge clk) rr[7:4] <= ~8'hAB;
endmodule
"""
    sv = _fixture(tmp_path, "expression_overrides.sv", source)
    graph = _build(monkeypatch, source)
    expected = {
        "top.x[4]": (["1'b0"], "!8'd171"),
        "top.y[4]": (["1'b0", "top.a"], "top.a"),
        "top.z[4]": (["1'b0", "top.b[1:0]", "top.c[1:0]"], "top.b[1:0]"),
        "top.u[4]": (["1'b0", "top.a", "top.b"], "top.a"),
        "top.t[4]": (["1'b0", "top.a", "top.b"], "top.a"),
        "top.q[4]": (["1'b0"], "!8'd171"),
        "top.r[4]": (["1'b0", "top.b[0]", "top.c[0]"], "top.c[0]"),
        "top.xr[4]": (["top.a[0]"], "!8'd171"),
        "top.qr[4]": (["top.a[0]"], "!8'd171"),
        "top.rr[4]": (["top.a[0]"], "!8'd171"),
    }
    unknown_rows = {"top.x[4]", "top.q[4]", "top.xr[4]",
                    "top.qr[4]", "top.rr[4]"}
    for signal in expected:
        assert any(
            (e.extra or {}).get("typed_parent") is not None
            for src in graph.predecessors(signal)
            for e in graph.get_edges(src, signal)), signal
    slice_sources = {
        "top.x[7:4]": {"!8'd171"},
        "top.y[7:4]": {"top.a"},
        "top.z[7:4]": {"top.b[1:0]", "top.c[1:0]"},
        "top.u[7:4]": {"top.a", "top.b"},
        "top.t[7:4]": {"top.a", "top.b"},
        "top.q[7:4]": {"!8'd171"},
        "top.r[7:4]": {"top.b[1:0]", "top.c[1:0]"},
        "top.xr[7:4]": {"!8'd171"},
        "top.qr[7:4]": {"!8'd171"},
        "top.rr[7:4]": {"!8'd171"},
    }
    for slice_id, expected_sources in slice_sources.items():
        actual_sources = {
            src for src in graph.predecessors(slice_id)
            for edge in graph.get_edges(src, slice_id)
            if edge.kind == EdgeKind.DRIVER
        }
        assert expected_sources <= actual_sources, slice_id

    for signal, (ids, claim_driver) in expected.items():
        assert _fanin(monkeypatch, source, signal) == sorted(ids), signal
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == sorted(ids), signal
        assert row["resolution"] == "exact", signal
        if signal in unknown_rows:
            assert row["precision"] == "unknown"
            assert row["driver_count"] == 1
            assert row["driver_conflict"] == "unknown"
            assert row["query_unknown"]["kind"] == "unknown_layout"
            assert _claim(sv, type="driver", signal=signal,
                          driver=claim_driver)["status"] == "unknown"
            continue
        expected_count = 3 if signal == "top.r[4]" else 2
        assert row["driver_count"] == expected_count, signal
        assert row["driver_conflict"] == "possible", signal
        if signal == "top.t[4]":
            assert row["conditional_drivers"] is True
            assert row["multi_driver"] is False
        else:
            assert row["multi_driver"] is True
        drivers_row = _drivers(sv, signal)
        assert sorted(d["id"] for d in drivers_row["drivers"]) == sorted(ids)
        assert drivers_row["driver_count"] == (3 if signal == "top.r[4]" else 2)
        assert drivers_row["resolution"] == "exact"
        assert drivers_row["driver_conflict"] == "possible"
        assert _claim(sv, type="driver", signal=signal,
                      driver=claim_driver)["status"] == "verified"


def test_overlapping_class3_slices_and_whole_bit_counts(tmp_path, monkeypatch):
    """R-14: pin whole+bit and slice/slice class-3 multiplicity."""
    source = """module top();
  logic [7:0] ov;
  assign ov[7:4] = 8'hAB;
  assign ov[5:2] = 8'hAB;
  logic [7:0] bitov;
  assign bitov = 8'hAB;
  assign bitov[5] = 8'hAB;
endmodule
"""
    sv = _fixture(tmp_path, "overlapping_class3_counts.sv", source)
    graph = _build(monkeypatch, source)
    for signal in ("top.ov[5]", "top.bitov[5]"):
        assert driver_stats(graph, signal) == (2, True, False), signal
        row = _query_fanin(sv, signal)
        assert row["driver_count"] == 2, signal
        assert row["multi_driver"] is True, signal
        assert row["resolution"] == "exact", signal
        assert row["driver_conflict"] == "none", signal
        assert [d["id"] for d in row["drivers"]] == ["1'b1"], signal
        drivers_row = _drivers(sv, signal)
        assert drivers_row["driver_count"] == 2, signal
        assert drivers_row["multi_driver"] is True, signal
        assert drivers_row["resolution"] == "exact", signal
        assert drivers_row["driver_conflict"] == "none", signal
        assert [d["id"] for d in drivers_row["drivers"]] == ["1'b1"], signal


def test_constant_ternary_branches_are_conditional_drivers(tmp_path, monkeypatch):
    """R-13: constant/mixed/nested/always/bit ternary branches stay visible."""
    source = """module top(input logic clk, input logic sel);
  logic [7:0] w;
  assign w = 8'hAB;
  assign w[7:4] = sel ? 8'h00 : 8'hFF;

  logic [3:0] b;
  logic [7:0] mixed;
  assign mixed = 8'hAB;
  assign mixed[7:4] = sel ? b : 4'hF;

  logic [7:0] nested;
  assign nested = 8'hAB;
  assign nested[7:4] = sel ? (sel ? 8'hCD : 8'hEF) : 8'h00;

  logic [7:0] comb;
  assign comb = 8'hAB;
  always_comb comb[7:4] = sel ? 8'h00 : 8'hFF;

  logic [7:0] ff;
  assign ff = 8'hAB;
  always_ff @(posedge clk) ff[7:4] <= sel ? 8'h00 : 8'hFF;

  logic [7:0] bitc;
  assign bitc = 8'hAB;
  assign bitc[5] = sel ? 1'b0 : 1'b1;

  logic [7:0] bitm;
  assign bitm = 8'hAB;
  assign bitm[5] = sel ? 1'b0 : b[0];

  logic [3:0] s1, s2;
  logic [7:0] qr, rr;
  assign qr = {2{s1}};
  assign rr = {2{s1}};
  always_comb qr[7:4] = sel ? s1 : s2;
  always_ff @(posedge clk) rr[7:4] <= sel ? s1 : s2;
endmodule
"""
    sv = _fixture(tmp_path, "constant_ternary_branches.sv", source)
    graph = _build(monkeypatch, source)
    for signal, expected in (
        ("top.w[4]", ["1'b0", "1'b1"]),
        ("top.w[5]", ["1'b0", "1'b1"]),
        # P215.3.2g: the ternary constant arm is non-applicable and keeps its
        # coarse literal node (4'd15); the deleted legacy producer used to
        # fabricate per-bit 1'b1 identities for it.
        ("top.mixed[4]", ["1'b0", "4'd15", "top.b"]),
        ("top.nested[5]", ["1'b0", "1'b1"]),
        ("top.comb[4]", ["1'b0", "1'b1"]),
        ("top.ff[4]", ["1'b0", "1'b1"]),
        ("top.bitc[5]", ["1'b0", "1'b1"]),
        ("top.bitm[5]", ["1'b0", "1'b1", "top.b[0]"]),
        ("top.qr[4]", ["top.s1[0]", "top.s2[0]"]),
        ("top.rr[4]", ["top.s1[0]", "top.s2[0]"]),
    ):
        assert _fanin(monkeypatch, source, signal) == expected, signal
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == expected, signal
        assert row["driver_count"] == 2, signal
        assert row["resolution"] == "exact", signal
        assert row["conditional_drivers"] is True, signal
        assert row["driver_conflict"] == "possible", signal
    for signal in ("top.bitc[5]", "top.bitm[5]"):
        node = graph.get_node(signal)
        assert node.parent_bit_start == 5 and node.parent_bit_end == 5
        assert node.bit_range == "[5]"
    assert _claim(sv, type="driver", signal="top.w[4]",
                  driver="1'b1")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.w[4]",
                  driver="1'b0")["status"] == "verified"
    # Different assignments sharing a root must both survive scalar projection.
    assert _claim(sv, type="driver", signal="top.qr[4]",
                  driver="top.s1[0]")["status"] == "verified"
    assert _claim(sv, type="driver", signal="top.qr[4]",
                  driver="top.s2[0]")["status"] == "verified"
    # The always-block attribution is the same as the continuous one.
    assert _query_fanin(sv, "top.comb[4]")["multi_driver"] is False
    for signal in ("top.w[4]", "top.bitc[5]", "top.bitm[5]",
                   "top.comb[4]", "top.qr[4]"):
        assert _fanin(monkeypatch, source, signal) == _fanin(
            monkeypatch, source, signal, depth=1), signal


def test_mixed_ternary_signal_arms_survive_materialization(tmp_path, monkeypatch):
    """R-13: one materialized arm must not suppress a sibling signal arm."""
    source = """module top(input logic clk, input logic sel, input logic sel2);
  logic [3:0] a;
  logic [3:0] b;
  logic [7:0] m;
  logic [7:0] r;
  logic [7:0] ac;
  logic [7:0] af;
  logic [7:0] nm;
  logic [7:0] sg;
  assign m = 8'hAB;
  assign m[7:4] = sel ? b : 4'hF;
  assign r = 8'hAB;
  assign r[7:4] = sel ? 4'hF : b;
  assign ac = 8'hAB;
  always_comb ac[7:4] = sel ? b : 4'hF;
  assign af = 8'hAB;
  always_ff @(posedge clk) af[7:4] <= sel ? b : 4'hF;
  assign nm = 8'hAB;
  assign nm[7:4] = sel ? (sel2 ? 4'hC : b) : 4'hF;
  assign sg = 8'hAB;
  assign sg[7:4] = $signed(a);
endmodule
"""
    sv = _fixture(tmp_path, "mixed_ternary_signal_arms.sv", source)
    # P215.3.2g: constant ternary arms keep a coarse literal node (4'd15 /
    # 4'd12) instead of the deleted legacy per-bit 1'b1 fabrication.
    expected_by_signal = {
        "top.m[4]": ["1'b0", "4'd15", "top.b"],
        "top.r[4]": ["1'b0", "4'd15", "top.b"],
        "top.ac[4]": ["1'b0", "4'd15", "top.b[0]"],
        "top.af[4]": ["1'b0", "4'd15", "top.b[0]"],
        "top.nm[4]": ["1'b0", "4'd12", "4'd15", "top.b"],
    }
    for signal, expected in expected_by_signal.items():
        assert _fanin(monkeypatch, source, signal) == expected, signal
        assert _fanin(monkeypatch, source, signal, depth=1) == expected, signal
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == expected, signal
        assert row["driver_count"] == 2, signal
        assert row["conditional_drivers"] is True, signal
        assert row["driver_conflict"] == "possible", signal
        assert row["resolution"] == "exact", signal
        assert row["multi_driver"] is False, signal
        assert _claim(sv, type="driver", signal=signal,
                      driver=expected[-1])["status"] == "verified", signal
    assert _fanin(monkeypatch, source, "top.sg[4]") == ["1'b0", "top.a"]
    assert _fanin(monkeypatch, source, "top.sg[4]", depth=1) == [
        "1'b0", "top.a"]
    assert _claim(sv, type="driver", signal="top.sg[4]",
                  driver="top.a")["status"] == "verified"


R19_ALWAYS_TERNARY = """module top(input logic clk, input logic sel, input logic sel2);
  logic signed [3:0] sa;
  logic [3:0] b;
  logic [7:0] ac;
  logic [7:0] af;
  logic [7:0] csu;
  logic [7:0] nst2;
  logic [7:0] bitm;
  logic [7:0] psig;
  logic [7:0] pcast;
  assign ac = 8'hAB;
  always_comb ac[7:4] = sel ? sa : 4'hF;
  assign af = 8'hAB;
  always_ff @(posedge clk) af[7:4] <= sel ? sa : 4'hF;
  assign csu = 8'hAB;
  always_comb csu[7:4] = sel ? $unsigned(b) : 4'hF;
  assign nst2 = 8'hAB;
  always_comb nst2[7:4] = sel ? (sel2 ? sa : b) : 4'hF;
  assign bitm = 8'hAB;
  always_comb bitm[5] = sel ? 1'b0 : b[0];
  assign psig = 8'hAB;
  always_comb psig[7:4] = sel ? sa : b;
  assign pcast = 8'hAB;
  always_comb pcast[7:4] = sel ? $signed(sa) : $signed(b);
endmodule
"""


def _conditional_edge(graph, src: str, dst: str):
    for other_src, other_dst in graph.edges():
        if other_src != src or other_dst != dst:
            continue
        for edge in graph.get_edges(src, dst):
            if edge.kind == EdgeKind.DRIVER:
                return edge
    raise AssertionError(f"missing DRIVER {src} -> {dst}")


def test_always_ternary_arm_conditions_cover_signed_cast_and_select(
        tmp_path, monkeypatch):
    """R-19: every semantic arm shape keeps its branch condition."""
    sv = _fixture(tmp_path, "always_arm_shapes.sv", R19_ALWAYS_TERNARY)
    expected = {
        "top.ac[4]": (["1'b0", "4'd15", "top.sa[0]"], "top.sa[0]"),
        "top.af[4]": (["1'b0", "4'd15", "top.sa[0]"], "top.sa[0]"),
        "top.csu[4]": (["1'b0", "4'd15", "top.b[0]"], "top.b[0]"),
        "top.bitm[5]": (["1'b0", "1'b1", "top.b[0]"], "top.b[0]"),
        "top.psig[4]": (["1'b0", "top.b[0]", "top.sa[0]"], "top.sa[0]"),
        "top.pcast[4]": (["1'b0", "top.b[0]", "top.sa[0]"], "top.b[0]"),
    }
    for signal, (drivers, claim_driver) in expected.items():
        assert _fanin(monkeypatch, R19_ALWAYS_TERNARY, signal) == drivers
        assert _fanin(monkeypatch, R19_ALWAYS_TERNARY, signal,
                      depth=1) == drivers
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == drivers, signal
        assert row["driver_count"] == 2, signal
        assert row["conditional_drivers"] is True, signal
        assert row["multi_driver"] is False, signal
        assert row["resolution"] == "exact", signal
        assert _claim(sv, type="driver", signal=signal,
                      driver=claim_driver)["status"] == "verified", signal

    expected_edges = {
        ("top.sa", "top.ac[7:4]"): ("sel", ("sel",)),
        ("top.sa", "top.af[7:4]"): ("sel", ("sel",)),
        ("top.b", "top.csu[7:4]"): ("sel", ("sel",)),
        ("top.b[0]", "top.bitm[5]"): ("!(sel)", ("!(sel)",)),
        ("top.sa", "top.psig[7:4]"): ("sel", ("sel",)),
        ("top.b", "top.psig[7:4]"): ("!(sel)", ("!(sel)",)),
        ("top.sa", "top.pcast[7:4]"): ("sel", ("sel",)),
        ("top.b", "top.pcast[7:4]"): ("!(sel)", ("!(sel)",)),
    }
    graph = _build(monkeypatch, R19_ALWAYS_TERNARY)
    for (src, dst), (condition, chain) in expected_edges.items():
        edge = _conditional_edge(graph, src, dst)
        assert edge.condition == condition, (src, dst)
        assert tuple(edge.condition_chain or ()) == chain, (src, dst)
        assert (edge.extra or {}).get("conditional_branch") is True, (src, dst)


def test_always_nested_ternary_arm_conditions_compose(tmp_path, monkeypatch):
    """R-19: nested ternary arm conditions compose for every leaf shape."""
    sv = _fixture(tmp_path, "always_nested_arms.sv", R19_ALWAYS_TERNARY)
    drivers = ["1'b0", "4'd15", "top.b[0]", "top.sa[0]"]
    assert _fanin(monkeypatch, R19_ALWAYS_TERNARY, "top.nst2[4]") == drivers
    assert _fanin(monkeypatch, R19_ALWAYS_TERNARY, "top.nst2[4]",
                  depth=1) == drivers
    row = _query_fanin(sv, "top.nst2[4]")
    assert sorted(d["id"] for d in row["drivers"]) == drivers
    assert row["driver_count"] == 2
    assert row["conditional_drivers"] is True
    assert row["multi_driver"] is False
    assert row["resolution"] == "exact"
    assert _claim(sv, type="driver", signal="top.nst2[4]",
                  driver="top.sa[0]")["status"] == "verified"
    for src, condition in (("top.sa", "sel && sel2"),
                           ("top.b", "sel && !(sel2)")):
        edge = _conditional_edge(_build(monkeypatch, R19_ALWAYS_TERNARY),
                                 src, "top.nst2[7:4]")
        assert edge.condition == condition, src
        assert tuple(edge.condition_chain or ()) == (condition,), src
        assert (edge.extra or {}).get("conditional_branch") is True, src


R20_CAST_TERNARIES = """module top(input logic sel, input logic sel2);
  logic signed [3:0] a;
  logic signed [3:0] b;
  logic [7:0] q;
  logic [7:0] cq;
  logic [7:0] qc;
  logic [7:0] cqc;
  logic [7:0] qn;
  logic [7:0] cqn;
  assign q = 8'hAB;
  assign cq = 8'hAB;
  assign qc = 8'hAB;
  assign cqc = 8'hAB;
  assign qn = 8'hAB;
  assign cqn = 8'hAB;
  always_comb q[7:4] = $signed(sel ? a : b);
  assign cq[7:4] = $signed(sel ? a : b);
  always_comb qc[7:4] = $signed(sel ? 4'hA : 4'hB);
  assign cqc[7:4] = $signed(sel ? 4'hA : 4'hB);
  always_comb qn[7:4] = sel ? $signed(sel2 ? a : b) : 4'hF;
  assign cqn[7:4] = sel ? $signed(sel2 ? a : b) : 4'hF;
endmodule
"""


def test_system_cast_around_ternary_is_semantically_transparent(
        tmp_path, monkeypatch):
    """R-20: a $signed/$unsigned wrapper cannot hide a conditional."""
    sv = _fixture(tmp_path, "cast_wrapped_ternary.sv", R20_CAST_TERNARIES)
    expected = {
        "top.q[4]": ["1'b0", "top.a[0]", "top.b[0]"],
        "top.cq[4]": ["1'b0", "top.a", "top.b"],
        "top.qc[4]": ["1'b0", "4'd10", "4'd11"],
        "top.cqc[4]": ["1'b0", "4'd10", "4'd11"],
    }
    for signal, drivers in expected.items():
        assert _fanin(monkeypatch, R20_CAST_TERNARIES, signal) == drivers
        assert _fanin(monkeypatch, R20_CAST_TERNARIES, signal,
                      depth=1) == drivers
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == drivers, signal
        assert row["driver_count"] == 2, signal
        assert row["conditional_drivers"] is True, signal
        assert row["multi_driver"] is False, signal
        assert row["resolution"] == "exact", signal
        assert _claim(sv, type="driver", signal=signal,
                      driver="top.sel")["status"] == "contradicted", signal
    assert _claim(sv, type="driver", signal="top.q[4]",
                  driver="top.a[0]")["status"] == "verified"
    graph = _build(monkeypatch, R20_CAST_TERNARIES)
    for dst in ("top.q[7:4]", "top.cq[7:4]"):
        for src, condition in (("top.a", "sel"), ("top.b", "!(sel)")):
            edge = _conditional_edge(graph, src, dst)
            assert edge.condition == condition, (src, dst)
            assert tuple(edge.condition_chain or ()) == (condition,), (src, dst)
            assert (edge.extra or {}).get("conditional_branch") is True, (src, dst)


def test_system_cast_around_nested_ternary_arm_is_transparent(
        tmp_path, monkeypatch):
    """R-20: a cast-wrapped nested arm keeps inner conditions, not a driver."""
    sv = _fixture(tmp_path, "cast_wrapped_nested_arm.sv", R20_CAST_TERNARIES)
    drivers_by_signal = {
        "top.qn[4]": ["1'b0", "4'd15", "top.a[0]", "top.b[0]"],
        "top.cqn[4]": ["1'b0", "4'd15", "top.a", "top.b"],
    }
    for signal, drivers in drivers_by_signal.items():
        assert _fanin(monkeypatch, R20_CAST_TERNARIES, signal) == drivers
        assert _fanin(monkeypatch, R20_CAST_TERNARIES, signal,
                      depth=1) == drivers
        row = _query_fanin(sv, signal)
        assert sorted(d["id"] for d in row["drivers"]) == drivers, signal
        assert row["driver_count"] == 2, signal
        assert row["conditional_drivers"] is True, signal
        assert row["multi_driver"] is False, signal
        assert row["resolution"] == "exact", signal
        assert _claim(sv, type="driver", signal=signal,
                      driver="top.sel2")["status"] == "contradicted", signal
        claim_driver = "top.a[0]" if signal == "top.qn[4]" else "top.a"
        assert _claim(sv, type="driver", signal=signal,
                      driver=claim_driver)["status"] == "verified", signal
    graph = _build(monkeypatch, R20_CAST_TERNARIES)
    for dst in ("top.qn[7:4]", "top.cqn[7:4]"):
        for src, condition in (("top.a", "sel && sel2"),
                               ("top.b", "sel && !(sel2)")):
            edge = _conditional_edge(graph, src, dst)
            assert edge.condition == condition, (src, dst)
            chain = tuple(edge.condition_chain or ())
            assert " && ".join(chain) == condition, (src, dst, chain)
            assert (edge.extra or {}).get("conditional_branch") is True, (src, dst)


def test_whole_target_ternary_keeps_legacy_graph_shape(monkeypatch):
    """R-13/R-17: whole-signal ternaries keep the legacy graph contract."""
    source = """module top(input logic clk, input logic sel);
  logic [7:0] d;
  logic [7:0] y;
  logic [7:0] f;
  assign y = sel ? d : 8'hFF;
  always_ff @(posedge clk) f <= sel ? d : 8'hFF;
endmodule
"""
    graph = _build(monkeypatch, source)
    assert "1'b1" not in graph.nodes()
    drivers = {}
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER or dst not in ("top.y", "top.f"):
                continue
            assert not (edge.extra or {}).get("conditional_branch")
            drivers.setdefault(dst, []).append((src, edge.condition,
                                                tuple(edge.condition_chain)))
    assert drivers == {
        "top.y": [("top.d", "sel", ("sel",))],
        "top.f": [("top.d", "", ("sel",))],
    }


def test_constant_ternary_false_claim_and_unsigned_slice(tmp_path, monkeypatch):
    """R-13: incomplete branch claims fail closed; $unsigned keeps dependency."""
    source = """module top(input logic sel);
  logic [7:0] q;
  assign q = 8'hAB;
  assign q[4] = sel ? 1'b0 : 1'b0;
  logic [3:0] a;
  logic [7:0] cast;
  assign cast = 8'hAB;
  assign cast[7:4] = $unsigned(a);
endmodule
"""
    sv = _fixture(tmp_path, "constant_ternary_false_claim.sv", source)
    # The driver set itself is complete, so the wrong branch value is
    # contradicted rather than silently unknown.
    assert _claim(sv, type="driver", signal="top.q[4]",
                  driver="1'b1")["status"] == "contradicted"
    row = _query_fanin(sv, "top.cast[4]")
    assert "top.a" in [d["id"] for d in row["drivers"]]
    assert _claim(sv, type="driver", signal="top.cast[4]",
                  driver="top.a")["status"] == "verified"
    assert _query_fanin(sv, "top.cast[4]")["resolution"] == "exact"


def test_direct_repeat_traversal_uses_all_candidate_edges(monkeypatch):
    """R-15: default and depth-1 see the same direct candidates."""
    source = """module top();
  logic [3:0] b;
  logic [3:0] one;
  assign one[0] = {2{b}};
  logic [7:0] d;
  assign d = 8'hAB;
  assign d[5] = 1'b1;
endmodule"""
    graph = _build(monkeypatch, source)
    for signal in ("top.one[0]", "top.d[5]"):
        default = _fanin(monkeypatch, source, signal)
        assert default and default == _fanin(
            monkeypatch, source, signal, depth=1), signal
    assert driver_stats(graph, "top.d[5]") == (2, True, False)
    assert driver_stats(graph, "top.one[0]") == (1, False, False)
    assert _fanin(monkeypatch, source, "top.one[0]") == ["top.b[0]"]
    assert _fanin(monkeypatch, source, "top.d[5]") == ["1'b1"]


def test_element_bit_metadata_and_unknown_coverage_fail_closed(tmp_path,
                                                              monkeypatch):
    """R-16: element select metadata is authoritative; no sibling leakage."""
    source = """module top();
  logic [3:0] a;
  logic [7:0] d;
  assign d[4] = a[0];
  assign d[5] = ~1'b0;
  logic [7:0] k;
  assign k = 8'hAB;
  assign k[5] = 1'b1;
endmodule
"""
    sv = _fixture(tmp_path, "element_bit_metadata.sv", source)
    graph = _build(monkeypatch, source)
    for signal, bit in (("top.d[4]", 4), ("top.d[5]", 5), ("top.k[5]", 5)):
        node = graph.get_node(signal)
        assert node.parent_bit_start == bit and node.parent_bit_end == bit, signal
        assert node.bit_range == f"[{bit}]", signal
    for signal, expected in (("top.d[4]", ["top.a[0]"]),
                             ("top.d[5]", []),
                             ("top.k[5]", ["1'b1"])):
        assert _fanin(monkeypatch, source, signal) == expected, signal
        assert _fanin(monkeypatch, source, signal, depth=1) == expected, signal
    assert driver_stats(graph, "top.d[4]")[0] == 1
    assert _claim(sv, type="driver", signal="top.d[4]",
                  driver="!1'b0")["status"] == "unknown"
    assert _claim(sv, type="driver", signal="top.d[5]",
                  driver="top.a[0]")["status"] == "unknown"


def _typed_parent_metadata(graph) -> list[tuple]:
    out = []
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER:
                continue
            marker = {
                key: value for key, value in (edge.extra or {}).items()
                if key.startswith("typed_")
            }
            if marker:
                out.append((src, dst, json.dumps(marker, sort_keys=True)))
    return sorted(out)
