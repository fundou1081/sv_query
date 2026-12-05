"""P204.2 — Session op list is generated from the CLI registry."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sv_query._session_ops import SESSION_QUERY_OPS, SESSION_UNSUPPORTED_OPS
from sv_query.cli._registry import COMMANDS
from sv_query.session import SESSION_CONTRACT
from sv_query.session import SESSION_QUERY_OPS as SESSION_OPS

ROOT = Path(__file__).resolve().parents[3]


def test_session_ops_match_registry_single_source():
    exposed = {c.session_op for c in COMMANDS if c.session_op and c.session_exposed}
    unsupported = {c.session_op for c in COMMANDS if c.session_op and not c.session_exposed}
    assert SESSION_QUERY_OPS == exposed
    assert SESSION_UNSUPPORTED_OPS == unsupported
    assert SESSION_OPS == exposed


def test_session_contract_lists_generated_ops():
    assert SESSION_CONTRACT["ops"] == sorted(SESSION_QUERY_OPS)
    assert SESSION_CONTRACT["unsupported_ops"] == sorted(SESSION_UNSUPPORTED_OPS)
    assert "stats" in SESSION_UNSUPPORTED_OPS
    assert "graph_nodes" in SESSION_QUERY_OPS


def test_generated_session_ops_file_is_current():
    proc = subprocess.run(
        [sys.executable, "tools/gen_session_ops.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
