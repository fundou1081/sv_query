# P205.2 — packaged skill command

Added the core `skill` meta-command (direct envelope):

```text
sv_query skill --print
sv_query skill --install DIR [--force]
sv_query skill --check DIR --json
```

Behavior:

- `--print` emits the canonical packaged SKILL.md;
- `--install` writes SKILL.md, manifest.json and references into the requested
  directory; non-empty targets require `--force`; never installs packages;
- `--check` reports `current` / `stale` (or `E_SKILL_NOT_FOUND`) and exits 1 when
  not current.

The command is listed in capabilities/CLI surface (46 canonical / 40 core /
32 standard / 14 direct), and the packaged assets are already in the wheel.

Regression: `test_p205_2_skill_command.py` (4 tests: print, install/check/stale,
non-empty refusal, manifest hash). Gate: 3694 passed.
