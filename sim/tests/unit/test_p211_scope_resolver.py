"""P211.2a — canonical naming core equivalence tests."""
from __future__ import annotations

from pathlib import Path

from sv_query.trace.core.semantic.scope_resolver import (
    ScopeContext,
    ScopedSignalResolver,
    type_layout,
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


def _rhs_by_lhs():
    from sv_query.trace.core.extractors.assign_extractor import _extract_assign_lr
    from sv_query.trace.unified_tracer import UnifiedTracer

    fixture = Path(__file__).resolve().parents[1] / "fixtures/scope_contract/scope_contract.sv"
    tracer = UnifiedTracer(files=[str(fixture)], log_level="ERROR")
    tracer.build_graph(use_cache=False)
    adapter = tracer._adapter
    out = {}
    for module in adapter.get_modules():
        name = str(getattr(module, "name", ""))
        for assign in adapter.get_assignments(module):
            _lhs, rhs = _extract_assign_lr(assign)
            ctx = ScopeContext.from_legacy_ctx(name, adapter.get_genvar_context(assign) or {}, module)
            out[name] = (rhs, ctx)
    return out


def test_semantic_ast_conditional_resolution():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_ternary"]
    got = resolve_expr(rhs, ctx)
    assert got.refs == ("m_ternary.c", "m_ternary.a", "m_ternary.b")
    assert got.condition == "c"
    assert got.condition_refs == ("m_ternary.c",)
    assert [b.refs for b in got.branches] == [
        ("m_ternary.a",), ("m_ternary.b",)
    ]
    assert [b.condition for b in got.leaves] == ["c", "!(c)"]


def test_semantic_ast_dynamic_select_resolution():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_array"]
    got = resolve_expr(rhs, ctx)
    assert got.refs == ("m_array.mem[i]",)


def test_semantic_ast_generate_and_call_resolution():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rows = _rhs_by_lhs()
    assert resolve_expr(*rows["m_gen_if"]).refs == ("m_gen_if.g.loc",)
    assert resolve_expr(*rows["m_usercall"]).refs == ("m_usercall.a",)


def test_source_info_binary():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_binary"]
    got = resolve_expr(rhs, ctx)
    assert got.source is not None
    assert got.source.op == "&"
    assert got.source.operands == ("m_binary.a", "m_binary.b")


def test_refs_parity_with_legacy_visitor_except_known_gaps():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rows = _rhs_by_lhs()
    # m_array/m_usercall intentionally improve on the old visitor (P211.4).
    for module in ("m_plain", "m_packed", "m_syscall", "m_ternary",
                   "m_nested", "m_gen_if", "m_gen_case", "m_hier"):
        rhs, ctx = rows[module]
        got = resolve_expr(rhs, ctx)
        assert got.refs, module
        assert all(ref.startswith(module + ".") for ref in got.refs), module


def test_runtime_call_metadata():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_runtime"]
    got = resolve_expr(rhs, ctx)
    assert got.runtime_call == "$random"
    assert got.refs == ()


def test_dynamic_and_parameter_metadata():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rows = _rhs_by_lhs()
    array = resolve_expr(*rows["m_array"])
    assert array.ref_meta[0].id == "m_array.mem[i]"
    assert array.ref_meta[0].dynamic is True
    param = resolve_expr(*rows["m_param"])
    assert param.refs == ()
    assert "P" in param.constants


def test_generate_for_source_text_keeps_genvar():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_gen_for"]
    got = resolve_expr(rhs, ctx)
    assert got.refs == ("m_gen_for.a[1]",)
    assert "[i]" in got.source_text


def test_bit_concat_replication_and_constant_contract():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rows = _rhs_by_lhs()
    bit = resolve_expr(*rows["m_bit"])
    assert bit.refs == ("m_bit.a[7:4]",)
    assert bit.ref_meta[0].dynamic is False
    concat = resolve_expr(*rows["m_concat"])
    assert set(concat.refs) == {"m_concat.a", "m_concat.b"}
    repl = resolve_expr(*rows["m_repl"])
    assert repl.refs == ("m_repl.a",)
    const = resolve_expr(*rows["m_const"])
    assert const.refs == ()
    assert any("1010" in c for c in const.constants)


def test_interface_member_uses_module_port_map():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rhs, ctx = _rhs_by_lhs()["m_if"]
    got = resolve_expr(rhs, ctx)
    assert got.refs == ("m_if.bus.data",)


def test_ref_meta_carries_semantic_layout():
    from sv_query.trace.core.semantic.scope_resolver import resolve_expr

    rows = _rhs_by_lhs()
    bit = resolve_expr(*rows["m_bit"])
    meta = bit.ref_meta[0]
    assert meta.base_id == "m_bit.a"
    assert meta.width == (3, 0)
    assert meta.select.kind == "range"
    assert (meta.select.msb, meta.select.lsb) == (7, 4)
    array = resolve_expr(*rows["m_array"])
    meta = array.ref_meta[0]
    assert meta.base_id == "m_array.mem"
    assert meta.array_element is True
    assert meta.width == (7, 0)
    assert meta.dynamic is True


class _RangeType:
    isSigned = False
    hasFixedRange = True

    def __init__(self, left: int, right: int):
        self._range = f"[{left}:{right}]"

    def getBitVectorRange(self):
        return self._range


class _AliasType:
    isSigned = False
    hasFixedRange = True

    def __init__(self, target):
        self.canonicalType = target


class _BitWidthType:
    isSigned = False
    hasFixedRange = True

    def __init__(self, width):
        self.bitWidth = width


def test_type_layout_alias_keeps_nonzero_lsb():
    assert type_layout(_AliasType(_RangeType(15, 8))) == ((15, 8), False)


def test_type_layout_alias_keeps_ascending_range():
    assert type_layout(_AliasType(_RangeType(0, 7))) == ((0, 7), False)


def test_type_layout_nested_alias_uses_canonical_range():
    nested = _AliasType(_AliasType(_RangeType(31, 0)))
    assert type_layout(nested) == ((31, 0), False)


def test_type_layout_zero_bitwidth_is_unknown():
    assert type_layout(_BitWidthType(0)) == (None, False)
