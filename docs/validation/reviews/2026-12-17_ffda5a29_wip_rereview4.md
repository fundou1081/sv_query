# P215.3.2e-1 WIP delta re-review (round 4)

- **Reviewer**: DevEco Code `deveco/DeepSeek-V4.1-Flash-1017`; model `DeepSeek-V4.1-Flash-1017`.
- **Target HEAD**: `ffda5a29b72459493824fd80356dad93a2cc87e4` (delta `9bc67fac..ffda5a29`; clean detached worktree).
- **Review class**: **WIP delta** (advisory; not final closure, not full-canonical).
- **Semantic Rule Card reviewed**: yes (design r2 §3/§8/§14 vs delta).
- **Prior WIP round 3**: `9bc67fac` READY WITH CAVEATS P0=0/P1=0, WIP acceptable, two residual P2s (P2-A array guard, P2-B legacy conservative-unknown scope).

## Verdict

**ready — WIP acceptable for merge; no remaining WIP closure blocker.** P2-A and P2-B are closed with code + non-vacuous controls. P0=0 / P1=0. Remaining work is the normal 3.2e-1 closure review/frozen-tree gate and the separate 3.2e-2 milestone; nothing in this delta blocks merge or milestone closure.

## Prior P2 status

| Prior P2 | Status | Evidence |
|---|---|---|
| P2-A array guard lost placeholder condition | **Closed** | `_backfill_array_element_width` (`graph_builder.py:48-53`) restores `node.width in (None,(1,0)) AND not has_authoritative_layout(node) AND parent.width not in (None,(1,0))`; test adds an untagged known-width child `(7,0)` and asserts it is preserved (`test:454-474`). Probe: unknown stays `None` through the array pass. |
| P2-B legacy no-`resolved_driver` conservative-unknown scope undocumented | **Closed** | card §14 documents that marker-less legacy DRIVER edges without `resolved_driver` force unknown for **all** such claims incl. whole copies (accepted per §8.1); `test_stale_no_resolved_driver_whole_copy_is_unknown` (`test:676-695`) asserts fresh verifies / legacy unknown. |

## Findings

### P0 / P1
None.

### P2
None new. (Minor, non-blocking, pre-existing: `graph_builder.py` top-level defs lack PEP8 blank lines around `_array_element_meta`/`_backfill_array_element_width`/`class GraphBuilder`; `ruff check` passes and the spacing predates this delta, so no action required.)

## What is correct

- **P2-A fix is minimal and correct**: the restored placeholder predicate plus `has_authoritative_layout` covers all four states (unknown→preserve, untagged known→preserve, plain `None`/`(1,0)`→backfill, semantic→no-op); structural `parent`/`array_element` still applied.
- **P2-B is a deliberate, documented conservative policy**, not an accident: whole-signal legacy copies without `resolved_driver` become unknown (probe: fresh `b<-a` verifies, stripped legacy payload unknown), and the card records the accepted §8.1 trade-off. No false-verified path remains.
- **No test weakening / skip / xfail**: the array test now covers unknown, untagged-known, and plain-placeholder children; the stale test adds the whole-copy control alongside the fresh control. New suite 38 tests.
- **Boundaries/slices unchanged**: no always/function/struct/class layout takeover; 3.3c/3.3d and class-3 untouched; versions `5.18 / 75 / 1.0`; fingerprint `3210c995c545` PASS; only graph_builder/card/test touched.

## Commands / results (no full canonical)

```
git rev-parse HEAD                          -> ffda5a29… (clean)
git diff --stat 9bc67fac..ffda5a29          -> 3 files (graph_builder + card + 1 test)
pytest new+parity+3.3d+3.2b+3.2d            -> 117 passed (new suite 38)
check_graph_fingerprint.py --check          -> PASS (3210c995c545)
versions                                    -> 5.18 / 75 / 1.0
skip/xfail delta scan                       -> none
ruff check graph_builder.py                 -> All checks passed
check_semantic_regex / check_docs --strict / svq-plan check -> PASS
probe: array unknown child with known parent -> width None (preserved)
```

## Merge / closure recommendation

**Merge: acceptable** (WIP). **Closure blockers: none from this WIP chain.** 3.2e-1 may proceed to its normal closure review on the frozen tree (targeted tests + static gates are the incremental stage gate; full canonical remains deferred to series end/P215.6). P215.3.2e stays open for milestone 3.2e-2; P215.3.2f/g and P215.4 remain blocked on the parent item. This report is WIP evidence only and does not replace final closure/frozen-tree review.
