# P215.3.3b pre-implementation design re-review

| Field | Value |
|---|---|
| Reviewer | worker `p215331-reviewer`, session `6639129d-56f5-4f15-8943-270c25d6c0bf`, model `deepseek-flash` (independent read-only) |
| HEAD | `dc8a69a03ea8eeb6cf8a16a46028ad8657c343ad` (design/docs/plan only; no P215.3.3b code) |
| Scope | Revised `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md` (task card, Rule Card, decision/repair tables, variant matrix, consumer inventory, version/test/snapshot plan, residuals, closure dependencies), PLAN revision 5, archived initial review, and cited code at HEAD |
| Initial review | Archived verbatim at `docs/validation/reviews/2026-12-16_e507720f_design.md` (sha256 `b7b1f27d…`, matches the reviewer's original `/tmp` artifact); ledger seq 15 |
| Review class | **design (pre-implementation re-review)** |
| Verdict | **ready with caveats** |
| Findings | **P0 = 0, P1 = 0, P2 = 4** |

All four P1 findings from the initial design review are resolved in the revised design. The remaining P2 items are bookkeeping/clarification items; none is a new blocking semantic axis. No code for P215.3.3b exists at this HEAD, and this review does not permit replacing the design gate with a post-hoc WIP review.

## P1 closure verification

### P1-1 — width-None query false verified: **resolved**

The Rule Card adds the minimal query guard (`docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:92-94`): driver/bit claims whose deciding node or parent chain has width `None` return explicit unknown; known claims preserve their prior result. The consumer inventory names `query/verification.py` and the test plan includes driver/bit claim unknown plus known-claim controls (`:211-230`).

- `verify_driver` currently has no width check (`query/verification.py:81-88`); the design now explicitly adds one and keeps path/connection structural (connectivity/port mapping), which is a defensible scope: those claims do not assert a width-derived fact.
- The prior real-source reproduction (`/tmp/probe_3b_none_claim.py`: width `None`, claim verified) is now covered by U-CLAIM and the test plan.
- Remaining clarification is P2-2 below (exact node/ref set for transitive driver and bit parent-chain checks), not a reopening of P1-1.

### P1-2 — signed normalization for unresolved/non-integral types: **resolved**

The Rule Card now specifies one normalized `_symbol_type`/`_type_layout` source; `width None => signed None` for node layout, `RefMeta` and `DriverRef`; known signedness is preserved (`:66-90`, `:113-117`). The consumer inventory makes `scope_resolver._symbol_layout` use `_symbol_type + _type_layout` and normalizes width/signed; `RefMeta` consumes it; `layout_resolver` uses the same symbol-type helper (`:166-176`).

- The earlier probe facts (`real`/`string`: `_type_layout`/`_symbol_layout` currently `(None, False)`) are now explicitly addressed by the normalization rule, instead of being hidden by a naive helper switch.
- U-TYPE and U-EDGE targets now require `width/signed None` for node and `DriverRef`; K-KNOWN covers known signed/vector/struct/array controls. The test plan includes these cases.
- The residual risk that raw `_type_layout` is not itself normalized (only `_symbol_layout`/named paths) is P2-4 below; it does not invalidate the named node/RefMeta/DriverRef design.

### P1-3 — existing-node repair/precedence: **resolved**

The Rule Card now has an explicit existing-node precedence table (`:96-108`) and a declared shared repair helper:

```text
resolved known + existing None/(1,0) -> write known width/signed
resolved known + existing known      -> preserve existing known
resolved None + any existing         -> do not write width
resolved signed known + existing None -> fill signed
resolved signed None + existing known -> preserve existing signed
```

The consumer inventory enumerates assign, wire_init, net `_ensure_net_node`, generic helper, alias/net-init order, and bit-select internal backfill as repair consumers; the bit-select port branch is deferred to P215.3.3d; GraphBuilder array-element repair remains P215.3.2e. The test plan explicitly requires declaration-before-reference and reference-before-declaration order.

The initial `None`-placeholder failure (`_ensure_net_node` left `width=None`) is therefore addressed at the design level. Remaining edge clarifications (both-known signed precedence, `(0,0)` legacy vs known, and `_ensure_signal_node` wording) are P2-3 below.

### P1-4 — port layout ownership: **resolved**

A concrete plan item now exists: `P215.3.3d` owns port node/connection/bit-select layout and explicit unknown; prerequisite is P215.3.3b, and P215.3.2e now lists P215.3.3d as a prerequisite (`PLAN.md:847,855`, plan revision 5). P215.3.3b is explicitly bounded to non-port declarations, and the 3.3a residual wording now points to P215.3.3d (`docs/dev/P215_3_3A_LAYOUT_RESOLVER.md:90`). `check_plan` and `svq-plan check` pass; the 3.3b card no longer claims port node/edge agreement.

The new P215.3.3d has no design card yet; that is an expected future slice, not an unowned fallback. P1-4 is closed for the 3.3b design gate.

## Remaining P2 findings

### P2-1 — PLAN still does not link the revised design card; the card's P2-5 resolution claim is not true

**Files/lines:** `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md:254` says `P2-5 ... -> PLAN links this card, P215.3.3d added; INDEX/card status updated after re-review`; `PLAN.md:47,58` still says `本步只做 先建 task card...` and `详细卡 待建`, and `grep P215_3_3B` finds no PLAN link; `docs/INDEX.md:73` still says design re-review pending.

- The design card itself is indexed and the initial review is archived, so the **design** is usable.
- However, the stated fix “PLAN links this card” is false: PLAN does not reference `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md`, and the current-task detail remains “待建”. This is P2 bookkeeping, not a new semantic P1, but it must be corrected before implementation/freeze (or the card's resolution table corrected).
- After this re-review, update the card/INDEX status from “re-review pending” to the recorded verdict and link the card from PLAN; keep revision/stamps valid.

### P2-2 — Query guard scope needs an exact inspected-set definition and tests

The design now includes driver/bit claims and explicitly leaves path/connection structural; that scope is defensible. To make the new semantic axis unambiguous, state exactly which width facts each claim checks:

- `verify_driver`: source node width, driver node width, and `DriverRef` width/signed for direct and transitive claims; whether transitive fanin/intermediate nodes with width `None` make the claim unknown.
- `verify_bit`: target/source bit node widths and the parent-chain widths that decide bit resolution; whether known bit nodes under a width-None parent are unknown.
- Preserve that path/connection claims are structural and unchanged, with a negative test for a width-None node on a structural path so this boundary is intentional.

Add tests for direct and transitive driver claims, bit parent-chain claims, and known-claim controls. This is a clarification/test coverage P2, not a remaining P1, because the direct width-None false-verify case is now covered.

### P2-3 — Repair precedence edge cases and consumer naming need pinning

The main table is sufficient for the P1 closure, but the following should be explicit before implementation:

- **Both-known signedness precedence** (resolved signed known + existing signed known) is not stated; the current table covers only one side None. “Known signedness preserved” should state whether existing known signedness wins, as width does.
- **`(0,0)` semantics:** `(0,0)` is a legitimate known scalar width but legacy code also fabricated it for real/string. Define “known” so an out-of-scope legacy `(0,0)` producer cannot block a known declaration repair; name the owning boundary (P215.3.3d ports, P215.3.2e bit/array/always).
- **Generic helper wording:** `driver_extractor._ensure_signal_node` is described as “no early-return known repair; declaration owners repair later” (`:182-184`). State explicitly that a generic helper with no layout fact must not write `None` over an existing known width, and that known repair is invoked only by declaration authorities. Remove the ambiguity in the sentinel/early-return wording.
- **Repair helper location/API** is not named. Name the shared helper module/function so implementation cannot reintroduce per-site repair logic.
- **Alias/submodule consumer naming:** U-ALIAS and U-SUBMODULE exist, but the consumer inventory does not explicitly name `alias_extractor.py` or submodule/nested instance paths; add them or state that the generic helper/matrix row is the intended mapping. Add the physical-layer/alias order tests already planned.

These are P2 design-detail fixes, not a reopening of P1-3.

### P2-4 — The one-source normalization must not be bypassed by raw `_type_layout` consumers

**Files:** `semantic/scope_resolver.py:155,665-700`; `semantic/exprs_drivers.py:954`; design card `:113-117,166-191`.

The card normalizes width/signed in `_symbol_layout` and says `RefMeta`/`DriverRef` consume it, but `_type_layout` itself still returns `(None, False)` for real/string, and direct `_type_layout` consumers remain (`_layout_element_select` for element types, `extract_data_width` through `type_layout`). Element/select is owned by P215.3.2e and ports by P215.3.3d, so this is not a blocking P1. Still, state and test that every named P215.3.3b node/`RefMeta`/`DriverRef` path goes through the normalized `_symbol_layout`/shared helper, and that no named path obtains signed `False` for a width-None declaration by calling raw `_type_layout` or `extract_data_signed`. The “one source” claim is only true for those named paths if this is enforced.

## What remains correct / resolved from the initial findings

- P1-1, P1-2, P1-3, P1-4 are all resolved at the design level; no blocking P1 remains.
- P2-1 cache/snapshot/test plan from the initial review is now specified: cache **5.15**, graph semantics **72**, snapshot remains 1.0 with P215.5 invalidation/re-save, graph fingerprint checked and baselines recaptured only for measured deltas, and an explicit regression/negative-control list (`:211-230`).
- P2-2 coverage is substantially resolved: U-TYPE, U-MISSING, U-IFACE-ARRAY, U-ASSIGN, U-PARENT, U-CALL, U-WIREINIT, U-NET, U-GENNET, U-HELPER, U-REPAIR, U-ALIAS, U-NETINIT, U-SUBMODULE, U-BIT-BACKFILL, U-CLAIM, U-EDGE, U-ELEMENT, U-PORT-BOUNDARY and K-KNOWN rows exist, with the known signed/struct/array controls.
- P2-3 edge contract is resolved: resolved DriverRefs use width/signed `None` with no new unsupported marker; contractless net-init edges remain `missing_driver`; precision/endpoint semantics are not rewritten; the query guard covers the width-None claim.
- P2-4 duplicate fact source is addressed: one symbol-type helper, `get_generate_net_declarations` stops emitting duplicate width/signed fields, and remaining `extract_data_width` consumers are assigned to this slice or P215.3.3d/P215.3.2e.
- P215.3.3d is a concrete leaf with the right prerequisite and P215.3.2e dependency; 3.3a residual wording is aligned.
- No new hidden semantic axis was found beyond the explicitly documented query guard, bit-select backfill, and repair precedence. The path/connection structural exclusion is explicit and defensible.

## What must be fixed before implementation

1. **P2-1:** Link `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md` from the PLAN current-task/detailed-card block (currently “详细卡 待建” and no link), correct the card's false “PLAN links this card” resolution claim, and update INDEX/card status after this re-review. Keep plan revision/stamps valid.
2. **P2-2:** Specify the exact node/ref/parent-chain width set checked by driver and bit claims, including transitive driver claims and known-claim controls; keep path/connection structural with an explicit test.
3. **P2-3:** Add both-known signed precedence, clarify `known` vs `(0,0)` legacy, name the shared repair helper/location, remove the `_ensure_signal_node` early-return ambiguity, and name alias/submodule consumers.
4. **P2-4:** Enforce that all named node/RefMeta/DriverRef paths use the normalized `_symbol_layout`/shared helper, not raw `_type_layout`/`extract_data_signed`; add a focused test for real/string signed None.

These are P2 clarifications/bookkeeping, not a new P1. If they are recorded and the plan link is fixed, implementation can proceed under the design gate.

## Verdict

**Ready with caveats.** P0 = 0, P1 = 0, P2 = 4. The revised design resolves every P1 from the initial review and is semantically ready for implementation after the P2 bookkeeping/clarifications above. This remains a **pre-implementation design gate**; no P215.3.3b code has started. The next recorded review should be the design re-review verdict followed by implementation, not a post-hoc WIP substitute.

## Commands used (key)

- `git rev-parse HEAD`, `git log --oneline -4`, `git status --short`, `git show --stat 38a4f5e0`, `git show --stat dc8a69a0`.
- Read `docs/dev/P215_3_3B_EXPLICIT_UNKNOWN.md` (full revised card), `PLAN.md` revision 5 / P215.3.3d / P215.3.2e prerequisites, `docs/INDEX.md:73,268`, `docs/dev/P215_3_3A_LAYOUT_RESOLVER.md:90`, archived `docs/validation/reviews/2026-12-16_e507720f_design.md` (sha256 matches `/tmp/p215_3_3b_design_review.md`), and ledger seq 15.
- `python3 tools/check_docs.py --strict` → PASS; `python3 tools/check_plan.py` → PASS (1009 items); `./svq-plan check` → PASS; `./svq-ledger check --base process-2026-12-15.3` → 15 events, 0 errors; `./svq-plan status --json` → revision 5, current P215.3.3b, active 11, stale [], ok true.
- Inspected cited code paths: `layout_resolver.py`, `scope_resolver._type_layout/_symbol_layout/_symbol_type`, `verification.py` driver/bit/path claims, `assign_extractor.py`, `wire_init_extractor.py`, `net_decl_extractor.py`, `driver_extractor._ensure_signal_node`, `bit_select_handler.py`, `ports_ifaces.extract_port_width`, `get_generate_net_declarations`, GraphBuilder array repair.
- No full canonical gate was run: no code for this slice exists. No repository files were modified; HEAD is `dc8a69a0` and the working tree is clean.

## Re-audit

All initial P1s are design-resolved; the remaining P2s are not code findings and require card/plan/test-plan edits before implementation. No P1 re-audit is needed after code because no code exists yet; the next gate is the design re-review record followed by implementation review.

Read-only statement: no repository source, test, docs, PLAN, or review artifact was modified; all probes and reports were written under `/tmp/`.
