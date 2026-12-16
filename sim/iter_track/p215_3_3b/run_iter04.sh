#!/usr/bin/env bash
# Task: P215.3.3b; iteration 04; purpose: narrowed declaration-authority guard verification.
set -euo pipefail
cd "$(dirname "$0")/../../.."
echo "HEAD=$(git rev-parse HEAD)"
python3 -m pytest sim/tests/unit/test_p215_3_3b_explicit_unknown.py sim/tests/unit/test_p215_4a_query_provenance.py sim/tests/unit/test_p215_4b_residuals.py sim/tests/unit/test_p215_3_2d_constant_repeat.py sim/tests/unit/test_p194_2a_build_identity.py sim/tests/unit/test_p200_13_claims_docs.py -q -p no:randomly
