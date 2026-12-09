"""P211.2a — canonical naming core equivalence tests."""
from __future__ import annotations

from sv_query.trace.core.semantic.scope_resolver import (
    ScopeContext,
    ScopedSignalResolver,
)


def _ctx(module="m", scope="g", local=None, **genvars):
    local_map = {local: scope} if local else {}
    return ScopeContext(module_path=module, scope_path=scope,
                        locals=local_map, genvars=genvars)


def test_top_level_name_gets_module_once():
    ctx = ScopeContext(module_path="m")
    assert ScopedSignalResolver().qualify("a", ctx) == "m.a"


def test_block_local_gets_declaring_scope():
    ctx = _ctx(local="loc")
    assert ScopedSignalResolver().qualify("loc", ctx) == "m.g.loc"
    assert ScopedSignalResolver().qualify("loc[3:0]", ctx) == "m.g.loc[3:0]"


def test_nested_block_uses_declaration_scope_not_reference_scope():
    ctx = ScopeContext(module_path="m", scope_path="g.inner", locals={"loc": "g"})
    assert ScopedSignalResolver().qualify("loc", ctx) == "m.g.loc"


def test_hierarchical_and_literal_names_are_unchanged():
    ctx = ScopeContext(module_path="m")
    assert ScopedSignalResolver().qualify("u.y", ctx) == "m.u.y"
    assert ScopedSignalResolver().qualify("8'd0", ctx) == "8'd0"


def test_genvar_substitution_is_explicit():
    ctx = ScopeContext(module_path="m", genvars={"i": 1})
    assert ScopedSignalResolver().qualify("i", ctx) == "1"
    assert ScopedSignalResolver().qualify("a[i]", ctx) == "m.a[i]"


def test_legacy_context_adapter_preserves_scope_map():
    legacy = {"__scope_path__": "g", "__scope_locals__": {"loc"},
              "__scope_local_map__": {"loc": "g"}, "i": 2}
    ctx = ScopeContext.from_legacy_ctx("m", legacy)
    assert ctx.locals["loc"] == "g"
    assert ctx.genvars == {"i": 2}
    assert ScopedSignalResolver().qualify("loc", ctx) == "m.g.loc"


def test_resolved_names_are_deduplicated_in_order():
    ctx = _ctx(local="loc")
    got = ScopedSignalResolver().resolve_names(["loc", "a", "loc"], ctx)
    assert got == ("m.g.loc", "m.a")


def test_naming_core_matches_legacy_scope_helper():
    from sv_query.trace.core.extractors._common import scope_signal_name

    legacy = {"__scope_path__": "g", "__scope_local_map__": {"loc": "g"},
              "__scope_locals__": {"loc"}}
    ctx = ScopeContext.from_legacy_ctx("m", legacy)
    resolver = ScopedSignalResolver()
    for name in ("loc", "loc[3:0]", "a", "u.y"):
        assert resolver.qualify(name, ctx) == f"m.{scope_signal_name(name, legacy)}"
