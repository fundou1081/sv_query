# 1.0 admission criteria — decision (ADR)

**Status**: accepted 2026-12-05. Documentation only; no runtime change.
**Scope**: when sv_query may call itself 1.0, not a claim of complete
SystemVerilog semantics.

## Definition

1.0 means the **contract is stable and externally measured**, not that every
SystemVerilog construct is modeled and not that arbitrary RTL bugs are found.

```text
1.0 = stable CLI/JSON/Python contract
    + measured external utility within stated boundaries
    + explicit, owned limitations
    + reproducible release/upgrade process
```

## Admission gates

All rows must be PASS or have a signed, linked waiver. "Semantic completeness"
is explicitly not an admission gate.

| # | Area | Gate | Evidence |
|---|---|---|---|
| G1 | Contract | `core` schema version 1 frozen; no required field/type/`ok`/`rc` break since 0.3.13 | `capabilities --json`, `JSON_CONTRACT`, contract tests |
| G2 | Compatibility | deprecation policy: additive optional fields only; breaking change needs 2 minor releases notice + alias | `RELEASE.md`, CLI registry |
| G3 | Correctness | canonical gate 0 failed; no open P0/P1 in claims/issues | `tools/run_gates.sh`, `CLAIMS.md` |
| G4 | Real projects | picorv32 / SERV / CVA6 MMU subset / darkriscv pass stats/drivers/paths/dataflow/verify | `P201_REAL_PROJECTS.json` |
| G5 | Differential | bit/struct/latency oracle passes against the pinned Verilator/iverilog contract | `P201_DIFFERENTIAL.json` |
| G6 | External benchmark | P194.5d charter executed and archived, or a documented waiver with no accuracy/speed claim | `P1945D_ACCEPTANCE_CHARTER_2026-11-27.md` |
| G7 | External users | at least 3 independent users/teams, each with ≥1 real design; no unresolved false-verified P1 | `P193_TRIALS.json` + feedback records |
| G8 | Operational | wheel/sdist + clean venv smoke; Ubuntu/macOS Python 3.11/3.12 CI green; no telemetry/upload | release workflow, privacy gate |
| G9 | Docs | English agent contracts (query-protocol/capabilities/envelope) and 1.0 migration guide | docs/agent, `MIGRATION_1_0_EN.md` |
| G10 | Maintainability | graph/query/order fingerprint; marker/test-hygiene/mypy ratchets; no unexplained ratchet growth | `graph_fingerprint_baseline.json`, ratio tools |
| G11 | Limitations | every KNOWN_LIMITATION has an owner, observable behavior, and an accepted fix/defer decision | `KNOWN_LIMITATIONS*`, issues |

## Measurable external utility

Use the P194.5d charter rather than inventing a headline accuracy number:

```text
dataset + oracle + token accounting + false-verified rate
+ baseline comparison + sample size + confidence caveat
```

If the charter is waived, 1.0 carries an explicit statement:

```text
"API-stable; no general external accuracy or speedup claim."
```

## Stop conditions

1.0 must not be declared if any of these is true:

```text
P0/P1 open in claims/issues
canonical gate fails
real-project or differential gate fails
external trial has an unresolved false-verified answer
release cannot be installed from the built wheel
a required behavior is only documented in Chinese while the agent contract is English
```

## Non-goals

```text
complete SystemVerilog coverage
formal equivalence/proof
automatic bug discovery
parity with every EDA/benchmark tool
replacing waveform/simulation tools
```

## Next review

Re-run this ADR after P193.10 (trial users) and the P194.5d charter decision.
Until then the project remains 0.3.x beta.
