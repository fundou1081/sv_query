"""P217 Q01-13 — graph-semantics bump invalidates warm caches (key + manifest)."""
from __future__ import annotations

from sv_query.trace.core.cache.build_identity import (
    GRAPH_SEMANTICS_VERSION,
    BuildIdentity,
)


def test_graph_semantics_version_is_bumped():
    assert GRAPH_SEMANTICS_VERSION == "87"


def test_graph_semantics_changes_cache_key_and_manifest():
    old = BuildIdentity(source_hash="deadbeef", graph_semantics="85")
    new = BuildIdentity(source_hash="deadbeef", graph_semantics="87")
    assert old.key() != new.key()
    assert old.manifest()["graph_semantics"] == "85"
    assert new.manifest()["graph_semantics"] == "87"
