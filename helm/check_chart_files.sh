#!/usr/bin/env bash
# Fails when a packaged robusta chart holds a file git does not track.
# helm unpacks each dependency archive in robusta/charts/ into charts/<name>/.
set -euo pipefail
shopt -s nullglob
root="$(git rev-parse --show-toplevel)"
checker="${CHECK_PACKAGE_FILES:-$root/scripts/check_package_files.py}"
deps=()
for dep in "$root"/helm/robusta/charts/*.tgz; do
  deps+=(--dependency "$dep")
done
exec python3 "$checker" --root "$root/helm/robusta" ${deps[@]+"${deps[@]}"} "$@"
