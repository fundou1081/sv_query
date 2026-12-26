# P222 — post-P221 practical-use audit issue register

Date: 2026-12-25. Base: `adf49e31` (P218–P221 audit-hardening closed).
Four independent read-only workers exercised the real CLI/GraphSession on
common-use, semantic-corner, long-chain, and CLI/session contract workflows.
All four reports were written before repo edits; no source files were changed.

Counts reported by workers: **P0=1, P1=7, low-risk=19** (P2/P3/Low labels).
Lead spot-check reproduced the P0, the static-part-select `loads` P1, and the
long-chain `dataflow` P1.

Evidence:
- [common workflows](../validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_COMMON.md)
- [semantic corners](../validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CORNER.md)
- [long chain / scale](../validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_LONGCHAIN.md)
- [CLI/session contracts](../validation/2026-12-25_P221_PRACTICAL_USE_AUDIT_CONTRACT.md)

## P0 / P1 — assigned to P222

| ID | Sev | Finding | Reproduction / cause |
|---|---|---|---|
| P222-A01 | P0 | `verify claim` bit returns `contradicted` for a true direct bit relation; `{{4{a[3]}},a}` gives `q[7]=a[3]` but claim is contradicted (`unknown_kind=null`). Parameterised `y[P]=a[Q]` also contradicted. | `verification._bit_edge_result` treats any missing direct edge as contradicted without checking `classify_node().unknown` / unsupported mapping. |
| P222-A02 | P1 | `controlflow` emits false contradiction warnings on ordinary `if (en) y=a+b; else y=a-b;`: legal `en vs !en` mutex pairs and useless `!en vs !en` warnings. | `controlflow_analyzer._check_warnings` mutex exemption only for 2-condition branch; `_is_negation` treats equal `!expr` strings as negation. |
| P222-A03 | P1 | `loads <bus>` returns confident empty (`count=0, precision=bus`, no unknown) when bus is consumed only by static part-selects; per-bit and `drivers` directions work. | `signal_traversal._find_loads` misses static part-select child aggregation (dynamic children only). |
| P222-A04 | P1 | `dataflow analyze` says reachable 51-edge chain is unreachable with `search_status=complete, truncated=false`; same file `paths`/`verify claim path` find it. Boundary 50 edges OK. | `dataflow._expandable` max-depth prune never records `max_depth_reached` in SearchBudget. |
| P222-A05 | P1 | CLI and session `verify consistency` disagree on default checks: CLI `reciprocity,bit,connection` gives verified false; session defaults `connection` gives verified true / coverage_complete true on 4 fixtures. C-259 wording only describes session. | `cli/core/semantic/verify.py:114` vs `graph_session.py:400,450-458`. |
| P222-A06 | P1 | `--depth 1` on `mdim2.sv top.y[1]` returns `precision:bit, count:0, resolution:exact`; without depth gives `unsupported_expression_mapping`. Same for replication `q[7]`; snapshot too. | depth pruning happens before the unknown is recorded (`signal_traversal.py:214,716-722`). |
| P222-A07 | P1 | Parameterised LHS bit index `assign y[P]=a[Q]` loses `drivers top.y[2]` as exact empty while `loads a[4]` is unknown — asymmetric silent miss. Literal control index works. | unsupported index projection not propagated to drivers path. |
| P222-A08 | P1 | `paths --bits` reports `found:false` for true bit paths (`a[3]→q[7]`, `d[1]→y[1]`) without unknown/fallback, while verify-claim says verified. | bit-level path resolution gap. |

## Low-risk — assigned to P223 triage

| ID | Sev | Finding |
|---|---|---|
| P222-B01 | P2 | dynamic-index children classified `unknown_layout`; poisons parent-bus fanout and `verify consistency --full`. |
| P222-B02 | P2 | `params <top-module>` says instance not found; `scope top.parameters` silently empty. |
| P222-B03 | P2 | bit-level ternary drops branch conditions and downgrades conflict to `possible`. |
| P222-B04 | P2 | concat returns duplicate granularity (bus + bit) drivers, inflating `driver_count`. |
| P222-B05 | P2 | constant-false ternary keeps impossible branch (`1'b0 ? a : b` keeps both). |
| P222-B06 | P2 | shift fill bits are empty (precision bit) instead of constant `1'b0`. |
| P222-B07 | P2 | `paths --all/--canonical` default depth too small for 50-stage chain; visible truncation. |
| P222-B08 | P2 | `trace fanin` raises `E_INTERNAL` RecursionError on ~500-stage chain (475 OK). |
| P222-B09 | P3 | `controlflow analyze` rejects relative signal names accepted by other commands. |
| P222-B10 | P2 | `drivers/loads` params echo `"file":"None"` and drop `filelist`. |
| P222-B11 | P2 | `verify consistency` operational failures omit `error_code`. |
| P222-B12 | P2 | CLI and session disagree on unsupported `verify consistency` check names. |
| P222-B13 | P2 | session missing required arguments returns `E_SIGNAL_NOT_FOUND` instead of `E_INVALID_REQUEST`. |
| P222-B14 | P2 | `verify claim` missing required field returns ok=true/unknown; wrong type gives E_INVALID_REQUEST. |
| P222-B15 | P2 | snapshot not-found uses inconsistent wrong error codes. |
| P222-B16 | P2 | `snapshot save PATH` silently ignores PATH when `--filelist` is given. |
| P222-B17 | P2 | `session --serve` prints `[Phase 4]` to stderr in JSON mode. |
| P222-B18 | P2 | snapshot restore loses top-module metadata and reports `top_ambiguous:false`. |
| P222-B19 | P2 | ambiguous signals use rc0/ok=false `E_SIGNAL_AMBIGUOUS` outside closed failure allowlist; inconsistent top-level error_code. |

P223 also inherits the still-open P221 closure-review P2 residuals (deep Q04
driver_count consistency, error-type vocabulary, C07 hard-coded location, C08
`loads` envelope test gap). Those are not double-counted above.

## Triage / plan

- P222: fix all P0/P1 (A01–A08), add red-first regressions and independent WIP
  review before closing.
- P223: triage the 19 low-risk items (fix/defer/no-action with rationale) and
  harden common/corner/long-chain regression gates; no silent allowlist.
- P216 remains external-blocked.


## P222 closure residuals (2026-12-25)

P222 A01–A08 closed; closure review READY WITH CAVEATS P0=0/P1=0/P2=3 (docs-only).
Residual P2s from WIP delta review (owned by P223):
- P222-B20 dedicated variant matrices incomplete (A02/A03/A04/A06 rows).
- P222-B21 scalar-bit `a0 & 1'b0` remains false-exact; bit-select case fixed.
- P222-B22 `_drop_orphan_node` does not check node.parent references.
- P222-B23 A08 unknown payload hardcodes `truncated=False`.
Also add P223: docs/INDEX P222 row, C-259 wording (fixed now), closure note.


P223 closure deferred ownership: P224 (B01/B03–B06/B08/B21 + B02 snapshot top-params). P223 selected fixes and prior P221 residuals closed.
