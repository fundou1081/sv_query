# Release discipline (P207)

> Status: mandatory for every tag/publish after 0.3.15.
> Goal: prevent moving-target reviews, silent CI no-ops and repeated full gates.

## 1. Freeze the release candidate

Before review:

```bash
git status --short          # must be empty
python3 tools/check_release_version.py --tag vX.Y.Z
```

Record the exact SHA. The independent review artifact must name that SHA as its
target. While review is running:

- no source/test/docs commits;
- no push that moves the branch;
- P2 fixes wait until the complete review list is available.

After review, the artifact commit may also update `docs/INDEX.md`, `RELEASE.md`,
`CHANGELOG.md`, `TESTING.md`, `CURRENT_TODO.md` and `README.md` bookkeeping; no
source/test changes are allowed in that commit.

If HEAD moves for any reason, the review is invalid and must be repeated for the
new SHA (an addendum is enough only when it explicitly covers the new SHA).

## 2. One full gate per freeze

```text
development/fix loop -> targeted tests only
release candidate    -> one full gate
batch P2 closure     -> one full gate
```

Do not run the 8–10 minute full gate after every one-line fix.

## 3. Batch P2 closure

Collect all P2 findings, fix them in one batch, then run:

```text
targeted tests -> one full gate -> one CI matrix -> one review addendum
```

Do not push each P2 separately and wait for a full CI matrix each time.

## 4. CI evidence must be real

A green CI run is not enough. Inspect the logs:

```text
CC gate:   changed files > 0, no "无改动文件"
lint:      ruff checked the changed files
no skip/xfail added to pass the gate
analyzer cannot run -> rc=3, never "PASS"
```

The `Tests` checkout must have enough git history for `SVQ_GATE_BASE`; the
release workflow uses `fetch-depth: 0`.

## 5. Pre-tag preflight

Run before tagging:

```bash
python3 tools/release_preflight.py \
  --tag vX.Y.Z \
  --review docs/validation/reviews/<final-review>.md \
  --build
```

It checks:

```text
clean tree / tag absent / version identity
README + CHANGELOG mention the version
review target == HEAD
review verdict is PASS/PASS WITH CAVEATS (not FAIL)
docs --strict / plan
optional wheel + twine
```

All checks must pass; a warning is not a pass.

## 6. Timebox

Target freeze-to-publish: **60 minutes** for a routine release. If exceeded,
stop and record which serial step caused it. Do not hide a slow release behind
more retries.

## 7. What not to do

```text
do not start review before CI is green
do not move HEAD during review
do not tag a commit different from the reviewed SHA
do not treat "0 changed files" as a passing CC/lint gate
do not add pytest.skip to make a release green
do not run the full gate after a docs-only edit
```
