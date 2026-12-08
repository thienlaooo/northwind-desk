#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f .env ]]; then
  exec uv run --locked --env-file .env python scripts/model_runs.py "$@"
fi
exec uv run --locked python scripts/model_runs.py "$@"
