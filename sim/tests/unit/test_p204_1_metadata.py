"""P204.1 — public package metadata matches the agent query + verify positioning."""
from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _project() -> dict:
    with (ROOT / "pyproject.toml").open("rb") as fh:
        return tomllib.load(fh)["project"]


def test_description_is_agent_facing_english():
    desc = _project()["description"]
    low = desc.lower()
    assert "agent" in low
    assert "systemverilog" in low
    assert "verification" in low
    assert "验证工程师" not in desc


def test_keywords_match_agent_positioning_and_drop_retired_terms():
    keywords = set(_project()["keywords"])
    assert {"systemverilog", "agent", "llm", "verification"} <= keywords
    assert not ({"cdc", "sva", "tcl"} & keywords)


def test_public_urls_are_declared():
    urls = _project()["urls"]
    assert "Repository" in urls and "Issues" in urls
    assert urls["Repository"].startswith("https://github.com/fundou1081/sv_query")
