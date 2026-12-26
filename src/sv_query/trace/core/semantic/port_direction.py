"""P215.4e single port direction authority (M5).

Closed enum: ``input | output | inout | ref | interface | unknown``.

This is the ONLY semantic direction resolver.  It reads the pyslang
``ArgumentDirection`` / interface port symbol / modport member declaration; it
never defaults a port to ``input`` and never guesses from a name or ``NodeKind``.
"""

from __future__ import annotations

from typing import Any

DIRECTIONS = ("input", "output", "inout", "ref", "interface", "unknown")

#: Exact pyslang ``ArgumentDirection`` enum-name -> closed enum.  Structural
#: enum lookup, never substring/name heuristics.
_DIRECTION_BY_ENUM_NAME = {
    "In": "input",
    "Input": "input",
    "Out": "output",
    "Output": "output",
    "InOut": "inout",
    "Inout": "inout",
    "Ref": "ref",
    # Structural ``str()`` representation of the pyslang enum (fixed names).
    "ArgumentDirection.In": "input",
    "ArgumentDirection.Out": "output",
    "ArgumentDirection.InOut": "inout",
    "ArgumentDirection.Ref": "ref",
}
_MEMBER_DIRECTION = {"input": "input", "output": "output", "inout": "inout"}


def normalize_direction_name(raw: object) -> str:
    """Map a pyslang ``ArgumentDirection`` enum name to the closed enum.

    Accepts either the enum (``raw.name == "In"``) or its structural string
    representation (``"ArgumentDirection.In"``).  The lookup is a fixed
    enum-name dictionary; it never inspects or splits signal/port names.
    """
    if raw is None:
        return "unknown"
    return _DIRECTION_BY_ENUM_NAME.get(str(getattr(raw, "name", raw) or ""), "unknown")


def port_direction(port_or_symbol: Any) -> str:
    """Return the closed-enum direction for a port declaration/symbol.

    ``interfaceDef`` present (and no discrete direction) -> ``interface``.
    Missing/undeclared/unparseable -> ``unknown`` (never ``input``).
    """
    if port_or_symbol is None:
        return "unknown"
    # Whole interface port: no ArgumentDirection, interfaceDef set.
    if getattr(port_or_symbol, "interfaceDef", None) is not None:
        return "interface"
    direction = normalize_direction_name(getattr(port_or_symbol, "direction", None))
    if direction != "unknown":
        return direction
    # Some interface ports expose only a modport/interface symbol.
    if getattr(port_or_symbol, "modport", None) is not None:
        return "interface"
    return "unknown"


def get_name_and_direction(port_decl: Any) -> tuple[str, str]:
    """Compatibility shape ``(name, direction)`` delegating to the helper."""
    name = ""
    try:
        raw_name = getattr(port_decl, "name", None)
        if raw_name is not None:
            name = str(raw_name)
    except (UnicodeDecodeError, TypeError):
        name = ""
    return name, port_direction(port_decl)


def modport_member_direction(adapter: Any, interface_name: str,
                             modport_name: str | None,
                             member: str) -> str:
    """Member direction from the interface modport declaration, or unknown."""
    if not interface_name or not member:
        return "unknown"
    getter = getattr(adapter, "get_interface_modport_signals", None)
    if not callable(getter):
        return "unknown"
    try:
        signals = getter(interface_name, modport_name)
    except Exception:
        return "unknown"
    if not isinstance(signals, dict):
        return "unknown"
    raw = signals.get(member)
    if raw is None:
        return "unknown"
    return _MEMBER_DIRECTION.get(str(raw), "unknown")
