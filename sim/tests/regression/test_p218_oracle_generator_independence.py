"""P218 B0 — oracle generator independence (no sv_query import)."""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GEN = ROOT / "tools/p218_oracle_gen.py"


def test_generator_module_has_no_sv_query_import():
    tree = ast.parse(GEN.read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not [name for name in imported if "sv_query" in name], imported


def test_generation_runs_without_sv_query_loaded():
    script = (
        "import sys\n"
        "import p218_oracle_gen as g\n"
        "rows=[{'x':i,'bits':{'out[0]': i & 1}} for i in range(2)]\n"
        "exp=g.support_from_truth_table(rows,1,[(0,'a[0]')],['out[0]'])\n"
        "assert exp['out[0]']['support']==['a[0]'], exp\n"
        "print('SV_QUERY_LOADED' if 'sv_query' in sys.modules else 'CLEAN')\n"
    )
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "tools")
    proc = subprocess.run([sys.executable, "-c", script], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0, proc.stderr[-1000:]
    assert proc.stdout.strip().endswith("CLEAN"), proc.stdout
