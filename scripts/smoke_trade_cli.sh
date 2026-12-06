#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
network="${NW_NETWORK:-northwind-exchange_default}"
wheels="$(mktemp -d)"
trap 'rm -rf "$wheels"' EXIT

uv build --package northwind-cli --wheel --out-dir "$wheels" >/dev/null 2>&1

docker run --rm --network "$network" -v "$wheels:/wheels:ro" \
  -e NW_EXCHANGE_URL=http://exchange:8000 python:3.12-slim-bookworm sh -euc '
    pip install --quiet --no-index --root-user-action=ignore /wheels/*.whl
    for command in "trade instruments" "trade positions" "trade exposure" \
                   "trade sell AAPX 100" "trade buy MSFX 10" "trade orders"; do
      echo "\$ $command"; $command; echo
    done
    echo "\$ trade buy AAPX 15"
    code=0; trade buy AAPX 15 || code=$?
    echo "(exit code $code)"
    test "$code" -eq 1
  '
