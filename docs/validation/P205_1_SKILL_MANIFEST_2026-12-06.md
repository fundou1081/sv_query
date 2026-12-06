# P205.1 — canonical agent skill + manifest

Consolidated the duplicated skill sources into one canonical package asset:

```text
src/sv_query/_assets/agent_skill/
  SKILL.md                 English, frontmatter
  manifest.json            version, capabilities schema, hashes
  references/*.md          6 detailed references
```

Host mirrors are generated, not hand-maintained:

```text
skills/sv-query/SKILL.md
skills/sv-query/references/*
.agents/skills/query-protocol/SKILL.md
.agents/skills/query-protocol/SKILL.en.md
.agents/skills/query-protocol/references/*
```

The old Chinese protocol is preserved as a normal doc:
`docs/agent/QUERY_PROTOCOL_ZH.md`.

`tools/sync_agent_skill.py --check` validates 15 mirrors + 6 reference hashes;
`manifest.json` records `version`, `min_cli_version`, capabilities schema and
SHA-256 hashes. The gate runs it after `gen_agent_skill --check`.

Wheel verification:

```text
skill packaged: True
manifest packaged: True
references packaged: True
twine: PASSED
```

Regression: `test_p205_1_skill_manifest.py` (3 tests). Gate: 3690 passed.
