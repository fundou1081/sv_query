#!/usr/bin/env bash
# Task: P215.3.3b; iteration 03; purpose: WIP P1 fix verification.
set -euo pipefail
cd "$(dirname "$0")/../../.."
echo "HEAD=$(git rev-parse HEAD)"
python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
