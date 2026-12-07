# P207.1/P207.2 — release discipline + mechanical preflight

Added `tools/release_preflight.py`:

```bash
python3 tools/release_preflight.py --tag vX.Y.Z \
  --review docs/validation/reviews/<final>.md --build
```

Checks: clean worktree, tag absent, version agreement, README/CHANGELOG version,
review target == HEAD, review verdict not FAIL, docs/plan, optional wheel+twine.
Exit 1 if any check fails.

Added `docs/dev/RELEASE_DISCIPLINE.md` and wired it into `RELEASE.md`,
`CODE_REVIEW_PROTOCOL §7`, `AGENTS.md`, and `docs/INDEX.md`:

- freeze one SHA; no HEAD movement during review;
- one full gate at freeze and one after batched P2 fixes;
- batch P2 closure; no per-fix CI loops;
- CI must show changed files > 0 for CC/lint; no skip/xfail workaround;
- 60-minute freeze-to-publish target.

Regression: `test_p207_1_release_preflight.py` (3 tests). Gate: 3710 passed.
