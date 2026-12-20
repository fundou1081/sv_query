"""P215.4d Phase 0A — shared metadata/snapshot/legacy prerequisites.

Covers the metadata-writer precedence table (§3.6), the R11 semantic-candidate
legacy-element predicate, the additive 4d snapshot fact-family markers and
loader guards, and the one new closed legacy reason kind.
"""
from __future__ import annotations

import json

from sv_query.trace.core.graph.models import (
    ARRAY_ELEMENT_AUTHORITY,
    BRIDGE_LAYOUT_AUTHORITY,
    CONCAT_LAYOUT_AUTHORITY,
    DRIVER_CONTRACT_AUTHORITY,
    ELEMENT_LAYOUT_AUTHORITY,
    EXPRESSION_LAYOUT_AUTHORITY,
    PORT_LAYOUT_AUTHORITY,
    PROCEDURAL_LAYOUT_AUTHORITY,
    TYPED_APPLICABILITY_AUTHORITY,
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
    apply_snapshot_provenance,
)
from sv_query.trace.core.query import query_provenance as qp
from sv_query.trace.core.query.signal import SignalTracer
from sv_query.trace.core.semantic.layout_resolver import (
    LAYOUT_SOURCE,
    LAYOUT_SOURCE_SEMANTIC,
    LAYOUT_SOURCE_UNKNOWN,
    apply_ref_layout,
)
from sv_query.trace.core.semantic.scope_resolver import RefMeta
from sv_query.trace.core.snapshot_manager import SnapshotManager
from sv_query.trace.unified_tracer import UnifiedTracer


def _node(node_id: str, *, width=(7, 0), extra=None, kind=NodeKind.SIGNAL):
    return TraceNode(id=node_id, name=node_id.rsplit(".", 1)[-1],
                     module=node_id.rsplit(".", 1)[0] if "." in node_id else "",
                     kind=kind, width=width, extra=dict(extra or {}))


def _graph_with(*nodes, edges=()) -> SignalGraph:
    graph = SignalGraph()
    for node in nodes:
        graph.add_trace_node(node)
    for edge in edges:
        graph.add_trace_edge(edge)
    return graph


# ---------------------------------------------------------------------------
# Metadata-writer precedence (§3.6)
# ---------------------------------------------------------------------------

def test_writer_explicit_unknown_stays_unknown():
    node = _node("top.p", width=None, extra={LAYOUT_SOURCE: LAYOUT_SOURCE_UNKNOWN})
    apply_ref_layout(node, RefMeta(id="top.p", width=(7, 0), signed=False))
    assert node.width is None
    assert node.extra[LAYOUT_SOURCE] == LAYOUT_SOURCE_UNKNOWN


def test_writer_width_none_preserves_complete_typed_member():
    node = _node("top.p.a", width=(7, 0), extra={"packed_member": True})
    apply_ref_layout(node, RefMeta(id="top.p.a", width=None))
    assert node.width == (7, 0)
    assert LAYOUT_SOURCE not in node.extra


def test_writer_fills_placeholder_with_known_semantic():
    node = _node("top.p.a", width=None)
    apply_ref_layout(node, RefMeta(id="top.p.a", width=(3, 0), signed=False))
    assert node.width == (3, 0)
    assert node.extra[LAYOUT_SOURCE] == LAYOUT_SOURCE_SEMANTIC


def test_writer_fills_legacy_placeholder_with_known_semantic():
    node = _node("top.p.a", width=(1, 0))
    apply_ref_layout(node, RefMeta(id="top.p.a", width=(3, 0), signed=False))
    assert node.width == (3, 0)


def test_writer_keeps_known_against_conflicting_known():
    node = _node("top.p.a", width=(7, 0))
    apply_ref_layout(node, RefMeta(id="top.p.a", width=(3, 0), signed=False))
    assert node.width == (7, 0)


def test_writer_width_none_preserves_existing_known_without_typed_extra():
    node = _node("top.p.a", width=(7, 0))
    apply_ref_layout(node, RefMeta(id="top.p.a", width=None))
    assert node.width == (7, 0)
    assert LAYOUT_SOURCE not in node.extra


def test_writer_materializes_absent_parent_as_explicit_unknown():
    result_nodes = []

    def ensure(node_id, _meta):
        node = _node(node_id, width=None)
        result_nodes.append(node)
        return node

    parent_meta = RefMeta(id="top.p", width=None)
    meta = RefMeta(id="top.p.a", width=(3, 0), signed=False,
                   base_id="top.p", parents=(parent_meta,))
    node = _node("top.p.a", width=None)
    apply_ref_layout(node, meta, ensure_node=ensure)
    assert node.width == (3, 0)
    assert result_nodes
    parent = result_nodes[0]
    assert parent.width is None
    assert parent.extra[LAYOUT_SOURCE] == LAYOUT_SOURCE_UNKNOWN


# ---------------------------------------------------------------------------
# R11 — semantic candidate skips its own ref.select legacy check
# ---------------------------------------------------------------------------

class _Ref:
    def __init__(self, ref_id, select=None):
        self.id = ref_id
        self.select = select


def test_legacy_element_pred_semantic_candidate_skipped():
    node = _node("top.m[0]", width=(3, 0),
                 extra={LAYOUT_SOURCE: LAYOUT_SOURCE_SEMANTIC,
                        "array_element": True})
    graph = _graph_with(node)
    graph.legacy_element_layout = True
    select = ("element", 0, 0)
    assert qp._legacy_element_pred(graph, "top.m[0]", _Ref("top.m[0]", select)) is False
    assert qp.evaluate_legacy_unknown(graph, "top.m[0]",
                                      _Ref("top.m[0]", select)) is None


def test_legacy_element_pred_nonsemantic_still_legacy():
    node = _node("top.m[0]", width=(3, 0),
                 extra={"array_element": True, "layout_source": "declaration"})
    graph = _graph_with(node)
    graph.legacy_element_layout = True
    assert qp._legacy_element_pred(graph, "top.m[0]", None) is True
    unknown = qp.evaluate_legacy_unknown(graph, "top.m[0]")
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_element_layout"


def test_legacy_element_pred_select_only_candidate():
    graph = _graph_with()
    graph.legacy_element_layout = True
    ref = _Ref("top.unknown[2]", ("bit", 2, 2))
    assert qp._legacy_element_pred(graph, None, ref) is True


# ---------------------------------------------------------------------------
# New closed legacy kind + 4d fact-family predicates
# ---------------------------------------------------------------------------

def test_new_legacy_kind_closed_enum_and_rank():
    assert "legacy_snapshot_exactness_layout" in qp.REASON_TEXT
    assert "legacy_snapshot_exactness_layout" in qp.NEW_QUERY_UNKNOWN_KINDS
    assert qp.REASON_RANK["legacy_snapshot_typed_applicability"] < \
        qp.REASON_RANK["legacy_snapshot_exactness_layout"]
    assert qp.REASON_RANK["legacy_snapshot_exactness_layout"] < \
        qp.REASON_RANK["bit_node_missing"]


def test_legacy_array_pred_and_unknown():
    node = _node("top.mem[0]", width=(31, 0),
                 extra={"array_element": True, "is_array": False})
    graph = _graph_with(node)
    graph.legacy_array_element_layout = True
    unknown = qp.evaluate_legacy_unknown(graph, "top.mem[0]")
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_legacy_driver_pred_contractless_edge():
    src = _node("top.a")
    dst = _node("top.w")
    graph = _graph_with(src, dst, edges=[TraceEdge(
        src="top.a", dst="top.w", kind=EdgeKind.DRIVER, assign_type="continuous")])
    graph.legacy_driver_contract_layout = True
    unknown = qp.evaluate_legacy_unknown(graph, "top.w")
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_legacy_concat_pred_concat_assignment():
    lhs = _node("top.h", width=(15, 8))
    graph = _graph_with(lhs)
    graph.legacy_concat_layout = True
    # No concat evidence at all -> not flagged.
    assert qp.evaluate_legacy_unknown(graph, "top.h") is None
    lhs.extra["concat_layout"] = True
    unknown = qp.evaluate_legacy_unknown(graph, "top.h")
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_unrelated_target_outside_families_stays_exact():
    node = _node("top.plain", width=(7, 0))
    graph = _graph_with(node)
    graph.legacy_concat_layout = True
    graph.legacy_bridge_layout = True
    graph.legacy_array_element_layout = True
    graph.legacy_driver_contract_layout = True
    assert qp.evaluate_legacy_unknown(graph, "top.plain") is None


# ---------------------------------------------------------------------------
# Snapshot marker machinery / loader guard / phase gating
# ---------------------------------------------------------------------------

def _fresh_graph() -> SignalGraph:
    return _graph_with(_node("top.a"), _node("top.b"))


def test_fresh_graph_stamps_all_family_markers():
    graph = _fresh_graph()
    assert graph.concat_layout_authority == CONCAT_LAYOUT_AUTHORITY
    assert graph.bridge_layout_authority == BRIDGE_LAYOUT_AUTHORITY
    assert graph.array_element_authority == ARRAY_ELEMENT_AUTHORITY
    assert graph.driver_contract_authority == DRIVER_CONTRACT_AUTHORITY
    assert not any((graph.legacy_concat_layout, graph.legacy_bridge_layout,
                    graph.legacy_array_element_layout,
                    graph.legacy_driver_contract_layout))


def test_loader_marks_missing_and_future_markers_legacy():
    graph = _fresh_graph()
    apply_snapshot_provenance(graph, {"concat_layout_authority": CONCAT_LAYOUT_AUTHORITY})
    assert graph.legacy_concat_layout is False
    assert graph.legacy_bridge_layout is True
    assert graph.legacy_array_element_layout is True
    assert graph.legacy_driver_contract_layout is True
    apply_snapshot_provenance(
        graph, {"concat_layout_authority": "p215.4d-concat-v999"})
    assert graph.legacy_concat_layout is True


def test_phase_gated_marker_omitted_when_not_produced(tmp_path):
    graph = _fresh_graph()
    # Simulate a phase-0A/1 snapshot: the family is not yet produced.
    graph.concat_layout_authority = None
    manager = SnapshotManager(str(tmp_path))
    payload = graph.to_dict()
    payload.pop("concat_layout_authority", None)
    manager.save("phase0a", payload, files=["t.sv"],
                 concat_layout_authority=graph.concat_layout_authority,
                 bridge_layout_authority=graph.bridge_layout_authority,
                 array_element_authority=graph.array_element_authority,
                 driver_contract_authority=graph.driver_contract_authority)
    data = manager.load("phase0a")
    assert "concat_layout_authority" not in data
    assert "bridge_layout_authority" in data
    restored = SignalGraph.from_dict(data)
    apply_snapshot_provenance(restored, data)
    assert restored.legacy_concat_layout is True
    assert restored.legacy_bridge_layout is False


# ---------------------------------------------------------------------------
# R8 per-ref DriverRef metadata (hierarchical / interface)
# ---------------------------------------------------------------------------

def _refs_for(graph, dst):
    from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
    out = []
    for src in graph.predecessors(dst):
        for edge in graph.get_edges(src, dst):
            driver = get_resolved_driver(edge)
            if driver is not None:
                out.extend(driver.refs)
    return out


def test_hierarchical_ref_metadata_complete():
    from sv_query.trace.unified_tracer import UnifiedTracer
    src = """module sub(output logic [7:0] q); assign q = 8'h12; endmodule
module top(output logic [7:0] y);
  logic [7:0] q; sub u(.q(q)); assign y = u.q;
endmodule
"""
    graph = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    refs = _refs_for(graph, "top.y")
    assert refs
    assert refs[0].id == "top.u.q"
    assert refs[0].width == (7, 0)
    assert refs[0].signed is False


def test_interface_member_ref_metadata_complete():
    from sv_query.trace.unified_tracer import UnifiedTracer
    src = """interface bus_if; logic [7:0] data; endinterface
module top(bus_if bus, output logic [7:0] y);
  assign y = bus.data;
endmodule
"""
    graph = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    refs = _refs_for(graph, "top.y")
    assert refs
    assert refs[0].id == "top.bus.data"
    assert refs[0].width == (7, 0)


def test_snapshot_roundtrip_preserves_markers(tmp_path):
    graph = _fresh_graph()
    manager = SnapshotManager(str(tmp_path))
    manager.save("fresh", graph.to_dict(), files=["t.sv"],
                 concat_layout_authority=graph.concat_layout_authority,
                 bridge_layout_authority=graph.bridge_layout_authority,
                 array_element_authority=graph.array_element_authority,
                 driver_contract_authority=graph.driver_contract_authority)
    data = manager.load("fresh")
    for key, value in (
            ("concat_layout_authority", CONCAT_LAYOUT_AUTHORITY),
            ("bridge_layout_authority", BRIDGE_LAYOUT_AUTHORITY),
            ("array_element_authority", ARRAY_ELEMENT_AUTHORITY),
            ("driver_contract_authority", DRIVER_CONTRACT_AUTHORITY)):
        assert data[key] == value
    restored = SignalGraph.from_dict(data)
    apply_snapshot_provenance(restored, data)
    assert not any((restored.legacy_concat_layout, restored.legacy_bridge_layout,
                    restored.legacy_array_element_layout,
                    restored.legacy_driver_contract_layout))
    # The new kind is part of the serialized JSON contract.
    assert json.loads(json.dumps(data))["version"] == "2.0"


# ---------------------------------------------------------------------------
# Real old-4c snapshot fixtures per 4d fact family (P1-1/P2-4)
# ---------------------------------------------------------------------------



def _old_payload(src: str) -> dict:
    graph = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    payload = graph.to_dict()
    # Simulate an old 4c snapshot: to_dict is now self-describing (P215.5), so
    # strip the 4d family markers to keep them legacy-unknown.
    for key in ("concat_layout_authority", "bridge_layout_authority",
                "array_element_authority", "driver_contract_authority"):
        payload.pop(key, None)
    payload.update({
        "port_layout_authority": PORT_LAYOUT_AUTHORITY,
        "element_layout_authority": ELEMENT_LAYOUT_AUTHORITY,
        "expression_layout_authority": EXPRESSION_LAYOUT_AUTHORITY,
        "procedural_layout_authority": PROCEDURAL_LAYOUT_AUTHORITY,
        "typed_applicability_authority": TYPED_APPLICABILITY_AUTHORITY,
    })
    return payload


def _load_old(payload: dict) -> SignalGraph:
    graph = SignalGraph.from_dict(payload)
    apply_snapshot_provenance(graph, payload)
    return graph


def _legacy_kind(graph, target):
    out = SignalTracer(graph).trace_fanin_outcome(target)
    return out.nodes, out.unknown


def test_old_4c_snapshot_net_init_const_is_legacy_unknown():
    payload = _old_payload("module top; wire [7:0] w = 8'hAA; assign y = w; endmodule")
    # Simulate a 4c payload: no 4d net-init literal edge/bit nodes.
    payload["edges"] = [e for e in payload["edges"]
                        if not (e.get("src") == "8'd170" or e.get("dst") == "top.w")]
    payload["nodes"] = [n for n in payload["nodes"]
                        if n.get("id") not in ("8'd170", "1'b0", "1'b1")
                        and not str(n.get("id", "")).startswith("top.w[")]
    graph = _load_old(payload)
    assert graph.legacy_driver_contract_layout is True
    nodes, unknown = _legacy_kind(graph, "top.w")
    assert nodes == ()
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_old_4c_snapshot_concat_is_legacy_unknown():
    payload = _old_payload(
        "module top(input logic [3:0] c, output logic [15:8] h);"
        " assign h = {c, 4'hA}; endmodule")
    graph = _load_old(payload)
    nodes, unknown = _legacy_kind(graph, "top.h")
    assert nodes == ()
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_old_4c_snapshot_bridge_is_legacy_unknown():
    payload = _old_payload(
        "module sub(input logic [3:0] a, output logic [3:0] y); assign y=a; endmodule"
        " module top(input logic [3:0] a, output logic [7:0] y);"
        " sub u(.a(a), .y(y[7:4])); endmodule")
    for node in payload["nodes"]:
        if node.get("id") == "top.y[4]":
            node["width"] = None
            node.setdefault("extra", {})["placeholder"] = True
    graph = _load_old(payload)
    nodes, unknown = _legacy_kind(graph, "top.y[4]")
    assert nodes == ()
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


def test_old_4c_snapshot_array_is_legacy_unknown():
    payload = _old_payload(
        "module sub(output logic [31:0] o[0:3]); assign o[0]=32'h1; endmodule"
        " module top(output logic [31:0] mem[0:3]); sub u(.o(mem)); endmodule")
    graph = _load_old(payload)
    nodes, unknown = _legacy_kind(graph, "top.mem[0]")
    assert nodes == ()
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"
