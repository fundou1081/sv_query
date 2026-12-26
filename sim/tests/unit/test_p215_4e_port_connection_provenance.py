"""P215.4e typed port/instance connection provenance regression tests."""
from __future__ import annotations

import os
import pathlib

from sv_query.cli.core.semantic.trace_common import driver_stats_outcome
from sv_query.trace.core.graph.connection_record import (
    SCHEMA,
    make_connection_record,
    record_from_dict,
)
from sv_query.trace.core.graph.endpoints import BitRef, SignalRef
from sv_query.trace.core.graph.models import SignalGraph, apply_snapshot_provenance
from sv_query.trace.core.query.connection_provenance import connection_unknown
from sv_query.trace.core.query.verification import verify_claim
from sv_query.trace.unified_tracer import UnifiedTracer

PASSTHROUGH = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(input [7:0] ia, output [7:0] oy); sub u(.a(ia),.y(oy)); endmodule"""

CONST = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(); sub u(.a(8'hA5),.y()); endmodule"""

CONCAT = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(input [7:0] p,q, output [7:0] r); sub u(.a({p[3:0],q[3:0]}),.y(r)); endmodule"""

EXPR = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(input [7:0] a,b, output [7:0] y); sub u(.a(a & b),.y(y)); endmodule"""

DYNAMIC = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(input [1:0] idx, input [7:0] arr[0:3], output [7:0] y);
  sub u(.a(arr[idx]),.y(y)); endmodule"""

WIDTH = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(input [3:0] ia, output [7:0] oy); sub u(.a(ia),.y(oy)); endmodule"""

UNCONNECTED = """module sub(input [7:0] a, output [7:0] y); assign y=a; endmodule
module top(); sub u(.a(),.y()); endmodule"""


def _build(src):
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    return tracer, tracer.build_graph(use_cache=False)


def _ids(outcome):
    return [n.id for n in outcome.nodes]


def test_connection_record_schema_roundtrip():
    record = make_connection_record(
        instance_path="top.u", port_name="a", port_node_id="top.u.a",
        direction="input", role="parent_to_port",
        port_layout={"status": "known", "width": [7, 0], "signed": False,
                     "array_count": None, "array_bounds": None},
        parent_endpoint=SignalRef("top.ia"),
        port_endpoint=SignalRef("top.u.a"),
        segments=[{"src_end": BitRef("top.ia[0]", 0),
                   "dst_end": BitRef("top.u.a[0]", 0),
                   "precision": "bit", "literal_bits": None,
                   "element_index": None}],
        source_expr_kind="signal")
    payload = record.to_dict()
    assert payload["schema"] == SCHEMA
    assert payload["record_id"].startswith("conn:")
    assert record_from_dict(payload) == record
    bad = dict(payload)
    bad["record_id"] = "conn:deadbeefdeadbeef"
    try:
        record_from_dict(bad)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("record_id mismatch must raise ValueError")


def test_passthrough_records_and_typed_bit_edges():
    tracer, graph = _build(PASSTHROUGH)
    assert len(graph.connection_records) == 2
    records = {r.port_name: r for r in graph.connection_records.records()}
    assert records["a"].direction == "input"
    assert records["y"].direction == "output"
    for i in (0, 7):
        edge = graph.get_edge(f"top.ia[{i}]", f"top.u.a[{i}]")
        assert edge is not None
        assert edge.precision.value == "bit"
        assert edge.extra["connection_record_id"] == records["a"].record_id
    node = graph.get_node("top.u.a[0]")
    assert node is not None and not (node.extra or {}).get("placeholder")
    assert node.parent == "top.u.a"
    assert driver_stats_outcome(graph, "top.u.a").count == 1
    assert driver_stats_outcome(graph, "top.u.y").count == 1
    assert _ids(tracer.trace_fanin_outcome("top.u.a", depth=1)) == ["top.ia"]


def test_constant_literal_is_canonical_and_exact():
    tracer, graph = _build(CONST)
    assert _ids(tracer.trace_fanin_outcome("top.u.a", depth=1)) == ["8'd165"]
    assert _ids(tracer.trace_fanin_outcome("top.u.a[0]", depth=1)) == ["1'b1"]
    assert driver_stats_outcome(graph, "top.u.a").count == 1


def test_concat_declared_order_mapping():
    tracer, graph = _build(CONCAT)
    assert _ids(tracer.trace_fanin_outcome("top.u.a[0]", depth=1)) == ["top.q[0]"]
    assert _ids(tracer.trace_fanin_outcome("top.u.a[7]", depth=1)) == ["top.p[3]"]
    row = driver_stats_outcome(graph, "top.u.a")
    assert (row.count, row.multi_driver) == (2, True)


def test_unsupported_expression_is_explicit_unknown():
    tracer, graph = _build(EXPR)
    for target in ("top.u.a", "top.u.a[0]"):
        outcome = tracer.trace_fanin_outcome(target, depth=1)
        assert outcome.unknown is not None
        assert outcome.unknown.kind == "port_connection_unresolved"
        assert _ids(outcome) == []
    assert driver_stats_outcome(graph, "top.u.a").unknown.kind == \
        "port_connection_unresolved"


def test_dynamic_select_does_not_fabricate_nodes():
    tracer, graph = _build(DYNAMIC)
    assert "top.arr[?]" not in graph.nodes()
    for target in ("top.u.a", "top.u.a[0]"):
        outcome = tracer.trace_fanin_outcome(target, depth=1)
        assert outcome.unknown is not None
        assert outcome.unknown.kind == "port_connection_unresolved"
    record = next(r for r in graph.connection_records.records()
                  if r.port_name == "a")
    assert record.source_expr_kind == "dynamic_select"
    assert record.bit_map_status == "unresolved_select"
    assert "top.arr" in record.dependencies
    assert "top.idx" in record.dependencies


def test_width_mismatch_whole_exact_bit_unknown():
    tracer, graph = _build(WIDTH)
    whole = tracer.trace_fanin_outcome("top.u.a", depth=1)
    assert whole.unknown is None and _ids(whole) == ["top.ia"]
    bit = tracer.trace_fanin_outcome("top.u.a[0]", depth=1)
    assert bit.unknown is not None
    assert bit.unknown.kind == "port_connection_unresolved"


def test_unconnected_is_explicit_exact_not_unknown():
    tracer, graph = _build(UNCONNECTED)
    outcome = tracer.trace_fanin_outcome("top.u.a", depth=1)
    assert outcome.unknown is None and _ids(outcome) == []
    records = {r.port_name: r for r in graph.connection_records.records()}
    assert records["a"].is_unconnected
    assert records["y"].is_unconnected


def test_duplicate_conflicting_records_are_unknown():
    _tracer, graph = _build(PASSTHROUGH)
    original = graph.connection_records.for_port("top.u", "a")[0]
    conflicting = make_connection_record(
        instance_path="top.u", port_name="a", port_node_id="top.u.a",
        direction="input", role="parent_to_port",
        port_layout=original.port_layout,
        parent_endpoint=SignalRef("top.other"),
        port_endpoint=SignalRef("top.u.a"),
        source_expr_kind="signal")
    graph.connection_records.add(conflicting)
    assert graph.connection_records.is_conflict("top.u", "a")
    unknown = connection_unknown(graph, "top.u.a")
    assert unknown is not None and unknown.kind == "port_connection_unresolved"
    assert original.record_id in unknown.dependencies
    assert conflicting.record_id in unknown.dependencies


def test_legacy_snapshot_is_explicit_unknown():
    _tracer, graph = _build(PASSTHROUGH)
    data = graph.to_dict()
    # Old 1.0 payload: no connection table/marker.
    data.pop("connection_records", None)
    data.pop("connection_provenance_authority", None)
    loaded = SignalGraph.from_dict(data)
    apply_snapshot_provenance(loaded, data)
    assert loaded.legacy_connection_provenance is True
    unknown = connection_unknown(loaded, "top.u.a")
    assert unknown is not None
    assert unknown.kind == "legacy_snapshot_exactness_layout"


IFACE_FIXTURE = os.path.join(
    os.path.dirname(__file__), "..", "fixtures", "json_contract", "iface.sv")

UNPACKED = """module sub(input logic [7:0] a[0:3], output logic [7:0] y[0:3]);
  assign y[0] = a[0];
endmodule
module top(input logic [7:0] ia[0:3], output logic [7:0] oy[0:3]);
  sub u(.a(ia), .y(oy));
endmodule"""


def _build_file(path):
    source = pathlib.Path(path).read_text(encoding="utf-8")
    tracer = UnifiedTracer(sources={"f.sv": source}, log_level="ERROR")
    return tracer, tracer.build_graph(use_cache=False)


def test_iface_whole_port_record_and_unknown_boundary():
    tracer, graph = _build_file(IFACE_FIXTURE)
    record = next(r for r in graph.connection_records.records()
                  if r.port_name == "m")
    assert record.direction == "interface"
    assert record.role == "interface_link"
    assert record.source_expr_kind == "interface"
    node = graph.get_node("top.u_prod.m")
    assert node is not None and node.extra.get("direction") == "interface"
    outcome = tracer.trace_fanin_outcome("top.u_prod.m", depth=1)
    assert outcome.unknown is not None
    assert outcome.unknown.kind == "unknown_layout"
    assert outcome.nodes == ()


def test_unpacked_array_element_edges_and_stats():
    tracer, graph = _build(UNPACKED)
    assert graph.get_edge("top.ia[0]", "top.u.a[0]") is not None
    assert graph.get_edge("top.u.y[0]", "top.oy[0]") is not None
    base = graph.get_node("top.u.a")
    assert base.extra.get("array_bounds") == {
        "lower": 0, "upper": 3, "count": 4, "direction": "ascending"}
    assert [n.id for n in tracer.trace_fanin_outcome("top.oy[0]", depth=1).nodes] \
        == ["top.u.y[0]"]
    assert driver_stats_outcome(graph, "top.u.y").count == 1


def test_depth_parity_exact_and_unresolved():
    tracer, _g = _build(PASSTHROUGH)
    for target in ("top.u.a", "top.u.y"):
        depth1 = tracer.trace_fanin_outcome(target, depth=1)
        default = tracer.trace_fanin_outcome(target, depth=None)
        assert depth1.unknown is None and default.unknown is None
        assert {n.id for n in depth1.nodes} <= {n.id for n in default.nodes}
    expr_tracer, _e = _build(EXPR)
    for depth in (1, None):
        out = expr_tracer.trace_fanin_outcome("top.u.a", depth=depth)
        assert out.nodes == ()
        assert out.unknown is not None
        assert out.unknown.kind == "port_connection_unresolved"


IFACE_B = """interface bus_if;
  logic [7:0] addr;
  logic [7:0] data;
  modport writer(output addr, input data);
  modport slave(input addr, output data);
endinterface
module writer(bus_if.writer b, input [7:0] a);
  assign b.addr = a;
endmodule
module slave(bus_if.slave b);
endmodule
module top(input [7:0] a);
  bus_if bf();
  writer u_w(.b(bf), .a(a));
  slave u_s(.b(bf));
endmodule"""


def test_iface_modport_fixture_a():
    import pathlib
    _tracer, graph = _build_file(pathlib.Path(IFACE_FIXTURE))
    assert graph.get_node("top.u_prod.m.data").modport_dir == "output"
    assert graph.get_node("top.u_prod.m.valid").modport_dir == "output"
    assert graph.get_node("top.u_prod.m.clk").modport_dir == "input"
    assert graph.get_node("producer.m.clk").modport_dir == "input"
    assert graph.get_node("producer.m.data").modport_dir == "output"
    assert graph.get_node("producer.m.valid").modport_dir == "output"
    assert graph.get_node("top.u_if.data").modport_dir is None
    assert graph.get_node("top.u_if.valid").modport_dir is None
    member_records = {r.port_name: r for r in graph.connection_records.records()
                      if r.port_name.startswith("m.")}
    assert member_records["m.data"].direction == "output"
    assert member_records["m.valid"].direction == "output"
    assert member_records["m.clk"].direction == "input"
    assert all(r.role == "interface_link" for r in member_records.values())


def test_iface_modport_fixture_b():
    tracer, graph = _build(IFACE_B)
    assert graph.get_node("top.u_w.b").extra.get("direction") == "interface"
    assert graph.get_node("top.u_s.b").extra.get("direction") == "interface"
    assert graph.get_node("top.u_w.b.addr").modport_dir == "output"
    assert graph.get_node("top.u_s.b.addr").modport_dir == "input"
    assert graph.get_node("top.u_s.b.data").modport_dir == "output"
    assert graph.get_node("top.bf.addr").modport_dir is None
    assert graph.get_node("top.bf.data").modport_dir is None
    records = [r for r in graph.connection_records.records()
               if "." in r.port_name and r.role == "interface_link"]
    assert records


PARTSEL_MISMATCH = """module sub(input [7:0] a, output [7:0] y);
  assign y = a;
endmodule
module top(input [7:0] p, output [7:0] r);
  sub u(.a(p[3:0]), .y(r));
endmodule"""

CONCAT_MISMATCH = """module sub(input [7:0] a, output [7:0] y);
  assign y = a;
endmodule
module top(input [3:0] p, output [7:0] r);
  sub u(.a({p[3:0]}), .y(r));
endmodule"""


def test_width_mismatch_part_select_and_concat_are_unknown_bits():
    tracer, _g = _build(PARTSEL_MISMATCH)
    whole = tracer.trace_fanin_outcome("top.u.a", depth=1)
    assert whole.unknown is None
    bit = tracer.trace_fanin_outcome("top.u.a[4]", depth=1)
    assert bit.unknown is not None
    assert bit.unknown.kind == "port_connection_unresolved"
    assert bit.nodes == ()

    tracer, graph = _build(CONCAT_MISMATCH)
    assert tracer.trace_fanin_outcome("top.u.a", depth=1).unknown.kind == \
        "port_connection_unresolved"
    assert driver_stats_outcome(graph, "top.u.a").unknown.kind == \
        "port_connection_unresolved"


def test_width_mismatch_whole_stats_match_fanin():
    tracer, graph = _build(WIDTH)
    fanin = tracer.trace_fanin_outcome("top.u.a", depth=1)
    stats = driver_stats_outcome(graph, "top.u.a")
    assert [n.id for n in fanin.nodes] == ["top.ia"]
    assert stats.count == 1
    assert stats.unknown is None


def test_missing_record_covers_bit_and_descendant_descendants():
    from sv_query.trace.core.graph.connection_record import ConnectionRecordTable
    _tracer, graph = _build(PASSTHROUGH)
    graph._connection_records = ConnectionRecordTable()
    for target in ("top.u.a", "top.u.a[3]", "top.u.y[3]", "top.u.a.x"):
        unknown = connection_unknown(graph, target)
        assert unknown is not None, target
        assert unknown.kind == "port_connection_unresolved"
    assert connection_unknown(graph, "top.ia") is None
    assert connection_unknown(graph, "top.ia[3]") is None


def test_iface_member_edges_are_typed_and_h2_claims_exact():
    import pathlib
    _tracer, graph = _build_file(pathlib.Path(IFACE_FIXTURE))
    coarse = graph.get_edge("top.u_prod.m.data", "top.u_if.data")
    assert coarse is not None and coarse.src_end is not None
    assert coarse.precision is not None
    bit = graph.get_edge("top.u_prod.m.data[0]", "top.u_if.data[0]")
    assert bit is not None and bit.src_end is not None and bit.dst_end is not None

    tracer, graph = _build(IFACE_B)
    driver = verify_claim(tracer, {"type": "driver", "signal": "top.bf.addr",
                                   "driver": "top.u_w.b.addr"}, None)
    assert driver["status"] == "verified"
    bit_claim = verify_claim(tracer, {"type": "bit", "source": "top.u_w.a[0]",
                                      "target": "top.bf.addr[0]"}, None)
    assert bit_claim["status"] == "contradicted"


REF_FIXTURE = """module sub(ref logic [7:0] rr, input logic [7:0] ii,
                     output logic [7:0] oo, inout wire io);
  assign oo = rr + ii + io;
endmodule
module top(input logic [7:0] a, output logic [7:0] y);
  logic [7:0] w2;
  wire [7:0] wn;
  sub u(.rr(w2), .ii(a), .oo(y), .io(wn));
endmodule"""


def test_direction_closed_enum_consumers():
    import sv_query.cli.core.semantic.ports as ports

    tracer, graph = _build(REF_FIXTURE)
    expected = {"top.u.rr": "ref", "top.u.ii": "input",
                "top.u.oo": "output", "top.u.io": "inout"}
    for node_id, direction in expected.items():
        node = graph.get_node(node_id)
        assert (node.extra or {}).get("direction") == direction
        assert ports._port_direction(graph, node, {}) == direction
    mig = tracer.get_module_graph()
    inst = mig.get_instance("top.u")
    assert {name: p.direction for name, p in inst.ports.items()} == {
        "rr": "ref", "ii": "input", "oo": "output", "io": "inout"}


def test_from_dict_duplicate_record_id_raises():
    _tracer, graph = _build(PASSTHROUGH)
    data = graph.to_dict()
    duplicated = data["connection_records"][0]
    data["connection_records"] = list(data["connection_records"]) + [dict(duplicated)]
    try:
        SignalGraph.from_dict(data)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("duplicate identical record_id must raise ValueError")


def test_profile_driver_count_matches_stats():
    from sv_query.cli.core.semantic.trace_profile import _profile_signal

    tracer, graph = _build(WIDTH)
    row = _profile_signal(tracer, graph, "top.u.a")
    stats = driver_stats_outcome(graph, "top.u.a")
    assert row["driver_count"] == stats.count == 1
    assert row["precision"] != "unknown"


UNPACKED_NONZERO = """module sub(input logic [7:0] a[2:5], output logic [7:0] y[2:5]);
  assign y[2] = a[2];
endmodule
module top(input logic [7:0] ia[2:5], output logic [7:0] oy[2:5]);
  sub u(.a(ia), .y(oy));
endmodule"""


def test_unpacked_nonzero_array_bounds_recorded():
    _tracer, graph = _build(UNPACKED_NONZERO)
    for port_name in ("a", "y"):
        record = next(r for r in graph.connection_records.records()
                      if r.port_name == port_name)
        expected = {"lower": 2, "upper": 5, "count": 4, "direction": "ascending",
                    "index": None}
        assert record.array == expected
        assert record.port_layout.get("array_bounds") == expected
