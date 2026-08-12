#!/usr/bin/env bash
set -euo pipefail

export PYTEST_CACHE_DIR="${PYTEST_CACHE_DIR:-/tmp/pytest_cache}"
pytest /tests/test_outputs.py -v -rA "$@"
