# Release checklist — sv_query

> Beta release process. Do not tag/publish until every blocking item is checked.

## 0. Release discipline (P207)

- Freeze one SHA; never move HEAD while review is running.
- Review target SHA must equal `git rev-parse HEAD`.
- One full gate at freeze and one after batched P2 fixes; targeted tests otherwise.
- CI evidence must show changed files > 0 for CC and lint.
- Run the preflight before tagging:
  ```bash
  python3 tools/release_preflight.py --tag vX.Y.Z     --review docs/validation/reviews/<final-review>.md --build
  ```

See [RELEASE_DISCIPLINE](docs/dev/RELEASE_DISCIPLINE.md).

## 1. Preconditions

- Review artifacts for this release:
  - `docs/validation/reviews/2026-11-27_9ecfb875.md` (0.3.7 real-project audit, FAIL)
  - `docs/validation/reviews/2026-11-27_c0d24e56.md` (P1 re-audit, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-11-27_48224bd1.md` (0.3.8 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-11-28_664dc7f2.md` (0.3.9 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-11-30_83139024.md` (0.3.10 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-02_69ae686c.md` (0.3.11 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-02_d950ef1c_p20013.md` (P200.13 docs/CI addendum)
  - `docs/validation/reviews/2026-12-03_ddf92bc4.md` (0.3.11 final-HEAD re-audit, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-03_84936205.md` (0.3.12 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-04_936dfd00.md` (P202.1/P202.2 re-audit, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-04_b432ec0c.md` (P202.5 re-audit, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-04_749ae222.md` (P202.6 review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-04_3bb7e422.md` (0.3.13 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-06_19c9df35.md` (0.3.14 release review, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-06_1645deec.md` (0.3.15 interim review, FAIL; fixed on final HEAD)
  - `docs/validation/reviews/2026-12-07_e4fb24fe.md` (0.3.15 final-HEAD review, PASS WITH CAVEATS; final addendum covers d303a5f2; residual P2 recovery/schema fixed before tag)
  - `docs/validation/reviews/2026-12-08_c94b4041.md` (0.3.17 review FAIL: reverse OR guard; reworked)
  - `docs/validation/reviews/2026-12-08_79054d03.md` (0.3.17 re-audit FAIL: async-reset constant else; reworked)
  - `docs/validation/reviews/2026-12-08_34354650.md` (0.3.17 re-audit, PASS WITH CAVEATS)
  - `docs/validation/reviews/2026-12-08_2f7f2409.md` (0.3.17 final delta review, PASS WITH CAVEATS; tag-ready)
  - reviewer: independent DeepSeek Harness worker (`deepseek-flash`), read-only.

- [x] `PLAN.md` current item and release scope agree.
- [x] `CHANGELOG.md` has the release entry.
- [x] Independent worker review artifact exists for 0.3.17 frozen HEAD, with no open P0/P1; P2 caveats recorded before tag.
  (see [CODE_REVIEW_PROTOCOL](docs/dev/CODE_REVIEW_PROTOCOL.md)).
- [x] Version in `pyproject.toml` is final (`0.3.17` for the current beta).
- [x] `docs/KNOWN_LIMITATIONS.md` is linked from README.
- [x] No `package.json` / `package-lock.json` at the repository root.
- [x] Dependency ranges are compatible ranges, not exact runtime pins.
- [x] CI matrix is green on Ubuntu and macOS for Python 3.11/3.12
  (`Tests` run 48015389247 / `Benchmark` 48015389495 at `2f7f2409`; tooling/docs delta has no src changes, earlier source CC evidence is 34354650. The tag workflow also runs release-check before build/publish).

## 2. Local verification

```bash
python3 tools/check_release_version.py --tag vX.Y.Z
python3 tools/release_preflight.py --tag vX.Y.Z --review docs/validation/reviews/<final>.md --build
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
bash tools/run_gates.sh
python3 -m build
python3 -m twine check dist/*
```

GitHub release workflow now has a blocking `release-check` job:
- validates pyproject/session/tag versions;
- runs the canonical gates;
- `build` needs `release-check`, and `publish` needs `build`.
A tag cannot publish if the gate or version check fails.

Install the built wheel into a clean venv and smoke it:

```bash
python3 -m venv /tmp/svq-release-venv
/tmp/svq-release-venv/bin/pip install dist/sv_query-*.whl
/tmp/svq-release-venv/bin/sv_query --help
/tmp/svq-release-venv/bin/sv_query capabilities --json >/dev/null
/tmp/svq-release-venv/bin/sv_query stats \
  --filelist sim/tests/fixtures/scheduler_minimal/filelist.f --json
```

## 3. PyPI setup (one-time)

- [x] PyPI project `sv_query` exists and is owned by the maintainer.
- [x] Trusted publisher configured for this GitHub repo and workflow:
  - owner: `fundou1081`
  - repo: `sv_query`
  - workflow: `release.yml`
  - environment: `pypi`
- [x] No long-lived PyPI token is stored in the repository.
- [x] GitHub environment `pypi` exists.

## 4. Tag and publish

```bash
git checkout main
git pull
git tag -a v0.3.17 -m "sv_query 0.3.17 beta"
git push backup v0.3.17
```

Pushing a `v*` tag triggers `.github/workflows/release.yml`:

1. release-check (version + canonical gate), then build sdist + wheel;
2. `twine check`;
3. trusted-publish to PyPI.

After publish:

```bash
pip index versions sv_query
python3 -m venv /tmp/svq-pypi-smoke
/tmp/svq-pypi-smoke/bin/pip install sv_query==0.3.17
/tmp/svq-pypi-smoke/bin/sv_query capabilities --json
```

Tag a GitHub Release with the changelog and KNOWN_LIMITATIONS link.

Published status (2026-12-03):

```text
sv_query 0.3.0  published (PyPI description stale README; superseded)
sv_query 0.3.1  published (corrected PyPI README/install)
sv_query 0.3.2  published (MissingTimeScale diagnostic fix)
sv_query 0.3.3  published (CLI namespace + external trial readiness)
sv_query 0.3.4  published (cache correctness + local graph session)
sv_query 0.3.5  published (P195 cache/session/width/release hardening)
sv_query 0.3.6  published (P196 snapshot/session correctness)
sv_query 0.3.7  published 2026-11-27 (P194/P197/P198 correctness + docs)
sv_query 0.3.8  published 2026-11-27 (P194.5j real-project P1 fixes)
sv_query 0.3.9  published 2026-11-28 (P194.5 provenance/cache/evidence)
sv_query 0.3.10 published 2026-11-30 (P199 semantic reset / CDC removal / scanner)
sv_query 0.3.11 published 2026-12-03 (P200 audit fixes)
sv_query 0.3.12 published 2026-12-03 (P201 empirical hardening)
sv_query 0.3.13 published 2026-12-04 (P202/P194.5k hardening)
sv_query 0.3.14 published 2026-12-06 (P204 structural-debt closure; tag v0.3.14 -> 5bd851b7)
sv_query 0.3.15 published 2026-12-07 (P205 skill packaging/onboarding; tag v0.3.15 -> ea03e328)
sv_query 0.3.16 published 2026-12-07 (P207 release discipline; tag v0.3.16 -> d46ee140)
sv_query 0.3.17 prepared 2026-12-08 (P208 corrections; P207 freeze/batch-P2 discipline)
```

## 5. Rollback

- PyPI releases are immutable: publish a patch version, do not overwrite.
- If the artifact is broken, yank the release on PyPI and publish a fixed patch.
- If the tag is wrong but nothing was published, delete the local/remote tag and retag.

## 6. Post-release

- [x] Update `docs/INDEX.md` current baseline if needed.
- [x] Add release link to `README.md` / CHANGELOG.
- [x] Restore the PyPI badge and `pip install sv_query` line in README after publish.
- [ ] Open follow-up issues for known limitations and external validation.
