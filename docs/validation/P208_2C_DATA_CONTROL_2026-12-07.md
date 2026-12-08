# P208.2c — dynamic data vs dynamic control provenance

## Contract

```text
dynamic_index     value itself depends on a runtime index -> precision unknown
dynamic_control   dynamic value gates update/select control; value may stay known
```

`trace` signal and node rows now carry `dynamic_control` (optional boolean).
`minimap`/capabilities JSON contract documents both markers.

## Marking rules

- data seeds: runtime-index node ids, runtime-index expressions, dynamic-write
  subtrees;
- data propagation: `DRIVER`/`CONNECTION` only;
- control seeds: control-edge conditions with runtime indexes, conditions that
  reference data/control-dynamic values;
- conditions on data edges that are also RESET-edge conditions are control
  (reset/clock-enable), not value-selection;
- control propagation: data/control edges + condition refs, stored separately.

## GPGPU

```text
cta_done_count:  precision bus, dynamic_index=false, dynamic_control=true
ev_bypass:       precision unknown, dynamic_index=true, dynamic_control=true
done_now:        dynamic_index=false
dcr_q[dcr_addr]: dynamic_index=true
```

This is the intended result: a completion counter gated by runtime launch
control is no longer reported as a value-unknown bus; a request event whose
data comes from a runtime-indexed address remains unknown.

## Cache / schema

```text
GRAPH_SEMANTICS_VERSION: 58 (multiple review reworks; see cache contract)
SignalGraph serializes dynamic_nodes + dynamic_control_nodes
trace JSON: dynamic_control on signal and node rows
capabilities: signal.dynamic_control marker + trace schema fields
```

## Tests

```text
test_p208_2c_control_provenance.py: 29 passed
test_trace_dynamic_index.py: 21 passed (updated control-only clock/reset cases)
full gate: 3763 passed / 0 failed / 126 deferred / 35 subtests
```



Review P1s addressed:

- async-reset nested select: complementary data branches on a RESET edge are
  still value selection, not control;
- condition-derived data is fixed-pointed through downstream data;
- single conditional update (`if (cond) q<=d`) is control-only;
- `case (...) ... default:` is value selection;
- constant/default-override, full case, same-source branch, and ternary
  `condition_chain` are value selection;
- condition-derived data is fixed-pointed through fanout.

Tests now include all review repros plus fanout/ternary/override cases.
- unconditional constant/default overrides and counter overrides are value
  selection; full constant case is value selection.

- redundant `else if (!A)` guard and mixed constant/nonconstant case items
  are value selection.

- guarded else-if terms are simplified with top-level `&&` splitting and
  negation-set comparison.

- compound `if (en && A)` / explicit `else` uses canonical condition + negated
  conjunction matching.

Status: **P208.2c PASS at 61311895; De Morgan/compact hardening
reworked after release reviews c94b4041/79054d03 (reverse OR + async-reset constant else); pending re-audit**.

Residual P2s (recorded, non-blocking):

- De Morgan `&&`/`||` else-if spellings are now covered by disjunction
  canonicalization; double negation remains a textual edge case;
- old snapshots/compact rows remain outside the new control marker;
- static ternary selectors can still be reported unknown.
