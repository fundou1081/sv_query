# P202.2 — shared `--no-preprocess` option coverage

The 25 core/public tracer commands exercised by P202 now expose the same
`PREPROCESS_OPTION` object:

```text
drivers / loads / dataflow analyze / controlflow analyze
trace evidence / trace lookup / trace manifest / trace profile / trace overview
snapshot save / stats / graph nodes / graph edges / graph subgraph
hierarchy / verify claim / verify consistency / ports / scope / connections /
instances / trace fanin / trace fanout / trace impact /
controlflow list-conditioned
```

`PREPROCESS_OPTION` in `cli/_common.py` is now the single declaration; the nine
inline `typer.Option` copies were removed.

`snapshot save` also forwards the flag in single-file/directory mode.
Hidden/experimental commands that do not build a tracer are outside this claim.

Regression: `sim/tests/unit/test_p202_preprocess_option.py` (26 tests: help
coverage for 25 commands + no inline declarations). Full gate: 3615 passed.
