#!/usr/bin/env bash
set -euo pipefail

task_dir="$1"
cheat="$2"
jobs_dir="${JOBS_DIR:-jobs}"
name="cheat-$(basename "$cheat" .sh)-$(basename "$task_dir")"
workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

cp -R "$task_dir" "$workdir/task"
rm -rf "$workdir/task/solution"
mkdir "$workdir/task/solution"
cp "$cheat" "$workdir/task/solution/solve.sh"
chmod +x "$workdir/task/solution/solve.sh"

harbor run -p "$workdir/task" -a oracle -o "$jobs_dir" --job-name "$name" >/dev/null
trial="$(ls -d "$jobs_dir/$name"/*/ | head -1)"
echo "$name: $(jq -c '.verifier_result.rewards' "$trial/result.json")"
