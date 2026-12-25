"""Layer-neutral error vocabulary for `sv_query.Session` responses (P183.4 / D12).

This module is the **single source** for the four error codes the library
`Session` can emit and for their envelope ``error.type`` names.  It has no
imports at all, so it can be consumed by the library, the CLI, or an external
transport without dragging in the CLI, Typer, the engine, or process globals.

Consumers must reference these constants instead of re-writing the string
literals; ``sv_query.cli.errors.ErrorCode`` mirrors them by value and a contract test
(``test_d12_error_envelope.py``) locks the agreement.

Response shape emitted by ``Session`` (library layer) uses ``error`` as a
**dict** (``{"type": ..., "message": ...}``).  The CLI transport envelope
(``cli._output.fail``) keeps ``error`` as a **string**.  D12 unifies the code
vocabulary and the message source, not the container type.
"""

#: Request is not a mapping / lacks a non-empty string ``op`` / bad ``request_id``.
E_INVALID_REQUEST = "E_INVALID_REQUEST"

#: ``op`` is a valid string but the session has no built-in or injected handler.
E_UNSUPPORTED_OP = "E_UNSUPPORTED_OP"

#: An injected handler raised, or returned a non-mapping result.
E_HANDLER_FAILED = "E_HANDLER_FAILED"

#: A graph query endpoint does not exist (paths/dataflow). (P194.5g)
E_SIGNAL_NOT_FOUND = "E_SIGNAL_NOT_FOUND"

#: A relative endpoint name matches more than one graph node (P217 C02).
E_SIGNAL_AMBIGUOUS = "E_SIGNAL_AMBIGUOUS"

#: A CLI filelist path does not exist (single resolution vocabulary).
E_FILELIST_NOT_FOUND = "E_FILELIST_NOT_FOUND"

#: A requested module/instance/scope target does not exist.
E_TARGET_NOT_FOUND = "E_TARGET_NOT_FOUND"

#: A snapshot lacks MIG capability (CLI/session shared explicit code).
E_SNAPSHOT_NO_MIG = "E_SNAPSHOT_NO_MIG"

#: A requested snapshot tag does not exist (CLI + GraphSession shared code).
E_SNAPSHOT_NOT_FOUND = "E_SNAPSHOT_NOT_FOUND"


class FilelistNotFoundError(FileNotFoundError):
    """Missing filelist path; carries the stable CLI error code."""

    error_code = E_FILELIST_NOT_FOUND


class SnapshotNotFoundError(FileNotFoundError):
    """Missing snapshot tag; one code for CLI snapshot surfaces and GraphSession."""

    error_code = E_SNAPSHOT_NOT_FOUND
    retryable = False


#: The complete vocabulary the library `Session` may emit.
SESSION_ERROR_CODES = frozenset({
    E_INVALID_REQUEST,
    E_UNSUPPORTED_OP,
    E_HANDLER_FAILED,
    E_SIGNAL_NOT_FOUND,
    E_SIGNAL_AMBIGUOUS,
    E_TARGET_NOT_FOUND,
    E_FILELIST_NOT_FOUND,
    E_SNAPSHOT_NO_MIG,
    E_SNAPSHOT_NOT_FOUND,
})

#: Public ``error.type`` name for each code (locked by contract test).
ERROR_TYPES = {
    E_INVALID_REQUEST: "InvalidRequest",
    E_UNSUPPORTED_OP: "UnsupportedOperation",
    E_HANDLER_FAILED: "HandlerFailed",
    E_SIGNAL_NOT_FOUND: "SignalNotFound",
    E_SIGNAL_AMBIGUOUS: "SignalAmbiguous",
    E_TARGET_NOT_FOUND: "TargetNotFound",
    E_FILELIST_NOT_FOUND: "FilelistNotFound",
    E_SNAPSHOT_NO_MIG: "SnapshotNoMig",
    E_SNAPSHOT_NOT_FOUND: "SnapshotNotFound",
}
