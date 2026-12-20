# P215.5 — Independent Design Re-Review (round 2, read-only)

- **Reviewer**: independent read-only DevEco design reviewer
- **Session**: deveco-p215.5-design-rereview2 (clean detached worktree, no repo writes)
- **Model**: DeepSeek-V4.1-Flash-1017 (deveco/DeepSeek-V4.1-Flash-1017)
- **Target HEAD**: `13b8f69420617cac532a3f4efdd366176b7c4aae` ("docs(p215): revise 5 design to r2"),
  base `0442b28e…`; r1 reviewed at `f23f0a37…`; clean tree
- **Artifact reviewed**: `docs/dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md` r2 (782 lines),
  delta `f23f0a37→13b8f694` (+191/−63)
- **Prior**: r1 at `f23f0a37` = NOT READY, P0=0/P1=1/P2=9 (missing-`G` contradiction)
- **Semantic Rule Card reviewed**: yes (§3.1–§3.6, decision table, I1–I13)
- **Env**: `PYTHONPATH=$PWD/src /Users/fundou/miniconda3/bin/python3`; no full canonical; no repo edits

## Verdict: **READY WITH CAVEATS** — P0=0 / P1=0 / P2=4 (all residual, non-blocking)

The single r1 P1 is closed cleanly and every r1 P2 (A–I) is disposed with a concrete
mechanism or doc target. No new P0/P1 was introduced; the decision table is now
deterministic for the missing-`G` axis and direct-vs-save agree. Four small residual
P2s remain (repo bookkeeping + two table/scope clarifications), none of which reopens
query/producer semantics or blocks S1.

---

## P1 closure verification (closed)

The r1 contradiction — missing `graph_version` defined as "infer from V" (§3.2/§5.1)
vs "→1.0 always" (§3.4/F8) — is now unified to **missing `G` ⇒ `1.0` always, never
mirrors `V`**, and stated consistently in every location:

- §3.1: `G … absent -> 1.0 (never mirrors V)` (line 147).
- §3.2: "missing (defaults to `1.0`, **never** mirrors `V`)" (line 162).
- §3.3 #1: `effective_graph_version(data) = data.get("graph_version","1.0")`, never reads `version`.
- §3.3 #4: writer stamps "only when `graph_version` is absent … legacy `1.0`".
- §3.4: explicit reject rows added for `1.0|missing->1.0|literal` and `2.0|missing->1.0|literal`
  (lines 219, 226) plus a closure paragraph (228–232).
- §5.1: save "always as `LEGACY_GRAPH_SCHEMA_VERSION` (`"1.0"`); never derive it from `version`".
- §8: F8 updated to "defaults to 1.0 (never mirrors V)"; **F8b** added (V=2.0/G absent/literal ⇒ reject,
  same direct and after `save()`); **F21** added (V=1.0/G=2.0 direct `from_dict` ⇒ reject).
- §3.6: **I13** added ("Missing `graph_version` is `1.0` always; never mirrors the envelope").

The false-exact branch (a `V=2.0, G=absent, literal` payload admitted only after a save
round-trip) is gone: direct read and `save()` both yield `G=1.0` and reject the kind.
Verified there is no lingering "infer from / -> same / mirror" directive elsewhere in the card.

## r1 P2 dispositions (verified)

| ID | r1 finding | r2 disposition | Status |
|---|---|---|---|
| P2-A | V↔G cross-rule owner unspecified; direct `from_dict` bypass | §3.3/§5.2 pin `validate_graph_payload` as sole owner (G membership + kind + V↔G when `version` present); `from_dict` always calls it; F21 control | closed |
| P2-B | IR check insertion breaks `REASON_RANK` | §6.2 appends at **end** of `_LEGACY_CHECKS`, after `legacy_driver_contract_layout` (rank 14 consistent) | closed |
| P2-C | "all v1 = legacy IR" false-negative unstated | §6.2 states conservative loss explicitly + actionable reason text + F12 mandates a **loader** path | closed |
| P2-D | B5 stale | §11/§14/§15 restate B5 moot (`INDEX.md:84`); check_docs passes | closed |
| P2-E | SNAPSHOT_SURFACE §1 contradicts D3 | §11 requires deleting the "不是 `SignalGraph.to_dict` 字段" phrasing per authority row | closed |
| P2-F | to_dict docstring / `graph_snapshot.SNAPSHOT_VERSION` | §11 requires docstring update + calls out the unrelated format constant | closed |
| P2-G | validator may preempt parser messages | §3.3/§5.2 restrict to version+kind+cross-rule; F22 preserves parser messages | closed |
| P2-H | fingerprint claim scope | §9.2 scope note (full-`to_dict` tools only; baselines/query goldens unaffected) | closed |
| P2-I | I8 enforced by CACHE_VERSION, not hydrate | §3.6 I8 rephrased to the cache-version mechanism; §5.2 hydrate forces fresh | closed |

## Findings (residual P2 only)

### P2-1 — PLAN 详细卡 detail line still says "r1"; header says "r2" (bookkeeping)

`PLAN.md:58-59` current-item **header** says "设计 r2 已修订；design re-review pending",
but the `详细卡 …` detail line (PLAN.md ~60-61) still reads "design worker r1；独立 design
review pending". `CURRENT_TODO.md` and `INDEX.md:84` were correctly bumped to r2, so this
is the one stale spot. Scheduler-owned; fix at re-review recording. No gate impact
(`check_plan` PASS).

### P2-2 — Decision table lacks an explicit `2.0 | 1.0 | literal/repeat` reject row

The table now rejects `1.0|1.0|literal` and `2.0|missing->1.0|literal`, but a hand-crafted
`V=2.0, graph_version="1.0", E=literal/repeat` payload has no tabulated row. It is
implied by D4/§3.2 ("G=1.0 allows only signal/bit/range"), so behavior is deterministic,
but the "deterministic decision table" should carry the explicit row for completeness
(mirror of the `1.0|1.0` row). Recommended row:
`2.0 | 1.0 | literal/repeat | reject “kind requires graph schema 2.0”`.

### P2-3 — F14 re-save path does not pin the resulting `graph_version`

F14 ("load v1 -> save same payload") is load-safe either way, but the two re-save entry
points differ: `save(tag, loaded_raw_dict)` (no `graph_version`) stamps `1.0`, whereas
`save(tag, loaded_graph.to_dict())` emits `2.0` (to_dict constant). Both are admitted and
neither launders endpoints/IR, but the variant assertion should state which payload is
saved so the test is deterministic. (This is the r1-residual "graph_version on re-save"
ambiguity; it is not a correctness hole, only a test-precision gap.)

### P2-4 — `validate_graph_payload` behavior for unknown `V` when present (direct path)

§3.3/§5.2 say `validate_graph_payload` owns the V↔G cross-rule "when `data.get("version")`
is present". It does not say whether an **unknown** `version` (e.g. `"9.9"`) present on a
direct `from_dict` payload is rejected there or left to the envelope reader. Since
`from_dict` is explicitly "not an envelope reader", the intended behavior is presumably
"enforce cross-rule only for recognized `1.0`/`2.0`, leave V membership to
`validate_snapshot_envelope`". Pin that explicitly so a direct `from_dict` on
`{"version":"9.9","graph_version":"1.0",...}` has a defined outcome (current text leaves
it implicit). Low risk because all production readers go through the envelope validator.

---

## What is correct (verified)

- **No code drift.** `git diff f23f0a37→13b8f694` touches only docs/PLAN/INDEX/PROCESS_LEDGER/
  review artifact — **no `src/` or `sim/tests/` change**. All r1 code probes remain valid:
  P1 `to_dict()["version"]=="1.0"` (`models.py:887`), P2 `setdefault` (`snapshot_manager.py:195`),
  P3 validate 2.0 reject, P4 `from_dict` accepts 2.0, P5 v1+literal loads, P7 `IR_VERSION==3`,
  P10 second writer (`models.py:1116`); P6 red still reproduces.
- **Mechanism three-way split is coherent**: envelope membership (`validate_snapshot_envelope`)
  / graph version+kinds+cross-rule (`validate_graph_payload`) / structural precision parsing
  (`edge_end_from_dict`/`precision_from_value`, P2-G). One owner per rule; no duplicate literals.
- **Determinism**: missing-G, unknown-V, unknown-G, unknown-kind and V↔G cells all resolve to an
  explicit load/reject; F8b/F21/F22 give executable Before/After controls.
- **Version/snapshot/IR/cache contract intact**: envelope 2.0 (`{1.0,2.0}`), graph schema 2.0
  separate axis, `CACHE_VERSION 5.29`, `GRAPH_SEMANTICS_VERSION 85` unchanged, `IR_VERSION 3`
  unchanged; four axes/four owners preserved (I13 enforces axis independence at the writer).
- **IR legacy semantics**: conservative downgrade is honestly labelled, actionable reason text
  specified, and F12 forces a loader (bare `from_dict` never applies provenance).
- **B1/B2/B3 accepted, B4 update SIGNAL_GRAPH_SPEC now, B5 moot** — matches r1 recommendations;
  §11 lists the exact stale rows (`docs/SIGNAL_GRAPH_SPEC.md:147-167`).
- **No P215.6 / full-canonical leakage**: C9/I12 keep canonical deferred; scope boundary intact.
- **Static gates green at r2 HEAD**: `check_docs --strict` PASS (0 unregistered; INDEX:84 already
  registers the card), `check_plan` PASS (1013 items), `check_iter_markers` PASS (466 baselined).

## Commands / probes run (no full canonical, no repo writes)

```bash
git rev-parse HEAD                         # 13b8f694…
git diff --stat f23f0a37 13b8f694          # +191/−63, no src/sim changes
git diff f23f0a37 13b8f694 -- docs/dev/P215_5_SNAPSHOT_V2_CONTRACT_SYNC.md   # full delta read
git diff f23f0a37 13b8f694 -- docs/INDEX.md CURRENT_TODO.md PLAN.md          # bookkeeping
grep -n "infer from\|mirrors\|-> same\|setdefault" docs/dev/P215_5_…md       # confirm no stale P1 wording
grep -n "F8b\|F21\|F22\|I13\|P2-A…P2-I" docs/dev/P215_5_…md                  # confirm all r2 markers
sed -n '203,235p' docs/dev/P215_5_…md        # decision table row integrity
PYTHONPATH=$PWD/src python3 tools/check_docs.py --strict    # PASS, 0 unregistered
PYTHONPATH=$PWD/src python3 tools/check_plan.py             # PASS (1013 items)
PYTHONPATH=$PWD/src python3 tools/check_iter_markers.py     # PASS (466 baselined)
# (r1 probes unchanged: no src/test delta, so P1–P10 still hold; P6 red still 0>0)
```

## Implementation gate

- **Cleared to start S1** — r2 has **P0=0/P1=0**. Scheduler must record this re-review
  verdict (and the prior r1 artifact) before implementation begins.
- **Register P2-1…P2-4** with owners:
  - P2-1: scheduler, PLAN detail line → r2 (docs-only).
  - P2-2: S1 author, add the `2.0|1.0|literal/repeat` reject row to §3.4.
  - P2-3: S1 test author, pin the F14 re-save payload/`graph_version`.
  - P2-4: S1 author, state unknown-`V`-when-present behavior in `validate_graph_payload`.
  None blocks S1; they are cleanup/clarity.
- **Then**: S1 (schema/version core + IR family + cache bump + docs + targeted tests) → gate
  green → S2 (one-time fingerprint refresh + byte-identical proof + P6 green) → WIP review →
  frozen-tree closure review. No full canonical in this leaf (P215.6 owns it). P215.6 / GPGPU /
  E2E remain out of scope.
