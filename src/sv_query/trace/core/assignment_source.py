"""Semantic assignment source locations normalized to disk line numbers."""
from __future__ import annotations

from pathlib import Path

from .source_assignment import compiled_line_shift


def _was_timescale_injected(compiler, filename: str) -> bool:
    injected = getattr(compiler, "timescale_injected", {}) or {}
    was = injected.get(filename)
    if was is None:
        name = Path(filename).name
        was = next((v for k, v in injected.items() if Path(k).name == name), False)
    return bool(was)


def _compiler_text(compiler, filename: str) -> str:
    sources = getattr(compiler, "sources", {}) or {}
    name = Path(filename).name
    return next((t for k, t in sources.items() if Path(k).name == name), "")


def disk_line(adapter, filename: str, line: int) -> int:
    """Map a preprocessed semantic line back to the on-disk file line."""
    if not filename or not line:
        return line
    compiler = getattr(adapter, "_compiler", None)
    text = _compiler_text(compiler, filename)
    shared = "svq-shared-macros" in text
    if _was_timescale_injected(compiler, filename) and not shared:
        shift = 1
    else:
        shift = compiled_line_shift(filename, text) if text else 0
    return max(1, line - shift)
