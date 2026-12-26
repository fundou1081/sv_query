"""P223 P221-vocab/C07: error vocabulary completeness + no literal target code."""
from __future__ import annotations

from pathlib import Path

import sv_query.errors as errors
from sv_query.cli import errors as cli_errors


def test_session_error_codes_match_error_types():
    assert errors.ERROR_TYPES.keys() == errors.SESSION_ERROR_CODES
    assert errors.E_TARGET_NOT_FOUND in errors.SESSION_ERROR_CODES
    assert errors.E_FILELIST_NOT_FOUND in errors.SESSION_ERROR_CODES
    assert errors.E_SNAPSHOT_NO_MIG in errors.SESSION_ERROR_CODES
    assert errors.E_SNAPSHOT_NOT_FOUND in errors.SESSION_ERROR_CODES


def test_error_type_names_are_unique():
    names = list(errors.ERROR_TYPES.values())
    assert len(names) == len(set(names))
    assert errors.ERROR_TYPES[errors.E_TARGET_NOT_FOUND] == "TargetNotFound"
    assert errors.ERROR_TYPES[errors.E_FILELIST_NOT_FOUND] == "FilelistNotFound"
    assert errors.ERROR_TYPES[errors.E_SNAPSHOT_NO_MIG] == "SnapshotNoMig"
    assert errors.ERROR_TYPES[errors.E_SNAPSHOT_NOT_FOUND] == "SnapshotNotFound"


def test_cli_error_code_mirrors_neutral_vocabulary():
    for code in errors.SESSION_ERROR_CODES:
        assert cli_errors.ErrorCode(code).value == code


def test_c07_no_hardcoded_target_not_found_literal_under_semantic():
    from sim.tests.unit.p223_helpers import ROOT
    root = ROOT / "src/sv_query/cli/core/semantic"
    hits = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if '"E_TARGET_NOT_FOUND"' in text or "'E_TARGET_NOT_FOUND'" in text:
            hits.append(str(path))
    assert hits == []


def test_filelist_not_found_error_carries_code():
    exc = errors.FilelistNotFoundError("missing")
    assert exc.error_code == "E_FILELIST_NOT_FOUND"


def test_snapshot_not_found_error_carries_code_and_retryable_false():
    exc = errors.SnapshotNotFoundError("missing")
    assert exc.error_code == "E_SNAPSHOT_NOT_FOUND"
    assert exc.retryable is False
