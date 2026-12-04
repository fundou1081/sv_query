# P202.3 — hierarchy-aware suggestions

`not_found` suggestions now carry:

```text
suggestion_kind: same_parent | segment_gap | leaf_only
```

Ranking is `same_parent` > `segment_gap` (exactly one hierarchy segment
missing or added) > `leaf_only`, with exact-leaf matches ahead of substring
matches inside each group. String `suggestions` remain for compatibility;
`suggestion_details` is emitted on `trace lookup` / `trace manifest` not_found
entries.

Opt-in acceptance:

```text
--accept-unique-segment-gap
```

Only when exactly one `segment_gap` candidate exists; resolution becomes
`segment_gap_accepted`, `matched_via=segment_gap`, and the canonical id is used
for manifest profiling. Default behavior is unchanged.

Tests: `sim/tests/unit/test_p202_3_suggestions.py` (3 tests: ranking, unique
acceptance/non-unique rejection, CLI opt-in). Full gate: 3639 passed.
