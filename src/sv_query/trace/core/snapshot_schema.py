"""P215.5 snapshot envelope / graph schema version axes (single owner).

Two independent version axes live here:

* :data:`SNAPSHOT_VERSION` — the snapshot *envelope* (``data["version"]``).
* :data:`GRAPH_SCHEMA_VERSION` — the graph *payload* node/edge/endpoint schema
  (``data["graph_version"]``).

They never mirror each other: a missing ``graph_version`` is always the legacy
``1.0`` graph schema, independent of the envelope.  Endpoint kinds are gated by
the graph schema version, and an envelope ``1.0`` cannot carry a ``2.0`` graph.

This module is the only place the ``1.0``/``2.0`` literals are defined; call
sites must import from here instead of re-spelling the strings.
"""
from __future__ import annotations

from .graph.endpoints import ALL_ENDPOINT_KINDS, LEGACY_ENDPOINT_KINDS

#: Envelope written by every current snapshot writer.
SNAPSHOT_VERSION = "2.0"
#: Envelope emitted by pre-P215.5 writers; still readable.
LEGACY_SNAPSHOT_VERSION = "1.0"
SUPPORTED_SNAPSHOT_VERSIONS = frozenset(
    {LEGACY_SNAPSHOT_VERSION, SNAPSHOT_VERSION})

#: Graph payload schema written by every current ``SignalGraph.to_dict()``.
GRAPH_SCHEMA_VERSION = "2.0"
#: Graph schema implied by a payload that omits ``graph_version``.
LEGACY_GRAPH_SCHEMA_VERSION = "1.0"

#: Admissible endpoint kinds per graph schema version (D4).
ENDPOINT_KINDS_BY_GRAPH_VERSION = {
    LEGACY_GRAPH_SCHEMA_VERSION: LEGACY_ENDPOINT_KINDS,
    GRAPH_SCHEMA_VERSION: ALL_ENDPOINT_KINDS,
}


def effective_graph_version(data: dict) -> str:
    """Return the payload graph-schema version.

    Missing ``graph_version`` means the legacy ``1.0`` schema, **always** — it
    is never inferred from, or mirrored to, the envelope ``version``.  A
    present but non-string value (including ``null``) is a structured invalid
    snapshot, not a hashability ``TypeError``.
    """
    value = data.get("graph_version", LEGACY_GRAPH_SCHEMA_VERSION)
    if not isinstance(value, str):
        raise ValueError(
            f"invalid snapshot: graph_version must be a string, "
            f"got {value!r}")
    return value


def validate_snapshot_envelope(data: dict, tag: str = "") -> None:
    """Envelope membership only (``1.0``/``2.0``; missing/unknown rejected)."""
    version = data.get("version")
    if not isinstance(version, str) or version not in SUPPORTED_SNAPSHOT_VERSIONS:
        raise ValueError(
            f"unsupported snapshot version {version!r} for {tag or '<snapshot>'}; "
            f"supported: {sorted(SUPPORTED_SNAPSHOT_VERSIONS)}")


def stamp_snapshot_envelope(data: dict) -> None:
    """Overwrite the envelope with the current version (never ``setdefault``)."""
    data["version"] = SNAPSHOT_VERSION


def _validate_edge_end_kinds(edge: dict, allowed: frozenset[str]) -> None:
    src = edge.get("src", "?")
    dst = edge.get("dst", "?")
    for key in ("src_end", "dst_end"):
        end = edge.get(key)
        if not isinstance(end, dict):
            continue
        kind = end.get("kind")
        if kind is None:
            continue
        if not isinstance(kind, str):
            raise ValueError(
                f"invalid snapshot: endpoint kind must be a string on edge "
                f"{src} -> {dst}, got {kind!r}")
        if kind not in ALL_ENDPOINT_KINDS:
            raise ValueError(
                f"unknown endpoint kind {kind!r} on edge {src} -> {dst}")
        if kind not in allowed:
            raise ValueError(
                f"endpoint kind {kind!r} requires graph schema "
                f"{GRAPH_SCHEMA_VERSION!r} on edge {src} -> {dst}")


def _validate_cross_rule(data: dict, graph_version: str) -> None:
    """``envelope 1.0`` cannot carry ``graph schema 2.0`` (recognized V only)."""
    envelope = data.get("version")
    if envelope != LEGACY_SNAPSHOT_VERSION:
        return
    if envelope in SUPPORTED_SNAPSHOT_VERSIONS and graph_version != LEGACY_GRAPH_SCHEMA_VERSION:
        raise ValueError(
            f"envelope 1.0 cannot carry graph schema {graph_version!r}")


_MAX_SNAPSHOT_DEPTH = 200
_MISSING = object()


def _check_depth(value, max_depth: int = _MAX_SNAPSHOT_DEPTH) -> None:
    """Iteratively bound JSON nesting; a too-deep payload is invalid."""
    stack = [(value, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            raise ValueError(
                f"invalid snapshot: nesting depth exceeds {max_depth}")
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)


def _validate_containers(data: dict) -> None:
    """``nodes``/``edges`` must be lists of objects when present."""
    for key in ("nodes", "edges"):
        value = data.get(key, _MISSING)
        if value is _MISSING:
            # Absent containers are malformed (unknown graph shape), while an
            # explicit empty list is a valid empty graph.
            raise ValueError(
                f"invalid snapshot: missing {key} container")
        if not isinstance(value, list):
            raise ValueError(
                f"invalid snapshot: {key} must be a list, got {type(value).__name__}")
        for item in value:
            if not isinstance(item, dict):
                raise ValueError(
                    f"invalid snapshot: {key} entries must be objects, "
                    f"got {type(item).__name__}")


_PARAM_ENTRY_KEYS = frozenset({"module_type", "parameters"})
_PARAM_ROW_KEYS = frozenset(
    {"name", "value", "is_overridden", "is_local_param"})


def _validate_param_row(path: str, index: int, row) -> None:
    if not isinstance(row, dict):
        raise ValueError(
            f"invalid snapshot: instance_parameters[{path!r}].parameters"
            f"[{index}] must be an object")
    keys = set(row)
    if keys != _PARAM_ROW_KEYS:
        raise ValueError(
            f"invalid snapshot: instance_parameters[{path!r}].parameters"
            f"[{index}] keys must be {sorted(_PARAM_ROW_KEYS)}")
    if not isinstance(row["name"], str):
        raise ValueError(
            f"invalid snapshot: parameter name must be a string at {path}")
    if row["value"] is not None and not isinstance(row["value"], str):
        raise ValueError(
            f"invalid snapshot: parameter value must be string|null at {path}")
    for key in ("is_overridden", "is_local_param"):
        if not isinstance(row[key], bool):
            raise ValueError(
                f"invalid snapshot: parameter {key} must be a boolean at {path}")


def _validate_param_entry(path: str, entry) -> None:
    if not isinstance(entry, dict):
        raise ValueError(
            f"invalid snapshot: instance_parameters[{path!r}] must be an "
            "object")
    if set(entry) != _PARAM_ENTRY_KEYS:
        raise ValueError(
            f"invalid snapshot: instance_parameters[{path!r}] keys must be "
            f"{sorted(_PARAM_ENTRY_KEYS)}")
    mtype = entry["module_type"]
    if mtype is not None and not isinstance(mtype, str):
        raise ValueError(
            f"invalid snapshot: module_type must be string|null at {path}")
    rows = entry["parameters"]
    if not isinstance(rows, list):
        raise ValueError(
            f"invalid snapshot: parameters must be a list at {path}")
    for index, row in enumerate(rows):
        _validate_param_row(path, index, row)


def validate_instance_parameters(data: dict) -> None:
    """Strict additive ``instance_parameters`` metadata validation.

    Absent or explicit ``null`` = legacy unknown (allowed).  Present must be an
    object mapping non-empty path -> object with only ``module_type``
    (string|null) and ``parameters`` (list of row objects with exactly
    ``name``/``value``/``is_overridden``/``is_local_param``).
    """
    value = data.get("instance_parameters", None)
    if value is None:
        return
    if not isinstance(value, dict):
        raise ValueError(
            "invalid snapshot: instance_parameters must be an object")
    for path, entry in value.items():
        if not isinstance(path, str) or not path:
            raise ValueError(
                "invalid snapshot: instance_parameters keys must be non-empty "
                "strings")
        _validate_param_entry(path, entry)


def validate_graph_payload(data: dict) -> None:
    """Validate graph schema/endpoints, the ``V``/``G`` cross-rule, and metadata.

    Owns four checks (P2-A/P2-G + P224 Authority C):

    * graph-schema version membership (``graph_version``);
    * endpoint **kind** membership against the effective schema;
    * the envelope-``1.0``-cannot-carry-graph-``2.0`` cross-rule, only when a
      *recognized* envelope version is present (an unknown envelope ``version``
      is left to :func:`validate_snapshot_envelope`; a direct ``from_dict`` is
      not an envelope reader — P2-4);
    * additive ``instance_parameters`` strict metadata schema (absent/null is
      legacy unknown; present malformed is an explicit invalid snapshot).

    Structural precision/field parsing stays in ``edge_end_from_dict`` /
    ``precision_from_value``; this function never preempts those messages.
    """
    _check_depth(data)
    _validate_containers(data)
    graph_version = effective_graph_version(data)
    allowed = ENDPOINT_KINDS_BY_GRAPH_VERSION.get(graph_version)
    if allowed is None:
        raise ValueError(
            f"unsupported graph schema version {graph_version!r}; "
            f"supported: {sorted(ENDPOINT_KINDS_BY_GRAPH_VERSION)}")

    _validate_cross_rule(data, graph_version)
    for edge in data.get("edges") or ():
        if isinstance(edge, dict):
            _validate_edge_end_kinds(edge, allowed)
    validate_instance_parameters(data)
