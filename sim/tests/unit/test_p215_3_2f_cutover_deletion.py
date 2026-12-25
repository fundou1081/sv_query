"""P215.3.2f — semantic applicability authority (Option A cutover deletion).

A DRIVER edge is typed iff ``compile_edge`` returns a non-empty plan; the
compiler owns every refusal. No class-shape whitelist remains.
"""
from __future__ import annotations

import json
from pathlib import Path

from sv_query.cli.core.semantic.trace_common import driver_stats
from sv_query.trace.core import graph_builder
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.builder.passes.typed_applicability import (
    apply_typed_applicability,
)
from sv_query.trace.core.cache.ast_cache import CACHE_VERSION
from sv_query.trace.core.cache.build_identity import GRAPH_SEMANTICS_VERSION
from sv_query.trace.core.graph.models import (
    TYPED_APPLICABILITY_AUTHORITY,
    EdgeKind,
    Precision,
    SignalGraph,
    apply_snapshot_provenance,
)
from sv_query.trace.core.query.verification import _node_layout_unknown
from sv_query.trace.core.snapshot_manager import SnapshotManager
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]


def _build(monkeypatch, src: str, *, legacy: bool = False) -> SignalGraph:
    if legacy:
        monkeypatch.setattr(graph_builder, "apply_typed_applicability",
                            lambda graph: 0)
    return UnifiedTracer(sources={"t.sv": src},
                         log_level="ERROR").build_graph(use_cache=False)


def _drivers(graph, dst):
    return [(s, e) for s in graph.predecessors(dst)
            for e in graph.get_edges(s, dst) if e.kind == EdgeKind.DRIVER]


def _driver(graph, dst):
    found = _drivers(graph, dst)
    assert found, f"missing driver to {dst}"
    return found[0][1]


def _applicable(graph, edge):
    return bool(compile_edge(graph, edge))


def _typed_edges(graph):
    return {(s, d) for s, d in graph.edges()
            for e in graph.get_edges(s, d)
            if e.kind == EdgeKind.DRIVER
            and ((e.extra or {}).get("typed_parent") is not None
                 or (e.extra or {}).get("typed_applicability_parent") is not None)}


CENSUS = """module top(input logic [3:0] pin, output logic [7:0] pout);
  logic [7:0] a, b, wide;
  logic [1:0][7:0] md;
  logic [7:0] arr [0:1];
  assign b = a;
  assign wide = a;
  assign b = 8'hA5;
  always_comb b = a;
  assign pout = pin;
  assign md = a;
  assign arr[0] = 8'h5A;
  assign b = {pin[1:0], 2'b0};
endmodule"""




def test_f_census_every_driver_edge_classified_and_materialized(monkeypatch):
    graph = _build(monkeypatch, CENSUS)
    typed_ids = _typed_edges(graph)
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER:
                continue
            plan = compile_edge(graph, edge)
            if not plan:
                assert plan in (None, []), (src, dst, plan)
                continue
            for mapping in plan:
                assert (mapping.src, mapping.dst) in typed_ids, (
                    src, dst, mapping.dst)

def test_f_plan_refused_element_only_literal_and_repeat(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [1:0][7:0] md;
  logic [7:0] arr [0:1];
  logic [3:0] k;
  assign md[0] = 8'hAB;
  assign arr[0] = 8'hAB;
  assign md[1] = {2{k}};
  assign arr[1] = {2{k}};
endmodule""")
    for dst in ("top.md[0]", "top.arr[0]", "top.md[1]", "top.arr[1]"):
        assert compile_edge(graph, _driver(graph, dst)) == [], dst
        assert not any(d.startswith(dst + "[") for _, d in _typed_edges(graph)), dst

def test_f_class1_direct_copy(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule""")
    assert _applicable(graph, _driver(graph, "top.b"))
    assert _typed_edges(graph) == {(f"top.a[{i}]", f"top.b[{i}]") for i in range(8)}

def test_f_class2_truncation_and_fill(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a;
  logic [3:0] trunc;
  logic [7:0] wide;
  assign trunc = a;
  assign wide = trunc;
endmodule""")
    assert ("top.a[3]", "top.trunc[3]") in _typed_edges(graph)
    assert ("top.trunc[0]", "top.wide[0]") in _typed_edges(graph)
    assert ("1'b0", "top.wide[7]") in _typed_edges(graph)

def test_f_class3_literal_and_repeat(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] d, r;
  logic [3:0] a;
  assign d = 8'hAB;
  assign r = {2{a}};
endmodule""")
    assert {("1'b1", "top.d[0]"), ("1'b0", "top.d[2]")} <= _typed_edges(graph)
    assert {("top.a[0]", "top.r[0]"), ("top.a[0]", "top.r[4]")} <= _typed_edges(graph)
    literal = next(e for s, d in graph.edges() for e in graph.get_edges(s, d)
                   if (e.extra or {}).get("typed_kind") == "literal")
    assert literal.extra["typed_parent_dst"] == "top.d"

def test_f_class4a_always_copy_is_typed(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  always_comb b = a;
endmodule""")
    assert _applicable(graph, _driver(graph, "top.b"))
    assert _typed_edges(graph) == {(f"top.a[{i}]", f"top.b[{i}]") for i in range(8)}

def test_f_always_cond_preserves_branch_condition_and_chain(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic c);
  logic [7:0] a, b, q;
  always_comb if (c) q = a; else q = b;
endmodule""")
    branches = {(e.condition, tuple(e.condition_chain))
                for _, e in _drivers(graph, "top.q[0]")}
    assert branches == {("c", ("c",)), ("!c", ("!c",))}
    assert driver_stats(graph, "top.q[0]")[0] == 2

def test_f_case_multibranch_keeps_all_branches(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic [1:0] sel);
  logic [7:0] a, b, c, q;
  always_comb case (sel)
    2'd0: q = a;
    2'd1: q = b;
    default: q = c;
  endcase
endmodule""")
    assert len({e.condition for _, e in _drivers(graph, "top.q[0]")}) == 3
    assert driver_stats(graph, "top.q[0]") == (3, False, True)

def test_f_port_driver_typed(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic [7:0] a, output logic [7:0] y);
  assign y = a;
endmodule""")
    assert _applicable(graph, _driver(graph, "top.y"))
    assert _typed_edges(graph) == {(f"top.a[{i}]", f"top.y[{i}]") for i in range(8)}


def test_f_producer_is_idempotent(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  always_comb b = a;
endmodule""")
    before = (graph.number_of_nodes(), graph.number_of_edges())
    assert apply_typed_applicability(graph) == 0
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


def test_f_stage_order_uses_typed_applicability(monkeypatch):
    tracer = UnifiedTracer(sources={"t.sv": "module top(); logic a,b; assign b=a; endmodule"},
                           log_level="ERROR")
    tracer.build_graph(use_cache=False)
    stages = tracer._graph_builder.stage_order
    assert "typed_applicability" in stages
    assert "target_cutover" not in stages
    # P215.3.2g deleted the legacy `slice_bits` DRIVER producer stage.
    assert "slice_bits" not in stages


def test_f_typed_disabled_emits_no_synthesized_driver_bits(monkeypatch):
    # P215.3.2g deleted the legacy producer: with typed applicability disabled
    # there is no synthesized DRIVER bit producer left, so a direct copy stays
    # coarse (the test name reflects the post-deletion meaning).
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule""", legacy=True)
    assert {(s, d) for s, d in graph.edges()
            for e in graph.get_edges(s, d)
            if e.kind == EdgeKind.DRIVER and "[" in d} == set()


def test_f_query_delta_direct_copy(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule""")
    assert driver_stats(graph, "top.b[0]") == (1, False, False)


def test_f_query_delta_conditional(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic c);
  logic [7:0] a, b, q;
  assign q = 8'h00;
  always_comb if (c) q = a; else q = b;
endmodule""")
    assert driver_stats(graph, "top.q[0]") == (3, False, True)


def test_f_ascending_driver_is_lsb_first(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic [0:3] a, output logic [0:3] y);
  assign y = a;
endmodule""")
    assert _typed_edges(graph) == {(f"top.a[{i}]", f"top.y[{i}]") for i in range(4)}


def test_f_nonapp_dynamic_and_element_source(monkeypatch):
    graph = _build(monkeypatch, """module top(input logic [3:0] idx);
  logic [1:0][7:0] multi;
  logic [15:0] a;
  logic [7:0] y, q;
  assign multi = a;
  assign y = multi[0];
  always_comb q[idx] = a[0];
endmodule""")
    assert compile_edge(graph, _driver(graph, "top.multi")) == []
    assert compile_edge(graph, _driver(graph, "top.y")) is None
    assert compile_edge(graph, _driver(graph, "top.q[idx]")) is None


def test_f_nonapp_negative_cast_param_concat(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] neg, cast_r, param_r, concat;
  logic [3:0] s, p, x, y;
  parameter int N = 2;
  assign neg = -4'sd1;
  assign cast_r = $signed({2{s}});
  assign param_r = {N{p}};
  assign concat = {x, y};
endmodule""")
    # P215.4d M1 supersedes the concat row: a representable concat RHS now
    # materializes exact typed bits; neg/cast/param stay non-applicable.
    for dst in ("top.neg", "top.cast_r", "top.param_r"):
        assert compile_edge(graph, _driver(graph, dst)) in (None, []), dst
        assert not any(d.startswith(dst + "[") for _, d in _typed_edges(graph)), dst
    concat_bits = {(s, d) for s, d in _typed_edges(graph)
                   if d.startswith("top.concat[")}
    assert concat_bits
    assert not compile_edge(graph, _driver(graph, "top.concat"))


def test_f_mixed_group_has_one_producer_per_identity(monkeypatch):
    # Same source node on both edges: direct copy (applicable) + arithmetic
    # (coarse) share the exact (top.a, top.w[7:4]) group.
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, w;
  assign w[7:4] = a;
  assign w[7:4] = a + 0;
endmodule""")
    group = [(s, e) for s, d in graph.edges() if d == "top.w[7:4]"
             for e in graph.get_edges(s, d) if e.kind == EdgeKind.DRIVER]
    assert len(group) == 2
    assert {s for s, _ in group} == {"top.a"}
    assert {bool(compile_edge(graph, e)) for _, e in group} == {True, False}
    for bit in range(4, 8):
        assert len(_drivers(graph, f"top.w[{bit}]")) == 1, bit
    assert {(s, d) for s, d in _typed_edges(graph)
            if "[" in s and d.startswith("top.w[")} == {
        (f"top.a[{i}]", f"top.w[{i + 4}]") for i in range(4)}


def test_f_gpgpu_smoke_local(monkeypatch):
    graph = _build(monkeypatch, """module gpu_top(input logic clk, input logic [1:0] idx,
               input logic [7:0] data, input logic done_now);
  logic [7:0] cta_done_count, ev_bypass;
  assign cta_done_count = data;
  always_comb ev_bypass[idx] = data[0];
endmodule""")
    assert _driver(graph, "gpu_top.cta_done_count").precision is Precision.BUS
    assert driver_stats(graph, "gpu_top.cta_done_count[0]")[0] == 1
    assert compile_edge(graph, _driver(graph, "gpu_top.ev_bypass[idx]")) is None


def test_gpgpum_smoke_tool_pin_is_immutable():
    from tools.gpgpum_corpus import PINNED, smoke
    assert len(PINNED) == 40
    assert callable(smoke)


def test_n1_no_class_shape_whitelist_symbols():
    for rel in ("src/sv_query/trace/core/builder/passes",
                "src/sv_query/trace/core/graph_builder.py"):
        target = ROOT / rel
        files = [target] if target.is_file() else list(target.glob("*.py"))
        for path in files:
            text = path.read_text(encoding="utf-8")
            for banned in ("is_target_edge", "apply_target_edges",
                           "_destination_layout_ready"):
                assert banned not in text, (path, banned)
    assert not (ROOT / "src/sv_query/trace/core/builder/passes/cutover_contract.py").exists()


def test_n6_element_only_plan_is_explicitly_empty(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [1:0][7:0] md;
  assign md[0] = 8'hAB;
endmodule""")
    assert compile_edge(graph, _driver(graph, "top.md[0]")) == []


def test_cache_and_graph_semantics_versions():
    assert CACHE_VERSION == "5.29"
    assert GRAPH_SEMANTICS_VERSION == "89"  # typed dst_end must name edge.dst


def test_snapshot_marker_is_additive_and_consumed(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule""")
    path = manager.save("fresh", graph.to_dict(),
                        typed_applicability_authority=TYPED_APPLICABILITY_AUTHORITY)
    assert json.loads(Path(path).read_text(encoding="utf-8"))[
        "typed_applicability_authority"] == TYPED_APPLICABILITY_AUTHORITY
    assert SignalGraph.load_snapshot(path).legacy_typed_applicability is False

    stale_payload = graph.to_dict()
    stale_payload.pop("typed_applicability_authority", None)
    stale_path = manager.save("stale", stale_payload)
    assert json.loads(Path(stale_path).read_text(
        encoding="utf-8")).get("typed_applicability_authority") is None
    assert SignalGraph.load_snapshot(stale_path).legacy_typed_applicability is True

    live = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a;
endmodule""")
    live.legacy_typed_applicability = True
    assert _node_layout_unknown(live, "top.b[0]") is True
    live.legacy_typed_applicability = False
    assert _node_layout_unknown(live, "top.b[0]") is False


def test_snapshot_provenance_marker_roundtrip():
    fresh = SignalGraph()
    apply_snapshot_provenance(fresh, {
        "typed_applicability_authority": TYPED_APPLICABILITY_AUTHORITY})
    assert fresh.legacy_typed_applicability is False
    stale = SignalGraph()
    apply_snapshot_provenance(stale, {})
    assert stale.legacy_typed_applicability is True


def test_p2_1_slice_source_zero_fill_is_owned_class2(monkeypatch):
    graph = _build(monkeypatch, """module top();
  logic [7:0] a, b;
  assign b = a[3:0];
endmodule""")
    assert _driver(graph, "top.b").precision is not None
    assert ("1'b0", "top.b[4]") in _typed_edges(graph)
    assert ("1'b0", "top.b[7]") in _typed_edges(graph)


def test_p2_8_legacy_zero_on_explicit_slice(monkeypatch):
    src = """module top();
  logic [7:0] a, b;
  assign b[7:0] = a;
endmodule"""
    typed = _build(monkeypatch, src)
    expected = {(f"top.a[{i}]", f"top.b[{i}]") for i in range(8)}
    assert {(s, d) for s, d in _typed_edges(typed)
            if "[" in s and d.startswith("top.b[")} == expected
    # One producer per identity: no non-typed duplicate beside the typed bit.
    for s, d in expected:
        producers = [e for e in typed.get_edges(s, d)
                     if e.kind == EdgeKind.DRIVER]
        assert len(producers) == 1, (s, d, producers)
        extra = producers[0].extra or {}
        assert (extra.get("typed_applicability_parent") is not None
                or extra.get("typed_parent") is not None), (s, d)
    # P215.3.2g deleted the legacy producer: with typed applicability disabled
    # there is no synthesized DRIVER bit edge for this explicit slice. The
    # extractor's range carrier (top.a[7:0] -> top.b[7:0]) remains coarse.
    legacy = _build(monkeypatch, src, legacy=True)
    legacy_bits = {(s, d) for s, d in legacy.edges()
                   for e in legacy.get_edges(s, d)
                   if e.kind == EdgeKind.DRIVER and "[" in s
                   and d.startswith("top.b[")}
    assert legacy_bits == set()


def test_p2_2_corpus_census_identity_carveout():
    """Golden-mini census: every plan mapping has typed or equivalent evidence.

    Pre-existing equivalent DRIVER edges (same parent assignment) are the
    documented carve-out: the typed producer intentionally skips them via
    ``_same_parent_assignment``; they are not a coverage gap.
    """
    tracer = UnifiedTracer(
        filelist=str(ROOT / "sim/tests/fixtures/golden_mini/filelist.f"),
        log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    unmatched = []
    carried = 0
    typed_mappings = 0
    for src, dst in graph.edges():
        for edge in graph.get_edges(src, dst):
            if edge.kind != EdgeKind.DRIVER:
                continue
            plan = compile_edge(graph, edge)
            if not plan:
                continue
            # Positive typed evidence for this coarse parent assignment: at
            # least one mapping must be materialized by a typed marker.
            def _typed_for_parent(mapping, edge=edge):
                return any(
                    (c.extra or {}).get("concat_materialized")
                    or (c.extra or {}).get("typed_applicability_parent") == edge.src
                    and (c.extra or {}).get("typed_applicability_parent_dst") == edge.dst
                    or (c.extra or {}).get("typed_parent") == edge.src
                    and (c.extra or {}).get("typed_parent_dst") == edge.dst
                    for c in graph.get_edges(mapping.src, mapping.dst)
                    if c.kind == EdgeKind.DRIVER)

            edge_typed = any(_typed_for_parent(m) for m in plan)
            for mapping in plan:
                children = graph.get_edges(mapping.src, mapping.dst)
                if _typed_for_parent(mapping):
                    typed_mappings += 1
                    continue
                equivalent = any(
                    c.kind == EdgeKind.DRIVER
                    and c.assign_type == edge.assign_type
                    and c.condition == edge.condition
                    and c.source_location == edge.source_location
                    for c in children)
                # A carve-out requires BOTH the equivalent pre-existing edge
                # and positive typed materialization on the same parent edge;
                # legacy-only evidence is not enough.
                if not (edge_typed and equivalent):
                    unmatched.append((src, dst, mapping.src, mapping.dst))
                else:
                    carried += 1
    assert unmatched == []
    # Non-vacuous: the corpus must exercise typed materialization.  A carve-out
    # (if present) already required positive typed evidence for its parent.
    assert typed_mappings > 0


def test_p2_6_old_marker_without_chain_compares_as_empty():
    from sv_query.trace.core.graph.models import TraceEdge
    from sv_query.trace.core.graph.typed_parent import (
        marker_matches_parent,
        typed_parent_identity,
    )
    edge = TraceEdge(src="top.a", dst="top.y", kind=EdgeKind.DRIVER,
                     assign_type="continuous")
    marker = typed_parent_identity(edge)
    marker.pop("typed_parent_condition_chain")
    assert marker_matches_parent(marker, edge) is True


def test_p2_3_old_graph_semantics_cache_is_rejected():
    from sv_query.trace.unified_tracer import UnifiedTracer
    entry = {"graph_data": {"nodes": []}, "module_graph_data": None,
             "manifest": {"capabilities": ["graph"],
                          "graph_semantics": "77"}}
    assert UnifiedTracer._cache_entry_usable(
        entry, frozenset({"graph"})) is False
    entry["manifest"]["graph_semantics"] = "89"
    assert UnifiedTracer._cache_entry_usable(
        entry, frozenset({"graph"})) is True


def test_p2_3_old_snapshot_authority_is_legacy_unknown():
    graph = SignalGraph()
    apply_snapshot_provenance(graph, {
        "typed_applicability_authority": "p215.3.2f-v1"})
    assert graph.legacy_typed_applicability is True


def test_p2_3_warm_cache_a02_stays_unknown(tmp_path, monkeypatch):
    from sv_query.graph_session import GraphSession
    monkeypatch.setenv("SVQ_CACHE_DIR", str(tmp_path / "cache"))
    sv = ROOT / "sim/tests/fixtures/json_contract/struct.sv"
    claim = {"type": "driver", "signal": "top.u.y[3]",
             "driver": "top.u.a[3]"}
    first = GraphSession(file=str(sv))
    try:
        assert first.verify_claim(claim)["status"] == "verified"
        first_status = first.tracer._cache_status
    finally:
        first.close()
    second = GraphSession(file=str(sv))
    try:
        assert second.tracer._cache_status == "hit", first_status
        assert second.verify_claim(claim)["status"] == "verified"
    finally:
        second.close()


def test_p1_legacy_universal_marker_is_applicability_only():
    from sv_query.trace.core.graph.models import TraceEdge
    from sv_query.trace.core.query.verification import (
        _typed_applicability_only_edge,
    )
    legacy = TraceEdge(src="top.a", dst="top.b", kind=EdgeKind.DRIVER,
                       extra={"typed_parent": "top.a",
                              "typed_parent_dst": "top.b"})
    assert _typed_applicability_only_edge(legacy) is True
    class3 = TraceEdge(src="8'd1", dst="top.b", kind=EdgeKind.DRIVER,
                       extra={"typed_parent": "8'd1",
                              "typed_parent_dst": "top.b",
                              "typed_kind": "literal"})
    assert _typed_applicability_only_edge(class3) is False


def test_p2_1_carveout_requires_positive_typed_evidence_nonvacuous():
    """Synthetic carve-out: one pre-existing equivalent bit + one typed bit."""
    from sv_query.trace.core.builder.passes.typed_applicability import (
        apply_typed_applicability,
    )
    from sv_query.trace.core.graph.endpoints import Precision, SignalRef
    from sv_query.trace.core.graph.models import (
        NodeKind,
        SignalGraph,
        TraceEdge,
        TraceNode,
    )
    from sv_query.trace.core.semantic.driver_contract import (
        DriverRef,
        ResolvedDriver,
        attach_resolved_driver,
    )
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.a", name="a", module="top", kind=NodeKind.SIGNAL, width=(1, 0)))
    graph.add_trace_node(TraceNode(
        id="top.b", name="b", module="top", kind=NodeKind.SIGNAL, width=(1, 0)))
    for bit in (0, 1):
        graph.add_trace_node(TraceNode(
            id=f"top.a[{bit}]", name=f"a[{bit}]", module="top",
            kind=NodeKind.SIGNAL, width=(0, 0), parent="top.a",
            parent_bit_start=bit, parent_bit_end=bit))
        graph.add_trace_node(TraceNode(
            id=f"top.b[{bit}]", name=f"b[{bit}]", module="top",
            kind=NodeKind.SIGNAL, width=(0, 0), parent="top.b",
            parent_bit_start=bit, parent_bit_end=bit))
    parent = TraceEdge(
        src="top.a", dst="top.b", kind=EdgeKind.DRIVER,
        assign_type="continuous", precision=Precision.BUS,
        src_end=SignalRef("top.a"), dst_end=SignalRef("top.b"))
    attach_resolved_driver(parent, ResolvedDriver(
        dst="top.b", direct_copy=True,
        refs=(DriverRef(id="top.a", base_id="top.a", width=(1, 0),
                        signed=False),)))
    graph.add_trace_edge(parent)
    # Pre-existing equivalent bit0 edge (same parent assignment, no marker).
    graph.add_trace_edge(TraceEdge(
        src="top.a[0]", dst="top.b[0]", kind=EdgeKind.DRIVER,
        assign_type="continuous", condition=""))
    assert apply_typed_applicability(graph) == 1

    def _edges(s, d):
        return [e for e in graph.get_edges(s, d) if e.kind == EdgeKind.DRIVER]

    bit0 = _edges("top.a[0]", "top.b[0]")
    assert len(bit0) == 1
    assert (bit0[0].extra or {}).get("typed_applicability_parent") is None
    bit1 = _edges("top.a[1]", "top.b[1]")
    assert len(bit1) == 1
    assert (bit1[0].extra or {}).get("typed_applicability_parent") == "top.a"
