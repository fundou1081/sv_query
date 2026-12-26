# P215.4b final-tree addendum review

- **Reviewer**: `p215-4b-reviewer` (independent read-only subagent; delegated by `lead`)
- **Session / model**: DSH subagent session `p215-4b-reviewer`; model `deepseek-flash` (DeepSeek Harness)
- **Date/time**: 2026-12-15 11:17 +08:00
- **Repository**: `/Users/fundou/my_dv_proj/sv_query`
- **HEAD**: `d4bc4a2fe2fbc758f5a81a87a98083e2e117aa23`
- **Final-tree patch**: `/tmp/p215_4b_final_tree.patch`
  - sha256 `b5539a055470e6a3ebc9ada5669cd2d859bbc9ba74a6a2fa3ac35d5b84eb6ca6`
  - live `git diff HEAD | shasum -a 256` matches
- **Code/test/tool diff hash**: `23cf72444c74f31c618589e63b2cb13eaf4a943f7747ccdf3c1894a1f2f1b77f`
- **Gate log**: `/tmp/gate_p215_4b_v1.log`
  - sha256 `3b3813d9721714a098b418d2bdc00648aaf56c24a81d1c866c6be6adba71b630`
- **Changed files**: **28**, not 27 (see P2-1)
- **Archives**: reviews 1-5 present and match their INDEX hashes
  (`e9192481…`, `27dca96f…`, `265f7b94…`, `959383e8…`, `dbd0a436…`)
- **Review scope**: final addendum; no edits, no canonical rerun

## Verdict

**SAFE TO COMMIT** as the declared query-layer + IR-attribution scope with
the explicitly registered residuals.

**P0 = 0, P1 = 0, P2 = 1 (administrative: the tree/patch has 28 changed files,
not 27).**

There is no blocking code, test, gate, claims, or plan finding. The one P2 is
a handoff/artifact-count discrepancy: `git status` and the final-tree patch
contain 28 changed files; it is 27 only if the round-5 review archive
(`docs/validation/reviews/2026-12-15_p215_4b_review5.md`) is excluded, but the
final-tree patch includes that archive. Record the correct count before commit.

---

## Hash and gate verification

```text
HEAD
  d4bc4a2fe2fbc758f5a81a87a98083e2e117aa23
final-tree patch / live diff sha256
  b5539a055470e6a3ebc9ada5669cd2d859bbc9ba74a6a2fa3ac35d5b84eb6ca6  (match)
code/test/tool diff sha256
  23cf72444c74f31c618589e63b2cb13eaf4a943f7747ccdf3c1894a1f2f1b77f
gate log sha256
  3b3813d9721714a098b418d2bdc00648aaf56c24a81d1c866c6be6adba71b630
changed files
  28 in git status; 28 in /tmp/p215_4b_final_tree.patch
  (27 excluding the review5 archive)
```

Gate log content:

```text
4078 passed, 126 deselected, 14 warnings, 35 subtests passed in 721.81s
...
iteration markers: PASS
test hygiene: PASS
graph fingerprint: PASS (77e74ff548ed)
...
All checks passed!
```

- The log contains no `FAILED`/`ERROR` test lines and ends with
  `All checks passed!`; counts match the stated 4078 passed / 126 deselected /
  35 subtests. No skipped/xfailed result appears.
- The log does **not** contain an explicit `GATE_EXIT=0` line; exit 0 is taken
  from the recorded gate execution. This is an evidence-format note, not a
  failure: the command's own `set -e` gate reached the final success line.
- Scanner in the gate log: 2742 findings, 10 allowed, 2732 known, 0 new; an
  independent scanner run reproduces 2742/10/0 and the fingerprint reproduces
  `77e74ff548ed`.
- Code/test/tool changes are all older than the gate log (latest code/test
  mtime 10:53; gate log 11:13). The only changes after 11:13 are docs/claims/
  plan/review artifacts (11:14-11:15 and later). The 23cf code/test/tool diff
  hash therefore corresponds to the frozen tree that was gated.
- No code, test, or tool change occurred after the gate; the final-tree docs
  delta is the only difference between the gated code/test/tool tree and the
  final patch.

---

## Closure-doc verification

- **C-244**: present and `verified` in `docs/dev/CLAIMS.md:263`, with the
  declared scope, 20 regressions, 15/5 pre-fix evidence, gate 4078/0, review
  rounds 1-5, and residuals listed (concat literals, outer bridge,
  whole-target override, depth-1, positive/nested/known bit-child typed-member
  layout, snapshot-v1 under P215.5, packed-multidim precision).
- **P215.4b task doc** (`docs/dev/P215_4B_RESIDUALS.md`): final status says
  P0=0/P1=0/P2=2 closed, full gate 4078/0 passed, final-tree addendum pending;
  evidence block has the 20 tests, 15/5 pre-fix, 235 targeted, gate log hash,
  scanner 2742, C-244 verified. Review5 is archived and indexed; round-5 P2
  fixes are present:
  - test count `20` in `P215_4_QUERY_PROVENANCE.md:138` (no longer 19);
  - nested packed-member layouts (`p.i.a[0]`) and known-mapping bit-child
    parent projection are explicitly placed under the typed-member-layout
    residual (`P215_4_QUERY_PROVENANCE.md:136`,
    `P215_4B_RESIDUALS.md:167-176,226-232`).
- **PLAN.md**: P215.4b marked `<已完成>`; current item advanced to P215.4
  typed-first; P215.5 now explicitly includes pre-5.13 snapshot IR invalidation.
- **CURRENT_TODO.md**: P215.4b `<已完成>`, current item P215.4, gate 4078/0,
  C-244 verified, cache 5.13 / graph 70.
- **docs/INDEX.md / TESTING.md**: canonical baseline 4078 passed / 0 failed /
  126 deferred / 35 subtests; source scale 194 files / 61,836 lines; test
  scale 593 files / 85,280 lines / 193 SV fixtures. These counts were
  independently checked and match.
- **Cache contract/code**: cache schema 5.13 / graph semantics 70 in
  `CACHE_CONTRACT.md` and the source constants.
- **Review archives 1-5** are present, hashes match INDEX, including review5
  `dbd0a436…`, which matches the reviewer copy.
- Independent checks: `check_docs.py --strict`, `check_plan.py`,
  `check_agent_docs.py` all pass; the gate-led scanner/fingerprint above were
  reproduced independently.

No code/test/tool changes are needed for closure. The only pending docs step is
to archive this addendum and advance the task-doc status/patch record, which is
docs-only and will change the final-tree patch hash; the code/test/tool hash
`23cf7244…` and gate log `3b3813…` remain valid.

---

## P2-1 — Artifact count is 28, not 27

`git status --porcelain` and `/tmp/p215_4b_final_tree.patch` both contain
**28** changed files. The count is 27 only if
`docs/validation/reviews/2026-12-15_p215_4b_review5.md` is excluded, but that
file is archived, indexed, and included in the final-tree patch. Correct the
handoff/release artifact count (and any manifest that mirrors it) before the
commit. This does not affect the code/test/tool hash, gate log, or tree
contents.

---

## Non-blocking notes

- **Addendum-pending status**: `P215_4B_RESIDUALS.md:3-5,231,242-245,269-273`
  still records the addendum as pending. That is expected before this report is
  archived; after archiving it, update the status and recompute the final-tree
  patch hash. Do not change code/test/tool after the gate.
- **Gate exit marker**: the log lacks an explicit `GATE_EXIT=0` line; the
  recorded execution supplied exit 0 and the log's final line is
  `All checks passed!`. If the release process requires a logged exit marker,
  append it to the gate record (evidence-only; no rerun).

---

## Residuals accepted at closure

The following are explicitly registered and were not re-opened by this
addendum:

- Concatenation literal/signal precision and exact claims (P215.4/P215.3.2e).
- Outer bridge `top.y[4]/[7]` metadata (P215.4).
- Whole-target slice override exposure (P215.4).
- Depth-1 missing-bit fallback, whole-bus chain values, explicit-slice
  extension (residual guards).
- Positive typed-member layout, including nested packed-member layouts and
  known-mapping bit-child parent projection (P215.3.2e/P215.4).
- Pre-P215.4b snapshot-v1 IR metadata staleness (P215.5).
- Packed-multidimensional/generate-scope suffix-derived precision
  (P215.4/P215.3.2e layout hardening) and same-location/elaborated IR identity.

---

## Final recommendation

**Commit P215.4b after archiving this addendum and recording the correct
28-file final-tree count; no code/test/tool changes are required.** The frozen
code/test/tool tree `23cf7244…` is covered by the passing gate log
`3b3813d9…` (4078 passed / 0 failed / 35 subtests), the five review rounds are
closed, C-244 is `verified`, and the remaining issues are explicitly
registered residuals. The only remaining P2 is the administrative file-count
record.
