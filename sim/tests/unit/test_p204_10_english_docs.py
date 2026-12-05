"""P204.10 — English agent contract docs exist and avoid stale counts."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOCS = [
    ROOT / "docs/agent/QUERY_PROTOCOL_EN.md",
    ROOT / "docs/agent/CAPABILITIES_EN.md",
    ROOT / "docs/agent/JSON_ENVELOPE_EN.md",
    ROOT / "docs/MIGRATION_1_0_EN.md",
    ROOT / ".agents/skills/query-protocol/SKILL.en.md",
]


def test_contract_docs_exist():
    assert all(p.is_file() for p in DOCS)


def test_protocol_and_envelope_key_terms():
    protocol = DOCS[0].read_text()
    envelope = DOCS[2].read_text()
    capabilities = DOCS[1].read_text()
    assert "drivers count=0" in protocol
    assert "bit_nodes" in protocol
    assert "E_SIGNAL_NOT_FOUND" in envelope
    assert "json_contract" in capabilities


def test_english_docs_do_not_embed_stale_counts():
    text = "\n".join(p.read_text() for p in DOCS)
    assert "3639" not in text
    assert "3592" not in text
    assert "125 deferred" not in text


def test_readme_links_english_contracts():
    readme = (ROOT / "README.md").read_text()
    assert "English contract docs" in readme
    assert "QUERY_PROTOCOL_EN.md" in readme
