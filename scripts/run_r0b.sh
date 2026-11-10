#!/usr/bin/env bash
# Invoke from this repository; prerequisite: verified Phase 0 files remain local.
set -euo pipefail
cd "$(dirname "$0")/.."
R0B_PYTHON="$PWD/.local/r0b/venv/bin/python"
if [[ ! -x "$R0B_PYTHON" ]]; then
  printf '%s\n' 'Run bash scripts/r0b_environment.sh first' >&2
  exit 1
fi
mkdir -p .local/r0b/logs
"$R0B_PYTHON" scripts/r0b_stage.py > .local/r0b/logs/staging.log 2>&1
"$R0B_PYTHON" tests/test_r0b_replay.py > .local/r0b/logs/unit_tests.log 2>&1
PYTHONFAULTHANDLER=1 "$R0B_PYTHON" scripts/r0b_replay.py --mode all \
  > .local/r0b/logs/full_2025.log 2>&1
"$R0B_PYTHON" scripts/r0b_summarize.py > .local/r0b/logs/report_generation.log 2>&1
