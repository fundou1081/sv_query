#!/usr/bin/env python3
"""P208.4 — pinned external GPGPU M corpus recipe/runner.

The external RTL is never bundled. `prepare` fetches the pinned commit into a
user-chosen cache directory and writes an absolute filelist; `smoke` runs a
few sv_query checks against it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://github.com/ai4chipc/gpgpum.git"
PINNED = "ca3817b4f19e8cadedbf68ccb3e6bb8fd2bf4285"
RTL_DIRS = (
    "rtl/common", "rtl/control", "rtl/core", "rtl/execution",
    "rtl/interconnect", "rtl/memory", "rtl/monitor", "rtl/top",
    "rtl/technology/generic",
)


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def clone_pinned(dest: Path) -> Path:
    """Fetch exactly PINNED into dest; no working-tree RTL edits."""
    dest = dest.resolve()
    if (dest / ".git").is_dir():
        head = _run(["git", "rev-parse", "HEAD"], cwd=dest).stdout.strip()
        if head == PINNED:
            return dest
    parent = dest.parent
    parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="gpgpum-", dir=parent))
    try:
        for cmd in (
            ["git", "init", "-q"],
            ["git", "remote", "add", "origin", URL],
            ["git", "fetch", "-q", "--depth", "1", "origin", PINNED],
            ["git", "checkout", "-q", "FETCH_HEAD"],
        ):
            proc = _run(cmd, cwd=tmp)
            if proc.returncode != 0:
                raise RuntimeError(f"{' '.join(cmd)}: {proc.stderr[-500:]}")
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return dest


def write_filelist(project: Path, out: Path) -> Path:
    """config package + generic technology RTL, sorted; asic/fpga variants omitted."""
    config = project / "build" / "minimal" / "rtl" / "gpu_config_pkg.sv"
    if not config.is_file():
        proc = _run([sys.executable, "scripts/gen_config.py", "minimal",
                     "--outdir", "build"], cwd=project)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-500:])
    sources = [config]
    for rel in RTL_DIRS:
        directory = project / rel
        if not directory.is_dir():
            raise FileNotFoundError(f"missing RTL dir: {rel}")
        sources.extend(sorted(directory.glob("*.sv")))
    # duplicate module names across technology variants are excluded by RTL_DIRS.
    out.write_text("\n".join(str(p) for p in sources) + "\n")
    return out


def prepare(dest: Path) -> dict:
    repo = clone_pinned(dest)
    project = repo / "gpgpu-p4"
    if not project.is_dir():
        raise FileNotFoundError(f"missing gpgpu-p4 under {repo}")
    out = project / "svq_gpgpum.f"
    write_filelist(project, out)
    return {"ok": True, "commit": PINNED, "project": str(project),
            "filelist": str(out), "sources": len(out.read_text().splitlines())}


def _query(filelist: Path, *args: str, no_cache: bool = True) -> dict:
    cmd = [sys.executable, str(ROOT / "run_cli.py"), *args,
           "--filelist", str(filelist)]
    if no_cache:
        cmd.append("--no-cache")
    proc = subprocess.run(cmd + ["--json"], cwd=str(ROOT),
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout)[-600:])
    return json.loads(proc.stdout)


def smoke(dest: Path) -> dict:
    info = prepare(dest)
    filelist = Path(info["filelist"])
    stats = _query(filelist, "stats", no_cache=False)
    modules = len(stats.get("result", {}).get("modules", []))
    nodes = stats.get("result", {}).get("total_nodes", 0)
    cta = _query(filelist, "trace", "fanin",
                 "gpu_top.u_dispatch.cta_done_count")["result"]["signals"][0]
    ev = _query(filelist, "trace", "fanin",
                "gpu_top.g_core[0].g_l1d.u_l1d.ev_bypass")["result"]["signals"][0]
    checks = {
        "stats_ok": bool(stats.get("ok")) and modules >= 30 and nodes >= 9000,
        "cta_bus_control": (cta["precision"] == "bus"
                            and cta["dynamic_index"] is False
                            and cta["dynamic_control"] is True),
        "ev_unknown_data": (ev["precision"] == "unknown"
                            and ev["dynamic_index"] is True),
    }
    return {"ok": all(checks.values()), "commit": info["commit"],
            "modules": modules, "nodes": nodes, "checks": checks,
            "project": info["project"], "filelist": info["filelist"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="pinned GPGPU M corpus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "smoke"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--dir", required=True, type=Path,
                         help="cache directory for the pinned clone")
    args = ap.parse_args()
    try:
        result = prepare(args.dir) if args.cmd == "prepare" else smoke(args.dir)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
