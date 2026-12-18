"""P211 canonical scope resolver — naming core.

This is the first piece of the P211 root fix: one place that turns a lexical
name into a canonical node id. AST traversal is migrated in P211.3; no
extractor is wired to this module yet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from ..._safe import safe_attr, safe_str
from ..ast_utils import kind_matches, unwrap


@dataclass(frozen=True)
class ScopeContext:
    """Lexical scope of one expression occurrence."""

    module_path: str
    scope_path: str = ""
    locals: Mapping[str, str] = field(default_factory=dict)
    genvars: Mapping[str, str | int] = field(default_factory=dict)
    module: object | None = None

    @classmethod
    def from_legacy_ctx(cls, module_path: str, ctx: Mapping | None,
                        module: object | None = None) -> ScopeContext:
        ctx = ctx or {}
        scope = str(ctx.get("__scope_path__") or "")
        local_map = {str(k): str(v) for k, v in (ctx.get("__scope_local_map__") or {}).items()}
        for name in ctx.get("__scope_locals__") or ():
            local_map.setdefault(str(name), scope)
        genvars = {str(k): v for k, v in ctx.items() if not str(k).startswith("__")}
        return cls(module_path=module_path, scope_path=scope,
                   locals=local_map, genvars=genvars, module=module)

    def relative_name(self, name: str) -> str:
        """Qualify a local name relative to the module (no module prefix)."""
        if not name:
            return name
        prefix = self.module_path + "."
        if name[:len(prefix)] == prefix:
            return name[len(prefix):]
        full = self.qualify(name)
        return full[len(prefix):] if full[:len(prefix)] == prefix else full

    def qualify(self, name: str) -> str:
        """Return one canonical id; name is qualified exactly once."""
        if not name:
            return name
        base = name.split("[", 1)[0]
        if not base or base[0].isdigit() or "'" in base or base in self.genvars:
            return str(self.genvars[base]) if base in self.genvars else name
        if base in self.locals:
            return f"{self.module_path}.{self.locals[base]}.{name}"
        if self.scope_path and base in self.locals:
            return f"{self.module_path}.{self.scope_path}.{name}"
        return f"{self.module_path}.{name}"


@dataclass(frozen=True)
class BranchRef:
    condition: str
    refs: tuple[str, ...]
    condition_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class SelectInfo:
    kind: str
    msb: int | None = None
    lsb: int | None = None


@dataclass(frozen=True)
class RefMeta:
    id: str
    dynamic: bool = False
    width: tuple[int, int] | None = None
    signed: bool | None = None
    base_id: str = ""
    array_element: bool = False
    select: SelectInfo | None = None
    packed_dims: int = 1
    #: P215.3.2e: immediate-parent-first chain of selected element identities.
    #: ``q[1][1]`` carries ``(q[1], q)`` so one writer can materialize every
    #: intermediate parent width from its own semantic result type.
    parents: tuple[RefMeta, ...] = ()


@dataclass(frozen=True)
class SourceInfo:
    op: str = ""
    operands: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResolvedExpr:
    refs: tuple[str, ...] = ()
    condition: str = ""
    condition_refs: tuple[str, ...] = ()
    branches: tuple[BranchRef, ...] = ()
    leaves: tuple[BranchRef, ...] = ()
    source: SourceInfo | None = None
    ref_meta: tuple[RefMeta, ...] = ()
    constants: tuple[str, ...] = ()
    runtime_call: str = ""
    source_text: str = ""
    direct: bool = False


class ScopedSignalResolver:
    """Naming core; AST traversal will consume this in P211.3."""

    def qualify(self, name: str, ctx: ScopeContext) -> str:
        return ctx.qualify(name)

    def resolve_names(self, names: Iterable[str], ctx: ScopeContext) -> tuple[str, ...]:
        out: list[str] = []
        for name in names:
            qualified = self.qualify(name, ctx)
            if qualified and qualified not in out:
                out.append(qualified)
        return tuple(out)


_OP_TEXT = {
    "LogicalAnd": "&&", "LogicalOr": "||",
    "Equality": "==", "Inequality": "!=",
    "LessThan": "<", "LessThanEqual": "<=",
    "GreaterThan": ">", "GreaterThanEqual": ">=",
    "Add": "+", "Subtract": "-", "Multiply": "*",
    "Divide": "/", "Mod": "%",
    "BinaryAnd": "&", "BinaryOr": "|", "BinaryXor": "^",
    "LogicalShiftLeft": "<<", "LogicalShiftRight": ">>",
}


def _layout_named_value(r: _AstResolver, expr: object) -> RefMeta:
    sym = getattr(expr, "symbol", None)
    width, signed, is_array, dims = _symbol_layout(sym)
    ref = r._atom(expr, True, r.ctx)
    return RefMeta(id=ref, width=width, signed=signed,
                   base_id=ref, array_element=is_array,
                   dynamic=False, packed_dims=dims)


def _value_parents(value_expr: object, value_meta: RefMeta | None) -> tuple[RefMeta, ...]:
    if value_meta is None or not value_meta.id:
        return ()
    return (value_meta,) + value_meta.parents


def _element_select_kind(value_expr: object,
                         remaining_dims: int) -> tuple[str, bool]:
    """Classify an ElementSelect from structure, never a fabricated width.

    A select directly on an unpacked array is an array element; a packed select
    whose result still has remaining packed dimensions is an element; a select
    that yields a scalar packed value is a bit.  ``logic [1:0][7:0] m[2]``
    m[0] is an array element, m[0][1] a packed sub-element, q[1][1][3] a bit.
    """
    value_ty = getattr(value_expr, "type", None)
    if bool(getattr(value_ty, "isUnpackedArray", False)):
        return "element", True
    return ("element", False) if remaining_dims > 0 else ("bit", False)


def _layout_element_select(r: _AstResolver, expr: object) -> RefMeta:
    """Select-aware element/bit layout from the select's own result type.

    The old code read ``value.symbol``; a nested ``ElementSelect`` has no
    symbol, so ``q[1][1]`` collapsed to 1 bit.  The semantic result type is
    authoritative for the selected value, and its ``value`` path is the immediate
    parent identity.
    """
    value_expr = getattr(expr, "value", None)
    base = r._ref_path(value_expr)
    value_meta = r.layout(value_expr) if value_expr is not None else None
    result_ty = getattr(expr, "type", None)
    width, signed = _type_layout(result_ty)
    remaining_dims = _packed_dimensions(result_ty)
    kind, array_element = _element_select_kind(value_expr, remaining_dims)
    selector = getattr(expr, "selector", None)
    select_text = r._select_text(selector)
    index = r._const_value(selector)
    dynamic = r.is_dynamic(expr) or bool(getattr(value_meta, "dynamic", False))
    ref_id = f"{base}[{select_text}]"
    parents = _value_parents(value_expr, value_meta)
    if kind == "bit":
        select = (SelectInfo("bit", index, index) if index is not None
                  else SelectInfo("dynamic"))
        return RefMeta(id=ref_id, width=width, signed=signed, base_id=base,
                       array_element=False, select=select, dynamic=dynamic,
                       packed_dims=0, parents=parents)
    select = SelectInfo("element", index if not dynamic else None, None)
    return RefMeta(id=ref_id, width=width, signed=signed, base_id=base,
                   array_element=array_element, select=select, dynamic=dynamic,
                   packed_dims=remaining_dims, parents=parents)


def _layout_range_select(r: _AstResolver, expr: object) -> RefMeta:
    value_expr = getattr(expr, "value", None)
    base = r._ref_path(value_expr)
    value_meta = r.layout(value_expr) if value_expr is not None else None
    result_ty = getattr(expr, "type", None)
    width, signed = _type_layout(result_ty)
    left = r._const_value(getattr(expr, "left", None))
    right = r._const_value(getattr(expr, "right", None))
    sel = SelectInfo("range", left, right)
    if left is not None and right is not None:
        bits = abs(left - right) + 1
        width = (bits - 1, 0)
    return RefMeta(id=f"{base}[{r._select_text(getattr(expr, 'left', None))}:"
                      f"{r._select_text(getattr(expr, 'right', None))}]",
                   width=width, signed=signed, base_id=base,
                   array_element=False, select=sel,
                   dynamic=r.is_dynamic(expr),
                   packed_dims=_packed_dimensions(result_ty),
                   parents=_value_parents(value_expr, value_meta))


class _AstResolver:
    """Semantic-AST traversal behind ScopedSignalResolver."""

    def __init__(self, ctx: ScopeContext):
        self.ctx = ctx

    @staticmethod
    def _kind(expr: object) -> str:
        return str(getattr(expr, "kind", ""))

    @staticmethod
    def _atom(expr: object, qualify: bool, ctx: ScopeContext) -> str:
        sym = getattr(expr, "symbol", None)
        if sym is not None:
            name = str(safe_attr(sym, "name", "") or "")
        else:
            name = str(getattr(getattr(expr, "identifier", None), "value", "") or "")
        if not name:
            return ""
        return ctx.qualify(name) if qualify else name

    def _path_compound(self, expr: object, kind: str) -> str:
        if "ScopedName" in kind:
            left = self.path(getattr(expr, "left", None))
            right = self.path(getattr(expr, "right", None))
            return f"{left}.{right}" if left and right else (left or right)
        if "MemberAccess" in kind:
            base = self.path(getattr(expr, "value", None))
            member = str(safe_attr(getattr(expr, "member", None), "name", "") or "")
            return f"{base}.{member}" if base and member else base
        if "HierarchicalValue" in kind:
            return self._interface_path(expr)
        return ""

    @staticmethod
    def _interface_port_name(module: object, decl_name: str) -> str:
        for port in getattr(module, "body", None) or []:
            if "InterfacePort" not in str(getattr(port, "kind", "")):
                continue
            idef = getattr(port, "interfaceDef", None)
            if idef is None or str(safe_attr(idef, "name", "") or "") != decl_name:
                continue
            pname = str(safe_attr(port, "name", "") or "")
            if pname:
                return pname
        return ""

    def _interface_path(self, expr: object) -> str:
        sym = getattr(expr, "symbol", None)
        member = str(safe_attr(sym, "name", "") or "")
        decl_name = str(safe_attr(
            getattr(sym, "declaringDefinition", None), "name", "") or "")
        if member and decl_name and self.ctx.module is not None:
            port = self._interface_port_name(self.ctx.module, decl_name)
            if port:
                return f"{self.ctx.module_path}.{port}.{member}"
        # Generate/instance-scoped hierarchical value: the semantic symbol
        # carries the canonical path (top.g[0].q).  Interface members are
        # resolved above because their hierarchicalPath is the type path.
        return str(safe_attr(sym, "hierarchicalPath", "") or "")

    def layout(self, expr: object) -> RefMeta:
        if kind_matches(expr, "NamedValue", "IdentifierName"):
            return _layout_named_value(self, expr)
        if kind_matches(expr, "ElementSelect"):
            return _layout_element_select(self, expr)
        if kind_matches(expr, "RangeSelect"):
            return _layout_range_select(self, expr)
        if kind_matches(expr, "HierarchicalValue", "MemberAccess", "ScopedName"):
            ref = self.path(expr)
            sym = getattr(expr, "symbol", None)
            width, signed, is_array, dims = _symbol_layout(sym)
            return RefMeta(id=ref, width=width, signed=signed, base_id=ref,
                           array_element=is_array, packed_dims=dims)
        return RefMeta(id="")

    def _select_info(self, sel: object) -> SelectInfo:
        val = self._const_value(sel)
        if val is not None:
            return SelectInfo("bit", val, val)
        return SelectInfo("dynamic")

    def path(self, expr: object) -> str:
        kind = self._kind(expr)
        if "NamedValue" in kind or "IdentifierName" in kind:
            return self._atom(expr, True, self.ctx)
        return self._path_compound(expr, kind)

    def _raw_atom(self, expr: object) -> str:
        kind = self._kind(expr)
        if "NamedValue" in kind or "IdentifierName" in kind:
            name = self._atom(expr, False, self.ctx)
            return str(self.ctx.genvars[name]) if name in self.ctx.genvars else name
        if "Literal" in kind:
            val = getattr(expr, "constant", None) or getattr(expr, "value", None)
            return str(getattr(val, "integer", val)) if val is not None else ""
        return ""

    def raw(self, expr: object) -> str:
        """Unqualified text for a selector/index inside a reference."""
        kind = self._kind(expr)
        atom = self._raw_atom(expr)
        if atom:
            return atom
        if "Binary" in kind:
            op = str(safe_attr(getattr(expr, "op", None), "name", "") or "").split(".")[-1]
            return (f"{self.raw(getattr(expr, 'left', None))} "
                    f"{_OP_TEXT.get(op, op or '?')} "
                    f"{self.raw(getattr(expr, 'right', None))}")
        if "Unary" in kind:
            return f"!{self.raw(getattr(expr, 'operand', None))}"
        return self.text(expr)

    def _ref_path(self, expr: object) -> str:
        path = self.path(expr)
        if path:
            return path
        if "ElementSelect" in self._kind(expr) or "RangeSelect" in self._kind(expr):
            refs = self._select_full(expr)
            return refs[0] if refs else ""
        return ""

    @staticmethod
    def _int_value(val: object) -> int | None:
        try:
            raw = getattr(val, "integer", None)
            return int(raw if raw is not None else str(val))
        except (TypeError, ValueError):
            return None

    def _named_const(self, expr: object) -> int | None:
        name = str(safe_attr(getattr(expr, "symbol", None), "name", "") or "")
        if name in self.ctx.genvars:
            return self._int_value(self.ctx.genvars[name])
        return self._int_value(getattr(getattr(expr, "symbol", None), "value", None))

    def _binary_const(self, expr: object) -> int | None:
        left = self._const_value(getattr(expr, "left", None))
        right = self._const_value(getattr(expr, "right", None))
        op = str(safe_attr(getattr(expr, "op", None), "name", "") or "").lower()
        if left is None or right is None:
            return None
        return left + right if "add" in op else left - right if "subtract" in op else None

    def _const_value(self, expr: object) -> int | None:
        kind = self._kind(expr)
        if "Literal" in kind:
            return self._int_value(
                getattr(expr, "constant", None) or getattr(expr, "value", None))
        if "NamedValue" in kind:
            return self._named_const(expr)
        if "Binary" in kind:
            return self._binary_const(expr)
        return None

    def _select_text(self, expr: object) -> str:
        val = self._const_value(expr)
        return str(val) if val is not None else (self.raw(expr) or "?")

    def _select_full(self, expr: object) -> list[str]:
        base = self._ref_path(getattr(expr, "value", None))
        if not base:
            return []
        if "ElementSelect" in self._kind(expr):
            return [f"{base}[{self._select_text(getattr(expr, 'selector', None))}]"]
        left = self._select_text(getattr(expr, "left", None))
        right = self._select_text(getattr(expr, "right", None))
        return [f"{base}[{left}:{right}]"]

    def is_dynamic(self, expr: object) -> bool:
        kind = self._kind(expr)
        if "ElementSelect" in kind:
            return not self._static_selector(getattr(expr, "selector", None))
        if "RangeSelect" in kind:
            return not (self._static_selector(getattr(expr, "left", None))
                        and self._static_selector(getattr(expr, "right", None)))
        return False

    def _static_selector(self, sel: object) -> bool:
        kind = self._kind(sel)
        if "Literal" in kind or "Integer" in kind:
            return True
        if "NamedValue" in kind:
            name = str(safe_attr(getattr(sel, "symbol", None), "name", "") or "")
            if name in self.ctx.genvars:
                return True
            sym_kind = str(safe_attr(getattr(sel, "symbol", None), "kind", "")).split(".")[-1]
            return sym_kind in ("Parameter", "LocalParameter", "EnumValue")
        if "Binary" in kind:
            return (self._static_selector(getattr(sel, "left", None))
                    and self._static_selector(getattr(sel, "right", None)))
        if "Unary" in kind or "Conversion" in kind:
            return self._static_selector(getattr(sel, "operand", None))
        return False

    def _is_const(self, expr: object) -> bool:
        if "NamedValue" not in self._kind(expr):
            return False
        sym = getattr(expr, "symbol", None)
        return str(safe_attr(sym, "kind", "")).split(".")[-1] in (
            "Parameter", "LocalParameter", "EnumValue", "Genvar")

    def _refs_select(self, expr: object, kind: str) -> list[str]:
        return self._select_full(expr)

    def _refs_replication(self, expr: object, _kind: str) -> list[str]:
        return self.refs(getattr(expr, "concat", None))

    def _refs_conditional(self, expr: object, _kind: str) -> list[str]:
        out: list[str] = []
        for c in getattr(expr, "conditions", None) or []:
            out.extend(self.refs(getattr(c, "expr", None)))
        out.extend(self.refs(getattr(expr, "left", None)))
        out.extend(self.refs(getattr(expr, "right", None)))
        return out

    def _refs_call(self, expr: object, _kind: str) -> list[str]:
        return [r for arg in getattr(expr, "arguments", None) or []
                for r in self.refs(arg)]

    def _refs_pair(self, expr: object, _kind: str) -> list[str]:
        return (self.refs(getattr(expr, "left", None))
                + self.refs(getattr(expr, "right", None)))

    def _refs_unary(self, expr: object, _kind: str) -> list[str]:
        return self.refs(getattr(expr, "operand", None))

    def _refs_concat(self, expr: object, _kind: str) -> list[str]:
        return [r for op in getattr(expr, "operands", None) or []
                for r in self.refs(op)]

    def _refs_inside(self, expr: object, _kind: str) -> list[str]:
        out = self.refs(getattr(expr, "left", None))
        for r in getattr(expr, "rangeList", None) or []:
            out += self.refs(getattr(r, "left", None))
            out += self.refs(getattr(r, "right", None))
        return out

    def _refs_extra(self, expr: object, kind: str) -> list[str]:
        handlers = (
            ("ElementSelect", self._refs_select),
            ("RangeSelect", self._refs_select),
            ("Conditional", self._refs_conditional),
            ("Call", self._refs_call),
            ("Invocation", self._refs_call),
            ("Assignment", self._refs_pair),
            ("Binary", self._refs_pair),
            ("Conversion", self._refs_unary),
            ("Unary", self._refs_unary),
            ("Concatenation", self._refs_concat),
            ("Replication", self._refs_replication),
            ("Inside", self._refs_inside),
            ("Dist", self._refs_inside),
        )
        for needle, handler in handlers:
            if needle in kind:
                return handler(expr, kind)
        return []

    def refs(self, expr: object) -> list[str]:
        if expr is None:
            return []
        kind = self._kind(expr)
        out: list[str] = []
        path = "" if self._is_const(expr) else self.path(expr)
        if path:
            out.append(path)
        out.extend(x for x in self._refs_extra(expr, kind) if x)
        seen: list[str] = []
        for ref in out:
            if ref and ref not in seen:
                seen.append(ref)
        return seen

    def _text_binary(self, expr: object) -> str:
        op = str(safe_attr(getattr(expr, "op", None), "name", "") or "").split(".")[-1]
        left = self.text(getattr(expr, "left", None))
        right = self.text(getattr(expr, "right", None))
        return f"{left} {_OP_TEXT.get(op, op or '?')} {right}"

    def _text_call(self, expr: object) -> str:
        name = str(safe_attr(getattr(expr, "subroutine", None), "name", "") or "")
        args = ", ".join(self.text(a) for a in (getattr(expr, "arguments", None) or []))
        return f"{name}({args})"

    def _text_unary(self, expr: object, _kind: str) -> str:
        return f"!{self.text(getattr(expr, 'operand', None))}"

    def _text_conditional(self, expr: object, _kind: str) -> str:
        return (f"{self.condition(expr)} ? {self.text(getattr(expr, 'left', None))}"
                f" : {self.text(getattr(expr, 'right', None))}")

    def _text_select(self, expr: object, kind: str) -> str:
        if "ElementSelect" in kind:
            base = self.display_path(getattr(expr, "value", None))
            return f"{base}[{self._select_text(getattr(expr, 'selector', None))}]"
        base = self.display_path(getattr(expr, "value", None))
        left = self._select_text(getattr(expr, "left", None))
        right = self._select_text(getattr(expr, "right", None))
        return f"{base}[{left}:{right}]"

    def _text_nonpath(self, expr: object, kind: str) -> str:
        if "Literal" in kind:
            val = getattr(expr, "constant", None) or getattr(expr, "value", None)
            return str(getattr(val, "integer", val)) if val is not None else ""
        handlers = (
            ("Binary", self._text_binary),
            ("Unary", self._text_unary),
            ("Conditional", self._text_conditional),
            ("Call", self._text_call),
            ("Invocation", self._text_call),
            ("ElementSelect", self._text_select),
            ("RangeSelect", self._text_select),
        )
        for needle, handler in handlers:
            if needle in kind:
                return handler(expr, kind) if handler.__code__.co_argcount == 3 else handler(expr)
        return ""

    def text(self, expr: object) -> str:
        if expr is None:
            return ""
        path = self.path(expr)
        return path or self._text_nonpath(expr, self._kind(expr))

    def _display_compound(self, expr: object, kind: str) -> str:
        if "ScopedName" in kind:
            left = self.display_path(getattr(expr, "left", None))
            right = self.display_path(getattr(expr, "right", None))
            return f"{left}.{right}" if left and right else (left or right)
        if "MemberAccess" in kind:
            base = self.display_path(getattr(expr, "value", None))
            member = str(safe_attr(getattr(expr, "member", None), "name", "") or "")
            return f"{base}.{member}" if base and member else base
        return ""

    def display_path(self, expr: object) -> str:
        kind = self._kind(expr)
        if "NamedValue" in kind or "IdentifierName" in kind:
            return self._atom(expr, False, self.ctx)
        return self._display_compound(expr, kind)

    def _display_binary(self, expr: object, _kind: str) -> str:
        op = str(safe_attr(getattr(expr, "op", None), "name", "") or "").split(".")[-1]
        return (f"{self.display(getattr(expr, 'left', None))} "
                f"{_OP_TEXT.get(op, op or '?')} "
                f"{self.display(getattr(expr, 'right', None))}")

    def _display_conditional(self, expr: object, _kind: str) -> str:
        return (f"{self.condition(expr)} ? {self.display(getattr(expr, 'left', None))}"
                f" : {self.display(getattr(expr, 'right', None))}")

    def _display_call(self, expr: object, _kind: str) -> str:
        name = str(safe_attr(getattr(expr, "subroutine", None), "name", "") or "")
        args = ", ".join(self.display(a) for a in (getattr(expr, "arguments", None) or []))
        return f"{name}({args})"

    def _display_select(self, expr: object, kind: str) -> str:
        base = self.display_path(getattr(expr, "value", None))
        if "ElementSelect" in kind:
            return f"{base}[{self.raw(getattr(expr, 'selector', None))}]"
        left = self.raw(getattr(expr, "left", None))
        right = self.raw(getattr(expr, "right", None))
        return f"{base}[{left}:{right}]"

    def _display_nonatom(self, expr: object, kind: str) -> str:
        if "Literal" in kind:
            return self._raw_atom(expr)
        if "ScopedName" in kind or "MemberAccess" in kind:
            return self._display_compound(expr, kind)
        handlers = (
            ("Binary", self._display_binary),
            ("Unary", self._display_unary),
            ("Conditional", self._display_conditional),
            ("Call", self._display_call),
            ("Invocation", self._display_call),
            ("ElementSelect", self._display_select),
            ("RangeSelect", self._display_select),
        )
        for needle, handler in handlers:
            if needle in kind:
                return handler(expr, kind) if handler.__code__.co_argcount == 3 else handler(expr)
        return ""

    def _display_unary(self, expr: object, _kind: str) -> str:
        return f"!{self.display(getattr(expr, 'operand', None))}"

    def display(self, expr: object) -> str:
        """Scope-relative public text; never module-qualified."""
        if expr is None:
            return ""
        kind = self._kind(expr)
        if "NamedValue" in kind or "IdentifierName" in kind:
            return self._atom(expr, False, self.ctx)
        return self._display_nonatom(expr, kind)

    def condition(self, expr: object) -> str:
        if expr is None:
            return ""
        conds = getattr(expr, "conditions", None)
        if "Conditional" in self._kind(expr) and conds:
            return " && ".join(
                self.display(getattr(c, "expr", None)) for c in conds
                if getattr(c, "expr", None) is not None)
        return self.display(expr)

    def condition_refs(self, expr: object) -> tuple[str, ...]:
        if expr is None:
            return ()
        conds = getattr(expr, "conditions", None)
        if "Conditional" in self._kind(expr) and conds:
            out: list[str] = []
            for c in conds:
                for ref in self.refs(getattr(c, "expr", None)):
                    if ref not in out:
                        out.append(ref)
            return tuple(out)
        return tuple(self.refs(expr))

    def branches(self, expr: object) -> tuple[BranchRef, ...]:
        if expr is None or "Conditional" not in self._kind(expr):
            return ()
        cond = self.condition(expr)
        crefs = self.condition_refs(expr)
        left = tuple(self.refs(getattr(expr, "left", None)))
        right = tuple(self.refs(getattr(expr, "right", None)))
        neg = f"!({cond})" if cond else ""
        return (BranchRef(cond, left, crefs), BranchRef(neg, right, crefs))


def _alias_target(ty: object) -> object | None:
    canonical = getattr(ty, "canonicalType", None)
    if canonical is not None and canonical is not ty:
        return canonical
    target = getattr(ty, "targetType", None)
    inner = getattr(target, "type", None) if target is not None else None
    if inner is not None and inner is not ty:
        return inner
    return None


def _canonical_type(ty: object) -> object:
    canonical = getattr(ty, "canonicalType", None)
    return canonical if canonical is not None else ty


def _packed_dimensions(ty: object) -> int:
    """Count packed dimensions (logic [7:0] -> 1; logic [1:0][7:0] -> 2)."""
    count = 0
    current = _canonical_type(ty)
    while current is not None and bool(getattr(current, "isPackedArray", False)):
        count += 1
        current = _canonical_type(getattr(current, "elementType", None))
    return count


def _flat_width_layout(ty: object) -> tuple[int, int] | None:
    """Flattened packed bit range, independent of the outermost declaration."""
    try:
        width = int(getattr(ty, "bitWidth", None))
    except (TypeError, ValueError):
        return None
    if width < 1:
        return None
    return (0, 0) if width == 1 else (width - 1, 0)


def _range_layout(ty: object,
                  signed: bool | None) -> tuple[tuple[int, int] | None, bool | None]:
    getter = getattr(ty, "getBitVectorRange", None)
    if callable(getter):
        text = str(getter())
        try:
            left, right = text.strip("[]").split(":")
            return (int(left), int(right)), signed
        except (ValueError, TypeError):
            return None, signed
    # Packed struct / union expose bitWidth but no declared range.
    try:
        width = int(getattr(ty, "bitWidth", None))
    except (TypeError, ValueError):
        return None, signed
    if width < 1:
        return None, signed
    return ((0, 0) if width == 1 else (width - 1, 0)), signed


def _type_layout(ty: object) -> tuple[tuple[int, int] | None, bool | None]:
    if ty is None:
        return None, None
    signed = getattr(ty, "isSigned", None)
    if getattr(ty, "isUnpackedArray", False):
        element = getattr(ty, "elementType", None)
        return _type_layout(element) if element is not None else (None, signed)
    alias = _alias_target(ty)
    if alias is not None:
        return _type_layout(alias)
    if _packed_dimensions(ty) > 1:
        flat = _flat_width_layout(ty)
        if flat is not None:
            return flat, signed
    if not getattr(ty, "hasFixedRange", False):
        return None, signed
    return _range_layout(ty, signed)


def type_layout(ty: object):
    """Public type-layout entry; keeps the scanner baseline on _type_layout."""
    return _type_layout(ty)


def _symbol_type(sym: object) -> object:
    """Declared type object for a semantic symbol, if available."""
    if sym is None:
        return None
    return (getattr(getattr(sym, "declaredType", None), "type", None)
            or getattr(sym, "type", None))


def _symbol_layout(
        sym: object) -> tuple[tuple[int, int] | None, bool | None, bool, int]:
    ty = _symbol_type(sym)
    is_array = bool(getattr(ty, "isUnpackedArray", False))
    width, signed = _type_layout(ty)
    if width is None:
        signed = None
    return width, signed, is_array, _packed_dimensions(ty)


def symbol_layout(sym: object):
    """Public symbol-layout entry; keeps the scanner baseline on _symbol_layout."""
    return _symbol_layout(sym)


_RUNTIME_CALLS = {"$random", "$urandom", "$urandom_range", "$time"}


def _call_name(expr: object) -> str:
    name = safe_attr(getattr(expr, "subroutine", None), "name", None)
    if name is None:
        name = getattr(expr, "subroutineName", None)
    return str(name or "")


def _child_collections(expr: object):
    for child in getattr(expr, "arguments", None) or []:
        yield child
    for child in getattr(expr, "operands", None) or []:
        yield child
    for c in getattr(expr, "conditions", None) or []:
        yield getattr(c, "expr", None)
    for rng in getattr(expr, "rangeList", None) or []:
        yield getattr(rng, "left", None)
        yield getattr(rng, "right", None)


def _child_exprs(expr: object):
    for attr in ("left", "right", "operand", "value", "concat"):
        child = getattr(expr, attr, None)
        if child is not None:
            yield child
    yield from _child_collections(expr)


def _collect_constants(r: _AstResolver, expr: object, out: list[str]) -> None:
    if expr is None:
        return
    kind = r._kind(expr)
    if r._is_const(expr) or "Literal" in kind:
        text = r.display(expr)
        if text and text not in out:
            out.append(text)
    for child in _child_exprs(expr):
        _collect_constants(r, child, out)


def _syntax_text(expr: object) -> str:
    text = safe_str(getattr(expr, "syntax", None)) if expr is not None else ""
    text = " ".join(text.split()) if text else ""
    if not text or text.startswith("Expression("):
        return ""
    return text


def _leaves(r: _AstResolver, expr: object) -> tuple[BranchRef, ...]:
    out: list[BranchRef] = []

    def walk(node: object, path: tuple[str, ...]) -> None:
        if node is None:
            return
        if "Conditional" not in r._kind(node):
            refs = tuple(r.refs(node))
            if refs:
                out.append(BranchRef(" && ".join(path), refs))
            return
        cond = r.condition(node)
        true_path = path + ((cond,) if cond else ())
        false_cond = f"!({cond})" if cond else ""
        false_path = path + ((false_cond,) if false_cond else ())
        walk(getattr(node, "left", None), true_path)
        walk(getattr(node, "right", None), false_path)

    walk(expr, ())
    return tuple(out)


def _source_info(r: _AstResolver, expr: object) -> SourceInfo | None:
    kind = r._kind(expr)
    if "Binary" in kind:
        op = str(safe_attr(getattr(expr, "op", None), "name", "") or "").split(".")[-1]
        return SourceInfo(op=_OP_TEXT.get(op, op), operands=tuple(r.refs(expr)))
    if "Unary" in kind or "Call" in kind or "Invocation" in kind:
        name = ("!" if "Unary" in kind else
                str(safe_attr(getattr(expr, "subroutine", None), "name", "") or ""))
        return SourceInfo(op=name, operands=tuple(r.refs(expr)))
    return None


def _strip_implicit_conversions(expr: object) -> object:
    """Strip only adapter-inserted implicit casts; keep user casts visible."""
    node = expr
    while node is not None and kind_matches(node, "Conversion", "ImplicitCast"):
        if not bool(getattr(node, "isImplicit", False)):
            break
        node = getattr(node, "operand", None)
    return node


def _is_direct_ref(expr: object) -> bool:
    """True only for a bare ref / bit-select / range-select (implicit casts ok)."""
    core = _strip_implicit_conversions(expr)
    return kind_matches(core, "NamedValue", "IdentifierName",
                        "RangeSelect", "ElementSelect")


def _is_array_interface_member(r: _AstResolver, expr: object) -> bool:
    """True for a member of an unpacked-array interface port (explicit unknown).

    Port array membership is a declaration fact; the member symbol itself is a
    scalar packed value, so this must look at the interface port declaration and
    never infer array-ness from the member name.
    """
    sym = getattr(expr, "symbol", None)
    decl_name = str(safe_attr(
        getattr(sym, "declaringDefinition", None), "name", "") or "")
    module = r.ctx.module
    if not decl_name or module is None:
        return False
    for port in getattr(module, "body", None) or []:
        if not kind_matches(port, "InterfacePort"):
            continue
        idef = getattr(port, "interfaceDef", None)
        if idef is None or str(safe_attr(idef, "name", "") or "") != decl_name:
            continue
        port_ty = getattr(port, "type", None)
        if bool(getattr(port_ty, "isUnpackedArray", False)):
            return True
        # Interface ports expose their unpacked dimensions as ``declaredRange``
        # even though ``type`` is not an unpacked-array type object.
        if bool(getattr(port, "declaredRange", None)):
            return True
    return False


def _collect_leaf_metas(r: _AstResolver, expr: object,
                        out: dict[str, RefMeta]) -> None:
    """One recursive walk giving every data leaf its own RefMeta.

    Selects are leaves: their parent chain is carried inside the single
    ``RefMeta.parents`` tuple, so a nested select is not flattened into a
    second expression-level layout.  Conditions/arguments/concat operands are
    walked so a multi-ref concat/cast/ternary keeps per-ref metadata.
    """
    if expr is None:
        return
    if kind_matches(expr, "NamedValue", "IdentifierName"):
        meta = _layout_named_value(r, expr)
        if meta.id and meta.id not in out:
            out[meta.id] = meta
        return
    if kind_matches(expr, "ElementSelect", "RangeSelect"):
        meta = r.layout(expr)
        if meta.id and meta.id not in out:
            out[meta.id] = meta
        return
    if kind_matches(expr, "HierarchicalValue"):
        # R8: hierarchical instance signals and non-array interface-member keys
        # take their declared layout from the same symbol authority as whole
        # identifiers (no width/name guess).  An unpacked-array interface port
        # member stays explicit unknown (3.3b/3.3d control).
        if _is_array_interface_member(r, expr):
            return
        meta = r.layout(expr)
        if meta.packed_dims == 0 and not meta.array_element:
            meta = RefMeta(id=meta.id, base_id=meta.base_id,
                           width=meta.width, signed=meta.signed,
                           array_element=meta.array_element,
                           dynamic=meta.dynamic, select=meta.select,
                           packed_dims=1, parents=meta.parents)
        if meta.id and meta.id not in out:
            out[meta.id] = meta
        return
    for child in _child_exprs(expr):
        _collect_leaf_metas(r, child, out)


def _resolved_ref_meta(r: _AstResolver, expr: object,
                       refs: tuple[str, ...]) -> tuple[RefMeta, ...]:
    leaves: dict[str, RefMeta] = {}
    _collect_leaf_metas(r, expr, leaves)
    metas: list[RefMeta] = []
    for ref in refs:
        meta = leaves.get(ref)
        if meta is None:
            # Unknown leaf: explicit None layout, never a fabricated width.
            meta = RefMeta(id=ref, base_id=ref)
        metas.append(meta)
    return tuple(metas)


def resolve_expr(expr: object, ctx: ScopeContext) -> ResolvedExpr:
    """Resolve one semantic expression; the only AST traversal entry point."""
    r = _AstResolver(ctx)
    core = unwrap(expr)
    refs = tuple(r.refs(expr))
    consts: list[str] = []
    _collect_constants(r, expr, consts)
    runtime = _call_name(core) if "Call" in r._kind(core) or "Invocation" in r._kind(core) else ""
    meta = _resolved_ref_meta(r, expr, refs)
    return ResolvedExpr(refs=refs, condition=r.condition(core),
                        condition_refs=r.condition_refs(core),
                        branches=r.branches(core), leaves=_leaves(r, core),
                        source=_source_info(r, core),
                        ref_meta=meta, constants=tuple(consts),
                        runtime_call=runtime if runtime in _RUNTIME_CALLS else "",
                        source_text=_syntax_text(expr),
                        direct=_is_direct_ref(expr))
