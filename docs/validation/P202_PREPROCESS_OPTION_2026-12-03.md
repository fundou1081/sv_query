# P202.2 — shared `--no-preprocess` option coverage

All tracer-backed commands now expose the same `PREPROCESS_OPTION` object:

```text
drivers / loads / dataflow analyze / controlflow analyze
trace evidence / trace lookup / trace manifest / trace profile / trace overview
snapshot save / stats / graph nodes / graph edges / graph subgraph
hierarchy / verify claim / verify consistency / ports / scope / connections
```

`PREPROCESS_OPTION` in `cli/_common.py` is now the single declaration; the nine
inline `typer.Option` copies were removed.

Regression: `sim/tests/unit/test_p202_preprocess_option.py` (21 tests: help
coverage for 20 commands + no inline declarations). Full gate: 3615 passed.
