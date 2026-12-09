"""P211 canonical scope resolver — naming core.

This is the first piece of the P211 root fix: one place that turns a lexical
name into a canonical node id. AST traversal is migrated in P211.3; no
extractor is wired to this module yet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping


@dataclass(frozen=True)
class ScopeContext:
    """Lexical scope of one expression occurrence."""

    module_path: str
    scope_path: str = ""
    locals: Mapping[str, str] = field(default_factory=dict)
    genvars: Mapping[str, str | int] = field(default_factory=dict)

    @classmethod
    def from_legacy_ctx(cls, module_path: str, ctx: Mapping | None) -> "ScopeContext":
        ctx = ctx or {}
        scope = str(ctx.get("__scope_path__") or "")
        local_map = {str(k): str(v) for k, v in (ctx.get("__scope_local_map__") or {}).items()}
        for name in ctx.get("__scope_locals__") or ():
            local_map.setdefault(str(name), scope)
        genvars = {str(k): v for k, v in ctx.items() if not str(k).startswith("__")}
        return cls(module_path=module_path, scope_path=scope,
                   locals=local_map, genvars=genvars)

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


@dataclass(frozen=True)
class ResolvedExpr:
    refs: tuple[str, ...] = ()
    condition: str = ""
    branches: tuple[BranchRef, ...] = ()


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
