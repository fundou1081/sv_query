# P215.3.2e-1 WIP delta re-review (round 3)

- **Reviewer**: DevEco Code `deveco/DeepSeek-V4.1-Flash-1017`; model `DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `9bc67facf5c386ab83b085c41d94f867cb26bc9e` (delta `91321912..9bc67fac`; clean detached worktree).
- **Review class**: **WIP delta** (advisory; not closure, not final/full-canonical).
- **Semantic Rule Card reviewed**: yes (design r2 §3/§8/§14 vs delta).
- **Prior WIP round 2**: `91321912` ready with caveats P0=0/P1=0, two closure-blocker P2s + one minor comment.

## Verdict

**ready with caveats — WIP acceptable for merge.** P0=0/P1=0. P2-1 (graph array guard), P2-2 (legacy no-`resolved_driver` unknown), and the P2-3 comment are closed as filed, with non-vacuous tests. Two residual P2s remain: the array guard was broadened beyond "placeholders", and the legacy no-`resolved_driver` guard over-refuses whole-signal legacy claims. Neither blocks continued WIP; P2-A should be fixed or accepted before 3.2e-1 **closure**.

## Prior P2 status

| Prior P2 | Status | Evidence |
|---|---|---|
| P2-1 graph_builder unknown backfill | **Closed as filed** | `graph_builder.py:620-623` now checks `has_authoritative_layout(node)`; `test_array_pass_does_not_backfill_unknown_child_of_known_parent` (`test:443-471`) uses a known-width parent + unknown-tag child and asserts `None` stays `None` while a plain placeholder backfills. |
| P2-2 no-`resolved_driver` false verified | **Closed as filed** | `verification.py:169-205` forces unknown when `driver is None and legacy_expression_layout`; `test_stale_no_resolved_driver_claim_is_unknown` (`test:642-671`) strips `resolved_driver` + parent and asserts the claim is unknown (fresh marked graph still `""`). |
| P2-3 comment | **Closed** | `bit_expansion.py:601-604`. |

## Findings

### P0/P1
None.

### P2 (residual)

1. **P2-A — the array-pass guard dropped the placeholder-width condition; it now overwrites any non-authoritative child, including a known untagged width.**
   - `graph_builder.py:620-623` changed `node.width in (None,(1,0)) and parent...` to `not has_authoritative_layout(node) and parent...`. So an untagged element with a *known* width (e.g. `(7,0)`) now gets replaced by `parent.width` (e.g. `(15,0)`), whereas the old guard preserved known widths. The docstring still says "仅占位节点" (placeholders only).
   - No wrong-width fixture demonstrated (for direct unpacked-array elements `parent.width` equals the element width by contract, and the assign path tags selects `semantic`), so latent/defensive.
   - **Fix**: restore `node.width in (None,(1,0)) and not has_authoritative_layout(node)` (one line), or make the docstring/design explicitly say it re-asserts the parent element width. **Test gap**: no case for an untagged *known-width* child.

2. **P2-B — the no-`resolved_driver` guard is broad: all driver claims on a legacy snapshot lacking `resolved_driver` become unknown, including whole-signal copies.**
   - `verification.py:169-205` returns unknown for any DRIVER edge with `driver is None` when `legacy_expression_layout` is set. Probe: fresh `assign b=a` claim `b<-a` verifies; the same snapshot with markers and `resolved_driver` stripped returns `unknown` ("declaration layout is unknown"), though a whole copy is resolvable from node widths alone.
   - This is conservative legacy behavior (no false verified), permitted by design §8.1, but it is "unknown inflation" for whole-signal legacy claims and is not documented/tested.
   - **Fix**: confirm the policy and document it (pre-`resolved_driver` snapshots are conservative-unknown for all driver claims), or narrow it to selected refs; add a legacy whole-signal control. **Not a false-verified risk**; WIP-safe.

## What is correct

- Both targeted fixes are minimal and correct in intent: `has_authoritative_layout` now gates the third pass too, and the drift/`driver is None` path is closed for selected refs (probe confirms the previously-verified 1-bit element claim is now `unknown`).
- `edge.kind is not EdgeKind.DRIVER: continue` is a correctness improvement (structural edges no longer consulted for driver provenance).
- Tests are non-vacuous and non-weakening: the array test distinguishes unknown vs plain placeholder; the stale test asserts both the fresh-verifies control and the legacy-unknown outcome. No skip/xfail.
- Boundaries/slices preserved: no always/function/struct/class layout takeover; 3.3c/3.3d untouched; versions `5.18/75`, snapshot `1.0`; fingerprint `3210c995c545` unchanged; card §14 wording updated.

## Commands / results (no full canonical)

```
git rev-parse HEAD                         -> 9bc67fac… (clean)
git diff --stat 91321912..9bc67fac         -> 5 files (card/1 test/code)
pytest new+parity+3.3d+3.2b+3.2d           -> 116 passed (new suite 37)
check_graph_fingerprint.py --check         -> PASS (3210c995c545)
versions                                   -> 5.18 / 75 / 1.0
skip/xfail delta scan                      -> none
check_semantic_regex / check_docs --strict / svq-plan check -> PASS
probes: array unknown backfill (fixed); no-resolved_driver selected claim (fixed);
        legacy whole-signal claim (now unknown — P2-B)
```

## Merge / closure recommendation

**WIP acceptable — merge/continue the incremental series.** P2-A and P2-B are tracked, not merge blockers. Before **3.2e-1 closure** (not before continuing): fix or explicitly accept P2-A (one-line guard restore preferred), and document + control-test P2-B's conservative legacy policy. No new P0/P1; W-P2-3/W-P2-4 may be marked closed with these two caveats recorded. This review is not final closure and does not replace the frozen-tree/full-canonical gate.
