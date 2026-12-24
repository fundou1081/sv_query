#!/usr/bin/env python3
"""P204.7.1 — full-field graph/query fingerprint for zero-change refactors."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BASELINE = ROOT / "tools" / "graph_fingerprint_baseline.json"
GOLDEN = ROOT / "sim" / "tests" / "fixtures" / "golden_mini" / "filelist.f"

sys.path.insert(0, str(SRC))


def _canon(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(value) -> str:
    return hashlib.sha256(_canon(value).encode()).hexdigest()


def _norm_path(value: str) -> str:
    path = Path(value)
    try:
        return str(path.resolve().relative_to(ROOT))
    except (OSError, ValueError):
        return path.name


def _graph_payload(graph) -> dict:
    data = graph.to_dict()
    data.pop("created_at", None)
    # Keep every observable field; only volatile/absolute diagnostics are
    # normalized so a checkout path does not change the fingerprint.
    for node in data.get("nodes", []):
        if node.get("file"):
            node["file"] = _norm_path(str(node["file"]))
    for edge in data.get("edges", []):
        loc = edge.get("source_location")
        if isinstance(loc, dict) and loc.get("file"):
            loc["file"] = _norm_path(str(loc["file"]))
    # [P217 I02] The fingerprint tracks graph *content*, not serialization
    # order. Canonicalize the edge list so an order-only change (I02) does not
    # move graph_sha while a content change (Q01) still does. No edge is
    # dropped or merged.
    edges = data.get("edges")
    if isinstance(edges, list):
        edges.sort(key=lambda edge: json.dumps(edge, sort_keys=True,
                                               ensure_ascii=False))
    return data


def _query(filelist: Path, *args: str) -> dict:
    # `verify claim` does not accept --no-cache; isolate every query with a
    # throwaway cache directory instead. This also keeps error text stable
    # across platforms (no host cache path leaks into the payload).
    cache_dir = tempfile.mkdtemp(prefix="svq-fingerprint-")
    env = dict(os.environ)
    env["SVQ_CACHE_DIR"] = cache_dir
    try:
        proc = subprocess.run(
            [sys.executable, "run_cli.py", *args, "--filelist", str(filelist),
             "--json"],
            cwd=ROOT, capture_output=True, text=True, timeout=180, env=env)
    finally:
        shutil.rmtree(cache_dir, ignore_errors=True)
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"rc": proc.returncode, "error": proc.stderr[-500:]}
    data.pop("params", None)
    return data


def _build(filelist: Path):
    from sv_query.trace.unified_tracer import UnifiedTracer

    tracer = UnifiedTracer(filelist=str(filelist), log_level="ERROR")
    tracer.build_graph(use_cache=False)
    return tracer


def fingerprint(filelist: Path = GOLDEN) -> dict:
    tracer = _build(filelist)
    graph = tracer.get_graph()
    queries = {
        "drivers": _query(filelist, "drivers", "calc_chain.s5", "--depth", "1"),
        "evidence": _query(filelist, "trace", "evidence", "calc_chain.s5"),
        "verify": _query(filelist, "verify", "claim", "--claim",
                         '{"type":"driver","signal":"calc_chain.s5",'
                         '"driver":"calc_chain.s4","transitive":false}'),
    }
    return {
        "stage_order": list(getattr(tracer._graph_builder, "stage_order", [])),
        "graph_sha": _sha(_graph_payload(graph)),
        "query_sha": _sha(queries),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    actual = fingerprint()
    if args.init:
        BASELINE.write_text(json.dumps(
            {"version": 1, "fixtures": {"golden_mini": actual}},
            indent=2, sort_keys=True) + "\n")
        print(f"initialized {BASELINE}")
        return 0
    if args.update_baseline:
        BASELINE.write_text(json.dumps(
            {"version": 1, "fixtures": {"golden_mini": actual}},
            indent=2, sort_keys=True) + "\n")
        print(f"updated {BASELINE}")
        return 0

    expected = json.loads(BASELINE.read_text())["fixtures"]["golden_mini"]
    if actual != expected:
        for key in ("stage_order", "graph_sha", "query_sha"):
            if actual.get(key) != expected.get(key):
                print(f"fingerprint mismatch: {key}", file=sys.stderr)
                if key == "stage_order":
                    print(f"  expected {expected.get(key)}", file=sys.stderr)
                    print(f"  actual   {actual.get(key)}", file=sys.stderr)
        return 1
    print(f"graph fingerprint: PASS ({actual['graph_sha'][:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
