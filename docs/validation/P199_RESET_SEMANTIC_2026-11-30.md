# P199.21–P199.24 reset semantics validation

**Date**: 2026-11-30
**Status**: validated for 0.3.10; residual limitations documented in
[KNOWN_LIMITATIONS §3.32](../KNOWN_LIMITATIONS.md).

## Change

- Async reset identity comes from semantic event control + same-signal guard
  polarity (`negedge + !rst`, `posedge + rst`).
- `is_reset` is set only from semantic `EdgeKind.RESET` edges.
- Reset name substrings no longer create flags, edges, or evidence authority.
- Evidence prefers a non-literal functional assignment candidate; no
  reset-name branch classification.
- Graph cache semantics bumped **3 → 4**.

## Real-project measurements

Same sources, one cold graph build:

| Project | nodes | edges | `is_reset` nodes | RESET edges |
|---|---:|---:|---:|---:|
| picorv32 | 2502 | 4540 | 0 | 0 |
| SERV | 3684 | 6968 | 0 | 0 |

Before P199.22, name matching marked 12 picorv32 nodes (including false
`mem_la_firstword` for the `rst` substring) and 5 SERV nodes. The zero result is
expected: both projects use sync/unguarded reset idioms that the semantic rule
does not guess.

## Cache identity

`BuildIdentity` keys differ:

```text
graph_semantics=3 -> 8112a1611a955d0b
graph_semantics=4 -> 14af8cf1de673c7a
```

Old graph-semantics 3 entries cannot hydrate P199.24 graphs. Snapshot files are
user artifacts and are not rewritten; an old snapshot can still carry old
`is_reset` flags.

## Validation coverage

- `test_p199_21_semantic_reset.py`: guarded low/high, non-name reset, polarity
  mismatch, unguarded/ambiguous/sync unknown.
- `test_p199_22_reset_flags.py`: name-only flag false, semantic flag true,
  architecture reset-name filter removed.
- `test_p199_23_evidence_reset.py`: functional branch selected, reset-only
  semantic evidence, name-only no steering.
- `test_p194_2a_build_identity.py`: graph_semantics 2/3 keys do not hydrate 4.
- Graph baselines were regenerated in P199.22 for the intentional `*.rst_n.is_reset` changes; P199.24 validates them unchanged.

## Residual limitations

- OR guards (`if (!rst || ...)`) are not used to prove reset identity.
- Left-side literal equality (`0 == rst`) is not recognized.
- Sync resets and unguarded async events produce no RESET edge (unknown).
- Functional selection prefers non-literal RHS; a non-literal reset branch can
  still be selected for display.
- P199.28 removed the remaining source_assignment/profile/FSM reset-name
  helpers; FSM reset_state is a deterministic minimum-state fallback, and
  profile active_low is condition-only (null when unprovable).
