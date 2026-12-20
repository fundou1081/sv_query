"""P215.3.3d — port declaration layout authority and explicit unknown.

Covers the r3 variant matrix: scalar/vector/signed/ascending/multidim/unpacked/
ascending-unpacked/interface/real/string ports, instance-port agreement,
bit-select parent, parameterized instances, extra-width mirroring, DriverRef
agreement, map-miss/map-incomplete containment, snapshot/cache provenance and
the port-node census.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from sv_query.graph_session import GraphSession
from sv_query.trace.core.compiler import SVCompiler
from sv_query.trace.core.connection_extractor import ConnectionExtractor
from sv_query.trace.core.graph.models import (
    PORT_LAYOUT_AUTHORITY,
    EdgeKind,
    NodeKind,
    SignalGraph,
    TraceNode,
)
from sv_query.trace.core.query.verification import _node_layout_authority_unknown
from sv_query.trace.core.semantic.driver_contract import get_resolved_driver
from sv_query.trace.core.semantic.layout_resolver import (
    STATUS_DECLARED_MISSING,
    STATUS_MAP_INCOMPLETE,
    PortLayout,
    apply_port_layout,
    declared_port_ids,
    port_layout,
    signal_symbols_state,
)
from sv_query.trace.core.semantic_adapter import SemanticAdapter
from sv_query.trace.core.snapshot_manager import SnapshotManager
from sv_query.trace.unified_tracer import UnifiedTracer


def _graph(src: str):
    return UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)


def _adapter_and_top(src: str):
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    top = next(m for m in adapter.get_modules()
               if str(getattr(m, "name", "")) == "top")
    return adapter, top


def _port_nodes(graph):
    return {nid: graph.get_node(nid) for nid in graph.nodes()
            if graph.get_node(nid).is_port}


def _driver_edges(graph, src, dst):
    return [e for e in graph.get_edges(src, dst)
            if e.kind is EdgeKind.DRIVER]


def _resolve_exact(graph, name):
    return (name, "exact") if graph.get_node(name) else (None, "missing")


def _verify_driver_claim(tracer, claim):
    from sv_query.trace.core.query.verification import verify_driver

    return verify_driver(tracer, tracer.get_graph(), claim, _resolve_exact)


# ---------------------------------------------------------------------------
# Positive known shapes (top and instance)
# ---------------------------------------------------------------------------

def test_p_scalar_vector_signed_top_and_instance():
    src = """module sub(input logic s, input signed [5:0] sg,
                       output logic [3:0] o);
  assign o = s ? sg[3:0] : 4'h0;
endmodule
module top(input logic ts, output logic [3:0] to);
  logic signed [5:0] w;
  sub u(.s(ts), .sg(w), .o(to));
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.u.s").width == (0, 0)
    assert graph.get_node("top.u.s").is_signed is False
    assert graph.get_node("top.u.sg").width == (5, 0)
    assert graph.get_node("top.u.sg").is_signed is True
    assert graph.get_node("top.u.o").width == (3, 0)
    assert graph.get_node("top.u.o").is_signed is False


def test_p_ascending_and_multidim_preserved_flattened():
    src = """module sub(input [0:7] asc, inout [1:0][7:0] md); endmodule
module top(input [0:7] asc, inout [1:0][7:0] md);
  wire [0:7] w_asc;
  wire [1:0][7:0] w_md;
  sub u(.asc(w_asc), .md(w_md));
endmodule"""
    graph = _graph(src)
    for nid in ("top.asc", "top.u.asc"):
        assert graph.get_node(nid).width == (0, 7), nid
    for nid in ("top.md", "top.u.md"):
        assert graph.get_node(nid).width == (15, 0), nid
    assert graph.get_node("top.u.md").extra["width"] == (15, 0)


def test_p_unpacked_and_ascending_unpacked_element_layout():
    src = """module top(input logic [7:0] up [0:3],
                       input logic [0:7] asc_up [0:3]);
  logic [7:0] y;
  logic [0:7] z;
  assign y = up[1];
  assign z = asc_up[1];
endmodule"""
    graph = _graph(src)
    base = graph.get_node("top.up")
    assert base.width == (7, 0)
    assert base.extra.get("is_array") is True
    asc = graph.get_node("top.asc_up")
    assert asc.width == (0, 7)
    assert graph.get_node("top.up[1]").width == (7, 0)
    assert graph.get_node("top.asc_up[1]").width == (0, 7)

    # P2-1: instance port extra is authoritative (pre-change: (3,0) array count).
    inst = _graph("""module sub(input logic [7:0] up [0:3]); endmodule
module top(); logic [7:0] w [0:3]; sub u(.up(w)); endmodule""")
    node = inst.get_node("top.u.up")
    assert node.width == (7, 0)
    assert node.extra["width"] == (7, 0)
    assert node.extra.get("is_array") is True


def test_p_real_shortreal_string_are_explicit_unknown():
    src = """module top(input real r, output real rr,
                       input string s, input shortreal sr);
  assign rr = r;
endmodule"""
    graph = _graph(src)
    for nid in ("top.r", "top.rr", "top.s", "top.sr"):
        node = graph.get_node(nid)
        assert node.is_port
        assert node.width is None, nid
        assert node.is_signed is None, nid
    for edge in _driver_edges(graph, "top.r", "top.rr"):
        driver = get_resolved_driver(edge)
        assert driver is not None
        assert driver.dst_ref is not None and driver.dst_ref.width is None
        src = next(ref for ref in driver.refs if ref.id == "top.r")
        assert src.width is None and src.signed is None

    # instance unknown port mirrors width None into extra
    inst = _graph("""module sub(input real r); endmodule
module top(); logic [7:0] x; sub u(.r(x)); assign x = 8'h0; endmodule""")
    assert inst.get_node("top.u.r").width is None
    assert inst.get_node("top.u.r").extra["width"] is None


# ---------------------------------------------------------------------------
# Interface whole/member/array and connection endpoints
# ---------------------------------------------------------------------------

def test_p_iface_whole_member_and_array():
    src = """interface my_if;
  logic [7:0] p;
  logic [7:0] q;
  modport slave(input p, output q);
endinterface
module sub(my_if.slave ifp);
  assign ifp.q = ifp.p;
endmodule
module top(my_if.slave ifp, my_if ifa[2]);
  sub u(.ifp(ifp));
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.ifp").is_port
    assert graph.get_node("top.ifp").width is None
    # interface-port member is not a port and resolves through the member key.
    member = graph.get_node("top.ifp.p")
    assert member is not None and not member.is_port
    assert member.width == (7, 0)
    # module-definition member placeholder uses the explicit member key.
    placeholder = graph.get_node("sub.ifp.p")
    assert placeholder is not None and not placeholder.is_port
    assert placeholder.width == (7, 0)
    # whole interface-port array stays explicit unknown.
    whole = graph.get_node("top.ifa")
    assert whole is not None and whole.is_port and whole.width is None


def test_p_scalar_parent_not_widened_and_bitsel_parent():
    src = """module sub(input logic p, output logic [3:0] y);
  assign y = p[3:0];
endmodule
module top();
  logic s;
  logic [7:0] w;
  logic [3:0] y;
  sub u(.p(s), .y(y));
  assign w[3:0] = '0;
endmodule"""
    graph = _graph(src)
    # instance scalar port keeps its declaration layout (no neighbour widening)
    assert graph.get_node("top.u.p").width == (0, 0)
    # select never widens the port parent
    assert graph.get_node("top.u.p[3:0]").width == (3, 0)
    assert graph.get_node("top.u.p").width == (0, 0)


def test_p_asc_cli_presentation_width():
    from sv_query.cli.core.semantic.trace_common import _node_to_dict

    asc = TraceNode(id="top.asc", name="asc", module="top",
                    kind=NodeKind.SIGNAL, width=(0, 7))
    desc = TraceNode(id="top.desc", name="desc", module="top",
                     kind=NodeKind.SIGNAL, width=(7, 0))
    scalar = TraceNode(id="top.s", name="s", module="top",
                       kind=NodeKind.SIGNAL, width=(0, 0))
    assert _node_to_dict(asc)["width"] == 8
    assert _node_to_dict(desc)["width"] == 8
    assert _node_to_dict(scalar)["width"] == 1
    # layout stays ascending; only presentation width normalizes.
    assert asc.width == (0, 7)


def test_p_param_and_param_range_per_instance():
    src = """module sub #(parameter int W = 8) (input logic [W-1:0] a);
endmodule
module top();
  logic [7:0] w8;
  logic [3:0] w4;
  sub #(.W(8)) u8(.a(w8));
  sub #(.W(4)) u4(.a(w4));
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.u8.a").width == (7, 0)
    assert graph.get_node("top.u4.a").width == (3, 0)


def test_p_inout_ref_and_driverref_agreement():
    src = """module sub(inout [7:0] io, ref logic [7:0] rr);
  assign io = rr;
endmodule
module top();
  wire [7:0] io;
  logic [7:0] rr;
  sub u(.io(io), .rr(rr));
  assign rr = 8'h0;
endmodule"""
    graph = _graph(src)
    io = graph.get_node("top.u.io")
    assert io.width == (7, 0)
    rr = graph.get_node("top.u.rr")
    assert rr.width == (7, 0)
    for edge in _driver_edges(graph, "top.u.rr", "top.u.io"):
        driver = get_resolved_driver(edge)
        assert driver is not None
        for ref in list(driver.refs) + [driver.dst_ref]:
            if ref is not None and (ref.id == "top.u.io"
                                    or ref.id == "top.u.rr"):
                assert ref.width == (7, 0)


# ---------------------------------------------------------------------------
# Map miss / map incomplete containment
# ---------------------------------------------------------------------------

def test_p_missing_complete_map_preserves_known_and_diagnostic():
    class _Fake:
        def get_port_declarations(self, _scope):
            return [SimpleNamespace(name="a", kind="Port")]

        def get_signal_symbols_state(self, _scope):
            return {}, True

        def clean_name(self, name):
            return name

    result = port_layout(_Fake(), object(), "a")
    assert result.status == STATUS_DECLARED_MISSING
    assert result.width is None
    node = TraceNode(id="top.a", name="a", module="top", kind=None,
                     width=(7, 0), is_signed=True, is_port=True)
    diag = apply_port_layout(node, result)
    assert node.width == (7, 0) and node.is_signed is True  # known preserved
    assert diag is None
    node2 = TraceNode(id="top.a", name="a", module="top", kind=None,
                      width=None, is_signed=None, is_port=True)
    diag2 = apply_port_layout(node2, result)
    assert node2.width is None
    assert diag2["kind"] == "port_layout_missing"


def test_p_map_incomplete_forces_real_traversal_failure(monkeypatch):
    src = """module top(input logic [7:0] a);
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic [7:0] x;
  end endgenerate
endmodule"""
    adapter, top = _adapter_and_top(src)

    def broken(node):
        return [], False

    monkeypatch.setattr(adapter, "_iter_children_checked", broken)
    symbols, complete = signal_symbols_state(adapter, top)
    assert complete is False
    assert symbols.get("a") is None
    result = port_layout(adapter, top, "a")
    assert result.status == STATUS_MAP_INCOMPLETE
    known = TraceNode(id="top.a", name="a", module="top", kind=None,
                      width=(7, 0), is_signed=False, is_port=True)
    assert apply_port_layout(known, result) is None
    assert known.width == (7, 0)  # incomplete map never clears known
    unknown = TraceNode(id="top.a", name="a", module="top", kind=None,
                        width=None, is_signed=None, is_port=True)
    diag = apply_port_layout(unknown, result)
    assert unknown.width is None
    assert diag["kind"] == "port_layout_map_incomplete"


def test_p_map_incomplete_interface_member_variant(monkeypatch):
    src = """interface my_if;
  logic [7:0] p;
  logic [7:0] q;
  modport slave(input p, output q);
endinterface
module top(my_if.slave ifp);
  assign ifp.q = ifp.p;
endmodule"""
    from sv_query.trace.core.semantic.layout_resolver import port_member_layout

    adapter, top = _adapter_and_top(src)
    monkeypatch.setattr(adapter, "_iter_children_checked",
                        lambda node: ([], False))
    symbols, complete = signal_symbols_state(adapter, top)
    assert complete is False
    result = port_member_layout(adapter, top, "ifp.p")
    assert result.status == STATUS_MAP_INCOMPLETE
    node = TraceNode(id="top.ifp.p", name="p", module="top", kind=None,
                     width=None)
    diag = apply_port_layout(node, result)
    assert node.width is None
    assert diag is not None


# ---------------------------------------------------------------------------
# Port census (P2-21 universe: live instance bodies)
# ---------------------------------------------------------------------------

def test_p_port_census_live_instance_bodies():
    src = """module unused(input logic z);
endmodule
module sub(input logic s, input [7:0] v, output logic [3:0] o);
  assign o = v[3:0];
endmodule
module top(input logic ts);
  logic v;
  logic [3:0] o;
  sub u(.s(ts), .v({8{v}}), .o(o));
  generate for (genvar i = 0; i < 1; i++) begin : g
    logic gs;
    sub gu(.s(gs), .v(8'h0), .o());
  end endgenerate
endmodule"""
    compiler = SVCompiler(sources={"t.sv": src})
    adapter = SemanticAdapter(compiler.get_root())
    graph = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR").build_graph(
        use_cache=False)
    seen = set()
    for inst in adapter.get_module_instances():
        sym = getattr(inst, "_symbol", None)
        if sym is None:
            continue
        hp = str(getattr(sym, "hierarchicalPath", "") or "")
        if not hp:
            continue
        for port in adapter.get_port_declarations(sym):
            name = adapter.clean_name(str(getattr(port, "name", "") or ""))
            if not name:
                continue
            nid = f"{hp}.{name}"
            seen.add(nid)
            nodes = [graph.get_node(i) for i in graph.nodes()
                     if graph.get_node(i).id == nid]
            assert len(nodes) == 1, nid
            assert nodes[0].is_port, nid
            twins = [graph.get_node(i) for i in graph.nodes()
                     if graph.get_node(i).module == hp
                     and graph.get_node(i).name == name
                     and not graph.get_node(i).is_port]
            assert not twins, f"{nid} has non-port twins: {[t.id for t in twins]}"
    assert {"top.u.s", "top.g[0].gu.s"} <= seen


# ---------------------------------------------------------------------------
# Snapshot / cache provenance
# ---------------------------------------------------------------------------

def _snapshot_data(src: str, mutate=None) -> dict:
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    graph = tracer.build_graph(use_cache=False)
    if mutate is not None:
        mutate(graph)
    data = graph.to_dict()
    mig = tracer.get_module_graph()
    data["module_graph"] = mig.to_dict() if mig is not None else None
    # to_dict is now self-describing (P215.5); strip every authority marker so
    # this helper still models a legacy/stale payload.
    for key in list(data):
        if key.endswith("_authority"):
            data.pop(key, None)
    assert data.get("port_layout_authority") is None
    return data


def test_p_snapshot_stale_and_writer_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(tmp_path / "snaps"))
    manager = SnapshotManager()

    # Fresh save must pass provenance explicitly (P2-12); it round-trips.
    fresh = _graph("module top(input logic a, output logic y); assign y=a; endmodule")
    path = manager.save("fresh", fresh.to_dict(),
                        port_layout_authority=PORT_LAYOUT_AUTHORITY)
    data = json.loads(open(path, encoding="utf-8").read())
    assert data["port_layout_authority"] == PORT_LAYOUT_AUTHORITY
    loaded = SignalGraph.load_snapshot(path)
    assert loaded.legacy_port_layout is False

    # Manager default never promotes an unmarked payload (P2-12).
    default_payload = fresh.to_dict()
    for key in list(default_payload):
        if key.endswith("_authority"):
            default_payload.pop(key, None)
    default_path = manager.save("default_legacy", default_payload)
    default_data = json.loads(open(default_path, encoding="utf-8").read())
    assert default_data.get("port_layout_authority") is None
    assert SignalGraph.load_snapshot(default_path).legacy_port_layout is True

    # Legacy re-save of a stale real-port snapshot must not be promoted.
    stale = _snapshot_data(
        "module top(input real r, output logic [7:0] y); assign y=r; endmodule")
    manager.save("stale", stale, port_layout_authority=None)
    stale_graph = SignalGraph.load_snapshot(str(manager._snapshot_path("stale")))
    assert stale_graph.legacy_port_layout is True
    # top.r is a port, top.y is also an output port in this fixture: both are
    # refused by the conservative legacy port policy.
    assert _node_layout_authority_unknown(stale_graph, "top.r") is True
    assert _node_layout_authority_unknown(stale_graph, "top.y") is True

    # Loaded through the provenance-aware tracer path, the stale real port
    # claim is never verified.
    stale_payload = json.loads(
        open(manager._snapshot_path("stale"), encoding="utf-8").read())
    stale_tracer = UnifiedTracer(sources={}, log_level="ERROR")
    stale_tracer.load_snapshot(stale_payload)
    assert stale_tracer.get_graph().legacy_port_layout is True
    result = _verify_driver_claim(stale_tracer, {
        "type": "driver", "signal": "top.y", "driver": "top.r"})
    assert result["status"] == "unknown"

    # A legacy scalar port is conservatively unknown (port claims refused).
    scalar = _snapshot_data(
        "module top(input logic a, output logic y); assign y=a; endmodule")
    manager.save("legacy_scalar", scalar, port_layout_authority=None)
    scalar_payload = json.loads(
        open(manager._snapshot_path("legacy_scalar"), encoding="utf-8").read())
    scalar_tracer = UnifiedTracer(sources={}, log_level="ERROR")
    scalar_tracer.load_snapshot(scalar_payload)
    result = _verify_driver_claim(scalar_tracer, {
        "type": "driver", "signal": "top.y", "driver": "top.a"})
    assert result["status"] == "unknown"


def test_p2_20_cli_snapshot_save_roundtrip(tmp_path, monkeypatch):
    snaps = tmp_path / "snaps"
    monkeypatch.setenv("SVQ_SNAPSHOT_DIR", str(snaps))
    sv = tmp_path / "cli_fresh.sv"
    sv.write_text("module top(input logic a, output logic y); assign y=a; endmodule")
    repo = Path(__file__).resolve().parents[3]
    env = {**os.environ, "SVQ_SNAPSHOT_DIR": str(snaps),
           "PYTHONPATH": str(repo / "src")}
    proc = subprocess.run(
        [sys.executable, str(repo / "run_cli.py"), "snapshot", "save",
         str(sv), "--tag", "cli_fresh", "--json"],
        cwd=str(repo), env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads((snaps / "cli_fresh.json").read_text(encoding="utf-8"))
    assert payload["port_layout_authority"] == PORT_LAYOUT_AUTHORITY
    assert SignalGraph.load_snapshot(str(snaps / "cli_fresh.json")).legacy_port_layout is False


def test_p_cache_snapshot_fresh_and_real(tmp_path, monkeypatch):
    monkeypatch.setenv("SVQ_CACHE_DIR", str(tmp_path / "cache"))
    sv = tmp_path / "cache_fixture.sv"
    sv.write_text("""module top(input logic [7:0] a, input real r,
                       output logic [7:0] y);
  assign y = a;
  assign y = r;
endmodule
""", encoding="utf-8")
    fl = tmp_path / "filelist.f"
    fl.write_text(str(sv), encoding="utf-8")

    first = GraphSession(filelist=str(fl), use_cache=True)
    first.close()
    second = GraphSession(filelist=str(fl), use_cache=True)
    try:
        assert second.tracer._cache_status == "hit"
        known = second.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.a"})
        real = second.verify_claim({
            "type": "driver", "signal": "top.y", "driver": "top.r"})
    finally:
        second.close()
    assert known["status"] == "verified"
    assert real["status"] == "unknown"


def test_p_claim_known_and_unknown_controls():
    graph = _graph("module top(input logic a, output logic y); assign y=a; endmodule")
    assert graph.legacy_port_layout is False

    class _Tracer:
        def __init__(self, g):
            self._g = g

        def trace_fanin(self, signal, depth=None, **_kwargs):
            # direct fanin of y is a
            return [SimpleNamespace(id="top.a")]

    from sv_query.trace.core.query.verification import verify_driver

    def resolve(g, name):
        return (name, "exact") if g.get_node(name) else (None, "missing")

    known = verify_driver(_Tracer(graph), graph, {
        "type": "driver", "signal": "top.y", "driver": "top.a"}, resolve)
    assert known["status"] == "verified"

    iface = _graph("""interface my_if; logic [7:0] p; endinterface
module top(my_if ifp); assign ifp.p = 8'h0; endmodule""")
    unknown = verify_driver(_Tracer(iface), iface, {
        "type": "driver", "signal": "top.ifp.p", "driver": "top.ifp"}, resolve)
    assert unknown["status"] == "unknown"

# ---------------------------------------------------------------------------
# WIP P2 matrix / negative controls
# ---------------------------------------------------------------------------

def test_p2_2_legacy_refuses_port_derived_member():
    src = """interface my_if;
  logic [7:0] p;
  logic [7:0] q;
  modport slave(input p, output q);
endinterface
module sub(my_if.slave ifp);
  assign ifp.q = ifp.p;
endmodule
module top(my_if.slave ifp);
  sub u(.ifp(ifp));
endmodule"""
    graph = _graph(src)
    assert graph.get_node("sub.ifp.p").extra.get("port_derived") is True
    graph.legacy_port_layout = True
    assert _node_layout_authority_unknown(graph, "sub.ifp.p") is True
    assert _node_layout_authority_unknown(graph, "top.ifp") is True


def test_p2_3_interface_bridge_placeholder_uses_authority():
    src = """interface bus_if;
  logic [7:0] addr;
  logic [7:0] data;
  modport master(output addr, output data);
endinterface
module writer(bus_if.master b, input logic [7:0] a);
  assign b.addr = a;
endmodule
module top(input logic [7:0] a);
  bus_if bf();
  writer u_w(.b(bf), .a(a));
endmodule"""
    graph = _graph(src)
    node = graph.get_node("top.bf.addr")
    assert node is not None
    # Bridge/instance member width comes from the interface declaration
    # authority, never a neighbour copy or (0,0) fallback.
    assert node.width == (7, 0)
    assert node.is_signed is False


def test_p2_4_declared_port_ids_cover_instances():
    src = """module sub(input logic s); endmodule
module top(); logic v; sub u(.s(v)); endmodule"""
    _adapter, _top = _adapter_and_top(src)
    ids = declared_port_ids(_adapter)
    assert {"top.u.s"} <= ids


def test_p2_5_missing_port_placeholder_derives_kind():
    from sv_query.trace.core.extractor_models import ExtractorResult
    from sv_query.trace.core.extractors.assign_extractor import _install_destination_node

    result = ExtractorResult()
    layout = PortLayout((7, 0), False, "known", "output")
    _install_destination_node(result, "top.out", "out", "top", None, None,
                              preserve_existing=False, port_result=layout)
    node = result.nodes[0]
    assert node.is_port is True
    assert node.kind is NodeKind.PORT_OUT
    assert node.width == (7, 0)


def test_p2_6_generate_part_coarse_and_reg_controls():
    gen = _graph("""module sub(input logic [7:0] a); endmodule
module top();
  logic [7:0] w;
  generate for (genvar i = 0; i < 1; i++) begin : g
    sub u(.a(w));
  end endgenerate
endmodule""")
    assert gen.get_node("top.g[0].u.a").width == (7, 0)
    assert gen.get_node("top.g[0].u.a").is_port is True

    part = _graph("""module sub(input logic [7:0] a); endmodule
module top();
  logic [7:0] w;
  sub u(.a(w[6:1]));
endmodule""")
    assert part.get_node("top.u.a").width == (7, 0)
    assert part.get_node("top.w[6:1]").width == (6, 1)

    coarse = _graph("""module sub(input logic [7:0] a); endmodule
module top();
  logic [7:0] w;
  sub u1(.a(w));
  sub u2(.a(w));
endmodule""")
    assert coarse.get_node("top.u1.a").width == (7, 0)
    assert coarse.get_node("top.u2.a").width == (7, 0)

    reg = _graph("""module top(input logic a, output reg [3:0] o);
  always_ff @(posedge a) o <= 4'h0;
endmodule""")
    out = reg.get_node("top.o")
    assert out.is_port is True and out.kind is NodeKind.REG and out.width == (3, 0)


def test_p2_6_unknown_no_bits_and_iface_no_promotion():
    src = """module top(input real r, output logic [7:0] y);
  assign y = r;
endmodule"""
    graph = _graph(src)
    assert graph.get_node("top.r").width is None
    sel = graph.get_node("top.r[0]")
    if sel is not None:
        assert sel.width is None

    iface = _graph("""interface my_if; logic [7:0] p; endinterface
module top(my_if ifp); assign ifp.p = 8'h0; endmodule""")
    assert iface.get_node("top.ifp").width is None
    assert iface.get_node("top.ifp.p").width == (7, 0)


def test_p2_6_backfill_metadata_removed():
    assert not hasattr(ConnectionExtractor, "_backfill_connection_widths")
    graph = _graph("""module sub(input logic [7:0] a); endmodule
module top(); logic [7:0] w; sub u(.a(w)); endmodule""")
    node = graph.get_node("top.u.a")
    assert node.extra["width"] == (7, 0)
    assert node.is_signed is False


def test_n_port_unclaimed_call_assign_stays_port():
    src = """module top(input logic [7:0] a, output logic [7:0] out);
  function logic [7:0] f(input logic [7:0] x); f = x; endfunction
  assign out = f(a);
endmodule"""
    graph = _graph(src)
    out = graph.get_node("top.out")
    assert out is not None and out.is_port is True
    assert out.width == (7, 0)
    twins = [graph.get_node(i) for i in graph.nodes()
             if graph.get_node(i).id == "top.out" and not graph.get_node(i).is_port]
    assert not twins


def test_p2_9_claimed_unknown_driver_control():
    src = """module top(input real r, input logic [7:0] a,
                   output logic [7:0] y);
  assign y = a;
  assign y = r;
endmodule"""
    tracer = UnifiedTracer(sources={"t.sv": src}, log_level="ERROR")
    tracer.build_graph(use_cache=False)
    unknown = _verify_driver_claim(tracer, {
        "type": "driver", "signal": "top.y", "driver": "top.r"})
    known = _verify_driver_claim(tracer, {
        "type": "driver", "signal": "top.y", "driver": "top.a"})
    assert unknown["status"] == "unknown"
    assert known["status"] == "verified"


def test_p2_11_ambiguous_width_preserved_under_map_miss():
    # Deliberate: a non-None existing width (including legacy (1,0)) is treated
    # as known and is never cleared by a map miss/incomplete result.
    node = TraceNode(id="top.p", name="p", module="top", kind=NodeKind.SIGNAL,
                     width=(1, 0), is_signed=False)
    diag = apply_port_layout(node, PortLayout(None, None, STATUS_MAP_INCOMPLETE))
    assert node.width == (1, 0) and node.is_signed is False
    assert diag is None


def test_p2_10_declaration_read_failure_is_map_incomplete():
    class _Fake:
        def get_port_declarations(self, _scope):
            raise RuntimeError("declaration traversal failed")

        def get_signal_symbols_state(self, _scope):
            return {}, True

        def clean_name(self, name):
            return name

    result = port_layout(_Fake(), object(), "a")
    assert result.status == STATUS_MAP_INCOMPLETE
