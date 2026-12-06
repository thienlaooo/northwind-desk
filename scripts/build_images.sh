#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
version="${VERSION:-$(git describe --tags --always --dirty)}"

for service in "${@:-exchange}"; do
  docker build \
    --file services/Dockerfile \
    --build-arg SERVICE="$service" \
    --tag "northwind/$service:$version" \
    --tag "northwind/$service:latest" \
    .
  echo "built northwind/$service:$version"
done
