"""P215.3.2g — legacy DRIVER bit producer deleted; single synthesized producer.

After this milestone ``typed_applicability`` is the only *synthesized* DRIVER
bit producer.  Explicit RTL bit/range select edges created by the extractor are
unmarked but legitimate (§2.0 taxonomy); non-applicable shapes keep only a
coarse DRIVER edge as the explicit unknown.  These regressions are the
executable Step-0/G2 census: they classify every parent/coarse DRIVER edge and
fail if any unmarked synthesized DRIVER bit edge survives.
"""
from __future__ import annotations

import importlib.util
import inspect
from pathlib import Path

from sv_query.cli.core.semantic.trace_common import driver_stats
from sv_query.trace.core.builder.passes import bit_expansion
from sv_query.trace.core.builder.passes.endpoint_compiler import compile_edge
from sv_query.trace.core.builder.passes.typed_applicability import (
    apply_typed_applicability,
)
from sv_query.trace.core.graph.models import (
    TYPED_APPLICABILITY_AUTHORITY,
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
    apply_snapshot_provenance,
)
from sv_query.trace.core.query.verification import _node_layout_unknown
from sv_query.trace.unified_tracer import UnifiedTracer

ROOT = Path(__file__).resolve().parents[3]

SRC_PASS = """
module sub(input [7:0] a, output [7:0] y);
  assign y = a;
endmodule
module top(input [7:0] a, output [7:0] y);
  sub u(.a(a), .y(y));
endmodule
"""


# ---------------------------------------------------------------------------
# graph helpers
# ---------------------------------------------------------------------------

def _build(src: str | None = None, filelist: Path | None = None) -> SignalGraph:
    tracer = UnifiedTracer(
        sources=({"t.sv": src} if src is not None else None),
        filelist=(str(filelist) if filelist is not None else None),
        log_level="ERROR")
    return tracer.build_graph(use_cache=False)


def _driver_edges(graph: SignalGraph):
    return [(s, d, e) for s, d in graph.edges()
            for e in graph.get_edges(s, d)
            if e.kind == EdgeKind.DRIVER
            and not (e.extra or {}).get("subroutine_internal")]


def _marked(edge: TraceEdge) -> bool:
    extra = edge.extra or {}
    return (extra.get("typed_parent") is not None
            or extra.get("typed_applicability_parent") is not None)


def _claims_parent(edge: TraceEdge, src: str, dst: str) -> bool:
    extra = edge.extra or {}
    return ((extra.get("typed_parent") == src
             and extra.get("typed_parent_dst") == dst)
            or (extra.get("typed_applicability_parent") == src
                and extra.get("typed_applicability_parent_dst") == dst))


def _width(node) -> int | None:
    width = getattr(node, "width", None)
    if isinstance(width, (tuple, list)) and len(width) >= 2:
        try:
            return abs(int(width[0]) - int(width[1])) + 1
        except (TypeError, ValueError):
            return None
    return None


def _bit_select_node(node) -> bool:
    """A real bit/select node, identified by structural parent metadata."""
    return (node is not None and getattr(node, "parent", None) is not None
            and _width(node) == 1)


def _plan_identities(graph: SignalGraph) -> set[tuple[str, str]]:
    covered: set[tuple[str, str]] = set()
    for _s, _d, edge in _driver_edges(graph):
        if _marked(edge):
            continue
        for mapping in compile_edge(graph, edge) or []:
            covered.add((mapping.src, mapping.dst))
    return covered


def _unmarked_synthesized_bits(graph: SignalGraph) -> set[tuple[str, str]]:
    """Unmarked single-bit DRIVER edges whose identity no plan covers.

    Explicit RTL select edges (``assign y[3] = a[3]``) are plan-covered, so they
    are carriers, not defects.  A legacy producer bit for a non-applicable
    shape has no plan and is flagged here.
    """
    covered = _plan_identities(graph)
    bad: set[tuple[str, str]] = set()
    for s, d, edge in _driver_edges(graph):
        if _marked(edge):
            continue
        if (s, d) in covered:
            continue
        if (_bit_select_node(graph.get_node(s))
                and _bit_select_node(graph.get_node(d))):
            bad.add((s, d))
    return bad


def _assert_census_green(graph: SignalGraph) -> None:
    """Z1/Z2/Z3/Z4 on parent/coarse edges (synthesized children excluded).

    P2-6: Z1 is strict set equality, not merely plan-subset.  For a parent with
    a non-empty plan, the final-graph identity set (plan carriers plus marked
    children that claim this parent) must equal the plan exactly, so an extra
    marked identity beside the plan is caught.
    """
    for s, d, edge in _driver_edges(graph):
        if _marked(edge):
            continue  # synthesized child: it is the materialization
        if (edge.extra or {}).get("concat_materialized"):
            # P215.4d M1: concat parents are an owned materialization, not a
            # non-applicable refusal; their exact bits are the plan.
            continue
        plan = compile_edge(graph, edge)
        if plan:
            planned = {(mapping.src, mapping.dst) for mapping in plan}
            actual = {
                (a, b) for a, b, child in _driver_edges(graph)
                if (a, b) in planned or _claims_parent(child, s, d)
            }
            assert actual == planned, (
                "Z1 extra/missing plan identity", s, d,
                sorted(actual - planned), sorted(planned - actual))
        else:
            # Z2: []/None plan => no synthesized DRIVER bit child at all.
            for a, b, child in _driver_edges(graph):
                assert not (_marked(child) and _claims_parent(child, s, d)), (
                    "Z2 synthesized bit beside an explicit refusal", s, d, a, b)
    # Z3/Z4: every remaining unmarked synthesized bit is a defect.
    assert _unmarked_synthesized_bits(graph) == set()


# ---------------------------------------------------------------------------
# F-G-APPLICABLE-*
# ---------------------------------------------------------------------------

def test_f_g_applicable_slice_identity_equals_plan():
    graph = _build("""module top(input [3:0] a, output [7:0] y);
  assign y[7:4] = a[3:0];
endmodule""")
    typed = {(s, d) for s, d, e in _driver_edges(graph) if _marked(e)}
    assert {(f"top.a[{i}]", f"top.y[{i + 4}]") for i in range(4)} <= typed
    _assert_census_green(graph)


def test_f_g_applicable_whole_literal_repeat():
    for src, expected_kind in (
        ("""module top(input [7:0] a, output [7:0] b);
  assign b = a;
endmodule""", None),
        ("""module top(output [7:0] d);
  assign d = 8'hAB;
endmodule""", "literal"),
        ("""module top(input [3:0] a, output [7:0] r);
  assign r = {2{a}};
endmodule""", "replication"),
    ):
        graph = _build(src)
        typed = [e for _s, _d, e in _driver_edges(graph) if _marked(e)]
        assert len(typed) >= 8
        if expected_kind is not None:
            assert all((e.extra or {}).get("typed_kind") == expected_kind
                       for e in typed)
        _assert_census_green(graph)


def test_f_g_class4_always_and_conditional_branches():
    graph = _build("""module top(input [7:0] a, b, input c, output reg [7:0] q);
  always_comb begin
    if (c) q = a; else q = b;
  end
endmodule""")
    typed = [e for _s, _d, e in _driver_edges(graph) if _marked(e)
             and _d.startswith("top.q[")]
    assert len(typed) == 16
    _assert_census_green(graph)


# ---------------------------------------------------------------------------
# F-G-EXPLICIT-* (legitimate unmarked carriers, not defects) / N-G9
# ---------------------------------------------------------------------------

def test_f_g_explicit_bit_edge_is_carrier_not_legacy():
    graph = _build("""module top(input [7:0] a, output [7:0] y);
  assign y[3] = a[3];
endmodule""")
    edge = graph.get_edge("top.a[3]", "top.y[3]")
    assert edge is not None and edge.kind == EdgeKind.DRIVER
    assert not _marked(edge)              # extractor-created, unmarked
    assert ("top.a[3]", "top.y[3]") in _plan_identities(graph)
    assert _unmarked_synthesized_bits(graph) == set()   # N-G9
    _assert_census_green(graph)


def test_f_g_explicit_slice_carrier_is_not_legacy():
    graph = _build("""module top(input [7:0] a, output [7:0] y);
  assign y[2:0] = a[2:0];
endmodule""")
    carrier = graph.get_edge("top.a[2:0]", "top.y[2:0]")
    assert carrier is not None and not _marked(carrier)
    typed = {(s, d) for s, d, e in _driver_edges(graph) if _marked(e)}
    assert {(f"top.a[{i}]", f"top.y[{i}]") for i in range(3)} <= typed
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


# ---------------------------------------------------------------------------
# F-G-ZERO-UNMARKED (non-vacuous zero-emission) and F-G-NONAPP-*
# ---------------------------------------------------------------------------

def test_f_g_zero_unmarked_non_applicable_unary():
    # Pre-change this shape emitted 4 unmarked legacy per-bit DRIVER edges.
    graph = _build("""module top(input [3:0] a, output [7:0] y);
  assign y[7:4] = ~a[3:0];
endmodule""")
    bits = [(s, d) for s, d, e in _driver_edges(graph)
            if _bit_select_node(graph.get_node(s))
            and _bit_select_node(graph.get_node(d))]
    assert bits == []
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


def test_f_g_non_applicable_shapes_are_coarse_only():
    cases = {
        "multidim": """module top(input [15:0] a, output [1:0][7:0] p);
  assign p = a;
endmodule""",
        "element": """module top(input [7:0] a, output [1:0][7:0] p);
  assign p[0] = 8'h5A;
endmodule""",
        "dynamic": """module top(input [7:0] a, input [2:0] idx, output [7:0] y);
  assign y = a[idx];
endmodule""",
        "concat": """module top(input [3:0] a, b, output [7:0] y);
  assign y[7:4] = {a, b};
endmodule""",
        "cast": """module top(input [3:0] a, output [7:0] y);
  assign y[7:4] = $signed(a);
endmodule""",
    }
    for name, src in cases.items():
        graph = _build(src)
        assert _unmarked_synthesized_bits(graph) == set(), name
        _assert_census_green(graph)


def test_f_g_non_applicable_element_has_no_bit_driver():
    graph = _build("""module top(output [1:0][7:0] p);
  assign p[0] = 8'h5A;
endmodule""")
    assert "top.p[0][0]" not in graph.nodes()
    assert any(d == "top.p[0]" for _s, d, _e in _driver_edges(graph))


def test_f_g_mixed_group_has_one_producer_per_identity():
    graph = _build("""module top(input [3:0] a, b, output [7:0] y);
  assign y[7:4] = a;
  assign y[7:4] = ~b;
endmodule""")
    # Applicable direct copy is typed; the unary arm adds no fabricated bits.
    typed = {(s, d) for s, d, e in _driver_edges(graph) if _marked(e)}
    assert {(f"top.a[{i}]", f"top.y[{i + 4}]") for i in range(4)} <= typed
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


# ---------------------------------------------------------------------------
# F-G-CONNECTION / F-G-BRIDGE-FULL (CONNECTION-only bridge)
# ---------------------------------------------------------------------------

def test_f_g_connection_bridge_stays_connection():
    graph = _build(SRC_PASS)
    bit_conn = [(s, d) for s, d in graph.edges()
                for e in graph.get_edges(s, d)
                if e.kind == EdgeKind.CONNECTION and "[" in s and "[" in d]
    assert any(s.startswith("top.u.y[") for s, _d in bit_conn), bit_conn
    assert _unmarked_synthesized_bits(graph) == set()


SRC_PURE_BUS = """
module sub(input [7:0] a, output [7:0] y);
  assign y = a + 8'h1;
endmodule
module top(input [7:0] a, output [7:0] y);
  sub u(.a(a), .y(y));
endmodule
"""


def test_f_g_bridge_full_narrows_to_connection(monkeypatch):
    monkeypatch.delenv("SVQ_BIT_BRIDGE", raising=False)
    one = _build(SRC_PURE_BUS)
    monkeypatch.setenv("SVQ_BIT_BRIDGE", "full")
    full = _build(SRC_PURE_BUS)
    n_one = len([1 for s, d in one.edges()
                 for e in one.get_edges(s, d) if e.kind == EdgeKind.CONNECTION])
    n_full = len([1 for s, d in full.edges()
                  for e in full.get_edges(s, d) if e.kind == EdgeKind.CONNECTION])
    # P215.4e: record-backed CONNECTION groups own their bit mapping; the
    # legacy env mode may not duplicate/synthesize a second bridge.  Both
    # modes therefore produce the same record-owned edge count, and the mode
    # switch still never re-enables a DRIVER bus bridge.
    assert n_full == n_one
    assert _unmarked_synthesized_bits(full) == set()


# ---------------------------------------------------------------------------
# F-G-CENSUS on the named corpora
# ---------------------------------------------------------------------------

def test_f_g_census_named_corpora():
    cases = [
        _build(filelist=ROOT / "sim/tests/fixtures/golden_mini/filelist.f"),
        _build(filelist=ROOT / "sim/tests/fixtures/scheduler_minimal/filelist.f"),
        _build(filelist=ROOT / "sim/tests/fixtures/generate_forms/filelist.f"),
        _build(src=(ROOT / "sim/tests/fixtures/scope_contract/scope_contract.sv")
               .read_text()),
    ]
    for graph in cases:
        _assert_census_green(graph)
        assert _unmarked_synthesized_bits(graph) == set()


# ---------------------------------------------------------------------------
# F-G-STAGE / F-G-IDEMPOTENT
# ---------------------------------------------------------------------------

def test_f_g_stage_order_has_no_slice_bits():
    tracer = UnifiedTracer(
        sources={"t.sv": "module top(); logic a, b; assign b = a; endmodule"},
        log_level="ERROR")
    tracer.build_graph(use_cache=False)
    stages = tracer._graph_builder.stage_order
    assert len(stages) == 23
    assert "slice_bits" not in stages
    assert "typed_applicability" in stages


def test_f_g_typed_apply_is_idempotent():
    graph = _build("""module top(); logic [7:0] a, b; always_comb b = a; endmodule""")
    before = (graph.number_of_nodes(), graph.number_of_edges())
    assert apply_typed_applicability(graph) == 0
    assert (graph.number_of_nodes(), graph.number_of_edges()) == before


# ---------------------------------------------------------------------------
# F-G-SNAPSHOT — pre-g authority flips to legacy; unmarked bit claim unknown
# ---------------------------------------------------------------------------

def test_f_g_snapshot_pre_g_authority_is_legacy_and_bit_claim_unknown():
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.b", name="b", module="top", kind=NodeKind.SIGNAL, width=(7, 0)))
    graph.add_trace_node(TraceNode(
        id="top.b[0]", name="b[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0), parent="top.b", parent_bit_start=0, parent_bit_end=0,
        bit_range="[0]"))
    # Unmarked legacy-produced bit edge: no typed_parent/typed_applicability.
    graph.add_trace_edge(TraceEdge(
        src="top.b[1]", dst="top.b[0]", kind=EdgeKind.DRIVER))
    apply_snapshot_provenance(graph, {
        "typed_applicability_authority": "p215.3.2f-v2"})
    assert graph.legacy_typed_applicability is True
    assert "top.b[0]" in graph.nodes()
    assert _node_layout_unknown(graph, "top.b[0]") is True

    fresh = SignalGraph()
    apply_snapshot_provenance(fresh, {
        "typed_applicability_authority": TYPED_APPLICABILITY_AUTHORITY})
    assert fresh.legacy_typed_applicability is False


# ---------------------------------------------------------------------------
# F-G-QUERY-DELTA — typed unchanged; non-applicable not inflated
# ---------------------------------------------------------------------------

def test_f_g_query_delta_is_not_inflated():
    applicable = _build("""module top(input [7:0] a, output [7:0] b);
  assign b = a;
endmodule""")
    count, multi, _cond = driver_stats(applicable, "top.b[3]")
    assert count == 1 and multi is False

    refused = _build("""module top(input [15:0] a, output [1:0][7:0] p);
  assign p = a;
endmodule""")
    assert "top.p[0]" not in refused.nodes()
    count, multi, _cond = driver_stats(refused, "top.p")
    assert count == 1 and multi is False


# ---------------------------------------------------------------------------
# Negative controls / dead-producer inventory (N-G1, N-G2, N-G7, N-G8)
# ---------------------------------------------------------------------------

def test_n_g8_dead_parallel_producer_is_gone():
    assert importlib.util.find_spec(
        "sv_query.trace.core.builder.passes.typed_bit_layout") is None


def test_n_g1_g2_legacy_body_is_gone():
    source = inspect.getsource(bit_expansion)
    for token in ("expand_slice_bit_nodes", "_add_driver", "_bus_bit",
                  "_slice_bit", "SVQ_TYPED_DRIVER"):
        assert token not in source, token


def test_n_g7_typed_producer_still_exists():
    graph = _build("""module top(input [7:0] a, output [7:0] b);
  assign b = a;
endmodule""")
    assert any(_marked(e) for _s, _d, e in _driver_edges(graph))


# ---------------------------------------------------------------------------
# P2-4 / N-G3 — a deleted/absent non-applicable bit never verifies
# ---------------------------------------------------------------------------

class _FakeTracer:
    def __init__(self, graph: SignalGraph) -> None:
        self._graph = graph

    def get_graph(self) -> SignalGraph:
        return self._graph

    def trace_fanin(self, signal: str, depth: int | None = None):
        node = self._graph.get_node("top.a[0]")
        return [node] if (signal == "top.p[0][0]" and node is not None) else []


def _resolve_exact(graph: SignalGraph, name: str):
    return (name, "exact") if graph.get_node(name) else (None, "missing")


def _legacy_element_bit_graph(legacy: bool) -> SignalGraph:
    graph = SignalGraph()
    graph.add_trace_node(TraceNode(
        id="top.a", name="a", module="top", kind=NodeKind.SIGNAL, width=(7, 0)))
    graph.add_trace_node(TraceNode(
        id="top.a[0]", name="a[0]", module="top", kind=NodeKind.SIGNAL,
        width=(0, 0), parent="top.a", parent_bit_start=0, parent_bit_end=0,
        bit_range="[0]"))
    graph.add_trace_node(TraceNode(
        id="top.p[0][0]", name="p[0][0]", module="top",
        kind=NodeKind.SIGNAL, width=(0, 0), parent="top.p[0]",
        parent_bit_start=0, parent_bit_end=0, bit_range="[0]"))
    # Unmarked legacy-produced element bit (the deleted producer's output).
    edge = TraceEdge(
        src="top.a[0]", dst="top.p[0][0]", kind=EdgeKind.DRIVER)
    from sv_query.trace.core.semantic.driver_contract import (
        DriverRef,
        ResolvedDriver,
        attach_resolved_driver,
    )
    attach_resolved_driver(edge, ResolvedDriver(
        dst="top.p[0][0]", direct_copy=True,
        refs=(DriverRef(id="top.a[0]", base_id="top.a", width=(0, 0),
                        signed=False, select=("bit", 0, 0)),)))
    graph.add_trace_edge(edge)
    graph.legacy_typed_applicability = legacy
    return graph


def test_p2_4_n_g3_deleted_element_bit_claim_is_unknown_not_verified():
    from sv_query.trace.core.query.verification import verify_driver

    claim = {"type": "driver", "signal": "top.p[0][0]",
             "driver": "top.a[0]"}
    stale = _legacy_element_bit_graph(legacy=True)
    stale_result = verify_driver(
        _FakeTracer(stale), stale, claim, _resolve_exact)
    assert stale_result["status"] == "unknown", stale_result
    assert stale_result["status"] != "verified"

    # Non-legacy control: the same graph WOULD verify, proving the guard (not a
    # missing node) is what flips the stale claim to unknown.
    fresh = _legacy_element_bit_graph(legacy=False)
    fresh_result = verify_driver(
        _FakeTracer(fresh), fresh, claim, _resolve_exact)
    assert fresh_result["status"] == "verified", fresh_result


def test_p2_7_concat_remainder_empty_fanin_cannot_verify():
    from sv_query.trace.core.query.verification import verify_driver

    src = """module top(input logic [3:0] a, output logic [3:0] y);
  assign {y[3], y[2:0]} = {a[3], a[2:0]};
endmodule"""
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    graph = tracer.get_graph()
    # P215.4d R6/M1 supersedes the concat-remainder residual: canonical bits
    # are materialized and the matching claim verifies.
    assert "top.y[1]" in graph.nodes()
    result = verify_driver(tracer, graph, {
        "type": "driver", "signal": "top.y[1]", "driver": "top.a[1]"},
        _resolve_exact)
    assert result["status"] == "verified", result


# ---------------------------------------------------------------------------
# P2-5 — remaining card fixtures
# ---------------------------------------------------------------------------

def test_f_g_nonapp_paramrep_is_coarse_only():
    graph = _build("""module top(input [7:0] a, output [3:0] y);
  localparam int N = 4;
  assign y = {N{a[1]}};
endmodule""")
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


def test_f_g_nonapp_unknown_width_is_coarse_only():
    graph = _build("""module top(input real r, output [7:0] y);
  assign y[3:0] = r;
endmodule""")
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


def test_f_g_nonapp_missing_driver_scope_contract_is_coarse():
    graph = _build(src=(ROOT / "sim/tests/fixtures/scope_contract/scope_contract.sv")
                   .read_text())
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)


def test_f_g_nonapp_taskformal_is_not_claimed_owned():
    graph = _build("""module top(input [7:0] a, output logic [7:0] y);
  task automatic copy(input [7:0] i, output logic [7:0] o);
    o = i;
  endtask
  always_comb copy(a, y);
endmodule""")
    assert _unmarked_synthesized_bits(graph) == set()
    _assert_census_green(graph)

