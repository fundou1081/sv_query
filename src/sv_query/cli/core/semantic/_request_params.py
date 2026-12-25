"""Single request-echo authority (P223 B10).

Every command envelope echoes the *request* exactly once through this helper so
no command re-spells ``str(file)`` (which produced ``"None"``) or silently drops
``filelist``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


def request_params(file: Path | str | None, filelist: str | None,
                   **extra: Any) -> dict[str, Any]:
    """Build the canonical request echo for a command envelope."""
    out: dict[str, Any] = {
        "file": str(file) if file else None,
        "filelist": filelist,
    }
    out.update(extra)
    return out
