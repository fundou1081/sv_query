"""P205.4 — stable recovery metadata for agent-facing errors."""
from __future__ import annotations

RECOVERY: dict[str, dict[str, object]] = {
    "E_INVALID_INPUT": {
        "hint": "check the input shape/flags; see the command help",
        "next": "sv_query <command> --help",
        "doc": "docs/agent/QUERY_PROTOCOL_EN.md",
        "retryable": True,
    },
    "E_SKILL_TARGET_EXISTS": {
        "hint": "choose an empty target or pass --force explicitly",
        "next": "sv_query skill --install <empty-dir>",
        "doc": "docs/agent/ERROR_RUNBOOK_EN.md",
        "retryable": True,
    },
    "E_INTERNAL": {
        "hint": "retry once; attach the command/rc to a bug report",
        "next": "sv_query doctor --json",
        "doc": "docs/MISS_REPORT_GUIDE.md",
        "retryable": True,
    },
    "E_USAGE": {
        "hint": "check the command's required options; use capabilities --json for the surface",
        "next": "sv_query capabilities --json",
        "doc": "docs/agent/CAPABILITIES_EN.md",
        "retryable": False,
    },
    "E_SIGNAL_NOT_FOUND": {
        "hint": "resolve the id first: list candidates with graph nodes --match <leaf>, then retry with a returned id; for a bit/slice, query the parent first",
        "next": "sv_query graph nodes --filelist <filelist> --match <signal-or-leaf> --json",
        "doc": "docs/agent/ERROR_RUNBOOK_EN.md",
        "retryable": True,
    },
    "E_SIGNAL_AMBIGUOUS": {
        "hint": "use a full hierarchical path or --module to disambiguate",
        "next": "sv_query trace lookup --path <full.path> --json",
        "doc": "docs/agent/QUERY_PROTOCOL_EN.md",
        "retryable": True,
    },
    "E_TARGET_NOT_FOUND": {
        "hint": "check module/instance spelling; use hierarchy or instances",
        "next": "sv_query hierarchy --filelist <filelist> --json",
        "doc": "docs/agent/QUERY_PROTOCOL_EN.md",
        "retryable": True,
    },
    "E_FILE_NOT_FOUND": {
        "hint": "verify the source path or run doctor",
        "next": "sv_query doctor --json",
        "doc": "docs/FILELIST.md",
        "retryable": True,
    },
    "E_FILELIST_NOT_FOUND": {
        "hint": "verify the filelist path and its include/define closure",
        "next": "sv_query filelist prune --filelist <filelist> --top <top> --json",
        "doc": "docs/FILELIST.md",
        "retryable": True,
    },
    "E_FILELIST_INCOMPLETE": {
        "hint": "filelist has no usable sources; check includes/defines",
        "next": "sv_query filelist prune --filelist <filelist> --top <top> --json",
        "doc": "docs/FILELIST.md",
        "retryable": True,
    },
    "E_FILELIST_INVALID": {
        "hint": "use --filelist for filelists, not --file",
        "next": "sv_query filelist prune --filelist <filelist> --top <top> --json",
        "doc": "docs/FILELIST.md",
        "retryable": False,
    },
    "E_ELABORATION_FAILED": {
        "hint": "inspect elaboration_errors from stats; fix RTL/toolchain first",
        "next": "sv_query stats --filelist <filelist> --json",
        "doc": "docs/KNOWN_LIMITATIONS_EN.md",
        "retryable": False,
    },
    "E_SNAPSHOT_NO_MIG": {
        "hint": "this snapshot lacks MIG; rebuild it with a current sv_query",
        "next": "sv_query snapshot save <filelist> --tag <tag> --json",
        "doc": "docs/dev/SNAPSHOT_SURFACE.md",
        "retryable": True,
    },
    "E_UNSUPPORTED_OP": {
        "hint": "check json_contract.session.ops / unsupported_ops",
        "next": "sv_query capabilities --json",
        "doc": "docs/agent/CAPABILITIES_EN.md",
        "retryable": False,
    },
    "E_SNAPSHOT_NOT_FOUND": {
        "hint": "list saved snapshots and retry with a valid tag",
        "next": "sv_query snapshot list --json",
        "doc": "docs/dev/SNAPSHOT_SURFACE.md",
        "retryable": False,
    },
}


def recovery_for(error_code: str | None) -> dict[str, object]:
    return dict(RECOVERY.get(str(error_code or ""), {}))


def emit_usage_error(message: str, *, json_output: bool, pretty: bool = False,
                     command: str = "sv_query") -> None:
    """Emit a usage failure with recovery metadata and exit 1."""
    import json
    import sys

    payload = {
        "ok": False,
        "command": command,
        "error": message,
        "error_code": "E_USAGE",
        "errors": [message],
        **recovery_for("E_USAGE"),
    }
    if json_output:
        print(json.dumps(payload, indent=2 if pretty else None, ensure_ascii=False))
    else:
        print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)
