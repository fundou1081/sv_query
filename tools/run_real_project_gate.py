#!/usr/bin/env python3
"""P201.1 — real-project closure smoke across stats/drivers/paths/dataflow/verify.

Read-only. External RTL lives under $SVQ_OPENRTL_ROOT (default
~/my_dv_proj/openrtl). Missing corpora are reported as skipped, never as
passing projects. This does not copy or modify user RTL.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sv_query.trace.core.graph.contracts import is_data_edge  # noqa: E402
from sv_query.trace.core.graph.dataflow import DataFlowGraph  # noqa: E402
from sv_query.trace.core.graph.models import EdgeKind  # noqa: E402
from sv_query.trace.core.query import session_ops  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

OPENRTL = Path(os.environ.get("SVQ_OPENRTL_ROOT",
                              str(Path.home() / "my_dv_proj" / "openrtl")))
os.environ.setdefault("SVQ_OPENRTL_ROOT", str(OPENRTL))

PROJECTS = {
    "picorv32": {"file": OPENRTL / "picorv32/picorv32.v"},
    "serv": {"filelist": ROOT / "examples/project_adaptations/serv/filelist.f"},
    "cva6_mmu_subset": {
        "filelist": ROOT / "docs/validation/p187_cva6_2026-11-19/fl_c2_fix.f"},
    "darkriscv": {"file": OPENRTL / "darkriscv/rtl/darkriscv.v"},
}
SKIPPED = {
    "openofdm_tx": "missing generated openofdm_tx_pre_def.v + upstream "
                   "use-before-declaration; external corpus incomplete",
    "neorv32": "upstream RTL is VHDL; pyslang v11 does not compile VHDL",
}


def _pick_driver_edge(graph):
    for u, v in graph.edges():
        if u == v:
            continue
        su, sv = graph.get_node(u), graph.get_node(v)
        if su is not None and (su.is_clock or su.is_reset):
            continue
        if sv is not None and (sv.is_clock or sv.is_reset):
            continue
        for edge in graph.get_edges(u, v):
            if edge.kind == EdgeKind.DRIVER and is_data_edge(edge):
                return u, v
    return None


def _run_one(name: str, spec: dict) -> dict:
    started = time.monotonic()
    if "file" in spec:
        path = Path(spec["file"])
        if not path.is_file():
            return {"project": name, "status": "skipped", "reason": f"missing {path}"}
        tracer = UnifiedTracer(sources={str(path): path.read_text(
            encoding="utf-8", errors="replace")}, log_level="ERROR")
    else:
        path = Path(spec["filelist"])
        if not path.is_file():
            return {"project": name, "status": "skipped", "reason": f"missing {path}"}
        tracer = UnifiedTracer(filelist=str(path), log_level="ERROR")
    tracer.build_graph(required_capabilities={"graph", "mig"})
    graph = tracer.get_graph()
    endpoints = _pick_driver_edge(graph)
    if endpoints is None:
        return {"project": name, "status": "fail", "reason": "no data DRIVER edge"}
    src, dst = endpoints
    drivers = [n.id for n in tracer.trace_fanin(dst, depth=1)]
    loads = [n.id for n in tracer.trace_fanout(src, depth=1)]
    resolver = tracer.get_path_resolver()
    path = resolver.find_path(src, dst, directed=True) if resolver else None
    df = DataFlowGraph(graph, tracer.get_module_graph()).analyze(
        src, dst, max_paths=3, max_expansions=200_000, timeout_s=30)
    claim = session_ops.verify_claim(
        tracer, {"type": "driver", "signal": dst, "driver": src})
    consistency = session_ops.verify_consistency(
        tracer, checks=("connection",), max_nodes=200)
    checks = {
        "drivers_has_src": src in drivers,
        "loads_has_dst": dst in loads,
        "path_found": path is not None,
        "dataflow_reachable": df.is_reachable is True,
        "claim_verified": claim.get("status") == "verified",
        "connection_status": (
            consistency.get("checks") or [{}])[0].get("status"),
    }
    ok = all(checks[k] for k in (
        "drivers_has_src", "loads_has_dst", "path_found",
        "dataflow_reachable", "claim_verified"))
    return {
        "project": name,
        "status": "pass" if ok else "fail",
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "endpoints": {"src": src, "dst": dst},
        "path_hops": len(path) - 1 if path else None,
        "dataflow_paths": df.paths_count,
        "checks": checks,
        "elapsed_s": round(time.monotonic() - started, 2),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="", help="optional JSON report path")
    parser.add_argument("--project", action="append", default=[],
                        help="restrict to project name (repeatable)")
    args = parser.parse_args(argv)
    names = args.project or list(PROJECTS)
    rows = []
    for name in names:
        if name not in PROJECTS:
            rows.append({"project": name, "status": "skipped",
                         "reason": "unknown project"})
            continue
        try:
            row = _run_one(name, PROJECTS[name])
        except Exception as exc:  # noqa: BLE001 - converted to a failed row
            row = {"project": name, "status": "fail",
                   "error": f"{type(exc).__name__}: {exc}"}
        rows.append(row)
        print(f"{name}: {row['status']} {row}", flush=True)
    report = {
        "ok": all(r["status"] == "pass" for r in rows),
        "projects": rows,
        "skipped_projects": SKIPPED,
        "openrtl_root": "$SVQ_OPENRTL_ROOT",
    }
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"ok": report["ok"], "checked": len(rows),
                      "skipped": len(SKIPPED)}, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
