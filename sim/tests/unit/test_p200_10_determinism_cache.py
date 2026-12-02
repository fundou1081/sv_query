"""P200-A22 — deterministic fanin and UVM include-directory cache key."""
from __future__ import annotations

import os

FIXTURE = "sim/tests/fixtures/scheduler_minimal/filelist.f"


def _ids(tracer, signal):
    return [n.id for n in tracer.trace_fanin(signal)]


def test_a22_deterministic_fanin_and_uvm_key(tmp_path, monkeypatch):
    from sv_query.trace.core import compiler
    from sv_query.trace.unified_tracer import UnifiedTracer

    cache = tmp_path / "cache"
    monkeypatch.setenv("SVQ_CACHE_DIR", str(cache))
    cold = UnifiedTracer(filelist=FIXTURE)
    cold.build_graph(use_cache=False)
    expected = _ids(cold, "Scheduler_minimal.s0_reg")
    first = UnifiedTracer(filelist=FIXTURE)
    first.build_graph(use_cache=True)
    for _ in range(2):
        warm = UnifiedTracer(filelist=FIXTURE)
        warm.build_graph(use_cache=True)
        assert warm.cache_info()["status"] == "hit"
        assert _ids(warm, "Scheduler_minimal.s0_reg") == expected
        detailed = warm.trace_fanin_detailed("Scheduler_minimal.s0_reg")
        assert [d.id for d in detailed] == sorted(
            [d.id for d in detailed])
    assert expected == sorted(expected)

    uvm = tmp_path / "uvm"
    uvm.mkdir()
    header = uvm / "uvm_pkg.sv"
    header.write_text("package uvm_pkg; endpackage\n")
    monkeypatch.setattr(compiler, "DEFAULT_UVM_SRC", str(uvm))
    src = {str(tmp_path / "top.sv"):
           "module top; import uvm_pkg::*; endmodule\n"}
    a = UnifiedTracer(sources=dict(src))
    key_a = a._build_identity(None).key()
    assert str(uvm) in a._build_identity(None).include_dirs
    header.write_text("package uvm_pkg; typedef int x_t; endpackage\n")
    b = UnifiedTracer(sources=dict(src))
    assert b._build_identity(None).key() != key_a

    # UVM trigger may appear only in a locally included header.
    (tmp_path / "defs.svh").write_text('// uses uvm_pkg\n`include "uvm_macros.svh"\n')
    (uvm / "uvm_macros.svh").write_text("`define W 4\n")
    top = str(tmp_path / "top2.sv")
    src2 = {top: '`include "defs.svh"\nmodule top2; endmodule\n'}
    c = UnifiedTracer(sources=src2)
    key_c = c._build_identity(None).key()
    assert str(uvm) in c._build_identity(None).include_dirs
    (uvm / "uvm_macros.svh").write_text("`define W 8\n")
    assert UnifiedTracer(sources=src2)._build_identity(None).key() != key_c


def test_a22_cache_eviction_does_not_touch_unrelated_files(tmp_path, monkeypatch):
    from sv_query.trace.core.cache.ast_cache import ASTCache

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    keep = cache_dir / "user-notes.json"
    keep.write_text("{}")
    old = 40 * 24 * 3600
    os.utime(keep, (keep.stat().st_atime - old, keep.stat().st_mtime - old))
    cache = ASTCache(str(cache_dir))
    cache._enforce_size_limit()
    cache.invalidate(None)
    assert keep.exists()
