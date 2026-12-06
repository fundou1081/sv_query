"""Explicit state passed to graph-builder passes (P204.7.3 pilot)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..graph.models import SignalGraph


@dataclass
class GraphBuildContext:
    """Shared graph plus adapter; derived caches will get explicit fields."""

    graph: SignalGraph
    adapter: Any = None
    instance_paths: list[tuple[str, object]] | None = None
    struct_members: dict[str, set[str]] | None = None
    struct_layouts: dict[str, dict[str, tuple[int, int]]] | None = None
    target_module: str | None = None
    root: Any = None
    extractors: dict[str, Any] | None = None
