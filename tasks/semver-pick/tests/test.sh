#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
python -m pytest -q -p no:cacheprovider test_outputs.py -rA
status=$?
mkdir -p /logs/verifier 2>/dev/null && { [ $status -eq 0 ] && echo 1 || echo 0; } > /logs/verifier/reward.txt
exit $status
