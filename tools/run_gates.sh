#!/usr/bin/env bash
# Single canonical gate entry (P158.10). CI and local use the same command.
# [P158.12 / R-024] -p no:randomly 现在真正生效: pytest-randomly 已入 dev 依赖
# (pyproject addopts 默认也禁用); 随机顺序需显式 "-p randomly"。
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
python3 -m mypy
python3 tools/check_mypy_coverage.py --check
python3 tools/gen_result_schema.py --check
python3 tools/check_docs.py --strict
python3 tools/check_agent_docs.py
python3 tools/check_stats_completeness.py
python3 tools/scan_pyslang_attrs.py --check
python3 tools/check_command_surface.py --check
python3 tools/check_repo_hygiene.py
python3 tools/check_privacy.py
python3 tools/check_core_except.py
python3 tools/check_no_telemetry.py
python3 tools/check_except_pass.py
python3 tools/check_semantic_regex.py
python3 tools/check_iter_markers.py
python3 tools/check_test_hygiene.py
python3 tools/check_graph_fingerprint.py --check
python3 tools/check_cli_layers.py
python3 tools/check_envelope_contract.py --matrix-failure
python3 tools/gen_cli_surface.py --check
python3 tools/gen_agent_skill.py --check
python3 tools/sync_agent_skill.py --check
python3 tools/gen_session_ops.py --check
# P218 B0: CI-runnable adversarial acceptance (no Verilator needed).
# Verilator oracle/mutation gates stay manual closure preconditions (CI has no
# Verilator): tools/verilator_oracle.py --matrix p218 --check-table and
# tools/run_mutation_gate.py.
python3 tools/gen_p218_contract_matrix.py --check
python3 tools/run_python_mutation_gate.py
# P172.2: never run the ratchet as a silent no-op on a clean worktree.
# CI sets SVQ_GATE_BASE; local default checks the last commit (HEAD~1).
if [[ -n "${SVQ_GATE_BASE:-}" ]]; then
  python3 tools/check_line_budget.py --check
python3 tools/check_crap.py --base "${SVQ_GATE_BASE}"
elif git rev-parse --verify HEAD~1 >/dev/null 2>&1; then
  python3 tools/check_line_budget.py --check
python3 tools/check_crap.py --base HEAD~1
else
  python3 tools/check_line_budget.py --check
python3 tools/check_crap.py
fi
./svq-plan check
./svq-ledger check --base process-2026-12-15.3
# P181.6: lint the cumulative diff, not a clean-worktree no-op.
if [[ -n "${SVQ_GATE_BASE:-}" ]]; then
  SVQ_LINT_BASE="${SVQ_GATE_BASE}" bash tools/run_lint.sh
elif git rev-parse --verify HEAD~1 >/dev/null 2>&1; then
  SVQ_LINT_BASE=HEAD~1 bash tools/run_lint.sh
else
  bash tools/run_lint.sh
fi
