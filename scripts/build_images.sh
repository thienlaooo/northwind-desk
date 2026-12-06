#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
version="${VERSION:-$(git describe --tags --always --dirty)}"

services=("$@")
if [ ${#services[@]} -eq 0 ]; then
  services=(exchange mail chat main)
fi

for service in "${services[@]}"; do
  if [ "$service" = main ]; then
    build_args=(--file base-image/Dockerfile)
  else
    build_args=(--file services/Dockerfile --build-arg SERVICE="$service")
  fi
  docker build \
    "${build_args[@]}" \
    --tag "northwind/$service:$version" \
    --tag "northwind/$service:latest" \
    .
  echo "built northwind/$service:$version"
done
