"""Shared source-line assignment scanner.

P180: one implementation for CLI evidence/profile and resolver fallback.
The scanner is deliberately textual: it chooses an LHS assignment inside a
branch. Reset identity is semantic and is not inferred from names here.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)


def source_expr_present(source_expr: str, text: str) -> bool:
    """RHS presence with identifier boundaries (no `data` in `metadata`)."""
    expr = " ".join((source_expr or "").split())
    if not expr or not text:
        return False
    if "." not in expr and re.fullmatch(
            r"[A-Za-z_$][A-Za-z0-9_$]*", expr):
        return signal_token_present(expr, text)
    pattern = re.escape(expr).replace(r"\ ", r"\s+")
    return bool(re.search(rf"(?<![A-Za-z0-9_$]){pattern}(?![A-Za-z0-9_$])", text))


def _without_string_literals(text: str) -> str:
    # Double-quoted SystemVerilog strings only; single quotes are number bases
    # (`8'hFF`, `4'b10`), not string delimiters.
    return re.sub(r'"(?:\\.|[^"\\])*"', " ", text or "")


def signal_token_present(signal: str, text: str) -> bool:
    """Whole-identifier match of the signal leaf (no `data` in `metadata`).

    String literals are blanked first: a debug message like ``"trap"`` must not
    verify evidence for the signal ``trap``.
    """
    leaf = (signal or "").rsplit(".", 1)[-1].split("[", 1)[0]
    if not leaf or not text:
        return False
    code = _without_string_literals(text)
    return bool(re.search(rf"(?<![A-Za-z0-9_$]){re.escape(leaf)}(?![A-Za-z0-9_$])", code))


def strip_block_comments(text: str) -> str:
    def _blank(match):
        return "".join("\n" if ch == "\n" else " " for ch in match.group(0))
    return re.sub(r"/\*.*?\*/", _blank, text, flags=re.S)


def _blank_parenthesized(code: str) -> str:
    """Blank every parenthesized group (conditions, calls, event controls)."""
    out = []
    depth = 0
    for ch in code:
        if ch == "(":
            depth += 1
            out.append(" ")
        elif ch == ")":
            depth = max(0, depth - 1)
            out.append(" ")
        else:
            out.append(" " if depth else ch)
    return "".join(out)


def line_is_lhs(text: str, signal: str) -> bool:
    leaf = (signal or "").rsplit(".", 1)[-1].split("[", 1)[0]
    if not leaf:
        return False
    code = strip_block_comments(text or "")
    code = _without_string_literals(code)
    code = code.split("//")[0]
    if re.match(r"^\s*(?:logic|wire|reg|bit|input|output|inout|parameter|localparam|constraint|`define)\b",
                code):
        return False
    code = _blank_parenthesized(code)
    # Any statement position (after ; begin else end label) may hold the LHS.
    prefix = r"(?:[A-Za-z_$][\w$]*\s*\.\s*)*"
    pat = re.compile(
        rf"(?<![\w$]){prefix}{re.escape(leaf)}(?![\w$])"
        rf"\s*(?:\[[^\]]+\])?\s*(?:<=|=(?!=))")
    return bool(pat.search(code))


def _literal_value(token: str) -> int | None:
    token = token.replace("_", "").strip()
    if "'" not in token:
        try:
            return int(token)
        except ValueError:
            return None
    width, rest = token.split("'", 1)
    if not rest:
        return None
    base = rest[0].lower()
    digits = rest[1:]
    if not digits or re.search(r"[xz]", digits, re.I):
        return None
    try:
        return int(digits, {"b": 2, "d": 10, "h": 16, "o": 8}.get(base, 10))
    except ValueError:
        return None


def condition_literal_value(cond: str) -> int | None:
    """Value of a comparison literal, or None for non-literals."""
    m = re.search(
        r"(?:==|!=)\s*((?:\d+\s*)?'[bdhoBDHO][0-9a-fA-FxXzZ_]+|\d+)",
        cond or "", re.I)
    if not m:
        return None
    return _literal_value(m.group(1))


def find_functional_assignment(signal: str, file_text: str,
                               start: int, end: int) -> tuple[int, str] | None:
    """Find the last LHS assignment line for a signal in a source range.

    No reset/functional branch classification is performed here; reset identity
    is semantic (P199.21) and evidence selection is P199.23.
    """
    lines = strip_block_comments(file_text).splitlines()
    lo = max(0, start - 1)
    hi = min(len(lines), end if end else len(lines))
    candidates = [i for i in range(lo, hi) if line_is_lhs(lines[i], signal)]
    if not candidates:
        return None
    idx = candidates[-1]
    return idx + 1, lines[idx].strip()


def find_assignment_near(signal: str, file_text: str,
                         hint: int, window: int = 16) -> tuple[int, str] | None:
    """Find the nearest LHS assignment line; no reset-name filtering."""
    lines = strip_block_comments(file_text).splitlines()
    hint = int(hint or 1)
    lo = max(0, hint - window - 1)
    hi = min(len(lines), hint + window)
    candidates = [i for i in range(lo, hi) if line_is_lhs(lines[i], signal)]
    if not candidates:
        return None
    idx = min(candidates, key=lambda i: abs((i + 1) - hint))
    return idx + 1, lines[idx].strip()


def compiled_line_shift(filename: str, full_text: str) -> int:
    """Return 1 when preprocessing prepended a timescale line."""
    if not full_text or not full_text.lstrip().startswith("`timescale"):
        return 0
    # A shared-macro prefix resets the reported line with a `line directive,
    # so the timescale prepend no longer shifts evidence.
    if "svq-shared-macros" in full_text:
        return 0
    try:
        disk = Path(filename).read_text(errors="ignore")
    except OSError as exc:
        logger.debug("compiled_line_shift read failed for %s: %s", filename, exc)
        return 0
    return 0 if disk.lstrip().startswith("`timescale") else 1
