"""P200-A22 — deterministic fanin and UVM include-directory cache key."""
from __future__ import annotations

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
    for _ in range(2):
        warm = UnifiedTracer(filelist=FIXTURE)
        warm.build_graph(use_cache=True)
        assert _ids(warm, "Scheduler_minimal.s0_reg") == expected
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


def test_a22_cache_eviction_does_not_touch_unrelated_files(tmp_path, monkeypatch):
    from sv_query.trace.core.cache.ast_cache import ASTCache

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    keep = cache_dir / "user-notes.json"
    keep.write_text("{}")
    cache = ASTCache(str(cache_dir))
    cache._enforce_size_limit()
    assert keep.exists()
