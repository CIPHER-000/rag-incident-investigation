#!/usr/bin/env bash
set -euo pipefail

APP_ROOT="${APP_ROOT:-/app}"

python "${APP_ROOT}/tools/sync_bundle.py"
python "${APP_ROOT}/tools/build_index.py"
python "${APP_ROOT}/tools/run_offline_scoring.py"

echo "Pipeline complete. Outputs:"
echo "  ${APP_ROOT}/output/index/index.jsonl"
echo "  ${APP_ROOT}/output/scoring_report.json"
