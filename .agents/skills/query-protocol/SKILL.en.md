# query-protocol (English)

Use this skill when answering RTL structure/hierarchy/driver/path/verify
questions through sv_query.

## Rules

1. Run `sv_query capabilities --json` first; do not invent commands.
2. Use `--filelist` for multi-file projects; add `--json`.
3. Decide success from `ok`; `found=false` is data, `ok=false` is failure.
4. Never round `unknown`/`partial`/`truncated` into `verified`.
5. `drivers count=0` is not proof of undriven: check `graph edges`,
   `connections`, then `verify claim`.
6. For bus results, follow `bit_nodes` / `bit_node_paths` hints.
7. CLOCK/RESET and control conditions are not data drivers.
8. Do not modify user RTL/project files.

## Full contract

- [Query protocol](../../../docs/agent/QUERY_PROTOCOL_EN.md)
- [Capabilities](../../../docs/agent/CAPABILITIES_EN.md)
- [JSON envelope](../../../docs/agent/JSON_ENVELOPE_EN.md)
