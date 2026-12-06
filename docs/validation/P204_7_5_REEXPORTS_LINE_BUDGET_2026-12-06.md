# P204.7.5 — compatibility re-exports + line budget

Removed the internal compatibility surface from `graph_builder.py`:

```text
__all__ now only ["GraphBuilder"]
ExtractorResult import/compat comment removed
DriverExtractor/ConnectionExtractor imported for construction only
```

`core/__init__.py` now imports the extractors directly from their modules.
`driver_extractor.py` no longer advertises `ExtractorResult` in `__all__`.

Added `tools/check_line_budget.py` with a shrink-only whitelist:

```text
graph_builder.py      836
query/signal.py      2204
driver_extractor.py  1390
```

New files are not auto-added; an existing listed file may shrink, not grow.
`--update-baseline` refuses growth. `tools/run_gates.sh` runs `--check`.

Regression: `test_p204_7_5_line_budget.py` (3 tests). Gate: 3684 passed.
