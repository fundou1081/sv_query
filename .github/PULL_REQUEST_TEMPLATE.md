## Summary

<!-- What changed and why? Link the PLAN item / issue. -->

## Verification

- [ ] `bash tools/run_gates.sh` passes locally.
- [ ] New/modified review artifacts have matching `./svq-ledger record-review` events; `./svq-ledger check --base process-2026-12-15.3` passes.
- [ ] If process docs changed, `process-2026-12-15.*` baseline tag/update event exists; reflection/process-update markers are closed.
- [ ] `PLAN.md` current/active leaves have `[前置: ...]`; current prerequisites are completed; no parent/child status contradiction; `./svq-plan check` passes.
- [ ] Plan revision was bumped with `./svq-plan begin-update`; all active leaves were re-audited and stamped with the current `[复核: rN]`.
- [ ] After plan updates, all unfinished leaves were re-audited for new prerequisites; new prerequisites were written back and recorded in `PLAN.md` change history.
- [ ] Added/updated tests for behavior changes.
- [ ] Updated docs/CLAIMS/PLAN/INDEX when public behavior or counts changed.
- [ ] No user RTL/filelist/project files modified.

## Risk / rollout

<!-- Known limitations, compatibility, rollback notes. -->
