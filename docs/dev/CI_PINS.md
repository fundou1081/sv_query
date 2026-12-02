# CI / dependency pins

- GitHub Actions are referenced by major tag (`checkout@v4`,
  `setup-python@v5`, `cache@v4`, `upload-artifact@v4`,
  `codecov-action@v4`, `pypa/gh-action-pypi-publish@release/v1`); the release
  workflow is the only publisher and uses trusted publishing.
- `ruff` is pinned to `0.15.15` in `pyproject.toml [dev]` and in the lint
  workflow, so local and CI formatting/lint verdicts cannot drift silently.
- `pyslang` is pinned to `>=11.0.0,<12.0.0`; pyproject ranges are intentional
  lower bounds, not lockfiles.
- `crapper` is cloned at CI time by the gate; its upstream commit is not
  security-sensitive (read-only complexity scan) but is still third-party code.
- Do not add a new unpinned GitHub Action or a floating `pip install <tool>`
  step without recording it here.
